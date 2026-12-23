"""Operational Intelligence page — cancellations, SLA confounder, rider workload & delay-refunds."""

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
def _load_ops() -> dict[str, pd.DataFrame] | None:
    files = ["operational_summary.csv", "cancellation_analysis.csv", "delivery_sla_comparison.csv", "rider_workload_summary.csv", "refund_delay_association.csv", "operational_city_hour.csv"]
    if not all((OUT / f).exists() for f in files):
        return None
    return {f.replace(".csv", ""): pd.read_csv(OUT / f) for f in files}


def render_operational_intelligence() -> None:
    data = _load_ops()
    if data is None:
        st.warning("Phase 4 operational outputs missing. Run `python scripts/run_phase4_analytics.py`.")
        return

    sla = data["delivery_sla_comparison"]
    all_n = sla[(sla["city"] == "ALL_CITIES") & (sla["day_night_label"] == "Night")].iloc[0]
    all_d = sla[(sla["city"] == "ALL_CITIES") & (sla["day_night_label"] == "Day")].iloc[0]
    ch = data["operational_city_hour"]
    op_sum = data["operational_summary"]
    rwl = data["rider_workload_summary"]
    rdel = data["refund_delay_association"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Night On-Time vs Promised", f"{all_n['on_time_vs_promised_pct']:.2f}%", f"Day: {all_d['on_time_vs_promised_pct']:.2f}%", delta_color="off")
    c2.metric("Night Median Duration", f"{all_n['median_actual_min']:.1f} min", f"Day: {all_d['median_actual_min']:.1f} min (faster!)", delta_color="off")
    c3.metric("Night Promised SLA", f"{all_n['avg_promised_min']:.1f} min", f"Day: {all_d['avg_promised_min']:.1f} min", delta_color="off")
    c4.metric("Night Delivered ≤ 10 min", f"{all_n['within_10m_pct']:.1f}%", f"Day: {all_d['within_10m_pct']:.1f}%", delta_color="off")

    st.info(
        "**SLA Confounder (Observational):** Night on-time % (80.31%) exceeds daytime (66.58%), "
        "yet night median delivery time (**13.0 min**) is **4 minutes slower** than daytime (**9.0 min**). "
        "Comparing on common thresholds (`≤10m`, `≤15m`, `≤20m`) shows daytime is faster on every absolute threshold — "
        "a pattern consistent with (though not sole proof of) the 15-minute night promise vs. 10-minute day promise."
    )

    col_l, col_r = st.columns(2)
    with col_l:
        piv_canc = ch.pivot(index="city", columns="ist_hour", values="cancellation_rate_pct")
        fig_c = px.imshow(
            piv_canc, aspect="auto", color_continuous_scale="YlOrRd",
            title="City × IST Hour Cancellation Rate (%)",
            labels=dict(x="IST Hour", y="City", color="Cancel %"),
        )
        fig_c.update_layout(**LAYOUT)
        st.plotly_chart(fig_c, use_container_width=True)

    with col_r:
        thresh = pd.DataFrame([
            {"Threshold": "≤ 10 min", "Day": all_d["within_10m_pct"], "Night": all_n["within_10m_pct"]},
            {"Threshold": "≤ 15 min", "Day": all_d["within_15m_pct"], "Night": all_n["within_15m_pct"]},
            {"Threshold": "≤ 20 min", "Day": all_d["within_20m_pct"], "Night": all_n["within_20m_pct"]},
            {"Threshold": "Vs Promised SLA", "Day": all_d["on_time_vs_promised_pct"], "Night": all_n["on_time_vs_promised_pct"]},
        ]).melt(id_vars="Threshold", var_name="Window", value_name="Pct")
        fig_sla = px.bar(thresh, x="Threshold", y="Pct", color="Window", barmode="group", title="Common-Threshold Speed vs. Promised SLA (%)", color_discrete_map={"Day": "#6366F1", "Night": "#06B6D4"}, text="Pct")
        fig_sla.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        fig_sla.update_layout(**LAYOUT, yaxis_title="% of Delivered Orders")
        st.plotly_chart(fig_sla, use_container_width=True)

    col_l2, col_r2 = st.columns(2)
    with col_l2:
        rb = rdel[rdel["section"] == "refund_by_delay_band"]
        fig_rd = px.bar(rb, x="delay_band", y="gmv_refund_rate_pct", color="day_night_label", barmode="group", title="Refund Rate (%) by Delivery Delay Band (Association Only)", color_discrete_map={"Day": "#6366F1", "Night": "#EF4444"}, text="gmv_refund_rate_pct")
        fig_rd.update_traces(texttemplate="%{text:.2f}%", textposition="outside")
        fig_rd.update_layout(**LAYOUT, xaxis_title="Lateness Band", yaxis_title="Refunded GMV %")
        st.plotly_chart(fig_rd, use_container_width=True)

    with col_r2:
        fig_wl = px.bar(
            rwl.groupby(["day_night_label", "workload_bucket"], as_index=False)["avg_delivered_min"].mean(),
            x="workload_bucket", y="avg_delivered_min", color="day_night_label", barmode="group",
            title="Observed Rider-Date-Hour Workload vs. Avg Delivery Min (Non-Causal)",
            color_discrete_map={"Day": "#6366F1", "Night": "#06B6D4"}, text="avg_delivered_min"
        )
        fig_wl.update_traces(texttemplate="%{text:.1f}m", textposition="outside")
        fig_wl.update_layout(**LAYOUT, xaxis_title="Orders per Observed Rider-Date-Hour", yaxis_title="Avg Delivered Minutes")
        st.plotly_chart(fig_wl, use_container_width=True)

    st.markdown("#### City × Day/Night Operational Summary")
    st.dataframe(op_sum, use_container_width=True, hide_index=True)

    st.markdown("#### Post-Event 14-Day Reorder Behavior (Complete Follow-Up Eligible Events)")
    st.dataframe(rdel[rdel["section"] == "post_event_14d_reorder"][["event_type", "eligible_events", "reordered_14d", "reorder_14d_pct"]], use_container_width=True, hide_index=True)
    st.caption(
        "Limitations: Cancellation initiators/reasons, live rider shift schedules, availability, queue lengths, and dispatch telemetry are NOT present in the source dataset."
    )

    st.download_button(
        "Download Operational Summary (CSV)",
        data=op_sum.to_csv(index=False).encode("utf-8"),
        file_name="nightowl_operational_summary.csv",
        mime="text/csv",
    )
