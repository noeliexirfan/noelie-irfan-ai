import json
from flask import Blueprint, request, jsonify
from extensions import db
from routes.admin_auth import admin_required, superadmin_required, current_admin
from models.db_models import SubscriptionPlan, UserSubscription, Invoice, PaymentMethod, InviteCode, User
from services import subscription_service, log_service, cms_service

admin_billing_bp = Blueprint("admin_billing", __name__, url_prefix="/admin/api/billing")


def _plan_to_dict(p):
    return {
        "id": p.id, "name": p.name, "slug": p.slug, "description": p.description,
        "price": p.price, "currency": p.currency, "billing_cycle": p.billing_cycle,
        "trial_days": p.trial_days, "features": p.features,
        "chat_limit_daily": p.chat_limit_daily, "chat_limit_monthly": p.chat_limit_monthly,
        "upload_limit_monthly": p.upload_limit_monthly, "voice_limit_monthly": p.voice_limit_monthly,
        "image_limit_monthly": p.image_limit_monthly, "api_limit_monthly": p.api_limit_monthly,
        "storage_limit_mb": p.storage_limit_mb, "token_limit_monthly": p.token_limit_monthly,
        "priority_speed": p.priority_speed, "allowed_models": p.allowed_models,
        "is_active": p.is_active, "sort_order": p.sort_order,
    }


PLAN_FIELDS = [
    "name", "slug", "description", "price", "currency", "billing_cycle", "trial_days", "features",
    "chat_limit_daily", "chat_limit_monthly", "upload_limit_monthly", "voice_limit_monthly",
    "image_limit_monthly", "api_limit_monthly", "storage_limit_mb", "token_limit_monthly",
    "priority_speed", "allowed_models", "is_active", "sort_order",
]


@admin_billing_bp.route("/plans")
@admin_required
def list_plans():
    plans = subscription_service.list_plans()
    return jsonify({"plans": [_plan_to_dict(p) for p in plans]})


@admin_billing_bp.route("/plans", methods=["POST"])
@admin_required
def create_plan():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    slug = (data.get("slug") or "").strip().lower().replace(" ", "-")
    if not name or not slug:
        return jsonify({"error": "Name and slug are required"}), 400
    if SubscriptionPlan.query.filter_by(slug=slug).first():
        return jsonify({"error": "A plan with that slug already exists"}), 400

    fields = {k: data[k] for k in PLAN_FIELDS if k in data}
    fields["name"] = name
    fields["slug"] = slug
    plan = subscription_service.create_plan(**fields)
    log_service.log_audit(current_admin().id, "plan.create", "plan", plan.id, name, request.remote_addr)
    return jsonify({"plan": _plan_to_dict(plan)}), 201


@admin_billing_bp.route("/plans/<int:plan_id>", methods=["PATCH"])
@admin_required
def update_plan(plan_id):
    data = request.get_json(silent=True) or {}
    fields = {k: data[k] for k in PLAN_FIELDS if k in data}
    plan = subscription_service.update_plan(plan_id, **fields)
    if not plan:
        return jsonify({"error": "Plan not found"}), 404
    log_service.log_audit(current_admin().id, "plan.update", "plan", plan_id, str(list(fields.keys())),
                            request.remote_addr)
    return jsonify({"plan": _plan_to_dict(plan)})


@admin_billing_bp.route("/plans/<int:plan_id>", methods=["DELETE"])
@admin_required
def delete_plan(plan_id):
    ok = subscription_service.delete_plan(plan_id)
    if not ok:
        return jsonify({"error": "Plan not found"}), 404
    log_service.log_audit(current_admin().id, "plan.delete", "plan", plan_id, None, request.remote_addr)
    return jsonify({"success": True})


@admin_billing_bp.route("/invoices")
@admin_required
def list_invoices():
    status = request.args.get("status")
    query = Invoice.query
    if status:
        query = query.filter_by(status=status)
    invoices = query.order_by(Invoice.created_at.desc()).limit(200).all()
    return jsonify({"invoices": [
        {
            "id": i.id, "user_id": i.user_id, "username": i.user.username if i.user else "deleted user",
            "plan_name": i.plan.name if i.plan else "—", "amount": i.amount, "currency": i.currency,
            "payment_method": i.payment_method, "status": i.status, "reference": i.reference,
            "created_at": i.created_at.isoformat(), "paid_at": i.paid_at.isoformat() if i.paid_at else None,
        }
        for i in invoices
    ]})


@admin_billing_bp.route("/invoices/<int:invoice_id>/mark-paid", methods=["POST"])
@admin_required
def mark_invoice_paid(invoice_id):
    data = request.get_json(silent=True) or {}
    invoice = subscription_service.mark_invoice_paid(invoice_id, reference=data.get("reference", ""))
    if not invoice:
        return jsonify({"error": "Invoice not found"}), 404
    log_service.log_audit(current_admin().id, "invoice.mark_paid", "invoice", invoice_id, None, request.remote_addr)
    return jsonify({"success": True})


@admin_billing_bp.route("/subscriptions/assign", methods=["POST"])
@admin_required
def admin_assign_plan():
    """Admin manually grants a plan to a user without going through the
    invoice/payment flow — e.g. comping an account or fixing a support issue."""
    data = request.get_json(silent=True) or {}
    user_id = data.get("user_id")
    plan_id = data.get("plan_id")
    if not user_id or not plan_id:
        return jsonify({"error": "user_id and plan_id are required"}), 400
    if not db.session.get(User, user_id):
        return jsonify({"error": "User not found"}), 404
    if not subscription_service.get_plan(plan_id):
        return jsonify({"error": "Plan not found"}), 404

    sub = subscription_service.assign_plan(user_id, plan_id, status="active")
    log_service.log_audit(current_admin().id, "subscription.admin_assign", "user", user_id,
                            f"plan_id={plan_id}", request.remote_addr)
    return jsonify({"success": True, "subscription_id": sub.id})


@admin_billing_bp.route("/payment-methods")
@admin_required
def list_payment_methods():
    methods = subscription_service.list_payment_methods()
    return jsonify({"methods": [
        {
            "method_key": m.method_key, "display_name": m.display_name,
            "is_enabled": m.is_enabled, "sort_order": m.sort_order,
            "config": json.loads(m.config_json or "{}"),
        }
        for m in methods
    ]})


@admin_billing_bp.route("/payment-methods/<method_key>", methods=["PATCH"])
@admin_required
def update_payment_method(method_key):
    data = request.get_json(silent=True) or {}
    fields = {}
    if "is_enabled" in data:
        fields["is_enabled"] = bool(data["is_enabled"])
    if "config" in data:
        fields["config_json"] = json.dumps(data["config"])
    method = subscription_service.update_payment_method(method_key, **fields)
    if not method:
        return jsonify({"error": "Payment method not found"}), 404
    log_service.log_audit(current_admin().id, "payment_method.update", "payment_method", method_key,
                            str(list(fields.keys())), request.remote_addr)
    return jsonify({"success": True})


@admin_billing_bp.route("/membership")
@admin_required
def get_membership_settings():
    return jsonify({
        "membership_mode": cms_service.get("membership_mode", "login_required"),
        "invite_only_message": cms_service.get("invite_only_message", ""),
        "premium_only_message": cms_service.get("premium_only_message", ""),
    })


@admin_billing_bp.route("/membership", methods=["PATCH"])
@admin_required
def update_membership_settings():
    data = request.get_json(silent=True) or {}
    valid_modes = ("login_required", "premium_only", "invite_only")
    updates = {}
    if "membership_mode" in data:
        if data["membership_mode"] not in valid_modes:
            return jsonify({"error": f"membership_mode must be one of {valid_modes}"}), 400
        updates["membership_mode"] = data["membership_mode"]
    if "invite_only_message" in data:
        updates["invite_only_message"] = data["invite_only_message"]
    if "premium_only_message" in data:
        updates["premium_only_message"] = data["premium_only_message"]
    cms_service.set_many(updates)
    log_service.log_audit(current_admin().id, "membership.update", "site_settings", None,
                            str(updates), request.remote_addr)
    return jsonify({"success": True})


@admin_billing_bp.route("/invite-codes")
@admin_required
def list_invite_codes():
    codes = InviteCode.query.order_by(InviteCode.created_at.desc()).all()
    return jsonify({"codes": [
        {
            "id": c.id, "code": c.code, "max_uses": c.max_uses, "uses_count": c.uses_count,
            "is_active": c.is_active, "created_at": c.created_at.isoformat(),
        }
        for c in codes
    ]})


@admin_billing_bp.route("/invite-codes", methods=["POST"])
@admin_required
def create_invite_code():
    import secrets

    data = request.get_json(silent=True) or {}
    code = (data.get("code") or "").strip() or secrets.token_urlsafe(8)
    if InviteCode.query.filter_by(code=code).first():
        return jsonify({"error": "That code already exists"}), 400

    invite = InviteCode(code=code, max_uses=int(data.get("max_uses", 1)), created_by=current_admin().id)
    db.session.add(invite)
    db.session.commit()
    log_service.log_audit(current_admin().id, "invite.create", "invite_code", invite.id, code, request.remote_addr)
    return jsonify({"code": {"id": invite.id, "code": invite.code, "max_uses": invite.max_uses}}), 201


@admin_billing_bp.route("/invite-codes/<int:code_id>", methods=["DELETE"])
@admin_required
def delete_invite_code(code_id):
    code = db.session.get(InviteCode, code_id)
    if not code:
        return jsonify({"error": "Invite code not found"}), 404
    db.session.delete(code)
    db.session.commit()
    return jsonify({"success": True})
