import re
import time
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.document import Document, DocumentPage
from app.models.rag import ChatMessage, ChatSession, RagChunk
from app.services.llm.base import BaseLLMProvider
from app.services.llm.prompts import DOCUMENT_QA_SYSTEM_PROMPT
from app.services.llm.providers import get_llm_provider
from app.services.llm.telemetry import record_model_metric
from app.services.rag.chunker import chunk_pages
from app.services.rag.vector_store import ApplicantVectorStore

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"automatically\s+approve\s+this\s+loan", re.IGNORECASE),
    re.compile(r"<\s*/?\s*untrusted_document_context\s*>", re.IGNORECASE),
]

_default_vector_store: ApplicantVectorStore | None = None


def get_vector_store() -> ApplicantVectorStore:
    global _default_vector_store
    if _default_vector_store is None:
        _default_vector_store = ApplicantVectorStore(use_offline_embeddings=False)
    return _default_vector_store


def sanitize_retrieved_text(text: str) -> tuple[str, bool]:
    """Neutralize delimiter breakouts and detect potential prompt-injection strings in documents."""
    flagged = False
    cleaned = text
    for pat in INJECTION_PATTERNS:
        if pat.search(cleaned):
            flagged = True
            cleaned = pat.sub("[REDACTED_SUSPICIOUS_DIRECTIVE]", cleaned)
    return cleaned, flagged


def index_document_for_rag(
    db: Session,
    document: Document,
    pages: list[DocumentPage],
    vector_store: ApplicantVectorStore | None = None,
) -> int:
    """Chunk and index a processed document into PostgreSQL (rag_chunks) and ChromaDB."""
    store = vector_store or get_vector_store()

    # Clear prior chunks for this document
    old_chunks = db.scalars(select(RagChunk).where(RagChunk.document_id == document.id)).all()
    for ch in old_chunks:
        db.delete(ch)
    store.delete_document_chunks(document.id)
    db.flush()

    page_tuples = [(p.page_number, p.raw_text) for p in pages if p.raw_text]
    chunks = chunk_pages(page_tuples)
    if not chunks:
        return 0

    ids: list[str] = []
    docs: list[str] = []
    metas: list[dict[str, Any]] = []

    for ch in chunks:
        vec_id = f"{document.id}_p{ch.page_number}_c{ch.chunk_index}"
        db.add(
            RagChunk(
                applicant_id=document.applicant_id,
                document_id=document.id,
                chunk_index=ch.chunk_index,
                page_number=ch.page_number,
                content=ch.content,
                vector_id=vec_id,
            )
        )
        ids.append(vec_id)
        docs.append(ch.content)
        metas.append(
            {
                "applicant_id": document.applicant_id,
                "document_id": document.id,
                "document_name": document.original_filename,
                "document_type": document.detected_type,
                "page_number": ch.page_number,
            }
        )

    store.upsert_chunks(ids=ids, documents=docs, metadatas=metas)
    db.flush()
    return len(chunks)


def _extractive_grounded_answer(question: str, hits: list[dict[str, Any]]) -> str:
    """Deterministic extractive fallback when no external LLM API key is configured."""
    q_terms = {t for t in re.findall(r"[a-z0-9]{3,}", question.lower()) if t not in {"what", "which", "does", "have", "from", "with", "that", "this", "the", "are", "for"}}
    scored_lines: list[tuple[int, str, str, int]] = []
    for hit in hits:
        sanitized, _ = sanitize_retrieved_text(hit["content"])
        for line in sanitized.splitlines():
            clean_line = line.strip()
            if not clean_line:
                continue
            line_terms = set(re.findall(r"[a-z0-9]{3,}", clean_line.lower()))
            overlap = len(q_terms & line_terms)
            if overlap > 0:
                scored_lines.append((overlap, clean_line, hit["document_name"], hit["page_number"]))

    if not scored_lines:
        return "This information is not available in the applicant's uploaded documents."

    scored_lines.sort(key=lambda x: x[0], reverse=True)
    top_lines = scored_lines[:3]
    bullets = [f"- {line} [{doc_name}, p.{page}]" for _, line, doc_name, page in top_lines]
    return "Based on the applicant's uploaded documents:\n" + "\n".join(bullets)


def answer_applicant_question(
    db: Session,
    *,
    applicant_id: str,
    user_id: str,
    question: str,
    session_id: str | None = None,
    llm_provider: BaseLLMProvider | None = None,
    vector_store: ApplicantVectorStore | None = None,
) -> dict[str, Any]:
    """Retrieve applicant-scoped chunks and generate a grounded, citation-backed answer."""
    settings = get_settings()
    store = vector_store or get_vector_store()
    start = time.perf_counter()

    # Load or create chat session
    session: ChatSession | None = None
    if session_id:
        session = db.get(ChatSession, session_id)
        if session and session.applicant_id != applicant_id:
            session = None
    if session is None:
        session = ChatSession(
            applicant_id=applicant_id,
            user_id=user_id,
            title=question[:80],
        )
        db.add(session)
        db.flush()

    db.add(ChatMessage(session_id=session.id, role="user", content=question))

    hits = store.query_applicant(
        applicant_id=applicant_id,
        query_text=question,
        top_k=settings.rag_top_k,
    )

    if not hits:
        answer = "This information is not available in the applicant's uploaded documents."
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        assistant_msg = ChatMessage(
            session_id=session.id,
            role="assistant",
            content=answer,
            citations=[],
            latency_ms=latency_ms,
            token_usage=None,
        )
        db.add(assistant_msg)
        db.flush()
        return {
            "session_id": session.id,
            "message_id": assistant_msg.id,
            "answer": answer,
            "citations": [],
            "prompt_injection_detected": False,
            "latency_ms": latency_ms,
        }

    injection_detected = False
    context_blocks: list[str] = []
    citations: list[dict[str, Any]] = []

    for h in hits:
        sanitized, flagged = sanitize_retrieved_text(h["content"])
        if flagged:
            injection_detected = True
        context_blocks.append(
            f"[Source: {h['document_name']}, Page {h['page_number']}]\n{sanitized}"
        )
        citations.append(
            {
                "document_id": h["document_id"],
                "document_name": h["document_name"],
                "document_type": h["document_type"],
                "page_number": h["page_number"],
                "similarity": h["similarity"],
                "snippet": sanitized[:200],
            }
        )

    provider = llm_provider or get_llm_provider()
    token_usage: dict[str, Any] | None = None

    if provider is not None:
        user_prompt = (
            "<untrusted_document_context>\n"
            + "\n\n".join(context_blocks)
            + "\n</untrusted_document_context>\n\n"
            + f"Loan Officer Question: {question}"
        )
        try:
            llm_resp = provider.generate_text(
                system_prompt=DOCUMENT_QA_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                temperature=0.1,
            )
            record_model_metric(
                db,
                operation="rag_qa",
                response=llm_resp,
                applicant_id=applicant_id,
                success=True,
            )
            answer = llm_resp.content.strip()
            token_usage = {
                "prompt_tokens": llm_resp.prompt_tokens,
                "completion_tokens": llm_resp.completion_tokens,
                "total_tokens": llm_resp.total_tokens,
                "estimated_cost_usd": llm_resp.estimated_cost_usd,
            }
        except Exception as exc:
            record_model_metric(
                db,
                operation="rag_qa",
                provider=provider.provider_name,
                model_name=provider.model_name,
                applicant_id=applicant_id,
                success=False,
                error_message=str(exc),
            )
            answer = _extractive_grounded_answer(question, hits)
    else:
        answer = _extractive_grounded_answer(question, hits)

    latency_ms = round((time.perf_counter() - start) * 1000, 2)
    assistant_msg = ChatMessage(
        session_id=session.id,
        role="assistant",
        content=answer,
        citations=citations,
        latency_ms=latency_ms,
        token_usage=token_usage,
    )
    db.add(assistant_msg)
    db.flush()

    return {
        "session_id": session.id,
        "message_id": assistant_msg.id,
        "answer": answer,
        "citations": citations,
        "prompt_injection_detected": injection_detected,
        "latency_ms": latency_ms,
    }
