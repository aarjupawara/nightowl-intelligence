"""Source-aware normalization helpers for timestamps, cities, IDs, and exact decimals."""

from __future__ import annotations

from typing import Any

import duckdb
import yaml

from src.config_loader import CONFIG_DIR


def load_city_mapping_sql_case(col_expr: str = "city") -> str:
    """Build deterministic SQL CASE expression from config/city_mapping.yaml (no fuzzy matching)."""
    cfg: dict[str, Any] = yaml.safe_load((CONFIG_DIR / "city_mapping.yaml").read_text(encoding="utf-8"))
    mapping = cfg["variant_mapping"]
    branches = []
    for raw_val, spec in mapping.items():
        escaped_raw = raw_val.replace("'", "''")
        escaped_canon = spec["canonical"].replace("'", "''")
        branches.append(f"WHEN {col_expr} = '{escaped_raw}' THEN '{escaped_canon}'")
    return "CASE " + " ".join(branches) + " ELSE NULL END"


def load_canonical_cities() -> list[str]:
    cfg: dict[str, Any] = yaml.safe_load((CONFIG_DIR / "city_mapping.yaml").read_text(encoding="utf-8"))
    return list(cfg["canonical_cities"])


def build_normalized_orders_table(
    con: duckdb.DuckDBPyConnection,
    raw_table: str = "raw_orders",
    out_table: str = "stg_normalized_orders",
    launch_ist: str = "2026-09-28 00:00:00",
    week1_start: str = "2026-08-03",
) -> None:
    """Create normalized order records table with explicit UTC->IST, city, ID, and DECIMAL parsing.

    Preserves all raw columns intact for lineage and auditing.
    """
    city_case = load_city_mapping_sql_case("o.city")
    canon_list = ", ".join("'" + c.replace("'", "''") + "'" for c in load_canonical_cities())

    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE {out_table} AS
        WITH indexed AS (
            SELECT
                ROW_NUMBER() OVER () AS raw_row_num,
                o.order_id AS raw_order_id,
                o.customer_id AS raw_customer_id,
                o.store_id AS raw_store_id,
                o.rider_id AS raw_rider_id,
                o.city AS raw_city,
                o.created_at AS raw_created_at,
                o.source_system AS raw_source_system,
                o.status AS raw_status,
                o.gmv AS raw_gmv,
                o.discount AS raw_discount,
                o.delivery_fee AS raw_delivery_fee,
                o.promo_code AS raw_promo_code,
                o.promised_minutes AS raw_promised_minutes,
                o.delivered_minutes AS raw_delivered_minutes,
                o.is_test AS raw_is_test,
                TRIM(COALESCE(o.order_id, '')) AS order_id,
                TRIM(COALESCE(o.customer_id, '')) AS customer_id,
                TRIM(COALESCE(o.store_id, '')) AS store_id,
                TRIM(COALESCE(o.rider_id, '')) AS rider_id,
                LOWER(TRIM(COALESCE(o.source_system, ''))) AS source_system,
                UPPER(TRIM(COALESCE(o.status, ''))) AS status,
                NULLIF(UPPER(TRIM(COALESCE(o.promo_code, ''))), '') AS promo_code,
                TRIM(COALESCE(o.created_at, '')) AS ts_trim,
                {city_case} AS canonical_city
            FROM {raw_table} o
        ),
        parsed_flags AS (
            SELECT
                *,
                -- Strict terminal '-R' suffix stripping for verified refund ID pattern only
                CASE
                    WHEN status = 'REFUNDED' AND REGEXP_MATCHES(order_id, '^[OT][0-9]+-R$')
                        THEN REGEXP_REPLACE(order_id, '-R$', '')
                    ELSE order_id
                END AS parent_order_id,
                REGEXP_MATCHES(order_id, '^[OT][0-9]+-R$') AS has_terminal_refund_suffix,
                -- Format classification
                CASE
                    WHEN ts_trim = '' THEN 'MISSING'
                    WHEN REGEXP_MATCHES(ts_trim, '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}T[0-9]{{2}}:[0-9]{{2}}:[0-9]{{2}}(\\.[0-9]+)?Z$') THEN 'ISO_UTC_Z'
                    WHEN REGEXP_MATCHES(ts_trim, '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}[T ][0-9]{{2}}:[0-9]{{2}}:[0-9]{{2}}(\\.[0-9]+)?\\+00:?00$') THEN 'ISO_UTC_OFFSET_00'
                    WHEN REGEXP_MATCHES(ts_trim, '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}[T ][0-9]{{2}}:[0-9]{{2}}:[0-9]{{2}}(\\.[0-9]+)?\\+05:?30$') THEN 'ISO_IST_OFFSET_0530'
                    WHEN REGEXP_MATCHES(ts_trim, '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}} [0-9]{{2}}:[0-9]{{2}}:[0-9]{{2}}(\\.[0-9]+)?$') THEN 'NAIVE_SPACE_YMD_HMS'
                    WHEN REGEXP_MATCHES(ts_trim, '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}T[0-9]{{2}}:[0-9]{{2}}:[0-9]{{2}}(\\.[0-9]+)?$') THEN 'NAIVE_T_YMD_HMS'
                    ELSE 'UNSUPPORTED_FORMAT'
                END AS ts_format,
                -- Strict boolean parsing
                CASE
                    WHEN LOWER(TRIM(COALESCE(raw_is_test, ''))) = 'true' THEN TRUE
                    WHEN LOWER(TRIM(COALESCE(raw_is_test, ''))) = 'false' THEN FALSE
                    ELSE NULL
                END AS is_test_bool,
                -- Exact DECIMAL financial casts (no float drift!)
                TRY_CAST(NULLIF(TRIM(COALESCE(raw_gmv, '')), '') AS DECIMAL(18, 2)) AS gmv_inr,
                TRY_CAST(NULLIF(TRIM(COALESCE(raw_discount, '')), '') AS DECIMAL(18, 2)) AS discount_inr,
                TRY_CAST(NULLIF(TRIM(COALESCE(raw_delivery_fee, '')), '') AS DECIMAL(18, 2)) AS delivery_fee_inr,
                TRY_CAST(NULLIF(TRIM(COALESCE(raw_promised_minutes, '')), '') AS DECIMAL(10, 2)) AS promised_minutes,
                TRY_CAST(NULLIF(TRIM(COALESCE(raw_delivered_minutes, '')), '') AS DECIMAL(10, 2)) AS delivered_minutes
            FROM indexed
        ),
        tz_conv AS (
            SELECT
                *,
                -- Raw naive clock timestamp (pre-conversion, for audit comparison)
                CASE
                    WHEN ts_format IN ('ISO_UTC_Z', 'ISO_UTC_OFFSET_00', 'ISO_IST_OFFSET_0530')
                        THEN TRY_CAST(REGEXP_REPLACE(REPLACE(ts_trim, 'T', ' '), '(Z|[+-][0-9]{{2}}:?[0-9]{{2}})$', '') AS TIMESTAMP)
                    WHEN ts_format IN ('NAIVE_SPACE_YMD_HMS', 'NAIVE_T_YMD_HMS')
                        THEN TRY_CAST(REPLACE(ts_trim, 'T', ' ') AS TIMESTAMP)
                    ELSE NULL
                END AS raw_clock_ts,
                -- Detect contradictory timezone vs source_system
                CASE
                    WHEN source_system = 'legacy_pos' AND ts_format IN ('ISO_UTC_Z', 'ISO_UTC_OFFSET_00') THEN FALSE
                    WHEN source_system = 'app' AND ts_format IN ('NAIVE_SPACE_YMD_HMS', 'NAIVE_T_YMD_HMS', 'ISO_IST_OFFSET_0530') THEN FALSE
                    ELSE TRUE
                END AS is_ts_contradictory_or_unsupported,
                -- True UTC indicator on raw timestamp (Q11 definition)
                (ts_format IN ('ISO_UTC_Z', 'ISO_UTC_OFFSET_00')) AS is_utc_raw,
                -- Normalized IST timestamp (only when supported & non-contradictory)
                CASE
                    WHEN source_system = 'legacy_pos' AND ts_format IN ('ISO_UTC_Z', 'ISO_UTC_OFFSET_00')
                        THEN CAST((TRY_CAST(ts_trim AS TIMESTAMPTZ) AT TIME ZONE 'Asia/Kolkata') AS TIMESTAMP)
                    WHEN source_system = 'app' AND ts_format IN ('NAIVE_SPACE_YMD_HMS', 'NAIVE_T_YMD_HMS')
                        THEN TRY_CAST(REPLACE(ts_trim, 'T', ' ') AS TIMESTAMP)
                    WHEN source_system = 'app' AND ts_format = 'ISO_IST_OFFSET_0530'
                        THEN CAST((TRY_CAST(ts_trim AS TIMESTAMPTZ) AT TIME ZONE 'Asia/Kolkata') AS TIMESTAMP)
                    ELSE NULL
                END AS ist_ts,
                -- Unambiguous UTC timestamp string / TIMESTAMPTZ
                CASE
                    WHEN source_system = 'legacy_pos' AND ts_format IN ('ISO_UTC_Z', 'ISO_UTC_OFFSET_00')
                        THEN TRY_CAST(ts_trim AS TIMESTAMPTZ)
                    WHEN source_system = 'app' AND ts_format IN ('NAIVE_SPACE_YMD_HMS', 'NAIVE_T_YMD_HMS')
                        THEN TRY_CAST(REPLACE(ts_trim, 'T', ' ') || '+05:30' AS TIMESTAMPTZ)
                    WHEN source_system = 'app' AND ts_format = 'ISO_IST_OFFSET_0530'
                        THEN TRY_CAST(ts_trim AS TIMESTAMPTZ)
                    ELSE NULL
                END AS utc_ts
            FROM parsed_flags
        )
        SELECT
            *,
            (raw_city IS DISTINCT FROM canonical_city AND canonical_city IS NOT NULL) AS was_city_normalized,
            (canonical_city IS NULL OR raw_city NOT IN ({canon_list}) AND canonical_city IS NULL) AS is_city_unmapped,
            (is_utc_raw AND ist_ts IS NOT NULL) AS was_tz_converted,
            CAST(ist_ts AS DATE) AS ist_date,
            CAST(EXTRACT(HOUR FROM ist_ts) AS INTEGER) AS ist_hour,
            CASE
                WHEN ist_ts IS NULL THEN NULL
                WHEN EXTRACT(HOUR FROM ist_ts) BETWEEN 0 AND 3 THEN 'night_00_03'
                WHEN EXTRACT(HOUR FROM ist_ts) IN (4, 5) THEN 'early_morning_04_05'
                WHEN EXTRACT(HOUR FROM ist_ts) BETWEEN 6 AND 11 THEN 'morning_06_11'
                WHEN EXTRACT(HOUR FROM ist_ts) BETWEEN 12 AND 17 THEN 'afternoon_12_17'
                WHEN EXTRACT(HOUR FROM ist_ts) BETWEEN 18 AND 21 THEN 'evening_18_21'
                ELSE 'late_evening_22_23'
            END AS hour_band,
            CASE
                WHEN ist_ts IS NOT NULL
                    THEN CAST(FLOOR(DATE_DIFF('day', DATE '{week1_start}', CAST(ist_ts AS DATE)) / 7) + 1 AS INTEGER)
                ELSE NULL
            END AS ist_week_num,
            (ist_ts IS NOT NULL AND EXTRACT(HOUR FROM ist_ts) >= 0 AND EXTRACT(HOUR FROM ist_ts) < 4) AS is_night_ist,
            (ist_ts IS NOT NULL AND ist_ts >= TIMESTAMP '{launch_ist}') AS is_post_launch_ist,
            -- Raw-clock equivalents purely for normalization-shift audit
            (raw_clock_ts IS NOT NULL AND CAST(raw_clock_ts AS DATE) IS DISTINCT FROM CAST(ist_ts AS DATE)) AS shifted_date,
            (raw_clock_ts IS NOT NULL AND EXTRACT(HOUR FROM raw_clock_ts) IS DISTINCT FROM EXTRACT(HOUR FROM ist_ts)) AS shifted_hour,
            (
                raw_clock_ts IS NOT NULL AND ist_ts IS NOT NULL AND
                (EXTRACT(HOUR FROM raw_clock_ts) BETWEEN 0 AND 3) IS DISTINCT FROM (EXTRACT(HOUR FROM ist_ts) BETWEEN 0 AND 3)
            ) AS flipped_night_day,
            (
                raw_clock_ts IS NOT NULL AND ist_ts IS NOT NULL AND
                (raw_clock_ts >= TIMESTAMP '{launch_ist}') IS DISTINCT FROM (ist_ts >= TIMESTAMP '{launch_ist}')
            ) AS flipped_launch
        FROM tz_conv
        """
    )
