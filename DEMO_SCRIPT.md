# 2-Minute Live Walkthrough Demo Script (Team Thrones)

Keep your terminal font large, start screen recording, and run these **3 exact commands**:

---

## 0:00 – 0:25 | Intro & Factory Overview
**Narration:**
> "Hi, I'm Lakshmidhar from Team Thrones presenting our Track 1 Coding Task Factory built on Harbor v0.25.0 for `pallets/click` tag `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`). From a single `factory.py` CLI command, our 6-stage pipeline analyzes Click's AST, plans 5 disjoint subsystems, synthesizes specs and patches in isolated git worktrees, generates blind tests with zero solution leakage, validates every task with Harbor `nop` and `oracle` in Docker, and verifies test strength via AST mutation testing."

**Command 1 — Run factory unit tests & show the 5 certified tasks + scorecard:**
```powershell
python -m pytest tests/ -v; type evidence\validation_report.md
```

---

## 0:25 – 1:30 | Live Harbor v0.25.0 Lint, Baseline (`nop = 0.0`), and Oracle (`oracle = 1.0`)
**Narration:**
> "Let's run Harbor v0.25.0 live on our `click_bytesize_type` task: first `harbor lint`, then `harbor run -a nop` confirming unmodified Click `8.5.1` passes all 192 regression tests while failing all 12 new feature tests (`reward = 0.0`), and finally `harbor run -a oracle` applying `solution/solve.sh` and passing all 192 regression + 12 feature tests (`reward = 1.0`)."

**Command 2 — Live Harbor `lint` + `nop` (`0.0`) + `oracle` (`1.0`) check:**
```powershell
harbor lint generated_tasks\click_bytesize_type; harbor run -p generated_tasks\click_bytesize_type -a nop -k 1 -o .\demo_nop --no-delete -y; harbor run -p generated_tasks\click_bytesize_type -a oracle -k 1 -o .\demo_oracle --no-delete -y
```
*(Note: if `harbor` is not on your PATH yet, use `C:\Users\Sanel\AppData\Roaming\Python\Python314\Scripts\harbor.exe` or prepend it to `$env:PATH` before recording.)*

---

## 1:30 – 2:00 | Mutation Proof & "Run Everywhere" Dataset Manifest
**Narration:**
> "Finally, here is our closed-loop AST mutation report proving `3/3 (100%)` mutant kill rates inside Docker, along with our `generated_tasks/dataset.toml` manifest so judges can run the entire 5-task benchmark locally or straight from GitHub. Thank you!"

**Command 3 — Show mutation kill proof and Harbor dataset manifest:**
```powershell
type evidence\mutation_report.json; type generated_tasks\dataset.toml
```
