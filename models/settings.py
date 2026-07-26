from extensions import db
from models.db_models import UserSettings


def get_settings(user_id):
    row = UserSettings.query.filter_by(user_id=user_id).first()
    if row is None:
        row = UserSettings(user_id=user_id)
        db.session.add(row)
        db.session.commit()
    return row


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
