#!/usr/bin/env python3
"""Start the Andar 42 API, the flow worker and the frontend dev server together; Ctrl+C stops all three.

Run from the repository root with the project environment: `conda activate andar42 && python start_server.py`.
(`conda run` does not forward Ctrl+C to the script, which then cannot stop the servers.)
Ports and hosts come from `.env` (API_HOST, API_PORT, WORKER_PORT, FRONTEND_PORT).
"""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import time

from backend.app.config import PROJECT_ROOT, get_settings

FRONTEND_DIR = PROJECT_ROOT / "frontend"


def backend_command(host: str, port: int) -> list[str]:
    """The API under uvicorn with reload, in the interpreter running this script (the andar42 environment)."""
    return [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", host, "--port", str(port),
            "--reload", "--reload-dir", "backend"]


def worker_command(host: str, port: int) -> list[str]:
    """The flow worker (timers and wake-ups of runs) behind its health endpoint, reloaded like the API."""
    return [sys.executable, "-m", "uvicorn", "backend.app.worker_app:app", "--host", host, "--port", str(port),
            "--reload", "--reload-dir", "backend"]


def frontend_command(port: int) -> list[str]:
    return ["npm", "run", "dev", "--", "--port", str(port), "--strictPort"]


def frontend_env(api_host: str, api_port: int) -> dict[str, str]:
    """The dev server proxies /api and /health to the API it was started with."""
    return {**os.environ, "VITE_API_TARGET": f"http://{api_host}:{api_port}"}


def _stop(processes: list[subprocess.Popen]) -> None:
    """Stop each server with its whole process group: npm and uvicorn's reloader leave children otherwise."""
    for process in processes:
        _signal_group(process, signal.SIGINT)
    deadline = time.monotonic() + 10
    for process in processes:
        try:
            process.wait(timeout=max(deadline - time.monotonic(), 0.1))
        except subprocess.TimeoutExpired:
            _signal_group(process, signal.SIGKILL)


def _signal_group(process: subprocess.Popen, signum: int) -> None:
    try:
        os.killpg(process.pid, signum)
    except ProcessLookupError:
        pass


def _interrupt(signum, frame) -> None:
    raise KeyboardInterrupt


def main() -> int:
    # A terminal sends SIGINT; a supervisor or `kill` sends SIGTERM. Both stop every server.
    signal.signal(signal.SIGTERM, _interrupt)
    settings = get_settings()
    if shutil.which("npm") is None:
        print("npm was not found; install Node.js 22 to run the frontend.", file=sys.stderr)
        return 1
    if not (FRONTEND_DIR / "node_modules").is_dir():
        subprocess.run(["npm", "ci"], cwd=FRONTEND_DIR, check=True)

    processes = [
        # Each in its own process group, so stopping it reaches its children too.
        subprocess.Popen(backend_command(settings.api_host, settings.api_port), cwd=PROJECT_ROOT,
                         start_new_session=True),
        subprocess.Popen(worker_command(settings.api_host, settings.worker_port), cwd=PROJECT_ROOT,
                         start_new_session=True),
        subprocess.Popen(frontend_command(settings.frontend_port), cwd=FRONTEND_DIR, start_new_session=True,
                         env=frontend_env(settings.api_host, settings.api_port)),
    ]
    print(f"\n  Andar 42   frontend http://localhost:{settings.frontend_port}"
          f"   API http://{settings.api_host}:{settings.api_port}/docs\n", flush=True)
    try:
        while all(process.poll() is None for process in processes):
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        _stop(processes)
    return max((process.returncode or 0) for process in processes)


if __name__ == "__main__":
    sys.exit(main())
