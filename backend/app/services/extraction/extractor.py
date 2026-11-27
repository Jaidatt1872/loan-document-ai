import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.security import mask_aadhaar, mask_account_number
from app.models.document import BankTransaction, Document, DocumentPage, ExtractedField
from app.services.extraction.schemas import (
    EXTRACTION_SCHEMA_MAP,
    AadhaarCardExtraction,
    BankStatementExtraction,
    BankTransactionExtraction,
    FieldEvidence,
    Form16ITRExtraction,
    PanCardExtraction,
    SalarySlipExtraction,
)
from app.services.llm.base import BaseLLMProvider
from app.services.llm.prompts import DATA_EXTRACTION_SYSTEM_PROMPT
from app.services.llm.providers import get_llm_provider
from app.services.llm.telemetry import record_model_metric


def _normalize_date(raw: str | None) -> str | None:
    if not raw:
        return None
    cleaned = raw.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d-%b-%Y", "%d %b %Y"):
        try:
            return datetime.strptime(cleaned, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return cleaned


def _parse_date(raw: str | None) -> date | None:
    norm = _normalize_date(raw)
    if not norm:
        return None
    try:
        return datetime.strptime(norm, "%Y-%m-%d").date()
    except ValueError:
        return None


def _parse_decimal(raw: str | None) -> Decimal:
    if not raw:
        return Decimal("0.00")
    cleaned = re.sub(r"[^\d.\-]", "", str(raw))
    try:
        return Decimal(cleaned).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return Decimal("0.00")


def _find_line_value(pages: list[tuple[int, str]], patterns: list[str]) -> FieldEvidence:
    """Deterministically locate a labeled field value and its verbatim evidence snippet."""
    for page_num, text in pages:
        for line in text.splitlines():
            for pat in patterns:
                match = re.search(pat, line, flags=re.IGNORECASE)
                if match:
                    val = match.group(1).strip()
                    if val:
                        return FieldEvidence(
                            value=val,
                            page_number=page_num,
                            evidence_snippet=line.strip()[:240],
                        )
    return FieldEvidence()


def extract_deterministic(document_type: str, pages: list[tuple[int, str]]) -> BaseModel | None:
    """Deterministic regex/label extraction fallback when no external LLM API key is configured.

    Strictly returns null for fields not present in text; never fabricates values.
    """
    if document_type == "pan_card":
        pan = _find_line_value(pages, [r"\b([A-Z]{5}[0-9]{4}[A-Z])\b"])
        name = _find_line_value(pages, [r"(?:^|\b)Name\s*[:\-]\s*(.+)$"])
        dob = _find_line_value(pages, [r"(?:Date of Birth|DOB)\s*[:\-]\s*([\d/\-]+)"])
        if dob.value:
            dob.value = _normalize_date(dob.value)
        return PanCardExtraction(name=name, pan_number=pan, date_of_birth=dob)

    if document_type == "aadhaar_card":
        name = _find_line_value(pages, [r"(?:^|\b)Name\s*[:\-]\s*(.+)$"])
        dob = _find_line_value(pages, [r"(?:Date of Birth|DOB|Year of Birth)\s*[:\-]\s*([\d/\-]+)"])
        if dob.value:
            dob.value = _normalize_date(dob.value)
        addr = _find_line_value(pages, [r"Address\s*[:\-]\s*(.+)$"])
        aadhaar = _find_line_value(
            pages,
            [r"(?:Aadhaar\s*(?:Number|No\.?)?\s*[:\-]?\s*)([X\dx\s\-]{12,16})"],
        )
        return AadhaarCardExtraction(
            name=name,
            address=addr,
            date_of_birth=dob,
            masked_aadhaar=aadhaar,
        )

    if document_type == "salary_slip":
        return SalarySlipExtraction(
            employee_name=_find_line_value(pages, [r"Employee\s*Name\s*[:\-]\s*(.+)$"]),
            employer_name=_find_line_value(pages, [r"Employer\s*Name\s*[:\-]\s*(.+)$"]),
            employee_id=_find_line_value(pages, [r"Employee\s*ID\s*[:\-]\s*([A-Za-z0-9\-_]+)"]),
            pay_period=_find_line_value(pages, [r"Pay\s*Period\s*[:\-]\s*(.+)$"]),
            basic_salary=_find_line_value(pages, [r"Basic\s*Salary\s*[:\-]\s*([\d,\.]+)"]),
            allowances=_find_line_value(pages, [r"(?:Special\s*Allowances?|Allowances?)\s*[:\-]\s*([\d,\.]+)"]),
            deductions=_find_line_value(pages, [r"(?:Total\s*Deductions?|Deductions?)\s*[:\-]\s*([\d,\.]+)"]),
            gross_salary=_find_line_value(pages, [r"Gross\s*Salary\s*[:\-]\s*([\d,\.]+)"]),
            net_salary=_find_line_value(pages, [r"Net\s*Salary\s*[:\-]\s*([\d,\.]+)"]),
        )

    if document_type == "bank_statement":
        txns: list[BankTransactionExtraction] = []
        txn_pattern = re.compile(
            r"(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})\s*\|\s*([^|]+?)\s*\|\s*Credit\s*:\s*([\d,\.]+)\s*\|\s*Debit\s*:\s*([\d,\.]+)\s*\|\s*Balance\s*:\s*([\d,\.]+)",
            re.IGNORECASE,
        )
        for page_num, text in pages:
            for line in text.splitlines():
                m = txn_pattern.search(line)
                if m:
                    txns.append(
                        BankTransactionExtraction(
                            transaction_date=_normalize_date(m.group(1)),
                            description=m.group(2).strip(),
                            credit_amount=m.group(3).replace(",", ""),
                            debit_amount=m.group(4).replace(",", ""),
                            closing_balance=m.group(5).replace(",", ""),
                            page_number=page_num,
                        )
                    )
        return BankStatementExtraction(
            account_holder_name=_find_line_value(pages, [r"Account\s*Holder\s*Name\s*[:\-]\s*(.+)$"]),
            bank_name=_find_line_value(pages, [r"Bank\s*Name\s*[:\-]\s*(.+)$"]),
            account_number=_find_line_value(pages, [r"Account\s*Number\s*[:\-]\s*([X\dx\*]+)"]),
            statement_period=_find_line_value(pages, [r"Statement\s*Period\s*[:\-]\s*(.+)$"]),
            closing_balance=_find_line_value(pages, [r"Closing\s*Balance\s*[:\-]\s*([\d,\.]+)"]),
            transactions=txns,
        )

    if document_type in {"form_16", "itr"}:
        return Form16ITRExtraction(
            taxpayer_name=_find_line_value(pages, [r"(?:Taxpayer|Employee)\s*Name\s*[:\-]\s*(.+)$"]),
            financial_year=_find_line_value(pages, [r"Financial\s*Year\s*[:\-]\s*([\d\-]+)"]),
            employer_name=_find_line_value(pages, [r"Employer\s*(?:Details|Name)\s*[:\-]\s*(.+)$"]),
            gross_income=_find_line_value(pages, [r"Gross\s*(?:Total\s*)?Income\s*[:\-]\s*([\d,\.]+)"]),
            taxable_income=_find_line_value(pages, [r"Taxable\s*Income\s*[:\-]\s*([\d,\.]+)"]),
            tax_deducted=_find_line_value(pages, [r"Tax\s*Deducted\s*[:\-]\s*([\d,\.]+)"]),
            total_tax_payable=_find_line_value(pages, [r"Total\s*Tax\s*Payable\s*[:\-]\s*([\d,\.]+)"]),
        )

    return None


class DocumentExtractor:
    """Structured extraction orchestrator using LLM structured outputs with deterministic fallback."""

    def __init__(self, llm_provider: BaseLLMProvider | None = None) -> None:
        self._llm_provider = llm_provider

    def extract_and_persist(
        self,
        db: Session,
        document: Document,
        pages: list[DocumentPage],
    ) -> list[ExtractedField]:
        schema_cls = EXTRACTION_SCHEMA_MAP.get(document.detected_type)
        if schema_cls is None or not pages:
            return []

        page_tuples = [(p.page_number, p.raw_text) for p in pages]
        page_conf_map = {p.page_number: p.ocr_confidence for p in pages}

        provider = self._llm_provider or get_llm_provider()
        extracted_model: BaseModel | None = None

        if provider is not None:
            formatted_pages = "\n\n".join(
                f"--- PAGE {num} ---\n{txt}" for num, txt in page_tuples
            )
            user_prompt = (
                f"Document Type: {document.detected_type}\n"
                f"<untrusted_document_text>\n{formatted_pages}\n</untrusted_document_text>"
            )
            try:
                llm_resp = provider.generate_structured(
                    system_prompt=DATA_EXTRACTION_SYSTEM_PROMPT,
                    user_prompt=user_prompt,
                    response_schema=schema_cls,
                    temperature=0.0,
                )
                record_model_metric(
                    db,
                    operation="extraction",
                    response=llm_resp,
                    applicant_id=document.applicant_id,
                    document_id=document.id,
                    success=True,
                )
                extracted_model = llm_resp.parsed
            except Exception as exc:
                record_model_metric(
                    db,
                    operation="extraction",
                    provider=provider.provider_name,
                    model_name=provider.model_name,
                    applicant_id=document.applicant_id,
                    document_id=document.id,
                    success=False,
                    error_message=str(exc),
                )
                extracted_model = extract_deterministic(document.detected_type, page_tuples)
        else:
            extracted_model = extract_deterministic(document.detected_type, page_tuples)

        if extracted_model is None:
            return []

        # Clear prior extracted fields and bank transactions on re-processing
        for existing in list(document.extracted_fields):
            db.delete(existing)
        for existing_txn in list(document.bank_transactions):
            db.delete(existing_txn)
        db.flush()

        persisted_fields: list[ExtractedField] = []
        for field_name, field_val in extracted_model.__dict__.items():
            if field_name == "transactions" and isinstance(field_val, list):
                for txn in field_val:
                    if isinstance(txn, BankTransactionExtraction):
                        desc_lower = txn.description.lower()
                        is_salary = any(
                            kw in desc_lower for kw in ("salary", "payroll", "sal credit", "neft sal")
                        )
                        db.add(
                            BankTransaction(
                                document_id=document.id,
                                applicant_id=document.applicant_id,
                                transaction_date=_parse_date(txn.transaction_date),
                                description=txn.description,
                                credit_amount=_parse_decimal(txn.credit_amount),
                                debit_amount=_parse_decimal(txn.debit_amount),
                                closing_balance=(
                                    _parse_decimal(txn.closing_balance)
                                    if txn.closing_balance is not None
                                    else None
                                ),
                                is_salary_credit=is_salary,
                                page_number=txn.page_number,
                            )
                        )
                continue

            if isinstance(field_val, FieldEvidence):
                val = field_val.value
                # Extra defense-in-depth masking
                if field_name == "masked_aadhaar" and val:
                    val = mask_aadhaar(val)
                elif field_name == "account_number" and val:
                    val = mask_account_number(val)

                normalized = val
                monetary_fields = {
                    "basic_salary",
                    "allowances",
                    "deductions",
                    "gross_salary",
                    "net_salary",
                    "closing_balance",
                    "gross_income",
                    "taxable_income",
                    "tax_deducted",
                    "total_tax_payable",
                }
                if "date" in field_name and val:
                    normalized = _normalize_date(val)
                elif field_name in monetary_fields and val:
                    normalized = str(_parse_decimal(val))

                ef = ExtractedField(
                    document_id=document.id,
                    field_name=field_name,
                    extracted_value=val,
                    normalized_value=normalized,
                    page_number=field_val.page_number if val is not None else None,
                    evidence_snippet=field_val.evidence_snippet if val is not None else None,
                    ocr_confidence=page_conf_map.get(field_val.page_number or 1),
                    validation_status="unverified",
                )
                db.add(ef)
                persisted_fields.append(ef)

        db.flush()
        return persisted_fields
