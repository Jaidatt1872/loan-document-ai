from pydantic import BaseModel, Field, field_validator

from app.core.security import mask_aadhaar, mask_account_number


class FieldEvidence(BaseModel):
    value: str | None = None
    page_number: int | None = 1
    evidence_snippet: str | None = None


class PanCardExtraction(BaseModel):
    name: FieldEvidence = Field(default_factory=FieldEvidence)
    pan_number: FieldEvidence = Field(default_factory=FieldEvidence)
    date_of_birth: FieldEvidence = Field(default_factory=FieldEvidence)


class AadhaarCardExtraction(BaseModel):
    name: FieldEvidence = Field(default_factory=FieldEvidence)
    address: FieldEvidence = Field(default_factory=FieldEvidence)
    date_of_birth: FieldEvidence = Field(default_factory=FieldEvidence)
    masked_aadhaar: FieldEvidence = Field(default_factory=FieldEvidence)

    @field_validator("masked_aadhaar", mode="after")
    @classmethod
    def ensure_masked_aadhaar(cls, item: FieldEvidence) -> FieldEvidence:
        if item.value:
            item.value = mask_aadhaar(item.value)
        return item


class SalarySlipExtraction(BaseModel):
    employee_name: FieldEvidence = Field(default_factory=FieldEvidence)
    employer_name: FieldEvidence = Field(default_factory=FieldEvidence)
    employee_id: FieldEvidence = Field(default_factory=FieldEvidence)
    pay_period: FieldEvidence = Field(default_factory=FieldEvidence)
    basic_salary: FieldEvidence = Field(default_factory=FieldEvidence)
    allowances: FieldEvidence = Field(default_factory=FieldEvidence)
    deductions: FieldEvidence = Field(default_factory=FieldEvidence)
    gross_salary: FieldEvidence = Field(default_factory=FieldEvidence)
    net_salary: FieldEvidence = Field(default_factory=FieldEvidence)


class BankTransactionExtraction(BaseModel):
    transaction_date: str | None = None
    description: str
    credit_amount: str = "0.00"
    debit_amount: str = "0.00"
    closing_balance: str | None = None
    page_number: int = 1


class BankStatementExtraction(BaseModel):
    account_holder_name: FieldEvidence = Field(default_factory=FieldEvidence)
    bank_name: FieldEvidence = Field(default_factory=FieldEvidence)
    account_number: FieldEvidence = Field(default_factory=FieldEvidence)
    statement_period: FieldEvidence = Field(default_factory=FieldEvidence)
    closing_balance: FieldEvidence = Field(default_factory=FieldEvidence)
    transactions: list[BankTransactionExtraction] = Field(default_factory=list)

    @field_validator("account_number", mode="after")
    @classmethod
    def ensure_masked_account(cls, item: FieldEvidence) -> FieldEvidence:
        if item.value:
            item.value = mask_account_number(item.value)
        return item


class Form16ITRExtraction(BaseModel):
    taxpayer_name: FieldEvidence = Field(default_factory=FieldEvidence)
    financial_year: FieldEvidence = Field(default_factory=FieldEvidence)
    employer_name: FieldEvidence = Field(default_factory=FieldEvidence)
    gross_income: FieldEvidence = Field(default_factory=FieldEvidence)
    taxable_income: FieldEvidence = Field(default_factory=FieldEvidence)
    tax_deducted: FieldEvidence = Field(default_factory=FieldEvidence)
    total_tax_payable: FieldEvidence = Field(default_factory=FieldEvidence)


EXTRACTION_SCHEMA_MAP: dict[str, type[BaseModel]] = {
    "pan_card": PanCardExtraction,
    "aadhaar_card": AadhaarCardExtraction,
    "salary_slip": SalarySlipExtraction,
    "bank_statement": BankStatementExtraction,
    "form_16": Form16ITRExtraction,
    "itr": Form16ITRExtraction,
}
