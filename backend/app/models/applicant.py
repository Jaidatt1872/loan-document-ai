from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampUUIDMixin


class Applicant(TimestampUUIDMixin, Base):
    __tablename__ = "applicants"

    applicant_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    employment_type: Mapped[str] = mapped_column(String(64), default="salaried", nullable=False)
    employer_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    monthly_income: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    created_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    loan_applications: Mapped[list["LoanApplication"]] = relationship(
        back_populates="applicant", cascade="all, delete-orphan"
    )
    documents: Mapped[list["Document"]] = relationship(
        back_populates="applicant", cascade="all, delete-orphan"
    )
    validation_results: Mapped[list["ValidationResult"]] = relationship(
        back_populates="applicant", cascade="all, delete-orphan"
    )


class LoanApplication(TimestampUUIDMixin, Base):
    __tablename__ = "loan_applications"

    applicant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("applicants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    loan_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    loan_amount_requested: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    assigned_officer_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    applicant: Mapped[Applicant] = relationship(back_populates="loan_applications")
