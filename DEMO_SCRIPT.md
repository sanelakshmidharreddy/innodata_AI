# 3–4 Minute Live Walkthrough Script (Team Thrones)

Target length: **3:30**. Keep the terminal font large, start screen recording, and run the commands in order.
> If `harbor` is not on PATH, prepend it once before recording:
> `$env:PATH = "$env:APPDATA\Python\Python314\Scripts;$env:PATH"`

---

## 0:00 — 0:35 | Repo & Factory Overview

**Show:** Open the repository root, then `factory.py` and the `factory/` tree.

**Narration:**
> "Hi, I'm Lakshmidhar from Team Thrones. This is our Track 1 Coding Task Factory for Innodata AI Hackathon 2026. It takes a pinned open-source repository — here `pallets/click` tag `8.5.1` at commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` — and automatically produces five validated Harbor v0.25.x coding tasks. The pipeline has six stages: AST analysis and baseline test freezing, disjoint subsystem planning, two-pass synthesis with a blind test writer, a zero-leakage audit, Harbor pack-and-validate with self-healing, and closed-loop mutation hardening. Everything we show is reproducible from the repository and the evidence folder."

**Command 1 — Show the factory entry point, structure, and certified tasks:**
```powershell
Get-Content .\factory.py -TotalCount 40
Get-ChildItem .\factory
Get-ChildItem .\generated_tasks
```

---

## 0:35 — 1:05 | Harbor Lint

**Show:** Run Harbor lint on one real task.

**Narration:**
> "First, Harbor lint. This checks the task package contract: the pinned base commit, the shared verifier mode, the Dockerfile, the solution script, the grading script, and the test manifests. A zero exit code means the package is structurally valid."

**Command 2 — Lint a certified task and show the captured proof:**
```powershell
harbor lint .\generated_tasks\click_bytesize_type
type .\evidence\logs\click_bytesize_type_lint.log
```

---

## 1:05 — 2:30 | Live Nop (0.0) and Oracle (1.0)

**Show:** Run both Harbor agents on `click_bytesize_type`.

**Narration:**
> "Now the two required Harbor runs on the same task. The `nop` agent leaves the repository unmodified. It must keep all 192 baseline regression tests passing while every new feature test fails, so the reward must be exactly zero. Here we get zero point zero. Next, the `oracle` agent applies our reference patch through `solution/solve.sh`. All 192 regressions and all 12 feature tests must pass, so the reward must be exactly one. Here we get one point zero. This proves the task is neither trivially passable nor impossible."

**Command 3 — Live nop and oracle (each run is about 20–30 seconds):**
```powershell
harbor run -p .\generated_tasks\click_bytesize_type -a nop -k 1 -o .\evidence\logs\demo_nop --no-delete -y
harbor run -p .\generated_tasks\click_bytesize_type -a oracle -k 1 -o .\evidence\logs\demo_oracle --no-delete -y
type .\evidence\logs\demo_nop\*\*\verifier\reward.txt
type .\evidence\logs\demo_oracle\*\*\verifier\reward.txt
```

---

## 2:30 — 3:20 | Mutation Proof and 5-Task Evidence

**Show:** `evidence/mutation_report.json`, then `evidence/validation_report.md`, then `generated_tasks/dataset.toml`.

**Narration:**
> "Passing tests are not enough — the tests must also catch broken code. For every task we inject three real AST mutants into the newly added implementation inside Docker. All fifteen mutants across all five tasks were killed, a one hundred percent kill rate. The mutation report contains each mutant diff and the failing pytest output. The validation report is the consolidated scorecard: five of five tasks pass lint, five of five score zero point zero on nop, five of five score one point zero on oracle, all sixty feature tests pass on the oracle, and all 192 baseline regressions are protected. Finally, the dataset manifest lets judges run the entire benchmark locally, directly from GitHub, or in a cloud sandbox. Thank you."

**Command 4 — Show mutation and consolidated 5-task evidence:**
```powershell
python -c "import json;m=json.load(open('evidence/mutation_report.json'));print('tasks',len(m['tasks']));[print(t['task_id'],str(t['killed_mutants'])+'/'+str(t['total_mutants'])) for t in m['tasks']]"
type .\evidence\validation_report.md
type .\generated_tasks\dataset.toml
```

---

## Recording Checklist
- [ ] Terminal font is large and the window is clean.
- [ ] Docker Desktop is already running before recording.
- [ ] Harbor lint, nop, and oracle are shown live (not only read from logs).
- [ ] `reward.txt` shows `0.0` for nop and `1.0` for oracle.
- [ ] `mutation_report.json` shows 5 tasks with 3/3 killed each.
- [ ] No `.env`, API keys, or terminal history with secrets are visible.
- [ ] Upload as YouTube Unlisted or Google Drive "Anyone with the link can view".
