"""Safe dual-mode (Public Aggregate + optional Read-Only Local DuckDB) tool executor."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from ai.parameter_validator import validate_parameters
from ai.security import validate_tool_allowlist
from ai.tool_registry import TOOL_SPECS, get_allowed_tool_ids
from src.config_loader import PROJECT_ROOT
from src.decision_engine.copilot_tools import (
    tool_get_break_even_summary,
    tool_get_forecast_summary,
    tool_get_recommendations,
)
from src.decision_engine.simulator import ScenarioInputs, run_scenario
from src.decision_engine.strategy import simulate_store_closure

OUT = PROJECT_ROOT / "outputs"
DB_PATH = PROJECT_ROOT / "data" / "processed" / "nightowl.duckdb"
DATA_VERSION = "V7.0-Phase6"


def is_local_warehouse_available() -> bool:
    return DB_PATH.exists()


def _wrap(
    tool_id: str,
    mode: str,
    data: Any,
    summary_metrics: dict[str, Any],
    filters: dict[str, Any],
    evidence_ref: str,
    sql_ref: str | None = None,
    chart_spec: dict[str, Any] | None = None,
    extra_note: str = "",
) -> dict[str, Any]:
    spec = TOOL_SPECS[tool_id]
    lim = spec.limitations + (f" {extra_note}" if extra_note else "")
    return {
        "ok": True,
        "tool_id": tool_id,
        "execution_mode": mode,
        "data_version": DATA_VERSION,
        "units": spec.units,
        "time_scope": spec.default_scope,
        "metric_contract": spec.metric_contract,
        "filters": filters,
        "evidence_ref": evidence_ref,
        "sql_ref": sql_ref,
        "limitations": lim.strip(),
        "summary_metrics": summary_metrics,
        "rows": data,
        "chart_spec": chart_spec,
    }


def _err(tool_id: str, msg: str, mode: str) -> dict[str, Any]:
    return {
        "ok": False,
        "tool_id": tool_id,
        "execution_mode": mode,
        "data_version": DATA_VERSION,
        "error": msg,
        "rows": [],
        "summary_metrics": {},
    }


def execute_tool(tool_id: str, params: dict[str, Any] | None = None, mode: str = "public") -> dict[str, Any]:
    """Execute an allowlisted analytical tool with strict parameter validation."""
    if not validate_tool_allowlist(tool_id, get_allowed_tool_ids()):
        return _err(tool_id, f"Tool '{tool_id}' is not in the approved allowlist.", mode)

    params = params or {}
    vr = validate_parameters(tool_id, params)
    if not vr.valid:
        return _err(tool_id, " | ".join(vr.errors), mode)
    p = vr.normalized

    eff_mode = "local_duckdb" if (mode == "local_duckdb" and is_local_warehouse_available()) else "public_aggregate"

    # 1. Official 12 business answers (always locked to verified registry)
    if tool_id == "TOOL_OFFICIAL_ANSWERS":
        df = pd.read_csv(OUT / "business_answers.csv")
        qid = p.get("question_id")
        if qid:
            df = df[df["question_id"] == qid]
            row = df.iloc[0].to_dict()
            return _wrap(
                tool_id, eff_mode, [row],
                {"question_id": row["question_id"], "answer": row["answer"], "unit": row["unit"], "status": row["verification_status"]},
                {"question_id": qid},
                "outputs/business_answers.csv",
                sql_ref=str(row["sql_file"]),
                extra_note="Locked official definition.",
            )
        return _wrap(
            tool_id, eff_mode, df.to_dict(orient="records"),
            {"total_official_questions": len(df), "all_verified_pass": bool((df["verification_status"] == "PASS").all())},
            {}, "outputs/business_answers.csv", sql_ref="sql/business_questions/Q01.sql..Q12.sql",
        )

    # 2. Executive KPIs
    if tool_id == "TOOL_EXECUTIVE_KPIS":
        nd = pd.read_csv(OUT / "unit_economics_night_day.csv").set_index("day_night_label")
        stores = pd.read_csv(OUT / "store_break_even.csv")
        tot_post = int(nd["delivered_orders"].sum())
        n_ord = int(nd.loc["Night", "delivered_orders"])
        sm = {
            "post_launch_orders": tot_post,
            "night_orders": n_ord,
            "night_order_share_pct": round(100.0 * n_ord / tot_post, 4),
            "post_launch_net_gmv_inr": round(float(nd["net_gmv_inr"].sum()), 2),
            "night_contrib_per_order_inr": float(nd.loc["Night", "contribution_per_order_inr"]),
            "night_operating_contrib_inr": float(nd.loc["Night", "operating_contribution_inr"]),
            "night_on_time_pct": float(nd.loc["Night", "on_time_pct"]),
            "day_on_time_pct": float(nd.loc["Day", "on_time_pct"]),
            "night_refund_rate_pct": float(nd.loc["Night", "refund_rate_pct"]),
            "profitable_night_stores": f"{int((stores['total_operating_contrib_inr'] > 0).sum())} / {len(stores)}",
        }
        return _wrap(tool_id, eff_mode, nd.reset_index().to_dict(orient="records"), sm, p, "outputs/unit_economics_night_day.csv")

    # 3. Night vs Day unit economics
    if tool_id == "TOOL_UNIT_ECONOMICS_ND":
        df = pd.read_csv(OUT / "unit_economics_night_day.csv")
        dn = p.get("day_night", "Both")
        if dn != "Both":
            df = df[df["day_night_label"] == dn]
        recs = df.to_dict(orient="records")
        sm = {r["day_night_label"]: {"orders": int(r["delivered_orders"]), "aov_inr": r["aov_inr"], "contrib_per_order_inr": r["contribution_per_order_inr"], "operating_contrib_inr": r["operating_contribution_inr"]} for r in recs}
        return _wrap(tool_id, eff_mode, recs, sm, p, "outputs/unit_economics_night_day.csv", chart_spec={"type": "bar", "title": "Night vs Day Contribution per Order (INR)", "x": "day_night_label", "y": "contribution_per_order_inr"})

    # 4. City profitability (supports single city & comparisons)
    if tool_id == "TOOL_CITY_PROFITABILITY":
        df = pd.read_csv(OUT / "unit_economics_by_city.csv")
        dn = p.get("day_night", "Night")
        if dn != "Both":
            df = df[df["day_night_label"] == dn]
        if p.get("compare_cities"):
            df = df[df["city"].isin(p["compare_cities"])]
        elif p.get("city"):
            df = df[df["city"] == p["city"]]
        df = df.sort_values("operating_contribution_inr")
        sm = {
            "rows": len(df),
            "total_orders": int(df["delivered_orders"].sum()),
            "total_operating_contrib_inr": round(float(df["operating_contribution_inr"].sum()), 2),
            "weighted_contrib_per_order_inr": round(float(df["operating_contribution_inr"].sum() / df["delivered_orders"].sum()), 2) if df["delivered_orders"].sum() else None,
        }
        return _wrap(
            tool_id, eff_mode, df.to_dict(orient="records"), sm, {"day_night": dn, **p},
            "outputs/unit_economics_by_city.csv",
            sql_ref="sql/business_questions/Q07.sql" if dn == "Night" else None,
            chart_spec={"type": "hbar", "title": f"Operating Contribution by City ({dn}, INR)", "x": "operating_contribution_inr", "y": "city", "text": "contribution_per_order_inr"},
        )

    # 5. Store profitability
    if tool_id == "TOOL_STORE_PROFITABILITY":
        df = pd.read_csv(OUT / "store_profitability.csv")
        if p.get("city"):
            df = df[df["city"] == p["city"]]
        if p.get("store_id"):
            df = df[df["store_id"] == p["store_id"]]
        df = df.sort_values("total_operating_contrib_inr")
        sm = {
            "stores": len(df),
            "profitable_stores": int((df["total_operating_contrib_inr"] > 0).sum()),
            "total_operating_contrib_inr": round(float(df["total_operating_contrib_inr"].sum()), 2),
        }
        return _wrap(tool_id, eff_mode, df.to_dict(orient="records"), sm, p, "outputs/store_profitability.csv", chart_spec={"type": "bar", "title": "Night Operating Contribution by Store (INR)", "x": "store_id", "y": "total_operating_contrib_inr"})

    # 6. Hourly economics
    if tool_id == "TOOL_HOURLY_ECONOMICS":
        if p.get("city"):
            df = pd.read_csv(OUT / "unit_economics_city_hour.csv")
            df = df[df["city"] == p["city"]]
            ref = "outputs/unit_economics_city_hour.csv"
        else:
            df = pd.read_csv(OUT / "unit_economics_by_hour.csv")
            ref = "outputs/unit_economics_by_hour.csv"
        if p.get("day_night") in {"Night", "Day"}:
            df = df[df["day_night_label"] == p["day_night"]]
        if p.get("hour") is not None:
            df = df[df["ist_hour"] == p["hour"]]
        df = df.sort_values("ist_hour")
        return _wrap(tool_id, eff_mode, df.to_dict(orient="records"), {"hours": len(df), "total_orders": int(df["delivered_orders"].sum())}, p, ref, chart_spec={"type": "bar", "title": "Contribution per Order by IST Hour (Descriptive)", "x": "ist_hour", "y": "contribution_per_order_inr"})

    # 7. Refund rates
    if tool_id == "TOOL_REFUND_RATES":
        df = pd.read_csv(OUT / "unit_economics_by_city.csv")[["city", "day_night_label", "delivered_orders", "gross_gmv_inr", "refund_gmv_abs_inr", "refund_rate_pct"]]
        if p.get("city"):
            df = df[df["city"] == p["city"]]
        if p.get("day_night") in {"Night", "Day"}:
            df = df[df["day_night_label"] == p["day_night"]]
        gross = float(df["gross_gmv_inr"].sum())
        ref_amt = float(df["refund_gmv_abs_inr"].sum())
        sm = {"gross_gmv_inr": round(gross, 2), "refund_gmv_abs_inr": round(ref_amt, 2), "weighted_refund_rate_pct": round(100.0 * ref_amt / gross, 4) if gross else None}
        return _wrap(tool_id, eff_mode, df.to_dict(orient="records"), sm, p, "outputs/unit_economics_by_city.csv", sql_ref="sql/business_questions/Q09.sql", chart_spec={"type": "bar", "title": "Refund Rate (%) by City & Time Band", "x": "city", "y": "refund_rate_pct", "color": "day_night_label"})

    # 8. Cancellation rates
    if tool_id == "TOOL_CANCELLATION_RATES":
        df = pd.read_csv(OUT / "operational_summary.csv")
        if p.get("city"):
            df = df[df["city"] == p["city"]]
        if p.get("day_night") in {"Night", "Day"}:
            df = df[df["day_night_label"] == p["day_night"]]
        att = int(df["observed_attempts"].sum())
        canc = int(df["cancelled_orders"].sum())
        sm = {"observed_attempts": att, "cancelled_orders": canc, "weighted_cancellation_rate_pct": round(100.0 * canc / att, 4) if att else None}
        return _wrap(tool_id, eff_mode, df[["city", "day_night_label", "observed_attempts", "delivered_orders", "cancelled_orders", "cancellation_rate_pct"]].to_dict(orient="records"), sm, p, "outputs/operational_summary.csv")

    # 9. SLA & delivery duration
    if tool_id == "TOOL_SLA_DELIVERY":
        df = pd.read_csv(OUT / "operational_summary.csv")
        sla = pd.read_csv(OUT / "delivery_sla_comparison.csv")
        if p.get("city"):
            df = df[df["city"] == p["city"]]
        if p.get("day_night") in {"Night", "Day"}:
            df = df[df["day_night_label"] == p["day_night"]]
        return _wrap(tool_id, eff_mode, df[["city", "day_night_label", "on_time_pct", "median_min", "p90_min", "avg_promised_min"]].to_dict(orient="records"), {"threshold_comparison": sla.to_dict(orient="records")}, p, "outputs/operational_summary.csv + outputs/delivery_sla_comparison.csv", sql_ref="sql/business_questions/Q05.sql")

    # 10. Observed rider workload
    if tool_id == "TOOL_RIDER_WORKLOAD":
        df = pd.read_csv(OUT / "rider_workload_summary.csv")
        if p.get("city") and "city" in df.columns:
            df = df[df["city"] == p["city"]]
        if p.get("day_night") in {"Night", "Day"} and "day_night_label" in df.columns:
            df = df[df["day_night_label"] == p["day_night"]]
        return _wrap(tool_id, eff_mode, df.to_dict(orient="records"), {"rows": len(df)}, p, "outputs/rider_workload_summary.csv")

    # 11. Promotion economics
    if tool_id == "TOOL_PROMOTION_ECONOMICS":
        df = pd.read_csv(OUT / "promotion_performance.csv")
        if p.get("day_night") in {"Night", "Day"} and "day_night_label" in df.columns:
            df = df[df["day_night_label"] == p["day_night"]]
        return _wrap(tool_id, eff_mode, df.to_dict(orient="records"), {"rows": len(df)}, p, "outputs/promotion_performance.csv")

    # 12. Customer repeat rates (exact precomputed distinct-customer scopes)
    if tool_id == "TOOL_CUSTOMER_REPEAT":
        rep = pd.read_csv(OUT / "public_repeat_rate_lookups.csv")
        city, grp, wk = p.get("city"), p.get("experiment_group"), p.get("week_num")
        if city and grp and wk:
            return _err(tool_id, "Distinct-customer repeat rate for combined city × experiment_group × week is not precomputed in public aggregate mode (non-additive metric). Supported scopes: overall, city, experiment_group, city × experiment_group, or week.", eff_mode)
        if city and wk:
            return _err(tool_id, "Distinct-customer repeat rate for combined city × week is not precomputed in public aggregate mode. Query city or week separately.", eff_mode)
        if grp and wk:
            return _err(tool_id, "Distinct-customer repeat rate for combined experiment_group × week is not precomputed in public aggregate mode. Query group or week separately.", eff_mode)
        if city and grp:
            sub = rep[(rep["scope_type"] == "city_experiment_group") & (rep["city"] == city) & (rep["experiment_group"] == grp)]
        elif city:
            sub = rep[(rep["scope_type"] == "city") & (rep["city"] == city)]
        elif grp:
            sub = rep[(rep["scope_type"] == "experiment_group") & (rep["experiment_group"] == grp)]
        elif wk:
            sub = rep[(rep["scope_type"] == "week") & (rep["week_num"] == wk)]
        else:
            sub = rep[rep["scope_type"] == "overall"]
        if sub.empty:
            return _err(tool_id, "No precomputed repeat-rate record for the requested filter.", eff_mode)
        row = sub.iloc[0].to_dict()
        return _wrap(tool_id, eff_mode, [row], {"repeat_rate_pct": row["repeat_rate_pct"], "night_customers": int(row["night_customers"]), "repeat_customers": int(row["repeat_customers"])}, p, "outputs/public_repeat_rate_lookups.csv", sql_ref="sql/business_questions/Q08.sql")

    # 13. Retention cohorts
    if tool_id == "TOOL_RETENTION_COHORTS":
        ret = pd.read_csv(OUT / "customer_retention.csv")
        return _wrap(tool_id, eff_mode, ret.to_dict(orient="records"), {"horizons": len(ret)}, p, "outputs/customer_retention.csv")

    # 14. Experiment validity
    if tool_id == "TOOL_EXPERIMENT_VALIDITY":
        val = json.loads((OUT / "experiment_validity.json").read_text(encoding="utf-8"))
        bal = pd.read_csv(OUT / "experiment_balance.csv")
        return _wrap(tool_id, eff_mode, {"validity": val, "max_abs_smd": float(bal["abs_smd"].max()) if "abs_smd" in bal.columns else None}, val, p, "outputs/experiment_validity.json + outputs/experiment_balance.csv")

    # 15. Experiment frequency effect
    if tool_id == "TOOL_EXPERIMENT_FREQ":
        df = pd.read_csv(OUT / "experiment_results.csv")
        sub = df[df["outcome_id"].isin(["EXP_NIGHT_ORDERS_USER", "EXP_NIGHT_CONVERSION", "EXP_NIGHT_GMV_USER"])]
        r0 = sub[sub["outcome_id"] == "EXP_NIGHT_ORDERS_USER"].iloc[0]
        sm = {
            "free_delivery_orders_user": float(r0["free_delivery_est"]),
            "control_orders_user": float(r0["control_est"]),
            "abs_diff": float(r0["abs_diff"]),
            "rel_lift_pct": float(r0["rel_lift_pct"]),
            "ci_95": [float(r0["ci_low"]), float(r0["ci_high"])],
            "p_value_holm": float(r0["p_value_holm_family"]),
        }
        return _wrap(tool_id, eff_mode, sub.to_dict(orient="records"), sm, p, "outputs/experiment_results.csv", sql_ref="sql/business_questions/Q12.sql")

    # 16. Experiment economic effect
    if tool_id == "TOOL_EXPERIMENT_ECON":
        ec = pd.read_csv(OUT / "experiment_economic_impact.csv")
        er = pd.read_csv(OUT / "experiment_results.csv")
        vc = er[er["outcome_id"] == "EXP_NIGHT_VAR_CONTRIB_USER"].iloc[0]
        e0 = ec.iloc[0]
        sm = {
            "trt_vc_per_user_inr": float(vc["free_delivery_est"]),
            "ctrl_vc_per_user_inr": float(vc["control_est"]),
            "inc_vc_per_user_inr": float(vc["abs_diff"]),
            "ci_95_inr": [float(vc["ci_low"]), float(vc["ci_high"])],
            "p_value_holm": float(vc["p_value_holm_family"]),
            "observed_lift_pct": float(e0["observed_freq_lift_pct"]),
            "required_break_even_lift_pct": float(e0["required_break_even_lift_pct"]),
            "pure_waiver_break_even_lift_pct": float(ec.iloc[1]["required_break_even_lift_pct"]),
            "hypothetical_42k_policy_contrast_inr": float(e0["extrapolated_42k_users_inr"]),
        }
        return _wrap(tool_id, eff_mode, ec.to_dict(orient="records"), sm, p, "outputs/experiment_economic_impact.csv + outputs/experiment_results.csv")

    # 17. Weekly treatment effects
    if tool_id == "TOOL_EXPERIMENT_WEEKLY":
        df = pd.read_csv(OUT / "experiment_weekly_effects.csv")
        if p.get("week_num") is not None:
            df = df[df["week_num"] == p["week_num"]]
        val = json.loads((OUT / "experiment_validity.json").read_text(encoding="utf-8"))
        nov = val.get("novelty_interaction_test", {})
        return _wrap(
            tool_id, eff_mode, df.to_dict(orient="records"),
            {"weeks": len(df), "novelty_slope_per_week": nov.get("trt_x_week_coef"), "novelty_slope_p": nov.get("trt_x_week_p_value")},
            p, "outputs/experiment_weekly_effects.csv",
            chart_spec={"type": "line", "title": "Weekly Night-Order Treatment Lift (%)", "x": "week_num", "y": "orders_rel_lift_pct"},
        )

    # 18. Daytime spillover
    if tool_id == "TOOL_DAYTIME_SPILLOVER":
        df = pd.read_csv(OUT / "experiment_results.csv")
        sub = df[df["family"] == "spillover"]
        sm = {r["outcome_id"]: {"abs_diff": float(r["abs_diff"]), "rel_lift_pct": float(r["rel_lift_pct"]), "ci_low": float(r["ci_low"]), "ci_high": float(r["ci_high"]), "p_value_raw": float(r["p_value_raw"]), "p_value_holm_family": float(r["p_value_holm_family"]), "stat_sig_holm": bool(r["stat_sig_alpha_0_05_holm"])} for _, r in sub.iterrows()}
        return _wrap(tool_id, eff_mode, sub.to_dict(orient="records"), sm, p, "outputs/experiment_results.csv")

    # 19. Forecast summary (reuses Phase 5 approved tool!)
    if tool_id == "TOOL_FORECAST_SUMMARY":
        s_name = p.get("series_name") or p.get("city") or "COMPANY"
        res = tool_get_forecast_summary(series_name=s_name)
        meta = json.loads((OUT / "forecast_metadata.json").read_text(encoding="utf-8"))
        daily = pd.read_csv(OUT / "forecast_daily.csv")
        d_sub = daily[daily["series_name"] == s_name].to_dict(orient="records")
        sm = {r["scenario_band"]: {"orders_28d": r["forecast_orders_28d"], "operating_contrib_inr": r["projected_operating_contrib_inr"]} for r in res["result"]}
        sm["selected_model"] = meta["selected_city_models"].get(s_name, "bottom_up(moving_avg_7)")
        return _wrap(
            tool_id, eff_mode, res["result"], sm, {"series_name": s_name},
            res["evidence_ref"],
            chart_spec={"type": "forecast", "title": f"28-Day Delivered Night-Order Forecast ({s_name})", "series": d_sub},
        )

    # 20. Forecast model backtest performance
    if tool_id == "TOOL_FORECAST_MODELS":
        df = pd.read_csv(OUT / "forecast_model_comparison.csv")
        s_name = p.get("series_name") or p.get("city") or "COMPANY"
        df = df[df["series_name"] == s_name].sort_values(["horizon_days", "mean_wape_pct"])
        return _wrap(tool_id, eff_mode, df.to_dict(orient="records"), {"series_name": s_name, "models_compared": 5}, {"series_name": s_name}, "outputs/forecast_model_comparison.csv")

    # 21. Break-even (reuses Phase 5 approved tool!)
    if tool_id == "TOOL_BREAK_EVEN":
        res = tool_get_break_even_summary()
        rows = res["result"]
        if p.get("city"):
            rows = [r for r in rows if r["scope"] == p["city"]]
        sm = {r["scope"]: {"orders": r["orders"], "break_even_orders": r["break_even_orders"], "additional_orders_needed": r["additional_orders_needed"], "required_volume_increase_pct": r["required_volume_increase_pct"], "required_fee_or_cost_improvement_inr": r["required_fee_or_cost_improvement_inr"], "status": r["status"]} for r in rows}
        return _wrap(
            tool_id, eff_mode, rows, sm, p, res["evidence_ref"],
            chart_spec={"type": "bar", "title": "Actual vs Break-Even Night Orders (56 Nights)", "x": "scope", "y": "additional_orders_needed"},
        )

    # 22. Deterministic Scenario Simulator (reuses simulator.py!)
    if tool_id == "TOOL_SCENARIO_SIM":
        base_df = pd.read_csv(OUT / "scenario_baselines.csv")
        scope = p.get("baseline_scope") or p.get("city") or "COMPANY"
        b = base_df[base_df["scope"] == scope].iloc[0]
        inp = ScenarioInputs(
            baseline_orders=float(b["orders"]),
            baseline_aov_inr=float(b["aov_inr"]),
            baseline_discount_inr=float(b["avg_discount_inr"]),
            baseline_delivery_fee_inr=float(b["avg_delivery_fee_inr"]),
            baseline_rider_cost_inr=float(b["rider_cost_inr"]),
            baseline_packaging_cost_inr=float(b["packaging_cost_inr"]),
            baseline_goods_margin_rate=0.22,
            baseline_stores=int(b["stores"]),
            baseline_nights=int(b["nights"]),
            baseline_fixed_per_store_night_inr=2300.0,
            baseline_refunded_gmv_inr=float(b["refunded_gmv_inr"]),
            volume_change_pct=float(p.get("volume_change_pct", 0.0)),
            aov_change_inr=float(p.get("aov_change_inr", 0.0)),
            discount_change_inr=float(p.get("discount_change_inr", 0.0)),
            delivery_fee_change_inr=float(p.get("delivery_fee_change_inr", 0.0)),
            rider_cost_change_inr=float(p.get("rider_cost_change_inr", 0.0)),
            fixed_per_store_night_inr=float(p.get("fixed_per_store_night_inr", 2300.0)),
            store_count=p.get("store_count"),
        )
        try:
            res = run_scenario(inp)
        except ValueError as exc:
            return _err(tool_id, f"Invalid scenario parameter combination: {exc}", eff_mode)
        return _wrap(
            tool_id, eff_mode, [res["baseline"], res["scenario"]],
            {"baseline_scope": scope, "baseline_op_inr": res["baseline"]["operating_contribution_inr"], "scenario_op_inr": res["scenario"]["operating_contribution_inr"], "delta_inr": res["delta"]["operating_contribution_delta_inr"], "scenario_orders": res["scenario"]["orders"], "contrib_per_order_inr": res["scenario"]["contrib_per_order_inr"], "status": res["scenario"]["status"], "break_even_orders": res["scenario"]["break_even_orders"]},
            p, "outputs/scenario_baselines.csv + src/decision_engine/simulator.py",
            chart_spec={"type": "scenario_compare", "title": f"Scenario vs Baseline Operating Contribution ({scope})", "baseline": res["baseline"]["operating_contribution_inr"], "scenario": res["scenario"]["operating_contribution_inr"]},
        )

    # 23. Store-network closure scenario (reuses strategy.py!)
    if tool_id == "TOOL_STORE_NETWORK":
        city = p.get("city") or "Hyderabad"
        if "avoidable_fixed_fraction" in p or "demand_transfer_fraction" in p:
            cn = pd.read_csv(OUT / "unit_economics_by_city.csv")
            row = cn[(cn["city"] == city) & (cn["day_night_label"] == "Night")].iloc[0]
            try:
                sim = simulate_store_closure(
                    store_fixed_cost_inr=float(row["fixed_store_night_cost_inr"]) / 4.0,
                    store_night_orders=float(row["delivered_orders"]) / 4.0,
                    avg_var_contrib_per_order_inr=float(row["variable_contribution_inr"]) / float(row["delivered_orders"]),
                    avoidable_fixed_fraction=float(p.get("avoidable_fixed_fraction", 0.80)),
                    demand_transfer_fraction=float(p.get("demand_transfer_fraction", 0.40)),
                )
            except ValueError as exc:
                return _err(tool_id, f"Invalid store-closure parameters: {exc}", eff_mode)
            return _wrap(tool_id, eff_mode, [{"city": city, **sim}], sim, p, "src/decision_engine/strategy.py")
        df = pd.read_csv(OUT / "store_network_scenarios.csv")
        sub = df[df["city"] == city] if city in set(df["city"]) else df
        return _wrap(tool_id, eff_mode, sub.to_dict(orient="records"), {"city": city, "scenarios": len(sub), "min_impact_inr": float(sub["net_modeled_improvement_inr"].min()), "max_impact_inr": float(sub["net_modeled_improvement_inr"].max())}, p, "outputs/store_network_scenarios.csv")

    # 24. Strategic recommendations (reuses Phase 5 approved tool + live verified evidence!)
    if tool_id == "TOOL_RECOMMENDATIONS":
        res = tool_get_recommendations(classification=p.get("classification"))
        nd = pd.read_csv(OUT / "unit_economics_night_day.csv").set_index("day_night_label")
        be = pd.read_csv(OUT / "break_even_summary.csv").set_index("scope")
        ret = pd.read_csv(OUT / "customer_retention.csv")
        ret_all = ret[ret["slice_type"] == "ALL"].iloc[0]
        exp_ec = pd.read_csv(OUT / "experiment_economic_impact.csv").iloc[0]
        exp_vc = pd.read_csv(OUT / "experiment_results.csv").set_index("outcome_id").loc["EXP_NIGHT_VAR_CONTRIB_USER"]
        city_ue = pd.read_csv(OUT / "unit_economics_by_city.csv")
        city_n = city_ue[city_ue["day_night_label"] == "Night"].set_index("city")
        fc_fin = pd.read_csv(OUT / "forecast_financial_scenarios.csv")
        fc_base = fc_fin[(fc_fin["series_name"] == "COMPANY") & (fc_fin["scenario_band"] == "base")].iloc[0]
        store_prof = pd.read_csv(OUT / "store_profitability.csv")
        prof_stores = int((store_prof["total_operating_contrib_inr"] > 0).sum())
        total_stores = int(len(store_prof))

        city_ctx = p.get("city")
        city_gaps = {
            c: {
                "op_contrib_inr": float(city_n.loc[c, "operating_contribution_inr"]),
                "var_contrib_inr": float(city_n.loc[c, "variable_contribution_inr"]),
                "fixed_inr": float(city_n.loc[c, "fixed_store_night_cost_inr"]),
                "cpo_inr": float(city_n.loc[c, "contribution_per_order_inr"]),
                "orders": int(city_n.loc[c, "delivered_orders"]),
                "add_orders": int(be.loc[c, "additional_orders_needed"]),
                "req_lift_pct": float(be.loc[c, "required_volume_increase_pct"]),
            }
            for c in ["Bengaluru", "Mumbai", "Hyderabad", "Gurugram"]
        }
        sm_rec = {
            "count": len(res["result"]),
            "ids": [r["rec_id"] for r in res["result"]],
            "focus": p.get("metric") or "primary",
            "city": city_ctx,
            "night_orders": int(nd.loc["Night", "delivered_orders"]),
            "night_op_contrib_inr": float(nd.loc["Night", "operating_contribution_inr"]),
            "night_cpo_inr": float(nd.loc["Night", "contribution_per_order_inr"]),
            "night_vc_per_order_inr": float(nd.loc["Night", "variable_contribution_inr"]) / int(nd.loc["Night", "delivered_orders"]),
            "night_fixed_inr": float(nd.loc["Night", "fixed_store_night_cost_inr"]),
            "repeat_rate_pct": float(ret_all["official_repeat_rate_pct"]),
            "retention_28d_pct": float(ret_all["retention_28d_pct"]),
            "exp_freq_lift_pct": float(exp_ec["observed_freq_lift_pct"]),
            "exp_be_lift_pct": float(exp_ec["required_break_even_lift_pct"]),
            "exp_vc_rel_pct": float(exp_vc["rel_lift_pct"]),
            "exp_vc_abs_inr": float(exp_vc["abs_diff"]),
            "fc_orders_28d": float(fc_base["forecast_orders_28d"]),
            "fc_op_contrib_inr": float(fc_base["projected_operating_contrib_inr"]),
            "profitable_stores": prof_stores,
            "total_stores": total_stores,
            "city_gaps": city_gaps,
        }
        if city_ctx:
            sn = pd.read_csv(OUT / "store_network_scenarios.csv")
            sn_c = sn[sn["city"] == city_ctx]
            if not sn_c.empty:
                sm_rec["store_closure_range"] = [
                    float(sn_c["net_modeled_improvement_inr"].min()),
                    float(sn_c["net_modeled_improvement_inr"].max()),
                ]
        return _wrap(
            tool_id, eff_mode, res["result"], sm_rec,
            {k: v for k, v in p.items() if k in {"city", "classification", "metric"}},
            "outputs/strategic_recommendations.json + outputs/unit_economics_night_day.csv + outputs/break_even_summary.csv + outputs/customer_retention.csv",
        )

    # 25. Data quality & reconciliation
    if tool_id == "TOOL_DATA_QUALITY":
        rec = json.loads((OUT / "cleaning_reconciliation.json").read_text(encoding="utf-8"))
        rr = rec["row_reconciliation"]
        sm = {**rr, "all_assertions_passed": rec["all_assertions_passed"], "assertion_count": len(rec["assertions"])}
        return _wrap(tool_id, eff_mode, [sm], sm, p, "outputs/cleaning_reconciliation.json", sql_ref="sql/business_questions/Q10.sql & Q11.sql")

    # 26. Filtered joint public cube (city x band x week x experiment_group) — with optional local DuckDB parity!
    if tool_id == "TOOL_FILTERED_CUBE":
        city, dn, wk, grp = p.get("city"), p.get("day_night", "Both"), p.get("week_num"), p.get("experiment_group")
        if eff_mode == "local_duckdb":
            import duckdb
            con = duckdb.connect(str(DB_PATH), read_only=True)
            try:
                clauses = ["is_post_launch_ist = TRUE"] if (wk is None or wk >= 9) else ["1=1"]
                args: list[Any] = []
                if city:
                    clauses.append("city = ?"); args.append(city)
                if dn in {"Night", "Day"}:
                    clauses.append("day_night_label = ?"); args.append(dn)
                if wk is not None:
                    clauses.append("week_num = ?"); args.append(wk)
                if grp:
                    clauses.append("experiment_group = ?"); args.append(grp)
                where = " AND ".join(clauses)
                row = con.execute(
                    f"""
                    SELECT COUNT(*) AS delivered_orders,
                           CAST(SUM(gmv_inr) AS DOUBLE) AS gross_gmv_inr,
                           CAST(SUM(refund_gmv_abs_inr) AS DOUBLE) AS refund_gmv_abs_inr,
                           CAST(SUM(net_gmv_inr) AS DOUBLE) AS net_gmv_inr,
                           CAST(SUM(variable_contribution_inr) AS DOUBLE) AS variable_contribution_inr,
                           SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) AS on_time_orders
                    FROM fact_delivered_orders WHERE {where}
                    """,
                    args,
                ).fetchone()
                orders, gross, ref_amt, net_gmv, vc, ot = int(row[0]), float(row[1] or 0), float(row[2] or 0), float(row[3] or 0), float(row[4] or 0), int(row[5] or 0)
                fixed_cost = None
                if grp is None and dn in {"Night", "Both"} and (wk is None or wk >= 9):
                    sc = ["1=1"]; sargs: list[Any] = []
                    if city: sc.append("city = ?"); sargs.append(city)
                    if wk is not None: sc.append("week_num = ?"); sargs.append(wk)
                    fixed_cost = float(con.execute(f"SELECT COALESCE(SUM(fixed_store_night_cost_inr),0) FROM fact_store_night_costs WHERE {' AND '.join(sc)}", sargs).fetchone()[0])
            finally:
                con.close()
            ref_src = "data/processed/nightowl.duckdb (read-only)"
        else:
            cube = pd.read_csv(OUT / "public_filter_cube.csv")
            if wk is None or wk >= 9:
                cube = cube[cube["is_post_launch_ist"] == True]  # noqa: E712
            if city: cube = cube[cube["city"] == city]
            if dn in {"Night", "Day"}: cube = cube[cube["day_night_label"] == dn]
            if wk is not None: cube = cube[cube["week_num"] == wk]
            if grp: cube = cube[cube["experiment_group"] == grp]
            orders = int(cube["delivered_orders"].sum())
            gross = float(cube["gross_gmv_inr"].sum())
            ref_amt = float(cube["refund_gmv_abs_inr"].sum())
            net_gmv = float(cube["net_gmv_inr"].sum())
            vc = float(cube["variable_contribution_inr"].sum())
            ot = int(cube["on_time_orders"].sum())
            fixed_cost = None
            if grp is None and dn in {"Night", "Both"} and (wk is None or wk >= 9):
                sn = pd.read_csv(OUT / "public_store_night_ledger_cube.csv")
                if city: sn = sn[sn["city"] == city]
                if wk is not None: sn = sn[sn["week_num"] == wk]
                fixed_cost = float(sn["fixed_store_night_cost_inr"].sum())
            ref_src = "outputs/public_filter_cube.csv + outputs/public_store_night_ledger_cube.csv"

        if orders == 0:
            return _wrap(tool_id, eff_mode, [], {"delivered_orders": 0}, p, ref_src, extra_note="No matching orders for selected filters.")
        op_c = (vc - fixed_cost) if fixed_cost is not None else None
        sm = {
            "delivered_orders": orders,
            "gross_gmv_inr": round(gross, 2),
            "net_gmv_inr": round(net_gmv, 2),
            "aov_inr": round(gross / orders, 2),
            "var_contrib_per_order_inr": round(vc / orders, 2),
            "fixed_cost_inr": round(fixed_cost, 2) if fixed_cost is not None else None,
            "operating_contrib_inr": round(op_c, 2) if op_c is not None else None,
            "contrib_per_order_inr": round(op_c / orders, 2) if op_c is not None else None,
            "on_time_pct": round(100.0 * ot / orders, 4),
            "refund_rate_pct": round(100.0 * ref_amt / gross, 4) if gross else None,
        }
        note = "Fixed store-night cost excluded when filtering by experiment_group (do not attribute shared fixed cost causally)." if grp else ""
        return _wrap(tool_id, eff_mode, [sm], sm, p, ref_src, extra_note=note)

    return _err(tool_id, f"Handler not implemented for {tool_id}.", eff_mode)
