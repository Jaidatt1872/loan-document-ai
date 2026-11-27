import time
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.applicant import Applicant
from app.models.document import Document, DocumentPage, ExtractedField
from app.models.monitoring import ProcessingJob
from app.models.user import User
from app.repositories.audit import record_audit_log
from app.schemas.document import (
    ClassificationOutput,
    DocumentDetailResponse,
    DocumentProcessResponse,
    DocumentResponse,
    ExtractedFieldResponse,
    ExtractedFieldUpdate,
)
from app.services.classification.classifier import HybridDocumentClassifier
from app.services.document.storage import delete_stored_file, save_uploaded_file
from app.services.extraction.extractor import DocumentExtractor
from app.services.ocr.engine import OCREngine
from app.services.rag.pipeline import index_document_for_rag

router = APIRouter(tags=["Documents"])

_ocr_engine = OCREngine()
_classifier = HybridDocumentClassifier()
_extractor = DocumentExtractor()


@router.post(
    "/applicants/{applicant_id}/documents",
    response_model=list[DocumentResponse],
    status_code=status.HTTP_201_CREATED,
)
async def upload_documents(
    applicant_id: str,
    request: Request,
    files: list[UploadFile] = File(...),
    declared_category: str | None = Form(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[DocumentResponse]:
    """Upload one or more financial documents for an applicant with duplicate hash detection."""
    applicant = db.get(Applicant, applicant_id)
    if not applicant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Applicant not found")

    if not files:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No files provided")

    created_docs: list[Document] = []
    for upload in files:
        doc_id, stored_path, file_hash, size_bytes, mime_type = await save_uploaded_file(
            applicant_id, upload
        )

        duplicate = db.scalar(
            select(Document).where(
                Document.applicant_id == applicant_id,
                Document.file_hash == file_hash,
            )
        )
        if duplicate:
            delete_stored_file(str(stored_path))
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Duplicate document detected: '{upload.filename}' matches existing '{duplicate.original_filename}'",
            )

        doc = Document(
            id=doc_id,
            applicant_id=applicant_id,
            uploaded_by=current_user.id,
            original_filename=upload.filename or f"{doc_id}",
            stored_path=str(stored_path),
            mime_type=mime_type,
            file_size_bytes=size_bytes,
            file_hash=file_hash,
            declared_category=declared_category,
            status="uploaded",
        )
        db.add(doc)
        created_docs.append(doc)

        record_audit_log(
            db,
            user_id=current_user.id,
            action="document.upload",
            resource_type="document",
            resource_id=doc.id,
            ip_address=request.client.host if request.client else None,
            details={
                "applicant_id": applicant_id,
                "filename": doc.original_filename,
                "sha256": file_hash[:12],
            },
        )

    db.commit()
    for doc in created_docs:
        db.refresh(doc)
    return [DocumentResponse.model_validate(d) for d in created_docs]


@router.get("/applicants/{applicant_id}/documents", response_model=list[DocumentResponse])
def list_applicant_documents(
    applicant_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[DocumentResponse]:
    """List all documents uploaded for a specific applicant."""
    applicant = db.get(Applicant, applicant_id)
    if not applicant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Applicant not found")

    docs = db.scalars(
        select(Document)
        .where(Document.applicant_id == applicant_id)
        .order_by(desc(Document.created_at))
    ).all()
    return [DocumentResponse.model_validate(d) for d in docs]


@router.get("/documents/{document_id}", response_model=DocumentDetailResponse)
def get_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentDetailResponse:
    """Retrieve document metadata, OCR pages, and extracted fields."""
    doc = db.scalar(
        select(Document)
        .options(selectinload(Document.pages), selectinload(Document.extracted_fields))
        .where(Document.id == document_id)
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return DocumentDetailResponse.model_validate(doc)


@router.get("/documents/{document_id}/file")
def download_document_file(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FileResponse:
    """Serve the original uploaded file for preview."""
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    path = Path(doc.stored_path)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored file not found")
    return FileResponse(path=path, media_type=doc.mime_type, filename=doc.original_filename)


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Delete a document record and its stored file."""
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    stored_path = doc.stored_path
    record_audit_log(
        db,
        user_id=current_user.id,
        action="document.delete",
        resource_type="document",
        resource_id=doc.id,
        ip_address=request.client.host if request.client else None,
        details={"filename": doc.original_filename, "applicant_id": doc.applicant_id},
    )
    db.delete(doc)
    db.commit()
    delete_stored_file(stored_path)


@router.post("/documents/{document_id}/process", response_model=DocumentProcessResponse)
def process_document(
    document_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentProcessResponse:
    """Run OCR / native PDF extraction and hybrid classification on a document."""
    doc = db.scalar(
        select(Document)
        .options(selectinload(Document.pages), selectinload(Document.extracted_fields))
        .where(Document.id == document_id)
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    job = ProcessingJob(
        applicant_id=doc.applicant_id,
        document_id=doc.id,
        job_type="document_process",
        status="running",
        started_at=datetime.now(UTC),
    )
    db.add(job)
    doc.status = "processing"
    db.flush()

    start = time.perf_counter()
    try:
        # Clear previous pages if reprocessing
        for old_page in list(doc.pages):
            db.delete(old_page)
        db.flush()

        page_results = _ocr_engine.process_file(Path(doc.stored_path))
        full_text_parts: list[str] = []
        created_pages: list[DocumentPage] = []
        for pr in page_results:
            page_row = DocumentPage(
                document_id=doc.id,
                page_number=pr.page_number,
                extraction_method=pr.extraction_method,
                raw_text=pr.raw_text,
                ocr_confidence=pr.ocr_confidence,
                bounding_boxes=pr.bounding_boxes,
                processing_duration_ms=pr.processing_duration_ms,
            )
            db.add(page_row)
            created_pages.append(page_row)
            if pr.raw_text:
                full_text_parts.append(pr.raw_text)

        combined_text = "\n\n".join(full_text_parts)
        cls_result = _classifier.classify(combined_text)

        doc.detected_type = cls_result.document_type
        doc.classification_confidence = cls_result.confidence
        doc.classification_reason = cls_result.reason
        doc.requires_manual_review = cls_result.requires_manual_review
        doc.page_count = len(page_results)
        doc.error_message = None
        db.flush()

        extracted_fields = _extractor.extract_and_persist(db, doc, created_pages)
        index_document_for_rag(db, doc, created_pages)

        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        doc.processing_duration_ms = duration_ms
        doc.status = "processed"

        job.status = "completed"
        job.completed_at = datetime.now(UTC)
        job.duration_ms = duration_ms

        record_audit_log(
            db,
            user_id=current_user.id,
            action="document.process",
            resource_type="document",
            resource_id=doc.id,
            ip_address=request.client.host if request.client else None,
            details={
                "detected_type": doc.detected_type,
                "confidence": doc.classification_confidence,
                "page_count": doc.page_count,
                "extracted_fields_count": len(extracted_fields),
            },
        )
        db.commit()

        return DocumentProcessResponse(
            document_id=doc.id,
            status=doc.status,
            page_count=doc.page_count,
            classification=ClassificationOutput(
                document_type=cls_result.document_type,
                confidence=cls_result.confidence,
                reason=cls_result.reason,
                requires_manual_review=cls_result.requires_manual_review,
            ),
            extracted_fields_count=len(extracted_fields),
            processing_duration_ms=duration_ms,
        )
    except Exception as exc:
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        doc.status = "failed"
        doc.error_message = str(exc)
        job.status = "failed"
        job.error_message = str(exc)
        job.completed_at = datetime.now(UTC)
        job.duration_ms = duration_ms
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Document processing failed: {exc}",
        ) from exc


@router.get("/documents/{document_id}/extraction", response_model=list[ExtractedFieldResponse])
def get_document_extraction(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ExtractedFieldResponse]:
    """Retrieve extracted fields for a document."""
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    fields = db.scalars(
        select(ExtractedField).where(ExtractedField.document_id == document_id)
    ).all()
    return [ExtractedFieldResponse.model_validate(f) for f in fields]


@router.patch("/extracted-fields/{field_id}", response_model=ExtractedFieldResponse)
def update_extracted_field(
    field_id: str,
    request: Request,
    payload: ExtractedFieldUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExtractedFieldResponse:
    """Allow a loan officer to manually correct or verify an extracted field."""
    field = db.get(ExtractedField, field_id)
    if not field:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Extracted field not found")

    if payload.extracted_value is not None:
        field.extracted_value = payload.extracted_value
        field.is_manually_edited = True
    if payload.validation_status is not None:
        field.validation_status = payload.validation_status

    record_audit_log(
        db,
        user_id=current_user.id,
        action="extracted_field.manual_edit",
        resource_type="extracted_field",
        resource_id=field.id,
        ip_address=request.client.host if request.client else None,
        details={"field_name": field.field_name, "validation_status": field.validation_status},
    )
    db.commit()
    db.refresh(field)
    return ExtractedFieldResponse.model_validate(field)
