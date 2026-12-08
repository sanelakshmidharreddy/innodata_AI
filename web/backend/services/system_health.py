"""Environment probes: Docker, Harbor CLI, LLM provider, and git metadata.

Only provider *names* are ever returned. API key values are never read into the
response payload, logged, or exposed to the browser.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from factory.config import DEFAULT_MODELS, resolve_harbor_bin

from ..config import (
    BASE_COMMIT,
    EVIDENCE,
    GENERATED_TASKS,
    ROOT,
    TARGET_REF,
    TARGET_REPOSITORY,
)

_CACHE_TTL_SEC = 8.0
_cache_lock = threading.Lock()
_cache: dict[str, Any] = {"at": 0.0, "payload": None}

_PROVIDERS = (
    ("anthropic", "ANTHROPIC_API_KEY"),
    ("openai", "OPENAI_API_KEY"),
    ("gemini", "GEMINI_API_KEY"),
)


def _run(cmd: list[str], timeout: float = 8.0, cwd: Path | None = None) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            timeout=timeout,
            stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        out = (proc.stdout or "").strip() or (proc.stderr or "").strip()
        return proc.returncode, out
    except FileNotFoundError:
        return 127, "not found"
    except subprocess.TimeoutExpired:
        return 124, "timed out"
    except Exception as exc:  # pragma: no cover - defensive
        return 1, str(exc)


def _probe_docker() -> dict[str, Any]:
    started = time.perf_counter()
    code, out = _run(["docker", "info", "--format", "{{.ServerVersion}}"], timeout=8.0)
    latency = round((time.perf_counter() - started) * 1000, 1)
    if code == 0 and out and "error" not in out.lower():
        return {
            "status": "ok",
            "version": out.splitlines()[0].strip(),
            "detail": "Docker engine reachable",
            "latency_ms": latency,
        }
    if code == 127:
        detail = "docker CLI not found on PATH"
    elif code == 124:
        detail = "Docker engine did not respond in time"
    else:
        detail = (out or "Docker engine unavailable").splitlines()[0][:200]
    return {"status": "error", "version": None, "detail": detail, "latency_ms": latency}


def _probe_harbor() -> dict[str, Any]:
    try:
        path = resolve_harbor_bin()
    except Exception as exc:
        return {
            "status": "error",
            "version": None,
            "path": None,
            "compatible": False,
            "detail": str(exc)[:240],
        }
    code, out = _run([path, "--version"], timeout=10.0)
    raw = out.strip()
    match = re.search(r"(\d+\.\d+\.\d+)", raw)
    version = match.group(1) if match else raw.splitlines()[0][:40] if raw else None
    compatible = bool(version and version.startswith("0.25."))
    return {
        "status": "ok" if code == 0 else "error",
        "version": version,
        "path": path,
        "compatible": compatible,
        "detail": "Harbor v0.25.x detected" if compatible else f"Harbor CLI reported {version!r}",
    }


def _probe_llm() -> dict[str, Any]:
    load_dotenv(ROOT / ".env", override=False)
    providers = [name for name, env_key in _PROVIDERS if os.environ.get(env_key, "").strip()]
    requested = (os.getenv("FACTORY_PROVIDER") or "auto").strip()
    active = requested if requested in dict(_PROVIDERS) else (providers[0] if providers else None)
    model_env = {"anthropic": "ANTHROPIC_MODEL", "openai": "OPENAI_MODEL", "gemini": "GEMINI_MODEL"}
    model = None
    if active:
        model = (os.getenv(model_env.get(active, ""), "") or "").strip() or DEFAULT_MODELS.get(active)
    if providers:
        detail = "API key configured: " + ", ".join(providers)
    else:
        cli = next((c for c in ("claude", "gemini", "codex") if shutil.which(c)), None)
        if cli:
            return {
                "status": "configured",
                "providers": [],
                "active_provider": f"{cli}-cli",
                "active_model": f"{cli}-cli",
                "mode": "cli",
                "detail": f"Local {cli} CLI available; no API key needed",
            }
        detail = "No API key or authenticated local CLI detected"
    return {
        "status": "configured" if providers else "missing",
        "providers": providers,
        "active_provider": active,
        "active_model": model,
        "mode": "api" if providers else "none",
        "detail": detail,
    }


def _git_meta(path: Path) -> dict[str, Any]:
    if not (path / ".git").exists():
        return {"is_repo": False}
    _, head = _run(["git", "-C", str(path), "rev-parse", "HEAD"], timeout=6.0)
    _, branch = _run(["git", "-C", str(path), "branch", "--show-current"], timeout=6.0)
    _, remote = _run(["git", "-C", str(path), "remote", "get-url", "origin"], timeout=6.0)
    return {
        "is_repo": True,
        "head": head if re.fullmatch(r"[0-9a-f]{40}", head or "") else None,
        "branch": branch or None,
        "remote": remote or None,
        "dirty": bool(_run(["git", "-C", str(path), "status", "--porcelain"], timeout=8.0)[1]),
    }


def _build_payload() -> dict[str, Any]:
    docker = _probe_docker()
    harbor = _probe_harbor()
    llm = _probe_llm()
    repo = _git_meta(ROOT)
    click_checkout = _git_meta(ROOT / ".workspace" / "click")
    tasks = (
        sorted(p.name for p in GENERATED_TASKS.iterdir() if p.is_dir())
        if GENERATED_TASKS.is_dir()
        else []
    )
    overall = "ok"
    if docker["status"] != "ok" or harbor["status"] != "ok":
        overall = "degraded"
    if not tasks:
        overall = "error"
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "overall": overall,
        "docker": docker,
        "harbor": harbor,
        "llm": llm,
        "repo": repo,
        "target": {
            "repository": TARGET_REPOSITORY,
            "ref": TARGET_REF,
            "base_commit": BASE_COMMIT,
            "click_checkout": click_checkout,
        },
        "workspace": {
            "generated_tasks": str(GENERATED_TASKS),
            "evidence": str(EVIDENCE),
            "task_count": len(tasks),
            "tasks": tasks,
            "evidence_present": (EVIDENCE / "telemetry.json").is_file(),
        },
    }


def get_health(force: bool = False) -> dict[str, Any]:
    now = time.monotonic()
    with _cache_lock:
        if not force and _cache["payload"] and (now - _cache["at"]) < _CACHE_TTL_SEC:
            return _cache["payload"]
        payload = _build_payload()
        _cache["payload"] = payload
        _cache["at"] = now
        return payload
