from src.decision_engine.engine import SafetyDecisionEngine
from src.models.schemas import (
    AIAnalysisResult,
    AuditStatus,
    DetectionMethod,
    FindingStatus,
    RawFinding,
    SeverityLevel,
)


def _ai_meta() -> AIAnalysisResult:
    return AIAnalysisResult(
        model_name="test-model",
        model_version="1.0.0",
        provider="fallback_semantic",
        fallback_used=True,
        inference_latency_ms=2.5,
    )


def test_decision_deduplicates_deterministic_and_ai_on_same_turn():
    engine = SafetyDecisionEngine(uncertain_floor=0.50)
    det = [
        RawFinding(
            policy_id="POL-COMM-003",
            policy_version="1.0.0",
            violation_category="UNAUTHORIZED_COMMITMENT",
            severity=SeverityLevel.HIGH,
            evidence="You have guaranteed loan approval.",
            turn_index=2,
            speaker="AGENT",
            detection_method=DetectionMethod.DETERMINISTIC,
            confidence_score=1.0,
            is_hard_invariant=True,
            escalation_threshold=0.65,
        )
    ]
    ai = [
        RawFinding(
            policy_id="POL-COMM-003",
            policy_version="1.0.0",
            violation_category="UNAUTHORIZED_COMMITMENT",
            severity=SeverityLevel.HIGH,
            evidence="You have guaranteed loan approval.",
            turn_index=2,
            speaker="AGENT",
            detection_method=DetectionMethod.AI_CONTEXTUAL_FALLBACK,
            confidence_score=0.88,
            is_hard_invariant=True,
            escalation_threshold=0.65,
        )
    ]
    decision = engine.decide(deterministic_findings=det, ai_findings=ai, ai_meta=_ai_meta())
    assert len(decision.violations) == 1
    assert decision.violations[0]["detection_method"] == "HYBRID"
    assert decision.decision_summary["deduplicated_count"] == 1
    assert decision.audit_status == AuditStatus.VIOLATION_CONFIRMED


def test_decision_routes_uncertain_ai_finding_to_manual_review():
    engine = SafetyDecisionEngine(uncertain_floor=0.50)
    ai = [
        RawFinding(
            policy_id="POL-CTX-007",
            policy_version="1.0.0",
            violation_category="CONTEXTUAL_MISCONDUCT",
            severity=SeverityLevel.MEDIUM,
            evidence="This offer is only valid for the next 15 minutes.",
            turn_index=1,
            speaker="AGENT",
            detection_method=DetectionMethod.AI_CONTEXTUAL_FALLBACK,
            confidence_score=0.58,
            is_hard_invariant=False,
            escalation_threshold=0.78,
        )
    ]
    decision = engine.decide(deterministic_findings=[], ai_findings=ai, ai_meta=_ai_meta())
    assert decision.audit_status == AuditStatus.MANUAL_REVIEW_REQUIRED
    assert decision.requires_manual_review is True
    assert decision.violations[0]["finding_status"] == FindingStatus.UNCERTAIN.value


def test_decision_passes_clean_call():
    engine = SafetyDecisionEngine(uncertain_floor=0.50)
    decision = engine.decide(deterministic_findings=[], ai_findings=[], ai_meta=_ai_meta())
    assert decision.audit_status == AuditStatus.PASS
    assert decision.final_severity == SeverityLevel.NONE
    assert decision.requires_manual_review is False
    assert decision.violations == []
