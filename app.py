import os
from flask import Flask
from dotenv import load_dotenv
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

load_dotenv()

from config import get_config
import database
from services import bootstrap as bootstrap_service

csrf = CSRFProtect()
limiter = Limiter(key_func=get_remote_address, default_limits=["200 per minute"])


def create_app():
    app = Flask(__name__)
    app.config.from_object(get_config())

    database.init_app(app)
    bootstrap_service.ensure_initial_admin(app)
    csrf.init_app(app)
    limiter.init_app(app)

    from routes.main import main_bp
    from routes.auth import auth_bp
    from routes.api_chats import api_chats_bp
    from routes.api_messages import api_messages_bp
    from routes.api_files import api_files_bp
    from routes.admin import admin_bp
    from routes.admin_api import admin_api_bp
    from routes.admin_cms_api import admin_cms_api_bp
    from routes.admin_apikeys import admin_apikeys_bp
    from routes.admin_billing import admin_billing_bp
    from routes.checkout import checkout_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(api_chats_bp)
    app.register_blueprint(api_messages_bp)
    app.register_blueprint(api_files_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(admin_api_bp)
    app.register_blueprint(admin_cms_api_bp)
    app.register_blueprint(admin_apikeys_bp)
    app.register_blueprint(admin_billing_bp)
    app.register_blueprint(checkout_bp)

    # JSON API blueprints are exempted from Flask-WTF's form-based CSRF check.
    # They're consumed by same-origin fetch() calls from our own frontend, not
    # HTML <form> submissions, and rewriting every fetch() in chat.js/admin JS
    # to attach and refresh a CSRF token would be a much larger, riskier change
    # for the protection it adds here: browsers already block cross-origin
    # fetch() from reading/sending our session cookie to these endpoints absent
    # CORS being explicitly opened up (which this app does not do), and the
    # session cookie itself is SameSite=Lax. HTML forms (login, signup,
    # contact, profile) are NOT exempted and use real CSRF tokens below.
    csrf.exempt(api_chats_bp)
    csrf.exempt(api_messages_bp)
    csrf.exempt(api_files_bp)
    csrf.exempt(admin_api_bp)
    csrf.exempt(admin_cms_api_bp)
    csrf.exempt(admin_apikeys_bp)
    csrf.exempt(admin_billing_bp)
    csrf.exempt(checkout_bp)

    @app.before_request
    def track_last_seen():
        from flask import session, request
        from datetime import datetime
        from extensions import db
        from models.db_models import User

        if request.path.startswith("/static/"):
            return None

        user_id = session.get("user_id")
        if not user_id:
            return None
        # Cheap update, no need to look up the full user object via the model
        # helper — this runs on every request, so keep it minimal.
        db.session.query(User).filter(User.id == user_id).update(
            {"last_seen_at": datetime.utcnow(), "is_online": True}
        )
        db.session.commit()
        return None

    @app.before_request
    def enforce_maintenance_mode():
        from flask import request, session, render_template
        from services import cms_service

        if not cms_service.get("maintenance_mode", False):
            return None

        # Always allow: static assets, admin routes/API, and login (so an admin can get in)
        path = request.path
        exempt_prefixes = ("/static/", "/admin", "/login", "/logout")
        if any(path.startswith(p) for p in exempt_prefixes):
            return None

        user_id = session.get("user_id")
        if user_id:
            from models.user import get_user_by_id
            user = get_user_by_id(user_id)
            if user and user.is_admin():
                return None

        message = cms_service.get("maintenance_message", "We're down for scheduled maintenance. Please check back soon.")
        return render_template("maintenance.html", message=message), 503

    @app.errorhandler(404)
    def not_found(e):
        from flask import render_template
        return render_template("error.html", code=404, message="Page not found"), 404

    @app.errorhandler(500)
    def server_error(e):
        from flask import render_template
        from services.log_service import log_error
        log_error("app", str(e))
        return render_template("error.html", code=500, message="Something went wrong on our end"), 500

    @app.errorhandler(413)
    def too_large(e):
        from flask import jsonify
        mb = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        return jsonify({"error": f"File is too large. Maximum size is {mb}MB."}), 413

    @app.errorhandler(429)
    def rate_limited(e):
        from flask import jsonify, request, render_template
        if request.path.startswith("/api/") or request.path.startswith("/admin/api/"):
            return jsonify({"error": "Too many requests. Please slow down and try again shortly."}), 429
        return render_template("error.html", code=429, message="Too many requests — please wait a moment and try again."), 429

    @app.context_processor
    def inject_globals():
        from services import cms_service
        from models.db_models import Announcement

        active_announcement = (
            Announcement.query.filter_by(is_active=True, is_maintenance_notice=False)
            .order_by(Announcement.created_at.desc())
            .first()
        )
        cms_values = cms_service.get_all()
        if active_announcement:
            cms_values["announcement_active_title"] = active_announcement.title
            cms_values["announcement_active_body"] = active_announcement.body

        return {
            "app_name": cms_values.get("site_name") or app.config["APP_NAME"],
            "app_tagline": cms_values.get("tagline") or app.config["APP_TAGLINE"],
            "github_url": app.config["GITHUB_URL"],
            "cms": cms_values,
        }

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_ENV") == "development"
    app.run(host="0.0.0.0", port=port, debug=debug)
