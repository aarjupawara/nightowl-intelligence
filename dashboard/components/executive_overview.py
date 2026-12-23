"""Executive Overview — 1-minute business briefing in clean light pastel SaaS style."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.ui_components import (
    render_badge,
    render_evidence_expander,
    render_insight_box,
    render_kpi_card,
    render_story_header,
)
from dashboard.styles.chart_theme import style_figure
from dashboard.styles.design_tokens import (
    CITY_COLORS,
    LAVENDER,
    MINT,
    NEGATIVE_TEXT,
    PEACH,
    POSITIVE_TEXT,
    ROSE,
    SKY,
    TEAL,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT = REPO_ROOT / "outputs"


@st.cache_data(show_spinner=False)
def _load_exec_data() -> dict[str, pd.DataFrame] | None:
    req = [
        "unit_economics_night_day.csv",
        "unit_economics_by_city.csv",
        "financial_waterfall.csv",
        "experiment_economic_impact.csv",
        "experiment_weekly_effects.csv",
        "forecast_financial_scenarios.csv",
        "forecast_daily.csv",
        "delivery_sla_comparison.csv",
        "customer_retention.csv",
        "store_break_even.csv",
    ]
    if not all((OUT / f).exists() for f in req):
        return None
    return {k.replace(".csv", ""): pd.read_csv(OUT / k) for k in req}


def _jump_to(top: str, sub: str | None = None) -> None:
    st.session_state["_pending_nav_top"] = top
    if sub:
        st.session_state["_pending_nav_sub_analytics" if top == "Analytics" else "_pending_nav_sub_reports"] = sub
    st.rerun()


def render_executive_overview() -> None:
    data = _load_exec_data()
    if data is None:
        st.warning("Required analytical outputs missing. Run warehouse & analytics pipeline scripts first.")
        return

    nd = data["unit_economics_night_day"].set_index("day_night_label")
    city_df = data["unit_economics_by_city"]
    wf_df = data["financial_waterfall"]
    exp_ec = data["experiment_economic_impact"].iloc[0]
    exp_wk = data["experiment_weekly_effects"].sort_values("week_num")
    fc_fin = data["forecast_financial_scenarios"]
    fc_daily = data["forecast_daily"]
    sla = data["delivery_sla_comparison"]
    ret_all = data["customer_retention"][data["customer_retention"]["slice_type"] == "ALL"].iloc[0]
    comp_fc = fc_fin[(fc_fin["series_name"] == "COMPANY") & (fc_fin["scenario_band"] == "base")].iloc[0]

    total_post = int(nd["delivered_orders"].sum())
    night_orders = int(nd.loc["Night", "delivered_orders"])
    night_share = 100.0 * night_orders / total_post
    night_net_gmv = float(nd.loc["Night", "net_gmv_inr"])
    night_aov = float(nd.loc["Night", "aov_inr"])
    night_vc = float(nd.loc["Night", "variable_contribution_inr"])
    night_fc = float(nd.loc["Night", "fixed_store_night_cost_inr"])
    night_op = float(nd.loc["Night", "operating_contribution_inr"])
    night_cpo = float(nd.loc["Night", "contribution_per_order_inr"])
    night_ot = float(nd.loc["Night", "on_time_pct"])
    day_ot = float(nd.loc["Day", "on_time_pct"])

    # --- Hero Section ---
    badges = (
        render_badge("28 Sep – 22 Nov 2026 (56 Nights)", "info")
        + render_badge("4 Cities · 16 Night Stores", "accent")
        + render_badge("13/13 Reconciliation PASS", "ok")
        + render_badge("12/12 SQL Verified", "ok")
    )
    st.markdown(
        f"""
        <div class="no-hero">
            <div style="font-size:0.75rem;font-weight:700;color:#6250A5;letter-spacing:0.08em;text-transform:uppercase;">
                NightOwl Intelligence · India AI Open Round 2
            </div>
            <h1 style="margin:0.2rem 0 0.35rem 0;font-size:1.85rem;font-weight:800;">
                Understanding the Night Economy
            </h1>
            <p style="margin:0 0 0.7rem 0;color:#64748B;font-size:0.95rem;max-width:860px;">
                Zippto launched midnight grocery delivery (00:00–04:00 IST) across Bengaluru, Mumbai, Gurugram, and Hyderabad.
                Leadership asked whether night delivery is financially sustainable, whether free delivery works, and what to do next.
            </p>
            <div>{badges}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.button("▶ Launch 3-Min Executive Story Mode (Presentation)", type="primary", key="ov_launch_story"):
        st.session_state["no_story_active"] = True
        st.session_state["no_story_idx"] = 0
        st.rerun()

    # --- Prominent Management Decision ---
    st.markdown(
        f"""
        <div class="no-decision-banner">
            <div style="font-size:0.73rem;font-weight:700;color:#8F6018;letter-spacing:0.07em;text-transform:uppercase;">
                Primary Management Recommendation
            </div>
            <div style="font-size:1.28rem;font-weight:800;color:#263247;margin:0.18rem 0 0.25rem 0;">
                RESTRUCTURE — Retain core night delivery, end blanket ₹25 free delivery, and fix city density before expansion.
            </div>
            <div style="font-size:0.9rem;color:#3E4C63;line-height:1.48;">
                Every city earns positive unit margin (<b>+₹48.71/order</b>), yet fixed store-night costs (<b>₹20.61 L</b>) create a
                <b>−₹6.32 L</b> operating loss. Free delivery lifted orders <b>+14.86%</b> but cut contribution per user <b>−30.96%</b>.
                Strong repeat demand (<b>85.72%</b>) supports restructuring rather than blanket shutdown.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # --- 6 Mandatory KPIs (clean 6-column / 2-row grid) ---
    st.markdown("#### Six Core Night Metrics (Post-Launch, 56 Nights)")
    k1, k2, k3 = st.columns(3)
    with k1:
        render_kpi_card("Delivered Orders (Night)", f"{night_orders:,}", f"{night_share:.1f}% of {total_post:,} post-launch orders", "neutral")
    with k2:
        render_kpi_card("Net GMV (Night)", f"₹{night_net_gmv/1e5:.2f} L", f"₹{night_net_gmv:,.0f} after refunds", "acc")
    with k3:
        render_kpi_card("AOV (Night · Q04)", f"₹{night_aov:,.2f}", f"Day AOV: ₹{float(nd.loc['Day','aov_inr']):,.2f}", "neutral")

    st.write("")
    k4, k5, k6 = st.columns(3)
    with k4:
        render_kpi_card("Contrib / Order (Night · Q06)", f"₹{night_cpo:,.2f}", f"Total: −₹{abs(night_op)/1e5:.2f} L (incl. ₹20.61 L fixed)", "neg")
    with k5:
        render_kpi_card("Repeat Rate (Q08)", f"{float(ret_all['official_repeat_rate_pct']):.2f}%", f"28d complete window: {float(ret_all['retention_28d_pct']):.2f}%", "pos")
    with k6:
        render_kpi_card("On-Time % (Q05)", f"{night_ot:.2f}%", f"Day: {day_ot:.2f}% (15m vs 10m SLA promise)", "neutral")

    st.divider()

    # --- Story Section 1: Sustainability Waterfall ---
    c_l, c_r = st.columns([1.15, 1.0], gap="large")
    with c_l:
        render_story_header(
            "01 · Financial Sustainability",
            "Why are night orders losing money?",
            "Official Night bridge from Net Revenue to Operating Contribution (INR, 56 post-launch nights).",
        )
        wn = wf_df[wf_df["day_night_label"] == "Night"].sort_values("step_order").reset_index(drop=True)
        nr_idx = int(wn[wn["line_item"].str.contains("Net Revenue", case=False, na=False)].index[0])
        wn = wn.iloc[nr_idx:].copy()
        wf_measures = wn["measure"].tolist()
        wf_measures[0] = "absolute"
        fig_wf = go.Figure(
            go.Waterfall(
                orientation="v",
                measure=wf_measures,
                x=wn["line_item"].str.replace("Official Net Revenue", "Net Revenue").tolist(),
                y=wn["amount_inr"].tolist(),
                text=[f"₹{v/1e5:+.2f}L" for v in wn["amount_inr"]],
                textposition="outside",
                cliponaxis=False,
                connector={"line": {"color": "#CBD5E1", "width": 1}},
                increasing={"marker": {"color": MINT}},
                decreasing={"marker": {"color": ROSE}},
                totals={"marker": {"color": LAVENDER}},
                hovertemplate="<b>%{x}</b><br>INR %{y:,.2f}<extra></extra>",
            )
        )
        style_figure(fig_wf, xaxis_title="", yaxis_title="INR", height=340, showlegend=False)
        fig_wf.update_yaxes(range=[-1200000, 4100000])
        st.plotly_chart(fig_wf, width="stretch")
        render_insight_box(
            f"Night generates +₹{night_vc/1e5:.2f} L variable contribution (+₹48.71/ord), but ₹{night_fc/1e5:.2f} L fixed store-night costs push it to −₹{abs(night_op)/1e5:.2f} L.",
            "Night delivery is a fixed-cost density problem — not a negative unit-margin business.",
            "Focus on order volume, fee discipline, and store utilization rather than shutting down healthy stores.",
            tone="warn",
        )
        if st.button("Explore Financial Details →", key="ov_btn_fin"):
            _jump_to("Analytics", "Financial Intelligence")

    # --- Story Section 2: Where losses live (Interactive City Click Drill-Down!) ---
    with c_r:
        render_story_header(
            "02 · City Concentration",
            "Which cities are closest to break-even?",
            "Click any city bar to inspect its KPIs & break-even gap (or choose below).",
        )
        cn = city_df[city_df["day_night_label"] == "Night"].sort_values("operating_contribution_inr").reset_index(drop=True)
        fig_city = go.Figure(
            go.Bar(
                x=cn["operating_contribution_inr"],
                y=cn["city"],
                orientation="h",
                marker_color=[ROSE if v < -150000 else (PEACH if v < -50000 else MINT) for v in cn["operating_contribution_inr"]],
                text=[f"₹{v/1e5:.2f}L  (₹{cpo:,.2f}/ord)" for v, cpo in zip(cn["operating_contribution_inr"], cn["contribution_per_order_inr"])],
                textposition="outside",
                cliponaxis=False,
                hovertemplate="<b>%{y} (Night)</b><br>Operating Contrib: ₹%{x:,.2f}<extra></extra>",
            )
        )
        fig_city.add_vline(x=0, line_dash="dash", line_color="#64748B")
        style_figure(fig_city, xaxis_title="Operating Contribution (INR, incl. ₹5.15L fixed/city)", yaxis_title="", height=340, showlegend=False)
        fig_city.update_xaxes(range=[-465000, 40000])
        ev = st.plotly_chart(fig_city, width="stretch", on_select="rerun", selection_mode="points", key="ov_city_chart")
        sel_city = None
        if ev and ev.get("selection", {}).get("points"):
            sel_city = ev["selection"]["points"][0].get("y")
        if sel_city:
            crow = cn[cn["city"] == sel_city].iloc[0]
            st.success(f"**Selected: {sel_city}** — {int(crow['delivered_orders']):,} night orders · Var Contrib ₹{crow['variable_contribution_inr']:,.0f} · Operating Contrib ₹{crow['operating_contribution_inr']:,.0f} (₹{crow['contribution_per_order_inr']:,.2f}/ord).")
        render_insight_box(
            "Gurugram (−₹2.65 L) and Hyderabad (−₹2.64 L) drive 83.8% of net night losses. Bengaluru is only ₹17.8k below break-even.",
            "Worst per-order loss is Hyderabad (−₹52.14/ord); largest total loss is Gurugram (−₹2.65 L).",
            "Protect Bengaluru (+1.61 ord/store-night gap) & Mumbai (+7.85); audit Gurugram & Hyderabad before closures.",
            tone="neg",
        )
        if st.button("Open City & Store Simulator →", key="ov_btn_ds"):
            _jump_to("Decision Studio")

    st.divider()

    # --- Story Sections 3 & 4: Experiment + Repeat ---
    c_l2, c_r2 = st.columns(2, gap="large")
    with c_l2:
        render_story_header(
            "03 · Free-Delivery Experiment (ITT · 42,000 Users)",
            "Is free delivery creating profitable growth?",
            "Observed night orders/user lift vs. break-even required lift vs. contribution impact.",
        )
        fig_exp = go.Figure(
            go.Bar(
                x=["Observed Lift", "Break-Even Needed", "Var. Contrib / User"],
                y=[float(exp_ec["observed_freq_lift_pct"]), float(exp_ec["required_break_even_lift_pct"]), -30.96],
                marker_color=[SKY, "#F5D6A0", ROSE],
                text=[f"+{float(exp_ec['observed_freq_lift_pct']):.2f}%", f"+{float(exp_ec['required_break_even_lift_pct']):.2f}%", "−30.96%"],
                textposition="outside",
                hovertemplate="<b>%{x}</b><br>%{y:+.2f}%<extra></extra>",
            )
        )
        fig_exp.add_hline(y=0, line_color="#64748B", line_width=1)
        style_figure(fig_exp, yaxis_title="Percentage (%)", height=300, showlegend=False)
        fig_exp.update_yaxes(range=[-45, 82])
        st.plotly_chart(fig_exp, use_container_width=True)
        render_insight_box(
            "Free delivery raised orders/user +14.86% (p=1.66e-10) — far short of +66.37% needed — cutting contribution −₹12.48/user.",
            "Lift also decayed from +36.6% (W9) to −0.03% (W16), consistent with novelty decay (mechanism not proven).",
            "Replace blanket free delivery with a controlled threshold/partial-fee pilot.",
            tone="neg",
        )
        if st.button("Explore Experiment Lab →", key="ov_btn_exp"):
            _jump_to("Analytics", "Experiment Intelligence")

    with c_r2:
        render_story_header(
            "04 · Service Quality & Customer Demand",
            "Are night deliveries actually faster?",
            "Common absolute speed thresholds expose a promised-SLA confounder (15m night vs. 10m day).",
        )
        s_all = sla[sla["city"] == "ALL_CITIES"].set_index("day_night_label")
        tdf = pd.DataFrame([
            {"Metric": "≤ 10 min", "Day (10m SLA)": s_all.loc["Day", "within_10m_pct"], "Night (15m SLA)": s_all.loc["Night", "within_10m_pct"]},
            {"Metric": "≤ 15 min", "Day (10m SLA)": s_all.loc["Day", "within_15m_pct"], "Night (15m SLA)": s_all.loc["Night", "within_15m_pct"]},
            {"Metric": "≤ 20 min", "Day (10m SLA)": s_all.loc["Day", "within_20m_pct"], "Night (15m SLA)": s_all.loc["Night", "within_20m_pct"]},
            {"Metric": "Vs Promised SLA", "Day (10m SLA)": s_all.loc["Day", "on_time_vs_promised_pct"], "Night (15m SLA)": s_all.loc["Night", "on_time_vs_promised_pct"]},
        ]).melt(id_vars="Metric", var_name="Window", value_name="Pct")
        fig_sla = px.bar(
            tdf, x="Metric", y="Pct", color="Window", barmode="group",
            color_discrete_map={"Day (10m SLA)": SKY, "Night (15m SLA)": LAVENDER},
            text="Pct",
        )
        fig_sla.update_traces(texttemplate="%{text:.1f}%", textposition="outside", hovertemplate="<b>%{x}</b><br>%{fullData.name}: %{y:.2f}%<extra></extra>")
        style_figure(fig_sla, yaxis_title="% of Delivered Orders", height=300)
        fig_sla.update_yaxes(range=[0, 118])
        st.plotly_chart(fig_sla, use_container_width=True)
        render_insight_box(
            f"Night on-time % ({night_ot:.1f}%) beats day ({day_ot:.1f}%), yet day median delivery (9.0m) is 4 minutes faster than night (13.0m).",
            "85.72% of night adopters repeat, so customers stay despite slower absolute speeds — track speed thresholds directly.",
            "Measure both SLA compliance and absolute delivery speed in pilot guardrails.",
            tone="info",
        )
        if st.button("Explore Operations & Customers →", key="ov_btn_ops"):
            _jump_to("Analytics", "Operational Intelligence")

    st.divider()

    # --- Story Section 5: 28-Day Forecast Outlook ---
    render_story_header(
        "05 · Forward Outlook (Historical-Origin Forecast, Not Live)",
        "What happens if the current model continues for 4 more weeks?",
        "Coherent bottom-up moving_avg_7 forecast (23 Nov – 20 Dec 2026 from 22 Nov 2026 cutoff).",
    )
    fc_c = fc_daily[fc_daily["series_name"] == "COMPANY"].sort_values("forecast_date")
    fig_fc = go.Figure()
    fig_fc.add_trace(go.Scatter(x=fc_c["forecast_date"], y=fc_c["sensitivity_high_orders"], mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
    fig_fc.add_trace(go.Scatter(x=fc_c["forecast_date"], y=fc_c["sensitivity_low_orders"], mode="lines", fill="tonexty", fillcolor="rgba(167,199,237,0.32)", line=dict(width=0), name="Empirical P10–P90 sensitivity"))
    fig_fc.add_trace(go.Scatter(x=fc_c["forecast_date"], y=fc_c["forecast_base_orders"], mode="lines+markers", line=dict(color="#6250A5", width=2.5), name="Base forecast", hovertemplate="<b>%{x}</b><br>%{y:.1f} orders<extra></extra>"))
    style_figure(fig_fc, xaxis_title="Forecast Date (IST)", yaxis_title="Daily Delivered Night Orders", height=290)
    st.plotly_chart(fig_fc, use_container_width=True)
    render_insight_box(
        f"Under unchanged unit economics, base forecast projects {float(comp_fc['forecast_orders_28d']):,.0f} orders → −₹{abs(float(comp_fc['projected_operating_contrib_inr']))/1e5:.2f} L operating loss (₹10.30 L fixed cost).",
        "Doing nothing extends monthly losses; empirical bands are NOT calibrated 95% prediction intervals.",
        "Use Decision Studio to test fee, AOV, and density levers before expanding.",
        tone="neutral",
    )

    q1, q2, q3 = st.columns(3)
    with q1:
        if st.button("View All 12 Official Answers →", use_container_width=True, key="ov_btn_ba"):
            _jump_to("Business Answers")
    with q2:
        if st.button("Explore 3 Bonus Insights →", use_container_width=True, key="ov_btn_bi"):
            _jump_to("Bonus Insights")
    with q3:
        if st.button("Ask NightOwl AI Copilot →", use_container_width=True, key="ov_btn_ai"):
            _jump_to("Ask AI")

    render_evidence_expander(
        "View underlying summary data & limitations",
        df=city_df[city_df["day_night_label"] == "Night"],
        filename="nightowl_overview_city_night.csv",
        methodology="Official Net Revenue = 0.22 × (GMV − discount) + delivery fee; Night Operating Contrib subtracts 896 eligible store-nights × ₹2,300.",
        limitation="Contribution is NOT full accounting profit (corporate overhead, refund recovery splits, lease avoidability & live rider shift logs are absent).",
        key_suffix="ov_ev",
    )
