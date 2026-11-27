from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.applicant import Applicant
from app.models.user import User
from app.models.validation import ValidationResult, ValidationRule
from app.repositories.audit import record_audit_log
from app.schemas.verification import (
    ValidationResultResponse,
    ValidationRuleResponse,
    ValidationRuleUpdate,
    VerificationSummaryResponse,
)
from app.services.validation.engine import run_applicant_verification, seed_default_rules
from app.services.validation.financials import analyze_applicant_financials

router = APIRouter(tags=["Verification"])


def _group_results(
    applicant_id: str,
    rows: list[ValidationResult],
    financials: dict,
) -> VerificationSummaryResponse:
    serialized = [ValidationResultResponse.model_validate(r) for r in rows]
    return VerificationSummaryResponse(
        applicant_id=applicant_id,
        passed=[r for r in serialized if r.status == "passed"],
        failed=[r for r in serialized if r.status == "failed"],
        warnings=[r for r in serialized if r.status == "warning"],
        missing_info=[r for r in serialized if r.status == "missing_info"],
        financial_analysis=financials,
    )


@router.post("/applicants/{applicant_id}/verify", response_model=VerificationSummaryResponse)
def verify_applicant(
    applicant_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> VerificationSummaryResponse:
    """Execute cross-document validation rules and deterministic financial analysis for an applicant."""
    applicant = db.get(Applicant, applicant_id)
    if not applicant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Applicant not found")

    output = run_applicant_verification(db, applicant_id)
    record_audit_log(
        db,
        user_id=current_user.id,
        action="applicant.verify",
        resource_type="applicant",
        resource_id=applicant_id,
        ip_address=request.client.host if request.client else None,
        details={"rules_evaluated": len(output["results"])},
    )
    db.commit()
    for r in output["results"]:
        db.refresh(r)

    return _group_results(applicant_id, output["results"], output["financial_analysis"])


@router.get("/applicants/{applicant_id}/verification", response_model=VerificationSummaryResponse)
def get_verification_results(
    applicant_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> VerificationSummaryResponse:
    """Retrieve the latest verification results and financial analysis for an applicant."""
    applicant = db.get(Applicant, applicant_id)
    if not applicant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Applicant not found")

    rows = db.scalars(
        select(ValidationResult).where(ValidationResult.applicant_id == applicant_id)
    ).all()
    financials = analyze_applicant_financials(db, applicant_id)
    return _group_results(applicant_id, list(rows), financials)


@router.get("/validation-rules", response_model=list[ValidationRuleResponse])
def list_validation_rules(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ValidationRuleResponse]:
    """List configurable cross-document validation rules."""
    rules = seed_default_rules(db)
    db.commit()
    return [ValidationRuleResponse.model_validate(r) for r in rules]


@router.patch("/validation-rules/{rule_id}", response_model=ValidationRuleResponse)
def update_validation_rule(
    rule_id: str,
    payload: ValidationRuleUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
) -> ValidationRuleResponse:
    """Update a validation rule's severity, tolerance, or enabled status (Admin only)."""
    seed_default_rules(db)
    rule = db.scalar(select(ValidationRule).where(ValidationRule.rule_id == rule_id))
    if not rule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Validation rule not found")

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(rule, k, v)
    db.commit()
    db.refresh(rule)
    return ValidationRuleResponse.model_validate(rule)
