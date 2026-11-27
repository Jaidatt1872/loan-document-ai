from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.repositories.audit import record_audit_log
from app.services.reporting.pdf_report import generate_verification_pdf

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/{applicant_id}")
def download_verification_report(
    applicant_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Generate and download a PDF preliminary verification report for an applicant."""
    try:
        pdf_bytes, filename = generate_verification_pdf(db, applicant_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    record_audit_log(
        db,
        user_id=current_user.id,
        action="report.download",
        resource_type="applicant",
        resource_id=applicant_id,
        ip_address=request.client.host if request.client else None,
        details={"filename": filename},
    )
    db.commit()

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
