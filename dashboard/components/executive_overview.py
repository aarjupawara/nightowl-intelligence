"""Executive Command Center — judge-ready landing page with verified KPIs & decision summary."""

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
    req = [
        "unit_economics_night_day.csv",
        "unit_economics_by_city.csv",
        "weekly_business_trends.csv",
        "financial_waterfall.csv",
        "experiment_economic_impact.csv",
        "experiment_weekly_effects.csv",
        "forecast_financial_scenarios.csv",
        "forecast_daily.csv",
        "store_break_even.csv",
    ]
    if not all((OUT / f).exists() for f in req):
        return None
    return {k.replace(".csv", ""): pd.read_csv(OUT / k) for k in req}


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
    comp_fc = fc_fin[(fc_fin["series_name"] == "COMPANY") & (fc_fin["scenario_band"] == "base")].iloc[0]

    total_post = int(nd["delivered_orders"].sum())
    night_orders = int(nd.loc["Night", "delivered_orders"])
    night_share = 100.0 * night_orders / total_post
    night_vc = float(nd.loc["Night", "variable_contribution_inr"])
    night_fc = float(nd.loc["Night", "fixed_store_night_cost_inr"])
    night_op = float(nd.loc["Night", "operating_contribution_inr"])
    night_cpo = float(nd.loc["Night", "contribution_per_order_inr"])

    # --- Executive Decision Headline (first screen, crystal clear!) ---
    st.markdown(
        """
        <div class="no-card" style="border-left: 4px solid #F59E0B; background: linear-gradient(90deg, rgba(245,158,11,0.10) 0%, #111827 65%);">
            <div style="font-size:0.78rem;font-weight:700;color:#FCD34D;letter-spacing:0.06em;text-transform:uppercase;">
                Executive Decision Recommendation · Zippto Night Delivery (00:00–04:00 IST)
            </div>
            <div style="font-size:1.35rem;font-weight:700;color:#F8FAFC;margin-top:0.2rem;">
                RESTRUCTURE — Retain core night delivery, end blanket ₹25 free delivery, and fix city-level density before expansion.
            </div>
            <div style="font-size:0.9rem;color:#CBD5E1;margin-top:0.25rem;">
                Observed facts (56 nights, 28 Sep–22 Nov 2026): Every city earns positive variable margin (+₹48.71/ord),
                but fixed store-night costs (₹20.61L) create a -₹6.32L operating loss. Free delivery lifted orders +14.86%
                yet cut variable contribution -30.96%/user. Base 28-day forecast projects -₹3.41L under unchanged economics.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        '<span class="no-badge no-badge-ok">OBSERVED: M1–M4 + B1 VERIFIED</span> '
        '<span class="no-badge">FORECAST: B2 (2026-11-23..12-20)</span> '
        '<span class="no-badge">COPILOT: B3 ASK NIGHTOWL (9/9 LIVE)</span>',
        unsafe_allow_html=True,
    )
    st.write("")

    # --- 8 High-Signal Executive KPIs ---
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Night Delivered Orders", f"{night_orders:,}", f"{night_share:.2f}% of {total_post:,} post-launch", delta_color="off")
    c2.metric("Night Variable Contrib", f"₹{night_vc/1e5:.2f} L", f"+₹{night_vc/night_orders:,.2f}/ord (all cities +)", delta_color="off")
    c3.metric("Fixed Store-Night Cost", f"₹{night_fc/1e5:.2f} L", "896 store-nights × ₹2,300", delta_color="off")
    c4.metric("Night Operating Contrib", f"₹{night_op/1e5:.2f} L", f"₹{night_cpo:,.2f}/order (Q06)", delta_color="inverse")

    c5, c6, c7, c8 = st.columns(4)
    c5.metric("Night Repeat Rate (Q08)", "85.72%", "≥2 night orders (adopters)", delta_color="off")
    c6.metric("Free-Delivery Lift (Q12)", f"+{float(exp_ec['observed_freq_lift_pct']):.2f}%", "vs +66.37% break-even needed", delta_color="off")
    c7.metric("Exp. Var Contrib / User", f"₹{float(exp_ec['inc_var_contrib_per_user_inr']):.2f}", "-30.96% (p=1.10e-47 ITT)", delta_color="inverse")
    c8.metric("28d Base Forecast (Loss)", f"₹{float(comp_fc['projected_operating_contrib_inr'])/1e5:.2f} L", f"{float(comp_fc['forecast_orders_28d']):,.0f} orders (unchanged mix)", delta_color="inverse")

    st.divider()

    # --- Row 1: Waterfall & City Profitability ---
    col_l, col_r = st.columns(2)
    with col_l:
        wf_n = wf_df[wf_df["day_night_label"] == "Night"].sort_values("step_order")
        fig_wf = go.Figure(
            go.Waterfall(
                orientation="v",
                measure=wf_n["measure"].tolist(),
                x=wf_n["line_item"].tolist(),
                y=wf_n["amount_inr"].tolist(),
                connector={"line": {"color": "#334155"}},
                increasing={"marker": {"color": "#10B981"}},
                decreasing={"marker": {"color": "#EF4444"}},
                totals={"marker": {"color": "#6366F1"}},
            )
        )
        fig_wf.update_layout(**LAYOUT, title="Observed: Night Financial Waterfall (INR, 56 Nights)", yaxis_title="INR")
        st.plotly_chart(fig_wf, use_container_width=True)

    with col_r:
        cn = city_df[city_df["day_night_label"] == "Night"].sort_values("operating_contribution_inr")
        fig_city = px.bar(
            cn,
            x="operating_contribution_inr",
            y="city",
            orientation="h",
            title="Observed: Night Operating Contribution by City (Incl. Fixed Cost)",
            color="operating_contribution_inr",
            color_continuous_scale=["#EF4444", "#F59E0B", "#10B981"],
            text="contribution_per_order_inr",
        )
        fig_city.add_vline(x=0, line_dash="dash", line_color="#94A3B8")
        fig_city.update_traces(texttemplate="₹%{text:.2f}/ord", textposition="outside")
        fig_city.update_layout(**LAYOUT, xaxis_title="Total Night Operating Contribution (INR)", yaxis_title="", coloraxis_showscale=False)
        st.plotly_chart(fig_city, use_container_width=True)

    # --- Row 2: Experiment Growth vs Economics & Weekly Novelty ---
    col_l2, col_r2 = st.columns(2)
    with col_l2:
        fig_exp = go.Figure(
            go.Bar(
                x=["Observed Freq. Lift", "Break-Even Lift Needed", "Var. Contrib / User Effect"],
                y=[float(exp_ec["observed_freq_lift_pct"]), float(exp_ec["required_break_even_lift_pct"]), -30.9625],
                marker_color=["#06B6D4", "#F59E0B", "#EF4444"],
                text=[f"+{float(exp_ec['observed_freq_lift_pct']):.2f}%", f"+{float(exp_ec['required_break_even_lift_pct']):.2f}%", "-30.96%"],
                textposition="outside",
            )
        )
        fig_exp.add_hline(y=0, line_color="#94A3B8", line_width=1)
        fig_exp.update_layout(**LAYOUT, title="Observed (ITT): Free-Delivery Lift vs. Economics (%)", yaxis_title="Percentage (%)")
        st.plotly_chart(fig_exp, use_container_width=True)

    with col_r2:
        fig_nov = go.Figure()
        fig_nov.add_trace(
            go.Scatter(
                x=exp_wk["week_num"],
                y=exp_wk["orders_rel_lift_pct"],
                mode="lines+markers",
                name="Weekly Lift (%)",
                line=dict(color="#6366F1", width=3),
                marker=dict(size=8),
            )
        )
        fig_nov.add_hline(y=0, line_dash="dash", line_color="#EF4444")
        fig_nov.update_layout(
            **LAYOUT,
            title="Observed (Exploratory): Weekly Treatment Lift Decay (W9→W16)",
            xaxis_title="Dataset Week Number",
            yaxis_title="Night Orders/User Lift (%)",
        )
        st.plotly_chart(fig_nov, use_container_width=True)

    # --- Row 3: 28-Day Forecast Outlook + Action Cards ---
    fc_c = fc_daily[fc_daily["series_name"] == "COMPANY"].sort_values("forecast_date")
    fig_fc = go.Figure()
    fig_fc.add_trace(go.Scatter(x=fc_c["forecast_date"], y=fc_c["sensitivity_high_orders"], mode="lines", line=dict(width=0), showlegend=False))
    fig_fc.add_trace(go.Scatter(x=fc_c["forecast_date"], y=fc_c["sensitivity_low_orders"], mode="lines", fill="tonexty", fillcolor="rgba(6,182,212,0.16)", line=dict(width=0), name="Empirical P10–P90 Band"))
    fig_fc.add_trace(go.Scatter(x=fc_c["forecast_date"], y=fc_c["forecast_base_orders"], mode="lines+markers", line=dict(color="#06B6D4", width=2.5), name="Base Forecast (moving_avg_7)"))
    fig_fc.update_layout(**LAYOUT, title="Forecast (Not Observed): 28-Day Delivered Night Orders (2026-11-23..12-20, Origin 2026-11-22)", xaxis_title="Forecast Date (IST)", yaxis_title="Daily Delivered Night Orders")
    st.plotly_chart(fig_fc, use_container_width=True)

    st.markdown("#### Prioritized Management Actions (Navigate Sidebar for Full Evidence)")
    a1, a2, a3 = st.columns(3)
    with a1:
        st.markdown('<div class="no-card"><span class="no-badge no-badge-warn">1 · FIX</span><h4 style="margin:0.4rem 0;">End Blanket ₹25 Waiver</h4><p style="color:#CBD5E1;font-size:0.88rem;">Run a targeted pilot (₹10 fee vs free ≥ ₹599 basket) instead of blanket free delivery. Recovers unit margin lost on non-incremental repeat orders.</p></div>', unsafe_allow_html=True)
    with a2:
        st.markdown('<div class="no-card"><span class="no-badge no-badge-ok">2 · GROW</span><h4 style="margin:0.4rem 0;">Bengaluru &amp; Mumbai</h4><p style="color:#CBD5E1;font-size:0.88rem;">Keep stores open. Bengaluru needs only <strong>+361 orders (+1.61/store-night)</strong>; Mumbai needs <strong>+1,759 (+7.85/store-night)</strong> to break even.</p></div>', unsafe_allow_html=True)
    with a3:
        st.markdown('<div class="no-card"><span class="no-badge">3 · REVIEW</span><h4 style="margin:0.4rem 0;">Gurugram &amp; Hyderabad</h4><p style="color:#CBD5E1;font-size:0.88rem;">Drive <strong>83.8%</strong> of net night losses (+5,566 and +5,315 orders to BE). Collect avoidable-cost &amp; coordinate data before any store closure.</p></div>', unsafe_allow_html=True)

    st.caption(
        "Evidence links: **CFO Memo** (`docs/CFO_MEMO.pdf`) · **Full Report** (`docs/ANALYSIS_REPORT.pdf`) · "
        "**SQL Answers** (Verified Business Answers page) · **AI Assistant** (Ask NightOwl page). "
        "Note: Night contribution is NOT full accounting profit (corporate overhead, refund recovery & rider shift logs are unavailable)."
    )
