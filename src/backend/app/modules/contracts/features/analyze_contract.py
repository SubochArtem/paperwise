from datetime import UTC, datetime

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.contracts.domain import analyze, decide
from app.modules.contracts.events import ContractAnalyzed
from app.modules.contracts.models import ContractAnalysis, ContractIssue
from app.modules.extraction import public as extraction
from app.modules.extraction.events import ExtractionCompleted
from app.shared.outbox import publish

logger = structlog.get_logger(__name__)


async def analyze_contract(session: AsyncSession, event: ExtractionCompleted) -> None:
    if event.doc_type != extraction.DocType.CONTRACT:
        return
    result = await extraction.get_extraction(session, event.extraction_id)
    if result is None or result.contract is None:
        raise LookupError(f"Extraction {event.extraction_id} has no contract")

    issues = analyze(result.contract, today=datetime.now(UTC).date())
    decision = decide(issues)
    analysis = ContractAnalysis(
        document_id=event.document_id, extraction_id=event.extraction_id, decision=decision
    )
    session.add(analysis)
    await session.flush()
    session.add_all(
        ContractIssue(
            analysis_id=analysis.id,
            rule_code=issue.rule,
            severity=issue.severity,
            field_path=issue.field_path,
            message=issue.message,
            params=dict(issue.params),
        )
        for issue in issues
    )
    logger.info(
        "contract_analyzed",
        document_id=str(event.document_id),
        decision=decision,
        issues=[issue.rule.value for issue in issues],
    )
    publish(
        session,
        ContractAnalyzed(
            document_id=event.document_id,
            extraction_id=event.extraction_id,
            analysis_id=analysis.id,
            decision=decision.value,
        ),
    )
