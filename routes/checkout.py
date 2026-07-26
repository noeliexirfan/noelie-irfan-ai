from flask import Blueprint, request, jsonify, session
from routes.auth import login_required
from services import subscription_service

checkout_bp = Blueprint("checkout", __name__, url_prefix="/api/checkout")


@checkout_bp.route("/plans")
@login_required
def list_available_plans():
    plans = subscription_service.list_plans(active_only=True)
    return jsonify({"plans": [
        {
            "id": p.id, "name": p.name, "slug": p.slug, "description": p.description,
            "price": p.price, "currency": p.currency, "billing_cycle": p.billing_cycle,
            "trial_days": p.trial_days, "features": (p.features or "").split("\n") if p.features else [],
        }
        for p in plans
    ]})


@checkout_bp.route("/payment-methods")
@login_required
def list_enabled_payment_methods():
    import json

    methods = subscription_service.list_payment_methods(enabled_only=True)
    return jsonify({"methods": [
        {"method_key": m.method_key, "display_name": m.display_name, "config": json.loads(m.config_json or "{}")}
        for m in methods
    ]})


@checkout_bp.route("", methods=["POST"])
@login_required
def create_checkout():
    """
    Creates a real, pending Invoice for the chosen plan/payment method. For a
    free plan (price == 0), the plan is activated immediately with no invoice
    needed. For a paid plan, the invoice sits as 'pending' until an admin
    marks it paid (see models.db_models.PaymentMethod's docstring for exactly
    what's automated vs. manual in this build).
    """
    data = request.get_json(silent=True) or {}
    plan_id = data.get("plan_id")
    payment_method = data.get("payment_method", "manual")

    plan = subscription_service.get_plan(plan_id)
    if not plan or not plan.is_active:
        return jsonify({"error": "Plan not found or not available"}), 404

    if plan.price <= 0:
        subscription_service.assign_plan(session["user_id"], plan_id, status="active")
        return jsonify({"success": True, "activated_immediately": True})

    methods = {m.method_key for m in subscription_service.list_payment_methods(enabled_only=True)}
    if payment_method not in methods:
        return jsonify({"error": "That payment method is not currently enabled"}), 400

    invoice = subscription_service.create_invoice(session["user_id"], plan_id, payment_method)
    return jsonify({
        "success": True,
        "activated_immediately": False,
        "invoice": {
            "id": invoice.id, "amount": invoice.amount, "currency": invoice.currency,
            "status": invoice.status, "payment_method": invoice.payment_method,
        },
        "message": "Your invoice has been created and is pending payment confirmation. "
                    "An admin will activate your plan once payment is received.",
    })
