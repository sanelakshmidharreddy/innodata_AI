"""Live RepoAdapter implementation for pallets/click (Python / pytest)."""

from __future__ import annotations

import ast
import copy
import difflib
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from factory.adapters.base import Mutant, RepoAdapter, RepoIndex, SymbolInfo


@dataclass
class _LineMutationCandidate:
    file_path: str
    operator: str
    description: str
    mutated_source: str


def _parse_added_lines_from_patch(patch_text: str) -> dict[str, set[int]]:
    """Return post-patch 1-based line numbers added/modified per relative file path."""
    added_by_file: dict[str, set[int]] = {}
    current_file: str | None = None
    new_lineno = 0

    for line in patch_text.splitlines():
        if line.startswith("+++ b/"):
            current_file = line[6:].strip()
            added_by_file.setdefault(current_file, set())
        elif line.startswith("+++ "):
            raw = line[4:].strip()
            current_file = None if raw == "/dev/null" else raw.removeprefix("b/")
            if current_file:
                added_by_file.setdefault(current_file, set())
        elif line.startswith("@@ "):
            m = re.search(r"\+(\d+)(?:,(\d+))?", line)
            if m:
                new_lineno = int(m.group(1))
        elif current_file is not None:
            if line.startswith("+") and not line.startswith("+++"):
                added_by_file[current_file].add(new_lineno)
                new_lineno += 1
            elif line.startswith("-") and not line.startswith("---"):
                continue
            else:
                new_lineno += 1
    return {k: v for k, v in added_by_file.items() if k.endswith(".py") and v}


def _apply_unified_patch_in_memory(base_text: str, patch_text: str, target_rel: str) -> str:
    """Apply hunks for target_rel from a unified diff onto base_text."""
    lines = base_text.splitlines(keepends=True)
    # Normalize line endings
    lines = [ln.replace("\r\n", "\n") for ln in lines]
    patch_lines = patch_text.replace("\r\n", "\n").splitlines(keepends=True)

    in_target = False
    hunks: list[tuple[int, int, list[str]]] = []
    i = 0
    while i < len(patch_lines):
        ln = patch_lines[i]
        if ln.startswith("+++ "):
            path_part = ln[4:].strip().removeprefix("b/")
            in_target = path_part == target_rel
            i += 1
            continue
        if ln.startswith("diff --git "):
            in_target = False
            i += 1
            continue
        if in_target and ln.startswith("@@ "):
            m = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", ln)
            if m:
                old_start = int(m.group(1))
                old_count = int(m.group(2) or "1")
                i += 1
                body: list[str] = []
                while i < len(patch_lines):
                    cur = patch_lines[i]
                    if cur.startswith(("@@ ", "diff --git ", "--- ", "+++ ")):
                        break
                    if cur.startswith("\\ No newline"):
                        i += 1
                        continue
                    body.append(cur)
                    i += 1
                hunks.append((old_start, old_count, body))
                continue
        i += 1

    if not hunks:
        return base_text

    result: list[str] = []
    cursor = 0
    for old_start, _old_count, body in hunks:
        target_idx = max(0, old_start - 1)
        result.extend(lines[cursor:target_idx])
        idx = target_idx
        for bl in body:
            if bl.startswith(" "):
                if idx < len(lines):
                    result.append(lines[idx])
                    idx += 1
                else:
                    result.append(bl[1:])
            elif bl.startswith("-"):
                idx += 1
            elif bl.startswith("+"):
                result.append(bl[1:])
        cursor = idx
    result.extend(lines[cursor:])
    return "".join(result)


class _AstMutantCollector(ast.NodeVisitor):
    """Collect diverse, syntactically valid AST mutations on newly added lines."""

    def __init__(self, source: str, target_lines: set[int]) -> None:
        self.source = source
        self.lines = source.splitlines(keepends=True)
        self.target_lines = target_lines
        self.candidates: list[tuple[str, str, str]] = []  # (operator, desc, mutated_src)

    def _in_target(self, node: ast.AST) -> bool:
        lineno = getattr(node, "lineno", None)
        end_lineno = getattr(node, "end_lineno", lineno)
        if lineno is None:
            return False
        return any(ln in self.target_lines for ln in range(lineno, (end_lineno or lineno) + 1))

    def _replace_segment(self, node: ast.AST, replacement: str) -> str | None:
        lineno = getattr(node, "lineno", None)
        col = getattr(node, "col_offset", None)
        end_lineno = getattr(node, "end_lineno", None)
        end_col = getattr(node, "end_col_offset", None)
        if None in (lineno, col, end_lineno, end_col):
            return None
        prefix = "".join(self.lines[: lineno - 1]) + self.lines[lineno - 1][:col]
        suffix = self.lines[end_lineno - 1][end_col:] + "".join(self.lines[end_lineno:])
        mutated = prefix + replacement + suffix
        try:
            ast.parse(mutated)
        except SyntaxError:
            return None
        return mutated if mutated != self.source else None

    def visit_Raise(self, node: ast.Raise) -> None:
        if self._in_target(node):
            mutated = self._replace_segment(node, "pass")
            if mutated:
                self.candidates.append(
                    ("raise_removal", f"Replace raise statement at line {node.lineno} with pass", mutated)
                )
        self.generic_visit(node)

    def visit_Expr(self, node: ast.Expr) -> None:
        if self._in_target(node) and isinstance(node.value, ast.Call):
            func = node.value.func
            if isinstance(func, ast.Attribute) and func.attr == "fail":
                mutated = self._replace_segment(node, "return value")
                if not mutated:
                    mutated = self._replace_segment(node, "pass")
                if mutated:
                    self.candidates.append(
                        ("fail_bypass", f"Bypass self.fail() call at line {node.lineno}", mutated)
                    )
        self.generic_visit(node)

    def visit_Compare(self, node: ast.Compare) -> None:
        if self._in_target(node) and len(node.ops) == 1:
            op_map = {
                ast.Lt: ast.GtE,
                ast.LtE: ast.Gt,
                ast.Gt: ast.LtE,
                ast.GtE: ast.Lt,
                ast.Eq: ast.NotEq,
                ast.NotEq: ast.Eq,
                ast.In: ast.NotIn,
                ast.NotIn: ast.In,
                ast.Is: ast.IsNot,
                ast.IsNot: ast.Is,
            }
            op_type = type(node.ops[0])
            if op_type in op_map:
                clone = copy.deepcopy(node)
                clone.ops[0] = op_map[op_type]()
                replacement = ast.unparse(clone)
                mutated = self._replace_segment(node, f"({replacement})")
                if mutated:
                    self.candidates.append(
                        (
                            "relational_flip",
                            f"Flip comparison operator {op_type.__name__} -> {op_map[op_type].__name__} at line {node.lineno}",
                            mutated,
                        )
                    )
        self.generic_visit(node)

    def visit_If(self, node: ast.If) -> None:
        if self._in_target(node):
            # Ignore `if t.TYPE_CHECKING:` or `if __name__ == ...`
            test_src = ast.unparse(node.test)
            if "TYPE_CHECKING" not in test_src:
                mutated = self._replace_segment(node.test, f"not ({test_src})")
                if mutated:
                    self.candidates.append(
                        (
                            "condition_invert",
                            f"Invert if-condition `{test_src}` at line {node.lineno}",
                            mutated,
                        )
                    )
        self.generic_visit(node)

    def visit_BoolOp(self, node: ast.BoolOp) -> None:
        if self._in_target(node):
            new_op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
            clone = copy.deepcopy(node)
            clone.op = new_op
            mutated = self._replace_segment(node, f"({ast.unparse(clone)})")
            if mutated:
                self.candidates.append(
                    (
                        "boolop_flip",
                        f"Flip boolean operator at line {node.lineno}",
                        mutated,
                    )
                )
        self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> None:
        if self._in_target(node) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            val = node.value
            new_val = None
            if val == 1024:
                new_val = 1000
            elif val == 1000:
                new_val = 1024
            elif isinstance(val, int) and val in (0, 1, 2):
                new_val = val + 1
            if new_val is not None:
                mutated = self._replace_segment(node, repr(new_val))
                if mutated:
                    self.candidates.append(
                        (
                            "constant_tweak",
                            f"Mutate numeric constant {val!r} -> {new_val!r} at line {node.lineno}",
                            mutated,
                        )
                    )
        self.generic_visit(node)


class PythonClickAdapter(RepoAdapter):
    """Live Harbor Task Factory adapter for pallets/click."""

    name = "python-click"
    repo_slug = "pallets/click"
    language = "python"
    license_id = "BSD-3-Clause"
    test_runner = "pytest"

    def analyze(self, repo_dir: Path, base_commit: str) -> RepoIndex:
        src_root = repo_dir / "src" / "click"
        if not src_root.is_dir():
            raise FileNotFoundError(f"Expected Click source directory at {src_root}")

        index = RepoIndex(
            repo_name=self.repo_slug,
            language=self.language,
            base_commit=base_commit,
        )

        for py_file in sorted(src_root.glob("*.py")):
            rel = py_file.relative_to(repo_dir).as_posix()
            mod_name = f"click.{py_file.stem}" if py_file.stem != "__init__" else "click"
            index.modules[mod_name] = rel

            source = py_file.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(py_file))

            if py_file.name == "__init__.py":
                index.exports.extend(self._extract_exports(tree))

            for node in tree.body:
                if isinstance(node, ast.ClassDef):
                    methods: dict[str, list[str]] = {}
                    init_params: list[str] = []
                    for item in node.body:
                        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            arg_names = [a.arg for a in item.args.posonlyargs + item.args.args + item.args.kwonlyargs]
                            methods[item.name] = arg_names
                            if item.name == "__init__":
                                init_params = arg_names
                    index.symbols.append(
                        SymbolInfo(
                            module=mod_name,
                            file_path=rel,
                            kind="class",
                            name=node.name,
                            bases=[ast.unparse(b) for b in node.bases],
                            params=init_params,
                            methods=methods,
                        )
                    )
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    arg_names = [a.arg for a in node.args.posonlyargs + node.args.args + node.args.kwonlyargs]
                    index.symbols.append(
                        SymbolInfo(
                            module=mod_name,
                            file_path=rel,
                            kind="function",
                            name=node.name,
                            params=arg_names,
                        )
                    )

        tests_dir = repo_dir / "tests"
        if tests_dir.is_dir():
            index.test_files = sorted(
                p.relative_to(repo_dir).as_posix()
                for p in tests_dir.rglob("test_*.py")
            )
        return index

    @staticmethod
    def _extract_exports(tree: ast.Module) -> list[str]:
        exports: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    exports.append(alias.asname or alias.name)
            elif isinstance(node, ast.Assign):
                for tgt in node.targets:
                    if isinstance(tgt, ast.Name) and tgt.id == "__all__" and isinstance(node.value, (ast.List, ast.Tuple)):
                        for elt in node.value.elts:
                            if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                                exports.append(elt.value)
        return sorted(set(exports))

    def collect_baseline_tests(self, repo_dir: Path) -> list[str]:
        """Collect verified baseline regression tests in deterministic order.

        Covers core Click subsystems (basic, commands, options, formatting, parser,
        shell_completion, testing, types, termui + echo_via_pager in safe order).
        Excludes Windows-only or stress tests so Linux Docker runs have 0 skips/failures.
        """
        ordered_files = [
            "tests/test_basic.py",
            "tests/test_commands.py",
            "tests/test_command_decorators.py",
            "tests/test_context.py",
            "tests/test_defaults.py",
            "tests/test_formatting.py",
            "tests/test_imports.py",
            "tests/test_options.py",
            "tests/test_parser.py",
            "tests/test_shell_completion.py",
            "tests/test_testing.py",
            "tests/test_types/test_ParamType.py",
            "tests/test_types/test_IntRange.py",
            "tests/test_types/test_FloatRange.py",
            "tests/test_types/test_Choice.py",
            "tests/test_termui.py",
            "tests/test_utils/test_echo_via_pager.py",
        ]
        existing = [f for f in ordered_files if (repo_dir / f).is_file()]
        cmd = [
            sys.executable,
            "-m",
            "pytest",
            "--collect-only",
            "-q",
            "-p",
            "no:randomly",
            "-m",
            "not stress",
            *existing,
        ]
        res = subprocess.run(
            cmd,
            cwd=repo_dir,
            capture_output=True,
            text=True,
            timeout=60,
        )
        node_ids: list[str] = []
        for line in res.stdout.splitlines():
            s = line.strip()
            if "::" in s and not s.startswith(("<", "=", "ERROR")):
                node_ids.append(s)

        # Keep a clean, fast, deterministic cross-subsystem regression suite (~180 tests)
        # while ensuring test_termui runs before test_echo_via_pager and skipping winconsole-only cases.
        filtered = [
            nid
            for nid in node_ids
            if "winconsole" not in nid.lower() and "windows" not in nid.lower()
        ]
        by_file: dict[str, list[str]] = {}
        for nid in filtered:
            file_part = nid.split("::", 1)[0]
            by_file.setdefault(file_part, []).append(nid)

        selected: list[str] = []
        for f in existing:
            items = by_file.get(f, [])
            selected.extend(items[:15])
        return selected

    def build_dockerfile(self, base_commit: str, repo_url: str) -> str:
        clean_url = repo_url.rstrip("/")
        if not clean_url.endswith(".git"):
            clean_url += ".git"
        return (
            "FROM python:3.12-slim\n\n"
            "RUN apt-get update && apt-get install -y --no-install-recommends \\\n"
            "    git \\\n"
            "    less \\\n"
            "    && rm -rf /var/lib/apt/lists/*\n\n"
            "WORKDIR /app\n\n"
            f"RUN git clone {clean_url} /app && \\\n"
            f"    git checkout {base_commit}\n\n"
            "RUN pip install --no-cache-dir -e . && \\\n"
            "    pip install --no-cache-dir pytest==8.4.1\n"
        )

    def build_grader_files(self, task_id: str, test_filename: str) -> dict[str, str]:
        test_sh = (
            "#!/bin/bash\n"
            "mkdir -p /logs/verifier\n"
            "python3 /tests/grade.py\n"
        )
        grade_py = f'''"""Harbor v0.25.x verifier implementing Innodata piecewise reward formula."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

TESTS_DIR = Path("/tests")
LOG_DIR = Path("/logs/verifier")
REWARD_PATH = LOG_DIR / "reward.txt"
FEATURE_TEST_FILE = TESTS_DIR / "{test_filename}"

PLUGIN_CODE = """import json
from pathlib import Path

_OUTCOME_PATH = Path("/tmp/harbor_pytest_outcomes.json")
_OUTCOMES = {{}}

def pytest_runtest_logreport(report):
    if report.when == "setup" and report.failed:
        _OUTCOMES[report.nodeid] = "error"
    elif report.when == "setup" and report.skipped:
        _OUTCOMES[report.nodeid] = "skipped"
    elif report.when == "call":
        _OUTCOMES[report.nodeid] = report.outcome
    elif report.when == "teardown" and report.failed:
        if _OUTCOMES.get(report.nodeid) == "passed":
            _OUTCOMES[report.nodeid] = "error"

def pytest_sessionfinish(session, exitstatus):
    _OUTCOME_PATH.write_text(json.dumps(_OUTCOMES, indent=2), encoding="utf-8")
"""


def _run_pytest_nodes(nodes: list[str], label: str) -> dict[str, str]:
    outcome_file = Path("/tmp/harbor_pytest_outcomes.json")
    if outcome_file.exists():
        outcome_file.unlink()
    args_file = Path(f"/tmp/{{label}}_args.txt")
    args_file.write_text("\\n".join(nodes) + "\\n", encoding="utf-8")

    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "-v" if label == "f2p" else "-q",
        "-rA" if label == "f2p" else "--tb=short",
        "-p",
        "no:randomly",
        "-p",
        "_harbor_plugin",
        f"--junitxml=/tmp/{{label}}_junit.xml",
        "--rootdir=/app",
        f"@{{args_file}}",
    ]
    env = dict(**__import__("os").environ, PYTHONPATH="/tmp")
    proc = subprocess.run(cmd, cwd="/app", env=env, capture_output=True, text=True, check=False)
    print(f"[grade.py] {{label}} exit={{proc.returncode}}")
    if proc.stdout:
        print(proc.stdout[-4000:])
    if proc.stderr:
        print(proc.stderr[-2000:], file=sys.stderr)
    if outcome_file.exists():
        return json.loads(outcome_file.read_text(encoding="utf-8"))
    return {{}}


def main() -> int:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    Path("/tmp/_harbor_plugin.py").write_text(PLUGIN_CODE, encoding="utf-8")

    p2p_nodes = json.loads((TESTS_DIR / "pass_to_pass.json").read_text(encoding="utf-8"))
    f2p_nodes = json.loads((TESTS_DIR / "fail_to_pass.json").read_text(encoding="utf-8"))

    p2p_outcomes = _run_pytest_nodes(p2p_nodes, "p2p") if p2p_nodes else {{}}
    f2p_targets = [str(FEATURE_TEST_FILE)]
    f2p_outcomes_raw = _run_pytest_nodes(f2p_targets, "f2p")

    # Normalize feature outcomes by suffix matching node id (handles /tests/... vs tests/...)
    f2p_outcomes: dict[str, str] = {{}}
    for node in f2p_nodes:
        matched = f2p_outcomes_raw.get(node)
        if matched is None:
            suffix = node.split("::", 1)[1] if "::" in node else node
            for k, v in f2p_outcomes_raw.items():
                if k.endswith("::" + suffix) or k.endswith(node):
                    matched = v
                    break
        f2p_outcomes[node] = matched or "failed"

    p2p_passed = sum(1 for n in p2p_nodes if p2p_outcomes.get(n) == "passed")
    p2p_failed = len(p2p_nodes) - p2p_passed

    f2p_passed = sum(1 for n in f2p_nodes if f2p_outcomes.get(n) == "passed")
    f2p_total = len(f2p_nodes)

    if p2p_failed > 0:
        reward = 0.0
    elif f2p_total > 0 and f2p_passed == f2p_total:
        reward = 1.0
    elif f2p_total == 0:
        reward = 0.0
    else:
        reward = round(f2p_passed / f2p_total, 6)

    REWARD_PATH.write_text(f"{{reward}}\\n", encoding="utf-8")
    summary = {{
        "task_id": "{task_id}",
        "p2p_passed": p2p_passed,
        "p2p_total": len(p2p_nodes),
        "p2p_failed": p2p_failed,
        "f2p_passed": f2p_passed,
        "f2p_total": f2p_total,
        "reward": reward,
    }}
    print("[grade.py] SUMMARY:", json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''
        return {
            "test.sh": test_sh,
            "grade.py": grade_py,
        }

    def mutate_patch(
        self,
        base_repo_dir: Path,
        patch_text: str,
        max_mutants: int = 3,
    ) -> list[Mutant]:
        added_by_file = _parse_added_lines_from_patch(patch_text)
        all_candidates: list[_LineMutationCandidate] = []
        post_patch_sources: dict[str, str] = {}

        for rel_path, target_lines in added_by_file.items():
            base_file = base_repo_dir / rel_path
            base_src = base_file.read_text(encoding="utf-8") if base_file.is_file() else ""
            post_src = _apply_unified_patch_in_memory(base_src, patch_text, rel_path)
            post_patch_sources[rel_path] = post_src
            try:
                tree = ast.parse(post_src)
            except SyntaxError:
                continue
            collector = _AstMutantCollector(post_src, target_lines)
            collector.visit(tree)
            for op, desc, mut_src in collector.candidates:
                all_candidates.append(
                    _LineMutationCandidate(
                        file_path=rel_path,
                        operator=op,
                        description=desc,
                        mutated_source=mut_src,
                    )
                )

        # Prefer distinct operators across files for maximum semantic diversity
        chosen: list[_LineMutationCandidate] = []
        seen_ops: set[str] = set()
        for cand in all_candidates:
            if cand.operator not in seen_ops:
                chosen.append(cand)
                seen_ops.add(cand.operator)
                if len(chosen) >= max_mutants:
                    break
        if len(chosen) < max_mutants:
            for cand in all_candidates:
                if cand not in chosen:
                    chosen.append(cand)
                    if len(chosen) >= max_mutants:
                        break

        mutants: list[Mutant] = []
        for idx, cand in enumerate(chosen, 1):
            orig = post_patch_sources[cand.file_path]
            diff = "".join(
                difflib.unified_diff(
                    orig.splitlines(keepends=True),
                    cand.mutated_source.splitlines(keepends=True),
                    fromfile=f"a/{cand.file_path}",
                    tofile=f"b/{cand.file_path}",
                )
            )
            mutated_files = dict(post_patch_sources)
            mutated_files[cand.file_path] = cand.mutated_source
            mutants.append(
                Mutant(
                    mutant_id=f"M{idx}_{cand.operator}",
                    file_path=cand.file_path,
                    operator=cand.operator,
                    description=cand.description,
                    diff_text=diff,
                    mutated_files=mutated_files,
                )
            )
        return mutants
