"""
API Key Manager.

Stores multiple API keys per provider in the database (models.db_models.ApiKey),
each with priority, enable/disable, and daily/monthly limits. get_next_working_key()
returns the highest-priority enabled key that hasn't hit its own limit and isn't
already marked quota_exceeded/invalid — callers should try it, and on a quota/auth
error call mark_key_status() and then ask for the next key, so a single exhausted
key never surfaces as an error to the end user as long as another usable key exists.

Supported providers: openai, gemini, openrouter, anthropic, deepseek, groq,
mistral, xai, perplexity. Only openai/gemini/openrouter currently have real
streaming implementations in services/ai_service.py — see the note there.
"""

from datetime import datetime, timedelta
from extensions import db
from models.db_models import ApiKey, ApiUsageLog

SUPPORTED_PROVIDERS = [
    "openai", "gemini", "openrouter", "anthropic", "deepseek",
    "groq", "mistral", "xai", "perplexity",
]


def _usage_count(api_key_id, since):
    return ApiUsageLog.query.filter(
        ApiUsageLog.api_key_id == api_key_id, ApiUsageLog.created_at >= since
    ).count()


def get_usage_stats(api_key):
    now = datetime.utcnow()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    daily_used = _usage_count(api_key.id, today_start)
    monthly_used = _usage_count(api_key.id, month_start)

    daily_remaining = None if not api_key.daily_limit else max(0, api_key.daily_limit - daily_used)
    monthly_remaining = None if not api_key.monthly_limit else max(0, api_key.monthly_limit - monthly_used)

    return {
        "daily_used": daily_used,
        "monthly_used": monthly_used,
        "daily_remaining": daily_remaining,
        "monthly_remaining": monthly_remaining,
    }


def _key_has_capacity(api_key):
    stats = get_usage_stats(api_key)
    if stats["daily_remaining"] is not None and stats["daily_remaining"] <= 0:
        return False
    if stats["monthly_remaining"] is not None and stats["monthly_remaining"] <= 0:
        return False
    return True


def get_next_working_key(provider, exclude_ids=None):
    """
    Returns the best ApiKey to try next for this provider, or None if no
    usable key exists. Skips keys that are disabled, marked invalid/quota_exceeded
    (until their next scheduled recheck — see RECHECK_COOLDOWN), have hit their
    own daily/monthly limit, or are in exclude_ids (already tried this request).
    """
    exclude_ids = exclude_ids or set()
    RECHECK_COOLDOWN = timedelta(minutes=15)

    candidates = (
        ApiKey.query.filter_by(provider=provider, is_enabled=True)
        .order_by(ApiKey.priority.asc(), ApiKey.id.asc())
        .all()
    )

    for key in candidates:
        if key.id in exclude_ids:
            continue
        if key.status in ("quota_exceeded", "invalid"):
            if key.last_checked_at and (datetime.utcnow() - key.last_checked_at) < RECHECK_COOLDOWN:
                continue
        if not _key_has_capacity(key):
            continue
        return key

    return None


def mark_key_used(api_key, user_id=None, model=None):
    api_key.last_used_at = datetime.utcnow()
    api_key.status = "ok"
    db.session.add(ApiUsageLog(
        api_key_id=api_key.id, user_id=user_id, provider=api_key.provider, model=model,
    ))
    db.session.commit()


def mark_key_status(api_key, status):
    """status: 'ok', 'quota_exceeded', 'invalid'"""
    api_key.status = status
    api_key.last_checked_at = datetime.utcnow()
    db.session.commit()


def any_key_configured(provider):
    return ApiKey.query.filter_by(provider=provider, is_enabled=True).count() > 0


def list_keys(provider=None):
    query = ApiKey.query
    if provider:
        query = query.filter_by(provider=provider)
    return query.order_by(ApiKey.provider.asc(), ApiKey.priority.asc()).all()


def create_key(provider, key_value, label="", priority=0, daily_limit=0, monthly_limit=0):
    key = ApiKey(
        provider=provider, key_value=key_value, label=label,
        priority=priority, daily_limit=daily_limit, monthly_limit=monthly_limit,
    )
    db.session.add(key)
    db.session.commit()
    return key


def update_key(key_id, **fields):
    key = db.session.get(ApiKey, key_id)
    if not key:
        return None
    for field in ("label", "key_value", "is_enabled", "priority", "daily_limit", "monthly_limit"):
        if field in fields:
            setattr(key, field, fields[field])
    db.session.commit()
    return key


def delete_key(key_id):
    key = db.session.get(ApiKey, key_id)
    if key:
        db.session.delete(key)
        db.session.commit()
        return True
    return False
