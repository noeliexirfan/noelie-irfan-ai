from flask import Blueprint, render_template, request, redirect, url_for, session, flash, jsonify
from datetime import datetime
from models.user import (
    validate_signup,
    create_user,
    get_user_by_login,
    get_user_by_username,
    get_user_by_email,
    verify_password,
    get_user_by_id,
    DuplicateUserError,
)
from extensions import db
from services.ua_service import parse_request_ua
from services.log_service import log_login, notify_new_user
from app import limiter
import functools

auth_bp = Blueprint("auth", __name__)


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("user_id") is None:
            if request.is_json or request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required"}), 401
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def _record_successful_login(user_id):
    ua_info = parse_request_ua(request.headers.get("User-Agent", ""))
    log_login(
        user_id=user_id,
        ip_address=request.remote_addr,
        user_agent=request.headers.get("User-Agent", ""),
        device_type=ua_info["device_type"],
        browser=ua_info["browser"],
        success=True,
    )
    user = get_user_by_id(user_id)
    if user:
        now = datetime.utcnow()
        user.last_login_at = now
        user.last_seen_at = now
        user.is_online = True
        db.session.commit()


@auth_bp.route("/signup", methods=["GET", "POST"])
@limiter.limit("10 per hour", methods=["POST"])
def signup():
    from services import membership_service

    if session.get("user_id"):
        return redirect(url_for("main.landing"))

    invite_required = membership_service.is_invite_required()

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        full_name = request.form.get("full_name", "").strip()
        invite_code_str = request.form.get("invite_code", "").strip()

        errors = validate_signup(username, email, password)
        if password != confirm_password:
            errors.append("Passwords do not match.")
        if get_user_by_username(username):
            errors.append("That username is already taken.")
        if get_user_by_email(email):
            errors.append("An account with that email already exists.")

        invite_row = None
        if invite_required:
            from models.db_models import InviteCode
            invite_row = InviteCode.query.filter_by(code=invite_code_str).first() if invite_code_str else None
            if not invite_row or not invite_row.is_valid():
                errors.append("Invalid or expired invite code.")

        if errors:
            for err in errors:
                flash(err, "error")
            return render_template("signup.html", form_data=request.form, invite_required=invite_required)

        try:
            user_id = create_user(username, email, password, full_name)
        except DuplicateUserError:
            flash("That username or email was just taken — please try a different one.", "error")
            return render_template("signup.html", form_data=request.form, invite_required=invite_required)

        if invite_row:
            invite_row.uses_count += 1
            db.session.commit()

        session.clear()
        session["user_id"] = user_id
        session["username"] = username
        session.permanent = True
        _record_successful_login(user_id)
        notify_new_user(username)
        flash("Welcome! Your account has been created.", "success")
        return redirect(url_for("main.landing"))

    return render_template("signup.html", form_data={}, invite_required=invite_required)


@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("15 per 5 minutes", methods=["POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("main.landing"))

    if request.method == "POST":
        login_field = request.form.get("login", "").strip()
        password = request.form.get("password", "")

        user = get_user_by_login(login_field)
        if user is None or not verify_password(user, password):
            flash("Invalid username/email or password.", "error")
            return render_template("login.html", form_data=request.form)

        if user.status != "active":
            status_messages = {
                "disabled": "This account has been disabled. Contact support if you believe this is a mistake.",
                "banned": "This account has been banned.",
            }
            flash(status_messages.get(user.status, "This account is not active."), "error")
            return render_template("login.html", form_data=request.form)

        session.clear()
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        session.permanent = True
        _record_successful_login(user.id)

        next_url = request.args.get("next")
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect(url_for("main.landing"))

    return render_template("login.html", form_data={})


@auth_bp.route("/logout")
def logout():
    user_id = session.get("user_id")
    if user_id:
        user = get_user_by_id(user_id)
        if user:
            user.is_online = False
            db.session.commit()
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("main.landing"))
