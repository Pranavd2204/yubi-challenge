"""
Single-command local runner for environments without Docker Desktop:
1. Runs Alembic migrations
2. Seeds the 12 sample evaluation calls
3. Executes the synthetic evaluation suite and prints metrics
4. Launches FastAPI (127.0.0.1:8000) and SPA Frontend (127.0.0.1:5173)
"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Run migrations, demo seeding, and evaluation without starting long-lived servers.",
    )
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    py = sys.executable
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root)
    env.setdefault("DATABASE_URL", "sqlite:///./voice_safety_dev.db")
    env.setdefault("CELERY_TASK_ALWAYS_EAGER", "true")
    env.setdefault("AI_PROVIDER_MODE", "fallback")

    subprocess.run([py, "-m", "alembic", "upgrade", "head"], cwd=str(root), env=env, check=True)
    subprocess.run([py, "scripts/seed_demo_data.py"], cwd=str(root), env=env, check=True)
    subprocess.run([py, "scripts/run_eval.py"], cwd=str(root), env=env, check=True)

    if args.check_only:
        print("One-command bootstrap verification complete.")
        return

    dist_index = root / "frontend" / "dist" / "index.html"
    if not dist_index.exists():
        frontend_dir = root / "frontend"
        if (frontend_dir / "node_modules").exists():
            subprocess.run(["node", "local-build.cjs"], cwd=str(frontend_dir), check=True)
        else:
            subprocess.run(["npm", "ci"], cwd=str(frontend_dir), check=True)
            subprocess.run(["node", "local-build.cjs"], cwd=str(frontend_dir), check=True)

    api_proc = subprocess.Popen(
        [py, "-m", "uvicorn", "src.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(root),
        env=env,
    )
    web_proc = subprocess.Popen(
        [py, "frontend/serve_spa.py"],
        cwd=str(root),
        env=env,
    )

    print("\nVoiceGuard AI running locally:")
    print("  Dashboard: http://127.0.0.1:5173/")
    print("  API Docs:  http://127.0.0.1:8000/docs")
    print("Press Ctrl+C to stop both services.\n")

    try:
        while True:
            if api_proc.poll() is not None or web_proc.poll() is not None:
                break
            time.sleep(1.0)
    except KeyboardInterrupt:
        pass
    finally:
        api_proc.terminate()
        web_proc.terminate()
        api_proc.wait(timeout=5)
        web_proc.wait(timeout=5)


if __name__ == "__main__":
    main()
