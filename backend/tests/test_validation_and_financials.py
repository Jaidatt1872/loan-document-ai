from datetime import date
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.applicant import Applicant
from app.models.document import BankTransaction, Document
from app.services.validation.financials import analyze_applicant_financials

ROOT_DIR = Path(__file__).resolve().parents[2]
SAMPLE_DIR = ROOT_DIR / "sample_documents" / "aarav_mehta"


def test_deterministic_pandas_financial_calculations(db_session: Session) -> None:
    applicant = Applicant(
        applicant_code="APP-FIN-001",
        full_name="Meera Nair",
        monthly_income=Decimal("100000.00"),
    )
    db_session.add(applicant)
    db_session.flush()

    doc = Document(
        applicant_id=applicant.id,
        original_filename="bank.pdf",
        stored_path="/tmp/bank.pdf",
        mime_type="application/pdf",
        file_size_bytes=512,
        file_hash="finhash1",
        detected_type="bank_statement",
        status="processed",
    )
    db_session.add(doc)
    db_session.flush()

    txns = [
        BankTransaction(
            document_id=doc.id,
            applicant_id=applicant.id,
            transaction_date=date(2026, 8, 1),
            description="NEFT SALARY CORP",
            credit_amount=Decimal("100000.00"),
            debit_amount=Decimal("0.00"),
            closing_balance=Decimal("150000.00"),
            is_salary_credit=True,
        ),
        BankTransaction(
            document_id=doc.id,
            applicant_id=applicant.id,
            transaction_date=date(2026, 8, 15),
            description="RENT TRANSFER",
            credit_amount=Decimal("0.00"),
            debit_amount=Decimal("30000.00"),
            closing_balance=Decimal("120000.00"),
            is_salary_credit=False,
        ),
        # Deliberate duplicate transaction
        BankTransaction(
            document_id=doc.id,
            applicant_id=applicant.id,
            transaction_date=date(2026, 8, 15),
            description="RENT TRANSFER",
            credit_amount=Decimal("0.00"),
            debit_amount=Decimal("30000.00"),
            closing_balance=Decimal("90000.00"),
            is_salary_credit=False,
        ),
        BankTransaction(
            document_id=doc.id,
            applicant_id=applicant.id,
            transaction_date=date(2026, 9, 1),
            description="NEFT SALARY CORP",
            credit_amount=Decimal("100000.00"),
            debit_amount=Decimal("0.00"),
            closing_balance=Decimal("190000.00"),
            is_salary_credit=True,
        ),
        BankTransaction(
            document_id=doc.id,
            applicant_id=applicant.id,
            transaction_date=date(2026, 9, 20),
            description="LOW BAL TEST",
            credit_amount=Decimal("0.00"),
            debit_amount=Decimal("187000.00"),
            closing_balance=Decimal("3000.00"),
            is_salary_credit=False,
        ),
    ]
    db_session.add_all(txns)
    db_session.commit()

    fin = analyze_applicant_financials(db_session, applicant.id)
    bank = fin["bank_statement_analysis"]
    assert bank["salary_credit_count"] == 2
    assert bank["average_salary_credit"] == 100000.0
    assert bank["salary_credit_consistency_pct"] == 100.0
    assert bank["insufficient_balance_periods"] == 1
    assert len(bank["duplicate_transactions"]) == 2
    assert len(bank["monthly_trends"]) == 2


def test_cross_document_verification_clean_and_discrepant(
    client: TestClient,
    officer_headers: dict[str, str],
) -> None:
    # Create applicant with deliberate income discrepancy (declared 150,000 vs actual 110,000)
    resp = client.post(
        "/api/v1/applicants",
        headers=officer_headers,
        json={
            "full_name": "Aarav Mehta",
            "date_of_birth": "1990-05-14",
            "employment_type": "salaried",
            "employer_name": "Acme FinTech Solutions Pvt Ltd",
            "monthly_income": "150000.00",
            "loan_type": "home_loan",
            "loan_amount_requested": "4000000.00",
        },
    )
    applicant_id = resp.json()["id"]

    for fname, mime in [
        ("salary_slip_oct_2026.pdf", "application/pdf"),
        ("bank_statement_q3_2026.pdf", "application/pdf"),
        ("form16_fy2025_26.pdf", "application/pdf"),
    ]:
        up = client.post(
            f"/api/v1/applicants/{applicant_id}/documents",
            headers=officer_headers,
            files={"files": (fname, (SAMPLE_DIR / fname).read_bytes(), mime)},
        )
        assert up.status_code == 201
        doc_id = up.json()[0]["id"]
        proc = client.post(f"/api/v1/documents/{doc_id}/process", headers=officer_headers)
        assert proc.status_code == 200

    verify_resp = client.post(f"/api/v1/applicants/{applicant_id}/verify", headers=officer_headers)
    assert verify_resp.status_code == 200
    body = verify_resp.json()

    failed_ids = {r["rule_id"] for r in body["failed"]}
    passed_ids = {r["rule_id"] for r in body["passed"]}
    missing_ids = {r["rule_id"] for r in body["missing_info"]}

    # Name & Employer consistent -> passed
    assert "NAME_001" in passed_ids
    assert "EMPLOYER_001" in passed_ids
    # Income declared 150k vs 110k -> failed both salary slip and bank credit checks
    assert "INCOME_001" in failed_ids
    assert "BANK_SALARY_001" in failed_ids
    # PAN & Aadhaar not uploaded -> completeness missing_info
    assert "DOC_COMPLETENESS_001" in missing_ids
    assert "human reviewers" in body["decision_disclaimer"].lower()
