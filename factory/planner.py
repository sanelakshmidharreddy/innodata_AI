"""Stage 2: AST-enforced disjoint subsystem planner + upstream existence guard."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from factory.adapters.base import RepoIndex
from factory.config import write_lf_text


@dataclass
class UpstreamProbe:
    """Single symbol/parameter absence check against RepoIndex."""

    kind: str  # "class" | "param" | "method" | "export"
    target: str
    name: str
    method_name: str | None = None


@dataclass
class FeatureBlueprint:
    """Orthogonal subsystem task blueprint."""

    task_id: str
    subsystem: str
    title: str
    target_files: list[str]
    primary_behavior: str
    required_public_api: list[str]
    edge_cases: list[str]
    probes: list[UpstreamProbe] = field(default_factory=list)
    traceability_keywords: list[str] = field(default_factory=list)


CLICK_SUBSYSTEM_BLUEPRINTS: list[FeatureBlueprint] = [
    FeatureBlueprint(
        task_id="click_mutex_options",
        subsystem="Parameter Constraint Engine",
        title="Mutually Exclusive Option Groups & Conditional Option Requirements",
        target_files=["src/click/core.py", "src/click/decorators.py"],
        primary_behavior=(
            "Add declarative `mutex_group: str | None = None` and `requires: cabc.Sequence[str] | None = None` "
            "(also supporting str normalized or Sequence[str]) parameters on `click.Option` (and usable via `@click.option()`). "
            "Validate after parameter parsing so values supplied solely via `ParameterSource.DEFAULT` (or `None` when not explicitly provided) "
            "do NOT trigger mutual-exclusion conflicts and do NOT satisfy `requires` constraints, whereas `COMMANDLINE`, `ENVIRONMENT`, or `DEFAULT_MAP` "
            "provided values DO count as active. Raise clear `click.UsageError` messages naming the conflicting or missing option(s)."
        ),
        required_public_api=[
            "Option(..., mutex_group: str | None = None, requires: cabc.Sequence[str] | None = None)",
            "@click.option(..., mutex_group=..., requires=...)",
            "click.UsageError raised on mutex conflict or missing required dependency",
            "ParameterSource.DEFAULT values excluded from conflict/satisfaction",
        ],
        edge_cases=[
            "Flag options (is_flag=True) with default=False only count when explicitly set via CLI/env/default_map, not default",
            "Option in a mutex_group coexisting with another option in the same group whose source is ParameterSource.DEFAULT",
            "Two or more options in different mutex_groups do not conflict with each other",
            "requires referencing either Python parameter name or option flag name, raising UsageError when missing or only defaulted",
            "Interaction with --help (must still render --help cleanly without triggering mutex/requires validation)",
            "to_info_dict() or Option attributes expose mutex_group / requires cleanly without breaking existing tests",
        ],
        probes=[
            UpstreamProbe(kind="param", target="Option", name="mutex_group", method_name="__init__"),
            UpstreamProbe(kind="param", target="Option", name="requires", method_name="__init__"),
        ],
        traceability_keywords=["mutex_group", "requires", "UsageError", "ParameterSource"],
    ),
    FeatureBlueprint(
        task_id="click_bytesize_type",
        subsystem="Custom Type Conversion System",
        title="ByteSize ParamType with Decimal/IEC Units and Bounds Validation",
        target_files=["src/click/types.py", "src/click/__init__.py"],
        primary_behavior=(
            "Add `click.ByteSize(min_bytes: int | None = None, max_bytes: int | None = None, binary: bool = False)` "
            "subclassing `click.ParamType` (with `name = 'bytesize'`) and export `ByteSize` from `click` (`src/click/__init__.py` "
            "and `src/click/types.py`). Convert human-readable byte sizes such as '512', '512B', '4KB', '2MiB', '1.5GB', '1TiB' "
            "(case-insensitive, optional whitespace between number and unit, integer or decimal float mantissa) into integer byte counts. "
            "Distinguish decimal SI units (KB=1000, MB=1000**2, GB=1000**3, TB=1000**4, PB=1000**5) vs IEC binary units "
            "(KiB=1024, MiB=1024**2, GiB=1024**3, TiB=1024**4, PiB=1024**5), and treat SI prefixes (KB/MB/GB/TB/PB and shorthand K/M/G/T/P) "
            "as powers of 1024 when `binary=True` (and 1000 when `binary=False`). Enforce `min_bytes` and `max_bytes` bounds, "
            "raise `ValueError` in `__init__` if `min_bytes < 0` or `max_bytes < 0` or `min_bytes > max_bytes`, and call `self.fail(...)` "
            "on negative, empty, non-finite, unknown-unit, or out-of-range inputs."
        ),
        required_public_api=[
            "class click.ByteSize(ParamType)",
            "ByteSize(min_bytes: int | None = None, max_bytes: int | None = None, binary: bool = False)",
            "ByteSize.convert(value, param, ctx) -> int",
            "click.ByteSize exported in click.__all__ / click.__init__",
        ],
        edge_cases=[
            "Already-int values (e.g. from defaults) validated against bounds and non-negativity (reject bool)",
            "Whitespace tolerance like ' 1.5 MiB ' and case-insensitivity like '4kb' / '2mib'",
            "Fractional bytes rounded or truncated deterministically (int(round(...)) or int(...); document exact behavior clearly in spec)",
            "min_bytes and max_bytes inclusive boundary checks",
            "Negative inputs like '-5KB', unknown units like '10XB', and invalid min_bytes > max_bytes",
            "get_metavar / to_info_dict compatibility with Click's help and info inspection",
        ],
        probes=[
            UpstreamProbe(kind="class", target="ByteSize", name="ByteSize"),
            UpstreamProbe(kind="export", target="click", name="ByteSize"),
        ],
        traceability_keywords=["ByteSize", "min_bytes", "max_bytes", "binary", "1024", "1000"],
    ),
    FeatureBlueprint(
        task_id="click_help_sections",
        subsystem="Help Formatting & Presentation",
        title="Declarative Option Grouping into Named Help Sections",
        target_files=["src/click/core.py", "src/click/formatting.py"],
        primary_behavior=(
            "Add `help_section: str | None = None` on `click.Option` (and supported via `@click.option(..., help_section=...)`). "
            "When rendering command help (`Command.format_options`), options with a non-empty `help_section` are grouped under dedicated "
            "named section headers (`with formatter.section(section_name):`) in deterministic first-seen section order, while options "
            "with `help_section=None` remain under the standard `'Options'` section (and `--help` option remains included cleanly). "
            "Preserve `hidden=True` (hidden options are not shown and an entirely-hidden custom section must NOT render an empty section header), "
            "and preserve existing `HelpFormatter` column alignment, wrapping, and indentation."
        ),
        required_public_api=[
            "Option(..., help_section: str | None = None)",
            "@click.option(..., help_section=...)",
            "Command.format_options(ctx, formatter) grouping by help_section",
        ],
        edge_cases=[
            "Deterministic first-seen section ordering across multiple custom sections",
            "Ungrouped options stay under standard Options section (including --help)",
            "Custom section containing ONLY hidden=True options must not render an empty header",
            "Backward compatibility: commands with no help_section produce identical help output to baseline",
            "Long option names / help descriptions still wrap cleanly via HelpFormatter.write_dl()",
        ],
        probes=[
            UpstreamProbe(kind="param", target="Option", name="help_section", method_name="__init__"),
        ],
        traceability_keywords=["help_section", "Options", "hidden", "--help"],
    ),
    FeatureBlueprint(
        task_id="click_command_aliases",
        subsystem="Command Dispatch & Shell Completion",
        title="Native Command Aliases in Group Dispatch, Help, and Shell Completion",
        target_files=["src/click/core.py", "src/click/shell_completion.py"],
        primary_behavior=(
            "Add native `aliases: cabc.Sequence[str] | None = None` support on `click.Command` (and `@group.command(..., aliases=...)`, "
            "`@group.group(..., aliases=...)`, and optional `aliases` parameter or preservation on `Group.add_command`). "
            "Resolve aliases transparently in `Group.get_command(ctx, cmd_name)` returning the target command; reject duplicate/colliding "
            "command names or aliases within the same `Group` with `ValueError` (including self-collision with command's own name or empty/whitespace alias); "
            "display aliases cleanly in `Group.format_commands()` help output (e.g. `deploy (d, dep)`); and include visible command aliases in "
            "`Group.shell_complete` completion candidates while omitting `hidden=True` commands."
        ),
        required_public_api=[
            "Command(..., aliases: cabc.Sequence[str] | None = None)",
            "Group.add_command(cmd, name=None, *, aliases=None) or Command.aliases preserved",
            "Group.get_command(ctx, cmd_name) resolves aliases",
            "ValueError on duplicate command name / alias collision",
            "Group.format_commands() and Group.shell_complete() include aliases",
        ],
        edge_cases=[
            "Invoking a command via its alias executes it with ctx.info_name reflecting the invoked alias (or canonical behavior)",
            "Duplicate alias registered across two commands or matching an existing command name raises ValueError",
            "Hidden command aliases are not displayed in --help and not offered by shell_complete",
            "Sub-groups (nested Group with aliases) resolve and propagate shell completion cleanly",
            "Command with no aliases formats help identically to baseline",
        ],
        probes=[
            UpstreamProbe(kind="param", target="Command", name="aliases", method_name="__init__"),
        ],
        traceability_keywords=["aliases", "get_command", "ValueError", "shell_complete", "format_commands"],
    ),
    FeatureBlueprint(
        task_id="click_lifecycle_hooks",
        subsystem="Execution Lifecycle & Testing Observability",
        title="Command Execution Lifecycle Hooks (before_invoke / after_invoke)",
        target_files=["src/click/core.py", "src/click/testing.py"],
        primary_behavior=(
            "Add execution lifecycle hooks to `click.Command`: `before_invoke(func)` and `after_invoke(func)` registration methods "
            "that work both as decorators (`@cmd.before_invoke`, `@cmd.after_invoke`) and direct method calls returning the registered function. "
            "`before_invoke` hooks run in FIFO registration order receiving `(ctx,)` immediately before the command's callback (and after parameter parsing/context setup). "
            "`after_invoke` hooks run in FIFO registration order receiving `(ctx, result)` after the command callback succeeds; if an `after_invoke` hook "
            "returns a non-`None` value, that value becomes the updated `result` passed to subsequent `after_invoke` hooks and returned from `Command.invoke` "
            "(if it returns `None`, keep the existing `result` unchanged — or document exact transform semantics clearly!). "
            "Exceptions raised inside the command callback (including `ClickException`, `Exit`, `Abort`, or `RuntimeError`) propagate cleanly without running `after_invoke` hooks and without swallowing exceptions. "
            "Ensure `CliRunner.invoke(..., standalone_mode=False)` returns the transformed result cleanly."
        ),
        required_public_api=[
            "Command.before_invoke(func) decorator/method",
            "Command.after_invoke(func) decorator/method",
            "before_invoke receives (ctx) in FIFO order before callback",
            "after_invoke receives (ctx, result) in FIFO order after callback; non-None return transforms result",
        ],
        edge_cases=[
            "Multiple before_invoke and after_invoke hooks execute strictly in FIFO registration order",
            "after_invoke returning None preserves current result; returning a non-None value replaces result for downstream hooks and caller",
            "Callback raising ClickException / click.Exit / RuntimeError skips after_invoke hooks and propagates cleanly",
            "before_invoke raising Abort / UsageError aborts before callback runs",
            "Works for both Command and Group (group hooks run around group callback invocation)",
            "CliRunner.invoke(..., standalone_mode=False) observes transformed return_value",
        ],
        probes=[
            UpstreamProbe(kind="method", target="Command", name="before_invoke"),
            UpstreamProbe(kind="method", target="Command", name="after_invoke"),
        ],
        traceability_keywords=["before_invoke", "after_invoke", "standalone_mode", "ClickException"],
    ),
]


def check_upstream_absence(index: RepoIndex, bp: FeatureBlueprint) -> dict[str, Any]:
    """Verify via AST RepoIndex that none of the proposed APIs already exist upstream."""
    collisions: list[str] = []
    checks: list[dict[str, Any]] = []
    for probe in bp.probes:
        exists = False
        if probe.kind == "class":
            exists = index.has_class(probe.name)
        elif probe.kind == "function":
            exists = index.has_function(probe.name)
        elif probe.kind == "method":
            exists = index.has_method(probe.target, probe.name)
        elif probe.kind == "param":
            exists = index.has_param(probe.target, probe.name, method_name=probe.method_name)
        elif probe.kind == "export":
            exists = index.has_export(probe.name)
        checks.append(
            {
                "kind": probe.kind,
                "target": probe.target,
                "name": probe.name,
                "method": probe.method_name,
                "exists_upstream": exists,
            }
        )
        if exists:
            collisions.append(f"{probe.kind}:{probe.target}.{probe.name}")

    return {
        "task_id": bp.task_id,
        "upstream_absent": len(collisions) == 0,
        "collisions": collisions,
        "checks": checks,
    }


def plan_tasks(
    index: RepoIndex,
    *,
    count: int = 5,
    tasks_filter: list[str] | None = None,
    evidence_dir: Path | None = None,
) -> list[FeatureBlueprint]:
    """Select orthogonal feature blueprints, enforce upstream absence, and write diversity_matrix.json."""
    selected = list(CLICK_SUBSYSTEM_BLUEPRINTS)
    if tasks_filter:
        wanted = {t.strip() for t in tasks_filter if t.strip()}
        selected = [bp for bp in selected if bp.task_id in wanted]
        missing = wanted - {bp.task_id for bp in selected}
        if missing:
            raise ValueError(f"Unknown task IDs in --tasks: {sorted(missing)}")
    else:
        selected = selected[:count]

    subsystems_seen: set[str] = set()
    guard_results: list[dict[str, Any]] = []
    for bp in selected:
        if bp.subsystem in subsystems_seen:
            raise RuntimeError(f"Duplicate subsystem detected: {bp.subsystem}")
        subsystems_seen.add(bp.subsystem)
        guard = check_upstream_absence(index, bp)
        if not guard["upstream_absent"]:
            raise RuntimeError(
                f"Upstream existence guard failed for {bp.task_id}: {guard['collisions']}"
            )
        guard_results.append(guard)

    # Compute pairwise subsystem & API keyword overlap matrix
    pairwise: list[dict[str, Any]] = []
    for i, a in enumerate(selected):
        for b in selected[i + 1 :]:
            kw_overlap = sorted(set(a.traceability_keywords) & set(b.traceability_keywords))
            file_overlap = sorted(set(a.target_files) & set(b.target_files))
            pairwise.append(
                {
                    "pair": [a.task_id, b.task_id],
                    "disjoint_subsystems": a.subsystem != b.subsystem,
                    "shared_target_files": file_overlap,
                    "shared_api_keywords": kw_overlap,
                    "behavioral_overlap_score": len(kw_overlap),
                }
            )

    matrix = {
        "repository": index.repo_name,
        "base_commit": index.base_commit,
        "total_tasks": len(selected),
        "unique_subsystems": len(subsystems_seen),
        "all_upstream_absent": all(g["upstream_absent"] for g in guard_results),
        "tasks": [
            {
                "task_id": bp.task_id,
                "subsystem": bp.subsystem,
                "title": bp.title,
                "target_files": bp.target_files,
                "required_public_api": bp.required_public_api,
                "upstream_guard": guard,
            }
            for bp, guard in zip(selected, guard_results)
        ],
        "pairwise_diversity": pairwise,
    }

    if evidence_dir is not None:
        evidence_dir.mkdir(parents=True, exist_ok=True)
        write_lf_text(
            evidence_dir / "diversity_matrix.json",
            json.dumps(matrix, indent=2) + "\n",
        )

    return selected
