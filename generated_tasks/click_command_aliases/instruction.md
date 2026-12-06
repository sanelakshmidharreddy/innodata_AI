<!-- harbor-canary-f71de353-5dd6-4e7c-b0bb-75af31614b66 -->
# Feature: Native Command Aliases

## Overview
Implement native support for command aliases in `click.Command` and `click.Group`. This allows commands to be invoked by alternative names, improves help output readability, and enhances shell completion.

## Public API
- `click.Command(..., aliases: cabc.Sequence[str] | None = None)`
- `click.Group.add_command(cmd, name=None, *, aliases: cabc.Sequence[str] | None = None)`
- `click.Group.get_command(ctx, cmd_name)`: Resolves aliases to the target command.

## Behavioral Rules
1. **Alias Registration**: Commands can define a sequence of aliases. When adding a command to a group, if `aliases` are provided to `add_command`, they override the command's internal aliases. 
2. **Collision Detection**: `Group.add_command` must raise `ValueError` if:
   - A command name or any of its aliases matches an existing command name or alias in the group.
   - An alias is empty or contains only whitespace.
3. **Resolution**: `Group.get_command` must resolve both primary names and aliases to the correct command object.
4. **Help Output**: `Group.format_commands` must display aliases in the format `name (alias1, alias2)`.
5. **Shell Completion**: `Group.shell_complete` must include all non-hidden aliases as valid completion candidates.
6. **Hidden Commands**: If a command is marked `hidden=True`, its aliases must also be hidden from help and shell completion.

## Acceptance Criteria
- Invoking a command via an alias must execute the command with the alias name available in the context.
- Duplicate alias registration across commands must be rejected.
- Existing tests must pass without warnings.
