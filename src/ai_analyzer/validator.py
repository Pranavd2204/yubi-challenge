from typing import Any

from pydantic import ValidationError

from src.models.db import Policy
from src.models.schemas import AICandidateViolation


class AIValidationReport:
    def __init__(
        self,
        valid_findings: list[AICandidateViolation],
        rejected_count: int,
        rejection_reasons: list[str],
    ):
        self.valid_findings = valid_findings
        self.rejected_count = rejected_count
        self.rejection_reasons = rejection_reasons


class AIOutputValidator:
    """
    Validates raw AI model predictions against strict schemas, active policy registry,
    and transcript evidence grounding (prevents hallucinated quotes/policies).
    """

    def __init__(self, active_policies: dict[str, Policy]):
        self.active_policies = active_policies

    def validate(
        self, raw_candidates: list[dict[str, Any]], turns: list[dict[str, Any]]
    ) -> AIValidationReport:
        valid: list[AICandidateViolation] = []
        rejected_count = 0
        reasons: list[str] = []

        transcript_text_lower = " ".join(str(t.get("text", "")).lower() for t in turns)

        for idx, item in enumerate(raw_candidates):
            try:
                candidate = AICandidateViolation(**item)
            except ValidationError as exc:
                rejected_count += 1
                reasons.append(f"candidate[{idx}]: schema validation failed ({exc.error_count()} errors)")
                continue

            policy = self.active_policies.get(candidate.policy_id)
            if policy is None:
                rejected_count += 1
                reasons.append(
                    f"candidate[{idx}]: references unknown or disabled policy_id={candidate.policy_id}"
                )
                continue

            if candidate.evidence.lower().strip() not in transcript_text_lower:
                rejected_count += 1
                reasons.append(
                    f"candidate[{idx}]: evidence quote not found in transcript (anti-hallucination guard)"
                )
                continue

            # Align category to canonical policy category
            candidate.violation_category = policy.category
            valid.append(candidate)

        return AIValidationReport(
            valid_findings=valid,
            rejected_count=rejected_count,
            rejection_reasons=reasons,
        )
