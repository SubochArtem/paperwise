import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.contracts import public as contracts
from app.modules.evals.dataset import Dataset, Sample
from app.modules.evals.domain import SampleScore, score_sample, summarize
from app.modules.evals.models import EvalResult, EvalRun
from app.modules.evals.schemas import RunStatus
from app.modules.evals.supplier_history import SupplierHistory
from app.modules.extraction import public as extraction
from app.modules.extraction.public import Contract, DocType, Invoice
from app.modules.validation import public as validation
from app.shared.config import Settings
from app.shared.llm import LLMError

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class EvalOptions:
    label: str | None = None
    concurrency: int = 4
    max_tries: int = 3
    retry_delay_seconds: float = 2.0
    # Shows other samples of the same supplier (ground truth) to the model, like supplier memory.
    supplier_memory: bool = False


type ResultCallback = Callable[[EvalResult], None]


async def run_eval(
    session: AsyncSession,
    llm: extraction.LLMProvider,
    settings: Settings,
    dataset: Dataset,
    *,
    options: EvalOptions = EvalOptions(),
    on_result: ResultCallback | None = None,
) -> EvalRun:
    """Extracts and validates every sample like the pipeline does, committing each result."""
    run = EvalRun(
        dataset=dataset.name,
        dataset_options=dataset.options,
        model=settings.llm_model,
        prompt_version=_prompt_version(dataset),
        label=options.label,
        status=RunStatus.RUNNING,
        sample_count=len(dataset.samples),
    )
    session.add(run)
    await session.commit()

    history = SupplierHistory(dataset.samples) if options.supplier_memory else None
    today = dataset.reference_date or datetime.now(UTC).date()
    semaphore = asyncio.Semaphore(options.concurrency)
    # AsyncSession must not be used concurrently; only the LLM calls run in parallel.
    lock = asyncio.Lock()
    scores: list[SampleScore] = []

    async def evaluate(sample: Sample) -> None:
        async with semaphore:
            result, score = await _evaluate(sample, llm, settings, today, options, history=history)
        result.run_id = run.id
        async with lock:
            session.add(result)
            await session.commit()
        scores.append(score)
        if on_result is not None:
            on_result(result)

    try:
        async with asyncio.TaskGroup() as tasks:
            for sample in dataset.samples:
                tasks.create_task(evaluate(sample))
    except BaseException as e:
        await session.rollback()
        run.status = RunStatus.FAILED
        run.error = repr(e.exceptions[0] if isinstance(e, BaseExceptionGroup) else e)
        run.finished_at = datetime.now(UTC)
        await session.commit()
        raise

    run.summary = summarize(scores).model_dump(mode="json")
    run.status = RunStatus.COMPLETED
    run.finished_at = datetime.now(UTC)
    await session.commit()
    return run


async def _evaluate(
    sample: Sample,
    llm: extraction.LLMProvider,
    settings: Settings,
    today: date,
    options: EvalOptions,
    *,
    history: SupplierHistory | None,
) -> tuple[EvalResult, SampleScore]:
    data = await asyncio.to_thread(sample.path.read_bytes)
    attempt = await _extract(llm, data, sample, settings, options, history=history)
    truth_issues, expected_decision = _check(sample.doc_type, sample.document, today)
    if unraised := [rule for rule in sample.expected_issues if rule not in truth_issues]:
        # The dataset and the rules disagree: the generator or the rules changed.
        logger.warning("eval_truth_mismatch", sample_id=sample.id, unraised=unraised)
    issues: list[str] = []
    decision: str | None = None
    document = attempt.contract if attempt.doc_type is DocType.CONTRACT else attempt.invoice
    if attempt.error is None:
        issues, decision = _check(attempt.doc_type, document, today)
    score = score_sample(
        variant=sample.variant,
        expected_doc_type=sample.doc_type,
        expected=sample.document,
        expected_issues=sample.expected_issues,
        truth_issues=truth_issues,
        expected_decision=expected_decision,
        doc_type=attempt.doc_type,
        document=document,
        issues=issues,
        decision=decision,
        cost=attempt.cost,
        latency_ms=attempt.latency_ms,
    )
    logger.info(
        "eval_sample_done",
        sample_id=sample.id,
        exact_match=score.exact_match,
        decision=score.decision,
        error=attempt.error,
    )
    usage = attempt.usage
    result = EvalResult(
        sample_id=sample.id,
        file=sample.file,
        attributes=sample.attributes,
        expected_doc_type=sample.doc_type.value,
        doc_type=attempt.doc_type.value if attempt.doc_type else None,
        input_mode=attempt.input_mode.value if attempt.input_mode else None,
        fields_total=score.fields_total,
        field_accuracy=Decimal(str(score.field_accuracy))
        if score.field_accuracy is not None
        else None,
        exact_match=score.exact_match,
        field_errors=[error.model_dump() for error in score.field_errors],
        expected_issues=score.expected_issues,
        issues=score.issues,
        missed_issues=score.missed_issues,
        unexpected_issues=score.unexpected_issues,
        decision=score.decision,
        expected_decision=score.expected_decision,
        data=document.model_dump(mode="json") if document else None,
        model=attempt.model,
        tokens_in=usage.input_tokens if usage else None,
        tokens_cached=usage.cached_input_tokens if usage else None,
        tokens_out=usage.output_tokens if usage else None,
        cost=attempt.cost,
        latency_ms=attempt.latency_ms,
        error=attempt.error,
    )
    return result, score


def _prompt_version(dataset: Dataset) -> str:
    if any(sample.doc_type is DocType.CONTRACT for sample in dataset.samples):
        return f"{extraction.PROMPT_VERSION}+{extraction.CONTRACT_PROMPT_VERSION}"
    return extraction.PROMPT_VERSION


def _check(
    doc_type: DocType | None, document: Invoice | Contract | None, today: date
) -> tuple[list[str], str]:
    """Issue codes and decision of the checks the pipeline runs on this kind of document.

    A contract's risk flags become `risk_flag:<category>`, so each kind of risk is scored.
    """
    if doc_type is DocType.CONTRACT:
        contract = document if isinstance(document, Contract) else Contract()
        checked = contracts.check_contract(contract, today=today)
        codes = [
            f"{issue.rule.value}:{issue.params['category']}"
            if issue.rule is contracts.ContractRule.RISK_FLAG
            else issue.rule.value
            for issue in checked.issues
        ]
        return codes, checked.decision.value
    invoice = document if isinstance(document, Invoice) else None
    result = validation.check_document(doc_type, invoice, today=today)
    return [issue.rule.value for issue in result.issues], result.decision.value


async def _extract(
    llm: extraction.LLMProvider,
    data: bytes,
    sample: Sample,
    settings: Settings,
    options: EvalOptions,
    *,
    history: SupplierHistory | None,
) -> extraction.ExtractionAttempt:
    find_examples = history.finder(sample) if history is not None else None
    for attempt in range(1, options.max_tries + 1):
        try:
            return await extraction.extract_file(
                llm, data, sample.mime_type, settings, find_examples
            )
        except LLMError as e:
            if attempt == options.max_tries:
                return extraction.ExtractionAttempt(error=f"Gave up after {attempt} tries: {e}")
            logger.warning("eval_llm_retry", sample_id=sample.id, error=str(e))
            await asyncio.sleep(options.retry_delay_seconds * 2 ** (attempt - 1))
    raise AssertionError("unreachable")
