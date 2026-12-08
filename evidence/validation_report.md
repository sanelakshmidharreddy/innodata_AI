# Validation Evidence & Judge Audit Report

- **Generated At (UTC)**: `2026-12-06T17:35:32.651586+00:00`
- **Repository**: `https://github.com/pallets/click` @ `8.5.1`
- **Base Commit (40-char SHA)**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **LLM Provider / Model**: `gemini` / `gemini-3.1-flash-lite-preview`
- **Baseline P2P Regression Tests**: `192`

## Task Matrix Scorecard

| Task ID | Subsystem | `harbor lint` | `nop` Reward | `oracle` Reward | F2P | P2P | Repair Retries | Mutation Kill Rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `click_mutex_options` | Parameter Constraint Engine | PASS | `0.0` | `1.0` | 12 | 192 | 3 | 3/3 (100%) |
| `click_bytesize_type` | Custom Type Conversion System | PASS | `0.0` | `1.0` | 12 | 192 | 1 | 3/3 (100%) |
| `click_help_sections` | Help Formatting & Presentation | PASS | `0.0` | `1.0` | 11 | 192 | 2 | 3/3 (100%) |
| `click_command_aliases` | Command Dispatch & Shell Completion | PASS | `0.0` | `1.0` | 12 | 192 | 2 | 3/3 (100%) |
| `click_lifecycle_hooks` | Execution Lifecycle & Testing Observability | PASS | `0.0` | `1.0` | 13 | 192 | 1 | 3/3 (100%) |

> **Mutation finalization note (2026-12-08)**: The two tasks previously marked `skipped` were
> completed with real Stage 6 AST mutation runs against their existing certified packages.
> Each task produced 3 distinct mutants; all 6 were killed (exit codes 1) by the generated
> feature tests inside Docker. Raw run transcript: `evidence/logs/mutation_finish_cli.log`.
> The scorecard above is now 5/5 tasks with 15/15 mutants killed.

## Summary Metrics

- **First-Pass Yield**: 0/5 (0.0%)
- **Final Pass Rate**: 5/5 (100.0%)
- **Total Repair Retries**: 9
- **Total Pipeline Runtime**: 369.7s
