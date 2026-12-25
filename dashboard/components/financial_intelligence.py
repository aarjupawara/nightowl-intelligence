"""Financial Intelligence redesign — light pastel storytelling, M5 filters & zero clutter."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.filters import CITIES, HOUR_BAND_LABELS, HOUR_BANDS, render_full_m5_filters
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
        st.warning("No data is available for the selected filters. Please adjust your selection.")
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

    if filt_cube.empty or int(filt_cube["delivered_orders"].sum()) == 0:
        st.warning("No data is available for the selected filters. Please adjust your selection.")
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
    refund_pct = (100.0 * refund_gmv / gross_gmv) if gross_gmv > 0 else None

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

    # --- Dynamic Scope Summary & Previous-Selection Comparison (rule-based, no LLM) ---
    cities_lbl = "All Cities" if len(cities) == len(CITIES) else ", ".join(sorted(cities))
    band_lbl = "Both (Night & Day)" if band == "Both" else band
    groups_lbl = "All" if both_groups else ", ".join(sorted(groups))
    hbands_lbl = "All Hour Bands" if len(hbands) == len(HOUR_BANDS) else ", ".join(HOUR_BAND_LABELS.get(h, h) for h in hbands)
    weeks_lbl = f"W{week_range[0]}–W{week_range[1]}" if week_range[0] != week_range[1] else f"Week {week_range[0]}"
    cpo_curr = (op_c / orders) if orders > 0 else 0.0
    var_cpo_curr = (var_c / orders) if orders > 0 else 0.0

    scope_key = (tuple(sorted(cities)), band, tuple(sorted(groups)), tuple(sorted(hbands)), tuple(week_range))
    curr_snap = {
        "scope_key": scope_key,
        "cities_lbl": cities_lbl,
        "band_lbl": band_lbl,
        "groups_lbl": groups_lbl,
        "hbands_lbl": hbands_lbl,
        "weeks_lbl": weeks_lbl,
        "orders": orders,
        "net_gmv": net_gmv,
        "cpo": cpo_curr,
        "op_c": op_c,
        "var_c": var_c,
        "fixed_c": fixed_c,
    }
    prev_stored = st.session_state.get("fin_curr_snapshot")
    if prev_stored is not None and prev_stored["scope_key"] != scope_key:
        st.session_state["fin_prev_snapshot"] = prev_stored
    st.session_state["fin_curr_snapshot"] = curr_snap
    prev_snap = st.session_state.get("fin_prev_snapshot")

    st.markdown(
        f"""
        <div class="no-insight-box no-insight-info">
            <strong>Understanding Your Selected Data</strong><br/>
            • <strong>Cities:</strong> {cities_lbl} &nbsp;·&nbsp; <strong>Time window:</strong> {band_lbl} &nbsp;·&nbsp; <strong>Experiment group:</strong> {groups_lbl}<br/>
            • <strong>Hour bands:</strong> {hbands_lbl} &nbsp;·&nbsp; <strong>Weeks:</strong> {weeks_lbl} ({fixed_note})
        </div>
        """,
        unsafe_allow_html=True,
    )
    if prev_snap is not None and prev_snap["scope_key"] != scope_key:
        ord_delta = orders - prev_snap["orders"]
        gmv_delta = net_gmv - prev_snap["net_gmv"]
        cpo_delta = cpo_curr - prev_snap["cpo"]
        op_delta = op_c - prev_snap["op_c"]
        st.markdown(
            f"""
            <div class="no-insight-box">
                <strong>What Changed?</strong> <em>(Scope changed from {prev_snap['cities_lbl']} / {prev_snap['band_lbl']} / {prev_snap['groups_lbl']} / {prev_snap['weeks_lbl']} → {cities_lbl} / {band_lbl} / {groups_lbl} / {weeks_lbl})</em><br/>
                • <strong>Delivered orders:</strong> <b>{prev_snap['orders']:,} → {orders:,}</b> ({ord_delta:+,} orders) &nbsp;·&nbsp; <strong>Net GMV:</strong> <b>₹{prev_snap['net_gmv']/1e5:.2f} L → ₹{net_gmv/1e5:.2f} L</b> (₹{gmv_delta/1e5:+.2f} L)<br/>
                • <strong>Contribution / order:</strong> <b>₹{prev_snap['cpo']:,.2f} → ₹{cpo_curr:,.2f}</b> (₹{cpo_delta:+,.2f}/ord) &nbsp;·&nbsp; <strong>Total contribution:</strong> <b>₹{prev_snap['op_c']/1e5:.2f} L → ₹{op_c/1e5:.2f} L</b> (₹{op_delta/1e5:+.2f} L)<br/>
                <span style="color:#64748B;font-size:0.82rem;">Note: Narrowing filters changes the selected scope — lower totals do not necessarily mean business decline. Compare contribution per order for unit-economics differences, and note that single-arm selections exclude shared fixed night costs.</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Delivered Orders", f"{orders:,}", f"W{week_range[0]}–W{week_range[1]} · {len(cities)} cities", "neutral")
    with k2:
        ref_txt = f"−₹{refund_gmv:,.0f} refunds ({refund_pct:.2f}%)" if refund_pct is not None else "N/A"
        render_kpi_card("Net GMV", f"₹{net_gmv/1e5:.2f} L", ref_txt, "acc")
    with k3:
        render_kpi_card("Weighted AOV", f"₹{gross_gmv/orders:,.2f}", f"Net Rev: ₹{net_rev/1e5:.2f} L", "neutral")
    with k4:
        render_kpi_card("On-Time %", f"{on_time_pct:.2f}%" if on_time_pct is not None else "N/A", f"Repeat: {rep_label}", "info" if on_time_pct else "neutral")

    st.write("")
    k5, k6, k7, k8 = st.columns(4)
    with k5:
        render_kpi_card("Variable Contrib", f"₹{var_c/1e5:.2f} L", f"₹{var_cpo_curr:,.2f}/ord", "pos" if var_c >= 0 else "neg")
    with k6:
        render_kpi_card("Fixed Night Cost", f"₹{fixed_c/1e5:.2f} L", fixed_note, "neutral")
    with k7:
        render_kpi_card("Operating / Var Contrib", f"₹{op_c/1e5:.2f} L", f"₹{cpo_curr:,.2f}/ord", "pos" if op_c >= 0 else "neg")
    with k8:
        render_kpi_card("Refund Rate", f"{refund_pct:.2f}%" if refund_pct is not None else "N/A", "Parent-cohort GMV", "neutral")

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
        wf_vals = wf.set_index("line_item")["amount_inr"]
        wf_nr = float(wf_vals.get("Official Net Revenue", 0.0))
        wf_vc = float(wf_vals.get("Variable Contribution", 0.0))
        wf_op = float(wf_vals.get("Operating Contribution", wf_vc))
        wf_fixed = abs(float(wf_vals.get("Less: Store-Night Fixed", 0.0))) if "Less: Store-Night Fixed" in wf_vals.index else 0.0
        if var_c >= 0 and op_c < 0:
            filt_msg = f"For your filtered scope ({cities_lbl}), variable contribution is positive (**+₹{var_c/1e5:.2f} L**), but fixed night costs (**₹{fixed_c/1e5:.2f} L**) push operating contribution to **−₹{abs(op_c)/1e5:.2f} L** (**₹{cpo_curr:,.2f}/ord**)."
        elif op_c >= 0:
            filt_msg = f"For your filtered scope ({cities_lbl}), contribution is positive (**+₹{op_c/1e5:.2f} L**, **₹{cpo_curr:,.2f}/ord**; fixed cost: **₹{fixed_c/1e5:.2f} L**, {fixed_note.lower()})."
        else:
            filt_msg = f"For your filtered scope ({cities_lbl}), variable contribution is **₹{var_c/1e5:.2f} L** and final contribution is **₹{op_c/1e5:.2f} L** (**₹{cpo_curr:,.2f}/ord**)."
        st.markdown(
            f"**What This Graph Tells Us**\n"
            f"- Shows the **official full-scope {wf_label} bridge** (all 4 cities, W9–W16): Net Revenue **₹{wf_nr/1e5:.2f} L** → Variable Contrib **₹{wf_vc/1e5:.2f} L** → Fixed Cost **₹{wf_fixed/1e5:.2f} L** → Final **₹{wf_op/1e5:.2f} L**.\n"
            f"- {filt_msg}"
        )

    with col_r:
        ch = data["unit_economics_city_hour"]
        ch = ch[ch["city"].isin(cities)]
        if band != "Both":
            ch = ch[ch["day_night_label"] == band]
        if ch.empty:
            st.info("No hourly data is available for the selected filters.")
        else:
            piv = ch.pivot(index="city", columns="ist_hour", values="contribution_per_order_inr")
            fig_hm = px.imshow(
                piv, aspect="auto",
                color_continuous_scale=[ROSE, "#FFFFFF", MINT],
                color_continuous_midpoint=0,
                labels=dict(x="IST Hour", y="City", color="₹/ord"),
            )
            style_figure(fig_hm, title="City × IST Hour Contribution / Order (Descriptive Allocation)", height=320, showlegend=False)
            st.plotly_chart(fig_hm, use_container_width=True)
            stacked = piv.stack().dropna()
            if not stacked.empty:
                hi_idx = stacked.idxmax()
                lo_idx = stacked.idxmin()
                neg_cells = int((stacked < 0).sum())
                st.markdown(
                    f"**What This Graph Tells Us**\n"
                    f"- Descriptive fixed-cost allocation by city and placement hour for **{cities_lbl}** ({band_lbl}).\n"
                    f"- Highest cell: **{hi_idx[0]} at {int(hi_idx[1]):02d}:00 IST (₹{float(stacked.loc[hi_idx]):,.2f}/ord)**; lowest: **{lo_idx[0]} at {int(lo_idx[1]):02d}:00 IST (₹{float(stacked.loc[lo_idx]):,.2f}/ord)**.\n"
                    f"- **{neg_cells} of {len(stacked)}** displayed city-hour cells are negative (allocated fixed cost is descriptive, not marginal hourly avoidable cost)."
                )

    # Row 2: Store Bubble Chart + Break-Even Gap
    col_l2, col_r2 = st.columns(2, gap="large")
    with col_l2:
        sp = data["store_profitability"]
        sp_f = sp[sp["city"].isin(cities)].copy()
        if sp_f.empty:
            st.info("No store profitability data matches the selected cities.")
        else:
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
            prof_n = int((sp_f["total_operating_contrib_inr"] >= 0).sum())
            best_s = sp_f.loc[sp_f["total_operating_contrib_inr"].idxmax()]
            worst_s = sp_f.loc[sp_f["total_operating_contrib_inr"].idxmin()]
            st.markdown(
                f"**What This Graph Tells Us**\n"
                f"- Compares **56-night store volume vs. operating contribution** across **{len(sp_f)} night stores** in **{cities_lbl}** (note: store-level view uses full 56-night night data, independent of day/week/arm filters).\n"
                f"- **{prof_n} of {len(sp_f)}** selected stores are profitable; strongest is **{best_s['store_id']} ({best_s['city']}, ₹{float(best_s['total_operating_contrib_inr']):+,.0f})** and lowest is **{worst_s['store_id']} ({worst_s['city']}, ₹{float(worst_s['total_operating_contrib_inr']):+,.0f})**."
            )

    with col_r2:
        be = data["store_break_even"]
        be_f = be[be["city"].isin(cities)].sort_values("total_operating_contrib_inr")
        if be_f.empty:
            st.info("No store break-even data matches the selected cities.")
        else:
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
            closest_b = be_f.loc[be_f["orders_gap_per_night_to_be"].idxmin()]
            furthest_b = be_f.loc[be_f["orders_gap_per_night_to_be"].idxmax()]
            status_lbl = "above break-even" if float(closest_b["orders_gap_per_night_to_be"]) < 0 else "below break-even"
            st.markdown(
                f"**What This Graph Tells Us**\n"
                f"- Extra **orders per store-night** required to cover the ₹2,300 fixed store-night cost (values `< 0` mean already profitable).\n"
                f"- Closest/best: **{closest_b['store_id']} ({float(closest_b['orders_gap_per_night_to_be']):+.1f} ord/night, {status_lbl})**; largest gap: **{furthest_b['store_id']} ({float(furthest_b['orders_gap_per_night_to_be']):+.1f} ord/night)**."
            )

    # Dynamic city-scope insight (never compares against excluded cities when single city is selected)
    if len(cities) == 1:
        c_only = cities[0]
        arm_note = "Shared fixed night costs are excluded because a single experiment arm is selected." if not both_groups else "Contribution per order reflects the active filter scope (descriptive, not a causal experiment estimate)."
        render_insight_box(
            f"Showing **{c_only}** only ({orders:,} delivered orders, Net GMV ₹{net_gmv/1e5:.2f} L, contribution ₹{cpo_curr:,.2f}/ord).",
            arm_note,
            "Select additional cities to compare city-level margins side by side.",
            tone="info",
        )
    else:
        c_grp = filt_cube.groupby("city", as_index=False).agg(orders=("delivered_orders", "sum"), var_c=("variable_contribution_inr", "sum"))
        if both_groups and includes_night_band:
            sn_c = data["public_store_night_ledger_cube"]
            sn_cf = sn_c[(sn_c["city"].isin(cities)) & (sn_c["week_num"] >= week_range[0]) & (sn_c["week_num"] <= week_range[1])].groupby("city", as_index=False)["fixed_store_night_cost_inr"].sum()
            c_grp = c_grp.merge(sn_cf, on="city", how="left").fillna({"fixed_store_night_cost_inr": 0.0})
            c_grp["op_c"] = c_grp["var_c"] - c_grp["fixed_store_night_cost_inr"]
        else:
            c_grp["op_c"] = c_grp["var_c"]
        c_grp["cpo"] = c_grp.apply(lambda r: (r["op_c"] / r["orders"]) if r["orders"] > 0 else 0.0, axis=1)
        best_c = c_grp.loc[c_grp["cpo"].idxmax()]
        worst_c = c_grp.loc[c_grp["cpo"].idxmin()]
        c_spread = float(best_c["cpo"]) - float(worst_c["cpo"])
        arm_note = " (Single experiment arm: fixed night costs excluded; descriptive only, not causal.)" if not both_groups else ""
        render_insight_box(
            f"Among **{cities_lbl}**, **{best_c['city']}** leads at **₹{float(best_c['cpo']):,.2f}/ord** vs. **{worst_c['city']}** at **₹{float(worst_c['cpo']):,.2f}/ord** (gap: **₹{c_spread:,.2f}/ord**){arm_note}.",
            "Total operating contribution also depends on order volume and fixed store-night cost absorption.",
            "Pair AOV and fee discipline in higher-density cities with avoidable-cost checks in lagging markets.",
            tone="info",
        )

    promo_df = data["promotion_performance"]
    if band != "Both":
        promo_df = promo_df[promo_df["day_night_label"] == band]
    render_evidence_expander(
        "View filtered aggregate cube & promotion performance",
        df=promo_df,
        filename="nightowl_promotion_performance.csv",
        key_suffix="fin_promo",
    )
