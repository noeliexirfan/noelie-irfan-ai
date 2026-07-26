from datetime import datetime
from extensions import db
from models.db_models import Chat, Message


def create_chat(user_id, title="New Chat", provider="openai", model="gpt-4o-mini"):
    chat = Chat(user_id=user_id, title=title, provider=provider, model=model)
    db.session.add(chat)
    db.session.commit()
    return chat.id


def get_chat(chat_id, user_id):
    return Chat.query.filter_by(id=chat_id, user_id=user_id).first()


def get_user_chats(user_id, search=None):
    query = Chat.query.filter_by(user_id=user_id)
    if search:
        like = f"%{search}%"
        query = query.filter(
            db.or_(
                Chat.title.ilike(like),
                Chat.messages.any(Message.content.ilike(like)),
            )
        )
    return query.order_by(Chat.updated_at.desc()).all()


def rename_chat(chat_id, user_id, title):
    chat = Chat.query.filter_by(id=chat_id, user_id=user_id).first()
    if chat:
        chat.title = title.strip()[:100]
        chat.updated_at = datetime.utcnow()
        db.session.commit()


def delete_chat(chat_id, user_id):
    chat = Chat.query.filter_by(id=chat_id, user_id=user_id).first()
    if chat:
        db.session.delete(chat)
        db.session.commit()


def touch_chat(chat_id):
    chat = db.session.get(Chat, chat_id)
    if chat:
        chat.updated_at = datetime.utcnow()
        db.session.commit()


def update_chat_provider(chat_id, user_id, provider, model):
    chat = Chat.query.filter_by(id=chat_id, user_id=user_id).first()
    if chat:
        chat.provider = provider
        chat.model = model
        db.session.commit()


def add_message(chat_id, role, content, response_time_ms=None):
    message = Message(chat_id=chat_id, role=role, content=content, response_time_ms=response_time_ms)
    db.session.add(message)
    db.session.commit()
    touch_chat(chat_id)
    return message.id


def get_messages(chat_id):
    return Message.query.filter_by(chat_id=chat_id).order_by(Message.id.asc()).all()


def delete_last_assistant_message(chat_id):
    """Used for regenerate: remove the most recent assistant message."""
    row = (
        Message.query.filter_by(chat_id=chat_id, role="assistant")
        .order_by(Message.id.desc())
        .first()
    )
    if row:
        db.session.delete(row)
        db.session.commit()
    return row
