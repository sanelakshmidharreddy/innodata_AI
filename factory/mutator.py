"""Stage 6: Closed-Loop Mutation-Guided Test Hardening inside Docker."""

from __future__ import annotations

import json
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from factory.adapters.base import Mutant, RepoAdapter
from factory.config import LLMClient, write_lf_text
from factory.planner import FeatureBlueprint
from factory.synthesizer import SynthesizedArtifacts, _extract_test_node_ids
from factory.validator import ValidationOutcome, validate_and_heal_task


@dataclass
class MutantResult:
    mutant_id: str
    file_path: str
    operator: str
    description: str
    diff_text: str
    killed: bool
    exit_code: int
    log_excerpt: str


@dataclass
class MutationReport:
    task_id: str
    initial_kill_rate: float
    final_kill_rate: float
    total_mutants: int
    killed_mutants: int
    hardening_rounds: int
    added_killing_tests: list[str] = field(default_factory=list)
    mutants: list[MutantResult] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "initial_kill_rate": self.initial_kill_rate,
            "final_kill_rate": self.final_kill_rate,
            "total_mutants": self.total_mutants,
            "killed_mutants": self.killed_mutants,
            "hardening_rounds": self.hardening_rounds,
            "added_killing_tests": self.added_killing_tests,
            "mutants": [
                {
                    "mutant_id": m.mutant_id,
                    "file_path": m.file_path,
                    "operator": m.operator,
                    "description": m.description,
                    "killed": m.killed,
                    "exit_code": m.exit_code,
                    "diff_text": m.diff_text,
                    "log_excerpt": m.log_excerpt,
                }
                for m in self.mutants
            ],
        }


def _build_task_docker_image(task_dir: Path, image_tag: str) -> None:
    proc = subprocess.run(
        ["docker", "build", "-t", image_tag, str(task_dir / "environment")],
        capture_output=True,
        text=True,
        timeout=600,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Docker build failed for mutation testing ({image_tag}):\n{proc.stderr[-1500:]}")


def _run_mutant_in_docker(
    image_tag: str,
    task_dir: Path,
    mutant: Mutant,
    test_filename: str,
) -> MutantResult:
    """Mount mutated file(s) and tests into Docker and run fail_to_pass pytest suite."""
    with tempfile.TemporaryDirectory(prefix="harbor_mut_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        # Write mutated source files into tmp/src_override matching relative paths
        mounts: list[str] = [
            "-v",
            f"{(task_dir / 'tests').resolve()}:/tests:ro",
        ]
        for rel_path, content in mutant.mutated_files.items():
            local_file = tmp_path / rel_path
            write_lf_text(local_file, content)
            mounts.extend(["-v", f"{local_file.resolve()}:/app/{rel_path}:ro"])

        cmd = [
            "docker",
            "run",
            "--rm",
            *mounts,
            image_tag,
            "pytest",
            "-q",
            "-p",
            "no:randomly",
            "-p",
            "no:cacheprovider",
            f"/tests/{test_filename}",
        ]
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=180,
        )
        output = "\n".join(p for p in (proc.stdout.strip(), proc.stderr.strip()) if p)
        # Killed iff pytest exits non-zero (at least one F2P test failed/errored on the mutant)
        killed = proc.returncode != 0
        return MutantResult(
            mutant_id=mutant.mutant_id,
            file_path=mutant.file_path,
            operator=mutant.operator,
            description=mutant.description,
            diff_text=mutant.diff_text,
            killed=killed,
            exit_code=proc.returncode,
            log_excerpt=output[-1200:],
        )


def _synthesize_killing_test(
    llm: LLMClient,
    bp: FeatureBlueprint,
    instruction_md: str,
    existing_test_code: str,
    surviving_mutants: list[MutantResult],
) -> str:
    """Feed surviving mutant diff(s) to LLM to synthesize targeted killing test function(s)."""
    mutant_blocks = "\n\n".join(
        f"Mutant {m.mutant_id} ({m.operator}: {m.description}):\n```diff\n{m.diff_text}\n```"
        for m in surviving_mutants
    )
    prompt = f"""During closed-loop mutation testing of `{bp.task_id}`, the following deliberately broken code mutant(s) SURVIVED (all current tests still passed!):

{mutant_blocks}

Specification (`instruction.md`):
{instruction_md}

Existing tests (already in the file — DO NOT repeat or redefine existing function names):
{existing_test_code}

Write 1 to 2 NEW top-level `def test_mutation_kill_...` functions that:
1. PASS on the correct specification-compliant implementation.
2. FAIL when any of the surviving mutant diffs above are applied.
3. Emit ZERO warnings (`filterwarnings = ["error"]`) and use only public `click.*` APIs + `CliRunner`.

Return ONLY a valid JSON object:
{{"new_tests_code": "<only the new def test_... functions (and any extra stdlib/pytest imports if needed)>"}}
"""
    res = llm.generate_json(
        prompt,
        system="You are a mutation-testing specialist writing targeted regression-killing pytest functions.",
        stage="mutation_harden",
        task_id=bp.task_id,
        temperature=0.15,
    )
    return str(res.get("new_tests_code", "")).replace("\r\n", "\n").strip()


def run_closed_loop_mutation_hardening(
    *,
    llm: LLMClient,
    adapter: RepoAdapter,
    repo_dir: Path,
    worktrees_root: Path,
    out_dir: Path,
    evidence_dir: Path,
    bp: FeatureBlueprint,
    validation: ValidationOutcome,
    repo_url: str,
    base_commit: str,
    pass_to_pass_nodes: list[str],
    max_mutants: int = 3,
    max_rounds: int = 2,
) -> tuple[MutationReport, ValidationOutcome]:
    """Inject 3 AST mutants, run inside Docker, and iteratively harden tests until 100% kill rate."""
    if not validation.passed or validation.artifacts is None:
        raise RuntimeError(f"Cannot run mutation hardening before validation passes for {bp.task_id}")

    current_val = validation
    current_art = validation.artifacts
    task_dir = out_dir / bp.task_id
    image_tag = f"harbor-mut-{bp.task_id}"
    _build_task_docker_image(task_dir, image_tag)

    mutants = adapter.mutate_patch(repo_dir, current_art.fix_patch, max_mutants=max_mutants)
    if not mutants:
        raise RuntimeError(f"AST mutant generator produced 0 mutants for {bp.task_id}")

    added_tests: list[str] = []
    initial_kill_rate = 0.0
    final_results: list[MutantResult] = []
    rounds_run = 0

    for round_idx in range(max_rounds + 1):
        results = [
            _run_mutant_in_docker(image_tag, task_dir, m, current_art.test_filename)
            for m in mutants
        ]
        killed_count = sum(1 for r in results if r.killed)
        rate = round(killed_count / len(results), 4)
        if round_idx == 0:
            initial_kill_rate = rate
        final_results = results

        survivors = [r for r in results if not r.killed]
        if not survivors or round_idx == max_rounds:
            break

        rounds_run += 1
        snippet = _synthesize_killing_test(
            llm, bp, current_art.instruction_md, current_art.test_code, survivors
        )
        if not snippet:
            break

        candidate_code = current_art.test_code.rstrip() + "\n\n\n" + snippet + "\n"
        try:
            new_nodes = _extract_test_node_ids(candidate_code, current_art.test_filename)
        except SyntaxError:
            continue

        newly_added = [n for n in new_nodes if n not in current_art.fail_to_pass_nodes]
        if not newly_added:
            continue

        added_tests.extend(newly_added)
        hardened_art = SynthesizedArtifacts(
            task_id=current_art.task_id,
            canary_guid=current_art.canary_guid,
            instruction_md=current_art.instruction_md,
            fix_patch=current_art.fix_patch,
            test_filename=current_art.test_filename,
            test_code=candidate_code,
            fail_to_pass_nodes=new_nodes,
        )

        # Re-verify Harbor nop == 0.0 & oracle == 1.0 with the strengthened test suite
        reval = validate_and_heal_task(
            llm=llm,
            adapter=adapter,
            repo_dir=repo_dir,
            worktrees_root=worktrees_root,
            out_dir=out_dir,
            evidence_dir=evidence_dir,
            bp=bp,
            artifacts=hardened_art,
            repo_url=repo_url,
            base_commit=base_commit,
            pass_to_pass_nodes=pass_to_pass_nodes,
            max_retries=1,
        )
        if reval.passed and reval.artifacts is not None:
            current_val = reval
            current_art = reval.artifacts

    killed_final = sum(1 for r in final_results if r.killed)
    report = MutationReport(
        task_id=bp.task_id,
        initial_kill_rate=initial_kill_rate,
        final_kill_rate=round(killed_final / len(final_results), 4),
        total_mutants=len(final_results),
        killed_mutants=killed_final,
        hardening_rounds=rounds_run,
        added_killing_tests=added_tests,
        mutants=final_results,
    )
    return report, current_val
