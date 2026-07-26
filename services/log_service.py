"""
Centralized logging helpers. These write to the DB (ErrorLog / AuditLog / LoginLog
tables) so the admin panel can display them, in addition to whatever Flask's
default logger already does to stdout/stderr.
"""

import traceback as tb_module
from extensions import db
from models.db_models import ErrorLog, AuditLog, LoginLog, Notification


def log_error(source, message, exc=None):
    try:
        traceback_str = "".join(tb_module.format_exception(type(exc), exc, exc.__traceback__)) if exc else None
        entry = ErrorLog(source=source, message=str(message)[:5000], traceback=traceback_str)
        db.session.add(entry)
        db.session.commit()
        _notify("system_error", "System error", str(message)[:200])
    except Exception:
        # Logging must never itself crash the request.
        db.session.rollback()


def log_audit(admin_user_id, action, target_type=None, target_id=None, details=None, ip_address=None):
    try:
        entry = AuditLog(
            admin_user_id=admin_user_id,
            action=action,
            target_type=target_type,
            target_id=str(target_id) if target_id is not None else None,
            details=details,
            ip_address=ip_address,
        )
        db.session.add(entry)
        db.session.commit()
    except Exception:
        db.session.rollback()


def log_login(user_id, ip_address, user_agent, device_type, browser, success=True):
    try:
        entry = LoginLog(
            user_id=user_id,
            ip_address=ip_address,
            user_agent=(user_agent or "")[:500],
            device_type=device_type,
            browser=browser,
            success=success,
        )
        db.session.add(entry)
        db.session.commit()
    except Exception:
        db.session.rollback()


def _notify(notif_type, title, body=""):
    try:
        n = Notification(type=notif_type, title=title, body=body)
        db.session.add(n)
        db.session.commit()
    except Exception:
        db.session.rollback()


def notify_new_user(username):
    _notify("new_user", "New user signed up", username)


def notify_new_chat(username):
    _notify("new_chat", "New chat started", f"by {username}")


def notify_contact_form(name, email, message):
    _notify("contact_form", f"Contact form: {name}", f"{email}: {message[:200]}")
