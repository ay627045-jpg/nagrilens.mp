"""One-command cross-platform local demo launcher for Nagrilens MP."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx
from sqlalchemy import func, select

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from scripts.evaluate import evaluate_and_write_report
from scripts.run_pipeline import run_full_pipeline
from src.config import get_settings
from src.db.models import Grievance
from src.db.session import build_engine, create_session_factory, init_db


def ensure_data_ready(rebuild: bool = False, use_fast_embeddings: bool = True) -> None:
    """Populate SQLite DB and METRICS.md if empty or rebuild is requested."""
    settings = get_settings()
    engine = build_engine(settings.database_url)
    init_db(engine)
    SessionLocal = create_session_factory(engine)
    with SessionLocal() as session:
        count = session.scalar(select(func.count(Grievance.id))) or 0
    engine.dispose()

    if rebuild or count == 0:
        run_full_pipeline(use_fast_embeddings=use_fast_embeddings)
        evaluate_and_write_report(seed_demo_feedback=True)
    elif not (ROOT_DIR / "METRICS.md").exists():
        evaluate_and_write_report(seed_demo_feedback=False)


def main() -> None:
    parser = argparse.ArgumentParser(description="Launch Nagrilens MP API + Streamlit Demo")
    parser.add_argument("--rebuild", action="store_true", help="Re-generate synthetic DB before starting")
    parser.add_argument("--prepare-only", action="store_true", help="Run pipeline & evaluation only")
    parser.add_argument("--api-port", type=int, default=8000)
    parser.add_argument("--ui-port", type=int, default=8501)
    args = parser.parse_args()

    ensure_data_ready(rebuild=args.rebuild)
    if args.prepare_only:
        print("Data pipeline and METRICS.md prepared.")
        return

    env = os.environ.copy()
    env["API_BASE_URL"] = f"http://127.0.0.1:{args.api_port}"

    api_proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "src.api.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(args.api_port),
        ],
        cwd=str(ROOT_DIR),
        env=env,
    )

    # Wait briefly for FastAPI health check
    for _ in range(20):
        try:
            r = httpx.get(f"http://127.0.0.1:{args.api_port}/health", timeout=2.0)
            if r.status_code == 200:
                break
        except Exception:
            time.sleep(0.5)

    ui_proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            str(ROOT_DIR / "dashboard" / "app.py"),
            "--server.address",
            "127.0.0.1",
            "--server.port",
            str(args.ui_port),
            "--server.headless",
            "true",
        ],
        cwd=str(ROOT_DIR),
        env=env,
    )

    print(f"\nNagrilens MP Demo running:")
    print(f"  - Dashboard : http://localhost:{args.ui_port}")
    print(f"  - FastAPI   : http://localhost:{args.api_port}/docs")
    print("Press Ctrl+C to stop both services.\n")

    try:
        ui_proc.wait()
    except KeyboardInterrupt:
        pass
    finally:
        ui_proc.terminate()
        api_proc.terminate()


if __name__ == "__main__":
    main()
