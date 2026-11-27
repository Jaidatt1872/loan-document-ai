# AI-Powered Loan Document Processing & Verification System

A production-oriented, full-stack AI platform built for banks, NBFCs, housing finance companies, and mortgage providers to automate the ingestion, OCR, classification, structured extraction, cross-document verification, deterministic financial analysis, and grounded RAG question answering of loan applicant documents.

> **Important Disclaimer:** This system provides **preliminary document verification assistance** for human loan officers. It does **not** make automated loan approval or rejection decisions. All sample documents in this repository are **100% synthetic**.

---

## Core Capabilities

- **Authentication, RBAC & Audit Trail**: JWT auth, Argon2 password hashing, `admin` / `loan_officer` roles, rate limiting, and immutable `audit_logs`.
- **Loan Applicant Management**: Full CRUD with search, filtering, sorting, and linked loan applications & documents.
- **Document Ingestion & Deduplication**: Multi-file drag-and-drop upload (PDF, PNG, JPG, JPEG), MIME + magic-byte validation, file size enforcement, and SHA-256 duplicate detection.
- **OCR & Native PDF Engine**: Extracts embedded PDF text via PyMuPDF + `pdfplumber` first; automatically renders scanned pages/images through an OpenCV preprocessing pipeline (upscaling, grayscale, denoising, deskewing, CLAHE contrast, adaptive thresholding) and runs RapidOCR / Tesseract with page-level confidence and bounding boxes.
- **Hybrid Document Classification**: 3-stage classifier (keyword/regex rules + `scikit-learn` TF-IDF Logistic Regression + optional LLM fallback) across 9 document categories with manual-review confidence thresholds.
- **Provider-Independent LLM & Structured Extraction**: Google Gemini (`google-genai` SDK) + OpenAI-compatible adapter with retry/backoff, token & cost telemetry (`model_metrics`), Pydantic schema validation, verbatim evidence snippets, automatic Aadhaar/account masking, and strict `null` for missing fields.
- **Cross-Document Validation Engine**: Configurable rules (`NAME_001`, `DOB_001`, `EMPLOYER_001`, `INCOME_001`, `BANK_SALARY_001`, `DUP_TXN_001`, `DOC_COMPLETENESS_001`) returning passed, failed, warnings, missing info, evidence, and recommended manual actions.
- **Deterministic Financial Analytics**: Pandas-powered bank statement and salary slip calculations (average monthly balance, credits/debits, salary credit consistency, insufficient balance periods, unusual large transactions, duplicate transactions, monthly trends).
- **Applicant-Isolated RAG Assistant**: Chunking + ChromaDB vector storage strictly scoped by `applicant_id`, prompt-injection sanitization, grounded Q&A with document/page citations, and persistent chat sessions.
- **AI Evaluation & Monitoring**: Reproducible ground-truth dataset (`sample_documents/ground_truth/dataset_v1.json`) and benchmark runner measuring OCR anchor accuracy, classification accuracy, extraction precision/recall/F1, RAG retrieval relevance, latency, token usage, and estimated API cost.
- **PDF Verification Reports**: ReportLab downloadable preliminary verification dossiers.
- **Enterprise Fintech Dashboard**: 9-page React + TypeScript + Tailwind CSS + Recharts UI connected strictly to live backend APIs.

---

## Architecture

See [docs/architecture.md](docs/architecture.md) for the full Mermaid architecture diagram, 16-table PostgreSQL schema, and security controls.

---

## Quick Start (Local Development)

### 1. Environment Configuration
```bash
cp .env.example .env
# Optionally set GEMINI_API_KEY in .env for live Gemini LLM extraction & RAG
```

### 2. Backend Setup (Python 3.12+)
```bash
cd backend
uv venv .venv --python 3.12
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
# Run Alembic migrations against PostgreSQL
.venv/Scripts/alembic upgrade head
# Start FastAPI server (Swagger UI at http://localhost:8000/docs)
.venv/Scripts/uvicorn app.main:app --reload
```

### 3. Generate Synthetic Sample Documents & Run Evaluation
```bash
backend/.venv/Scripts/python scripts/generate_synthetic_docs.py
backend/.venv/Scripts/python scripts/run_evaluation.py
```

### 4. Frontend Setup (Node 20+)
```bash
cd frontend
npm install
npm run dev
# Dashboard opens at http://localhost:5173
```

### 5. Docker Compose (Full Stack)
```bash
cp .env.example .env
docker compose up --build
```

---

## Running Tests & Quality Checks

```bash
# Backend lint & automated test suite (22 tests covering auth, RBAC, upload, OCR,
# classification, mocked LLM extraction, validation, Pandas financials, RAG isolation,
# prompt-injection defense, evaluation, and PDF report generation)
cd backend
.venv/Scripts/ruff check app tests
.venv/Scripts/pytest -v

# Frontend TypeScript check & production build
cd frontend
npm run typecheck
npm run build
```

---

## Key REST API Endpoints (`/api/v1`)

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/auth/register`, `/auth/login` | Account registration & JWT login |
| `GET` | `/auth/me`, `/auth/audit-logs` | Current user & admin audit trail |
| `GET/POST` | `/applicants` | Search/filter/create loan applicants |
| `GET/PATCH/DELETE` | `/applicants/{id}` | Applicant detail, status update, admin delete |
| `POST/GET` | `/applicants/{id}/documents` | Multi-file upload (SHA-256 dedup) & list |
| `POST` | `/documents/{id}/process` | Run OCR + hybrid classification + extraction + RAG indexing |
| `GET` | `/documents/{id}/extraction` | View extracted fields with evidence snippets |
| `PATCH` | `/extracted-fields/{id}` | Manual officer edit & verification status |
| `POST/GET` | `/applicants/{id}/verify`, `/verification` | Cross-document validation & Pandas financials |
| `POST` | `/applicants/{id}/chat` | Applicant-isolated RAG Q&A with citations |
| `GET` | `/reports/{id}` | Download PDF preliminary verification report |
| `GET` | `/metrics` | Live dashboard KPIs & chart series |
| `GET/POST` | `/evaluations`, `/evaluations/run` | Ground-truth evaluation history & live runner |
