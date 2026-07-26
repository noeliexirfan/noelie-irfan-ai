from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy.exc import IntegrityError
from extensions import db
from models.db_models import User, UserSettings
import re

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class DuplicateUserError(Exception):
    """Raised when a signup race loses to a concurrent request creating the
    same username/email, after the pre-checks in validate_signup already
    passed. Callers should show a normal "already taken" message, not a 500."""
    pass


def validate_signup(username, email, password):
    errors = []
    if not username or len(username.strip()) < 3:
        errors.append("Username must be at least 3 characters.")
    if not username.replace("_", "").replace("-", "").isalnum():
        errors.append("Username may only contain letters, numbers, - and _.")
    if not email or not EMAIL_RE.match(email):
        errors.append("Please enter a valid email address.")
    if not password or len(password) < 8:
        errors.append("Password must be at least 8 characters.")
    return errors


def create_user(username, email, password, full_name="", role="user"):
    password_hash = generate_password_hash(password)
    user = User(
        username=username.strip(),
        email=email.strip().lower(),
        password_hash=password_hash,
        full_name=full_name.strip(),
        avatar_seed=username.strip()[:2].upper(),
        role=role,
    )
    db.session.add(user)
    try:
        db.session.flush()  # get user.id before commit
    except IntegrityError:
        db.session.rollback()
        raise DuplicateUserError("That username or email was just taken by another signup.")

    db.session.add(UserSettings(user_id=user.id))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise DuplicateUserError("That username or email was just taken by another signup.")
    return user.id


def get_user_by_id(user_id):
    return db.session.get(User, user_id)


def get_user_by_username(username):
    return User.query.filter_by(username=username.strip()).first()


def get_user_by_email(email):
    return User.query.filter_by(email=email.strip().lower()).first()


def get_user_by_login(login):
    """Login can be username or email."""
    login = login.strip()
    return User.query.filter(
        db.or_(User.username == login, User.email == login.lower())
    ).first()


def verify_password(user_row, password):
    return check_password_hash(user_row.password_hash, password)


def update_profile(user_id, full_name):
    user = db.session.get(User, user_id)
    if user:
        user.full_name = full_name.strip()
        db.session.commit()


def update_password(user_id, new_password):
    user = db.session.get(User, user_id)
    if user:
        user.password_hash = generate_password_hash(new_password)
        db.session.commit()
