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
        with st.expander("View Query & Methodology — Bonus 1 (Daytime Behaviour)"):
            st.markdown(
                """
                **Two distinct analyses are preserved and NOT conflated:**
                - **Primary Causal Analysis (Displayed Above — ITT Spillover):** Compares `free_delivery` (n=21,098) vs. `control` (n=20,902) across all 42,000 assigned users (`src/analytics/experiments.py` → `outputs/daytime_spillover_itt.csv`). Welch t-test + user-clustered bootstrap (B=3,000) + Holm-Bonferroni correction across 5 spillover outcomes.
                - **Direct Observational Night-User Comparison (Table Expander Above):** Compares `Night Adopter (≥1 night order)` (n=8,968) vs. `Non-Adopter (0 night orders)` (n=33,032) over pre-launch (2026-08-03..2026-09-27) vs. post-launch (2026-09-28..2026-11-22 IST) 56-day windows (`src/analytics/customer_and_spillover.py` → `outputs/daytime_spillover.csv`).
                - **Data sources:** DuckDB tables `mart_experiment_user_activity` and `fact_delivered_orders`.
                - **Numerator / Denominator:** Average daytime delivered orders, gross GMV, and variable contribution per user in each cohort (`SUM(...) / COUNT(users)`).
                - **Interpretation:** Randomized ITT daytime order lift is `+0.95%` (Holm p=0.319, non-significant). Observationally, Night Adopters moved `3.4539 → 3.4391` day orders/user (`−0.0148`) vs. Non-Adopters `3.3991 → 3.4373` (`+0.0382`).
                - **Limitations:** Non-significant ITT is **not** proof of zero cannibalization; observational adopters self-select and cannot establish causality.
                """
            )
            st.caption("Actual DuckDB SQL from `src/analytics/customer_and_spillover.py` (observational adopter vs. non-adopter comparison):")
            st.code(
                """WITH user_win AS (
    SELECT
        a.customer_id,
        (a.post_night_orders >= 1) AS is_night_adopter,
        a.pre_launch_orders AS pre_day_orders,
        a.post_day_orders,
        COALESCE(pd.post_day_gmv, 0.0) AS post_day_gmv,
        COALESCE(pd.post_day_vc, 0.0) AS post_day_vc,
        a.post_night_orders
    FROM mart_experiment_user_activity a
    LEFT JOIN (
        SELECT customer_id,
               CAST(SUM(gmv_inr) AS DOUBLE) AS post_day_gmv,
               CAST(SUM(variable_contribution_inr) AS DOUBLE) AS post_day_vc
        FROM fact_delivered_orders
        WHERE is_post_launch_ist = TRUE AND is_night_ist = FALSE
        GROUP BY 1
    ) pd USING (customer_id)
)
SELECT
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
        with st.expander("View Query & Methodology — Bonus 2 (4-Week Demand Forecast)"):
            st.markdown(
                """
                - **Forecast target:** `daily_delivered_night_orders` (post-launch IST, zero-order days preserved via `dim_date × dim_city` grid).
                - **Historical training window:** 56 days (`2026-09-28` → `2026-11-22` IST); forecast origin `2026-11-22`; forecast horizon `2026-11-23` → `2026-12-20` (28 days).
                - **Selected model:** `moving_avg_7` for all 4 cities (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`); coherent bottom-up sum for `COMPANY`.
                - **Backtesting methodology:** Expanding-window chronological CV (`min_train_days=21`, step 7 days) across horizons `h=7, 14, 28` (`src/forecasting/backtesting.py`). Parsimony rule selects simplest model within `0.5 pp` of best `h=14` WAPE.
                - **Evaluation metrics:** MAE, RMSE, WAPE, and Bias (COMPANY `moving_avg_7` `h=14` WAPE: **3.96%**, `h=28` WAPE: **4.51%** over 2 folds).
                - **Uncertainty methodology:** Empirical P10 / P90 quantiles of rolling-origin relative residuals `(actual − pred) / max(pred, 1)`. These are sensitivity bands, **not** calibrated 95% prediction intervals.
                - **Repository source:** `src/forecasting/forecast_pipeline.py`, `src/forecasting/backtesting.py`, `src/forecasting/models.py`.
                """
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
            st.caption("Selected Python forecasting function (`src/forecasting/models.py` — modeling runs in Python, not SQL):")
            st.code(
                """def forecast_moving_avg_7(y: np.ndarray, dates: pd.DatetimeIndex, horizon: int) -> np.ndarray:
    \"\"\"Constant forecast equal to the trailing 7-day mean.\"\"\"
    window = y[-7:] if len(y) >= 7 else y
    val = float(np.mean(window)) if len(window) > 0 else 0.0
    return np.maximum(0.0, np.full(horizon, val, dtype=np.float64))""",
                language="python",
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
        with st.expander("View Calculation & Evidence — Bonus 3 (Ask the Data)"):
            st.markdown(
                """
                - **Architecture:** Deterministic hybrid pipeline (`ai/security.py` → `ai/query_normalizer.py` → `ai/intent_router.py` → `ai/query_executor.py` / `ai/retrieval.py` → `ai/response_generator.py`).
                - **Tool catalog:** 26 allowlisted analytical tools registered in `outputs/ai_tool_catalog.json` (read-only public aggregate CSVs/JSONs; no arbitrary SQL execution).
                - **Knowledge retrieval:** 36 curated chunks indexed via lexical BM25 (`ai/knowledge_base/chunks.json`) referencing `docs/*.md`.
                - **Evaluation evidence:** Dev regression (`outputs/ai_evaluation_summary.json`: {dev_p}/{dev_t}), held-out first-pass (`outputs/ai_heldout_evaluation_summary.json`: {ho_p}/{ho_t}), challenge first-pass (`outputs/ai_challenge_evaluation_summary.json`: {ch_p}/{ch_t}).
                - **Scope & limitations:** Every live answer exposes its exact `tool_id`, `execution_mode`, `sql_ref`, `evidence_references`, and `limitations` inside an expandable panel. Operates deterministically without requiring any external API key or exposing secrets/hidden reasoning.
                """.format(
                    dev_p=ev_dev["overall_passed"],
                    dev_t=ev_dev["total_cases"],
                    ho_p=ev_ho["first_pass_passed"],
                    ho_t=ev_ho["total_cases"],
                    ch_p=ev_ch["first_pass_passed"],
                    ch_t=ev_ch["total_cases"],
                )
            )
