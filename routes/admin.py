from flask import Blueprint, render_template, session
from routes.admin_auth import admin_required, superadmin_required, current_admin

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/")
@admin_required
def dashboard():
    return render_template("admin/dashboard.html", admin_user=current_admin(), active_page="dashboard")


@admin_bp.route("/users")
@admin_required
def users():
    return render_template("admin/users.html", admin_user=current_admin(), active_page="users")


@admin_bp.route("/roles")
@admin_required
def roles():
    return render_template("admin/roles.html", admin_user=current_admin(), active_page="roles")


@admin_bp.route("/chats")
@admin_required
def chats():
    return render_template("admin/chats.html", admin_user=current_admin(), active_page="chats")


@admin_bp.route("/cms")
@admin_required
def cms():
    return render_template("admin/cms.html", admin_user=current_admin(), active_page="cms")


@admin_bp.route("/owners")
@admin_required
def owners():
    return render_template("admin/owners.html", admin_user=current_admin(), active_page="owners")


@admin_bp.route("/testimonials")
@admin_required
def testimonials():
    return render_template("admin/testimonials.html", admin_user=current_admin(), active_page="testimonials")


@admin_bp.route("/ai-settings")
@admin_required
def ai_settings():
    return render_template("admin/ai_settings.html", admin_user=current_admin(), active_page="ai_settings")


@admin_bp.route("/api-keys")
@admin_required
def api_keys():
    return render_template("admin/api_keys.html", admin_user=current_admin(), active_page="api_keys")


@admin_bp.route("/billing")
@admin_required
def billing():
    return render_template("admin/billing.html", admin_user=current_admin(), active_page="billing")


@admin_bp.route("/theme")
@admin_required
def theme():
    return render_template("admin/theme.html", admin_user=current_admin(), active_page="theme")


@admin_bp.route("/media")
@admin_required
def media():
    return render_template("admin/media.html", admin_user=current_admin(), active_page="media")


@admin_bp.route("/logs")
@admin_required
def logs():
    return render_template("admin/logs.html", admin_user=current_admin(), active_page="logs")


@admin_bp.route("/database")
@admin_required
def database_tools():
    return render_template("admin/database.html", admin_user=current_admin(), active_page="database")


@admin_bp.route("/environment")
@superadmin_required
def environment():
    return render_template("admin/environment.html", admin_user=current_admin(), active_page="environment")


@admin_bp.route("/backup")
@superadmin_required
def backup():
    return render_template("admin/backup.html", admin_user=current_admin(), active_page="backup")
