"""Customer Intelligence redesign — pastel cohorts, segment cards & hidden raw tables."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.ui_components import (
    render_evidence_expander,
    render_insight_box,
    render_kpi_card,
    render_story_header,
)
from dashboard.styles.chart_theme import style_figure
from dashboard.styles.design_tokens import LAVENDER, MINT, PASTEL_SEQUENCE, SKY, TEAL

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT = REPO_ROOT / "outputs"


@st.cache_data(show_spinner=False)
def _load_cust() -> dict[str, pd.DataFrame] | None:
    files = ["customer_retention.csv", "customer_cohorts.csv", "customer_segments.csv", "customer_repeat_summary.csv", "promotion_retention.csv"]
    if not all((OUT / f).exists() for f in files):
        return None
    return {f.replace(".csv", ""): pd.read_csv(OUT / f) for f in files}


def render_customer_intelligence() -> None:
    data = _load_cust()
    if data is None:
        st.warning("Customer outputs missing. Run `python scripts/run_phase4_analytics.py`.")
        return

    ret = data["customer_retention"]
    all_r = ret[ret["slice_type"] == "ALL"].iloc[0]
    cohorts = data["customer_cohorts"]
    segs = data["customer_segments"]
    rep = data["customer_repeat_summary"]
    promo_r = data["promotion_retention"]

    render_story_header(
        "Mandatory · M5 & Q08 (Night Repeat Rate) · + Bonus B1 & Additional Segmentation",
        "Are night customers returning — and are they profitable?",
        "Fixed-window retention includes ONLY customers whose full follow-up window ended on or before 22 Nov 2026. Segmentation & promo retention extend M5.",
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Unique Night Customers", f"{int(all_r['unique_night_customers']):,}", "Post-launch adopters", "neutral")
    with c2:
        render_kpi_card("Official Repeat (Q08)", f"{all_r['official_repeat_rate_pct']:.2f}%", f"{int(all_r['repeat_night_customers']):,} with ≥2 orders", "pos")
    with c3:
        render_kpi_card("14-Day Eligible Ret.", f"{all_r['retention_14d_pct']:.2f}%", f"n={int(all_r['eligible_14d']):,} eligible", "acc")
    with c4:
        render_kpi_card("28-Day Eligible Ret.", f"{all_r['retention_28d_pct']:.2f}%", f"n={int(all_r['eligible_28d']):,} eligible", "pos")

    st.write("")
    col_l, col_r = st.columns(2, gap="large")
    with col_l:
        piv = cohorts.pivot(index="cohort_week", columns="week_offset", values="retention_pct")
        fig_hm = px.imshow(
            piv, text_auto=".1f", aspect="auto",
            color_continuous_scale=["#F7F8FC", "#C8B9E8", "#6250A5"],
            labels=dict(x="Weeks Since First Night Order", y="Cohort Week", color="Retained %"),
        )
        style_figure(fig_hm, title="Weekly Cohort Retention (% — Blank = Incomplete Window)", height=320, showlegend=False)
        st.plotly_chart(fig_hm, use_container_width=True)

    with col_r:
        wk_act = rep[rep["section"] == "weekly_active_vs_returning"].sort_values("week_num")
        fig_ar = go.Figure()
        fig_ar.add_trace(go.Bar(x=wk_act["week_num"], y=wk_act["new_night_customers"], name="New Night Customers", marker_color=SKY))
        fig_ar.add_trace(go.Bar(x=wk_act["week_num"], y=wk_act["returning_night_customers"], name="Returning Night Customers", marker_color=LAVENDER))
        style_figure(fig_ar, title="New vs. Returning Active Night Customers (Weekly)", xaxis_title="Week", yaxis_title="Customers", height=320)
        fig_ar.update_layout(barmode="stack")
        st.plotly_chart(fig_ar, use_container_width=True)

    col_l2, col_r2 = st.columns(2, gap="large")
    with col_l2:
        freq = rep[rep["section"] == "frequency_distribution"]
        fig_f = px.bar(freq, x="frequency_bucket", y="customers", color_discrete_sequence=[TEAL], text="customers")
        fig_f.update_traces(texttemplate="%{text:,}", textposition="outside")
        style_figure(fig_f, title="Night Order Frequency Distribution", xaxis_title="Post-Launch Night Orders", yaxis_title="Customers", height=300, showlegend=False)
        st.plotly_chart(fig_f, use_container_width=True)

    with col_r2:
        lc = segs[segs["segment_type"] == "mutually_exclusive_lifecycle"]
        fig_seg = px.bar(lc, x="segment", y="var_contrib_per_customer", color="segment", color_discrete_sequence=PASTEL_SEQUENCE, text="var_contrib_per_customer")
        fig_seg.update_traces(texttemplate="₹%{text:,.0f}", textposition="outside")
        style_figure(fig_seg, title="Variable Contrib / Customer by Segment (INR)", xaxis_title="Segment", yaxis_title="Avg Variable Contrib (INR)", height=300, showlegend=False)
        st.plotly_chart(fig_seg, use_container_width=True)

    render_insight_box(
        "Most night customers return multiple times (79.36% within 28 complete days), and Mixed Day & Night customers contribute the highest per-user value.",
        "Prematurely shutting down night delivery risks losing high-LTV multi-daypart customers.",
        "Note: Adopter repeat rates and promo segments are descriptive (non-causal) and subject to post-treatment selection.",
        tone="pos",
    )

    render_evidence_expander("View lifecycle segments table (underlying data)", df=segs, filename="nightowl_customer_segments.csv", key_suffix="cust_seg")
    render_evidence_expander("View promotion usage & repeat behavior (non-causal)", df=promo_r, filename="nightowl_promo_retention.csv", key_suffix="cust_promo")
    render_evidence_expander("View retention breakdown by city & experiment group", df=ret, filename="nightowl_customer_retention.csv", key_suffix="cust_ret")
