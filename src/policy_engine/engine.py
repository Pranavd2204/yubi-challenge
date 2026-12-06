from typing import Any

from sqlalchemy.orm import Session

from src.models.db import Policy
from src.models.schemas import RawFinding
from src.policy_engine.loader import get_active_policies, load_policies_yaml
from src.policy_engine.rules import RULE_DISPATCH


class DeterministicPolicyEngine:
    """Evaluates deterministic and hybrid-deterministic policy rules against normalized turns."""

    def __init__(self, policies: list[Policy], bundle_version: str):
        self.policies = policies
        self.bundle_version = bundle_version

    @classmethod
    def from_db(cls, db: Session) -> "DeterministicPolicyEngine":
        policies = get_active_policies(db)
        try:
            bundle_version, _ = load_policies_yaml()
        except FileNotFoundError:
            bundle_version = "db-active"
        return cls(policies=policies, bundle_version=bundle_version)

    def evaluate(
        self, turns: list[dict[str, Any]]
    ) -> tuple[list[RawFinding], dict[str, str], str]:
        findings: list[RawFinding] = []
        version_snapshot: dict[str, str] = {}

        for policy in self.policies:
            version_snapshot[policy.policy_id] = policy.version
            if policy.detection_method == "AI_CONTEXTUAL":
                continue

            rule_type = policy.rule_config.get("type", "")
            evaluator = RULE_DISPATCH.get(rule_type)
            if evaluator is None:
                continue

            findings.extend(evaluator(policy, turns))

        return findings, version_snapshot, self.bundle_version
