import pytest

from app.modules.notifications import domain
from app.modules.notifications.domain import TelegramOrigin
from app.modules.notifications.messages import EN, RU, render, texts


def test_link_codes_fit_telegram_deep_links() -> None:
    code = domain.new_link_code()

    assert domain.is_link_code(code)
    assert code != domain.new_link_code()


@pytest.mark.parametrize("value", ["", "a" * 65, "abc def", "код", "a+b"])
def test_rejects_malformed_link_codes(value: str) -> None:
    assert not domain.is_link_code(value)


@pytest.mark.parametrize(
    ("code", "language"),
    [("ru", "ru"), ("ru-RU", "ru"), ("be", "ru"), ("en", "en"), ("de", "en"), (None, "en")],
)
def test_language_from_telegram_code(code: str | None, language: str) -> None:
    assert domain.language_from_code(code) == language


def test_source_ref_round_trip() -> None:
    origin = TelegramOrigin(chat_id=123456789, message_id=42)

    assert domain.parse_source_ref(domain.source_ref(origin)) == origin


@pytest.mark.parametrize("ref", [None, "", "abc", "1:", "mail:2"])
def test_parse_source_ref_ignores_other_refs(ref: str | None) -> None:
    assert domain.parse_source_ref(ref) is None


def test_render_escapes_html_and_shortens_reasons() -> None:
    text = render(EN.rejected, filename="<b>a&b</b>.pdf", reason="x" * 500)

    assert "&lt;b&gt;a&amp;b&lt;/b&gt;.pdf" in text
    assert text.endswith("x" * 299 + "…")


def test_texts_fall_back_to_english() -> None:
    assert texts("ru") is RU
    assert texts("fr") is EN
    assert set(RU.statuses) == set(EN.statuses)
