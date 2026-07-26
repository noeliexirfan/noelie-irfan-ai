from flask import Blueprint, render_template, session, redirect, url_for, current_app, Response
from routes.auth import login_required
from models.user import get_user_by_id, update_profile, update_password, verify_password
from models.chat import get_user_chats
from models.settings import get_settings
from flask import request, flash
from services.ai_service import PROVIDER_MODELS, available_providers

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def landing():
    return render_template("landing.html", app_name=current_app.config["APP_NAME"],
                            tagline=current_app.config["APP_TAGLINE"])


@main_bp.route("/chat")
@main_bp.route("/chat/<int:chat_id>")
@login_required
def chat_home(chat_id=None):
    from services import membership_service

    allowed, reason = membership_service.can_access_chat(session["user_id"])
    if not allowed:
        flash(reason, "error")
        return redirect(url_for("main.pricing"))

    user = get_user_by_id(session["user_id"])
    chats = get_user_chats(session["user_id"])
    user_settings = get_settings(session["user_id"])
    providers = available_providers()
    provider_display_names = {
        "openai": "OpenAI", "gemini": "Google Gemini", "openrouter": "OpenRouter",
        "anthropic": "Anthropic", "deepseek": "DeepSeek", "groq": "Groq",
        "mistral": "Mistral", "xai": "xAI", "perplexity": "Perplexity",
    }
    return render_template(
        "index.html",
        user=user,
        chats=chats,
        active_chat_id=chat_id,
        settings=user_settings,
        provider_models=PROVIDER_MODELS,
        available_providers=providers,
        provider_display_names=provider_display_names,
        app_name=current_app.config["APP_NAME"],
    )


@main_bp.route("/about")
def about():
    from models.db_models import Owner
    owners = Owner.query.filter_by(is_visible=True).order_by(Owner.sort_order.asc()).all()
    return render_template("about.html", app_name=current_app.config["APP_NAME"],
                            tagline=current_app.config["APP_TAGLINE"], owners=owners)


@main_bp.route("/pricing")
def pricing():
    return render_template("pricing.html", app_name=current_app.config["APP_NAME"],
                            tagline=current_app.config["APP_TAGLINE"])


@main_bp.route("/contact", methods=["GET", "POST"])
def contact():
    from models.db_models import FaqEntry, Owner

    if request.method == "POST":
        from services.log_service import notify_contact_form
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        message = request.form.get("message", "").strip()
        if name and email and message:
            notify_contact_form(name, email, message)
        flash("Thanks for reaching out! We'll get back to you soon.", "success")
        return redirect(url_for("main.contact"))

    faqs = FaqEntry.query.filter_by(is_visible=True).order_by(FaqEntry.sort_order.asc()).all()
    owners = Owner.query.filter_by(is_visible=True).order_by(Owner.sort_order.asc()).all()
    return render_template("contact.html", app_name=current_app.config["APP_NAME"],
                            tagline=current_app.config["APP_TAGLINE"], faqs=faqs, owners=owners)


@main_bp.route("/privacy")
def privacy():
    return render_template("privacy.html", app_name=current_app.config["APP_NAME"])


@main_bp.route("/terms")
def terms():
    return render_template("terms.html", app_name=current_app.config["APP_NAME"])


@main_bp.route("/sitemap.xml")
def sitemap():
    pages = ["main.landing", "main.about", "main.pricing", "main.contact",
              "main.privacy", "main.terms", "auth.login", "auth.signup"]
    urls = [url_for(p, _external=True) for p in pages]
    xml = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        xml.append(f"<url><loc>{u}</loc></url>")
    xml.append("</urlset>")
    return Response("\n".join(xml), mimetype="application/xml")


@main_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user = get_user_by_id(session["user_id"])

    if request.method == "POST":
        action = request.form.get("action")

        if action == "update_profile":
            full_name = request.form.get("full_name", "")
            update_profile(session["user_id"], full_name)
            flash("Profile updated successfully.", "success")

        elif action == "change_password":
            current_password = request.form.get("current_password", "")
            new_password = request.form.get("new_password", "")
            confirm_new = request.form.get("confirm_new_password", "")

            if not verify_password(user, current_password):
                flash("Current password is incorrect.", "error")
            elif len(new_password) < 8:
                flash("New password must be at least 8 characters.", "error")
            elif new_password != confirm_new:
                flash("New passwords do not match.", "error")
            else:
                update_password(session["user_id"], new_password)
                flash("Password changed successfully.", "success")

        return redirect(url_for("main.profile"))

    user = get_user_by_id(session["user_id"])
    from services import subscription_service, usage_enforcement_service

    active_sub = subscription_service.get_active_subscription(session["user_id"])
    invoices = subscription_service.get_user_invoices(session["user_id"])
    plans = subscription_service.list_plans(active_only=True)
    usage = usage_enforcement_service.get_usage_summary(session["user_id"])

    return render_template(
        "profile.html", user=user, active_subscription=active_sub, invoices=invoices, plans=plans, usage=usage,
    )
