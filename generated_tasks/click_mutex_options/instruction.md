<!-- harbor-canary-64c4adbd-4a3f-4759-b463-648a74711fa8 -->
# Task: Implement Mutually Exclusive and Required Option Groups

## Overview
Enhance `click.Option` to support declarative mutual exclusion and conditional requirements. This allows developers to define complex parameter constraints directly in the `@click.option` decorator.

## Public API
- `click.Option(..., mutex_group: str | None = None, requires: cabc.Sequence[str] | None = None)`
- `@click.option(..., mutex_group=..., requires=...)`

## Behavioral Rules
1. **Validation Timing**: Constraints must be validated after all parameters are parsed.
2. **Source Awareness**: Only values provided via `COMMANDLINE`, `ENVIRONMENT`, or `DEFAULT_MAP` are considered "active". Values originating from `ParameterSource.DEFAULT` (or unset) are ignored for constraint purposes.
3. **Mutex Groups**: If multiple options in the same `mutex_group` are active, raise a `click.UsageError`.
4. **Requires**: If an option is active, all options listed in its `requires` sequence must also be active. Raise `click.UsageError` if any dependency is missing.
5. **Naming**: `requires` can reference either the Python parameter name or the option flag name (e.g., `--foo`).
6. **Help**: Constraints must not interfere with `--help` output.

## Acceptance Criteria
- Zero Python/Deprecation/User warnings.
- `click.UsageError` messages must clearly identify the conflicting or missing options.
- Flag options (`is_flag=True`) with `default=False` are only active if explicitly set.
- Options in different `mutex_group`s do not conflict.
- Existing Click tests must pass.
