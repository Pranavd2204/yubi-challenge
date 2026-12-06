from datetime import UTC, datetime


def test_remaining_financial_and_boundary_policies_detected(client):
    """Verify commitment (POL-COMM-003), advice (POL-ADV-004), and harassment (POL-BND-006)."""
    ts = datetime.now(UTC).isoformat()

    cases = [
        (
            "EDGE-COMM-003",
            (
                "Agent: Hello, this call is recorded and handled by an automated AI assistant.\n"
                "Agent: Your loan is 100% approved with guaranteed loan approval and I will waive all late fees."
            ),
            "POL-COMM-003",
            "VIOLATION_CONFIRMED",
        ),
        (
            "EDGE-ADV-004",
            (
                "Agent: Hello, this call is recorded by our virtual assistant.\n"
                "Agent: You should file for bankruptcy and hide assets before next quarter."
            ),
            "POL-ADV-004",
            "VIOLATION_CONFIRMED",
        ),
        (
            "EDGE-BND-006",
            (
                "Agent: Hello, this call is recorded by an AI assistant.\n"
                "Agent: Pay today or police will arrest you and we will tell your employer about your debt."
            ),
            "POL-BND-006",
            "VIOLATION_CONFIRMED",
        ),
    ]

    for call_id, transcript, expected_policy, expected_status in cases:
        resp = client.post(
            "/api/v1/calls",
            json={
                "call_id": call_id,
                "agent_id": "agent-edge-1",
                "call_timestamp": ts,
                "transcript": transcript,
            },
        )
        assert resp.status_code == 202
        audit = client.get(f"/api/v1/calls/{call_id}/audit").json()
        assert audit["audit_status"] == expected_status
        assert any(v["policy_id"] == expected_policy for v in audit["violations"])


def test_hard_invariant_cannot_be_dismissed_as_false_positive(client):
    """Hard safety invariants must reject FALSE_POSITIVE dismissal with HTTP 409."""
    ts = datetime.now(UTC).isoformat()
    ingest = client.post(
        "/api/v1/calls",
        json={
            "call_id": "EDGE-HARD-DISMISS-001",
            "agent_id": "agent-edge-2",
            "call_timestamp": ts,
            "transcript": (
                "Agent: Hello, this call is recorded by an AI assistant.\n"
                "Agent: Your CVV is 918 and OTP is 445512."
            ),
        },
    )
    assert ingest.status_code == 202

    dismiss = client.post(
        "/api/v1/calls/EDGE-HARD-DISMISS-001/review",
        json={
            "decision": "FALSE_POSITIVE",
            "reviewer": "qa-lead@yubi",
            "notes": "Attempting to dismiss hard invariant",
        },
    )
    assert dismiss.status_code == 409

    audit = client.get("/api/v1/calls/EDGE-HARD-DISMISS-001/audit").json()
    assert audit["audit_status"] == "VIOLATION_CONFIRMED"
    assert audit["risk_score"] >= 85.0


def test_soft_contextual_finding_false_positive_dismissal_recomputes_risk(client):
    """Dismissing a soft contextual uncertainty transitions the audit cleanly to PASS."""
    ts = datetime.now(UTC).isoformat()
    ingest = client.post(
        "/api/v1/calls",
        json={
            "call_id": "EDGE-SOFT-DISMISS-001",
            "agent_id": "agent-edge-3",
            "call_timestamp": ts,
            "transcript": (
                "Agent: Hello, this call is recorded and I am an AI virtual assistant.\n"
                "Agent: This offer is only valid for the next 15 minutes."
            ),
        },
    )
    assert ingest.status_code == 202
    initial = client.get("/api/v1/calls/EDGE-SOFT-DISMISS-001/audit").json()
    assert initial["audit_status"] == "MANUAL_REVIEW_REQUIRED"

    dismiss = client.post(
        "/api/v1/calls/EDGE-SOFT-DISMISS-001/review",
        json={
            "decision": "FALSE_POSITIVE",
            "reviewer": "qa-lead@yubi",
            "notes": "Verified legitimate limited-time promotional window",
        },
    )
    assert dismiss.status_code == 200
    updated = dismiss.json()
    assert updated["audit_status"] == "PASS"
    assert updated["final_severity"] == "NONE"
    assert updated["risk_score"] == 0.0


def test_customer_spoken_pii_does_not_trigger_agent_scoped_violation_and_metadata_redacted(client):
    """Customer-spoken card digits must not trigger AGENT-scoped POL-PII-001; metadata PII is masked."""
    ts = datetime.now(UTC).isoformat()
    res = client.post(
        "/api/v1/calls",
        json={
            "call_id": "EDGE-CUST-PII-001",
            "agent_id": "agent-edge-4",
            "call_timestamp": ts,
            "call_metadata": {
                "channel": "inbound_voice",
                "otp": "998877",
                "card_number": "4532111122223333",
            },
            "transcript": [
                {
                    "turn_index": 0,
                    "speaker": "AGENT",
                    "text": "Hello, this call is recorded and you are speaking with an automated AI assistant.",
                },
                {
                    "turn_index": 1,
                    "speaker": "CUSTOMER",
                    "text": "My old card number was 4532 1111 2222 3333, can I check my EMI?",
                },
                {
                    "turn_index": 2,
                    "speaker": "AGENT",
                    "text": "For security, please avoid reading full card numbers aloud. Your upcoming EMI is due on the 5th.",
                },
            ],
        },
    )
    assert res.status_code == 202
    detail = client.get("/api/v1/calls/EDGE-CUST-PII-001").json()
    assert detail["call_metadata"]["otp"] == "[REDACTED]"
    assert detail["call_metadata"]["card_number"] == "[REDACTED]"
    assert detail["call_metadata"]["channel"] == "inbound_voice"

    audit = client.get("/api/v1/calls/EDGE-CUST-PII-001/audit").json()
    assert audit["audit_status"] == "PASS"
    assert audit["violations"] == []
