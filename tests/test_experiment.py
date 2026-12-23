"""Tests validating Phase 4 M4 experiment, retention, ops outputs, privacy & all 7 live pages."""

from __future__ import annotations

import json

import pandas as pd

from src.config_loader import PROJECT_ROOT

OUT = PROJECT_ROOT / "outputs"


def test_phase4_outputs_exist_and_contain_no_pii() -> None:
    expected_csvs = [
        "experiment_results.csv",
        "experiment_balance.csv",
        "experiment_compliance.csv",
        "experiment_economic_impact.csv",
        "experiment_weekly_effects.csv",
        "daytime_spillover.csv",
        "daytime_spillover_itt.csv",
        "customer_retention.csv",
        "customer_cohorts.csv",
        "customer_segments.csv",
        "customer_repeat_summary.csv",
        "promotion_retention.csv",
        "operational_summary.csv",
        "cancellation_analysis.csv",
        "delivery_sla_comparison.csv",
        "rider_workload_summary.csv",
        "refund_delay_association.csv",
        "operational_city_hour.csv",
    ]
    for name in expected_csvs:
        p = OUT / name
        assert p.exists(), f"Missing Phase 4 output: {p}"
        df = pd.read_csv(p)
        for col in ("customer_id", "order_id", "rider_id", "refund_order_id"):
            assert col not in df.columns, f"ID column {col} leaked in {name}"


def test_experiment_validity_and_cohorts_and_sla_invariants() -> None:
    val = json.loads((OUT / "experiment_validity.json").read_text(encoding="utf-8"))
    assert val["total_assigned_users"] == 42000
    assert val["srm_flag_p_lt_0_01"] is False
    assert val["novelty_interaction_test"]["trt_x_week_coef"] < 0
    assert val["novelty_interaction_test"]["trt_x_week_p_value"] < 0.01

    res = pd.read_csv(OUT / "experiment_results.csv").set_index("outcome_id")
    assert round(float(res.loc["EXP_NIGHT_ORDERS_USER", "rel_lift_pct"]), 2) == 14.86
    assert float(res.loc["EXP_NIGHT_VAR_CONTRIB_USER", "abs_diff"]) < 0

    wk = pd.read_csv(OUT / "experiment_weekly_effects.csv")
    assert len(wk) == 8
    assert int((wk["n_free_delivery"] + wk["n_control"]).sum()) == 336000

    # Incomplete cohort cells MUST be NaN (never 0!)
    cohorts = pd.read_csv(OUT / "customer_cohorts.csv")
    assert cohorts[cohorts["cohort_week"] + cohorts["week_offset"] > 16]["retention_pct"].isna().all()

    # Mutually exclusive lifecycle segments must sum to 42,000!
    segs = pd.read_csv(OUT / "customer_segments.csv")
    lc_sum = int(segs[segs["segment_type"] == "mutually_exclusive_lifecycle"]["customers"].sum())
    assert lc_sum == 42000

    # SLA confounder invariant
    sla = pd.read_csv(OUT / "delivery_sla_comparison.csv")
    all_n = sla[(sla["city"] == "ALL_CITIES") & (sla["day_night_label"] == "Night")].iloc[0]
    all_d = sla[(sla["city"] == "ALL_CITIES") & (sla["day_night_label"] == "Day")].iloc[0]
    assert all_n["on_time_vs_promised_pct"] > all_d["on_time_vs_promised_pct"]
    assert all_n["median_actual_min"] > all_d["median_actual_min"]
    assert all_d["within_10m_pct"] > all_n["within_10m_pct"]


def test_all_7_live_dashboard_pages_render_without_exceptions() -> None:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(PROJECT_ROOT / "dashboard" / "app.py")).run(timeout=20)
    assert len(at.exception) == 0
    for page in [
        "Executive Command Center",
        "Financial Intelligence",
        "Experiment Intelligence Lab",
        "Customer Intelligence",
        "Operational Intelligence",
        "Verified Business Answers",
        "Data Trust Center",
    ]:
        at.sidebar.radio[0].set_value(page).run(timeout=20)
        assert len(at.exception) == 0, f"Exception on {page}: {at.exception}"
