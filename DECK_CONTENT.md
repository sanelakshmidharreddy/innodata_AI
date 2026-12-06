# Slide Deck Content — Innodata AI Hackathon 2026 (Track 1 Only)

> Strict Track 1 scope (`Coding Task Factory`). Maps cleanly to all 11 slides of `Innodata _ IDEA SUBMISSION.pptx`.

---

## Slide 1 — Title & Team
- **Event**: Innodata AI Hackathon 2026 — Track 1: Coding Task Factory
- **Team Name**: Team Thrones (*"Fight for the Freedom and Justices in solutions"*)
- **Team Leader**: S. Lakshmidhar Reddy (`sanelakshmidharreddy@gmail.com`)
- **Problem Statement**: Manual coding benchmark creation is slow, prone to data leakage, and rarely verifies whether tests actually catch broken code or protect existing behavior. We built an automated, Harbor v0.25.x-compliant Coding Task Factory that turns a clean open-source repository into validated, mutation-hardened feature-development benchmarks from one command.

---

## Slide 2 — Brief About the Idea
- **What We Built**: A reusable 6-stage Coding Task Factory (`factory.py`) that ingests a clean baseline commit (`pallets/click` tag `8.5.1`, `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and autonomously generates 5 orthogonal, Harbor-certified feature-development task packages.
- **End-to-End Automation**:
  1. AST codebase indexing & verified baseline `pass_to_pass` extraction (`192` regression tests).
  2. Disjoint 5-subsystem planning + AST upstream-absence verification.
  3. Decoupled 2-pass synthesis (`instruction.md` + `fix.patch` in an isolated git worktree; blind `pytest` suite from `instruction.md` only) + zero-leakage auditor.
  4. Harbor v0.25.x packaging (`harbor lint`), `nop` (`0.0`) & `oracle` (`1.0`) container validation with bounded self-healing retries.
  5. Closed-loop AST mutation testing inside Docker (`3/3` mutants killed on tested tasks).

---

## Slide 3 — Opportunity & USP
- **Why Existing Approaches Fall Short**: Hand-crafted tasks do not scale; single-pass LLM generators leak implementation details into prompts and produce weak tests that pass on buggy code or break existing regression tests.
- **Our Differentiating USPs**:
  1. **AST Disjoint Subsystem Variation + Upstream Guard**: Guarantees 5 genuinely distinct architectural features absent at `base_commit`.
  2. **Decoupled Blind-Spec Synthesis + Canary GUID**: Test synthesis never reads `fix.patch`, enforced by an automated private-symbol leakage scanner.
  3. **Self-Healing Harbor Validation Engine**: Automatically diagnoses Docker `nop`/`oracle` tracebacks and repairs patches/tests in bounded retries.
  4. **Closed-Loop Mutation-Guided Test Hardening**: Injects AST mutants of newly added code inside Docker to prove feature tests fail on broken implementations.
  5. **"Run Everywhere" Harbor Packaging**: Single `generated_tasks/dataset.toml` runnable locally, directly from GitHub (`--repo`), or on cloud sandboxes.

---

## Slide 4 — List of Features
- **Single-Command CLI**: `python factory.py --repo https://github.com/pallets/click --ref 8.5.1 --count 5 --out ./generated_tasks`
- **Pluggable `RepoAdapter` Interface**: Full live implementation for `pallets/click` (`pytest`) + documented scaffolds for `colinhacks/zod` (`vitest`) and `open-source-parsers/jsoncpp` (`ctest`).
- **Automated Harbor v0.25.x Contract**: `task.toml` (`environment_mode = "shared"`), `environment/Dockerfile` (`python:3.12-slim` + `git` + `less`), inline heredoc `solution/solve.sh`, and Innodata piecewise `tests/grade.py`.
- **Full Audit Evidence**: Machine-readable `telemetry.json`, `diversity_matrix.json`, `mutation_report.json`, and raw Harbor `nop`/`oracle` trial logs under `evidence/logs/`.

---

## Slide 5 — Process Flow
```text
[Local Repo @ Pinned Commit]
   --> (1) AST Analyzer & Baseline P2P Freeze (192 tests)
   --> (2) Disjoint 5-Subsystem Planner + Upstream Guard (diversity_matrix.json)
   --> (3) Pass A: Spec + Git Worktree Patch | Pass B: Blind Test Suite
   --> (3.5) Zero-Leakage & Traceability Auditor + Canary GUID
   --> (4) Harbor v0.25.x Packager + `harbor lint`
   --> (5) `harbor run -a nop` (0.0) & `-a oracle` (1.0) + Bounded Repair Loop
   --> (6) Closed-Loop Docker AST Mutation Hardening (3/3 killed)
   --> [dataset.toml + telemetry.json + validation_report.md]
```

---

## Slide 6 — CLI & Evidence Outputs (Mockup / Workflow)
- **One-Command Execution**: Operators run `factory.py` from CLI with `--repo`, `--ref`, `--count`, `--tasks`, `--provider`, and `--skip-mutation`.
- **Inspectable Output**: Produces 5 self-contained `generated_tasks/<task_id>/` Harbor packages, `generated_tasks/dataset.toml`, and `evidence/validation_report.md`.

---

## Slide 7 — System Architecture
- **Control Plane (`factory.py`)**: `config.py` (multi-provider LLM + Harbor resolver + LF file writer), `analyzer.py`, `planner.py`, `synthesizer.py`, `spec_auditor.py`, `packager.py`, `validator.py`, `mutator.py`.
- **Language Adapter Layer (`factory/adapters/`)**: `RepoAdapter` ABC -> `PythonClickAdapter` (live), `TypeScriptZodAdapter` (scaffold), `CppJsonCppAdapter` (scaffold).
- **Isolated Execution Sandbox**: Git worktrees for patch extraction + Docker Desktop (`python:3.12-slim`) orchestrated by Harbor `0.25.0`.

---

## Slide 8 — Tech Stack
- **Language & Core Tooling**: Python (`3.11+` / `3.14` host, `3.12-slim` task containers), `ast`, `difflib`, `pydantic`, `requests`, `python-dotenv`.
- **Benchmark Framework**: Harbor CLI `v0.25.0` (`harbor lint`, `harbor run`), `dirhash`, Docker Engine (`29.7.2`).
- **Target Repository & Runner**: `pallets/click` (`8.5.1`, `BSD-3-Clause`), `pytest` (`8.4.1`), `less` pager binary.
- **LLM Backends**: Google Gemini API (`gemini-3.6-flash`, `gemini-3.5-flash`, `gemini-3.1-flash-lite-preview`), with pluggable support for Anthropic, OpenAI, and local CLIs.

---

## Slide 9 — Estimated Implementation Cost
- **Infrastructure Cost**: \$0 — runs completely locally on Docker Desktop with open-source `python:3.12-slim` containers and Harbor `0.25.0`.
- **LLM API Cost**: Low-cost (~4–8 compact JSON calls per task including self-healing & mutation hardening using Gemini Flash models, well within hackathon API credits).

---

## Slide 10 — Hackathon Deliverables & Live Validation Scorecard
- **All 5 Track 1 Deliverables Included**:
  - Runnable Source Code (`factory.py`, `factory/`, `tests/` with `7/7` passing unit tests)
  - 5 Harbor v0.25.x Task Packages (`generated_tasks/*` + `dataset.toml`)
  - Validation & Mutation Evidence (`evidence/telemetry.json`, `diversity_matrix.json`, `mutation_report.json`, `validation_report.md`, `logs/`)
  - Technical Documentation (`README.md`, `TECHNICAL_EXPLANATION.md`) & Walkthrough Script (`DEMO_SCRIPT.md`)

| Task ID | `harbor lint` | `nop` | `oracle` | F2P | P2P | Retries | Mutation Kill Rate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `click_mutex_options` | PASS | `0.0` | `1.0` | 12 | 192 | 3 | 3/3 (100%) |
| `click_bytesize_type` | PASS | `0.0` | `1.0` | 12 | 192 | 1 | 3/3 (100%) |
| `click_help_sections` | PASS | `0.0` | `1.0` | 11 | 192 | 2 | 3/3 (100%) |
| `click_command_aliases` | PASS | `0.0` | `1.0` | 12 | 192 | 2 | skipped |
| `click_lifecycle_hooks` | PASS | `0.0` | `1.0` | 13 | 192 | 1 | skipped |

---

## Slide 11 — Thank You
- **Team Thrones** — *"Fight for the Freedom and Justices in solutions"*
- **GitHub**: `https://github.com/sanelakshmidharreddy/innodata_AI`
