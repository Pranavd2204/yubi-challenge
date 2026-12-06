# Problem 4 – AI Voice Agent Safety & Invariant Verification

**Candidate Name:** Pranav Dalal  
**Institution & Roll Identifier:** VIT Bhopal University | `23BCG10113`  
**GitHub Repository Link:** https://github.com/pranavd2204E/yubi-voice-safety  
**Target Commit Hash:** See `git rev-parse HEAD` on `main` (verified upon push)

## 1. Problem Definition
Autonomous voice agents handling financial servicing, onboarding, and collections risk leaking PII, omitting mandatory recording/AI disclosures, making unauthorized commitments, or obeying prompt-injection bypasses. At **100,000 daily calls** (~`1.16 calls/sec` average, ~`5.8–11.6 calls/sec` burst), manual sampling misses critical breaches. VoiceGuard AI continuously audits transcripts and call events while separating deterministic safety invariants from probabilistic AI signals.

## 2. Solution Approach with Use Case
For an outbound loan-servicing call, FastAPI validates payloads (`2 MiB` guard, rate limiter, tenant scoping), redacts sensitive metadata keys (`ssn`, `pan`, `cvv`, `otp`, `card_number` -> `[REDACTED]`), persists `Call(status=QUEUED)` with an immutable `AuditTrailEvent`, and dispatches a Celery worker task. Deterministic evaluators inspect opening disclosures (`POL-DISC-002`), card/CVV/OTP leaks (`POL-PII-001`), commitments (`POL-COMM-003`), advice (`POL-ADV-004`), prompt-injection compliance (`POL-BYP-005`), and threats (`POL-BND-006`). `AIContextualAnalyzer` evaluates coercive framing (`POL-CTX-007`), and `AIOutputValidator` blocks ungrounded quotes.
**Trade-off:** Hard invariants execute synchronously at `1.0` confidence, while contextual AI uses deterministic semantic fallback (`yubi-contextual-lexical-v1`) when transformer weights or external LLM keys are absent—trading open-world paraphrase recall offline for reproducible zero-dependency execution.

## 3. User Interface Design
The React + TypeScript + Tailwind + Recharts web app implements Yubi's palette (`#03142D` navy, `#EE6047` coral, `#DCDC5B` yellow, `#1E2737` charcoal, `#FFFFFF` white):
- **Landing Page (`/`):** Hero with operational preview (`100,000` daily demo scale), capabilities, 5-step workflow, Recharts compliance trend, and security overview.
- **Dashboard (`/dashboard/*`):** Navy sidebar covering Overview (`Live Backend` and `Demo 100k Scale View`), Live Monitoring (SSE `/api/v1/stream/events`), Call Audits, Call Audit Details (unsafe highlights, warnings, risk breakdown, reviewer workflow), Policy Management, Regression Testing, Incidents, Analytics (CSV export), and Settings/Health.

## 4. System Architecture & Technical Approach
- **API & Auth:** FastAPI + Pydantic v2, PBKDF2-HMAC-SHA256 passwords, HS256 JWTs, `X-API-Key` support, sliding-window rate limiting.
- **Persistence:** SQLAlchemy 2.0 + Alembic (`0001_initial_schema`, `0002_voiceguard_orgs_agents_risk`) supporting PostgreSQL 16 (`JSONB`, `FOR UPDATE`) in Compose and SQLite WAL locally.
- **Risk Formulation (`src/evaluation/risk.py`):** Non-probabilistic weighted severity index in `[0, 100]`: per-finding $s_i = W_{\text{sev}}(0.70 + 0.30 c_i) u_i$ (`CRITICAL=90`, `HIGH=65`, `MEDIUM=35`, `LOW=15`), aggregated as $\min(100, \max(s_i) + 4 \min(n-1, 5))$ with a `>= 85.0` critical floor so multiple low findings cannot mask critical breaches.

## 5. Invariants, Concurrency & Edge Conditions
Ten core invariants are enforced in code and verified in `tests/invariants/test_system_invariants.py` (with Hypothesis property tests) and `tests/integration/test_problem4_safety_edge_cases.py`:
1. Accepted calls never vanish (`ENQUEUE_FAILED` recorded on broker failure).
2. Duplicate calls/replays remain idempotent (`UNIQUE(audit_results.call_id)`).
3. Violations require valid policy FKs, versions, and transcript-grounded evidence.
4. Confirmed critical deterministic rules cannot be overridden by AI (`409` if dismissing hard invariants as false positives).
5. Worker failures record `ProcessingFailure` (`audit_status=FAILED`).
6. Every stage logs ordered `AuditTrailEvent` records.
7. Policy edits preserve historical `PolicyVersion` snapshots.
8. Concurrent workers serialize via Redis lock, thread mutex, and `FOR UPDATE`, preserving `risk_score >= 85.0`.
9. Invalid payloads return `400`/`422`; reviewer updates append `MANUAL_REVIEW_UPDATED`.
10. Contextual `UNCERTAIN` triggers `MANUAL_REVIEW_REQUIRED`, and multi-org scoping blocks cross-tenant access.

## 6. Empirical Benchmarks & Performance Metrics
Measured on Windows 11 x64 (`Python 3.11.9`, SQLite WAL, eager Celery, `AI_PROVIDER_MODE=fallback`):

| Check | Measured Result | Scope |
|---|---|---|
| `pytest -q` + `ruff` | **38/38 passed** (`13.37 s`); lint clean | Unit, integration, edge cases, 6-thread concurrency, 10 invariants |
| `scripts/run_all.py --check-only` | Completed in **`4.66 s`** (< 3 min target) | Migrations, demo seed, `12`-sample eval (`P=1.0, R=1.0, F1=1.0, FPR=0.0`) |
| Adversarial bypass | Passed | Injection refused (`PASS`) vs complied (`CRITICAL`) |
| `run_benchmark.py` (`8` clients, `10.98 s`) | `12.3` req/s, `30.6` calls/s (`336` calls) | `19` 422s rejected; `2` HTTP errors (`1.48%`); pipeline P50 `32.81 ms`, P95 `118.81 ms`, P99 `1362.61 ms` |

## 7. Trade-Off Analysis & Scalability Limits
Eager single-writer SQLite WAL showed write contention under 8 concurrent HTTP writers (`1.48%` errors, P99 HTTP `4.69 s`). At target `1.16 calls/sec` and 10x bursts (`58–116 calls/sec`) with transformer inference, PostgreSQL connection pooling (`DB_POOL_SIZE=20`), Redis/Celery async queues (`AI_CONCURRENCY_LIMIT=4`), and horizontally scaled worker containers isolate API latency from inference time.

## 8. AI Assistance Audit Log
- **Tools Used:** Google Antigravity IDE with Gemini coding assistant.
- **Verified Issues & Fixes:** (1) `src/ai_analyzer/analyzer.py` initially scored single urgency cues at `0.48` below `uncertain_confidence=0.52`, misclassifying `EVAL-UNCERTAIN-CTX-008` as `PASS` instead of `MANUAL_REVIEW_REQUIRED`; fixed by raising single-cue confidence to `0.58`. (2) `frontend/local-build.cjs` ran `esbuild.buildSync` after Tailwind, overwriting `dist/assets/index.css` with uncompiled `@tailwind` directives (`647` bytes); fixed by running Tailwind compilation after `esbuild`. Verified via `pytest` (`38/38`) and browser DOM inspection.
