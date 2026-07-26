from extensions import db
from models.db_models import File


def save_file_record(user_id, chat_id, filename, stored_path, file_type, extracted_text="", file_size_bytes=0):
    f = File(
        user_id=user_id,
        chat_id=chat_id,
        filename=filename,
        stored_path=stored_path,
        file_type=file_type,
        extracted_text=extracted_text,
        file_size_bytes=file_size_bytes,
    )
    db.session.add(f)
    db.session.commit()
    return f.id


def get_file(file_id, user_id):
    return File.query.filter_by(id=file_id, user_id=user_id).first()


def get_chat_files(chat_id):
    return File.query.filter_by(chat_id=chat_id).order_by(File.id.asc()).all()
