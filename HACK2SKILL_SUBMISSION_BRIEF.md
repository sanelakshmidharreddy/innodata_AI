# Hack2Skill Prototype Submission Brief (Copy-Paste Ready)

## Challenge Track
Track 1 — Coding Task Factory

## Repository Link
https://github.com/sanelakshmidharreddy/innodata_AI

## Target Starter Repository & Verified Baseline Commit
- **Repository**: `https://github.com/pallets/click`
- **Release Tag / Commit**: `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`)

## Prototype Brief (Concise Summary)
Team Thrones built a reusable, single-command **Harbor v0.25.x Coding Task Factory** (`factory.py`) that ingests a clean baseline commit of `pallets/click` (`8.5.1`, `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and autonomously produces **5 Harbor-certified feature-development task packages** (`click_mutex_options`, `click_bytesize_type`, `click_help_sections`, `click_command_aliases`, `click_lifecycle_hooks`) bundled in `generated_tasks/dataset.toml`.

### Key Innovations & Verified Evidence
1. **AST Disjoint Subsystem Planner & Upstream Existence Guard**: Indexes `src/click/*.py` via Python `ast` and proves none of the 5 proposed public APIs exist at `base_commit` (`evidence/diversity_matrix.json`).
2. **Decoupled 2-Pass Anti-Leakage Synthesis + Canary GUID**: Pass A writes `instruction.md` (with `harbor-canary` UUID4 marker) and builds `solution/fix.patch` in an isolated git worktree; Pass B synthesizes `pytest` suites strictly from `instruction.md` without seeing `fix.patch`, verified by a private-symbol leakage scanner.
3. **Self-Healing Harbor v0.25.0 Validation Matrix**: Executes `harbor lint`, `harbor run -a nop`, and `harbor run -a oracle` inside Docker (`python:3.12-slim` + `less` + `pytest==8.4.1`) with bounded traceback-driven repairs. **All 5/5 tasks achieved `harbor lint` PASS, `nop == 0.0` (192/192 baseline P2P passing), and `oracle == 1.0` (60/60 total F2P tests + 192/192 P2P passing)**.
4. **Closed-Loop Docker AST Mutation Testing**: Verified `3/3 (100%)` mutant kill rates on all 5 tasks — `15/15` mutants killed in total, including `click_command_aliases` and `click_lifecycle_hooks` (`evidence/mutation_report.json`).
5. **Pluggable Multi-Repo Architecture**: Live `PythonClickAdapter` plus documented `RepoAdapter` scaffolds for `colinhacks/zod` and `open-source-parsers/jsoncpp`, plus `generated_tasks/dataset.toml` for local and `--repo` Harbor execution.
