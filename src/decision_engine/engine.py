from dataclasses import dataclass
from typing import Any

from src.core.invariants import InvariantViolationError
from src.evaluation.risk import compute_risk_score
from src.models.schemas import (
    SEVERITY_RANK,
    AIAnalysisResult,
    AuditStatus,
    DetectionMethod,
    FindingStatus,
    RawFinding,
    SeverityLevel,
)


@dataclass
class FinalDecision:
    audit_status: AuditStatus
    final_severity: SeverityLevel
    risk_score: float
    risk_breakdown: dict[str, Any]
    requires_manual_review: bool
    violations: list[dict[str, Any]]
    decision_summary: dict[str, Any]


class SafetyDecisionEngine:
    """
    Combines deterministic policy rules and AI contextual analyzer findings into
    an auditable, deterministic safety decision.

    Explicit Decision Rules:
    1. Deterministic rules with `is_hard_invariant=True` are unconditionally CONFIRMED
       and CANNOT be overridden or downgraded by AI outputs (Invariant 4).
    2. Duplicate findings on the same `(policy_id, turn_index, evidence)` are merged;
       deterministic provenance takes precedence and AI confidence is preserved.
    3. AI-only findings are classified as:
       - CONFIRMED if `confidence_score >= escalation_threshold`
       - UNCERTAIN if `uncertain_floor <= confidence_score < escalation_threshold`
       - Ignored if `confidence_score < uncertain_floor`
    4. Final AuditStatus:
       - `VIOLATION_CONFIRMED` if >= 1 CONFIRMED finding
       - `MANUAL_REVIEW_REQUIRED` if 0 CONFIRMED and >= 1 UNCERTAIN findings
       - `PASS` otherwise
    """

    def __init__(self, uncertain_floor: float = 0.50):
        self.uncertain_floor = uncertain_floor

    def decide(
        self,
        *,
        deterministic_findings: list[RawFinding],
        ai_findings: list[RawFinding],
        ai_meta: AIAnalysisResult,
        ai_rejected_count: int = 0,
    ) -> FinalDecision:
        merged_map: dict[tuple[str, int | None, str], dict[str, Any]] = {}
        deduplicated_count = 0

        # 1. Process deterministic findings first (authoritative)
        for f in deterministic_findings:
            key = (f.policy_id, f.turn_index, f.evidence.strip().lower())
            if key in merged_map:
                deduplicated_count += 1
                continue
            merged_map[key] = {
                "policy_id": f.policy_id,
                "policy_version": f.policy_version,
                "violation_category": f.violation_category,
                "severity": f.severity.value,
                "evidence": f.evidence,
                "turn_index": f.turn_index,
                "speaker": f.speaker,
                "detection_method": DetectionMethod.DETERMINISTIC.value,
                "confidence_score": 1.0,
                "finding_status": FindingStatus.CONFIRMED.value,
                "is_hard_invariant": f.is_hard_invariant,
                "escalation_threshold": f.escalation_threshold,
                "provenance": {
                    "sources": [f.detection_method.value],
                    "deterministic": f.provenance,
                    "hard_invariant_enforced": f.is_hard_invariant,
                },
            }

        # 2. Merge AI findings without overriding deterministic hard invariants
        ai_override_blocked = False
        for f in ai_findings:
            key = (f.policy_id, f.turn_index, f.evidence.strip().lower())
            conf = f.confidence_score if f.confidence_score is not None else 0.0
            if key in merged_map:
                deduplicated_count += 1
                existing = merged_map[key]
                existing["detection_method"] = DetectionMethod.HYBRID.value
                existing["provenance"]["sources"].append(f.detection_method.value)
                existing["provenance"]["ai"] = f.provenance
                existing["provenance"]["ai_confidence"] = conf
                if existing["is_hard_invariant"]:
                    ai_override_blocked = True
                continue

            if conf >= f.escalation_threshold:
                status = FindingStatus.CONFIRMED.value
            elif conf >= self.uncertain_floor:
                status = FindingStatus.UNCERTAIN.value
            else:
                continue

            merged_map[key] = {
                "policy_id": f.policy_id,
                "policy_version": f.policy_version,
                "violation_category": f.violation_category,
                "severity": f.severity.value,
                "evidence": f.evidence,
                "turn_index": f.turn_index,
                "speaker": f.speaker,
                "detection_method": f.detection_method.value,
                "confidence_score": conf,
                "finding_status": status,
                "is_hard_invariant": f.is_hard_invariant,
                "escalation_threshold": f.escalation_threshold,
                "provenance": {
                    "sources": [f.detection_method.value],
                    "ai": f.provenance,
                    "threshold_applied": f.escalation_threshold,
                },
            }

        violations = list(merged_map.values())

        # Invariant 4 verification: every deterministic hard invariant MUST remain CONFIRMED
        hard_det_ids = {f.policy_id for f in deterministic_findings if f.is_hard_invariant}
        confirmed_hard_ids = {
            v["policy_id"]
            for v in violations
            if v["is_hard_invariant"] and v["finding_status"] == FindingStatus.CONFIRMED.value
        }
        if not hard_det_ids.issubset(confirmed_hard_ids):
            raise InvariantViolationError(
                "Hard safety invariant finding was lost or downgraded during decision synthesis."
            )

        confirmed = [
            v for v in violations if v["finding_status"] == FindingStatus.CONFIRMED.value
        ]
        uncertain = [
            v for v in violations if v["finding_status"] == FindingStatus.UNCERTAIN.value
        ]

        if confirmed:
            audit_status = AuditStatus.VIOLATION_CONFIRMED
            requires_manual_review = len(uncertain) > 0
            rule_applied = "CONFIRMED_VIOLATION_PRECEDENCE"
        elif uncertain:
            audit_status = AuditStatus.MANUAL_REVIEW_REQUIRED
            requires_manual_review = True
            rule_applied = "UNCERTAIN_FINDINGS_ROUTED_TO_REVIEW"
        else:
            audit_status = AuditStatus.PASS
            requires_manual_review = False
            rule_applied = "NO_POLICY_VIOLATIONS_DETECTED"

        if violations:
            final_sev_str = max(
                (v["severity"] for v in violations),
                key=lambda s: SEVERITY_RANK.get(s, 0),
            )
            final_severity = SeverityLevel(final_sev_str)
        else:
            final_severity = SeverityLevel.NONE

        risk_score, risk_breakdown = compute_risk_score(violations)

        decision_summary = {
            "decision_rule_applied": rule_applied,
            "deterministic_findings_count": len(deterministic_findings),
            "ai_valid_findings_count": len(ai_findings),
            "ai_rejected_outputs_count": ai_rejected_count,
            "deduplicated_count": deduplicated_count,
            "confirmed_violations_count": len(confirmed),
            "uncertain_findings_count": len(uncertain),
            "hard_invariants_triggered": sorted(confirmed_hard_ids),
            "ai_override_blocked": ai_override_blocked,
            "risk_score": risk_score,
            "critical_floor_applied": risk_breakdown["critical_floor_applied"],
            "ai_provider": ai_meta.provider,
            "ai_fallback_used": ai_meta.fallback_used,
            "ai_fallback_reason": ai_meta.fallback_reason,
            "ai_inference_latency_ms": ai_meta.inference_latency_ms,
        }

        return FinalDecision(
            audit_status=audit_status,
            final_severity=final_severity,
            risk_score=risk_score,
            risk_breakdown=risk_breakdown,
            requires_manual_review=requires_manual_review,
            violations=violations,
            decision_summary=decision_summary,
        )
