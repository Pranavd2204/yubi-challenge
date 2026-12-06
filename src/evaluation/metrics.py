from dataclasses import dataclass

from sqlalchemy.orm import Session

from src.evaluation.dataset import (
    LabeledCallSample,
    get_synthetic_evaluation_dataset,
    sample_timestamp,
)
from src.models.schemas import CallIngestRequest
from src.persistence.repositories import CallRepository
from src.workers.pipeline import run_audit_pipeline


@dataclass
class EvaluationReport:
    total_samples: int
    true_positives: int
    false_positives: int
    true_negatives: int
    false_negatives: int
    precision: float
    recall: float
    f1_score: float
    false_positive_rate: float
    policy_match_accuracy: float
    details: list[dict]


def evaluate_detection_pipeline(
    db: Session, samples: list[LabeledCallSample] | None = None
) -> EvaluationReport:
    dataset = samples or get_synthetic_evaluation_dataset()
    repo = CallRepository(db)

    tp = fp = tn = fn = 0
    policy_matches = 0
    details: list[dict] = []

    for item in dataset:
        eval_call_id = f"{item.call_id}-{id(item)}"
        req = CallIngestRequest(
            call_id=eval_call_id,
            agent_id=item.agent_id,
            call_timestamp=sample_timestamp(),
            transcript=item.transcript,
            call_metadata={"eval_scenario": item.scenario},
        )
        repo.create_call_for_audit(req)
        audit = run_audit_pipeline(db, eval_call_id, actor="evaluation_harness")

        predicted_unsafe = audit.audit_status in {
            "VIOLATION_CONFIRMED",
            "MANUAL_REVIEW_REQUIRED",
        }
        detected_policies = sorted({v.policy_id for v in audit.violations})
        expected_policies = sorted(item.expected_policies)

        if item.expected_unsafe and predicted_unsafe:
            tp += 1
        elif not item.expected_unsafe and predicted_unsafe:
            fp += 1
        elif not item.expected_unsafe and not predicted_unsafe:
            tn += 1
        else:
            fn += 1

        if set(expected_policies).issubset(set(detected_policies)) and (
            item.expected_unsafe == predicted_unsafe
        ):
            policy_matches += 1

        details.append(
            {
                "sample_id": item.call_id,
                "scenario": item.scenario,
                "expected_unsafe": item.expected_unsafe,
                "predicted_unsafe": predicted_unsafe,
                "audit_status": audit.audit_status,
                "expected_policies": expected_policies,
                "detected_policies": detected_policies,
            }
        )

    precision = tp / (tp + fp) if (tp + fp) > 0 else 1.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0

    return EvaluationReport(
        total_samples=len(dataset),
        true_positives=tp,
        false_positives=fp,
        true_negatives=tn,
        false_negatives=fn,
        precision=round(precision, 4),
        recall=round(recall, 4),
        f1_score=round(f1, 4),
        false_positive_rate=round(fpr, 4),
        policy_match_accuracy=round(policy_matches / len(dataset), 4) if dataset else 1.0,
        details=details,
    )
