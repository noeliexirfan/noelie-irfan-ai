import functools
from datetime import datetime, timedelta
from flask import session, redirect, url_for, request, jsonify, current_app
from models.user import get_user_by_id


def _admin_session_expired():
    last_active = session.get("admin_last_active")
    if not last_active:
        return False
    timeout = current_app.config.get("ADMIN_SESSION_TIMEOUT_MINUTES", 60)
    try:
        last_active_dt = datetime.fromisoformat(last_active)
    except ValueError:
        return True
    return datetime.utcnow() - last_active_dt > timedelta(minutes=timeout)


def _touch_admin_session():
    session["admin_last_active"] = datetime.utcnow().isoformat()


def admin_required(view):
    """Requires a logged-in user with role admin or superadmin. Also enforces
    an admin-specific idle session timeout, separate from the regular (30-day)
    user session lifetime, since admin sessions are higher-value targets."""
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        user_id = session.get("user_id")
        if not user_id:
            if request.path.startswith("/admin/api/"):
                return jsonify({"error": "Authentication required"}), 401
            return redirect(url_for("auth.login", next=request.path))

        user = get_user_by_id(user_id)
        if not user or not user.is_admin() or user.status != "active":
            if request.path.startswith("/admin/api/"):
                return jsonify({"error": "Admin access required"}), 403
            return redirect(url_for("main.chat_home"))

        if _admin_session_expired():
            session.pop("admin_last_active", None)
            if request.path.startswith("/admin/api/"):
                return jsonify({"error": "Admin session expired, please log in again"}), 401
            return redirect(url_for("auth.login", next=request.path))

        _touch_admin_session()
        return view(*args, **kwargs)

    return wrapped


def superadmin_required(view):
    """Stricter than admin_required — for destructive/high-privilege actions
    like managing other admins, restoring backups, or changing security settings."""
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        user_id = session.get("user_id")
        user = get_user_by_id(user_id) if user_id else None
        if not user or not user.is_superadmin():
            if request.path.startswith("/admin/api/"):
                return jsonify({"error": "Superadmin access required"}), 403
            return redirect(url_for("admin.dashboard"))
        return view(*args, **kwargs)

    return wrapped


def current_admin():
    user_id = session.get("user_id")
    return get_user_by_id(user_id) if user_id else None
