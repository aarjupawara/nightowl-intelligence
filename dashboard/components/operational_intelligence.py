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

    sla_gap_pp = float(all_n["on_time_vs_promised_pct"]) - float(all_d["on_time_vs_promised_pct"])
    med_diff_m = float(all_n["median_actual_min"]) - float(all_d["median_actual_min"])
    night_del_n = int(all_n["delivered_orders"])
    day_del_n = int(all_d["delivered_orders"])
    night_ot_n = int(rdel[(rdel["section"] == "refund_by_delay_band") & (rdel["day_night_label"] == "Night") & (rdel["delay_band"] == "0m (On Time)")]["delivered_orders"].iloc[0])
    day_ot_n = int(rdel[(rdel["section"] == "refund_by_delay_band") & (rdel["day_night_label"] == "Day") & (rdel["delay_band"] == "0m (On Time)")]["delivered_orders"].iloc[0])

    sla_summary_tbl = pd.DataFrame([
        {
            "Metric": "On-time delivery rate",
            "Night": f"{float(all_n['on_time_vs_promised_pct']):.2f}%",
            "Day": f"{float(all_d['on_time_vs_promised_pct']):.2f}%",
        },
        {
            "Metric": "Median delivery time",
            "Night": f"{float(all_n['median_actual_min']):.0f} minutes",
            "Day": f"{float(all_d['median_actual_min']):.0f} minutes",
        },
        {
            "Metric": "Promised delivery time (uniform)",
            "Night": f"{float(all_n['avg_promised_min']):.0f} minutes",
            "Day": f"{float(all_d['avg_promised_min']):.0f} minutes",
        },
    ])
    st.dataframe(sla_summary_tbl, use_container_width=True, hide_index=True)

    st.markdown(
        f"""
        <div class="no-insight-box no-insight-info">
            <strong>What Happened?</strong> Night delivery achieves a higher on-time percentage (<b>{float(all_n['on_time_vs_promised_pct']):.2f}%</b> vs. <b>{float(all_d['on_time_vs_promised_pct']):.2f}%</b> during the day — a <b>+{sla_gap_pp:.2f} pp</b> gap). However, median nighttime delivery takes <b>{float(all_n['median_actual_min']):.0f} minutes</b> vs. <b>{float(all_d['median_actual_min']):.0f} minutes</b> during the day — daytime is <b>{med_diff_m:.0f} minutes faster</b> at the median. The higher nighttime SLA rate is partly explained by its longer <b>{float(all_n['avg_promised_min']):.0f}-minute</b> promise (uniform min = max = {float(all_n['avg_promised_min']):.0f}m) vs. <b>{float(all_d['avg_promised_min']):.0f} minutes</b> by day.<br/>
            <strong>Why It Matters:</strong> Meeting a promised delivery time is different from delivering an order quickly. Management should evaluate both whether deliveries meet customer promises and how quickly orders actually arrive — never conclude night is superior from SLA % alone.
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("How Delivery Performance Was Verified"):
        st.markdown(
            f"- **Source table & columns:** DuckDB `fact_delivered_orders` (`order_id`, `ist_ts`, `promised_minutes`, `delivered_minutes`, `city`, `day_night_label`, `is_on_time`).\n"
            f"- **Process:** Filter to cleaned post-launch delivered orders (`is_post_launch_ist = TRUE`), split Night/Day in IST, compare `delivered_minutes <= promised_minutes`, compute on-time %, median minutes, and equal thresholds.\n"
            f"- **Night calculation:** `{night_ot_n:,} / {night_del_n:,} × 100 = {100.0 * night_ot_n / night_del_n:.2f}%` (median: **{float(all_n['median_actual_min']):.1f}m**).\n"
            f"- **Day calculation:** `{day_ot_n:,} / {day_del_n:,} × 100 = {100.0 * day_ot_n / day_del_n:.2f}%` (median: **{float(all_d['median_actual_min']):.1f}m**).\n"
            f"- **Common thresholds:** ≤10m (**Day {float(all_d['within_10m_pct']):.1f}% vs. Night {float(all_n['within_10m_pct']):.1f}%**) · ≤15m (**Day {float(all_d['within_15m_pct']):.1f}% vs. Night {float(all_n['within_15m_pct']):.1f}%**) · ≤20m (**Day {float(all_d['within_20m_pct']):.1f}% vs. Night {float(all_n['within_20m_pct']):.1f}%**).\n"
            f"- **Source & output:** `src/analytics/operational_intelligence.py` → `outputs/delivery_sla_comparison.csv`."
        )
        st.code(
            """SELECT city, day_night_label, COUNT(*) AS delivered_orders,
       ROUND(AVG(CAST(promised_minutes AS DOUBLE)), 2) AS avg_promised_min,
       ROUND(MEDIAN(CAST(delivered_minutes AS DOUBLE)), 2) AS median_actual_min,
       ROUND(100.0 * COUNT(*) FILTER (WHERE is_on_time) / COUNT(*), 4) AS on_time_vs_promised_pct,
       ROUND(100.0 * COUNT(*) FILTER (WHERE delivered_minutes <= 10) / COUNT(*), 4) AS within_10m_pct,
       ROUND(100.0 * COUNT(*) FILTER (WHERE delivered_minutes <= 15) / COUNT(*), 4) AS within_15m_pct,
       ROUND(100.0 * COUNT(*) FILTER (WHERE delivered_minutes <= 20) / COUNT(*), 4) AS within_20m_pct
FROM fact_delivered_orders
WHERE is_post_launch_ist = TRUE
GROUP BY 1, 2;""",
            language="sql",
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
        st.markdown(
            f"- **What Happened?** Day beats Night at every common threshold: ≤10m (**{float(all_d['within_10m_pct']):.1f}% vs. {float(all_n['within_10m_pct']):.1f}%**), ≤15m (**{float(all_d['within_15m_pct']):.1f}% vs. {float(all_n['within_15m_pct']):.1f}%**), and ≤20m (**{float(all_d['within_20m_pct']):.1f}% vs. {float(all_n['within_20m_pct']):.1f}%**).\n"
            f"- **Why It Matters:** Promised SLA % reverses the ranking solely because Night has a 15-minute promise vs. 10 minutes by Day.\n"
            f"- **Suggested Action:** Report ≤10m / ≤15m speed thresholds alongside SLA % in executive scorecards."
        )

    with col_r:
        piv_canc = ch.pivot(index="city", columns="ist_hour", values="cancellation_rate_pct")
        fig_c = px.imshow(piv_canc, aspect="auto", color_continuous_scale=["#F7F8FC", "#F5D6A0", "#F2B8B5"], labels=dict(x="IST Hour", y="City", color="Cancel %"))
        style_figure(fig_c, title="City × IST Hour Observed Cancellation Rate (%)", height=320, showlegend=False)
        st.plotly_chart(fig_c, use_container_width=True)
        c_stack = piv_canc.stack().dropna()
        c_hi = c_stack.idxmax()
        c_lo = c_stack.idxmin()
        st.markdown(
            f"- **What Happened?** Observed cancellation rate varies from **{float(c_stack.loc[c_lo]):.2f}%** ({c_lo[0]}, {int(c_lo[1]):02d}:00 IST) to **{float(c_stack.loc[c_hi]):.2f}%** ({c_hi[0]}, {int(c_hi[1]):02d}:00 IST); city-night averages (~3.7–4.3%) exceed daytime (~2.4–2.8%).\n"
            f"- **Why It Matters:** Cancellation reasons and initiators are absent from the source data, so higher night cancellations represent lost potential revenue whose root cause is unmeasured.\n"
            f"- **Suggested Action:** Instrument cancellation reason codes (customer vs. store/stock vs. rider) across peak overnight hours."
        )

    col_l2, col_r2 = st.columns(2, gap="large")
    with col_l2:
        rb = rdel[rdel["section"] == "refund_by_delay_band"]
        fig_rd = px.bar(rb, x="delay_band", y="gmv_refund_rate_pct", color="day_night_label", barmode="group", color_discrete_map={"Day": SKY, "Night": ROSE}, text="gmv_refund_rate_pct")
        fig_rd.update_traces(texttemplate="%{text:.2f}%", textposition="outside")
        style_figure(fig_rd, title="Refund Rate (%) by Delivery Delay Band (Association)", xaxis_title="Lateness Band", yaxis_title="Refunded GMV %", height=300)
        st.plotly_chart(fig_rd, use_container_width=True)
        st.markdown(
            "- **What Happened?** Night refund rates stay ~**2.71–2.84%** across 0–5m late bands (and **1.37%** at 6+m on only 347 orders); Day stays nearly flat (**1.77–1.83%**). There is no rising delay-refund gradient in this dataset.\n"
            "- **Why It Matters:** Association does **not** prove delays cause refunds — nighttime orders carry higher refund exposure overall regardless of lateness band.\n"
            "- **Suggested Action:** Log refund reason codes and supplier/funding splits to identify the actual drivers of night refunds."
        )

    with col_r2:
        wl_agg = rwl.groupby(["day_night_label", "workload_bucket"], as_index=False)["avg_delivered_min"].mean()
        fig_wl = px.bar(wl_agg, x="workload_bucket", y="avg_delivered_min", color="day_night_label", barmode="group", color_discrete_map={"Day": SKY, "Night": LAVENDER}, text="avg_delivered_min")
        fig_wl.update_traces(texttemplate="%{text:.1f}m", textposition="outside")
        style_figure(fig_wl, title="Observed Rider Workload vs. Avg Delivery Min (Non-Causal)", xaxis_title="Orders / Rider-Date-Hour", yaxis_title="Avg Delivery Min", height=300)
        st.plotly_chart(fig_wl, use_container_width=True)
        st.markdown(
            "- **What Happened?** Average delivery time stays nearly flat across observed workload buckets (Day: **~9.1m**; Night: **~12.5–12.6m** from 1 to 3+ orders/rider-hour).\n"
            "- **Why It Matters:** This measures *delivered orders per active rider-hour* only — rider waiting time, idle riders, shift schedules, and queue lengths are **not** measured in the dataset.\n"
            "- **Suggested Action:** Collect dispatch, pickup, and rider-availability telemetry before concluding whether staffing limits night speed."
        )

    with st.expander("View Calculation Evidence — Operational Graphs"):
        st.markdown(
            "- **Sources:** `src/analytics/operational_intelligence.py` → `outputs/operational_city_hour.csv`, `outputs/refund_delay_association.csv`, `outputs/rider_workload_summary.csv`.\n"
            "- **Tables:** `fact_order_outcomes` (delivered + cancelled attempts, excluding refunds) and `fact_delivered_orders` (post-launch IST).\n"
            "- **Privacy:** Zero individual `rider_id` or `customer_id` records are exported."
        )
        st.code(
            """-- Observed rider workload grain (rider_date_hours aggregated before export)
WITH rdh AS (
    SELECT city, day_night_label, ist_date, ist_hour, rider_id,
           COUNT(*) AS orders_in_rdh,
           AVG(CAST(delivered_minutes AS DOUBLE)) AS avg_deliv_min
    FROM fact_delivered_orders WHERE is_post_launch_ist = TRUE
    GROUP BY 1, 2, 3, 4, 5
)
SELECT city, day_night_label,
       CASE WHEN orders_in_rdh = 1 THEN '1 order/hr'
            WHEN orders_in_rdh = 2 THEN '2 orders/hr'
            ELSE '3+ orders/hr' END AS workload_bucket,
       COUNT(*) AS rider_date_hours, ROUND(AVG(avg_deliv_min), 2) AS avg_delivered_min
FROM rdh GROUP BY 1, 2, 3;""",
            language="sql",
        )

    st.divider()
    st.markdown("### What Management Should Do")
    st.markdown(
        f"- **Measure real delivery speed:** Track median delivery time (**13.0m** Night vs. **9.0m** Day) alongside on-time SLA % (**80.31%** vs. **66.58%**).\n"
        f"- **Use comparable delivery targets:** Review both day and night on equal **≤10m** (**66.6% vs. 28.4%**) and **≤15m** (**96.8% vs. 80.3%**) thresholds in operational scorecards.\n"
        "- **Investigate nighttime delivery & cancellation drivers:** Instrument cancellation reasons (~**3.7–4.3%** night vs. ~**2.4–2.8%** day) and refund codes (**2.72%** night vs. **1.81%** day) rather than guessing root causes.\n"
        "- **Verify rider capacity before changing staffing:** Capture shift logs and dispatch timestamps — observed workload alone (~**12.5–12.6m** across buckets) does not prove rider scarcity.\n"
        "- **Prioritize recovery after failed deliveries:** With ~**72%** of cancelled/refunded events followed by a reorder within 14 days, test targeted service-recovery measures while avoiding unrealistic delivery promises."
    )

    # --- C4: Operational Performance by City ---
    with st.expander("Operational Performance by City"):
        st.markdown(
            "This comparison shows how delivery speed, on-time performance and service reliability differ between cities "
            "during daytime and nighttime operations."
        )
        city_tbl = op_sum[["city", "day_night_label", "delivered_orders", "on_time_pct", "median_min", "avg_promised_min", "refund_rate_pct"]].copy()
        city_tbl.columns = ["City", "Delivery Period", "Delivered Orders", "On-Time %", "Median Delivery Time (min)", "Promised Time (min)", "Refund Rate (%)"]
        st.dataframe(city_tbl, use_container_width=True, hide_index=True)
        op_n = op_sum[op_sum["day_night_label"] == "Night"].copy()
        op_d = op_sum[op_sum["day_night_label"] == "Day"].set_index("city")
        best_ot = op_n.loc[op_n["on_time_pct"].idxmax()]
        worst_ot = op_n.loc[op_n["on_time_pct"].idxmin()]
        low_ref = op_n.loc[op_n["refund_rate_pct"].idxmin()]
        hi_ref = op_n.loc[op_n["refund_rate_pct"].idxmax()]
        max_med_gap_city = max(op_n["city"], key=lambda c: float(op_n[op_n["city"] == c]["median_min"].iloc[0]) - float(op_d.loc[c, "median_min"]))
        max_med_gap = float(op_n[op_n["city"] == max_med_gap_city]["median_min"].iloc[0]) - float(op_d.loc[max_med_gap_city, "median_min"])
        st.markdown(
            f"**Key Findings**\n"
            f"- **Strongest night SLA %:** **{best_ot['city']}** (**{float(best_ot['on_time_pct']):.2f}%**); **weakest night SLA %:** **{worst_ot['city']}** (**{float(worst_ot['on_time_pct']):.2f}%**).\n"
            f"- **Night refund rate:** lowest in **{low_ref['city']}** (**{float(low_ref['refund_rate_pct']):.2f}%**), highest in **{hi_ref['city']}** (**{float(hi_ref['refund_rate_pct']):.2f}%**).\n"
            f"- **Day vs. Night median time gap:** uniform **+{max_med_gap:.1f} min** slower at night across all 4 cities (**13.0m** vs. **9.0m**), even though night SLA % is higher due to the 15m vs. 10m promise.\n"
            f"- **Attention areas:** Monitor **{hi_ref['city']}** and **Bengaluru** for refund exposure (**2.82%** / **2.78%**), and **{worst_ot['city']}** for lower night on-time compliance (**{float(worst_ot['on_time_pct']):.2f}%**).\n"
            f"\n**Business Implication:** Because operational metrics are closely clustered across cities, focus first on shared nighttime levers (speed measurement, refund reason tracking, and cost density) rather than assuming one city's ops model is broken."
        )
        st.download_button(
            "Download full operational summary (CSV)",
            data=op_sum.to_csv(index=False).encode("utf-8"),
            file_name="nightowl_operational_summary.csv",
            mime="text/csv",
            key="dl_ops_sum",
        )

    # --- C5: Customer Reordering After Delivery Experiences ---
    with st.expander("Customer Reordering After Delivery Experiences"):
        reord_raw = rdel[rdel["section"] == "post_event_14d_reorder"][["event_type", "eligible_events", "reordered_14d", "reorder_14d_pct"]].copy()
        st.markdown(
            "**Why Did We Analyse This?** This analysis examines whether customers place another order within 14 days after a "
            "particular delivery experience. It helps management understand how service quality and delivery problems may relate to future customer engagement.\n\n"
            "**What Does 14-Day Reordering Mean?** A customer is considered to have reordered if they place another qualifying delivered order "
            "strictly after the event timestamp and within 14 days. Only events with at least 14 days of follow-up before the dataset cutoff (`2026-11-22`) are included, "
            "so recent events are not unfairly counted as non-returning."
        )
        ev_map = {
            "POST_CANCELLATION_14D": "After Cancelled Order",
            "POST_REFUND_14D": "After Refunded Order",
        }
        reord_disp = reord_raw.copy()
        reord_disp["event_type"] = reord_disp["event_type"].map(lambda x: ev_map.get(str(x), str(x)))
        reord_disp.columns = ["Delivery Experience", "Eligible Events", "Reordered Within 14 Days", "Reorder Rate (%)"]
        st.dataframe(reord_disp, use_container_width=True, hide_index=True)

        ev_hi = reord_raw.loc[reord_raw["reorder_14d_pct"].idxmax()]
        ev_lo = reord_raw.loc[reord_raw["reorder_14d_pct"].idxmin()]
        ev_gap = float(ev_hi["reorder_14d_pct"]) - float(ev_lo["reorder_14d_pct"])
        st.markdown(
            f"**What the Data Shows**\n"
            f"- **Highest 14-day reorder rate:** **{ev_map.get(str(ev_hi['event_type']), str(ev_hi['event_type']))}** — **{float(ev_hi['reorder_14d_pct']):.2f}%** (**{int(ev_hi['reordered_14d']):,} / {int(ev_hi['eligible_events']):,}** eligible events).\n"
            f"- **Lowest 14-day reorder rate:** **{ev_map.get(str(ev_lo['event_type']), str(ev_lo['event_type']))}** — **{float(ev_lo['reorder_14d_pct']):.2f}%** (**{int(ev_lo['reordered_14d']):,} / {int(ev_lo['eligible_events']):,}** eligible events).\n"
            f"- **Difference:** **{ev_gap:.2f} percentage points** between the two observed event categories.\n"
            f"- **Counting note:** These are **event-level** counts (multiple events from the same customer are not independent observations), not unique customer counts.\n\n"
            "**Why It Helps Management:** Nearly 3 in 4 affected events are followed by another order within 14 days, showing meaningful customer resilience — while still leaving ~**28%** of events without a quick return where targeted service recovery can be evaluated."
        )
        st.info(
            "This analysis identifies observed relationships between delivery experiences and subsequent ordering behaviour. "
            "It does not prove that a particular delivery experience caused customers to return or stop ordering."
        )
        st.markdown(
            "**Calculation & Dataset Evidence** (`src/analytics/operational_intelligence.py` → `outputs/refund_delay_association.csv`)\n"
            "- **Formula:** `14-day reorder rate = Eligible events followed by a delivered order within 14 days / Total eligible events × 100`.\n"
            f"- **Post-Cancellation:** `{int(ev_hi['reordered_14d']):,} / {int(ev_hi['eligible_events']):,} × 100 = {float(ev_hi['reorder_14d_pct']):.2f}%` · **Post-Refund:** `{int(ev_lo['reordered_14d']):,} / {int(ev_lo['eligible_events']):,} × 100 = {float(ev_lo['reorder_14d_pct']):.2f}%`.\n"
            "- **Tables & linkage:** `fact_order_outcomes` / `fact_refund_events` linked by `customer_id` to `fact_delivered_orders` using `ist_ts` / `refund_ist_ts`."
        )
        st.code(
            """WITH max_dt AS (SELECT MAX(ist_date) AS cutoff FROM fact_delivered_orders),
canc_ev AS (
    SELECT c.customer_id, c.ist_ts AS ev_ts,
           EXISTS (
               SELECT 1 FROM fact_delivered_orders d
               WHERE d.customer_id = c.customer_id
                 AND d.ist_ts > c.ist_ts
                 AND d.ist_ts <= c.ist_ts + INTERVAL 14 DAY
           ) AS ordered_within_14d
    FROM fact_order_outcomes c, max_dt m
    WHERE c.is_cancelled = TRUE AND c.is_post_launch_ist = TRUE
      AND DATE_DIFF('day', c.ist_date, m.cutoff) >= 14
)
SELECT 'POST_CANCELLATION_14D' AS event_type, COUNT(*) AS eligible_events,
       COUNT(*) FILTER (WHERE ordered_within_14d) AS reordered_14d,
       ROUND(100.0 * COUNT(*) FILTER (WHERE ordered_within_14d) / COUNT(*), 2) AS reorder_14d_pct
FROM canc_ev;""",
            language="sql",
        )
        st.download_button(
            "Download post-event reorder data (CSV)",
            data=reord_raw.to_csv(index=False).encode("utf-8"),
            file_name="nightowl_post_event_reorder.csv",
            mime="text/csv",
            key="dl_ops_reord",
        )
