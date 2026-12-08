"""Generate the final Track 1 submission deck from DECK_CONTENT.md.

Usage: python generate_deck.py
Output: Innodata_Track1_Team_Thrones.pptx
"""
from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt, Emu

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "Innodata_Track1_Team_Thrones.pptx"

NAVY = RGBColor(0x0B, 0x1F, 0x3A)
NAVY_2 = RGBColor(0x13, 0x2F, 0x55)
TEAL = RGBColor(0x0F, 0xA3, 0xA3)
GOLD = RGBColor(0xF2, 0xB1, 0x34)
LIGHT = RGBColor(0xF5, 0xF7, 0xFA)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GRAY = RGBColor(0x4A, 0x55, 0x68)
SOFT = RGBColor(0xE6, 0xEC, 0xF3)
CODE_BG = RGBColor(0x08, 0x14, 0x26)
CODE_FG = RGBColor(0x9F, 0xE8, 0xE2)

FONT = "Segoe UI"
MONO = "Consolas"


def _solid(shape, color: RGBColor) -> None:
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()


def _rect(slide, l, t, w, h, color):
    box = slide.shapes.add_shape(1, Inches(l), Inches(t), Inches(w), Inches(h))
    _solid(box, color)
    box.shadow.inherit = False
    return box


def _text(slide, l, t, w, h, text, size=18, color=NAVY, bold=False,
          font=FONT, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    box = slide.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = font
    run.font.color.rgb = color
    return box


def _add_runs(p, text: str, size: int, color: RGBColor, bold_all=False):
    """Render **bold** segments inside a bullet line."""
    parts = text.split("**")
    for i, part in enumerate(parts):
        if not part:
            continue
        run = p.add_run()
        run.text = part
        run.font.size = Pt(size)
        run.font.name = FONT
        run.font.bold = bold_all or (i % 2 == 1)
        run.font.color.rgb = color


def add_slide(prs, title: str):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _rect(slide, 0, 0, 13.333, 7.5, LIGHT)
    _rect(slide, 0, 0, 13.333, 1.02, NAVY)
    _rect(slide, 0, 1.02, 13.333, 0.06, TEAL)
    _text(slide, 0.62, 0.22, 11.9, 0.62, title, 28, WHITE, True)
    # Footer
    _rect(slide, 0, 7.12, 13.333, 0.38, NAVY)
    _text(slide, 0.62, 7.19, 9.5, 0.24,
          "Team Thrones  ·  Innodata AI Hackathon 2026  ·  Track 1: Coding Task Factory",
          10, SOFT)
    _text(slide, 11.9, 7.19, 0.8, 0.24, str(len(prs.slides)), 10, GOLD, True,
          align=PP_ALIGN.RIGHT)
    return slide


def add_bullets(slide, items, left=0.72, top=1.42, width=11.9, height=5.45,
                size=17, sub_size=14.5):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    first = True
    for item in items:
        level = 0
        text = item
        if isinstance(item, tuple):
            level, text = item
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.space_after = Pt(7 if level == 0 else 4)
        p.line_spacing = 1.04
        p.level = level
        if level == 0:
            bullet = p.add_run()
            bullet.text = "▸  "
            bullet.font.size = Pt(size)
            bullet.font.name = FONT
            bullet.font.bold = True
            bullet.font.color.rgb = TEAL
            _add_runs(p, text, size, NAVY)
        else:
            bullet = p.add_run()
            bullet.text = "     –  "
            bullet.font.size = Pt(sub_size)
            bullet.font.name = FONT
            bullet.font.color.rgb = GOLD
            _add_runs(p, text, sub_size, GRAY)


def add_code(slide, code: str, left=0.6, top=1.38, width=12.13, height=5.55,
             size=13.5):
    _rect(slide, left, top, width, height, CODE_BG)
    _rect(slide, left, top, 0.08, height, TEAL)
    box = slide.shapes.add_textbox(Inches(left + 0.28), Inches(top + 0.2),
                                   Inches(width - 0.5), Inches(height - 0.35))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    lines = code.splitlines()
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(0)
        p.line_spacing = 1.0
        run = p.add_run()
        run.text = line if line else " "
        run.font.size = Pt(size)
        run.font.name = MONO
        run.font.color.rgb = CODE_FG if not line.strip().startswith(("->", "[", "+")) else GOLD


def add_notes(slide, text: str):
    slide.notes_slide.notes_text_frame.text = text


def title_slide(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _rect(slide, 0, 0, 13.333, 7.5, NAVY)
    _rect(slide, 0, 0, 0.18, 7.5, TEAL)
    _rect(slide, 0.75, 1.42, 4.2, 0.07, GOLD)
    _text(slide, 0.75, 1.62, 11.8, 0.5,
          "INNODATA AI HACKATHON 2026  ·  TRACK 1: CODING TASK FACTORY",
          14, TEAL, True)
    _text(slide, 0.75, 2.18, 12.0, 1.5,
          "Coding Task Factory", 54, WHITE, True)
    _text(slide, 0.75, 3.42, 12.0, 0.85,
          "Automated Harbor-Certified Feature Benchmarks", 26, SOFT)
    _rect(slide, 0.75, 4.55, 6.0, 0.05, GOLD)
    _text(slide, 0.75, 4.82, 6.2, 0.5, "Team Thrones", 30, GOLD, True)
    _text(slide, 0.75, 5.38, 7.0, 0.4,
          '"Fight for the Freedom and Justices in solutions"', 16, SOFT)
    _text(slide, 0.75, 5.95, 7.6, 0.4,
          "S. Lakshmidhar Reddy  ·  sanelakshmidharreddy@gmail.com", 13, SOFT)
    _text(slide, 9.35, 4.85, 3.3, 1.5,
          "5 certified tasks\n15/15 mutants killed\nnop 0.0 · oracle 1.0", 15, WHITE, True)
    _text(slide, 0.75, 6.82, 9.0, 0.32,
          "https://github.com/sanelakshmidharreddy/innodata_AI", 12, TEAL)
    add_notes(slide, "Team Thrones, Track 1 Coding Task Factory. One command produces five Harbor-certified coding tasks from a pinned Click commit.")


def build() -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    prs.core_properties.title = "Team Thrones — Innodata AI Hackathon 2026 — Track 1: Coding Task Factory"
    prs.core_properties.author = "Team Thrones"
    prs.core_properties.subject = "Track 1 Coding Task Factory submission"
    prs.core_properties.keywords = "Harbor, coding benchmark, click, mutation testing"

    title_slide(prs)

    s = add_slide(prs, "Problem Statement")
    add_bullets(s, [
        "**Manual benchmark creation does not scale**: feature specs, reference patches, and hidden tests for real repositories are slow and expert-heavy.",
        "**LLM-generated benchmarks leak the answer**: specs often contain internal implementation details or patch hints, so the task stops measuring real coding ability.",
        "**Weak tests inflate scores**: a task can report passing while its tests still pass on deliberately broken code.",
        "**Regressions go undetected**: new feature tests frequently break existing repository behavior, corrupting the benchmark signal.",
        "**No portable validation**: tasks are rarely packaged against a real harness contract, so judges cannot reproduce the score.",
        "**Our answer**: a factory that certifies every task with Harbor lint, nop = 0.0, oracle = 1.0, baseline regression protection, and mutation kill proof.",
    ], size=17)
    add_notes(s, "The core problem is trust: generated tasks leak, tests are weak, and results are not reproducible.")

    s = add_slide(prs, "Brief About the Idea")
    add_bullets(s, [
        "**What we built**: a 6-stage Coding Task Factory that ingests a pinned Click commit (tag 8.5.1, cf19179e…fb1) and produces five orthogonal, Harbor-certified task packages.",
        "**End-to-end automation**:",
        (1, "AST indexing and verified baseline pass_to_pass extraction — 192 regression tests."),
        (1, "Disjoint five-subsystem planning plus AST upstream-absence verification."),
        (1, "Two-pass synthesis: spec + patch in an isolated worktree, then a blind pytest suite from the instruction only."),
        (1, "Zero-leakage audit, Harbor v0.25.x packaging, lint + nop + oracle with bounded self-healing retries."),
        (1, "Closed-loop AST mutation testing inside Docker — 15/15 mutants killed."),
        "**Output**: five task folders, dataset.toml, raw Harbor logs, and machine-readable evidence.",
    ], size=16.5)
    add_notes(s, "The factory is reusable: point it at a pinned repository and it emits the same certified package structure.")

    s = add_slide(prs, "Opportunity & Competitive Landscape")
    add_bullets(s, [
        "**Market pull**: agentic coding evaluation is growing fast, but repository-grounded tasks remain scarce and expensive to author.",
        "**Who feels the pain**: AI labs, benchmark maintainers, developer-tool companies, and enterprises evaluating coding agents on private code.",
        "**Existing approaches and limits**:",
        (1, "Hand-authored SWE benchmarks: high quality, but slow, costly, and hard to refresh."),
        (1, "Single-pass LLM generators: fast, but leak implementation details and produce brittle tests."),
        (1, "Static test suites: cannot prove tests detect broken implementations."),
        (1, "Harness-specific packs: rarely portable across local Docker, remote repositories, and cloud sandboxes."),
        "**Our opportunity**: a repeatable factory that turns any pinned repository into judge-ready, harness-validated tasks with auditable evidence.",
        "**Competitive edge**: disjoint-subsystem planning + blind-spec synthesis + regression freezing + Harbor certification + mutation proof in one command.",
    ], size=16.5)
    add_notes(s, "We compete on trust and reproducibility, not on generating more tasks faster.")

    s = add_slide(prs, "Unique Selling Proposition")
    add_bullets(s, [
        "**1. AST Disjoint Subsystem Variation + Upstream Guard** — five genuinely distinct features, each verified absent at base_commit.",
        "**2. Decoupled Blind-Spec Synthesis + Canary GUID** — tests never read fix.patch; a private-symbol scanner enforces separation; every instruction carries a unique harbor-canary UUID4.",
        "**3. Self-Healing Harbor Validation** — diagnoses Docker nop/oracle tracebacks and repairs patches or tests in bounded retries.",
        "**4. Closed-Loop Mutation-Guided Hardening** — injects AST mutants of new code inside Docker and proves tests fail on broken implementations (15/15 killed).",
        "**5. Run Everywhere Packaging** — one dataset.toml runs locally, from GitHub, or on cloud sandboxes.",
        "**6. Auditable by Design** — every claim traces to raw reward.txt, test stdout, lint output, telemetry, and mutation diffs.",
    ], size=16.5)
    add_notes(s, "Each USP directly addresses a failure mode of existing benchmark generators.")

    s = add_slide(prs, "List of Features")
    add_bullets(s, [
        "**Single-command CLI**: python factory.py --repo https://github.com/pallets/click --ref 8.5.1 --count 5 --out ./generated_tasks",
        "**Pluggable RepoAdapter**: live pallets/click pytest adapter, plus documented zod (vitest) and jsoncpp (ctest) scaffolds.",
        "**Automated Harbor v0.25.x contract**: shared verifier mode, python:3.12-slim Dockerfile with git/less/pytest==8.4.1, inline heredoc solve.sh, piecewise grade.py.",
        "**Five certified Click tasks**: mutex_options, bytesize_type, help_sections, command_aliases, lifecycle_hooks.",
        "**Full audit evidence**: telemetry, diversity matrix, mutation report, validation report, and raw Harbor trial logs.",
        "**Factory unit tests**: pytest tests/ passes 100%.",
    ], size=16.5)
    add_notes(s, "The CLI is the primary interface; the adapter layer makes the architecture multi-repo by design.")

    s = add_slide(prs, "Process Flow")
    add_code(s, """[Pinned Repo @ cf19179e8e2fd54c601378cec9e0d21bb12b6fb1]
   -> (1) AST Analyzer + Baseline P2P Freeze (192 tests)
   -> (2) Disjoint 5-Subsystem Planner + Upstream Existence Guard
   -> (3) Pass A: spec + git-worktree patch  |  Pass B: blind test suite
   -> (3.5) Zero-Leakage Auditor + Canary GUID + Traceability Check
   -> (4) Harbor v0.25.x Packager + harbor lint
   -> (5) harbor run -a nop (0.0)  &  harbor run -a oracle (1.0)
          + bounded traceback-driven self-healing retries
   -> (6) Closed-loop Docker AST Mutation Hardening (15/15 killed)
   -> [generated_tasks/*, dataset.toml, telemetry.json,
       validation_report.md, mutation_report.json]""", size=15.5)
    add_notes(s, "Six stages, each with a concrete artifact and a validation gate.")

    s = add_slide(prs, "Architecture Diagram")
    add_code(s, """                         +-----------------------------+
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
                              -> CppJsonCppAdapter (scaffold)""", size=11.2)
    add_notes(s, "Control plane on top, adapter layer on the side, Docker/Harbor as the execution plane.")

    s = add_slide(prs, "Tech Stack")
    add_bullets(s, [
        "**Language & core tooling**: Python 3.11+, ast, difflib, pydantic, requests, python-dotenv.",
        "**Benchmark framework**: Harbor CLI v0.25.0 (harbor lint, harbor run) and Docker Engine.",
        "**Target repository & runner**: pallets/click 8.5.1 (BSD-3-Clause), pytest==8.4.1, less pager.",
        "**Task containers**: python:3.12-slim, clean git clone + pinned checkout, pip install --no-cache-dir -e .",
        "**LLM backends**: Gemini API (gemini-3.1-flash-lite-preview for the recorded build), with Anthropic, OpenAI, and local CLI providers pluggable.",
        "**Evidence formats**: JSON telemetry, mutation diffs, raw Harbor logs, Markdown validation report.",
    ], size=17)
    add_notes(s, "Everything used is open source or already provided by the hackathon environment.")

    s = add_slide(prs, "Estimated Implementation Cost")
    add_bullets(s, [
        "**Infrastructure cost: $0** — runs fully locally on Docker Desktop with public python:3.12-slim images and open-source Harbor 0.25.0.",
        "**LLM API cost: low** — the recorded five-task build used 8 successful compact JSON calls in total (evidence/telemetry.json).",
        "**Compute cost**: about 6 minutes end-to-end for five tasks (369.7 s recorded), plus short Docker validation runs.",
        "**Scaling cost**: linear in task count; every new task reuses the same adapter, planner, and validation harness.",
        "**Operational cost**: near zero recurring cost; all evidence is plain text/JSON and versioned in Git.",
    ], size=18)
    add_notes(s, "The factory is deliberately cheap: local Docker, open-source harness, and a small number of LLM calls.")

    s = add_slide(prs, "Hackathon Deliverables & Real 5-Task Scorecard")
    _text(s, 0.72, 1.32, 11.9, 0.72,
          "Runnable factory + 5 Harbor v0.25.x packages + raw logs + mutation proof + full documentation.",
          14.5, GRAY)
    rows = [
        ["Task ID", "Subsystem", "lint", "nop", "oracle", "F2P", "P2P", "Retries", "Mutation"],
        ["click_mutex_options", "Parameter Constraint Engine", "PASS", "0.0", "1.0", "12", "192", "3", "3/3"],
        ["click_bytesize_type", "Custom Type Conversion", "PASS", "0.0", "1.0", "12", "192", "1", "3/3"],
        ["click_help_sections", "Help Formatting", "PASS", "0.0", "1.0", "11", "192", "2", "3/3"],
        ["click_command_aliases", "Command Dispatch / Completion", "PASS", "0.0", "1.0", "12", "192", "2", "3/3"],
        ["click_lifecycle_hooks", "Execution Lifecycle", "PASS", "0.0", "1.0", "13", "192", "1", "3/3"],
        ["TOTAL", "5 orthogonal subsystems", "5/5", "5/5", "5/5", "60", "192/task", "9", "15/15"],
    ]
    top, left, width, height = 2.12, 0.55, 12.23, 3.35
    table_shape = s.shapes.add_table(len(rows), len(rows[0]), Inches(left), Inches(top),
                                     Inches(width), Inches(height))
    table = table_shape.table
    widths = [2.35, 2.55, 0.72, 0.72, 0.82, 0.62, 0.95, 0.85, 1.05]
    for i, w in enumerate(widths):
        table.columns[i].width = Inches(w)
    for r, row in enumerate(rows):
        table.rows[r].height = Inches(0.46 if r < 6 else 0.44)
        for c, value in enumerate(row):
            cell = table.cell(r, c)
            cell.margin_left = Inches(0.05)
            cell.margin_right = Inches(0.04)
            cell.margin_top = Inches(0.02)
            cell.margin_bottom = Inches(0.02)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if r == 0:
                cell.fill.fore_color.rgb = NAVY
            elif r == len(rows) - 1:
                cell.fill.fore_color.rgb = GOLD
            else:
                cell.fill.fore_color.rgb = WHITE if r % 2 else SOFT
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if c >= 2 else PP_ALIGN.LEFT
            run = p.add_run()
            run.text = value
            run.font.name = FONT
            run.font.size = Pt(9.2 if r == 0 else 9.4)
            run.font.bold = r == 0 or r == len(rows) - 1
            run.font.color.rgb = WHITE if r == 0 else NAVY
    _text(s, 0.72, 5.62, 11.9, 0.4,
          "All five tasks: harbor lint PASS · nop = 0.0 · oracle = 1.0 · 192/192 baseline tests protected.",
          14, NAVY, True)
    _text(s, 0.72, 6.02, 11.9, 0.4,
          "Mutation: 15/15 deliberately broken implementations killed (100%) inside Docker.",
          14, TEAL, True)
    _text(s, 0.72, 6.48, 11.9, 0.34,
          "Evidence: evidence/telemetry.json · diversity_matrix.json · mutation_report.json · validation_report.md · logs/",
          11.5, GRAY)
    add_notes(s, "This is the judge-facing scorecard. Every value comes from real Harbor and Docker runs in evidence/.")

    s = add_slide(prs, "Thank You")
    _rect(s, 0.72, 1.55, 0.12, 3.9, TEAL)
    _text(s, 1.1, 1.55, 11.4, 0.9, "Team Thrones", 44, NAVY, True)
    _text(s, 1.1, 2.48, 11.4, 0.6,
          '"Fight for the Freedom and Justices in solutions"', 22, GRAY)
    _text(s, 1.1, 3.35, 11.4, 0.5,
          "Innodata AI Hackathon 2026  ·  Track 1: Coding Task Factory", 18, TEAL, True)
    _text(s, 1.1, 3.95, 11.4, 0.5,
          "https://github.com/sanelakshmidharreddy/innodata_AI", 17, NAVY)
    _text(s, 1.1, 4.45, 11.4, 0.5,
          "S. Lakshmidhar Reddy  ·  sanelakshmidharreddy@gmail.com", 15, GRAY)
    add_notes(s, "Thank the judges and point them to the GitHub repository and evidence folder.")

    prs.save(OUT)
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes, {len(prs.slides)} slides)")


if __name__ == "__main__":
    build()
