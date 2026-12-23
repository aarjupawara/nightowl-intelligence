"""Phase 5 tests for simulator, break-even edge cases, store closure, capacity, privacy & 8 live pages."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from src.config_loader import PROJECT_ROOT
from src.decision_engine.copilot_tools import tool_get_forecast_summary, tool_get_recommendations
from src.decision_engine.simulator import ScenarioInputs, compute_advanced_break_even, run_scenario
from src.decision_engine.strategy import compute_illustrative_rider_capacity, simulate_store_closure

OUT = PROJECT_ROOT / "outputs"


def test_simulator_reproduces_baseline_and_validates_inputs() -> None:
    base = pd.read_csv(OUT / "scenario_baselines.csv").set_index("scope").loc["COMPANY"]
    params = ScenarioInputs(
        baseline_orders=float(base["orders"]),
        baseline_aov_inr=float(base["aov_inr"]),
        baseline_discount_inr=float(base["avg_discount_inr"]),
        baseline_delivery_fee_inr=float(base["avg_delivery_fee_inr"]),
        baseline_rider_cost_inr=float(base["rider_cost_inr"]),
        baseline_packaging_cost_inr=7.0,
        baseline_goods_margin_rate=0.22,
        baseline_stores=16,
        baseline_nights=56,
        baseline_fixed_per_store_night_inr=2300.0,
        baseline_refunded_gmv_inr=float(base["refunded_gmv_inr"]),
    )
    res = run_scenario(params)
    assert res["delta"]["operating_contribution_delta_inr"] == 0.0
    assert abs(res["baseline"]["operating_contribution_inr"] - (-631513.43)) < 1.0

    # Validation errors
    with pytest.raises(ValueError):
        run_scenario(ScenarioInputs(**{**params.__dict__, "volume_change_pct": -150.0}))
    with pytest.raises(ValueError):
        run_scenario(ScenarioInputs(**{**params.__dict__, "discount_change_inr": 9999.0}))


def test_break_even_closure_capacity_edge_cases() -> None:
    assert compute_advanced_break_even(100, 500, 0, 0, 150, 7, 0.22, 2300)["status"] == "UNREACHABLE_NONPOSITIVE_VAR_MARGIN"
    assert compute_advanced_break_even(100, 500, 0, 25, 58, 7, 0.22, 0.0)["status"] == "NO_FIXED_COST"
    assert compute_advanced_break_even(100, 500, 0, 25, 58, 7, 0.22, 2300.0)["status"] == "ALREADY_PROFITABLE"

    cl = simulate_store_closure(100000, 1000, 50, avoidable_fixed_fraction=0.8, demand_transfer_fraction=0.5, extra_rider_cost_per_transferred_order_inr=10)
    assert cl["avoided_fixed_cost_inr"] == 80000.0
    assert cl["lost_var_contrib_inr"] == 25000.0
    assert cl["incremental_transfer_cost_inr"] == 5000.0
    assert cl["net_modeled_improvement_inr"] == 50000.0

    cap = compute_illustrative_rider_capacity(120, 40, assumed_cycle_minutes=20.0, target_utilization=0.8)
    assert cap["hourly_capacity_orders"] == 120.0
    assert cap["required_riders_at_target_util"] == 50


def test_copilot_tools_and_privacy_and_all_8_pages() -> None:
    fc_tool = tool_get_forecast_summary("COMPANY")
    assert fc_tool["tool_id"] == "TOOL_FORECAST_SUMMARY"
    recs_tool = tool_get_recommendations("FIX")
    assert len(recs_tool["result"]) >= 1
    assert all(r["requires_human_review"] is True for r in recs_tool["result"])

    # Privacy scan across all Phase 5 CSV outputs
    for fname in [
        "forecast_daily.csv", "forecast_weekly.csv", "forecast_backtest_results.csv",
        "forecast_model_comparison.csv", "forecast_financial_scenarios.csv",
        "break_even_summary.csv", "scenario_baselines.csv", "scenario_comparison.csv",
        "fee_strategy_analysis.csv", "store_network_scenarios.csv", "sensitivity_analysis.csv",
    ]:
        df = pd.read_csv(OUT / fname)
        for bad in ("customer_id", "order_id", "rider_id"):
            assert bad not in df.columns

    # Smoke test all 8 live pages!
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(PROJECT_ROOT / "dashboard" / "app.py")).run(timeout=20)
    assert len(at.exception) == 0
    for page in [
        "Executive Command Center",
        "Decision Intelligence Studio",
        "Financial Intelligence",
        "Experiment Intelligence Lab",
        "Customer Intelligence",
        "Operational Intelligence",
        "Verified Business Answers",
        "Data Trust Center",
    ]:
        at.sidebar.radio[0].set_value(page).run(timeout=20)
        assert len(at.exception) == 0, f"Exception on {page}: {at.exception}"
