from dataclasses import dataclass
from datetime import date
from uuid import UUID

from sqlalchemy import exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.contracts.domain import (
    ContractRule,
    ContractTerms,
    Decision,
    Issue,
    analyze,
    decide,
)
from app.modules.contracts.models import RegisteredContract
from app.modules.counterparties import public as counterparties
from app.modules.documents import public as documents
from app.modules.extraction.public import Contract

__all__ = [
    "ContractCheck",
    "ContractRule",
    "ContractTerms",
    "check_contract",
    "has_contracts",
    "supplier_contracts",
]


@dataclass(frozen=True)
class ContractCheck:
    issues: list[Issue]
    decision: Decision


def check_contract(contract: Contract, *, today: date) -> ContractCheck:
    """The analysis the pipeline runs on an extracted contract; reads and stores nothing."""
    issues = analyze(contract, today=today)
    return ContractCheck(issues=issues, decision=decide(issues))


async def has_contracts(session: AsyncSession, owner_id: UUID | None) -> bool:
    """Whether one owner (None: the organization) has any approved contract."""
    query = select(
        exists().where(
            RegisteredContract.document_id.in_(documents.document_ids_owned_by(owner_id))
        )
    )
    return bool(await session.scalar(query))


async def supplier_contracts(
    session: AsyncSession, owner_id: UUID | None, name: str | None, tax_id: str | None
) -> list[ContractTerms]:
    """One owner's approved contracts with this supplier: by tax ID, or by name when either
    side has no tax ID."""
    tax_key = counterparties.tax_id_key(tax_id)
    name_key = counterparties.name_key(name)
    conditions = []
    if tax_key:
        conditions.append(RegisteredContract.supplier_tax_key == tax_key)
    if name_key:
        conditions.append(RegisteredContract.supplier_name_key == name_key)
    if not conditions:
        return []
    rows = await session.scalars(
        select(RegisteredContract).where(
            or_(*conditions),
            RegisteredContract.document_id.in_(documents.document_ids_owned_by(owner_id)),
        )
    )
    return [
        ContractTerms(
            document_id=row.document_id,
            number=row.number,
            signed_date=row.signed_date,
            currency=row.currency,
            total_amount=row.total_amount,
            amount_includes_vat=row.amount_includes_vat,
            start_date=row.start_date,
            end_date=row.end_date,
            auto_renewal=row.auto_renewal,
            customer_tax_key=row.customer_tax_key,
        )
        for row in rows
        # Same name but another tax ID is another company.
        if not (tax_key and row.supplier_tax_key and row.supplier_tax_key != tax_key)
    ]
