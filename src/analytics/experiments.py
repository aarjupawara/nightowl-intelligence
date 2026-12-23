"""M4 Experiment Intelligence Lab engine: validity, balance, compliance, ITT, economics, novelty & SUTVA."""

from __future__ import annotations

import time
from typing import Any

import duckdb
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

from src.analytics.statistical_tests import (
    batched_bootstrap_mean_diff,
    batched_user_clustered_ratio_bootstrap,
    fee_waiver_break_even_lift,
    holm_adjust,
    standardized_mean_diff,
    two_proportion_ztest_diff,
    welch_ttest_diff,
)


def run_experiment_analysis(
    con: duckdb.DuckDBPyConnection,
    n_boot: int = 3000,
    batch_size: int = 500,
    seed: int = 42,
) -> dict[str, Any]:
    """Execute complete M4 randomized experiment analysis from DuckDB warehouse."""
    t0 = time.perf_counter()

    # Load compact user-level experiment spine (42,000 rows — tiny in RAM!)
    users = con.execute(
        """
        SELECT
            a.customer_id,
            a.experiment_group,
            a.customer_city,
            DATE_DIFF('day', a.signup_date, a.assigned_at) AS tenure_days_at_launch,
            a.pre_launch_orders,
            CAST(a.pre_launch_gmv_inr AS DOUBLE) AS pre_launch_gmv,
            COALESCE(pre_vc.pre_var_contrib, 0.0) AS pre_launch_var_contrib,
            a.post_night_orders,
            a.post_day_orders,
            a.post_total_orders,
            CAST(a.converted_night AS INT) AS converted_night,
            CAST(a.repeat_night AS INT) AS repeat_night,
            CAST(a.post_night_gmv_inr AS DOUBLE) AS post_night_gmv,
            CAST(a.post_night_discount_inr AS DOUBLE) AS post_night_discount,
            CAST(a.post_night_delivery_fee_inr AS DOUBLE) AS post_night_delivery_fee,
            CAST(a.post_night_var_contrib_inr AS DOUBLE) AS post_night_var_contrib,
            CAST(a.post_night_refund_inr AS DOUBLE) AS post_night_refund,
            CAST(a.post_total_var_contrib_inr AS DOUBLE) AS post_total_var_contrib,
            COALESCE(pd_gmv.post_day_gmv, 0.0) AS post_day_gmv,
            COALESCE(pd_gmv.post_day_var_contrib, 0.0) AS post_day_var_contrib
        FROM mart_experiment_user_activity a
        LEFT JOIN (
            SELECT customer_id, CAST(SUM(variable_contribution_inr) AS DOUBLE) AS pre_var_contrib
            FROM fact_delivered_orders
            WHERE is_post_launch_ist = FALSE
            GROUP BY 1
        ) pre_vc USING (customer_id)
        LEFT JOIN (
            SELECT
                customer_id,
                CAST(SUM(gmv_inr) AS DOUBLE) AS post_day_gmv,
                CAST(SUM(variable_contribution_inr) AS DOUBLE) AS post_day_var_contrib
            FROM fact_delivered_orders
            WHERE is_post_launch_ist = TRUE AND is_night_ist = FALSE
            GROUP BY 1
        ) pd_gmv USING (customer_id)
        """
    ).df()

    trt = users[users["experiment_group"] == "free_delivery"]
    ctrl = users[users["experiment_group"] == "control"]
    n_t, n_c = len(trt), len(ctrl)

    # 1. Validity & SRM
    chi2_srm, p_srm = stats.chisquare([n_c, n_t])
    validity = {
        "assignment_unit": "customer_id",
        "analysis_unit": "customer_id (independent unit; repeated orders never treated as independent)",
        "estimand_primary": "ITT difference in post-launch night delivered orders per assigned user",
        "estimand_economic": "ITT difference in post-launch night variable contribution (INR) per assigned user",
        "total_assigned_users": int(len(users)),
        "unique_assigned_users": int(users["customer_id"].nunique()),
        "free_delivery_users": int(n_t),
        "control_users": int(n_c),
        "zero_night_order_users_free_delivery": int((trt["post_night_orders"] == 0).sum()),
        "zero_night_order_users_control": int((ctrl["post_night_orders"] == 0).sum()),
        "srm_expected_ratio": "50:50",
        "srm_chi2": round(float(chi2_srm), 6),
        "srm_p_value": round(float(p_srm), 6),
        "srm_flag_p_lt_0_01": bool(p_srm < 0.01),
    }

    # 2. Baseline balance (SMDs for Love plot)
    users["pre_active"] = (users["pre_launch_orders"] > 0).astype(float)
    users["pre_aov"] = np.where(users["pre_launch_orders"] > 0, users["pre_launch_gmv"] / users["pre_launch_orders"], np.nan)
    t_b = users[users["experiment_group"] == "free_delivery"]
    c_b = users[users["experiment_group"] == "control"]

    balance_rows = []
    for col, label in [
        ("tenure_days_at_launch", "Tenure at launch (days)"),
        ("pre_active", "Pre-launch active user (%)"),
        ("pre_launch_orders", "Pre-launch orders / user"),
        ("pre_launch_gmv", "Pre-launch GMV / user (INR)"),
        ("pre_aov", "Pre-launch AOV (active users, INR)"),
        ("pre_launch_var_contrib", "Pre-launch variable contrib / user (INR)"),
    ]:
        tv = t_b[col].dropna().to_numpy()
        cv = c_b[col].dropna().to_numpy()
        smd = standardized_mean_diff(tv, cv)
        w = welch_ttest_diff(tv, cv)
        balance_rows.append(
            {
                "feature": label,
                "feature_type": "continuous_or_binary",
                "n_free_delivery": int(len(tv)),
                "n_control": int(len(cv)),
                "mean_free_delivery": round(w["mean_t"], 4),
                "mean_control": round(w["mean_c"], 4),
                "diff": round(w["diff"], 4),
                "smd": round(smd, 5) if smd is not None else None,
                "abs_smd": round(abs(smd), 5) if smd is not None else None,
                "p_value": round(w["p_value"], 5),
                "balanced_abs_smd_lt_0_10": bool(smd is not None and abs(smd) < 0.10),
            }
        )
    for city in sorted(users["customer_city"].unique()):
        tv = (t_b["customer_city"] == city).astype(float).to_numpy()
        cv = (c_b["customer_city"] == city).astype(float).to_numpy()
        smd = standardized_mean_diff(tv, cv)
        balance_rows.append(
            {
                "feature": f"City: {city}",
                "feature_type": "city_indicator",
                "n_free_delivery": int(tv.sum()),
                "n_control": int(cv.sum()),
                "mean_free_delivery": round(float(tv.mean()), 5),
                "mean_control": round(float(cv.mean()), 5),
                "diff": round(float(tv.mean() - cv.mean()), 5),
                "smd": round(smd, 5) if smd is not None else None,
                "abs_smd": round(abs(smd), 5) if smd is not None else None,
                "p_value": round(float(two_proportion_ztest_diff(int(tv.sum()), n_t, int(cv.sum()), n_c)["p_value"]), 5),
                "balanced_abs_smd_lt_0_10": bool(smd is not None and abs(smd) < 0.10),
            }
        )
    balance_df = pd.DataFrame(balance_rows)

    # 3. Treatment compliance (overall, by city, by week)
    compliance_df = con.execute(
        """
        WITH base AS (
            SELECT
                'overall' AS slice_type,
                'ALL' AS slice_value,
                experiment_group,
                COUNT(*) AS night_orders,
                COUNT(*) FILTER (WHERE delivery_fee_inr = 0) AS zero_fee_orders,
                ROUND(100.0 * COUNT(*) FILTER (WHERE delivery_fee_inr = 0) / COUNT(*), 4) AS zero_fee_pct,
                ROUND(AVG(CAST(delivery_fee_inr AS DOUBLE)), 2) AS avg_delivery_fee_inr,
                COUNT(*) FILTER (WHERE promo_code <> 'NO_PROMO') AS promo_orders,
                ROUND(100.0 * COUNT(*) FILTER (WHERE promo_code <> 'NO_PROMO') / COUNT(*), 4) AS promo_pct
            FROM fact_delivered_orders
            WHERE is_post_launch_ist = TRUE AND is_night_ist = TRUE
            GROUP BY 1, 2, 3
        ),
        by_city AS (
            SELECT
                'city' AS slice_type,
                city AS slice_value,
                experiment_group,
                COUNT(*) AS night_orders,
                COUNT(*) FILTER (WHERE delivery_fee_inr = 0) AS zero_fee_orders,
                ROUND(100.0 * COUNT(*) FILTER (WHERE delivery_fee_inr = 0) / COUNT(*), 4) AS zero_fee_pct,
                ROUND(AVG(CAST(delivery_fee_inr AS DOUBLE)), 2) AS avg_delivery_fee_inr,
                COUNT(*) FILTER (WHERE promo_code <> 'NO_PROMO') AS promo_orders,
                ROUND(100.0 * COUNT(*) FILTER (WHERE promo_code <> 'NO_PROMO') / COUNT(*), 4) AS promo_pct
            FROM fact_delivered_orders
            WHERE is_post_launch_ist = TRUE AND is_night_ist = TRUE
            GROUP BY 1, 2, 3
        ),
        by_week AS (
            SELECT
                'week' AS slice_type,
                'W' || CAST(week_num AS VARCHAR) AS slice_value,
                experiment_group,
                COUNT(*) AS night_orders,
                COUNT(*) FILTER (WHERE delivery_fee_inr = 0) AS zero_fee_orders,
                ROUND(100.0 * COUNT(*) FILTER (WHERE delivery_fee_inr = 0) / COUNT(*), 4) AS zero_fee_pct,
                ROUND(AVG(CAST(delivery_fee_inr AS DOUBLE)), 2) AS avg_delivery_fee_inr,
                COUNT(*) FILTER (WHERE promo_code <> 'NO_PROMO') AS promo_orders,
                ROUND(100.0 * COUNT(*) FILTER (WHERE promo_code <> 'NO_PROMO') / COUNT(*), 4) AS promo_pct
            FROM fact_delivered_orders
            WHERE is_post_launch_ist = TRUE AND is_night_ist = TRUE
            GROUP BY 1, 2, 3
        )
        SELECT * FROM base
        UNION ALL SELECT * FROM by_city
        UNION ALL SELECT * FROM by_week
        ORDER BY slice_type, slice_value, experiment_group
        """
    ).df()

    # 4. Primary & Secondary ITT outcomes (with Welch, z-test, batched bootstrap CIs & Holm adjustment)
    results_rows: list[dict[str, Any]] = []

    def add_mean_outcome(
        outcome_id: str,
        family: str,
        label: str,
        col: str,
        unit: str,
        b_seed: int,
    ) -> None:
        ta = trt[col].to_numpy(dtype=np.float64)
        ca = ctrl[col].to_numpy(dtype=np.float64)
        w = welch_ttest_diff(ta, ca)
        b = batched_bootstrap_mean_diff(ta, ca, n_boot=n_boot, batch_size=batch_size, seed=b_seed)
        results_rows.append(
            {
                "outcome_id": outcome_id,
                "family": family,
                "metric_name": label,
                "unit": unit,
                "n_free_delivery": n_t,
                "n_control": n_c,
                "free_delivery_est": round(w["mean_t"], 6),
                "control_est": round(w["mean_c"], 6),
                "abs_diff": round(w["diff"], 6),
                "rel_lift_pct": round(w["rel_lift_pct"], 4) if w["rel_lift_pct"] is not None else None,
                "ci_low": round(b["boot_ci_low"], 6),
                "ci_high": round(b["boot_ci_high"], 6),
                "rel_lift_ci_low_pct": round(b["rel_lift_ci_low_pct"], 4) if b["rel_lift_ci_low_pct"] is not None else None,
                "rel_lift_ci_high_pct": round(b["rel_lift_ci_high_pct"], 4) if b["rel_lift_ci_high_pct"] is not None else None,
                "test_name": f"Welch t-test + user bootstrap (B={n_boot})",
                "p_value_raw": float(w["p_value"]),
                "notes": "ITT assigned-user level (incl. zero-order users)",
            }
        )

    # Primary outcomes (2)
    add_mean_outcome("EXP_NIGHT_ORDERS_USER", "primary", "Night orders per assigned user", "post_night_orders", "orders/user", seed + 1)
    add_mean_outcome("EXP_NIGHT_VAR_CONTRIB_USER", "primary", "Night variable contribution per assigned user", "post_night_var_contrib", "INR/user", seed + 2)

    # Conversion (proportion)
    kt = int(trt["converted_night"].sum())
    kc = int(ctrl["converted_night"].sum())
    zp = two_proportion_ztest_diff(kt, n_t, kc, n_c)
    results_rows.append(
        {
            "outcome_id": "EXP_NIGHT_CONVERSION",
            "family": "secondary",
            "metric_name": "Night-order conversion rate (≥1 night order)",
            "unit": "proportion (diff in pp)",
            "n_free_delivery": n_t,
            "n_control": n_c,
            "free_delivery_est": round(zp["p_t"] * 100.0, 4),
            "control_est": round(zp["p_c"] * 100.0, 4),
            "abs_diff": round(zp["diff_pp"], 4),
            "rel_lift_pct": round(zp["rel_lift_pct"], 4) if zp["rel_lift_pct"] is not None else None,
            "ci_low": round(zp["ci_low_pp"], 4),
            "ci_high": round(zp["ci_high_pp"], 4),
            "rel_lift_ci_low_pct": None,
            "rel_lift_ci_high_pct": None,
            "test_name": "Two-proportion z-test (Wald CI)",
            "p_value_raw": float(zp["p_value"]),
            "notes": "Diff & CI in percentage points (pp), NOT relative %",
        }
    )

    # Secondary ITT user-level outcomes
    add_mean_outcome("EXP_NIGHT_GMV_USER", "secondary", "Night gross GMV per assigned user", "post_night_gmv", "INR/user", seed + 3)
    add_mean_outcome("EXP_NIGHT_FEE_USER", "secondary", "Night delivery fee per assigned user", "post_night_delivery_fee", "INR/user", seed + 4)
    add_mean_outcome("EXP_NIGHT_DISCOUNT_USER", "secondary", "Night discount per assigned user", "post_night_discount", "INR/user", seed + 5)
    add_mean_outcome("EXP_NIGHT_REFUND_USER", "secondary", "Night refunded GMV per assigned user", "post_night_refund", "INR/user", seed + 6)
    add_mean_outcome("EXP_DAY_ORDERS_USER", "spillover", "Day orders per assigned user", "post_day_orders", "orders/user", seed + 7)
    add_mean_outcome("EXP_DAY_GMV_USER", "spillover", "Day gross GMV per assigned user", "post_day_gmv", "INR/user", seed + 8)
    add_mean_outcome("EXP_DAY_VAR_CONTRIB_USER", "spillover", "Day variable contribution per assigned user", "post_day_var_contrib", "INR/user", seed + 9)
    add_mean_outcome("EXP_TOTAL_ORDERS_USER", "spillover", "Total (Day+Night) orders per assigned user", "post_total_orders", "orders/user", seed + 10)
    add_mean_outcome("EXP_TOTAL_VAR_CONTRIB_USER", "spillover", "Total (Day+Night) variable contribution per assigned user", "post_total_var_contrib", "INR/user", seed + 11)

    # Conditional user-clustered ratio outcomes (AOV, Var Contrib/order, Refund Rate, Repeat Rate among night adopters)
    for oid, label, num_col, den_col, unit, s_off in [
        ("EXP_NIGHT_AOV_COND", "Night AOV (conditional on orders)", "post_night_gmv", "post_night_orders", "INR/order", 21),
        ("EXP_NIGHT_VC_PER_ORDER_COND", "Night variable contribution / order (conditional)", "post_night_var_contrib", "post_night_orders", "INR/order", 22),
        ("EXP_NIGHT_DISCOUNT_PER_ORDER_COND", "Night discount / order (conditional)", "post_night_discount", "post_night_orders", "INR/order", 23),
        ("EXP_NIGHT_FEE_PER_ORDER_COND", "Night delivery fee / order (conditional)", "post_night_delivery_fee", "post_night_orders", "INR/order", 24),
        ("EXP_NIGHT_REFUND_RATE_COND", "Night refund rate (conditional ratio)", "post_night_refund", "post_night_gmv", "ratio (×100 for %)", 25),
    ]:
        rb = batched_user_clustered_ratio_bootstrap(
            trt[num_col].to_numpy(), trt[den_col].to_numpy(),
            ctrl[num_col].to_numpy(), ctrl[den_col].to_numpy(),
            n_boot=n_boot, batch_size=batch_size, seed=seed + s_off,
        )
        scale = 100.0 if oid == "EXP_NIGHT_REFUND_RATE_COND" else 1.0
        results_rows.append(
            {
                "outcome_id": oid,
                "family": "secondary_conditional",
                "metric_name": label,
                "unit": "%" if scale == 100.0 else unit,
                "n_free_delivery": n_t,
                "n_control": n_c,
                "free_delivery_est": round(rb["ratio_t"] * scale, 4),
                "control_est": round(rb["ratio_c"] * scale, 4),
                "abs_diff": round(rb["diff"] * scale, 4),
                "rel_lift_pct": round(rb["rel_lift_pct"], 4) if rb["rel_lift_pct"] is not None else None,
                "ci_low": round(rb["ci_low"] * scale, 4),
                "ci_high": round(rb["ci_high"] * scale, 4),
                "rel_lift_ci_low_pct": None,
                "rel_lift_ci_high_pct": None,
                "test_name": f"User-clustered ratio bootstrap (B={n_boot})",
                "p_value_raw": float(rb["p_value"]),
                "notes": "Conditional on observed orders; clustered by customer_id",
            }
        )

    # Repeat rate among adopters (conditional!)
    kt_rep, nt_ad = int(trt["repeat_night"].sum()), int(trt["converted_night"].sum())
    kc_rep, nc_ad = int(ctrl["repeat_night"].sum()), int(ctrl["converted_night"].sum())
    zr = two_proportion_ztest_diff(kt_rep, nt_ad, kc_rep, nc_ad)
    results_rows.append(
        {
            "outcome_id": "EXP_NIGHT_REPEAT_COND",
            "family": "secondary_conditional",
            "metric_name": "Night repeat rate (among adopters, conditional)",
            "unit": "proportion (diff in pp)",
            "n_free_delivery": nt_ad,
            "n_control": nc_ad,
            "free_delivery_est": round(zr["p_t"] * 100.0, 4),
            "control_est": round(zr["p_c"] * 100.0, 4),
            "abs_diff": round(zr["diff_pp"], 4),
            "rel_lift_pct": round(zr["rel_lift_pct"], 4) if zr["rel_lift_pct"] is not None else None,
            "ci_low": round(zr["ci_low_pp"], 4),
            "ci_high": round(zr["ci_high_pp"], 4),
            "rel_lift_ci_low_pct": None,
            "rel_lift_ci_high_pct": None,
            "test_name": "Two-proportion z-test (adopters only)",
            "p_value_raw": float(zr["p_value"]),
            "notes": "Conditional on adopting night delivery (post-treatment selection possible)",
        }
    )

    results_df = pd.DataFrame(results_rows)
    # Apply Holm-Bonferroni adjustment within each outcome family
    results_df["p_value_holm_family"] = np.nan
    for fam, idxs in results_df.groupby("family").groups.items():
        adj = holm_adjust(results_df.loc[idxs, "p_value_raw"].tolist())
        results_df.loc[idxs, "p_value_holm_family"] = adj
    results_df["stat_sig_alpha_0_05_holm"] = results_df["p_value_holm_family"] < 0.05

    # 5. Economic significance & fee-waiver break-even analysis
    vc_ord_t = float(trt["post_night_var_contrib"].sum() / trt["post_night_orders"].sum())
    vc_ord_c = float(ctrl["post_night_var_contrib"].sum() / ctrl["post_night_orders"].sum())
    waived_fee = float(ctrl["post_night_delivery_fee"].sum() / ctrl["post_night_orders"].sum())  # ~25.00
    pure_waiver_trt_vc = vc_ord_c - waived_fee
    req_lift_obs = fee_waiver_break_even_lift(vc_ord_c, vc_ord_t)
    req_lift_pure = fee_waiver_break_even_lift(vc_ord_c, pure_waiver_trt_vc)

    obs_freq_row = results_df[results_df["outcome_id"] == "EXP_NIGHT_ORDERS_USER"].iloc[0]
    obs_vc_row = results_df[results_df["outcome_id"] == "EXP_NIGHT_VAR_CONTRIB_USER"].iloc[0]
    tot_inc_vc_scaled = float(obs_vc_row["abs_diff"]) * len(users)

    econ_df = pd.DataFrame(
        [
            {"scenario": "Observed Group Comparison (ITT)", "ctrl_var_contrib_per_order_inr": round(vc_ord_c, 2), "trt_var_contrib_per_order_inr": round(vc_ord_t, 2), "waived_fee_inr": round(waived_fee, 2), "observed_freq_lift_pct": round(float(obs_freq_row["rel_lift_pct"]), 4), "required_break_even_lift_pct": round(req_lift_obs, 4) if req_lift_obs else None, "lift_gap_pp": round(float(obs_freq_row["rel_lift_pct"]) - req_lift_obs, 4) if req_lift_obs else None, "inc_var_contrib_per_user_inr": round(float(obs_vc_row["abs_diff"]), 4), "ci_low_per_user_inr": round(float(obs_vc_row["ci_low"]), 4), "ci_high_per_user_inr": round(float(obs_vc_row["ci_high"]), 4), "extrapolated_42k_users_inr": round(tot_inc_vc_scaled, 2), "note": "Observed AOV/discount differences included alongside fee waiver; NOT pure demand elasticity."},
            {"scenario": "Simplified Pure Fee-Waiver Model", "ctrl_var_contrib_per_order_inr": round(vc_ord_c, 2), "trt_var_contrib_per_order_inr": round(pure_waiver_trt_vc, 2), "waived_fee_inr": round(waived_fee, 2), "observed_freq_lift_pct": round(float(obs_freq_row["rel_lift_pct"]), 4), "required_break_even_lift_pct": round(req_lift_pure, 4) if req_lift_pure else None, "lift_gap_pp": round(float(obs_freq_row["rel_lift_pct"]) - req_lift_pure, 4) if req_lift_pure else None, "inc_var_contrib_per_user_inr": None, "ci_low_per_user_inr": None, "ci_high_per_user_inr": None, "extrapolated_42k_users_inr": None, "note": "Assumes identical basket/discount/rider cost and only subtracts INR 25 waived delivery fee."},
        ]
    )

    # 6. Weekly novelty & persistence (using complete 336,000-row user-week spine!)
    uw = con.execute(
        """
        SELECT customer_id, experiment_group, week_num, launch_relative_week,
               night_orders, CAST(night_gmv_inr AS DOUBLE) AS night_gmv,
               CAST(night_var_contrib_inr AS DOUBLE) AS night_vc
        FROM mart_experiment_user_week
        """
    ).df()
    uw["trt"] = (uw["experiment_group"] == "free_delivery").astype(float)
    uw["rel_wk_centered"] = uw["launch_relative_week"].astype(float) - 1.0  # Week 9 = 0

    weekly_rows = []
    for wk in sorted(uw["week_num"].unique()):
        sub = uw[uw["week_num"] == wk]
        st_ = sub[sub["experiment_group"] == "free_delivery"]
        sc_ = sub[sub["experiment_group"] == "control"]
        w_ord = welch_ttest_diff(st_["night_orders"].to_numpy(), sc_["night_orders"].to_numpy())
        w_gmv = welch_ttest_diff(st_["night_gmv"].to_numpy(), sc_["night_gmv"].to_numpy())
        w_vc = welch_ttest_diff(st_["night_vc"].to_numpy(), sc_["night_vc"].to_numpy())
        z_conv = two_proportion_ztest_diff(int((st_["night_orders"] >= 1).sum()), len(st_), int((sc_["night_orders"] >= 1).sum()), len(sc_))
        weekly_rows.append(
            {
                "week_num": int(wk),
                "launch_relative_week": int(sub["launch_relative_week"].iloc[0]),
                "n_free_delivery": int(len(st_)),
                "n_control": int(len(sc_)),
                "conv_free_delivery_pct": round(z_conv["p_t"] * 100.0, 4),
                "conv_control_pct": round(z_conv["p_c"] * 100.0, 4),
                "orders_per_user_free_delivery": round(w_ord["mean_t"], 6),
                "orders_per_user_control": round(w_ord["mean_c"], 6),
                "orders_diff": round(w_ord["diff"], 6),
                "orders_ci_low": round(w_ord["ci_low"], 6),
                "orders_ci_high": round(w_ord["ci_high"], 6),
                "orders_rel_lift_pct": round(w_ord["rel_lift_pct"], 4) if w_ord["rel_lift_pct"] is not None else None,
                "orders_p_value": round(w_ord["p_value"], 6),
                "gmv_diff_per_user": round(w_gmv["diff"], 4),
                "var_contrib_diff_per_user": round(w_vc["diff"], 4),
                "var_contrib_ci_low": round(w_vc["ci_low"], 4),
                "var_contrib_ci_high": round(w_vc["ci_high"], 4),
            }
        )
    weekly_df = pd.DataFrame(weekly_rows)

    # Customer-clustered OLS treatment x week interaction test (novelty slope check!)
    uw["interaction"] = uw["trt"] * uw["rel_wk_centered"]
    X = sm.add_constant(uw[["trt", "rel_wk_centered", "interaction"]])
    ols_res = sm.OLS(uw["night_orders"].to_numpy(), X).fit(
        cov_type="cluster", cov_kwds={"groups": uw["customer_id"]}
    )
    novelty_interaction = {
        "model": "OLS: night_orders ~ trt + week_idx + trt*week_idx (customer-clustered SEs, 336,000 rows)",
        "trt_coef_week9_baseline": round(float(ols_res.params["trt"]), 6),
        "trt_x_week_coef": round(float(ols_res.params["interaction"]), 6),
        "trt_x_week_se": round(float(ols_res.bse["interaction"]), 6),
        "trt_x_week_p_value": round(float(ols_res.pvalues["interaction"]), 6),
        "trt_x_week_ci_low": round(float(ols_res.conf_int().loc["interaction", 0]), 6),
        "trt_x_week_ci_high": round(float(ols_res.conf_int().loc["interaction", 1]), 6),
        "interpretation": (
            "Statistically significant slope change across weeks (exploratory)"
            if ols_res.pvalues["interaction"] < 0.05
            else "No statistically significant linear trend in treatment effect across weeks 9-16 (exploratory; short 8-week window)"
        ),
    }

    # 7. Exploratory SUTVA congestion check (city-night correlation: treatment share vs on-time %)
    cong = con.execute(
        """
        SELECT
            city,
            ist_date,
            COUNT(*) AS night_orders,
            1.0 * COUNT(*) FILTER (WHERE experiment_group = 'free_delivery') / COUNT(*) AS trt_share,
            AVG(CAST(delivered_minutes AS DOUBLE)) AS avg_deliv_min,
            100.0 * COUNT(*) FILTER (WHERE is_on_time) / COUNT(*) AS on_time_pct
        FROM fact_delivered_orders
        WHERE is_post_launch_ist = TRUE AND is_night_ist = TRUE
        GROUP BY 1, 2
        """
    ).df()
    r_dur, p_dur = stats.pearsonr(cong["trt_share"], cong["avg_deliv_min"])
    r_ot, p_ot = stats.pearsonr(cong["trt_share"], cong["on_time_pct"])

    validity["novelty_interaction_test"] = novelty_interaction
    validity["sutva_exploratory_congestion_check"] = {
        "n_city_nights": int(len(cong)),
        "corr_trt_share_vs_avg_deliv_min": round(float(r_dur), 4),
        "p_value_deliv_min": round(float(p_dur), 4),
        "corr_trt_share_vs_on_time_pct": round(float(r_ot), 4),
        "p_value_on_time_pct": round(float(p_ot), 4),
        "note": "Observational proxy only; shared riders/stores mean SUTVA interference cannot be ruled out without dispatch/queue telemetry.",
    }

    elapsed = round(time.perf_counter() - t0, 2)
    meta = {
        "bootstrap_replications": n_boot,
        "bootstrap_batch_size": batch_size,
        "random_seed": seed,
        "multiple_testing_method": "Holm-Bonferroni within outcome family (primary, secondary, spillover, secondary_conditional)",
        "prospective_preregistration": False,
        "note": "Q12 & Phase 3 descriptive results were observed prior to Phase 4 inference.",
        "runtime_seconds": elapsed,
    }

    return {
        "validity": validity,
        "balance_df": balance_df,
        "compliance_df": compliance_df,
        "results_df": results_df,
        "econ_df": econ_df,
        "weekly_df": weekly_df,
        "meta": meta,
    }
