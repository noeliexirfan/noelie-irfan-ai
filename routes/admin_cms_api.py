import os
import io
import json
import uuid
import zipfile
from datetime import datetime
from flask import Blueprint, request, jsonify, current_app, send_file
from werkzeug.utils import secure_filename
from extensions import db
from routes.admin_auth import admin_required, superadmin_required, current_admin
from models.db_models import (
    SiteSetting, Owner, FaqEntry, Announcement, MediaAsset, Testimonial,
    User, Chat, Message, UserSettings, File, ErrorLog, AuditLog, LoginLog, Notification,
)
from services import cms_service, log_service

admin_cms_api_bp = Blueprint("admin_cms_api", __name__, url_prefix="/admin/api")


# ============================================================
# CMS: general site settings
# ============================================================

@admin_cms_api_bp.route("/cms/settings")
@admin_required
def get_cms_settings():
    category = request.args.get("category")
    if category:
        return jsonify({"settings": cms_service.get_by_category(category)})
    return jsonify({"settings": cms_service.get_all()})


@admin_cms_api_bp.route("/cms/settings", methods=["PATCH"])
@admin_required
def update_cms_settings():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict) or not data:
        return jsonify({"error": "Provide a JSON object of key/value pairs to update"}), 400

    cms_service.set_many(data)
    log_service.log_audit(current_admin().id, "cms.update", "site_settings", None, str(list(data.keys())),
                            request.remote_addr)
    return jsonify({"settings": cms_service.get_all()})


@admin_cms_api_bp.route("/cms/faqs")
@admin_required
def list_faqs():
    faqs = FaqEntry.query.order_by(FaqEntry.sort_order.asc()).all()
    return jsonify({"faqs": [
        {"id": f.id, "question": f.question, "answer": f.answer,
         "sort_order": f.sort_order, "is_visible": f.is_visible}
        for f in faqs
    ]})


@admin_cms_api_bp.route("/cms/faqs", methods=["POST"])
@admin_required
def create_faq():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    answer = (data.get("answer") or "").strip()
    if not question or not answer:
        return jsonify({"error": "Both question and answer are required"}), 400
    max_order = db.session.query(db.func.max(FaqEntry.sort_order)).scalar() or 0
    faq = FaqEntry(question=question, answer=answer, sort_order=max_order + 1)
    db.session.add(faq)
    db.session.commit()
    log_service.log_audit(current_admin().id, "cms.faq.create", "faq", faq.id, question, request.remote_addr)
    return jsonify({"faq": {"id": faq.id, "question": faq.question, "answer": faq.answer}}), 201


@admin_cms_api_bp.route("/cms/faqs/<int:faq_id>", methods=["PATCH"])
@admin_required
def update_faq(faq_id):
    faq = db.session.get(FaqEntry, faq_id)
    if not faq:
        return jsonify({"error": "FAQ not found"}), 404
    data = request.get_json(silent=True) or {}
    if "question" in data:
        faq.question = data["question"].strip()
    if "answer" in data:
        faq.answer = data["answer"].strip()
    if "sort_order" in data:
        faq.sort_order = int(data["sort_order"])
    if "is_visible" in data:
        faq.is_visible = bool(data["is_visible"])
    db.session.commit()
    return jsonify({"success": True})


@admin_cms_api_bp.route("/cms/faqs/<int:faq_id>", methods=["DELETE"])
@admin_required
def delete_faq(faq_id):
    faq = db.session.get(FaqEntry, faq_id)
    if not faq:
        return jsonify({"error": "FAQ not found"}), 404
    db.session.delete(faq)
    db.session.commit()
    log_service.log_audit(current_admin().id, "cms.faq.delete", "faq", faq_id, None, request.remote_addr)
    return jsonify({"success": True})


@admin_cms_api_bp.route("/cms/announcements")
@admin_required
def list_announcements():
    items = Announcement.query.order_by(Announcement.created_at.desc()).all()
    return jsonify({"announcements": [
        {"id": a.id, "title": a.title, "body": a.body, "is_active": a.is_active,
         "is_maintenance_notice": a.is_maintenance_notice, "created_at": a.created_at.isoformat()}
        for a in items
    ]})


@admin_cms_api_bp.route("/cms/announcements", methods=["POST"])
@admin_required
def create_announcement():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "Title is required"}), 400
    a = Announcement(
        title=title,
        body=data.get("body", ""),
        is_active=bool(data.get("is_active", True)),
        is_maintenance_notice=bool(data.get("is_maintenance_notice", False)),
    )
    db.session.add(a)
    db.session.commit()
    log_service.log_audit(current_admin().id, "cms.announcement.create", "announcement", a.id, title,
                            request.remote_addr)
    return jsonify({"announcement": {"id": a.id, "title": a.title}}), 201


@admin_cms_api_bp.route("/cms/announcements/<int:ann_id>", methods=["PATCH"])
@admin_required
def update_announcement(ann_id):
    a = db.session.get(Announcement, ann_id)
    if not a:
        return jsonify({"error": "Announcement not found"}), 404
    data = request.get_json(silent=True) or {}
    if "title" in data:
        a.title = data["title"].strip()
    if "body" in data:
        a.body = data["body"]
    if "is_active" in data:
        a.is_active = bool(data["is_active"])
    if "is_maintenance_notice" in data:
        a.is_maintenance_notice = bool(data["is_maintenance_notice"])
    db.session.commit()
    return jsonify({"success": True})


@admin_cms_api_bp.route("/cms/announcements/<int:ann_id>", methods=["DELETE"])
@admin_required
def delete_announcement(ann_id):
    a = db.session.get(Announcement, ann_id)
    if not a:
        return jsonify({"error": "Announcement not found"}), 404
    db.session.delete(a)
    db.session.commit()
    return jsonify({"success": True})


# ============================================================
# Testimonials
# ============================================================

def _testimonial_to_dict(t):
    return {
        "id": t.id, "author_name": t.author_name, "author_title": t.author_title,
        "quote": t.quote, "avatar_path": t.avatar_path, "rating": t.rating,
        "sort_order": t.sort_order, "is_visible": t.is_visible,
    }


@admin_cms_api_bp.route("/testimonials")
@admin_required
def list_testimonials():
    items = Testimonial.query.order_by(Testimonial.sort_order.asc()).all()
    return jsonify({"testimonials": [_testimonial_to_dict(t) for t in items]})


@admin_cms_api_bp.route("/testimonials", methods=["POST"])
@admin_required
def create_testimonial():
    data = request.get_json(silent=True) or {}
    author_name = (data.get("author_name") or "").strip()
    quote = (data.get("quote") or "").strip()
    if not author_name or not quote:
        return jsonify({"error": "Author name and quote are required"}), 400
    max_order = db.session.query(db.func.max(Testimonial.sort_order)).scalar() or 0
    t = Testimonial(
        author_name=author_name,
        author_title=data.get("author_title", ""),
        quote=quote,
        rating=int(data.get("rating", 5)),
        sort_order=max_order + 1,
    )
    db.session.add(t)
    db.session.commit()
    log_service.log_audit(current_admin().id, "testimonial.create", "testimonial", t.id, author_name,
                            request.remote_addr)
    return jsonify({"testimonial": _testimonial_to_dict(t)}), 201


@admin_cms_api_bp.route("/testimonials/<int:testimonial_id>", methods=["PATCH"])
@admin_required
def update_testimonial(testimonial_id):
    t = db.session.get(Testimonial, testimonial_id)
    if not t:
        return jsonify({"error": "Testimonial not found"}), 404
    data = request.get_json(silent=True) or {}
    for field in ("author_name", "author_title", "quote"):
        if field in data:
            setattr(t, field, data[field])
    if "rating" in data:
        t.rating = int(data["rating"])
    if "is_visible" in data:
        t.is_visible = bool(data["is_visible"])
    if "sort_order" in data:
        t.sort_order = int(data["sort_order"])
    db.session.commit()
    log_service.log_audit(current_admin().id, "testimonial.update", "testimonial", t.id, str(data),
                            request.remote_addr)
    return jsonify({"testimonial": _testimonial_to_dict(t)})


@admin_cms_api_bp.route("/testimonials/<int:testimonial_id>", methods=["DELETE"])
@admin_required
def delete_testimonial(testimonial_id):
    t = db.session.get(Testimonial, testimonial_id)
    if not t:
        return jsonify({"error": "Testimonial not found"}), 404
    db.session.delete(t)
    db.session.commit()
    log_service.log_audit(current_admin().id, "testimonial.delete", "testimonial", testimonial_id, None,
                            request.remote_addr)
    return jsonify({"success": True})


@admin_cms_api_bp.route("/testimonials/<int:testimonial_id>/photo", methods=["POST"])
@admin_required
def upload_testimonial_photo(testimonial_id):
    t = db.session.get(Testimonial, testimonial_id)
    if not t:
        return jsonify({"error": "Testimonial not found"}), 404
    result, error = _save_media_file(request, media_type="testimonial_avatar")
    if error:
        return jsonify({"error": error}), 400
    t.avatar_path = result["url"]
    db.session.commit()
    return jsonify({"testimonial": _testimonial_to_dict(t)})


# ============================================================
# Owners management
# ============================================================

OWNER_SOCIAL_FIELDS = ("telegram", "whatsapp", "facebook", "instagram", "linkedin", "github")


def _owner_to_dict(o):
    d = {
        "id": o.id, "name": o.name, "role": o.role, "bio": o.bio,
        "photo_path": o.photo_path,
        "sort_order": o.sort_order, "is_visible": o.is_visible,
    }
    for field in OWNER_SOCIAL_FIELDS:
        d[field] = getattr(o, field)
    return d


@admin_cms_api_bp.route("/owners")
@admin_required
def list_owners():
    owners = Owner.query.order_by(Owner.sort_order.asc()).all()
    return jsonify({"owners": [_owner_to_dict(o) for o in owners]})


@admin_cms_api_bp.route("/owners", methods=["POST"])
@admin_required
def create_owner():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Name is required"}), 400
    max_order = db.session.query(db.func.max(Owner.sort_order)).scalar() or 0
    owner = Owner(
        name=name,
        role=data.get("role", ""),
        bio=data.get("bio", ""),
        sort_order=max_order + 1,
    )
    for field in OWNER_SOCIAL_FIELDS:
        if field in data:
            setattr(owner, field, data[field])
    db.session.add(owner)
    db.session.commit()
    log_service.log_audit(current_admin().id, "owner.create", "owner", owner.id, name, request.remote_addr)
    return jsonify({"owner": _owner_to_dict(owner)}), 201


@admin_cms_api_bp.route("/owners/<int:owner_id>", methods=["PATCH"])
@admin_required
def update_owner(owner_id):
    owner = db.session.get(Owner, owner_id)
    if not owner:
        return jsonify({"error": "Owner not found"}), 404
    data = request.get_json(silent=True) or {}
    for field in ("name", "role", "bio") + OWNER_SOCIAL_FIELDS:
        if field in data:
            setattr(owner, field, data[field])
    if "is_visible" in data:
        owner.is_visible = bool(data["is_visible"])
    if "sort_order" in data:
        owner.sort_order = int(data["sort_order"])
    db.session.commit()
    log_service.log_audit(current_admin().id, "owner.update", "owner", owner.id, str(data), request.remote_addr)
    return jsonify({"owner": _owner_to_dict(owner)})



@admin_cms_api_bp.route("/owners/<int:owner_id>", methods=["DELETE"])
@admin_required
def delete_owner(owner_id):
    owner = db.session.get(Owner, owner_id)
    if not owner:
        return jsonify({"error": "Owner not found"}), 404
    db.session.delete(owner)
    db.session.commit()
    log_service.log_audit(current_admin().id, "owner.delete", "owner", owner_id, owner.name, request.remote_addr)
    return jsonify({"success": True})


@admin_cms_api_bp.route("/owners/reorder", methods=["POST"])
@admin_required
def reorder_owners():
    data = request.get_json(silent=True) or {}
    order = data.get("order", [])  # list of owner IDs in desired order
    for index, owner_id in enumerate(order):
        owner = db.session.get(Owner, owner_id)
        if owner:
            owner.sort_order = index
    db.session.commit()
    return jsonify({"success": True})


@admin_cms_api_bp.route("/owners/<int:owner_id>/photo", methods=["POST"])
@admin_required
def upload_owner_photo(owner_id):
    owner = db.session.get(Owner, owner_id)
    if not owner:
        return jsonify({"error": "Owner not found"}), 404
    result, error = _save_media_file(request, media_type="owner_photo")
    if error:
        return jsonify({"error": error}), 400
    owner.photo_path = result["url"]
    db.session.commit()
    return jsonify({"owner": _owner_to_dict(owner)})


# ============================================================
# AI Settings
# ============================================================

AI_SETTINGS_KEYS = [
    ("ai_default_provider", "string"), ("ai_default_model", "string"),
    ("ai_temperature", "float"), ("ai_top_p", "float"), ("ai_max_tokens", "int"),
    ("ai_streaming_enabled", "bool"), ("ai_emotion_engine_enabled", "bool"),
    ("ai_max_conversation_messages", "int"),
    ("ai_openai_enabled", "bool"), ("ai_gemini_enabled", "bool"), ("ai_openrouter_enabled", "bool"),
    ("ai_system_prompt_extra", "string"),
]


@admin_cms_api_bp.route("/ai-settings")
@admin_required
def get_ai_settings():
    settings = {key: cms_service.get(key) for key, _ in AI_SETTINGS_KEYS}
    settings["openai_key_configured"] = bool(current_app.config.get("OPENAI_API_KEY"))
    settings["gemini_key_configured"] = bool(current_app.config.get("GEMINI_API_KEY"))
    settings["openrouter_key_configured"] = bool(current_app.config.get("OPENROUTER_API_KEY"))
    return jsonify({"settings": settings})


@admin_cms_api_bp.route("/ai-settings", methods=["PATCH"])
@admin_required
def update_ai_settings():
    data = request.get_json(silent=True) or {}
    valid_keys = {key for key, _ in AI_SETTINGS_KEYS}
    updates = {k: v for k, v in data.items() if k in valid_keys}
    if not updates:
        return jsonify({"error": "No valid AI setting keys provided"}), 400
    cms_service.set_many(updates, category="ai")
    log_service.log_audit(current_admin().id, "ai_settings.update", "site_settings", None,
                            str(list(updates.keys())), request.remote_addr)
    return jsonify({"settings": {key: cms_service.get(key) for key, _ in AI_SETTINGS_KEYS}})


@admin_cms_api_bp.route("/ai-settings/test-keys", methods=["POST"])
@admin_required
def test_api_keys():
    """
    Tests the CURRENTLY CONFIGURED (env var) API keys against the real
    provider APIs with a minimal, cheap call — this is how an admin finds out
    a key is invalid/expired/revoked before a user hits it mid-conversation.
    Does not accept or store new keys (see update_api_keys for why).
    """
    from services.ai_service import validate_api_key

    results = {}
    for provider, config_key in (
        ("openai", "OPENAI_API_KEY"),
        ("gemini", "GEMINI_API_KEY"),
        ("openrouter", "OPENROUTER_API_KEY"),
    ):
        api_key = current_app.config.get(config_key)
        if not api_key:
            results[provider] = {"configured": False, "valid": None, "message": "No API key configured."}
            continue
        is_valid, message = validate_api_key(provider, api_key)
        results[provider] = {"configured": True, "valid": is_valid, "message": message}

    log_service.log_audit(current_admin().id, "ai_settings.test_keys", "config", None, None, request.remote_addr)
    return jsonify({"results": results})


@admin_cms_api_bp.route("/ai-settings/api-keys", methods=["PATCH"])
@superadmin_required
def update_api_keys():
    """
    API keys are intentionally NOT stored in the SiteSetting table (which is
    plaintext and readable by anyone with DB access / the CMS export feature).
    Real key rotation for a deployed app has to go through environment
    variables so they stay out of the database and out of any exported
    settings/backups. This endpoint validates input and tells the admin
    exactly what to set instead of silently no-op'ing.
    """
    data = request.get_json(silent=True) or {}
    provided = {k: v for k, v in data.items() if k in ("openai_api_key", "gemini_api_key", "openrouter_api_key")}
    if not provided:
        return jsonify({"error": "No API key fields provided"}), 400

    env_var_map = {
        "openai_api_key": "OPENAI_API_KEY",
        "gemini_api_key": "GEMINI_API_KEY",
        "openrouter_api_key": "OPENROUTER_API_KEY",
    }
    instructions = [f"Set {env_var_map[k]} in your environment / Render dashboard and restart the app."
                    for k in provided]
    log_service.log_audit(current_admin().id, "ai_settings.api_key_change_requested", "config", None,
                            str(list(provided.keys())), request.remote_addr)
    return jsonify({
        "applied": False,
        "reason": "API keys are kept in environment variables only, never in the database, so they can't be "
                    "changed live from here.",
        "instructions": instructions,
    }), 200


# ============================================================
# Theme settings
# ============================================================

THEME_KEYS = [
    "theme_primary_color", "theme_secondary_color", "theme_accent_color",
    "theme_default_mode", "theme_font", "theme_glass_effects", "theme_animations",
]


@admin_cms_api_bp.route("/theme")
@admin_required
def get_theme_settings():
    return jsonify({"settings": {key: cms_service.get(key) for key in THEME_KEYS}})


@admin_cms_api_bp.route("/theme", methods=["PATCH"])
@admin_required
def update_theme_settings():
    data = request.get_json(silent=True) or {}
    updates = {k: v for k, v in data.items() if k in THEME_KEYS}
    if not updates:
        return jsonify({"error": "No valid theme keys provided"}), 400
    cms_service.set_many(updates, category="theme")
    log_service.log_audit(current_admin().id, "theme.update", "site_settings", None,
                            str(list(updates.keys())), request.remote_addr)
    return jsonify({"settings": {key: cms_service.get(key) for key in THEME_KEYS}})


# ============================================================
# Media Library
# ============================================================

def _save_media_file(req, media_type="image"):
    if "file" not in req.files:
        return None, "No file provided"
    file_storage = req.files["file"]
    if file_storage.filename == "":
        return None, "No file selected"

    original_name = secure_filename(file_storage.filename)
    ext = original_name.rsplit(".", 1)[-1].lower() if "." in original_name else ""
    if ext not in current_app.config["MEDIA_EXTENSIONS"]:
        allowed = ", ".join(sorted(current_app.config["MEDIA_EXTENSIONS"]))
        return None, f"File type not allowed. Allowed types: {allowed}"

    folder = current_app.config["MEDIA_FOLDER"]
    os.makedirs(folder, exist_ok=True)
    unique_name = f"{uuid.uuid4().hex}_{original_name}"
    stored_path = os.path.join(folder, unique_name)
    file_storage.save(stored_path)
    size_bytes = os.path.getsize(stored_path)

    asset = MediaAsset(
        filename=original_name,
        stored_path=stored_path,
        media_type=media_type,
        file_size_bytes=size_bytes,
        uploaded_by=current_admin().id,
    )
    db.session.add(asset)
    db.session.commit()

    url = f"/static/media/{unique_name}"
    return {"id": asset.id, "filename": original_name, "url": url, "media_type": media_type,
            "file_size_bytes": size_bytes}, None


@admin_cms_api_bp.route("/media")
@admin_required
def list_media():
    assets = MediaAsset.query.order_by(MediaAsset.created_at.desc()).all()
    return jsonify({"media": [
        {
            "id": a.id, "filename": a.filename, "media_type": a.media_type,
            "file_size_bytes": a.file_size_bytes,
            "url": f"/static/media/{os.path.basename(a.stored_path)}",
            "created_at": a.created_at.isoformat(),
        }
        for a in assets
    ]})


@admin_cms_api_bp.route("/media/upload", methods=["POST"])
@admin_required
def upload_media():
    media_type = request.form.get("media_type", "image")
    result, error = _save_media_file(request, media_type=media_type)
    if error:
        return jsonify({"error": error}), 400
    log_service.log_audit(current_admin().id, "media.upload", "media", result["id"], result["filename"],
                            request.remote_addr)
    return jsonify({"media": result}), 201


@admin_cms_api_bp.route("/media/<int:media_id>", methods=["PATCH"])
@admin_required
def rename_media(media_id):
    asset = db.session.get(MediaAsset, media_id)
    if not asset:
        return jsonify({"error": "Media not found"}), 404
    data = request.get_json(silent=True) or {}
    new_name = (data.get("filename") or "").strip()
    if not new_name:
        return jsonify({"error": "New filename is required"}), 400
    asset.filename = secure_filename(new_name)
    db.session.commit()
    return jsonify({"success": True})


@admin_cms_api_bp.route("/media/<int:media_id>/replace", methods=["POST"])
@admin_required
def replace_media(media_id):
    asset = db.session.get(MediaAsset, media_id)
    if not asset:
        return jsonify({"error": "Media not found"}), 404
    result, error = _save_media_file(request, media_type=asset.media_type)
    if error:
        return jsonify({"error": error}), 400
    old_path = asset.stored_path
    if os.path.exists(old_path):
        try:
            os.remove(old_path)
        except OSError:
            pass
    new_asset = db.session.get(MediaAsset, result["id"])
    asset.stored_path = new_asset.stored_path
    asset.file_size_bytes = new_asset.file_size_bytes
    db.session.delete(new_asset)
    db.session.commit()
    return jsonify({"media": {"id": asset.id, "url": f"/static/media/{os.path.basename(asset.stored_path)}"}})


@admin_cms_api_bp.route("/media/<int:media_id>", methods=["DELETE"])
@admin_required
def delete_media(media_id):
    asset = db.session.get(MediaAsset, media_id)
    if not asset:
        return jsonify({"error": "Media not found"}), 404
    if os.path.exists(asset.stored_path):
        try:
            os.remove(asset.stored_path)
        except OSError:
            pass
    db.session.delete(asset)
    db.session.commit()
    log_service.log_audit(current_admin().id, "media.delete", "media", media_id, asset.filename,
                            request.remote_addr)
    return jsonify({"success": True})


# ============================================================
# Logs
# ============================================================

@admin_cms_api_bp.route("/logs/errors")
@admin_required
def get_error_logs():
    page = request.args.get("page", 1, type=int)
    per_page = min(request.args.get("per_page", 25, type=int), 100)
    query = ErrorLog.query.order_by(ErrorLog.created_at.desc())
    total = query.count()
    rows = query.offset((page - 1) * per_page).limit(per_page).all()
    return jsonify({
        "logs": [
            {"id": l.id, "source": l.source, "message": l.message, "created_at": l.created_at.isoformat()}
            for l in rows
        ],
        "total": total, "page": page, "total_pages": max(1, (total + per_page - 1) // per_page),
    })


@admin_cms_api_bp.route("/logs/audit")
@admin_required
def get_audit_logs():
    page = request.args.get("page", 1, type=int)
    per_page = min(request.args.get("per_page", 25, type=int), 100)
    query = AuditLog.query.order_by(AuditLog.created_at.desc())
    total = query.count()
    rows = query.offset((page - 1) * per_page).limit(per_page).all()
    return jsonify({
        "logs": [
            {
                "id": l.id, "action": l.action, "target_type": l.target_type, "target_id": l.target_id,
                "details": l.details, "admin_username": l.admin.username if l.admin else "deleted user",
                "ip_address": l.ip_address, "created_at": l.created_at.isoformat(),
            }
            for l in rows
        ],
        "total": total, "page": page, "total_pages": max(1, (total + per_page - 1) // per_page),
    })


@admin_cms_api_bp.route("/logs/logins")
@admin_required
def get_login_logs():
    page = request.args.get("page", 1, type=int)
    per_page = min(request.args.get("per_page", 25, type=int), 100)
    query = LoginLog.query.order_by(LoginLog.created_at.desc())
    total = query.count()
    rows = query.offset((page - 1) * per_page).limit(per_page).all()
    return jsonify({
        "logs": [
            {
                "id": l.id, "username": l.user.username if l.user else "deleted user",
                "ip_address": l.ip_address, "device_type": l.device_type, "browser": l.browser,
                "success": l.success, "created_at": l.created_at.isoformat(),
            }
            for l in rows
        ],
        "total": total, "page": page, "total_pages": max(1, (total + per_page - 1) // per_page),
    })


# ============================================================
# Backup / Restore
# ============================================================

def _serialize_table(model, exclude_cols=None):
    exclude_cols = exclude_cols or set()
    rows = model.query.all()
    result = []
    for row in rows:
        item = {}
        for col in model.__table__.columns:
            if col.name in exclude_cols:
                continue
            value = getattr(row, col.name)
            if isinstance(value, datetime):
                value = value.isoformat()
            item[col.name] = value
        result.append(item)
    return result


@admin_cms_api_bp.route("/backup/export", methods=["POST"])
@superadmin_required
def export_backup():
    """
    Exports a JSON snapshot of every table into a zip file. Passwords are
    exported as their already-hashed form (never plaintext — there is no
    plaintext to export), so a leaked backup does not expose credentials
    in a directly usable way, but it should still be treated as sensitive
    and stored securely.
    """
    payload = {
        "exported_at": datetime.utcnow().isoformat(),
        "users": _serialize_table(User),
        "chats": _serialize_table(Chat),
        "messages": _serialize_table(Message),
        "settings": _serialize_table(UserSettings),
        "files": _serialize_table(File),
        "site_settings": _serialize_table(SiteSetting),
        "owners": _serialize_table(Owner),
        "faq_entries": _serialize_table(FaqEntry),
        "announcements": _serialize_table(Announcement),
        "testimonials": _serialize_table(Testimonial),
    }

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("backup.json", json.dumps(payload, indent=2))
    buffer.seek(0)

    backup_folder = current_app.config["BACKUP_FOLDER"]
    os.makedirs(backup_folder, exist_ok=True)
    filename = f"backup_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.zip"
    with open(os.path.join(backup_folder, filename), "wb") as f:
        f.write(buffer.getvalue())

    log_service.log_audit(current_admin().id, "backup.export", "database", None, filename, request.remote_addr)
    buffer.seek(0)
    return send_file(buffer, mimetype="application/zip", as_attachment=True, download_name=filename)


@admin_cms_api_bp.route("/backup/settings/export")
@admin_required
def export_settings_only():
    """Lighter-weight export: just CMS/site settings + owners + FAQs, not
    user/chat data — useful for moving branding/config between environments."""
    payload = {
        "exported_at": datetime.utcnow().isoformat(),
        "site_settings": _serialize_table(SiteSetting),
        "owners": _serialize_table(Owner),
        "faq_entries": _serialize_table(FaqEntry),
    }
    return jsonify(payload)


@admin_cms_api_bp.route("/backup/settings/import", methods=["POST"])
@superadmin_required
def import_settings():
    data = request.get_json(silent=True) or {}
    site_settings = data.get("site_settings", [])
    imported = 0
    for row in site_settings:
        key = row.get("key")
        if not key:
            continue
        cms_service.set_value(key, row.get("value"), row.get("value_type"), row.get("category"))
        imported += 1
    log_service.log_audit(current_admin().id, "backup.settings_import", "site_settings", None,
                            f"{imported} settings imported", request.remote_addr)
    return jsonify({"success": True, "imported": imported})


@admin_cms_api_bp.route("/backup/list")
@superadmin_required
def list_backups():
    folder = current_app.config["BACKUP_FOLDER"]
    if not os.path.isdir(folder):
        return jsonify({"backups": []})
    files = sorted(os.listdir(folder), reverse=True)
    return jsonify({"backups": [
        {"filename": f, "size_bytes": os.path.getsize(os.path.join(folder, f))}
        for f in files if f.endswith(".zip")
    ]})
