<!-- harbor-canary-54f4508b-3f27-4bd1-afb4-978edf0f7da4 -->
# Task: Implement Declarative Option Grouping into Named Help Sections

## Overview
Enhance Click's help output by allowing developers to group command-line options into named sections. This improves readability for complex CLI tools with many parameters.

## Public API
- `click.Option(..., help_section: str | None = None)`
- `@click.option(..., help_section=...)`

## Behavioral Specification
1. **Grouping**: Options with a `help_section` string are grouped under a header matching that string. Options without a `help_section` (or `None`) are grouped under the default "Options" header.
2. **Ordering**: Sections must appear in the order the first option belonging to that section is encountered in the command definition.
3. **Hidden Options**: Options with `hidden=True` must be excluded from help output entirely. If a custom section contains only hidden options, the section header must not be rendered.
4. **Compatibility**: Commands that do not use `help_section` must produce identical help output to existing behavior.
5. **Formatting**: All standard `HelpFormatter` behaviors (wrapping, column alignment, indentation) must be preserved for grouped options.

## Acceptance Criteria
- The `--help` output correctly displays custom sections.
- The default "Options" section remains the fallback for ungrouped options.
- Empty sections (containing only hidden options) are suppressed.
- No Python warnings are emitted during execution.
- All existing Click tests pass.
