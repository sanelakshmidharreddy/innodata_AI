"""Stage 1: Git baseline checkout, 40-char SHA capture, AST indexing, and P2P discovery."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from factory.adapters.base import RepoAdapter, RepoIndex


@dataclass
class AnalysisResult:
    repo_dir: Path
    repo_url: str
    ref: str
    base_commit: str
    index: RepoIndex
    baseline_tests: list[str]


def _run_git(args: list[str], cwd: Path | None = None) -> str:
    res = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
        timeout=180,
    )
    return res.stdout.strip()


def analyze_repository(
    adapter: RepoAdapter,
    repo_url: str,
    ref: str,
    workspace_dir: Path,
) -> AnalysisResult:
    """Clone/verify clean repository at ref, index AST, and collect baseline P2P tests."""
    slug_name = repo_url.rstrip("/").removesuffix(".git").split("/")[-1]
    repo_dir = workspace_dir / slug_name
    workspace_dir.mkdir(parents=True, exist_ok=True)

    clean_url = repo_url.rstrip("/")
    if not clean_url.endswith(".git"):
        clean_url += ".git"

    if not (repo_dir / ".git").is_dir():
        _run_git(["clone", clean_url, str(repo_dir)])
    else:
        _run_git(["fetch", "--tags", "--quiet"], cwd=repo_dir)

    _run_git(["checkout", "--force", ref], cwd=repo_dir)
    _run_git(["clean", "-fdx"], cwd=repo_dir)

    dirty = _run_git(["status", "--porcelain"], cwd=repo_dir)
    if dirty:
        raise RuntimeError(f"Repository {repo_dir} is dirty after clean checkout:\n{dirty}")

    base_commit = _run_git(["rev-parse", "HEAD"], cwd=repo_dir)
    if not re.fullmatch(r"[0-9a-f]{40}", base_commit):
        raise RuntimeError(f"Expected 40-char commit SHA, got {base_commit!r}")

    index = adapter.analyze(repo_dir, base_commit)
    baseline_tests = adapter.collect_baseline_tests(repo_dir)
    if not baseline_tests:
        raise RuntimeError(f"No baseline tests discovered in {repo_dir}")

    return AnalysisResult(
        repo_dir=repo_dir,
        repo_url=repo_url,
        ref=ref,
        base_commit=base_commit,
        index=index,
        baseline_tests=baseline_tests,
    )
