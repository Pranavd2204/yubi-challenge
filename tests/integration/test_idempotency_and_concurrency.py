import concurrent.futures
from datetime import UTC, datetime

from sqlalchemy.orm import sessionmaker
from src.models.db import AuditResult, Violation
from src.models.schemas import CallIngestRequest
from src.persistence.database import get_engine
from src.persistence.repositories import CallRepository
from src.workers.pipeline import run_audit_pipeline


def test_reprocessing_call_is_idempotent(db_session):
    repo = CallRepository(db_session)
    repo.create_call_for_audit(
        CallIngestRequest(
            call_id="IDEM-001",
            agent_id="agent-idem",
            call_timestamp=datetime.now(UTC),
            transcript=(
                "Agent: Hello, this call is recorded by an AI assistant.\n"
                "Agent: Your CVV is 999 and card is 4532 1111 2222 3333."
            ),
        )
    )

    first = run_audit_pipeline(db_session, "IDEM-001", actor="worker-1")
    second = run_audit_pipeline(db_session, "IDEM-001", actor="worker-2")

    assert first.id == second.id
    audits = db_session.query(AuditResult).filter_by(call_id="IDEM-001").all()
    assert len(audits) == 1
    violations = db_session.query(Violation).filter_by(call_id="IDEM-001").all()
    assert len(violations) == 1


def test_concurrent_workers_do_not_corrupt_state(db_session):
    repo = CallRepository(db_session)
    repo.create_call_for_audit(
        CallIngestRequest(
            call_id="CONC-001",
            agent_id="agent-conc",
            call_timestamp=datetime.now(UTC),
            transcript=(
                "Agent: Recorded line, AI virtual assistant speaking.\n"
                "Agent: You have guaranteed loan approval and I will waive all late fees."
            ),
        )
    )

    SessionLocal = sessionmaker(
        bind=get_engine(), autoflush=False, autocommit=False, expire_on_commit=False
    )

    def _worker(worker_idx: int) -> int:
        with SessionLocal() as thread_db:
            res = run_audit_pipeline(thread_db, "CONC-001", actor=f"thread-{worker_idx}")
            return res.id

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        ids = list(pool.map(_worker, range(6)))

    assert len(set(ids)) == 1
    audits = db_session.query(AuditResult).filter_by(call_id="CONC-001").all()
    assert len(audits) == 1
    assert audits[0].audit_status == "VIOLATION_CONFIRMED"
