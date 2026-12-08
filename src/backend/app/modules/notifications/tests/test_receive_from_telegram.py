from uuid import uuid7

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notifications.features.receive_from_telegram import receive_from_telegram
from app.modules.notifications.models import TelegramLink
from app.modules.notifications.tests.factories import add_link, add_user
from app.modules.notifications.tests.fakes import InMemoryFileStorage

PDF = b"%PDF-1.7\n%%EOF\n"


@pytest.fixture
async def link(session: AsyncSession) -> TelegramLink:
    return await add_link(session, await add_user(session), chat_id=777, language="ru")


async def test_new_file_becomes_a_telegram_document(
    session: AsyncSession, link: TelegramLink
) -> None:
    storage = InMemoryFileStorage()
    data = PDF + uuid7().bytes

    reply = await receive_from_telegram(
        session, storage, link, data, filename="счёт <1>.pdf", message_id=42
    )

    assert reply == "Получил <b>счёт &lt;1&gt;.pdf</b>, обрабатываю. Результат пришлю сюда."
    row = (
        await session.execute(
            text("SELECT source, source_ref, status FROM documents.documents WHERE filename = :f"),
            {"f": "счёт <1>.pdf"},
        )
    ).one()
    assert tuple(row) == ("telegram", "777:42", "received")
    assert len(storage.objects) == 1


async def test_duplicate_reports_current_status(session: AsyncSession, link: TelegramLink) -> None:
    storage = InMemoryFileStorage()
    data = PDF + uuid7().bytes
    await receive_from_telegram(session, storage, link, data, filename="a.pdf", message_id=1)

    reply = await receive_from_telegram(
        session, storage, link, data, filename="b.pdf", message_id=2
    )

    assert reply == "<b>a.pdf</b> уже был получен раньше. Текущий статус: получен."


@pytest.mark.parametrize(
    ("data", "expected"),
    [(b"", "Файл пустой."), (b"hello", "Поддерживаются только файлы PDF, PNG и JPEG.")],
)
async def test_rejects_bad_files(
    session: AsyncSession, link: TelegramLink, data: bytes, expected: str
) -> None:
    reply = await receive_from_telegram(
        session, InMemoryFileStorage(), link, data, filename="x", message_id=1
    )

    assert reply == expected
