"""Live AST mutation audit runner (executed as a streaming subprocess).

Reuses the factory's own mutant generator and Docker harness, so the web action
runs exactly the same mutation logic that produced evidence/mutation_report.json.
It never writes into generated_tasks/ or evidence/.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from factory.adapters import PythonClickAdapter  # noqa: E402
from factory.mutator import _build_task_docker_image, _run_mutant_in_docker  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Live AST mutation audit for one Harbor task")
    parser.add_argument("task_id")
    parser.add_argument("--image-tag", default=None)
    parser.add_argument("--max-mutants", type=int, default=3)
    args = parser.parse_args(argv)

    task_dir = ROOT / "generated_tasks" / args.task_id
    if not task_dir.is_dir():
        print(f"[mutation] task not found: {task_dir}")
        return 2

    repo_dir = ROOT / ".workspace" / "click"
    if not (repo_dir / ".git").exists():
        print(f"[mutation] baseline checkout missing at {repo_dir}")
        print("[mutation] run the factory once to create .workspace/click at the pinned base commit")
        return 2

    patch_path = task_dir / "solution" / "fix.patch"
    if not patch_path.is_file():
        print(f"[mutation] missing {patch_path}")
        return 2
    patch_text = patch_path.read_text(encoding="utf-8")

    adapter = PythonClickAdapter()
    print(f"[mutation] task        : {args.task_id}")
    print(f"[mutation] adapter     : {adapter.name} ({adapter.language}/{adapter.test_runner})")
    print(f"[mutation] baseline    : {repo_dir}")
    print(f"[mutation] patch bytes : {len(patch_text)}")

    print("[mutation] generating AST mutants from the added implementation ...")
    try:
        mutants = adapter.mutate_patch(repo_dir, patch_text, max_mutants=args.max_mutants)
    except Exception as exc:
        print(f"[mutation] mutant generation failed: {exc}")
        return 2
    if not mutants:
        print("[mutation] generator produced 0 mutants")
        return 2
    print(f"[mutation] generated {len(mutants)} mutant(s)")
    for mutant in mutants:
        print(f"[mutation]   {mutant.mutant_id}: {mutant.operator} — {mutant.description}")
        for line in mutant.diff_text.splitlines():
            if line.startswith(("+", "-", "@@")) and not line.startswith(("+++", "---")):
                print(f"[diff] {line}")

    image_tag = args.image_tag or f"web-mut-{args.task_id.lower()}"
    print(f"[mutation] docker build -t {image_tag} {task_dir / 'environment'}")
    try:
        _build_task_docker_image(task_dir, image_tag)
    except Exception as exc:
        print(f"[mutation] docker build failed: {exc}")
        return 2
    print("[mutation] image ready; running each mutant against the feature tests")

    test_filename = f"test_feature_{args.task_id}.py"
    results = []
    for mutant in mutants:
        print(f"[mutation] ▶ running {mutant.mutant_id} ({mutant.operator})")
        try:
            result = _run_mutant_in_docker(image_tag, task_dir, mutant, test_filename)
        except Exception as exc:
            print(f"[mutation] run failed for {mutant.mutant_id}: {exc}")
            results.append({"mutant_id": mutant.mutant_id, "operator": mutant.operator, "killed": False, "exit_code": None, "error": str(exc)})
            continue
        print(f"[mutation] exit code {result.exit_code}")
        if result.log_excerpt:
            print(result.log_excerpt)
        print(f"[mutation] {result.mutant_id}: {'KILLED' if result.killed else 'SURVIVED'}")
        results.append(
            {
                "mutant_id": result.mutant_id,
                "operator": result.operator,
                "killed": result.killed,
                "exit_code": result.exit_code,
            }
        )

    killed = sum(1 for item in results if item["killed"])
    summary = {"task_id": args.task_id, "killed": killed, "total": len(results), "mutants": results}
    print("[mutation] SUMMARY:", json.dumps(summary))
    return 0 if killed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
