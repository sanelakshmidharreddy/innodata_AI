<!-- harbor-canary-4241e6ed-bd75-49ae-8966-6e1792f37e19 -->
# Task: Implement Command Execution Lifecycle Hooks

## Overview
Enhance `click.Command` to support `before_invoke` and `after_invoke` lifecycle hooks. These hooks allow developers to register functions that execute immediately before and after a command's primary callback, enabling cross-cutting concerns like logging, telemetry, or result transformation.

## Public API
- `Command.before_invoke(func)`: Registers a hook to run before the command callback. Receives `(ctx,)`.
- `Command.after_invoke(func)`: Registers a hook to run after the command callback. Receives `(ctx, result)`.

## Behavioral Rules
1. **Registration**: Both methods act as decorators and direct function calls, returning the registered function.
2. **Execution Order**: Hooks execute in strict FIFO (First-In-First-Out) registration order.
3. **Result Transformation**: `after_invoke` hooks receive the current result. If a hook returns a non-`None` value, that value replaces the result for subsequent hooks and the final return value of `invoke`.
4. **Exception Handling**: If the command callback raises an exception (e.g., `ClickException`, `Exit`, `Abort`), `after_invoke` hooks are skipped, and the exception propagates normally.
5. **Scope**: Hooks apply to both `Command` and `Group` objects. For `Group`, hooks execute around the group's own callback invocation.
6. **Observability**: `CliRunner.invoke` must correctly return the final transformed result when `standalone_mode=False`.

## Acceptance Criteria
- Zero Python/Deprecation/User warnings.
- Hooks must not swallow exceptions.
- `after_invoke` must only transform the result if it returns a non-`None` value.
