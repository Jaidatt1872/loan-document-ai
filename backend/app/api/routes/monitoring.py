from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.applicant import LoanApplication
from app.models.document import Document
from app.models.monitoring import EvaluationRun, ModelMetric, ProcessingJob
from app.models.user import User
from app.models.validation import ValidationResult
from app.repositories.audit import record_audit_log
from app.services.evaluation.evaluator import run_ground_truth_evaluation

router = APIRouter(tags=["Monitoring & Evaluation"])


class EvaluationRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dataset_name: str
    model_name: str
    ocr_char_accuracy: float | None
    classification_accuracy: float | None
    extraction_precision: float | None
    extraction_recall: float | None
    extraction_f1: float | None
    validation_accuracy: float | None
    rag_retrieval_relevance: float | None
    rag_answer_faithfulness: float | None
    hallucination_rate: float | None
    avg_latency_ms: float | None
    total_tokens: int
    estimated_cost_usd: float
    details: dict[str, Any] | None
    created_at: datetime


@router.get("/metrics")
def get_dashboard_metrics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Return real-time operational and AI monitoring metrics aggregated from PostgreSQL."""
    total_applications = db.scalar(select(func.count(LoanApplication.id))) or 0
    total_documents = db.scalar(select(func.count(Document.id))) or 0
    documents_processed = (
        db.scalar(select(func.count(Document.id)).where(Document.status == "processed")) or 0
    )
    documents_pending_review = (
        db.scalar(select(func.count(Document.id)).where(Document.requires_manual_review.is_(True)))
        or 0
    )
    verification_failures = (
        db.scalar(
            select(func.count(ValidationResult.id)).where(ValidationResult.status == "failed")
        )
        or 0
    )
    avg_proc_ms = db.scalar(select(func.avg(Document.processing_duration_ms))) or 0.0
    failed_jobs = (
        db.scalar(select(func.count(ProcessingJob.id)).where(ProcessingJob.status == "failed"))
        or 0
    )

    # Applications by status
    app_status_rows = db.execute(
        select(LoanApplication.status, func.count(LoanApplication.id)).group_by(
            LoanApplication.status
        )
    ).all()
    applications_by_status = [{"status": row[0], "count": row[1]} for row in app_status_rows]

    # Failures by category
    fail_cat_rows = db.execute(
        select(ValidationResult.category, func.count(ValidationResult.id))
        .where(ValidationResult.status.in_(["failed", "warning"]))
        .group_by(ValidationResult.category)
    ).all()
    failures_by_category = [{"category": row[0], "count": row[1]} for row in fail_cat_rows]

    # Documents by detected type
    doc_type_rows = db.execute(
        select(Document.detected_type, func.count(Document.id)).group_by(Document.detected_type)
    ).all()
    documents_by_type = [{"document_type": row[0], "count": row[1]} for row in doc_type_rows]

    # LLM token usage, cost, and latency by operation
    llm_totals = db.execute(
        select(
            func.coalesce(func.sum(ModelMetric.total_tokens), 0),
            func.coalesce(func.sum(ModelMetric.estimated_cost_usd), 0.0),
            func.coalesce(func.avg(ModelMetric.latency_ms), 0.0),
            func.count(ModelMetric.id),
        )
    ).one()

    op_latency_rows = db.execute(
        select(
            ModelMetric.operation,
            func.avg(ModelMetric.latency_ms),
            func.sum(ModelMetric.total_tokens),
            func.count(ModelMetric.id),
        ).group_by(ModelMetric.operation)
    ).all()
    latency_by_operation = [
        {
            "operation": row[0],
            "avg_latency_ms": round(float(row[1] or 0.0), 2),
            "total_tokens": int(row[2] or 0),
            "calls": int(row[3] or 0),
        }
        for row in op_latency_rows
    ]

    latest_eval = db.scalar(
        select(EvaluationRun).order_by(desc(EvaluationRun.created_at)).limit(1)
    )

    return {
        "summary": {
            "total_loan_applications": total_applications,
            "total_documents": total_documents,
            "documents_processed": documents_processed,
            "documents_pending_review": documents_pending_review,
            "verification_failures": verification_failures,
            "average_processing_time_ms": round(float(avg_proc_ms), 2),
            "failed_processing_jobs": failed_jobs,
            "ai_extraction_accuracy": latest_eval.extraction_f1 if latest_eval else None,
            "classification_accuracy": latest_eval.classification_accuracy if latest_eval else None,
            "ocr_accuracy": latest_eval.ocr_char_accuracy if latest_eval else None,
            "rag_retrieval_relevance": latest_eval.rag_retrieval_relevance if latest_eval else None,
            "total_llm_tokens": int(llm_totals[0]),
            "estimated_api_cost_usd": round(float(llm_totals[1]), 6),
            "avg_llm_latency_ms": round(float(llm_totals[2]), 2),
            "total_llm_calls": int(llm_totals[3]),
        },
        "charts": {
            "applications_by_status": applications_by_status,
            "failures_by_category": failures_by_category,
            "documents_by_type": documents_by_type,
            "latency_by_operation": latency_by_operation,
        },
    }


@router.get("/evaluations", response_model=list[EvaluationRunResponse])
def list_evaluations(
    limit: int = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[EvaluationRunResponse]:
    """List persisted ground-truth AI evaluation runs."""
    runs = db.scalars(
        select(EvaluationRun).order_by(desc(EvaluationRun.created_at)).limit(min(limit, 100))
    ).all()
    return [EvaluationRunResponse.model_validate(r) for r in runs]


@router.post("/evaluations/run", response_model=EvaluationRunResponse, status_code=status.HTTP_201_CREATED)
def trigger_evaluation_run(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> EvaluationRunResponse:
    """Execute the ground-truth evaluation benchmark and store measured results in PostgreSQL."""
    try:
        run = run_ground_truth_evaluation(db)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    record_audit_log(
        db,
        user_id=current_user.id,
        action="evaluation.run",
        resource_type="evaluation_run",
        resource_id=run.id,
        ip_address=request.client.host if request.client else None,
        details={"dataset": run.dataset_name, "extraction_f1": run.extraction_f1},
    )
    db.commit()
    db.refresh(run)
    return EvaluationRunResponse.model_validate(run)
