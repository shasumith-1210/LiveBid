import os
import uuid

from flask import Blueprint, current_app, request, send_from_directory
from flask_jwt_extended import current_user, jwt_required

from .auth.roles import seller_required
from .extensions import limiter

uploads_bp = Blueprint("uploads", __name__, url_prefix="/api/uploads")


def extension(head):
    """Decide the type from the file's bytes, never from its name."""
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


@uploads_bp.post("/")
@jwt_required()
@seller_required
@limiter.limit("30 per hour")
def upload():
    file = request.files.get("file")
    data = file.read(2 * 1024 * 1024 + 1) if file else b""
    kind = extension(data[:12])
    if not kind or len(data) > 2 * 1024 * 1024:
        return {"error": "Upload a JPEG, PNG or WebP image up to 2 MB"}, 400
    folder = current_app.config["UPLOAD_DIR"]
    os.makedirs(folder, exist_ok=True)
    key = f"{current_user.id}-{uuid.uuid4().hex}.{kind}"
    with open(os.path.join(folder, key), "wb") as out:
        out.write(data)
    return {"key": key}, 201


@uploads_bp.get("/<key>")
def serve(key):
    response = send_from_directory(current_app.config["UPLOAD_DIR"], key)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
