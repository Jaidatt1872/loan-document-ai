from pathlib import Path
from typing import TypeVar

from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.applicant import Applicant
from app.models.document import BankTransaction, Document, DocumentPage
from app.models.monitoring import ModelMetric
from app.services.extraction.extractor import DocumentExtractor
from app.services.extraction.schemas import AadhaarCardExtraction, FieldEvidence, PanCardExtraction
from app.services.llm.base import BaseLLMProvider, LLMResponse

T = TypeVar("T", bound=BaseModel)
ROOT_DIR = Path(__file__).resolve().parents[2]
SAMPLE_DIR = ROOT_DIR / "sample_documents" / "aarav_mehta"


class MockLLMProvider(BaseLLMProvider):
    provider_name = "mock_gemini"
    model_name = "gemini-2.5-flash"

    def __init__(self, parsed_obj: BaseModel) -> None:
        self._parsed = parsed_obj

    def generate_text(self, *, system_prompt: str, user_prompt: str, temperature: float = 0.1) -> LLMResponse:
        return LLMResponse(
            content="mock response",
            provider=self.provider_name,
            model_name=self.model_name,
            latency_ms=42.5,
            prompt_tokens=120,
            completion_tokens=45,
            total_tokens=165,
            estimated_cost_usd=0.000045,
        )

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[T],
        temperature: float = 0.0,
    ) -> LLMResponse:
        validated = response_schema.model_validate(self._parsed.model_dump())
        return LLMResponse(
            content=validated.model_dump_json(),
            parsed=validated,
            provider=self.provider_name,
            model_name=self.model_name,
            latency_ms=55.0,
            prompt_tokens=200,
            completion_tokens=80,
            total_tokens=280,
            estimated_cost_usd=0.000078,
        )


def test_aadhaar_auto_masking_and_null_missing_fields() -> None:
    extracted = AadhaarCardExtraction(
        name=FieldEvidence(value="Aarav Mehta", page_number=1, evidence_snippet="Name: Aarav Mehta"),
        address=FieldEvidence(value=None, page_number=None, evidence_snippet=None),
        date_of_birth=FieldEvidence(value="1990-05-14", page_number=1, evidence_snippet="DOB: 14/05/1990"),
        masked_aadhaar=FieldEvidence(value="2345 6789 9821", page_number=1, evidence_snippet="2345 6789 9821"),
    )
    assert extracted.masked_aadhaar.value == "XXXX-XXXX-9821"
    assert extracted.address.value is None


def test_mocked_llm_structured_extraction_records_telemetry(db_session: Session) -> None:
    applicant = Applicant(applicant_code="APP-TEST-001", full_name="Aarav Mehta")
    db_session.add(applicant)
    db_session.flush()

    doc = Document(
        applicant_id=applicant.id,
        original_filename="pan_card.png",
        stored_path="/tmp/pan_card.png",
        mime_type="image/png",
        file_size_bytes=1024,
        file_hash="abc123",
        detected_type="pan_card",
        status="processing",
    )
    db_session.add(doc)
    db_session.flush()

    page = DocumentPage(
        document_id=doc.id,
        page_number=1,
        extraction_method="ocr",
        raw_text="INCOME TAX DEPARTMENT\nName: AARAV MEHTA\nPAN Number: ABCDE1234F",
        ocr_confidence=0.94,
    )
    db_session.add(page)
    db_session.flush()

    mock_output = PanCardExtraction(
        name=FieldEvidence(value="Aarav Mehta", page_number=1, evidence_snippet="Name: AARAV MEHTA"),
        pan_number=FieldEvidence(value="ABCDE1234F", page_number=1, evidence_snippet="PAN Number: ABCDE1234F"),
        date_of_birth=FieldEvidence(value=None, page_number=None, evidence_snippet=None),
    )
    extractor = DocumentExtractor(llm_provider=MockLLMProvider(mock_output))
    fields = extractor.extract_and_persist(db_session, doc, [page])
    db_session.commit()

    field_map = {f.field_name: f for f in fields}
    assert field_map["pan_number"].extracted_value == "ABCDE1234F"
    assert field_map["date_of_birth"].extracted_value is None

    metrics = db_session.scalars(select(ModelMetric)).all()
    assert len(metrics) == 1
    assert metrics[0].operation == "extraction"
    assert metrics[0].total_tokens == 280
    assert metrics[0].success is True


def test_end_to_end_bank_statement_and_salary_extraction(
    client: TestClient,
    officer_headers: dict[str, str],
    db_session: Session,
) -> None:
    app_resp = client.post(
        "/api/v1/applicants",
        headers=officer_headers,
        json={
            "full_name": "Aarav Mehta",
            "employment_type": "salaried",
            "employer_name": "Acme FinTech Solutions Pvt Ltd",
            "monthly_income": "110000.00",
            "loan_type": "home_loan",
            "loan_amount_requested": "3500000.00",
        },
    )
    applicant_id = app_resp.json()["id"]

    # Upload & process bank statement
    bank_bytes = (SAMPLE_DIR / "bank_statement_q3_2026.pdf").read_bytes()
    up = client.post(
        f"/api/v1/applicants/{applicant_id}/documents",
        headers=officer_headers,
        files={"files": ("bank_statement_q3_2026.pdf", bank_bytes, "application/pdf")},
    )
    doc_id = up.json()[0]["id"]
    proc = client.post(f"/api/v1/documents/{doc_id}/process", headers=officer_headers)
    assert proc.status_code == 200
    assert proc.json()["extracted_fields_count"] >= 4

    ext = client.get(f"/api/v1/documents/{doc_id}/extraction", headers=officer_headers)
    assert ext.status_code == 200
    fields = {f["field_name"]: f for f in ext.json()}
    assert fields["bank_name"]["extracted_value"] == "National Metro Bank"
    assert fields["closing_balance"]["normalized_value"] == "460000.00"

    # Verify bank transactions were parsed and stored
    txns = db_session.scalars(
        select(BankTransaction).where(BankTransaction.document_id == doc_id)
    ).all()
    assert len(txns) == 7
    assert sum(1 for t in txns if t.is_salary_credit) == 3

    # Manual officer edit of extracted field
    field_id = fields["bank_name"]["id"]
    patch = client.patch(
        f"/api/v1/extracted-fields/{field_id}",
        headers=officer_headers,
        json={"extracted_value": "National Metro Bank Ltd", "validation_status": "verified"},
    )
    assert patch.status_code == 200
    assert patch.json()["is_manually_edited"] is True
    assert patch.json()["validation_status"] == "verified"
