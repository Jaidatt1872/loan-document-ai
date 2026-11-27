from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.applicant import Applicant
from app.models.rag import ChatMessage, ChatSession
from app.models.user import User
from app.repositories.audit import record_audit_log
from app.schemas.rag import (
    ChatMessageResponse,
    ChatQueryRequest,
    ChatQueryResponse,
    ChatSessionResponse,
)
from app.services.rag.pipeline import answer_applicant_question

router = APIRouter(tags=["RAG Assistant"])


@router.post("/applicants/{applicant_id}/chat", response_model=ChatQueryResponse)
def chat_with_applicant_documents(
    applicant_id: str,
    request: Request,
    payload: ChatQueryRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChatQueryResponse:
    """Ask a grounded question about an applicant's uploaded documents with source citations."""
    applicant = db.get(Applicant, applicant_id)
    if not applicant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Applicant not found")

    result = answer_applicant_question(
        db,
        applicant_id=applicant_id,
        user_id=current_user.id,
        question=payload.question,
        session_id=payload.session_id,
    )
    record_audit_log(
        db,
        user_id=current_user.id,
        action="rag.chat_query",
        resource_type="applicant",
        resource_id=applicant_id,
        ip_address=request.client.host if request.client else None,
        details={
            "session_id": result["session_id"],
            "citations_count": len(result["citations"]),
            "prompt_injection_detected": result["prompt_injection_detected"],
        },
    )
    db.commit()
    return ChatQueryResponse(**result)


@router.get("/applicants/{applicant_id}/chat/sessions", response_model=list[ChatSessionResponse])
def list_chat_sessions(
    applicant_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ChatSessionResponse]:
    """List RAG chat sessions for an applicant."""
    sessions = db.scalars(
        select(ChatSession)
        .where(ChatSession.applicant_id == applicant_id)
        .order_by(desc(ChatSession.updated_at))
    ).all()
    return [ChatSessionResponse.model_validate(s) for s in sessions]


@router.get("/chat/sessions/{session_id}/messages", response_model=list[ChatMessageResponse])
def list_chat_messages(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ChatMessageResponse]:
    """List messages inside a chat session."""
    session = db.get(ChatSession, session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat session not found")

    msgs = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at)
    ).all()
    return [ChatMessageResponse.model_validate(m) for m in msgs]
