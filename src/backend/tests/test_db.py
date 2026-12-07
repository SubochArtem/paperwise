from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

EXPECTED_SCHEMAS = {
    "shared",
    "documents",
    "extraction",
    "validation",
    "review",
    "counterparties",
    "export",
    "notifications",
    "analytics",
    "evals",
    "identity",
}


async def test_migrations_create_module_schemas(session: AsyncSession) -> None:
    result = await session.scalars(text("SELECT schema_name FROM information_schema.schemata"))

    assert set(result) >= EXPECTED_SCHEMAS


async def test_session_changes_are_rolled_back_between_tests_part_1(
    session: AsyncSession,
) -> None:
    await session.execute(text("CREATE TABLE shared.rollback_probe (id int)"))
    await session.commit()


async def test_session_changes_are_rolled_back_between_tests_part_2(
    session: AsyncSession,
) -> None:
    exists = await session.scalar(text("SELECT to_regclass('shared.rollback_probe') IS NOT NULL"))

    assert exists is False
