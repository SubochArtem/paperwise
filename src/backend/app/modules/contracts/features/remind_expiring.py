from collections import defaultdict
from datetime import date, timedelta
from uuid import UUID

import structlog
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.contracts.domain import REMINDER_DAYS, reminder_due
from app.modules.contracts.events import ContractExpiring
from app.modules.contracts.models import ContractReminder, RegisteredContract
from app.modules.documents import public as documents
from app.shared.outbox import publish

logger = structlog.get_logger(__name__)


async def remind_expiring(session: AsyncSession, today: date) -> int:
    """Publishes `ContractExpiring` for the organization's contracts that reached a reminder
    threshold. Demo users' contracts get none: demo accounts cannot link Telegram."""
    horizon = today + timedelta(days=max(REMINDER_DAYS))
    contracts = list(
        await session.scalars(
            select(RegisteredContract)
            .where(
                RegisteredContract.end_date.between(today, horizon),
                RegisteredContract.auto_renewal.is_not(True),
                RegisteredContract.document_id.in_(documents.document_ids_owned_by(None)),
            )
            .order_by(RegisteredContract.end_date, RegisteredContract.document_id)
        )
    )
    sent: defaultdict[UUID, set[int]] = defaultdict(set)
    rows = await session.execute(
        select(ContractReminder.document_id, ContractReminder.days_before).where(
            ContractReminder.document_id.in_([c.document_id for c in contracts])
        )
    )
    for document_id, days_before in rows:
        sent[document_id].add(days_before)

    published = 0
    for contract in contracts:
        end_date = contract.end_date
        due = reminder_due(end_date, contract.auto_renewal, today, sent[contract.document_id])
        if end_date is None or due is None:
            continue
        # A concurrent run that already claimed this reminder makes the insert a no-op.
        claimed = await session.scalar(
            insert(ContractReminder)
            .values(document_id=contract.document_id, days_before=due)
            .on_conflict_do_nothing()
            .returning(ContractReminder.document_id)
        )
        if claimed is None:
            continue
        publish(
            session,
            ContractExpiring(
                document_id=contract.document_id,
                number=contract.number,
                supplier_name=contract.supplier_name,
                end_date=end_date,
                days_left=(end_date - today).days,
            ),
        )
        published += 1
    await session.commit()
    if published:
        logger.info("contract_reminders_published", count=published)
    return published
