"""
Subscription/billing service.

Handles plan CRUD, assigning a plan to a user, and invoice lifecycle. No real
payment processing happens here — see models.db_models.PaymentMethod's
docstring for exactly what is and isn't automated. This module gives you a
fully working "create invoice -> admin confirms paid -> user's subscription
activates" flow, which is the real, functional core that any payment gateway
integration would plug into.
"""

from datetime import datetime, timedelta
from extensions import db
from models.db_models import SubscriptionPlan, UserSubscription, Invoice, PaymentMethod


def list_plans(active_only=False):
    query = SubscriptionPlan.query
    if active_only:
        query = query.filter_by(is_active=True)
    return query.order_by(SubscriptionPlan.sort_order.asc()).all()


def get_plan(plan_id):
    return db.session.get(SubscriptionPlan, plan_id)


def create_plan(**fields):
    plan = SubscriptionPlan(**fields)
    db.session.add(plan)
    db.session.commit()
    return plan


def update_plan(plan_id, **fields):
    plan = db.session.get(SubscriptionPlan, plan_id)
    if not plan:
        return None
    for key, value in fields.items():
        if hasattr(plan, key):
            setattr(plan, key, value)
    db.session.commit()
    return plan


def delete_plan(plan_id):
    plan = db.session.get(SubscriptionPlan, plan_id)
    if plan:
        db.session.delete(plan)
        db.session.commit()
        return True
    return False


def get_active_subscription(user_id):
    return (
        UserSubscription.query.filter_by(user_id=user_id)
        .filter(UserSubscription.status.in_(["active", "trialing"]))
        .order_by(UserSubscription.started_at.desc())
        .first()
    )


def _period_end(billing_cycle, start):
    if billing_cycle == "yearly":
        return start + timedelta(days=365)
    if billing_cycle == "lifetime":
        return None
    return start + timedelta(days=30)


def assign_plan(user_id, plan_id, status="active"):
    """Directly assigns a plan to a user (used after a payment is confirmed,
    or by an admin granting access manually). Cancels any existing active
    subscription first."""
    existing = get_active_subscription(user_id)
    if existing:
        existing.status = "canceled"
        existing.canceled_at = datetime.utcnow()

    plan = get_plan(plan_id)
    now = datetime.utcnow()
    sub = UserSubscription(
        user_id=user_id,
        plan_id=plan_id,
        status=status,
        started_at=now,
        trial_ends_at=now + timedelta(days=plan.trial_days) if plan and plan.trial_days else None,
        current_period_end=_period_end(plan.billing_cycle if plan else "monthly", now),
    )
    db.session.add(sub)
    db.session.commit()
    return sub


def create_invoice(user_id, plan_id, payment_method, notes=""):
    plan = get_plan(plan_id)
    if not plan:
        return None
    invoice = Invoice(
        user_id=user_id,
        plan_id=plan_id,
        amount=plan.price,
        currency=plan.currency,
        payment_method=payment_method,
        status="pending",
        notes=notes,
    )
    db.session.add(invoice)
    db.session.commit()
    return invoice


def mark_invoice_paid(invoice_id, reference=""):
    invoice = db.session.get(Invoice, invoice_id)
    if not invoice:
        return None
    invoice.status = "paid"
    invoice.paid_at = datetime.utcnow()
    if reference:
        invoice.reference = reference
    db.session.commit()
    assign_plan(invoice.user_id, invoice.plan_id, status="active")
    return invoice


def get_user_invoices(user_id):
    return Invoice.query.filter_by(user_id=user_id).order_by(Invoice.created_at.desc()).all()


def list_payment_methods(enabled_only=False):
    query = PaymentMethod.query
    if enabled_only:
        query = query.filter_by(is_enabled=True)
    return query.order_by(PaymentMethod.sort_order.asc()).all()


def update_payment_method(method_key, **fields):
    method = PaymentMethod.query.filter_by(method_key=method_key).first()
    if not method:
        return None
    for key, value in fields.items():
        if hasattr(method, key):
            setattr(method, key, value)
    db.session.commit()
    return method
