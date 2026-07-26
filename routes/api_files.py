from flask import Blueprint, request, jsonify, session, current_app
import os
from routes.auth import login_required
from models.chat import get_chat
from models.file import save_file_record, get_file
from services.file_service import allowed_file, is_image, save_upload, extract_text
from models.settings import get_settings, update_settings
from services.ai_service import PROVIDER_MODELS

api_files_bp = Blueprint("api_files", __name__, url_prefix="/api")


@api_files_bp.route("/chats/<int:chat_id>/upload", methods=["POST"])
@login_required
def upload_file(chat_id):
    from services import usage_enforcement_service

    chat = get_chat(chat_id, session["user_id"])
    if chat is None:
        return jsonify({"error": "Chat not found"}), 404

    allowed, reason = usage_enforcement_service.check_upload_limit(session["user_id"])
    if not allowed:
        return jsonify({"error": reason}), 429

    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file_storage = request.files["file"]
    if file_storage.filename == "":
        return jsonify({"error": "No file selected"}), 400

    ok, ext = allowed_file(file_storage.filename)
    if not ok:
        allowed = ", ".join(sorted(current_app.config["ALLOWED_EXTENSIONS"]))
        return jsonify({"error": f"File type not allowed. Allowed types: {allowed}"}), 400

    stored_path, ext, original_name = save_upload(file_storage)
    file_size_bytes = os.path.getsize(stored_path)

    extracted_text = ""
    if not is_image(ext):
        extracted_text = extract_text(stored_path, ext)

    file_id = save_file_record(
        session["user_id"], chat_id, original_name, stored_path, ext, extracted_text,
        file_size_bytes=file_size_bytes,
    )

    rel_url = "/" + stored_path.split("static" + "/", 1)[-1]
    return jsonify({
        "file": {
            "id": file_id,
            "filename": original_name,
            "file_type": ext,
            "is_image": is_image(ext),
            "url": f"/static/uploads/{stored_path.split('/')[-1]}",
            "preview_text": extracted_text[:300] if extracted_text else "",
        }
    }), 201


@api_files_bp.route("/settings", methods=["GET"])
@login_required
def get_user_settings():
    s = get_settings(session["user_id"])
    return jsonify({
        "settings": {
            "provider": s["provider"],
            "model": s["model"],
            "temperature": s["temperature"],
            "max_tokens": s["max_tokens"],
            "theme": s["theme"],
        },
        "provider_models": PROVIDER_MODELS,
    })


@api_files_bp.route("/settings", methods=["PATCH"])
@login_required
def update_user_settings():
    data = request.get_json(silent=True) or {}
    s = update_settings(
        session["user_id"],
        provider=data.get("provider"),
        model=data.get("model"),
        temperature=data.get("temperature"),
        max_tokens=data.get("max_tokens"),
        theme=data.get("theme"),
    )
    return jsonify({
        "settings": {
            "provider": s["provider"],
            "model": s["model"],
            "temperature": s["temperature"],
            "max_tokens": s["max_tokens"],
            "theme": s["theme"],
        }
    })
