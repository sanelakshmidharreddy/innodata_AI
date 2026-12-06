"""Stage 3: Decoupled 2-pass Spec/Patch/Test synthesizer in an isolated git worktree."""

from __future__ import annotations

import ast
import re
import shutil
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from factory.config import LLMClient, write_lf_text
from factory.planner import FeatureBlueprint


@dataclass
class SynthesizedArtifacts:
    task_id: str
    canary_guid: str
    instruction_md: str
    fix_patch: str
    test_filename: str
    test_code: str
    fail_to_pass_nodes: list[str]


def _extract_relevant_context(repo_dir: Path, bp: FeatureBlueprint) -> str:
    """Extract concise, exact Click source slices for the blueprint's target files."""
    chunks: list[str] = []
    for rel in bp.target_files:
        p = repo_dir / rel
        if not p.is_file():
            continue
        lines = p.read_text(encoding="utf-8").splitlines()
        if len(lines) <= 260:
            numbered = "\n".join(f"{i+1:4d}: {ln}" for i, ln in enumerate(lines))
            chunks.append(f"=== {rel} (full, {len(lines)} lines) ===\n{numbered}")
            continue

        # Select targeted slices based on task_id/file
        ranges: list[tuple[int, int]] = [(1, 75)]  # always include imports
        if rel == "src/click/core.py":
            if bp.task_id == "click_mutex_options":
                ranges.extend([(1360, 1405), (2760, 2850), (2980, 3070), (3195, 3230), (3660, 3700)])
            elif bp.task_id == "click_help_sections":
                ranges.extend([(1290, 1315), (2980, 3070), (3195, 3230)])
            elif bp.task_id == "click_command_aliases":
                ranges.extend([(1030, 1095), (1725, 1840), (1955, 2010), (2085, 2135), (1650, 1675)])
            elif bp.task_id == "click_lifecycle_hooks":
                ranges.extend([(1030, 1095), (1395, 1425), (2020, 2090)])
        elif rel == "src/click/decorators.py":
            ranges.extend([(255, 385)])
        elif rel == "src/click/types.py":
            ranges.extend([(60, 240), (740, 775), (875, 935), (1395, len(lines))])
        elif rel == "src/click/formatting.py":
            ranges.extend([(105, 305)])
        elif rel == "src/click/shell_completion.py":
            ranges.extend([(65, 105), (275, 385)])
        elif rel == "src/click/testing.py":
            ranges.extend([(230, 315), (595, 740)])

        for start, end in ranges:
            s_idx = max(0, start - 1)
            e_idx = min(len(lines), end)
            snippet = "\n".join(lines[s_idx:e_idx])
            chunks.append(f"=== {rel} (lines {s_idx+1}-{e_idx}) ===\n{snippet}")

    return "\n\n".join(chunks)


def _create_worktree(repo_dir: Path, worktree_dir: Path, base_commit: str) -> None:
    if worktree_dir.exists():
        subprocess.run(
            ["git", "worktree", "remove", "--force", str(worktree_dir)],
            cwd=repo_dir,
            capture_output=True,
        )
        if worktree_dir.exists():
            shutil.rmtree(worktree_dir, ignore_errors=True)
    worktree_dir.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "worktree", "add", "--detach", str(worktree_dir), base_commit],
        cwd=repo_dir,
        check=True,
        capture_output=True,
        text=True,
    )


def _remove_worktree(repo_dir: Path, worktree_dir: Path) -> None:
    subprocess.run(
        ["git", "worktree", "remove", "--force", str(worktree_dir)],
        cwd=repo_dir,
        capture_output=True,
    )
    if worktree_dir.exists():
        shutil.rmtree(worktree_dir, ignore_errors=True)


def _apply_edits_in_worktree(worktree_dir: Path, edits: list[dict[str, Any]]) -> list[str]:
    """Apply search/replace edits to worktree and validate Python AST syntax."""
    errors: list[str] = []
    for idx, edit in enumerate(edits):
        rel = str(edit.get("file", "")).strip()
        search = str(edit.get("search", ""))
        replace = str(edit.get("replace", ""))
        target = worktree_dir / rel
        if not target.is_file():
            errors.append(f"Edit {idx}: target file {rel!r} does not exist")
            continue
        content = target.read_text(encoding="utf-8").replace("\r\n", "\n")
        search_lf = search.replace("\r\n", "\n")
        replace_lf = replace.replace("\r\n", "\n")
        if not search_lf:
            errors.append(f"Edit {idx}: empty 'search' block for {rel}")
            continue
        count = content.count(search_lf)
        if count == 0:
            first_line = search_lf.splitlines()[0].strip()
            hint = ""
            if first_line:
                matches = [
                    f"L{i+1}: {ln}"
                    for i, ln in enumerate(content.splitlines())
                    if first_line[:30] in ln
                ][:5]
                if matches:
                    hint = " Closest lines in file: " + " | ".join(matches)
            errors.append(
                f"Edit {idx}: 'search' block not found in {rel}. "
                f"First 120 chars: {search_lf[:120]!r}.{hint}"
            )
            continue
        if count > 1:
            errors.append(f"Edit {idx}: 'search' block matched {count} times in {rel}; must be unique")
            continue
        updated = content.replace(search_lf, replace_lf, 1)
        if rel.endswith(".py"):
            try:
                ast.parse(updated, filename=rel)
            except SyntaxError as exc:
                errors.append(f"Edit {idx}: SyntaxError in {rel} after replacement: {exc}")
                continue
        write_lf_text(target, updated)
    return errors


def _extract_test_node_ids(test_code: str, test_filename: str) -> list[str]:
    """Parse Python AST of test_code to collect exact pytest node IDs."""
    tree = ast.parse(test_code)
    nodes: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            nodes.append(f"tests/{test_filename}::{node.name}")
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name.startswith("test_"):
                    nodes.append(f"tests/{test_filename}::{node.name}::{item.name}")
    return nodes


def synthesize_task(
    llm: LLMClient,
    repo_dir: Path,
    worktrees_root: Path,
    base_commit: str,
    bp: FeatureBlueprint,
) -> SynthesizedArtifacts:
    """Run decoupled Pass A (Spec + Patch) and Pass B (Blind Test Suite)."""
    canary_guid = f"harbor-canary-{uuid.uuid4()}"
    test_filename = f"test_feature_{bp.task_id}.py"
    worktree_dir = worktrees_root / bp.task_id
    context_snippets = _extract_relevant_context(repo_dir, bp)

    # --- PASS A: Instruction + Reference Implementation Edits ---
    pass_a_system = (
        "You are a Principal Python Library Engineer designing a realistic feature-development "
        "benchmark task for pallets/click (v8.5.1, Python 3.12). "
        "Click enforces `filterwarnings = ['error']` in pyproject.toml, so your code MUST emit ZERO "
        "Python/Deprecation/User warnings. Keep all existing Click tests passing."
    )
    pass_a_prompt = f"""Design and implement the following NEW feature for pallets/click (tag 8.5.1, commit {base_commit}):

Task ID: {bp.task_id}
Subsystem: {bp.subsystem}
Title: {bp.title}
Target Files: {", ".join(bp.target_files)}

Behavioral Specification:
{bp.primary_behavior}

Required Public API:
{chr(10).join("- " + x for x in bp.required_public_api)}

Edge Cases to Handle & Document Clearly:
{chr(10).join("- " + x for x in bp.edge_cases)}

Relevant Source Context from Click 8.5.1:
{context_snippets}

Return ONLY a valid JSON object with two keys:
1. "instruction_md": Complete, unambiguous task prompt for an AI coding agent working in /app.
   - Put the exact HTML canary comment `<!-- {canary_guid} -->` on the VERY FIRST LINE of `instruction_md` (so Harbor's `strip_canary()` strips it automatically before passing the prompt to evaluated agents).
   - Include: Overview, Public API signatures, Exact Behavioral Rules & Edge Cases, and Acceptance Criteria.
   - CRITICAL ZERO-LEAKAGE RULE: Do NOT mention internal private helper names (anything starting with `_`), internal variable names, or file line numbers/diffs. Describe ONLY public APIs and observable behavior.
2. "edits": A JSON list of exact search-and-replace objects:
   [{{"file": "src/click/...", "search": "<exact verbatim substring from the file>", "replace": "<new substring>"}}]
   - Every "search" string MUST match verbatim in the Click 8.5.1 source snippets provided above and appear exactly once. Never guess unseen lines or assume `__all__` exists if not shown.
   - Preserve existing public signatures, backward compatibility, type annotations (`from __future__ import annotations`), and docstrings.
   - CLICK GOTCHA: In `Command.parse_args`, the local variable `_` shadows `gettext`'s `_()`. NEVER call `_("...")` inside `Command.parse_args` after `_, args = param.handle_parse_result(...)` — use plain strings/f-strings instead.
   - Never break existing Click behavior when the new feature parameters/types are not used.
"""

    _create_worktree(repo_dir, worktree_dir, base_commit)
    try:
        fix_patch = ""
        instruction_md = ""
        feedback = ""
        for attempt in range(4):
            prompt = pass_a_prompt if not feedback else f"{pass_a_prompt}\n\nPREVIOUS ATTEMPT ERRORS (fix these):\n{feedback}"
            try:
                data_a = llm.generate_json(
                    prompt,
                    system=pass_a_system,
                    stage="synthesize_pass_a",
                    task_id=bp.task_id,
                    temperature=0.1,
                )
            except (ValueError, RuntimeError) as exc:
                feedback = f"JSON/LLM generation error: {exc}"
                continue
            instruction_md = str(data_a.get("instruction_md", "")).strip()
            edits = data_a.get("edits", [])
            if not instruction_md or not isinstance(edits, list) or not edits:
                feedback = "Missing instruction_md or non-empty edits list."
                continue

            # Reset worktree before applying edits
            subprocess.run(["git", "reset", "--hard", base_commit], cwd=worktree_dir, check=True, capture_output=True)
            edit_errors = _apply_edits_in_worktree(worktree_dir, edits)
            if edit_errors:
                feedback = "\n".join(edit_errors)
                continue

            diff_res = subprocess.run(
                ["git", "diff", "--no-color"],
                cwd=worktree_dir,
                capture_output=True,
                text=True,
                check=True,
            )
            fix_patch = diff_res.stdout.replace("\r\n", "\n")
            if not fix_patch.strip():
                feedback = "git diff was empty; edits made no changes."
                continue
            break

        if not fix_patch.strip():
            raise RuntimeError(f"Pass A failed to produce valid patch for {bp.task_id}: {feedback}")

        if canary_guid not in instruction_md:
            instruction_md = f"<!-- {canary_guid} -->\n\n" + instruction_md.lstrip()
        elif not instruction_md.lstrip().startswith("<!--"):
            # Move canary line to top if placed elsewhere so Harbor strip_canary handles it
            cleaned_lines = [ln for ln in instruction_md.splitlines() if canary_guid not in ln]
            instruction_md = f"<!-- {canary_guid} -->\n\n" + "\n".join(cleaned_lines).strip() + "\n"
    finally:
        _remove_worktree(repo_dir, worktree_dir)

    # --- PASS B: Strictly Decoupled Blind Test Synthesis (NEVER sees fix_patch) ---
    pass_b_system = (
        "You are an independent QA & Benchmark Test Engineer writing pytest tests ONLY from a public "
        "feature specification. You have NEVER seen the reference implementation. "
        "Target codebase uses pytest with `filterwarnings = ['error']` — emit ZERO warnings. "
        "No network access, no external files outside pytest tmp_path, no private helper assumptions."
    )
    pass_b_prompt = f"""Write a comprehensive pytest test suite (`tests/{test_filename}`) strictly from the specification below.

SPECIFICATION (`instruction.md`):
{instruction_md}

Rules:
1. Write 10 to 14 well-named, self-contained `def test_...` top-level pytest functions (do NOT use `@pytest.mark.parametrize` unless wrapped in clear top-level tests, because each `def test_...` maps 1:1 to a `fail_to_pass` node ID).
2. CRITICAL: Every test in this file goes into `fail_to_pass.json` and MUST FAIL on unmodified Click 8.5.1 (`nop`) and PASS once the new feature is implemented (`oracle`). Do NOT include pure backward-compatibility tests that pass on unmodified Click 8.5.1 (existing regression tests already cover backward compatibility).
3. Cover happy paths, error/exception cases (`pytest.raises(...)` or `CliRunner` non-zero `exit_code`), boundary inputs, and interactions with existing Click features (`--help`, `CliRunner`, `ParameterSource`, etc.).
4. CLICK TESTING NOTE: `CliRunner().invoke(cmd)` uses `standalone_mode=True` by default, where `result.return_value` is `None`. Whenever testing a command's return value via `result.return_value`, pass `standalone_mode=False` to `runner.invoke(...)`.
5. Do NOT import or reference any private `_...` symbols unless explicitly specified in `instruction.md`. Use only public `click.*` APIs and `click.testing.CliRunner`.
6. Ensure ZERO warnings are emitted (`filterwarnings = ['error']` is active in Click).
7. Return ONLY a valid JSON object: {{"test_code": "<complete python file contents>"}}.
"""

    test_code = ""
    f2p_nodes: list[str] = []
    test_feedback = ""
    for _ in range(3):
        p_b = pass_b_prompt if not test_feedback else f"{pass_b_prompt}\n\nPREVIOUS ERRORS:\n{test_feedback}"
        try:
            data_b = llm.generate_json(
                p_b,
                system=pass_b_system,
                stage="synthesize_pass_b",
                task_id=bp.task_id,
                temperature=0.15,
            )
        except (ValueError, RuntimeError) as exc:
            test_feedback = f"JSON/LLM generation error: {exc}"
            continue
        candidate = str(data_b.get("test_code", "")).replace("\r\n", "\n").strip() + "\n"
        try:
            nodes = _extract_test_node_ids(candidate, test_filename)
        except SyntaxError as exc:
            test_feedback = f"SyntaxError in test_code: {exc}"
            continue
        if len(nodes) < 8:
            test_feedback = f"Expected at least 8 top-level test functions, got {len(nodes)}"
            continue
        test_code = candidate
        f2p_nodes = nodes
        break

    if not test_code:
        raise RuntimeError(f"Pass B failed to produce valid test suite for {bp.task_id}: {test_feedback}")

    return SynthesizedArtifacts(
        task_id=bp.task_id,
        canary_guid=canary_guid,
        instruction_md=instruction_md,
        fix_patch=fix_patch,
        test_filename=test_filename,
        test_code=test_code,
        fail_to_pass_nodes=f2p_nodes,
    )
