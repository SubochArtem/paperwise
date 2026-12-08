import asyncio
import json
from pathlib import Path

import structlog
from fastapi import APIRouter

from app.modules.export.schemas import GoogleSheetsAccount
from app.shared.config import SettingsDep

router = APIRouter(tags=["export"])
logger = structlog.get_logger(__name__)


@router.get("/export-targets/google-sheets-account")
async def get_google_sheets_account(settings: SettingsDep) -> GoogleSheetsAccount:
    """The service account that spreadsheets must be shared with (as Editor)."""
    key_file = settings.google_service_account_file
    if key_file is None:
        return GoogleSheetsAccount(email=None)
    try:
        email = await asyncio.to_thread(_client_email, key_file)
    except (OSError, ValueError, KeyError, TypeError) as error:
        logger.warning("google_service_account_unreadable", error=repr(error))
        return GoogleSheetsAccount(email=None)
    return GoogleSheetsAccount(email=email)


def _client_email(key_file: Path) -> str:
    return str(json.loads(key_file.read_text())["client_email"])
