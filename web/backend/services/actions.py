"""Command construction and result parsing for every live action."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

from factory.config import resolve_harbor_bin
from factory.planner import CLICK_SUBSYSTEM_BLUEPRINTS
from factory.spec_auditor import audit_task_artifacts

from ..config import (
    ALLOWED_AGENTS,
    ALLOWED_PROVIDERS,
    EVIDENCE,
    GENERATED_TASKS,
    LOGS,
    ROOT,
    RUNTIME,
    TARGET_REF,
    TARGET_REPOSITORY,
    task_dir,
    validate_task_id,
)
from . import task_reader

ADAPTER_CHOICES = {
    "https://github.com/pallets/click": {"slug": "pallets/click", "live": True},
    "https://github.com/colinhacks/zod": {"slug": "colinhacks/zod", "live": False},
    "https://github.com/open-source-parsers/jsoncpp": {"slug": "open-source-parsers/jsoncpp", "live": False},
}

SUBSYSTEM_IDS = [bp.task_id for bp in CLICK_SUBSYSTEM_BLUEPRINTS]


def harbor_path() -> str:
    return resolve_harbor_bin()


def _job_out_dir(job_id: str, kind: str) -> Path:
    path = RUNTIME / kind / job_id
    path.mkdir(parents=True, exist_ok=True)
    return path


# --------------------------------------------------------------------------- #
# result parsers (run in the worker thread after the process exits)
# --------------------------------------------------------------------------- #
def parse_harbor_job(job: dict[str, Any]) -> dict[str, Any]:
    out_dir = Path(job["meta"].get("output_dir", ""))
    result: dict[str, Any] = {"output_dir": str(out_dir) if out_dir else None}
    if not out_dir or not out_dir.exists():
        return result
    reward_files = sorted(out_dir.rglob("reward.txt"))
    if reward_files:
        reward_path = reward_files[-1]
        text = reward_path.read_text(encoding="utf-8", errors="replace").strip()
        try:
            result["reward"] = float(text)
        except ValueError:
            result["reward"] = None
        result["reward_txt"] = text
        result["reward_path"] = str(reward_path)
    summary = None
    log_dir = None
    for candidate in sorted(out_dir.rglob("test-stdout.txt")):
        match = re.search(r"\[grade\.py\] SUMMARY: (\{.*\})", candidate.read_text(encoding="utf-8", errors="replace"))
        if match:
            try:
                summary = json.loads(match.group(1))
                log_dir = candidate.parent
                break
            except json.JSONDecodeError:
                continue
    result["summary"] = summary
    result["verifier_dir"] = str(log_dir) if log_dir else None

    # Copy the raw verifier outputs into evidence only when the job targets a real
    # task package, so the dashboard timeline can reference them afterwards.
    task_id = job["meta"].get("task_id")
    agent = job["meta"].get("agent")
    if task_id and agent and summary is not None:
        dest = LOGS / f"web_{task_id}_{agent}"
        try:
            import shutil

            if dest.exists():
                shutil.rmtree(dest)
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copytree(out_dir, dest / "run", dirs_exist_ok=True)
            result["evidence_copy"] = str(dest.relative_to(ROOT))
        except OSError:
            pass
    task_reader.invalidate()
    return result


def parse_factory_job(job: dict[str, Any]) -> dict[str, Any]:
    out_dir = Path(job["meta"].get("output_dir", ""))
    generated = sorted(p.name for p in out_dir.iterdir() if p.is_dir()) if out_dir.is_dir() else []
    task_reader.invalidate()
    return {
        "output_dir": str(out_dir),
        "generated_tasks": generated,
        "count": len(generated),
        "note": "Scratch run: certified packages in generated_tasks/ were not modified.",
    }


def parse_mutation_job(job: dict[str, Any]) -> dict[str, Any]:
    summary = None
    for line in reversed(job["lines"]):
        match = re.search(r"\[mutation\] SUMMARY: (\{.*\})", line["text"])
        if match:
            try:
                summary = json.loads(match.group(1))
                break
            except json.JSONDecodeError:
                continue
    task_reader.invalidate()
    return {"summary": summary}


# --------------------------------------------------------------------------- #
# command builders
# --------------------------------------------------------------------------- #
def ensure_agent(agent: str) -> str:
    if agent not in ALLOWED_AGENTS:
        raise ValueError(f"agent must be one of {sorted(ALLOWED_AGENTS)}")
    return agent


def ensure_provider(provider: str) -> str:
    if provider not in ALLOWED_PROVIDERS:
        raise ValueError(f"provider must be one of {sorted(ALLOWED_PROVIDERS)}")
    return provider


def harbor_lint_command(task_id: str) -> list[str]:
    directory = task_dir(task_id)
    return [harbor_path(), "lint", str(directory)]


def harbor_run_command(task_id: str, agent: str, output_dir: Path) -> list[str]:
    directory = task_dir(task_id)
    ensure_agent(agent)
    return [
        harbor_path(),
        "run",
        "-p",
        str(directory),
        "-a",
        agent,
        "-k",
        "1",
        "-o",
        str(output_dir),
        "--no-delete",
        "-y",
    ]


def factory_command(
    *,
    task_ids: list[str],
    provider: str,
    include_mutation: bool,
    output_dir: Path,
    repo: str = TARGET_REPOSITORY,
    ref: str = TARGET_REF,
) -> list[str]:
    if repo not in ADAPTER_CHOICES:
        raise ValueError(f"Unsupported repository: {repo}")
    if not ADAPTER_CHOICES[repo]["live"]:
        raise ValueError(
            "This adapter is a documented scaffold. Live synthesis is implemented for pallets/click; "
            "inspect the scaffold source in the Adapters panel instead."
        )
    ensure_provider(provider)
    command = [
        sys.executable,
        "factory.py",
        "--repo",
        repo,
        "--ref",
        ref,
        "--count",
        str(max(1, min(len(SUBSYSTEM_IDS), len(task_ids) or 5))),
        "--out",
        str(output_dir),
        "--provider",
        provider,
    ]
    if task_ids:
        command.extend(["--tasks", ",".join(task_ids)])
    if not include_mutation:
        command.append("--skip-mutation")
    return command


def mutation_command(task_id: str, image_tag: str) -> list[str]:
    validate_task_id(task_id)
    task_dir(task_id)
    return [
        sys.executable,
        "-m",
        "web.backend.services.mutation_runner",
        task_id,
        "--image-tag",
        image_tag,
    ]


# --------------------------------------------------------------------------- #
# synchronous blind-spec audit
# --------------------------------------------------------------------------- #
def _lf_status(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"present": False}
    raw = path.read_bytes()
    crlf = raw.count(b"\r\n")
    lone_cr = raw.count(b"\r") - crlf
    return {
        "present": True,
        "crlf": crlf,
        "lone_cr": lone_cr,
        "lf_only": crlf == 0 and lone_cr == 0,
        "final_newline": raw.endswith(b"\n"),
    }


def _warning_lines(task_id: str) -> int:
    base = LOGS / f"{task_id}_oracle"
    count = 0
    if not base.is_dir():
        return 0
    for path in base.rglob("test-stdout.txt"):
        text = path.read_text(encoding="utf-8", errors="replace")
        count += len(re.findall(r"(?i)(warnings summary|pytestwarning|: warning:)", text))
    return count


def spec_audit(task_ids: list[str] | None = None) -> dict[str, Any]:
    blueprints = {bp.task_id: bp for bp in CLICK_SUBSYSTEM_BLUEPRINTS}
    selected = task_ids or [tid for tid in task_reader._task_ids()]
    findings = []
    for tid in selected:
        validate_task_id(tid)
        directory = task_dir(tid)
        instruction = (directory / "instruction.md").read_text(encoding="utf-8")
        patch = (directory / "solution" / "fix.patch").read_text(encoding="utf-8")
        feature = next(iter(sorted((directory / "tests").glob("test_feature_*.py"))), None)
        test_code = feature.read_text(encoding="utf-8") if feature else ""
        blueprint = blueprints.get(tid)
        canary_match = re.search(r"harbor-canary-[0-9a-fA-F-]{36}", instruction)
        canary = canary_match.group(0) if canary_match else ""
        report = audit_task_artifacts(blueprint, instruction, patch, test_code, canary) if blueprint else None
        files = {
            "solution/solve.sh": directory / "solution" / "solve.sh",
            "tests/test.sh": directory / "tests" / "test.sh",
            "tests/grade.py": directory / "tests" / "grade.py",
            "solution/fix.patch": directory / "solution" / "fix.patch",
            "environment/Dockerfile": directory / "environment" / "Dockerfile",
            "task.toml": directory / "task.toml",
        }
        lf = {name: _lf_status(path) for name, path in files.items()}
        findings.append(
            {
                "task_id": tid,
                "passed": bool(report.passed) if report else False,
                "canary_present": bool(report.canary_present) if report else bool(canary),
                "canary_guid": canary or None,
                "leaked_private_symbols": report.leaked_private_symbols if report else [],
                "diff_artifacts_found": report.diff_artifacts_found if report else [],
                "security_flags": report.security_flags if report else [],
                "test_count": report.test_count if report else 0,
                "unmapped_tests": report.unmapped_tests if report else [],
                "lf_files": lf,
                "lf_compliant": all(item.get("lf_only", True) for item in lf.values()),
                "oracle_warning_lines": _warning_lines(tid),
            }
        )

    pyproject = ROOT / ".workspace" / "click" / "pyproject.toml"
    filterwarnings = None
    if pyproject.is_file():
        for line in pyproject.read_text(encoding="utf-8", errors="replace").splitlines():
            if "filterwarnings" in line or '"error"' in line and "warning" in line.lower():
                filterwarnings = line.strip()
                break

    return {
        "generated_at": task_reader.datetime.now(task_reader.timezone.utc).isoformat(),
        "tasks": findings,
        "summary": {
            "tasks_checked": len(findings),
            "passed": sum(1 for item in findings if item["passed"]),
            "leaked_identifiers": sum(len(item["leaked_private_symbols"]) for item in findings),
            "diff_artifacts": sum(len(item["diff_artifacts_found"]) for item in findings),
            "security_flags": sum(len(item["security_flags"]) for item in findings),
            "lf_compliant": sum(1 for item in findings if item["lf_compliant"]),
            "oracle_warning_lines": sum(item["oracle_warning_lines"] for item in findings),
        },
        "upstream": {
            "pyproject_filterwarnings": filterwarnings,
            "note": "Click enables filterwarnings = ['error'], so any emitted warning fails the feature tests.",
        },
    }
