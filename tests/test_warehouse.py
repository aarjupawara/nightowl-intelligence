"""Phase 3 warehouse grain, cardinality, and fixed-cost reconciliation tests."""

from __future__ import annotations

import json
from decimal import Decimal

import pytest

from src.config_loader import PROJECT_ROOT
from src.warehouse.connection import WAREHOUSE_PATH, connect_warehouse

OUT = PROJECT_ROOT / "outputs"


@pytest.mark.dataset
def test_warehouse_grains_and_fixed_cost_reconciliation() -> None:
    if not WAREHOUSE_PATH.exists():
        pytest.skip("Local DuckDB warehouse not present.")
    con = connect_warehouse(read_only=True)
    try:
        assert con.execute("SELECT COUNT(*), COUNT(DISTINCT order_id) FROM fact_delivered_orders").fetchone() == (316981, 316981)
        assert con.execute("SELECT COUNT(*), COUNT(DISTINCT order_id) FROM fact_order_outcomes").fetchone() == (325642, 325642)
        assert con.execute("SELECT COUNT(*), COUNT(DISTINCT refund_order_id) FROM fact_refund_events").fetchone() == (10005, 10005)
        assert con.execute("SELECT COUNT(*) FROM fact_store_night_costs").fetchone()[0] == 896
        assert con.execute("SELECT COUNT(*), COUNT(DISTINCT customer_id) FROM mart_experiment_user_activity").fetchone() == (42000, 42000)
        assert con.execute("SELECT COUNT(*) FROM mart_experiment_user_week").fetchone()[0] == 336000
        # Fixed cost ledger == descriptive allocated sum (ZERO double counting, ZERO loss!)
        ledger = con.execute("SELECT CAST(SUM(fixed_store_night_cost_inr) AS DECIMAL(18,2)) FROM fact_store_night_costs").fetchone()[0]
        alloc = con.execute("SELECT CAST(SUM(allocated_store_night_cost_inr) AS DECIMAL(18,2)) FROM v_delivered_orders_with_alloc").fetchone()[0]
        assert ledger == Decimal("2060800.00")
        assert alloc == Decimal("2060800.00")
    finally:
        con.close()


def test_warehouse_reconciliation_json_passed() -> None:
    recon = json.loads((OUT / "warehouse_reconciliation.json").read_text(encoding="utf-8"))
    assert recon["all_12_verified"] is True
    assert recon["fact_delivered_orders"] == 316981
    assert recon["mart_experiment_user_week"] == 336000
    assert recon["fixed_cost_ledger_inr"] == "2060800.00"
    assert recon["allocated_fixed_sum_inr"] == "2060800.00"
