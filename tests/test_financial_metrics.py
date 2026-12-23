"""Unit tests for store break-even edge cases, refund-adjusted sensitivity & weighted metrics."""

from __future__ import annotations

import pandas as pd
import pytest

from src.analytics.profitability import compute_refund_adjusted_contribution
from src.analytics.store_economics import compute_break_even_orders
from src.config_loader import PROJECT_ROOT

OUT = PROJECT_ROOT / "outputs"


def test_break_even_edge_cases() -> None:
    assert compute_break_even_orders(2300.0, 50.0) == (46, "ACHIEVABLE_WITH_VOLUME")
    assert compute_break_even_orders(2300.0, 49.0) == (47, "ACHIEVABLE_WITH_VOLUME")
    assert compute_break_even_orders(2300.0, 0.0) == (None, "UNREACHABLE_NEGATIVE_OR_ZERO_VAR_MARGIN")
    assert compute_break_even_orders(2300.0, -10.0) == (None, "UNREACHABLE_NEGATIVE_OR_ZERO_VAR_MARGIN")
    assert compute_break_even_orders(2300.0, None) == (None, "NO_ORDERS")
    assert compute_break_even_orders(0.0, 50.0) == (0, "NO_FIXED_COST")


def test_refund_adjusted_sensitivity_bounds_and_math() -> None:
    assert compute_refund_adjusted_contribution(-631513.43, 378998.28, 0.0) == -631513.43
    assert compute_refund_adjusted_contribution(-631513.43, 378998.28, 0.22) == round(-631513.43 - 0.22 * 378998.28, 2)
    with pytest.raises(ValueError):
        compute_refund_adjusted_contribution(0.0, 100.0, 1.5)


def test_weighted_unit_economics_reconcile_across_cities() -> None:
    nd = pd.read_csv(OUT / "unit_economics_night_day.csv").set_index("day_night_label")
    city = pd.read_csv(OUT / "unit_economics_by_city.csv")
    night_c = city[city["day_night_label"] == "Night"]
    assert int(night_c["delivered_orders"].sum()) == int(nd.loc["Night", "delivered_orders"])
    assert abs(float(night_c["operating_contribution_inr"].sum()) - float(nd.loc["Night", "operating_contribution_inr"])) < 0.05
    # Verify exact weighted contribution per order (never naive average of city CPOs!)
    weighted_cpo = round(float(night_c["operating_contribution_inr"].sum()) / int(night_c["delivered_orders"].sum()), 2)
    assert weighted_cpo == float(nd.loc["Night", "contribution_per_order_inr"])
    assert weighted_cpo == -21.52
