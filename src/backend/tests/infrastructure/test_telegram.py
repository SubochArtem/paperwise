from typing import Any

import pytest
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
)
from aiogram.methods import SendMessage

from app.infrastructure.telegram import BotTelegramSender, create_bot
from app.shared.telegram import TelegramChatUnavailableError, TelegramError

METHOD = SendMessage(chat_id=1, text="hi")


class RecordingBot:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[dict[str, Any]] = []

    async def send_message(self, chat_id: int, text: str, **kwargs: Any) -> None:
        self.calls.append({"chat_id": chat_id, "text": text, **kwargs})
        if self.error is not None:
            raise self.error


def sender(bot: RecordingBot) -> BotTelegramSender:
    return BotTelegramSender(bot)  # type: ignore[arg-type]


async def test_sends_reply_that_survives_a_deleted_message() -> None:
    bot = RecordingBot()

    await sender(bot).send_message(1, "hi", reply_to_message_id=5)
    await sender(bot).send_message(1, "hi")

    reply = bot.calls[0]["reply_parameters"]
    assert (reply.message_id, reply.allow_sending_without_reply) == (5, True)
    assert bot.calls[1]["reply_parameters"] is None


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (
            TelegramForbiddenError(METHOD, "bot was blocked by the user"),
            TelegramChatUnavailableError,
        ),
        (TelegramBadRequest(METHOD, "Bad Request: chat not found"), TelegramChatUnavailableError),
        (TelegramBadRequest(METHOD, "Bad Request: can't parse entities"), TelegramError),
        (TelegramNetworkError(METHOD, "timeout"), TelegramError),
    ],
)
async def test_maps_errors(error: Exception, expected: type[TelegramError]) -> None:
    with pytest.raises(expected) as raised:
        await sender(RecordingBot(error)).send_message(1, "hi")

    assert type(raised.value) is expected


def test_bot_sends_html_without_link_previews() -> None:
    bot: Bot = create_bot("123:abc")

    assert bot.default.parse_mode == "HTML"
    assert bot.default.link_preview_is_disabled is True
