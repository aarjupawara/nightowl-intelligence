"""Executive Command Center — live verified Phase 3 KPIs & evidence-backed alerts."""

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
    margin=dict(l=45, r=25, t=48, b=45),
)


@st.cache_data(show_spinner=False)
def _load_exec_data() -> dict[str, pd.DataFrame] | None:
    req = ["unit_economics_night_day.csv", "unit_economics_by_city.csv", "weekly_business_trends.csv", "business_answers.csv", "store_break_even.csv"]
    if not all((OUT / f).exists() for f in req):
        return None
    return {k.replace(".csv", ""): pd.read_csv(OUT / k) for k in req}


def render_executive_overview() -> None:
    data = _load_exec_data()
    if data is None:
        st.warning("Phase 3 outputs not found. Run `scripts/run_phase3_warehouse.py` and `scripts/run_business_answers.py`.")
        return

    nd = data["unit_economics_night_day"].set_index("day_night_label")
    city_df = data["unit_economics_by_city"]
    wk_df = data["weekly_business_trends"]
    stores_df = data["store_break_even"]

    total_post = int(nd["delivered_orders"].sum())
    night_orders = int(nd.loc["Night", "delivered_orders"])
    night_share = 100.0 * night_orders / total_post
    net_gmv = float(nd["net_gmv_inr"].sum())
    night_cpo = float(nd.loc["Night", "contribution_per_order_inr"])
    night_op = float(nd.loc["Night", "operating_contribution_inr"])
    night_ot = float(nd.loc["Night", "on_time_pct"])
    day_ot = float(nd.loc["Day", "on_time_pct"])

    st.markdown(
        '<span class="no-badge no-badge-ok">M1–M4 + BONUSES 1–2 VERIFIED</span> '
        '<span class="no-badge no-badge-warn">AI COPILOT &amp; CFO PDF PENDING (PHASE 6)</span>',
        unsafe_allow_html=True,
    )
    st.write("")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Post-Launch Delivered Orders", f"{total_post:,}", f"{night_orders:,} night", delta_color="off")
    c2.metric("Night Order Share (Q03)", f"{night_share:.2f}%", "00:00–04:00 IST", delta_color="off")
    c3.metric("Post-Launch Net GMV", f"₹{net_gmv/1e7:.2f} Cr", f"₹{net_gmv:,.0f}", delta_color="off")
    c4.metric("Night Contrib / Order (Q06)", f"₹{night_cpo:,.2f}", f"Total: ₹{night_op:,.0f}", delta_color="inverse")

    c5, c6, c7, c8 = st.columns(4)
    c5.metric("Night Repeat Rate (Q08)", "85.72%", "≥2 night orders", delta_color="off")
    c6.metric("Night On-Time % (Q05)", f"{night_ot:.2f}%", f"Day: {day_ot:.2f}% (15m vs 10m SLA)", delta_color="off")
    c7.metric("Profitable Night Stores", f"{int((stores_df['total_operating_contrib_inr'] > 0).sum())} / {len(stores_df)}", "SBEN01 (+₹637)", delta_color="off")
    c8.metric("Night Refund Rate (Q09)", f"{float(nd.loc['Night','refund_rate_pct']):.2f}%", f"Day: {float(nd.loc['Day','refund_rate_pct']):.2f}%", delta_color="off")

    st.divider()
    col_l, col_r = st.columns(2)
    with col_l:
        cn = city_df[city_df["day_night_label"] == "Night"].sort_values("operating_contribution_inr")
        fig_city = px.bar(
            cn,
            x="operating_contribution_inr",
            y="city",
            orientation="h",
            title="Night Operating Contribution by City (INR, Incl. Fixed Cost)",
            color="operating_contribution_inr",
            color_continuous_scale=["#EF4444", "#F59E0B", "#10B981"],
            text="contribution_per_order_inr",
        )
        fig_city.update_traces(texttemplate="₹%{text:.2f}/ord", textposition="outside")
        fig_city.update_layout(**LAYOUT, xaxis_title="Total Night Operating Contribution (INR)", yaxis_title="", coloraxis_showscale=False)
        st.plotly_chart(fig_city, use_container_width=True)

    with col_r:
        wk_n = wk_df[(wk_df["day_night_label"] == "Night") & (wk_df["is_post_launch_ist"] == True)].sort_values("week_num")  # noqa: E712
        fig_wk = go.Figure()
        fig_wk.add_trace(go.Bar(x=wk_n["week_num"], y=wk_n["delivered_orders"], name="Night Orders", marker_color="#6366F1", yaxis="y"))
        fig_wk.add_trace(go.Scatter(x=wk_n["week_num"], y=wk_n["operating_contribution_inr"], name="Operating Contrib (INR)", mode="lines+markers", line=dict(color="#06B6D4", width=3), yaxis="y2"))
        fig_wk.update_layout(
            **LAYOUT,
            title="Post-Launch Weekly Night Demand vs. Operating Contribution",
            xaxis_title="Dataset Week Number (Weeks 9–16)",
            yaxis=dict(title="Night Delivered Orders"),
            yaxis2=dict(title="Operating Contrib (INR)", overlaying="y", side="right"),
            legend=dict(orientation="h", y=-0.22),
        )
        st.plotly_chart(fig_wk, use_container_width=True)

    st.markdown("#### Automated Evidence-Backed Business Alerts")
    alerts = [
        ("Free Delivery Lifted Frequency (+14.86%) But Reduced Contribution (-₹12.48/user)", "Randomized Experiment (42,000 Users)", "Night orders/user rose +0.0966 (p=1.66e-10), while night variable contribution fell -₹12.48/user (95% CI [-₹14.29, -₹10.81], p=1.10e-47). The -₹524,050 figure is a hypothetical all-assigned-user policy contrast, NOT booked loss.", "Waiving ₹25 requires +66.37% lift (observed group order economics) vs +14.86% observed; weekly lift fell from +36.6% (W9) to -0.03% (W16, slope p<0.0001 — consistent with novelty decay, mechanism not proven).", "Phase 6 CFO Memo: Consider targeted fee/threshold pilot instead of blanket waiver.", "8-week horizon; shared-rider SUTVA cannot be ruled out."),
        ("No Statistically Detectable Daytime Reduction (ITT)", "Daytime Spillover (ITT)", "Day orders/user moved +0.0326 (+0.95%, Holm p=0.319); Total (Day+Night) orders/user rose +0.1292 (+3.17%, Holm p=5.77e-4). Total var contrib diff: -₹7.47/user (nominal 95% CI [-13.87, -1.20], raw Welch p=0.0204, Holm p=0.0814).", "No statistically detectable cannibalization; nominal CI and multiplicity-adjusted test reflect standard Holm correction.", "Keep total day+night tracking in future pilots.", "Non-significant daytime test does not prove zero cannibalization."),
        ("28-Day Forecast Signals Continued Fixed-Cost Gap", "2026-11-23 → 2026-12-20 Forecast", "Bottom-up delivered night-order forecast: 14,152 base orders (empirical P10–P90 sensitivity: 12,139–15,502) → projected -₹341,174 operating contribution under constant observed unit economics (₹1,030,400 fixed cost).", "Maintaining status quo extends losses; density/fee/cost levers are modeled in Decision Intelligence Studio.", "Review scenarios in Tab 2 & Tab 7 before finalizing CFO memo.", "56-day history; empirical bands are NOT calibrated 95% PIs."),
        ("Negative Operating Margin, Positive Variable Margin", "All 4 Cities (Night)", f"Variable contribution is +₹{float(nd.loc['Night','variable_contribution_inr']):,.0f} (+₹48.71/order), but ₹2,060,800 fixed night-store cost drives -₹{abs(night_op):,.0f} operating loss. Gurugram (-₹265,380) & Hyderabad (-₹263,896) drive 83.8%.", "Night delivery is a volume-density problem, not a negative-unit-margin problem.", "Review avoidable-cost & coverage data before any closure consideration.", "Avoidable costs & customer transfer unverified."),
        ("SLA Promised-Time Confounder (Observational)", "Night vs Day On-Time", "Night on-time % (80.31%) exceeds day (66.58%), while night median delivery time (13.0m) is slower than day (9.0m). Day beats night at ≤10m (66.6% vs 28.4%), ≤15m (96.8% vs 80.3%), and ≤20m (99.9% vs 98.8%).", "Consistent with a more generous 15m night promise vs 10m day promise (not proven as sole cause).", "Track common absolute delivery-speed thresholds alongside promised SLA %.", "Operational shift/rider availability logs absent."),
    ]
    for title, seg, obs, imp, nxt, lim in alerts:
        with st.expander(f"⚠️ {title} — *{seg}*"):
            st.write(f"- **Observed evidence:** {obs}")
            st.write(f"- **Business implication:** {imp}")
            st.write(f"- **Suggested investigation:** {nxt}")
            st.write(f"- **Limitation:** {lim}")
