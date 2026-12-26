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
    be_df = pd.read_csv(OUT / "break_even_summary.csv").set_index("scope")
    fc_daily = pd.read_csv(OUT / "forecast_daily.csv")
    fc_fin = pd.read_csv(OUT / "forecast_financial_scenarios.csv")
    ret = pd.read_csv(OUT / "customer_retention.csv")
    rec_json = json.loads((OUT / "cleaning_reconciliation.json").read_text(encoding="utf-8"))
    rec_dq = rec_json["row_reconciliation"]
    recon_total = len(rec_json["assertions"])
    recon_passed = sum(1 for a in rec_json["assertions"] if a.get("passed"))
    refund_linked = int(json.loads((OUT / "refund_reconciliation.json").read_text(encoding="utf-8"))["linked_to_delivered"])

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
        st.markdown(
            f"""
            <div class="no-insight-box no-insight-pos">
                <strong>What was corrected?</strong> All {rec_dq['raw_utc_rows_q11']:,} timestamps recorded in UTC were converted to Indian Standard Time (IST), ensuring that orders were correctly classified into daytime and nighttime deliveries. All {refund_linked:,} valid, deduplicated refund records were successfully matched with their original orders.<br/>
                <strong>Why does this matter?</strong> Correct delivery times help us accurately understand nighttime demand, while correct refund matching ensures that revenue and profitability are not overstated. The cleaned data passed all {recon_passed} of {recon_total} reconciliation checks, and {rec_dq['quarantined_total']} records required quarantine under the implemented validation rules.<br/>
                <strong>Business takeaway:</strong> The subsequent analysis is based on consistently cleaned and validated data, providing a reliable foundation for evaluating the Night Owl business.
            </div>
            """,
            unsafe_allow_html=True,
        )
    elif idx == 2:
        night_cpo = float(nd.loc["Night", "contribution_per_order_inr"])
        day_cpo = float(nd.loc["Day", "contribution_per_order_inr"])
        night_op = float(nd.loc["Night", "operating_contribution_inr"])
        st.markdown("## 3. Why Night Delivery Is Losing Money")
        st.markdown(f"<div class='no-answer-big'>−₹{abs(night_op)/1e5:.2f} L operating loss (−₹{abs(night_cpo):.2f}/order)</div>", unsafe_allow_html=True)
        wn = wf_df[wf_df["day_night_label"] == "Night"].sort_values("step_order").reset_index(drop=True)
        nr_idx = int(wn[wn["line_item"].str.contains("Net Revenue", case=False, na=False)].index[0])
        wn = wn.iloc[nr_idx:].copy()
        wf_measures = wn["measure"].tolist()
        wf_measures[0] = "absolute"
        fig = go.Figure(go.Waterfall(orientation="v", measure=wf_measures, x=wn["line_item"].str.replace("Official Net Revenue", "Net Revenue").tolist(), y=wn["amount_inr"].tolist(), text=[f"₹{v/1e5:+.2f}L" for v in wn["amount_inr"]], textposition="outside", cliponaxis=False, increasing={"marker": {"color": MINT}}, decreasing={"marker": {"color": ROSE}}, totals={"marker": {"color": LAVENDER}}))
        style_figure(fig, yaxis_title="INR", height=340, showlegend=False)
        fig.update_yaxes(range=[-1200000, 4100000])
        st.plotly_chart(fig, width="stretch")
        wf_vals = wn.set_index("line_item")["amount_inr"]
        net_rev = float(wf_vals["Official Net Revenue"])
        rider_cost = abs(float(wf_vals["Less: Rider Cost"]))
        pack_cost = abs(float(wf_vals["Less: Packaging (₹7)"]))
        var_contrib = float(wf_vals["Variable Contribution"])
        fixed_cost = abs(float(wf_vals["Less: Store-Night Fixed"]))
        st.markdown(
            f"""
            <div class="no-insight-box no-insight-warn">
                <strong>What this graph shows:</strong> This step-by-step bridge starts with nighttime net revenue (<b>₹{net_rev/1e5:.2f} lakh</b>) and deducts delivery and store costs to show the final operating contribution (not full company-wide net profit, which excludes corporate overhead and refund recovery splits).<br/>
                <strong>Why does the graph move downward?</strong> Rider payments (<b>₹{rider_cost/1e5:.2f} lakh</b>) and packaging (<b>₹{pack_cost/1e5:.2f} lakh</b>) leave <b>+₹{var_contrib/1e5:.2f} lakh</b> before fixed costs (<b>+₹{float(nd.loc['Night','variable_contribution_inr'])/int(nd.loc['Night','delivered_orders']):.2f}/order</b>). However, keeping 16 night-enabled stores open costs <b>₹{fixed_cost/1e5:.2f} lakh</b> (896 store-nights × ₹2,300), pushing the total down to <b>−₹{abs(night_op)/1e5:.2f} lakh</b>.<br/>
                <strong>What positive and negative amounts mean:</strong> A positive contribution means revenue exceeds the included costs. A negative contribution means revenue falls short — Zippto loses about <b>₹{abs(night_cpo):.2f} per nighttime order</b> on average, compared with daytime earning about <b>+₹{day_cpo:.2f} per order</b>.<br/>
                <strong>Business takeaway:</strong> Simply adding orders will not fix losses unless each order generates enough contribution and orders are spread efficiently across operating stores.
            </div>
            """,
            unsafe_allow_html=True,
        )
    elif idx == 3:
        st.markdown("## 4. Whether Free Delivery Is Effective (ITT · 42k Users)")
        st.markdown(f"<div class='no-answer-big'>+{float(exp_ec['observed_freq_lift_pct']):.2f}% lift vs. +{float(exp_ec['required_break_even_lift_pct']):.2f}% break-even needed</div>", unsafe_allow_html=True)
        fig = go.Figure(go.Scatter(x=exp_wk["week_num"], y=exp_wk["orders_rel_lift_pct"], mode="lines+markers", line=dict(color="#6250A5", width=3)))
        fig.add_hline(y=0, line_dash="dash", line_color="#A63E45")
        style_figure(fig, title="Weekly Treatment Lift Decay (W9 → W16)", xaxis_title="Week", yaxis_title="Lift (%)", height=310, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
        w_start = exp_wk.iloc[0]
        w_end = exp_wk.iloc[-1]
        w_hi = exp_wk.loc[exp_wk["orders_rel_lift_pct"].idxmax()]
        w_lo = exp_wk.loc[exp_wk["orders_rel_lift_pct"].idxmin()]
        lift_drop_pp = float(w_end["orders_rel_lift_pct"]) - float(w_start["orders_rel_lift_pct"])
        st.markdown(
            f"""
            <div class="no-insight-box no-insight-neg">
                <strong>What this graph shows:</strong> The weekly percentage difference in night orders per assigned customer between those offered free delivery and those not offered it (the control group), tracked across Weeks 9–16.<br/>
                <strong>Why does the line move downward?</strong> The extra order lift started highest in <b>Week {int(w_hi['week_num'])} ({float(w_hi['orders_rel_lift_pct']):+.2f}%)</b> and ended lowest in <b>Week {int(w_lo['week_num'])} ({float(w_lo['orders_rel_lift_pct']):+.2f}%)</b> — a decline of <b>{abs(lift_drop_pp):.2f} percentage points</b>.<br/>
                <strong>Key financial evidence:</strong> Across all 8 weeks, free delivery lifted orders <b>+{float(exp_ec['observed_freq_lift_pct']):.2f}%</b>, far short of the <b>+{float(exp_ec['required_break_even_lift_pct']):.2f}%</b> needed to break even. Average variable contribution per assigned customer fell <b>₹{abs(float(exp_ec['inc_var_contrib_per_user_inr'])):.2f}</b> (−30.96%) because waived ₹25 fees reduced revenue per order.<br/>
                <strong>What is known vs. uncertain:</strong> The fading trend is <em>consistent with</em> early novelty wearing off, but the dataset does not prove the exact cause. Shared riders and stores also mean spillover effects cannot be ruled out. <strong>Business takeaway:</strong> Higher order volume did not improve profitability — end the blanket ₹25 waiver and run a targeted pilot.
            </div>
            """,
            unsafe_allow_html=True,
        )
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
        st.markdown("#### Night Delivery Operating Contribution by City")
        fig = px.bar(cn, x="operating_contribution_inr", y="city", orientation="h", color="city", color_discrete_map=CITY_COLORS, text="contribution_per_order_inr")
        fig.update_traces(texttemplate="₹%{text:.2f}/ord", textposition="outside", cliponaxis=False)
        fig.add_vline(x=0, line_dash="dash", line_color="#64748B")
        style_figure(fig, xaxis_title="Operating Contrib (INR)", height=320, showlegend=False)
        fig.update_xaxes(range=[-390000, 35000])
        st.plotly_chart(fig, width="stretch")
        cm = cn.set_index("city")
        st.markdown(
            f"""
            <div class="no-insight-box no-insight-warn">
                <strong>What this graph shows:</strong> Total nighttime operating contribution (in INR) and average contribution per order across all four cities after deducting ₹5.15 lakh of fixed store-night costs per city (4 stores × 56 nights × ₹2,300).<br/>
                <strong>Key finding:</strong> Every city is negative today, led by <b>Gurugram (−₹{abs(float(cm.loc['Gurugram','operating_contribution_inr']))/1e5:.2f} L; ₹{float(cm.loc['Gurugram','contribution_per_order_inr']):.2f}/ord)</b> and <b>Hyderabad (−₹{abs(float(cm.loc['Hyderabad','operating_contribution_inr']))/1e5:.2f} L; ₹{float(cm.loc['Hyderabad','contribution_per_order_inr']):.2f}/ord)</b>. Together they drive <b>83.8%</b> of net night losses. <b>Bengaluru</b> is closest to break-even (<b>−₹{abs(float(cm.loc['Bengaluru','operating_contribution_inr'])):,.0f}; ₹{float(cm.loc['Bengaluru','contribution_per_order_inr']):.2f}/ord</b>), followed by <b>Mumbai (−₹{abs(float(cm.loc['Mumbai','operating_contribution_inr'])):,.0f}; ₹{float(cm.loc['Mumbai','contribution_per_order_inr']):.2f}/ord)</b>.<br/>
                <strong>What the negative amount means:</strong> A negative operating contribution means the revenue earned after delivery costs does not yet cover the cost of keeping that city's 4 night stores open.<br/>
                <strong>Business implication:</strong> Under unchanged cost assumptions, <b>Bengaluru</b> needs only <b>+{int(be_df.loc['Bengaluru','additional_orders_needed']):,} orders (+{float(be_df.loc['Bengaluru','required_volume_increase_pct']):.2f}%)</b> and <b>Mumbai +{int(be_df.loc['Mumbai','additional_orders_needed']):,} (+{float(be_df.loc['Mumbai','required_volume_increase_pct']):.2f}%)</b> to break even — whereas <b>Hyderabad (+{int(be_df.loc['Hyderabad','additional_orders_needed']):,}, +{float(be_df.loc['Hyderabad','required_volume_increase_pct']):.2f}%)</b> and <b>Gurugram (+{int(be_df.loc['Gurugram','additional_orders_needed']):,}, +{float(be_df.loc['Gurugram','required_volume_increase_pct']):.2f}%)</b> require more than doubling volume or cutting avoidable fixed costs.
            </div>
            """,
            unsafe_allow_html=True,
        )
    elif idx == 6:
        fc_c_fin = fc_fin[fc_fin["series_name"] == "COMPANY"].set_index("scenario_band")
        b_ord = float(fc_c_fin.loc["base", "forecast_orders_28d"])
        b_loss = abs(float(fc_c_fin.loc["base", "projected_operating_contrib_inr"]))
        lo_ord = float(fc_c_fin.loc["low", "forecast_orders_28d"])
        lo_loss = abs(float(fc_c_fin.loc["low", "projected_operating_contrib_inr"]))
        hi_ord = float(fc_c_fin.loc["high", "forecast_orders_28d"])
        hi_loss = abs(float(fc_c_fin.loc["high", "projected_operating_contrib_inr"]))
        f_cost = float(fc_c_fin.loc["base", "fixed_store_night_cost_28d_inr"])
        st.markdown("## 7. What the 4-Week Forecast Suggests")
        st.markdown(f"<div class='no-answer-big'>{b_ord:,.0f} base orders → −₹{b_loss/1e5:.2f} L loss</div>", unsafe_allow_html=True)
        fc_c = fc_daily[fc_daily["series_name"] == "COMPANY"].sort_values("forecast_date")
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=fc_c["forecast_date"], y=fc_c["sensitivity_high_orders"], mode="lines", line=dict(width=0), showlegend=False))
        fig.add_trace(go.Scatter(x=fc_c["forecast_date"], y=fc_c["sensitivity_low_orders"], mode="lines", fill="tonexty", fillcolor="rgba(167,199,237,0.32)", line=dict(width=0), name="P10–P90 sensitivity"))
        fig.add_trace(go.Scatter(x=fc_c["forecast_date"], y=fc_c["forecast_base_orders"], mode="lines+markers", line=dict(color="#6250A5", width=2.5), name="Base forecast"))
        style_figure(fig, xaxis_title="Forecast Date (Historical Origin: 22 Nov 2026)", yaxis_title="Daily Orders", height=310)
        st.plotly_chart(fig, use_container_width=True)
        st.markdown(
            f"""
            <div class="no-insight-box no-insight-info">
                <strong>What this graph shows:</strong> A 28-day forward projection (<b>23 Nov – 20 Dec 2026</b>) built from the 56-day post-launch history ending <b>22 Nov 2026</b> — this is a historical-origin planning forecast, not a live feed.<br/>
                <strong>Expected direction & numbers:</strong> Using a simple 7-day average per city (14-day backtest error WAPE: <b>3.96%</b>), demand stays steady around <b>{b_ord:,.0f} delivered night orders</b>. If revenue and costs per order remain unchanged (with <b>₹{f_cost/1e5:.2f} lakh</b> in fixed store costs), the projected 4-week operating loss is <b>−₹{b_loss/1e5:.2f} lakh</b>.<br/>
                <strong>What the shaded range means:</strong> Based on past forecast errors, demand could range from roughly <b>{lo_ord:,.0f} orders (−₹{lo_loss/1e5:.2f} lakh)</b> to <b>{hi_ord:,.0f} orders (−₹{hi_loss/1e5:.2f} lakh)</b>. These sensitivity bands show plausible variation — they are <em>not</em> guaranteed outcomes or calibrated 95% intervals (annual/festival seasonality cannot be learned from 56 days).<br/>
                <strong>How management can use it:</strong> Plan rider shifts, store staffing, and inventory around expected order volumes, and update plans promptly if actual orders shift away from the forecast.
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        a_ret = ret[ret["slice_type"] == "ALL"].iloc[0]
        st.markdown("## 8. What Management Should Do")
        st.markdown("<div class='no-answer-big'>RESTRUCTURE — Improve Before Expanding</div>", unsafe_allow_html=True)
        st.markdown(
            f"""
            <div class="no-insight-box no-insight-pos">
                <strong>1. Improve Night Owl before expanding it:</strong> Customer demand is real, but the current operating model loses <b>−₹{abs(float(nd.loc['Night','operating_contribution_inr']))/1e5:.2f} lakh</b> after fixed store-night costs. Optimize existing markets before opening new ones.<br/><br/>
                <strong>2. Focus on cities closest to break-even:</strong> Prioritize <b>Bengaluru</b> (<b>+{int(be_df.loc['Bengaluru','additional_orders_needed']):,} orders / +{float(be_df.loc['Bengaluru','required_volume_increase_pct']):.2f}%</b>) and <b>Mumbai</b> (<b>+{int(be_df.loc['Mumbai','additional_orders_needed']):,} / +{float(be_df.loc['Mumbai','required_volume_increase_pct']):.2f}%</b>). Review store coverage, demand, and avoidable fixed costs in <b>Hyderabad</b> (<b>+{int(be_df.loc['Hyderabad','additional_orders_needed']):,} / +{float(be_df.loc['Hyderabad','required_volume_increase_pct']):.2f}%</b>) and <b>Gurugram</b> (<b>+{int(be_df.loc['Gurugram','additional_orders_needed']):,} / +{float(be_df.loc['Gurugram','required_volume_increase_pct']):.2f}%</b>) before further investment.<br/><br/>
                <strong>3. Make nighttime operations more efficient:</strong> Spread fixed store costs across more orders by reviewing how many stores need to stay open overnight and how orders distribute across stores. Protect customer access and delivery quality before any store-coverage change (lease avoidability and travel distances are not yet available in the data).<br/><br/>
                <strong>4. Use promotions carefully:</strong> Free delivery grew orders <b>+{float(exp_ec['observed_freq_lift_pct']):.2f}%</b> but cut variable contribution <b>−₹{abs(float(exp_ec['inc_var_contrib_per_user_inr'])):.2f}/customer (−30.96%)</b> and faded from Week 9 to Week 16. Evaluate future offers on profitability contribution — end blanket ₹25 waivers and test minimum-basket or partial-fee pilots.<br/><br/>
                <strong>5. Improve nighttime delivery reliability:</strong> Track day and night speed using equal delivery-time thresholds (not only promised targets: 15 min night vs. 10 min day) alongside refund patterns (<b>{float(nd.loc['Night','refund_rate_pct']):.2f}%</b> night vs. <b>{float(nd.loc['Day','refund_rate_pct']):.2f}%</b> day). Direct rider waiting-time and shift logs are unavailable, so treat rider availability as an area to measure rather than a proven cause.<br/><br/>
                <strong>6. Retain customers instead of relying only on discounts:</strong> With an <b>{float(a_ret['official_repeat_rate_pct']):.2f}%</b> repeat rate (<b>{float(a_ret['retention_28d_pct']):.2f}%</b> within 28 complete days), focus on reliable service, basket bundles, and targeted engagement instead of blanket discounts.<br/><br/>
                <strong>7. Use forecasts to plan operations:</strong> Use the 4-week forecast to guide rider scheduling, staffing, inventory, and cost control — update plans as actual demand arrives rather than treating forecasts as guaranteed outcomes.<br/><br/>
                <strong>Final Management Recommendation — Improve before expanding:</strong> Night Owl should be restructured through better store utilization, financially sustainable promotions, and reliable delivery operations. Prioritize markets closest to break-even, monitor results regularly, and expand only when evidence supports sustainable profitability.
            </div>
            """,
            unsafe_allow_html=True,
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
