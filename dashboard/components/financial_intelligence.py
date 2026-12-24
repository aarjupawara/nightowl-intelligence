"""Financial Intelligence redesign — light pastel storytelling, M5 filters & zero clutter."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.filters import render_full_m5_filters
from dashboard.components.ui_components import (
    render_evidence_expander,
    render_insight_box,
    render_kpi_card,
    render_story_header,
)
from dashboard.requirement_registry import get_requirement
from dashboard.styles.chart_theme import style_figure
from dashboard.styles.design_tokens import CITY_COLORS, LAVENDER, MINT, PEACH, ROSE, SKY
from src.analytics.profitability import compute_refund_adjusted_contribution

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT = REPO_ROOT / "outputs"


@st.cache_data(show_spinner=False)
def _load_fin_data() -> dict[str, pd.DataFrame] | None:
    files = [
        "unit_economics_night_day.csv",
        "unit_economics_by_city.csv",
        "unit_economics_by_hour.csv",
        "unit_economics_city_hour.csv",
        "store_break_even.csv",
        "store_profitability.csv",
        "promotion_performance.csv",
        "financial_waterfall.csv",
        "public_filter_cube.csv",
        "public_store_night_ledger_cube.csv",
        "public_repeat_rate_lookups.csv",
    ]
    if not all((OUT / f).exists() for f in files):
        return None
    return {f.replace(".csv", ""): pd.read_csv(OUT / f) for f in files}


def render_financial_intelligence() -> None:
    data = _load_fin_data()
    if data is None:
        st.warning("Financial outputs missing. Run warehouse & business-answer scripts first.")
        return

    render_story_header(
        f"{get_requirement('M2').eyebrow} · Financial Analytics",
        "Where is money earned, and where do fixed costs create losses?",
        "Filter by City, Time Window, Hour Band, Post-Launch Week, and Experiment Group. Detailed store-level & promo diagnostics below extend M2.",
    )

    with st.container(border=True):
        cities, band, hbands, week_range, groups = render_full_m5_filters("fin")

    if not cities or not groups or not hbands:
        st.info("Select at least one city, hour band, and experiment group to display metrics.")
        return

    cube = data["public_filter_cube"]
    filt_cube = cube[
        (cube["is_post_launch_ist"] == True)  # noqa: E712
        & (cube["city"].isin(cities))
        & (cube["hour_band"].isin(hbands))
        & (cube["week_num"] >= week_range[0])
        & (cube["week_num"] <= week_range[1])
        & (cube["experiment_group"].isin(groups))
    ].copy()
    if band != "Both":
        filt_cube = filt_cube[filt_cube["day_night_label"] == band]

    if filt_cube.empty:
        st.warning("No delivered orders match the selected filter combination (note: early_morning_04_05 has 0 orders in source data).")
        return

    orders = int(filt_cube["delivered_orders"].sum())
    gross_gmv = float(filt_cube["gross_gmv_inr"].sum())
    refund_gmv = float(filt_cube["refund_gmv_abs_inr"].sum())
    net_gmv = float(filt_cube["net_gmv_inr"].sum())
    net_rev = float(filt_cube["net_revenue_inr"].sum())
    var_c = float(filt_cube["variable_contribution_inr"].sum())
    ot_ord = int(filt_cube["on_time_orders"].sum())
    sla_den = int(filt_cube["sla_eligible_orders"].sum())
    on_time_pct = (100.0 * ot_ord / sla_den) if sla_den else None

    both_groups = len(groups) == 2
    includes_night_band = ("night_00_03" in hbands) and (band in {"Night", "Both"})
    if both_groups and includes_night_band:
        sn_cube = data["public_store_night_ledger_cube"]
        sn_filt = sn_cube[
            (sn_cube["city"].isin(cities))
            & (sn_cube["week_num"] >= week_range[0])
            & (sn_cube["week_num"] <= week_range[1])
        ]
        fixed_c = float(sn_filt["fixed_store_night_cost_inr"].sum())
        op_c = var_c - fixed_c
        fixed_note = "Direct ledger"
    elif not both_groups:
        fixed_c = 0.0
        op_c = var_c
        fixed_note = "Excluded (single arm)"
    else:
        fixed_c = 0.0
        op_c = var_c
        fixed_note = "Day band (₹0)"

    # Exact precomputed distinct-customer repeat rate lookup (never averaged!)
    rep_df = data["public_repeat_rate_lookups"]
    rep_label = "N/A (non-additive)"
    if week_range == (9, 16) and len(cities) == 4 and both_groups:
        rep_label = f"{float(rep_df[rep_df['scope_type']=='overall'].iloc[0]['repeat_rate_pct']):.2f}%"
    elif week_range == (9, 16) and len(cities) == 1 and both_groups:
        rep_label = f"{float(rep_df[(rep_df['scope_type']=='city')&(rep_df['city']==cities[0])].iloc[0]['repeat_rate_pct']):.2f}%"
    elif week_range == (9, 16) and len(cities) == 4 and len(groups) == 1:
        rep_label = f"{float(rep_df[(rep_df['scope_type']=='experiment_group')&(rep_df['experiment_group']==groups[0])].iloc[0]['repeat_rate_pct']):.2f}%"
    elif week_range == (9, 16) and len(cities) == 1 and len(groups) == 1:
        rep_label = f"{float(rep_df[(rep_df['scope_type']=='city_experiment_group')&(rep_df['city']==cities[0])&(rep_df['experiment_group']==groups[0])].iloc[0]['repeat_rate_pct']):.2f}%"
    elif week_range[0] == week_range[1] and len(cities) == 4 and both_groups:
        rr = rep_df[(rep_df["scope_type"] == "week") & (rep_df["week_num"] == week_range[0])]
        if not rr.empty:
            rep_label = f"{float(rr.iloc[0]['repeat_rate_pct']):.2f}%"
    elif week_range[0] == week_range[1] and len(cities) == 1 and both_groups:
        rr = rep_df[(rep_df["scope_type"] == "city_week") & (rep_df["city"] == cities[0]) & (rep_df["week_num"] == week_range[0])]
        if not rr.empty:
            rep_label = f"{float(rr.iloc[0]['repeat_rate_pct']):.2f}%"
    elif week_range[0] == week_range[1] and len(cities) == 4 and len(groups) == 1:
        rr = rep_df[(rep_df["scope_type"] == "experiment_group_week") & (rep_df["experiment_group"] == groups[0]) & (rep_df["week_num"] == week_range[0])]
        if not rr.empty:
            rep_label = f"{float(rr.iloc[0]['repeat_rate_pct']):.2f}%"

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Delivered Orders", f"{orders:,}", f"W{week_range[0]}–W{week_range[1]} · {len(cities)} cities", "neutral")
    with k2:
        render_kpi_card("Net GMV", f"₹{net_gmv/1e5:.2f} L", f"−₹{refund_gmv:,.0f} refunds ({100*refund_gmv/gross_gmv:.2f}%)", "acc")
    with k3:
        render_kpi_card("Weighted AOV", f"₹{gross_gmv/orders:,.2f}", f"Net Rev: ₹{net_rev/1e5:.2f} L", "neutral")
    with k4:
        render_kpi_card("On-Time %", f"{on_time_pct:.2f}%" if on_time_pct is not None else "N/A", f"Repeat: {rep_label}", "info" if on_time_pct else "neutral")

    st.write("")
    k5, k6, k7, k8 = st.columns(4)
    with k5:
        render_kpi_card("Variable Contrib", f"₹{var_c/1e5:.2f} L", f"₹{var_c/orders:,.2f}/ord", "pos" if var_c >= 0 else "neg")
    with k6:
        render_kpi_card("Fixed Night Cost", f"₹{fixed_c/1e5:.2f} L", fixed_note, "neutral")
    with k7:
        render_kpi_card("Operating / Var Contrib", f"₹{op_c/1e5:.2f} L", f"₹{op_c/orders:,.2f}/ord", "pos" if op_c >= 0 else "neg")
    with k8:
        render_kpi_card("Refund Rate", f"{100*refund_gmv/gross_gmv:.2f}%", "Parent-cohort GMV", "neutral")

    with st.expander("Refund-Adjusted Economic Sensitivity (Separate from Official Formula CLN-008)"):
        loss_frac = st.slider("Assumed economic loss fraction of refunded GMV", 0.0, 1.0, 0.22, 0.05)
        sens_op = compute_refund_adjusted_contribution(op_c, refund_gmv, loss_frac)
        st.write(f"Official contribution (unchanged): **₹{op_c:,.2f}** · Sensitivity ({loss_frac*100:.0f}% loss on ₹{refund_gmv:,.2f}): **₹{sens_op:,.2f}**")

    st.divider()

    # Row 1: Waterfall + City-Hour Heatmap
    col_l, col_r = st.columns(2, gap="large")
    with col_l:
        wf_src = data["financial_waterfall"]
        wf_label = "Day" if band == "Day" else "Night"
        wf = wf_src[wf_src["day_night_label"] == wf_label].sort_values("step_order").reset_index(drop=True)
        nr_idx = int(wf[wf["line_item"].str.contains("Net Revenue", case=False, na=False)].index[0])
        wf = wf.iloc[nr_idx:].copy()
        wf_measures = wf["measure"].tolist()
        wf_measures[0] = "absolute"
        fig_wf = go.Figure(
            go.Waterfall(
                orientation="v",
                measure=wf_measures,
                x=wf["line_item"].str.replace("Official Net Revenue", "Net Revenue").tolist(),
                y=wf["amount_inr"].tolist(),
                text=[f"₹{v/1e5:+.2f}L" for v in wf["amount_inr"]],
                textposition="outside",
                cliponaxis=False,
                connector={"line": {"color": "#CBD5E1"}},
                increasing={"marker": {"color": MINT}},
                decreasing={"marker": {"color": ROSE}},
                totals={"marker": {"color": LAVENDER}},
            )
        )
        style_figure(fig_wf, title=f"Official {wf_label} Bridge: Net Revenue → Operating Contrib", yaxis_title="INR", height=345, showlegend=False)
        if wf_label == "Night":
            fig_wf.update_yaxes(range=[-1200000, 4100000])
        else:
            fig_wf.update_yaxes(range=[0, 23500000])
        st.plotly_chart(fig_wf, width="stretch")

    with col_r:
        ch = data["unit_economics_city_hour"]
        ch = ch[ch["city"].isin(cities)]
        if band != "Both":
            ch = ch[ch["day_night_label"] == band]
        piv = ch.pivot(index="city", columns="ist_hour", values="contribution_per_order_inr")
        fig_hm = px.imshow(
            piv, aspect="auto",
            color_continuous_scale=[ROSE, "#FFFFFF", MINT],
            color_continuous_midpoint=0,
            labels=dict(x="IST Hour", y="City", color="₹/ord"),
        )
        style_figure(fig_hm, title="City × IST Hour Contribution / Order (Descriptive Allocation)", height=320, showlegend=False)
        st.plotly_chart(fig_hm, use_container_width=True)

    # Row 2: Store Bubble Chart + Break-Even Gap
    col_l2, col_r2 = st.columns(2, gap="large")
    with col_l2:
        sp = data["store_profitability"]
        sp_f = sp[sp["city"].isin(cities)].copy()
        fig_bub = px.scatter(
            sp_f,
            x="night_orders",
            y="total_operating_contrib_inr",
            size="gross_gmv_inr",
            color="city",
            color_discrete_map=CITY_COLORS,
            hover_name="store_id",
            hover_data=["avg_orders_per_store_night", "contrib_per_order_inr"],
        )
        fig_bub.add_hline(y=0, line_dash="dash", line_color="#64748B")
        style_figure(fig_bub, title="Store Profitability vs. Night Order Volume (Bubble = GMV)", xaxis_title="Night Orders (56 Nights)", yaxis_title="Operating Contrib (INR)", height=330)
        st.plotly_chart(fig_bub, use_container_width=True)

    with col_r2:
        be = data["store_break_even"]
        be_f = be[be["city"].isin(cities)].sort_values("total_operating_contrib_inr")
        fig_be = px.bar(
            be_f, x="store_id", y="orders_gap_per_night_to_be",
            color="city", color_discrete_map=CITY_COLORS,
            text="orders_gap_per_night_to_be",
        )
        fig_be.add_hline(y=0, line_dash="dash", line_color="#64748B")
        fig_be.update_traces(texttemplate="%{text:.1f}", textposition="outside", cliponaxis=False)
        style_figure(fig_be, title="Orders / Night Gap to Break-Even (< 0 = Profitable)", xaxis_title="Night-Enabled Store", yaxis_title="Orders / Night Gap", height=360)
        fig_be.update_xaxes(tickangle=-40)
        fig_be.update_yaxes(range=[-4, float(be_f["orders_gap_per_night_to_be"].max()) * 1.18 if not be_f.empty else 32])
        st.plotly_chart(fig_be, width="stretch")

    render_insight_box(
        "SBEN01 in Bengaluru is already profitable (+₹637 across 56 nights). Gurugram and Hyderabad stores sit ~23–25 orders/store-night below break-even.",
        "Total city loss (Gurugram −₹2.65 L) differs slightly from worst per-order loss (Hyderabad −₹52.14/ord) because Hyderabad has slightly fewer orders.",
        "Pair AOV/fee discipline in Bengaluru & Mumbai with avoidable-cost verification in Gurugram & Hyderabad.",
        tone="info",
    )

    promo_df = data["promotion_performance"]
    if band != "Both":
        promo_df = promo_df[promo_df["day_night_label"] == band]
    render_evidence_expander(
        "View store break-even & promotion tables (underlying data)",
        df=be_f,
        filename="nightowl_store_break_even.csv",
        methodology="Under official formula, +₹100 discount cuts net revenue by ₹22; waiving ₹25 fee cuts net revenue by ₹25. Promo comparison is descriptive (non-causal).",
        limitation="Exact distinct-customer repeat rate supports 7 scopes (overall, city, group, city×group, week, city×week, group×week); multi-week subsets display N/A.",
        key_suffix="fin_be",
    )
    render_evidence_expander(
        "View filtered aggregate cube & promotion performance",
        df=promo_df,
        filename="nightowl_promotion_performance.csv",
        key_suffix="fin_promo",
    )
