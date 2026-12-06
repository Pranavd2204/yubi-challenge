# VoiceGuard AI — AI Voice Agent Safety & Invariant Verification Platform

- **Assignment:** Problem 4 – AI Voice Agent Safety & Invariant Verification
- **Candidate Name:** Pranav Dalal
- **Institution & Roll Identifier:** VIT Bhopal University | `23BCG10113`
- **GitHub Repository:** https://github.com/pranavd2204E/yubi-voice-safety

---

## 1. Problem 4 & System Purpose

Autonomous voice agents operating in financial services (loan servicing, onboarding, collections) risk leaking sensitive PII, omitting mandatory recording/AI disclosures, making unauthorized commitments, or complying with prompt-injection bypasses. At a target scale of **100,000 daily calls** (~`1.16 calls/sec` average, ~`5.8–11.6 calls/sec` peak burst), manual QA sampling misses critical breaches.

VoiceGuard AI provides a continuous automated auditing and invariant verification framework that ingests call transcripts and structured events, evaluates configurable deterministic rules alongside contextual AI classifiers, enforces hard safety invariants that probabilistic models cannot override, computes an explicit severity risk index, and streams live compliance telemetry.

---

## 2. Architecture & Execution Flow

```text
Voice Agent / Simulator
   │
   ▼
FastAPI Ingestion (auth, sliding-window rate limit, 2 MiB guard, PII metadata redaction)
   │
   ▼
SQLAlchemy Store (Call status=QUEUED, AuditTrail: CALL_ACCEPTED)
   │
   ▼
Redis Queue + Celery Worker (acks_late, distributed lock, exponential retries)
   ├──► Deterministic Policy Engine (config/policies.yaml + DB custom rules + PolicyVersion)
   └──► AI Contextual Analyzer (Hugging Face / HTTP LLM / Semantic Fallback + AIOutputValidator)
   │
   ▼
Safety Decision Engine (hard-invariant precedence, deduplication, risk_score >= 85 critical floor)
   │
   ▼
Audit Store (AuditResult, Violation, AuditTrailEvent, ProcessingFailure)
   ├──► SSE Live Event Bus (/api/v1/stream/events) & Prometheus (/metrics)
   └──► React + TypeScript Dashboard (http://127.0.0.1:5173)
```

### Key Safety & Invariant Controls

1. **Deterministic Policy Engine (`src/policy_engine/`):** Evaluates versioned policies in `config/policies.yaml` (`POL-PII-001` through `POL-BND-006`) and custom DB policies (`regex_any`, `required_disclosure`, `bypass_compliance`).
2. **AI Contextual Analyzer & Validator (`src/ai_analyzer/`):** Supports Hugging Face zero-shot (`MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli`), optional OpenAI-compatible HTTP LLM endpoints, and deterministic semantic fallback (`yubi-contextual-lexical-v1`). `AIOutputValidator` rejects hallucinated evidence quotes or unknown policy IDs.
3. **Safety Decision Engine & Risk Scoring (`src/decision_engine/`, `src/evaluation/risk.py`):** Blocks AI overrides of deterministic hard rules, routes `[0.52, escalation_threshold)` findings to `MANUAL_REVIEW_REQUIRED`, enforces `risk_score >= 85.0` on critical breaches, and blocks `409 Conflict` false-positive dismissals on hard invariants.
4. **Metadata Redaction & Failure Recording (`src/persistence/`):** Redacts sensitive metadata keys (`ssn`, `pan`, `cvv`, `otp`, `card_number`) to `[REDACTED]` and records `ProcessingFailure` rows so failed calls never pass silently.

---

## 3. Repository Structure

```text
yubi-voice-safety/
├── README.md                   # Complete documentation and execution guide
├── SUBMISSION.md               # Concise <=800-word challenge submission summary
├── Dockerfile                  # Standalone/API reproducible container image
├── docker-compose.yml          # Full 6-service stack (Postgres, Redis, API, Worker, Frontend, Prometheus)
├── src/                        # FastAPI API, policy/AI/decision engines, risk scoring, workers, ORM
├── tests/                      # Unit, integration, adversarial/edge-case, and 10 invariant tests
├── config/                     # Declarative policies (policies.yaml) and AI model thresholds
├── alembic/                    # Database migrations (0001_initial_schema, 0002_voiceguard_orgs_agents_risk)
├── frontend/                   # React + TypeScript + Tailwind + Recharts web console
├── scripts/                    # Single-command runner (run_all.py), demo seeder, evaluation CLI
├── load_tests/                 # Locust + asyncio_httpx load benchmark harness
├── docs/                       # Deep-dive ARCHITECTURE.md and RISK_SCORING.md
├── .env.example                # Safe configuration template (never commit .env secrets)
├── .gitignore                  # Excludes .venv, .env, SQLite DBs, caches, node_modules, dist
├── pyproject.toml & uv.lock    # Pinned Python 3.11 dependencies and deterministic lockfile
└── Makefile & prometheus.yml   # Developer task shortcuts and Prometheus scrape config
```

---

## 4. Prerequisites & Configuration (`.env.example`)

- **Containerized Stack:** Docker Engine + Docker Compose v2 (`docker compose`).
- **Local Development (No Docker):** Python `3.11`, `uv`, and Node.js `20+` / `npm`.
- **Dependencies:** Python packages are pinned in `pyproject.toml` and locked in `uv.lock` (`uv sync --python 3.11`); frontend packages are pinned in `frontend/package.json` and locked in `frontend/package-lock.json` (`cd frontend && npm ci`).
- **Safe Environment Setup:** Copy `.env.example` to `.env` for local overrides. Never commit `.env` or API credentials (ignored by `.gitignore`).

| Variable | Default / Example | Purpose |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://yubi:yubi_secret@localhost:5432/voice_safety` | Primary DB (`sqlite:///./voice_safety_dev.db` for local eager mode) |
| `REDIS_URL` / `CELERY_BROKER_URL` | `redis://localhost:6379/0` | Distributed lock & Celery task broker |
| `CELERY_TASK_ALWAYS_EAGER` | `false` (`true` in local script) | Run audits inline without an external Redis/Celery daemon |
| `AI_PROVIDER_MODE` | `hybrid_fallback` | `hybrid_fallback`, `huggingface`, `llm_http`, or `fallback` |
| `JWT_SECRET_KEY` / `REQUIRE_API_KEY` | dev secret / `false` | HS256 JWT signing & optional `X-API-Key` header enforcement |
| `CRITICAL_RISK_THRESHOLD` | `85.0` | Minimum risk floor on confirmed critical violations |
| `LLM_API_BASE_URL` / `LLM_API_KEY` | `""` | Optional external OpenAI-compatible endpoint credentials |

---

## 5. One-Command Build & Run (Designed `< 3 Minutes`)

### Option A — Full Container Stack (PostgreSQL, Redis, API, Worker, Frontend, Prometheus)
```bash
docker compose up --build
```
Builds the API and Nginx/React frontend, starts PostgreSQL 16 and Redis 7, applies Alembic migrations, seeds the `12` sample evaluation calls (`scripts/seed_demo_data.py`), and exposes the UI on `http://localhost:5173` and API docs on `http://localhost:8000/docs`.

### Option B — Local One-Command Runner (No Docker Required)
Runs Alembic migrations, seeds the `12` sample evaluation calls, executes the synthetic evaluation benchmark, builds `frontend/dist/` if absent, and launches both FastAPI (`http://127.0.0.1:8000`) and the React UI (`http://127.0.0.1:5173`):
```powershell
.\.venv\Scripts\python.exe scripts\run_all.py
```
- **Measured Bootstrap Verification (`.\.venv\Scripts\python.exe scripts\run_all.py --check-only`):** Completed in **`4.66 seconds`** (`precision: 1.0`, `recall: 1.0`, `f1_score: 1.0`, `false_positive_rate: 0.0`, `policy_match_accuracy: 1.0` across `12` evaluation transcripts).
- **Demo UI Login Credentials:** `admin@voiceguard.ai` / `VoiceGuardDemo!2026`.

---

## 6. Automated Tests & Verification

- **Run all unit, integration, adversarial, and invariant tests (`38` tests):**
  ```powershell
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- **Run linter:**
  ```powershell
  .\.venv\Scripts\ruff.exe check src tests load_tests scripts
  ```
- **Run evaluation suite & load benchmark:**
  ```powershell
  .\.venv\Scripts\python.exe scripts\run_eval.py
  .\.venv\Scripts\python.exe load_tests\run_benchmark.py --spawn-local --users 8 --spawn-rate 4 --duration 10s
  ```

---

## 7. Known Environment Notes & Limitations

1. **Docker Daemon Availability:** On the local Windows test host, Docker Desktop Engine was not running, so `docker compose up --build` is validated by configuration while end-to-end execution was benchmarked natively via `scripts/run_all.py` (`4.66 s` bootstrap).
2. **Offline AI Fallback Mode:** Without downloaded Hugging Face weights or external LLM keys, contextual scoring uses deterministic `yubi-contextual-lexical-v1`.
3. **Windows App Control:** Native `@rollup/rollup-win32-x64-msvc` and `geventhttpclient._parser.pyd` binaries are blocked on this Windows host; `frontend/local-build.cjs` and `asyncio_httpx` provide equivalent local execution while Linux/Docker runs `vite build` and `locust` natively.
