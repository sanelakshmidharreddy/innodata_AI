"""Paths, safe filesystem helpers, and shared constants for the web command center."""

from __future__ import annotations

import re
from pathlib import Path

WEB_ROOT = Path(__file__).resolve().parents[1]
ROOT = WEB_ROOT.parent

GENERATED_TASKS = ROOT / "generated_tasks"
EVIDENCE = ROOT / "evidence"
LOGS = EVIDENCE / "logs"
FACTORY_PKG = ROOT / "factory"
FRONTEND_DIR = WEB_ROOT / "frontend"
FRONTEND_DIST = FRONTEND_DIR / "dist"
RUNTIME = WEB_ROOT / "runtime"

BASE_COMMIT = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
TARGET_REPOSITORY = "https://github.com/pallets/click"
TARGET_REF = "8.5.1"

TASK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")
ALLOWED_AGENTS = {"nop", "oracle"}
ALLOWED_PROVIDERS = {"auto", "anthropic", "openai", "gemini", "claude-cli", "gemini-cli", "codex-cli"}

# Read caps keep API responses (and the browser) snappy.
MAX_TEXT_BYTES = 2 * 1024 * 1024
MAX_TASK_FILE_BYTES = 1024 * 1024


def ensure_runtime_dirs() -> None:
    for sub in ("jobs", "factory", "harbor", "mutation"):
        (RUNTIME / sub).mkdir(parents=True, exist_ok=True)


def validate_task_id(task_id: str) -> str:
    if not TASK_ID_RE.match(task_id or ""):
        raise ValueError(f"Invalid task id: {task_id!r}")
    return task_id


def safe_join(base: Path, *parts: str) -> Path:
    """Join untrusted path parts under ``base``, rejecting traversal and escapes."""
    base_resolved = base.resolve()
    current = base_resolved
    for part in parts:
        if part in (None, ""):
            continue
        candidate = Path(str(part).replace("\\", "/"))
        if candidate.is_absolute() or candidate.drive or candidate.anchor:
            raise ValueError("Absolute paths are not allowed")
        for chunk in candidate.parts:
            if chunk in ("..", "."):
                raise ValueError("Path traversal is not allowed")
        current = current / candidate
    resolved = current.resolve()
    if resolved != base_resolved and base_resolved not in resolved.parents:
        raise ValueError("Path escapes the permitted root")
    return resolved


def task_dir(task_id: str) -> Path:
    validate_task_id(task_id)
    candidate = GENERATED_TASKS / task_id
    if not candidate.is_dir():
        raise FileNotFoundError(f"Unknown task: {task_id}")
    return candidate
