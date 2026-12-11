from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.modules.contracts.domain import ContractRule, Decision, Severity, contract_state
from app.modules.contracts.models import ContractAnalysis, ContractIssue
from app.modules.contracts.schemas import ContractAnalysisOut, ContractDetail, ContractIssueOut
from app.modules.documents import public as documents
from app.modules.extraction import public as extraction
from app.modules.identity.public import CurrentUserDep
from app.modules.review import public as review
from app.shared.db import SessionDep

router = APIRouter(tags=["contracts"])

NOT_FOUND = "Contract not found"


@router.get(
    "/contracts/{document_id:uuid}",
    responses={status.HTTP_404_NOT_FOUND: {"description": NOT_FOUND}},
)
async def get_contract(
    document_id: UUID, session: SessionDep, user: CurrentUserDep
) -> ContractDetail:
    document = await documents.get_visible_document(session, user, document_id)
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    analysis = await session.scalar(
        select(ContractAnalysis)
        .where(ContractAnalysis.document_id == document_id)
        .order_by(ContractAnalysis.created_at.desc(), ContractAnalysis.id.desc())
        .limit(1)
    )
    if analysis is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    issues = await session.scalars(
        select(ContractIssue)
        .where(ContractIssue.analysis_id == analysis.id)
        .order_by(ContractIssue.id)
    )
    result = await extraction.get_extraction(session, analysis.extraction_id)
    approved = await review.get_approved_contract(session, document_id)
    return ContractDetail(
        document_id=document_id,
        filename=document.filename,
        mime_type=document.mime_type,
        analysis=ContractAnalysisOut(
            analysis_id=analysis.id,
            extraction_id=analysis.extraction_id,
            decision=Decision(analysis.decision),
            created_at=analysis.created_at,
            issues=[
                ContractIssueOut(
                    rule=ContractRule(issue.rule_code),
                    severity=Severity(issue.severity),
                    field_path=issue.field_path,
                    message=issue.message,
                    params=issue.params,
                )
                for issue in issues
            ],
        ),
        extracted=result.contract if result else None,
        approved=approved.contract if approved else None,
        state=(
            contract_state(
                approved.contract.end_date,
                approved.contract.auto_renewal,
                datetime.now(UTC).date(),
            )
            if approved
            else None
        ),
    )
