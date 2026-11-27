from decimal import Decimal
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document import BankTransaction, Document, ExtractedField

LOW_BALANCE_THRESHOLD = 5000.0


def _to_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def analyze_applicant_financials(db: Session, applicant_id: str) -> dict[str, Any]:
    """Perform strictly deterministic Pandas financial calculations on bank statements and salary slips."""
    txns = db.scalars(
        select(BankTransaction).where(BankTransaction.applicant_id == applicant_id)
    ).all()

    bank_summary: dict[str, Any] = {
        "transaction_count": len(txns),
        "average_monthly_balance": None,
        "average_monthly_credits": None,
        "average_monthly_debits": None,
        "salary_credit_count": 0,
        "average_salary_credit": None,
        "salary_credit_consistency_pct": None,
        "insufficient_balance_periods": 0,
        "large_unusual_transactions": [],
        "duplicate_transactions": [],
        "monthly_trends": [],
    }

    if txns:
        rows = [
            {
                "id": t.id,
                "date": pd.Timestamp(t.transaction_date) if t.transaction_date else pd.NaT,
                "description": t.description,
                "credit": float(t.credit_amount or Decimal("0.00")),
                "debit": float(t.debit_amount or Decimal("0.00")),
                "balance": float(t.closing_balance) if t.closing_balance is not None else None,
                "is_salary": bool(t.is_salary_credit),
            }
            for t in txns
        ]
        df = pd.DataFrame(rows)

        # Duplicate transaction detection (same date + normalized description + credit + debit)
        df["dup_key"] = (
            df["date"].astype(str)
            + "|"
            + df["description"].str.lower().str.strip()
            + "|"
            + df["credit"].round(2).astype(str)
            + "|"
            + df["debit"].round(2).astype(str)
        )
        dup_mask = df.duplicated(subset=["dup_key"], keep=False)
        if dup_mask.any():
            dup_rows = df[dup_mask]
            bank_summary["duplicate_transactions"] = [
                {
                    "date": str(r["date"].date()) if pd.notna(r["date"]) else None,
                    "description": r["description"],
                    "credit": round(float(r["credit"]), 2),
                    "debit": round(float(r["debit"]), 2),
                }
                for _, r in dup_rows.iterrows()
            ]

        # Monthly aggregations
        dated_df = df.dropna(subset=["date"]).copy()
        if not dated_df.empty:
            dated_df["month"] = dated_df["date"].dt.strftime("%Y-%m")
            monthly = (
                dated_df.groupby("month", sort=True)
                .agg(
                    credits=("credit", "sum"),
                    debits=("debit", "sum"),
                    closing_balance=("balance", "last"),
                    salary_credits=("credit", lambda s: float(s[dated_df.loc[s.index, "is_salary"]].sum())),
                )
                .reset_index()
            )
            bank_summary["average_monthly_credits"] = round(float(monthly["credits"].mean()), 2)
            bank_summary["average_monthly_debits"] = round(float(monthly["debits"].mean()), 2)
            if monthly["closing_balance"].notna().any():
                bank_summary["average_monthly_balance"] = round(
                    float(monthly["closing_balance"].dropna().mean()), 2
                )
            bank_summary["monthly_trends"] = [
                {
                    "month": str(r["month"]),
                    "credits": round(float(r["credits"]), 2),
                    "debits": round(float(r["debits"]), 2),
                    "salary_credits": round(float(r["salary_credits"]), 2),
                    "closing_balance": round(float(r["closing_balance"]), 2)
                    if pd.notna(r["closing_balance"])
                    else None,
                }
                for _, r in monthly.iterrows()
            ]
            months_count = len(monthly)
            months_with_salary = int((monthly["salary_credits"] > 0).sum())
            bank_summary["salary_credit_consistency_pct"] = (
                round((months_with_salary / months_count) * 100.0, 2) if months_count > 0 else 0.0
            )

        salary_df = df[df["is_salary"] & (df["credit"] > 0)]
        bank_summary["salary_credit_count"] = int(len(salary_df))
        if not salary_df.empty:
            bank_summary["average_salary_credit"] = round(float(salary_df["credit"].mean()), 2)

        bal_series = df["balance"].dropna()
        if not bal_series.empty:
            bank_summary["insufficient_balance_periods"] = int((bal_series < LOW_BALANCE_THRESHOLD).sum())

        # Large unusual non-salary transactions (> 2.5x median absolute amount and >= 50,000)
        df["amount"] = df[["credit", "debit"]].max(axis=1)
        non_salary = df[~df["is_salary"] & (df["amount"] > 0)]
        if len(non_salary) >= 2:
            median_amt = float(non_salary["amount"].median())
            threshold = max(50000.0, median_amt * 2.5)
            unusual = non_salary[non_salary["amount"] >= threshold]
            bank_summary["large_unusual_transactions"] = [
                {
                    "date": str(r["date"].date()) if pd.notna(r["date"]) else None,
                    "description": r["description"],
                    "amount": round(float(r["amount"]), 2),
                    "type": "credit" if r["credit"] >= r["debit"] else "debit",
                }
                for _, r in unusual.iterrows()
            ]

    # Salary slip deterministic calculations
    salary_docs = db.scalars(
        select(Document).where(
            Document.applicant_id == applicant_id,
            Document.detected_type == "salary_slip",
        )
    ).all()

    net_salaries: list[float] = []
    gross_salaries: list[float] = []
    deductions_list: list[float] = []

    for doc in salary_docs:
        fields = db.scalars(
            select(ExtractedField).where(ExtractedField.document_id == doc.id)
        ).all()
        fmap = {f.field_name: f.normalized_value or f.extracted_value for f in fields}
        net = _to_float(fmap.get("net_salary"))
        gross = _to_float(fmap.get("gross_salary"))
        ded = _to_float(fmap.get("deductions"))
        if net is not None:
            net_salaries.append(net)
        if gross is not None:
            gross_salaries.append(gross)
        if ded is not None:
            deductions_list.append(ded)

    salary_summary: dict[str, Any] = {
        "salary_slips_count": len(salary_docs),
        "average_net_monthly_salary": round(float(pd.Series(net_salaries).mean()), 2)
        if net_salaries
        else None,
        "average_gross_salary": round(float(pd.Series(gross_salaries).mean()), 2)
        if gross_salaries
        else None,
        "average_deductions": round(float(pd.Series(deductions_list).mean()), 2)
        if deductions_list
        else None,
        "income_variation_pct": None,
    }
    if len(net_salaries) >= 2 and min(net_salaries) > 0:
        s = pd.Series(net_salaries)
        salary_summary["income_variation_pct"] = round(
            float(((s.max() - s.min()) / s.mean()) * 100.0), 2
        )

    return {
        "bank_statement_analysis": bank_summary,
        "salary_analysis": salary_summary,
        "disclaimer": (
            "Financial figures are deterministic calculations intended as indicators for human review, "
            "not confirmed fraud or automated credit risk decisions."
        ),
    }
