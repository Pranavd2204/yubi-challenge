"""Run precision/recall/F1/FPR evaluation against the labeled synthetic dataset."""
import json
import sys
from pathlib import Path

from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.evaluation.metrics import evaluate_detection_pipeline
from src.models.db import Base
from src.persistence.database import build_engine
from src.policy_engine.loader import sync_policies_to_db


def main() -> None:
    engine = build_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with SessionLocal() as db:
        sync_policies_to_db(db)
        report = evaluate_detection_pipeline(db)

    print(
        json.dumps(
            {
                "total_samples": report.total_samples,
                "true_positives": report.true_positives,
                "false_positives": report.false_positives,
                "true_negatives": report.true_negatives,
                "false_negatives": report.false_negatives,
                "precision": report.precision,
                "recall": report.recall,
                "f1_score": report.f1_score,
                "false_positive_rate": report.false_positive_rate,
                "policy_match_accuracy": report.policy_match_accuracy,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
