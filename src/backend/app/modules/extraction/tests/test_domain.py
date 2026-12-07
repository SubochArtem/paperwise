import pytest

from app.modules.extraction.domain import (
    MIN_TEXT_LAYER_CHARS,
    InputMode,
    PageMode,
    input_mode,
    normalize_amount,
    normalize_rate,
    page_heading,
    page_mode,
    render_zoom,
)


def test_page_with_enough_text_is_sent_as_text() -> None:
    assert page_mode("Invoice No 42 " * 10) is PageMode.TEXT


@pytest.mark.parametrize("text", ["", "   \n\t ", "Page 1", "x" * (MIN_TEXT_LAYER_CHARS - 1)])
def test_page_with_little_text_is_rendered(text: str) -> None:
    assert page_mode(text) is PageMode.IMAGE


def test_whitespace_does_not_count_as_text() -> None:
    assert page_mode(" ".join("x" * (MIN_TEXT_LAYER_CHARS - 1))) is PageMode.IMAGE


def test_page_with_unmapped_glyphs_is_rendered() -> None:
    assert page_mode("Invoice " * 10 + "�" * 20) is PageMode.IMAGE


def test_few_unmapped_glyphs_are_tolerated() -> None:
    assert page_mode("Invoice " * 10 + "�") is PageMode.TEXT


def test_zoom_follows_dpi_for_regular_pages() -> None:
    assert render_zoom(595, 842, dpi=144, max_side_px=2000) == 2.0


def test_zoom_is_capped_for_large_pages() -> None:
    zoom = render_zoom(2000, 4000, dpi=150, max_side_px=2000)
    assert zoom == 0.5


def test_zoom_for_degenerate_page() -> None:
    assert render_zoom(0, 0, dpi=72, max_side_px=2000) == 1.0


def test_page_heading() -> None:
    assert page_heading(2, 3) == "--- Page 2 of 3 ---"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("1250.50", "1250.50"),
        ("1 250,50", "1250.50"),
        ("1\N{NO-BREAK SPACE}250,50", "1250.50"),
        ("1.250,50", "1250.50"),
        ("1,250.50", "1250.50"),
        ("1'250.50", "1250.50"),
        ("12,5", "12.5"),
        ("", None),
        (" ", None),
        (12.5, 12.5),
        (None, None),
    ],
)
def test_normalize_amount(value: object, expected: object) -> None:
    assert normalize_amount(value) == expected


@pytest.mark.parametrize(("value", "expected"), [("20%", "20"), (" 10 % ", "10"), ("0", "0")])
def test_normalize_rate(value: str, expected: str) -> None:
    assert normalize_rate(value) == expected


@pytest.mark.parametrize(
    ("modes", "expected"),
    [
        ([PageMode.TEXT, PageMode.TEXT], InputMode.TEXT),
        ([PageMode.IMAGE], InputMode.IMAGE),
        ([PageMode.TEXT, PageMode.IMAGE], InputMode.MIXED),
    ],
)
def test_input_mode(modes: list[PageMode], expected: InputMode) -> None:
    assert input_mode(modes) is expected
