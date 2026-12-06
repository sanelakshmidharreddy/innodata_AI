"""Harbor v0.25.x verifier implementing Innodata piecewise reward formula."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

TESTS_DIR = Path("/tests")
LOG_DIR = Path("/logs/verifier")
REWARD_PATH = LOG_DIR / "reward.txt"
FEATURE_TEST_FILE = TESTS_DIR / "test_feature_click_command_aliases.py"

PLUGIN_CODE = """import json
from pathlib import Path

_OUTCOME_PATH = Path("/tmp/harbor_pytest_outcomes.json")
_OUTCOMES = {}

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
    args_file = Path(f"/tmp/{label}_args.txt")
    args_file.write_text("\n".join(nodes) + "\n", encoding="utf-8")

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
        f"--junitxml=/tmp/{label}_junit.xml",
        "--rootdir=/app",
        f"@{args_file}",
    ]
    env = dict(**__import__("os").environ, PYTHONPATH="/tmp")
    proc = subprocess.run(cmd, cwd="/app", env=env, capture_output=True, text=True, check=False)
    print(f"[grade.py] {label} exit={proc.returncode}")
    if proc.stdout:
        print(proc.stdout[-4000:])
    if proc.stderr:
        print(proc.stderr[-2000:], file=sys.stderr)
    if outcome_file.exists():
        return json.loads(outcome_file.read_text(encoding="utf-8"))
    return {}


def main() -> int:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    Path("/tmp/_harbor_plugin.py").write_text(PLUGIN_CODE, encoding="utf-8")

    p2p_nodes = json.loads((TESTS_DIR / "pass_to_pass.json").read_text(encoding="utf-8"))
    f2p_nodes = json.loads((TESTS_DIR / "fail_to_pass.json").read_text(encoding="utf-8"))

    p2p_outcomes = _run_pytest_nodes(p2p_nodes, "p2p") if p2p_nodes else {}
    f2p_targets = [str(FEATURE_TEST_FILE)]
    f2p_outcomes_raw = _run_pytest_nodes(f2p_targets, "f2p")

    # Normalize feature outcomes by suffix matching node id (handles /tests/... vs tests/...)
    f2p_outcomes: dict[str, str] = {}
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

    REWARD_PATH.write_text(f"{reward}\n", encoding="utf-8")
    summary = {
        "task_id": "click_command_aliases",
        "p2p_passed": p2p_passed,
        "p2p_total": len(p2p_nodes),
        "p2p_failed": p2p_failed,
        "f2p_passed": f2p_passed,
        "f2p_total": f2p_total,
        "reward": reward,
    }
    print("[grade.py] SUMMARY:", json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
