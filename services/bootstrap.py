"""
Ensures at least one superadmin account exists. Runs at app startup.

Priority:
1. If any user with role='superadmin' already exists, do nothing.
2. Else, if INITIAL_ADMIN_EMAIL / INITIAL_ADMIN_PASSWORD are set in the
   environment, create (or promote) that account to superadmin.
3. Otherwise, leave the app with no admin — the admin panel simply won't be
   reachable until an operator sets those env vars and restarts, or promotes
   a user directly in the database. We deliberately do NOT invent a default
   admin/admin123-style account — that's a real security hole in a lot of
   self-hosted apps and we're not shipping one.

IMPORTANT: this runs once per gunicorn WORKER process, not once per
deployment. With --workers > 1 (this app's Procfile uses 2), every worker
imports app.py independently and calls this function at boot — so multiple
workers can race to insert the same initial-admin row at the same time.
Without handling that, the losing worker's INSERT hits the username/email
UNIQUE constraint, raises an uncaught IntegrityError, and gunicorn considers
that worker failed to boot — which can take down the whole deploy depending
on timing. The try/except below treats "someone else already created it"
as success, exactly like the equivalent fix in models/settings.py and
models/user.py for the same class of race.
"""

from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash
from extensions import db
from models.db_models import User, UserSettings


def ensure_initial_admin(app):
    with app.app_context():
        if User.query.filter_by(role="superadmin").first():
            return

        email = (app.config.get("INITIAL_ADMIN_EMAIL") or "").strip().lower()
        password = app.config.get("INITIAL_ADMIN_PASSWORD") or ""

        if not email or not password:
            return

        if len(password) < 8:
            app.logger.warning(
                "INITIAL_ADMIN_PASSWORD is set but shorter than 8 characters — "
                "skipping admin bootstrap for safety."
            )
            return

        existing = User.query.filter_by(email=email).first()
        if existing:
            existing.role = "superadmin"
            try:
                db.session.commit()
                app.logger.info(f"Promoted existing user '{email}' to superadmin.")
            except IntegrityError:
                # Another worker made the same change concurrently — fine.
                db.session.rollback()
            return

        username_base = email.split("@")[0][:60] or "admin"
        username = username_base
        suffix = 1
        while User.query.filter_by(username=username).first():
            suffix += 1
            username = f"{username_base}{suffix}"

        admin = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password),
            full_name="Administrator",
            avatar_seed=username[:2].upper(),
            role="superadmin",
        )
        db.session.add(admin)
        try:
            db.session.flush()
            db.session.add(UserSettings(user_id=admin.id))
            db.session.commit()
            app.logger.info(f"Created initial superadmin account '{email}'.")
        except IntegrityError:
            # Another worker won the race and already created this account
            # (or one with the same username/email) between our check above
            # and this insert. That's the desired end state either way, so
            # roll back this worker's attempt instead of crashing its boot.
            db.session.rollback()
            app.logger.info(
                f"Initial admin bootstrap for '{email}' lost a startup race to another "
                f"worker — that's fine, the account already exists."
            )
