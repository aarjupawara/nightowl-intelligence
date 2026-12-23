"""Single-command CLI runner for Phase 5 Demand Forecasting & Decision Intelligence Engine."""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import psutil

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.decision_engine.simulator import (  # noqa: E402
    ScenarioInputs,
    compute_advanced_break_even,
    run_scenario,
)
from src.decision_engine.strategy import (  # noqa: E402
    build_strategic_recommendations,
    run_one_way_sensitivity,
    simulate_store_closure,
)
from src.forecasting.forecast_pipeline import run_forecast_pipeline  # noqa: E402
from src.warehouse.connection import connect_warehouse  # noqa: E402

OUT = REPO_ROOT / "outputs"


def main() -> int:
    t0 = time.perf_counter()
    proc = psutil.Process()
    vm_start = psutil.virtual_memory()
    OUT.mkdir(parents=True, exist_ok=True)

    con = connect_warehouse(read_only=True, memory_limit="400MB", threads=2)
    try:
        print("Running chronological backtests & 28-day coherent forecast...")
        fc = run_forecast_pipeline(con)

        # Pull verified 56-night baselines directly from warehouse
        city_night = con.execute(
            """
            SELECT city,
                   delivered_orders,
                   CAST(gross_gmv_inr AS DOUBLE) AS gross_gmv_inr,
                   CAST(refund_gmv_abs_inr AS DOUBLE) AS refund_gmv_abs_inr,
                   CAST(discount_inr AS DOUBLE) AS discount_inr,
                   CAST(delivery_fee_inr AS DOUBLE) AS delivery_fee_inr,
                   CAST(rider_cost_inr AS DOUBLE) AS rider_cost_inr,
                   CAST(packaging_cost_inr AS DOUBLE) AS packaging_cost_inr,
                   CAST(variable_contribution_inr AS DOUBLE) AS variable_contribution_inr,
                   CAST(fixed_store_night_cost_inr AS DOUBLE) AS fixed_store_night_cost_inr,
                   CAST(operating_contribution_inr AS DOUBLE) AS operating_contribution_inr,
                   CAST(contribution_per_order_inr AS DOUBLE) AS contribution_per_order_inr
            FROM mart_city_profitability
            WHERE day_night_label = 'Night'
            ORDER BY city
            """
        ).df()
        store_be = pd.read_csv(OUT / "store_break_even.csv")
        exp_econ = pd.read_csv(OUT / "experiment_economic_impact.csv")
        validity = json.loads((OUT / "experiment_validity.json").read_text(encoding="utf-8"))
    finally:
        con.close()

    # Save forecast outputs
    fc["daily_fc"].to_csv(OUT / "forecast_daily.csv", index=False)
    fc["weekly_fc"].to_csv(OUT / "forecast_weekly.csv", index=False)
    fc["fold_df"].to_csv(OUT / "forecast_backtest_results.csv", index=False)
    fc["comp_df"].to_csv(OUT / "forecast_model_comparison.csv", index=False)
    (OUT / "forecast_metadata.json").write_text(json.dumps(fc["meta"], indent=2), encoding="utf-8")
    fc["fin_fc_df"].to_csv(OUT / "forecast_financial_scenarios.csv", index=False)

    # Company 56-night exact baseline ScenarioInputs
    tot_ord = float(city_night["delivered_orders"].sum())
    base_company = ScenarioInputs(
        baseline_orders=tot_ord,
        baseline_aov_inr=float(city_night["gross_gmv_inr"].sum()) / tot_ord,
        baseline_discount_inr=float(city_night["discount_inr"].sum()) / tot_ord,
        baseline_delivery_fee_inr=float(city_night["delivery_fee_inr"].sum()) / tot_ord,
        baseline_rider_cost_inr=float(city_night["rider_cost_inr"].sum()) / tot_ord,
        baseline_packaging_cost_inr=7.0,
        baseline_goods_margin_rate=0.22,
        baseline_stores=16,
        baseline_nights=56,
        baseline_fixed_per_store_night_inr=2300.0,
        baseline_refunded_gmv_inr=float(city_night["refund_gmv_abs_inr"].sum()),
    )

    # 1. Scenario Baselines (Company + 4 Cities)
    base_rows = [{
        "scope": "COMPANY",
        "orders": tot_ord,
        "aov_inr": round(base_company.baseline_aov_inr, 4),
        "avg_discount_inr": round(base_company.baseline_discount_inr, 4),
        "avg_delivery_fee_inr": round(base_company.baseline_delivery_fee_inr, 4),
        "rider_cost_inr": round(base_company.baseline_rider_cost_inr, 4),
        "packaging_cost_inr": 7.0,
        "stores": 16,
        "nights": 56,
        "fixed_cost_inr": 2060800.0,
        "refunded_gmv_inr": round(base_company.baseline_refunded_gmv_inr, 2),
    }]
    be_rows = [{
        "scope": "COMPANY",
        "orders": tot_ord,
        **compute_advanced_break_even(
            tot_ord, base_company.baseline_aov_inr, base_company.baseline_discount_inr,
            base_company.baseline_delivery_fee_inr, base_company.baseline_rider_cost_inr,
            7.0, 0.22, 2060800.0,
        ),
    }]
    for _, r in city_night.iterrows():
        n = float(r["delivered_orders"])
        aov = float(r["gross_gmv_inr"]) / n
        disc = float(r["discount_inr"]) / n
        fee = float(r["delivery_fee_inr"]) / n
        rc = float(r["rider_cost_inr"]) / n
        fc_val = float(r["fixed_store_night_cost_inr"])
        base_rows.append({
            "scope": str(r["city"]),
            "orders": n,
            "aov_inr": round(aov, 4),
            "avg_discount_inr": round(disc, 4),
            "avg_delivery_fee_inr": round(fee, 4),
            "rider_cost_inr": round(rc, 4),
            "packaging_cost_inr": 7.0,
            "stores": 4,
            "nights": 56,
            "fixed_cost_inr": fc_val,
            "refunded_gmv_inr": round(float(r["refund_gmv_abs_inr"]), 2),
        })
        be_rows.append({
            "scope": str(r["city"]),
            "orders": n,
            **compute_advanced_break_even(n, aov, disc, fee, rc, 7.0, 0.22, fc_val),
        })
    pd.DataFrame(base_rows).to_csv(OUT / "scenario_baselines.csv", index=False)
    pd.DataFrame(be_rows).to_csv(OUT / "break_even_summary.csv", index=False)

    # 2. Named Policy / Scenario Comparisons
    named_scenarios = [
        ("Baseline (Current Mixed)", {}),
        ("End Blanket Free Delivery (Avg ₹25, -5% vol)", {"delivery_fee_change_inr": 25.0 - base_company.baseline_delivery_fee_inr, "volume_change_pct": -5.0}),
        ("End Blanket Free Delivery + Cut NIGHT15 (-₹5 disc)", {"delivery_fee_change_inr": 25.0 - base_company.baseline_delivery_fee_inr, "discount_change_inr": -5.0, "volume_change_pct": -7.0}),
        ("Raise Basket AOV +₹75 (Min-Basket Focus)", {"aov_change_inr": 75.0}),
        ("Rider Efficiency (-₹6/order) + ₹25 Fee", {"rider_cost_change_inr": -6.0, "delivery_fee_change_inr": 25.0 - base_company.baseline_delivery_fee_inr, "volume_change_pct": -5.0}),
        ("Store Consolidation (16→12 stores, 100% avoidable assumed)", {"store_count": 12, "volume_change_pct": -10.0}),
    ]
    scen_rows = []
    for name, kw in named_scenarios:
        res = run_scenario(ScenarioInputs(**{**base_company.__dict__, **kw}))
        scen_rows.append({
            "scenario_name": name,
            "orders": res["scenario"]["orders"],
            "gmv_inr": res["scenario"]["gmv_inr"],
            "variable_contribution_inr": res["scenario"]["variable_contribution_inr"],
            "fixed_cost_inr": res["scenario"]["fixed_cost_inr"],
            "operating_contribution_inr": res["scenario"]["operating_contribution_inr"],
            "contrib_per_order_inr": res["scenario"]["contrib_per_order_inr"],
            "delta_vs_baseline_inr": res["delta"]["operating_contribution_delta_inr"],
            "status": res["scenario"]["status"],
        })
    pd.DataFrame(scen_rows).to_csv(OUT / "scenario_comparison.csv", index=False)

    # 3. Fee-policy strategy table (explicitly labeling causal vs user-assumption policies!)
    fee_rows = [
        {"policy": "Current Mixed (54% Free / 46% ₹25)", "evidence_type": "observed_actual", "avg_fee_inr": round(base_company.baseline_delivery_fee_inr, 2), "assumed_vol_vs_base_pct": 0.0, "modeled_operating_contrib_inr": run_scenario(base_company)["baseline"]["operating_contribution_inr"]},
        {"policy": "Blanket Free Delivery (₹0 All Users)", "evidence_type": "experiment_arm_free_delivery_hypothetical", "avg_fee_inr": 0.0, "assumed_vol_vs_base_pct": 6.8, "modeled_operating_contrib_inr": run_scenario(ScenarioInputs(**{**base_company.__dict__, "delivery_fee_change_inr": -base_company.baseline_delivery_fee_inr, "volume_change_pct": 6.8}))["scenario"]["operating_contribution_inr"]},
        {"policy": "No Blanket Waiver (₹25 All Users, -6% vol)", "evidence_type": "experiment_arm_control_hypothetical", "avg_fee_inr": 25.0, "assumed_vol_vs_base_pct": -6.0, "modeled_operating_contrib_inr": run_scenario(ScenarioInputs(**{**base_company.__dict__, "delivery_fee_change_inr": 25.0 - base_company.baseline_delivery_fee_inr, "volume_change_pct": -6.0}))["scenario"]["operating_contribution_inr"]},
        {"policy": "Partial Fee Subsidy (₹12 Avg, -2% vol)", "evidence_type": "illustrative_assumption_not_causal", "avg_fee_inr": 12.0, "assumed_vol_vs_base_pct": -2.0, "modeled_operating_contrib_inr": run_scenario(ScenarioInputs(**{**base_company.__dict__, "delivery_fee_change_inr": 12.0 - base_company.baseline_delivery_fee_inr, "volume_change_pct": -2.0}))["scenario"]["operating_contribution_inr"]},
        {"policy": "Min-Basket Waiver (₹25 fee, +₹60 AOV, -3% vol)", "evidence_type": "illustrative_assumption_not_causal", "avg_fee_inr": 25.0, "assumed_vol_vs_base_pct": -3.0, "modeled_operating_contrib_inr": run_scenario(ScenarioInputs(**{**base_company.__dict__, "delivery_fee_change_inr": 25.0 - base_company.baseline_delivery_fee_inr, "aov_change_inr": 60.0, "volume_change_pct": -3.0}))["scenario"]["operating_contribution_inr"]},
    ]
    pd.DataFrame(fee_rows).to_csv(OUT / "fee_strategy_analysis.csv", index=False)

    # 4. Store-network closure scenarios for Hyderabad & Gurugram (worst 4-store cities)
    sn_rows = []
    for city in ["Hyderabad", "Gurugram"]:
        c_row = city_night[city_night["city"] == city].iloc[0]
        c_fc_one = float(c_row["fixed_store_night_cost_inr"]) / 4.0
        c_ord_one = float(c_row["delivered_orders"]) / 4.0
        c_vc_ord = float(c_row["variable_contribution_inr"]) / float(c_row["delivered_orders"])
        for avoid_f, trans_f, lbl in [
            (0.50, 0.30, "Conservative (50% avoidable, 30% transfer)"),
            (0.80, 0.50, "Moderate (80% avoidable, 50% transfer)"),
            (1.00, 0.70, "Optimistic (100% avoidable, 70% transfer)"),
        ]:
            sim = simulate_store_closure(c_fc_one, c_ord_one, c_vc_ord, avoid_f, trans_f, 8.0)
            sn_rows.append({"city": city, "stores_closed_hypothetical": 1, "scenario": lbl, **sim})
    pd.DataFrame(sn_rows).to_csv(OUT / "store_network_scenarios.csv", index=False)

    # 5. One-way sensitivity tornado table
    sens_df = run_one_way_sensitivity(base_company)
    sens_df.to_csv(OUT / "sensitivity_analysis.csv", index=False)

    # 6. Strategic Recommendation Engine
    comp_base_fc = fc["fin_fc_df"][(fc["fin_fc_df"]["series_name"] == "COMPANY") & (fc["fin_fc_df"]["scenario_band"] == "base")].iloc[0]
    recs = build_strategic_recommendations(
        city_night, store_be, exp_econ,
        float(validity["novelty_interaction_test"]["trt_x_week_p_value"]),
        float(comp_base_fc["projected_operating_contrib_inr"]),
    )
    (OUT / "strategic_recommendations.json").write_text(json.dumps(recs, indent=2), encoding="utf-8")

    # 7. CFO Decision Evidence Package (decision_evidence.json)
    evidence = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "historical_56n_operating_contrib_inr": round(run_scenario(base_company)["baseline"]["operating_contribution_inr"], 2),
        "forecast_28d_base_orders": float(comp_base_fc["forecast_orders_28d"]),
        "forecast_28d_base_operating_contrib_inr": float(comp_base_fc["projected_operating_contrib_inr"]),
        "forecast_28d_fixed_cost_inr": float(comp_base_fc["fixed_store_night_cost_28d_inr"]),
        "selected_city_models": fc["meta"]["selected_city_models"],
        "headline_experiment": "Free delivery lifted orders +14.86% (p=1.66e-10) but reduced var contrib -₹12.48/user (p=1.10e-47); lift decayed from +36.6% (W9) to -0.03% (W16).",
        "top_recommendation_ids": [r["rec_id"] for r in recs],
        "status": "Evidence package ready for Phase 6 CFO PDF memo & Hybrid AI Copilot.",
    }
    (OUT / "decision_evidence.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")

    # Validation report
    peak_rss_mb = round(proc.memory_info().rss / (1024 ** 2), 2)
    elapsed = round(time.perf_counter() - t0, 2)
    vm_end = psutil.virtual_memory()
    b_check = run_scenario(base_company)["baseline"]
    val = {
        "runtime_seconds": elapsed,
        "peak_rss_mb": peak_rss_mb,
        "ram_avail_start_gb": round(vm_start.available / 1024**3, 2),
        "ram_avail_end_gb": round(vm_end.available / 1024**3, 2),
        "checks": {
            "baseline_orders_exact": b_check["orders"] == 29343.0,
            "baseline_op_contrib_within_1_inr": abs(b_check["operating_contribution_inr"] - (-631513.43)) < 1.0,
            "forecast_28d_fixed_cost_exact": float(comp_base_fc["fixed_store_night_cost_28d_inr"]) == 1030400.0,
            "forecast_horizon_28d_per_series": len(fc["daily_fc"]) == 5 * 28,
            "all_forecasts_nonnegative": bool((fc["daily_fc"]["forecast_base_orders"] >= 0).all()),
        },
    }
    (OUT / "phase5_validation_report.json").write_text(json.dumps(val, indent=2), encoding="utf-8")

    print(f"\nPhase 5 analytics complete in {elapsed}s | Peak RSS: {peak_rss_mb} MB")
    print("Validation checks:", val["checks"])
    print("Selected city models:", fc["meta"]["selected_city_models"])
    print("\n28-Day Financial Forecast (COMPANY):")
    print(fc["fin_fc_df"][fc["fin_fc_df"]["series_name"] == "COMPANY"][["scenario_band", "forecast_orders_28d", "projected_gmv_inr", "projected_var_contrib_inr", "fixed_store_night_cost_28d_inr", "projected_operating_contrib_inr"]].to_string(index=False))
    print("\nTop Sensitivity Levers:")
    print(sens_df[["lever", "low_delta_inr", "high_delta_inr", "swing_inr"]].to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
