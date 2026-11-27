from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DocumentPageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    page_number: int
    extraction_method: str
    raw_text: str
    ocr_confidence: float | None
    bounding_boxes: list[dict[str, Any]] | None
    processing_duration_ms: float | None


class ExtractedFieldResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    field_name: str
    extracted_value: str | None
    normalized_value: str | None
    page_number: int | None
    evidence_snippet: str | None
    bounding_box: dict[str, Any] | list[Any] | None
    ocr_confidence: float | None
    validation_status: str
    is_manually_edited: bool


class ExtractedFieldUpdate(BaseModel):
    extracted_value: str | None = None
    validation_status: str | None = Field(default=None, pattern="^(unverified|verified|flagged|rejected)$")


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    applicant_id: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    file_hash: str
    declared_category: str | None
    detected_type: str
    classification_confidence: float | None
    classification_reason: str | None
    requires_manual_review: bool
    status: str
    page_count: int
    processing_duration_ms: float | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class DocumentDetailResponse(DocumentResponse):
    pages: list[DocumentPageResponse] = []
    extracted_fields: list[ExtractedFieldResponse] = []


class ClassificationOutput(BaseModel):
    document_type: str
    confidence: float
    reason: str
    requires_manual_review: bool


class DocumentProcessResponse(BaseModel):
    document_id: str
    status: str
    page_count: int
    classification: ClassificationOutput
    extracted_fields_count: int
    processing_duration_ms: float
