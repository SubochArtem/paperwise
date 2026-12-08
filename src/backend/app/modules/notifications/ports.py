from typing import Protocol


class TelegramSender(Protocol):
    async def send_message(
        self, chat_id: int, text: str, *, reply_to_message_id: int | None = None
    ) -> None:
        """Sends an HTML message. Raises `TelegramChatUnavailableError` or `TelegramError`."""
        ...
