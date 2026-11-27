# AI-Powered Loan Document Processing & Verification System

A production-oriented, full-stack AI platform for banks, NBFCs, housing finance companies, and mortgage providers to ingest, classify, extract, cross-validate, analyze, and query loan applicant financial documents.

> **Disclaimer:** This system is designed for **preliminary document verification assistance** and uses synthetic data during development. Final credit and lending decisions must always be made by authorized human reviewers.

## Development Status
- [x] **Phase 1: Foundation** — FastAPI, SQLAlchemy 2.0 (16 tables) + Alembic migrations, JWT + Argon2 Auth, RBAC, Audit Logging, Applicant CRUD, React + TypeScript + Vite + Tailwind scaffold.
- [ ] **Phase 2: Document Processing, OCR & Hybrid Classification**
- [ ] **Phase 3: LLM Abstraction & Structured Data Extraction**
- [ ] **Phase 4: Cross-Document Validation & Financial Analysis**
- [ ] **Phase 5: RAG Document Assistant**
- [ ] **Phase 6: AI Evaluation & Observability**
- [ ] **Phase 7: Full Frontend Dashboard & PDF Reports**
- [ ] **Phase 8: Production Readiness, Docker & CI/CD**

## Quick Start (Local Development)

### Backend
```bash
cd backend
uv venv .venv --python 3.12
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
cp ../.env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

### Tests
```bash
cd backend
pytest -v
```
