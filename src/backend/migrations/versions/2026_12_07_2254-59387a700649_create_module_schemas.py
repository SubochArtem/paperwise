"""create module schemas

Revision ID: 59387a700649
Revises:
Create Date: 2026-12-07 22:54
"""

from collections.abc import Sequence

from alembic import op

revision: str = "59387a700649"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMAS = (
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
)


def upgrade() -> None:
    for schema in SCHEMAS:
        op.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')


def downgrade() -> None:
    for schema in reversed(SCHEMAS):
        op.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
