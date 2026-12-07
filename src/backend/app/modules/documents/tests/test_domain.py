import pytest

from app.modules.documents import domain


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (b"%PDF-1.7\n...", "application/pdf"),
        (b"\x89PNG\r\n\x1a\n\x00\x00", "image/png"),
        (b"\xff\xd8\xff\xe0\x00\x10JFIF", "image/jpeg"),
        (b"PK\x03\x04", None),
        (b"<html>", None),
        (b"", None),
    ],
)
def test_detect_mime_type(data: bytes, expected: str | None) -> None:
    assert domain.detect_mime_type(data) == expected


def test_file_key_is_content_addressed() -> None:
    sha256 = domain.file_hash(b"invoice")

    assert len(sha256) == 64
    assert domain.file_key(sha256) == f"documents/{sha256[:2]}/{sha256}"


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("invoice.pdf", "invoice.pdf"),
        ("../../etc/passwd", "passwd"),
        ("C:\\Users\\me\\scan 01.jpg", "scan 01.jpg"),
        ("  bad\x00name\n.pdf ", "badname.pdf"),
        ("", "document"),
        (None, "document"),
        ("dir/", "dir"),
    ],
)
def test_clean_filename(filename: str | None, expected: str) -> None:
    assert domain.clean_filename(filename) == expected


def test_clean_filename_truncates_and_keeps_extension() -> None:
    name = domain.clean_filename("a" * 300 + ".pdf")

    assert len(name) == domain.MAX_FILENAME_LENGTH
    assert name.endswith(".pdf")
