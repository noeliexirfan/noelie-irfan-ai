"""
CMS service: typed read/write helpers over the SiteSetting key/value table.

Caching is request-scoped via Flask's `g` object — settings are loaded from
the DB at most once per request, then reused for the rest of that request.
This deliberately avoids any module-level mutable cache: a module-level dict
would be shared across every request handled by a given worker process, is
not safe to read/write without locking under concurrent requests, and (with
multiple gunicorn workers) leads to different workers seeing stale data for
different lengths of time after an admin change — a real source of confusing,
hard-to-reproduce inconsistency. Per-request loading trades a small, constant
amount of DB work (one query per request that touches CMS settings) for
straightforward, fully consistent-within-a-request behavior.
"""

import json
from flask import g
from extensions import db
from models.db_models import SiteSetting


def _coerce(value, value_type):
    if value is None:
        return None
    if value_type == "int":
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0
    if value_type == "float":
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0
    if value_type == "bool":
        return str(value).strip().lower() in ("true", "1", "yes", "on")
    if value_type == "json":
        try:
            return json.loads(value)
        except (TypeError, ValueError):
            return None
    return value


def _encode(value, value_type):
    if value_type == "json":
        return json.dumps(value)
    if value_type == "bool":
        return "true" if value else "false"
    return str(value) if value is not None else ""


def _load_all():
    rows = SiteSetting.query.all()
    return {row.key: _coerce(row.value, row.value_type) for row in rows}


def _get_request_cache():
    """Loads settings once per request and stores them on flask.g. Falls back
    to a plain one-off load if called outside a request/app context (e.g. a
    script or shell), since g isn't usable there."""
    try:
        if not hasattr(g, "_cms_settings_cache"):
            g._cms_settings_cache = _load_all()
        return g._cms_settings_cache
    except RuntimeError:
        # No app/request context active (e.g. called from a management script) —
        # just do a direct, uncached load.
        return _load_all()


def invalidate_cache():
    """Clears the current request's cache, if any, so subsequent get()/get_all()
    calls in THIS request see fresh data immediately after a write. Other
    in-flight requests are unaffected (by design — see module docstring) and
    will simply load fresh data on their own next request, which begins
    immediately since there is no cross-request TTL to wait out."""
    if hasattr(g, "_cms_settings_cache"):
        delattr(g, "_cms_settings_cache")


def get(key, default=None):
    return _get_request_cache().get(key, default)


def get_all():
    return dict(_get_request_cache())


def get_by_category(category):
    rows = SiteSetting.query.filter_by(category=category).all()
    return {row.key: _coerce(row.value, row.value_type) for row in rows}


def set_value(key, value, value_type=None, category=None):
    row = SiteSetting.query.filter_by(key=key).first()
    if row is None:
        row = SiteSetting(key=key, category=category or "general", value_type=value_type or "string")
        db.session.add(row)
    if value_type is not None:
        row.value_type = value_type
    if category is not None:
        row.category = category
    row.value = _encode(value, row.value_type)
    db.session.commit()
    invalidate_cache()
    return row


def set_many(pairs, category=None):
    """pairs: dict of key -> value. Existing value_type per key is preserved."""
    for key, value in pairs.items():
        row = SiteSetting.query.filter_by(key=key).first()
        if row is None:
            row = SiteSetting(key=key, category=category or "general", value_type="string")
            db.session.add(row)
        row.value = _encode(value, row.value_type)
    db.session.commit()
    invalidate_cache()
