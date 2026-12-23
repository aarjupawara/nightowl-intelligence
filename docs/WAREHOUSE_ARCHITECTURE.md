# Warehouse Architecture & Dimensional Model — NightOwl Intelligence V7.0

Persistent DuckDB warehouse (`data/processed/nightowl.duckdb`, git-ignored, `33.04 MB`, built in `4.14s` at `96.64 MB` peak RSS) via `python scripts/run_phase3_warehouse.py`.

- **Staging views (`stg_*`):** Zero-copy views over curated ZSTD Parquet datasets from Phase 2.
- **Dimensions (9):** `dim_city` (4), `dim_customer` (42,000), `dim_store` (28), `dim_rider` (240), `dim_date` (112, `2026-08-03..2026-11-22`), `dim_hour` (24), `dim_experiment_group` (2), `dim_promotion` (3), `dim_rider_cost` (24).
- **Facts (4):** `fact_delivered_orders` (316,981), `fact_order_outcomes` (325,642), `fact_refund_events` (10,005), `fact_store_night_costs` (896).
- **Experiment Spines (2):** `mart_experiment_user_activity` (42,000 users incl. zero-order), `mart_experiment_user_week` (336,000 user-weeks).
- **Analytical Marts & Views:** `mart_executive_kpis`, `mart_city_profitability`, `mart_hourly_economics`, `mart_city_hour_economics`, `mart_weekly_trends`, `mart_daily_trends`, `mart_store_performance`, `mart_store_night_economics`, `mart_financial_waterfall`, `mart_promotion_performance`, `mart_refund_analysis`, `mart_order_outcomes`, `mart_delivery_quality`, `mart_rider_workload`, `v_delivered_orders_with_alloc`.
- **Atomic build:** Stages to `.tmp_<run_id>.duckdb`, validates row counts & exact `DECIMAL` totals, then atomically swaps.
