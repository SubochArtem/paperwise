import json
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid7

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.extraction.events import (
    ExtractionCompleted,
    ExtractionFailed,
    ExtractionStarted,
)
from app.modules.extraction.features.extract_document import ExtractDocument
from app.modules.extraction.models import Extraction, ExtractionSettings
from app.modules.extraction.prompt import (
    CONTRACT_PROMPT_VERSION,
    CONTRACT_SYSTEM_PROMPT,
    PROMPT_VERSION,
)
from app.modules.extraction.public import get_extraction
from app.modules.extraction.schemas import Contract, Invoice, Party, RiskCategory
from app.modules.extraction.tests.fakes import FakeLLMProvider, InMemoryFileStorage
from app.modules.extraction.tests.pdfs import INVOICE_TEXT, make_pdf
from app.shared.config import Settings
from app.shared.events import Event
from app.shared.llm import ImagePart, LLMError, TextPart
from app.shared.outbox import OutboxMessage

FILE_KEY = "documents/ab/abc"

INVOICE_OUTPUT: dict[str, Any] = {
    "doc_type": "invoice",
    "invoice": {
        "number": "42",
        "issue_date": "2026-12-05",
        "currency": "EUR",
        "supplier": {"name": "Acme LLC", "tax_id": "123456789"},
        "lines": [
            {
                "description": "Paper A4",
                "quantity": "10",
                "unit_price": "1 250,50",
                "net_amount": "12505.00",
                "vat_rate": "20%",
            }
        ],
        "gross_total": "15006.00",
        "confidence": 0.99,
    },
}


def started(mime_type: str = "application/pdf") -> ExtractionStarted:
    return ExtractionStarted(document_id=uuid7(), file_key=FILE_KEY, mime_type=mime_type)


def handler(
    llm: FakeLLMProvider, data: bytes | None = None, settings: Settings | None = None
) -> ExtractDocument:
    storage = InMemoryFileStorage({FILE_KEY: data if data is not None else make_pdf(INVOICE_TEXT)})
    return ExtractDocument(llm, storage, settings or Settings(app_env="test"))


async def extractions(session: AsyncSession) -> list[Extraction]:
    return list(await session.scalars(select(Extraction).order_by(Extraction.attempt)))


async def published[E: Event](session: AsyncSession, event_class: type[E]) -> list[E]:
    messages = await session.scalars(
        select(OutboxMessage).where(OutboxMessage.event_type == event_class.event_type)
    )
    return [event_class.model_validate(m.payload) for m in messages]


async def test_extracts_invoice(session: AsyncSession) -> None:
    llm = FakeLLMProvider(json.dumps(INVOICE_OUTPUT))
    event = started()

    await handler(llm)(session, event)

    [extraction] = await extractions(session)
    assert extraction.document_id == event.document_id
    assert extraction.attempt == 1
    assert extraction.doc_type == "invoice"
    assert (extraction.page_count, extraction.input_mode) == (1, "text")
    assert (extraction.model, extraction.prompt_version) == ("fake-model", PROMPT_VERSION)
    assert (extraction.tokens_in, extraction.tokens_cached, extraction.tokens_out) == (100, 0, 50)
    assert extraction.latency_ms == 10
    assert extraction.cost is None
    assert extraction.error is None

    invoice = Invoice.model_validate(extraction.data)
    assert invoice.number == "42"
    assert invoice.supplier.name == "Acme LLC"
    assert invoice.lines[0].unit_price == Decimal("1250.50")
    assert invoice.lines[0].vat_rate == Decimal(20)
    assert invoice.gross_total == Decimal("15006.00")
    assert extraction.data is not None
    assert extraction.data["gross_total"] == "15006.00"
    assert "confidence" not in extraction.data

    [completed] = await published(session, ExtractionCompleted)
    assert completed.extraction_id == extraction.id
    assert (completed.doc_type, completed.page_count) == ("invoice", 1)
    assert await published(session, ExtractionFailed) == []

    [request] = llm.requests
    assert isinstance(request.content[0], TextPart)
    assert INVOICE_TEXT in request.content[0].text


async def test_other_document_has_no_data(session: AsyncSession) -> None:
    llm = FakeLLMProvider(json.dumps({"doc_type": "other", "invoice": None}))

    await handler(llm)(session, started())

    [extraction] = await extractions(session)
    assert (extraction.doc_type, extraction.data) == ("other", None)
    [completed] = await published(session, ExtractionCompleted)
    assert completed.doc_type == "other"


CONTRACT_OUTPUT: dict[str, Any] = {
    "number": "17/2026",
    "signed_date": "2026-01-15",
    "kind": "services",
    "supplier": {"role": "Исполнитель", "name": "ООО «Вектор»", "tax_id": "7707083893"},
    "customer": {"role": "Заказчик", "name": "ООО «Ромашка»", "tax_id": "7743013902"},
    "currency": "RUB",
    "total_amount": "1 200 000,00",
    "amount_includes_vat": True,
    "vat_rate": "20%",
    "end_date": "2026-12-31",
    "auto_renewal": True,
    "payment_due_days": "10",
    "penalties": [{"payer": "customer", "rate_percent": "0,5", "period": "day"}],
    "unilateral_termination": "customer",
    "risk_flags": [
        {"category": "one_sided_penalty", "against": "customer", "quote": "Пеня 0,5 % в день"},
        {"category": "something_new", "quote": "Иной пункт"},
    ],
}


async def test_contract_gets_a_second_call_with_the_contract_prompt(
    session: AsyncSession,
) -> None:
    classified = {"doc_type": "contract", "invoice": {"number": "ignored"}}
    llm = FakeLLMProvider(json.dumps(classified), json.dumps(CONTRACT_OUTPUT))

    await handler(llm)(session, started())

    [extraction] = await extractions(session)
    assert extraction.doc_type == "contract"
    assert extraction.prompt_version == f"{PROMPT_VERSION}+{CONTRACT_PROMPT_VERSION}"
    assert (extraction.tokens_in, extraction.tokens_out, extraction.latency_ms) == (200, 100, 20)
    contract = Contract.model_validate(extraction.data)
    assert contract.total_amount == Decimal("1200000.00")
    assert contract.vat_rate == Decimal(20)
    assert contract.payment_due_days == 10
    assert contract.penalties[0].rate_percent == Decimal("0.5")
    assert [f.category for f in contract.risk_flags] == [
        RiskCategory.ONE_SIDED_PENALTY,
        RiskCategory.OTHER,
    ]
    assert llm.requests[1].system == CONTRACT_SYSTEM_PROMPT

    result = await get_extraction(session, extraction.id)
    assert result is not None
    assert (result.invoice, result.contract) == (None, contract)
    [completed] = await published(session, ExtractionCompleted)
    assert completed.doc_type == "contract"


async def test_invalid_contract_output_fails_extraction(session: AsyncSession) -> None:
    llm = FakeLLMProvider(json.dumps({"doc_type": "contract"}), json.dumps({"end_date": "soon"}))

    await handler(llm)(session, started())

    [extraction] = await extractions(session)
    assert extraction.error is not None
    assert len(await published(session, ExtractionFailed)) == 1


async def test_image_is_sent_to_the_model(session: AsyncSession) -> None:
    llm = FakeLLMProvider(json.dumps(INVOICE_OUTPUT))

    await handler(llm, b"\x89PNG-image")(session, started("image/png"))

    [extraction] = await extractions(session)
    assert extraction.input_mode == "image"
    assert llm.requests[0].content[0] == ImagePart(data=b"\x89PNG-image", mime_type="image/png")


async def test_each_run_is_a_new_attempt(session: AsyncSession) -> None:
    output = json.dumps(INVOICE_OUTPUT)
    event = started()

    await handler(FakeLLMProvider(output))(session, event)
    await handler(FakeLLMProvider(output))(session, event)

    assert [e.attempt for e in await extractions(session)] == [1, 2]


@pytest.mark.parametrize(
    ("response", "error"),
    [
        ("not json", "Invalid JSON"),
        (json.dumps({"doc_type": "receipt"}), "doc_type"),
        (json.dumps({"doc_type": "invoice", "invoice": {"issue_date": "05.12.2026"}}), "date"),
        (LLMError("DeepSeek output truncated", retryable=False), "truncated"),
    ],
)
async def test_bad_model_output_fails_extraction(
    session: AsyncSession, response: str | LLMError, error: str
) -> None:
    event = started()

    await handler(FakeLLMProvider(response))(session, event)

    [extraction] = await extractions(session)
    assert extraction.error is not None
    assert error in extraction.error
    assert extraction.doc_type is None
    [failed] = await published(session, ExtractionFailed)
    assert (failed.document_id, failed.extraction_id) == (event.document_id, extraction.id)
    assert failed.reason == extraction.error
    assert await published(session, ExtractionCompleted) == []


async def test_model_output_is_kept_when_it_does_not_parse(session: AsyncSession) -> None:
    await handler(FakeLLMProvider("not json"))(session, started())

    [extraction] = await extractions(session)
    assert extraction.model == "fake-model"
    assert extraction.raw_response == {"text": "not json"}


async def test_unreadable_file_fails_without_calling_the_model(session: AsyncSession) -> None:
    llm = FakeLLMProvider()

    await handler(llm, b"%PDF-broken")(session, started())

    [extraction] = await extractions(session)
    assert extraction.error is not None
    assert "Cannot open PDF" in extraction.error
    assert llm.requests == []
    assert len(await published(session, ExtractionFailed)) == 1


async def test_retryable_llm_error_is_raised_for_a_retry(session: AsyncSession) -> None:
    llm = FakeLLMProvider(LLMError("DeepSeek API error 503", retryable=True))

    with pytest.raises(LLMError):
        await handler(llm)(session, started())


async def test_give_up_records_failed_attempt_and_publishes_failure(
    session: AsyncSession,
) -> None:
    event = started()
    extract = handler(FakeLLMProvider(json.dumps(INVOICE_OUTPUT)))
    await extract(session, event)

    await extract.give_up(session, event, LLMError("DeepSeek API error 503", retryable=True))

    [_, extraction] = await extractions(session)
    assert extraction.attempt == 2
    assert extraction.error == "Gave up after repeated errors: DeepSeek API error 503"
    [failed] = await published(session, ExtractionFailed)
    assert (failed.extraction_id, failed.reason) == (extraction.id, extraction.error)


async def test_cost_is_stored_when_prices_are_configured(session: AsyncSession) -> None:
    settings = Settings(
        app_env="test",
        llm_price_input_per_mtok=Decimal("0.30"),
        llm_price_cached_input_per_mtok=Decimal("0.03"),
        llm_price_output_per_mtok=Decimal("1.20"),
    )

    await handler(FakeLLMProvider("not json"), settings=settings)(session, started())

    [extraction] = await extractions(session)
    # 100 input tokens * 0.30 + 50 output tokens * 1.20, per million tokens
    assert extraction.cost == Decimal("0.000090")


class StubExamples:
    def __init__(self, examples: list[Invoice]) -> None:
        self.examples = examples
        self.suppliers: list[str | None] = []

    async def __call__(
        self, session: AsyncSession, document_id: UUID, supplier: Party
    ) -> list[Invoice]:
        self.suppliers.append(supplier.name)
        return self.examples


def with_examples(llm: FakeLLMProvider, examples: StubExamples) -> ExtractDocument:
    storage = InMemoryFileStorage({FILE_KEY: make_pdf(INVOICE_TEXT)})
    return ExtractDocument(llm, storage, Settings(app_env="test"), examples)


async def test_known_supplier_gets_second_call_with_examples(session: AsyncSession) -> None:
    corrected = {**INVOICE_OUTPUT, "invoice": {**INVOICE_OUTPUT["invoice"], "number": "42-A"}}
    llm = FakeLLMProvider(json.dumps(INVOICE_OUTPUT), json.dumps(corrected))
    examples = StubExamples([Invoice(number="7", supplier=Party(name="Acme LLC"))])

    await with_examples(llm, examples)(session, started())

    first, second = llm.requests
    assert "seen before" not in first.system
    assert "seen before" in second.system
    assert '"number":"7"' in second.system
    assert '"due_date":null' in second.system
    assert examples.suppliers == ["Acme LLC"]
    [extraction] = await extractions(session)
    assert extraction.prompt_version == f"{PROMPT_VERSION}+supplier"
    assert extraction.data is not None
    assert extraction.data["number"] == "42-A"
    assert extraction.tokens_in == 200
    assert extraction.latency_ms == 20


async def test_unknown_supplier_keeps_single_call(session: AsyncSession) -> None:
    llm = FakeLLMProvider(json.dumps(INVOICE_OUTPUT))

    await with_examples(llm, StubExamples([]))(session, started())

    assert len(llm.requests) == 1
    [extraction] = await extractions(session)
    assert extraction.prompt_version == PROMPT_VERSION


async def test_supplier_memory_setting_in_db_overrides_default(session: AsyncSession) -> None:
    session.add(ExtractionSettings(supplier_memory=False))
    await session.flush()
    llm = FakeLLMProvider(json.dumps(INVOICE_OUTPUT))

    await with_examples(llm, StubExamples([Invoice(number="7")]))(session, started())

    assert len(llm.requests) == 1
