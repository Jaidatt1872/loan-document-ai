from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

EmploymentType = Literal["salaried", "self_employed", "business", "professional", "other"]
LoanType = Literal["home_loan", "personal_loan", "auto_loan", "education_loan", "business_loan", "mortgage"]
ApplicationStatus = Literal["pending", "in_review", "verified", "flagged", "on_hold"]


class LoanApplicationCreate(BaseModel):
    loan_type: LoanType = "home_loan"
    loan_amount_requested: Decimal = Field(..., gt=0, max_digits=14, decimal_places=2)
    review_notes: str | None = Field(default=None, max_length=2000)


class LoanApplicationUpdate(BaseModel):
    loan_type: LoanType | None = None
    loan_amount_requested: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    status: ApplicationStatus | None = None
    review_notes: str | None = Field(default=None, max_length=2000)


class LoanApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    applicant_id: str
    loan_type: str
    loan_amount_requested: Decimal
    status: str
    assigned_officer_id: str | None
    review_notes: str | None
    created_at: datetime
    updated_at: datetime


class ApplicantCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=255)
    date_of_birth: date | None = None
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=32)
    address: str | None = Field(default=None, max_length=1000)
    employment_type: EmploymentType = "salaried"
    employer_name: str | None = Field(default=None, max_length=255)
    monthly_income: Decimal = Field(..., ge=0, max_digits=14, decimal_places=2)
    loan_type: LoanType = "home_loan"
    loan_amount_requested: Decimal = Field(..., gt=0, max_digits=14, decimal_places=2)


class ApplicantUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    date_of_birth: date | None = None
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=32)
    address: str | None = Field(default=None, max_length=1000)
    employment_type: EmploymentType | None = None
    employer_name: str | None = Field(default=None, max_length=255)
    monthly_income: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    application_status: ApplicationStatus | None = None
    review_notes: str | None = Field(default=None, max_length=2000)


class DocumentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    original_filename: str
    declared_category: str | None
    detected_type: str
    status: str
    requires_manual_review: bool
    created_at: datetime


class ApplicantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    applicant_code: str
    full_name: str
    date_of_birth: date | None
    email: str | None
    phone: str | None
    address: str | None
    employment_type: str
    employer_name: str | None
    monthly_income: Decimal
    created_by: str | None
    created_at: datetime
    updated_at: datetime
    loan_applications: list[LoanApplicationResponse] = []
    documents: list[DocumentSummary] = []


class ApplicantListResponse(BaseModel):
    items: list[ApplicantResponse]
    total: int
    skip: int
    limit: int
