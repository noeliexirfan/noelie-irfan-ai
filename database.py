from extensions import db


DEFAULT_SITE_SETTINGS = [
    # (key, default_value, value_type, category)
    ("site_name", "Noelie × Irfan AI", "string", "general"),
    ("tagline", "The Future of Intelligent Conversation.", "string", "general"),
    ("hero_title", "Noelie × Irfan AI", "string", "hero"),
    ("hero_subtitle", "The Next Generation AI Assistant Built For Everyone.", "string", "hero"),
    ("hero_cta_primary_label", "Start Chat", "string", "hero"),
    ("hero_cta_secondary_label", "Learn More", "string", "hero"),
    ("logo_path", "", "string", "branding"),
    ("favicon_path", "", "string", "branding"),
    ("footer_copyright", "© 2026 Noelie × Irfan AI. All rights reserved.", "string", "footer"),
    ("footer_credit", "Made with ❤️ by Noelie & Muhammad Irfan", "string", "footer"),
    ("contact_email", "", "string", "contact"),
    ("privacy_policy", "", "string", "legal"),
    ("terms_of_service", "", "string", "legal"),
    ("about_vision_text", "", "string", "about"),
    ("maintenance_mode", "false", "bool", "system"),
    ("maintenance_message", "We're down for scheduled maintenance. Please check back soon.", "string", "system"),

    # SEO
    ("seo_description", "Noelie × Irfan AI — chat with OpenAI, Google Gemini, and OpenRouter models in one beautifully designed assistant.", "string", "seo"),
    ("seo_keywords", "AI assistant, chatbot, OpenAI, Gemini, OpenRouter", "string", "seo"),
    ("og_image_path", "", "string", "seo"),
    ("google_analytics_id", "", "string", "seo"),
    ("custom_head_scripts", "", "string", "seo"),

    # Theme
    ("theme_primary_color", "#4f8cff", "string", "theme"),
    ("theme_secondary_color", "#a76bff", "string", "theme"),
    ("theme_accent_color", "#4f8cff", "string", "theme"),
    ("theme_default_mode", "dark", "string", "theme"),
    ("theme_font", "Inter", "string", "theme"),
    ("theme_glass_effects", "true", "bool", "theme"),
    ("theme_animations", "true", "bool", "theme"),

    # AI defaults (mirrors config.py env vars but is DB-overridable via admin panel)
    ("ai_default_provider", "openai", "string", "ai"),
    ("ai_default_model", "gpt-4o-mini", "string", "ai"),
    ("ai_temperature", "0.7", "float", "ai"),
    ("ai_top_p", "1.0", "float", "ai"),
    ("ai_max_tokens", "2048", "int", "ai"),
    ("ai_streaming_enabled", "true", "bool", "ai"),
    ("ai_emotion_engine_enabled", "true", "bool", "ai"),
    ("ai_max_conversation_messages", "60", "int", "ai"),
    ("ai_openai_enabled", "true", "bool", "ai"),
    ("ai_gemini_enabled", "true", "bool", "ai"),
    ("ai_openrouter_enabled", "true", "bool", "ai"),
    ("ai_system_prompt_extra", "", "string", "ai"),

    # Security
    ("rate_limit_per_minute", "60", "int", "security"),
    ("admin_session_timeout_minutes", "60", "int", "security"),
]


def init_db(app):
    """Create all tables and seed default CMS values. Safe to call repeatedly —
    only inserts settings/rows that don't already exist."""
    with app.app_context():
        db.create_all()
        _seed_default_settings()
        _seed_default_owners()


def _seed_default_settings():
    from models.db_models import SiteSetting

    existing_keys = {row.key for row in SiteSetting.query.with_entities(SiteSetting.key).all()}
    to_add = []
    for key, value, value_type, category in DEFAULT_SITE_SETTINGS:
        if key not in existing_keys:
            to_add.append(SiteSetting(key=key, value=value, value_type=value_type, category=category))
    if to_add:
        db.session.add_all(to_add)
        db.session.commit()


def _seed_default_owners():
    from models.db_models import Owner

    if Owner.query.count() > 0:
        return
    db.session.add_all([
        Owner(
            name="Noelie",
            role="Co-Founder & AI Visionary",
            bio="Responsible for vision, creativity, and future innovation.",
            telegram="",
            sort_order=1,
        ),
        Owner(
            name="Muhammad Irfan",
            role="Co-Founder & Lead Developer",
            bio="Responsible for software architecture, AI integration, and system development.",
            telegram="",
            sort_order=2,
        ),
    ])
    db.session.commit()


def init_app(app):
    db.init_app(app)
    init_db(app)
