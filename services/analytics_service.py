"""
Computes every number shown on the admin dashboard directly from the database
(or, for system stats, from psutil) — nothing here is a placeholder or a fake
number. Where a requested metric requires data we genuinely don't collect
(geolocation, ad/referrer-based traffic sources), the corresponding function
returns an explicit "not available" marker instead of inventing numbers —
see NOT_AVAILABLE below and its use in get_top_countries() / get_traffic_sources().
"""

import time
from datetime import datetime, timedelta
from sqlalchemy import func
from extensions import db
from models.db_models import User, Chat, Message, File, ErrorLog, LoginLog

NOT_AVAILABLE = {
    "available": False,
    "reason": "Not collected — would require IP geolocation / referrer tracking, which this app does not currently implement.",
}

_APP_START_TIME = time.time()


def _since(**kwargs):
    return datetime.utcnow() - timedelta(**kwargs)


def get_user_stats():
    now = datetime.utcnow()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = now - timedelta(days=7)
    month_start = now - timedelta(days=30)
    online_cutoff = now - timedelta(minutes=5)

    total_users = db.session.query(func.count(User.id)).scalar() or 0
    active_now = db.session.query(func.count(User.id)).filter(User.last_seen_at >= online_cutoff).scalar() or 0
    users_today = db.session.query(func.count(User.id)).filter(User.created_at >= today_start).scalar() or 0
    users_week = db.session.query(func.count(User.id)).filter(User.created_at >= week_start).scalar() or 0
    users_month = db.session.query(func.count(User.id)).filter(User.created_at >= month_start).scalar() or 0

    return {
        "total_users": total_users,
        "active_now": active_now,
        "users_today": users_today,
        "users_this_week": users_week,
        "users_this_month": users_month,
    }


def get_chat_stats():
    total_chats = db.session.query(func.count(Chat.id)).scalar() or 0
    total_messages = db.session.query(func.count(Message.id)).scalar() or 0
    ai_requests = db.session.query(func.count(Message.id)).filter(Message.role == "assistant").scalar() or 0

    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    requests_today = (
        db.session.query(func.count(Message.id))
        .filter(Message.role == "assistant", Message.created_at >= today_start)
        .scalar()
        or 0
    )

    avg_response_ms = (
        db.session.query(func.avg(Message.response_time_ms))
        .filter(Message.role == "assistant", Message.response_time_ms.isnot(None))
        .scalar()
    )

    avg_messages_per_chat = (total_messages / total_chats) if total_chats else 0

    return {
        "total_chats": total_chats,
        "total_messages": total_messages,
        "ai_requests": ai_requests,
        "requests_today": requests_today,
        "avg_response_time_ms": round(avg_response_ms, 0) if avg_response_ms else None,
        "avg_messages_per_chat": round(avg_messages_per_chat, 1),
    }


def get_file_stats():
    total_files = db.session.query(func.count(File.id)).scalar() or 0
    total_bytes = db.session.query(func.sum(File.file_size_bytes)).scalar() or 0
    return {
        "total_files": total_files,
        "storage_bytes": int(total_bytes),
        "storage_mb": round(total_bytes / (1024 * 1024), 2),
    }


def get_error_stats():
    last_24h = _since(hours=24)
    total_errors = db.session.query(func.count(ErrorLog.id)).scalar() or 0
    errors_24h = db.session.query(func.count(ErrorLog.id)).filter(ErrorLog.created_at >= last_24h).scalar() or 0
    return {"total_errors": total_errors, "errors_last_24h": errors_24h}


def get_system_stats():
    """Real server metrics via psutil. If psutil isn't available or a metric
    can't be read in this environment, returns None for that field rather
    than a fabricated value."""
    stats = {
        "cpu_percent": None,
        "memory_percent": None,
        "memory_used_mb": None,
        "memory_total_mb": None,
        "uptime_seconds": int(time.time() - _APP_START_TIME),
        "database_status": "unknown",
    }
    try:
        import psutil

        stats["cpu_percent"] = psutil.cpu_percent(interval=0.1)
        mem = psutil.virtual_memory()
        stats["memory_percent"] = mem.percent
        stats["memory_used_mb"] = round(mem.used / (1024 * 1024), 1)
        stats["memory_total_mb"] = round(mem.total / (1024 * 1024), 1)
    except Exception:
        pass

    try:
        db.session.execute(db.text("SELECT 1"))
        stats["database_status"] = "connected"
    except Exception:
        stats["database_status"] = "error"

    return stats


def get_provider_usage():
    provider_rows = (
        db.session.query(Chat.provider, func.count(Chat.id))
        .group_by(Chat.provider)
        .order_by(func.count(Chat.id).desc())
        .all()
    )
    model_rows = (
        db.session.query(Chat.model, func.count(Chat.id))
        .group_by(Chat.model)
        .order_by(func.count(Chat.id).desc())
        .all()
    )
    return {
        "by_provider": [{"provider": p or "unknown", "count": c} for p, c in provider_rows],
        "by_model": [{"model": m or "unknown", "count": c} for m, c in model_rows],
    }


def get_signup_timeseries(days=14):
    start = datetime.utcnow() - timedelta(days=days - 1)
    start = start.replace(hour=0, minute=0, second=0, microsecond=0)

    rows = (
        db.session.query(func.date(User.created_at), func.count(User.id))
        .filter(User.created_at >= start)
        .group_by(func.date(User.created_at))
        .all()
    )
    counts_by_date = {str(d): c for d, c in rows}

    series = []
    for i in range(days):
        day = (start + timedelta(days=i)).date()
        series.append({"date": day.isoformat(), "count": counts_by_date.get(str(day), 0)})
    return series


def get_hourly_requests(hours=24):
    start = datetime.utcnow() - timedelta(hours=hours - 1)
    start = start.replace(minute=0, second=0, microsecond=0)

    rows = (
        db.session.query(Message.created_at)
        .filter(Message.role == "assistant", Message.created_at >= start)
        .all()
    )
    buckets = {}
    for i in range(hours):
        hour_dt = start + timedelta(hours=i)
        buckets[hour_dt.strftime("%Y-%m-%d %H:00")] = 0
    for (created_at,) in rows:
        key = created_at.strftime("%Y-%m-%d %H:00")
        if key in buckets:
            buckets[key] += 1

    return [{"hour": k, "count": v} for k, v in buckets.items()]


def get_device_browser_breakdown():
    device_rows = (
        db.session.query(LoginLog.device_type, func.count(LoginLog.id))
        .group_by(LoginLog.device_type)
        .all()
    )
    browser_rows = (
        db.session.query(LoginLog.browser, func.count(LoginLog.id))
        .group_by(LoginLog.browser)
        .all()
    )
    return {
        "devices": [{"type": d or "unknown", "count": c} for d, c in device_rows],
        "browsers": [{"name": b or "unknown", "count": c} for b, c in browser_rows],
    }


def get_returning_users_count(days=30):
    since = datetime.utcnow() - timedelta(days=days)
    rows = (
        db.session.query(LoginLog.user_id, func.count(LoginLog.id))
        .filter(LoginLog.created_at >= since, LoginLog.success.is_(True))
        .group_by(LoginLog.user_id)
        .having(func.count(LoginLog.id) > 1)
        .all()
    )
    return len(rows)


def get_top_countries():
    return NOT_AVAILABLE


def get_traffic_sources():
    return NOT_AVAILABLE


def get_dashboard_summary():
    return {
        "users": get_user_stats(),
        "chats": get_chat_stats(),
        "files": get_file_stats(),
        "errors": get_error_stats(),
        "system": get_system_stats(),
        "providers": get_provider_usage(),
        "returning_users_30d": get_returning_users_count(30),
        "top_countries": get_top_countries(),
        "traffic_sources": get_traffic_sources(),
    }
