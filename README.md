# Team Thrones — Innodata AI Hackathon 2026 (Track 1: Coding Task Factory)

Automated **Harbor v0.25.x** Coding Task Factory that ingests a clean, pinned open-source repository and produces validated, zero-leakage feature-development benchmark task packages in Docker.

## Architecture Highlights

1. **AST Repository Analyzer (`factory/analyzer.py`)**: Clones the target repo at a verified release commit (`pallets/click` tag `8.5.1`, `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), indexes modules/classes/methods/exports via Python `ast`, and freezes a verified `pass_to_pass` baseline regression suite (`192` tests across 17 core Click test files).
2. **Disjoint 5-Subsystem Planner + Upstream Existence Guard (`factory/planner.py`)**: Enforces 1 task per orthogonal Click subsystem (`click_mutex_options`, `click_bytesize_type`, `click_help_sections`, `click_command_aliases`, `click_lifecycle_hooks`) and verifies via AST that none of the proposed APIs exist upstream at `base_commit` ([`evidence/diversity_matrix.json`](evidence/diversity_matrix.json)).
3. **Decoupled 2-Pass Synthesizer & Zero-Leakage Auditor (`factory/synthesizer.py`, `factory/spec_auditor.py`)**:
   - **Pass A** generates `instruction.md` (with a leading `harbor-canary` UUID4 anti-contamination marker) and implements the feature inside an isolated `git worktree` to emit `solution/fix.patch`.
   - **Pass B** synthesizes `tests/test_feature_<id>.py` seeing **only** `instruction.md` and public signatures (never `solution/fix.patch`).
   - **Auditor Gate** scans `instruction.md` against newly added private symbols in `fix.patch` and verifies test-to-spec traceability.
4. **Harbor v0.25.x Packager & Self-Healing Validator (`factory/packager.py`, `factory/validator.py`)**: Emits compliant Harbor task packages (`[verifier] environment_mode = "shared"`, inline heredoc `solution/solve.sh`, Unix LF line endings, `tests/grade.py` implementing Innodata's piecewise reward formula), runs `harbor lint`, `harbor run -a nop` (`0.0`), and `harbor run -a oracle` (`1.0`) with up to 3 automated traceback-driven repair retries.
5. **Closed-Loop AST Mutation Hardening (`factory/mutator.py`)**: Injects 3 AST mutants per newly added feature implementation inside Docker and iteratively synthesizes killing tests if any mutant survives ([`evidence/mutation_report.json`](evidence/mutation_report.json)).
6. **"Run Everywhere" Pluggable Distribution (`factory/adapters/`, `generated_tasks/dataset.toml`)**: Live adapter for `pallets/click`, documented `RepoAdapter` scaffolds for `colinhacks/zod` (TypeScript/vitest) and `open-source-parsers/jsoncpp` (C++/CMake/ctest), and a Harbor [`generated_tasks/dataset.toml`](generated_tasks/dataset.toml) manifest.

---

## Setup

### Prerequisites
- Python `>=3.11`
- Docker Desktop / Docker Engine running (`docker info` succeeds)
- Git

### Installation
```bash
pip install -r requirements.txt
# Or pin Harbor directly
pip install "harbor==0.25.*"
# Verify Harbor v0.25.x CLI is on PATH (on Windows, add Python Scripts dir to PATH if needed)
harbor --version
```

> **Windows PATH Note:** On Windows user-site Python installs, `harbor.exe` may be placed in `%APPDATA%\Python\Python314\Scripts\harbor.exe`. `factory.py` auto-resolves it via `shutil.which("harbor")` with fallback to Python `Scripts\` directories.

### LLM Provider Configuration
Copy `.env.example` to `.env` (gitignored) or export one environment variable:
```bash
cp .env.example .env
# Set GEMINI_API_KEY, OPENAI_API_KEY, or ANTHROPIC_API_KEY in .env or shell env
```

---

## Single-Command Factory Execution

Generate, lint, Harbor-validate (`nop=0.0`, `oracle=1.0`), and mutation-harden all 5 tasks:
```bash
python factory.py --repo https://github.com/pallets/click --ref 8.5.1 --count 5 --out ./generated_tasks
```

Useful flags:
- `--tasks click_bytesize_type`: Run a single task or comma-separated subset.
- `--provider auto|gemini|anthropic|openai|claude-cli|gemini-cli|codex-cli`: Override LLM backend.
- `--max-retries 1..5`: Bound the self-healing validator retries (default `3`).
- `--skip-mutation`: Skip Stage 6 AST mutation testing.

Run the factory pipeline's own unit tests:
```bash
pytest tests/
```

---

## Web Dashboard (Localhost Prototype)

A full-stack **Web Command Center** lives in [`web/`](web) and serves a React UI plus a FastAPI control plane on one port. It reads the real `generated_tasks/` packages and `evidence/` artifacts — nothing is hardcoded — and streams live `factory.py`, `harbor lint`, `harbor run -a nop|oracle`, mutation, and spec-audit subprocess output to the browser over WebSocket (SSE fallback).

```bash
# One command: builds web/frontend/dist if missing, then serves API + UI
python run_web.py

# Force a fresh Vite production build first
python run_web.py --build

# Optional React dev server with API/WS proxy (run the launcher in another terminal)
cd web/frontend && npm install && npm run dev   # http://localhost:5173
```

Open **http://localhost:8000** (API docs at **http://localhost:8000/docs**). The six views are Mission Control, Pipeline Studio, Task Inspector, Harbor Verifier, Quality & Mutation Lab, and Diversity & Portability. System health pills report Docker, Harbor CLI v0.25.x, and the configured LLM provider **by name only** — API key values are never exposed. Live runs write scratch output to `web/runtime/` and never overwrite certified packages in `generated_tasks/`.

Backend: `web/backend/` (FastAPI + Uvicorn). Frontend: `web/frontend/` (React 18 + TypeScript + Vite + Tailwind). Backend contract tests: `tests/test_web_api.py`.

### Deploying

The app is a **single full-stack service**, so the simplest deployment is one Docker web service (Render/Railway/Fly.io). A root [`Dockerfile`](Dockerfile) builds the React bundle and serves it with FastAPI on `$PORT`; a ready-to-use [`render.yaml`](render.yaml) blueprint is included.

| Target | What works | Verdict |
| --- | --- | --- |
| **Render (Docker web service)** | Full UI, all read-only APIs, SSE/WebSocket plumbing, evidence/task browsing | ✅ Recommended |
| **Vercel** | Static React UI only — no FastAPI, WebSockets, subprocesses, or Docker | ❌ Not enough on its own |
| **Vercel + Render split** | Vercel UI calling the Render API (`VITE_API_BASE` + `WEB_ALLOWED_ORIGINS`) | ✅ Works |
| **Docker-enabled VM / localhost** | Everything, including live `harbor lint/run`, mutation, and factory jobs | ✅ Full experience |

**Render (one-click blueprint).** Create a new Blueprint from this repository; Render reads `render.yaml`, builds the Dockerfile, and health-checks `/api/health`. Or create a Web Service manually with runtime **Docker**, Dockerfile `./Dockerfile`, health check `/api/health`. Render sets `$PORT` automatically.

**Vercel + Render split.** Deploy the backend to Render first, then import `web/frontend` as a Vercel project (root directory `web/frontend`, framework Vite). Set `VITE_API_BASE=https://<your-service>.onrender.com` in Vercel, and `WEB_ALLOWED_ORIGINS=https://<your-app>.vercel.app` on Render. The UI derives the WebSocket URL from `VITE_API_BASE`; same-origin deployments leave it empty.

> **Hosted-mode limitation.** Render/Vercel do not provide a Docker daemon. In a hosted deployment the dashboard, task inspector, evidence, mutation report, and adapters are fully functional, but live actions that shell out to `harbor`/Docker (`harbor run`, mutation execution, factory synthesis) will report a command failure instead of building images. For the complete live demo, run `python run_web.py` on a machine (or VM) with Docker and the Harbor CLI installed. Health pills show Docker/Harbor as offline when they are unavailable, so the degradation is explicit.

Environment variables (never commit secrets):

| Variable | Where | Purpose |
| --- | --- | --- |
| `PORT` | Render | Bind port supplied by the platform |
| `WEB_ALLOWED_ORIGINS` | Render | Comma-separated extra CORS origins (Vercel/custom domain) |
| `VITE_API_BASE` | Vercel build | Absolute backend origin for split deployments |
| `GEMINI_API_KEY` / `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` | local `.env` or Render env | LLM providers; values are never returned by the API |

---

## Official Harbor v0.25.x Validation & "Run Everywhere" Commands

Validate an individual task:
```bash
harbor lint generated_tasks/click_bytesize_type
harbor run -p generated_tasks/click_bytesize_type -a nop -k 1 -o ./tmp_nop --no-delete -y
harbor run -p generated_tasks/click_bytesize_type -a oracle -k 1 -o ./tmp_oracle --no-delete -y
```

Run the full certified dataset locally, directly from GitHub, or on cloud sandboxes:
```bash
# Local dataset directory
harbor run -p ./generated_tasks -a oracle -k 1 -y

# Remote directly from GitHub
harbor run --repo sanelakshmidharreddy/innodata_AI -p ./generated_tasks -a oracle -k 1 -y

# Cloud sandbox backend (e.g., Daytona / Modal / E2B)
harbor run -p ./generated_tasks -e daytona -a oracle -k 1 -y

# Publish a verified run to Harbor Hub (inspect/share it from any machine)
harbor upload ./evidence/logs/click_bytesize_type_oracle
```

---

## Live 5-Task Judge Validation Scorecard (`pallets/click` @ `8.5.1`)

All metrics below are from real Docker/Harbor v0.25.0 runs recorded in [`evidence/telemetry.json`](evidence/telemetry.json), [`evidence/mutation_report.json`](evidence/mutation_report.json), and [`evidence/validation_report.md`](evidence/validation_report.md):

| Task ID | Subsystem | `base_commit` | `harbor lint` | `nop` Reward | `oracle` Reward | F2P | P2P | Repair Retries | Mutation Kill Rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `click_mutex_options` | Parameter Constraint Engine | `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` | PASS | `0.0` | `1.0` | 12 | 192 | 3 | 3/3 (100%) |
| `click_bytesize_type` | Custom Type Conversion System | `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` | PASS | `0.0` | `1.0` | 12 | 192 | 1 | 3/3 (100%) |
| `click_help_sections` | Help Formatting & Presentation | `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` | PASS | `0.0` | `1.0` | 11 | 192 | 2 | 3/3 (100%) |
| `click_command_aliases` | Command Dispatch & Shell Completion | `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` | PASS | `0.0` | `1.0` | 12 | 192 | 2 | 3/3 (100%) |
| `click_lifecycle_hooks` | Execution Lifecycle & Testing Observability | `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` | PASS | `0.0` | `1.0` | 13 | 192 | 1 | 3/3 (100%) |

**Total: 5/5 tasks certified · 60 feature tests · 192 baseline regressions protected per task · 15/15 mutants killed.**

## Submission Artifacts

- `dashboard/` - self-contained evidence dashboard (open `dashboard/index.html`, or run `python -m http.server 8000 --directory dashboard` and visit http://localhost:8000). Rebuild with `python dashboard/build_dashboard.py`.
- `Innodata_Track1_Team_Thrones.pptx` - final Track 1 slide deck (12 slides, generated by `generate_deck.py`).
- `DECK_CONTENT.md` — exact slide-by-slide script used to build the deck.
- `DEMO_SCRIPT.md` — 3–4 minute live walkthrough with copy-pasteable commands.
- `HACK2SKILL_SUBMISSION_BRIEF.md` — ready-to-paste Hack2Skill prototype brief.
- `TECHNICAL_EXPLANATION.md` — architecture, design decisions, reuse declaration, and failure-case log.
- `evidence/` — raw Harbor logs plus telemetry, diversity, mutation, and validation reports.

Run the whole factory pipeline's unit tests with:
```bash
pytest tests/
```
