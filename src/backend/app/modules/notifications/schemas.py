from datetime import datetime

from pydantic import BaseModel


class TelegramLinkInfo(BaseModel):
    username: str | None
    linked_at: datetime


class TelegramStatus(BaseModel):
    enabled: bool
    bot_username: str | None
    link: TelegramLinkInfo | None


class TelegramLinkCodeResponse(BaseModel):
    url: str
    expires_at: datetime
