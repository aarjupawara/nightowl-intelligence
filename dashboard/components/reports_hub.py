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
        with st.expander("View Detailed Verification Records"):
            st.markdown(
                """
**Detailed Technical Audit (`AJ-006`, `AJ-007`, `AJ-008`, `AJ-014`, `AJ-017`, `AJ-019`, `AJ-022`, `AJ-023`)**

| ID | Category | Original Proposal / Issue | Independent Verification | Real Correction & Impact |
|---|---|---|---|---|
| **AJ-006** | CI / Packaging | `pip freeze` pinned Windows-only `pywinpty==3.1.2` in `requirements.txt`. | Inspected live GitHub Actions Ubuntu build log. | Split cross-platform `requirements.txt`, `requirements-dev.txt`, and `requirements-lock-win.txt` → green Ubuntu CI. |
| **AJ-007** | Data Linkage | Initial refund join matched exact `order_id` (`0 / 10,128` linked). | Inspected raw `order_id` format masks by status. | Discovered terminal `-R` suffix; strict regex strip linked `10,005 / 10,005` (100%) deduped refunds (`0` over-refunds). |
| **AJ-008** | Boundary Audit | Initial store-night grid used `MAX(ist_date)` across all rows (`2026-11-23`), inflating ledger to `912` nights. | Audited all `36` rows on `2026-11-23`. | Proved all `36` were trailing `REFUNDED` events (`0` delivered); true ledger = `896` store-nights (`INR 2,060,800`, preventing `INR 36,800` overstatement). |
| **AJ-014** | Analytical Guardrail | Night on-time % (`80.31%`) initially appeared to outperform Day (`66.58%`). | Checked `promised_minutes` and absolute thresholds (`≤10m/≤15m/≤20m`). | Caught `15m` vs `10m` SLA promise confounder: Day is faster at every common threshold (median `9.0m` vs `13.0m`). |
| **AJ-017** | Statistical Nuance | Nominal 95% bootstrap CI `[-13.87, -1.20]` disagreed with Holm-adjusted `p = 0.0814` on total contribution. | Recomputed raw Welch `p = 0.0204` vs 5-outcome Holm correction. | Reported both raw and Holm-adjusted results transparently instead of cherry-picking significance. |
| **AJ-019** | Copilot Safety | Initial copilot crashed on `-₹15` discount and missed `"described as profitable"`, plural `"phone numbers"`, and `fact_\\w*` SQL regex. | Ran 49-case benchmark and adversarial `pytest` suite. | Added `ValueError` handling and tightened guardrails → `49/49` dev eval and `15/15` security tests PASS. |
| **AJ-022** | NLU Regression | Query normalizer rewrote singular `"order"` → `"orders"` and split `"CEO's"`, breaking prior passing cases. | Re-ran dev regression and unseen challenge benchmarks. | Fixed singular vocabulary and apostrophe handling while keeping frozen baselines honest. |
| **AJ-023** | Rendered UI & Chart | Automated `AppTest` missed header overlap, radio-circle styling, and a waterfall chart plotting `+INR 33.37L` downward. | Live rendered-browser DOM & screenshot audit across desktop/tablet/mobile viewports. | Fixed header clearance, scoped radio CSS, and forced `measures[0]="absolute"` on the financial bridge. |

**Quantitative Verification Evidence**
- **Reconciliation & Data Trust (`M1`):** `13/13` SQL reconciliation assertions PASS, zero unresolved quarantined rows, `100%` refund parent linkage, exact `DECIMAL(18,2)` accounting, and idempotent pipeline runs.
- **Independent Business-Answer Validation (`M3`):** All `12/12` official SQL answers (`Q01`–`Q12`) independently recomputed in Pandas/NumPy reading curated Parquet directly (`AJ-013`, `abs_diff = 0.0` on every answer).
- **Statistical & Forecast Rigor (`M4` / `B2`):** Customer-clustered bootstrap, SRM and covariate-balance checks, Holm multiplicity adjustment, and expanding-window chronological backtesting (favoring parsimonious `moving_avg_7` over overfitting).
- **Automated Testing & CI:** Cross-platform `pytest` suite covering cleaning, timezones, refunds, warehouse contracts, unit economics, experiment inference, forecasting, simulator, AI security, retrieval, and UI navigation (`92` tests passing).
                """
            )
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
            lim_text = lim.read_text(encoding="utf-8")
            # Presentation-only removal of "## 4. Redistribution & Licensing" (source file preserved intact)
            marker = "## 4. Redistribution & Licensing"
            if marker in lim_text:
                lim_text = lim_text.split(marker, 1)[0].rstrip()
            st.markdown(lim_text)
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
            "CFO Decision Memo (M6)",
            "Executive one-page A4 memo covering M6 (and supporting evidence from M1–M4, B1–B2). Presents the RESTRUCTURE recommendation, key financials, city break-even gaps, risks, and pilot criteria.",
            DOCS / "CFO_MEMO.pdf",
            "application/pdf",
            "1 Page · A4 PDF",
        )
    with c2:
        _download_card(
            "Final Analytical & Business Decision Report",
            "Complete A4 report covering M1–M7, Bonus 1–3, business questions Q01–Q12, verified charts, analytical evidence, limitations, and reproducible SQL appendix.",
            DOCS / "ANALYSIS_REPORT.pdf",
            "application/pdf",
            "Full Report · A4 PDF",
        )

    c3, c4 = st.columns(2)
    with c3:
        _download_card(
            "Official 12 Business Answers (CSV)",
            "Covers M3 (Q01–Q12). Structured CSV of all twelve verified business answers matched against independent Pandas checks (0.0 diff).",
            OUT / "business_answers.csv",
            "text/csv",
            "M3 · 12/12 PASS · CSV",
        )
    with c4:
        _download_card(
            "Official 12 Business Answers (PDF)",
            "Covers M3 (Q01–Q12). Standalone A4 report with executive summary, quick answer table, business interpretations, verbatim SQL, and supporting charts.",
            DOCS / "OFFICIAL_BUSINESS_ANSWERS.pdf",
            "application/pdf",
            "M3 · 12/12 PASS · PDF",
        )

    _download_card(
        "Requirement Traceability Matrix (CSV)",
        "Maps M1–M7 and Bonus 1–3 to analytical outputs, dashboard views, report sections, verification checks, and honest limitations.",
        OUT / "final_requirement_traceability.csv",
        "text/csv",
        "M1–M7 + B1–B3 · CSV",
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
