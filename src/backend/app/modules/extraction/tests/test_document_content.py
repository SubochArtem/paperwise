import pymupdf
import pytest

from app.modules.extraction.document_content import (
    RENDER_MIME_TYPE,
    DocumentContent,
    DocumentContentError,
    load_document_content,
)
from app.modules.extraction.domain import PageMode
from app.modules.extraction.tests.pdfs import A4, INVOICE_TEXT, make_pdf
from app.shared.llm import ImagePart, TextPart


def load(data: bytes, mime_type: str = "application/pdf", max_pages: int = 20) -> DocumentContent:
    return load_document_content(data, mime_type, max_pages=max_pages, dpi=72, max_side_px=1000)


def test_text_pdf_is_sent_as_text() -> None:
    content = load(make_pdf(INVOICE_TEXT))

    assert content.page_count == 1
    assert content.page_modes == (PageMode.TEXT,)
    assert content.parts == (TextPart(f"--- Page 1 of 1 ---\n{INVOICE_TEXT}"),)


def test_text_keeps_content_stream_order() -> None:
    pdf = pymupdf.open()
    page = pdf.new_page(width=A4[0], height=A4[1])
    page.insert_text((50, 72), "Supplier Acme LLC")
    page.insert_text((400, 72), "Street 5, Town")
    page.insert_text((400, 84), "Tax ID: 123")
    page.insert_text((50, 200), "Total payable: 1 250,50 EUR, due within thirty days")
    data = pdf.tobytes()
    pdf.close()

    (part,) = load(data).parts

    assert isinstance(part, TextPart)
    assert part.text.index("Acme LLC") < part.text.index("Street 5") < part.text.index("Tax ID")
    assert [line for line in part.text.splitlines() if "Acme" in line] == ["Supplier Acme LLC"]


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
