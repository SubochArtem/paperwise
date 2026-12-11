from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import func, select

from app.modules.contracts.domain import contract_state
from app.modules.contracts.models import RegisteredContract
from app.modules.contracts.schemas import ContractSummary
from app.modules.documents import public as documents
from app.modules.identity.public import CurrentUserDep
from app.shared.db import SessionDep

router = APIRouter(tags=["contracts"])

MAX_LIMIT = 200


class ContractList(BaseModel):
    items: list[ContractSummary]
    total: int


@router.get("/contracts")
async def list_contracts(
    session: SessionDep,
    user: CurrentUserDep,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ContractList:
    """Approved contracts, the ones ending soonest first; open-ended ones last."""
    query = select(RegisteredContract)
    if (visible := documents.visible_document_ids(user)) is not None:
        query = query.where(RegisteredContract.document_id.in_(visible))
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    rows = list(
        await session.scalars(
            query.order_by(
                RegisteredContract.end_date.asc().nulls_last(),
                RegisteredContract.document_id,
            )
            .limit(limit)
            .offset(offset)
        )
    )
    docs = await documents.get_documents(session, {r.document_id for r in rows})
    today = datetime.now(UTC).date()
    return ContractList(
        items=[
            ContractSummary(
                document_id=row.document_id,
                filename=doc.filename if (doc := docs.get(row.document_id)) else None,
                number=row.number,
                signed_date=row.signed_date,
                subject=row.subject,
                supplier_name=row.supplier_name,
                customer_name=row.customer_name,
                currency=row.currency,
                total_amount=row.total_amount,
                start_date=row.start_date,
                end_date=row.end_date,
                auto_renewal=row.auto_renewal,
                state=contract_state(row.end_date, row.auto_renewal, today),
                approved_at=row.approved_at,
            )
            for row in rows
        ],
        total=total or 0,
    )
