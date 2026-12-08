"""Single-command launcher for the Team Thrones Track 1 Web Command Center.

Serves the compiled React UI and JSON/WebSocket API together on port 8000.

    python run_web.py               # build the frontend only if dist/ is missing
    python run_web.py --build       # force a fresh Vite production build
    python run_web.py --port 8010   # override the port
"""

from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / "web" / "frontend"
DIST = FRONTEND / "dist"


def banner(url: str, docs: str, health: dict | None) -> None:
    line = "=" * 68
    print()
    print(line)
    print("  THRONES // TASK FACTORY  —  Track 1 Web Command Center")
    print("  Innodata AI Hackathon 2026  ·  Harbor v0.25.x")
    print(line)
    print(f"  UI          ->  {url}")
    print(f"  API docs    ->  {docs}")
    print(f"  Health      ->  {url}/api/health")
    print(line)
    if health:
        docker = health.get("docker", {})
        harbor = health.get("harbor", {})
        llm = health.get("llm", {})
        workspace = health.get("workspace", {})
        print(f"  Docker      :  {docker.get('status')} · {docker.get('version') or docker.get('detail')}")
        print(f"  Harbor CLI  :  {harbor.get('status')} · v{harbor.get('version')} · {harbor.get('path')}")
        print(
            "  LLM         :  "
            f"{llm.get('status')} · {llm.get('active_provider') or 'none'} / {llm.get('active_model') or 'n/a'}"
        )
        print(f"  Tasks       :  {workspace.get('task_count')} packages in generated_tasks/")
        print(line)
    print("  Press Ctrl+C to stop.")
    print()


def npm_build() -> None:
    npm = shutil.which("npm") or shutil.which("npm.cmd")
    if not npm:
        raise SystemExit(
            "npm was not found on PATH. Install Node.js 18+, then run:\n"
            "  cd web/frontend && npm install && npm run build"
        )
    if not (FRONTEND / "node_modules").is_dir():
        print("[run_web] installing frontend dependencies…")
        subprocess.run([npm, "install", "--no-audit", "--no-fund"], cwd=FRONTEND, check=True)
    print("[run_web] building React frontend (vite production build)…")
    subprocess.run([npm, "run", "build"], cwd=FRONTEND, check=True)
    print("[run_web] frontend build complete.")


def port_free(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
            return True
        except OSError:
            return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Launch the Track 1 Web Command Center")
    parser.add_argument("--build", action="store_true", help="Force a fresh frontend production build")
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.getenv("PORT", "8000")),
        help="Port to bind (default: $PORT or 8000)",
    )
    parser.add_argument(
        "--host",
        default=os.getenv("WEB_HOST", "127.0.0.1"),
        help="Bind host (default: $WEB_HOST or 127.0.0.1)",
    )
    args = parser.parse_args(argv)

    if args.build or not (DIST / "index.html").is_file():
        npm_build()

    if not port_free(args.host, args.port):
        print(
            f"[run_web] port {args.port} is already in use.\n"
            f"          Stop the other process, or run: python run_web.py --port {args.port + 1}",
            file=sys.stderr,
        )
        return 2

    health = None
    try:
        from web.backend.services import system_health

        health = system_health.get_health(force=True)
    except Exception as exc:  # pragma: no cover - banner is best effort
        print(f"[run_web] health probe skipped: {exc}")

    url = f"http://localhost:{args.port}"
    banner(url, f"{url}/docs", health)

    import uvicorn

    uvicorn.run(
        "web.backend.main:app",
        host=args.host,
        port=args.port,
        log_level="info",
        access_log=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
