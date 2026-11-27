import hashlib
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/jpg",
}

MAGIC_SIGNATURES: dict[str, tuple[bytes, ...]] = {
    ".pdf": (b"%PDF-",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
}


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validate_uploaded_bytes(filename: str, content_type: str | None, data: bytes) -> str:
    """Validate extension, MIME type, file size, and magic bytes. Returns normalized extension."""
    settings = get_settings()
    if not filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Filename is required")

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: PDF, PNG, JPG, JPEG.",
        )

    if content_type and content_type.lower() not in ALLOWED_MIME_TYPES and content_type != "application/octet-stream":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported MIME type '{content_type}'.",
        )

    if len(data) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")

    if len(data) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.max_upload_size_mb} MB",
        )

    signatures = MAGIC_SIGNATURES[ext]
    if not any(data.startswith(sig) for sig in signatures):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File content does not match declared '{ext}' format",
        )

    return ext


async def save_uploaded_file(applicant_id: str, upload: UploadFile) -> tuple[str, Path, str, int, str]:
    """Read, validate, hash, and persist an uploaded file into an applicant-isolated directory.

    Returns (doc_id, stored_path, file_hash, file_size_bytes, mime_type).
    """
    data = await upload.read()
    ext = validate_uploaded_bytes(upload.filename or "", upload.content_type, data)
    file_hash = compute_sha256(data)

    doc_id = str(uuid.uuid4())
    settings = get_settings()
    applicant_dir = settings.upload_path / applicant_id
    applicant_dir.mkdir(parents=True, exist_ok=True)
    stored_path = (applicant_dir / f"{doc_id}{ext}").resolve()

    # Guard against path traversal
    if settings.upload_path.resolve() not in stored_path.parents:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid storage path")

    stored_path.write_bytes(data)
    mime = upload.content_type or ("application/pdf" if ext == ".pdf" else "image/jpeg")
    return doc_id, stored_path, file_hash, len(data), mime


def delete_stored_file(stored_path: str) -> None:
    """Safely remove a stored document file if it exists."""
    path = Path(stored_path)
    if path.exists() and path.is_file():
        path.unlink(missing_ok=True)
