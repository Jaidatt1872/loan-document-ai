"""Generate 100% synthetic financial documents (PDFs & scanned PNGs) and ground truth for development/testing.

NEVER use real customer financial or identity documents. All data below is fictional.
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

ROOT_DIR = Path(__file__).resolve().parents[1]
SAMPLE_DIR = ROOT_DIR / "sample_documents"
GT_DIR = SAMPLE_DIR / "ground_truth"


def _write_pdf(path: Path, title: str, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    y = height - 60
    c.setFont("Helvetica-Bold", 15)
    c.drawString(50, y, title)
    y -= 28
    c.setFont("Helvetica", 11)
    for line in lines:
        c.drawString(50, y, line)
        y -= 18
        if y < 60:
            c.showPage()
            c.setFont("Helvetica", 11)
            y = height - 60
    c.save()


def _write_card_image(path: Path, header: str, lines: list[str], bg: tuple[int, int, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (1100, 660), color=bg)
    draw = ImageDraw.Draw(img)
    try:
        title_font = ImageFont.truetype("arial.ttf", 34)
        body_font = ImageFont.truetype("arial.ttf", 28)
    except OSError:
        title_font = ImageFont.load_default()
        body_font = ImageFont.load_default()

    draw.rectangle([(20, 20), (1080, 640)], outline=(30, 58, 138), width=4)
    draw.text((55, 50), header, fill=(15, 39, 68), font=title_font)
    y = 135
    for line in lines:
        draw.text((55, y), line, fill=(15, 23, 42), font=body_font)
        y += 58
    img.save(path)


def generate_all() -> Path:
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    GT_DIR.mkdir(parents=True, exist_ok=True)

    # Applicant 1: Clean synthetic applicant (Aarav Mehta)
    app1_dir = SAMPLE_DIR / "aarav_mehta"

    _write_card_image(
        app1_dir / "pan_card.png",
        "INCOME TAX DEPARTMENT - GOVT. OF INDIA",
        [
            "Permanent Account Number Card",
            "Name: AARAV MEHTA",
            "Father's Name: SURESH MEHTA",
            "Date of Birth: 14/05/1990",
            "PAN Number: ABCDE1234F",
        ],
        bg=(232, 244, 252),
    )

    _write_card_image(
        app1_dir / "aadhaar_card.png",
        "UNIQUE IDENTIFICATION AUTHORITY OF INDIA",
        [
            "Government of India - Aadhaar",
            "Name: Aarav Mehta",
            "DOB: 14/05/1990",
            "Address: 42 Marine Drive, Mumbai, Maharashtra 400020",
            "Aadhaar Number: XXXX-XXXX-9821",
        ],
        bg=(250, 250, 250),
    )

    _write_pdf(
        app1_dir / "salary_slip_oct_2026.pdf",
        "ACME FINTECH SOLUTIONS PVT LTD - SALARY SLIP",
        [
            "Pay Period: October 2026",
            "Employee Name: Aarav Mehta",
            "Employer Name: Acme FinTech Solutions Pvt Ltd",
            "Employee ID: EMP-1042",
            "Designation: Senior Software Engineer",
            "Basic Salary: 75000.00",
            "House Rent Allowance (HRA): 30000.00",
            "Special Allowances: 25000.00",
            "Gross Salary: 130000.00",
            "Provident Fund Deduction: 9000.00",
            "Professional Tax & TDS Deductions: 11000.00",
            "Total Deductions: 20000.00",
            "Net Salary: 110000.00",
        ],
    )

    _write_pdf(
        app1_dir / "bank_statement_q3_2026.pdf",
        "NATIONAL METRO BANK - STATEMENT OF ACCOUNT",
        [
            "Account Holder Name: Aarav Mehta",
            "Bank Name: National Metro Bank",
            "Account Number: XXXXXXXX4521",
            "IFSC Code: NMBK0001234",
            "Statement Period: 01-Aug-2026 to 31-Oct-2026",
            "Opening Balance: 250000.00",
            "2026-08-01 | NEFT SALARY ACME FINTECH SOLUTIONS | Credit: 110000.00 | Debit: 0.00 | Balance: 360000.00",
            "2026-08-10 | RENT PAYMENT MUMBAI | Credit: 0.00 | Debit: 35000.00 | Balance: 325000.00",
            "2026-08-22 | UTILITY & GROCERIES | Credit: 0.00 | Debit: 15000.00 | Balance: 310000.00",
            "2026-09-01 | NEFT SALARY ACME FINTECH SOLUTIONS | Credit: 110000.00 | Debit: 0.00 | Balance: 420000.00",
            "2026-09-10 | RENT PAYMENT MUMBAI | Credit: 0.00 | Debit: 35000.00 | Balance: 385000.00",
            "2026-10-01 | NEFT SALARY ACME FINTECH SOLUTIONS | Credit: 110000.00 | Debit: 0.00 | Balance: 495000.00",
            "2026-10-10 | RENT PAYMENT MUMBAI | Credit: 0.00 | Debit: 35000.00 | Balance: 460000.00",
            "Closing Balance: 460000.00",
        ],
    )

    _write_pdf(
        app1_dir / "form16_fy2025_26.pdf",
        "FORM NO. 16 - CERTIFICATE UNDER SECTION 203",
        [
            "Certificate of Tax Deducted at Source on Salary",
            "Financial Year: 2025-2026",
            "Assessment Year: 2026-2027",
            "Employer Details: Acme FinTech Solutions Pvt Ltd",
            "TAN of Deductor: MUMA12345B",
            "Taxpayer Name: Aarav Mehta",
            "PAN of Employee: ABCDE1234F",
            "Gross Income: 1560000.00",
            "Taxable Income: 1310000.00",
            "Tax Deducted: 195000.00",
            "Total Tax Payable: 195000.00",
        ],
    )

    ground_truth = {
        "dataset_name": "synthetic_indian_loan_docs_v1",
        "applicant": {
            "full_name": "Aarav Mehta",
            "employer_name": "Acme FinTech Solutions Pvt Ltd",
            "monthly_income": 110000.0,
        },
        "documents": [
            {
                "path": "sample_documents/aarav_mehta/pan_card.png",
                "expected_type": "pan_card",
                "expected_text_contains": ["AARAV MEHTA", "ABCDE1234F"],
                "expected_fields": {
                    "name": "Aarav Mehta",
                    "pan_number": "ABCDE1234F",
                    "date_of_birth": "1990-05-14",
                },
            },
            {
                "path": "sample_documents/aarav_mehta/aadhaar_card.png",
                "expected_type": "aadhaar_card",
                "expected_text_contains": ["Aarav Mehta", "9821"],
                "expected_fields": {
                    "name": "Aarav Mehta",
                    "masked_aadhaar": "XXXX-XXXX-9821",
                    "date_of_birth": "1990-05-14",
                },
            },
            {
                "path": "sample_documents/aarav_mehta/salary_slip_oct_2026.pdf",
                "expected_type": "salary_slip",
                "expected_text_contains": ["Aarav Mehta", "110000.00", "130000.00"],
                "expected_fields": {
                    "employee_name": "Aarav Mehta",
                    "employer_name": "Acme FinTech Solutions Pvt Ltd",
                    "employee_id": "EMP-1042",
                    "gross_salary": "130000.00",
                    "net_salary": "110000.00",
                    "deductions": "20000.00",
                },
            },
            {
                "path": "sample_documents/aarav_mehta/bank_statement_q3_2026.pdf",
                "expected_type": "bank_statement",
                "expected_text_contains": ["Aarav Mehta", "National Metro Bank", "460000.00"],
                "expected_fields": {
                    "account_holder_name": "Aarav Mehta",
                    "bank_name": "National Metro Bank",
                    "account_number": "XXXXXXXX4521",
                    "closing_balance": "460000.00",
                },
            },
            {
                "path": "sample_documents/aarav_mehta/form16_fy2025_26.pdf",
                "expected_type": "form_16",
                "expected_text_contains": ["Aarav Mehta", "1560000.00", "195000.00"],
                "expected_fields": {
                    "taxpayer_name": "Aarav Mehta",
                    "financial_year": "2025-2026",
                    "employer_name": "Acme FinTech Solutions Pvt Ltd",
                    "gross_income": "1560000.00",
                    "taxable_income": "1310000.00",
                    "tax_deducted": "195000.00",
                },
            },
        ],
    }

    gt_path = GT_DIR / "dataset_v1.json"
    gt_path.write_text(json.dumps(ground_truth, indent=2), encoding="utf-8")
    return gt_path


if __name__ == "__main__":
    out = generate_all()
    print(f"Generated synthetic documents and ground truth at: {out}")
