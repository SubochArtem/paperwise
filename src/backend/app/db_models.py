"""Imports every module's ORM models so Alembic autogenerate sees the full metadata."""

from app.shared.db import Base

__all__ = ["Base"]
