from flask import Blueprint, request, jsonify
from extensions import db
from routes.admin_auth import admin_required, superadmin_required, current_admin
from models.db_models import ApiKey
from services import api_key_manager, log_service
from services.ai_service import validate_api_key

admin_apikeys_bp = Blueprint("admin_apikeys", __name__, url_prefix="/admin/api/keys")

SUPPORTED_PROVIDERS = [
    "openai", "gemini", "openrouter", "anthropic", "deepseek",
    "groq", "mistral", "xai", "perplexity",
]


def _key_to_dict(k):
    stats = api_key_manager.get_usage_stats(k)
    return {
        "id": k.id,
        "provider": k.provider,
        "label": k.label,
        "masked_key": k.masked_key(),
        "is_enabled": k.is_enabled,
        "priority": k.priority,
        "daily_limit": k.daily_limit,
        "monthly_limit": k.monthly_limit,
        "status": k.status,
        "last_used_at": k.last_used_at.isoformat() if k.last_used_at else None,
        "daily_used": stats["daily_used"],
        "monthly_used": stats["monthly_used"],
        "daily_remaining": stats["daily_remaining"],
        "monthly_remaining": stats["monthly_remaining"],
    }


@admin_apikeys_bp.route("")
@admin_required
def list_keys():
    provider = request.args.get("provider")
    keys = api_key_manager.list_keys(provider=provider)
    return jsonify({"keys": [_key_to_dict(k) for k in keys], "providers": SUPPORTED_PROVIDERS})


@admin_apikeys_bp.route("", methods=["POST"])
@admin_required
def create_key():
    data = request.get_json(silent=True) or {}
    provider = (data.get("provider") or "").lower()
    key_value = (data.get("key_value") or "").strip()

    if provider not in SUPPORTED_PROVIDERS:
        return jsonify({"error": f"Unknown provider: {provider}"}), 400
    if not key_value:
        return jsonify({"error": "API key value is required"}), 400

    key = api_key_manager.create_key(
        provider=provider,
        key_value=key_value,
        label=data.get("label", ""),
        priority=int(data.get("priority", 0)),
        daily_limit=int(data.get("daily_limit", 0)),
        monthly_limit=int(data.get("monthly_limit", 0)),
    )
    log_service.log_audit(current_admin().id, "apikey.create", "api_key", key.id, f"{provider}: {key.label}",
                            request.remote_addr)
    return jsonify({"key": _key_to_dict(key)}), 201


@admin_apikeys_bp.route("/<int:key_id>", methods=["PATCH"])
@admin_required
def update_key(key_id):
    data = request.get_json(silent=True) or {}
    fields = {}
    for f in ("label", "key_value", "is_enabled", "priority", "daily_limit", "monthly_limit"):
        if f in data:
            fields[f] = data[f]
    key = api_key_manager.update_key(key_id, **fields)
    if not key:
        return jsonify({"error": "Key not found"}), 404
    log_service.log_audit(current_admin().id, "apikey.update", "api_key", key_id, str(list(fields.keys())),
                            request.remote_addr)
    return jsonify({"key": _key_to_dict(key)})


@admin_apikeys_bp.route("/<int:key_id>", methods=["DELETE"])
@admin_required
def delete_key(key_id):
    ok = api_key_manager.delete_key(key_id)
    if not ok:
        return jsonify({"error": "Key not found"}), 404
    log_service.log_audit(current_admin().id, "apikey.delete", "api_key", key_id, None, request.remote_addr)
    return jsonify({"success": True})


@admin_apikeys_bp.route("/<int:key_id>/test", methods=["POST"])
@admin_required
def test_key(key_id):
    key = db.session.get(ApiKey, key_id)
    if not key:
        return jsonify({"error": "Key not found"}), 404
    is_valid, message = validate_api_key(key.provider, key.key_value)
    api_key_manager.mark_key_status(key, "ok" if is_valid else "invalid")
    return jsonify({"valid": is_valid, "message": message})


@admin_apikeys_bp.route("/<int:key_id>/reset-status", methods=["POST"])
@admin_required
def reset_key_status(key_id):
    """Manually clear a quota_exceeded/invalid flag — e.g. after topping up
    billing on the provider's side, before the automatic recheck cooldown expires."""
    key = db.session.get(ApiKey, key_id)
    if not key:
        return jsonify({"error": "Key not found"}), 404
    api_key_manager.mark_key_status(key, "unknown")
    return jsonify({"key": _key_to_dict(key)})
