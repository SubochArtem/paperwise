from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notifications.features.link_chat import find_active_link, link_chat
from app.modules.notifications.models import TelegramLink, TelegramLinkCode
from app.modules.notifications.tests.factories import add_code, add_link, add_user


async def link(session: AsyncSession, code: str, chat_id: int = 100) -> bool:
    return await link_chat(
        session,
        code,
        chat_id=chat_id,
        username="alice",
        language_code="ru-RU",
        now=datetime.now(UTC),
    )


async def test_links_chat_once_per_code(session: AsyncSession) -> None:
    user_id = await add_user(session)
    await add_code(session, user_id, "code-1")

    assert await link(session, "code-1") is True
    assert await link(session, "code-1", chat_id=200) is False

    stored = await session.get_one(TelegramLink, user_id)
    assert (stored.chat_id, stored.username, stored.language) == (100, "alice", "ru")
    assert list(await session.scalars(select(TelegramLinkCode))) == []


async def test_rejects_expired_unknown_and_malformed_codes(session: AsyncSession) -> None:
    user_id = await add_user(session)
    await add_code(session, user_id, "old", expires_in=timedelta(seconds=-1))

    assert await link(session, "old") is False
    assert await link(session, "missing") is False
    assert await link(session, "bad code") is False
    assert await session.get(TelegramLink, user_id) is None


async def test_rejects_code_of_inactive_user(session: AsyncSession) -> None:
    user_id = await add_user(session, active=False)
    await add_code(session, user_id, "code")

    assert await link(session, "code") is False


async def test_relinking_replaces_old_chat_and_old_owner(session: AsyncSession) -> None:
    alice = await add_user(session)
    bob = await add_user(session)
    await add_link(session, alice, chat_id=100)
    await add_link(session, bob, chat_id=200)
    await add_code(session, bob, "bob-code")

    assert await link(session, "bob-code", chat_id=100) is True

    links = {(row.user_id, row.chat_id) for row in await session.scalars(select(TelegramLink))}
    assert links == {(bob, 100)}


async def test_find_active_link_skips_inactive_users(session: AsyncSession) -> None:
    active = await add_user(session)
    inactive = await add_user(session, active=False)
    await add_link(session, active, chat_id=1)
    await add_link(session, inactive, chat_id=2)

    found = await find_active_link(session, 1)
    assert found is not None
    assert found.user_id == active
    assert await find_active_link(session, 2) is None
    assert await find_active_link(session, 3) is None
