"""Read-only parser for generated Harbor tasks and recorded evidence.

Everything returned to the API is derived from files on disk: ``task.toml``,
``instruction.md``, ``solution/``, ``tests/``, ``environment/``, plus
``evidence/telemetry.json``, ``evidence/mutation_report.json``,
``evidence/diversity_matrix.json`` and the raw ``evidence/logs/`` trees.
"""

from __future__ import annotations

import json
import re
import threading
import time
import tomllib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config import (
    BASE_COMMIT,
    EVIDENCE,
    GENERATED_TASKS,
    LOGS,
    MAX_TASK_FILE_BYTES,
    MAX_TEXT_BYTES,
    ROOT,
    TARGET_REF,
    TARGET_REPOSITORY,
    safe_join,
    task_dir,
    validate_task_id,
)

_TEXT_SUFFIXES = {
    ".md", ".py", ".sh", ".toml", ".json", ".txt", ".log", ".patch", ".diff",
    ".yaml", ".yml", ".cfg", ".ini", ".xml", ".html", ".css", ".js", ".ts",
}
_JSON_CACHE: dict[tuple[str, int, int], Any] = {}
_SUMMARY_CACHE: dict[str, Any] = {"at": 0.0, "payload": None}
_CACHE_SECONDS = 2.0
_LOCK = threading.Lock()


def invalidate() -> None:
    """Drop caches after a live action may have written new artifacts."""
    with _LOCK:
        _JSON_CACHE.clear()
        _SUMMARY_CACHE["payload"] = None
        _SUMMARY_CACHE["at"] = 0.0


# --------------------------------------------------------------------------- #
# primitive readers
# --------------------------------------------------------------------------- #
def _read_json(path: Path, default: Any = None) -> Any:
    if not path.is_file():
        return default if default is not None else {}
    stat = path.stat()
    key = (str(path), stat.st_mtime_ns, stat.st_size)
    with _LOCK:
        if key in _JSON_CACHE:
            return _JSON_CACHE[key]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        data = default if default is not None else {}
    with _LOCK:
        if len(_JSON_CACHE) > 64:
            _JSON_CACHE.clear()
        _JSON_CACHE[key] = data
    return data


def _read_text(path: Path, limit: int = MAX_TASK_FILE_BYTES) -> str:
    if not path.is_file():
        return ""
    try:
        raw = path.read_bytes()[:limit]
        return raw.decode("utf-8", errors="replace")
    except OSError:
        return ""


def telemetry() -> dict[str, Any]:
    return _read_json(EVIDENCE / "telemetry.json")


def mutations() -> dict[str, Any]:
    return _read_json(EVIDENCE / "mutation_report.json")


def diversity() -> dict[str, Any]:
    return _read_json(EVIDENCE / "diversity_matrix.json")


# --------------------------------------------------------------------------- #
# per-task evidence extraction
# --------------------------------------------------------------------------- #
def _find_first(root: Path, pattern: str) -> Path | None:
    if not root.is_dir():
        return None
    for candidate in sorted(root.rglob(pattern)):
        if candidate.is_file():
            return candidate
    return None


def _lint_status(task_id: str) -> dict[str, Any]:
    log_path = LOGS / f"{task_id}_lint.log"
    text = _read_text(log_path)
    exit_match = re.search(r"^EXIT:\s*(-?\d+)", text, re.MULTILINE)
    exit_code = int(exit_match.group(1)) if exit_match else None
    tele = telemetry()
    task_meta = next((t for t in tele.get("tasks", []) if t.get("task_id") == task_id), {})
    passed = exit_code == 0 if exit_code is not None else bool(task_meta.get("lint_passed"))
    return {
        "passed": bool(passed),
        "exit_code": exit_code if exit_code is not None else (0 if passed else None),
        "log_path": str(log_path.relative_to(ROOT)) if log_path.is_file() else None,
        "log": text[-4000:],
        "source": "evidence/logs" if exit_code is not None else "telemetry",
    }


def _grade(task_id: str, kind: str) -> dict[str, Any]:
    base = LOGS / f"{task_id}_{kind}"
    summary = None
    source = "evidence/logs"
    for candidate in sorted(base.rglob("test-stdout.txt")) if base.is_dir() else []:
        match = re.search(r"\[grade\.py\] SUMMARY: (\{.*\})", _read_text(candidate, MAX_TEXT_BYTES))
        if match:
            try:
                summary = json.loads(match.group(1))
                break
            except json.JSONDecodeError:
                continue

    reward_file = _find_first(base, "reward.txt") if base.is_dir() else None
    reward_text = _read_text(reward_file).strip() if reward_file else ""

    tele = telemetry()
    task_meta = next((t for t in tele.get("tasks", []) if t.get("task_id") == task_id), {})
    if summary is None:
        reward = task_meta.get(f"{kind}_reward")
        if reward is not None:
            summary = {
                "task_id": task_id,
                "p2p_passed": task_meta.get("p2p_count"),
                "p2p_total": task_meta.get("p2p_count"),
                "p2p_failed": 0,
                "f2p_passed": task_meta.get("f2p_count") if kind == "oracle" else 0,
                "f2p_total": task_meta.get("f2p_count"),
                "reward": reward,
            }
            source = "telemetry"
    if summary is not None and reward_text:
        try:
            summary["reward"] = float(reward_text)
        except ValueError:
            pass
    return {
        "reward": (summary or {}).get("reward"),
        "reward_txt": reward_text or None,
        "summary": summary,
        "source": source if summary else "unavailable",
        "log_dir": str(base.relative_to(ROOT)) if base.is_dir() else None,
    }


def _mutation_for(task_id: str) -> dict[str, Any] | None:
    for entry in mutations().get("tasks", []):
        if entry.get("task_id") == task_id:
            return entry
    return None


def _diversity_for(task_id: str) -> dict[str, Any] | None:
    for entry in diversity().get("tasks", []):
        if entry.get("task_id") == task_id:
            return entry
    return None


def _telemetry_for(task_id: str) -> dict[str, Any] | None:
    for entry in telemetry().get("tasks", []):
        if entry.get("task_id") == task_id:
            return entry
    return None


def _canary(instruction: str) -> str | None:
    match = re.search(r"harbor-canary-[0-9a-fA-F-]{36}", instruction)
    return match.group(0) if match else None


def _parse_diff(patch: str) -> list[dict[str, Any]]:
    """Parse a unified diff into render-ready rows with both line numbers."""
    rows: list[dict[str, Any]] = []
    old_no = new_no = 0
    for line in patch.splitlines():
        if line.startswith("@@"):
            match = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@(.*)", line)
            if match:
                old_no, new_no = int(match.group(1)), int(match.group(2))
            rows.append({"type": "hunk", "text": line, "old": None, "new": None})
        elif line.startswith("diff --git") or line.startswith("index ") or line.startswith("--- ") or line.startswith("+++ "):
            rows.append({"type": "meta", "text": line, "old": None, "new": None})
        elif line.startswith("+"):
            rows.append({"type": "add", "text": line[1:], "old": None, "new": new_no})
            new_no += 1
        elif line.startswith("-"):
            rows.append({"type": "del", "text": line[1:], "old": old_no, "new": None})
            old_no += 1
        elif line.startswith(" ") or line == "":
            rows.append({"type": "ctx", "text": line[1:] if line else "", "old": old_no, "new": new_no})
            old_no += 1
            new_no += 1
        else:
            rows.append({"type": "ctx", "text": line, "old": None, "new": None})
    return rows


def _diff_stats(patch: str) -> dict[str, Any]:
    files: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    added = removed = 0
    for line in patch.splitlines():
        if line.startswith("diff --git "):
            if current:
                files.append(current)
            parts = line.split()
            path = parts[-1][2:] if len(parts) >= 4 and parts[-1].startswith("b/") else (parts[-1] if parts else "unknown")
            current = {"path": path, "added": 0, "removed": 0}
        elif line.startswith("+++") or line.startswith("---"):
            continue
        elif line.startswith("+") and current is not None:
            current["added"] += 1
            added += 1
        elif line.startswith("-") and current is not None:
            current["removed"] += 1
            removed += 1
    if current:
        files.append(current)
    return {"added": added, "removed": removed, "files_changed": len(files), "files": files}


def _line_ending_report(files: dict[str, Path]) -> dict[str, Any]:
    report = {}
    for label, path in files.items():
        if not path.is_file():
            report[label] = {"present": False}
            continue
        raw = path.read_bytes()
        crlf = raw.count(b"\r\n")
        lone_cr = raw.count(b"\r") - crlf
        report[label] = {
            "present": True,
            "bytes": len(raw),
            "crlf": crlf,
            "lone_cr": lone_cr,
            "lf_only": crlf == 0 and lone_cr == 0,
            "final_newline": raw.endswith(b"\n"),
            "shebang": raw[:2] == b"#!",
        }
    return report


def _dockerfile_annotations(text: str) -> list[dict[str, Any]]:
    annotations: list[dict[str, Any]] = []
    rules = [
        ("FROM python:3.12-slim", "Base image", "Pinned slim Python 3.12 runtime", "info"),
        ("less", "Pager dependency", "`less` is installed so Click pager tests do not fail", "info"),
        (BASE_COMMIT, "Pinned base commit", "Checks out the exact 40-char base SHA", "ok"),
        ("pytest==8.4.1", "Pinned test runner", "Exact pytest pin keeps grading deterministic", "ok"),
        ("pip install --no-cache-dir -e .", "Editable install", "Installs Click from the pinned checkout", "info"),
        ("WORKDIR /app", "Working directory", "Harbor mounts /tests and /logs at runtime", "info"),
    ]
    for number, line in enumerate(text.splitlines(), start=1):
        for needle, label, detail, severity in rules:
            if needle in line:
                annotations.append(
                    {"line": number, "label": label, "detail": detail, "severity": severity, "text": line.strip()}
                )
                break
    return annotations


def _toml_rows(data: Any, prefix: str = "") -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    if isinstance(data, dict):
        for key, value in data.items():
            path = f"{prefix}.{key}" if prefix else key
            if isinstance(value, dict):
                rows.extend(_toml_rows(value, path))
            elif isinstance(value, list):
                rows.append({"key": path, "value": json.dumps(value)})
            else:
                rows.append({"key": path, "value": json.dumps(value) if isinstance(value, bool) else str(value)})
    return rows


# --------------------------------------------------------------------------- #
# task inventory
# --------------------------------------------------------------------------- #
def _task_ids() -> list[str]:
    if not GENERATED_TASKS.is_dir():
        return []
    ids = sorted(p.name for p in GENERATED_TASKS.iterdir() if p.is_dir() and (p / "task.toml").is_file())
    order = {t.get("task_id"): i for i, t in enumerate(telemetry().get("tasks", []))}
    return sorted(ids, key=lambda t: order.get(t, 999))


def _parse_task_toml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def _file_inventory(directory: Path) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if not directory.is_dir():
        return items
    for path in sorted(directory.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(directory).as_posix()
        items.append(
            {
                "path": rel,
                "size": path.stat().st_size,
                "kind": "text" if path.suffix.lower() in _TEXT_SUFFIXES or path.name == "Dockerfile" else "binary",
            }
        )
    return items


def task_summary(task_id: str) -> dict[str, Any]:
    validate_task_id(task_id)
    directory = task_dir(task_id)
    toml = _parse_task_toml(directory / "task.toml")
    meta = toml.get("metadata", {})
    task_block = toml.get("task", {})
    tele = _telemetry_for(task_id) or {}
    div = _diversity_for(task_id) or {}
    mut = _mutation_for(task_id) or {}
    instruction = _read_text(directory / "instruction.md")
    patch = _read_text(directory / "solution" / "fix.patch")
    f2p = _read_json(directory / "tests" / "fail_to_pass.json", [])
    p2p = _read_json(directory / "tests" / "pass_to_pass.json", [])
    lint = _lint_status(task_id)
    nop = _grade(task_id, "nop")
    oracle = _grade(task_id, "oracle")
    diff = _diff_stats(patch)

    killed = mut.get("killed_mutants")
    total = mut.get("total_mutants")
    certified = bool(
        lint["passed"]
        and nop.get("reward") == 0.0
        and oracle.get("reward") == 1.0
        and (oracle.get("summary") or {}).get("p2p_failed") == 0
        and (total is not None and killed == total)
    )
    return {
        "task_id": task_id,
        "name": task_block.get("name") or f"thrones/{task_id}",
        "version": task_block.get("version"),
        "description": task_block.get("description"),
        "title": tele.get("title") or task_block.get("description") or task_id,
        "subsystem": meta.get("subsystem") or div.get("subsystem") or tele.get("subsystem"),
        "repository": meta.get("repository") or TARGET_REPOSITORY,
        "base_commit": meta.get("base_commit") or BASE_COMMIT,
        "license": meta.get("license"),
        "schema_version": toml.get("schema_version"),
        "canary_guid": tele.get("canary_guid") or _canary(instruction),
        "lint": lint,
        "nop": nop,
        "oracle": oracle,
        "f2p": {"count": len(f2p), "tests": f2p},
        "p2p": {"count": len(p2p), "tests": p2p[:40]},
        "p2p_total": len(p2p),
        "retries_used": tele.get("retries_used"),
        "first_pass_success": tele.get("first_pass_success"),
        "duration_sec": tele.get("duration_sec"),
        "audit": tele.get("audit"),
        "mutation": {
            "total": total,
            "killed": killed,
            "initial_kill_rate": mut.get("initial_kill_rate"),
            "final_kill_rate": mut.get("final_kill_rate"),
            "hardening_rounds": mut.get("hardening_rounds"),
            "added_killing_tests": mut.get("added_killing_tests"),
            "mutants": mut.get("mutants", []),
        },
        "diff": diff,
        "certified": certified,
        "target_files": div.get("target_files", []),
        "required_public_api": div.get("required_public_api", []),
        "upstream_guard": div.get("upstream_guard"),
        "file_count": len(_file_inventory(directory)),
        "paths": _file_inventory(directory),
    }


def list_tasks() -> list[dict[str, Any]]:
    with _LOCK:
        cached = _SUMMARY_CACHE["payload"]
        if cached is not None and (time.monotonic() - _SUMMARY_CACHE["at"]) < _CACHE_SECONDS:
            return cached
    summaries = [task_summary(tid) for tid in _task_ids()]
    with _LOCK:
        _SUMMARY_CACHE["payload"] = summaries
        _SUMMARY_CACHE["at"] = time.monotonic()
    return summaries


# --------------------------------------------------------------------------- #
# full task anatomy
# --------------------------------------------------------------------------- #
def task_detail(task_id: str) -> dict[str, Any]:
    summary = task_summary(task_id)
    directory = task_dir(task_id)
    tests_dir = directory / "tests"
    feature_file = next(iter(sorted(tests_dir.glob("test_feature_*.py"))), None)
    toml_raw = _read_text(directory / "task.toml")
    parsed = _parse_task_toml(directory / "task.toml")
    dockerfile = _read_text(directory / "environment" / "Dockerfile")

    files = {
        "instruction.md": _read_text(directory / "instruction.md"),
        "solution/fix.patch": _read_text(directory / "solution" / "fix.patch"),
        "solution/solve.sh": _read_text(directory / "solution" / "solve.sh"),
        "tests/test.sh": _read_text(tests_dir / "test.sh"),
        "tests/grade.py": _read_text(tests_dir / "grade.py"),
        "tests/test_feature.py": _read_text(feature_file) if feature_file else "",
        "tests/fail_to_pass.json": _read_text(tests_dir / "fail_to_pass.json"),
        "tests/pass_to_pass.json": _read_text(tests_dir / "pass_to_pass.json"),
        "environment/Dockerfile": dockerfile,
        "task.toml": toml_raw,
    }
    patch = files["solution/fix.patch"]
    summary["toml"] = {"raw": toml_raw, "parsed": parsed, "rows": _toml_rows(parsed)}
    summary["files"] = files
    summary["diff_lines"] = _parse_diff(patch)
    summary["dockerfile"] = {
        "raw": dockerfile,
        "annotations": _dockerfile_annotations(dockerfile),
        "base_image": next((ln.split(maxsplit=1)[1] for ln in dockerfile.splitlines() if ln.startswith("FROM ")), None),
    }
    summary["line_endings"] = _line_ending_report(
        {
            "solution/solve.sh": directory / "solution" / "solve.sh",
            "tests/test.sh": tests_dir / "test.sh",
            "tests/grade.py": tests_dir / "grade.py",
            "solution/fix.patch": directory / "solution" / "fix.patch",
            "environment/Dockerfile": directory / "environment" / "Dockerfile",
            "task.toml": directory / "task.toml",
        }
    )
    summary["p2p"]["tests"] = _read_json(tests_dir / "pass_to_pass.json", [])
    summary["evidence_logs"] = [
        entry for entry in list_log_files(task_id=task_id, limit=200)
    ]
    summary["reward_rule"] = {
        "p2p_fail_floor": 0.0,
        "full_pass": 1.0,
        "partial": "passed_f2p / total_f2p",
        "reference": "tests/grade.py",
    }
    return summary


# --------------------------------------------------------------------------- #
# evidence log browser
# --------------------------------------------------------------------------- #
def _infer_task(rel: str) -> str | None:
    head = rel.split("/", 1)[0]
    match = re.match(r"(.+)_(nop|oracle)$", head)
    return match.group(1) if match else None


def _infer_pass(rel: str) -> str | None:
    match = re.search(r"_(nop|oracle)(/|$)", rel)
    return match.group(1) if match else None


def list_log_files(task_id: str | None = None, kind: str | None = None, query: str | None = None, limit: int = 400) -> list[dict[str, Any]]:
    if not LOGS.is_dir():
        return []
    needle = (query or "").lower()
    entries: list[dict[str, Any]] = []
    for path in LOGS.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(LOGS).as_posix()
        inferred_task = _infer_task(rel)
        inferred_pass = _infer_pass(rel)
        if task_id and inferred_task != task_id:
            continue
        if kind and inferred_pass != kind:
            continue
        if needle and needle not in rel.lower():
            continue
        stat = path.stat()
        entries.append(
            {
                "path": rel,
                "task_id": inferred_task,
                "pass": inferred_pass,
                "size": stat.st_size,
                "modified": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
                "text": path.suffix.lower() in _TEXT_SUFFIXES or path.name in {"Dockerfile"},
            }
        )
    entries.sort(key=lambda item: item["modified"], reverse=True)
    return entries[:limit]


def read_log(rel_path: str) -> dict[str, Any]:
    target = safe_join(LOGS, rel_path)
    if target.is_dir():
        return {
            "path": rel_path,
            "kind": "directory",
            "children": [
                {"name": child.name, "kind": "dir" if child.is_dir() else "file", "size": child.stat().st_size}
                for child in sorted(target.iterdir())
            ][:300],
        }
    if not target.is_file():
        raise FileNotFoundError(rel_path)
    stat = target.stat()
    payload: dict[str, Any] = {
        "path": rel_path,
        "size": stat.st_size,
        "modified": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
    }
    if stat.st_size > MAX_TEXT_BYTES:
        payload.update({"kind": "binary", "truncated": True, "content": None})
        return payload
    try:
        payload.update({"kind": "text", "content": target.read_text(encoding="utf-8", errors="replace")})
    except OSError as exc:
        payload.update({"kind": "binary", "content": None, "error": str(exc)})
    return payload


# --------------------------------------------------------------------------- #
# aggregate overview
# --------------------------------------------------------------------------- #
def overview() -> dict[str, Any]:
    tasks = list_tasks()
    tele = telemetry()
    div = diversity()
    mut = mutations()
    f2p_total = sum(t["f2p"]["count"] for t in tasks)
    mutant_total = sum((t["mutation"]["total"] or 0) for t in tasks)
    mutant_killed = sum((t["mutation"]["killed"] or 0) for t in tasks)
    durations = [t["duration_sec"] for t in tasks if isinstance(t.get("duration_sec"), (int, float))]
    leaks = sum(
        len((t.get("audit") or {}).get("leaked_private_symbols") or [])
        + len((t.get("audit") or {}).get("security_flags") or [])
        for t in tasks
    )
    scorecard = []
    for t in tasks:
        scorecard.append(
            {
                "task_id": t["task_id"],
                "subsystem": t["subsystem"],
                "base_commit": t["base_commit"],
                "base_commit_short": (t["base_commit"] or "")[:7],
                "lint": t["lint"]["passed"],
                "lint_exit": t["lint"]["exit_code"],
                "nop": t["nop"]["reward"],
                "oracle": t["oracle"]["reward"],
                "f2p": t["f2p"]["count"],
                "p2p": t["p2p_total"],
                "retries": t["retries_used"],
                "mutation_killed": t["mutation"]["killed"],
                "mutation_total": t["mutation"]["total"],
                "certified": t["certified"],
            }
        )
    return {
        "generated_at": tele.get("generated_at_utc"),
        "repository": tele.get("repository", TARGET_REPOSITORY),
        "ref": tele.get("ref", TARGET_REF),
        "base_commit": tele.get("base_commit", BASE_COMMIT),
        "baseline_p2p_count": tele.get("baseline_p2p_count"),
        "llm": tele.get("llm", {}),
        "metrics": tele.get("metrics", {}),
        "kpis": {
            "tasks": {"value": len(tasks), "total": len(tasks), "certified": sum(1 for t in tasks if t["certified"])},
            "lint": {"passed": sum(1 for t in tasks if t["lint"]["passed"]), "total": len(tasks)},
            "nop": {
                "passed": sum(1 for t in tasks if t["nop"]["reward"] == 0.0),
                "total": len(tasks),
                "value": 0.0,
            },
            "oracle": {
                "passed": sum(1 for t in tasks if t["oracle"]["reward"] == 1.0),
                "total": len(tasks),
                "value": 1.0,
            },
            "f2p_total": f2p_total,
            "p2p_per_task": tele.get("baseline_p2p_count"),
            "mutants": {"killed": mutant_killed, "total": mutant_total},
            "leaks": leaks,
            "canaries": sum(1 for t in tasks if t.get("canary_guid")),
            "avg_task_seconds": round(sum(durations) / len(durations), 1) if durations else None,
        },
        "scorecard": scorecard,
        "telemetry_summary": {
            "first_pass_yield": (tele.get("metrics") or {}).get("first_pass_yield"),
            "final_pass_rate": (tele.get("metrics") or {}).get("final_pass_rate"),
            "total_repair_retries": (tele.get("metrics") or {}).get("total_repair_retries"),
            "total_duration_sec": (tele.get("metrics") or {}).get("total_duration_sec"),
            "mutation_kill_rate": (tele.get("metrics") or {}).get("mutation_kill_rate"),
            "llm_calls": (tele.get("llm") or {}).get("total_calls"),
            "active_provider": (tele.get("llm") or {}).get("active_provider"),
            "active_model": (tele.get("llm") or {}).get("active_model"),
            "avg_task_seconds": round(sum(durations) / len(durations), 1) if durations else None,
        },
        "diversity": {
            "total_tasks": div.get("total_tasks"),
            "unique_subsystems": div.get("unique_subsystems"),
            "all_upstream_absent": div.get("all_upstream_absent"),
            "pairwise": div.get("pairwise_diversity", []),
        },
        "mutation_totals": {
            "killed": sum(entry.get("killed_mutants", 0) for entry in mut.get("tasks", [])),
            "total": sum(entry.get("total_mutants", 0) for entry in mut.get("tasks", [])),
            "tasks": len(mut.get("tasks", [])),
        },
    }


# --------------------------------------------------------------------------- #
# diversity / AST map
# --------------------------------------------------------------------------- #
def diversity_payload() -> dict[str, Any]:
    payload = dict(diversity())
    click_src = ROOT / ".workspace" / "click" / "src" / "click"
    modules: list[dict[str, Any]] = []
    if click_src.is_dir():
        for path in sorted(click_src.glob("*.py")):
            rel = f"src/click/{path.name}"
            owners = [
                entry["task_id"]
                for entry in payload.get("tasks", [])
                if rel in (entry.get("target_files") or [])
            ]
            modules.append(
                {
                    "module": rel,
                    "name": path.stem,
                    "lines": sum(1 for _ in path.open("r", encoding="utf-8", errors="replace")),
                    "tasks": owners,
                }
            )
    payload["ast_modules"] = modules
    payload["ast_available"] = bool(modules)
    payload["module_count"] = len(modules)
    return payload


def evidence_index() -> list[dict[str, Any]]:
    items = []
    for name in ("telemetry.json", "mutation_report.json", "diversity_matrix.json", "validation_report.md"):
        path = EVIDENCE / name
        if path.is_file():
            items.append(
                {
                    "name": name,
                    "path": f"evidence/{name}",
                    "size": path.stat().st_size,
                    "modified": datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat(),
                }
            )
    return items
