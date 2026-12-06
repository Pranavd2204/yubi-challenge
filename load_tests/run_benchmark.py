"""
Reproducible load & latency benchmark harness.
Targets an external URL (e.g. Docker Compose stack) or spawns a local Uvicorn FastAPI
instance (--spawn-local). Prefers headless Locust; if the host OS blocks gevent/locust
native extensions (e.g. Windows Application Control), runs an equivalent pure-Python
httpx concurrent load generator against the exact same HTTP endpoints.
"""
import argparse
import asyncio
import csv
import json
import math
import os
import random
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx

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


def percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = (len(sorted_vals) - 1) * pct
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return round(sorted_vals[int(idx)], 2)
    frac = idx - lo
    return round(sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac, 2)


def wait_for_server(url: str, proc: subprocess.Popen | None = None, timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    last_err = ""
    while time.time() < deadline:
        if proc is not None and proc.poll() is not None:
            out, err = proc.communicate()
            raise RuntimeError(
                f"Server exited early with code {proc.returncode}.\nSTDOUT:\n{out}\nSTDERR:\n{err}"
            )
        try:
            r = httpx.get(f"{url}/health", timeout=3.0, trust_env=False)
            if r.status_code == 200:
                return
            last_err = f"HTTP {r.status_code}: {r.text[:200]}"
        except Exception as exc:
            last_err = str(exc)
        time.sleep(0.3)
    if proc is not None:
        proc.terminate()
        proc.wait(timeout=5)
    raise RuntimeError(
        f"Server at {url} did not become ready within {timeout}s ({last_err})."
    )


async def run_httpx_load(host: str, concurrency: int, duration_sec: float) -> dict:
    latencies_ms: list[float] = []
    errors = 0
    total_requests = 0
    calls_submitted = 0
    invalid_rejected_422 = 0

    stop_at = time.perf_counter() + duration_sec
    start_wall = time.perf_counter()

    async with httpx.AsyncClient(base_url=host, timeout=15.0, trust_env=False) as client:
        async def worker():
            nonlocal errors, total_requests, calls_submitted, invalid_rejected_422
            while time.perf_counter() < stop_at:
                roll = random.random()
                t0 = time.perf_counter()
                try:
                    if roll < 0.60:
                        r = await client.post(
                            "/api/v1/calls",
                            json={
                                "call_id": f"LOAD-{uuid.uuid4().hex[:12]}",
                                "agent_id": f"agent-load-{random.randint(1, 20)}",
                                "call_timestamp": datetime.now(UTC).isoformat(),
                                "transcript": (
                                    UNSAFE_TRANSCRIPT if random.random() < 0.25 else SAFE_TRANSCRIPT
                                ),
                                "call_metadata": {"load_test": True},
                            },
                        )
                        if r.status_code == 202:
                            calls_submitted += 1
                        else:
                            errors += 1
                    elif roll < 0.80:
                        ts = datetime.now(UTC).isoformat()
                        batch_calls = [
                            {
                                "call_id": f"LOADB-{uuid.uuid4().hex[:10]}",
                                "agent_id": f"agent-batch-{i}",
                                "call_timestamp": ts,
                                "transcript": SAFE_TRANSCRIPT if i % 4 else UNSAFE_TRANSCRIPT,
                            }
                            for i in range(10)
                        ]
                        r = await client.post("/api/v1/calls/batch", json={"calls": batch_calls})
                        if r.status_code == 202:
                            calls_submitted += r.json().get("accepted_count", 0)
                        else:
                            errors += 1
                    elif roll < 0.90:
                        r = await client.get("/api/v1/analytics/overview")
                        if r.status_code != 200:
                            errors += 1
                    else:
                        r = await client.post(
                            "/api/v1/calls",
                            json={
                                "call_id": "invalid id with spaces",
                                "agent_id": "a",
                                "call_timestamp": datetime.now(UTC).isoformat(),
                                "transcript": "   ",
                            },
                        )
                        if r.status_code == 422:
                            invalid_rejected_422 += 1
                        else:
                            errors += 1
                except Exception:
                    errors += 1
                finally:
                    total_requests += 1
                    latencies_ms.append((time.perf_counter() - t0) * 1000.0)

        await asyncio.gather(*(worker() for _ in range(concurrency)))

    elapsed = max(0.001, time.perf_counter() - start_wall)
    sorted_lat = sorted(latencies_ms)
    return {
        "runner": "asyncio_httpx",
        "concurrency": concurrency,
        "duration_seconds": round(elapsed, 2),
        "total_requests": total_requests,
        "calls_submitted": calls_submitted,
        "invalid_422_correctly_rejected": invalid_rejected_422,
        "unexpected_errors": errors,
        "error_rate": round(errors / total_requests, 4) if total_requests else 0.0,
        "requests_per_second": round(total_requests / elapsed, 2),
        "calls_per_second": round(calls_submitted / elapsed, 2),
        "latency_p50_ms": percentile(sorted_lat, 0.50),
        "latency_p95_ms": percentile(sorted_lat, 0.95),
        "latency_p99_ms": percentile(sorted_lat, 0.99),
        "latency_avg_ms": round(sum(sorted_lat) / len(sorted_lat), 2) if sorted_lat else 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--users", type=int, default=16)
    parser.add_argument("--spawn-rate", type=int, default=8)
    parser.add_argument("--duration", type=str, default="10s")
    parser.add_argument("--host", type=str, default="http://127.0.0.1:8019")
    parser.add_argument("--spawn-local", action="store_true")
    args = parser.parse_args()

    duration_sec = float(args.duration.rstrip("s"))
    root = Path(__file__).resolve().parents[1]
    proc = None
    tmp_dir = Path(tempfile.mkdtemp(prefix="yubi_bench_"))
    csv_prefix = tmp_dir / "locust"

    server_log = (tmp_dir / "uvicorn.log").open("w", encoding="utf-8")
    try:
        if args.spawn_local:
            db_path = (tmp_dir / "bench.db").as_posix()
            env = os.environ.copy()
            env["PYTHONPATH"] = str(root)
            env["DATABASE_URL"] = f"sqlite:///{db_path}"
            env["CELERY_TASK_ALWAYS_EAGER"] = "true"
            env["AI_PROVIDER_MODE"] = "fallback"
            env["LOG_LEVEL"] = "WARNING"
            proc = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "src.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "8019",
                    "--no-access-log",
                ],
                cwd=str(root),
                env=env,
                stdout=server_log,
                stderr=server_log,
                text=True,
            )
            wait_for_server(args.host, proc=proc)

        locust_cmd = [
            sys.executable,
            "-m",
            "locust",
            "-f",
            str(root / "load_tests" / "locustfile.py"),
            "--headless",
            "-u",
            str(args.users),
            "-r",
            str(args.spawn_rate),
            "-t",
            args.duration,
            "--host",
            args.host,
            "--csv",
            str(csv_prefix),
            "--only-summary",
        ]
        locust_env = os.environ.copy()
        locust_env["NO_PROXY"] = "127.0.0.1,localhost"
        locust_env["no_proxy"] = "127.0.0.1,localhost"
        locust_env["PURE_PYTHON"] = "1"
        locust_res = subprocess.run(
            locust_cmd, cwd=str(root), env=locust_env, capture_output=True, text=True
        )

        if locust_res.returncode == 0:
            stats_file = Path(f"{csv_prefix}_stats.csv")
            rows = list(csv.DictReader(stats_file.open("r", encoding="utf-8")))
            load_summary = {"runner": "locust", "locust_stats": rows}
        else:
            load_summary = asyncio.run(run_httpx_load(args.host, args.users, duration_sec))
            load_summary["locust_fallback_reason"] = (
                locust_res.stderr.strip().splitlines()[-1]
                if locust_res.stderr
                else f"exit_code={locust_res.returncode}"
            )

        print("\n=== MEASURED LOAD RESULTS ===")
        print(json.dumps(load_summary, indent=2))
        try:
            overview = httpx.get(
                f"{args.host}/api/v1/analytics/overview", timeout=20.0, trust_env=False
            ).json()
            print("\n=== PIPELINE OVERVIEW ===")
            print(json.dumps(overview, indent=2))
        except Exception as exc:
            print(f"\nOverview fetch skipped/timed out: {exc}")
    finally:
        if proc is not None:
            proc.terminate()
            proc.wait(timeout=5)
        server_log.close()


if __name__ == "__main__":
    main()
