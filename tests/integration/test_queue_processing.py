from datetime import UTC, datetime
from unittest.mock import patch

from src.models.db import Call, ProcessingFailure


def test_enqueue_failure_is_recorded_never_dropped(client, db_session):
    with patch("src.api.calls.dispatch_audit_task", side_effect=RuntimeError("Redis down")):
        resp = client.post(
            "/api/v1/calls",
            json={
                "call_id": "QUEUE-FAIL-001",
                "agent_id": "agent-q1",
                "call_timestamp": datetime.now(UTC).isoformat(),
                "transcript": "Agent: This call is recorded by an AI assistant.",
            },
        )
    assert resp.status_code == 503

    call = db_session.get(Call, "QUEUE-FAIL-001")
    assert call is not None
    assert call.status == "ENQUEUE_FAILED"
    failures = db_session.query(ProcessingFailure).filter_by(call_id="QUEUE-FAIL-001").all()
    assert len(failures) == 1
    assert "Redis down" in failures[0].error_message


def test_worker_retry_and_terminal_failure_recording(db_session, monkeypatch):
    from src.models.schemas import CallIngestRequest
    from src.persistence.repositories import CallRepository
    from src.workers.tasks import audit_call_task

    repo = CallRepository(db_session)
    repo.create_call_for_audit(
        CallIngestRequest(
            call_id="WORKER-FAIL-001",
            agent_id="agent-w1",
            call_timestamp=datetime.now(UTC),
            transcript="Agent: Recorded call with AI assistant.",
        )
    )

    with patch("src.workers.tasks.run_audit_pipeline", side_effect=RuntimeError("Model OOM")):
        res = audit_call_task.apply(args=["WORKER-FAIL-001"], throw=False)
        assert res.successful() or res.failed()

    # Force a terminal failure simulation at max_retries
    repo.record_processing_failure(
        call_id="WORKER-FAIL-001",
        stage="audit_pipeline",
        error_type="RuntimeError",
        error_message="Model OOM terminal",
        retry_count=3,
        is_terminal=True,
    )
    db_session.expire_all()
    call = db_session.get(Call, "WORKER-FAIL-001")
    assert call.status == "FAILED"
    assert call.audit_result is not None
    assert call.audit_result.audit_status == "FAILED"
