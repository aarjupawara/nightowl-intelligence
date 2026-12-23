"""Store profitability & break-even calculations with strict edge-case handling."""

from __future__ import annotations

import math

import pandas as pd


def compute_break_even_orders(fixed_cost_inr: float, avg_var_contrib_per_order_inr: float | None) -> tuple[int | None, str]:
    """Compute ceiling(fixed_cost / avg_var_contrib) safely handling zero/negative margins.

    Returns (break_even_orders_or_None, status_label).
    """
    if fixed_cost_inr <= 0:
        return 0, "NO_FIXED_COST"
    if avg_var_contrib_per_order_inr is None or math.isnan(avg_var_contrib_per_order_inr):
        return None, "NO_ORDERS"
    if avg_var_contrib_per_order_inr <= 0:
        return None, "UNREACHABLE_NEGATIVE_OR_ZERO_VAR_MARGIN"
    return int(math.ceil(fixed_cost_inr / avg_var_contrib_per_order_inr)), "ACHIEVABLE_WITH_VOLUME"


def build_store_break_even_table(store_perf_df: pd.DataFrame) -> pd.DataFrame:
    """Attach nightly and cumulative break-even targets and volume gaps per store."""
    df = store_perf_df.copy()
    be_night_list = []
    be_total_list = []
    be_status_list = []
    gap_night_list = []

    for _, row in df.iterrows():
        nights = float(row["active_store_nights"]) if row["active_store_nights"] else 0.0
        fixed_total = float(row["total_fixed_cost_inr"])
        fixed_per_night = fixed_total / nights if nights > 0 else 0.0
        avg_vc = float(row["avg_var_contrib_per_order_inr"]) if pd.notna(row["avg_var_contrib_per_order_inr"]) else None
        obs_per_night = float(row["avg_orders_per_store_night"])

        be_n, status = compute_break_even_orders(fixed_per_night, avg_vc)
        be_t, _ = compute_break_even_orders(fixed_total, avg_vc)
        gap = round(be_n - obs_per_night, 2) if be_n is not None else None

        be_night_list.append(be_n)
        be_total_list.append(be_t)
        be_status_list.append(status)
        gap_night_list.append(gap)

    df["break_even_orders_per_night"] = be_night_list
    df["break_even_orders_total_56n"] = be_total_list
    df["break_even_status"] = be_status_list
    df["orders_gap_per_night_to_be"] = gap_night_list
    return df
