from flask import Blueprint, request, jsonify, session, current_app
from werkzeug.security import generate_password_hash
from extensions import db
from routes.admin_auth import admin_required, superadmin_required, current_admin
from models.db_models import User, Chat, Message, Notification
from services import analytics_service, log_service

admin_api_bp = Blueprint("admin_api", __name__, url_prefix="/admin/api")


# ============================================================
# Dashboard / analytics
# ============================================================

@admin_api_bp.route("/dashboard/summary")
@admin_required
def dashboard_summary():
    return jsonify(analytics_service.get_dashboard_summary())


@admin_api_bp.route("/dashboard/signups")
@admin_required
def dashboard_signups():
    days = request.args.get("days", 14, type=int)
    return jsonify({"series": analytics_service.get_signup_timeseries(days=min(days, 90))})


@admin_api_bp.route("/dashboard/hourly-requests")
@admin_required
def dashboard_hourly_requests():
    hours = request.args.get("hours", 24, type=int)
    return jsonify({"series": analytics_service.get_hourly_requests(hours=min(hours, 168))})


@admin_api_bp.route("/dashboard/devices")
@admin_required
def dashboard_devices():
    return jsonify(analytics_service.get_device_browser_breakdown())


@admin_api_bp.route("/notifications")
@admin_required
def list_notifications():
    limit = request.args.get("limit", 20, type=int)
    rows = Notification.query.order_by(Notification.created_at.desc()).limit(min(limit, 100)).all()
    unread_count = Notification.query.filter_by(is_read=False).count()
    return jsonify({
        "notifications": [
            {"id": n.id, "type": n.type, "title": n.title, "body": n.body,
             "is_read": n.is_read, "created_at": n.created_at.isoformat()}
            for n in rows
        ],
        "unread_count": unread_count,
    })


@admin_api_bp.route("/notifications/<int:notif_id>/read", methods=["POST"])
@admin_required
def mark_notification_read(notif_id):
    n = db.session.get(Notification, notif_id)
    if n:
        n.is_read = True
        db.session.commit()
    return jsonify({"success": True})


# ============================================================
# User management
# ============================================================

def _user_to_dict(u):
    return {
        "id": u.id,
        "username": u.username,
        "email": u.email,
        "full_name": u.full_name,
        "role": u.role,
        "status": u.status,
        "is_online": u.is_online,
        "created_at": u.created_at.isoformat() if u.created_at else None,
        "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
        "last_seen_at": u.last_seen_at.isoformat() if u.last_seen_at else None,
        "chat_count": u.chats.count(),
    }


@admin_api_bp.route("/users")
@admin_required
def list_users():
    q = request.args.get("q", "").strip()
    role = request.args.get("role", "").strip()
    status = request.args.get("status", "").strip()
    page = request.args.get("page", 1, type=int)
    per_page = min(request.args.get("per_page", 25, type=int), 100)

    query = User.query
    if q:
        like = f"%{q}%"
        query = query.filter(db.or_(User.username.ilike(like), User.email.ilike(like), User.full_name.ilike(like)))
    if role:
        query = query.filter(User.role == role)
    if status:
        query = query.filter(User.status == status)

    total = query.count()
    users = query.order_by(User.created_at.desc()).offset((page - 1) * per_page).limit(per_page).all()

    return jsonify({
        "users": [_user_to_dict(u) for u in users],
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": max(1, (total + per_page - 1) // per_page),
    })


@admin_api_bp.route("/users/<int:user_id>")
@admin_required
def get_user_detail(user_id):
    u = db.session.get(User, user_id)
    if not u:
        return jsonify({"error": "User not found"}), 404
    detail = _user_to_dict(u)
    detail["login_logs"] = [
        {
            "ip_address": l.ip_address, "device_type": l.device_type, "browser": l.browser,
            "success": l.success, "created_at": l.created_at.isoformat(),
        }
        for l in u.login_logs.order_by(db.desc("created_at")).limit(20).all()
    ]
    detail["chats"] = [
        {"id": c.id, "title": c.title, "provider": c.provider, "updated_at": c.updated_at.isoformat()}
        for c in u.chats.order_by(db.desc("updated_at")).limit(20).all()
    ]
    return jsonify({"user": detail})


def _guard_self_or_last_superadmin(target_user, new_role=None, new_status=None):
    """Prevent an admin from locking themselves out or removing the last superadmin."""
    acting_admin = current_admin()
    if new_status and new_status != "active" and target_user.id == acting_admin.id:
        return "You cannot disable or ban your own account."
    if new_role and new_role != "superadmin" and target_user.role == "superadmin":
        remaining = User.query.filter(User.role == "superadmin", User.id != target_user.id).count()
        if remaining == 0:
            return "Cannot change the role of the last remaining superadmin."
    return None


@admin_api_bp.route("/users/<int:user_id>", methods=["PATCH"])
@admin_required
def update_user(user_id):
    u = db.session.get(User, user_id)
    if not u:
        return jsonify({"error": "User not found"}), 404

    data = request.get_json(silent=True) or {}
    acting_admin = current_admin()

    if "role" in data:
        if not acting_admin.is_superadmin():
            return jsonify({"error": "Only superadmins can change user roles"}), 403
        error = _guard_self_or_last_superadmin(u, new_role=data["role"])
        if error:
            return jsonify({"error": error}), 400
        u.role = data["role"]

    if "status" in data:
        error = _guard_self_or_last_superadmin(u, new_status=data["status"])
        if error:
            return jsonify({"error": error}), 400
        u.status = data["status"]

    if "full_name" in data:
        u.full_name = data["full_name"]

    db.session.commit()
    log_service.log_audit(acting_admin.id, "user.update", "user", u.id, str(data), request.remote_addr)
    return jsonify({"user": _user_to_dict(u)})


@admin_api_bp.route("/users/<int:user_id>/reset-password", methods=["POST"])
@admin_required
def reset_user_password(user_id):
    u = db.session.get(User, user_id)
    if not u:
        return jsonify({"error": "User not found"}), 404

    data = request.get_json(silent=True) or {}
    new_password = data.get("new_password", "")
    if len(new_password) < 8:
        return jsonify({"error": "Password must be at least 8 characters"}), 400

    u.password_hash = generate_password_hash(new_password)
    db.session.commit()
    log_service.log_audit(current_admin().id, "user.reset_password", "user", u.id, None, request.remote_addr)
    return jsonify({"success": True})


@admin_api_bp.route("/account", methods=["PATCH"])
@admin_required
def update_own_admin_account():
    """
    Lets the currently logged-in admin change THEIR OWN email and/or
    password — this is how the initial bootstrap admin (see
    services/bootstrap.py / INITIAL_ADMIN_EMAIL+PASSWORD) moves off those
    initial credentials without a superadmin having to edit them via the
    user-management endpoints. Requires the current password to make the
    change, same as a normal account-security flow, so a hijacked session
    alone can't silently take over the account's recovery email.
    """
    from werkzeug.security import check_password_hash
    from models.user import get_user_by_email, EMAIL_RE

    admin = current_admin()
    data = request.get_json(silent=True) or {}

    current_password = data.get("current_password", "")
    if not current_password or not check_password_hash(admin.password_hash, current_password):
        return jsonify({"error": "Current password is incorrect."}), 400

    new_email = data.get("new_email", "").strip().lower()
    new_password = data.get("new_password", "")

    if not new_email and not new_password:
        return jsonify({"error": "Provide a new email and/or a new password to change."}), 400

    if new_email:
        if not EMAIL_RE.match(new_email):
            return jsonify({"error": "Please enter a valid email address."}), 400
        existing = get_user_by_email(new_email)
        if existing and existing.id != admin.id:
            return jsonify({"error": "That email is already in use by another account."}), 400
        admin.email = new_email

    if new_password:
        if len(new_password) < 8:
            return jsonify({"error": "New password must be at least 8 characters."}), 400
        admin.password_hash = generate_password_hash(new_password)

    db.session.commit()
    log_service.log_audit(
        admin.id, "admin.self_update_account", "user", admin.id,
        "email changed" if new_email else "" + (" password changed" if new_password else ""),
        request.remote_addr,
    )
    return jsonify({"success": True, "email": admin.email})


@admin_api_bp.route("/users/<int:user_id>", methods=["DELETE"])
@superadmin_required
def delete_user(user_id):
    u = db.session.get(User, user_id)
    if not u:
        return jsonify({"error": "User not found"}), 404
    if u.id == current_admin().id:
        return jsonify({"error": "You cannot delete your own account"}), 400

    username = u.username
    db.session.delete(u)
    db.session.commit()
    log_service.log_audit(current_admin().id, "user.delete", "user", user_id, username, request.remote_addr)
    return jsonify({"success": True})


@admin_api_bp.route("/roles")
@admin_required
def list_roles():
    """
    There are three fixed roles (user, admin, superadmin) rather than a
    freeform role table — this endpoint gives the admin panel a real view
    of who holds each one and what it grants, without pretending there's a
    more complex RBAC system than what this app actually implements.
    """
    from sqlalchemy import func

    counts = dict(db.session.query(User.role, func.count(User.id)).group_by(User.role).all())
    role_info = [
        {
            "role": "user",
            "label": "User",
            "description": "Standard account. Can chat, manage their own settings and chat history.",
            "count": counts.get("user", 0),
        },
        {
            "role": "admin",
            "label": "Admin",
            "description": "Everything a user can do, plus the admin panel: manage users and chats, "
                            "edit CMS/theme/AI settings, view logs and analytics.",
            "count": counts.get("admin", 0),
        },
        {
            "role": "superadmin",
            "label": "Superadmin",
            "description": "Everything an admin can do, plus destructive/high-privilege actions: "
                            "deleting user accounts, changing other users' roles, and database backup/restore.",
            "count": counts.get("superadmin", 0),
        },
    ]
    return jsonify({"roles": role_info})


@admin_api_bp.route("/environment")
@superadmin_required
def view_environment():
    """
    Read-only view of the app's active configuration. Deliberately NOT an
    editor: writing real environment variables from a web request would let
    anyone who compromises an admin session inject arbitrary config into the
    running process (including things like SECRET_KEY or DATABASE_URL), and
    most hosts (including Render) don't expose an API for this without their
    own separate credentials anyway. Secrets are shown as "configured" /
    "not configured" only — never their actual values.
    """
    def mask(value):
        return "configured" if value else "not configured"

    return jsonify({
        "environment": {
            "FLASK_ENV": current_app.config.get("DEBUG") and "development" or "production",
            "SECRET_KEY": mask(current_app.config.get("SECRET_KEY")),
            "DATABASE_URL": mask(
                current_app.config.get("SQLALCHEMY_DATABASE_URI", "").startswith("postgresql://") and "x" or ""
            ) if current_app.config.get("SQLALCHEMY_DATABASE_URI", "").startswith("postgresql://") else "sqlite (local file)",
            "OPENAI_API_KEY": mask(current_app.config.get("OPENAI_API_KEY")),
            "GEMINI_API_KEY": mask(current_app.config.get("GEMINI_API_KEY")),
            "OPENROUTER_API_KEY": mask(current_app.config.get("OPENROUTER_API_KEY")),
            "DEFAULT_PROVIDER": current_app.config.get("DEFAULT_PROVIDER"),
            "DEFAULT_MODEL": current_app.config.get("DEFAULT_MODEL"),
            "ADMIN_SESSION_TIMEOUT_MINUTES": current_app.config.get("ADMIN_SESSION_TIMEOUT_MINUTES"),
            "MAX_CONTENT_LENGTH_MB": current_app.config.get("MAX_CONTENT_LENGTH", 0) // (1024 * 1024),
        },
        "note": "This is a read-only view. Environment variables must be changed in your hosting "
                "provider's dashboard (e.g. Render's Environment tab) and require a restart to take effect — "
                "editing them from here isn't offered, since that would mean this endpoint could inject "
                "arbitrary configuration into the running app.",
    })


@admin_api_bp.route("/database/stats")
@admin_required
def database_stats():
    """Real row counts per table and a live connectivity/integrity check —
    not simulated numbers."""
    from models.db_models import (
        SiteSetting, Owner, FaqEntry, Announcement, MediaAsset, Testimonial,
        UserSettings, File, ErrorLog, AuditLog, LoginLog,
    )

    tables = {
        "users": User, "chats": Chat, "messages": Message, "settings": UserSettings,
        "files": File, "site_settings": SiteSetting, "owners": Owner, "faq_entries": FaqEntry,
        "announcements": Announcement, "media_assets": MediaAsset, "testimonials": Testimonial,
        "error_logs": ErrorLog, "audit_logs": AuditLog, "login_logs": LoginLog,
    }
    counts = {name: model.query.count() for name, model in tables.items()}

    dialect = db.engine.dialect.name
    connection_ok = True
    try:
        db.session.execute(db.text("SELECT 1"))
    except Exception:
        connection_ok = False

    return jsonify({
        "dialect": dialect,
        "connection_ok": connection_ok,
        "table_counts": counts,
        "total_rows": sum(counts.values()),
    })


@admin_api_bp.route("/users/export")
@admin_required
def export_users():
    users = User.query.order_by(User.created_at.asc()).all()
    rows = [_user_to_dict(u) for u in users]
    log_service.log_audit(current_admin().id, "user.export", "user", None, f"{len(rows)} users", request.remote_addr)
    return jsonify({"users": rows})


# ============================================================
# Chat management
# ============================================================

@admin_api_bp.route("/chats")
@admin_required
def list_all_chats():
    q = request.args.get("q", "").strip()
    flagged_only = request.args.get("flagged", "").lower() == "true"
    page = request.args.get("page", 1, type=int)
    per_page = min(request.args.get("per_page", 25, type=int), 100)

    query = Chat.query.join(User, Chat.user_id == User.id)
    if q:
        like = f"%{q}%"
        query = query.filter(db.or_(Chat.title.ilike(like), User.username.ilike(like)))
    if flagged_only:
        query = query.filter(Chat.is_flagged.is_(True))

    total = query.count()
    chats = query.order_by(Chat.updated_at.desc()).offset((page - 1) * per_page).limit(per_page).all()

    return jsonify({
        "chats": [
            {
                "id": c.id, "title": c.title, "provider": c.provider, "model": c.model,
                "is_pinned": c.is_pinned, "is_flagged": c.is_flagged,
                "username": c.user.username, "user_id": c.user_id,
                "message_count": c.messages.count(),
                "updated_at": c.updated_at.isoformat(),
            }
            for c in chats
        ],
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": max(1, (total + per_page - 1) // per_page),
    })


@admin_api_bp.route("/chats/<int:chat_id>")
@admin_required
def get_admin_chat_detail(chat_id):
    c = db.session.get(Chat, chat_id)
    if not c:
        return jsonify({"error": "Chat not found"}), 404
    messages = c.messages.order_by(Message.id.asc()).all()
    return jsonify({
        "chat": {
            "id": c.id, "title": c.title, "provider": c.provider, "model": c.model,
            "username": c.user.username, "is_pinned": c.is_pinned, "is_flagged": c.is_flagged,
        },
        "messages": [{"id": m.id, "role": m.role, "content": m.content} for m in messages],
    })


@admin_api_bp.route("/chats/<int:chat_id>", methods=["PATCH"])
@admin_required
def update_admin_chat(chat_id):
    c = db.session.get(Chat, chat_id)
    if not c:
        return jsonify({"error": "Chat not found"}), 404
    data = request.get_json(silent=True) or {}
    if "is_pinned" in data:
        c.is_pinned = bool(data["is_pinned"])
    if "is_flagged" in data:
        c.is_flagged = bool(data["is_flagged"])
        c.flagged_reason = data.get("flagged_reason", c.flagged_reason)
    db.session.commit()
    return jsonify({"success": True})


@admin_api_bp.route("/chats/<int:chat_id>", methods=["DELETE"])
@admin_required
def delete_admin_chat(chat_id):
    c = db.session.get(Chat, chat_id)
    if not c:
        return jsonify({"error": "Chat not found"}), 404
    db.session.delete(c)
    db.session.commit()
    log_service.log_audit(current_admin().id, "chat.delete", "chat", chat_id, c.title, request.remote_addr)
    return jsonify({"success": True})


@admin_api_bp.route("/chats/<int:chat_id>/messages/<int:message_id>", methods=["DELETE"])
@admin_required
def delete_admin_message(chat_id, message_id):
    m = Message.query.filter_by(id=message_id, chat_id=chat_id).first()
    if not m:
        return jsonify({"error": "Message not found"}), 404
    db.session.delete(m)
    db.session.commit()
    log_service.log_audit(current_admin().id, "message.delete", "message", message_id, None, request.remote_addr)
    return jsonify({"success": True})


@admin_api_bp.route("/chats/<int:chat_id>/export")
@admin_required
def export_chat(chat_id):
    c = db.session.get(Chat, chat_id)
    if not c:
        return jsonify({"error": "Chat not found"}), 404
    messages = c.messages.order_by(Message.id.asc()).all()
    return jsonify({
        "chat": {"id": c.id, "title": c.title, "provider": c.provider, "model": c.model},
        "messages": [{"role": m.role, "content": m.content, "created_at": m.created_at.isoformat()} for m in messages],
    })
