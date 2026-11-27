# System Architecture & Security Design

## High-Level Architecture

```mermaid
flowchart LR
    UI["React 18 + TypeScript Dashboard\n(Vite, Tailwind CSS, Recharts)"] -->|REST + JWT| API["FastAPI Backend (/api/v1)"]

    subgraph Services["Modular Domain & AI Services"]
        DOC["Document Ingestion\n(Magic-Byte + SHA-256 Dedup)"]
        OCR["OCR & PDF Engine\n(PyMuPDF, pdfplumber, OpenCV,\nRapidOCR / Tesseract)"]
        CLS["Hybrid Classifier\n(Rules + TF-IDF LogReg + LLM)"]
        EXT["Structured Extractor\n(Pydantic + Evidence + Masking)"]
        VAL["Cross-Doc Validation\n(Configurable Rules)"]
        FIN["Financial Analyzer\n(Deterministic Pandas)"]
        RAG["RAG Pipeline\n(Chunking, ChromaDB,\nPrompt-Injection Guard)"]
        REP["PDF Report Builder\n(ReportLab)"]
        EVAL["Ground-Truth Evaluation\n& Telemetry"]
    end

    subgraph LLM["Provider-Independent LLM Layer"]
        GEM["Google Gemini\n(google-genai SDK)"]
        OAI["OpenAI-Compatible\nAdapter"]
    end

    subgraph Data["Persistence Layer"]
        PG[("PostgreSQL\n16 Normalized Tables")]
        CH[("ChromaDB\nApplicant-Isolated Vectors")]
        FS[("Applicant-Scoped\nFile Storage")]
    end

    API --> Services
    EXT --> LLM
    RAG --> LLM
    DOC --> FS
    RAG --> CH
    Services --> PG
```

## Security & Privacy Controls
1. **Authentication & RBAC**: Argon2 password hashing (`pwdlib[argon2]`), signed JWT access tokens with expiration, `admin` vs `loan_officer` role guards, and SlowAPI rate limiting on auth endpoints.
2. **Data Minimization & Masking**: Full 12-digit Aadhaar numbers are automatically masked (`XXXX-XXXX-<last4>`) before database persistence; bank account numbers retain only the last 4 digits; Fernet encryption helpers protect sensitive fields at rest.
3. **Applicant-Level Isolation**: Uploaded files live in applicant-scoped subdirectories with path-traversal protection; ChromaDB retrieval enforces `where={"applicant_id": applicant_id}` plus post-query verification.
4. **Prompt-Injection Defense**: Retrieved document chunks are sanitized and wrapped inside `<untrusted_document_context>` tags with explicit system instructions treating document text strictly as untrusted data.
5. **Auditability**: Auth events, applicant mutations, document uploads/processing/deletions, manual field edits, verification runs, RAG queries, report downloads, and evaluations are persisted to `audit_logs`.
6. **Human-in-the-Loop**: No automated loan approvals or rejections are made; all outputs and PDF reports are explicitly labeled as preliminary verification assistance.

> **Compliance Note**: Designed with auditability and Indian financial-sector data protection principles (e.g., DPDP Act data minimization and masking) in mind, using synthetic data in development. Do not claim formal regulatory compliance without an independent compliance review.
