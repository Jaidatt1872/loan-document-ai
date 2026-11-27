# Architecture & Engineering Decisions

## System Overview
The **AI-Powered Loan Document Processing & Verification System** is built as a modular full-stack platform separating API transport, domain services, AI/ML providers, and persistence.

## Core Design Principles
1. **Provider Independence**: LLM calls go through an abstract `LLMProvider` interface (`GeminiProvider`, `OpenAICompatibleProvider`).
2. **Deterministic Financial Analytics**: All monetary aggregations, averages, and variance checks are computed in Python/Pandas—never delegated to LLM arithmetic.
3. **Human-in-the-Loop**: The verification engine flags discrepancies and produces preliminary verification reports; it never auto-rejects or auto-approves loans.
4. **Applicant-Level Isolation**: Documents, extracted fields, validation results, and ChromaDB RAG chunks are strictly scoped by `applicant_id`.
5. **Security & Data Minimization**: Passwords use Argon2, sensitive identifiers are masked (Aadhaar last-4 only, bank accounts masked) or encrypted at rest via Fernet, and all sensitive operations write to `audit_logs`.

## Database Schema (16 Tables)
Managed via SQLAlchemy 2.0 + Alembic migrations (`backend/alembic/versions/`):
- Identity & Audit: `users`, `audit_logs`
- Lending Core: `applicants`, `loan_applications`
- Document Intelligence: `documents`, `document_pages`, `extracted_fields`, `bank_transactions`
- Verification: `validation_rules`, `validation_results`
- RAG & Chat: `rag_chunks`, `chat_sessions`, `chat_messages`
- Observability & Evaluation: `processing_jobs`, `model_metrics`, `evaluation_runs`
