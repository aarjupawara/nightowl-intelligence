"""City Intelligence Workspace + Store Decision Quadrant (Phase 8.5 Extension)."""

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
from dashboard.requirement_registry import get_requirement
from dashboard.styles.chart_theme import style_figure
from dashboard.styles.design_tokens import CITY_COLORS, LAVENDER, MINT, ROSE, SKY

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT = REPO_ROOT / "outputs"


def render_city_intelligence() -> None:
    city_df = pd.read_csv(OUT / "unit_economics_by_city.csv")
    be_df = pd.read_csv(OUT / "break_even_summary.csv").set_index("scope")
    sp_df = pd.read_csv(OUT / "store_profitability.csv")
    sbe_df = pd.read_csv(OUT / "store_break_even.csv")
    ops_df = pd.read_csv(OUT / "operational_summary.csv")
    rep_df = pd.read_csv(OUT / "public_repeat_rate_lookups.csv")
    fc_fin = pd.read_csv(OUT / "forecast_financial_scenarios.csv")
    fc_daily = pd.read_csv(OUT / "forecast_daily.csv")
    recs = json.loads((OUT / "strategic_recommendations.json").read_text(encoding="utf-8"))

    render_story_header(
        get_requirement("EXT-CITY").eyebrow,
        "Inspect each city's unit economics, store quadrant, forecast & action plan.",
        "City KPIs support M2 & M5; break-even targets and store strategies are additional intelligence (no unpowered city-level experiment claims).",
    )

    sel_city = st.radio(
        "Select City",
        ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"],
        horizontal=True,
        key="ci_sel_city",
    )

    cn = city_df[(city_df["city"] == sel_city) & (city_df["day_night_label"] == "Night")].iloc[0]
    cd = city_df[(city_df["city"] == sel_city) & (city_df["day_night_label"] == "Day")].iloc[0]
    op_n = ops_df[(ops_df["city"] == sel_city) & (ops_df["day_night_label"] == "Night")].iloc[0]
    be = be_df.loc[sel_city]
    rr = rep_df[(rep_df["scope_type"] == "city") & (rep_df["city"] == sel_city)].iloc[0]
    fc_b = fc_fin[(fc_fin["series_name"] == sel_city) & (fc_fin["scenario_band"] == "base")].iloc[0]
    rec = next((r for r in recs if r["rec_id"] == f"REC-CITY-{sel_city[:3].upper()}"), None)
    night_share = 100.0 * float(cn["delivered_orders"]) / (float(cn["delivered_orders"]) + float(cd["delivered_orders"]))

    if rec:
        tone = {"EXPANSION CANDIDATE": "ok", "KEEP": "ok", "REVIEW": "neg"}.get(rec["classification"], "info")
        st.markdown(
            f'<div class="no-card-tight">{render_badge(rec["classification"], tone)}{render_badge(f"4 Night Stores · 224 Store-Nights", "accent")}'
            f'<div style="font-weight:700;font-size:1rem;margin-top:0.3rem;color:#263247;">{rec["recommended_action"]}</div></div>',
            unsafe_allow_html=True,
        )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Night Orders", f"{int(cn['delivered_orders']):,}", f"{night_share:.1f}% city night share", "neutral")
    with c2:
        render_kpi_card("Night Net GMV", f"₹{cn['net_gmv_inr']/1e5:.2f} L", f"AOV ₹{cn['aov_inr']:,.2f} · Ref {cn['refund_rate_pct']:.2f}%", "acc")
    with c3:
        render_kpi_card("Operating Contrib", f"₹{cn['operating_contribution_inr']/1e5:.2f} L", f"₹{cn['contribution_per_order_inr']:,.2f}/ord (Var +₹{cn['variable_contribution_inr']/1e5:.2f}L)", "pos" if cn["operating_contribution_inr"] >= 0 else "neg")
    with c4:
        render_kpi_card("Break-Even Gap", f"+{int(be['additional_orders_needed']):,} ord", f"+{be['required_volume_increase_pct']:.2f}% (+{be['additional_orders_needed']/224:.2f}/store-night)", "neutral")

    st.write("")
    c5, c6, c7, c8 = st.columns(4)
    with c5:
        render_kpi_card("Repeat Rate (City)", f"{rr['repeat_rate_pct']:.2f}%", f"{int(rr['repeat_customers']):,} / {int(rr['night_customers']):,} adopters", "pos")
    with c6:
        render_kpi_card("On-Time % (15m SLA)", f"{cn['on_time_pct']:.2f}%", f"Median {op_n['median_min']}m actual", "neutral")
    with c7:
        render_kpi_card("Cancellation Rate", f"{op_n['cancellation_rate_pct']:.2f}%", f"{int(op_n['cancelled_orders']):,} / {int(op_n['observed_attempts']):,} attempts", "neutral")
    with c8:
        render_kpi_card("28d Forecast (Base)", f"{fc_b['forecast_orders_28d']:,.0f} ord", f"Proj. ₹{fc_b['projected_operating_contrib_inr']/1e5:+.2f} L", "neg" if fc_b["projected_operating_contrib_inr"] < 0 else "pos")

    st.divider()

    # Store Decision Quadrant (All 16 stores, selected city highlighted + interactive store selector!)
    col_l, col_r = st.columns([1.25, 1.0], gap="large")
    with col_l:
        sp_all = sp_df.merge(sbe_df[["store_id", "orders_gap_per_night_to_be"]], on="store_id", how="left")
        fig_q = px.scatter(
            sp_all,
            x="avg_orders_per_store_night",
            y="contrib_per_order_inr",
            size="night_orders",
            color="city",
            color_discrete_map=CITY_COLORS,
            hover_name="store_id",
            hover_data=["total_operating_contrib_inr", "avg_var_contrib_per_order_inr"],
        )
        fig_q.add_hline(y=0, line_dash="dash", line_color="#64748B", annotation_text="Break-Even (₹0/ord)")
        fig_q.add_vline(x=float(sp_all["avg_orders_per_store_night"].median()), line_dash="dot", line_color="#94A3B8", annotation_text="Median orders/sn")
        style_figure(fig_q, title="Store Decision Quadrant: Orders/Store-Night vs. Contrib/Order", xaxis_title="Avg Night Orders / Store-Night", yaxis_title="Operating Contrib / Order (INR)", height=350)
        st.plotly_chart(fig_q, use_container_width=True)
        st.caption("Do NOT automatically close stores from quadrant position — closure requires avoidable lease/shift cost & distance data.")

    with col_r:
        city_stores = sp_all[sp_all["city"] == sel_city].sort_values("total_operating_contrib_inr", ascending=False)
        sel_store = st.selectbox(f"Drill into a {sel_city} store:", city_stores["store_id"].tolist(), key=f"ci_store_{sel_city}")
        sr = city_stores[city_stores["store_id"] == sel_store].iloc[0]
        st.markdown(
            f"""
            <div class="no-card-tight" style="border-left:4px solid {'#287653' if sr['total_operating_contrib_inr']>=0 else '#A63E45'};">
                <div style="font-weight:800;font-size:1.05rem;color:#263247;">Store {sel_store} ({sel_city})</div>
                <div style="font-size:0.86rem;color:#263247;margin-top:0.35rem;line-height:1.6;">
                    • Night Orders: <b>{int(sr['night_orders']):,}</b> ({sr['avg_orders_per_store_night']:.2f} / store-night)<br/>
                    • Variable Contrib: <b>₹{sr['total_var_contrib_inr']:,.0f}</b> (₹{sr['avg_var_contrib_per_order_inr']:.2f}/ord)<br/>
                    • Fixed Cost: <b>₹{sr['total_fixed_cost_inr']:,.0f}</b> (56 nights × ₹2,300)<br/>
                    • Operating Contrib: <b>₹{sr['total_operating_contrib_inr']:,.0f}</b> (₹{sr['contrib_per_order_inr']:.2f}/ord)<br/>
                    • Break-Even Gap: <b>{sr['orders_gap_per_night_to_be']:+.2f} orders / night</b> ({'<0 = profitable' if sr['orders_gap_per_night_to_be']<0 else 'needed'})
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        fc_c = fc_daily[fc_daily["series_name"] == sel_city].sort_values("forecast_date")
        fig_cf = go.Figure(go.Scatter(x=fc_c["forecast_date"], y=fc_c["forecast_base_orders"], mode="lines+markers", line=dict(color="#6250A5", width=2.2), name="28d Forecast"))
        style_figure(fig_cf, title=f"{sel_city} 28-Day Delivered Night Forecast (moving_avg_7)", yaxis_title="Daily Orders", height=205, showlegend=False)
        st.plotly_chart(fig_cf, use_container_width=True)

    render_insight_box(
        f"{sel_city} earns +₹{cn['variable_contribution_inr']/1e5:.2f} L variable margin across {int(cn['delivered_orders']):,} night orders, facing ₹5.15 L fixed store-night cost.",
        "Store-level closure savings remain UNVERIFIED without customer lat/long, travel times & lease avoidability.",
        rec["proposed_pilot"] if rec else "Review store density before structural changes.",
        tone="info",
    )

    csv_city = city_stores.to_csv(index=False).encode("utf-8")
    render_evidence_expander(
        f"View {sel_city} store-level table & download summary CSV",
        df=city_stores,
        filename=f"nightowl_city_{sel_city.lower()}_stores.csv",
        limitation="City-level causal experiment lift estimates are omitted where not powered in existing verified outputs.",
        key_suffix=f"ci_{sel_city}",
    )
