# Technical Explanation — Track 1: Coding Task Factory (Team Thrones)

## 1. Architecture Overview

Our Coding Task Factory ([`factory.py`](factory.py)) implements a 6-stage automated pipeline built around a language-agnostic `RepoAdapter` abstraction ([`factory/adapters/base.py`](factory/adapters/base.py)):

1. **Stage 1 — Repository Analyzer ([`factory/analyzer.py`](factory/analyzer.py))**: Clones `https://github.com/pallets/click` at release tag `8.5.1`, verifies a clean git tree, records the 40-character SHA (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), indexes `src/click/*.py` via Python's `ast` module into `RepoIndex`, and collects deterministic `pass_to_pass` regression test node IDs (`192` tests spanning 17 core Click test modules).
2. **Stage 2 — Disjoint Subsystem Planner & AST Upstream Guard ([`factory/planner.py`](factory/planner.py))**: Enforces a strict 1-task-per-subsystem contract across 5 orthogonal Click subsystems and runs AST probes against `RepoIndex` to prove none of the proposed public APIs (`Option(..., mutex_group, requires)`, `click.ByteSize`, `Option(..., help_section)`, `Command(..., aliases)`, `Command.before_invoke`/`after_invoke`) exist at `base_commit`. Outputs [`evidence/diversity_matrix.json`](evidence/diversity_matrix.json).
3. **Stage 3 & 3.5 — Decoupled 2-Pass Synthesizer & Zero-Leakage Auditor ([`factory/synthesizer.py`](factory/synthesizer.py), [`factory/spec_auditor.py`](factory/spec_auditor.py))**:
   - **Pass A** generates `instruction.md` (with a leading `harbor-canary` UUID4 marker stripped automatically by Harbor's `strip_canary()`) and applies search/replace edits inside an isolated `git worktree`, exporting a verified unified diff via `git diff` into `solution/fix.patch`.
   - **Pass B** generates `tests/test_feature_<id>.py` in a separate LLM call using **only** `instruction.md` and Click's public API (never seeing `solution/fix.patch`).
   - **Zero-Leakage & Traceability Gate** extracts newly added `_private` symbols from `solution/fix.patch` and verifies zero leakage in `instruction.md`, zero raw diff markers, zero network/credential calls, and AST test-to-spec keyword traceability.
4. **Stage 4 — Harbor v0.25.x Packager ([`factory/packager.py`](factory/packager.py))**: Writes Harbor-compliant task folders (`instruction.md`, `task.toml`, `environment/Dockerfile`, `solution/solve.sh`, `solution/fix.patch`, `tests/*`) with strict UTF-8 Unix LF line endings and emits [`generated_tasks/dataset.toml`](generated_tasks/dataset.toml) using `dirhash` SHA-256 content digests.
5. **Stage 5 — Self-Healing Harbor Matrix Validator ([`factory/validator.py`](factory/validator.py))**: Executes `harbor lint`, `harbor run -a nop -k 1 --no-delete -y`, and `harbor run -a oracle -k 1 --no-delete -y`. On any failure (`lint` failure, `nop != 0.0`, `oracle != 1.0`, or `null` reward), captures verifier tracebacks and runs up to 3 automated repair iterations before logging full telemetry to [`evidence/telemetry.json`](evidence/telemetry.json).
6. **Stage 6 — Closed-Loop AST Mutation Hardening ([`factory/mutator.py`](factory/mutator.py))**: Parses newly added lines from `solution/fix.patch`, injects 3 distinct AST mutants (`condition_invert`, `boolop_flip`, `relational_flip`, `raise_removal`, `constant_tweak`), runs each broken mutant inside a container built from the task's `environment/Dockerfile`, and synthesizes targeted killing tests if any mutant survives. Results are saved in [`evidence/mutation_report.json`](evidence/mutation_report.json).

### Multi-Repository Extensibility (`factory/adapters/`)
- **Live Adapter**: `PythonClickAdapter` ([`factory/adapters/python_click.py`](factory/adapters/python_click.py)) for `pallets/click` (`pytest`).
- **Documented Adapter Scaffolds**: `TypeScriptZodAdapter` ([`factory/adapters/ts_zod.py`](factory/adapters/ts_zod.py)) for `colinhacks/zod` (`pnpm install && pnpm build`, `vitest`) and `CppJsonCppAdapter` ([`factory/adapters/cpp_jsoncpp.py`](factory/adapters/cpp_jsoncpp.py)) for `open-source-parsers/jsoncpp` (CMake + `ctest`).

---

## 2. Core Design Decisions & Assumptions

- **Baseline Commit Selection (`pallets/click` tag `8.5.1`)**: Checked out stable release tag `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`). Verified inside `python:3.12-slim` with `git` and `less` installed that `pytest -q -p no:randomly` passes with `0` baseline failures (`2434 passed, 24 skipped, 31000 deselected, 1 xfailed`), and all `192` selected `pass_to_pass` tests pass (`0` skipped, `0` failed).
- **Harbor v0.25.0 Shared Verifier & Lint Compliance**: Harbor `0.25.0` defaults tasks without `[verifier]` mode overrides to `shared` vs `separate` checks (`shared-verifier` lint rule). Because the verifier must grade edits made by the agent in `/app`, every `task.toml` sets `[verifier] environment_mode = "shared"` (omitting `[verifier.environment]`) and configures `[metadata.harbor.lint] ignore = ["shared-verifier"]`, allowing `harbor lint` to pass with exit code `0`.
- **Innodata Piecewise Grading Without Premature Exit**: `tests/test.sh` delegates directly to `python3 /tests/grade.py` without `set -e` aborting on `nop` pytest failures. `grade.py` runs `pass_to_pass.json` and `fail_to_pass.json` via `subprocess.run(..., check=False)`, writes the single float reward (`0.0` if any P2P fails, `1.0` if all F2P pass, else `round(passed_f2p / total_f2p, 6)`) to `/logs/verifier/reward.txt`, and exits `0`.
- **Exact Dependency Pinning & Zero-Warning Compliance**: Every `Dockerfile` uses `python:3.12-slim`, installs `git` and `less`, installs Click editable (`pip install --no-cache-dir -e .`), and pins `pytest==8.4.1` to satisfy `unpinned-python-dependency`. Because Click's `pyproject.toml` sets `filterwarnings = ["error"]`, all generated patches and tests run warning-free.
- **Windows-to-Linux LF Discipline**: All generated shell scripts, unified diffs, Dockerfiles, Python files, JSON, and TOML files are written with explicit UTF-8 and `newline="\n"` via `write_lf_text()` so Linux containers never encounter `\r\n` errors.

---

## 3. Reused Components & Declared Models / Tools

Per hackathon transparency rules, all external models, frameworks, and tools used in building and running the pipeline are declared below:

- **LLM APIs & Models Used by Pipeline**:
  - Google Gemini Developer API (`GEMINI_API_KEY`, read solely from environment / gitignored `.env`): the model recorded for the final certification build is `gemini-3.1-flash-lite-preview` (see `evidence/telemetry.json`), with a configured fallback chain (`gemini-3.6-flash`, `gemini-3.5-flash`, `gemini-3-flash-preview`) and bounded thinking budget (`thinkingBudget: 1024`, `responseMimeType: "application/json"`).
  - `LLMClient` ([`factory/config.py`](factory/config.py)) also supports `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, and local CLI backends (`claude`, `gemini`, `codex`) via `--provider`.
- **Reused Open-Source Components & Tools**:
  - **Harbor CLI `0.25.0`** (`harbor==0.25.0`, `dirhash`, `scantree`) for task linting, container orchestration, `nop`/`oracle` trials, and dataset hashing.
  - **Docker Engine `29.7.2`** (Docker Desktop Linux containers) with `python:3.12-slim` base image.
  - **pallets/click `8.5.1`** (`BSD-3-Clause`) as the target repository.
  - **Python Standard Library & Libraries**: `ast`, `difflib`, `subprocess`, `pytest` (`8.4.1` in containers; `9.1.1` host unit tests), `pydantic`, `python-dotenv`, `requests`.

---

## 4. Task Variation Strategy

Instead of rewording similar tasks, `planner.py` assigns each of the 5 tasks to a distinct Click architectural subsystem:

| Task ID | Subsystem | Modified Modules | Core Mechanism |
| --- | --- | --- | --- |
| `click_mutex_options` | Parameter Constraint Engine | `core.py`, `decorators.py` | Post-parse `ParameterSource`-aware `mutex_group` & `requires` validation |
| `click_bytesize_type` | Custom Type Conversion System | `types.py`, `__init__.py` | `click.ByteSize` `ParamType` parsing SI/IEC units & bounds |
| `click_help_sections` | Help Formatting & Presentation | `core.py`, `formatting.py` | Deterministic `help_section` grouping in `Command.format_options` |
| `click_command_aliases` | Command Dispatch & Shell Completion | `core.py`, `shell_completion.py` | Group alias lookup, collision `ValueError`, help & completion exposure |
| `click_lifecycle_hooks` | Execution Lifecycle & Testing Observability | `core.py`, `testing.py` | `before_invoke` / `after_invoke` FIFO decorators & result transform |

---

## 5. Validation Evidence, Failure Cases Encountered & Mutation Proof

### Real Failure Cases Observed & Automated Self-Healing Fixes
During development and automated factory runs, the pipeline encountered and resolved several real failure modes (preserved transparently in `evidence/telemetry.json` and logs):
1. **Click Light-Imports Enforcement (`click_bytesize_type`)**: Attempt 1 placed `import math` at the top of `src/click/types.py`, causing `tests/test_imports.py::test_light_imports` (a baseline `pass_to_pass` test) to fail (`reward=0.0`). The self-healing repair loop moved `import math` inside `convert()` and fixed `get_metavar(self, param, ctx=None)`, converging to `nop=0.0, oracle=1.0` in 1 retry.
2. **Baseline Test Leakage into `fail_to_pass` (`click_help_sections`)**: Attempt 1 included a test expecting `TypeError` for `help_section` on baseline, or backward-compatibility tests that passed on unmodified Click `8.5.1` (`nop > 0.0`). Strengthening the `harbor_nop` diagnostics in `validator.py` enabled the repair loop to replace non-discriminating tests so `nop=0.0` holds strictly.
3. **`ParameterSource` Enum & `parse_args` Validation (`click_mutex_options`)**: Initial synthesis placed validation before `UNSET` normalization and mischecked `ParameterSource` values; 3 bounded repair iterations resolved parameter source filtering (`COMMANDLINE`, `ENVIRONMENT`, `DEFAULT_MAP` vs `DEFAULT`), reaching `oracle=1.0`.
4. **Traceback Tail Ordering Fix in `validator.py`**: Early runs appended `trial.log` after `test-stdout.txt`, truncating pytest `FAILURES` in the repair prompt. Updating `_parse_harbor_reward` to place `test-stdout.txt`'s `[grade.py] f2p` tail at the end resolved `click_command_aliases` (2 retries) and `click_lifecycle_hooks` (1 retry) to `oracle=1.0`.

### Closed-Loop Mutation Testing Proof
- Executed real AST mutant injection inside Docker containers built from each task's `environment/Dockerfile` across all 5 tasks (**15/15 mutants killed, 100%**):
  - `click_mutex_options`: **3/3 (100%) killed** (`condition_invert`, `boolop_flip`, `relational_flip`)
  - `click_bytesize_type`: **3/3 (100%) killed** (`condition_invert`, `boolop_flip`, `relational_flip`)
  - `click_help_sections`: **3/3 (100%) killed** (`condition_invert`, `relational_flip`, `condition_invert`)
  - `click_command_aliases`: **3/3 (100%) killed** (`condition_invert`, `relational_flip`, `boolop_flip`)
  - `click_lifecycle_hooks`: **3/3 (100%) killed** (`condition_invert`, `relational_flip`, `condition_invert`)
- Earlier pilot runs of `click_mutex_options` also demonstrated closed-loop test synthesis (`67% -> 100%` in 1 hardening round).
- **Transparent finalization note**: the last two tasks were initially finalized with `--skip-mutation` under the first submission cutoff. On 2026-12-08, Stage 6 was re-run against their already-certified packages (no resynthesis, no artifact changes) using `factory.mutator.run_closed_loop_mutation_hardening`; all 6 mutants were killed. The merged report is in `evidence/mutation_report.json` and the raw transcript is `evidence/logs/mutation_finish_cli.log`.
