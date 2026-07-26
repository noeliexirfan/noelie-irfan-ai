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
