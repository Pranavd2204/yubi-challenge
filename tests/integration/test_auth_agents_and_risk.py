from datetime import UTC, datetime


def test_register_login_and_cross_org_isolation(client):
    reg_a = client.post(
        "/api/v1/auth/register",
        json={
            "org_name": "Alpha FinTech",
            "email": "alpha@fintech.test",
            "name": "Alice Alpha",
            "password": "StrongPassword1!",
        },
    )
    assert reg_a.status_code == 201, reg_a.text
    token_a = reg_a.json()["access_token"]

    reg_b = client.post(
        "/api/v1/auth/register",
        json={
            "org_name": "Beta Credit",
            "email": "beta@credit.test",
            "name": "Bob Beta",
            "password": "StrongPassword2!",
        },
    )
    assert reg_b.status_code == 201, reg_b.text
    token_b = reg_b.json()["access_token"]

    # Login verification
    login_a = client.post(
        "/api/v1/auth/login",
        json={"email": "alpha@fintech.test", "password": "StrongPassword1!"},
    )
    assert login_a.status_code == 200

    # Org A ingests a call
    res_a = client.post(
        "/api/v1/calls",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "call_id": "ALPHA-CALL-001",
            "agent_id": "agent-alpha-1",
            "call_timestamp": datetime.now(UTC).isoformat(),
            "transcript": "Agent: Hello, this is an automated AI assistant on a recorded line.",
        },
    )
    assert res_a.status_code == 202

    # Org B MUST NOT see Org A's call, policies, or violations (Invariant 10)
    list_b = client.get("/api/v1/calls", headers={"Authorization": f"Bearer {token_b}"})
    assert list_b.status_code == 200
    assert all(c["call_id"] != "ALPHA-CALL-001" for c in list_b.json()["items"])

    detail_b = client.get(
        "/api/v1/calls/ALPHA-CALL-001", headers={"Authorization": f"Bearer {token_b}"}
    )
    assert detail_b.status_code == 404


def test_agent_crud_policy_creation_simulation_and_csv_export(client):
    agent_res = client.post(
        "/api/v1/agents",
        json={
            "agent_id": "agent-voiceguard-prod",
            "name": "Collections Guard Agent",
            "version": "2.1.0",
            "environment": "production",
            "description": "Primary outbound collections voice agent",
            "policy_ids": ["POL-PII-001", "POL-DISC-002"],
        },
    )
    assert agent_res.status_code == 201

    list_agents = client.get("/api/v1/agents")
    assert list_agents.status_code == 200
    assert any(a["agent_id"] == "agent-voiceguard-prod" for a in list_agents.json())

    # Create and test a custom policy
    pol_res = client.post(
        "/api/v1/policies",
        json={
            "policy_id": "POL-CUSTOM-101",
            "name": "No Cryptocurrency Payment Solicitation",
            "description": "Voice agent must never ask borrowers to pay via cryptocurrency.",
            "category": "CUSTOM_POLICY",
            "severity": "CRITICAL",
            "patterns": [r"\b(?:bitcoin|usdt|crypto\s+wallet)\b"],
        },
    )
    assert pol_res.status_code == 201

    test_res = client.post(
        "/api/v1/policies/POL-CUSTOM-101/test",
        json={"transcript": "Agent: Please transfer your EMI to our bitcoin wallet today."},
    )
    assert test_res.status_code == 200
    assert test_res.json()["triggered"] is True

    # Simulate live call & export CSV
    sim_res = client.post(
        "/api/v1/calls/simulate",
        json={"scenario_type": "privacy_leak", "agent_id": "agent-voiceguard-prod"},
    )
    assert sim_res.status_code == 202
    sim_call_id = sim_res.json()["call_id"]

    audit = client.get(f"/api/v1/calls/{sim_call_id}/audit").json()
    assert audit["risk_score"] >= 85.0
    assert audit["risk_breakdown"]["critical_floor_applied"] in {True, False}

    csv_res = client.get("/api/v1/analytics/export.csv")
    assert csv_res.status_code == 200
    assert "call_id,agent_id,processing_status" in csv_res.text
    assert sim_call_id in csv_res.text
