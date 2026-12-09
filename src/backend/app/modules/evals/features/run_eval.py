import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.evals.dataset import Dataset, Sample
from app.modules.evals.domain import SampleScore, score_sample, summarize
from app.modules.evals.models import EvalResult, EvalRun
from app.modules.evals.schemas import RunStatus
from app.modules.evals.supplier_history import SupplierHistory
from app.modules.extraction import public as extraction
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
        prompt_version=extraction.PROMPT_VERSION,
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
    expected = validation.check_document(sample.doc_type, sample.invoice, today=today)
    checked = (
        validation.check_document(attempt.doc_type, attempt.invoice, today=today)
        if attempt.error is None
        else None
    )
    issues = [issue.rule.value for issue in checked.issues] if checked else []
    score = score_sample(
        variant=sample.variant,
        expected_doc_type=sample.doc_type,
        expected_invoice=sample.invoice,
        expected_issues=sample.expected_issues,
        expected_decision=expected.decision.value,
        doc_type=attempt.doc_type,
        invoice=attempt.invoice,
        issues=issues,
        decision=checked.decision.value if checked else None,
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
        decision=score.decision,
        expected_decision=score.expected_decision,
        data=attempt.invoice.model_dump(mode="json") if attempt.invoice else None,
        model=attempt.model,
        tokens_in=usage.input_tokens if usage else None,
        tokens_cached=usage.cached_input_tokens if usage else None,
        tokens_out=usage.output_tokens if usage else None,
        cost=attempt.cost,
        latency_ms=attempt.latency_ms,
        error=attempt.error,
    )
    return result, score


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
