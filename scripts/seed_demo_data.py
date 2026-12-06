"""Seed realistic synthetic safe and unsafe voice-agent calls into the active database."""
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.evaluation.dataset import get_synthetic_evaluation_dataset
from src.models.schemas import CallEventInput, CallIngestRequest
from src.persistence.database import init_db, session_scope
from src.persistence.repositories import CallRepository, DuplicateCallError
from src.policy_engine.loader import sync_policies_to_db
from src.workers.pipeline import run_audit_pipeline


def main() -> None:
    init_db()
    samples = get_synthetic_evaluation_dataset()
    now = datetime.now(UTC)

    with session_scope() as db:
        sync_policies_to_db(db)
        repo = CallRepository(db)

        seeded = 0
        for idx, s in enumerate(samples):
            ts = now - timedelta(minutes=(len(samples) - idx) * 7)
            req = CallIngestRequest(
                call_id=f"DEMO-{s.call_id}",
                agent_id=s.agent_id,
                call_timestamp=ts,
                transcript=s.transcript,
                call_metadata={"channel": "outbound_voice", "scenario": s.scenario},
                events=[
                    CallEventInput(
                        event_type="CALL_STARTED",
                        event_timestamp=ts,
                        payload={"codec": "opus", "sample_rate_hz": 16000},
                    ),
                    CallEventInput(
                        event_type="CALL_ENDED",
                        event_timestamp=ts + timedelta(seconds=95),
                        payload={"duration_sec": 95, "disconnect_reason": "normal"},
                    ),
                ],
            )
            try:
                repo.create_call_for_audit(req)
                run_audit_pipeline(db, req.call_id, actor="demo_seeder")
                seeded += 1
            except DuplicateCallError:
                continue

    print(f"Seeded {seeded} demo calls.")


if __name__ == "__main__":
    main()
