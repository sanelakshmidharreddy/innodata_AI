"""Stage 3.5: Blind-Spec Zero-Leakage Diff Scanner & Test-to-Spec Traceability Gate."""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field

from factory.config import LLMClient
from factory.planner import FeatureBlueprint


@dataclass
class AuditReport:
    task_id: str
    passed: bool
    canary_present: bool
    leaked_private_symbols: list[str] = field(default_factory=list)
    diff_artifacts_found: list[str] = field(default_factory=list)
    security_flags: list[str] = field(default_factory=list)
    test_count: int = 0
    traceability: dict[str, list[str]] = field(default_factory=dict)
    unmapped_tests: list[str] = field(default_factory=list)


def extract_added_private_symbols(patch_text: str) -> set[str]:
    """Extract newly added private/internal identifiers (`_...`) from a git diff."""
    privates: set[str] = set()
    for line in patch_text.splitlines():
        if not line.startswith("+") or line.startswith("+++"):
            continue
        code = line[1:]
        for m in re.finditer(r"\bdef\s+(_[A-Za-z0-9_]+)\b", code):
            name = m.group(1)
            if not (name.startswith("__") and name.endswith("__")):
                privates.add(name)
        for m in re.finditer(r"\bclass\s+(_[A-Za-z0-9_]+)\b", code):
            privates.add(m.group(1))
        for m in re.finditer(r"\bself\.(_[A-Za-z0-9_]+)\s*=", code):
            privates.add(m.group(1))
    return privates


def audit_task_artifacts(
    bp: FeatureBlueprint,
    instruction_md: str,
    fix_patch: str,
    test_code: str,
    canary_guid: str,
) -> AuditReport:
    """Verify zero solution leakage, canary presence, security hygiene, and traceability."""
    canary_present = canary_guid in instruction_md

    # 1. Zero-leakage scan against newly added private symbols
    added_privates = extract_added_private_symbols(fix_patch)
    leaked = sorted(
        sym for sym in added_privates
        if re.search(rf"\b{re.escape(sym)}\b", instruction_md)
    )

    # 2. Check for raw diff/patch leakage in instruction.md
    diff_artifacts = []
    for marker in ("diff --git", "solution/fix.patch", "PATCH_EOF", "@@ -"):
        if marker in instruction_md:
            diff_artifacts.append(marker)

    # 3. Security / network / credential check on patch + tests
    security_flags = []
    combined = fix_patch + "\n" + test_code
    for forbidden in (r"\brequests\.", r"\burllib\.request", r"\bsocket\.connect", r"sk-[A-Za-z0-9]{20,}", r"AIza[0-9A-Za-z_-]{30,}"):
        if re.search(forbidden, combined):
            security_flags.append(forbidden)

    # 4. Test-to-spec traceability via AST
    tree = ast.parse(test_code)
    spec_lower = instruction_md.lower()
    spec_tokens = set(re.findall(r"[a-z_][a-z0-9_]{2,}", spec_lower))
    keywords = [kw.lower() for kw in bp.traceability_keywords]

    traceability: dict[str, list[str]] = {}
    unmapped: list[str] = []
    test_count = 0

    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            test_count += 1
            fn_src = ast.get_source_segment(test_code, node) or node.name
            fn_lower = fn_src.lower()
            matched = [kw for kw in keywords if kw in fn_lower]
            if not matched:
                fn_tokens = set(re.findall(r"[a-z_][a-z0-9_]{3,}", fn_lower))
                overlap = sorted((fn_tokens & spec_tokens) - {"click", "test", "assert", "runner", "invoke", "result", "none", "true", "false"})
                matched = overlap[:5]
            traceability[node.name] = matched
            if not matched:
                unmapped.append(node.name)

    passed = (
        canary_present
        and not leaked
        and not diff_artifacts
        and not security_flags
        and test_count >= 8
    )
    return AuditReport(
        task_id=bp.task_id,
        passed=passed,
        canary_present=canary_present,
        leaked_private_symbols=leaked,
        diff_artifacts_found=diff_artifacts,
        security_flags=security_flags,
        test_count=test_count,
        traceability=traceability,
        unmapped_tests=unmapped,
    )


def sanitize_instruction_if_needed(
    llm: LLMClient,
    bp: FeatureBlueprint,
    instruction_md: str,
    report: AuditReport,
) -> str:
    """If private symbols or diff markers leaked into instruction.md, rewrite cleanly."""
    if not report.leaked_private_symbols and not report.diff_artifacts_found:
        return instruction_md

    prompt = (
        f"Rewrite the following specification (`instruction.md`) for `{bp.task_id}` to REMOVE "
        f"all leaked internal identifiers {report.leaked_private_symbols} and diff markers "
        f"{report.diff_artifacts_found}. Preserve all public API contracts, edge cases, acceptance "
        f"criteria, and the exact canary comment.\n\n{instruction_md}\n\n"
        'Return ONLY a JSON object: {"instruction_md": "<cleaned markdown>"}'
    )
    res = llm.generate_json(prompt, stage="spec_sanitize", task_id=bp.task_id, temperature=0.1)
    cleaned = str(res.get("instruction_md", "")).strip()
    return cleaned or instruction_md
