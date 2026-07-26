"""
Membership gating.

Reads the 'membership_mode' CMS setting and decides whether a given user
may access chat. Modes:
- "login_required" (default): any logged-in user can chat. Matches this
  app's original behavior.
- "premium_only": user must have an active (or trialing) paid subscription
  — i.e. a plan with price > 0 — checked via subscription_service.
- "invite_only": affects SIGNUP, not chat access directly — see
  routes/auth.py's use of is_invite_required(). Once signed up, a user
  behaves like login_required.

Free plans (price == 0) always count as "not premium" for premium_only
gating purposes — the point of premium_only is to require a PAID plan.
"""

from services import cms_service


def get_membership_mode():
    return cms_service.get("membership_mode", "login_required") or "login_required"


def is_invite_required():
    return get_membership_mode() == "invite_only"


def user_has_premium_access(user_id):
    from services import subscription_service

    sub = subscription_service.get_active_subscription(user_id)
    if not sub or not sub.plan:
        return False
    return sub.plan.price > 0


def can_access_chat(user_id):
    """Returns (allowed: bool, reason: str | None). reason is a user-facing
    message explaining why access was denied, when allowed is False."""
    mode = get_membership_mode()

    if mode == "premium_only":
        if not user_has_premium_access(user_id):
            message = cms_service.get(
                "premium_only_message",
                "A subscription is required to use the chat. Please choose a plan to continue.",
            )
            return False, message
        return True, None

    return True, None
