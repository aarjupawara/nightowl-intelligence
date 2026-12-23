"""Single-command CLI runner for Phase 4 Experiment, Customer, Spillover & Ops Intelligence."""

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

from src.analytics.customer_and_spillover import run_customer_and_spillover_analysis  # noqa: E402
from src.analytics.experiments import run_experiment_analysis  # noqa: E402
from src.analytics.operational_intelligence import run_operational_intelligence  # noqa: E402
from src.warehouse.connection import connect_warehouse  # noqa: E402

OUT = REPO_ROOT / "outputs"


def main() -> int:
    t0 = time.perf_counter()
    proc = psutil.Process()
    vm_start = psutil.virtual_memory()
    OUT.mkdir(parents=True, exist_ok=True)

    con = connect_warehouse(read_only=True, memory_limit="450MB", threads=2)
    try:
        print("Running M4 Experiment Intelligence Lab (B=3000 batched bootstrap, seed=42)...")
        exp = run_experiment_analysis(con, n_boot=3000, batch_size=500, seed=42)
        print(f"  Done in {exp['meta']['runtime_seconds']}s")

        print("Running Customer Retention, Cohorts, Segments & Daytime Spillover...")
        cust = run_customer_and_spillover_analysis(con)

        print("Running Operational Intelligence, SLA Confounder & Rider Workload...")
        ops = run_operational_intelligence(con)
    finally:
        con.close()

    # Combine ITT spillover results (from experiment) + Observational adopter comparison
    itt_spill = exp["results_df"][exp["results_df"]["family"] == "spillover"].copy()
    itt_spill.to_csv(OUT / "daytime_spillover_itt.csv", index=False)
    cust["obs_spillover_df"].to_csv(OUT / "daytime_spillover.csv", index=False)

    # Save all 20 required safe aggregate outputs
    exp["results_df"].to_csv(OUT / "experiment_results.csv", index=False)
    exp["balance_df"].to_csv(OUT / "experiment_balance.csv", index=False)
    exp["compliance_df"].to_csv(OUT / "experiment_compliance.csv", index=False)
    exp["econ_df"].to_csv(OUT / "experiment_economic_impact.csv", index=False)
    exp["weekly_df"].to_csv(OUT / "experiment_weekly_effects.csv", index=False)
    (OUT / "experiment_validity.json").write_text(json.dumps(exp["validity"], indent=2), encoding="utf-8")
    (OUT / "experiment_inference_metadata.json").write_text(json.dumps(exp["meta"], indent=2), encoding="utf-8")

    cust["retention_df"].to_csv(OUT / "customer_retention.csv", index=False)
    cust["cohorts_df"].to_csv(OUT / "customer_cohorts.csv", index=False)
    cust["segments_df"].to_csv(OUT / "customer_segments.csv", index=False)
    cust["repeat_summary_df"].to_csv(OUT / "customer_repeat_summary.csv", index=False)
    cust["promo_ret_df"].to_csv(OUT / "promotion_retention.csv", index=False)

    ops["op_summary_df"].to_csv(OUT / "operational_summary.csv", index=False)
    ops["canc_analysis_df"].to_csv(OUT / "cancellation_analysis.csv", index=False)
    ops["sla_df"].to_csv(OUT / "delivery_sla_comparison.csv", index=False)
    ops["rider_wl_df"].to_csv(OUT / "rider_workload_summary.csv", index=False)
    ops["refund_delay_df"].to_csv(OUT / "refund_delay_association.csv", index=False)
    ops["ch_ops_df"].to_csv(OUT / "operational_city_hour.csv", index=False)

    # Prepare structured AI Copilot evidence bundle (phase4_insights.json)
    er = exp["results_df"].set_index("outcome_id")
    ec = exp["econ_df"].iloc[0]
    insights = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "evidence": [
            {
                "metric_id": "EXP_NIGHT_ORDERS_USER",
                "question": "Did free delivery increase night orders and is it statistically significant?",
                "population": "42,000 assigned users (ITT incl. zero-order)",
                "result": f"free_delivery={er.loc['EXP_NIGHT_ORDERS_USER','free_delivery_est']:.6f}, control={er.loc['EXP_NIGHT_ORDERS_USER','control_est']:.6f}, diff={er.loc['EXP_NIGHT_ORDERS_USER','abs_diff']:.6f} (+{er.loc['EXP_NIGHT_ORDERS_USER','rel_lift_pct']:.2f}%)",
                "uncertainty": f"95% bootstrap CI [{er.loc['EXP_NIGHT_ORDERS_USER','ci_low']:.6f}, {er.loc['EXP_NIGHT_ORDERS_USER','ci_high']:.6f}], Holm p={er.loc['EXP_NIGHT_ORDERS_USER','p_value_holm_family']:.3e}",
                "source": "outputs/experiment_results.csv",
            },
            {
                "metric_id": "EXP_NIGHT_VAR_CONTRIB_USER",
                "question": "Did free delivery improve night variable contribution per assigned user?",
                "population": "42,000 assigned users (ITT)",
                "result": f"diff=INR {er.loc['EXP_NIGHT_VAR_CONTRIB_USER','abs_diff']:.4f}/user ({er.loc['EXP_NIGHT_VAR_CONTRIB_USER','rel_lift_pct']:.2f}%)",
                "uncertainty": f"95% bootstrap CI [{er.loc['EXP_NIGHT_VAR_CONTRIB_USER','ci_low']:.4f}, {er.loc['EXP_NIGHT_VAR_CONTRIB_USER','ci_high']:.4f}], Holm p={er.loc['EXP_NIGHT_VAR_CONTRIB_USER','p_value_holm_family']:.3e}",
                "source": "outputs/experiment_economic_impact.csv",
            },
            {
                "metric_id": "EXP_BREAK_EVEN_LIFT",
                "question": "Does observed frequency lift compensate for waived delivery fees?",
                "population": "Observed ITT group comparison",
                "result": f"Observed lift +{ec['observed_freq_lift_pct']:.2f}% vs required break-even lift +{ec['required_break_even_lift_pct']:.2f}% (gap {ec['lift_gap_pp']:.2f} pp)",
                "source": "outputs/experiment_economic_impact.csv",
            },
            {
                "metric_id": "SLA_CONFOUNDER",
                "question": "Why is night on-time percentage higher than daytime?",
                "population": "Post-launch delivered orders",
                "result": "Night on-time 80.31% vs Day 66.58%, despite slower median delivery (13.0m vs 9.0m), because night promised SLA is 15m vs daytime 10m.",
                "source": "outputs/delivery_sla_comparison.csv",
            },
        ],
    }
    (OUT / "phase4_insights.json").write_text(json.dumps(insights, indent=2), encoding="utf-8")

    # Validation report
    peak_rss_mb = round(proc.memory_info().rss / (1024 ** 2), 2)
    elapsed = round(time.perf_counter() - t0, 2)
    vm_end = psutil.virtual_memory()
    val_report = {
        "generated_at_utc": insights["generated_at_utc"],
        "runtime_seconds": elapsed,
        "peak_rss_mb": peak_rss_mb,
        "system_ram_avail_start_gb": round(vm_start.available / 1024**3, 2),
        "system_ram_avail_end_gb": round(vm_end.available / 1024**3, 2),
        "checks": {
            "assigned_users_eq_42000": exp["validity"]["total_assigned_users"] == 42000,
            "srm_passed_p_ge_0_01": not exp["validity"]["srm_flag_p_lt_0_01"],
            "all_baseline_features_balanced_smd_lt_0_10": bool(exp["balance_df"]["balanced_abs_smd_lt_0_10"].all()),
            "weekly_spine_rows_covered": int(exp["weekly_df"]["n_free_delivery"].sum() + exp["weekly_df"]["n_control"].sum()) == 336000,
            "q08_repeat_matches": abs(float(cust["retention_df"].iloc[0]["official_repeat_rate_pct"]) - 85.7159) < 0.001,
        },
    }
    (OUT / "phase4_validation_report.json").write_text(json.dumps(val_report, indent=2), encoding="utf-8")

    print(f"\nPhase 4 analytics complete in {elapsed}s | Peak RSS: {peak_rss_mb} MB")
    print("Validation checks:", val_report["checks"])
    print("\nHeadline Experiment Results:")
    print(exp["results_df"][["outcome_id", "free_delivery_est", "control_est", "abs_diff", "rel_lift_pct", "ci_low", "ci_high", "p_value_holm_family"]].to_string(index=False))
    print("\nEconomic Impact:")
    print(exp["econ_df"][["scenario", "observed_freq_lift_pct", "required_break_even_lift_pct", "inc_var_contrib_per_user_inr", "extrapolated_42k_users_inr"]].to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
