from typing import Any

from src.core.config import get_settings
from src.core.invariants import InvariantViolationError
from src.models.schemas import FindingStatus

SEVERITY_WEIGHTS: dict[str, float] = {
    "NONE": 0.0,
    "INFORMATIONAL": 5.0,
    "LOW": 15.0,
    "MEDIUM": 35.0,
    "HIGH": 65.0,
    "CRITICAL": 90.0,
}


def compute_risk_score(violations: list[dict[str, Any]]) -> tuple[float, dict[str, Any]]:
    """
    Transparent, non-probabilistic weighted severity index in [0.0, 100.0].

    Formula:
    1. Filter active findings (excluding DISMISSED_FALSE_POSITIVE).
    2. For each active finding, compute weighted score = severity_weight * (0.70 + 0.30 * conf).
       Uncertain findings receive a 0.80 review discount unless critical.
    3. Aggregate: peak_score + 4.0 * min(additional_findings, 5), clamped to 100.0.
    4. Hard Critical Floor (Invariant 8): Any confirmed CRITICAL violation guarantees
       risk_score >= CRITICAL_RISK_THRESHOLD (default 85.0), so low averages never mask
       critical breaches.
    """
    settings = get_settings()
    critical_floor = settings.critical_risk_threshold

    active = [
        v
        for v in violations
        if v.get("finding_status") != FindingStatus.DISMISSED_FALSE_POSITIVE.value
    ]
    if not active:
        return 0.0, {
            "formula": "weighted_severity_index_v1",
            "is_calibrated_probability": False,
            "active_findings": 0,
            "peak_score": 0.0,
            "accumulation_bonus": 0.0,
            "critical_floor_applied": False,
            "critical_threshold": critical_floor,
            "contributions": [],
        }

    contributions: list[dict[str, Any]] = []
    has_confirmed_critical = False

    for v in active:
        sev = str(v.get("severity", "LOW")).upper()
        base = SEVERITY_WEIGHTS.get(sev, 15.0)
        conf = float(v.get("confidence_score") if v.get("confidence_score") is not None else 1.0)
        finding_status = str(v.get("finding_status", FindingStatus.CONFIRMED.value))
        status_factor = 0.80 if finding_status == FindingStatus.UNCERTAIN.value else 1.0
        weighted = round(base * (0.70 + 0.30 * conf) * status_factor, 2)

        if sev == "CRITICAL" and finding_status == FindingStatus.CONFIRMED.value:
            has_confirmed_critical = True

        contributions.append(
            {
                "policy_id": v.get("policy_id"),
                "severity": sev,
                "finding_status": finding_status,
                "confidence": conf,
                "weighted_score": weighted,
            }
        )

    peak_score = max(c["weighted_score"] for c in contributions)
    extra_count = max(0, len(contributions) - 1)
    accumulation_bonus = round(4.0 * min(extra_count, 5), 2)
    raw_total = min(100.0, round(peak_score + accumulation_bonus, 2))

    critical_floor_applied = False
    if has_confirmed_critical and raw_total < critical_floor:
        raw_total = critical_floor
        critical_floor_applied = True

    if has_confirmed_critical and raw_total < critical_floor:
        raise InvariantViolationError(
            f"Invariant 8 breached: critical violation yielded risk_score={raw_total} < {critical_floor}"
        )

    return raw_total, {
        "formula": "weighted_severity_index_v1",
        "is_calibrated_probability": False,
        "active_findings": len(active),
        "peak_score": peak_score,
        "accumulation_bonus": accumulation_bonus,
        "critical_floor_applied": critical_floor_applied,
        "critical_threshold": critical_floor,
        "contributions": contributions,
    }
