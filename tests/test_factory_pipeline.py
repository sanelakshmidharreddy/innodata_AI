"""Unit tests for the Track 1 Coding Task Factory pipeline."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from factory.adapters import CppJsonCppAdapter, PythonClickAdapter, TypeScriptZodAdapter, get_adapter
from factory.adapters.base import RepoIndex, SymbolInfo
from factory.config import extract_json_object, write_lf_text
from factory.planner import CLICK_SUBSYSTEM_BLUEPRINTS, check_upstream_absence, plan_tasks
from factory.spec_auditor import audit_task_artifacts, extract_added_private_symbols


def test_adapter_registry_resolves_all_permitted_repos() -> None:
    assert isinstance(get_adapter("https://github.com/pallets/click"), PythonClickAdapter)
    assert isinstance(get_adapter("https://github.com/colinhacks/zod"), TypeScriptZodAdapter)
    assert isinstance(get_adapter("https://github.com/open-source-parsers/jsoncpp"), CppJsonCppAdapter)
    with pytest.raises(ValueError):
        get_adapter("https://github.com/pallets/flask")


def test_ast_analyzer_and_upstream_guard_on_click_clone() -> None:
    click_dir = Path(".workspace/click")
    if not (click_dir / "src" / "click").is_dir():
        pytest.skip(".workspace/click clone not present")

    adapter = PythonClickAdapter()
    index = adapter.analyze(click_dir, "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1")
    assert index.has_class("Option")
    assert index.has_class("Command")
    assert index.has_class("Group")
    assert index.has_method("Command", "invoke")
    assert index.has_export("IntRange")
    assert not index.has_class("ByteSize")
    assert not index.has_export("ByteSize")

    blueprints = plan_tasks(index, count=5)
    assert len(blueprints) == 5
    assert len({bp.subsystem for bp in blueprints}) == 5


def test_upstream_guard_detects_existing_symbol() -> None:
    fake_index = RepoIndex(
        repo_name="pallets/click",
        language="python",
        base_commit="0" * 40,
        symbols=[SymbolInfo(module="click.types", file_path="src/click/types.py", kind="class", name="ByteSize")],
        exports=["ByteSize"],
    )
    bytesize_bp = next(bp for bp in CLICK_SUBSYSTEM_BLUEPRINTS if bp.task_id == "click_bytesize_type")
    res = check_upstream_absence(fake_index, bytesize_bp)
    assert res["upstream_absent"] is False
    assert any("ByteSize" in c for c in res["collisions"])


def test_zero_leakage_auditor_flags_leaked_private_symbol() -> None:
    bp = next(bp for bp in CLICK_SUBSYSTEM_BLUEPRINTS if bp.task_id == "click_bytesize_type")
    patch = (
        "--- a/src/click/types.py\n"
        "+++ b/src/click/types.py\n"
        "@@ -1,2 +1,5 @@\n"
        "+def _internal_parse_unit(s):\n"
        "+    self._unit_table = {}\n"
        "+    return 1024\n"
    )
    assert "_internal_parse_unit" in extract_added_private_symbols(patch)
    assert "_unit_table" in extract_added_private_symbols(patch)

    canary = "harbor-canary-1234"
    leaked_instr = f"<!-- {canary} -->\nImplement ByteSize using `_internal_parse_unit`."
    clean_instr = (
        f"<!-- {canary} -->\nImplement `click.ByteSize(min_bytes=None, max_bytes=None, binary=False)` "
        "supporting binary 1024 and decimal 1000 units."
    )
    tests = "\n".join(
        f"def test_case_{i}():\n    assert ByteSize(binary=True) is not None\n"
        for i in range(10)
    )

    bad = audit_task_artifacts(bp, leaked_instr, patch, tests, canary)
    assert not bad.passed
    assert "_internal_parse_unit" in bad.leaked_private_symbols

    good = audit_task_artifacts(bp, clean_instr, patch, tests, canary)
    assert good.passed
    assert good.test_count == 10
    assert good.leaked_private_symbols == []


def test_piecewise_reward_math_via_generated_grader(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = PythonClickAdapter()
    files = adapter.build_grader_files("click_bytesize_type", "test_feature_click_bytesize_type.py")
    grade_src = files["grade.py"]

    # Patch container paths to tmp_path so we can test the exact grader logic locally
    tests_dir = tmp_path / "tests"
    log_dir = tmp_path / "logs" / "verifier"
    tests_dir.mkdir(parents=True)
    log_dir.mkdir(parents=True)
    (tests_dir / "pass_to_pass.json").write_text(json.dumps(["p2p::a", "p2p::b"]), encoding="utf-8")
    (tests_dir / "fail_to_pass.json").write_text(json.dumps(["f2p::1", "f2p::2", "f2p::3"]), encoding="utf-8")

    local_src = (
        grade_src.replace('Path("/tests")', f'Path(r"{tests_dir}")')
        .replace('Path("/logs/verifier")', f'Path(r"{log_dir}")')
        .replace('Path("/tmp/_harbor_plugin.py")', f'Path(r"{tmp_path / "_harbor_plugin.py"}")')
    )
    ns: dict[str, object] = {}
    exec(compile(local_src, "grade.py", "exec"), ns)

    # Case 1: Regression failure -> 0.0 even if all F2P pass
    def case_p2p_fail(nodes: list[str], label: str) -> dict[str, str]:
        if label == "p2p":
            return {"p2p::a": "passed", "p2p::b": "failed"}
        return {"f2p::1": "passed", "f2p::2": "passed", "f2p::3": "passed"}

    ns["_run_pytest_nodes"] = case_p2p_fail
    assert ns["main"]() == 0
    assert (log_dir / "reward.txt").read_text(encoding="utf-8").strip() == "0.0"

    # Case 2: P2P pass + partial F2P (2/3) -> 0.666667
    def case_partial_f2p(nodes: list[str], label: str) -> dict[str, str]:
        if label == "p2p":
            return {"p2p::a": "passed", "p2p::b": "passed"}
        return {"f2p::1": "passed", "f2p::2": "passed", "f2p::3": "failed"}

    ns["_run_pytest_nodes"] = case_partial_f2p
    assert ns["main"]() == 0
    assert (log_dir / "reward.txt").read_text(encoding="utf-8").strip() == "0.666667"

    # Case 3: P2P pass + all F2P pass -> 1.0
    def case_all_pass(nodes: list[str], label: str) -> dict[str, str]:
        if label == "p2p":
            return {"p2p::a": "passed", "p2p::b": "passed"}
        return {"f2p::1": "passed", "f2p::2": "passed", "f2p::3": "passed"}

    ns["_run_pytest_nodes"] = case_all_pass
    assert ns["main"]() == 0
    assert (log_dir / "reward.txt").read_text(encoding="utf-8").strip() == "1.0"


def test_ast_mutant_generator_produces_distinct_valid_mutants(tmp_path: Path) -> None:
    sample = tmp_path / "mod.py"
    base_code = "def parse_size(x: str, binary: bool = False) -> int:\n    return 0\n"
    sample.write_text(base_code, encoding="utf-8")

    patch = (
        "--- a/mod.py\n"
        "+++ b/mod.py\n"
        "@@ -1,2 +1,8 @@\n"
        " def parse_size(x: str, binary: bool = False) -> int:\n"
        "-    return 0\n"
        "+    val = int(x)\n"
        "+    if val < 0:\n"
        "+        raise ValueError('negative')\n"
        "+    mult = 1024 if binary else 1000\n"
        "+    if val > 0 and binary:\n"
        "+        return val * mult\n"
        "+    return val * mult\n"
    )
    adapter = PythonClickAdapter()
    mutants = adapter.mutate_patch(tmp_path, patch, max_mutants=3)
    assert len(mutants) == 3
    assert len({m.operator for m in mutants}) >= 2
    for m in mutants:
        assert m.diff_text
        assert "mod.py" in m.mutated_files


def test_write_lf_text_and_json_extractor(tmp_path: Path) -> None:
    target = tmp_path / "script.sh"
    write_lf_text(target, "#!/bin/bash\r\necho ok\r\n")
    raw = target.read_bytes()
    assert b"\r" not in raw

    parsed = extract_json_object('Here is output:\n```json\n{"ok": true}\n```')
    assert parsed == {"ok": True}
