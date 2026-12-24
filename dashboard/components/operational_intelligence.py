"""Operational Intelligence redesign — SLA promise confounder hero & pastel diagnostics."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.ui_components import (
    render_evidence_expander,
    render_insight_box,
    render_kpi_card,
    render_story_header,
)
from dashboard.styles.chart_theme import style_figure
from dashboard.styles.design_tokens import LAVENDER, ROSE, SKY

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT = REPO_ROOT / "outputs"


@st.cache_data(show_spinner=False)
def _load_ops() -> dict[str, pd.DataFrame] | None:
    files = ["operational_summary.csv", "delivery_sla_comparison.csv", "rider_workload_summary.csv", "refund_delay_association.csv", "operational_city_hour.csv"]
    if not all((OUT / f).exists() for f in files):
        return None
    return {f.replace(".csv", ""): pd.read_csv(OUT / f) for f in files}


def render_operational_intelligence() -> None:
    data = _load_ops()
    if data is None:
        st.warning("Operational outputs missing. Run `python scripts/run_phase4_analytics.py`.")
        return

    sla = data["delivery_sla_comparison"]
    all_n = sla[(sla["city"] == "ALL_CITIES") & (sla["day_night_label"] == "Night")].iloc[0]
    all_d = sla[(sla["city"] == "ALL_CITIES") & (sla["day_night_label"] == "Day")].iloc[0]
    ch = data["operational_city_hour"]
    op_sum = data["operational_summary"]
    rwl = data["rider_workload_summary"]
    rdel = data["refund_delay_association"]

    render_story_header(
        "Mandatory · M5 — Operational Dashboard · Supports Q05, Q09 & M2 Rider Cost",
        "Night beats Day on SLA % — but Day is 4 minutes faster.",
        "Always compare actual absolute delivery speed alongside promised SLA compliance. Delay-refund associations & workload diagnostics extend M5.",
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Night On-Time vs SLA", f"{all_n['on_time_vs_promised_pct']:.2f}%", f"Day: {all_d['on_time_vs_promised_pct']:.2f}%", "acc")
    with c2:
        render_kpi_card("Night Median Speed", f"{all_n['median_actual_min']:.1f} min", f"Day: {all_d['median_actual_min']:.1f} min (faster)", "neutral")
    with c3:
        render_kpi_card("Promised SLA", f"{all_n['avg_promised_min']:.1f} min", f"Day: {all_d['avg_promised_min']:.1f} min", "neutral")
    with c4:
        render_kpi_card("Delivered ≤ 10 min", f"{all_n['within_10m_pct']:.1f}%", f"Day: {all_d['within_10m_pct']:.1f}%", "neg")

    render_insight_box(
        "Daytime beats Night at EVERY common delivery threshold (≤10m: 66.6% vs 28.4%; ≤15m: 96.8% vs 80.3%; ≤20m: 99.9% vs 98.8%).",
        "Consistent with a more generous 15-minute night promise vs. 10-minute day promise (not proven as sole cause).",
        "Report absolute speed thresholds in executive scorecards and instrument shift/dispatch telemetry before staffing changes.",
        tone="info",
    )

    col_l, col_r = st.columns(2, gap="large")
    with col_l:
        thresh = pd.DataFrame([
            {"Threshold": "≤ 10 min", "Day": all_d["within_10m_pct"], "Night": all_n["within_10m_pct"]},
            {"Threshold": "≤ 15 min", "Day": all_d["within_15m_pct"], "Night": all_n["within_15m_pct"]},
            {"Threshold": "≤ 20 min", "Day": all_d["within_20m_pct"], "Night": all_n["within_20m_pct"]},
            {"Threshold": "Vs Promised SLA", "Day": all_d["on_time_vs_promised_pct"], "Night": all_n["on_time_vs_promised_pct"]},
        ]).melt(id_vars="Threshold", var_name="Window", value_name="Pct")
        fig_sla = px.bar(thresh, x="Threshold", y="Pct", color="Window", barmode="group", color_discrete_map={"Day": SKY, "Night": LAVENDER}, text="Pct")
        fig_sla.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        style_figure(fig_sla, title="Common-Threshold Speed vs. Promised SLA (%)", yaxis_title="% Delivered", height=320)
        fig_sla.update_yaxes(range=[0, 118])
        st.plotly_chart(fig_sla, use_container_width=True)

    with col_r:
        piv_canc = ch.pivot(index="city", columns="ist_hour", values="cancellation_rate_pct")
        fig_c = px.imshow(piv_canc, aspect="auto", color_continuous_scale=["#F7F8FC", "#F5D6A0", "#F2B8B5"], labels=dict(x="IST Hour", y="City", color="Cancel %"))
        style_figure(fig_c, title="City × IST Hour Observed Cancellation Rate (%)", height=320, showlegend=False)
        st.plotly_chart(fig_c, use_container_width=True)

    col_l2, col_r2 = st.columns(2, gap="large")
    with col_l2:
        rb = rdel[rdel["section"] == "refund_by_delay_band"]
        fig_rd = px.bar(rb, x="delay_band", y="gmv_refund_rate_pct", color="day_night_label", barmode="group", color_discrete_map={"Day": SKY, "Night": ROSE}, text="gmv_refund_rate_pct")
        fig_rd.update_traces(texttemplate="%{text:.2f}%", textposition="outside")
        style_figure(fig_rd, title="Refund Rate (%) by Delivery Delay Band (Association)", xaxis_title="Lateness Band", yaxis_title="Refunded GMV %", height=300)
        st.plotly_chart(fig_rd, use_container_width=True)

    with col_r2:
        wl_agg = rwl.groupby(["day_night_label", "workload_bucket"], as_index=False)["avg_delivered_min"].mean()
        fig_wl = px.bar(wl_agg, x="workload_bucket", y="avg_delivered_min", color="day_night_label", barmode="group", color_discrete_map={"Day": SKY, "Night": LAVENDER}, text="avg_delivered_min")
        fig_wl.update_traces(texttemplate="%{text:.1f}m", textposition="outside")
        style_figure(fig_wl, title="Observed Rider Workload vs. Avg Delivery Min (Non-Causal)", xaxis_title="Orders / Rider-Date-Hour", yaxis_title="Avg Delivery Min", height=300)
        st.plotly_chart(fig_wl, use_container_width=True)

    render_evidence_expander(
        "View city × day/night operational summary table",
        df=op_sum,
        filename="nightowl_operational_summary.csv",
        limitation="Source data lacks cancellation reasons/initiators, live rider shift schedules, availability, queue lengths & dispatch telemetry.",
        key_suffix="ops_sum",
    )
    render_evidence_expander(
        "View post-event 14-day reorder behavior (eligible events)",
        df=rdel[rdel["section"] == "post_event_14d_reorder"][["event_type", "eligible_events", "reordered_14d", "reorder_14d_pct"]],
        filename="nightowl_post_event_reorder.csv",
        key_suffix="ops_reord",
    )
