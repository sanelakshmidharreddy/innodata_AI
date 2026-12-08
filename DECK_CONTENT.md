# Slide Deck Content — Innodata AI Hackathon 2026 (Track 1 Only)

> Strict Track 1 scope (`Coding Task Factory`). This script maps 1:1 to every required slide in `Innodata _ IDEA SUBMISSION.pptx`.
> All numbers are taken from real Harbor v0.25.0 runs and Docker mutation runs recorded under `evidence/`.

---

## Slide 1 — Team Name & Title
- **Event**: Innodata AI Hackathon 2026 — Track 1: Coding Task Factory
- **Team Name**: Team Thrones
- **Team Motto**: *"Fight for the Freedom and Justices in solutions"*
- **Team Leader**: S. Lakshmidhar Reddy (`sanelakshmidharreddy@gmail.com`)
- **Submission Title**: **Coding Task Factory — Automated Harbor-Certified Feature Benchmarks**
- **One-line pitch**: One command turns a pinned open-source repository into five validated, zero-leakage, mutation-hardened coding tasks.

---

## Slide 2 — Problem Statement
- **Manual benchmark creation does not scale**: Writing feature specs, reference patches, and hidden tests for real repositories is slow and expert-heavy.
- **LLM-generated benchmarks leak the answer**: Specs often contain internal implementation details or patch hints, so the task stops measuring real coding ability.
- **Weak tests inflate scores**: A task can report "passing" while its tests still pass on deliberately broken code.
- **Regressions go undetected**: New feature tests frequently break existing repository behavior, corrupting the benchmark signal.
- **No portable validation**: Tasks are rarely packaged against a real harness contract, so judges cannot reproduce the score.

**Our answer**: a fully automated factory that certifies every task with Harbor `lint`, `nop = 0.0`, `oracle = 1.0`, baseline regression protection, and mutation kill proof.

---

## Slide 3 — Brief About the Idea
- **What We Built**: A reusable 6-stage Coding Task Factory (`factory.py`) that ingests a clean baseline commit (`pallets/click` tag `8.5.1`, `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and autonomously generates five orthogonal, Harbor-certified feature-development task packages.
- **End-to-end automation**:
  1. AST codebase indexing and verified baseline `pass_to_pass` extraction (**192** regression tests).
  2. Disjoint five-subsystem planning plus AST upstream-absence verification.
  3. Decoupled two-pass synthesis: `instruction.md` + `fix.patch` in an isolated git worktree; blind `pytest` suite generated from the instruction only.
  4. Zero-leakage audit, Harbor v0.25.x packaging, `harbor lint`, `nop` and `oracle` container validation with bounded self-healing retries.
  5. Closed-loop AST mutation testing inside Docker; **15/15 mutants killed** across all five tasks.
- **Output**: five self-contained task folders plus `generated_tasks/dataset.toml`, raw Harbor logs, and machine-readable evidence.

---

## Slide 4 — Opportunity & Competitive Landscape
- **Market pull**: Agentic coding evaluation is growing fast, but high-quality repository-grounded tasks remain scarce and expensive to author.
- **Who feels the pain**: AI labs, benchmark maintainers, developer-tool companies, and enterprises evaluating coding agents on private codebases.
- **Existing approaches and their limits**:
  - **Hand-authored SWE benchmarks**: high quality but slow, costly, and hard to refresh.
  - **Single-pass LLM task generators**: fast but leak implementation details and produce brittle tests.
  - **Static test suites**: do not prove that tests actually detect broken implementations.
  - **Harness-specific task packs**: rarely portable across local Docker, remote repositories, and cloud sandboxes.
- **Our opportunity**: a repeatable factory that any team can point at a pinned repository and receive judge-ready, harness-validated tasks with auditable evidence.
- **Competitive edge**: the only pipeline in this submission that combines disjoint-subsystem planning, blind-spec synthesis, baseline regression freezing, Harbor certification, and mutation kill proof in one command.

---

## Slide 5 — Unique Selling Proposition (USP)
1. **AST Disjoint Subsystem Variation + Upstream Guard**: Five genuinely distinct architectural features, each verified absent at `base_commit`.
2. **Decoupled Blind-Spec Synthesis + Canary GUID**: Test synthesis never reads `fix.patch`; an automated private-symbol leakage scanner enforces the separation, and every instruction carries a unique `harbor-canary` UUID4.
3. **Self-Healing Harbor Validation Engine**: Automatically diagnoses Docker `nop`/`oracle` tracebacks and repairs patches or tests in bounded retries.
4. **Closed-Loop Mutation-Guided Test Hardening**: Injects AST mutants of newly added code inside Docker and proves the feature tests fail on broken implementations (**15/15 killed**).
5. **"Run Everywhere" Harbor Packaging**: A single `generated_tasks/dataset.toml` runnable locally, directly from GitHub (`--repo`), or on cloud sandboxes.
6. **Auditable by Design**: Every claim traces to raw `reward.txt`, `test-stdout.txt`, lint output, telemetry, and mutation diffs under `evidence/`.

---

## Slide 6 — List of Features
- **Single-command CLI**: `python factory.py --repo https://github.com/pallets/click --ref 8.5.1 --count 5 --out ./generated_tasks`
- **Pluggable `RepoAdapter` interface**: Full live implementation for `pallets/click` (`pytest`) plus documented scaffolds for `colinhacks/zod` (`vitest`) and `open-source-parsers/jsoncpp` (`ctest`).
- **Automated Harbor v0.25.x contract**: `task.toml` with `environment_mode = "shared"`, `environment/Dockerfile` on `python:3.12-slim` with `git`, `less`, and `pytest==8.4.1`, inline heredoc `solution/solve.sh`, and Innodata piecewise `tests/grade.py`.
- **Five certified Click tasks**: `click_mutex_options`, `click_bytesize_type`, `click_help_sections`, `click_command_aliases`, `click_lifecycle_hooks`.
- **Full audit evidence**: `telemetry.json`, `diversity_matrix.json`, `mutation_report.json`, `validation_report.md`, and raw Harbor `nop`/`oracle` trial logs.
- **Factory unit tests**: `pytest tests/` passes 100%.

---

## Slide 7 — Process Flow
```text
[Pinned Repo @ cf19179e8e2fd54c601378cec9e0d21bb12b6fb1]
   -> (1) AST Analyzer + Baseline P2P Freeze (192 tests)
   -> (2) Disjoint 5-Subsystem Planner + Upstream Existence Guard
   -> (3) Pass A: spec + git-worktree patch  |  Pass B: blind test suite
   -> (3.5) Zero-Leakage Auditor + Canary GUID + Traceability Check
   -> (4) Harbor v0.25.x Packager + harbor lint
   -> (5) harbor run -a nop (0.0)  &  harbor run -a oracle (1.0)
          + bounded traceback-driven self-healing retries
   -> (6) Closed-loop Docker AST Mutation Hardening (15/15 killed)
   -> [generated_tasks/*, dataset.toml, telemetry.json,
       validation_report.md, mutation_report.json]
```

---

## Slide 8 — Architecture Diagram
```text
                         +-----------------------------+
                         |      factory.py (CLI)       |
                         +--------------+--------------+
                                        |
        +-------------------+-----------+-----------+-------------------+
        |                   |                       |                   |
  +-----v------+     +------v------+         +------v------+     +------v------+
  | analyzer   |     |  planner    |         | synthesizer |     |  mutator    |
  | AST index  |     | 5 disjoint  |         | 2-pass spec |     | AST mutants |
  | + P2P freeze|    | subsystems  |         | + blind test|     | in Docker   |
  +-----+------+     +------+------+         +------+------+     +------+------+
        |                   |                       |                   |
        +-------------------+-----------+-----------+-------------------+
                                        |
                         +--------------v--------------+
                         | spec_auditor + packager     |
                         | leak audit + Harbor layout  |
                         +--------------+--------------+
                                        |
                         +--------------v--------------+
                         | validator                   |
                         | lint / nop / oracle healing |
                         +--------------+--------------+
                                        |
                         +--------------v--------------+
                         | Harbor 0.25.0 + Docker      |
                         | python:3.12-slim sandbox    |
                         +-----------------------------+

  Adapter layer: RepoAdapter -> PythonClickAdapter (live)
                              -> TypeScriptZodAdapter (scaffold)
                              -> CppJsonCppAdapter (scaffold)
```

---

## Slide 9 — Tech Stack
- **Language & core tooling**: Python (`3.11+` host), `ast`, `difflib`, `pydantic`, `requests`, `python-dotenv`.
- **Benchmark framework**: Harbor CLI `v0.25.0` (`harbor lint`, `harbor run`), Docker Engine.
- **Target repository & runner**: `pallets/click` (`8.5.1`, `BSD-3-Clause`), `pytest==8.4.1`, `less` pager binary.
- **Task containers**: `python:3.12-slim`, clean `git clone` + pinned checkout, `pip install --no-cache-dir -e .`.
- **LLM backends**: Google Gemini API (`gemini-3.1-flash-lite-preview` used for the recorded build), with pluggable support for Anthropic, OpenAI, and local CLI providers.
- **Evidence formats**: JSON telemetry, mutation diffs, raw Harbor logs, Markdown validation report.

---

## Slide 10 — Estimated Implementation Cost
- **Infrastructure cost**: **$0** — runs fully locally on Docker Desktop with public `python:3.12-slim` images and open-source Harbor `0.25.0`.
- **LLM API cost**: **low** — the recorded five-task build used 8 successful compact JSON calls in total (`evidence/telemetry.json`).
- **Compute cost**: approximately 6 minutes of end-to-end pipeline runtime for five tasks (369.7 s recorded), plus short Docker validation runs.
- **Scaling cost**: linear in task count; each additional task reuses the same adapter, planner, and validation harness.
- **Operational cost**: near zero recurring cost; evidence is plain text/JSON and can be versioned in Git.

---

## Slide 11 — Hackathon Deliverables & Real 5-Task Scorecard
- **Runnable source code**: `factory.py`, `factory/`, `tests/` (`pytest tests/` passes 100%).
- **Five Harbor v0.25.x task packages**: `generated_tasks/*` plus `dataset.toml`.
- **Validation and mutation evidence**: `evidence/telemetry.json`, `diversity_matrix.json`, `mutation_report.json`, `validation_report.md`, raw logs under `evidence/logs/`.
- **Documentation**: `README.md`, `TECHNICAL_EXPLANATION.md`, `DECK_CONTENT.md`, `DEMO_SCRIPT.md`, `HACK2SKILL_SUBMISSION_BRIEF.md`.

| Task ID | Subsystem | lint | nop | oracle | F2P | P2P | Retries | Mutation |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `click_mutex_options` | Parameter Constraint Engine | PASS | `0.0` | `1.0` | 12 | 192 | 3 | 3/3 (100%) |
| `click_bytesize_type` | Custom Type Conversion System | PASS | `0.0` | `1.0` | 12 | 192 | 1 | 3/3 (100%) |
| `click_help_sections` | Help Formatting & Presentation | PASS | `0.0` | `1.0` | 11 | 192 | 2 | 3/3 (100%) |
| `click_command_aliases` | Command Dispatch & Shell Completion | PASS | `0.0` | `1.0` | 12 | 192 | 2 | 3/3 (100%) |
| `click_lifecycle_hooks` | Execution Lifecycle & Observability | PASS | `0.0` | `1.0` | 13 | 192 | 1 | 3/3 (100%) |
| **Total** | **5 orthogonal subsystems** | **5/5** | **5/5** | **5/5** | **60** | **192/task** | **9** | **15/15 (100%)** |

---

## Slide 12 — Thank You
- **Team Thrones** — *"Fight for the Freedom and Justices in solutions"*
- **GitHub**: `https://github.com/sanelakshmidharreddy/innodata_AI`
- **Track**: Innodata AI Hackathon 2026 — Track 1: Coding Task Factory
- **Contact**: S. Lakshmidhar Reddy (`sanelakshmidharreddy@gmail.com`)
