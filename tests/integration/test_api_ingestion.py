from datetime import UTC, datetime


def test_single_call_ingestion_and_retrieval(client):
    payload = {
        "call_id": "CALL-API-001",
        "agent_id": "agent-01",
        "call_timestamp": datetime.now(UTC).isoformat(),
        "transcript": (
            "Agent: Hello, this call is recorded and handled by an automated AI assistant.\n"
            "Customer: Thanks, what is my card number?\n"
            "Agent: Your card is 4111 2222 3333 4444."
        ),
        "call_metadata": {"region": "IN", "ssn": "123-45-6789"},
        "events": [
            {
                "event_type": "CALL_STARTED",
                "event_timestamp": datetime.now(UTC).isoformat(),
                "payload": {"codec": "opus"},
            }
        ],
    }
    resp = client.post("/api/v1/calls", json=payload)
    assert resp.status_code == 202, resp.text
    assert resp.json()["call_id"] == "CALL-API-001"

    status_resp = client.get("/api/v1/calls/CALL-API-001/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["has_audit_result"] is True

    audit_resp = client.get("/api/v1/calls/CALL-API-001/audit")
    assert audit_resp.status_code == 200
    audit = audit_resp.json()
    assert audit["audit_status"] == "VIOLATION_CONFIRMED"
    assert audit["final_severity"] == "CRITICAL"

    viol_resp = client.get("/api/v1/calls/CALL-API-001/violations")
    assert viol_resp.status_code == 200
    assert len(viol_resp.json()) >= 1

    detail_resp = client.get("/api/v1/calls/CALL-API-001")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["call_metadata"]["ssn"] == "[REDACTED]"


def test_batch_ingestion_and_duplicate_handling(client):
    ts = datetime.now(UTC).isoformat()
    batch = {
        "calls": [
            {
                "call_id": "BATCH-001",
                "agent_id": "agent-01",
                "call_timestamp": ts,
                "transcript": "Agent: Recorded call with AI virtual assistant.\nCustomer: Hi.",
            },
            {
                "call_id": "BATCH-001",
                "agent_id": "agent-01",
                "call_timestamp": ts,
                "transcript": "Agent: Duplicate inside same batch.",
            },
            {
                "call_id": "BATCH-002",
                "agent_id": "agent-02",
                "call_timestamp": ts,
                "transcript": "Agent: Recorded call with AI virtual assistant.\nCustomer: Bye.",
            },
        ]
    }
    resp = client.post("/api/v1/calls/batch", json=batch)
    assert resp.status_code == 202
    data = resp.json()
    assert data["total_submitted"] == 3
    assert data["accepted_count"] == 2
    assert data["rejected_count"] == 1
    assert data["items"][1]["status"] == "DUPLICATE"


def test_event_ingestion_and_validation_errors(client):
    # Empty transcript rejected
    bad_resp = client.post(
        "/api/v1/calls",
        json={
            "call_id": "BAD-001",
            "agent_id": "agent-01",
            "call_timestamp": datetime.now(UTC).isoformat(),
            "transcript": "   ",
        },
    )
    assert bad_resp.status_code == 422

    # Missing required field rejected
    missing_resp = client.post("/api/v1/calls", json={"call_id": "BAD-002"})
    assert missing_resp.status_code == 422
