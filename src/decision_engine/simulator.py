"""Deterministic, validated financial scenario simulator & advanced break-even engine."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ScenarioInputs:
    """Validated simulation parameters (deltas applied relative to baseline)."""

    baseline_orders: float
    baseline_aov_inr: float
    baseline_discount_inr: float
    baseline_delivery_fee_inr: float
    baseline_rider_cost_inr: float
    baseline_packaging_cost_inr: float = 7.0
    baseline_goods_margin_rate: float = 0.22
    baseline_stores: int = 16
    baseline_nights: int = 56
    baseline_fixed_per_store_night_inr: float = 2300.0
    baseline_refunded_gmv_inr: float = 0.0

    volume_change_pct: float = 0.0
    aov_change_inr: float = 0.0
    discount_change_inr: float = 0.0
    delivery_fee_change_inr: float = 0.0
    rider_cost_change_inr: float = 0.0
    packaging_cost_change_inr: float = 0.0
    goods_margin_change_pp: float = 0.0
    store_count: int | None = None
    operating_nights: int | None = None
    fixed_per_store_night_inr: float | None = None
    refund_economic_loss_fraction: float = 0.0

    def validate(self) -> None:
        if self.baseline_orders < 0:
            raise ValueError("baseline_orders must be >= 0")
        if self.volume_change_pct < -100.0:
            raise ValueError("volume_change_pct cannot be < -100%")
        new_aov = self.baseline_aov_inr + self.aov_change_inr
        new_disc = self.baseline_discount_inr + self.discount_change_inr
        new_fee = self.baseline_delivery_fee_inr + self.delivery_fee_change_inr
        new_rider = self.baseline_rider_cost_inr + self.rider_cost_change_inr
        new_pkg = self.baseline_packaging_cost_inr + self.packaging_cost_change_inr
        new_gm = self.baseline_goods_margin_rate + self.goods_margin_change_pp / 100.0
        new_stores = self.baseline_stores if self.store_count is None else self.store_count
        new_nights = self.baseline_nights if self.operating_nights is None else self.operating_nights
        new_fixed = self.baseline_fixed_per_store_night_inr if self.fixed_per_store_night_inr is None else self.fixed_per_store_night_inr

        if new_aov < 0:
            raise ValueError("Modeled AOV cannot be negative")
        if new_disc < 0 or new_disc > new_aov:
            raise ValueError("Modeled discount must be between 0 and AOV")
        if new_fee < 0 or new_rider < 0 or new_pkg < 0:
            raise ValueError("Modeled fee/rider/packaging costs cannot be negative")
        if not (0.0 <= new_gm <= 1.0):
            raise ValueError("Modeled goods margin rate must be between 0 and 1")
        if new_stores < 0 or new_nights < 0 or new_fixed < 0:
            raise ValueError("Store count, operating nights, and fixed cost must be >= 0")
        if not (0.0 <= self.refund_economic_loss_fraction <= 1.0):
            raise ValueError("refund_economic_loss_fraction must be between 0 and 1")


def compute_advanced_break_even(
    orders: float,
    aov_inr: float,
    avg_discount_inr: float,
    avg_delivery_fee_inr: float,
    rider_cost_inr: float,
    packaging_cost_inr: float,
    goods_margin_rate: float,
    fixed_cost_inr: float,
) -> dict[str, Any]:
    """Compute exact break-even volume, AOV, delivery fee, and cost-reduction levers."""
    net_rev_ord = goods_margin_rate * (aov_inr - avg_discount_inr) + avg_delivery_fee_inr
    var_c_ord = net_rev_ord - rider_cost_inr - packaging_cost_inr
    op_contrib = orders * var_c_ord - fixed_cost_inr

    if fixed_cost_inr <= 0:
        be_orders, status = 0, "NO_FIXED_COST"
    elif var_c_ord <= 0:
        be_orders, status = None, "UNREACHABLE_NONPOSITIVE_VAR_MARGIN"
    else:
        be_orders = int(math.ceil(fixed_cost_inr / var_c_ord))
        status = "ALREADY_PROFITABLE" if op_contrib >= 0 else "ACHIEVABLE_WITH_VOLUME"

    add_orders = (be_orders - orders) if be_orders is not None else None
    req_vol_pct = (100.0 * add_orders / orders) if (add_orders is not None and orders > 0) else None
    req_vc_at_curr = (fixed_cost_inr / orders) if orders > 0 else None
    vc_gap = (req_vc_at_curr - var_c_ord) if req_vc_at_curr is not None else None
    req_aov_add = (vc_gap / goods_margin_rate) if (vc_gap is not None and goods_margin_rate > 0) else None

    return {
        "net_revenue_per_order_inr": round(net_rev_ord, 4),
        "var_contrib_per_order_inr": round(var_c_ord, 4),
        "operating_contribution_inr": round(op_contrib, 2),
        "fixed_cost_inr": round(fixed_cost_inr, 2),
        "break_even_orders": be_orders,
        "additional_orders_needed": round(add_orders, 2) if add_orders is not None else None,
        "required_volume_increase_pct": round(req_vol_pct, 2) if req_vol_pct is not None else None,
        "required_var_contrib_per_order_at_current_vol": round(req_vc_at_curr, 2) if req_vc_at_curr is not None else None,
        "contrib_gap_per_order_inr": round(vc_gap, 2) if vc_gap is not None else None,
        "required_aov_increase_inr": round(req_aov_add, 2) if req_aov_add is not None else None,
        "required_fee_or_cost_improvement_inr": round(vc_gap, 2) if vc_gap is not None else None,
        "status": status,
    }


def run_scenario(params: ScenarioInputs) -> dict[str, Any]:
    """Execute deterministic baseline-vs-scenario profitability calculation."""
    params.validate()

    # Baseline
    b_fixed = params.baseline_stores * params.baseline_nights * params.baseline_fixed_per_store_night_inr
    b_be = compute_advanced_break_even(
        params.baseline_orders, params.baseline_aov_inr, params.baseline_discount_inr,
        params.baseline_delivery_fee_inr, params.baseline_rider_cost_inr,
        params.baseline_packaging_cost_inr, params.baseline_goods_margin_rate, b_fixed,
    )

    # Scenario
    s_orders = params.baseline_orders * (1.0 + params.volume_change_pct / 100.0)
    s_aov = params.baseline_aov_inr + params.aov_change_inr
    s_disc = params.baseline_discount_inr + params.discount_change_inr
    s_fee = params.baseline_delivery_fee_inr + params.delivery_fee_change_inr
    s_rider = params.baseline_rider_cost_inr + params.rider_cost_change_inr
    s_pkg = params.baseline_packaging_cost_inr + params.packaging_cost_change_inr
    s_gm = params.baseline_goods_margin_rate + params.goods_margin_change_pp / 100.0
    s_stores = params.baseline_stores if params.store_count is None else params.store_count
    s_nights = params.baseline_nights if params.operating_nights is None else params.operating_nights
    s_fixed_unit = params.baseline_fixed_per_store_night_inr if params.fixed_per_store_night_inr is None else params.fixed_per_store_night_inr
    s_fixed = s_stores * s_nights * s_fixed_unit

    s_be = compute_advanced_break_even(
        s_orders, s_aov, s_disc, s_fee, s_rider, s_pkg, s_gm, s_fixed
    )

    b_op = b_be["operating_contribution_inr"]
    s_op = s_be["operating_contribution_inr"]
    b_gmv = params.baseline_orders * params.baseline_aov_inr
    s_gmv = s_orders * s_aov
    b_ref_adj = b_op - params.refund_economic_loss_fraction * params.baseline_refunded_gmv_inr
    scale_ref = params.baseline_refunded_gmv_inr * (s_gmv / b_gmv) if b_gmv > 0 else 0.0
    s_ref_adj = s_op - params.refund_economic_loss_fraction * scale_ref

    return {
        "baseline": {
            "orders": round(params.baseline_orders, 2),
            "gmv_inr": round(b_gmv, 2),
            "net_revenue_inr": round(params.baseline_orders * b_be["net_revenue_per_order_inr"], 2),
            "variable_contribution_inr": round(params.baseline_orders * b_be["var_contrib_per_order_inr"], 2),
            "fixed_cost_inr": round(b_fixed, 2),
            "operating_contribution_inr": round(b_op, 2),
            "contrib_per_order_inr": round(b_op / params.baseline_orders, 2) if params.baseline_orders > 0 else None,
            "refund_adjusted_operating_inr": round(b_ref_adj, 2),
            "break_even_orders": b_be["break_even_orders"],
            "status": b_be["status"],
        },
        "scenario": {
            "orders": round(s_orders, 2),
            "gmv_inr": round(s_gmv, 2),
            "net_revenue_inr": round(s_orders * s_be["net_revenue_per_order_inr"], 2),
            "variable_contribution_inr": round(s_orders * s_be["var_contrib_per_order_inr"], 2),
            "fixed_cost_inr": round(s_fixed, 2),
            "operating_contribution_inr": round(s_op, 2),
            "contrib_per_order_inr": round(s_op / s_orders, 2) if s_orders > 0 else None,
            "refund_adjusted_operating_inr": round(s_ref_adj, 2),
            "break_even_orders": s_be["break_even_orders"],
            "status": s_be["status"],
        },
        "delta": {
            "orders_delta": round(s_orders - params.baseline_orders, 2),
            "operating_contribution_delta_inr": round(s_op - b_op, 2),
            "fixed_cost_delta_inr": round(s_fixed - b_fixed, 2),
            "is_profitable_scenario": bool(s_op >= 0),
        },
        "note": "Hypothetical scenario model — NOT realized savings. Official formula excludes refund deduction.",
    }
