"""Customer Intelligence page — retention, cohorts, segments, promos & daytime behavior."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT = REPO_ROOT / "outputs"

LAYOUT = dict(
    template="plotly_dark",
    paper_bgcolor="#0B1120",
    plot_bgcolor="#111827",
    font=dict(color="#F8FAFC", family="sans-serif"),
    margin=dict(l=50, r=25, t=48, b=45),
)


@st.cache_data(show_spinner=False)
def _load_cust() -> dict[str, pd.DataFrame] | None:
    files = ["customer_retention.csv", "customer_cohorts.csv", "customer_segments.csv", "customer_repeat_summary.csv", "promotion_retention.csv", "daytime_spillover.csv"]
    if not all((OUT / f).exists() for f in files):
        return None
    return {f.replace(".csv", ""): pd.read_csv(OUT / f) for f in files}


def render_customer_intelligence() -> None:
    data = _load_cust()
    if data is None:
        st.warning("Phase 4 customer outputs missing. Run `python scripts/run_phase4_analytics.py`.")
        return

    ret = data["customer_retention"]
    all_r = ret[ret["slice_type"] == "ALL"].iloc[0]
    cohorts = data["customer_cohorts"]
    segs = data["customer_segments"]
    rep = data["customer_repeat_summary"]
    promo_r = data["promotion_retention"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Unique Night Customers", f"{int(all_r['unique_night_customers']):,}")
    c2.metric("Official Repeat Rate (Q08)", f"{all_r['official_repeat_rate_pct']:.2f}%", f"{int(all_r['repeat_night_customers']):,} repeat", delta_color="off")
    c3.metric("Eligible 14-Day Retention", f"{all_r['retention_14d_pct']:.2f}%", f"n={int(all_r['eligible_14d']):,} eligible", delta_color="off")
    c4.metric("Eligible 28-Day Retention", f"{all_r['retention_28d_pct']:.2f}%", f"n={int(all_r['eligible_28d']):,} eligible", delta_color="off")

    st.caption("Fixed-window 7/14/28-day retention includes ONLY customers whose full follow-up window ended on or before 2026-11-22.")

    col_l, col_r = st.columns(2)
    with col_l:
        piv = cohorts.pivot(index="cohort_week", columns="week_offset", values="retention_pct")
        fig_hm = px.imshow(
            piv,
            text_auto=".1f",
            aspect="auto",
            color_continuous_scale="Viridis",
            title="Weekly First-Night-Order Cohort Retention (% — Blank = Incomplete Window)",
            labels=dict(x="Weeks Since First Night Order", y="Cohort Week", color="Retained %"),
        )
        fig_hm.update_layout(**LAYOUT)
        st.plotly_chart(fig_hm, use_container_width=True)

    with col_r:
        wk_act = rep[rep["section"] == "weekly_active_vs_returning"].sort_values("week_num")
        fig_ar = go.Figure()
        fig_ar.add_trace(go.Bar(x=wk_act["week_num"], y=wk_act["new_night_customers"], name="New Night Customers", marker_color="#06B6D4"))
        fig_ar.add_trace(go.Bar(x=wk_act["week_num"], y=wk_act["returning_night_customers"], name="Returning Night Customers", marker_color="#6366F1"))
        fig_ar.update_layout(**LAYOUT, barmode="stack", title="Weekly New vs. Returning Active Night Customers", xaxis_title="Dataset Week", yaxis_title="Customers")
        st.plotly_chart(fig_ar, use_container_width=True)

    col_l2, col_r2 = st.columns(2)
    with col_l2:
        freq = rep[rep["section"] == "frequency_distribution"]
        fig_f = px.bar(freq, x="frequency_bucket", y="customers", color_discrete_sequence=["#6366F1"], title="Night Order Frequency Distribution (Active Night Customers)", text="customers")
        fig_f.update_traces(texttemplate="%{text:,}", textposition="outside")
        fig_f.update_layout(**LAYOUT, xaxis_title="Post-Launch Night Orders", yaxis_title="Customers")
        st.plotly_chart(fig_f, use_container_width=True)

    with col_r2:
        lc = segs[segs["segment_type"] == "mutually_exclusive_lifecycle"]
        fig_seg = px.bar(lc, x="segment", y="var_contrib_per_customer", color="segment", title="Variable Contribution per Customer by Lifecycle Segment (INR)", text="var_contrib_per_customer")
        fig_seg.update_traces(texttemplate="₹%{text:,.0f}", textposition="outside")
        fig_seg.update_layout(**LAYOUT, showlegend=False, xaxis_title="Segment", yaxis_title="Avg Variable Contrib (INR)")
        st.plotly_chart(fig_seg, use_container_width=True)

    st.markdown("#### Mutually Exclusive Lifecycle Segments vs. Overlapping Behavioral Flags")
    st.dataframe(segs, use_container_width=True, hide_index=True)

    st.markdown("#### Promotion Usage & Repeat Behavior (Night Customers — Non-Causal)")
    st.dataframe(promo_r, use_container_width=True, hide_index=True)

    st.markdown("#### Retention Breakdown by City & Experiment Group")
    st.dataframe(ret, use_container_width=True, hide_index=True)

    st.download_button(
        "Download Customer Retention Summary (CSV)",
        data=ret.to_csv(index=False).encode("utf-8"),
        file_name="nightowl_customer_retention.csv",
        mime="text/csv",
    )
