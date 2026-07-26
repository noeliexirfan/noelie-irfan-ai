import os
import uuid
from werkzeug.utils import secure_filename
from flask import current_app


def allowed_file(filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return ext in current_app.config["ALLOWED_EXTENSIONS"], ext


def is_image(ext):
    return ext.lower() in current_app.config["IMAGE_EXTENSIONS"]


def save_upload(file_storage):
    """Saves the uploaded file to disk with a unique name. Returns (stored_path, ext, safe_name)."""
    original_name = secure_filename(file_storage.filename)
    ext = original_name.rsplit(".", 1)[-1].lower() if "." in original_name else ""
    unique_name = f"{uuid.uuid4().hex}_{original_name}"
    folder = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(folder, exist_ok=True)
    stored_path = os.path.join(folder, unique_name)
    file_storage.save(stored_path)
    return stored_path, ext, original_name


def extract_text(stored_path, ext):
    """Extract text content from pdf/docx/txt files. Returns '' for images or on failure."""
    ext = ext.lower()
    try:
        if ext == "txt":
            with open(stored_path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()[:20000]

        if ext == "pdf":
            from pypdf import PdfReader

            reader = PdfReader(stored_path)
            text_parts = []
            for page in reader.pages[:50]:  # cap pages for safety
                text_parts.append(page.extract_text() or "")
            return "\n".join(text_parts)[:20000]

        if ext == "docx":
            import docx

            doc = docx.Document(stored_path)
            paragraphs = [p.text for p in doc.paragraphs]
            return "\n".join(paragraphs)[:20000]

    except Exception as e:
        return f"[Could not extract text from file: {e}]"

    return ""
