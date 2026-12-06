"""Stage 5: Harbor v0.25.x Validation Engine + Bounded Self-Healing Repair Loop."""

from __future__ import annotations

import ast
import json
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from factory.adapters.base import RepoAdapter
from factory.config import LLMClient, resolve_harbor_bin, write_lf_text
from factory.packager import package_task, run_harbor_lint
from factory.planner import FeatureBlueprint
from factory.spec_auditor import audit_task_artifacts, sanitize_instruction_if_needed
from factory.synthesizer import (
    SynthesizedArtifacts,
    _apply_edits_in_worktree,
    _create_worktree,
    _extract_relevant_context,
    _extract_test_node_ids,
    _remove_worktree,
)


@dataclass
class AttemptTelemetry:
    attempt: int
    lint_passed: bool
    nop_reward: float | None
    oracle_reward: float | None
    duration_sec: float
    failure_stage: str | None = None
    failure_excerpt: str = ""
    repair_summary: str = ""


@dataclass
class ValidationOutcome:
    task_id: str
    passed: bool
    lint_passed: bool
    nop_reward: float | None
    oracle_reward: float | None
    retries_used: int
    attempts: list[AttemptTelemetry] = field(default_factory=list)
    artifacts: SynthesizedArtifacts | None = None


def _parse_harbor_reward(job_dir: Path) -> tuple[float | None, str]:
    """Extract reward and diagnostic logs from a Harbor run output directory."""
    if not job_dir.exists():
        return None, "Harbor job output directory does not exist."

    reward: float | None = None
    logs: list[str] = []

    # Locate reward.txt anywhere under job_dir (Harbor writes <job>/<trial>/verifier/reward.txt)
    for reward_file in sorted(job_dir.rglob("reward.txt")):
        raw = reward_file.read_text(encoding="utf-8", errors="replace").strip()
        try:
            reward = float(raw)
        except ValueError:
            reward = None
        break

    # Fallback: check result.json if reward.txt wasn't found
    if reward is None:
        for res_file in sorted(job_dir.rglob("result.json")):
            try:
                data = json.loads(res_file.read_text(encoding="utf-8", errors="replace"))
            except Exception:
                continue
            vr = data.get("verifier_result") or {}
            rewards = vr.get("rewards") or {}
            if "reward" in rewards and rewards["reward"] is not None:
                reward = float(rewards["reward"])
                break
            if data.get("exception_info"):
                logs.append(f"exception_info: {json.dumps(data['exception_info'])[:1200]}")

    for log_name in ("trial.log", "command-0/stdout.txt", "test-stderr.txt", "test-stdout.txt"):
        for lf in sorted(job_dir.rglob(log_name)):
            txt = lf.read_text(encoding="utf-8", errors="replace").strip()
            if txt:
                if log_name == "test-stdout.txt" and "[grade.py] f2p" in txt:
                    f2p_part = txt[txt.index("[grade.py] f2p") :]
                    p2p_head = txt[: txt.index("[grade.py] f2p")]
                    p2p_tail = p2p_head[-1200:] if "FAILED" in p2p_head else p2p_head[-200:]
                    logs.append(f"--- {lf.name} ---\n{p2p_tail}\n{f2p_part[-4500:]}")
                elif log_name == "trial.log":
                    logs.append(f"--- {lf.name} ---\n{txt[-600:]}")
                else:
                    logs.append(f"--- {lf.name} ---\n{txt[-2000:]}")

    return reward, "\n".join(logs)


def _run_harbor_agent(
    task_dir: Path,
    agent: str,
    out_dir: Path,
    log_file: Path,
) -> tuple[int, float | None, str]:
    """Run `harbor run -p <task_dir> -a <agent> -k 1 -o <out_dir> --no-delete -y`."""
    harbor_bin = resolve_harbor_bin()
    if out_dir.exists():
        shutil.rmtree(out_dir, ignore_errors=True)
    out_dir.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        harbor_bin,
        "run",
        "-p",
        str(task_dir),
        "-a",
        agent,
        "-k",
        "1",
        "-o",
        str(out_dir),
        "--no-delete",
        "-y",
    ]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=900,
    )
    cli_log = "\n".join(
        [
            f"CMD: {' '.join(cmd)}",
            f"EXIT: {proc.returncode}",
            "--- STDOUT ---",
            proc.stdout,
            "--- STDERR ---",
            proc.stderr,
        ]
    )
    write_lf_text(log_file, cli_log)

    reward, trial_logs = _parse_harbor_reward(out_dir)
    diag = "\n".join(part for part in (trial_logs, proc.stdout[-1500:], proc.stderr[-1500:]) if part)
    return proc.returncode, reward, diag


def _repair_artifacts(
    llm: LLMClient,
    repo_dir: Path,
    worktrees_root: Path,
    base_commit: str,
    bp: FeatureBlueprint,
    artifacts: SynthesizedArtifacts,
    failure_stage: str,
    traceback_excerpt: str,
) -> tuple[SynthesizedArtifacts, str]:
    """Invoke LLM to diagnose and repair patch or tests from Harbor failure tracebacks."""
    context_snippets = _extract_relevant_context(repo_dir, bp)
    nop_hint = ""
    if failure_stage == "harbor_nop":
        nop_hint = (
            "\nCRITICAL NOP FAILURE GUIDANCE:\n"
            "During the unmodified baseline (`nop`) run, one or more tests in `fail_to_pass` PASSED on unmodified Click 8.5.1! "
            "Check the `PASSED` lines under `[grade.py] f2p` in the traceback above. "
            "Remove or strengthen those passing tests in `test_code` so that EVERY test in `tests/{artifacts.test_filename}` "
            "requires the new feature and FAILS on unmodified Click 8.5.1 (`nop == 0.0`).\n"
        )
    prompt = f"""A Harbor v0.25.x validation check FAILED for task `{bp.task_id}`.
Failure Stage: {failure_stage}
{nop_hint}
Traceback / Diagnostics:
{traceback_excerpt[-5500:]}

Current `instruction.md`:
{artifacts.instruction_md}

Current `solution/fix.patch`:
{artifacts.fix_patch}

Current `tests/{artifacts.test_filename}`:
{artifacts.test_code}

Click 8.5.1 Reference Source Context:
{context_snippets}

Diagnose the root cause and fix it:
- Remember Click's pyproject.toml enforces `filterwarnings = ["error"]` — ZERO warnings allowed.
- CLICK GOTCHA: In `Command.parse_args`, `_` is shadowed by `_, args = param.handle_parse_result(...)`; never call `_("...")` after that loop!
- CLICK TESTING NOTE: `CliRunner().invoke(cmd)` returns `result.return_value == None` unless `standalone_mode=False` is passed!
- Ensure `nop` baseline (unmodified Click 8.5.1) passes ALL existing regression tests AND fails ALL feature tests in `test_code` (reward == 0.0).
- Ensure `oracle` (after `fix.patch` applied) passes ALL existing regression tests AND ALL feature tests (reward == 1.0).
- If `tests/{artifacts.test_filename}` has an error, wrong expectation, or passes on unmodified baseline, fix `test_code`.
- If `solution/fix.patch` needs changes, provide updated `edits` (search-and-replace against the **CURRENT patched files**, i.e., Click 8.5.1 WITH `solution/fix.patch` already applied!) or leave `edits` empty if only `test_code` needs repair.

Return ONLY a valid JSON object:
{{
  "diagnosis": "short 1-2 sentence explanation of the root cause and fix",
  "edits": [{{"file": "src/click/...", "search": "...", "replace": "..."}}],
  "test_code": "<full updated pytest file or empty string if unchanged>"
}}
"""
    try:
        data = llm.generate_json(
            prompt,
            system="You are an expert Python/Click debugging engineer repairing Harbor benchmark tasks.",
            stage="repair",
            task_id=bp.task_id,
            temperature=0.1,
        )
    except (ValueError, RuntimeError) as exc:
        return artifacts, f"Repair LLM call failed: {exc}"
    diagnosis = str(data.get("diagnosis", "Automated repair applied")).strip()
    new_edits = data.get("edits") or []
    new_test_code = str(data.get("test_code", "")).replace("\r\n", "\n").strip()

    updated_patch = artifacts.fix_patch
    if isinstance(new_edits, list) and new_edits:
        worktree_dir = worktrees_root / f"{bp.task_id}_repair"
        _create_worktree(repo_dir, worktree_dir, base_commit)
        try:
            # Apply the existing fix.patch first so edits match the CURRENT patched files
            if artifacts.fix_patch.strip():
                subprocess.run(
                    ["git", "apply", "--whitespace=nowarn", "-"],
                    cwd=worktree_dir,
                    input=artifacts.fix_patch,
                    text=True,
                    capture_output=True,
                    check=True,
                )
            edit_errors = _apply_edits_in_worktree(worktree_dir, new_edits)
            if not edit_errors:
                diff_res = subprocess.run(
                    ["git", "diff", "--no-color"],
                    cwd=worktree_dir,
                    capture_output=True,
                    text=True,
                    check=True,
                )
                if diff_res.stdout.strip():
                    updated_patch = diff_res.stdout.replace("\r\n", "\n")
            else:
                diagnosis += f" (edit apply note: {'; '.join(edit_errors)})"
        finally:
            _remove_worktree(repo_dir, worktree_dir)

    updated_test_code = artifacts.test_code
    updated_f2p = artifacts.fail_to_pass_nodes
    if new_test_code:
        try:
            nodes = _extract_test_node_ids(new_test_code + "\n", artifacts.test_filename)
            if len(nodes) >= 6:
                updated_test_code = new_test_code + "\n"
                updated_f2p = nodes
        except SyntaxError as exc:
            diagnosis += f" (ignored invalid repaired test_code: {exc})"

    # Re-run spec auditor and sanitize instruction if needed
    audit = audit_task_artifacts(bp, artifacts.instruction_md, updated_patch, updated_test_code, artifacts.canary_guid)
    updated_instr = artifacts.instruction_md
    if not audit.passed and (audit.leaked_private_symbols or audit.diff_artifacts_found):
        updated_instr = sanitize_instruction_if_needed(llm, bp, artifacts.instruction_md, audit)

    repaired = SynthesizedArtifacts(
        task_id=artifacts.task_id,
        canary_guid=artifacts.canary_guid,
        instruction_md=updated_instr,
        fix_patch=updated_patch,
        test_filename=artifacts.test_filename,
        test_code=updated_test_code,
        fail_to_pass_nodes=updated_f2p,
    )
    return repaired, diagnosis


def validate_and_heal_task(
    *,
    llm: LLMClient,
    adapter: RepoAdapter,
    repo_dir: Path,
    worktrees_root: Path,
    out_dir: Path,
    evidence_dir: Path,
    bp: FeatureBlueprint,
    artifacts: SynthesizedArtifacts,
    repo_url: str,
    base_commit: str,
    pass_to_pass_nodes: list[str],
    max_retries: int = 3,
) -> ValidationOutcome:
    """Run harbor lint + nop + oracle with bounded self-healing repair loop."""
    logs_dir = evidence_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    current = artifacts
    attempts: list[AttemptTelemetry] = []

    for attempt in range(1, max_retries + 2):  # 1 initial + up to max_retries repairs
        t0 = time.monotonic()
        task_dir = package_task(
            out_dir=out_dir,
            adapter=adapter,
            bp=bp,
            artifacts=current,
            repo_url=repo_url,
            base_commit=base_commit,
            pass_to_pass_nodes=pass_to_pass_nodes,
        )

        # Gate 1: harbor lint
        lint_res = run_harbor_lint(task_dir)
        write_lf_text(logs_dir / f"{bp.task_id}_lint.log", lint_res.output + "\n")
        if not lint_res.passed:
            dur = round(time.monotonic() - t0, 2)
            rec = AttemptTelemetry(
                attempt=attempt,
                lint_passed=False,
                nop_reward=None,
                oracle_reward=None,
                duration_sec=dur,
                failure_stage="harbor_lint",
                failure_excerpt=lint_res.output[:1500],
            )
            attempts.append(rec)
            if attempt <= max_retries:
                current, diag = _repair_artifacts(
                    llm, repo_dir, worktrees_root, base_commit, bp, current, "harbor_lint", lint_res.output
                )
                rec.repair_summary = diag
                continue
            return ValidationOutcome(
                task_id=bp.task_id,
                passed=False,
                lint_passed=False,
                nop_reward=None,
                oracle_reward=None,
                retries_used=attempt - 1,
                attempts=attempts,
                artifacts=current,
            )

        # Gate 2: harbor run -a nop
        nop_out = logs_dir / f"{bp.task_id}_nop"
        nop_rc, nop_reward, nop_diag = _run_harbor_agent(
            task_dir, "nop", nop_out, logs_dir / f"{bp.task_id}_nop_cli.log"
        )
        if nop_reward != 0.0:
            dur = round(time.monotonic() - t0, 2)
            rec = AttemptTelemetry(
                attempt=attempt,
                lint_passed=True,
                nop_reward=nop_reward,
                oracle_reward=None,
                duration_sec=dur,
                failure_stage="harbor_nop",
                failure_excerpt=f"Expected nop reward 0.0, got {nop_reward!r} (rc={nop_rc}).\n{nop_diag[-4000:]}",
            )
            attempts.append(rec)
            if attempt <= max_retries:
                current, diag = _repair_artifacts(
                    llm, repo_dir, worktrees_root, base_commit, bp, current, "harbor_nop", rec.failure_excerpt
                )
                rec.repair_summary = diag
                continue
            return ValidationOutcome(
                task_id=bp.task_id,
                passed=False,
                lint_passed=True,
                nop_reward=nop_reward,
                oracle_reward=None,
                retries_used=attempt - 1,
                attempts=attempts,
                artifacts=current,
            )

        # Gate 3: harbor run -a oracle
        oracle_out = logs_dir / f"{bp.task_id}_oracle"
        orc_rc, oracle_reward, orc_diag = _run_harbor_agent(
            task_dir, "oracle", oracle_out, logs_dir / f"{bp.task_id}_oracle_cli.log"
        )
        dur = round(time.monotonic() - t0, 2)
        if oracle_reward != 1.0:
            rec = AttemptTelemetry(
                attempt=attempt,
                lint_passed=True,
                nop_reward=nop_reward,
                oracle_reward=oracle_reward,
                duration_sec=dur,
                failure_stage="harbor_oracle",
                failure_excerpt=f"Expected oracle reward 1.0, got {oracle_reward!r} (rc={orc_rc}).\n{orc_diag[-4500:]}",
            )
            attempts.append(rec)
            if attempt <= max_retries:
                current, diag = _repair_artifacts(
                    llm, repo_dir, worktrees_root, base_commit, bp, current, "harbor_oracle", rec.failure_excerpt
                )
                rec.repair_summary = diag
                continue
            return ValidationOutcome(
                task_id=bp.task_id,
                passed=False,
                lint_passed=True,
                nop_reward=nop_reward,
                oracle_reward=oracle_reward,
                retries_used=attempt - 1,
                attempts=attempts,
                artifacts=current,
            )

        # Success!
        attempts.append(
            AttemptTelemetry(
                attempt=attempt,
                lint_passed=True,
                nop_reward=nop_reward,
                oracle_reward=oracle_reward,
                duration_sec=dur,
            )
        )
        return ValidationOutcome(
            task_id=bp.task_id,
            passed=True,
            lint_passed=True,
            nop_reward=nop_reward,
            oracle_reward=oracle_reward,
            retries_used=attempt - 1,
            attempts=attempts,
            artifacts=current,
        )

    return ValidationOutcome(
        task_id=bp.task_id,
        passed=False,
        lint_passed=False,
        nop_reward=None,
        oracle_reward=None,
        retries_used=max_retries,
        attempts=attempts,
        artifacts=current,
    )
