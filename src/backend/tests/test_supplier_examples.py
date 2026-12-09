from uuid import uuid7

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.counterparties.models import Counterparty
from app.modules.extraction.public import Invoice, Party
from app.modules.review.models import ApprovedDocument
from app.supplier_examples import ApprovedSupplierExamples

SUPPLIER = Party(name="Acme LLC", tax_id="7707083893")


async def add_approved(session: AsyncSession, counterparty: Counterparty, number: str) -> None:
    session.add(
        ApprovedDocument(
            document_id=uuid7(),
            extraction_id=uuid7(),
            data=Invoice(number=number, supplier=SUPPLIER).model_dump(mode="json"),
            counterparty_id=counterparty.id,
            approved_by="system",
        )
    )
    await session.flush()


async def test_needs_known_supplier_with_enough_history(session: AsyncSession) -> None:
    finder = ApprovedSupplierExamples()
    assert await finder(session, SUPPLIER) == []

    counterparty = Counterparty()
    counterparty.set_identity("Acme LLC", "7707083893", [])
    session.add(counterparty)
    await session.flush()
    await add_approved(session, counterparty, "1")
    assert await finder(session, SUPPLIER) == []

    await add_approved(session, counterparty, "2")
    await add_approved(session, counterparty, "3")
    examples = await finder(session, SUPPLIER)
    assert len(examples) == 2
