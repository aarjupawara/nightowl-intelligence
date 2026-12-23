"""Store-network consolidation, capacity planning, sensitivity & strategic recommendation engine."""

from __future__ import annotations

import math
from typing import Any

import pandas as pd

from src.decision_engine.simulator import ScenarioInputs, run_scenario


def simulate_store_closure(
    store_fixed_cost_inr: float,
    store_night_orders: float,
    avg_var_contrib_per_order_inr: float,
    avoidable_fixed_fraction: float = 0.80,
    demand_transfer_fraction: float = 0.40,
    extra_rider_cost_per_transferred_order_inr: float = 8.0,
) -> dict[str, Any]:
    """Transparent single-store / multi-store night-closure scenario (no unverified distance claims)."""
    for label, v in [
        ("avoidable_fixed_fraction", avoidable_fixed_fraction),
        ("demand_transfer_fraction", demand_transfer_fraction),
    ]:
        if not (0.0 <= v <= 1.0):
            raise ValueError(f"{label} must be between 0 and 1")
    if store_night_orders < 0 or store_fixed_cost_inr < 0 or extra_rider_cost_per_transferred_order_inr < 0:
        raise ValueError("Orders, fixed cost, and transfer cost must be >= 0")

    avoided_fixed = store_fixed_cost_inr * avoidable_fixed_fraction
    transferred_orders = store_night_orders * demand_transfer_fraction
    lost_orders = store_night_orders - transferred_orders
    lost_var_contrib = lost_orders * avg_var_contrib_per_order_inr
    incremental_transfer_cost = transferred_orders * extra_rider_cost_per_transferred_order_inr
    net_impact = avoided_fixed - lost_var_contrib - incremental_transfer_cost

    return {
        "avoided_fixed_cost_inr": round(avoided_fixed, 2),
        "transferred_orders": round(transferred_orders, 2),
        "lost_orders": round(lost_orders, 2),
        "lost_var_contrib_inr": round(lost_var_contrib, 2),
        "incremental_transfer_cost_inr": round(incremental_transfer_cost, 2),
        "net_modeled_improvement_inr": round(net_impact, 2),
        "coverage_feasibility": "UNVERIFIED — requires customer lat/long, travel-time & capacity telemetry",
    }


def compute_illustrative_rider_capacity(
    expected_hourly_orders: float,
    available_riders: int,
    assumed_cycle_minutes: float = 25.0,
    target_utilization: float = 0.80,
) -> dict[str, Any]:
    """Simplified homogeneous single-order capacity planning helper (illustrative only)."""
    if assumed_cycle_minutes <= 0 or not (0.0 < target_utilization <= 1.0):
        raise ValueError("assumed_cycle_minutes must be > 0 and target_utilization in (0, 1]")
    if expected_hourly_orders < 0 or available_riders < 0:
        raise ValueError("expected_hourly_orders and available_riders must be >= 0")

    hourly_cap = available_riders * 60.0 / assumed_cycle_minutes
    req_riders = int(math.ceil(expected_hourly_orders * assumed_cycle_minutes / (60.0 * target_utilization))) if expected_hourly_orders > 0 else 0
    return {
        "hourly_capacity_orders": round(hourly_cap, 2),
        "required_riders_at_target_util": req_riders,
        "implied_utilization_pct": round(100.0 * expected_hourly_orders / hourly_cap, 2) if hourly_cap > 0 else None,
        "warning": "Illustrative planning formula ONLY. Actual rider shifts, availability & full cycle minutes are NOT in source data.",
    }


def run_one_way_sensitivity(base: ScenarioInputs) -> pd.DataFrame:
    """Compute one-way sensitivity tornado table around verified baseline."""
    levers = [
        ("Order Volume", "volume_change_pct", -20.0, 20.0, "-20%", "+20%"),
        ("AOV (INR)", "aov_change_inr", -50.0, 50.0, "-₹50", "+₹50"),
        ("Delivery Fee (INR)", "delivery_fee_change_inr", -10.0, 15.0, "-₹10", "+₹15"),
        ("Avg Discount (INR)", "discount_change_inr", -10.0, 10.0, "-₹10", "+₹10"),
        ("Rider Cost (INR)", "rider_cost_change_inr", -10.0, 10.0, "-₹10", "+₹10"),
        ("Fixed Cost / Store-Night (INR)", "fixed_per_store_night_inr", base.baseline_fixed_per_store_night_inr - 400.0, base.baseline_fixed_per_store_night_inr + 400.0, "-₹400", "+₹400"),
    ]
    base_res = run_scenario(base)["baseline"]["operating_contribution_inr"]
    rows = []
    for label, field_name, lo_val, hi_val, lo_lbl, hi_lbl in levers:
        p_lo = ScenarioInputs(**{**base.__dict__, field_name: lo_val})
        p_hi = ScenarioInputs(**{**base.__dict__, field_name: hi_val})
        op_lo = run_scenario(p_lo)["scenario"]["operating_contribution_inr"]
        op_hi = run_scenario(p_hi)["scenario"]["operating_contribution_inr"]
        rows.append(
            {
                "lever": label,
                "low_label": lo_lbl,
                "high_label": hi_lbl,
                "baseline_operating_inr": round(base_res, 2),
                "low_operating_inr": round(op_lo, 2),
                "high_operating_inr": round(op_hi, 2),
                "low_delta_inr": round(op_lo - base_res, 2),
                "high_delta_inr": round(op_hi - base_res, 2),
                "swing_inr": round(abs(op_hi - op_lo), 2),
            }
        )
    return pd.DataFrame(rows).sort_values("swing_inr", ascending=False)


def build_strategic_recommendations(
    city_night_df: pd.DataFrame,
    store_be_df: pd.DataFrame,
    exp_econ_df: pd.DataFrame,
    novelty_p: float,
    forecast_company_op: float,
) -> list[dict[str, Any]]:
    """Deterministic, guardrail-driven recommendation registry (human review required)."""
    recs: list[dict[str, Any]] = []

    # 1. Blanket free delivery policy -> FIX (Stop blanket waiver!)
    ec0 = exp_econ_df.iloc[0]
    p_txt = "p<0.0001" if novelty_p < 1e-4 else f"p={novelty_p:.4f}"
    recs.append(
        {
            "rec_id": "REC-001",
            "scope": "Company-wide Night Delivery Fee Policy",
            "classification": "FIX",
            "recommended_action": "End blanket INR 25 free delivery at night; pivot to a targeted minimum-basket or time-limited acquisition test.",
            "supporting_evidence": f"ITT lift +{ec0['observed_freq_lift_pct']:.2f}% falls short of +{ec0['required_break_even_lift_pct']:.2f}% break-even lift; variable contrib fell INR {ec0['inc_var_contrib_per_user_inr']:.2f}/user (W9 +36.6% -> W16 -0.03%, slope {p_txt} — consistent with novelty decay, mechanism not proven).",
            "business_objective": "Recover ~INR 25/order margin erosion on non-incremental repeat orders while testing targeted incentives.",
            "assumptions": "No company-wide rollout interference beyond observed experiment; user-level elasticity may differ under new threshold.",
            "uncertainty": "Hypothetical all-user policy contrast (-INR 524,050) is NOT booked loss; 8-week horizon only.",
            "risks": "Short-term dip in night order volume among price-sensitive customers.",
            "required_data": "Order-level price sensitivity under intermediate thresholds (e.g., free delivery >= INR 499 or 599).",
            "proposed_pilot": "Store/cluster-randomized test: control (₹25 fee) vs ₹10 fee vs free ≥ ₹599 basket.",
            "success_metrics": "Variable contribution per assigned user > control; retain >= 90% repeat intensity.",
            "stop_rollback_criteria": "Total variable contribution per user falls >5% below control after 4 weeks.",
            "requires_human_review": True,
        }
    )

    # 2. City-level recommendations driven by explicit financial thresholds
    for _, row in city_night_df.iterrows():
        city = str(row["city"])
        op = float(row["operating_contribution_inr"])
        vc = float(row["variable_contribution_inr"])
        cpo = float(row["contribution_per_order_inr"])
        orders_val = float(row["delivered_orders"])
        fc_val = float(row["fixed_store_night_cost_inr"])
        vc_per_ord = vc / orders_val if orders_val > 0 else 0.0
        city_stores = store_be_df[store_be_df["city"] == city] if "city" in store_be_df.columns else pd.DataFrame()
        n_stores = len(city_stores) if len(city_stores) > 0 else 4
        n_store_nights = float(n_stores * 56)
        if vc_per_ord > 0:
            be_orders = int(math.ceil(fc_val / vc_per_ord))
            gap_orders = max(0, be_orders - int(orders_val))
            gap_pct = (100.0 * gap_orders / orders_val) if orders_val > 0 else 0.0
            gap_per_sn = gap_orders / n_store_nights if n_store_nights > 0 else 0.0
        else:
            gap_orders, gap_pct, gap_per_sn = 0, 0.0, 0.0
        if op >= 0:
            cls, action = "KEEP", f"Maintain {city} {n_stores}-store night operations."
        elif cpo >= -15.0 and vc > 0:
            cls, action = (
                "EXPANSION CANDIDATE",
                f"Keep {city} night stores open; close break-even gap (+{gap_orders:,} orders, +{gap_pct:.2f}% / +{gap_per_sn:.2f} orders/store-night) via AOV/basket bundles and fee discipline.",
            )
        else:
            cls, action = (
                "REVIEW",
                f"Conduct deep operational/coverage review for {city} night stores (+{gap_orders:,} orders, +{gap_pct:.2f}% / +{gap_per_sn:.2f} orders/store-night to break even; consolidation 4→2 or peak-window hours remain UNVERIFIED pending avoidable-cost & distance data).",
            )

        recs.append(
            {
                "rec_id": f"REC-CITY-{city[:3].upper()}",
                "scope": f"{city} (4 Night-Enabled Stores)",
                "classification": cls,
                "recommended_action": action,
                "supporting_evidence": f"Night operating contrib INR {op:,.2f} (INR {cpo:,.2f}/order), positive variable contrib INR {vc:,.2f} across {int(row['delivered_orders']):,} orders.",
                "business_objective": "Eliminate fixed-cost drag without destroying profitable core demand.",
                "assumptions": "Constant observed AOV/cost mix; closure scenarios assume unverified avoidable cost % & transfer %.",
                "uncertainty": f"28-day bottom-up company baseline forecast projects INR {forecast_company_op:,.0f} operating contrib under current mix.",
                "risks": "Premature store closure could lose high-LTV Mixed Day & Night customers (avg ₹547 var contrib/user).",
                "required_data": "Lease/shift avoidable costs, customer lat/long, travel times, live rider availability.",
                "proposed_pilot": "Test selective hour-window or 4→3 store pilot ONLY after validating avoidable fixed cost.",
                "success_metrics": "Net operating contribution improvement > 0 AND cancellation rate < 4.5%.",
                "stop_rollback_criteria": "Transferred-order delivery time > 18m median or Mixed-customer churn spike.",
                "requires_human_review": True,
            }
        )

    # 3. Telemetry & SLA clarity recommendation
    recs.append(
        {
            "rec_id": "REC-OPS-001",
            "scope": "Operations Telemetry & SLA Reporting",
            "classification": "INSUFFICIENT EVIDENCE",
            "recommended_action": "Instrument shift schedules, dispatch timestamps, cancellation initiator codes, and refund-funding tags before staffing or closure mandates.",
            "supporting_evidence": "Source data lacks rider availability, full cycle duration, cancellation reason, and refund recovery splits; Night SLA (80.3%) vs Day (66.6%) is confounded by 15m vs 10m promises.",
            "business_objective": "Unlock causal staffing, cancellation-reduction, and true refund-adjusted P&L decisions.",
            "assumptions": "Engineering telemetry can be added cleanly to order/dispatch events.",
            "uncertainty": "Current operational metrics are descriptive associations only.",
            "risks": "Making permanent staffing/closure changes on incomplete operational telemetry.",
            "required_data": "Rider online logs, batch flags, cancellation codes, supplier/customer refund recovery.",
            "proposed_pilot": "Deploy telemetry on 2 Bengaluru & 2 Hyderabad stores first.",
            "success_metrics": "100% of cancelled attempts carry reason/initiator; shift utilization measurable.",
            "stop_rollback_criteria": "N/A — instrumentation only.",
            "requires_human_review": True,
        }
    )
    return recs
