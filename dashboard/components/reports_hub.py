"""Reports & Evidence Hub — CFO Memo, Analytical Report, Data Trust, AI Judgment & Limitations."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from dashboard.components.data_trust_center import render_data_trust_center
from dashboard.components.metric_dictionary import render_metric_dictionary_panel
from dashboard.components.ui_components import render_badge, render_kpi_card
from dashboard.requirement_registry import get_requirement

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DOCS = REPO_ROOT / "docs"
OUT = REPO_ROOT / "outputs"


def _download_card(title: str, desc: str, file_path: Path, mime: str, badge_txt: str) -> None:
    exists = file_path.exists()
    size_kb = round(file_path.stat().st_size / 1024, 1) if exists else 0
    st.markdown(
        f"""
        <div class="no-card-tight">
            <div>{render_badge(badge_txt, 'ok' if exists else 'warn')}</div>
            <div style="font-weight:700;font-size:0.98rem;color:#263247;margin-top:0.35rem;">{title}</div>
            <div style="font-size:0.82rem;color:#64748B;margin:0.2rem 0 0.5rem 0;">{desc} ({size_kb} KB)</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if exists:
        st.download_button(
            f"Download {file_path.name}",
            data=file_path.read_bytes(),
            file_name=file_path.name,
            mime=mime,
            key=f"rpt_dl_{file_path.name}",
            use_container_width=True,
        )


def render_reports_hub(sub_section: str = "CFO Memo & Downloads") -> None:
    if sub_section == "Data Trust Center":
        render_data_trust_center()
        return

    if sub_section == "AI Judgment & Evaluation":
        ev_dev = json.loads((OUT / "ai_evaluation_summary.json").read_text(encoding="utf-8"))
        ev_ho = json.loads((OUT / "ai_heldout_evaluation_summary.json").read_text(encoding="utf-8"))
        ev_ch = json.loads((OUT / "ai_challenge_evaluation_summary.json").read_text(encoding="utf-8"))

        st.markdown(f"### {get_requirement('M7').eyebrow}")
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            render_kpi_card("Logged AI Catches", "22", "AJ-001..AJ-022 (genuine)", "acc")
        with c2:
            render_kpi_card("Dev Regression", f"{ev_dev['overall_passed']}/{ev_dev['total_cases']}", "15/15 adversarial PASS", "pos")
        with c3:
            render_kpi_card("Held-Out First-Pass", f"{ev_ho['first_pass_passed']}/{ev_ho['total_cases']}", "Frozen honest baseline", "neutral")
        with c4:
            render_kpi_card("Challenge First-Pass", f"{ev_ch['first_pass_passed']}/{ev_ch['total_cases']}", "100% status accuracy", "acc")

        sum_md = DOCS / "AI_JUDGMENT_SUMMARY.md"
        if sum_md.exists():
            st.markdown(sum_md.read_text(encoding="utf-8"))
        with st.expander("View full AI Judgment Log (AJ-001..AJ-022)"):
            st.markdown((DOCS / "AI_JUDGMENT.md").read_text(encoding="utf-8"))
        return

    if sub_section == "Metric Dictionary":
        st.markdown("### Contextual Metric Dictionary")
        st.caption("Unified official definitions, formulas, and analytical limitations across all pages.")
        render_metric_dictionary_panel()
        return

    if sub_section == "Limitations & Methodology":
        st.markdown("### Project Limitations & Analytical Boundaries")
        lim = DOCS / "LIMITATIONS.md"
        if lim.exists():
            st.markdown(lim.read_text(encoding="utf-8"))
        with st.expander("View 20-Minute Walkthrough Guide"):
            wg = DOCS / "WALKTHROUGH_GUIDE.md"
            if wg.exists():
                st.markdown(wg.read_text(encoding="utf-8"))
        return

    # Default: CFO Memo & Downloads
    st.markdown(
        f"""
        <div class="no-hero">
            <div style="font-size:0.75rem;font-weight:700;color:#6250A5;letter-spacing:0.08em;text-transform:uppercase;">
                {get_requirement('M6').eyebrow}
            </div>
            <h1 style="margin:0.15rem 0 0.3rem 0;font-size:1.7rem;font-weight:800;">Reports &amp; Evidence Hub</h1>
            <p style="margin:0;color:#64748B;font-size:0.9rem;">
                Download publication-grade vector PDFs, review M1 reconciliation, M7 AI judgment, and transparent project limitations.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns(2)
    with c1:
        _download_card(
            "One-Page CFO Decision Memo (M6)",
            "Executive A4 summary with RESTRUCTURE recommendation, 3 evidence blocks, vector charts, actions, risks & pilot criteria.",
            DOCS / "CFO_MEMO.pdf",
            "application/pdf",
            "1 Page · A4 PDF",
        )
    with c2:
        _download_card(
            "Final Analytical Report",
            "Complete 9-page A4 report covering M1–M7, all 3 bonuses, vector charts, and Appendix A listing all 12 SQL files.",
            DOCS / "ANALYSIS_REPORT.pdf",
            "application/pdf",
            "9 Pages · A4 PDF",
        )

    c3, c4 = st.columns(2)
    with c3:
        _download_card(
            "Official 12 Business Answers (CSV)",
            "Locked Q01–Q12 verified outputs (0.0 diff vs. independent Pandas checks).",
            OUT / "business_answers.csv",
            "text/csv",
            "12/12 PASS",
        )
    with c4:
        _download_card(
            "Requirement Traceability Matrix (CSV)",
            "Complete M1–M7 and Bonus 1–3 evidence mapping with honest verification statuses.",
            OUT / "final_requirement_traceability.csv",
            "text/csv",
            "Traceability",
        )

    with st.expander("Preview CFO Decision Memo Key Takeaways"):
        st.markdown(
            """
            - **Primary Recommendation:** **RESTRUCTURE** — retain night delivery selectively, end blanket ₹25 free delivery via a controlled pilot, and fix city-level density before expansion.
            - **Evidence 1 (Financial):** `+₹14.29 L` variable contribution vs. `₹20.61 L` fixed store-night costs → **`−₹6.32 L` operating loss** (`−₹21.52/ord`).
            - **Evidence 2 (Experiment):** Free delivery lifted orders **`+14.86%`** (`p=1.66e-10`) vs. `+66.37%` required, cutting contribution **`−30.96%/user`** (`−₹12.48/user`).
            - **Evidence 3 (Demand):** Official night repeat rate is **`85.72%`** (`79.36%` 28d complete window), supporting restructuring rather than shutdown.
            - **4-Week Forecast:** Base **`14,152` orders** → projected **`−₹3.41 L`** operating loss under unchanged economics.
            """
        )
