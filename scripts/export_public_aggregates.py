"""Export compact, privacy-safe aggregate cubes with ACTUAL hour_band for public M5 filtering."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.warehouse.connection import connect_warehouse  # noqa: E402

OUT = REPO_ROOT / "outputs"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    con = connect_warehouse(read_only=True, memory_limit="400MB", threads=2)
    try:
        # 1. Joint additive cube: city x day_night_label x hour_band x week_num x experiment_group
        # Zero customer/order/rider identifiers — strictly safe aggregate sums/counts.
        cube = con.execute(
            """
            SELECT
                city,
                day_night_label,
                hour_band,
                week_num,
                is_post_launch_ist,
                experiment_group,
                COUNT(*) AS delivered_orders,
                CAST(SUM(gmv_inr) AS DOUBLE) AS gross_gmv_inr,
                CAST(SUM(refund_gmv_abs_inr) AS DOUBLE) AS refund_gmv_abs_inr,
                CAST(SUM(net_gmv_inr) AS DOUBLE) AS net_gmv_inr,
                CAST(SUM(discount_inr) AS DOUBLE) AS discount_inr,
                CAST(SUM(delivery_fee_inr) AS DOUBLE) AS delivery_fee_inr,
                CAST(SUM(net_revenue_inr) AS DOUBLE) AS net_revenue_inr,
                CAST(SUM(rider_cost_inr) AS DOUBLE) AS rider_cost_inr,
                CAST(SUM(packaging_cost_inr) AS DOUBLE) AS packaging_cost_inr,
                CAST(SUM(variable_contribution_inr) AS DOUBLE) AS variable_contribution_inr,
                SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) AS on_time_orders,
                SUM(CASE WHEN delivered_minutes IS NOT NULL AND promised_minutes IS NOT NULL THEN 1 ELSE 0 END) AS sla_eligible_orders
            FROM fact_delivered_orders
            GROUP BY 1, 2, 3, 4, 5, 6
            ORDER BY 4, 1, 2, 3, 6
            """
        ).df()
        cube.to_csv(OUT / "public_filter_cube.csv", index=False)

        # 2. Direct store-night fixed cost ledger cube: city x week_num (post-launch, 32 rows = 4 cities x 8 weeks)
        sn_cube = con.execute(
            """
            SELECT
                city,
                week_num,
                COUNT(*) AS eligible_store_nights,
                SUM(CASE WHEN is_zero_order_store_night THEN 1 ELSE 0 END) AS zero_order_nights,
                CAST(SUM(fixed_store_night_cost_inr) AS DOUBLE) AS fixed_store_night_cost_inr
            FROM fact_store_night_costs
            GROUP BY 1, 2
            ORDER BY 2, 1
            """
        ).df()
        sn_cube.to_csv(OUT / "public_store_night_ledger_cube.csv", index=False)

        # 3. Exact precomputed distinct-customer repeat rates at supported marginal/joint scopes
        rep = con.execute(
            """
            WITH post_night AS (
                SELECT customer_id, city, experiment_group, week_num, COUNT(*) AS n_ord
                FROM fact_delivered_orders
                WHERE is_post_launch_ist = TRUE AND day_night_label = 'Night'
                GROUP BY 1, 2, 3, 4
            ),
            u_overall AS (
                SELECT customer_id, SUM(n_ord) AS tot FROM post_night GROUP BY 1
            ),
            u_city AS (
                SELECT city, customer_id, SUM(n_ord) AS tot FROM post_night GROUP BY 1, 2
            ),
            u_grp AS (
                SELECT experiment_group, customer_id, SUM(n_ord) AS tot FROM post_night GROUP BY 1, 2
            ),
            u_city_grp AS (
                SELECT city, experiment_group, customer_id, SUM(n_ord) AS tot FROM post_night GROUP BY 1, 2, 3
            ),
            u_week AS (
                SELECT week_num, customer_id, SUM(n_ord) AS tot FROM post_night GROUP BY 1, 2
            ),
            u_city_week AS (
                SELECT city, week_num, customer_id, SUM(n_ord) AS tot FROM post_night GROUP BY 1, 2, 3
            ),
            u_grp_week AS (
                SELECT experiment_group, week_num, customer_id, SUM(n_ord) AS tot FROM post_night GROUP BY 1, 2, 3
            )
            SELECT 'overall' AS scope_type, 'ALL' AS city, 'ALL' AS experiment_group, 0 AS week_num,
                   COUNT(*) AS night_customers,
                   SUM(CASE WHEN tot >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
                   ROUND(100.0 * SUM(CASE WHEN tot >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS repeat_rate_pct
            FROM u_overall
            UNION ALL
            SELECT 'city', city, 'ALL', 0, COUNT(*), SUM(CASE WHEN tot >= 2 THEN 1 ELSE 0 END),
                   ROUND(100.0 * SUM(CASE WHEN tot >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4)
            FROM u_city GROUP BY city
            UNION ALL
            SELECT 'experiment_group', 'ALL', experiment_group, 0, COUNT(*), SUM(CASE WHEN tot >= 2 THEN 1 ELSE 0 END),
                   ROUND(100.0 * SUM(CASE WHEN tot >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4)
            FROM u_grp GROUP BY experiment_group
            UNION ALL
            SELECT 'city_experiment_group', city, experiment_group, 0, COUNT(*), SUM(CASE WHEN tot >= 2 THEN 1 ELSE 0 END),
                   ROUND(100.0 * SUM(CASE WHEN tot >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4)
            FROM u_city_grp GROUP BY city, experiment_group
            UNION ALL
            SELECT 'week', 'ALL', 'ALL', week_num, COUNT(*), SUM(CASE WHEN tot >= 2 THEN 1 ELSE 0 END),
                   ROUND(100.0 * SUM(CASE WHEN tot >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4)
            FROM u_week GROUP BY week_num
            UNION ALL
            SELECT 'city_week', city, 'ALL', week_num, COUNT(*), SUM(CASE WHEN tot >= 2 THEN 1 ELSE 0 END),
                   ROUND(100.0 * SUM(CASE WHEN tot >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4)
            FROM u_city_week GROUP BY city, week_num
            UNION ALL
            SELECT 'experiment_group_week', 'ALL', experiment_group, week_num, COUNT(*), SUM(CASE WHEN tot >= 2 THEN 1 ELSE 0 END),
                   ROUND(100.0 * SUM(CASE WHEN tot >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4)
            FROM u_grp_week GROUP BY experiment_group, week_num
            ORDER BY 1, 2, 3, 4
            """
        ).df()
        rep.to_csv(OUT / "public_repeat_rate_lookups.csv", index=False)

        post_cube = cube[cube["is_post_launch_ist"] == True]  # noqa: E712
        print(f"Exported public_filter_cube.csv: {len(cube)} rows | post-launch orders={int(post_cube['delivered_orders'].sum()):,}")
        print(f"Hour bands: {sorted(cube['hour_band'].unique().tolist())}")
        print(f"Exported public_store_night_ledger_cube.csv: {len(sn_cube)} rows | fixed=INR {sn_cube['fixed_store_night_cost_inr'].sum():,.2f}")
        print(f"Exported public_repeat_rate_lookups.csv: {len(rep)} rows")
    finally:
        con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
