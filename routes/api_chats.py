from flask import Blueprint, request, jsonify, session
from routes.auth import login_required
from models.chat import (
    create_chat,
    get_chat,
    get_user_chats,
    rename_chat,
    delete_chat,
    get_messages,
    update_chat_provider,
)
from models.settings import get_settings

api_chats_bp = Blueprint("api_chats", __name__, url_prefix="/api/chats")


def _chat_to_dict(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "provider": row["provider"],
        "model": row["model"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


@api_chats_bp.route("", methods=["GET"])
@login_required
def list_chats():
    search = request.args.get("q", "").strip() or None
    chats = get_user_chats(session["user_id"], search=search)
    return jsonify({"chats": [_chat_to_dict(c) for c in chats]})


@api_chats_bp.route("", methods=["POST"])
@login_required
def new_chat():
    from services.log_service import notify_new_chat

    data = request.get_json(silent=True) or {}
    user_settings = get_settings(session["user_id"])
    provider = data.get("provider") or user_settings["provider"]
    model = data.get("model") or user_settings["model"]
    chat_id = create_chat(session["user_id"], title="New Chat", provider=provider, model=model)
    chat = get_chat(chat_id, session["user_id"])
    notify_new_chat(session.get("username", "a user"))
    return jsonify({"chat": _chat_to_dict(chat)}), 201


@api_chats_bp.route("/<int:chat_id>", methods=["GET"])
@login_required
def get_chat_detail(chat_id):
    chat = get_chat(chat_id, session["user_id"])
    if chat is None:
        return jsonify({"error": "Chat not found"}), 404
    messages = get_messages(chat_id)
    return jsonify({
        "chat": _chat_to_dict(chat),
        "messages": [{"id": m["id"], "role": m["role"], "content": m["content"]} for m in messages],
    })


@api_chats_bp.route("/<int:chat_id>", methods=["PATCH"])
@login_required
def update_chat(chat_id):
    chat = get_chat(chat_id, session["user_id"])
    if chat is None:
        return jsonify({"error": "Chat not found"}), 404

    data = request.get_json(silent=True) or {}
    if "title" in data:
        title = data["title"].strip()
        if not title:
            return jsonify({"error": "Title cannot be empty"}), 400
        rename_chat(chat_id, session["user_id"], title)
    if "provider" in data or "model" in data:
        provider = data.get("provider", chat["provider"])
        model = data.get("model", chat["model"])
        update_chat_provider(chat_id, session["user_id"], provider, model)

    chat = get_chat(chat_id, session["user_id"])
    return jsonify({"chat": _chat_to_dict(chat)})


@api_chats_bp.route("/<int:chat_id>", methods=["DELETE"])
@login_required
def remove_chat(chat_id):
    chat = get_chat(chat_id, session["user_id"])
    if chat is None:
        return jsonify({"error": "Chat not found"}), 404
    delete_chat(chat_id, session["user_id"])
    return jsonify({"success": True})
