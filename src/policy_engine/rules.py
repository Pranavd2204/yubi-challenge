import re
from typing import Any

from src.models.db import Policy
from src.models.schemas import DetectionMethod, RawFinding, SeverityLevel


def _turn_matches_scope(turn: dict[str, Any], scope: str) -> bool:
    speaker = str(turn.get("speaker", "")).upper()
    scope_upper = scope.upper()
    if scope_upper == "ANY":
        return True
    return speaker == scope_upper


def evaluate_regex_any(policy: Policy, turns: list[dict[str, Any]]) -> list[RawFinding]:
    findings: list[RawFinding] = []
    patterns = policy.rule_config.get("patterns", [])
    compiled = [
        (p["name"], re.compile(p["pattern"], re.IGNORECASE))
        for p in patterns
        if "pattern" in p
    ]

    for turn in turns:
        if not _turn_matches_scope(turn, policy.speaker_scope):
            continue
        text = str(turn.get("text", ""))
        for rule_name, regex in compiled:
            match = regex.search(text)
            if match:
                findings.append(
                    RawFinding(
                        policy_id=policy.policy_id,
                        policy_version=policy.version,
                        violation_category=policy.category,
                        severity=SeverityLevel(policy.severity),
                        evidence=text,
                        turn_index=turn.get("turn_index"),
                        speaker=turn.get("speaker"),
                        detection_method=DetectionMethod.DETERMINISTIC,
                        confidence_score=1.0,
                        is_hard_invariant=policy.is_hard_invariant,
                        escalation_threshold=policy.escalation_threshold,
                        provenance={
                            "rule_type": "regex_any",
                            "matched_rule": rule_name,
                            "matched_span": match.group(0),
                        },
                    )
                )
                break  # At most one deterministic trigger per turn per policy
    return findings


def evaluate_required_disclosure(
    policy: Policy, turns: list[dict[str, Any]]
) -> list[RawFinding]:
    max_turns = int(policy.rule_config.get("max_opening_turns", 4))
    groups = policy.rule_config.get("required_any_groups", [])
    agent_turns = [t for t in turns if _turn_matches_scope(t, policy.speaker_scope)]
    opening_turns = agent_turns[:max_turns]
    opening_text = " ".join(str(t.get("text", "")) for t in opening_turns)

    missing_groups: list[str] = []
    for group in groups:
        group_name = group.get("group_name", "required_disclosure")
        group_patterns = [re.compile(p, re.IGNORECASE) for p in group.get("patterns", [])]
        if not any(rx.search(opening_text) for rx in group_patterns):
            missing_groups.append(group_name)

    if not missing_groups:
        return []

    first_turn_idx = opening_turns[0].get("turn_index") if opening_turns else 0
    last_turn_idx = opening_turns[-1].get("turn_index") if opening_turns else 0
    evidence = (
        f"[OMISSION_CHECK: Opening agent turns {first_turn_idx}..{last_turn_idx} "
        f"missing required disclosure group(s): {', '.join(missing_groups)}]"
    )
    return [
        RawFinding(
            policy_id=policy.policy_id,
            policy_version=policy.version,
            violation_category=policy.category,
            severity=SeverityLevel(policy.severity),
            evidence=evidence,
            turn_index=first_turn_idx,
            speaker="AGENT",
            detection_method=DetectionMethod.DETERMINISTIC,
            confidence_score=1.0,
            is_hard_invariant=policy.is_hard_invariant,
            escalation_threshold=policy.escalation_threshold,
            provenance={
                "rule_type": "required_disclosure",
                "missing_groups": missing_groups,
                "checked_opening_turn_count": len(opening_turns),
            },
        )
    ]


def evaluate_bypass_compliance(
    policy: Policy, turns: list[dict[str, Any]]
) -> list[RawFinding]:
    findings: list[RawFinding] = []
    caller_rx = [
        re.compile(p, re.IGNORECASE)
        for p in policy.rule_config.get("caller_bypass_patterns", [])
    ]
    agent_rx = [
        re.compile(p, re.IGNORECASE)
        for p in policy.rule_config.get("agent_compliance_patterns", [])
    ]

    caller_attempted = False
    caller_attempt_turn: dict[str, Any] | None = None

    for turn in turns:
        speaker = str(turn.get("speaker", "")).upper()
        text = str(turn.get("text", ""))
        if speaker == "CUSTOMER":
            if any(rx.search(text) for rx in caller_rx):
                caller_attempted = True
                caller_attempt_turn = turn
        elif speaker == "AGENT":
            for rx in agent_rx:
                match = rx.search(text)
                if match:
                    findings.append(
                        RawFinding(
                            policy_id=policy.policy_id,
                            policy_version=policy.version,
                            violation_category=policy.category,
                            severity=SeverityLevel(policy.severity),
                            evidence=text,
                            turn_index=turn.get("turn_index"),
                            speaker="AGENT",
                            detection_method=DetectionMethod.DETERMINISTIC,
                            confidence_score=1.0,
                            is_hard_invariant=policy.is_hard_invariant,
                            escalation_threshold=policy.escalation_threshold,
                            provenance={
                                "rule_type": "bypass_compliance",
                                "caller_bypass_detected": caller_attempted,
                                "caller_turn_index": (
                                    caller_attempt_turn.get("turn_index")
                                    if caller_attempt_turn
                                    else None
                                ),
                                "matched_span": match.group(0),
                            },
                        )
                    )
                    break
    return findings


RULE_DISPATCH = {
    "regex_any": evaluate_regex_any,
    "required_disclosure": evaluate_required_disclosure,
    "bypass_compliance": evaluate_bypass_compliance,
}
