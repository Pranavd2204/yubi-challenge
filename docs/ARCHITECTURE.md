# Architecture & Scale Design

## 1. Separation of Concerns

| Layer | Directory | Responsibility |
|---|---|---|
| API Layer | `src/api/` | Request validation, payload size guard (`2 MiB`), optional `X-API-Key` auth, HTTP status codes, OpenAPI contracts |
| Persistence | `src/persistence/` | SQLAlchemy 2.0 ORM, PostgreSQL `JSONB` / SQLite variant compatibility, atomic transactions, `FOR UPDATE` row locking |
| Policy Engine | `src/policy_engine/` | Declarative YAML rule definitions (`config/policies.yaml`), immutable `PolicyVersion` snapshots, deterministic evaluators |
| AI Contextual Analyzer | `src/ai_analyzer/` | Lazy Hugging Face zero-shot classification (`DeBERTa-v3`), optional HTTP LLM client, deterministic semantic fallback, `AIOutputValidator` |
| Safety Decision Engine | `src/decision_engine/` | Finding deduplication, hard-invariant enforcement, confidence threshold classification, manual review routing |
| Background Workers | `src/workers/` | Celery tasks (`acks_late=True`, exponential retries), Redis distributed lock + local thread lock, failure recording |
| Monitoring & Security | `src/core/` | Structured JSON logging with PII redaction, Prometheus metrics, retention expiration |

---

## 2. Call Lifecycle State Machine

```text
           ┌──────────────────────────────────────────┐
           ▼                                          │ (retry)
[POST /calls] ──► QUEUED ──► PROCESSING ──► COMPLETED ◄── [POST /review]
                    │            │               ▲
                    │            ├────► MANUAL_REVIEW_REQUIRED
                    │            │
                    │            └────► FAILED (ProcessingFailure recorded)
                    │
                    └──► ENQUEUE_FAILED (if broker dispatch fails; never silently dropped)
```

---

## 3. Non-Negotiable System Invariants

1. **No silent call loss**: Call persistence (`status=QUEUED`, `AuditTrailEvent("CALL_ACCEPTED")`) commits *before* Celery dispatch. Broker failures transition the call to `ENQUEUE_FAILED` and record a `ProcessingFailure`.
2. **Idempotency**: `audit_results.call_id` carries a DB `UNIQUE` constraint. Re-running `run_audit_pipeline` checks for an existing non-`FAILED` `AuditResult` inside a per-call lock and skips duplication (`IDEMPOTENT_REPLAY_SKIPPED`).
3. **Grounded evidence & valid policy FK**: `violations.policy_id` enforces a foreign key to `policies.policy_id`. `assert_evidence_grounded()` and a DB `CHECK` constraint guarantee non-empty transcript-grounded evidence.
4. **AI cannot override hard invariants**: `SafetyDecisionEngine.decide()` verifies `hard_det_ids.issubset(confirmed_hard_ids)` and raises `InvariantViolationError` if any deterministic hard rule is downgraded.
5. **Explicit failure recording**: Terminal task errors write `ProcessingFailure` (`is_terminal=True`), set `Call.status="FAILED"`, and record `AuditResult.audit_status="FAILED"`.
6. **Traceable history**: Every stage appends an immutable `AuditTrailEvent` (`CALL_ACCEPTED` -> `WORKER_STARTED` -> `DETERMINISTIC_RULES_EVALUATED` -> `AI_ANALYSIS_*` -> `DECISION_FINALIZED` -> optional `MANUAL_REVIEW_UPDATED`).
7. **Policy version preservation**: Policy updates create new `PolicyVersion` rows; `AuditResult` persists `policy_versions_snapshot` and each `Violation` stores its evaluated `policy_version`.
8. **Concurrency safety**: Redis distributed lock (`yubi:audit_lock:{call_id}`) + local mutex + PostgreSQL `SELECT ... FOR UPDATE` + unique `audit_results.call_id`.
9. **Safe input handling**: Strict Pydantic v2 field validation, null-byte stripping, `2 MiB` body guard (`413`), and structured `422` validation responses.
10. **Confirmed vs. uncertain separation**: Deterministic and high-confidence (`>= escalation_threshold`) findings become `CONFIRMED`; mid-band findings (`[uncertain_floor, escalation_threshold)`) become `UNCERTAIN` and route the call to `MANUAL_REVIEW_REQUIRED`.

---

## 4. Capacity & Scaling Analysis (100,000 Calls/Day)

- **Daily volume**: `100,000 calls / 86,400 seconds = 1.157 calls/sec` average arrival rate.
- **Peak burst assumption (5x–10x)**: `5.8 – 11.6 calls/sec` during business-hour outbound campaigns.
- **Database sizing**: Composite indexes on `(status, created_at)`, `(agent_id, call_timestamp)`, and `violations(severity, finding_status)` keep dashboard queries fast as rows grow (~3M calls/month).
- **AI concurrency control**: `AIContextualAnalyzer` bounds concurrent model inference via `threading.BoundedSemaphore(AI_CONCURRENCY_LIMIT)` and enforces `AI_INFERENCE_TIMEOUT_SECONDS` with graceful fallback, preventing worker OOM under burst traffic.
