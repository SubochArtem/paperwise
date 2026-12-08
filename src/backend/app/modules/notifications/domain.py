import secrets
from dataclasses import dataclass
from datetime import timedelta
from typing import Literal

type Language = Literal["en", "ru"]

LINK_CODE_TTL = timedelta(minutes=15)
MAX_REASON_LENGTH = 300
# Telegram deep-link payloads allow up to 64 chars of [A-Za-z0-9_-].
MAX_LINK_CODE_LENGTH = 64


@dataclass(frozen=True)
class TelegramOrigin:
    chat_id: int
    message_id: int


def new_link_code() -> str:
    return secrets.token_urlsafe(24)


def is_link_code(value: str) -> bool:
    return 0 < len(value) <= MAX_LINK_CODE_LENGTH and all(
        c.isascii() and (c.isalnum() or c in "_-") for c in value
    )


def language_from_code(language_code: str | None) -> Language:
    return "ru" if language_code and language_code.lower().startswith(("ru", "be", "uk")) else "en"


def source_ref(origin: TelegramOrigin) -> str:
    return f"{origin.chat_id}:{origin.message_id}"


def parse_source_ref(ref: str | None) -> TelegramOrigin | None:
    if ref is None:
        return None
    chat_id, _, message_id = ref.partition(":")
    try:
        return TelegramOrigin(chat_id=int(chat_id), message_id=int(message_id))
    except ValueError:
        return None


def shorten(text: str, limit: int = MAX_REASON_LENGTH) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"
