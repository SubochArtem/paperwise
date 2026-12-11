import json
from collections.abc import AsyncIterator
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid7

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.evals.dataset import DatasetError, load_dataset
from app.modules.evals.features.run_eval import EvalOptions, run_eval
from app.modules.evals.models import EvalResult, EvalRun
from app.modules.evals.router import router
from app.modules.evals.schemas import RunStatus, RunSummary
from app.modules.extraction.public import CONTRACT_PROMPT_VERSION
from app.modules.identity.public import CurrentUser, Role, current_user
from app.shared.config import Settings
from app.shared.db import get_session
from app.shared.llm import ImagePart, LLMError, LLMRequest, LLMResponse, LLMUsage

INVOICE: dict[str, Any] = {
    "number": "INV-1",
    "issue_date": "2026-12-01",
    "currency": "EUR",
    "supplier": {"name": "Acme GmbH", "tax_id": "DE123456789"},
    "lines": [{"description": "Paper", "quantity": "2", "unit_price": "5", "net_amount": "10"}],
    "net_total": "10.00",
    "gross_total": "10.00",
}
OPTIONS = EvalOptions(retry_delay_seconds=0)

STAFF = CurrentUser(id=uuid7(), email="staff@example.com", role=Role.ADMIN)


class FileKeyedLLM:
    """Answers by the image bytes, so concurrent calls get the right response."""

    def __init__(self, responses: dict[bytes, list[str | LLMError]]) -> None:
        self._responses = responses

    async def complete_json(self, request: LLMRequest) -> LLMResponse:
        [image] = [part for part in request.content if isinstance(part, ImagePart)]
        response = self._responses[image.data].pop(0)
        if isinstance(response, LLMError):
            raise response
        return LLMResponse(
            text=response,
            model="fake-model",
            usage=LLMUsage(input_tokens=1000, cached_input_tokens=0, output_tokens=200),
            latency_ms=1500,
        )


def output(invoice: dict[str, Any] | None) -> str:
    return json.dumps({"doc_type": "invoice" if invoice else "other", "invoice": invoice})


def write_dataset(path: Path, samples: list[dict[str, Any]]) -> Path:
    (path / "samples").mkdir(parents=True)
    for sample in samples:
        (path / sample["file"]).write_bytes(sample["id"].encode())
    (path / "manifest.jsonl").write_text("\n".join(json.dumps(s) for s in samples) + "\n")
    (path / "dataset.json").write_text(json.dumps({"reference_date": "2026-12-08"}))
    return path


def sample(sample_id: str, **fields: Any) -> dict[str, Any]:
    return {
        "id": sample_id,
        "file": f"samples/{sample_id}.png",
        "variant": "photo",
        "doc_type": "invoice",
        "invoice": INVOICE,
        "expected_issues": [],
    } | fields


@pytest.fixture
def dataset_dir(tmp_path: Path) -> Path:
    wrong_line = INVOICE | {"lines": [INVOICE["lines"][0] | {"net_amount": "13"}]}
    return write_dataset(
        tmp_path / "synthetic",
        [
            sample("exact"),
            sample("misread", variant="scan"),
            sample("defect", invoice=wrong_line, expected_issues=["line_net_mismatch"]),
            sample("other", doc_type="other", invoice=None, expected_issues=["not_invoice"]),
            sample("broken"),
        ],
    )


def llm() -> FileKeyedLLM:
    return FileKeyedLLM(
        {
            b"exact": [LLMError("busy", retryable=True), output(INVOICE)],
            b"misread": [output(INVOICE | {"number": "INV-7"})],
            b"defect": [output(INVOICE | {"lines": [INVOICE["lines"][0] | {"net_amount": "13"}]})],
            b"other": [output(None)],
            b"broken": [LLMError("down", retryable=True)] * 3,
        }
    )


async def test_run_stores_results_and_summary(session: AsyncSession, dataset_dir: Path) -> None:
    settings = Settings(
        app_env="test",
        llm_model="test-model",
        llm_price_input_per_mtok="0.5",
        llm_price_cached_input_per_mtok="0.1",
        llm_price_output_per_mtok="2",
    )
    seen: list[str] = []

    run = await run_eval(
        session,
        llm(),
        settings,
        load_dataset(dataset_dir),
        options=EvalOptions(label="baseline", retry_delay_seconds=0),
        on_result=lambda result: seen.append(result.sample_id),
    )

    assert sorted(seen) == ["broken", "defect", "exact", "misread", "other"]
    stored = await session.get(EvalRun, run.id)
    assert stored is not None
    assert (stored.dataset, stored.model, stored.label) == ("synthetic", "test-model", "baseline")
    assert stored.status == RunStatus.COMPLETED
    assert stored.finished_at is not None
    results = {
        r.sample_id: r
        for r in await session.scalars(select(EvalResult).where(EvalResult.run_id == run.id))
    }
    assert results["exact"].exact_match
    assert results["exact"].decision == "auto"
    assert results["misread"].field_errors == [
        {"path": "number", "expected": "INV-1", "actual": "INV-7"}
    ]
    assert "line_net_mismatch" in results["defect"].issues
    assert results["defect"].decision == "review"
    assert results["defect"].expected_decision == "review"
    assert results["other"].issues == ["not_invoice"]
    assert results["broken"].decision is None
    assert results["broken"].error is not None
    assert "Gave up after 3 tries" in results["broken"].error

    summary = RunSummary.model_validate(stored.summary)
    assert summary.samples == 5
    assert summary.failed == 1
    assert summary.exact_match_rate == 0.6
    assert summary.stp_rate == 0.4  # exact + misread
    assert summary.unsafe_auto == 1  # misread
    assert summary.issue_recall == 1
    assert summary.cost_per_document == Decimal("0.0009")


async def test_dataset_errors_are_reported(tmp_path: Path) -> None:
    with pytest.raises(DatasetError, match=r"manifest\.jsonl"):
        load_dataset(tmp_path)

    write_dataset(tmp_path / "bad", [sample("x", file="samples/x.gif")])
    with pytest.raises(DatasetError, match="line 1: unsupported file type"):
        load_dataset(tmp_path / "bad")


@pytest.fixture
async def client(session: AsyncSession) -> AsyncIterator[AsyncClient]:
    app = FastAPI()
    app.include_router(router, prefix="/api")

    async def test_session() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_session] = test_session
    app.dependency_overrides[current_user] = lambda: STAFF
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def test_api_lists_and_returns_runs(
    client: AsyncClient, session: AsyncSession, dataset_dir: Path
) -> None:
    settings = Settings(app_env="test")
    run = await run_eval(session, llm(), settings, load_dataset(dataset_dir), options=OPTIONS)

    runs = (await client.get("/api/evals/runs")).json()
    detail = (await client.get(f"/api/evals/runs/{run.id}")).json()
    missing = await client.get("/api/evals/runs/00000000-0000-0000-0000-000000000000")

    assert runs["total"] >= 1
    assert runs["items"][0]["id"] == str(run.id)
    assert runs["items"][0]["summary"]["samples"] == 5
    assert detail["status"] == "completed"
    assert [r["sample_id"] for r in detail["results"]] == [
        "broken",
        "defect",
        "exact",
        "misread",
        "other",
    ]
    assert detail["results"][3]["field_errors"][0]["path"] == "number"
    assert missing.status_code == 404


CONTRACT: dict[str, Any] = {
    "number": "15/26",
    "signed_date": "2026-11-01",
    "kind": "supply",
    "subject": "Поставка бумаги",
    "supplier": {
        "name": "ООО «Ромашка»",
        "tax_id": "7707083893",
        "bank_account": "40702810000000000001",
    },
    "customer": {"name": "АО «Лютик»", "tax_id": "7728168971"},
    "currency": "RUB",
    "end_date": "2027-10-31",
    "payment_due_days": 10,
    "penalties": [
        {"payer": "supplier", "rate_percent": "0.1", "period": "day"},
        {"payer": "customer", "rate_percent": "0.1", "period": "day"},
    ],
}


async def test_contracts_are_analysed_and_scored(session: AsyncSession, tmp_path: Path) -> None:
    risky = CONTRACT | {
        "auto_renewal": True,
        "risk_flags": [{"category": "price_change", "against": "customer", "quote": "…"}],
    }
    path = write_dataset(
        tmp_path / "contracts",
        [
            sample("clean", doc_type="contract", invoice=None, contract=CONTRACT),
            sample(
                "risky",
                doc_type="contract",
                invoice=None,
                contract=risky,
                expected_issues=["auto_renewal", "risk_flag:price_change"],
            ),
        ],
    )
    classified = json.dumps({"doc_type": "contract", "invoice": None})
    jurisdiction = {"category": "jurisdiction", "quote": "…"}
    fake = FileKeyedLLM(
        {
            b"clean": [classified, json.dumps(CONTRACT | {"risk_flags": [jurisdiction]})],
            b"risky": [classified, json.dumps(risky | {"auto_renewal": None})],
        }
    )

    run = await run_eval(
        session, fake, Settings(app_env="test"), load_dataset(path), options=OPTIONS
    )

    assert run.prompt_version.endswith(f"+{CONTRACT_PROMPT_VERSION}")
    results = {
        r.sample_id: r
        for r in await session.scalars(select(EvalResult).where(EvalResult.run_id == run.id))
    }
    clean, missed = results["clean"], results["risky"]
    assert clean.exact_match
    assert (clean.decision, clean.expected_decision) == ("review", "auto")
    assert clean.unexpected_issues == ["risk_flag:jurisdiction"]
    assert clean.data is not None
    assert clean.data["number"] == "15/26"
    assert missed.missed_issues == ["auto_renewal"]
    assert missed.issues == ["risk_flag:price_change"]
    assert [e["path"] for e in missed.field_errors] == ["auto_renewal"]
    summary = RunSummary.model_validate(run.summary)
    assert summary.expected_stp_rate == 0.5
    assert summary.issue_recall == 0.5
    assert summary.unexpected_issues == {"risk_flag:jurisdiction": 1}
