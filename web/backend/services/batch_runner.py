"""Sequential `harbor lint` batch runner (streamed by the job manager)."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from factory.config import resolve_harbor_bin  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Batch harbor lint for generated tasks")
    parser.add_argument("task_ids", nargs="+")
    args = parser.parse_args(argv)

    harbor = resolve_harbor_bin()
    print(f"[harbor] binary: {harbor}")
    results: list[tuple[str, int]] = []
    for task_id in args.task_ids:
        task_dir = ROOT / "generated_tasks" / task_id
        print(f"\n[harbor] === lint {task_id} ({task_dir}) ===")
        if not task_dir.is_dir():
            print(f"[harbor] missing task directory: {task_dir}")
            results.append((task_id, 2))
            continue
        proc = subprocess.run(
            [harbor, "lint", str(task_dir)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=900,
        )
        output = ((proc.stdout or "") + (proc.stderr or "")).strip()
        if output:
            print(output)
        print(f"[harbor] EXIT: {proc.returncode}")
        results.append((task_id, proc.returncode))

    passed = sum(1 for _, code in results if code == 0)
    print(f"\n[harbor] SUMMARY: {passed}/{len(results)} packages passed `harbor lint`")
    for task_id, code in results:
        print(f"[harbor]   {'PASS' if code == 0 else 'FAIL'}  {task_id}  exit={code}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
