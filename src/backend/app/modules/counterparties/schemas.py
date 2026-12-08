from datetime import datetime
from typing import Annotated, Self
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from app.modules.counterparties.models import Counterparty

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class CounterpartyIn(BaseModel):
    name: Name
    tax_id: Annotated[str, StringConstraints(strip_whitespace=True, max_length=50)] | None = None
    aliases: Annotated[list[Name], Field(max_length=50)] = []


class CounterpartyOut(BaseModel):
    id: UUID
    name: str
    tax_id: str | None
    aliases: list[str]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_model(cls, counterparty: Counterparty) -> Self:
        return cls(
            id=counterparty.id,
            name=counterparty.name,
            tax_id=counterparty.tax_id,
            aliases=counterparty.aliases,
            created_at=counterparty.created_at,
            updated_at=counterparty.updated_at,
        )
