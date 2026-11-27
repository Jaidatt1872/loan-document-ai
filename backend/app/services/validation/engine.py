from difflib import SequenceMatcher
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.applicant import Applicant
from app.models.document import Document
from app.models.validation import ValidationResult, ValidationRule
from app.services.validation.financials import analyze_applicant_financials

DEFAULT_VALIDATION_RULES: list[dict[str, Any]] = [
    {
        "rule_id": "NAME_001",
        "name": "Applicant Name Consistency Check",
        "description": "Compare applicant name across profile, PAN, Aadhaar, salary slips, bank statements, and Form 16",
        "category": "identity",
        "severity": "high",
        "tolerance_percentage": 15.0,
    },
    {
        "rule_id": "DOB_001",
        "name": "Date of Birth Consistency Check",
        "description": "Compare date of birth across applicant profile, PAN card, and Aadhaar card",
        "category": "identity",
        "severity": "high",
        "tolerance_percentage": None,
    },
    {
        "rule_id": "EMPLOYER_001",
        "name": "Employer Name Consistency Check",
        "description": "Compare employer name across application, salary slips, and Form 16",
        "category": "employment",
        "severity": "medium",
        "tolerance_percentage": 15.0,
    },
    {
        "rule_id": "INCOME_001",
        "name": "Declared Income vs Salary Slip Check",
        "description": "Compare declared monthly income with net salary on uploaded salary slips",
        "category": "income",
        "severity": "medium",
        "tolerance_percentage": 5.0,
    },
    {
        "rule_id": "BANK_SALARY_001",
        "name": "Salary Credits vs Declared Income Check",
        "description": "Compare average monthly salary credits in bank statements with declared monthly income",
        "category": "income",
        "severity": "high",
        "tolerance_percentage": 5.0,
    },
    {
        "rule_id": "DUP_TXN_001",
        "name": "Duplicate Bank Transaction Detection",
        "description": "Detect identical bank transactions appearing multiple times on the same date",
        "category": "banking",
        "severity": "medium",
        "tolerance_percentage": None,
    },
    {
        "rule_id": "DOC_COMPLETENESS_001",
        "name": "Core Document Completeness Check",
        "description": "Verify presence of core KYC and income documents (PAN, Aadhaar, Salary Slip, Bank Statement, Form 16)",
        "category": "completeness",
        "severity": "medium",
        "tolerance_percentage": None,
    },
]


def seed_default_rules(db: Session) -> list[ValidationRule]:
    """Ensure all default configurable validation rules exist in PostgreSQL."""
    existing = {r.rule_id: r for r in db.scalars(select(ValidationRule)).all()}
    for rule_def in DEFAULT_VALIDATION_RULES:
        if rule_def["rule_id"] not in existing:
            rule = ValidationRule(**rule_def)
            db.add(rule)
            existing[rule.rule_id] = rule
    db.flush()
    return list(existing.values())


def _similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a.strip().lower(), b.strip().lower()).ratio()


def _pct_diff(a: float, b: float) -> float:
    denom = max(abs(a), abs(b), 1.0)
    return round((abs(a - b) / denom) * 100.0, 2)


def run_applicant_verification(db: Session, applicant_id: str) -> dict[str, Any]:
    """Run all enabled cross-document validation rules and persist structured ValidationResult rows."""
    applicant = db.scalar(
        select(Applicant)
        .options(
            selectinload(Applicant.documents).selectinload(Document.extracted_fields),
            selectinload(Applicant.validation_results),
        )
        .where(Applicant.id == applicant_id)
    )
    if not applicant:
        raise ValueError("Applicant not found")

    rules = {r.rule_id: r for r in seed_default_rules(db) if r.is_enabled}
    financials = analyze_applicant_financials(db, applicant_id)

    # Clear previous validation results for this applicant
    for old in list(applicant.validation_results):
        db.delete(old)
    db.flush()

    docs = applicant.documents
    doc_fields_by_type: dict[str, list[tuple[str, dict[str, str]]]] = {}
    for doc in docs:
        fmap = {
            f.field_name: (f.normalized_value or f.extracted_value)
            for f in doc.extracted_fields
            if (f.normalized_value or f.extracted_value) is not None
        }
        doc_fields_by_type.setdefault(doc.detected_type, []).append((doc.original_filename, fmap))

    results: list[ValidationResult] = []

    def add_result(
        rule_id: str,
        status: str,
        explanation: str,
        evidence: dict[str, Any] | list[Any],
        recommended_action: str | None = None,
    ) -> None:
        rule = rules.get(rule_id)
        if not rule:
            return
        res = ValidationResult(
            applicant_id=applicant.id,
            rule_id=rule.rule_id,
            rule_name=rule.name,
            category=rule.category,
            status=status,
            severity=rule.severity,
            explanation=explanation,
            evidence=evidence,
            recommended_action=recommended_action,
        )
        db.add(res)
        results.append(res)

    # 1. NAME_001
    if "NAME_001" in rules:
        tolerance = rules["NAME_001"].tolerance_percentage or 15.0
        min_sim = 1.0 - (tolerance / 100.0)
        name_sources: list[dict[str, Any]] = [
            {"source": "applicant_profile", "value": applicant.full_name}
        ]
        for doc_type, field_key in (
            ("pan_card", "name"),
            ("aadhaar_card", "name"),
            ("salary_slip", "employee_name"),
            ("bank_statement", "account_holder_name"),
            ("form_16", "taxpayer_name"),
        ):
            for fname, fmap in doc_fields_by_type.get(doc_type, []):
                if field_key in fmap:
                    name_sources.append({"source": f"{doc_type}:{fname}", "value": fmap[field_key]})

        if len(name_sources) < 2:
            add_result(
                "NAME_001",
                "missing_info",
                "Not enough documents with extracted names to perform cross-document name comparison.",
                {"sources": name_sources},
                "Upload and process KYC/income documents to verify applicant name.",
            )
        else:
            mismatches = []
            for item in name_sources[1:]:
                sim = _similarity(applicant.full_name, item["value"])
                if sim < min_sim:
                    mismatches.append({**item, "similarity": round(sim, 3)})
            if mismatches:
                add_result(
                    "NAME_001",
                    "failed",
                    f"Applicant name mismatch detected across {len(mismatches)} document(s).",
                    {"expected": applicant.full_name, "mismatches": mismatches, "all_sources": name_sources},
                    "Verify applicant identity manually and request name-change affidavit if applicable.",
                )
            else:
                add_result(
                    "NAME_001",
                    "passed",
                    f"Applicant name is consistent across {len(name_sources)} sources.",
                    {"sources": name_sources},
                )

    # 2. DOB_001
    if "DOB_001" in rules:
        dob_sources: list[dict[str, Any]] = []
        if applicant.date_of_birth:
            dob_sources.append({"source": "applicant_profile", "value": str(applicant.date_of_birth)})
        for doc_type in ("pan_card", "aadhaar_card"):
            for fname, fmap in doc_fields_by_type.get(doc_type, []):
                if "date_of_birth" in fmap:
                    dob_sources.append({"source": f"{doc_type}:{fname}", "value": fmap["date_of_birth"]})
        if len(dob_sources) < 2:
            add_result(
                "DOB_001",
                "missing_info",
                "Date of birth not available across multiple KYC sources.",
                {"sources": dob_sources},
                "Ensure PAN and Aadhaar cards are uploaded and processed.",
            )
        else:
            unique_dobs = {s["value"] for s in dob_sources}
            if len(unique_dobs) > 1:
                add_result(
                    "DOB_001",
                    "failed",
                    "Inconsistent date of birth detected across KYC documents.",
                    {"sources": dob_sources},
                    "Manually inspect original KYC documents to resolve date of birth discrepancy.",
                )
            else:
                add_result(
                    "DOB_001",
                    "passed",
                    "Date of birth matches across all available KYC documents.",
                    {"sources": dob_sources},
                )

    # 3. EMPLOYER_001
    if "EMPLOYER_001" in rules:
        tolerance = rules["EMPLOYER_001"].tolerance_percentage or 15.0
        min_sim = 1.0 - (tolerance / 100.0)
        emp_sources: list[dict[str, Any]] = []
        if applicant.employer_name:
            emp_sources.append({"source": "applicant_profile", "value": applicant.employer_name})
        for doc_type in ("salary_slip", "form_16", "itr"):
            for fname, fmap in doc_fields_by_type.get(doc_type, []):
                if "employer_name" in fmap:
                    emp_sources.append({"source": f"{doc_type}:{fname}", "value": fmap["employer_name"]})
        if len(emp_sources) < 2:
            add_result(
                "EMPLOYER_001",
                "missing_info",
                "Employer name not found across multiple documents.",
                {"sources": emp_sources},
                "Upload salary slips and Form 16 to verify employer consistency.",
            )
        else:
            baseline = emp_sources[0]["value"]
            mismatches = [
                {**s, "similarity": round(_similarity(baseline, s["value"]), 3)}
                for s in emp_sources[1:]
                if _similarity(baseline, s["value"]) < min_sim
            ]
            if mismatches:
                add_result(
                    "EMPLOYER_001",
                    "warning",
                    "Employer name differs across submitted employment/tax documents.",
                    {"baseline": baseline, "mismatches": mismatches, "sources": emp_sources},
                    "Confirm recent employer change or legal entity name variation with applicant.",
                )
            else:
                add_result(
                    "EMPLOYER_001",
                    "passed",
                    "Employer name is consistent across application, salary slips, and tax records.",
                    {"sources": emp_sources},
                )

    # 4. INCOME_001 (Declared income vs Salary Slip)
    if "INCOME_001" in rules:
        tol = rules["INCOME_001"].tolerance_percentage or 5.0
        declared = float(applicant.monthly_income or 0)
        avg_net = financials["salary_analysis"]["average_net_monthly_salary"]
        if avg_net is None:
            add_result(
                "INCOME_001",
                "missing_info",
                "No processed salary slip net salary available for comparison.",
                {"declared_monthly_income": declared},
                "Upload recent salary slips to verify declared income.",
            )
        else:
            diff_pct = _pct_diff(declared, avg_net)
            if diff_pct > tol:
                add_result(
                    "INCOME_001",
                    "failed",
                    f"Declared income ({declared:.2f}) differs from salary slip average net pay ({avg_net:.2f}) by {diff_pct}% (tolerance {tol}%).",
                    {"declared_monthly_income": declared, "salary_slip_net": avg_net, "diff_pct": diff_pct},
                    "Request clarification or updated salary slips from the applicant.",
                )
            else:
                add_result(
                    "INCOME_001",
                    "passed",
                    f"Declared income ({declared:.2f}) aligns with salary slip net salary ({avg_net:.2f}) within {tol}% tolerance.",
                    {"declared_monthly_income": declared, "salary_slip_net": avg_net, "diff_pct": diff_pct},
                )

    # 5. BANK_SALARY_001 (Bank salary credits vs Declared income)
    if "BANK_SALARY_001" in rules:
        tol = rules["BANK_SALARY_001"].tolerance_percentage or 5.0
        declared = float(applicant.monthly_income or 0)
        bank_stats = financials["bank_statement_analysis"]
        avg_credit = bank_stats["average_salary_credit"]
        consistency = bank_stats["salary_credit_consistency_pct"]
        if avg_credit is None:
            add_result(
                "BANK_SALARY_001",
                "missing_info",
                "No salary credit transactions identified in uploaded bank statements.",
                {"declared_monthly_income": declared, "transaction_count": bank_stats["transaction_count"]},
                "Review bank statement manually for non-standard salary narrations or missing credits.",
            )
        else:
            diff_pct = _pct_diff(declared, avg_credit)
            if diff_pct > tol:
                add_result(
                    "BANK_SALARY_001",
                    "failed",
                    f"Average bank salary credit ({avg_credit:.2f}) deviates from declared income ({declared:.2f}) by {diff_pct}%.",
                    {
                        "declared_monthly_income": declared,
                        "average_salary_credit": avg_credit,
                        "diff_pct": diff_pct,
                        "consistency_pct": consistency,
                    },
                    "Investigate income discrepancy with employer verification or additional bank statements.",
                )
            elif consistency is not None and consistency < 100.0:
                add_result(
                    "BANK_SALARY_001",
                    "warning",
                    f"Salary credits match declared income ({avg_credit:.2f}), but salary credit consistency is {consistency}% across statement months.",
                    {
                        "declared_monthly_income": declared,
                        "average_salary_credit": avg_credit,
                        "consistency_pct": consistency,
                    },
                    "Check for missing monthly salary credit(s) in the bank statement period.",
                )
            else:
                add_result(
                    "BANK_SALARY_001",
                    "passed",
                    f"Bank salary credits ({avg_credit:.2f}) are consistent (100%) and match declared income within {tol}%.",
                    {"declared_monthly_income": declared, "average_salary_credit": avg_credit},
                )

    # 6. DUP_TXN_001
    if "DUP_TXN_001" in rules:
        dups = financials["bank_statement_analysis"]["duplicate_transactions"]
        if dups:
            add_result(
                "DUP_TXN_001",
                "warning",
                f"Detected {len(dups)} potentially duplicate bank transaction entries.",
                {"duplicate_transactions": dups},
                "Inspect bank statement PDF for overlapping statement pages or duplicate entries.",
            )
        elif financials["bank_statement_analysis"]["transaction_count"] == 0:
            add_result(
                "DUP_TXN_001",
                "missing_info",
                "No bank transactions available to check for duplicates.",
                {},
            )
        else:
            add_result(
                "DUP_TXN_001",
                "passed",
                "No duplicate bank transactions detected.",
                {"transaction_count": financials["bank_statement_analysis"]["transaction_count"]},
            )

    # 7. DOC_COMPLETENESS_001
    if "DOC_COMPLETENESS_001" in rules:
        required_types = {"pan_card", "aadhaar_card", "salary_slip", "bank_statement", "form_16"}
        present_types = {d.detected_type for d in docs if d.status == "processed"}
        missing_types = sorted(required_types - present_types)
        if missing_types:
            add_result(
                "DOC_COMPLETENESS_001",
                "missing_info",
                f"Missing {len(missing_types)} core verification document(s): {', '.join(missing_types)}.",
                {"present": sorted(present_types), "missing": missing_types},
                f"Request applicant to upload missing documents: {', '.join(missing_types)}.",
            )
        else:
            add_result(
                "DOC_COMPLETENESS_001",
                "passed",
                "All core KYC, income, banking, and tax documents are uploaded and processed.",
                {"present": sorted(present_types)},
            )

    db.flush()
    return {
        "applicant_id": applicant.id,
        "results": results,
        "financial_analysis": financials,
    }
