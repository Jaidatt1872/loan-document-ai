from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ChatQueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000)
    session_id: str | None = None


class CitationItem(BaseModel):
    document_id: str | None
    document_name: str | None
    document_type: str | None
    page_number: int
    similarity: float
    snippet: str


class ChatQueryResponse(BaseModel):
    session_id: str
    message_id: str
    answer: str
    citations: list[CitationItem]
    prompt_injection_detected: bool
    latency_ms: float


class ChatMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    role: str
    content: str
    citations: list[dict[str, Any]] | None
    latency_ms: float | None
    created_at: datetime


class ChatSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    applicant_id: str
    title: str
    created_at: datetime
    updated_at: datetime
