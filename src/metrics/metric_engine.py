"""Safe parameterized semantic metric query engine & AI Copilot evidence payloads."""

from __future__ import annotations

from typing import Any

import duckdb

from src.config_loader import get_metric_definitions_config
from src.metrics.filter_policy import MetricFilterSpec
from src.warehouse.build_warehouse import WAREHOUSE_VERSION
from src.warehouse.connection import connect_warehouse


def get_metric_catalog() -> dict[str, Any]:
    """Load the authoritative metric registry from config/metric_definitions.yaml."""
    return get_metric_definitions_config()["metrics"]


def query_unit_economics_summary(
    filters: MetricFilterSpec,
    con: duckdb.DuckDBPyConnection | None = None,
) -> dict[str, Any]:
    """Execute weighted unit-economics query returning an auditable evidence payload.

    Applies direct store-night ledger aggregation for city/week filters, and switches
    to descriptive proportional allocation (with explicit unallocated zero-order note)
    when hour_bands, experiment_groups, or promo_codes are filtered.
    """
    owns_con = con is None
    if owns_con:
        con = connect_warehouse(read_only=True)
    try:
        where_sql, params = filters.to_sql_where("f")
        src_table = "v_delivered_orders_with_alloc" if filters.uses_descriptive_fixed_cost_allocation() else "fact_delivered_orders"

        row = con.execute(
            f"""
            SELECT
                COUNT(*) AS delivered_orders,
                CAST(COALESCE(SUM(f.gmv_inr), 0) AS DECIMAL(18, 2)) AS gross_gmv_inr,
                CAST(COALESCE(SUM(f.refund_gmv_abs_inr), 0) AS DECIMAL(18, 2)) AS refund_gmv_abs_inr,
                CAST(COALESCE(SUM(f.net_gmv_inr), 0) AS DECIMAL(18, 2)) AS net_gmv_inr,
                CAST(COALESCE(SUM(f.discount_inr), 0) AS DECIMAL(18, 2)) AS total_discount_inr,
                CAST(COALESCE(SUM(f.delivery_fee_inr), 0) AS DECIMAL(18, 2)) AS delivery_fee_inr,
                CAST(COALESCE(SUM(f.net_revenue_inr), 0) AS DECIMAL(18, 4)) AS net_revenue_inr,
                CAST(COALESCE(SUM(f.rider_cost_inr), 0) AS DECIMAL(18, 4)) AS rider_cost_inr,
                CAST(COALESCE(SUM(f.packaging_cost_inr), 0) AS DECIMAL(18, 4)) AS packaging_cost_inr,
                CAST(COALESCE(SUM(f.variable_contribution_inr), 0) AS DECIMAL(18, 4)) AS variable_contribution_inr,
                COUNT(*) FILTER (WHERE f.is_on_time) AS on_time_orders,
                COUNT(*) FILTER (WHERE f.is_night_ist) AS night_orders
            FROM {src_table} f
            WHERE {where_sql}
            """,
            params,
        ).fetchone()

        orders = int(row[0])
        if filters.uses_descriptive_fixed_cost_allocation():
            fixed_cost = float(
                con.execute(
                    f"SELECT COALESCE(SUM(f.allocated_store_night_cost_inr), 0) FROM v_delivered_orders_with_alloc f WHERE {where_sql}",
                    params,
                ).fetchone()[0]
            )
            alloc_mode = "descriptive_proportional_order_allocation"
            unalloc_note = "Hour/group/promo filter active: fixed store-night costs allocated proportionally across delivered orders; zero-order store-nights cannot be attributed to an order slice."
        else:
            sn_clauses = ["1=1"]
            sn_params: list = []
            if filters.cities:
                sn_clauses.append(f"city IN ({', '.join(['?']*len(filters.cities))})")
                sn_params.extend(filters.cities)
            if filters.weeks:
                sn_clauses.append(f"week_num IN ({', '.join(['?']*len(filters.weeks))})")
                sn_params.extend(int(w) for w in filters.weeks)
            if not filters.post_launch_only:
                pass  # Fixed store-night costs exist strictly post-launch
            fixed_cost = float(
                con.execute(
                    f"SELECT COALESCE(SUM(fixed_store_night_cost_inr), 0) FROM fact_store_night_costs WHERE {' AND '.join(sn_clauses)}",
                    sn_params,
                ).fetchone()[0]
            )
            alloc_mode = "direct_store_night_ledger"
            unalloc_note = "Direct sum of eligible store-night fixed costs (includes zero-order store-nights)."

        gross_gmv = float(row[1])
        refund_gmv = float(row[2])
        net_gmv = float(row[3])
        var_contrib = float(row[9])
        op_contrib = round(var_contrib - fixed_cost, 2)

        return {
            "metric_id": "UNIT_ECONOMICS_BUNDLE",
            "data_version": WAREHOUSE_VERSION,
            "filters": {
                "cities": list(filters.cities),
                "hour_bands": list(filters.hour_bands),
                "weeks": list(filters.weeks),
                "experiment_groups": list(filters.experiment_groups),
                "promo_codes": list(filters.promo_codes),
                "post_launch_only": filters.post_launch_only,
            },
            "allocation_mode": alloc_mode,
            "methodology_note": unalloc_note,
            "result": {
                "delivered_orders": orders,
                "night_orders": int(row[11]),
                "gross_gmv_inr": round(gross_gmv, 2),
                "refund_gmv_abs_inr": round(refund_gmv, 2),
                "net_gmv_inr": round(net_gmv, 2),
                "total_discount_inr": round(float(row[4]), 2),
                "delivery_fee_inr": round(float(row[5]), 2),
                "net_revenue_inr": round(float(row[6]), 2),
                "rider_cost_inr": round(float(row[7]), 2),
                "packaging_cost_inr": round(float(row[8]), 2),
                "variable_contribution_inr": round(var_contrib, 2),
                "store_night_fixed_cost_inr": round(fixed_cost, 2),
                "operating_contribution_inr": op_contrib,
                "aov_inr": round(gross_gmv / orders, 2) if orders else None,
                "contrib_per_order_inr": round(op_contrib / orders, 2) if orders else None,
                "refund_rate_pct": round(100.0 * refund_gmv / gross_gmv, 4) if gross_gmv > 0 else None,
                "on_time_pct": round(100.0 * int(row[10]) / orders, 4) if orders else None,
            },
            "limitations": "Omits corporate overhead, CAC, payment gateway fees, spoilage, and refund-loss deduction (official formula preserved per CLN-008).",
        }
    finally:
        if owns_con:
            con.close()
