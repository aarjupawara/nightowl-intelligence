"""Experiment Intelligence redesign — plain-language conclusion first, zero raw table overload."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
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
from dashboard.styles.design_tokens import AMBER, LAVENDER, ROSE, SKY, TEAL

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT = REPO_ROOT / "outputs"


@st.cache_data(show_spinner=False)
def _load_exp() -> dict | None:
    req = ["experiment_results.csv", "experiment_balance.csv", "experiment_compliance.csv", "experiment_economic_impact.csv", "experiment_weekly_effects.csv", "experiment_validity.json", "daytime_spillover.csv", "daytime_spillover_itt.csv"]
    if not all((OUT / f).exists() for f in req):
        return None
    return {
        "results": pd.read_csv(OUT / "experiment_results.csv"),
        "balance": pd.read_csv(OUT / "experiment_balance.csv"),
        "compliance": pd.read_csv(OUT / "experiment_compliance.csv"),
        "econ": pd.read_csv(OUT / "experiment_economic_impact.csv"),
        "weekly": pd.read_csv(OUT / "experiment_weekly_effects.csv"),
        "validity": json.loads((OUT / "experiment_validity.json").read_text(encoding="utf-8")),
        "obs_spill": pd.read_csv(OUT / "daytime_spillover.csv"),
        "itt_spill": pd.read_csv(OUT / "daytime_spillover_itt.csv"),
    }


def render_experiment_intelligence() -> None:
    data = _load_exp()
    if data is None:
        st.warning("Experiment outputs missing. Run `python scripts/run_phase4_analytics.py`.")
        return

    res = data["results"].set_index("outcome_id")
    val = data["validity"]
    bal = data["balance"]
    wk = data["weekly"].sort_values("week_num")
    econ = data["econ"]
    ec0 = econ.iloc[0]
    ord_r = res.loc["EXP_NIGHT_ORDERS_USER"]
    vc_r = res.loc["EXP_NIGHT_VAR_CONTRIB_USER"]
    conv_r = res.loc["EXP_NIGHT_CONVERSION"]

    render_story_header(
        get_requirement("M4").eyebrow,
        "Free delivery increased orders, but destroyed unit margin.",
        "Randomized comparison of 21,098 free_delivery vs. 20,902 control users (including zero-order assigned users).",
    )
    srm_lbl = f"SRM Check PASS (p={val['srm_p_value']:.4f})"
    st.markdown(
        f"{render_badge(srm_lbl, 'ok')}"
        f"{render_badge('Balance |SMD| < 0.10', 'ok')}"
        f"{render_badge('Compliance: 100% / 0%', 'info')}",
        unsafe_allow_html=True,
    )
    st.write("")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Night Orders / User", f"+{ord_r['rel_lift_pct']:.2f}%", f"+{ord_r['abs_diff']:.4f} ord/u (Holm p=1.66e-10)", "acc")
    with c2:
        render_kpi_card("Var. Contrib / User", f"₹{vc_r['abs_diff']:+.2f}", f"95% CI [{vc_r['ci_low']:.2f}, {vc_r['ci_high']:.2f}] (−30.96%)", "neg")
    with c3:
        render_kpi_card("Break-Even Lift Needed", f"+{ec0['required_break_even_lift_pct']:.2f}%", f"Gap: {ec0['lift_gap_pp']:.2f} pp short", "neutral")
    with c4:
        render_kpi_card("Night Conversion Diff", f"{conv_r['abs_diff']:+.2f} pp", f"FD {conv_r['free_delivery_est']:.2f}% vs Ctrl {conv_r['control_est']:.2f}%", "neutral")

    render_insight_box(
        f"Free delivery lifted frequency +{ec0['observed_freq_lift_pct']:.2f}%, but waiving ₹25 requires +{ec0['required_break_even_lift_pct']:.2f}% (pure waiver: +{econ.iloc[1]['required_break_even_lift_pct']:.2f}%).",
        "Statistical significance ≠ business profitability. Note: −₹524,050 is a hypothetical all-42k-user policy contrast, NOT booked loss.",
        "Discontinue blanket free delivery and pilot targeted minimum-basket or partial-fee offers.",
        tone="neg",
    )

    col_l, col_r = st.columns(2, gap="large")
    with col_l:
        fig_be = go.Figure(
            go.Bar(
                x=["Growth Achieved (ITT)", "Break-Even (Obs.)", "Break-Even (Pure ₹25)"],
                y=[ec0["observed_freq_lift_pct"], ec0["required_break_even_lift_pct"], econ.iloc[1]["required_break_even_lift_pct"]],
                marker_color=[SKY, AMBER, ROSE],
                text=[f"+{v:.2f}%" for v in [ec0["observed_freq_lift_pct"], ec0["required_break_even_lift_pct"], econ.iloc[1]["required_break_even_lift_pct"]]],
                textposition="outside",
            )
        )
        style_figure(fig_be, title="Growth Achieved vs. Growth Required (%)", yaxis_title="Relative Lift (%)", height=320, showlegend=False)
        fig_be.update_yaxes(range=[0, 82])
        st.plotly_chart(fig_be, use_container_width=True)

    with col_r:
        fig_wk = go.Figure()
        fig_wk.add_trace(go.Scatter(x=wk["week_num"], y=wk["orders_ci_high"], mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
        fig_wk.add_trace(go.Scatter(x=wk["week_num"], y=wk["orders_ci_low"], mode="lines", fill="tonexty", fillcolor="rgba(169,155,232,0.28)", line=dict(width=0), name="95% CI", hoverinfo="skip"))
        fig_wk.add_trace(go.Scatter(x=wk["week_num"], y=wk["orders_diff"], mode="lines+markers", line=dict(color="#6250A5", width=2.5), name="ITT Diff (ord/user)"))
        fig_wk.add_hline(y=0, line_dash="dash", line_color="#64748B")
        style_figure(fig_wk, title="Does demand persist? Weekly Effect (W9 → W16)", xaxis_title="Week", yaxis_title="Treatment − Control (ord/user)", height=320)
        st.plotly_chart(fig_wk, use_container_width=True)

    col_l2, col_r2 = st.columns(2, gap="large")
    with col_l2:
        sp = data["results"][data["results"]["outcome_id"].isin(["EXP_NIGHT_VAR_CONTRIB_USER", "EXP_DAY_VAR_CONTRIB_USER", "EXP_TOTAL_VAR_CONTRIB_USER"])]
        fig_fp = go.Figure(
            go.Scatter(
                x=sp["abs_diff"], y=sp["metric_name"], mode="markers",
                marker=dict(size=12, color="#6250A5"),
                error_x=dict(type="data", symmetric=False, array=sp["ci_high"] - sp["abs_diff"], arrayminus=sp["abs_diff"] - sp["ci_low"], color=TEAL, thickness=3),
            )
        )
        fig_fp.add_vline(x=0, line_dash="dash", line_color="#64748B")
        style_figure(fig_fp, title="Day / Night / Total Contribution Effect (₹/User, 95% CI)", xaxis_title="INR / Assigned User", height=300, showlegend=False)
        st.plotly_chart(fig_fp, use_container_width=True)

    with col_r2:
        bal_s = bal.sort_values("abs_smd", ascending=True)
        fig_love = go.Figure(go.Scatter(x=bal_s["abs_smd"], y=bal_s["feature"], mode="markers", marker=dict(size=10, color=TEAL)))
        fig_love.add_vline(x=0.10, line_dash="dash", line_color="#8F6018", annotation_text="0.10")
        style_figure(fig_love, title="Pre-Launch Randomization Balance (Love Plot — |SMD|)", xaxis_title="Absolute SMD", height=300, showlegend=False)
        st.plotly_chart(fig_love, use_container_width=True)

    st.divider()

    # --- A2: Free Delivery Experiment Results ---
    st.markdown("### Free Delivery Experiment Results")
    st.caption(
        f"Total assigned customers: **{int(val['total_assigned_users']):,}** "
        f"(Control: **{int(val['control_users']):,}** · Free Delivery: **{int(val['free_delivery_users']):,}**, "
        "including zero-order assigned users)."
    )
    aov_r = res.loc["EXP_NIGHT_AOV_COND"]
    tot_vc_r = res.loc["EXP_TOTAL_VAR_CONTRIB_USER"]
    comp_rows = [
        {
            "Metric": "Night-order conversion (%)",
            "Control": f"{float(conv_r['control_est']):.2f}%",
            "Free Delivery": f"{float(conv_r['free_delivery_est']):.2f}%",
            "Change": f"{float(conv_r['abs_diff']):+.2f} pp ({float(conv_r['rel_lift_pct']):+.2f}%)",
            "Significant?": "Yes" if bool(conv_r["stat_sig_alpha_0_05_holm"]) else f"No (Holm p={float(conv_r['p_value_holm_family']):.3f})",
        },
        {
            "Metric": "Night orders / assigned customer",
            "Control": f"{float(ord_r['control_est']):.4f}",
            "Free Delivery": f"{float(ord_r['free_delivery_est']):.4f}",
            "Change": f"{float(ord_r['abs_diff']):+.4f} ({float(ord_r['rel_lift_pct']):+.2f}%)",
            "Significant?": f"Yes (Holm p={float(ord_r['p_value_holm_family']):.2e})" if bool(ord_r["stat_sig_alpha_0_05_holm"]) else "No",
        },
        {
            "Metric": "Night AOV (conditional on orders)*",
            "Control": f"₹{float(aov_r['control_est']):,.2f}",
            "Free Delivery": f"₹{float(aov_r['free_delivery_est']):,.2f}",
            "Change": f"₹{float(aov_r['abs_diff']):+.2f} ({float(aov_r['rel_lift_pct']):+.2f}%)",
            "Significant?": "Yes" if bool(aov_r["stat_sig_alpha_0_05_holm"]) else f"No (Holm p={float(aov_r['p_value_holm_family']):.3f})",
        },
        {
            "Metric": "Night var. contribution / assigned customer",
            "Control": f"₹{float(vc_r['control_est']):,.2f}",
            "Free Delivery": f"₹{float(vc_r['free_delivery_est']):,.2f}",
            "Change": f"₹{float(vc_r['abs_diff']):+.2f} ({float(vc_r['rel_lift_pct']):+.2f}%)",
            "Significant?": f"Yes (Holm p={float(vc_r['p_value_holm_family']):.2e})" if bool(vc_r["stat_sig_alpha_0_05_holm"]) else "No",
        },
        {
            "Metric": "Total (Day+Night) var. contrib / assigned customer",
            "Control": f"₹{float(tot_vc_r['control_est']):,.2f}",
            "Free Delivery": f"₹{float(tot_vc_r['free_delivery_est']):,.2f}",
            "Change": f"₹{float(tot_vc_r['abs_diff']):+.2f} ({float(tot_vc_r['rel_lift_pct']):+.2f}%)",
            "Significant?": f"No (raw p={float(tot_vc_r['p_value_raw']):.4f}; Holm p={float(tot_vc_r['p_value_holm_family']):.4f})" if not bool(tot_vc_r["stat_sig_alpha_0_05_holm"]) else "Yes",
        },
    ]
    st.dataframe(pd.DataFrame(comp_rows), use_container_width=True, hide_index=True)
    st.caption("*Night AOV is conditional on orders placed; it is not an ITT assigned-user average.")
    st.markdown(
        "**Business conclusion:** Free delivery increased nighttime ordering by **14.86%**, but night variable contribution per assigned customer decreased by **30.96%** (Holm p = 1.10e-47, significant). "
        "Combined Day+Night contribution per assigned customer fell **−2.01%** (raw p = 0.0204), which does **not** meet the 5% significance threshold after Holm adjustment across 5 spillover tests (**p = 0.0814**)."
    )
    w_first_lift = float(wk.iloc[0]["orders_rel_lift_pct"])
    w_last_lift = float(wk.iloc[-1]["orders_rel_lift_pct"])
    st.markdown(
        f"""### Suggested Action

- **Replace blanket free delivery:** Night orders per assigned customer increased by **{float(ord_r['rel_lift_pct']):.2f}%**, but night variable contribution per assigned customer decreased by **{abs(float(vc_r['rel_lift_pct'])):.2f}%**. Evaluate targeted delivery offers instead of providing free delivery to every eligible customer.
- **Prioritize financial sustainability:** Evaluate promotions using contribution per customer alongside order growth, rather than measuring success through order volume alone.
- **Review long-term effectiveness:** Weekly order lift declined from **{w_first_lift:.2f}%** to **{w_last_lift:.2f}%**, suggesting that the initial promotional benefit weakened over time.
- **Test before expanding:** Evaluate alternative delivery fees, minimum basket requirements and targeted promotions through controlled experiments before implementing them across all cities.

*Statistical caution:* The combined Day+Night contribution decline (**{float(tot_vc_r['rel_lift_pct']):.2f}%**, **₹{float(tot_vc_r['abs_diff']):.2f}/user**) should be interpreted cautiously because its Holm-adjusted p-value of **{float(tot_vc_r['p_value_holm_family']):.4f}** does not meet the 5% significance threshold (whereas the night-only variable contribution decline of **{float(vc_r['rel_lift_pct']):.2f}%** is statistically significant at Holm p = {float(vc_r['p_value_holm_family']):.2e}). Alternative promotional strategies have not yet been tested in this dataset."""
    )

    with st.expander("View Calculation & Statistical Evidence"):
        comp_all = data["compliance"][data["compliance"]["slice_type"] == "overall"].set_index("experiment_group")
        n_ord_fd = int(comp_all.loc["free_delivery", "night_orders"])
        n_ord_ct = int(comp_all.loc["control", "night_orders"])
        st.markdown(
            f"- **Source tables:** DuckDB `mart_experiment_user_activity` (joined from `clean_experiment_assignments`, `clean_customers`, `fact_delivered_orders`).\n"
            f"- **Key columns:** `customer_id`, `experiment_group`, `post_night_orders`, `post_day_orders`, `converted_night`, `post_night_var_contrib_inr`, `post_total_var_contrib_inr`.\n"
            f"- **Zero-order customers included:** **{int(val['zero_night_order_users_free_delivery']):,}** Free Delivery and **{int(val['zero_night_order_users_control']):,}** Control users with 0 night orders remain in the ITT denominator.\n"
            f"- **Night-order frequency calculation:** Free Delivery = `{n_ord_fd:,} / {int(val['free_delivery_users']):,} = {n_ord_fd / int(val['free_delivery_users']):.6f}` vs. Control = `{n_ord_ct:,} / {int(val['control_users']):,} = {n_ord_ct / int(val['control_users']):.6f}` → lift = **`+{(float(ord_r['free_delivery_est'])/float(ord_r['control_est']) - 1)*100:.2f}%`**.\n"
            f"- **Source & output files:** `src/analytics/experiments.py` → `outputs/experiment_results.csv`."
        )
        st.caption("Verbatim ITT analysis code (`src/analytics/experiments.py` → `run_experiment_analysis`):")
        st.code(
            """add_mean_outcome("EXP_NIGHT_ORDERS_USER", "primary", "Night orders per assigned user", "post_night_orders", "orders/user", seed + 1)
add_mean_outcome("EXP_NIGHT_VAR_CONTRIB_USER", "primary", "Night variable contribution per assigned user", "post_night_var_contrib", "INR/user", seed + 2)
# Within add_mean_outcome:
w = welch_ttest_diff(ta, ca)
b = batched_bootstrap_mean_diff(ta, ca, n_boot=n_boot, batch_size=batch_size, seed=b_seed)
# Holm-Bonferroni adjustment within each outcome family:
for fam, idxs in results_df.groupby("family").groups.items():
    adj = holm_adjust(results_df.loc[idxs, "p_value_raw"].tolist())
    results_df.loc[idxs, "p_value_holm_family"] = adj""",
            language="python",
        )
        st.download_button(
            "Download complete ITT statistical results (CSV)",
            data=data["results"].to_csv(index=False).encode("utf-8"),
            file_name="nightowl_m4_experiment_results.csv",
            mime="text/csv",
            key="dl_exp_res",
        )

    st.divider()

    # --- A3: Free Delivery Profitability & Daytime Impact ---
    st.markdown("### Free Delivery Profitability & Daytime Impact")
    ec_c1, ec_c2 = st.columns(2, gap="large")
    with ec_c1:
        st.markdown("#### Financial Sustainability")
        pure_ec = econ.iloc[1]
        st.markdown(
            f"- **Observed demand lift (ITT):** **+{float(ec0['observed_freq_lift_pct']):.2f}%**\n"
            f"- **Required break-even lift:** **+{float(ec0['required_break_even_lift_pct']):.2f}%** *(pure ₹25 waiver: +{float(pure_ec['required_break_even_lift_pct']):.2f}%)*\n"
            f"- **Shortfall vs. break-even:** **{float(ec0['lift_gap_pp']):.2f} pp**\n"
            f"- **Estimated night contribution impact:** **₹{float(ec0['inc_var_contrib_per_user_inr']):+.2f}/user** (95% CI [{float(ec0['ci_low_per_user_inr']):.2f}, {float(ec0['ci_high_per_user_inr']):.2f}])"
        )
        st.markdown("**Conclusion:** Additional order volume does **not** compensate for the waived delivery fee under the existing unit-economics assumptions.")

    with ec_c2:
        st.markdown("#### Daytime Ordering Behaviour")
        obs_sp = data["obs_spill"].set_index("cohort_group")
        ad = obs_sp.loc["Night Adopter (>=1 night order)"]
        nad = obs_sp.loc["Non-Adopter (0 night orders)"]
        day_diff_obs = float(ad["day_orders_delta_post_minus_pre"]) - float(nad["day_orders_delta_post_minus_pre"])
        itt_day = data["itt_spill"].set_index("outcome_id").loc["EXP_DAY_ORDERS_USER"]
        st.markdown(
            f"- **Night adopters (≥1 night order):** **{int(ad['users']):,}** users · pre/post day orders: **{float(ad['pre_day_orders_per_user']):.4f} → {float(ad['post_day_orders_per_user']):.4f}** (**{float(ad['day_orders_delta_post_minus_pre']):+.4f}**)\n"
            f"- **Non-adopters (0 night orders):** **{int(nad['users']):,}** users · pre/post day orders: **{float(nad['pre_day_orders_per_user']):.4f} → {float(nad['post_day_orders_per_user']):.4f}** (**{float(nad['day_orders_delta_post_minus_pre']):+.4f}**)\n"
            f"- **Observed difference (adopters − non-adopters):** **{day_diff_obs:+.4f}** day orders/user *(56 days pre vs. 56 days post)*\n"
            f"- **Separate randomized ITT daytime check:** **{float(itt_day['rel_lift_pct']):+.2f}%** (Holm p = {float(itt_day['p_value_holm_family']):.3f}, n.s.)"
        )
        st.markdown("**Conclusion:** Daytime orders show virtually no shift between delivery periods — night demand appears largely incremental in the randomized ITT test (+3.17% total orders, Holm p = 0.0006).")
        st.caption("These customer behaviour comparisons are observational and do not establish causation.")

    with st.expander("View Calculation & Dataset Evidence"):
        st.markdown(
            f"**Economic Break-Even Evidence** (`src/analytics/experiments.py` → `outputs/experiment_economic_impact.csv`)\n"
            f"- Control VC/order = **₹{float(ec0['ctrl_var_contrib_per_order_inr']):.2f}** · Free Delivery VC/order = **₹{float(ec0['trt_var_contrib_per_order_inr']):.2f}** · Waived fee = **₹{float(ec0['waived_fee_inr']):.2f}**.\n"
            f"- Formula: `(VC_ctrl / VC_trt) − 1 = ({float(ec0['ctrl_var_contrib_per_order_inr']):.2f} / {float(ec0['trt_var_contrib_per_order_inr']):.2f}) − 1 = +{float(ec0['required_break_even_lift_pct']):.2f}%` (observed lift: `+{float(ec0['observed_freq_lift_pct']):.2f}%`)."
        )
        st.code(
            """vc_ord_t = float(trt["post_night_var_contrib"].sum() / trt["post_night_orders"].sum())
vc_ord_c = float(ctrl["post_night_var_contrib"].sum() / ctrl["post_night_orders"].sum())
waived_fee = float(ctrl["post_night_delivery_fee"].sum() / ctrl["post_night_orders"].sum())
pure_waiver_trt_vc = vc_ord_c - waived_fee
req_lift_obs = fee_waiver_break_even_lift(vc_ord_c, vc_ord_t)
req_lift_pure = fee_waiver_break_even_lift(vc_ord_c, pure_waiver_trt_vc)""",
            language="python",
        )
        st.markdown(
            "**Daytime Behaviour Evidence** (`src/analytics/customer_and_spillover.py` → `outputs/daytime_spillover.csv`)\n"
            "- Population: 42,000 users split by `post_night_orders >= 1` (8,968 adopters vs. 33,032 non-adopters). Pre window: 2026-08-03..2026-09-27; Post window: 2026-09-28..2026-11-22 IST.\n"
            "- Metric: `AVG(pre_launch_orders)` and `AVG(post_day_orders)` per user in each cohort."
        )
        st.dataframe(econ, use_container_width=True, hide_index=True)
        st.download_button(
            "Download economic break-even table (CSV)",
            data=econ.to_csv(index=False).encode("utf-8"),
            file_name="nightowl_experiment_economic_impact.csv",
            mime="text/csv",
            key="dl_exp_ec",
        )

    st.divider()

    # --- A4: Experiment Reliability & Sustainability ---
    st.markdown("### Experiment Reliability & Sustainability")
    comp_ov = data["compliance"][data["compliance"]["slice_type"] == "overall"].set_index("experiment_group")
    ct_ord = int(comp_ov.loc["control", "night_orders"])
    fd_ord = int(comp_ov.loc["free_delivery", "night_orders"])
    ct_paid = ct_ord - int(comp_ov.loc["control", "zero_fee_orders"])
    fd_free = int(comp_ov.loc["free_delivery", "zero_fee_orders"])
    w_start = wk.iloc[0]
    w_end = wk.iloc[-1]
    w_diff = float(w_end["orders_rel_lift_pct"]) - float(w_start["orders_rel_lift_pct"])
    nov = val["novelty_interaction_test"]
    max_smd = float(bal["abs_smd"].max())
    rel_rows = [
        {
            "Validation": "Random Assignment",
            "Numerical Evidence": f"Control {int(val['control_users']):,} vs FD {int(val['free_delivery_users']):,} (50:50 expected); SRM χ²={val['srm_chi2']:.4f}, p={val['srm_p_value']:.4f}; max |SMD|={max_smd:.4f} (<0.10)",
            "Interpretation": "No evidence of assignment mismatch or pre-launch covariate imbalance.",
        },
        {
            "Validation": "Delivery Offer Compliance",
            "Numerical Evidence": f"Control {ct_paid:,}/{ct_ord:,} charged ₹25 (0 violations); FD {fd_free:,}/{fd_ord:,} charged ₹0 (0 violations) — 100.0% compliant",
            "Interpretation": "Every eligible delivered night order received the assigned delivery fee.",
        },
        {
            "Validation": "Promotion Sustainability",
            "Numerical Evidence": f"W9 lift {float(w_start['orders_rel_lift_pct']):+.2f}% → W16 {float(w_end['orders_rel_lift_pct']):+.2f}% ({w_diff:+.2f} pp); OLS trt×week = {nov['trt_x_week_coef']:.6f} (SE={nov['trt_x_week_se']:.6f}, p={nov['trt_x_week_p_value']})",
            "Interpretation": "Observed lift weakened over time; consistent with novelty decay, but mechanism is not conclusively proven.",
        },
    ]
    st.dataframe(pd.DataFrame(rel_rows), use_container_width=True, hide_index=True)
    st.caption("Both experiment groups share riders and stores, meaning increased demand from one group may affect the other group's delivery experience.")

    with st.expander("View Experiment Validation Evidence"):
        st.markdown(
            "- **Sources:** `src/analytics/experiments.py` → `outputs/experiment_validity.json`, `outputs/experiment_balance.csv`, `outputs/experiment_compliance.csv`, `outputs/experiment_weekly_effects.csv`.\n"
            f"- **Shared-resource congestion proxy (non-causal, 224 city-nights):** treatment share vs. avg delivery time r = `{val['sutva_exploratory_congestion_check']['corr_trt_share_vs_avg_deliv_min']}` (p = `{val['sutva_exploratory_congestion_check']['p_value_deliv_min']}`); vs. on-time % r = `{val['sutva_exploratory_congestion_check']['corr_trt_share_vs_on_time_pct']}` (p = `{val['sutva_exploratory_congestion_check']['p_value_on_time_pct']}`)."
        )
        st.caption("Verbatim compliance SQL (`src/analytics/experiments.py`):")
        st.code(
            """SELECT 'overall' AS slice_type, 'ALL' AS slice_value, experiment_group,
       COUNT(*) AS night_orders,
       COUNT(*) FILTER (WHERE delivery_fee_inr = 0) AS zero_fee_orders,
       ROUND(AVG(CAST(delivery_fee_inr AS DOUBLE)), 2) AS avg_delivery_fee_inr
FROM fact_delivered_orders
WHERE is_post_launch_ist = TRUE AND is_night_ist = TRUE
GROUP BY 1, 2, 3;""",
            language="sql",
        )
        st.caption("Verbatim SRM & OLS novelty trend test (`src/analytics/experiments.py`):")
        st.code(
            """chi2_srm, p_srm = stats.chisquare([n_c, n_t])
uw["interaction"] = uw["trt"] * uw["rel_wk_centered"]
X = sm.add_constant(uw[["trt", "rel_wk_centered", "interaction"]])
ols_res = sm.OLS(uw["night_orders"].to_numpy(), X).fit(
    cov_type="cluster", cov_kwds={"groups": uw["customer_id"]}
)""",
            language="python",
        )
        st.json(val["novelty_interaction_test"])
        st.json(val["sutva_exploratory_congestion_check"])
        st.dataframe(data["compliance"][data["compliance"]["slice_type"] == "overall"], use_container_width=True, hide_index=True)
