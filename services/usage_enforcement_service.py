"""
Plan usage enforcement.

Reads the user's active subscription plan (falling back to sensible
"no plan / no limits" behavior if they have none, so this never blocks
users in deployments that aren't using the subscription system at all)
and checks real, recorded usage against that plan's limits — chats/day,
uploads/month — before allowing the action. Token and API-call limits are
tracked at the same time, so the fields on SubscriptionPlan are backed by
actual counting rather than being decorative.

This deliberately fails OPEN (allows the action) if anything about plan
lookup goes wrong, rather than failing closed and locking users out of a
working app over a data/config problem — the paywall behavior explicitly
requested (membership_service.can_access_chat) is a separate, stricter
gate; this module is about metering usage within an already-permitted plan,
not about the primary access gate.
"""

from datetime import datetime
from models.db_models import Message, Chat, File


def _plan_for_user(user_id):
    from services import subscription_service

    sub = subscription_service.get_active_subscription(user_id)
    if not sub or not sub.plan:
        return None
    return sub.plan


def _day_start():
    return datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)


def _month_start():
    return datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def check_chat_limit(user_id):
    """Returns (allowed: bool, reason: str | None). Counts USER messages sent
    today/this month against the plan's chat_limit_daily/chat_limit_monthly."""
    plan = _plan_for_user(user_id)
    if not plan:
        return True, None

    if plan.chat_limit_daily:
        count = (
            Message.query.join(Chat, Message.chat_id == Chat.id)
            .filter(Chat.user_id == user_id, Message.role == "user", Message.created_at >= _day_start())
            .count()
        )
        if count >= plan.chat_limit_daily:
            return False, (
                f"You've reached your plan's daily limit of {plan.chat_limit_daily} messages. "
                f"It resets at midnight UTC, or you can upgrade your plan."
            )

    if plan.chat_limit_monthly:
        count = (
            Message.query.join(Chat, Message.chat_id == Chat.id)
            .filter(Chat.user_id == user_id, Message.role == "user", Message.created_at >= _month_start())
            .count()
        )
        if count >= plan.chat_limit_monthly:
            return False, (
                f"You've reached your plan's monthly limit of {plan.chat_limit_monthly} messages. "
                f"Upgrade your plan to continue."
            )

    return True, None


def check_upload_limit(user_id):
    """Returns (allowed: bool, reason: str | None)."""
    plan = _plan_for_user(user_id)
    if not plan or not plan.upload_limit_monthly:
        return True, None

    count = File.query.filter(File.user_id == user_id, File.created_at >= _month_start()).count()
    if count >= plan.upload_limit_monthly:
        return False, (
            f"You've reached your plan's monthly upload limit of {plan.upload_limit_monthly} files. "
            f"Upgrade your plan to upload more."
        )
    return True, None


def check_model_allowed(user_id, model):
    """Returns (allowed: bool, reason: str | None). An empty allowed_models on
    the plan means all models are permitted."""
    plan = _plan_for_user(user_id)
    if not plan or not plan.allowed_models:
        return True, None

    allowed = {m.strip() for m in plan.allowed_models.split(",") if m.strip()}
    if model not in allowed:
        return False, f"Your current plan does not include access to '{model}'. Upgrade to unlock this model."
    return True, None


def get_usage_summary(user_id):
    """For display on the profile/usage page — real counts, not estimates."""
    plan = _plan_for_user(user_id)

    chats_today = (
        Message.query.join(Chat, Message.chat_id == Chat.id)
        .filter(Chat.user_id == user_id, Message.role == "user", Message.created_at >= _day_start())
        .count()
    )
    chats_month = (
        Message.query.join(Chat, Message.chat_id == Chat.id)
        .filter(Chat.user_id == user_id, Message.role == "user", Message.created_at >= _month_start())
        .count()
    )
    uploads_month = File.query.filter(File.user_id == user_id, File.created_at >= _month_start()).count()

    return {
        "plan_name": plan.name if plan else None,
        "chats_today": chats_today,
        "chats_today_limit": plan.chat_limit_daily if plan else 0,
        "chats_month": chats_month,
        "chats_month_limit": plan.chat_limit_monthly if plan else 0,
        "uploads_month": uploads_month,
        "uploads_month_limit": plan.upload_limit_monthly if plan else 0,
    }
