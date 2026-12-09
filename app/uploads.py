from pathlib import Path
from io import BytesIO
from .extensions import db
from .models import StoredImage
from uuid import uuid4
from flask import current_app
from PIL import Image, ImageOps, UnidentifiedImageError
import warnings
import re
from werkzeug.exceptions import BadRequest

Image.MAX_IMAGE_PIXELS = 16_000_000


def save_image(upload, purpose="reports"):
    """Re-encode images, stripping metadata and avoiding user-controlled filenames.

    Returns a private stored name or None. Caller must commit DB separately.
    """
    if not upload or not upload.filename:
        return None
    if purpose not in {"reports", "evidence"}:
        raise ValueError("Invalid upload purpose")
    if Path(upload.filename).suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
        raise BadRequest("Images must be JPG, PNG or WEBP.")
    try:
        upload.stream.seek(0)
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            test = Image.open(upload.stream)
        with test:
            if test.format not in {"JPEG", "PNG", "WEBP"}:
                raise BadRequest("Unsupported image format.")
            test.verify()
        upload.stream.seek(0)
        with Image.open(upload.stream) as source:
            source = ImageOps.exif_transpose(source)
            source.thumbnail((1200, 1200))
            image = source.convert("RGB")
            folder = Path(current_app.config["UPLOAD_ROOT"]) / purpose
            filename = f"{uuid4().hex}.webp"
            if current_app.config["UPLOAD_STORAGE"] == "database":
                buffer = BytesIO()
                image.save(buffer, format="WEBP", quality=78, method=4)
                content = buffer.getvalue()
                if len(content) > 1024 * 1024:
                    raise BadRequest("Image is too large after compression.")
                db.session.add(StoredImage(filename=filename, purpose=purpose, content=content))
            else:
                folder.mkdir(parents=True, exist_ok=True)
                image.save(folder / filename, format="WEBP", quality=78, method=4)
            return filename
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise BadRequest("The uploaded file is not a valid image.")


def image_path(purpose, filename):
    if purpose not in {"reports", "evidence"} or not filename or not re.fullmatch(r"[0-9a-f]{32}\.webp", filename):
        raise BadRequest("Invalid file path")
    return Path(current_app.config["UPLOAD_ROOT"]) / purpose / filename


def open_image(purpose, filename):
    path = image_path(purpose, filename)
    if current_app.config["UPLOAD_STORAGE"] == "database":
        row = db.session.get(StoredImage, filename)
        if row and row.purpose == purpose:
            return BytesIO(row.content)
    return path if path.is_file() else None


def delete_database_image(purpose, filename):
    """Remove a replaced database image in the same transaction as its report."""
    if filename and current_app.config["UPLOAD_STORAGE"] == "database":
        row = db.session.get(StoredImage, filename)
        if row is not None and row.purpose == purpose:
            db.session.delete(row)
