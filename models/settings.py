from sqlalchemy.exc import IntegrityError
from extensions import db
from models.db_models import UserSettings


def get_settings(user_id):
    row = UserSettings.query.filter_by(user_id=user_id).first()
    if row is not None:
        return row

    # Not found — but another request/transaction may be inserting the same
    # user's settings row at the same moment (e.g. signup's own insert racing
    # a near-simultaneous page load). Try the insert, and if the unique
    # constraint on user_id rejects it because a row now exists, that's fine:
    # roll back this attempt and read the row that won the race instead of
    # raising a 500.
    row = UserSettings(user_id=user_id)
    db.session.add(row)
    try:
        db.session.commit()
        return row
    except IntegrityError:
        db.session.rollback()
        existing = UserSettings.query.filter_by(user_id=user_id).first()
        if existing is not None:
            return existing
        # Extremely unlikely (would mean the row vanished between the
        # failed insert and this re-read) — re-raise rather than silently
        # returning None, since callers assume get_settings always succeeds.
        raise


def update_settings(user_id, provider=None, model=None, temperature=None, max_tokens=None, theme=None):
    current = get_settings(user_id)
    if provider is not None:
        current.provider = provider
    if model is not None:
        current.model = model
    if temperature is not None:
        current.temperature = temperature
    if max_tokens is not None:
        current.max_tokens = max_tokens
    if theme is not None:
        current.theme = theme
    db.session.commit()
    return current
