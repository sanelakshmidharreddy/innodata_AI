"""FastAPI application for the Team Thrones Track 1 Web Command Center.

Serves the JSON API, the live job WebSocket/SSE channels, and the compiled
React bundle from ``web/frontend/dist`` with SPA fallback routing.
"""

from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import FRONTEND_DIST, ensure_runtime_dirs
from .routers import actions, adapters, evidence, jobs, system, tasks
from .services import system_health
from .services.job_manager import manager

_DEFAULT_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]


def _allowed_origins() -> list[str]:
    """Local defaults plus deployment origins from the environment.

    ``WEB_ALLOWED_ORIGINS`` is a comma-separated list (for a Vercel frontend or
    a custom domain). ``RENDER_EXTERNAL_URL`` is injected automatically by
    Render. API key values are never involved here.
    """
    origins = list(_DEFAULT_ORIGINS)
    for raw in os.getenv("WEB_ALLOWED_ORIGINS", "").split(","):
        candidate = raw.strip().rstrip("/")
        if candidate.startswith(("http://", "https://")):
            origins.append(candidate)
    render_url = os.getenv("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
    if render_url:
        origins.append(render_url)
    return sorted(set(origins))


ALLOWED_ORIGINS = _allowed_origins()


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_runtime_dirs()
    manager.bind(asyncio.get_running_loop())
    try:
        health = await asyncio.to_thread(system_health.get_health, True)
        print(
            "[web] startup probe:",
            f"docker={health['docker']['status']}",
            f"harbor={health['harbor'].get('version') or health['harbor']['status']}",
            f"llm={health['llm'].get('active_provider') or health['llm']['status']}",
        )
    except Exception as exc:  # pragma: no cover - startup should never hard-fail
        print(f"[web] startup probe failed: {exc}")
    yield
    for job in manager.list():
        if job["status"] in ("running", "queued"):
            manager.cancel(job["id"])


app = FastAPI(
    title="Thrones Task Factory — Web Command Center",
    description="Track 1 Coding Task Factory control plane (Harbor v0.25.x).",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_origin_regex=r"^http://(localhost|127\.0\.0\.1):\d+$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (system, tasks, evidence, adapters, actions, jobs):
    app.include_router(module.router)


# --------------------------------------------------------------------------- #
# static SPA hosting
# --------------------------------------------------------------------------- #
_ASSETS = FRONTEND_DIST / "assets"
if _ASSETS.is_dir():
    app.mount("/assets", StaticFiles(directory=str(_ASSETS)), name="assets")

_RESERVED_PREFIXES = ("api", "ws", "docs", "redoc", "openapi.json")


@app.get("/", include_in_schema=False)
async def index():
    target = FRONTEND_DIST / "index.html"
    if target.is_file():
        return FileResponse(target)
    return JSONResponse(
        status_code=503,
        content={
            "detail": "Frontend bundle not built yet.",
            "hint": "Run `python run_web.py --build` or `npm run build` inside web/frontend.",
            "docs": "/docs",
        },
    )


@app.get("/{full_path:path}", include_in_schema=False)
async def spa_fallback(full_path: str, request: Request):
    if full_path.split("/", 1)[0] in _RESERVED_PREFIXES:
        return JSONResponse(status_code=404, content={"detail": "Not found"})
    candidate = (FRONTEND_DIST / full_path).resolve()
    dist = FRONTEND_DIST.resolve()
    if dist in candidate.parents and candidate.is_file():
        return FileResponse(candidate)
    target = FRONTEND_DIST / "index.html"
    if target.is_file():
        return FileResponse(target)
    return JSONResponse(
        status_code=503,
        content={"detail": "Frontend bundle not built yet.", "hint": "python run_web.py --build"},
    )


def desktop_hint() -> str:
    return f"http://localhost:{os.getenv('WEB_PORT', '8000')}"
