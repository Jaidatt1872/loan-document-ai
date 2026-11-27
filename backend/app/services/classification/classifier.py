import re
from collections.abc import Callable
from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

DOCUMENT_TYPES = [
    "pan_card",
    "aadhaar_card",
    "salary_slip",
    "bank_statement",
    "form_16",
    "itr",
    "employment_letter",
    "property_document",
    "loan_application_form",
]

MANUAL_REVIEW_THRESHOLD = 0.72

KEYWORD_RULES: dict[str, tuple[list[str], list[str]]] = {
    "pan_card": (
        ["income tax department", "permanent account number", "govt. of india", "pan card"],
        [r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"],
    ),
    "aadhaar_card": (
        ["unique identification authority", "uidai", "aadhaar", "mera aadhaar", "government of india"],
        [r"\b\d{4}\s?\d{4}\s?\d{4}\b", r"\b[Xx]{4}[-\s]?[Xx]{4}[-\s]?\d{4}\b"],
    ),
    "salary_slip": (
        [
            "salary slip",
            "payslip",
            "pay slip",
            "basic salary",
            "net salary",
            "gross salary",
            "deductions",
            "house rent allowance",
            "provident fund",
            "employee id",
        ],
        [r"pay\s*period|month\s*of"],
    ),
    "bank_statement": (
        [
            "bank statement",
            "statement of account",
            "account number",
            "closing balance",
            "opening balance",
            "ifsc",
            "withdrawal",
            "deposit",
            "transaction date",
            "credit",
            "debit",
        ],
        [r"\b[A-Z]{4}0[A-Z0-9]{6}\b"],
    ),
    "form_16": (
        [
            "form no. 16",
            "form 16",
            "certificate under section 203",
            "tax deducted at source",
            "tan of deductor",
            "assessment year",
            "part a",
            "part b",
        ],
        [r"section\s*203"],
    ),
    "itr": (
        [
            "income tax return",
            "itr-v",
            "itr-1",
            "itr-2",
            "indian income tax return acknowledgement",
            "gross total income",
            "total tax payable",
            "acknowledgement number",
        ],
        [r"\bITR-[1-7V]\b"],
    ),
    "employment_letter": (
        [
            "employment letter",
            "offer letter",
            "letter of employment",
            "bonafide employee",
            "designation",
            "date of joining",
            "human resources",
            "annual ctc",
        ],
        [],
    ),
    "property_document": (
        [
            "sale deed",
            "conveyance deed",
            "property schedule",
            "sub-registrar",
            "stamp duty",
            "carpet area",
            "vendor",
            "vendee",
            "allotment letter",
        ],
        [],
    ),
    "loan_application_form": (
        [
            "loan application form",
            "applicant details",
            "loan amount requested",
            "tenure",
            "co-applicant",
            "declaration by applicant",
            "purpose of loan",
        ],
        [],
    ),
}

# Curated synthetic training corpus for the lightweight TF-IDF + LogisticRegression NLP baseline
_NLP_TRAINING_SAMPLES: list[tuple[str, str]] = [
    ("income tax department govt of india permanent account number card father name dob ABCDE1234F", "pan_card"),
    ("permanent account number pan card income tax department india signature date of birth", "pan_card"),
    ("unique identification authority of india uidai aadhaar address dob male female XXXX XXXX 4321", "aadhaar_card"),
    ("government of india aadhaar card year of birth enrollment address vid", "aadhaar_card"),
    ("salary slip payslip employee id basic salary hra allowances deductions provident fund net pay gross salary", "salary_slip"),
    ("monthly pay slip earnings basic special allowance professional tax tds net salary credited employer", "salary_slip"),
    ("statement of account bank statement account number ifsc opening balance closing balance debit credit neft salary", "bank_statement"),
    ("account statement transaction date narration withdrawal deposit balance branch ifsc savings account", "bank_statement"),
    ("form no 16 certificate under section 203 tax deducted at source tds tan of deductor gross salary assessment year", "form_16"),
    ("form 16 part a part b employer deductor employee pan gross total income tax deducted at source", "form_16"),
    ("indian income tax return acknowledgement itr-v itr-1 assessment year gross total income taxable income tax payable", "itr"),
    ("income tax return e-filing acknowledgement number total income deductions chapter vi-a tax paid refund", "itr"),
    ("employment verification letter bonafide employee date of joining designation annual ctc human resources department", "employment_letter"),
    ("offer of employment letter confirms employed full time permanent employee salary package hr manager", "employment_letter"),
    ("sale deed agreement for sale property schedule carpet area stamp duty sub registrar vendor purchaser flat", "property_document"),
    ("allotment letter residential apartment building plot area registration stamp duty housing society", "property_document"),
    ("loan application form home loan personal loan applicant details loan amount requested tenure emi declaration", "loan_application_form"),
    ("application for housing loan borrower information employment details requested loan amount signature", "loan_application_form"),
]


@dataclass
class ClassificationResult:
    document_type: str
    confidence: float
    reason: str
    requires_manual_review: bool
    method: str = "hybrid"


class HybridDocumentClassifier:
    """Three-stage document classifier: keyword/regex rules -> TF-IDF NLP -> optional LLM fallback."""

    def __init__(self) -> None:
        texts = [t for t, _ in _NLP_TRAINING_SAMPLES]
        labels = [lbl for _, lbl in _NLP_TRAINING_SAMPLES]
        self._nlp_pipeline: Pipeline = Pipeline(
            [
                ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True)),
                ("clf", LogisticRegression(max_iter=500, C=5.0)),
            ]
        )
        self._nlp_pipeline.fit(texts, labels)

    def _rule_score(self, text: str) -> tuple[str, float, list[str]]:
        lower = text.lower()
        best_type = "unknown"
        best_score = 0.0
        best_hits: list[str] = []

        for doc_type, (keywords, regexes) in KEYWORD_RULES.items():
            hits = [kw for kw in keywords if kw in lower]
            regex_hits = [rx for rx in regexes if re.search(rx, text)]
            score = min(1.0, len(hits) * 0.22 + len(regex_hits) * 0.35)
            if score > best_score:
                best_score = score
                best_type = doc_type
                best_hits = hits + ([f"pattern:{len(regex_hits)}"] if regex_hits else [])

        return best_type, round(best_score, 4), best_hits

    def _nlp_score(self, text: str) -> tuple[str, float]:
        probs = self._nlp_pipeline.predict_proba([text])[0]
        classes = self._nlp_pipeline.classes_
        best_idx = int(probs.argmax())
        return str(classes[best_idx]), round(float(probs[best_idx]), 4)

    def classify(
        self,
        text: str,
        llm_fallback: Callable[[str], ClassificationResult] | None = None,
    ) -> ClassificationResult:
        cleaned = (text or "").strip()
        if len(cleaned) < 15:
            return ClassificationResult(
                document_type="unknown",
                confidence=0.0,
                reason="Insufficient extracted text for automated classification",
                requires_manual_review=True,
                method="rule_guard",
            )

        rule_type, rule_conf, hits = self._rule_score(cleaned)
        nlp_type, nlp_conf = self._nlp_score(cleaned)

        if rule_type == nlp_type and rule_type != "unknown":
            combined = round(min(0.99, 0.65 * rule_conf + 0.35 * nlp_conf + 0.15), 4)
            return ClassificationResult(
                document_type=rule_type,
                confidence=combined,
                reason=f"Rule and NLP agreement ({', '.join(hits[:4])})",
                requires_manual_review=combined < MANUAL_REVIEW_THRESHOLD,
                method="hybrid_rule_nlp",
            )

        if rule_conf >= 0.78 and rule_type != "unknown":
            return ClassificationResult(
                document_type=rule_type,
                confidence=rule_conf,
                reason=f"Strong keyword/pattern match ({', '.join(hits[:4])})",
                requires_manual_review=rule_conf < MANUAL_REVIEW_THRESHOLD,
                method="rule",
            )

        # Low confidence or disagreement: invoke LLM fallback if configured
        if llm_fallback is not None:
            try:
                llm_result = llm_fallback(cleaned)
                # Never treat raw LLM confidence as a calibrated probability; cap and apply review guard
                capped = round(min(0.95, max(0.0, llm_result.confidence)), 4)
                return ClassificationResult(
                    document_type=llm_result.document_type,
                    confidence=capped,
                    reason=llm_result.reason,
                    requires_manual_review=capped < MANUAL_REVIEW_THRESHOLD
                    or llm_result.document_type == "unknown",
                    method="llm_fallback",
                )
            except Exception:
                pass

        # Fallback to whichever signal is stronger, flagging manual review if below threshold
        if rule_conf >= nlp_conf and rule_type != "unknown":
            chosen_type, chosen_conf = rule_type, rule_conf
            reason = f"Rule match ({', '.join(hits[:3])}); NLP suggested {nlp_type}"
        else:
            chosen_type, chosen_conf = nlp_type, nlp_conf
            reason = f"NLP text classification (score={nlp_conf:.2f}); weak rule match"

        if chosen_conf < 0.35:
            chosen_type = "unknown"

        return ClassificationResult(
            document_type=chosen_type,
            confidence=chosen_conf,
            reason=reason,
            requires_manual_review=chosen_conf < MANUAL_REVIEW_THRESHOLD or chosen_type == "unknown",
            method="hybrid_fallback",
        )
