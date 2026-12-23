"""Decision Intelligence Studio — 8th live page with 7 interactive strategic tabs."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.decision_engine.simulator import ScenarioInputs, run_scenario
from src.decision_engine.strategy import compute_illustrative_rider_capacity, simulate_store_closure

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT = REPO_ROOT / "outputs"

LAYOUT = dict(
    template="plotly_dark",
    paper_bgcolor="#0B1120",
    plot_bgcolor="#111827",
    font=dict(color="#F8FAFC", family="sans-serif"),
    margin=dict(l=48, r=25, t=48, b=45),
)


@st.cache_data(show_spinner=False)
def _load_p5() -> dict | None:
    req = [
        "forecast_daily.csv",
        "forecast_weekly.csv",
        "forecast_model_comparison.csv",
        "forecast_metadata.json",
        "forecast_financial_scenarios.csv",
        "break_even_summary.csv",
        "scenario_baselines.csv",
        "scenario_comparison.csv",
        "fee_strategy_analysis.csv",
        "store_network_scenarios.csv",
        "sensitivity_analysis.csv",
        "strategic_recommendations.json",
    ]
    if not all((OUT / f).exists() for f in req):
        return None
    return {
        "fc_daily": pd.read_csv(OUT / "forecast_daily.csv"),
        "fc_weekly": pd.read_csv(OUT / "forecast_weekly.csv"),
        "fc_comp": pd.read_csv(OUT / "forecast_model_comparison.csv"),
        "fc_meta": json.loads((OUT / "forecast_metadata.json").read_text(encoding="utf-8")),
        "fc_fin": pd.read_csv(OUT / "forecast_financial_scenarios.csv"),
        "be": pd.read_csv(OUT / "break_even_summary.csv"),
        "baselines": pd.read_csv(OUT / "scenario_baselines.csv"),
        "scenarios": pd.read_csv(OUT / "scenario_comparison.csv"),
        "fee": pd.read_csv(OUT / "fee_strategy_analysis.csv"),
        "sn": pd.read_csv(OUT / "store_network_scenarios.csv"),
        "sens": pd.read_csv(OUT / "sensitivity_analysis.csv"),
        "recs": json.loads((OUT / "strategic_recommendations.json").read_text(encoding="utf-8")),
    }


def render_decision_studio() -> None:
    d = _load_p5()
    if d is None:
        st.warning("Phase 5 outputs missing. Run `python scripts/run_phase5_analytics.py`.")
        return

    meta = d["fc_meta"]
    st.markdown(
        f'<span class="no-badge no-badge-ok">FORECAST: {meta["forecast_start"]} → {meta["forecast_end"]}</span> '
        '<span class="no-badge">28-DAY COHERENT BOTTOM-UP</span> '
        '<span class="no-badge no-badge-warn">MODELLED SCENARIOS ≠ REALIZED SAVINGS</span>',
        unsafe_allow_html=True,
    )
    st.write("")

    tabs = st.tabs([
        "1. Demand Forecast",
        "2. Profitability Simulator",
        "3. Break-Even",
        "4. Fee & Promo Strategy",
        "5. Store Network",
        "6. Capacity Planning",
        "7. Recommendations",
    ])

    # Tab 1: Demand Forecast
    with tabs[0]:
        sel_s = st.selectbox("Select Series", ["COMPANY", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"], index=0)
        fc_s = d["fc_daily"][d["fc_daily"]["series_name"] == sel_s].sort_values("forecast_date")
        fin_s = d["fc_fin"][(d["fc_fin"]["series_name"] == sel_s) & (d["fc_fin"]["scenario_band"] == "base")].iloc[0]

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("28-Day Forecast Orders", f"{fin_s['forecast_orders_28d']:,.0f}", f"Model: {fc_s['model_name'].iloc[0]}", delta_color="off")
        c2.metric("Projected GMV (Const. AOV)", f"₹{fin_s['projected_gmv_inr']:,.0f}")
        c3.metric("28-Day Fixed Store Cost", f"₹{fin_s['fixed_store_night_cost_28d_inr']:,.0f}")
        c4.metric("Projected Operating Contrib", f"₹{fin_s['projected_operating_contrib_inr']:,.0f}", delta_color="normal" if fin_s["projected_operating_contrib_inr"] >= 0 else "inverse")

        fig_fc = go.Figure()
        fig_fc.add_trace(go.Scatter(x=fc_s["forecast_date"], y=fc_s["sensitivity_high_orders"], mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
        fig_fc.add_trace(go.Scatter(x=fc_s["forecast_date"], y=fc_s["sensitivity_low_orders"], mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(99, 102, 241, 0.25)", name="Empirical P10–P90 Sensitivity Band"))
        fig_fc.add_trace(go.Scatter(x=fc_s["forecast_date"], y=fc_s["forecast_base_orders"], mode="lines+markers", line=dict(color="#06B6D4", width=3), name="Base Delivered Forecast"))
        fig_fc.update_layout(**LAYOUT, title=f"28-Day Delivered Night-Order Forecast — {sel_s} (Origin: {meta['forecast_origin']})", xaxis_title="Historical Forecast Date", yaxis_title="Delivered Night Orders")
        st.plotly_chart(fig_fc, use_container_width=True)
        st.caption("Bands reflect empirical P10/P90 rolling-origin error sensitivity (NOT calibrated 95% prediction intervals). History is 56 days; annual seasonality cannot be learned.")

        st.markdown("##### Rolling-Origin Backtest Model Comparison")
        comp_s = d["fc_comp"][(d["fc_comp"]["series_name"] == sel_s)].sort_values(["horizon_days", "mean_wape_pct"])
        st.dataframe(comp_s, use_container_width=True, hide_index=True)

    # Tab 2: Profitability Simulator & Sensitivity Tornado
    with tabs[1]:
        st.caption("Official historical metrics remain locked. Controls below test hypothetical scenarios around the verified 56-night baseline.")
        b_scope = st.selectbox("Baseline Scope", d["baselines"]["scope"].tolist(), index=0, key="sim_scope")
        brow = d["baselines"][d["baselines"]["scope"] == b_scope].iloc[0]

        sc1, sc2, sc3, sc4 = st.columns(4)
        vol_pct = sc1.slider("Order Volume Δ (%)", -40.0, 100.0, 0.0, 1.0, key="sim_vol")
        aov_d = sc2.slider("AOV Δ (₹)", -100.0, 200.0, 0.0, 5.0, key="sim_aov")
        fee_d = sc3.slider("Avg Delivery Fee Δ (₹)", -float(brow["avg_delivery_fee_inr"]), 25.0, 0.0, 1.0, key="sim_fee")
        disc_d = sc4.slider("Avg Discount Δ (₹)", -float(brow["avg_discount_inr"]), 30.0, 0.0, 1.0, key="sim_disc")

        sc5, sc6, sc7, sc8 = st.columns(4)
        rider_d = sc5.slider("Rider Cost Δ (₹/ord)", -20.0, 20.0, 0.0, 1.0, key="sim_rider")
        st_cnt = sc6.slider("Night-Enabled Stores", 0, int(brow["stores"]), int(brow["stores"]), 1, key="sim_stores")
        fix_d = sc7.slider("Fixed Cost / Store-Night (₹)", 1000, 3500, 2300, 100, key="sim_fix")
        ref_loss = sc8.slider("Refund Loss Fraction (Sens.)", 0.0, 1.0, 0.0, 0.05, key="sim_ref")

        params = ScenarioInputs(
            baseline_orders=float(brow["orders"]),
            baseline_aov_inr=float(brow["aov_inr"]),
            baseline_discount_inr=float(brow["avg_discount_inr"]),
            baseline_delivery_fee_inr=float(brow["avg_delivery_fee_inr"]),
            baseline_rider_cost_inr=float(brow["rider_cost_inr"]),
            baseline_packaging_cost_inr=7.0,
            baseline_goods_margin_rate=0.22,
            baseline_stores=int(brow["stores"]),
            baseline_nights=int(brow["nights"]),
            baseline_fixed_per_store_night_inr=2300.0,
            baseline_refunded_gmv_inr=float(brow["refunded_gmv_inr"]),
            volume_change_pct=vol_pct,
            aov_change_inr=aov_d,
            delivery_fee_change_inr=fee_d,
            discount_change_inr=disc_d,
            rider_cost_change_inr=rider_d,
            store_count=st_cnt,
            fixed_per_store_night_inr=float(fix_d),
            refund_economic_loss_fraction=ref_loss,
        )
        out = run_scenario(params)
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Baseline Operating Contrib", f"₹{out['baseline']['operating_contribution_inr']:,.0f}")
        k2.metric("Scenario Operating Contrib", f"₹{out['scenario']['operating_contribution_inr']:,.0f}", f"Δ ₹{out['delta']['operating_contribution_delta_inr']:+,.0f}")
        k3.metric("Scenario Contrib / Order", f"₹{out['scenario']['contrib_per_order_inr']:,.2f}" if out["scenario"]["contrib_per_order_inr"] is not None else "N/A")
        k4.metric("Refund-Adj. Sensitivity", f"₹{out['scenario']['refund_adjusted_operating_inr']:,.0f}", f"{ref_loss*100:.0f}% refund loss", delta_color="off")

        st.markdown("##### One-Way Sensitivity Tornado (Company 56-Night Baseline)")
        sens = d["sens"].sort_values("swing_inr", ascending=True)
        fig_t = go.Figure()
        fig_t.add_trace(go.Bar(y=sens["lever"], x=sens["low_delta_inr"], name="Low Case Δ", orientation="h", marker_color="#EF4444"))
        fig_t.add_trace(go.Bar(y=sens["lever"], x=sens["high_delta_inr"], name="High Case Δ", orientation="h", marker_color="#10B981"))
        fig_t.update_layout(**LAYOUT, barmode="overlay", title="Sensitivity Tornado: Δ Operating Contribution (INR)", xaxis_title="Change vs Baseline (INR)")
        st.plotly_chart(fig_t, use_container_width=True)

        st.markdown("##### Pre-Built Policy Comparison Table")
        st.dataframe(d["scenarios"], use_container_width=True, hide_index=True)

    # Tab 3: Break-Even Intelligence
    with tabs[2]:
        st.dataframe(d["be"], use_container_width=True, hide_index=True)
        fig_be = px.bar(
            d["be"][d["be"]["scope"] != "COMPANY"],
            x="scope", y="required_volume_increase_pct", color="scope",
            title="Required Order Volume Increase (%) to Break Even by City",
            text="required_volume_increase_pct",
        )
        fig_be.update_traces(texttemplate="+%{text:.1f}%", textposition="outside")
        fig_be.update_layout(**LAYOUT, showlegend=False, xaxis_title="City", yaxis_title="Required Volume Lift (%)")
        st.plotly_chart(fig_be, use_container_width=True)

    # Tab 4: Fee & Promo Strategy
    with tabs[3]:
        st.dataframe(d["fee"], use_container_width=True, hide_index=True)
        st.info(
            "Policies labeled `illustrative_assumption_not_causal` reflect user-defined assumptions — the randomized experiment "
            "tested only `free_delivery` (₹0) vs `control` (₹25), so intermediate fee elasticities are NOT interpolated causally."
        )

    # Tab 5: Store Network Scenarios
    with tabs[4]:
        st.dataframe(d["sn"], use_container_width=True, hide_index=True)
        st.warning("Closure feasibility is **UNVERIFIED** without customer lat/long, travel-time matrices, and avoidable lease/shift cost data.")

        with st.expander("Interactive Single-Store Closure Simulator"):
            avoid_f = st.slider("Avoidable Fixed-Cost Fraction", 0.0, 1.0, 0.80, 0.05)
            trans_f = st.slider("Demand Transferred to Nearby Stores", 0.0, 1.0, 0.40, 0.05)
            extra_r = st.slider("Extra Rider Cost / Transferred Order (₹)", 0.0, 25.0, 8.0, 1.0)
            sim = simulate_store_closure(128800.0, 1265.0, 49.0, avoid_f, trans_f, extra_r)
            st.json(sim)

    # Tab 6: Illustrative Capacity Planning
    with tabs[5]:
        c_ord = st.slider("Expected Hourly Orders (Single City/Store Cluster)", 10, 500, 120, 10)
        c_rid = st.slider("Assumed Available Riders", 1, 150, 45, 1)
        c_cyc = st.slider("Assumed Full Service Cycle (min — NOT customer delivery min)", 15, 60, 25, 1)
        c_utl = st.slider("Target Utilization", 0.50, 0.95, 0.80, 0.05)
        st.json(compute_illustrative_rider_capacity(c_ord, c_rid, c_cyc, c_utl))

    # Tab 7: Strategic Recommendations
    with tabs[6]:
        for r in d["recs"]:
            with st.expander(f"[{r['classification']}] {r['rec_id']} — {r['scope']}"):
                st.write(f"**Action:** {r['recommended_action']}")
                st.write(f"**Evidence:** {r['supporting_evidence']}")
                st.write(f"**Proposed Pilot:** {r['proposed_pilot']}")
                st.write(f"**Success Metrics:** {r['success_metrics']}")
                st.write(f"**Stop / Rollback:** {r['stop_rollback_criteria']}")
                st.write(f"**Required Data:** {r['required_data']}")
                st.caption("Human review required before execution.")
        st.download_button(
            "Download Strategic Recommendations (JSON)",
            data=json.dumps(d["recs"], indent=2).encode("utf-8"),
            file_name="nightowl_strategic_recommendations.json",
            mime="application/json",
        )
