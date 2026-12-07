import hashlib
from enum import StrEnum
from pathlib import PurePosixPath, PureWindowsPath

MAX_FILENAME_LENGTH = 255
DEFAULT_FILENAME = "document"


class DocumentStatus(StrEnum):
    RECEIVED = "received"
    EXTRACTING = "extracting"
    VALIDATING = "validating"
    NEEDS_REVIEW = "needs_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPORTED = "exported"
    FAILED = "failed"


class DocumentSource(StrEnum):
    UPLOAD = "upload"
    EMAIL = "email"
    TELEGRAM = "telegram"


_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"%PDF-", "application/pdf"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
)


def detect_mime_type(data: bytes) -> str | None:
    """Detects the type from file content; client-supplied content types are not trusted."""
    for signature, mime_type in _SIGNATURES:
        if data.startswith(signature):
            return mime_type
    return None


def file_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_key(sha256: str) -> str:
    return f"documents/{sha256[:2]}/{sha256}"


def clean_filename(filename: str | None) -> str:
    if not filename:
        return DEFAULT_FILENAME
    name = PureWindowsPath(PurePosixPath(filename).name).name.strip()
    name = "".join(char for char in name if char.isprintable())
    if len(name) > MAX_FILENAME_LENGTH:
        stem, dot, suffix = name.rpartition(".")
        if dot and len(suffix) < MAX_FILENAME_LENGTH // 2:
            name = stem[: MAX_FILENAME_LENGTH - len(suffix) - 1] + "." + suffix
        else:
            name = name[:MAX_FILENAME_LENGTH]
    return name or DEFAULT_FILENAME
