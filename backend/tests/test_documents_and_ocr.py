from pathlib import Path

from fastapi.testclient import TestClient

from app.services.classification.classifier import HybridDocumentClassifier

ROOT_DIR = Path(__file__).resolve().parents[2]
SAMPLE_DIR = ROOT_DIR / "sample_documents" / "aarav_mehta"


def _create_sample_applicant(client: TestClient, headers: dict[str, str]) -> str:
    resp = client.post(
        "/api/v1/applicants",
        headers=headers,
        json={
            "full_name": "Aarav Mehta",
            "date_of_birth": "1990-05-14",
            "email": "aarav.mehta@example.com",
            "employment_type": "salaried",
            "employer_name": "Acme FinTech Solutions Pvt Ltd",
            "monthly_income": "110000.00",
            "loan_type": "home_loan",
            "loan_amount_requested": "3500000.00",
        },
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def test_upload_validation_and_duplicate_detection(
    client: TestClient,
    officer_headers: dict[str, str],
) -> None:
    applicant_id = _create_sample_applicant(client, officer_headers)

    # Reject unsupported file extension
    bad_ext = client.post(
        f"/api/v1/applicants/{applicant_id}/documents",
        headers=officer_headers,
        files={"files": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # Reject forged PDF magic bytes
    forged_pdf = client.post(
        f"/api/v1/applicants/{applicant_id}/documents",
        headers=officer_headers,
        files={"files": ("fake.pdf", b"not-a-real-pdf-header", "application/pdf")},
    )
    assert forged_pdf.status_code == 400

    # Valid PDF upload succeeds
    pdf_path = SAMPLE_DIR / "salary_slip_oct_2026.pdf"
    pdf_bytes = pdf_path.read_bytes()
    upload_ok = client.post(
        f"/api/v1/applicants/{applicant_id}/documents",
        headers=officer_headers,
        files={"files": ("salary_slip_oct_2026.pdf", pdf_bytes, "application/pdf")},
        data={"declared_category": "salary_slip"},
    )
    assert upload_ok.status_code == 201
    doc = upload_ok.json()[0]
    assert doc["status"] == "uploaded"

    # Duplicate upload rejected via SHA-256 hash
    dup_resp = client.post(
        f"/api/v1/applicants/{applicant_id}/documents",
        headers=officer_headers,
        files={"files": ("salary_slip_copy.pdf", pdf_bytes, "application/pdf")},
    )
    assert dup_resp.status_code == 409


def test_native_pdf_processing_and_classification(
    client: TestClient,
    officer_headers: dict[str, str],
) -> None:
    applicant_id = _create_sample_applicant(client, officer_headers)
    pdf_path = SAMPLE_DIR / "bank_statement_q3_2026.pdf"

    upload_resp = client.post(
        f"/api/v1/applicants/{applicant_id}/documents",
        headers=officer_headers,
        files={"files": ("bank_statement_q3_2026.pdf", pdf_path.read_bytes(), "application/pdf")},
    )
    assert upload_resp.status_code == 201
    doc_id = upload_resp.json()[0]["id"]

    proc_resp = client.post(f"/api/v1/documents/{doc_id}/process", headers=officer_headers)
    assert proc_resp.status_code == 200
    body = proc_resp.json()
    assert body["status"] == "processed"
    assert body["classification"]["document_type"] == "bank_statement"
    assert body["classification"]["confidence"] >= 0.72

    detail = client.get(f"/api/v1/documents/{doc_id}", headers=officer_headers)
    assert detail.status_code == 200
    pages = detail.json()["pages"]
    assert len(pages) == 1
    assert pages[0]["extraction_method"] == "native_pdf"
    assert "National Metro Bank" in pages[0]["raw_text"]


def test_image_ocr_processing_and_classification(
    client: TestClient,
    officer_headers: dict[str, str],
) -> None:
    applicant_id = _create_sample_applicant(client, officer_headers)
    img_path = SAMPLE_DIR / "pan_card.png"

    upload_resp = client.post(
        f"/api/v1/applicants/{applicant_id}/documents",
        headers=officer_headers,
        files={"files": ("pan_card.png", img_path.read_bytes(), "image/png")},
    )
    assert upload_resp.status_code == 201
    doc_id = upload_resp.json()[0]["id"]

    proc_resp = client.post(f"/api/v1/documents/{doc_id}/process", headers=officer_headers)
    assert proc_resp.status_code == 200
    body = proc_resp.json()
    assert body["classification"]["document_type"] == "pan_card"

    detail = client.get(f"/api/v1/documents/{doc_id}", headers=officer_headers)
    pages = detail.json()["pages"]
    assert pages[0]["extraction_method"] == "ocr"
    assert pages[0]["ocr_confidence"] is not None
    assert pages[0]["ocr_confidence"] > 0.5
    assert "ABCDE1234F" in pages[0]["raw_text"].upper()


def test_hybrid_classifier_categories() -> None:
    classifier = HybridDocumentClassifier()
    samples = [
        ("INCOME TAX DEPARTMENT Permanent Account Number ABCDE1234F", "pan_card"),
        ("Unique Identification Authority of India Aadhaar XXXX-XXXX-9821", "aadhaar_card"),
        ("Salary Slip Employee ID EMP-101 Basic Salary 60000 Net Salary 52000 Deductions 8000", "salary_slip"),
        ("Statement of Account Opening Balance 50000 Closing Balance 95000 IFSC HDFC0001234", "bank_statement"),
        ("Form No. 16 Certificate under section 203 Tax Deducted at Source TAN MUMA12345B", "form_16"),
        ("Indian Income Tax Return Acknowledgement ITR-V Gross Total Income Total Tax Payable", "itr"),
        ("Random short note", "unknown"),
    ]
    for text, expected in samples:
        res = classifier.classify(text)
        assert res.document_type == expected, f"Expected {expected}, got {res.document_type}"
