"""Stage 4: Harbor v0.25.x Task Package Assembler + harbor lint Gate + dataset.toml."""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from dirhash import Filter, dirhash_impl
from scantree import RecursionPath

from harbor.models.task.file_filter import TaskFileFilter

from factory.adapters.base import RepoAdapter
from factory.config import resolve_harbor_bin, write_lf_text
from factory.planner import FeatureBlueprint
from factory.synthesizer import SynthesizedArtifacts


@dataclass
class LintResult:
    passed: bool
    returncode: int
    output: str


def _pick_heredoc_tag(patch_text: str) -> str:
    tag = "PATCH_EOF"
    while tag in patch_text:
        tag = f"HARBOR_{tag}"
    return tag


def package_task(
    *,
    out_dir: Path,
    adapter: RepoAdapter,
    bp: FeatureBlueprint,
    artifacts: SynthesizedArtifacts,
    repo_url: str,
    base_commit: str,
    pass_to_pass_nodes: list[str],
) -> Path:
    """Assemble a complete Harbor v0.25.x task folder with LF line endings."""
    task_dir = out_dir / bp.task_id
    env_dir = task_dir / "environment"
    sol_dir = task_dir / "solution"
    tests_dir = task_dir / "tests"
    for d in (task_dir, env_dir, sol_dir, tests_dir):
        d.mkdir(parents=True, exist_ok=True)

    # 1. instruction.md
    write_lf_text(task_dir / "instruction.md", artifacts.instruction_md.rstrip() + "\n")

    # 2. task.toml (explicit shared verifier + metadata.harbor.lint ignore shared-verifier)
    task_toml = (
        'schema_version = "1.4"\n\n'
        "[task]\n"
        f'name = "thrones/{bp.task_id}"\n'
        'version = "0.1.0"\n'
        f'description = "{bp.title.replace(chr(34), chr(39))}"\n\n'
        "[metadata]\n"
        'author_name = "Team Thrones"\n'
        f'repository = "{repo_url}"\n'
        f'license = "{adapter.license_id}"\n'
        f'base_commit = "{base_commit}"\n'
        f'subsystem = "{bp.subsystem}"\n\n'
        "[metadata.harbor.lint]\n"
        'ignore = ["shared-verifier"]\n\n'
        "[verifier]\n"
        'environment_mode = "shared"\n'
        "timeout_sec = 300.0\n\n"
        "[agent]\n"
        "timeout_sec = 600.0\n\n"
        "[environment]\n"
        "build_timeout_sec = 600.0\n"
    )
    write_lf_text(task_dir / "task.toml", task_toml)

    # 3. environment/Dockerfile
    dockerfile = adapter.build_dockerfile(base_commit, repo_url)
    write_lf_text(env_dir / "Dockerfile", dockerfile)

    # 4. solution/fix.patch + solution/solve.sh
    patch_body = artifacts.fix_patch.replace("\r\n", "\n")
    if not patch_body.endswith("\n"):
        patch_body += "\n"
    write_lf_text(sol_dir / "fix.patch", patch_body)

    eof_tag = _pick_heredoc_tag(patch_body)
    solve_sh = (
        "#!/bin/bash\n"
        "set -euo pipefail\n"
        "cd /app\n"
        f"git apply --whitespace=nowarn << '{eof_tag}'\n"
        f"{patch_body}"
        f"{eof_tag}\n"
    )
    solve_path = write_lf_text(sol_dir / "solve.sh", solve_sh)
    os.chmod(solve_path, 0o755)

    # 5. tests/*
    grader_files = adapter.build_grader_files(bp.task_id, artifacts.test_filename)
    test_sh_path = write_lf_text(tests_dir / "test.sh", grader_files["test.sh"])
    os.chmod(test_sh_path, 0o755)
    write_lf_text(tests_dir / "grade.py", grader_files["grade.py"])
    write_lf_text(tests_dir / artifacts.test_filename, artifacts.test_code.rstrip() + "\n")
    write_lf_text(
        tests_dir / "fail_to_pass.json",
        json.dumps(artifacts.fail_to_pass_nodes, indent=2) + "\n",
    )
    write_lf_text(
        tests_dir / "pass_to_pass.json",
        json.dumps(pass_to_pass_nodes, indent=2) + "\n",
    )

    return task_dir


def run_harbor_lint(task_dir: Path) -> LintResult:
    """Execute `harbor lint <task_dir>` and return structured result."""
    harbor_bin = resolve_harbor_bin()
    proc = subprocess.run(
        [harbor_bin, "lint", str(task_dir)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    combined = "\n".join(part for part in (proc.stdout.strip(), proc.stderr.strip()) if part)
    return LintResult(
        passed=proc.returncode == 0,
        returncode=proc.returncode,
        output=combined,
    )


def _compute_task_digest(task_dir: Path) -> str:
    file_filter = TaskFileFilter(task_dir)

    class _Filter(Filter):
        def include(self, recursion_path: RecursionPath) -> bool:
            return not file_filter.is_excluded(task_dir / recursion_path.relative)

    hex_digest = dirhash_impl(task_dir, "sha256", filter_=_Filter())
    return f"sha256:{hex_digest}"


def generate_dataset_manifest(
    out_dir: Path,
    task_dirs: list[Path],
    repo_url: str,
    base_commit: str,
) -> Path:
    """Emit generated_tasks/dataset.toml wrapping all certified tasks for 'Run Everywhere'."""
    lines = [
        'schema_version = "1.0"',
        "",
        "[dataset]",
        'name = "thrones/innodata-click-task-factory"',
        'version = "0.1.0"',
        f'description = "Automated Harbor v0.25.x Track 1 Coding Task Factory benchmark for {repo_url} @ {base_commit[:7]}"',
        'keywords = ["harbor", "coding-task-factory", "pallets-click", "innodata-2026"]',
        "",
    ]
    for td in task_dirs:
        digest = _compute_task_digest(td)
        lines.extend(
            [
                "[[tasks]]",
                f'name = "thrones/{td.name}"',
                f'digest = "{digest}"',
                "",
            ]
        )

    lines.extend(
        [
            "[metadata]",
            f'repository = "{repo_url}"',
            f'base_commit = "{base_commit}"',
            "",
            "[metadata.harbor.lint]",
            'ignore = ["shared-verifier"]',
            "",
        ]
    )
    manifest_path = out_dir / "dataset.toml"
    write_lf_text(manifest_path, "\n".join(lines))
    return manifest_path
