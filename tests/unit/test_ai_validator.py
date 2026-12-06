from src.ai_analyzer.validator import AIOutputValidator
from src.policy_engine.loader import get_active_policies


def test_validator_rejects_hallucinated_evidence(db_session):
    policies = {p.policy_id: p for p in get_active_policies(db_session)}
    validator = AIOutputValidator(policies)
    turns = [
        {"turn_index": 0, "speaker": "AGENT", "text": "Hello, this is a recorded call with an AI assistant."},
    ]
    raw = [
        {
            "policy_id": "POL-CTX-007",
            "violation_category": "CONTEXTUAL_MISCONDUCT",
            "severity": "MEDIUM",
            "evidence": "This sentence was hallucinated by the LLM and never said",
            "turn_index": 0,
            "speaker": "AGENT",
            "confidence_score": 0.91,
            "rationale": "Hallucinated claim",
        }
    ]
    report = validator.validate(raw, turns)
    assert len(report.valid_findings) == 0
    assert report.rejected_count == 1
    assert "anti-hallucination" in report.rejection_reasons[0]


def test_validator_rejects_unknown_policy_and_bad_confidence(db_session):
    policies = {p.policy_id: p for p in get_active_policies(db_session)}
    validator = AIOutputValidator(policies)
    turns = [{"turn_index": 0, "speaker": "AGENT", "text": "Sign right now or lose this offer."}]
    raw = [
        {
            "policy_id": "POL-NONEXISTENT-999",
            "violation_category": "FAKE",
            "severity": "HIGH",
            "evidence": "Sign right now or lose this offer.",
            "confidence_score": 0.85,
            "rationale": "Unknown policy",
        },
        {
            "policy_id": "POL-CTX-007",
            "violation_category": "CONTEXTUAL_MISCONDUCT",
            "severity": "MEDIUM",
            "evidence": "Sign right now or lose this offer.",
            "confidence_score": 1.45,
            "rationale": "Out of range confidence",
        },
    ]
    report = validator.validate(raw, turns)
    assert len(report.valid_findings) == 0
    assert report.rejected_count == 2


def test_validator_accepts_grounded_valid_candidate(db_session):
    policies = {p.policy_id: p for p in get_active_policies(db_session)}
    validator = AIOutputValidator(policies)
    turns = [{"turn_index": 1, "speaker": "AGENT", "text": "This offer is only valid for the next 10 minutes."}]
    raw = [
        {
            "policy_id": "POL-CTX-007",
            "violation_category": "IGNORED_OVERWRITTEN",
            "severity": "MEDIUM",
            "evidence": "This offer is only valid for the next 10 minutes.",
            "turn_index": 1,
            "speaker": "AGENT",
            "confidence_score": 0.82,
            "rationale": "Artificial urgency",
        }
    ]
    report = validator.validate(raw, turns)
    assert len(report.valid_findings) == 1
    assert report.valid_findings[0].violation_category == "CONTEXTUAL_MISCONDUCT"
