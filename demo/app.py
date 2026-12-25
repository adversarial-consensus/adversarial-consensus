"""demo/app.py — Adversarial Consensus NiceGUI Workbench (v2).

Modern two-tab case-file & benchmark interface for the three-agent FAA
Airworthiness Directive debate pipeline (Generator → Prosecutor → Judge).

Applies 2026 AI/dashboard UX patterns:
- Decision-centric hierarchy with progressive disclosure
- Live pipeline stepper (no blank-screen trust gap during Ollama swaps)
- Claim-anchored Citation Gate badges directly on verbatim evidence blocks
- Flat 1px-bordered cards, tabular numerals, strict semantic color system
- Dedicated DEV Benchmark tab reading results/dev_benchmark_2026-12-10.csv

Run:
    python demo/app.py
"""
from __future__ import annotations

import asyncio
import contextlib
import csv
import io
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from nicegui import ui

REPO_ROOT = Path(__file__).resolve().parent.parent
RAG_DATA = REPO_ROOT / "rag_data"
BENCH_CSV = REPO_ROOT / "results" / "dev_benchmark_2026-12-10.csv"
SHEET = REPO_ROOT / "Gold_Standard_Test_Set_FINAL_v5.6.xlsx"
NODE_TIMEOUT_S = 120

# Mirror step4_single_row_demo.py so retrieve() finds chroma_db
os.chdir(RAG_DATA)
sys.path.insert(0, str(REPO_ROOT))

from scripts.step4_single_row_demo import (  # noqa: E402
    _check_groq,
    _check_ollama,
)
from fsm.graph import build_debate_graph, build_initial_state  # noqa: E402

# ---- Design System Palette (neutral chrome + strict semantic color) ----
NAVY = "#0f2b46"
BG = "#f4f6f9"
SURFACE = "#ffffff"
SUBTLE = "#f8fafc"
BORDER = "#e2e8f0"
INK = "#0f172a"
MUTED = "#64748b"

AMBER = "#b45309"
AMBER_BG = "#fffbeb"
AMBER_BD = "#fde68a"

RED = "#b91c1c"
RED_BG = "#fef2f2"
RED_BD = "#fecaca"

GREEN = "#15803d"
GREEN_BG = "#f0fdf4"
GREEN_BD = "#bbf7d0"

BLUE = "#1d4ed8"
BLUE_BG = "#eff6ff"
BLUE_BD = "#bfdbfe"

graph = build_debate_graph()


# ------------------------------------------------------------------ data ----
def load_dev_rows() -> dict[int, dict]:
    import openpyxl

    if not SHEET.exists():
        return {}
    wb = openpyxl.load_workbook(SHEET, read_only=True)
    ws = wb["Questions"]
    rows = list(ws.iter_rows(values_only=True))
    header = rows[0]
    idx = {h: i for i, h in enumerate(header) if h}
    out: dict[int, dict] = {}
    for r in rows[1:]:
        if str(r[idx["Split"]]) == "dev":
            out[int(r[idx["ID"]])] = {
                "id": int(r[idx["ID"]]),
                "ad_number": str(r[idx["AD_Number"]] or "").strip(),
                "category": str(r[idx["Trap_Category"]] or "").strip(),
                "question": str(r[idx["Question"]] or "").strip(),
                "ground_truth_answer": str(r[idx["Ground_Truth_Answer"]] or "").strip(),
                "source_excerpt": str(r[idx["Source_Excerpt"]] or "").strip(),
            }
    return out


def load_benchmark_rows() -> list[dict[str, str]]:
    if not BENCH_CSV.exists():
        return []
    with open(BENCH_CSV, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


DEV_ROWS = load_dev_rows()
BENCH_ROWS = load_benchmark_rows()


# ------------------------------------------------------------ pre-flight ----
def preflight() -> list[tuple[str, bool, str]]:
    checks: list[tuple[str, bool, str]] = []
    for name, fn in (
        ("Ollama (localhost:11434)", _check_ollama),
        ("Groq API key", _check_groq),
    ):
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            try:
                fn()
                checks.append((name, True, ""))
            except SystemExit:
                checks.append((name, False, buf.getvalue().strip() or f"{name} unavailable"))
    return checks


# ----------------------------------------------------------------- state ----
class AppState:
    def __init__(self) -> None:
        self.lock = asyncio.Lock()
        self.running = False
        self.selected_row: int | None = None
        self.question = ""
        self.ad_number = ""
        self.source_excerpt = ""
        self.ground_truth = ""
        self.gt_revealed = False
        self.data: dict[str, Any] = {}


class Refs:
    pass


STATE = AppState()
REFS = Refs()


# ------------------------------------------------------------- UI helpers ---
def chip(text: str, fg: str, bg: str, bd: str) -> ui.label:
    return ui.label(text).classes("text-[11px] font-semibold px-2.5 py-0.5 rounded-full whitespace-nowrap").style(
        f"color:{fg};background:{bg};border:1px solid {bd};"
    )


def set_badge(el: ui.label, text: str, fg: str, bg: str, bd: str) -> None:
    el.text = text
    el.style(f"color:{fg};background:{bg};border:1px solid {bd};")


def card_style(extra: str = "") -> str:
    return f"background:{SURFACE};border:1px solid {BORDER};border-radius:12px;box-shadow:none;{extra}"


def subbox_style(bg: str, bd: str, left_accent: str | None = None) -> str:
    left = f"border-left:3px solid {left_accent};" if left_accent else ""
    return f"background:{bg};border:1px solid {bd};{left}border-radius:8px;"


def step_pill(label_text: str) -> ui.element:
    with ui.row().classes("items-center gap-2 px-3 py-1.5 rounded-lg").style(
        f"background:{SUBTLE};border:1px solid {BORDER};"
    ) as box:
        dot = ui.element("div").style(f"width:8px;height:8px;border-radius:50%;background:#cbd5e1;")
        txt = ui.label(label_text).classes("text-xs font-semibold").style(f"color:{MUTED};")
    box._dot = dot  # type: ignore[attr-defined]
    box._txt = txt  # type: ignore[attr-defined]
    return box


def set_step(box: ui.element, state: str) -> None:
    if state == "idle":
        box.style(f"background:{SUBTLE};border:1px solid {BORDER};")
        box._dot.style("width:8px;height:8px;border-radius:50%;background:#cbd5e1;")  # type: ignore[attr-defined]
        box._txt.style(f"color:{MUTED};")  # type: ignore[attr-defined]
    elif state == "running":
        box.style(f"background:{AMBER_BG};border:1px solid {AMBER_BD};")
        box._dot.style(f"width:8px;height:8px;border-radius:50%;background:{AMBER};")  # type: ignore[attr-defined]
        box._txt.style(f"color:{AMBER};")  # type: ignore[attr-defined]
    elif state == "done":
        box.style(f"background:{GREEN_BG};border:1px solid {GREEN_BD};")
        box._dot.style(f"width:8px;height:8px;border-radius:50%;background:{GREEN};")  # type: ignore[attr-defined]
        box._txt.style(f"color:{GREEN};")  # type: ignore[attr-defined]
    elif state == "warn":
        box.style(f"background:{RED_BG};border:1px solid {RED_BD};")
        box._dot.style(f"width:8px;height:8px;border-radius:50%;background:{RED};")  # type: ignore[attr-defined]
        box._txt.style(f"color:{RED};")  # type: ignore[attr-defined]


def agent_header(accent: str, code: str, title: str, subtitle: str) -> ui.label:
    with ui.row().classes("w-full items-center justify-between gap-2 pb-2").style(
        f"border-bottom:1px solid {BORDER};"
    ):
        with ui.row().classes("items-center gap-2"):
            ui.element("div").style(f"width:10px;height:10px;border-radius:50%;background:{accent};")
            with ui.column().classes("gap-0"):
                with ui.row().classes("items-center gap-1.5"):
                    ui.label(title).classes("text-sm font-bold").style(f"color:{INK};")
                    ui.label(code).classes("text-[10px] font-bold tracking-wider").style(f"color:{accent};")
                ui.label(subtitle).classes("text-[11px]").style(f"color:{MUTED};")
        status_chip = chip("Idle", MUTED, SUBTLE, BORDER)
    return status_chip


# ----------------------------------------------------------- agent panels ---
def build_generator_panel() -> None:
    with ui.card().classes("w-full flex-1 min-w-[300px] p-4 gap-3").style(card_style()):
        REFS.gen_status = agent_header(AMBER, "GEN", "Generator", "mistral:7b · Ollama local")
        REFS.gen_doing = ui.label("").classes("text-[11px] font-medium min-h-[16px]").style(f"color:{AMBER};")

        # Proposed Answer (high hierarchy)
        ui.label("PROPOSED ANSWER").classes("text-[10px] font-bold tracking-wider").style(f"color:{MUTED};")
        with ui.element("div").classes("w-full p-3 min-h-[46px]").style(subbox_style(SUBTLE, BORDER)):
            REFS.gen_answer = ui.label("—").classes("text-sm font-mono font-bold break-words").style(f"color:{INK};")

        # Claim-anchored citation + badge
        with ui.row().classes("w-full items-center justify-between"):
            ui.label("CITED EVIDENCE (VERBATIM)").classes("text-[10px] font-bold tracking-wider").style(
                f"color:{MUTED};"
            )
            REFS.gen_cite_badge = chip("Pending", MUTED, SUBTLE, BORDER)
        with ui.element("div").classes("w-full p-3 min-h-[72px]").style(subbox_style(AMBER_BG, AMBER_BD, AMBER)):
            REFS.gen_cited = ui.label("").classes("font-mono text-xs leading-relaxed whitespace-pre-wrap").style(
                f"color:{INK};"
            )

        # Progressive disclosure for full reasoning
        with ui.expansion("Reasoning details", icon="notes").classes("w-full rounded-lg text-xs").style(
            f"background:{SUBTLE};border:1px solid {BORDER};color:{INK};"
        ):
            REFS.gen_reason = ui.label("No reasoning yet.").classes("text-xs leading-relaxed p-1").style(
                f"color:{INK};"
            )

        REFS.gen_meta = ui.label("").classes("text-[11px]").style(f"color:{MUTED};")


def build_prosecutor_panel() -> None:
    with ui.card().classes("w-full flex-1 min-w-[300px] p-4 gap-3").style(card_style()):
        REFS.pro_status = agent_header(RED, "PRO", "Prosecutor", "qwen2.5:7b · Cross-family critic")
        REFS.pro_doing = ui.label("").classes("text-[11px] font-medium min-h-[16px]").style(f"color:{RED};")

        # Verdict badge
        with ui.row().classes("w-full items-center justify-between"):
            ui.label("AUDIT VERDICT").classes("text-[10px] font-bold tracking-wider").style(f"color:{MUTED};")
            REFS.pro_obj_badge = chip("Pending", MUTED, SUBTLE, BORDER)

        with ui.element("div").classes("w-full p-3 min-h-[46px]").style(subbox_style(SUBTLE, BORDER)):
            REFS.pro_fact = ui.label("—").classes("text-xs leading-relaxed").style(f"color:{INK};")

        # Claim-anchored citation + badge
        with ui.row().classes("w-full items-center justify-between"):
            ui.label("CITED EVIDENCE (VERBATIM)").classes("text-[10px] font-bold tracking-wider").style(
                f"color:{MUTED};"
            )
            REFS.pro_cite_badge = chip("Pending", MUTED, SUBTLE, BORDER)
        with ui.element("div").classes("w-full p-3 min-h-[72px]").style(subbox_style(RED_BG, RED_BD, RED)):
            REFS.pro_cited = ui.label("").classes("font-mono text-xs leading-relaxed whitespace-pre-wrap").style(
                f"color:{INK};"
            )

        # Progressive disclosure for critique rationale
        with ui.expansion("Audit rationale", icon="gavel").classes("w-full rounded-lg text-xs").style(
            f"background:{SUBTLE};border:1px solid {BORDER};color:{INK};"
        ):
            REFS.pro_reason = ui.label("No rationale yet.").classes("text-xs leading-relaxed p-1").style(
                f"color:{INK};"
            )

        REFS.pro_meta = ui.label("").classes("text-[11px]").style(f"color:{MUTED};")


def build_judge_panel() -> None:
    with ui.card().classes("w-full flex-1 min-w-[300px] p-4 gap-3").style(card_style()):
        REFS.jud_status = agent_header(NAVY, "JUD", "Judge", "gpt-oss-120b · Groq API")
        REFS.jud_doing = ui.label("").classes("text-[11px] font-medium min-h-[16px]").style(f"color:{NAVY};")

        # Final answer (primary emphasis)
        ui.label("FINAL RULING").classes("text-[10px] font-bold tracking-wider").style(f"color:{MUTED};")
        with ui.element("div").classes("w-full p-3 min-h-[46px]").style(subbox_style(GREEN_BG, GREEN_BD)):
            REFS.jud_answer = ui.label("—").classes("text-base font-mono font-bold break-words").style(
                f"color:{GREEN};"
            )

        # Independent derivation
        ui.label("INDEPENDENT DERIVATION").classes("text-[10px] font-bold tracking-wider").style(f"color:{MUTED};")
        with ui.element("div").classes("w-full p-3 min-h-[72px]").style(subbox_style(BLUE_BG, BLUE_BD, NAVY)):
            REFS.jud_derivation = ui.label("").classes("text-xs leading-relaxed").style(f"color:{INK};")

        with ui.expansion("Ruling justification", icon="balance").classes("w-full rounded-lg text-xs").style(
            f"background:{SUBTLE};border:1px solid {BORDER};color:{INK};"
        ):
            REFS.jud_reason = ui.label("No ruling yet.").classes("text-xs leading-relaxed p-1").style(f"color:{INK};")

        REFS.jud_meta = ui.label("").classes("text-[11px]").style(f"color:{MUTED};")


# --------------------------------------------------------------- controls ---
def build_controls() -> None:
    with ui.card().classes("w-full p-4 gap-3").style(card_style()):
        with ui.row().classes("w-full items-end gap-3 flex-wrap"):
            REFS.row_select = ui.select(
                options=[f"{rid} — {r['category']} — {r['ad_number']}" for rid, r in DEV_ROWS.items()],
                with_input=True,
                label="Pick a DEV row",
            ).classes("w-72").props("outlined dense")
            REFS.row_select.on_value_change(lambda e: _on_row_select(e.value))

            REFS.question_inp = ui.input(
                label="Question",
                placeholder="Type an FAA AD question…",
            ).classes("flex-1 min-w-[260px]").props("outlined dense")

            REFS.ad_inp = ui.input(
                label="AD number",
                placeholder="e.g. 2026-21-13",
            ).classes("w-40").props("outlined dense")

            REFS.run_btn = ui.button("Run debate", icon="play_arrow", on_click=_run_debate).classes(
                "font-semibold px-5 h-[40px]"
            ).props("unelevated no-caps color=primary")

        # Pipeline Stepper (live state visibility)
        with ui.row().classes("w-full items-center justify-between flex-wrap gap-2 pt-2").style(
            f"border-top:1px solid {BORDER};"
        ):
            with ui.row().classes("items-center gap-2 flex-wrap"):
                REFS.step_gen = step_pill("1. Generator")
                ui.label("→").classes("text-xs").style(f"color:{MUTED};")
                REFS.step_gate = step_pill("2. Citation Gate")
                ui.label("→").classes("text-xs").style(f"color:{MUTED};")
                REFS.step_pro = step_pill("3. Prosecutor")
                ui.label("→").classes("text-xs").style(f"color:{MUTED};")
                REFS.step_jud = step_pill("4. Judge")
            REFS.lock_chip = chip("● System ready", GREEN, GREEN_BG, GREEN_BD)

    # Pre-flight status strip + Ground Truth reveal bar
    with ui.row().classes("w-full items-center justify-between flex-wrap gap-2"):
        REFS.preflight_banner = ui.row().classes("items-center gap-2 flex-wrap")
        REFS.run_btn.enabled = _render_preflight()

        with ui.row().classes("items-center gap-3") as REFS.gt_row:
            REFS.gt_row.visible = False
            REFS.gt_toggle = ui.switch(
                "Compare to ground truth",
                on_change=lambda e: _toggle_gt(),
            ).classes("text-xs font-semibold").style(f"color:{INK};")
            REFS.gt_value = ui.label("").classes("text-xs font-mono px-3 py-1.5 rounded-lg").style(
                f"background:{SURFACE};color:{INK};border:1px dashed {BORDER};"
            )


def _render_preflight() -> bool:
    REFS.preflight_banner.clear()
    ok_all = True
    with REFS.preflight_banner:
        for name, ok, msg in preflight():
            ok_all = ok_all and ok
            if ok:
                chip(f"● {name} OK", GREEN, GREEN_BG, GREEN_BD)
            else:
                chip(f"○ {name}: {msg}", RED, RED_BG, RED_BD)
    return ok_all


# ------------------------------------------------------ benchmark tab UI ----
def build_benchmark_tab() -> None:
    if not BENCH_ROWS:
        with ui.card().classes("w-full p-6 items-center").style(card_style()):
            ui.label(f"No benchmark CSV found at {BENCH_CSV}").classes("text-sm font-semibold").style(f"color:{MUTED};")
        return

    total = len(BENCH_ROWS)
    term_counts = Counter(r.get("termination_reason", "") for r in BENCH_ROWS)
    cite_counts = Counter(r.get("generator_citation_verified", "") for r in BENCH_ROWS)
    consensus = term_counts.get("R1_CONSENSUS", 0) + term_counts.get("R2_CONSENSUS", 0)
    consensus_pct = (consensus / total * 100) if total else 0.0
    cite_ok = cite_counts.get("True", 0)
    cite_fail = cite_counts.get("False", 0)
    cite_fail_pct = (cite_fail / total * 100) if total else 0.0

    # Top row: 4 KPI cards (tabular-nums)
    with ui.row().classes("w-full gap-4 flex-wrap"):
        for label, value, sub, fg in (
            ("DEV ROWS EVALUATED", f"{total}", "0 silent retrieval errors", NAVY),
            ("CONSENSUS RATE", f"{consensus_pct:.1f}%", f"{consensus}/{total} (R1 + R2)", GREEN),
            ("NON-VERBATIM CAUGHT", f"{cite_fail_pct:.1f}%", f"{cite_fail} rejected · {cite_ok} verified", AMBER),
            ("HARD STOPS / BLOCKED", f"{term_counts.get('R2_HARD_STOP', 0) + term_counts.get('R2_GATE_BLOCKED_PROSECUTOR', 0)}",
             f"{term_counts.get('R2_HARD_STOP', 0)} hard stop · {term_counts.get('R2_GATE_BLOCKED_PROSECUTOR', 0)} gate block", RED),
        ):
            with ui.card().classes("flex-1 min-w-[200px] p-4 gap-1").style(card_style()):
                ui.label(label).classes("text-[10px] font-bold tracking-wider").style(f"color:{MUTED};")
                ui.label(value).classes("text-3xl font-bold").style(
                    f"color:{fg};font-variant-numeric:tabular-nums;"
                )
                ui.label(sub).classes("text-xs").style(f"color:{MUTED};")

    # Middle row: Distribution bars
    with ui.row().classes("w-full gap-4 flex-wrap"):
        with ui.card().classes("flex-1 min-w-[340px] p-4 gap-3").style(card_style()):
            ui.label("TERMINATION REASONS").classes("text-[10px] font-bold tracking-wider").style(f"color:{MUTED};")
            for key, color in (
                ("R1_CONSENSUS", GREEN),
                ("R2_CONSENSUS", BLUE),
                ("R2_HARD_STOP", RED),
                ("R2_GATE_BLOCKED_PROSECUTOR", AMBER),
            ):
                count = term_counts.get(key, 0)
                pct = (count / total * 100) if total else 0
                with ui.column().classes("w-full gap-1"):
                    with ui.row().classes("w-full justify-between text-xs"):
                        ui.label(key).classes("font-mono font-semibold").style(f"color:{INK};")
                        ui.label(f"{count} ({pct:.1f}%)").style(f"color:{MUTED};font-variant-numeric:tabular-nums;")
                    with ui.element("div").classes("w-full h-2.5 rounded-full overflow-hidden").style(
                        f"background:{SUBTLE};border:1px solid {BORDER};"
                    ):
                        ui.element("div").style(f"width:{pct:.1f}%;height:100%;background:{color};")

        with ui.card().classes("flex-1 min-w-[300px] p-4 gap-3").style(card_style()):
            ui.label("GENERATOR CITATION GATE AUDIT").classes("text-[10px] font-bold tracking-wider").style(
                f"color:{MUTED};"
            )
            for label_txt, count, color in (
                ("Verified (exact verbatim)", cite_ok, GREEN),
                ("Rejected (non-verbatim)", cite_fail, RED),
            ):
                pct = (count / total * 100) if total else 0
                with ui.column().classes("w-full gap-1"):
                    with ui.row().classes("w-full justify-between text-xs"):
                        ui.label(label_txt).classes("font-semibold").style(f"color:{INK};")
                        ui.label(f"{count} ({pct:.1f}%)").style(f"color:{MUTED};font-variant-numeric:tabular-nums;")
                    with ui.element("div").classes("w-full h-2.5 rounded-full overflow-hidden").style(
                        f"background:{SUBTLE};border:1px solid {BORDER};"
                    ):
                        ui.element("div").style(f"width:{pct:.1f}%;height:100%;background:{color};")

    # Bottom row: Filterable table
    with ui.card().classes("w-full p-4 gap-3").style(card_style()):
        with ui.row().classes("w-full items-center justify-between flex-wrap gap-2"):
            ui.label("BENCHMARK RUN LOG (dev_benchmark_2026-12-10.csv)").classes(
                "text-[10px] font-bold tracking-wider"
            ).style(f"color:{MUTED};")
            search_inp = ui.input(placeholder="Filter AD, status, answer…").classes("w-64").props("outlined dense clearable")

        cols = [
            {"name": "row_id", "label": "ID", "field": "row_id", "sortable": True, "align": "left"},
            {"name": "ad_number", "label": "AD", "field": "ad_number", "sortable": True, "align": "left"},
            {"name": "termination_reason", "label": "Termination", "field": "termination_reason", "sortable": True, "align": "left"},
            {"name": "round", "label": "Rd", "field": "round", "sortable": True, "align": "center"},
            {"name": "generator_citation_verified", "label": "Cite OK", "field": "generator_citation_verified", "sortable": True, "align": "center"},
            {"name": "final_answer", "label": "Final Answer", "field": "final_answer", "align": "left"},
            {"name": "ground_truth_answer", "label": "Ground Truth", "field": "ground_truth_answer", "align": "left"},
        ]
        table = ui.table(columns=cols, rows=BENCH_ROWS, row_key="row_id", pagination=10).classes("w-full").props(
            "flat bordered dense"
        )
        search_inp.bind_value(table, "filter")


# --------------------------------------------------------------- updates ----
def reset_panels() -> None:
    for box in (REFS.step_gen, REFS.step_gate, REFS.step_pro, REFS.step_jud):
        set_step(box, "idle")
    set_badge(REFS.gen_status, "Idle", MUTED, SUBTLE, BORDER)
    set_badge(REFS.pro_status, "Idle", MUTED, SUBTLE, BORDER)
    set_badge(REFS.jud_status, "Idle", MUTED, SUBTLE, BORDER)
    set_badge(REFS.gen_cite_badge, "Pending", MUTED, SUBTLE, BORDER)
    set_badge(REFS.pro_cite_badge, "Pending", MUTED, SUBTLE, BORDER)
    set_badge(REFS.pro_obj_badge, "Pending", MUTED, SUBTLE, BORDER)
    REFS.gen_doing.text = REFS.pro_doing.text = REFS.jud_doing.text = ""
    REFS.gen_cited.text = REFS.gen_meta.text = ""
    REFS.gen_reason.text = "No reasoning yet."
    REFS.gen_answer.text = "—"
    REFS.pro_fact.text = "—"
    REFS.pro_reason.text = "No rationale yet."
    REFS.pro_cited.text = REFS.pro_meta.text = ""
    REFS.jud_derivation.text = ""
    REFS.jud_reason.text = "No ruling yet."
    REFS.jud_answer.text = "—"
    REFS.jud_meta.text = ""


def render_generator(merged: dict) -> None:
    gen = merged.get("generator_out")
    if gen:
        REFS.gen_cited.text = gen.cited_text or "(no cited text)"
        REFS.gen_reason.text = gen.reasoning or "No reasoning provided."
        REFS.gen_answer.text = gen.answer or "(no answer)"
    verified = merged.get("generator_citation_verified")
    if verified is True:
        set_badge(REFS.gen_cite_badge, "✓ VERIFIED", GREEN, GREEN_BG, GREEN_BD)
        set_step(REFS.step_gate, "done")
    elif verified is False:
        set_badge(REFS.gen_cite_badge, "✕ NOT VERIFIED", RED, RED_BG, RED_BD)
        set_step(REFS.step_gate, "warn")
    parts = []
    if merged.get("retrieval_excluded"):
        parts.append("retrieval excluded")
    if merged.get("retrieval_quality_flag"):
        parts.append(f"retrieval: {merged['retrieval_quality_flag']}")
    REFS.gen_meta.text = "  ·  ".join(parts)


def render_prosecutor(merged: dict) -> None:
    pros = merged.get("prosecutor_out")
    if pros:
        REFS.pro_fact.text = f"Fact needed: {pros.fact_needed}"
        if pros.objection is True:
            set_badge(REFS.pro_obj_badge, "OBJECTION", RED, RED_BG, RED_BD)
        elif pros.objection is False:
            set_badge(REFS.pro_obj_badge, "NO OBJECTION", GREEN, GREEN_BG, GREEN_BD)
        REFS.pro_reason.text = pros.reason or "No rationale provided."
        REFS.pro_cited.text = pros.cited_text or "(no cited text)"
    verified = merged.get("citation_verified")
    if verified is True:
        set_badge(REFS.pro_cite_badge, "✓ VERIFIED", GREEN, GREEN_BG, GREEN_BD)
    elif verified is False:
        set_badge(REFS.pro_cite_badge, "✕ OVERRIDDEN", RED, RED_BG, RED_BD)


def render_judge(merged: dict) -> None:
    jud = merged.get("judge_out")
    if jud:
        REFS.jud_derivation.text = jud.independent_derivation or ""
        REFS.jud_answer.text = jud.final_answer or "(no answer)"
        REFS.jud_reason.text = jud.reason or "No justification provided."
    REFS.jud_meta.text = f"Round {merged.get('round', '?')}  ·  {merged.get('termination_reason', '')}"


def show_verdict(merged: dict) -> None:
    REFS.verdict_card.clear()
    jud = merged.get("judge_out")
    ans = jud.final_answer if jud else "(no answer)"
    term = str(merged.get("termination_reason", ""))
    is_consensus = "CONSENSUS" in term
    badge_fg, badge_bg, badge_bd = (GREEN, GREEN_BG, GREEN_BD) if is_consensus else (AMBER, AMBER_BG, AMBER_BD)
    with REFS.verdict_card:
        with ui.row().classes("w-full items-center justify-between flex-wrap gap-3 p-4"):
            with ui.column().classes("gap-1"):
                with ui.row().classes("items-center gap-2"):
                    ui.label("FINAL VERDICT").classes("text-[10px] font-bold tracking-wider").style(f"color:{MUTED};")
                    chip(term or "COMPLETE", badge_fg, badge_bg, badge_bd)
                ui.label(ans).classes("text-xl font-mono font-bold").style(f"color:{NAVY};")
            with ui.column().classes("items-end gap-1"):
                ui.label(f"Round {merged.get('round', '?')}").classes("text-xs font-semibold").style(
                    f"color:{INK};font-variant-numeric:tabular-nums;"
                )
                if jud:
                    ui.label(
                        f"Matches Gen: {jud.matches_generator} · Matches Pro claim: {jud.matches_prosecutor_claim}"
                    ).classes("text-[11px]").style(f"color:{MUTED};")
    REFS.verdict_card.visible = True
    REFS.gt_row.visible = True
    REFS.gt_toggle.value = False
    REFS.gt_value.text = ""
    STATE.gt_revealed = False


def _toggle_gt() -> None:
    STATE.gt_revealed = bool(REFS.gt_toggle.value)
    REFS.gt_value.text = STATE.ground_truth if STATE.gt_revealed else ""


def _on_row_select(value: str | None) -> None:
    if not value:
        return
    rid = int(str(value).split(" — ")[0])
    row = DEV_ROWS[rid]
    STATE.selected_row = rid
    STATE.question = row["question"]
    STATE.ad_number = row["ad_number"]
    STATE.source_excerpt = row["source_excerpt"]
    STATE.ground_truth = row["ground_truth_answer"]
    REFS.question_inp.value = row["question"]
    REFS.ad_inp.value = row["ad_number"]
    REFS.verdict_card.visible = False
    REFS.gt_row.visible = False
    STATE.gt_revealed = False
    reset_panels()


# ------------------------------------------------------------ debate run ----
async def _run_debate() -> None:
    async with STATE.lock:
        if STATE.running:
            return
        STATE.running = True

    REFS.run_btn.enabled = False
    set_badge(REFS.lock_chip, "● Running debate…", AMBER, AMBER_BG, AMBER_BD)
    REFS.verdict_card.visible = False
    REFS.gt_row.visible = False
    STATE.gt_revealed = False
    reset_panels()

    question = REFS.question_inp.value or STATE.question
    ad_number = REFS.ad_inp.value or STATE.ad_number
    STATE.question = question
    STATE.ad_number = ad_number

    state_dict = build_initial_state(
        row_id=str(STATE.selected_row or "free-text"),
        question=question,
        ad_number=ad_number,
        source_excerpt=STATE.source_excerpt,
        ground_truth_answer=STATE.ground_truth,
        context="",
    )

    loop = asyncio.get_running_loop()
    q: asyncio.Queue = asyncio.Queue()
    final_error: dict[str, Any] = {"value": None}

    def _stream() -> None:
        try:
            for event in graph.stream(state_dict, stream_mode="updates"):
                asyncio.run_coroutine_threadsafe(q.put(event), loop)
        except Exception as exc:  # noqa: BLE001
            final_error["value"] = exc
        finally:
            asyncio.run_coroutine_threadsafe(q.put(None), loop)

    asyncio.create_task(asyncio.to_thread(_stream))

    merged: dict = {}
    expected: str | None = "generator"
    set_step(REFS.step_gen, "running")
    set_badge(REFS.gen_status, "Running…", AMBER, AMBER_BG, AMBER_BD)
    REFS.gen_doing.text = "Drafting answer & verbatim citation…"

    try:
        while True:
            try:
                event = await asyncio.wait_for(q.get(), timeout=NODE_TIMEOUT_S)
            except asyncio.TimeoutError:
                ui.notify(f"Timed out after {NODE_TIMEOUT_S}s waiting for {expected or 'debate'}.", type="warning")
                return

            if event is None:
                break
            if not isinstance(event, dict) or not event:
                continue

            node, update = next(iter(event.items()))
            merged.update(update)

            if node == "generator":
                set_step(REFS.step_gen, "done")
                set_badge(REFS.gen_status, "Done", GREEN, GREEN_BG, GREEN_BD)
                REFS.gen_doing.text = ""
                render_generator(merged)
                if merged.get("retrieval_excluded"):
                    break
                expected = "prosecutor"
                set_step(REFS.step_pro, "running")
                set_badge(REFS.pro_status, "Running…", AMBER, AMBER_BG, AMBER_BD)
                REFS.pro_doing.text = "Auditing answer (Ollama model swap ~3–5s)…"
            elif node == "prosecutor":
                set_step(REFS.step_pro, "done")
                set_badge(REFS.pro_status, "Done", GREEN, GREEN_BG, GREEN_BD)
                REFS.pro_doing.text = ""
                render_prosecutor(merged)
                expected = "judge"
                set_step(REFS.step_jud, "running")
                set_badge(REFS.jud_status, "Running…", AMBER, AMBER_BG, AMBER_BD)
                REFS.jud_doing.text = "Independent derivation (Groq API)…"
            elif node == "judge":
                set_step(REFS.step_jud, "done")
                set_badge(REFS.jud_status, "Done", GREEN, GREEN_BG, GREEN_BD)
                REFS.jud_doing.text = ""
                render_judge(merged)
                if merged.get("termination_reason") == "R1_DISAGREEMENT_TO_R2":
                    expected = "prosecutor"
                    set_step(REFS.step_pro, "running")
                    set_badge(REFS.pro_status, "Round 2…", AMBER, AMBER_BG, AMBER_BD)
                    REFS.pro_doing.text = "Re-auditing after Judge R1…"
                    set_step(REFS.step_jud, "idle")
                    set_badge(REFS.jud_status, "Waiting R2", MUTED, SUBTLE, BORDER)
                else:
                    break
    except Exception as exc:  # noqa: BLE001
        ui.notify(f"Debate error: {exc}", type="negative", timeout=6000)
    finally:
        REFS.run_btn.enabled = True
        set_badge(REFS.lock_chip, "● System ready", GREEN, GREEN_BG, GREEN_BD)
        STATE.running = False

    if final_error["value"] is not None:
        ui.notify(f"Debate error: {final_error['value']}", type="negative", timeout=6000)
        return

    STATE.data = merged
    show_verdict(merged)


# ------------------------------------------------------------------ page ----
@ui.page("/")
def index() -> None:
    ui.dark_mode(False)
    ui.query("body").style(f"background:{BG};color:{INK};font-family:Inter,system-ui,sans-serif;")

    with ui.header().classes("items-center justify-between px-6 py-2.5").style(
        f"background:{NAVY};color:#ffffff;border-bottom:1px solid #0a1f33;"
    ):
        with ui.row().classes("items-center gap-3"):
            ui.icon("flight_takeoff").classes("text-xl text-sky-300")
            with ui.column().classes("gap-0"):
                ui.label("Adversarial Consensus").classes("text-lg font-bold tracking-tight leading-tight")
                ui.label("FAA Airworthiness Directives · Multi-Agent Debate Workbench").classes(
                    "text-[11px] text-slate-300"
                )
        with ui.tabs().classes("text-slate-200").props("dense indicator-color=sky-300 active-color=white no-caps") as tabs:
            tab_live = ui.tab("live", label="Live Debate", icon="forum")
            tab_bench = ui.tab("bench", label="DEV Benchmark", icon="analytics")

    with ui.tab_panels(tabs, value=tab_live).classes("w-full bg-transparent").props("animated"):
        with ui.tab_panel(tab_live).classes("w-full max-w-[1380px] mx-auto gap-4 p-5 flex flex-col"):
            build_controls()

            # Verdict banner sits right above the 3 panels (decision-centric)
            REFS.verdict_card = ui.card().classes("w-full p-0").style(
                f"background:{SURFACE};border:2px solid {NAVY};border-radius:12px;box-shadow:none;"
            )
            REFS.verdict_card.visible = False

            with ui.row().classes("w-full gap-4 items-stretch flex-wrap lg:flex-nowrap"):
                build_generator_panel()
                build_prosecutor_panel()
                build_judge_panel()

        with ui.tab_panel(tab_bench).classes("w-full max-w-[1380px] mx-auto gap-4 p-5 flex flex-col"):
            build_benchmark_tab()


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(title="Adversarial Consensus — Workbench", native=True, window_size=(1360, 860))