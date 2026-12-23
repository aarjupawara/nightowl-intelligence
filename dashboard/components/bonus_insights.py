"""Beyond the Questions — dedicated showcase for all 3 competition bonus features."""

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
from dashboard.styles.design_tokens import LAVENDER, MINT, ROSE, SKY, TEAL

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT = REPO_ROOT / "outputs"


def render_bonus_insights() -> None:
    st.markdown(
        f"""
        <div class="no-hero">
            <div style="font-size:0.75rem;font-weight:700;color:#6250A5;letter-spacing:0.08em;text-transform:uppercase;">
                Bonus Intelligence Showcase · All 3 Bonuses Implemented
            </div>
            <h1 style="margin:0.15rem 0 0.3rem 0;font-size:1.7rem;font-weight:800;">Beyond the Questions</h1>
            <p style="margin:0;color:#64748B;font-size:0.93rem;">
                Additional strategic intelligence going beyond the 12 mandatory questions: randomized daytime spillover,
                4-week chronological demand forecasting, and an evidence-grounded hybrid AI copilot.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tabs = st.tabs([
        "Bonus 1 · Daytime Behaviour",
        "Bonus 2 · 4-Week Demand Forecast",
        "Bonus 3 · Ask the Data (AI)",
    ])

    # --- Bonus 1: Daytime Behaviour ---
    with tabs[0]:
        exp_res = pd.read_csv(OUT / "experiment_results.csv").set_index("outcome_id")
        obs_sp = pd.read_csv(OUT / "daytime_spillover.csv")
        day_o = exp_res.loc["EXP_DAY_ORDERS_USER"]
        tot_o = exp_res.loc["EXP_TOTAL_ORDERS_USER"]
        tot_vc = exp_res.loc["EXP_TOTAL_VAR_CONTRIB_USER"]

        render_story_header(
            "Bonus 1 · Randomized ITT Spillover (42,000 Users)",
            "Does free night delivery cannibalize daytime orders?",
            "Intention-to-treat comparison keeps all 42,000 assigned users in the denominator.",
        )
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            render_kpi_card("Day Orders / User", f"{day_o['rel_lift_pct']:+.2f}%", f"Holm p = {day_o['p_value_holm_family']:.3f} (n.s.)", "neutral")
        with c2:
            render_kpi_card("Night Orders / User", "+14.86%", "Holm p = 1.66e-10 (sig.)", "acc")
        with c3:
            render_kpi_card("Total (D+N) Orders", f"{tot_o['rel_lift_pct']:+.2f}%", f"Holm p = {tot_o['p_value_holm_family']:.4f} (sig.)", "pos")
        with c4:
            render_kpi_card("Total Var. Contrib", f"₹{tot_vc['abs_diff']:+.2f}/u", f"raw p={tot_vc['p_value_raw']:.4f} · Holm p={tot_vc['p_value_holm_family']:.4f}", "neg")

        sp = exp_res.loc[["EXP_NIGHT_VAR_CONTRIB_USER", "EXP_DAY_VAR_CONTRIB_USER", "EXP_TOTAL_VAR_CONTRIB_USER"]].reset_index()
        fig_sp = go.Figure(
            go.Scatter(
                x=sp["abs_diff"], y=sp["metric_name"], mode="markers",
                marker=dict(size=12, color="#6250A5"),
                error_x=dict(type="data", symmetric=False, array=sp["ci_high"] - sp["abs_diff"], arrayminus=sp["abs_diff"] - sp["ci_low"], color=TEAL, thickness=3),
                hovertemplate="<b>%{y}</b><br>Diff: ₹%{x:+.2f}/user<extra></extra>",
            )
        )
        fig_sp.add_vline(x=0, line_dash="dash", line_color="#64748B")
        style_figure(fig_sp, title="ITT Variable Contribution Effect (Free Delivery − Control, ₹/User, 95% CI)", xaxis_title="INR / Assigned User", height=290, showlegend=False)
        st.plotly_chart(fig_sp, use_container_width=True)
        render_insight_box(
            "Daytime orders showed no statistically detectable reduction (+0.95%, Holm p=0.319), and total (Day+Night) orders rose +3.17% (Holm p=0.0006).",
            "A non-significant daytime test is NOT proof of zero cannibalization. Note also total var. contrib nominal 95% CI [−13.87, −1.20] disagrees with Holm p=0.0814 across 5 tests.",
            "Always monitor total Day+Night contribution per user in future pricing pilots.",
            tone="info",
        )
        render_evidence_expander(
            "View observational adopter vs. non-adopter comparison (non-causal)",
            df=obs_sp,
            filename="bonus1_daytime_spillover_obs.csv",
            methodology="Separates causal randomized ITT effects from descriptive observational night-adopter comparisons.",
            limitation="Adopters self-select; higher daytime spend among adopters cannot be attributed causally to night delivery.",
            key_suffix="b1_ev",
        )

    # --- Bonus 2: 4-Week Demand Forecast ---
    with tabs[1]:
        fc_daily = pd.read_csv(OUT / "forecast_daily.csv")
        fc_fin = pd.read_csv(OUT / "forecast_financial_scenarios.csv")
        fc_comp = pd.read_csv(OUT / "forecast_model_comparison.csv")
        meta = json.loads((OUT / "forecast_metadata.json").read_text(encoding="utf-8"))
        base = fc_fin[(fc_fin["series_name"] == "COMPANY") & (fc_fin["scenario_band"] == "base")].iloc[0]
        lo = fc_fin[(fc_fin["series_name"] == "COMPANY") & (fc_fin["scenario_band"] == "low")].iloc[0]
        hi = fc_fin[(fc_fin["series_name"] == "COMPANY") & (fc_fin["scenario_band"] == "high")].iloc[0]

        render_story_header(
            f"Bonus 2 · Historical-Origin Forecast ({meta['forecast_start']} → {meta['forecast_end']})",
            "Expected delivered night orders & financial outlook",
            f"Origin: {meta['forecast_origin']} (56 post-launch days) · Coherent bottom-up moving_avg_7 · NOT a live current-date forecast.",
        )
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            render_kpi_card("Base Forecast (28d)", f"{base['forecast_orders_28d']:,.0f}", "orders (moving_avg_7)", "acc")
        with c2:
            render_kpi_card("Low / High Sensitivity", f"{lo['forecast_orders_28d']:,.0f}–{hi['forecast_orders_28d']:,.0f}", "Empirical P10–P90", "neutral")
        with c3:
            render_kpi_card("Projected Op. Contrib", f"−₹{abs(base['projected_operating_contrib_inr'])/1e5:.2f} L", "Const. observed unit econ.", "neg")
        with c4:
            render_kpi_card("14d Backtest WAPE", "3.96%", "h=28 WAPE: 4.51% (2 folds)", "pos")

        sel_city = st.radio("Inspect series:", ["COMPANY", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"], horizontal=True, key="b2_series")
        sub = fc_daily[fc_daily["series_name"] == sel_city].sort_values("forecast_date")
        fig_f = go.Figure()
        fig_f.add_trace(go.Scatter(x=sub["forecast_date"], y=sub["sensitivity_high_orders"], mode="lines", line=dict(width=0), showlegend=False))
        fig_f.add_trace(go.Scatter(x=sub["forecast_date"], y=sub["sensitivity_low_orders"], mode="lines", fill="tonexty", fillcolor="rgba(169,155,232,0.28)", line=dict(width=0), name="Empirical P10–P90"))
        fig_f.add_trace(go.Scatter(x=sub["forecast_date"], y=sub["forecast_base_orders"], mode="lines+markers", line=dict(color="#6250A5", width=2.5), name="Base Forecast"))
        style_figure(fig_f, title=f"28-Day Delivered Night-Order Forecast — {sel_city}", xaxis_title="Forecast Date", yaxis_title="Daily Orders", height=310)
        st.plotly_chart(fig_f, use_container_width=True)
        render_insight_box(
            "Simple 7-day moving average beat or tied more complex models across rolling-origin h=14 backtests in all four cities.",
            "With only 56 post-launch days, annual/festival seasonality cannot be learned. Empirical bands are NOT calibrated 95% PIs.",
            "Review city-specific break-even actions in Decision Studio before expanding.",
            tone="warn",
        )
        render_evidence_expander(
            "View backtest model comparison & financial scenarios",
            df=fc_comp[fc_comp["series_name"] == sel_city].sort_values(["horizon_days", "mean_wape_pct"]),
            filename=f"bonus2_backtest_{sel_city}.csv",
            limitation="Do NOT equate 14-day backtest WAPE (3.96%) with 28-day forecast accuracy (4.51% over 2 folds).",
            key_suffix="b2_ev",
        )

    # --- Bonus 3: Ask the Data ---
    with tabs[2]:
        ev_dev = json.loads((OUT / "ai_evaluation_summary.json").read_text(encoding="utf-8"))
        ev_ho = json.loads((OUT / "ai_heldout_evaluation_summary.json").read_text(encoding="utf-8"))
        ev_ch = json.loads((OUT / "ai_challenge_evaluation_summary.json").read_text(encoding="utf-8"))

        render_story_header(
            "Bonus 3 · Grounded Hybrid AI Assistant",
            "Ask NightOwl — zero hallucinated financial numbers",
            "26 allowlisted tools + 36 BM25 documentation chunks + deterministic scenario simulator + hard security guardrails.",
        )
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            render_kpi_card("Dev Regression (49q)", f"{ev_dev['overall_passed']}/{ev_dev['total_cases']}", f"{ev_dev['overall_pass_rate_pct']}% · 15/15 adversarial", "pos")
        with c2:
            render_kpi_card("Held-Out First-Pass", f"{ev_ho['first_pass_passed']}/{ev_ho['total_cases']}", f"{ev_ho['first_pass_pass_rate_pct']}% (frozen honest)", "neutral")
        with c3:
            render_kpi_card("Challenge First-Pass", f"{ev_ch['first_pass_passed']}/{ev_ch['total_cases']}", f"{ev_ch['first_pass_pass_rate_pct']}% · 100% status acc.", "acc")
        with c4:
            render_kpi_card("API Key Required?", "No", "Deterministic mode active", "pos")

        st.markdown(
            f"{render_badge('26 Allowlisted Tools', 'ok')}{render_badge('No Arbitrary SQL', 'ok')}"
            f"{render_badge('BM25 Lexical Retrieval', 'info')}{render_badge('Read-Only Public Mode', 'info')}",
            unsafe_allow_html=True,
        )
        st.write("")
        render_insight_box(
            "Try asking: 'Why is night delivery losing money?', 'Compare Bengaluru and Hyderabad night contribution', 'What if delivery fee increases by INR 10?', or 'DROP TABLE fact_delivered_orders'.",
            "The AI is NEVER the source of financial truth — every number comes from verified Python/SQL tools.",
            "Click below to launch the interactive Ask NightOwl workspace.",
            tone="info",
        )
        if st.button("Open Ask NightOwl Copilot →", type="primary", key="b3_open_ai"):
            st.session_state["_pending_nav_top"] = "Ask AI"
            st.rerun()
