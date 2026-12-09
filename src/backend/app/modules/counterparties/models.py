from datetime import datetime
from uuid import UUID, uuid7

from sqlalchemy import DateTime, Index, String, func, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.counterparties.domain import clean_aliases, name_keys, tax_id_key
from app.shared.db import Base


class Counterparty(Base):
    __tablename__ = "counterparties"
    __table_args__ = (
        Index(
            "uq_counterparties_owner_id_tax_id_key",
            "owner_id",
            "tax_id_key",
            unique=True,
            postgresql_where=text("tax_id_key IS NOT NULL"),
            postgresql_nulls_not_distinct=True,
        ),
        {"schema": "counterparties"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    # Each demo user (identity) has a registry of their own; null is the organization's registry.
    owner_id: Mapped[UUID | None] = mapped_column(index=True)
    name: Mapped[str] = mapped_column(String(300))
    tax_id: Mapped[str | None] = mapped_column(String(50))
    tax_id_key: Mapped[str | None] = mapped_column(String(50))
    aliases: Mapped[list[str]] = mapped_column(ARRAY(String(300)))
    # Normalized name and aliases (domain.name_keys), recomputed on every write; used for matching.
    name_keys: Mapped[list[str]] = mapped_column(ARRAY(String(300)))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    def set_identity(self, name: str, tax_id: str | None, aliases: list[str]) -> None:
        self.name = " ".join(name.split())
        self.tax_id = tax_id.strip() if tax_id and tax_id.strip() else None
        self.tax_id_key = tax_id_key(self.tax_id)
        self.aliases = clean_aliases(self.name, aliases)
        self.name_keys = name_keys(self.name, self.aliases)
