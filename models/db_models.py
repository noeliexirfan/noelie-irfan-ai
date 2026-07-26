"""
SQLAlchemy models for the whole application.

Works against SQLite (local/dev, default) and PostgreSQL (production) without
code changes — SQLAlchemy abstracts the dialect differences. Column types were
chosen to be portable across both (e.g. no Postgres-only JSONB; using a plain
Text column with JSON serialization instead, so SQLite keeps working).
"""

from datetime import datetime
from extensions import db


def utcnow():
    return datetime.utcnow()


class DictAccessMixin:
    """
    Lets existing route code that was written against sqlite3.Row objects
    (which support both `row.col` and `row["col"]`) keep working unchanged
    against SQLAlchemy model instances during/after the ORM migration.
    Every model below inherits this so `chat["provider"]`, `m["role"]`, etc.
    continue to work exactly as before.
    """

    def __getitem__(self, key):
        return getattr(self, key)

    def get(self, key, default=None):
        return getattr(self, key, default)


# ============================================================
# Core application models (existing functionality, migrated)
# ============================================================

class User(db.Model, DictAccessMixin):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(200), default="")
    avatar_seed = db.Column(db.String(10), default="")

    # Admin / moderation fields
    role = db.Column(db.String(20), default="user", nullable=False)  # user, admin, superadmin
    status = db.Column(db.String(20), default="active", nullable=False)  # active, disabled, banned
    is_online = db.Column(db.Boolean, default=False)
    last_seen_at = db.Column(db.DateTime)
    last_login_at = db.Column(db.DateTime)

    created_at = db.Column(db.DateTime, default=utcnow)

    chats = db.relationship("Chat", backref="user", cascade="all, delete-orphan", lazy="dynamic")
    files = db.relationship("File", backref="user", cascade="all, delete-orphan", lazy="dynamic")
    settings = db.relationship("UserSettings", backref="user", uselist=False, cascade="all, delete-orphan")
    login_logs = db.relationship("LoginLog", backref="user", cascade="all, delete-orphan", lazy="dynamic")

    def is_admin(self):
        return self.role in ("admin", "superadmin")

    def is_superadmin(self):
        return self.role == "superadmin"


class Chat(db.Model, DictAccessMixin):
    __tablename__ = "chats"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), default="New Chat")
    provider = db.Column(db.String(30), default="openai")
    model = db.Column(db.String(80), default="gpt-4o-mini")
    is_pinned = db.Column(db.Boolean, default=False)
    is_flagged = db.Column(db.Boolean, default=False)
    flagged_reason = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    messages = db.relationship("Message", backref="chat", cascade="all, delete-orphan", lazy="dynamic",
                                order_by="Message.id")
    files = db.relationship("File", backref="chat", cascade="all, delete-orphan", lazy="dynamic")


class Message(db.Model, DictAccessMixin):
    __tablename__ = "messages"

    id = db.Column(db.Integer, primary_key=True)
    chat_id = db.Column(db.Integer, db.ForeignKey("chats.id", ondelete="CASCADE"), nullable=False, index=True)
    role = db.Column(db.String(20), nullable=False)
    content = db.Column(db.Text, nullable=False)
    response_time_ms = db.Column(db.Integer)  # for average response time analytics
    created_at = db.Column(db.DateTime, default=utcnow, index=True)


class UserSettings(db.Model, DictAccessMixin):
    __tablename__ = "settings"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    provider = db.Column(db.String(30), default="openai")
    model = db.Column(db.String(80), default="gpt-4o-mini")
    temperature = db.Column(db.Float, default=0.7)
    max_tokens = db.Column(db.Integer, default=2048)
    theme = db.Column(db.String(10), default="dark")


class File(db.Model, DictAccessMixin):
    __tablename__ = "files"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    chat_id = db.Column(db.Integer, db.ForeignKey("chats.id", ondelete="CASCADE"), nullable=True, index=True)
    filename = db.Column(db.String(300), nullable=False)
    stored_path = db.Column(db.String(500), nullable=False)
    file_type = db.Column(db.String(20), nullable=False)
    file_size_bytes = db.Column(db.Integer, default=0)
    extracted_text = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=utcnow)


# ============================================================
# Admin / Security / Audit models
# ============================================================

class LoginLog(db.Model, DictAccessMixin):
    __tablename__ = "login_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    ip_address = db.Column(db.String(64))
    user_agent = db.Column(db.String(500))
    device_type = db.Column(db.String(30))   # mobile, tablet, pc, bot, other
    browser = db.Column(db.String(60))
    success = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=utcnow, index=True)


class AuditLog(db.Model, DictAccessMixin):
    """Admin action trail: who did what, to what, and when."""
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    admin_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action = db.Column(db.String(100), nullable=False)   # e.g. "user.ban", "cms.update"
    target_type = db.Column(db.String(50))                 # e.g. "user", "chat", "setting"
    target_id = db.Column(db.String(50))
    details = db.Column(db.Text)                             # free-text / JSON-serialized details
    ip_address = db.Column(db.String(64))
    created_at = db.Column(db.DateTime, default=utcnow, index=True)

    admin = db.relationship("User", foreign_keys=[admin_user_id])


class ErrorLog(db.Model, DictAccessMixin):
    __tablename__ = "error_logs"

    id = db.Column(db.Integer, primary_key=True)
    source = db.Column(db.String(50))     # "app", "ai_provider", "upload", etc.
    message = db.Column(db.Text, nullable=False)
    traceback = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=utcnow, index=True)


class Notification(db.Model, DictAccessMixin):
    """In-admin-panel notifications (new user, new chat, system errors, etc.)."""
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(40), nullable=False)  # new_user, new_chat, system_error, api_error, announcement
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=utcnow, index=True)


# ============================================================
# CMS: all site content/config, editable without code changes
# ============================================================

class SiteSetting(db.Model, DictAccessMixin):
    """Generic key/value store for every editable CMS field (site name, tagline,
    hero copy, SEO tags, theme colors, AI defaults, etc). Values are stored as
    text; callers parse to the expected type (str/int/float/bool/json) via helpers
    in services/cms_service.py."""
    __tablename__ = "site_settings"

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(150), unique=True, nullable=False, index=True)
    value = db.Column(db.Text)
    value_type = db.Column(db.String(20), default="string")  # string, int, float, bool, json
    category = db.Column(db.String(50), default="general")     # general, seo, theme, ai, hero, footer...
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)


class Owner(db.Model, DictAccessMixin):
    """Creators/Owners section content, fully editable via admin panel."""
    __tablename__ = "owners"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(150), default="")
    bio = db.Column(db.Text, default="")
    telegram = db.Column(db.String(150), default="")
    whatsapp = db.Column(db.String(150), default="")
    facebook = db.Column(db.String(300), default="")
    instagram = db.Column(db.String(150), default="")
    linkedin = db.Column(db.String(300), default="")
    github = db.Column(db.String(150), default="")
    photo_path = db.Column(db.String(500), default="")
    sort_order = db.Column(db.Integer, default=0)
    is_visible = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=utcnow)


class Testimonial(db.Model, DictAccessMixin):
    """Customer/user testimonials shown on the landing page, fully admin-managed."""
    __tablename__ = "testimonials"

    id = db.Column(db.Integer, primary_key=True)
    author_name = db.Column(db.String(150), nullable=False)
    author_title = db.Column(db.String(200), default="")
    quote = db.Column(db.Text, nullable=False)
    avatar_path = db.Column(db.String(500), default="")
    rating = db.Column(db.Integer, default=5)
    sort_order = db.Column(db.Integer, default=0)
    is_visible = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=utcnow)


class FaqEntry(db.Model, DictAccessMixin):
    __tablename__ = "faq_entries"

    id = db.Column(db.Integer, primary_key=True)
    question = db.Column(db.String(500), nullable=False)
    answer = db.Column(db.Text, nullable=False)
    sort_order = db.Column(db.Integer, default=0)
    is_visible = db.Column(db.Boolean, default=True)


class Announcement(db.Model, DictAccessMixin):
    __tablename__ = "announcements"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, default="")
    is_active = db.Column(db.Boolean, default=True)
    is_maintenance_notice = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=utcnow)


class InviteCode(db.Model, DictAccessMixin):
    """A single-use (or multi-use, via max_uses) signup invite code, used when
    membership_mode is 'invite_only'."""
    __tablename__ = "invite_codes"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False)
    max_uses = db.Column(db.Integer, default=1)
    uses_count = db.Column(db.Integer, default=0)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=utcnow)

    def is_valid(self):
        return self.is_active and self.uses_count < self.max_uses


class MediaAsset(db.Model, DictAccessMixin):
    """Media library entries: logos, favicons, owner photos, backgrounds, etc."""
    __tablename__ = "media_assets"

    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(300), nullable=False)
    stored_path = db.Column(db.String(500), nullable=False)
    media_type = db.Column(db.String(30), default="image")  # image, video, icon, logo, favicon
    file_size_bytes = db.Column(db.Integer, default=0)
    uploaded_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, index=True)


# ============================================================
# API Key Manager: multiple keys per provider with failover
# ============================================================

class ApiKey(db.Model, DictAccessMixin):
    """
    A single API key for a provider. Multiple keys per provider are supported —
    stream_chat_completion tries them in priority order and fails over to the
    next enabled key on a quota/rate-limit error, so a single exhausted key
    never surfaces to the end user as long as another usable key exists.

    The key value itself is stored in the database (unlike the single
    env-var-only keys from earlier in this project) because the whole point
    of this feature is admin-managed, multiple, swappable keys — that
    necessarily means they live in the DB, not just .env. Treat DB access and
    backups as sensitive accordingly; this is a real tradeoff, not an oversight.
    """
    __tablename__ = "api_keys"

    id = db.Column(db.Integer, primary_key=True)
    provider = db.Column(db.String(30), nullable=False, index=True)
    # openai, gemini, openrouter, anthropic, deepseek, groq, mistral, xai, perplexity
    label = db.Column(db.String(150), default="")  # admin-facing nickname, e.g. "Primary OpenAI key"
    key_value = db.Column(db.Text, nullable=False)
    is_enabled = db.Column(db.Boolean, default=True)
    priority = db.Column(db.Integer, default=0)  # lower = tried first
    daily_limit = db.Column(db.Integer, default=0)  # 0 = unlimited
    monthly_limit = db.Column(db.Integer, default=0)  # 0 = unlimited
    status = db.Column(db.String(20), default="unknown")  # unknown, ok, quota_exceeded, invalid
    last_used_at = db.Column(db.DateTime)
    last_checked_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=utcnow)

    usage_logs = db.relationship("ApiUsageLog", backref="api_key", cascade="all, delete-orphan", lazy="dynamic")

    def masked_key(self):
        v = self.key_value or ""
        if len(v) <= 8:
            return "•" * len(v)
        return v[:4] + "•" * (len(v) - 8) + v[-4:]


class ApiUsageLog(db.Model, DictAccessMixin):
    """One row per successful request made using a given API key — the basis
    for daily/monthly usage counts and 'remaining requests'."""
    __tablename__ = "api_usage_logs"

    id = db.Column(db.Integer, primary_key=True)
    api_key_id = db.Column(db.Integer, db.ForeignKey("api_keys.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    provider = db.Column(db.String(30))
    model = db.Column(db.String(80))
    created_at = db.Column(db.DateTime, default=utcnow, index=True)


# ============================================================
# Subscriptions / Billing
# ============================================================

class SubscriptionPlan(db.Model, DictAccessMixin):
    """Admin-defined plan. Limits of 0 mean unlimited for that dimension."""
    __tablename__ = "subscription_plans"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    slug = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text, default="")
    price = db.Column(db.Float, default=0)
    currency = db.Column(db.String(10), default="USD")
    billing_cycle = db.Column(db.String(20), default="monthly")  # monthly, yearly, lifetime
    trial_days = db.Column(db.Integer, default=0)
    features = db.Column(db.Text, default="")  # newline-separated bullet list shown on pricing page
    chat_limit_daily = db.Column(db.Integer, default=0)  # 0 = unlimited
    chat_limit_monthly = db.Column(db.Integer, default=0)
    upload_limit_monthly = db.Column(db.Integer, default=0)
    voice_limit_monthly = db.Column(db.Integer, default=0)
    image_limit_monthly = db.Column(db.Integer, default=0)
    api_limit_monthly = db.Column(db.Integer, default=0)
    storage_limit_mb = db.Column(db.Integer, default=0)
    token_limit_monthly = db.Column(db.Integer, default=0)
    priority_speed = db.Column(db.Boolean, default=False)
    allowed_models = db.Column(db.Text, default="")  # comma-separated model IDs; blank = all
    is_active = db.Column(db.Boolean, default=True)
    sort_order = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=utcnow)


class UserSubscription(db.Model, DictAccessMixin):
    """A user's current (or historical) subscription to a plan."""
    __tablename__ = "user_subscriptions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_id = db.Column(db.Integer, db.ForeignKey("subscription_plans.id", ondelete="SET NULL"), nullable=True)
    status = db.Column(db.String(20), default="active")  # active, trialing, canceled, expired, past_due
    started_at = db.Column(db.DateTime, default=utcnow)
    trial_ends_at = db.Column(db.DateTime)
    current_period_end = db.Column(db.DateTime)
    canceled_at = db.Column(db.DateTime)

    user = db.relationship("User", foreign_keys=[user_id])
    plan = db.relationship("SubscriptionPlan", foreign_keys=[plan_id])


class Invoice(db.Model, DictAccessMixin):
    """A billing record — created on subscription purchase/renewal. For manual
    payment methods, admin marks it paid by hand; for automated gateways, a
    real integration would flip status via its webhook (not implemented here
    — see PaymentMethod docstring)."""
    __tablename__ = "invoices"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_id = db.Column(db.Integer, db.ForeignKey("subscription_plans.id", ondelete="SET NULL"), nullable=True)
    amount = db.Column(db.Float, default=0)
    currency = db.Column(db.String(10), default="USD")
    payment_method = db.Column(db.String(50), default="manual")
    status = db.Column(db.String(20), default="pending")  # pending, paid, failed, refunded, canceled
    reference = db.Column(db.String(200), default="")  # e.g. bank transfer reference, txn id
    notes = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=utcnow, index=True)
    paid_at = db.Column(db.DateTime)

    user = db.relationship("User", foreign_keys=[user_id])
    plan = db.relationship("SubscriptionPlan", foreign_keys=[plan_id])


class PaymentMethod(db.Model, DictAccessMixin):
    """
    Admin-configurable payment method entries. IMPORTANT — read before wiring
    a real gateway in: every method here creates a real, trackable Invoice
    row when a user "pays" with it, and every method requires an ADMIN to
    manually mark that invoice paid (there is no live card/PayPal/Stripe
    charge processing or webhook-based auto-confirmation in this build —
    that requires each provider's real SDK, live merchant credentials, and a
    publicly-reachable webhook endpoint, none of which exist here).

    For Bank Transfer, Wise, Crypto, JazzCash, and Easypaisa this manual
    step is the NORMAL, expected flow even for a fully real integration
    elsewhere (someone sends money, you confirm receipt) — nothing is
    missing for those. For Stripe/PayPal/Payoneer specifically, a real
    production integration would normally auto-confirm via their SDK/
    webhooks instead of requiring an admin to eyeball each payment; that
    automatic step is the piece NOT implemented here, and config_json's
    "note" field says so for each of those three so it's visible in the
    admin UI, not just in this comment.
    """
    __tablename__ = "payment_methods"

    id = db.Column(db.Integer, primary_key=True)
    method_key = db.Column(db.String(50), unique=True, nullable=False)
    # stripe, paypal, bank_transfer, wise, manual, crypto, payoneer, jazzcash, easypaisa
    display_name = db.Column(db.String(100), nullable=False)
    is_enabled = db.Column(db.Boolean, default=False)
    config_json = db.Column(db.Text, default="{}")  # instructions, account details, API config placeholders
    sort_order = db.Column(db.Integer, default=0)
