from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select

from app.modules.documents import public as documents
from app.modules.identity.public import CurrentUserDep
from app.modules.validation.domain import Decision, Rule, Severity
from app.modules.validation.models import ValidationIssue, ValidationRun
from app.shared.db import SessionDep

router = APIRouter(tags=["validation"])


class IssueOut(BaseModel):
    rule: Rule
    severity: Severity
    field_path: str | None
    message: str
    params: dict[str, str]


class ValidationReport(BaseModel):
    validation_run_id: UUID
    extraction_id: UUID
    decision: Decision
    created_at: datetime
    issues: list[IssueOut]


@router.get(
    "/documents/{document_id:uuid}/issues",
    responses={status.HTTP_404_NOT_FOUND: {"description": "Document has not been validated"}},
)
async def get_issues(
    document_id: UUID, session: SessionDep, user: CurrentUserDep
) -> ValidationReport:
    if await documents.get_visible_document(session, user, document_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document has not been validated")
    run = await session.scalar(
        select(ValidationRun)
        .where(ValidationRun.document_id == document_id)
        .order_by(ValidationRun.created_at.desc(), ValidationRun.id.desc())
        .limit(1)
    )
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document has not been validated")
    issues = await session.scalars(
        select(ValidationIssue).where(ValidationIssue.run_id == run.id).order_by(ValidationIssue.id)
    )
    return ValidationReport(
        validation_run_id=run.id,
        extraction_id=run.extraction_id,
        decision=Decision(run.decision),
        created_at=run.created_at,
        issues=[
            IssueOut(
                rule=Rule(issue.rule_code),
                severity=Severity(issue.severity),
                field_path=issue.field_path,
                message=issue.message,
                params=issue.params,
            )
            for issue in issues
        ],
    )
