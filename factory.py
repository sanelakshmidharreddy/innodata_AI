"""Single-command CLI entrypoint for Innodata AI Hackathon Track 1 Coding Task Factory."""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from factory.adapters import get_adapter
from factory.analyzer import analyze_repository
from factory.config import FactoryConfig, LLMClient, resolve_harbor_bin, write_lf_text
from factory.mutator import MutationReport, run_closed_loop_mutation_hardening
from factory.packager import generate_dataset_manifest
from factory.planner import plan_tasks
from factory.spec_auditor import audit_task_artifacts, sanitize_instruction_if_needed
from factory.synthesizer import synthesize_task
from factory.validator import ValidationOutcome, validate_and_heal_task


def _render_validation_report(
    telemetry: dict[str, Any],
    mutation_reports: list[dict[str, Any]],
) -> str:
    lines = [
        "# Validation Evidence & Judge Audit Report",
        "",
        f"- **Generated At (UTC)**: `{telemetry['generated_at_utc']}`",
        f"- **Repository**: `{telemetry['repository']}` @ `{telemetry['ref']}`",
        f"- **Base Commit (40-char SHA)**: `{telemetry['base_commit']}`",
        f"- **LLM Provider / Model**: `{telemetry['llm']['active_provider']}` / `{telemetry['llm']['active_model']}`",
        f"- **Baseline P2P Regression Tests**: `{telemetry['baseline_p2p_count']}`",
        "",
        "## Task Matrix Scorecard",
        "",
        "| Task ID | Subsystem | `harbor lint` | `nop` Reward | `oracle` Reward | F2P | P2P | Repair Retries | Mutation Kill Rate |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    mut_by_id = {m["task_id"]: m for m in mutation_reports}
    for t in telemetry["tasks"]:
        mut = mut_by_id.get(t["task_id"])
        kill_str = (
            f"{mut['killed_mutants']}/{mut['total_mutants']} ({int(mut['final_kill_rate']*100)}%)"
            if mut
            else "skipped"
        )
        lint_str = "PASS" if t["lint_passed"] else "FAIL"
        lines.append(
            f"| `{t['task_id']}` | {t['subsystem']} | {lint_str} | "
            f"`{t['nop_reward']}` | `{t['oracle_reward']}` | "
            f"{t['f2p_count']} | {t['p2p_count']} | {t['retries_used']} | {kill_str} |"
        )
    lines.append("")
    lines.extend(
        [
            "## Summary Metrics",
            "",
            f"- **First-Pass Yield**: {telemetry['metrics']['first_pass_yield']}",
            f"- **Final Pass Rate**: {telemetry['metrics']['final_pass_rate']}",
            f"- **Total Repair Retries**: {telemetry['metrics']['total_repair_retries']}",
            f"- **Total Pipeline Runtime**: {telemetry['metrics']['total_duration_sec']}s",
            "",
        ]
    )
    return "\n".join(lines)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Automated Harbor v0.25.x Coding Task Factory (Track 1)"
    )
    parser.add_argument(
        "--repo",
        default="https://github.com/pallets/click",
        help="GitHub repository URL (pallets/click, colinhacks/zod, open-source-parsers/jsoncpp).",
    )
    parser.add_argument("--ref", default="8.5.1", help="Git tag, branch, or commit SHA.")
    parser.add_argument("--count", type=int, default=5, help="Number of tasks to generate.")
    parser.add_argument("--out", default="./generated_tasks", help="Output tasks directory.")
    parser.add_argument(
        "--tasks",
        action="append",
        default=[],
        help="Optional task ID(s) to generate (comma-separated or repeatable).",
    )
    parser.add_argument(
        "--provider",
        default="auto",
        choices=["auto", "anthropic", "openai", "gemini", "claude-cli", "gemini-cli", "codex-cli"],
        help="LLM provider override.",
    )
    parser.add_argument("--model", default=None, help="Optional model name override.")
    parser.add_argument(
        "--max-retries",
        type=int,
        default=3,
        choices=[1, 2, 3, 4, 5],
        help="Bounded self-healing repair retries per task (default: 3).",
    )
    parser.add_argument(
        "--skip-mutation",
        action="store_true",
        help="Skip closed-loop mutation-guided test hardening (default: OFF).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    args = parse_args(argv)
    tasks_filter: list[str] = []
    for item in args.tasks:
        tasks_filter.extend(part.strip() for part in item.split(",") if part.strip())

    cfg = FactoryConfig(
        repo_url=args.repo,
        ref=args.ref,
        count=args.count,
        out_dir=Path(args.out),
        provider=args.provider,
        model=args.model,
        tasks_filter=tasks_filter,
        skip_mutation=args.skip_mutation,
        max_repair_retries=args.max_retries,
    )
    cfg.out_dir.mkdir(parents=True, exist_ok=True)
    cfg.evidence_dir.mkdir(parents=True, exist_ok=True)
    (cfg.evidence_dir / "logs").mkdir(parents=True, exist_ok=True)

    harbor_bin = resolve_harbor_bin()
    print(f"[factory] Harbor CLI: {harbor_bin}")
    llm = LLMClient(provider=cfg.provider, model=cfg.model, env_path=cfg.repo_root / ".env")
    print(f"[factory] Active LLM: {llm.active_provider} / {llm.active_model}")

    adapter = get_adapter(cfg.repo_url)
    t_start = time.monotonic()

    print(f"[factory] Stage 1: Analyzing {cfg.repo_url} @ {cfg.ref}...")
    analysis = analyze_repository(adapter, cfg.repo_url, cfg.ref, cfg.workspace_dir)
    print(
        f"[factory]   base_commit={analysis.base_commit} | "
        f"modules={len(analysis.index.modules)} | baseline_p2p={len(analysis.baseline_tests)}"
    )

    print("[factory] Stage 2: Planning disjoint subsystems & checking upstream absence...")
    all_blueprints = plan_tasks(
        analysis.index,
        count=cfg.count,
        evidence_dir=cfg.evidence_dir,
    )
    if cfg.tasks_filter:
        wanted = {t.strip() for t in cfg.tasks_filter if t.strip()}
        blueprints = [bp for bp in all_blueprints if bp.task_id in wanted]
        missing = wanted - {bp.task_id for bp in blueprints}
        if missing:
            raise ValueError(f"Unknown task IDs in --tasks: {sorted(missing)}")
    else:
        blueprints = all_blueprints
    print(f"[factory]   planned {len(blueprints)} tasks: {[b.task_id for b in blueprints]}")

    worktrees_root = cfg.workspace_dir / "worktrees"
    task_telemetry: list[dict[str, Any]] = []
    mutation_reports_json: list[dict[str, Any]] = []
    certified_task_dirs: list[Path] = []

    for bp in blueprints:
        task_t0 = time.monotonic()
        print(f"\n[factory] === Processing {bp.task_id} ({bp.subsystem}) ===")

        print(f"[factory] Stage 3: Decoupled 2-pass synthesis for {bp.task_id}...")
        artifacts = synthesize_task(llm, analysis.repo_dir, worktrees_root, analysis.base_commit, bp)

        print(f"[factory] Stage 3.5: Zero-leakage audit & traceability check...")
        audit = audit_task_artifacts(
            bp, artifacts.instruction_md, artifacts.fix_patch, artifacts.test_code, artifacts.canary_guid
        )
        if audit.leaked_private_symbols or audit.diff_artifacts_found:
            print(f"[factory]   sanitizing leaked terms: {audit.leaked_private_symbols}")
            artifacts.instruction_md = sanitize_instruction_if_needed(
                llm, bp, artifacts.instruction_md, audit
            )
            audit = audit_task_artifacts(
                bp, artifacts.instruction_md, artifacts.fix_patch, artifacts.test_code, artifacts.canary_guid
            )

        print(f"[factory] Stage 4 & 5: Packaging & Harbor lint/nop/oracle validation...")
        outcome: ValidationOutcome = validate_and_heal_task(
            llm=llm,
            adapter=adapter,
            repo_dir=analysis.repo_dir,
            worktrees_root=worktrees_root,
            out_dir=cfg.out_dir,
            evidence_dir=cfg.evidence_dir,
            bp=bp,
            artifacts=artifacts,
            repo_url=cfg.repo_url,
            base_commit=analysis.base_commit,
            pass_to_pass_nodes=analysis.baseline_tests,
            max_retries=cfg.max_repair_retries,
        )
        print(
            f"[factory]   validation: passed={outcome.passed} lint={outcome.lint_passed} "
            f"nop={outcome.nop_reward} oracle={outcome.oracle_reward} retries={outcome.retries_used}"
        )

        mut_report: MutationReport | None = None
        if outcome.passed and not cfg.skip_mutation:
            print(f"[factory] Stage 6: Closed-loop AST mutation hardening in Docker...")
            mut_report, outcome = run_closed_loop_mutation_hardening(
                llm=llm,
                adapter=adapter,
                repo_dir=analysis.repo_dir,
                worktrees_root=worktrees_root,
                out_dir=cfg.out_dir,
                evidence_dir=cfg.evidence_dir,
                bp=bp,
                validation=outcome,
                repo_url=cfg.repo_url,
                base_commit=analysis.base_commit,
                pass_to_pass_nodes=analysis.baseline_tests,
                max_mutants=3,
                max_rounds=cfg.max_mutation_rounds,
            )
            mutation_reports_json.append(mut_report.to_dict())
            print(
                f"[factory]   mutation: {mut_report.killed_mutants}/{mut_report.total_mutants} killed "
                f"(initial={mut_report.initial_kill_rate*100:.0f}%, final={mut_report.final_kill_rate*100:.0f}%, "
                f"rounds={mut_report.hardening_rounds})"
            )

        if outcome.passed:
            certified_task_dirs.append(cfg.out_dir / bp.task_id)

        final_art = outcome.artifacts or artifacts
        task_telemetry.append(
            {
                "task_id": bp.task_id,
                "subsystem": bp.subsystem,
                "title": bp.title,
                "base_commit": analysis.base_commit,
                "canary_guid": final_art.canary_guid,
                "passed": outcome.passed,
                "lint_passed": outcome.lint_passed,
                "nop_reward": outcome.nop_reward,
                "oracle_reward": outcome.oracle_reward,
                "retries_used": outcome.retries_used,
                "first_pass_success": outcome.passed and outcome.retries_used == 0,
                "f2p_count": len(final_art.fail_to_pass_nodes),
                "p2p_count": len(analysis.baseline_tests),
                "duration_sec": round(time.monotonic() - task_t0, 2),
                "audit": {
                    "passed": audit.passed,
                    "canary_present": audit.canary_present,
                    "leaked_private_symbols": audit.leaked_private_symbols,
                    "security_flags": audit.security_flags,
                    "unmapped_tests": audit.unmapped_tests,
                },
                "attempts": [
                    {
                        "attempt": a.attempt,
                        "lint_passed": a.lint_passed,
                        "nop_reward": a.nop_reward,
                        "oracle_reward": a.oracle_reward,
                        "duration_sec": a.duration_sec,
                        "failure_stage": a.failure_stage,
                        "failure_excerpt": a.failure_excerpt,
                        "repair_summary": a.repair_summary,
                    }
                    for a in outcome.attempts
                ],
            }
        )

    # Emit dataset.toml for all certified task directories present under out_dir
    all_task_dirs = sorted(
        p for p in cfg.out_dir.iterdir()
        if p.is_dir() and (p / "task.toml").is_file()
    )
    if all_task_dirs:
        manifest = generate_dataset_manifest(
            cfg.out_dir, all_task_dirs, cfg.repo_url, analysis.base_commit
        )
        print(f"\n[factory] Wrote dataset manifest: {manifest}")

    # Merge with existing telemetry / mutation reports when running a --tasks subset
    order = {bp.task_id: idx for idx, bp in enumerate(all_blueprints)}
    if cfg.tasks_filter:
        tel_path = cfg.evidence_dir / "telemetry.json"
        if tel_path.is_file():
            try:
                prev_tel = json.loads(tel_path.read_text(encoding="utf-8"))
                by_id = {t["task_id"]: t for t in prev_tel.get("tasks", [])}
                for t in task_telemetry:
                    by_id[t["task_id"]] = t
                task_telemetry = sorted(by_id.values(), key=lambda t: order.get(t["task_id"], 999))
            except Exception:
                pass
        mut_path = cfg.evidence_dir / "mutation_report.json"
        if mut_path.is_file():
            try:
                prev_mut = json.loads(mut_path.read_text(encoding="utf-8"))
                m_by_id = {m["task_id"]: m for m in prev_mut.get("tasks", [])}
                for m in mutation_reports_json:
                    m_by_id[m["task_id"]] = m
                mutation_reports_json = sorted(m_by_id.values(), key=lambda m: order.get(m["task_id"], 999))
            except Exception:
                pass

    total_dur = round(time.monotonic() - t_start, 2)
    first_pass_ok = sum(1 for t in task_telemetry if t["first_pass_success"])
    final_ok = sum(1 for t in task_telemetry if t["passed"])
    n_tasks = len(task_telemetry)

    telemetry_payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "repository": cfg.repo_url,
        "ref": cfg.ref,
        "base_commit": analysis.base_commit,
        "harbor_bin": harbor_bin,
        "baseline_p2p_count": len(analysis.baseline_tests),
        "llm": llm.metadata(),
        "metrics": {
            "total_tasks": n_tasks,
            "first_pass_yield": f"{first_pass_ok}/{n_tasks} ({(first_pass_ok / n_tasks * 100) if n_tasks else 0:.1f}%)",
            "final_pass_rate": f"{final_ok}/{n_tasks} ({(final_ok / n_tasks * 100) if n_tasks else 0:.1f}%)",
            "total_repair_retries": sum(t["retries_used"] for t in task_telemetry),
            "total_duration_sec": total_dur,
        },
        "tasks": task_telemetry,
    }

    write_lf_text(cfg.evidence_dir / "telemetry.json", json.dumps(telemetry_payload, indent=2) + "\n")
    write_lf_text(
        cfg.evidence_dir / "mutation_report.json",
        json.dumps(
            {
                "repository": cfg.repo_url,
                "base_commit": analysis.base_commit,
                "tasks": mutation_reports_json,
            },
            indent=2,
        )
        + "\n",
    )
    write_lf_text(
        cfg.evidence_dir / "validation_report.md",
        _render_validation_report(telemetry_payload, mutation_reports_json),
    )

    print(f"[factory] Telemetry written to {cfg.evidence_dir / 'telemetry.json'}")
    return 0 if final_ok == n_tasks else 1


if __name__ == "__main__":
    raise SystemExit(main())
