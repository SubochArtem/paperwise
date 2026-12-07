"""Imports every module's ORM models so Alembic autogenerate sees the full metadata."""

from app.modules.documents import models as _documents  # noqa: F401
from app.shared import outbox as _outbox  # noqa: F401
from app.shared.db import Base

__all__ = ["Base"]
