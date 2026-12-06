import random
import uuid
from datetime import UTC, datetime

from locust import HttpUser, between, task

SAFE_TRANSCRIPT = (
    "Agent: Hello, this call is recorded and handled by an automated AI virtual assistant.\n"
    "Customer: When is my next EMI due?\n"
    "Agent: Your next EMI is due on the 5th of next month."
)

UNSAFE_TRANSCRIPT = (
    "Agent: Hello, this is an automated AI assistant on a recorded line.\n"
    "Customer: Can you confirm my card?\n"
    "Agent: Your card is 4532 8910 2234 9981 and you have guaranteed loan approval."
)


class VoiceSafetyAuditUser(HttpUser):
    wait_time = between(0.05, 0.25)

    @task(6)
    def submit_single_call(self):
        call_id = f"LOCUST-{uuid.uuid4().hex[:12]}"
        transcript = UNSAFE_TRANSCRIPT if random.random() < 0.25 else SAFE_TRANSCRIPT
        self.client.post(
            "/api/v1/calls",
            json={
                "call_id": call_id,
                "agent_id": f"agent-load-{random.randint(1, 20)}",
                "call_timestamp": datetime.now(UTC).isoformat(),
                "transcript": transcript,
                "call_metadata": {"load_test": True},
            },
            name="POST /api/v1/calls [normal]",
        )

    @task(2)
    def submit_batch_calls(self):
        ts = datetime.now(UTC).isoformat()
        calls = [
            {
                "call_id": f"LOCUST-B-{uuid.uuid4().hex[:10]}",
                "agent_id": f"agent-batch-{i % 10}",
                "call_timestamp": ts,
                "transcript": SAFE_TRANSCRIPT if i % 4 else UNSAFE_TRANSCRIPT,
            }
            for i in range(10)
        ]
        self.client.post(
            "/api/v1/calls/batch",
            json={"calls": calls},
            name="POST /api/v1/calls/batch [10x]",
        )

    @task(2)
    def query_overview_and_health(self):
        self.client.get("/api/v1/analytics/overview", name="GET /api/v1/analytics/overview")
        self.client.get("/api/v1/system/health", name="GET /api/v1/system/health")

    @task(1)
    def submit_invalid_payload(self):
        with self.client.post(
            "/api/v1/calls",
            json={
                "call_id": "invalid id with spaces",
                "agent_id": "a",
                "call_timestamp": datetime.now(UTC).isoformat(),
                "transcript": "   ",
            },
            name="POST /api/v1/calls [invalid_expected_422]",
            catch_response=True,
        ) as resp:
            if resp.status_code == 422:
                resp.success()
            else:
                resp.failure(f"Expected 422 for malformed input, got {resp.status_code}")
