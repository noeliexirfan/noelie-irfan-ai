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
    ("contact_page_title", "Get in touch", "string", "contact"),
    ("contact_page_lede", "Questions, feedback, or partnership ideas — we'd love to hear from you.", "string", "contact"),
    ("contact_hours_line1", "Monday – Friday: 9:00 AM – 6:00 PM", "string", "contact"),
    ("contact_hours_line2", "Saturday: 10:00 AM – 2:00 PM", "string", "contact"),
    ("contact_hours_line3", "Sunday: Closed", "string", "contact"),
    ("privacy_policy", "", "string", "legal"),
    ("terms_of_service", "", "string", "legal"),
    ("about_vision_text", "", "string", "about"),
    ("pricing_page_title", "Pricing", "string", "pricing"),
    ("pricing_page_body", "Coming soon. Bring your own API key and start chatting today — free while we finalize our plans.", "string", "pricing"),
    ("maintenance_mode", "false", "bool", "system"),
    ("maintenance_message", "We're down for scheduled maintenance. Please check back soon.", "string", "system"),

    # Navbar labels (targets/URLs stay code-driven; the visible text is editable)
    ("nav_label_home", "Home", "string", "navbar"),
    ("nav_label_features", "Features", "string", "navbar"),
    ("nav_label_about", "About", "string", "navbar"),
    ("nav_label_contact", "Contact", "string", "navbar"),
    ("nav_label_pricing", "Pricing", "string", "navbar"),

    # Social / contact links — shown on About & Contact pages wherever set (blank = hidden)
    ("social_telegram", "", "string", "social"),
    ("social_whatsapp", "", "string", "social"),
    ("social_facebook", "", "string", "social"),
    ("social_instagram", "", "string", "social"),
    ("social_linkedin", "", "string", "social"),
    ("social_github", "", "string", "social"),
    ("social_youtube", "", "string", "social"),
    ("social_discord", "", "string", "social"),
    ("social_x", "", "string", "social"),
    ("social_website", "", "string", "social"),
    ("social_phone", "", "string", "social"),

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

    # Membership / access control
    # Values: "open" (everyone, even logged-out via demo — not implemented,
    # falls back to login_required), "login_required" (default — matches this
    # app's existing behavior), "premium_only" (must have an active paid
    # subscription), "invite_only" (signup requires an invite code)
    ("membership_mode", "login_required", "string", "membership"),
    ("invite_only_message", "Signups are currently invite-only. Contact us for access.", "string", "membership"),
    ("premium_only_message", "A subscription is required to use the chat. Please choose a plan to continue.", "string", "membership"),
]


def init_db(app):
    """Create all tables and seed default CMS values. Safe to call repeatedly —
    only inserts settings/rows that don't already exist.

    Also safe to call CONCURRENTLY from multiple processes at once (which is
    exactly what happens with gunicorn's --workers > 1: every worker imports
    app.py independently and runs this at boot). db.create_all() issues
    "CREATE TABLE" for each table; on SQLite in particular, if two workers
    race to create the same brand-new table at the same moment, the loser
    gets an OperationalError ("table X already exists") that would otherwise
    be uncaught and crash that worker's boot. We treat that specific error as
    success — the table exists, which is exactly what we wanted — while still
    raising anything else, since a different DB error during startup should
    not be silently swallowed.
    """
    from sqlalchemy.exc import OperationalError, ProgrammingError

    with app.app_context():
        try:
            db.create_all()
        except (OperationalError, ProgrammingError) as e:
            # SQLite raises OperationalError with "already exists"; Postgres
            # (used via DATABASE_URL in production) raises a similar
            # duplicate-object error under ProgrammingError. Only swallow the
            # "already exists" case — anything else re-raises.
            if "already exists" not in str(e).lower():
                raise
            app.logger.info(
                "db.create_all() lost a startup race to another worker (tables "
                "already existed) — this is expected with multiple gunicorn workers "
                "and is not an error."
            )
            db.session.rollback()
        _seed_default_settings()
        _seed_default_owners()
        _seed_default_payment_methods()
        _seed_default_plans()


def _seed_default_settings():
    from sqlalchemy.exc import IntegrityError
    from models.db_models import SiteSetting

    existing_keys = {row.key for row in SiteSetting.query.with_entities(SiteSetting.key).all()}
    to_add = []
    for key, value, value_type, category in DEFAULT_SITE_SETTINGS:
        if key not in existing_keys:
            to_add.append(SiteSetting(key=key, value=value, value_type=value_type, category=category))
    if to_add:
        db.session.add_all(to_add)
        try:
            db.session.commit()
        except IntegrityError:
            # Another worker seeded the same defaults concurrently — fine,
            # the end state (defaults present) is what we wanted either way.
            db.session.rollback()


def _seed_default_owners():
    from sqlalchemy.exc import IntegrityError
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
    try:
        db.session.commit()
    except IntegrityError:
        # Another worker's count()-check also passed before either committed,
        # and it seeded first — roll back ours rather than crash or duplicate.
        db.session.rollback()


def _seed_default_payment_methods():
    from sqlalchemy.exc import IntegrityError
    from models.db_models import PaymentMethod
    import json

    # Ordered for a US/EU-focused deployment: Stripe and PayPal are the two
    # dominant, actually-usable processors there (cards, Apple/Google Pay via
    # Stripe; PayPal balance/card/bank via PayPal). Wise covers international
    # bank transfers cheaply (common for EU freelancers/SMBs billing in EUR/
    # GBP/USD). Bank Transfer defaults to SEPA-style fields (IBAN/BIC) since
    # that's the standard for EU bank transfers, rather than US-style routing
    # numbers — admins can edit the instructions text either way. JazzCash/
    # Easypaisa are Pakistan-only mobile wallets, kept per the original
    # request but sorted last since they're not relevant to a US/EU audience.
    defaults = [
        ("stripe", "Stripe (Cards, Apple Pay, Google Pay)", False, 1, {
            "regions": "US, Canada, UK, EU, and 40+ other countries",
            "note": "Requires a real Stripe account and API keys, and webhook wiring, to auto-confirm "
                     "payments. As shipped, an admin manually marks the resulting invoice paid.",
        }),
        ("paypal", "PayPal", False, 2, {
            "regions": "Available in 200+ countries, widely used in US and EU",
            "note": "Requires a real PayPal Business account and API credentials, and webhook wiring, to "
                     "auto-confirm payments. As shipped, an admin manually marks the resulting invoice paid.",
        }),
        ("bank_transfer", "Bank Transfer (SEPA / Wire)", True, 3, {
            "account_name": "",
            "iban": "",
            "bic_swift": "",
            "bank_name": "",
            "bank_address": "",
            "instructions": "Use your account email as the payment reference so we can match your transfer.",
        }),
        ("wise", "Wise", False, 4, {
            "regions": "Strong for international/EU transfers in EUR, GBP, USD, and 40+ currencies",
            "note": "Requires a real Wise Business account and API credentials to auto-confirm payments.",
        }),
        ("manual", "Manual Payment", True, 5, {
            "instructions": "Contact us to arrange payment; an admin will mark your invoice paid once received.",
        }),
        ("crypto", "Crypto (BTC/ETH/USDT)", False, 6, {
            "btc_address": "", "eth_address": "", "usdt_address": "", "network_note": "",
        }),
        ("payoneer", "Payoneer", False, 7, {
            "regions": "Popular for freelancer/business payouts internationally",
            "note": "Requires a real Payoneer account and API credentials to auto-confirm payments.",
        }),
        ("jazzcash", "JazzCash", False, 8, {
            "regions": "Pakistan only", "account_number": "",
        }),
        ("easypaisa", "Easypaisa", False, 9, {
            "regions": "Pakistan only", "account_number": "",
        }),
    ]
    existing = {row.method_key for row in PaymentMethod.query.with_entities(PaymentMethod.method_key).all()}
    to_add = []
    for key, name, enabled, order, config in defaults:
        if key not in existing:
            to_add.append(PaymentMethod(
                method_key=key, display_name=name, is_enabled=enabled,
                sort_order=order, config_json=json.dumps(config),
            ))
    if to_add:
        db.session.add_all(to_add)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()


def _seed_default_plans():
    from sqlalchemy.exc import IntegrityError
    from models.db_models import SubscriptionPlan

    if SubscriptionPlan.query.count() > 0:
        return
    free_plan = SubscriptionPlan(
        name="Free",
        slug="free",
        description="Get started with core chat features at no cost.",
        price=0,
        currency="USD",
        billing_cycle="monthly",
        features="Access to standard models\nLimited daily messages\nCommunity support",
        chat_limit_daily=20,
        is_active=True,
        sort_order=1,
    )
    db.session.add(free_plan)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()


def init_app(app):
    db.init_app(app)
    init_db(app)
