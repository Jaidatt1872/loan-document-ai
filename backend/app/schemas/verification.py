from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ValidationRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    rule_id: str
    name: str
    description: str
    category: str
    severity: str
    tolerance_percentage: float | None
    is_enabled: bool


class ValidationRuleUpdate(BaseModel):
    severity: str | None = Field(default=None, pattern="^(low|medium|high|critical)$")
    tolerance_percentage: float | None = Field(default=None, ge=0.0, le=100.0)
    is_enabled: bool | None = None


class ValidationResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    rule_id: str
    rule_name: str
    category: str
    status: str
    severity: str
    explanation: str
    evidence: dict[str, Any] | list[Any] | None
    recommended_action: str | None
    created_at: datetime


class VerificationSummaryResponse(BaseModel):
    applicant_id: str
    passed: list[ValidationResultResponse]
    failed: list[ValidationResultResponse]
    warnings: list[ValidationResultResponse]
    missing_info: list[ValidationResultResponse]
    financial_analysis: dict[str, Any]
    decision_disclaimer: str = (
        "Preliminary automated verification assistance only. "
        "Final loan underwriting and approval decisions must be made by authorized human reviewers."
    )
