"""Comparison Workspace — side-by-side verified comparisons with safe % delta rules."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.ui_components import (
    render_evidence_expander,
    render_insight_box,
    render_kpi_card,
    render_story_header,
)
from dashboard.requirement_registry import get_requirement
from dashboard.styles.chart_theme import style_figure
from dashboard.styles.design_tokens import LAVENDER, MINT, SKY

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT = REPO_ROOT / "outputs"


def _fmt_pct(a: float, b: float) -> str:
    if b <= 0:
        return "N/A (non-positive base)"
    return f"{100.0 * (a - b) / b:+.2f}%"


def render_comparison_workspace() -> None:
    nd = pd.read_csv(OUT / "unit_economics_night_day.csv").set_index("day_night_label")
    city = pd.read_csv(OUT / "unit_economics_by_city.csv")
    wk = pd.read_csv(OUT / "weekly_business_trends.csv")
    exp = pd.read_csv(OUT / "experiment_results.csv").set_index("outcome_id")

    render_story_header(
        f"{get_requirement('EXT-CMP').eyebrow} · Comparison Workshop",
        "Compare segments side by side — with clear denominators & periods.",
        "Percentage change is automatically suppressed when the reference denominator is zero or negative.",
    )

    mode = st.radio(
        "Comparison Type",
        ["Night vs. Day", "City vs. City (Night)", "Free Delivery vs. Control (ITT)", "Week vs. Week (Night)"],
        horizontal=True,
        key="cmp_mode",
    )

    if mode == "Night vs. Day":
        metric_map = {
            "Delivered Orders": ("delivered_orders", "orders"),
            "AOV (Gross GMV)": ("aov_inr", "INR"),
            "Contribution / Order": ("contribution_per_order_inr", "INR/ord"),
            "On-Time %": ("on_time_pct", "%"),
            "Refund Rate %": ("refund_rate_pct", "%"),
        }
        m_lbl = st.selectbox("Metric", list(metric_map.keys()), key="cmp_nd_m")
        col, unit = metric_map[m_lbl]
        a_lbl, b_lbl = "Night (00–04 IST)", "Day (04–24 IST)"
        va, vb = float(nd.loc["Night", col]), float(nd.loc["Day", col])
        scope_note = "Post-launch 56 nights (28 Sep – 22 Nov 2026). Descriptive comparison (not causal)."

    elif mode == "City vs. City (Night)":
        c_list = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
        c1, c2, c3 = st.columns(3)
        ca = c1.selectbox("City A", c_list, index=0, key="cmp_ca")
        cb = c2.selectbox("City B", c_list, index=3, key="cmp_cb")
        metric_map = {
            "Delivered Orders": ("delivered_orders", "orders"),
            "Net GMV": ("net_gmv_inr", "INR"),
            "Operating Contribution": ("operating_contribution_inr", "INR"),
            "Contribution / Order": ("contribution_per_order_inr", "INR/ord"),
            "On-Time %": ("on_time_pct", "%"),
        }
        m_lbl = c3.selectbox("Metric", list(metric_map.keys()), key="cmp_cc_m")
        col, unit = metric_map[m_lbl]
        a_lbl, b_lbl = f"{ca} (Night)", f"{cb} (Night)"
        va = float(city[(city["city"] == ca) & (city["day_night_label"] == "Night")][col].iloc[0])
        vb = float(city[(city["city"] == cb) & (city["day_night_label"] == "Night")][col].iloc[0])
        scope_note = "Equal fixed-cost ledger per city (4 stores × 56 nights = ₹5.15 L)."

    elif mode == "Free Delivery vs. Control (ITT)":
        m_map = {
            "Night Orders / Assigned User": ("EXP_NIGHT_ORDERS_USER", "orders/user"),
            "Night Var. Contrib / Assigned User": ("EXP_NIGHT_VAR_CONTRIB_USER", "INR/user"),
            "Night Conversion %": ("EXP_NIGHT_CONVERSION", "%"),
            "Total (D+N) Orders / User": ("EXP_TOTAL_ORDERS_USER", "orders/user"),
        }
        m_lbl = st.selectbox("ITT Outcome", list(m_map.keys()), key="cmp_exp_m")
        oid, unit = m_map[m_lbl]
        r = exp.loc[oid]
        a_lbl, b_lbl = "free_delivery (n=21,098)", "control (n=20,902)"
        va, vb = float(r["free_delivery_est"]), float(r["control_est"])
        scope_note = f"Randomized ITT (42,000 assigned users). Holm-adjusted p = {float(r['p_value_holm_family']):.2e}."

    else:
        wn = wk[(wk["is_post_launch_ist"] == True) & (wk["day_night_label"] == "Night")].set_index("week_num")  # noqa: E712
        w1, w2, w3 = st.columns(3)
        wa = w1.selectbox("Week A", list(range(9, 17)), index=7, key="cmp_wa")
        wb = w2.selectbox("Week B (Reference)", list(range(9, 17)), index=0, key="cmp_wb")
        metric_map = {
            "Night Orders": ("delivered_orders", "orders"),
            "Operating Contribution": ("operating_contribution_inr", "INR"),
            "Contribution / Order": ("contribution_per_order_inr", "INR/ord"),
        }
        m_lbl = w3.selectbox("Metric", list(metric_map.keys()), key="cmp_wk_m")
        col, unit = metric_map[m_lbl]
        a_lbl, b_lbl = f"Week {wa} (Night)", f"Week {wb} (Night)"
        va, vb = float(wn.loc[wa, col]), float(wn.loc[wb, col])
        scope_note = "Weekly post-launch cohorts (₹2.58 L fixed cost/week across 16 night stores)."

    diff = va - vb
    pct_txt = _fmt_pct(va, vb)

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(a_lbl, f"{va:,.2f}", unit, "acc")
    with k2:
        render_kpi_card(b_lbl, f"{vb:,.2f}", unit, "neutral")
    with k3:
        render_kpi_card("Absolute Diff (A − B)", f"{diff:+,.2f}", unit, "pos" if diff > 0 else ("neg" if diff < 0 else "neutral"))
    with k4:
        render_kpi_card("Relative Change", pct_txt, "vs. B reference", "neutral")

    fig = go.Figure(
        go.Bar(
            x=[a_lbl, b_lbl],
            y=[va, vb],
            marker_color=[LAVENDER, SKY],
            text=[f"{va:,.2f}", f"{vb:,.2f}"],
            textposition="outside",
        )
    )
    fig.add_hline(y=0, line_color="#64748B", line_width=1)
    style_figure(fig, title=f"{m_lbl}: {a_lbl} vs. {b_lbl}", yaxis_title=unit, height=310, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

    render_insight_box(
        f"{a_lbl} is {va:,.2f} {unit} vs. {b_lbl} at {vb:,.2f} {unit} (difference: {diff:+,.2f} {unit}; relative: {pct_txt}).",
        scope_note,
        "Always check whether a difference is descriptive (observational) or randomized (ITT) before taking policy action.",
        tone="info",
    )

    out_df = pd.DataFrame([{"metric": m_lbl, "unit": unit, "group_a": a_lbl, "val_a": va, "group_b": b_lbl, "val_b": vb, "abs_diff": round(diff, 4), "rel_change": pct_txt, "scope": scope_note}])
    render_evidence_expander("View & download comparison data (CSV)", df=out_df, filename="nightowl_comparison.csv", key_suffix="cmp_ev")
