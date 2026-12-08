class TelegramError(Exception):
    """A Telegram Bot API call failed and may succeed if retried."""


class TelegramChatUnavailableError(TelegramError):
    """The chat cannot receive messages from the bot (blocked, deleted); retrying will not help."""
