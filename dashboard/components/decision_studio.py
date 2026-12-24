"""Decision Studio redesign — two-column SaaS scenario workspace & preset strategies (Task O)."""

from __future__ import annotations

import json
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
from dashboard.styles.design_tokens import CITY_COLORS, LAVENDER, MINT, ROSE, SKY
from src.decision_engine.simulator import ScenarioInputs, run_scenario
from src.decision_engine.strategy import compute_illustrative_rider_capacity, simulate_store_closure

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT = REPO_ROOT / "outputs"


@st.cache_data(show_spinner=False)
def _load_p5() -> dict | None:
    req = [
        "forecast_daily.csv", "forecast_model_comparison.csv", "forecast_metadata.json",
        "forecast_financial_scenarios.csv", "break_even_summary.csv", "scenario_baselines.csv",
        "scenario_comparison.csv", "fee_strategy_analysis.csv", "store_network_scenarios.csv",
        "sensitivity_analysis.csv", "strategic_recommendations.json",
    ]
    if not all((OUT / f).exists() for f in req):
        return None
    return {
        "fc_daily": pd.read_csv(OUT / "forecast_daily.csv"),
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


def _apply_preset(vol: float, aov: float, fee: float, disc: float, rider: float, stores: int, fix: int) -> None:
    st.session_state["ds_vol"] = vol
    st.session_state["ds_aov"] = aov
    st.session_state["ds_fee"] = fee
    st.session_state["ds_disc"] = disc
    st.session_state["ds_rider"] = rider
    st.session_state["ds_stores"] = stores
    st.session_state["ds_fix"] = fix


def render_decision_studio() -> None:
    d = _load_p5()
    if d is None:
        st.warning("Decision engine outputs missing. Run `python scripts/run_phase5_analytics.py`.")
        return

    meta = d["fc_meta"]
    render_story_header(
        "Bonus · B2 Forecast Support & Additional Decision Intelligence · Recommendations Support M6",
        "Test profitability levers before committing operational changes.",
        "Official historical results remain locked. Break-even, scenarios, sensitivity & store-network models are additional hypothetical analyses — NOT causal elasticities.",
    )
    st.markdown(
        f"{render_badge('28d Forecast Ready', 'ok')}"
        f"{render_badge('Deterministic Official Formula', 'info')}"
        f"{render_badge('Hypothetical ≠ Realized Savings', 'warn')}",
        unsafe_allow_html=True,
    )
    st.write("")

    tabs = st.tabs(["Profitability Simulator", "Sensitivity & Break-Even", "Store Network & Capacity", "Recommendations"])

    # --- Tab 1: Two-Column Scenario Workspace ---
    with tabs[0]:
        b_scope = st.selectbox("Baseline Scope (56 Post-Launch Nights)", d["baselines"]["scope"].tolist(), index=0, key="sim_scope")
        brow = d["baselines"][d["baselines"]["scope"] == b_scope].iloc[0]
        max_stores = int(brow["stores"])
        fee_min = -float(brow["avg_delivery_fee_inr"])
        disc_min = -float(brow["avg_discount_inr"])

        st.caption("Quick strategy presets:")
        pc1, pc2, pc3, pc4, pc5 = st.columns(5)
        pc1.button("Current Model", use_container_width=True, key="pre_cur", on_click=_apply_preset, args=(0.0, 0.0, 0.0, 0.0, 0.0, max_stores, 2300))
        pc2.button("End Free Delivery", use_container_width=True, key="pre_fee", on_click=_apply_preset, args=(-5.0, 0.0, round(25.0 - float(brow["avg_delivery_fee_inr"]), 1), 0.0, 0.0, max_stores, 2300))
        pc3.button("Raise AOV +₹75", use_container_width=True, key="pre_aov", on_click=_apply_preset, args=(0.0, 75.0, 0.0, 0.0, 0.0, max_stores, 2300))
        pc4.button("Cut Rider −₹6", use_container_width=True, key="pre_rid", on_click=_apply_preset, args=(0.0, 0.0, 0.0, 0.0, -6.0, max_stores, 2300))
        pc5.button("Combined Plan", use_container_width=True, key="pre_cmb", on_click=_apply_preset, args=(-5.0, 50.0, round(25.0 - float(brow["avg_delivery_fee_inr"]), 1), -3.0, -5.0, max_stores, 2300))

        left, right = st.columns([1.0, 1.35], gap="large")
        with left:
            with st.container(border=True):
                st.markdown("##### Scenario Controls")
                vol_pct = st.slider("Demand Change (%)", -40.0, 100.0, float(st.session_state.get("ds_vol", 0.0)), 1.0, key="ds_vol")
                aov_d = st.slider("AOV Δ (₹)", -100.0, 200.0, float(st.session_state.get("ds_aov", 0.0)), 5.0, key="ds_aov")
                fee_d = st.slider("Delivery Fee Δ (₹)", fee_min, 25.0, max(fee_min, min(25.0, float(st.session_state.get("ds_fee", 0.0)))), 0.5, key="ds_fee")
                disc_d = st.slider("Avg Discount Δ (₹)", disc_min, 30.0, max(disc_min, min(30.0, float(st.session_state.get("ds_disc", 0.0)))), 0.5, key="ds_disc")
                rider_d = st.slider("Rider Cost Δ (₹/ord)", -20.0, 20.0, float(st.session_state.get("ds_rider", 0.0)), 1.0, key="ds_rider")
                st_cnt = st.slider("Operating Night Stores", 0, max_stores, min(max_stores, int(st.session_state.get("ds_stores", max_stores))), 1, key="ds_stores")
                fix_d = st.slider("Fixed Cost / Store-Night (₹)", 1000, 3500, int(st.session_state.get("ds_fix", 2300)), 100, key="ds_fix")
                ref_loss = st.slider("Refund Loss Fraction (Sensitivity)", 0.0, 1.0, 0.0, 0.05, key="ds_ref")

        params = ScenarioInputs(
            baseline_orders=float(brow["orders"]),
            baseline_aov_inr=float(brow["aov_inr"]),
            baseline_discount_inr=float(brow["avg_discount_inr"]),
            baseline_delivery_fee_inr=float(brow["avg_delivery_fee_inr"]),
            baseline_rider_cost_inr=float(brow["rider_cost_inr"]),
            baseline_packaging_cost_inr=7.0,
            baseline_goods_margin_rate=0.22,
            baseline_stores=max_stores,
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
        b_op = out["baseline"]["operating_contribution_inr"]
        s_op = out["scenario"]["operating_contribution_inr"]
        delta_op = out["delta"]["operating_contribution_delta_inr"]
        cpo = out["scenario"]["contrib_per_order_inr"]

        with right:
            m1, m2 = st.columns(2)
            with m1:
                render_kpi_card("Baseline Operating Contrib", f"₹{b_op/1e5:.2f} L", f"₹{b_op:,.0f} (observed)", "neutral")
            with m2:
                render_kpi_card("Scenario Operating Contrib", f"₹{s_op/1e5:.2f} L", f"Δ ₹{delta_op:+,.0f} vs baseline", "pos" if s_op >= 0 else "neg")
            st.write("")
            m3, m4 = st.columns(2)
            with m3:
                render_kpi_card("Scenario Contrib / Order", f"₹{cpo:,.2f}" if cpo is not None else "N/A", f"{out['scenario']['orders']:,.0f} modeled orders", "pos" if (cpo or -1) >= 0 else "neg")
            with m4:
                be_o = out["scenario"]["break_even_orders"]
                render_kpi_card("Scenario Break-Even", f"{int(be_o):,}" if be_o is not None else "Unreachable", f"Status: {out['scenario']['status']}", "acc")

            fig_cmp = go.Figure(
                go.Bar(
                    x=["Baseline (Observed)", "Modeled Scenario"],
                    y=[b_op, s_op],
                    marker_color=[SKY, MINT if s_op >= 0 else (LAVENDER if s_op > b_op else ROSE)],
                    text=[f"₹{b_op/1e5:+.2f}L", f"₹{s_op/1e5:+.2f}L"],
                    textposition="outside",
                )
            )
            fig_cmp.add_hline(y=0, line_dash="dash", line_color="#64748B")
            style_figure(fig_cmp, title=f"Operating Contribution Impact — {b_scope} (Hypothetical)", yaxis_title="INR", height=290, showlegend=False)
            st.plotly_chart(fig_cmp, use_container_width=True)

            if ref_loss > 0:
                st.caption(f"Separate refund-adjusted sensitivity ({ref_loss*100:.0f}% loss): **₹{out['scenario']['refund_adjusted_operating_inr']:,.0f}**")

        with st.expander("Compare against Scenario B (side-by-side hypothetical)"):
            sb1, sb2, sb3 = st.columns(3)
            b_vol = sb1.number_input("Scenario B Demand Δ (%)", -40.0, 100.0, 10.0, 5.0, key="dsb_vol")
            b_fee = sb2.number_input("Scenario B Fee Δ (₹)", fee_min, 25.0, round(25.0 - float(brow["avg_delivery_fee_inr"]), 1), 1.0, key="dsb_fee")
            b_aov = sb3.number_input("Scenario B AOV Δ (₹)", -100.0, 200.0, 50.0, 5.0, key="dsb_aov")
            out_b = run_scenario(ScenarioInputs(
                baseline_orders=float(brow["orders"]), baseline_aov_inr=float(brow["aov_inr"]),
                baseline_discount_inr=float(brow["avg_discount_inr"]), baseline_delivery_fee_inr=float(brow["avg_delivery_fee_inr"]),
                baseline_rider_cost_inr=float(brow["rider_cost_inr"]), baseline_packaging_cost_inr=7.0,
                baseline_goods_margin_rate=0.22, baseline_stores=max_stores, baseline_nights=int(brow["nights"]),
                baseline_fixed_per_store_night_inr=2300.0, baseline_refunded_gmv_inr=float(brow["refunded_gmv_inr"]),
                volume_change_pct=b_vol, delivery_fee_change_inr=b_fee, aov_change_inr=b_aov,
            ))
            sb_op = out_b["scenario"]["operating_contribution_inr"]
            cmp_ab = pd.DataFrame([
                {"Case": "Baseline (Observed)", "Orders": out["baseline"]["orders"], "Operating Contrib (INR)": b_op, "Contrib/Order": out["baseline"]["contrib_per_order_inr"]},
                {"Case": "Scenario A (Sliders)", "Orders": out["scenario"]["orders"], "Operating Contrib (INR)": s_op, "Contrib/Order": cpo},
                {"Case": "Scenario B (Compare)", "Orders": out_b["scenario"]["orders"], "Operating Contrib (INR)": sb_op, "Contrib/Order": out_b["scenario"]["contrib_per_order_inr"]},
            ])
            st.dataframe(cmp_ab, use_container_width=True, hide_index=True)
            st.download_button("Download A/B Scenario Comparison (CSV)", data=cmp_ab.to_csv(index=False).encode("utf-8"), file_name="nightowl_scenario_ab.csv", mime="text/csv", key="dl_ds_ab")

        render_evidence_expander("View pre-built policy comparison & fee strategy tables", df=d["scenarios"], filename="nightowl_scenario_comparison.csv", key_suffix="ds_scen")
        render_evidence_expander("View fee strategy comparison (causal vs. illustrative)", df=d["fee"], filename="nightowl_fee_strategy.csv", key_suffix="ds_fee")

    # --- Tab 2: Sensitivity Tornado & Break-Even ---
    with tabs[1]:
        c_l, c_r = st.columns(2, gap="large")
        with c_l:
            sens = d["sens"].sort_values("swing_inr", ascending=True)
            fig_t = go.Figure()
            fig_t.add_trace(go.Bar(y=sens["lever"], x=sens["low_delta_inr"], name="Low Case Δ", orientation="h", marker_color=ROSE))
            fig_t.add_trace(go.Bar(y=sens["lever"], x=sens["high_delta_inr"], name="High Case Δ", orientation="h", marker_color=MINT))
            fig_t.add_vline(x=0, line_color="#64748B")
            style_figure(fig_t, title="One-Way Sensitivity Tornado (Δ Operating Contrib)", xaxis_title="INR Change vs Baseline", height=340)
            fig_t.update_layout(barmode="overlay")
            st.plotly_chart(fig_t, use_container_width=True)

        with c_r:
            be_c = d["be"][d["be"]["scope"] != "COMPANY"]
            fig_be = px.bar(be_c, x="scope", y="required_volume_increase_pct", color="scope", color_discrete_map=CITY_COLORS, text="required_volume_increase_pct")
            fig_be.update_traces(texttemplate="+%{text:.1f}%", textposition="outside")
            style_figure(fig_be, title="Required Volume Lift to Break Even by City (%)", xaxis_title="City", yaxis_title="Lift Needed (%)", height=340, showlegend=False)
            st.plotly_chart(fig_be, use_container_width=True)

        render_evidence_expander("View exact break-even table (Company + 4 Cities)", df=d["be"], filename="nightowl_break_even_summary.csv", key_suffix="ds_be")

    # --- Tab 3: Store Network & Capacity ---
    with tabs[2]:
        render_insight_box(
            "Single-store closure scenarios in Gurugram and Hyderabad model +₹17.4k to +₹102.9k depending on avoidable fixed cost & demand transfer.",
            "Feasibility is UNVERIFIED without customer coordinates, travel-time matrices, and lease/shift avoidability data.",
            "Do NOT close stores automatically based on aggregate revenue alone.",
            tone="warn",
        )
        c1, c2 = st.columns(2, gap="large")
        with c1:
            st.markdown("##### Interactive Single-Store Closure Simulator")
            avoid_f = st.slider("Avoidable Fixed-Cost Fraction", 0.0, 1.0, 0.80, 0.05)
            trans_f = st.slider("Demand Transferred (%)", 0.0, 1.0, 0.40, 0.05)
            extra_r = st.slider("Extra Rider Cost / Transferred Order (₹)", 0.0, 25.0, 8.0, 1.0)
            sim = simulate_store_closure(128800.0, 1265.0, 49.0, avoid_f, trans_f, extra_r)
            render_kpi_card("Net Modeled Improvement", f"₹{sim['net_modeled_improvement_inr']:+,.0f}", f"Avoided fixed: ₹{sim['avoided_fixed_cost_inr']:,.0f}", "pos" if sim["net_modeled_improvement_inr"] > 0 else "neg")
        with c2:
            st.markdown("##### Illustrative Rider Capacity Helper")
            c_ord = st.slider("Expected Hourly Orders", 10, 500, 120, 10)
            c_rid = st.slider("Assumed Available Riders", 1, 150, 45, 1)
            c_cyc = st.slider("Assumed Full Cycle (min)", 15, 60, 25, 1)
            cap = compute_illustrative_rider_capacity(c_ord, c_rid, c_cyc, 0.80)
            render_kpi_card("Required Riders @ 80% Util.", f"{cap['required_riders_at_target_util']}", f"Implied util: {cap['implied_utilization_pct']}% (illustrative only)", "acc")
        render_evidence_expander("View pre-built store closure scenarios table", df=d["sn"], filename="nightowl_store_network_scenarios.csv", key_suffix="ds_sn")

    # --- Tab 4: Recommendations & Business Decision Roadmap ---
    with tabs[3]:
        st.markdown("##### Phased Business Decision Roadmap (Proposed Owners)")
        roadmap = [
            ("Immediate Investigation", "Finance & Ops", "Audit lease/shift avoidable costs & customer coordinates in Gurugram and Hyderabad (83.8% of night losses)."),
            ("Short-Term Optimization", "Growth & Finance", "Launch AOV/bundle experiments in Bengaluru (+1.61 ord/store-night gap) & Mumbai (+7.85 ord/store-night)."),
            ("Controlled Pilot", "Growth & Data", "Replace blanket ₹25 free delivery with store/cluster test: ₹25 vs. ₹10 fee vs. free ≥ ₹599 basket."),
            ("Structural Review", "Finance & Ops", "Evaluate selective consolidation (4→2) or peak-window hours ONLY after avoidable-cost validation."),
            ("Longer-Term Monitoring", "Data & Analytics", "Instrument shift logs, dispatch timestamps, cancellation codes & refund-funding splits."),
        ]
        for phase, owner, act in roadmap:
            st.markdown(f"<div class='no-card-tight'>{render_badge(phase, 'info')}{render_badge(f'Proposed: {owner}', 'accent')}<div style='font-size:0.86rem;color:#263247;margin-top:0.25rem;'>{act}</div></div>", unsafe_allow_html=True)
        st.divider()
        for r in d["recs"]:
            tone = {"FIX": "warn", "EXPANSION CANDIDATE": "ok", "REVIEW": "neg", "KEEP": "ok"}.get(r["classification"], "info")
            st.markdown(
                f"""
                <div class="no-card-tight">
                    <div>{render_badge(r['classification'], tone)}{render_badge(r['rec_id'], 'accent')}</div>
                    <div style="font-weight:700;font-size:1rem;margin-top:0.3rem;color:#263247;">{r['scope']}</div>
                    <div style="font-size:0.88rem;color:#263247;margin:0.2rem 0;">{r['recommended_action']}</div>
                    <div style="font-size:0.8rem;color:#64748B;"><b>Evidence:</b> {r['supporting_evidence']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            with st.expander(f"Pilot, rollback & required data ({r['rec_id']})"):
                st.write(f"**Proposed Pilot:** {r['proposed_pilot']}")
                st.write(f"**Success Metrics:** {r['success_metrics']}")
                st.write(f"**Stop / Rollback:** {r['stop_rollback_criteria']}")
                st.write(f"**Required Data:** {r['required_data']}")
        st.download_button("Download Strategic Recommendations (JSON)", data=json.dumps(d["recs"], indent=2).encode("utf-8"), file_name="nightowl_strategic_recommendations.json", mime="application/json")
