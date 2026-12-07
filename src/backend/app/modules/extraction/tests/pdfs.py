import pymupdf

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
