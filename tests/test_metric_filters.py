"""Tests for semantic metric filter validation & parameterized safe SQL engine."""

from __future__ import annotations

import pytest

from src.metrics.filter_policy import MetricFilterSpec
from src.metrics.metric_engine import query_unit_economics_summary
from src.warehouse.connection import WAREHOUSE_PATH


def test_filter_policy_validation_and_allocation_mode() -> None:
    f_direct = MetricFilterSpec(cities=("Bengaluru", "Mumbai"))
    assert f_direct.uses_descriptive_fixed_cost_allocation() is False
    sql, params = f_direct.to_sql_where("f")
    assert "f.city IN (?, ?)" in sql
    assert params == ["Bengaluru", "Mumbai"]

    f_alloc = MetricFilterSpec(cities=("Hyderabad",), hour_bands=("night_00_03",))
    assert f_alloc.uses_descriptive_fixed_cost_allocation() is True

    with pytest.raises(ValueError, match="Unsupported city"):
        MetricFilterSpec(cities=("Atlantis",))


@pytest.mark.dataset
def test_metric_engine_matches_official_totals() -> None:
    if not WAREHOUSE_PATH.exists():
        pytest.skip("Local DuckDB warehouse not present.")
    res = query_unit_economics_summary(MetricFilterSpec(hour_bands=("night_00_03",)))
    assert res["result"]["delivered_orders"] == 29343
    assert res["result"]["store_night_fixed_cost_inr"] == 2060800.0
    assert res["result"]["contrib_per_order_inr"] == -21.52
    assert res["allocation_mode"] == "descriptive_proportional_order_allocation"
