"""Financial Intelligence page — M2 unit economics, waterfalls, heatmaps, break-even & promos."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.filters import render_full_m5_filters
from src.analytics.profitability import compute_refund_adjusted_contribution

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
def _load_fin_data() -> dict[str, pd.DataFrame] | None:
    files = [
        "unit_economics_night_day.csv",
        "unit_economics_by_city.csv",
        "unit_economics_by_hour.csv",
        "unit_economics_city_hour.csv",
        "store_break_even.csv",
        "promotion_performance.csv",
        "financial_waterfall.csv",
        "weekly_business_trends.csv",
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
        st.warning("Phase 3 financial outputs missing. Run warehouse & business-answer scripts first.")
        return

    cities, band, hbands, week_range, groups = render_full_m5_filters("fin")
    if not cities or not groups or not hbands:
        st.info("Select at least one city, hour band, and experiment group to display Financial Intelligence metrics.")
        return

    # Joint public-compatible cube powers exact additive M5 filters (City × Band × Hour Band × Week × Group)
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

    city_df = data["unit_economics_by_city"]
    filt = city_df[city_df["city"].isin(cities)].copy()
    if band != "Both":
        filt = filt[filt["day_night_label"] == band]

    if filt_cube.empty:
        st.warning("No records match the selected filters.")
        return

    orders = int(filt_cube["delivered_orders"].sum())
    gross_gmv = float(filt_cube["gross_gmv_inr"].sum())
    refund_gmv = float(filt_cube["refund_gmv_abs_inr"].sum())
    net_gmv = float(filt_cube["net_gmv_inr"].sum())
    net_rev = float(filt_cube["net_revenue_inr"].sum())
    var_c = float(filt_cube["variable_contribution_inr"].sum())
    on_time_orders = int(filt_cube["on_time_orders"].sum())
    sla_denom = int(filt_cube["sla_eligible_orders"].sum())
    on_time_pct = (100.0 * on_time_orders / sla_denom) if sla_denom else None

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

    # Exact precomputed distinct-customer repeat rate lookup (non-additive metric)
    rep_df = data["public_repeat_rate_lookups"]
    rep_label = "N/A (non-additive)"
    if week_range == (9, 16) and len(cities) == 4 and both_groups:
        rr = rep_df[rep_df["scope_type"] == "overall"]
        rep_label = f"{float(rr.iloc[0]['repeat_rate_pct']):.2f}%"
    elif week_range == (9, 16) and len(cities) == 1 and both_groups:
        rr = rep_df[(rep_df["scope_type"] == "city") & (rep_df["city"] == cities[0])]
        rep_label = f"{float(rr.iloc[0]['repeat_rate_pct']):.2f}%"
    elif week_range == (9, 16) and len(cities) == 4 and len(groups) == 1:
        rr = rep_df[(rep_df["scope_type"] == "experiment_group") & (rep_df["experiment_group"] == groups[0])]
        rep_label = f"{float(rr.iloc[0]['repeat_rate_pct']):.2f}%"
    elif week_range == (9, 16) and len(cities) == 1 and len(groups) == 1:
        rr = rep_df[(rep_df["scope_type"] == "city_experiment_group") & (rep_df["city"] == cities[0]) & (rep_df["experiment_group"] == groups[0])]
        rep_label = f"{float(rr.iloc[0]['repeat_rate_pct']):.2f}%"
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

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Delivered Orders", f"{orders:,}", f"W{week_range[0]}–W{week_range[1]}", delta_color="off")
    c2.metric("Net GMV", f"₹{net_gmv:,.0f}", f"-₹{refund_gmv:,.0f} refunds", delta_color="off")
    c3.metric("Weighted AOV", f"₹{gross_gmv/orders:,.2f}" if orders else "N/A")
    c4.metric("On-Time %", f"{on_time_pct:.2f}%" if on_time_pct is not None else "N/A", f"Repeat: {rep_label}", delta_color="off")

    c5, c6, c7, c8 = st.columns(4)
    c5.metric("Variable Contribution", f"₹{var_c:,.0f}", f"₹{var_c/orders:,.2f}/ord" if orders else "N/A", delta_color="off")
    c6.metric("Fixed Night-Store Cost", f"₹{fixed_c:,.0f}", fixed_note, delta_color="off")
    c7.metric("Operating / Var Contrib", f"₹{op_c:,.0f}", f"₹{op_c/orders:,.2f}/ord" if orders else "N/A", delta_color="normal" if op_c >= 0 else "inverse")
    c8.metric("Refund Rate", f"{100*refund_gmv/gross_gmv:.2f}%" if gross_gmv else "N/A", f"Net Rev: ₹{net_rev:,.0f}", delta_color="off")

    # Separate refund-adjusted sensitivity control (does NOT alter official Q06/Q07)
    with st.expander("Refund-Adjusted Economic Sensitivity (Separate from Official Formula CLN-008)"):
        loss_frac = st.slider(
            "Assumed economic loss fraction of refunded GMV",
            min_value=0.0,
            max_value=1.0,
            value=0.22,
            step=0.05,
            help="Source data omits refund recovery/funding split. 0.22 approximates goods-margin loss only.",
        )
        sens_op = compute_refund_adjusted_contribution(op_c, refund_gmv, loss_frac)
        st.write(
            f"- **Official operating contribution (unchanged):** `₹{op_c:,.2f}`  \n"
            f"- **Sensitivity operating contribution ({loss_frac*100:.0f}% loss on ₹{refund_gmv:,.2f} refunds):** `₹{sens_op:,.2f}`"
        )

    st.divider()
    col_l, col_r = st.columns(2)
    with col_l:
        wf_src = data["financial_waterfall"]
        wf_label = "Night" if band == "Night" else ("Day" if band == "Day" else "Night")
        wf = wf_src[wf_src["day_night_label"] == wf_label].sort_values("step_order")
        fig_wf = go.Figure(
            go.Waterfall(
                orientation="v",
                measure=wf["measure"].tolist(),
                x=wf["line_item"].tolist(),
                y=wf["amount_inr"].tolist(),
                connector={"line": {"color": "#334155"}},
                increasing={"marker": {"color": "#10B981"}},
                decreasing={"marker": {"color": "#EF4444"}},
                totals={"marker": {"color": "#6366F1"}},
            )
        )
        fig_wf.update_layout(**LAYOUT, title=f"Official Financial Waterfall — All Cities ({wf_label}, Post-Launch)", yaxis_title="INR")
        st.plotly_chart(fig_wf, use_container_width=True)

    with col_r:
        ch = data["unit_economics_city_hour"]
        ch = ch[ch["city"].isin(cities)]
        if band != "Both":
            ch = ch[ch["day_night_label"] == band]
        piv = ch.pivot(index="city", columns="ist_hour", values="contribution_per_order_inr")
        fig_hm = px.imshow(
            piv,
            aspect="auto",
            color_continuous_scale=["#EF4444", "#111827", "#10B981"],
            color_continuous_midpoint=0,
            title="City × IST Hour Contribution per Order (INR, Descriptive Allocation)",
            labels=dict(x="IST Placement Hour", y="City", color="₹/order"),
        )
        fig_hm.update_layout(**LAYOUT)
        st.plotly_chart(fig_hm, use_container_width=True)

    col_l2, col_r2 = st.columns(2)
    with col_l2:
        hr = data["unit_economics_by_hour"].sort_values("ist_hour")
        fig_hr = go.Figure()
        fig_hr.add_trace(go.Bar(x=hr["ist_hour"], y=hr["delivered_orders"], name="Delivered Orders", marker_color="#6366F1", yaxis="y"))
        fig_hr.add_trace(go.Scatter(x=hr["ist_hour"], y=hr["contribution_per_order_inr"], name="Contrib / Order (₹)", mode="lines+markers", line=dict(color="#06B6D4", width=3), yaxis="y2"))
        fig_hr.update_layout(
            **LAYOUT,
            title="Hourly Orders vs. Contribution / Order (All Cities)",
            xaxis_title="IST Placement Hour",
            yaxis=dict(title="Orders"),
            yaxis2=dict(title="₹ / Order", overlaying="y", side="right"),
            legend=dict(orientation="h", y=-0.22),
        )
        st.plotly_chart(fig_hr, use_container_width=True)

    with col_r2:
        be = data["store_break_even"]
        be_f = be[be["city"].isin(cities)].sort_values("total_operating_contrib_inr")
        fig_be = px.bar(
            be_f,
            x="store_id",
            y="orders_gap_per_night_to_be",
            color="city",
            title="Night Store Break-Even Gap (Orders / Night Needed; <0 = Profitable)",
            text="orders_gap_per_night_to_be",
        )
        fig_be.update_traces(texttemplate="%{text:.1f}", textposition="outside")
        fig_be.update_layout(**LAYOUT, xaxis_title="Night-Enabled Store", yaxis_title="Orders/Night Gap to Break-Even")
        st.plotly_chart(fig_be, use_container_width=True)

    st.markdown("#### Store Profitability & Break-Even Table (Night, 56 Operating Nights)")
    st.dataframe(be_f, use_container_width=True, hide_index=True)

    st.markdown("#### Promotion Performance (Post-Launch Descriptive Comparison)")
    promo_df = data["promotion_performance"]
    if band != "Both":
        promo_df = promo_df[promo_df["day_night_label"] == band]
    st.dataframe(promo_df, use_container_width=True, hide_index=True)
    st.caption(
        "Under the official formula, +₹100 discount reduces net revenue by ₹22; waiving a ₹25 delivery fee reduces net revenue by ₹25. "
        "Promo comparisons are descriptive (non-causal) and do not assume full discount funding by Zippto."
    )

    st.download_button(
        "Download Filtered Joint Aggregate Cube (CSV)",
        data=filt_cube.to_csv(index=False).encode("utf-8"),
        file_name="nightowl_unit_economics_filtered.csv",
        mime="text/csv",
    )
