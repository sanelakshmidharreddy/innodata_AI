"""Async-friendly background job orchestrator with real-time log fan-out.

Subprocess output is read on worker threads (robust on Windows event loops) and
broadcast to WebSocket/SSE subscribers through per-client ``asyncio.Queue``s.
API key values are redacted from every line before it is buffered or streamed.
"""

from __future__ import annotations

import asyncio
import os
import re
import subprocess
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from ..config import RUNTIME, ensure_runtime_dirs

_SECRET_VALUES = {
    value
    for value in (
        os.environ.get("GEMINI_API_KEY", ""),
        os.environ.get("OPENAI_API_KEY", ""),
        os.environ.get("ANTHROPIC_API_KEY", ""),
    )
    if value and len(value) >= 12
}
_SECRET_PATTERNS = [
    re.compile(r"(AIza)[0-9A-Za-z_\-]{20,}"),
    re.compile(r"(sk-ant-)[A-Za-z0-9_\-]{16,}"),
    re.compile(r"\bsk-[A-Za-z0-9]{24,}"),
    re.compile(r"(?i)(api[_-]?key\s*[=:]\s*)([A-Za-z0-9_\-]{16,})"),
]

MAX_LINES = 20000


def redact(text: str) -> str:
    if not text:
        return text
    out = text
    for value in _SECRET_VALUES:
        out = out.replace(value, "***REDACTED***")
    out = _SECRET_PATTERNS[0].sub(r"\1***REDACTED***", out)
    out = _SECRET_PATTERNS[1].sub(r"\1***REDACTED***", out)
    out = _SECRET_PATTERNS[2].sub("sk-***REDACTED***", out)
    out = _SECRET_PATTERNS[3].sub(r"\1***REDACTED***", out)
    return out


def _now() -> float:
    return time.time()


def _iso(ts: float | None) -> str | None:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat() if ts else None


class JobManager:
    """Owns background subprocesses and the live log streams they produce."""

    def __init__(self) -> None:
        self._jobs: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        ensure_runtime_dirs()

    # ------------------------------------------------------------------ #
    # lifecycle
    # ------------------------------------------------------------------ #
    def bind(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    @staticmethod
    def new_id() -> str:
        return f"job_{uuid.uuid4().hex[:12]}"

    def delete(self, job_id: str) -> None:
        with self._lock:
            self._jobs.pop(job_id, None)

    def create(
        self,
        *,
        kind: str,
        title: str,
        command: list[str],
        cwd: Path,
        result_parser: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
        env_extra: dict[str, str] | None = None,
        meta: dict[str, Any] | None = None,
        job_id: str | None = None,
    ) -> dict[str, Any]:
        job_id = job_id or self.new_id()
        job: dict[str, Any] = {
            "id": job_id,
            "kind": kind,
            "title": title,
            "command": command,
            "cwd": str(cwd),
            "meta": meta or {},
            "status": "queued",
            "created_at": _now(),
            "started_at": None,
            "ended_at": None,
            "exit_code": None,
            "duration_sec": None,
            "lines": [],
            "seq": 0,
            "result": {},
            "error": None,
            "subscribers": [],
            "proc": None,
        }
        with self._lock:
            self._jobs[job_id] = job
        thread = threading.Thread(
            target=self._run,
            args=(job, cwd, env_extra or {}, result_parser),
            name=f"job-{job_id}",
            daemon=True,
        )
        thread.start()
        return self.public(job_id)

    # ------------------------------------------------------------------ #
    # worker
    # ------------------------------------------------------------------ #
    def _emit(self, job: dict[str, Any], message: dict[str, Any]) -> None:
        loop = self._loop
        with self._lock:
            subscribers = list(job["subscribers"])
        for queue in subscribers:
            try:
                if loop is not None:
                    loop.call_soon_threadsafe(queue.put_nowait, message)
            except RuntimeError:
                pass

    def _append(self, job: dict[str, Any], text: str) -> None:
        text = redact(text.rstrip("\r\n"))
        job["seq"] += 1
        line = {"seq": job["seq"], "text": text, "ts": _iso(_now())}
        job["lines"].append(line)
        if len(job["lines"]) > MAX_LINES:
            del job["lines"][: len(job["lines"]) - MAX_LINES]
        self._write_log_file(job["id"], line["seq"], text)
        self._emit(job, {"type": "line", "job_id": job["id"], "line": line})

    @staticmethod
    def _write_log_file(job_id: str, seq: int, text: str) -> None:
        try:
            path = RUNTIME / "jobs" / f"{job_id}.log"
            with path.open("a", encoding="utf-8", newline="\n") as handle:
                handle.write(f"{seq:06d}  {text}\n")
        except OSError:
            pass

    def _run(
        self,
        job: dict[str, Any],
        cwd: Path,
        env_extra: dict[str, str],
        result_parser: Callable[[dict[str, Any]], dict[str, Any]] | None,
    ) -> None:
        env = dict(os.environ)
        env.update(env_extra)
        env.setdefault("PYTHONUNBUFFERED", "1")
        env.setdefault("PYTHONIOENCODING", "utf-8")
        env.setdefault("TERM", "dumb")
        job["status"] = "running"
        job["started_at"] = _now()
        self._emit(job, {"type": "status", "job_id": job["id"], "status": "running"})
        self._append(job, f"$ {' '.join(job['command'])}")
        creationflags = 0
        if os.name == "nt":
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(
                subprocess, "CREATE_NEW_PROCESS_GROUP", 0
            )
        try:
            proc = subprocess.Popen(
                job["command"],
                cwd=str(cwd),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                text=True,
                bufsize=1,
                encoding="utf-8",
                errors="replace",
                creationflags=creationflags,
            )
        except FileNotFoundError as exc:
            job["status"] = "failed"
            job["error"] = f"Executable not found: {exc}"
            self._append(job, f"[web] failed to start: {exc}")
            self._finish(job, None)
            return
        except Exception as exc:  # pragma: no cover - defensive
            job["status"] = "failed"
            job["error"] = str(exc)
            self._append(job, f"[web] failed to start: {exc}")
            self._finish(job, None)
            return

        job["proc"] = proc
        try:
            assert proc.stdout is not None
            for line in proc.stdout:
                self._append(job, line)
            exit_code = proc.wait()
        except Exception as exc:  # pragma: no cover - defensive
            job["error"] = str(exc)
            exit_code = proc.poll()
        finally:
            job["proc"] = None

        if job["status"] == "cancelled":
            self._append(job, "[web] job cancelled by user")
        else:
            job["status"] = "succeeded" if exit_code == 0 else "failed"
            job["exit_code"] = exit_code
            self._append(job, f"[web] process exited with code {exit_code}")

        if result_parser is not None:
            try:
                job["result"] = result_parser(job) or {}
            except Exception as exc:  # pragma: no cover - defensive
                job["result"] = {"parse_error": str(exc)}
        self._finish(job, exit_code)

    def _finish(self, job: dict[str, Any], exit_code: int | None) -> None:
        job["ended_at"] = _now()
        if job["started_at"]:
            job["duration_sec"] = round(job["ended_at"] - job["started_at"], 2)
        job["exit_code"] = exit_code
        if job["status"] not in ("cancelled", "failed"):
            job["status"] = "succeeded" if exit_code == 0 else "failed"
        self._emit(
            job,
            {
                "type": "end",
                "job_id": job["id"],
                "status": job["status"],
                "exit_code": exit_code,
                "duration_sec": job["duration_sec"],
                "result": job["result"],
            },
        )
        try:
            from . import task_reader

            task_reader.invalidate()
        except Exception:
            pass

    # ------------------------------------------------------------------ #
    # queries
    # ------------------------------------------------------------------ #
    def _get(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            return self._jobs.get(job_id)

    def public(self, job_id: str) -> dict[str, Any]:
        job = self._get(job_id)
        if job is None:
            raise KeyError(job_id)
        return {
            "id": job["id"],
            "kind": job["kind"],
            "title": job["title"],
            "command": job["command"],
            "cwd": job["cwd"],
            "meta": job["meta"],
            "status": job["status"],
            "created_at": _iso(job["created_at"]),
            "started_at": _iso(job["started_at"]),
            "ended_at": _iso(job["ended_at"]),
            "exit_code": job["exit_code"],
            "duration_sec": job["duration_sec"],
            "line_count": len(job["lines"]),
            "last_seq": job["seq"],
            "result": job["result"],
            "error": job["error"],
        }

    def snapshot(self, job_id: str, offset: int = 0, limit: int = 4000) -> dict[str, Any]:
        job = self._get(job_id)
        if job is None:
            raise KeyError(job_id)
        lines = job["lines"][offset : offset + limit]
        payload = self.public(job_id)
        payload["lines"] = lines
        payload["offset"] = offset
        payload["next_offset"] = offset + len(lines)
        return payload

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            ids = list(self._jobs.keys())
        jobs = [self.public(job_id) for job_id in ids]
        jobs.sort(key=lambda job: job["created_at"] or "", reverse=True)
        return jobs

    def subscribe(self, job_id: str) -> asyncio.Queue:
        job = self._get(job_id)
        if job is None:
            raise KeyError(job_id)
        queue: asyncio.Queue = asyncio.Queue()
        with self._lock:
            job["subscribers"].append(queue)
        return queue

    def unsubscribe(self, job_id: str, queue: asyncio.Queue) -> None:
        job = self._get(job_id)
        if job is None:
            return
        with self._lock:
            try:
                job["subscribers"].remove(queue)
            except ValueError:
                pass

    def cancel(self, job_id: str) -> dict[str, Any]:
        job = self._get(job_id)
        if job is None:
            raise KeyError(job_id)
        proc: subprocess.Popen | None = job.get("proc")
        if proc is None or job["status"] not in ("running", "queued"):
            return self.public(job_id)
        job["status"] = "cancelled"
        try:
            if os.name == "nt":
                subprocess.run(
                    ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                    capture_output=True,
                    timeout=15,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            else:
                proc.terminate()
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        self._emit(job, {"type": "status", "job_id": job_id, "status": "cancelled"})
        return self.public(job_id)


manager = JobManager()
