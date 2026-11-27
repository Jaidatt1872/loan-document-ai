"""CLI script to run the ground-truth evaluation benchmark and print a JSON report."""
from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.services.evaluation.evaluator import run_ground_truth_evaluation  # noqa: E402


def main() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        run = run_ground_truth_evaluation(db)
        db.commit()
        report = {
            "evaluation_id": run.id,
            "dataset_name": run.dataset_name,
            "ocr_char_accuracy": run.ocr_char_accuracy,
            "classification_accuracy": run.classification_accuracy,
            "extraction_precision": run.extraction_precision,
            "extraction_recall": run.extraction_recall,
            "extraction_f1": run.extraction_f1,
            "rag_retrieval_relevance": run.rag_retrieval_relevance,
            "hallucination_rate": run.hallucination_rate,
            "avg_latency_ms": run.avg_latency_ms,
            "details": run.details,
        }
        print(json.dumps(report, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
