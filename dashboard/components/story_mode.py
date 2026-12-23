"""Executive Story Mode — 8-slide distraction-free presentation for 3–5 min live demo."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.ui_components import render_badge, render_insight_box
from dashboard.styles.chart_theme import style_figure
from dashboard.styles.design_tokens import CITY_COLORS, LAVENDER, MINT, PEACH, ROSE, SKY

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT = REPO_ROOT / "outputs"


def render_story_mode() -> None:
    if "no_story_idx" not in st.session_state:
        st.session_state["no_story_idx"] = 0

    nd = pd.read_csv(OUT / "unit_economics_night_day.csv").set_index("day_night_label")
    city_df = pd.read_csv(OUT / "unit_economics_by_city.csv")
    wf_df = pd.read_csv(OUT / "financial_waterfall.csv")
    exp_ec = pd.read_csv(OUT / "experiment_economic_impact.csv").iloc[0]
    exp_wk = pd.read_csv(OUT / "experiment_weekly_effects.csv").sort_values("week_num")
    fc_daily = pd.read_csv(OUT / "forecast_daily.csv")
    ret = pd.read_csv(OUT / "customer_retention.csv")
    rec_dq = json.loads((OUT / "cleaning_reconciliation.json").read_text(encoding="utf-8"))["row_reconciliation"]

    total_slides = 8
    idx = max(0, min(total_slides - 1, int(st.session_state["no_story_idx"])))

    h_l, h_r = st.columns([4, 1])
    with h_l:
        st.markdown(f"{render_badge(f'Presentation Mode · Slide {idx+1} of {total_slides}', 'accent')}{render_badge('No Auto-Advance', 'info')}", unsafe_allow_html=True)
    with h_r:
        if st.button("Exit Story Mode ✕", use_container_width=True, key="sm_exit"):
            st.session_state["no_story_active"] = False
            st.rerun()

    st.progress((idx + 1) / total_slides)

    if idx == 0:
        st.markdown("## 1. The Business Problem")
        st.markdown("<div class='no-answer-big'>Is Zippto's midnight delivery worth keeping?</div>", unsafe_allow_html=True)
        render_insight_box(
            "Zippto launched 00:00–04:00 IST delivery across 4 cities (16 night stores) on 28 Sep 2026.",
            "CFO sees operating losses; Growth sees strong repeat behaviour and free-delivery order lift.",
            "Advance → to walk through verified evidence in under 5 minutes.",
            tone="info",
        )
    elif idx == 1:
        st.markdown("## 2. What the Cleaned Data Reveals")
        st.markdown(f"<div class='no-answer-big'>{rec_dq['retained_delivered']:,} clean delivered orders</div>", unsafe_allow_html=True)
        fig = go.Figure(go.Bar(x=["Raw Rows", "Dupes (Q10)", "Test Excl.", "Clean Delivered (Q01)"], y=[rec_dq["raw_orders"], rec_dq["total_duplicates_removed"], rec_dq["removed_test_orders_after_dedup"], rec_dq["retained_delivered"]], marker_color=[SKY, PEACH, ROSE, MINT], text=[f"{v:,}" for v in [rec_dq["raw_orders"], rec_dq["total_duplicates_removed"], rec_dq["removed_test_orders_after_dedup"], rec_dq["retained_delivered"]]], textposition="outside"))
        style_figure(fig, yaxis_title="Rows", height=320, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
        render_insight_box("100% of UTC timestamps (102,224) converted to IST; 100% of refunds (10,005) linked via terminal '-R' strip.", "13/13 independent SQL reconciliation checks PASS; 0 quarantined rows.", tone="pos")
    elif idx == 2:
        st.markdown("## 3. Why Night Delivery Is Losing Money")
        st.markdown(f"<div class='no-answer-big'>−₹6.32 L operating loss (−₹{abs(nd.loc['Night','contribution_per_order_inr']):.2f}/order)</div>", unsafe_allow_html=True)
        wn = wf_df[wf_df["day_night_label"] == "Night"].sort_values("step_order").reset_index(drop=True)
        nr_idx = int(wn[wn["line_item"].str.contains("Net Revenue", case=False, na=False)].index[0])
        wn = wn.iloc[nr_idx:].copy()
        wf_measures = wn["measure"].tolist()
        wf_measures[0] = "absolute"
        fig = go.Figure(go.Waterfall(orientation="v", measure=wf_measures, x=wn["line_item"].str.replace("Official Net Revenue", "Net Revenue").tolist(), y=wn["amount_inr"].tolist(), text=[f"₹{v/1e5:+.2f}L" for v in wn["amount_inr"]], textposition="outside", cliponaxis=False, increasing={"marker": {"color": MINT}}, decreasing={"marker": {"color": ROSE}}, totals={"marker": {"color": LAVENDER}}))
        style_figure(fig, yaxis_title="INR", height=340, showlegend=False)
        fig.update_yaxes(range=[-1200000, 4100000])
        st.plotly_chart(fig, width="stretch")
        render_insight_box("Variable contribution is POSITIVE (+₹14.29 L; +₹48.71/ord), but ₹20.61 L fixed store-night costs push it negative.", "It's a fixed-cost density problem — not a negative unit-margin problem.", tone="warn")
    elif idx == 3:
        st.markdown("## 4. Whether Free Delivery Is Effective (ITT · 42k Users)")
        st.markdown("<div class='no-answer-big'>+14.86% lift vs. +66.37% break-even needed</div>", unsafe_allow_html=True)
        fig = go.Figure(go.Scatter(x=exp_wk["week_num"], y=exp_wk["orders_rel_lift_pct"], mode="lines+markers", line=dict(color="#6250A5", width=3)))
        fig.add_hline(y=0, line_dash="dash", line_color="#A63E45")
        style_figure(fig, title="Weekly Treatment Lift Decay (W9 → W16)", xaxis_title="Week", yaxis_title="Lift (%)", height=310, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
        render_insight_box("Variable contribution fell −₹12.48/user (−30.96%, Holm p=1.10e-47); lift faded W9 +36.6% → W16 −0.03%.", "Consistent with novelty decay (mechanism not proven). End blanket ₹25 waiver.", tone="neg")
    elif idx == 4:
        a = ret[ret["slice_type"] == "ALL"].iloc[0]
        st.markdown("## 5. Whether Customers Are Returning")
        st.markdown(f"<div class='no-answer-big'>{a['official_repeat_rate_pct']:.2f}% official repeat rate (Q08)</div>", unsafe_allow_html=True)
        rdf = pd.DataFrame({"Window": ["7-day", "14-day", "28-day", "Official Q08"], "Pct": [a["retention_7d_pct"], a["retention_14d_pct"], a["retention_28d_pct"], a["official_repeat_rate_pct"]]})
        fig = px.bar(rdf, x="Window", y="Pct", color_discrete_sequence=[MINT], text="Pct")
        fig.update_traces(texttemplate="%{text:.2f}%", textposition="outside")
        style_figure(fig, yaxis_title="Repeat %", height=310, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
        render_insight_box("Complete-window 28-day retention is 79.36%.", "Strong repeat demand supports restructuring rather than shutting down night delivery.", tone="pos")
    elif idx == 5:
        st.markdown("## 6. Which Cities Require Intervention")
        st.markdown("<div class='no-answer-big'>GUR & HYD drive 83.8% of net losses</div>", unsafe_allow_html=True)
        cn = city_df[city_df["day_night_label"] == "Night"].sort_values("operating_contribution_inr")
        fig = px.bar(cn, x="operating_contribution_inr", y="city", orientation="h", color="city", color_discrete_map=CITY_COLORS, text="contribution_per_order_inr")
        fig.update_traces(texttemplate="₹%{text:.2f}/ord", textposition="outside", cliponaxis=False)
        fig.add_vline(x=0, line_dash="dash", line_color="#64748B")
        style_figure(fig, xaxis_title="Operating Contrib (INR)", height=320, showlegend=False)
        fig.update_xaxes(range=[-390000, 35000])
        st.plotly_chart(fig, width="stretch")
        render_insight_box("Bengaluru needs +361 orders (+1.61/sn) & Mumbai +1,759 (+7.85/sn); Gurugram (+5,566) & Hyderabad (+5,315) need avoidable-cost review.", tone="warn")
    elif idx == 6:
        st.markdown("## 7. What the 4-Week Forecast Suggests")
        st.markdown("<div class='no-answer-big'>14,152 base orders → −₹3.41 L loss</div>", unsafe_allow_html=True)
        fc_c = fc_daily[fc_daily["series_name"] == "COMPANY"].sort_values("forecast_date")
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=fc_c["forecast_date"], y=fc_c["sensitivity_high_orders"], mode="lines", line=dict(width=0), showlegend=False))
        fig.add_trace(go.Scatter(x=fc_c["forecast_date"], y=fc_c["sensitivity_low_orders"], mode="lines", fill="tonexty", fillcolor="rgba(167,199,237,0.32)", line=dict(width=0), name="P10–P90 sensitivity"))
        fig.add_trace(go.Scatter(x=fc_c["forecast_date"], y=fc_c["forecast_base_orders"], mode="lines+markers", line=dict(color="#6250A5", width=2.5), name="Base forecast"))
        style_figure(fig, xaxis_title="Forecast Date (Historical Origin: 22 Nov 2026)", yaxis_title="Daily Orders", height=310)
        st.plotly_chart(fig, use_container_width=True)
        render_insight_box("Doing nothing extends losses under unchanged economics (14d backtest WAPE 3.96%; empirical bands ≠ 95% PIs).", tone="info")
    else:
        st.markdown("## 8. What Management Should Do")
        st.markdown("<div class='no-answer-big'>RESTRUCTURE — 90-Day Action Plan</div>", unsafe_allow_html=True)
        render_insight_box(
            "1) End blanket ₹25 waiver via controlled threshold/partial-fee pilot. 2) Grow Bengaluru (+1.61/sn) & Mumbai (+7.85/sn) density. 3) Audit Gurugram & Hyderabad avoidable costs before any closure. 4) Instrument rider shifts & cancellation codes.",
            "Contribution is not full accounting profit; closure savings remain UNVERIFIED pending coordinate & lease data.",
            "Exit Story Mode to explore the live Simulator, SQL, and Ask NightOwl AI.",
            tone="pos",
        )

    st.divider()
    nav_l, _, nav_r = st.columns([1, 4, 1])
    with nav_l:
        if idx > 0 and st.button("← Previous", use_container_width=True, key="sm_prev"):
            st.session_state["no_story_idx"] = idx - 1
            st.rerun()
    with nav_r:
        if idx < total_slides - 1 and st.button("Next →", use_container_width=True, type="primary", key="sm_next"):
            st.session_state["no_story_idx"] = idx + 1
            st.rerun()
