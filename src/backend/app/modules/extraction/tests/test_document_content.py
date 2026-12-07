import pymupdf
import pytest

from app.modules.extraction.document_content import (
    RENDER_MIME_TYPE,
    DocumentContent,
    DocumentContentError,
    load_document_content,
)
from app.modules.extraction.domain import PageMode
from app.shared.llm import ImagePart, TextPart

INVOICE_TEXT = "Invoice No 42 dated 2026-12-05. Supplier: Acme LLC. Total: 1 250,50 EUR."
A4 = (595, 842)


def make_pdf(*pages: str | None, size: tuple[int, int] = A4) -> bytes:
    """Each page is text, or None for a scan-like page holding only an image."""
    pdf = pymupdf.open()
    for content in pages:
        page = pdf.new_page(width=size[0], height=size[1])
        if content is None:
            pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 50, 50), False)
            pixmap.clear_with(200)
            page.insert_image(page.rect, pixmap=pixmap)
        else:
            page.insert_text((50, 72), content)
    data: bytes = pdf.tobytes()
    pdf.close()
    return data


def load(data: bytes, mime_type: str = "application/pdf", max_pages: int = 20) -> DocumentContent:
    return load_document_content(data, mime_type, max_pages=max_pages, dpi=72, max_side_px=1000)


def test_text_pdf_is_sent_as_text() -> None:
    content = load(make_pdf(INVOICE_TEXT))

    assert content.page_count == 1
    assert content.page_modes == (PageMode.TEXT,)
    assert content.parts == (TextPart(f"--- Page 1 of 1 ---\n{INVOICE_TEXT}"),)


def test_scanned_pdf_is_rendered_to_jpeg() -> None:
    content = load(make_pdf(None))

    assert content.page_modes == (PageMode.IMAGE,)
    heading, image = content.parts
    assert heading == TextPart("--- Page 1 of 1 ---")
    assert isinstance(image, ImagePart)
    assert image.mime_type == RENDER_MIME_TYPE
    rendered = pymupdf.Pixmap(image.data)
    assert (rendered.width, rendered.height) == A4


def test_large_page_is_downscaled() -> None:
    content = load(make_pdf(None, size=(3000, 1500)))

    image = content.parts[1]
    assert isinstance(image, ImagePart)
    rendered = pymupdf.Pixmap(image.data)
    assert (rendered.width, rendered.height) == (1000, 500)


def test_mixed_pdf_keeps_page_order() -> None:
    content = load(make_pdf(INVOICE_TEXT, None, INVOICE_TEXT))

    assert content.page_count == 3
    assert content.page_modes == (PageMode.TEXT, PageMode.IMAGE, PageMode.TEXT)
    assert [type(part) for part in content.parts] == [TextPart, TextPart, ImagePart, TextPart]
    assert content.parts[1] == TextPart("--- Page 2 of 3 ---")
    assert isinstance(content.parts[3], TextPart)
    assert content.parts[3].text.startswith("--- Page 3 of 3 ---\n")


@pytest.mark.parametrize("mime_type", ["image/png", "image/jpeg"])
def test_image_is_passed_through(mime_type: str) -> None:
    content = load(b"image-bytes", mime_type)

    assert content.page_count == 1
    assert content.page_modes == (PageMode.IMAGE,)
    assert content.parts == (ImagePart(data=b"image-bytes", mime_type=mime_type),)


def test_too_many_pages() -> None:
    with pytest.raises(DocumentContentError, match="3 pages, the limit is 2"):
        load(make_pdf(INVOICE_TEXT, INVOICE_TEXT, INVOICE_TEXT), max_pages=2)


def test_broken_pdf() -> None:
    with pytest.raises(DocumentContentError, match="Cannot open PDF"):
        load(b"%PDF-1.7 not really a pdf")


def test_password_protected_pdf() -> None:
    pdf = pymupdf.open()
    pdf.new_page().insert_text((50, 72), INVOICE_TEXT)
    data = pdf.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="user", owner_pw="owner")

    with pytest.raises(DocumentContentError, match="password-protected"):
        load(data)


def test_unsupported_type() -> None:
    with pytest.raises(DocumentContentError, match="Unsupported file type"):
        load(b"GIF89a", "image/gif")
