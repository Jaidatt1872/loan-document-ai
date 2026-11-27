import secrets
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.applicant import Applicant, LoanApplication
from app.models.user import User
from app.repositories.audit import record_audit_log
from app.schemas.applicant import (
    ApplicantCreate,
    ApplicantListResponse,
    ApplicantResponse,
    ApplicantUpdate,
)

router = APIRouter(prefix="/applicants", tags=["Applicants"])


def _generate_applicant_code() -> str:
    year = datetime.now(UTC).year
    suffix = secrets.token_hex(3).upper()
    return f"APP-{year}-{suffix}"


@router.get("", response_model=ApplicantListResponse)
def list_applicants(
    search: str | None = Query(default=None, max_length=120),
    loan_type: str | None = Query(default=None),
    application_status: str | None = Query(default=None),
    sort_by: str = Query(default="created_at", pattern="^(created_at|full_name|monthly_income)$"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApplicantListResponse:
    """List loan applicants with search, filtering, and sorting."""
    stmt = select(Applicant).options(
        selectinload(Applicant.loan_applications),
        selectinload(Applicant.documents),
    )

    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Applicant.full_name.ilike(pattern),
                Applicant.applicant_code.ilike(pattern),
                Applicant.email.ilike(pattern),
            )
        )

    if loan_type or application_status:
        stmt = stmt.join(LoanApplication, Applicant.id == LoanApplication.applicant_id)
        if loan_type:
            stmt = stmt.where(LoanApplication.loan_type == loan_type)
        if application_status:
            stmt = stmt.where(LoanApplication.status == application_status)
        stmt = stmt.distinct()

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = db.scalar(count_stmt) or 0

    sort_col = getattr(Applicant, sort_by)
    order_fn = asc if sort_order == "asc" else desc
    items = db.scalars(stmt.order_by(order_fn(sort_col)).offset(skip).limit(limit)).all()

    return ApplicantListResponse(
        items=[ApplicantResponse.model_validate(item) for item in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.post("", response_model=ApplicantResponse, status_code=status.HTTP_201_CREATED)
def create_applicant(
    request: Request,
    payload: ApplicantCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApplicantResponse:
    """Create a new loan applicant along with their initial loan application."""
    applicant = Applicant(
        applicant_code=_generate_applicant_code(),
        full_name=payload.full_name.strip(),
        date_of_birth=payload.date_of_birth,
        email=payload.email.lower() if payload.email else None,
        phone=payload.phone,
        address=payload.address,
        employment_type=payload.employment_type,
        employer_name=payload.employer_name,
        monthly_income=payload.monthly_income,
        created_by=current_user.id,
    )
    db.add(applicant)
    db.flush()

    loan_app = LoanApplication(
        applicant_id=applicant.id,
        loan_type=payload.loan_type,
        loan_amount_requested=payload.loan_amount_requested,
        status="pending",
        assigned_officer_id=current_user.id,
    )
    db.add(loan_app)

    record_audit_log(
        db,
        user_id=current_user.id,
        action="applicant.create",
        resource_type="applicant",
        resource_id=applicant.id,
        ip_address=request.client.host if request.client else None,
        details={"applicant_code": applicant.applicant_code, "loan_type": payload.loan_type},
    )
    db.commit()

    refreshed = db.scalar(
        select(Applicant)
        .options(selectinload(Applicant.loan_applications), selectinload(Applicant.documents))
        .where(Applicant.id == applicant.id)
    )
    return ApplicantResponse.model_validate(refreshed)


@router.get("/{applicant_id}", response_model=ApplicantResponse)
def get_applicant(
    applicant_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApplicantResponse:
    """Retrieve a single applicant with linked loan applications and documents."""
    applicant = db.scalar(
        select(Applicant)
        .options(selectinload(Applicant.loan_applications), selectinload(Applicant.documents))
        .where(Applicant.id == applicant_id)
    )
    if not applicant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Applicant not found")
    return ApplicantResponse.model_validate(applicant)


@router.patch("/{applicant_id}", response_model=ApplicantResponse)
def update_applicant(
    applicant_id: str,
    request: Request,
    payload: ApplicantUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApplicantResponse:
    """Update applicant profile or latest loan application status/notes."""
    applicant = db.scalar(
        select(Applicant)
        .options(selectinload(Applicant.loan_applications), selectinload(Applicant.documents))
        .where(Applicant.id == applicant_id)
    )
    if not applicant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Applicant not found")

    update_data = payload.model_dump(exclude_unset=True)
    app_status = update_data.pop("application_status", None)
    review_notes = update_data.pop("review_notes", None)

    for key, value in update_data.items():
        setattr(applicant, key, value)

    if (app_status is not None or review_notes is not None) and applicant.loan_applications:
        latest_app = applicant.loan_applications[-1]
        if app_status is not None:
            latest_app.status = app_status
        if review_notes is not None:
            latest_app.review_notes = review_notes

    record_audit_log(
        db,
        user_id=current_user.id,
        action="applicant.update",
        resource_type="applicant",
        resource_id=applicant.id,
        ip_address=request.client.host if request.client else None,
        details={"updated_fields": list(payload.model_dump(exclude_unset=True).keys())},
    )
    db.commit()
    db.refresh(applicant)
    return ApplicantResponse.model_validate(applicant)


@router.delete("/{applicant_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_applicant(
    applicant_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Delete an applicant and all associated documents/records."""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can delete applicant records",
        )

    applicant = db.get(Applicant, applicant_id)
    if not applicant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Applicant not found")

    record_audit_log(
        db,
        user_id=current_user.id,
        action="applicant.delete",
        resource_type="applicant",
        resource_id=applicant.id,
        ip_address=request.client.host if request.client else None,
        details={"applicant_code": applicant.applicant_code},
    )
    db.delete(applicant)
    db.commit()
