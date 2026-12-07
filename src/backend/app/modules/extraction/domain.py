from enum import StrEnum

PDF_MIME_TYPE = "application/pdf"
IMAGE_MIME_TYPES = frozenset({"image/png", "image/jpeg"})

MIN_TEXT_LAYER_CHARS = 50
# Fonts without a ToUnicode map extract as U+FFFD; such a text layer is unusable.
MAX_UNREADABLE_CHAR_SHARE = 0.1
POINTS_PER_INCH = 72


class PageMode(StrEnum):
    TEXT = "text"
    IMAGE = "image"


def page_mode(text: str) -> PageMode:
    chars = [c for c in text if not c.isspace()]
    if len(chars) < MIN_TEXT_LAYER_CHARS:
        return PageMode.IMAGE
    unreadable = sum(1 for c in chars if c == "�")
    if unreadable / len(chars) > MAX_UNREADABLE_CHAR_SHARE:
        return PageMode.IMAGE
    return PageMode.TEXT


def render_zoom(width_pt: float, height_pt: float, *, dpi: int, max_side_px: int) -> float:
    zoom = dpi / POINTS_PER_INCH
    longest = max(width_pt, height_pt)
    if longest <= 0:
        return zoom
    return min(zoom, max_side_px / longest)


def page_heading(number: int, page_count: int) -> str:
    return f"--- Page {number} of {page_count} ---"
