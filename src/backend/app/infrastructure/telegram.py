from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
)
from aiogram.types import ReplyParameters

from app.shared.telegram import TelegramChatUnavailableError, TelegramError


def create_bot(token: str) -> Bot:
    return Bot(
        token=token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True),
    )


class BotTelegramSender:
    def __init__(self, bot: Bot) -> None:
        self._bot = bot

    async def send_message(
        self, chat_id: int, text: str, *, reply_to_message_id: int | None = None
    ) -> None:
        reply = (
            ReplyParameters(message_id=reply_to_message_id, allow_sending_without_reply=True)
            if reply_to_message_id is not None
            else None
        )
        try:
            await self._bot.send_message(chat_id, text, reply_parameters=reply)
        except TelegramForbiddenError as error:
            raise TelegramChatUnavailableError(error.message) from error
        except TelegramBadRequest as error:
            if "chat not found" in error.message.lower():
                raise TelegramChatUnavailableError(error.message) from error
            raise TelegramError(error.message) from error
        except (TelegramNetworkError, TelegramAPIError) as error:
            raise TelegramError(str(error)) from error


@asynccontextmanager
async def open_telegram_sender(token: str) -> AsyncIterator[BotTelegramSender]:
    bot = create_bot(token)
    try:
        yield BotTelegramSender(bot)
    finally:
        await bot.session.close()
