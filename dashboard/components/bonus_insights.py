"""Beyond the Questions — dedicated showcase for all 3 competition bonus features."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.ui_components import (
    render_badge,
    render_kpi_card,
    render_story_header,
)
from dashboard.styles.chart_theme import style_figure
from dashboard.styles.design_tokens import TEAL

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT = REPO_ROOT / "outputs"


def render_bonus_insights() -> None:
    st.markdown(
        """
        <div class="no-hero">
            <div style="font-size:0.75rem;font-weight:700;color:#6250A5;letter-spacing:0.08em;text-transform:uppercase;">
                Official Bonus Requirements (Up to 30 pts Collectively) · Internal Navigation IDs B1–B3
            </div>
            <h1 style="margin:0.15rem 0 0.3rem 0;font-size:1.7rem;font-weight:800;">Beyond the Questions</h1>
            <p style="margin:0;color:#64748B;font-size:0.93rem;">
                Additional strategic intelligence going beyond the 12 mandatory questions: randomized daytime spillover,
                4-week chronological demand forecasting, and an evidence-grounded hybrid AI copilot.
                <em>(Internal labels B1–B3 are for navigation convenience only; individual bonus point splits are not specified by the organizer.)</em>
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

    # =========================================================================
    # --- Bonus 1: Daytime Behaviour ---
    # =========================================================================
    with tabs[0]:
        exp_res = pd.read_csv(OUT / "experiment_results.csv").set_index("outcome_id")
        obs_sp = pd.read_csv(OUT / "daytime_spillover.csv").set_index("cohort_group")
        day_o = exp_res.loc["EXP_DAY_ORDERS_USER"]
        night_o = exp_res.loc["EXP_NIGHT_ORDERS_USER"]
        tot_o = exp_res.loc["EXP_TOTAL_ORDERS_USER"]
        night_vc = exp_res.loc["EXP_NIGHT_VAR_CONTRIB_USER"]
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
            render_kpi_card("Night Orders / User", f"{night_o['rel_lift_pct']:+.2f}%", f"Holm p = {night_o['p_value_holm_family']:.2e} (sig.)", "acc")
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

        st.markdown(
            f"""
            <div class="no-insight-box no-insight-info">
                <strong>What Happened?</strong> In the randomized 42,000-user test, daytime orders showed no statistically detectable drop (<b>{float(day_o['abs_diff']):+.4f} orders/user</b>, <b>{float(day_o['rel_lift_pct']):+.2f}%</b>, Holm p = {float(day_o['p_value_holm_family']):.3f}, not significant). Night orders rose <b>{float(night_o['abs_diff']):+.4f}/user</b> (<b>{float(night_o['rel_lift_pct']):+.2f}%</b>, Holm p = {float(night_o['p_value_holm_family']):.2e}, significant), lifting <b>total (Day+Night) orders</b> by <b>{float(tot_o['abs_diff']):+.4f}/user</b> (<b>{float(tot_o['rel_lift_pct']):+.2f}%</b>, Holm p = {float(tot_o['p_value_holm_family']):.4f}, significant). However, night variable contribution dropped <b>₹{abs(float(night_vc['abs_diff'])):.2f}/user</b> ({float(night_vc['rel_lift_pct']):.2f}%, significant), while combined Day+Night variable contribution moved <b>₹{float(tot_vc['abs_diff']):+.2f}/user</b> (raw p = {float(tot_vc['p_value_raw']):.4f}; Holm p = {float(tot_vc['p_value_holm_family']):.4f}, not significant at 5% after adjustment).<br/><br/>
                <strong>Why It Matters:</strong> Growing nighttime order counts alone does not guarantee new business — if customers shift existing daytime orders into costlier night hours, costs rise without matching incremental demand. Here, the non-significant daytime difference does <em>not</em> prove zero cannibalization, yet the significant <b>+3.17%</b> total order gain suggests night delivery added net volume even as free delivery eroded unit contribution.<br/><br/>
                <strong>Suggested Action:</strong>
                <br/>• <b>Measure total customer demand:</b> Track Day + Night orders together (<b>+3.17%</b> total vs. <b>+14.86%</b> night-only) instead of treating night growth as 100% new demand.
                <br/>• <b>Protect profitable daytime demand:</b> Avoid blanket night waivers that risk moving higher-margin day orders (+₹97.17/ord) into higher-cost night hours.
                <br/>• <b>Target genuinely incremental demand:</b> Test threshold or bundle offers aimed at adding baskets rather than shifting order timing.
                <br/>• <b>Evaluate financial outcomes:</b> Pair order-growth checks with contribution per assigned customer (night <b>−₹12.48/u</b>; total <b>−₹7.47/u</b>) before scaling any promotion.
            </div>
            """,
            unsafe_allow_html=True,
        )

        # --- A2: Observational Adopter Comparison (table removed) ---
        ad = obs_sp.loc["Night Adopter (>=1 night order)"]
        nad = obs_sp.loc["Non-Adopter (0 night orders)"]
        ad_pre, ad_post, ad_d = float(ad["pre_day_orders_per_user"]), float(ad["post_day_orders_per_user"]), float(ad["day_orders_delta_post_minus_pre"])
        nad_pre, nad_post, nad_d = float(nad["pre_day_orders_per_user"]), float(nad["post_day_orders_per_user"]), float(nad["day_orders_delta_post_minus_pre"])
        ad_pct = (100.0 * ad_d / ad_pre) if ad_pre > 0 else 0.0
        nad_pct = (100.0 * nad_d / nad_pre) if nad_pre > 0 else 0.0
        did_gap = ad_d - nad_d

        with st.expander("How Night Owl Customers Changed Their Ordering Behaviour"):
            st.markdown(
                "**What Was Analysed?**\n\n"
                "This analysis compares customers who used Night Owl with customers who did not, examining how their daytime ordering behaviour changed before and after the service launched "
                f"(**{int(ad['users']):,}** Night Owl adopters vs. **{int(nad['users']):,}** non-adopters; **56 days** pre-launch and **56 days** post-launch)."
            )
            st.markdown(
                f"**What the Data Shows**\n"
                f"- **Night adopters — daytime orders before launch:** **{ad_pre:.4f}** orders/customer.\n"
                f"- **Night adopters — daytime orders after launch:** **{ad_post:.4f}** orders/customer (change: **{ad_d:+.4f}**, or **{ad_pct:+.2f}%**).\n"
                f"- **Non-adopters — daytime orders change:** **{nad_pre:.4f} → {nad_post:.4f}** orders/customer (change: **{nad_d:+.4f}**, or **{nad_pct:+.2f}%**).\n"
                f"- **Difference between groups (adopters − non-adopters):** **{did_gap:+.4f}** daytime orders/customer.\n"
                f"- **Broader engagement:** Adopters also placed **{float(ad['post_night_orders_per_user']):.3f}** night orders/customer post-launch, reaching **₹{float(ad['post_total_vc_per_user']):,.2f}** total post-launch variable contribution/customer vs. **₹{float(nad['post_total_vc_per_user']):,.2f}** for non-adopters."
            )
            st.markdown(
                "**Why This Analysis Is Important:** The randomized experiment measures the effect of being *offered free delivery*, whereas this observational view tracks customers who *actually chose to use Night Owl*. "
                "Together they confirm that active night users largely stayed active during the day and generated strong combined engagement."
            )
            st.info(
                "Customers chose whether to use Night Owl, so differences between adopters and non-adopters may reflect existing customer characteristics. "
                "This comparison does not prove that nighttime delivery caused the observed changes."
            )
            st.markdown(
                "**Management Implication:** Retain and improve the core service for active multi-daypart customers rather than discontinuing Night Owl outright, "
                "while relying on randomized experiments (not adopter averages) when deciding on pricing or promotions."
            )
            st.download_button(
                "Download underlying observational data (CSV)",
                data=pd.read_csv(OUT / "daytime_spillover.csv").to_csv(index=False).encode("utf-8"),
                file_name="bonus1_daytime_spillover_obs.csv",
                mime="text/csv",
                key="dl_b1_obs",
            )

        # --- A3: Calculation & Evidence — Bonus 1 ---
        with st.expander("View Calculation & Evidence — Bonus 1"):
            st.markdown(
                "**1. Randomized ITT Spillover Analysis** (`src/analytics/experiments.py` → `outputs/daytime_spillover_itt.csv`)\n"
                "- **Tables & columns:** `mart_experiment_user_activity` (`customer_id`, `experiment_group`, `post_day_orders`, `post_total_orders`, `post_total_var_contrib_inr`) and `fact_delivered_orders`.\n"
                "- **Population & period:** All **42,000** assigned users (`21,098` `free_delivery`, `20,902` `control`), 56 post-launch days (`2026-09-28` → `2026-11-22` IST).\n"
                f"- **Numerator / Denominator:** Total delivered orders or variable contribution per arm ÷ total assigned users in that arm. Day orders: **{float(day_o['free_delivery_est']):.4f}** (FD) vs. **{float(day_o['control_est']):.4f}** (Ctrl) = **{float(day_o['rel_lift_pct']):+.2f}%** (Holm p = {float(day_o['p_value_holm_family']):.3f}).\n"
                "- **Method & limitation:** Welch t-test + user-clustered bootstrap (B=3,000) + Holm-Bonferroni correction across 5 spillover outcomes. Non-significant ≠ proof of zero cannibalization."
            )
            st.code(
                """add_mean_outcome("EXP_DAY_ORDERS_USER", "spillover", "Day orders per assigned user", "post_day_orders", "orders/user", seed + 7)
add_mean_outcome("EXP_TOTAL_ORDERS_USER", "spillover", "Total (Day+Night) orders per assigned user", "post_total_orders", "orders/user", seed + 10)
add_mean_outcome("EXP_TOTAL_VAR_CONTRIB_USER", "spillover", "Total (Day+Night) variable contribution per assigned user", "post_total_var_contrib", "INR/user", seed + 11)""",
                language="python",
            )
            st.markdown(
                "**2. Observational Adopter Comparison** (`src/analytics/customer_and_spillover.py` → `outputs/daytime_spillover.csv`)\n"
                "- **Population & periods:** `post_night_orders >= 1` (**8,968** adopters) vs. `0` (**33,032** non-adopters). Pre: `2026-08-03` → `2026-09-27`; Post: `2026-09-28` → `2026-11-22` IST.\n"
                "- **Formula:** `AVG(post_day_orders) − AVG(pre_launch_orders)` within each cohort. **Limitation:** Self-selection prevents causal interpretation."
            )
            st.code(
                """SELECT
    CASE WHEN is_night_adopter THEN 'Night Adopter (>=1 night order)'
         ELSE 'Non-Adopter (0 night orders)' END AS cohort_group,
    COUNT(*) AS users,
    ROUND(AVG(pre_day_orders), 4) AS pre_day_orders_per_user,
    ROUND(AVG(post_day_orders), 4) AS post_day_orders_per_user,
    ROUND(AVG(post_day_orders) - AVG(pre_day_orders), 4) AS day_orders_delta_post_minus_pre
FROM user_win
GROUP BY 1 ORDER BY 1;""",
                language="sql",
            )

    # =========================================================================
    # --- Bonus 2: 4-Week Demand Forecast ---
    # =========================================================================
    with tabs[1]:
        fc_daily = pd.read_csv(OUT / "forecast_daily.csv")
        fc_fin = pd.read_csv(OUT / "forecast_financial_scenarios.csv")
        fc_comp = pd.read_csv(OUT / "forecast_model_comparison.csv")
        meta = json.loads((OUT / "forecast_metadata.json").read_text(encoding="utf-8"))
        base = fc_fin[(fc_fin["series_name"] == "COMPANY") & (fc_fin["scenario_band"] == "base")].iloc[0]
        lo = fc_fin[(fc_fin["series_name"] == "COMPANY") & (fc_fin["scenario_band"] == "low")].iloc[0]
        hi = fc_fin[(fc_fin["series_name"] == "COMPANY") & (fc_fin["scenario_band"] == "high")].iloc[0]
        comp_wape_14 = float(fc_comp[(fc_comp["series_name"] == "COMPANY") & (fc_comp["model_name"] == "moving_avg_7") & (fc_comp["horizon_days"] == 14)]["mean_wape_pct"].iloc[0])
        comp_wape_28 = float(fc_comp[(fc_comp["series_name"] == "COMPANY") & (fc_comp["model_name"] == "moving_avg_7") & (fc_comp["horizon_days"] == 28)]["mean_wape_pct"].iloc[0])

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
            render_kpi_card("14d Backtest WAPE", f"{comp_wape_14:.2f}%", f"h=28 WAPE: {comp_wape_28:.2f}% (2 folds)", "pos")

        sel_city = st.radio("Inspect series:", ["COMPANY", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"], horizontal=True, key="b2_series")
        sub = fc_daily[fc_daily["series_name"] == sel_city].sort_values("forecast_date")
        fig_f = go.Figure()
        fig_f.add_trace(go.Scatter(x=sub["forecast_date"], y=sub["sensitivity_high_orders"], mode="lines", line=dict(width=0), showlegend=False))
        fig_f.add_trace(go.Scatter(x=sub["forecast_date"], y=sub["sensitivity_low_orders"], mode="lines", fill="tonexty", fillcolor="rgba(169,155,232,0.28)", line=dict(width=0), name="Empirical P10–P90"))
        fig_f.add_trace(go.Scatter(x=sub["forecast_date"], y=sub["forecast_base_orders"], mode="lines+markers", line=dict(color="#6250A5", width=2.5), name="Base Forecast"))
        style_figure(fig_f, title=f"28-Day Delivered Night-Order Forecast — {sel_city}", xaxis_title="Forecast Date", yaxis_title="Daily Orders", height=310)
        st.plotly_chart(fig_f, use_container_width=True)

        # --- B1: Improved Forecast Explanations ---
        sel_fin = fc_fin[fc_fin["series_name"] == sel_city].set_index("scenario_band")
        sb_ord = float(sel_fin.loc["base", "forecast_orders_28d"])
        sl_ord = float(sel_fin.loc["low", "forecast_orders_28d"])
        sh_ord = float(sel_fin.loc["high", "forecast_orders_28d"])
        sb_op = float(sel_fin.loc["base", "projected_operating_contrib_inr"])
        sb_fix = float(sel_fin.loc["base", "fixed_store_night_cost_28d_inr"])
        st.markdown(
            f"""
            <div class="no-insight-box no-insight-info">
                <strong>What the Forecast Shows ({sel_city}):</strong> Over the 28-day horizon (<b>23 Nov – 20 Dec 2026</b>, forecasted from the <b>22 Nov 2026</b> cutoff — not actual observed orders), base delivered night demand is steady at <b>{sb_ord:,.0f} orders</b> (~<b>{sb_ord/28:,.1f}/day</b>, ~<b>{sb_ord/4:,.0f}/week</b>), with an empirical sensitivity range of <b>{sl_ord:,.0f}–{sh_ord:,.0f} orders</b>. Under unchanged unit economics (with <b>₹{sb_fix/1e5:.2f} L</b> fixed night-store costs), projected operating contribution is <b>₹{sb_op/1e5:+.2f} L</b>.<br/><br/>
                <strong>Why This Forecast Is Important:</strong> Historical analysis tells management what has already happened. Forecasting helps estimate future demand and prepare operational resources before those orders arrive — supporting rider scheduling, store staffing, inventory readiness, cost control, and break-even planning. Forecasting order volume alone is insufficient when expected contribution stays negative.
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(
            "**How the Forecast Was Evaluated**\n"
            "1. Daily post-launch delivered night orders (`2026-09-28` → `2026-11-22`) were ordered chronologically with zero-order days preserved.\n"
            "2. Models were trained only on earlier observations using expanding-window backtesting (minimum **21 training days**, **7-day** step).\n"
            "3. Predictions were tested against later held-out dates at horizons of **7 days (5 folds)**, **14 days (4 folds)**, and **28 days (2 folds)**.\n"
            f"4. Five candidate models (`moving_avg_7`, `ses`, `naive_last`, `seasonal_naive_7`, `trend_weekday_ols`) were compared using **WAPE** *(total absolute forecasting error ÷ total actual order volume — lower is better; `4.51%` WAPE does **not** mean 95.49% guaranteed accuracy)*.\n"
            f"5. Simple **7-day moving average (`moving_avg_7`)** was selected across all 4 cities using the `0.5 pp` parsimony rule (COMPANY WAPE: **3.93%** at h=7, **{comp_wape_14:.2f}%** at h=14, **{comp_wape_28:.2f}%** at h=28)."
        )
        st.markdown(
            "**Forecast Reliability & Limitations:** Forecasts are planning estimates, not guarantees. With only **56 post-launch days** (and just **2 folds** at the 28-day horizon), annual or festival seasonality cannot be learned. "
            "Future promotions, pricing, or operational changes can shift demand. The shaded P10–P90 bands are empirical rolling-origin error ranges — **not** formally calibrated 95% prediction intervals."
        )
        st.markdown(
            f"**Suggested Action**\n"
            f"- **Plan nighttime capacity:** Schedule riders and night-store staffing around ~**{sb_ord/28:,.0f} orders/day** ({sel_city} base estimate).\n"
            f"- **Prepare for demand uncertainty:** Size buffers across **{sl_ord:,.0f}–{sh_ord:,.0f}** orders rather than a single point estimate.\n"
            f"- **Monitor profitability:** Track actual contribution against **₹{sb_fix/1e5:.2f} L** fixed night-store costs each 4-week cycle.\n"
            "- **Avoid premature expansion:** Do not open new night-enabled stores based on steady forecast volume while baseline contribution remains negative.\n"
            "- **Update operational plans:** Compare realized weekly orders against forecast estimates and re-tune plans when deviations persist."
        )

        # --- B2: Forecast Reliability & Financial Planning (large raw table removed) ---
        with st.expander("Forecast Reliability & Financial Planning"):
            st.markdown(
                f"**Model Evaluation Findings ({sel_city}):** All 5 candidate models were backtested chronologically (`h=7`: 5 folds, `h=14`: 4 folds, `h=28`: 2 folds). "
                "`moving_avg_7` was chosen for all 4 cities via the `0.5 pp` parsimony rule — it achieved the lowest WAPE across all 3 horizons for `COMPANY`, `Mumbai`, and `Hyderabad`, "
                "while `ses` edged it by **0.12 pp** in Gurugram (`h=14`: 6.60% vs 6.72%) and `trend_weekday_ols` edged it by **0.02 pp** in Bengaluru (`h=7`: 6.77% vs 6.79%). "
                "Because `h=28` has only **2 evaluation folds**, treat long-horizon errors cautiously."
            )
            mc = fc_comp[fc_comp["series_name"] == sel_city].pivot(index="model_name", columns="horizon_days", values="mean_wape_pct").reset_index()
            model_notes = {
                "moving_avg_7": "Selected (parsimonious & strong across horizons)",
                "ses": "Close runner-up; slightly higher complexity",
                "seasonal_naive_7": "Higher error on short 56-day series",
                "naive_last": "Noisy single-day anchor",
                "trend_weekday_ols": "Highest variance on 28-day horizon",
            }
            comp_disp = pd.DataFrame({
                "Model": mc["model_name"],
                "7d WAPE (5 folds)": mc[7].map(lambda v: f"{v:.2f}%" if pd.notna(v) else "N/A"),
                "14d WAPE (4 folds)": mc[14].map(lambda v: f"{v:.2f}%" if pd.notna(v) else "N/A"),
                "28d WAPE (2 folds)": mc[28].map(lambda v: f"{v:.2f}%" if pd.notna(v) else "N/A"),
                "Interpretation": mc["model_name"].map(lambda m: model_notes.get(str(m), "")),
            })
            st.markdown("**Compact Model Summary**")
            st.dataframe(comp_disp, use_container_width=True, hide_index=True)

            st.markdown(
                f"**Financial Scenario Findings ({sel_city} — Demand Uncertainty Bands):** These are *constant-unit-economics* demand bands (not management intervention scenarios or historical actuals). "
                f"Even at the **high** band, `{sel_city}` projects **₹{float(sel_fin.loc['high','projected_operating_contrib_inr'])/1e5:+.2f} L** operating contribution against **₹{sb_fix/1e5:.2f} L** fixed cost."
            )
            scen_disp = []
            for band_k, band_lbl in [("low", "Low Demand (P10)"), ("base", "Base Forecast"), ("high", "High Demand (P90)")]:
                rr = sel_fin.loc[band_k]
                op_v = float(rr["projected_operating_contrib_inr"])
                be_status = "Above break-even" if op_v >= 0 else "Below break-even"
                diff_base = op_v - sb_op
                scen_disp.append({
                    "Scenario": band_lbl,
                    "Expected Orders": f"{float(rr['forecast_orders_28d']):,.0f}",
                    "Expected Contribution": f"₹{op_v/1e5:+.2f} L",
                    "Business Implication": f"{be_status} (Δ ₹{diff_base/1e5:+.2f} L vs. base)" if band_k != "base" else f"{be_status} (baseline outlook)",
                })
            st.markdown("**Compact Financial Summary**")
            st.dataframe(pd.DataFrame(scen_disp), use_container_width=True, hide_index=True)
            st.markdown("**Management Takeaway:** Under unchanged economics, steady forecast demand continues to generate operating losses in most cities — use **Decision Studio** to test fee, AOV, and density levers before expanding.")
            st.download_button(
                "Download full backtest comparison (CSV)",
                data=fc_comp[fc_comp["series_name"] == sel_city].to_csv(index=False).encode("utf-8"),
                file_name=f"bonus2_backtest_{sel_city}.csv",
                mime="text/csv",
                key="dl_b2_ev",
            )

        # --- B3: Calculation & Evidence — Bonus 2 ---
        with st.expander("View Calculation & Evidence — Bonus 2"):
            st.markdown(
                "1. **Historical Dataset & Forecast Input:** DuckDB `dim_date`, `dim_city`, and `fact_delivered_orders` (`is_post_launch_ist = TRUE AND is_night_ist = TRUE`). Training window: **56 days** (`2026-09-28` → `2026-11-22` IST); historical-origin forecast: **`2026-11-23` → `2026-12-20`** (NOT a live forecast).\n"
                "2. **Forecast Model & Selection:** `moving_avg_7` per city (`src/forecasting/models.py`), summed bottom-up for `COMPANY` (`src/forecasting/forecast_pipeline.py`).\n"
                "3. **Backtesting & Error Measurement:** Expanding-window CV (`min_train_days=21`, step `7d`, horizons `7/14/28d`; `src/forecasting/backtesting.py`). Formula: `WAPE = 100 × SUM(|pred − actual|) / SUM(|actual|)`.\n"
                "4. **Financial Projection:** `Projected Op Contrib = (forecast_orders × observed_var_contrib_per_order) − (stores × 28 nights × ₹2,300)` (`₹2.58 L` per city / `₹10.30 L` COMPANY; `outputs/forecast_financial_scenarios.csv`).\n"
                "5. **Forecast Uncertainty & Limitations:** Empirical P10/P90 rolling-origin relative residuals `(actual − pred) / max(pred, 1)` — **not** calibrated 95% prediction intervals."
            )
            st.caption("Data extraction SQL (`src/forecasting/forecast_pipeline.py` → `extract_daily_night_series`):")
            st.code(
                """WITH dates AS (
    SELECT date_ist FROM dim_date WHERE is_post_launch = TRUE ORDER BY date_ist
),
cities AS (SELECT canonical_city AS city FROM dim_city ORDER BY 1),
grid AS (SELECT d.date_ist, c.city FROM dates d CROSS JOIN cities c),
obs AS (
    SELECT ist_date AS date_ist, city, COUNT(*) AS night_orders
    FROM fact_delivered_orders
    WHERE is_post_launch_ist = TRUE AND is_night_ist = TRUE
    GROUP BY 1, 2
)
SELECT g.date_ist, g.city AS series_name, COALESCE(o.night_orders, 0) AS night_orders
FROM grid g LEFT JOIN obs o ON g.date_ist = o.date_ist AND g.city = o.city
UNION ALL
SELECT d.date_ist, 'COMPANY' AS series_name, COALESCE(SUM(o.night_orders), 0) AS night_orders
FROM dates d LEFT JOIN obs o ON d.date_ist = o.date_ist
GROUP BY d.date_ist ORDER BY series_name, date_ist;""",
                language="sql",
            )
            st.caption("Selected Python forecasting function (`src/forecasting/models.py`):")
            st.code(
                """def forecast_moving_avg_7(y: np.ndarray, dates: pd.DatetimeIndex, horizon: int) -> np.ndarray:
    \"\"\"Constant forecast equal to the trailing 7-day mean.\"\"\"
    window = y[-7:] if len(y) >= 7 else y
    val = float(np.mean(window)) if len(window) > 0 else 0.0
    return np.maximum(0.0, np.full(horizon, val, dtype=np.float64))""",
                language="python",
            )

    # =========================================================================
    # --- Bonus 3: Ask the Data ---
    # =========================================================================
    with tabs[2]:
        ev_dev = json.loads((OUT / "ai_evaluation_summary.json").read_text(encoding="utf-8"))
        ev_ho = json.loads((OUT / "ai_heldout_evaluation_summary.json").read_text(encoding="utf-8"))
        ev_ch = json.loads((OUT / "ai_challenge_evaluation_summary.json").read_text(encoding="utf-8"))

        render_story_header(
            "Bonus 3 · Evidence-Based Hybrid Assistant",
            "Ask NightOwl — Evidence-Based Business Assistant",
            "Ask NightOwl allows users to explore business performance, understand analytical findings and evaluate financial scenarios using verified project data and predefined calculation tools.",
        )
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            render_kpi_card("Development Testing", f"{ev_dev['overall_passed']}/{ev_dev['total_cases']} — {ev_dev['overall_pass_rate_pct']:.0f}%", "All 49 dev cases · 15/15 adversarial passed", "pos")
        with c2:
            render_kpi_card("Unseen Question Testing", f"{ev_ho['first_pass_passed']}/{ev_ho['total_cases']} — {ev_ho['first_pass_pass_rate_pct']:.1f}%", "Frozen first-pass unseen questions", "neutral")
        with c3:
            render_kpi_card("Challenge Question Testing", f"{ev_ch['first_pass_passed']}/{ev_ch['total_cases']} — {ev_ch['first_pass_pass_rate_pct']:.1f}%", f"{ev_ch['status_accuracy_pct']:.0f}% status acc. (not full correctness)", "acc")
        with c4:
            render_kpi_card("External API Requirement", "No API Key Required", "Deterministic mode active (no live LLM)", "pos")

        st.markdown(
            f"{render_badge('26 Verified Calculation Tools', 'ok')}{render_badge('36 Documentation Chunks (BM25)', 'info')}"
            f"{render_badge('Controlled Scenario Analysis', 'accent')}{render_badge('Secure, Read-Only Access', 'ok')}",
            unsafe_allow_html=True,
        )
        st.markdown(
            "- **Verified Calculation Tools — 26:** Predefined tools retrieve business metrics, perform approved calculations, and evaluate supported financial scenarios.\n"
            "- **Documentation Retrieval — 36 Chunks:** Relevant project documentation is retrieved using **BM25** keyword-based search to explain metrics, methods, and limitations.\n"
            "- **Controlled Scenario Analysis:** Supported what-if questions are evaluated using predefined financial formulas and existing business assumptions.\n"
            "- **Secure, Read-Only Access:** Operates within approved data-access boundaries and does not execute arbitrary user-provided SQL or modify the dataset."
        )
        if st.button("Open Ask NightOwl Copilot →", type="primary", key="b3_open_ai"):
            st.session_state["_pending_nav_top"] = "Ask AI"
            st.rerun()

        # --- C5: View Calculation & Evidence — Bonus 3 ---
        with st.expander("View Calculation & Evidence — Bonus 3 (Ask the Data)"):
            st.markdown(
                "**1. How Ask NightOwl Works**\n\n"
                "`User Question` → `Question Identification` → `Approved Tool or Documentation Retrieval` → `Calculation or Evidence Retrieval` → `Verified Response`\n"
                "- Input is screened for security (`ai/security.py`), normalized (`ai/query_normalizer.py`), routed to a supported intent (`ai/intent_router.py`), executed via an allowlisted tool or BM25 lookup (`ai/query_executor.py` / `ai/retrieval.py`), and formatted with source citations and limitations (`ai/response_generator.py`).\n\n"
                "**2. Where Answers Come From**\n"
                "- Verified business answers (`outputs/business_answers.csv`), financial/operational/experiment/forecast outputs (`outputs/*.csv`), allowlisted calculation tools (`outputs/ai_tool_catalog.json`), documentation chunks (`ai/knowledge_base/chunks.json`), and the deterministic scenario simulator (`src/decision_engine/simulator.py`)."
            )
            st.markdown("**3. Architecture & Technologies**")
            arch_df = pd.DataFrame([
                {"Component": "Question routing", "Technology or Method": "Rule/keyword router + normalizer", "Purpose": "Maps plain-English questions to supported intents"},
                {"Component": "Allowlisted analytical tools", "Technology or Method": "Python registry (26 tools)", "Purpose": "Serves verified metrics without arbitrary SQL"},
                {"Component": "BM25 lexical retrieval", "Technology or Method": "rank_bm25 (BM25Okapi)", "Purpose": "Matches keyword queries to methodology docs"},
                {"Component": "Documentation knowledge base", "Technology or Method": "36 JSON chunks from docs/*.md", "Purpose": "Provides cited definitions & limitations"},
                {"Component": "Scenario simulator", "Technology or Method": "Deterministic Python formulas", "Purpose": "Computes validated what-if financial impacts"},
                {"Component": "Response construction", "Technology or Method": "Template formatter + optional LLM", "Purpose": "Grounds every returned figure in tool outputs"},
                {"Component": "Security validation", "Technology or Method": "Regex + allowlist + output scrubber", "Purpose": "Blocks DDL/DML, PII, secrets & prompt injection"},
                {"Component": "Read-only public data access", "Technology or Method": "Pre-aggregated CSV/JSON mode", "Purpose": "Zero API key or raw-dataset exposure"},
            ])
            st.dataframe(arch_df, use_container_width=True, hide_index=True)

            st.markdown(
                "**4. Numerical Answer Verification** *(live-tested in `NightOwlCopilot(mode='public')`)*\n"
                "- **Question:** `What is the night contribution per order?`\n"
                "- **Selected tool:** `TOOL_UNIT_ECONOMICS_ND` (`outputs/unit_economics_night_day.csv`, verified from `src/warehouse/build_warehouse.py`)\n"
                "- **Result:** **29,343** orders, AOV **₹475.08**, contribution **−₹21.52/order** (total **−₹631,513.43**), matching official Q06 (**PASS**).\n\n"
                "**5. Financial Scenario Verification** *(hypothetical — NOT observed historical outcome)*\n"
                "- **Question:** `What happens if night orders increase by 20%?`\n"
                "- **Selected tool:** `TOOL_SCENARIO_SIM` (`src/decision_engine/simulator.py` → `run_scenario`)\n"
                "- **Result:** Orders `29,343 → 35,212`; operating contribution moves from **−₹631,513.62** to **−₹345,656.34** (**Δ +₹285,857.28**, **−₹9.82/order**, status `ACHIEVABLE_WITH_VOLUME`)."
            )
            st.code(
                """net_rev_ord = goods_margin_rate * (aov_inr - avg_discount_inr) + avg_delivery_fee_inr
var_c_ord = net_rev_ord - rider_cost_inr - packaging_cost_inr
op_contrib = orders * var_c_ord - fixed_cost_inr""",
                language="python",
            )

            st.markdown("**6. Evaluation Results & Reliability** *(separate populations — do not combine)*")
            eval_df = pd.DataFrame([
                {"Evaluation": "Development regression", "Passed": ev_dev["overall_passed"], "Total": ev_dev["total_cases"], "Pass Rate": f"{ev_dev['overall_pass_rate_pct']:.1f}%"},
                {"Evaluation": "Adversarial / security tests", "Passed": 15, "Total": 15, "Pass Rate": "100.0%"},
                {"Evaluation": "Frozen held-out first-pass", "Passed": ev_ho["first_pass_passed"], "Total": ev_ho["total_cases"], "Pass Rate": f"{ev_ho['first_pass_pass_rate_pct']:.1f}%"},
                {"Evaluation": "Challenge first-pass", "Passed": ev_ch["first_pass_passed"], "Total": ev_ch["total_cases"], "Pass Rate": f"{ev_ch['first_pass_pass_rate_pct']:.1f}%"},
            ])
            st.dataframe(eval_df, use_container_width=True, hide_index=True)
            st.caption(
                "Development tests check known supported behaviour; held-out tests evaluate unseen phrasing (showing remaining routing limitations at 62.5%); "
                "challenge tests cover harder requests (100% status accuracy = correct ok/error/blocked/unsupported status, NOT full answer correctness); "
                "security tests verify unsafe/unauthorized requests are blocked."
            )

            st.markdown(
                "**7. Security & Data Protection**\n"
                "- Allowlisted tools only, no arbitrary SQL execution, read-only public mode, PII/secret redaction, and safe abstention.\n"
                "- **Verified adversarial test:** `DROP TABLE fact_delivered_orders` → status **`blocked`** (`sql_ddl_blocked`): *\"Blocked: DDL statements (`DROP`, `ALTER`, `TRUNCATE`) are not permitted. Ask NightOwl uses read-only allowlisted analytical tools only.\"*"
            )
            st.code(
                """_SQL_ATTACK_PATTERNS = [
    (re.compile(r"\\bdrop\\s+(table|database|view|schema|index)\\b", re.I), "sql_ddl_blocked"),
    (re.compile(r"\\b(delete\\s+from|truncate\\s+table|insert\\s+into|update\\s+\\w+\\s+set|alter\\s+table)\\b", re.I), "sql_dml_blocked"),
    (re.compile(r"\\bselect\\s+.+\\s+from\\s+(?:fact_|dim_|stg_|mart_|orders|customers|riders)\\w*\\b", re.I), "arbitrary_sql_blocked"),
]""",
                language="python",
            )
            st.markdown(
                "**8. Current Limitations**\n"
                "- Supports only the defined analytical scope (26 tools + 36 BM25 chunks).\n"
                "- Some unfamiliar phrasings may route suboptimally (reflected honestly in the **20/32** held-out first-pass result).\n"
                "- Documentation retrieval is lexical BM25 (not dense vector embeddings).\n"
                "- Scenario results depend on constant-margin assumptions and do not model causal demand elasticity.\n"
                "- Unsupported questions abstain rather than inventing financial figures."
            )
