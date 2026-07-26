import os
from datetime import timedelta

basedir = os.path.abspath(os.path.dirname(__file__))


def _build_database_uri():
    """
    Supports both SQLite (default, zero-config local/dev) and PostgreSQL
    (production, via DATABASE_URL). Render and most Postgres hosts hand out
    URLs starting with 'postgres://', which SQLAlchemy 1.4+/2.x rejects in
    favor of 'postgresql://' — normalize that here so no manual editing of
    the connection string is ever required.
    """
    url = os.environ.get("DATABASE_URL", "").strip()
    if url:
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        return url
    db_path = os.environ.get("DB_PATH", os.path.join(basedir, "instance", "app.db"))
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    return f"sqlite:///{db_path}"


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")

    # Database
    SQLALCHEMY_DATABASE_URI = _build_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # Session
    PERMANENT_SESSION_LIFETIME = timedelta(days=30)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    ADMIN_SESSION_TIMEOUT_MINUTES = int(os.environ.get("ADMIN_SESSION_TIMEOUT_MINUTES", "60"))

    # Uploads
    UPLOAD_FOLDER = os.path.join(basedir, "static", "uploads")
    MEDIA_FOLDER = os.path.join(basedir, "static", "media")
    BACKUP_FOLDER = os.path.join(basedir, "instance", "backups")
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50 MB (raised to allow media/video uploads)
    ALLOWED_EXTENSIONS = {"pdf", "docx", "txt", "png", "jpg", "jpeg", "gif", "webp"}
    IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
    MEDIA_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp", "svg", "ico", "mp4", "webm"}

    # AI Providers — env vars remain the fallback/bootstrap source; once the
    # admin panel is used, DB-stored values (via SiteSetting) take precedence.
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
    OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")

    DEFAULT_PROVIDER = os.environ.get("DEFAULT_PROVIDER", "openai")
    DEFAULT_MODEL = os.environ.get("DEFAULT_MODEL", "gpt-4o-mini")
    DEFAULT_TEMPERATURE = float(os.environ.get("DEFAULT_TEMPERATURE", "0.7"))
    DEFAULT_MAX_TOKENS = int(os.environ.get("DEFAULT_MAX_TOKENS", "2048"))

    APP_NAME = "Noelie × Irfan AI"
    APP_TAGLINE = "The Future of Intelligent Conversation."
    GITHUB_URL = os.environ.get("GITHUB_URL", "https://github.com/")

    # First-run admin bootstrap (see services/bootstrap.py) — only used to
    # create the very first superadmin account if none exists yet.
    INITIAL_ADMIN_EMAIL = os.environ.get("INITIAL_ADMIN_EMAIL", "")
    INITIAL_ADMIN_PASSWORD = os.environ.get("INITIAL_ADMIN_PASSWORD", "")


class ProductionConfig(Config):
    DEBUG = False


class DevelopmentConfig(Config):
    DEBUG = True


def get_config():
    env = os.environ.get("FLASK_ENV", "production")
    if env == "development":
        return DevelopmentConfig
    return ProductionConfig
