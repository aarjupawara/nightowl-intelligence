"""Forensic anomaly profiling for orders, timestamps, duplicates, cities, refunds, test flags, and financials."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

import duckdb
import pandas as pd

IST = ZoneInfo("Asia/Kolkata")

# Explicit canonical mapping proposal — never fuzzy matching
PROPOSED_CITY_MAP: dict[str, str] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "bom": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "ggn": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}


def build_normalized_orders_temp_table(con: duckdb.DuckDBPyConnection) -> None:
    """Create temporary diagnostic table norm_orders with explicit UTC->IST conversion.

    Never modifies data/raw/orders.csv. Tracks both raw and normalized classifications.
    """
    con.execute(
        """
        CREATE OR REPLACE TEMP TABLE norm_orders AS
        WITH base AS (
            SELECT
                ROW_NUMBER() OVER () AS raw_row_num,
                order_id,
                customer_id,
                store_id,
                rider_id,
                city,
                created_at,
                source_system,
                status,
                gmv,
                discount,
                delivery_fee,
                promo_code,
                promised_minutes,
                delivered_minutes,
                is_test,
                TRIM(created_at) AS ts_trim,
                -- Format classification
                CASE
                    WHEN NULLIF(TRIM(created_at), '') IS NULL THEN 'MISSING'
                    WHEN REGEXP_MATCHES(TRIM(created_at), '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]+)?Z$') THEN 'ISO_UTC_Z'
                    WHEN REGEXP_MATCHES(TRIM(created_at), '^[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]+)?\\+00:?00$') THEN 'ISO_UTC_OFFSET_00'
                    WHEN REGEXP_MATCHES(TRIM(created_at), '^[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]+)?\\+05:?30$') THEN 'ISO_IST_OFFSET_0530'
                    WHEN REGEXP_MATCHES(TRIM(created_at), '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]+)?[+-][0-9]{2}:?[0-9]{2}$') THEN 'ISO_OTHER_OFFSET'
                    WHEN REGEXP_MATCHES(TRIM(created_at), '^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]+)?$') THEN 'NAIVE_SPACE_YMD_HMS'
                    WHEN REGEXP_MATCHES(TRIM(created_at), '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]+)?$') THEN 'NAIVE_T_YMD_HMS'
                    WHEN REGEXP_MATCHES(TRIM(created_at), '^[0-9]{2}/[0-9]{2}/[0-9]{4} [0-9]{2}:[0-9]{2}(:[0-9]{2})?$') THEN 'SLASH_DMY_OR_MDY'
                    ELSE 'OTHER_UNRECOGNIZED'
                END AS ts_format,
                (
                    REGEXP_MATCHES(TRIM(created_at), 'Z$')
                    OR REGEXP_MATCHES(TRIM(created_at), '\\+00:?00$')
                ) AS has_explicit_utc_marker,
                REGEXP_MATCHES(TRIM(created_at), '\\+05:?30$') AS has_explicit_ist_marker
            FROM raw_orders
        ),
        parsed AS (
            SELECT
                *,
                -- Raw naive timestamp component (ignoring timezone suffix for raw vs normalized diff)
                CASE
                    WHEN ts_format IN ('ISO_UTC_Z','ISO_UTC_OFFSET_00','ISO_IST_OFFSET_0530','ISO_OTHER_OFFSET')
                        THEN TRY_CAST(REGEXP_REPLACE(REPLACE(ts_trim, 'T', ' '), '(Z|[+-][0-9]{2}:?[0-9]{2})$', '') AS TIMESTAMP)
                    WHEN ts_format IN ('NAIVE_SPACE_YMD_HMS','NAIVE_T_YMD_HMS')
                        THEN TRY_CAST(REPLACE(ts_trim, 'T', ' ') AS TIMESTAMP)
                    ELSE TRY_CAST(ts_trim AS TIMESTAMP)
                END AS raw_local_ts,
                -- Properly timezone-normalized IST timestamp (UTC naive + 5h30m, explicit offset converted)
                CASE
                    WHEN ts_format IN ('ISO_UTC_Z','ISO_UTC_OFFSET_00')
                        THEN CAST((TRY_CAST(ts_trim AS TIMESTAMPTZ) AT TIME ZONE 'Asia/Kolkata') AS TIMESTAMP)
                    WHEN ts_format IN ('ISO_IST_OFFSET_0530','ISO_OTHER_OFFSET')
                        THEN CAST((TRY_CAST(ts_trim AS TIMESTAMPTZ) AT TIME ZONE 'Asia/Kolkata') AS TIMESTAMP)
                    WHEN ts_format IN ('NAIVE_SPACE_YMD_HMS','NAIVE_T_YMD_HMS')
                        THEN TRY_CAST(REPLACE(ts_trim, 'T', ' ') AS TIMESTAMP)
                    ELSE TRY_CAST(ts_trim AS TIMESTAMP)
                END AS ist_ts,
                -- Canonical city proposal (exact controlled dictionary)
                CASE LOWER(TRIM(COALESCE(city, '')))
                    WHEN 'bengaluru' THEN 'Bengaluru'
                    WHEN 'bangalore' THEN 'Bengaluru'
                    WHEN 'blr' THEN 'Bengaluru'
                    WHEN 'mumbai' THEN 'Mumbai'
                    WHEN 'bombay' THEN 'Mumbai'
                    WHEN 'bom' THEN 'Mumbai'
                    WHEN 'gurugram' THEN 'Gurugram'
                    WHEN 'gurgaon' THEN 'Gurugram'
                    WHEN 'ggn' THEN 'Gurugram'
                    WHEN 'hyderabad' THEN 'Hyderabad'
                    WHEN 'hyd' THEN 'Hyderabad'
                    ELSE NULL
                END AS norm_city
            FROM base
        )
        SELECT
            *,
            CAST(raw_local_ts AS DATE) AS raw_date,
            EXTRACT(HOUR FROM raw_local_ts) AS raw_hour,
            (EXTRACT(HOUR FROM raw_local_ts) >= 0 AND EXTRACT(HOUR FROM raw_local_ts) < 4) AS raw_is_night,
            (raw_local_ts >= TIMESTAMP '2026-09-28 00:00:00') AS raw_is_post_launch,
            CASE WHEN raw_local_ts IS NOT NULL THEN FLOOR(DATE_DIFF('day', DATE '2026-08-03', CAST(raw_local_ts AS DATE)) / 7) + 1 ELSE NULL END AS raw_week_num,
            CAST(ist_ts AS DATE) AS ist_date,
            EXTRACT(HOUR FROM ist_ts) AS ist_hour,
            (EXTRACT(HOUR FROM ist_ts) >= 0 AND EXTRACT(HOUR FROM ist_ts) < 4) AS is_night_ist,
            (ist_ts >= TIMESTAMP '2026-09-28 00:00:00') AS is_post_launch_ist,
            CASE WHEN ist_ts IS NOT NULL THEN FLOOR(DATE_DIFF('day', DATE '2026-08-03', CAST(ist_ts AS DATE)) / 7) + 1 ELSE NULL END AS ist_week_num,
            -- Exact numeric casts
            TRY_CAST(gmv AS DOUBLE) AS gmv_num,
            TRY_CAST(discount AS DOUBLE) AS discount_num,
            TRY_CAST(delivery_fee AS DOUBLE) AS delivery_fee_num,
            TRY_CAST(promised_minutes AS DOUBLE) AS promised_min_num,
            TRY_CAST(delivered_minutes AS DOUBLE) AS delivered_min_num
        FROM parsed
        """
    )


def run_timestamp_diagnostics(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    """Complete timestamp forensic audit including Q11 candidates and boundary tests."""
    format_xtab = con.execute(
        """
        SELECT
            COALESCE(NULLIF(TRIM(source_system), ''), '<MISSING>') AS source_system,
            ts_format,
            COUNT(*) AS row_count,
            MIN(ts_trim) AS min_raw,
            MAX(ts_trim) AS max_raw
        FROM norm_orders
        GROUP BY 1, 2
        ORDER BY row_count DESC
        """
    ).fetchall()

    # Check parse failures
    parse_fail_count = int(
        con.execute("SELECT COUNT(*) FROM norm_orders WHERE ts_trim IS NOT NULL AND ts_trim <> '' AND ist_ts IS NULL").fetchone()[0]
    )
    missing_ts_count = int(
        con.execute("SELECT COUNT(*) FROM norm_orders WHERE ts_trim IS NULL OR ts_trim = ''").fetchone()[0]
    )

    # Candidate Q11 UTC counts
    q11_candidates = con.execute(
        """
        SELECT
            COUNT(*) AS total_raw_rows,
            COUNT(*) FILTER (WHERE has_explicit_utc_marker) AS explicit_utc_marker_rows,
            COUNT(*) FILTER (WHERE ts_format = 'ISO_UTC_Z') AS iso_utc_z_rows,
            COUNT(*) FILTER (WHERE LOWER(TRIM(source_system)) = 'legacy_pos') AS source_system_legacy_pos_rows,
            COUNT(*) FILTER (WHERE has_explicit_utc_marker AND LOWER(TRIM(source_system)) = 'legacy_pos') AS both_utc_marker_and_legacy_pos,
            COUNT(*) FILTER (WHERE has_explicit_utc_marker AND LOWER(TRIM(source_system)) <> 'legacy_pos') AS utc_marker_not_legacy_pos,
            COUNT(*) FILTER (WHERE NOT has_explicit_utc_marker AND LOWER(TRIM(source_system)) = 'legacy_pos') AS legacy_pos_without_utc_marker,
            COUNT(*) FILTER (WHERE has_explicit_ist_marker) AS explicit_ist_marker_rows,
            COUNT(*) FILTER (WHERE ts_format IN ('NAIVE_SPACE_YMD_HMS','NAIVE_T_YMD_HMS')) AS naive_rows
        FROM norm_orders
        """
    ).fetchone()

    # Q11 by status & test flag for clarity
    utc_by_status = con.execute(
        """
        SELECT
            COALESCE(status, '<NULL>') AS status,
            COALESCE(is_test, '<NULL>') AS is_test,
            COUNT(*) FILTER (WHERE has_explicit_utc_marker) AS utc_marker_rows,
            COUNT(*) AS total_rows
        FROM norm_orders
        GROUP BY 1, 2
        ORDER BY utc_marker_rows DESC
        """
    ).fetchall()

    # Normalized vs Raw classification shifts
    shifts = con.execute(
        """
        SELECT
            COUNT(*) FILTER (WHERE raw_date IS DISTINCT FROM ist_date) AS date_changed_rows,
            COUNT(*) FILTER (WHERE raw_hour IS DISTINCT FROM ist_hour) AS hour_changed_rows,
            COUNT(*) FILTER (WHERE raw_is_night IS DISTINCT FROM is_night_ist) AS night_day_flipped_rows,
            COUNT(*) FILTER (WHERE raw_is_night = false AND is_night_ist = true) AS flipped_day_to_night,
            COUNT(*) FILTER (WHERE raw_is_night = true AND is_night_ist = false) AS flipped_night_to_day,
            COUNT(*) FILTER (WHERE raw_is_post_launch IS DISTINCT FROM is_post_launch_ist) AS launch_flipped_rows,
            COUNT(*) FILTER (WHERE raw_is_post_launch = false AND is_post_launch_ist = true) AS flipped_pre_to_post_launch,
            COUNT(*) FILTER (WHERE raw_is_post_launch = true AND is_post_launch_ist = false) AS flipped_post_to_pre_launch,
            COUNT(*) FILTER (WHERE raw_week_num IS DISTINCT FROM ist_week_num) AS week_changed_rows,
            COUNT(*) FILTER (WHERE has_explicit_utc_marker AND raw_date IS DISTINCT FROM ist_date) AS utc_crossing_midnight_ist,
            COUNT(*) FILTER (WHERE has_explicit_utc_marker AND raw_is_post_launch IS DISTINCT FROM is_post_launch_ist) AS utc_crossing_launch_ist
        FROM norm_orders
        """
    ).fetchone()

    # Min/max & out-of-range check
    range_stats = con.execute(
        """
        SELECT
            MIN(ist_ts), MAX(ist_ts),
            COUNT(*) FILTER (WHERE ist_ts < TIMESTAMP '2026-08-03 00:00:00') AS before_aug3,
            COUNT(*) FILTER (WHERE ist_ts >= TIMESTAMP '2026-11-23 00:00:00') AS on_or_after_nov23,
            MIN(ist_week_num), MAX(ist_week_num)
        FROM norm_orders
        WHERE ist_ts IS NOT NULL
        """
    ).fetchone()

    # Synthetic deterministic boundary unit check using ZoneInfo
    boundary_inputs = [
        ("2026-09-27T23:59:59+05:30", "pre-launch day boundary"),
        ("2026-09-28T00:00:00+05:30", "exact launch & night start"),
        ("2026-09-28T03:59:59+05:30", "night end inclusive second"),
        ("2026-09-28T04:00:00+05:30", "exact day start (night exclusive)"),
        ("2026-09-27T18:30:00Z", "UTC crossing midnight & launch -> 2026-09-28 00:00:00 IST"),
        ("2026-09-27T22:29:59Z", "UTC crossing midnight -> 2026-09-28 03:59:59 IST"),
        ("2026-09-27T22:30:00Z", "UTC crossing midnight -> 2026-09-28 04:00:00 IST"),
    ]
    launch_dt = datetime(2026, 9, 28, 0, 0, 0, tzinfo=IST)
    boundary_tests = []
    for raw_s, desc in boundary_inputs:
        dt_utc = datetime.fromisoformat(raw_s.replace("Z", "+00:00"))
        dt_ist = dt_utc.astimezone(IST)
        boundary_tests.append(
            {
                "input": raw_s,
                "description": desc,
                "ist_iso": dt_ist.isoformat(),
                "is_night_ist": 0 <= dt_ist.hour < 4,
                "is_post_launch_ist": dt_ist >= launch_dt,
            }
        )

    # Other tables' date formats
    ea_dates = con.execute(
        """
        SELECT assigned_at, COUNT(*) FROM raw_experiment_assignment GROUP BY 1 ORDER BY 2 DESC LIMIT 10
        """
    ).fetchall()
    cust_date_range = con.execute(
        """
        SELECT
            MIN(signup_date), MAX(signup_date),
            COUNT(*) FILTER (WHERE REGEXP_MATCHES(TRIM(signup_date), '^[0-9]{4}-[0-9]{2}-[0-9]{2}$')) AS ymd_count,
            COUNT(*) AS total
        FROM raw_customers
        """
    ).fetchone()

    return {
        "source_system_x_format": [
            {"source_system": r[0], "ts_format": r[1], "row_count": int(r[2]), "min_raw": r[3], "max_raw": r[4]}
            for r in format_xtab
        ],
        "missing_timestamps": missing_ts_count,
        "parse_failures": parse_fail_count,
        "q11_candidates": {
            "total_raw_rows": int(q11_candidates[0]),
            "explicit_utc_marker_rows": int(q11_candidates[1]),
            "iso_utc_z_rows": int(q11_candidates[2]),
            "source_system_legacy_pos_rows": int(q11_candidates[3]),
            "both_utc_marker_and_legacy_pos": int(q11_candidates[4]),
            "utc_marker_not_legacy_pos": int(q11_candidates[5]),
            "legacy_pos_without_utc_marker": int(q11_candidates[6]),
            "explicit_ist_marker_rows": int(q11_candidates[7]),
            "naive_rows": int(q11_candidates[8]),
        },
        "utc_by_status_and_is_test": [
            {"status": r[0], "is_test": r[1], "utc_marker_rows": int(r[2]), "total_rows": int(r[3])}
            for r in utc_by_status
        ],
        "raw_vs_normalized_shifts": {
            "date_changed_rows": int(shifts[0]),
            "hour_changed_rows": int(shifts[1]),
            "night_day_flipped_rows": int(shifts[2]),
            "flipped_day_to_night": int(shifts[3]),
            "flipped_night_to_day": int(shifts[4]),
            "launch_flipped_rows": int(shifts[5]),
            "flipped_pre_to_post_launch": int(shifts[6]),
            "flipped_post_to_pre_launch": int(shifts[7]),
            "week_changed_rows": int(shifts[8]),
            "utc_crossing_midnight_ist": int(shifts[9]),
            "utc_crossing_launch_ist": int(shifts[10]),
        },
        "ist_range": {
            "min_ist_ts": str(range_stats[0]),
            "max_ist_ts": str(range_stats[1]),
            "rows_before_2026_08_03": int(range_stats[2]),
            "rows_on_or_after_2026_11_23": int(range_stats[3]),
            "min_week_num": int(range_stats[4]) if range_stats[4] is not None else None,
            "max_week_num": int(range_stats[5]) if range_stats[5] is not None else None,
        },
        "boundary_verification_tests": boundary_tests,
        "other_tables": {
            "experiment_assignment_assigned_at": [{"value": str(r[0]), "count": int(r[1])} for r in ea_dates],
            "customers_signup_date": {
                "min": str(cust_date_range[0]),
                "max": str(cust_date_range[1]),
                "strict_ymd_count": int(cust_date_range[2]),
                "total": int(cust_date_range[3]),
            },
        },
    }


def run_duplicate_diagnostics(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Comprehensive duplicate pattern audit (groups vs excess rows, never order_id alone)."""
    rows: list[dict[str, Any]] = []

    def add(pattern_id: str, description: str, groups: int, total_rows_in_groups: int, excess_rows: int, notes: str = "") -> None:
        rows.append(
            {
                "pattern_id": pattern_id,
                "description": description,
                "duplicate_groups": int(groups),
                "rows_in_duplicate_groups": int(total_rows_in_groups),
                "excess_duplicate_rows": int(excess_rows),
                "notes": notes,
            }
        )

    all_cols = (
        "order_id, customer_id, store_id, rider_id, city, created_at, source_system, "
        "status, gmv, discount, delivery_fee, promo_code, promised_minutes, delivered_minutes, is_test"
    )

    # 1. Exact duplicate raw rows (all 15 raw columns identical)
    g, tot, exc = con.execute(
        f"""
        SELECT COUNT(*), COALESCE(SUM(cnt), 0), COALESCE(SUM(cnt - 1), 0)
        FROM (SELECT {all_cols}, COUNT(*) AS cnt FROM raw_orders GROUP BY {all_cols} HAVING COUNT(*) > 1)
        """
    ).fetchone()
    add("EXACT_RAW_ALL_COLS", "Exact duplicate rows across all 15 raw columns", g, tot, exc)

    # 2. Exact duplicate raw rows broken down by status
    for st, gs, tots, excs in con.execute(
        f"""
        SELECT COALESCE(status, '<NULL>'), COUNT(*), SUM(cnt), SUM(cnt - 1)
        FROM (SELECT {all_cols}, COUNT(*) AS cnt FROM raw_orders GROUP BY {all_cols} HAVING COUNT(*) > 1)
        GROUP BY 1 ORDER BY 4 DESC
        """
    ).fetchall():
        add(f"EXACT_RAW_STATUS_{st}", f"Exact raw duplicate rows with status={st}", gs, tots, excs)

    # 3. Duplicate (order_id, status) — raw vs semantic (normalized city & ist_ts)
    for pid, label, key_expr in [
        ("DUP_ORDER_ID_ANY", "Any repeated exact order_id (note: refunds carry -R suffix, so separate)", "order_id"),
        ("DUP_ORDER_ID_STATUS_RAW", "Repeated (order_id, status) in raw orders", "order_id, status"),
        ("SEMANTIC_DUP_DELIVERED", "Repeated DELIVERED order_id (candidate Q10 scope depends on incl. test/refund/cancelled)", "order_id"),
    ]:
        where_clause = "WHERE UPPER(TRIM(status)) = 'DELIVERED'" if pid == "SEMANTIC_DUP_DELIVERED" else ""
        g, tot, exc = con.execute(
            f"""
            SELECT COUNT(*), COALESCE(SUM(cnt), 0), COALESCE(SUM(cnt - 1), 0)
            FROM (SELECT {key_expr}, COUNT(*) AS cnt FROM norm_orders {where_clause} GROUP BY {key_expr} HAVING COUNT(*) > 1)
            """
        ).fetchone()
        add(pid, label, g, tot, exc)

    # 4. Exact semantic duplicates across normalized cols (ignoring raw city casing & ts format, keeping source_system)
    sem_cols = (
        "order_id, customer_id, store_id, rider_id, norm_city, ist_ts, source_system, "
        "status, gmv_num, discount_num, delivery_fee_num, COALESCE(promo_code,''), promised_min_num, delivered_min_num, LOWER(TRIM(is_test))"
    )
    g, tot, exc = con.execute(
        f"""
        SELECT COUNT(*), COALESCE(SUM(cnt), 0), COALESCE(SUM(cnt - 1), 0)
        FROM (SELECT {sem_cols}, COUNT(*) AS cnt FROM norm_orders GROUP BY {sem_cols} HAVING COUNT(*) > 1)
        """
    ).fetchone()
    add("SEMANTIC_DUP_ALL_NORM_COLS", "Exact duplicate rows after normalizing city, IST timestamp, numeric & test flag (incl. source_system)", g, tot, exc)

    # 4b. Semantic duplicates ignoring format/casing/source_system (business attributes only)
    biz_cols = (
        "order_id, customer_id, store_id, rider_id, norm_city, ist_ts, "
        "status, gmv_num, discount_num, delivery_fee_num, COALESCE(promo_code,''), promised_min_num, delivered_min_num, LOWER(TRIM(is_test))"
    )
    g, tot, exc = con.execute(
        f"""
        SELECT COUNT(*), COALESCE(SUM(cnt), 0), COALESCE(SUM(cnt - 1), 0)
        FROM (SELECT {biz_cols}, COUNT(*) AS cnt FROM norm_orders GROUP BY {biz_cols} HAVING COUNT(*) > 1)
        """
    ).fetchone()
    add("SEMANTIC_DUP_BIZ_COLS_ONLY", "Exact duplicate rows on all business attributes (ignoring city casing, ts format & source_system)", g, tot, exc, "Matches total DUP_ORDER_ID_STATUS_RAW if zero real conflicts")

    # 4c. Same-business duplicate counts specifically for non-test DELIVERED orders (strongest Q10 candidate)
    g, tot, exc = con.execute(
        f"""
        SELECT COUNT(*), COALESCE(SUM(cnt), 0), COALESCE(SUM(cnt - 1), 0)
        FROM (SELECT order_id, COUNT(*) AS cnt FROM norm_orders WHERE UPPER(TRIM(status))='DELIVERED' AND LOWER(TRIM(is_test))='false' GROUP BY order_id HAVING COUNT(*) > 1)
        """
    ).fetchone()
    add("DUP_DELIVERED_NON_TEST", "Repeated non-test DELIVERED order_id rows", g, tot, exc, "Q10 candidate (delivered non-test scope)")

    # 4d. Max group multiplicity
    max_mult = int(
        con.execute("SELECT MAX(cnt) FROM (SELECT order_id, status, COUNT(*) AS cnt FROM raw_orders GROUP BY 1,2)").fetchone()[0]
    )
    add("MAX_GROUP_MULTIPLICITY", "Maximum occurrences of any single (order_id, status) pair", max_mult, 0, 0, "2 means pairs only (no triples+)")

    # 5. Multiple distinct statuses sharing an order_id
    ms_rows = con.execute(
        """
        SELECT status_combo, COUNT(*) AS order_ids
        FROM (
            SELECT order_id, STRING_AGG(DISTINCT COALESCE(status, '<NULL>'), ' + ' ORDER BY COALESCE(status, '<NULL>')) AS status_combo
            FROM raw_orders
            GROUP BY order_id
            HAVING COUNT(DISTINCT status) > 1
        )
        GROUP BY 1
        ORDER BY 2 DESC
        """
    ).fetchall()
    for combo, n_ids in ms_rows:
        add("MULTI_STATUS_ORDER_ID", f"order_id with multiple statuses: {combo}", n_ids, 0, 0, "Expected for DELIVERED + REFUNDED lifecycle")

    # 6. Duplicate (order_id, status) WITH differing fields (field-by-field conflict counts)
    compare_fields = [
        ("customer_id", "customer_id"),
        ("store_id", "store_id"),
        ("rider_id", "rider_id"),
        ("city_raw", "city"),
        ("norm_city", "norm_city"),
        ("created_at_raw", "created_at"),
        ("ist_ts", "ist_ts"),
        ("source_system", "source_system"),
        ("gmv", "gmv_num"),
        ("discount", "discount_num"),
        ("delivery_fee", "delivery_fee_num"),
        ("promo_code", "COALESCE(promo_code, '')"),
        ("promised_minutes", "promised_min_num"),
        ("delivered_minutes", "delivered_min_num"),
        ("is_test", "LOWER(TRIM(is_test))"),
    ]
    for status_label, status_filter in [
        ("DELIVERED", "UPPER(TRIM(status)) = 'DELIVERED'"),
        ("REFUNDED", "UPPER(TRIM(status)) = 'REFUNDED'"),
        ("NON_DELIVERED_NON_REFUND", "UPPER(TRIM(status)) NOT IN ('DELIVERED','REFUNDED')"),
    ]:
        # Count total repeated (order_id, status) groups
        total_grp, total_rows, total_exc = con.execute(
            f"""
            SELECT COUNT(*), COALESCE(SUM(cnt), 0), COALESCE(SUM(cnt - 1), 0)
            FROM (SELECT order_id, COUNT(*) AS cnt FROM norm_orders WHERE {status_filter} GROUP BY order_id HAVING COUNT(*) > 1)
            """
        ).fetchone()
        if total_grp == 0:
            add(f"CONFLICT_{status_label}_NONE", f"Repeated order_id within {status_label}", 0, 0, 0)
            continue
        add(f"REPEATED_WITHIN_{status_label}", f"Repeated order_id within {status_label}", total_grp, total_rows, total_exc)

        for fname, expr in compare_fields:
            n_diff = int(
                con.execute(
                    f"""
                    SELECT COUNT(*)
                    FROM (
                        SELECT order_id
                        FROM norm_orders
                        WHERE {status_filter}
                        GROUP BY order_id
                        HAVING COUNT(*) > 1 AND COUNT(DISTINCT COALESCE(CAST({expr} AS VARCHAR), '<NULL>')) > 1
                    )
                    """
                ).fetchone()[0]
            )
            if n_diff > 0:
                add(
                    f"CONFLICT_{status_label}_{fname.upper()}",
                    f"Repeated {status_label} order_id differing in {fname}",
                    n_diff,
                    0,
                    0,
                    "Field-level conflict within same (order_id, status)",
                )

    return pd.DataFrame(rows)


def run_city_diagnostics(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Inspect exact city strings across all tables and cross-table disagreements."""
    rows: list[dict[str, Any]] = []
    for table in ["orders", "customers", "stores", "riders"]:
        data = con.execute(
            f"""
            SELECT
                CASE
                    WHEN city IS NULL THEN '<NULL>'
                    WHEN TRIM(city) = '' THEN '<BLANK>'
                    ELSE city
                END AS raw_city,
                COUNT(*) AS row_count
            FROM raw_{table}
            GROUP BY 1
            ORDER BY row_count DESC, raw_city ASC
            """
        ).fetchall()
        for raw_city, cnt in data:
            key = raw_city.strip().lower()
            canon = PROPOSED_CITY_MAP.get(key)
            evidence = "exact_canonical" if raw_city == canon else ("controlled_variant_map" if canon else "unmapped_needs_review")
            rows.append(
                {
                    "source_table": table,
                    "original_city": raw_city,
                    "proposed_canonical_city": canon or "<UNMAPPED>",
                    "row_count": int(cnt),
                    "is_exact_canonical": raw_city == canon,
                    "mapping_evidence": evidence,
                }
            )

    # Cross-table city disagreements on orders (using normalized orders city vs dimension city)
    for dim_tbl, join_key in [("stores", "store_id"), ("customers", "customer_id"), ("riders", "rider_id")]:
        cnt_disagree, cnt_agree = con.execute(
            f"""
            SELECT
                COUNT(*) FILTER (WHERE o.norm_city IS DISTINCT FROM d.city) AS disagree,
                COUNT(*) FILTER (WHERE o.norm_city = d.city) AS agree
            FROM norm_orders o
            INNER JOIN raw_{dim_tbl} d ON TRIM(o.{join_key}) = TRIM(d.{join_key})
            """
        ).fetchone()
        rows.append(
            {
                "source_table": f"xtable_orders_vs_{dim_tbl}",
                "original_city": "DISAGREE",
                "proposed_canonical_city": f"orders.norm_city != {dim_tbl}.city",
                "row_count": int(cnt_disagree),
                "is_exact_canonical": False,
                "mapping_evidence": f"agree_rows={int(cnt_agree)}",
            }
        )

    return pd.DataFrame(rows)


def run_status_diagnostics(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Exact status counts broken down by raw vs exact-dedup and test flag."""
    return con.execute(
        """
        WITH flagged AS (
            SELECT
                COALESCE(NULLIF(TRIM(status), ''), '<BLANK>') AS status,
                COALESCE(NULLIF(TRIM(is_test), ''), '<BLANK>') AS is_test,
                COUNT(*) AS raw_rows,
                COUNT(DISTINCT order_id) AS distinct_order_ids,
                SUM(CASE WHEN gmv_num < 0 THEN 1 ELSE 0 END) AS negative_gmv_rows,
                SUM(CASE WHEN gmv_num = 0 THEN 1 ELSE 0 END) AS zero_gmv_rows,
                SUM(CASE WHEN gmv_num > 0 THEN 1 ELSE 0 END) AS positive_gmv_rows,
                SUM(CASE WHEN delivered_min_num IS NULL THEN 1 ELSE 0 END) AS null_delivered_min_rows
            FROM norm_orders
            GROUP BY 1, 2
        )
        SELECT *,
            ROUND(100.0 * raw_rows / SUM(raw_rows) OVER (), 4) AS pct_of_raw_rows
        FROM flagged
        ORDER BY raw_rows DESC, status ASC
        """
    ).df()


def run_refund_diagnostics(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    """Forensic audit of REFUNDED rows and parent DELIVERED linkages."""
    basic = con.execute(
        """
        SELECT
            COUNT(*) AS refund_rows,
            COUNT(DISTINCT order_id) AS distinct_refund_order_ids,
            COUNT(*) FILTER (WHERE gmv_num < 0) AS neg_gmv,
            COUNT(*) FILTER (WHERE gmv_num = 0) AS zero_gmv,
            COUNT(*) FILTER (WHERE gmv_num > 0) AS pos_gmv,
            COUNT(*) FILTER (WHERE gmv_num IS NULL) AS null_gmv,
            COUNT(*) FILTER (WHERE discount_num < 0) AS neg_discount,
            COUNT(*) FILTER (WHERE discount_num = 0) AS zero_discount,
            COUNT(*) FILTER (WHERE discount_num > 0) AS pos_discount,
            COUNT(*) FILTER (WHERE delivery_fee_num < 0) AS neg_delivery_fee,
            COUNT(*) FILTER (WHERE delivery_fee_num = 0) AS zero_delivery_fee,
            COUNT(*) FILTER (WHERE delivery_fee_num > 0) AS pos_delivery_fee,
            ROUND(SUM(gmv_num), 2) AS sum_refund_gmv_raw,
            ROUND(SUM(ABS(gmv_num)), 2) AS sum_refund_gmv_abs,
            ROUND(SUM(discount_num), 2) AS sum_refund_discount_raw,
            ROUND(SUM(delivery_fee_num), 2) AS sum_refund_delivery_fee_raw
        FROM norm_orders
        WHERE UPPER(TRIM(status)) = 'REFUNDED'
        """
    ).fetchone()

    # Exact duplicate refund rows (ignoring format/casing/source_system)
    dup_ref_groups, dup_ref_excess = con.execute(
        """
        SELECT COUNT(*), COALESCE(SUM(cnt - 1), 0)
        FROM (
            SELECT order_id, customer_id, store_id, rider_id, norm_city, ist_ts,
                   status, gmv_num, discount_num, delivery_fee_num, COALESCE(promo_code,''),
                   promised_min_num, delivered_min_num, LOWER(TRIM(is_test)), COUNT(*) AS cnt
            FROM norm_orders
            WHERE UPPER(TRIM(status)) = 'REFUNDED'
            GROUP BY 1,2,3,4,5,6,7,8,9,10,11,12,13,14
            HAVING COUNT(*) > 1
        )
        """
    ).fetchone()

    # Exact string match check (documents the -R suffix discovery!)
    exact_oid_match_cnt = int(
        con.execute(
            """
            SELECT COUNT(*)
            FROM norm_orders r
            INNER JOIN (SELECT DISTINCT order_id FROM norm_orders WHERE UPPER(TRIM(status)) = 'DELIVERED') p
              ON r.order_id = p.order_id
            WHERE UPPER(TRIM(r.status)) = 'REFUNDED'
            """
        ).fetchone()[0]
    )

    # Suffix pattern count
    suffix_patterns = con.execute(
        """
        SELECT
            CASE
                WHEN REGEXP_MATCHES(order_id, '^O[0-9]{6,8}-R$') THEN 'O#-R'
                WHEN REGEXP_MATCHES(order_id, '^T[0-9]{6,8}-R$') THEN 'T#-R'
                ELSE 'OTHER'
            END AS id_pattern,
            COUNT(*) AS row_count
        FROM norm_orders
        WHERE UPPER(TRIM(status)) = 'REFUNDED'
        GROUP BY 1
        ORDER BY 2 DESC
        """
    ).fetchall()

    # Linkage to parent DELIVERED order via base order_id (stripping '-R' suffix)
    link_stats = con.execute(
        """
        WITH parents AS (
            SELECT
                order_id,
                MIN(customer_id) AS p_cust,
                MIN(store_id) AS p_store,
                MIN(norm_city) AS p_city,
                MIN(ist_ts) AS p_ts,
                MIN(ist_date) AS p_date,
                MIN(is_night_ist) AS p_is_night,
                MIN(is_post_launch_ist) AS p_is_post,
                MIN(gmv_num) AS p_gmv,
                MIN(LOWER(TRIM(is_test))) AS p_is_test,
                COUNT(*) AS p_cnt
            FROM norm_orders
            WHERE UPPER(TRIM(status)) = 'DELIVERED'
            GROUP BY order_id
        ),
        non_deliv_parents AS (
            SELECT DISTINCT order_id
            FROM norm_orders
            WHERE UPPER(TRIM(status)) NOT IN ('DELIVERED', 'REFUNDED')
        ),
        refunds AS (
            SELECT *, SPLIT_PART(order_id, '-', 1) AS base_order_id
            FROM norm_orders
            WHERE UPPER(TRIM(status)) = 'REFUNDED'
        )
        SELECT
            COUNT(*) AS total_refund_rows,
            COUNT(*) FILTER (WHERE p.order_id IS NOT NULL) AS linked_to_delivered,
            COUNT(*) FILTER (WHERE p.order_id IS NULL) AS orphan_no_delivered_parent,
            COUNT(*) FILTER (WHERE p.order_id IS NULL AND nd.order_id IS NOT NULL) AS orphan_linked_to_non_delivered,
            COUNT(*) FILTER (WHERE p.order_id IS NOT NULL AND LOWER(TRIM(r.is_test)) = 'true') AS refund_row_is_test_true,
            COUNT(*) FILTER (WHERE p.order_id IS NOT NULL AND p.p_is_test = 'true') AS parent_is_test_true,
            COUNT(*) FILTER (WHERE p.order_id IS NOT NULL AND r.customer_id IS DISTINCT FROM p.p_cust) AS cust_mismatch,
            COUNT(*) FILTER (WHERE p.order_id IS NOT NULL AND r.store_id IS DISTINCT FROM p.p_store) AS store_mismatch,
            COUNT(*) FILTER (WHERE p.order_id IS NOT NULL AND r.ist_ts < p.p_ts) AS refund_before_parent_ts,
            COUNT(*) FILTER (WHERE p.order_id IS NOT NULL AND r.ist_ts = p.p_ts) AS refund_same_ts_as_parent,
            COUNT(*) FILTER (WHERE p.order_id IS NOT NULL AND r.ist_ts > p.p_ts) AS refund_after_parent_ts,
            COUNT(*) FILTER (WHERE p.order_id IS NOT NULL AND r.ist_date IS DISTINCT FROM p.p_date) AS diff_calendar_date,
            COUNT(*) FILTER (WHERE p.order_id IS NOT NULL AND r.is_night_ist IS DISTINCT FROM p.p_is_night) AS diff_night_day_band,
            COUNT(*) FILTER (WHERE p.order_id IS NOT NULL AND r.is_post_launch_ist IS DISTINCT FROM p.p_is_post) AS crosses_launch_boundary,
            COUNT(*) FILTER (WHERE p.order_id IS NOT NULL AND ABS(r.gmv_num) < p.p_gmv - 0.01) AS single_row_partial_refund,
            COUNT(*) FILTER (WHERE p.order_id IS NOT NULL AND ABS(ABS(r.gmv_num) - p.p_gmv) <= 0.01) AS single_row_full_refund,
            COUNT(*) FILTER (WHERE p.order_id IS NOT NULL AND ABS(r.gmv_num) > p.p_gmv + 0.01) AS single_row_exceeds_gmv
        FROM refunds r
        LEFT JOIN parents p ON r.base_order_id = p.order_id
        LEFT JOIN non_deliv_parents nd ON r.base_order_id = nd.order_id
        """
    ).fetchone()

    multi_ref = con.execute(
        """
        WITH parents AS (
            SELECT order_id, MIN(gmv_num) AS p_gmv
            FROM norm_orders WHERE UPPER(TRIM(status)) = 'DELIVERED' GROUP BY order_id
        ),
        ra AS (
            SELECT SPLIT_PART(order_id, '-', 1) AS base_order_id, COUNT(*) AS n_ref, SUM(ABS(gmv_num)) AS sum_ref
            FROM norm_orders WHERE UPPER(TRIM(status)) = 'REFUNDED' GROUP BY 1
        )
        SELECT
            COUNT(*) FILTER (WHERE n_ref > 1) AS order_ids_with_multi_refund_rows,
            COUNT(*) FILTER (WHERE p.order_id IS NOT NULL AND ra.sum_ref > p.p_gmv + 0.01) AS order_ids_total_refund_exceeds_gmv,
            COUNT(*) FILTER (WHERE p.order_id IS NOT NULL AND ra.sum_ref < p.p_gmv - 0.01) AS order_ids_total_partial_refund,
            COUNT(*) FILTER (WHERE p.order_id IS NOT NULL AND ABS(ra.sum_ref - p.p_gmv) <= 0.01) AS order_ids_total_full_refund
        FROM ra
        LEFT JOIN parents p ON ra.base_order_id = p.order_id
        """
    ).fetchone()

    # Check exact vs semantic refund duplicates (for reporting deduplicated refund magnitude!)
    ref_dedup_gmv = con.execute(
        """
        WITH dedup_ref AS (
            SELECT DISTINCT ON (order_id)
                order_id, ABS(gmv_num) AS abs_gmv
            FROM norm_orders
            WHERE UPPER(TRIM(status)) = 'REFUNDED'
            ORDER BY order_id, raw_row_num
        )
        SELECT COUNT(*), ROUND(SUM(abs_gmv), 2) FROM dedup_ref
        """
    ).fetchone()

    # Check non-refund rows with negative GMV
    neg_gmv_non_refund = con.execute(
        """
        SELECT COALESCE(status, '<NULL>'), COUNT(*)
        FROM norm_orders
        WHERE UPPER(TRIM(status)) <> 'REFUNDED' AND gmv_num < 0
        GROUP BY 1
        """
    ).fetchall()

    # Check delivered rows that carry negative GMV or test refunds
    return {
        "order_id_linkage_discovery": {
            "exact_order_id_matches_to_delivered": exact_oid_match_cnt,
            "normalized_base_order_id_matches_to_delivered": int(link_stats[1]),
            "rule": "SPLIT_PART(order_id, '-', 1) strips '-R' suffix from REFUNDED order_id rows",
            "refund_order_id_patterns": [{"pattern": r[0], "row_count": int(r[1])} for r in suffix_patterns],
        },
        "row_counts_and_signs": {
            "refund_rows": int(basic[0]),
            "distinct_refund_order_ids": int(basic[1]),
            "neg_gmv": int(basic[2]),
            "zero_gmv": int(basic[3]),
            "pos_gmv": int(basic[4]),
            "null_gmv": int(basic[5]),
            "neg_discount": int(basic[6]),
            "zero_discount": int(basic[7]),
            "pos_discount": int(basic[8]),
            "neg_delivery_fee": int(basic[9]),
            "zero_delivery_fee": int(basic[10]),
            "pos_delivery_fee": int(basic[11]),
            "sum_refund_gmv_raw": float(basic[12]) if basic[12] is not None else 0.0,
            "sum_refund_gmv_abs": float(basic[13]) if basic[13] is not None else 0.0,
            "dedup_refund_rows": int(ref_dedup_gmv[0]),
            "dedup_refund_gmv_abs": float(ref_dedup_gmv[1]) if ref_dedup_gmv[1] is not None else 0.0,
            "sum_refund_discount_raw": float(basic[14]) if basic[14] is not None else 0.0,
            "sum_refund_delivery_fee_raw": float(basic[15]) if basic[15] is not None else 0.0,
        },
        "exact_duplicate_refund_groups": int(dup_ref_groups),
        "exact_duplicate_refund_excess_rows": int(dup_ref_excess),
        "parent_linkage": {
            "total_refund_rows": int(link_stats[0]),
            "linked_to_delivered": int(link_stats[1]),
            "orphan_no_delivered_parent": int(link_stats[2]),
            "orphan_linked_to_non_delivered": int(link_stats[3]),
            "refund_row_is_test_true": int(link_stats[4]),
            "parent_is_test_true": int(link_stats[5]),
            "cust_mismatch": int(link_stats[6]),
            "store_mismatch": int(link_stats[7]),
            "refund_before_parent_ts": int(link_stats[8]),
            "refund_same_ts_as_parent": int(link_stats[9]),
            "refund_after_parent_ts": int(link_stats[10]),
            "diff_calendar_date": int(link_stats[11]),
            "diff_night_day_band": int(link_stats[12]),
            "crosses_launch_boundary": int(link_stats[13]),
            "single_row_partial_refund": int(link_stats[14]),
            "single_row_full_refund": int(link_stats[15]),
            "single_row_exceeds_gmv": int(link_stats[16]),
        },
        "multi_refund_order_summary": {
            "order_ids_with_multi_refund_rows": int(multi_ref[0]),
            "order_ids_total_refund_exceeds_gmv": int(multi_ref[1]),
            "order_ids_total_partial_refund": int(multi_ref[2]),
            "order_ids_total_full_refund": int(multi_ref[3]),
        },
        "negative_gmv_outside_refund_status": [
            {"status": r[0], "row_count": int(r[1])} for r in neg_gmv_non_refund
        ],
    }


def run_financial_and_test_anomalies(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Quantify financial, duration, and is_test anomalies by status."""
    checks = [
        ("GMV_ZERO", "gmv_num = 0"),
        ("GMV_NEG", "gmv_num < 0"),
        ("GMV_NULL_OR_INVALID", "gmv_num IS NULL"),
        ("GMV_EXTREME_GT_5000", "gmv_num > 5000"),
        ("GMV_EXTREME_GT_10000", "gmv_num > 10000"),
        ("DISCOUNT_NEG", "discount_num < 0"),
        ("DISCOUNT_GT_GMV_POS", "gmv_num > 0 AND discount_num > gmv_num"),
        ("DISCOUNT_NULL_OR_INVALID", "discount_num IS NULL"),
        ("DELIVERY_FEE_NEG", "delivery_fee_num < 0"),
        ("DELIVERY_FEE_ZERO", "delivery_fee_num = 0"),
        ("DELIVERY_FEE_NULL_OR_INVALID", "delivery_fee_num IS NULL"),
        ("DELIVERY_FEE_GT_100", "delivery_fee_num > 100"),
        ("PROMISED_MIN_LE_0", "promised_min_num <= 0"),
        ("PROMISED_MIN_NULL_OR_INVALID", "promised_min_num IS NULL"),
        ("PROMISED_MIN_GT_60", "promised_min_num > 60"),
        ("DELIVERED_MIN_LE_0", "delivered_min_num <= 0"),
        ("DELIVERED_MIN_NULL_OR_INVALID", "delivered_min_num IS NULL"),
        ("DELIVERED_MIN_GT_60", "delivered_min_num > 60"),
        ("DELIVERED_MIN_GT_120", "delivered_min_num > 120"),
        ("IS_TEST_TRUE", "LOWER(TRIM(is_test)) = 'true'"),
        ("IS_TEST_INVALID_OR_NULL", "LOWER(TRIM(COALESCE(is_test,''))) NOT IN ('true','false')"),
    ]
    rows: list[dict[str, Any]] = []
    for anomaly_id, pred in checks:
        res = con.execute(
            f"""
            SELECT COALESCE(NULLIF(TRIM(status), ''), '<BLANK>') AS status, COUNT(*) AS cnt
            FROM norm_orders
            WHERE {pred}
            GROUP BY 1
            ORDER BY cnt DESC
            """
        ).fetchall()
        if not res:
            rows.append({"anomaly_id": anomaly_id, "status": "ALL", "row_count": 0})
        else:
            for st, cnt in res:
                rows.append({"anomaly_id": anomaly_id, "status": st, "row_count": int(cnt)})

    # Test flag conflict across same order_id
    conflict_test_oids = int(
        con.execute(
            """
            SELECT COUNT(*) FROM (
                SELECT order_id FROM norm_orders
                GROUP BY order_id
                HAVING COUNT(DISTINCT LOWER(TRIM(COALESCE(is_test, '<NULL>')))) > 1
            )
            """
        ).fetchone()[0]
    )
    rows.append({"anomaly_id": "IS_TEST_CONFLICT_ACROSS_ORDER_ID", "status": "MULTI_ROW", "row_count": conflict_test_oids})

    # Validate rider cost table completeness (hours 0..23)
    rc_stats = con.execute(
        """
        SELECT COUNT(*), COUNT(DISTINCT TRY_CAST(hour AS INTEGER)), MIN(TRY_CAST(hour AS INTEGER)), MAX(TRY_CAST(hour AS INTEGER)),
               COUNT(*) FILTER (WHERE TRY_CAST(rider_cost_per_order AS DOUBLE) IS NULL OR TRY_CAST(rider_cost_per_order AS DOUBLE) <= 0)
        FROM raw_cost_rider_by_hour
        """
    ).fetchone()
    rows.append(
        {
            "anomaly_id": "RIDER_COST_MISSING_HOURS_FROM_24",
            "status": "cost_rider_by_hour",
            "row_count": 24 - int(rc_stats[1]),
        }
    )
    rows.append(
        {
            "anomaly_id": "RIDER_COST_INVALID_VALUES",
            "status": "cost_rider_by_hour",
            "row_count": int(rc_stats[4]),
        }
    )
    return pd.DataFrame(rows)


def run_issue_overlap_analysis(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Compute non-additive overlapping anomaly counts, multi-issue rows, and pairwise overlaps."""
    con.execute(
        """
        CREATE OR REPLACE TEMP TABLE row_issue_flags AS
        WITH exact_dups AS (
            SELECT
                *,
                ROW_NUMBER() OVER (
                    PARTITION BY order_id, customer_id, store_id, rider_id, city, created_at,
                                 source_system, status, gmv, discount, delivery_fee,
                                 COALESCE(promo_code, ''), promised_minutes, delivered_minutes, is_test
                    ORDER BY raw_row_num
                ) AS exact_rn
            FROM norm_orders
        ),
        oid_status_cnts AS (
            SELECT order_id, status, COUNT(*) AS os_cnt
            FROM norm_orders
            GROUP BY 1, 2
        )
        SELECT
            e.raw_row_num,
            (e.has_explicit_utc_marker) AS f_utc_timestamp,
            (e.norm_city IS NOT NULL AND e.city <> e.norm_city) AS f_city_variant,
            (e.norm_city IS NULL) AS f_city_unmapped,
            (e.exact_rn > 1) AS f_exact_dup_excess,
            (e.exact_rn = 1 AND osc.os_cnt > 1) AS f_other_same_oid_status,
            (LOWER(TRIM(COALESCE(e.is_test,''))) = 'true') AS f_test_order,
            (UPPER(TRIM(COALESCE(e.status,''))) = 'REFUNDED') AS f_refund_row,
            (UPPER(TRIM(COALESCE(e.status,''))) NOT IN ('DELIVERED','REFUNDED')) AS f_other_status,
            (e.ist_ts IS NULL) AS f_ts_parse_fail,
            (e.gmv_num IS NULL OR (UPPER(TRIM(COALESCE(e.status,''))) <> 'REFUNDED' AND e.gmv_num <= 0) OR (e.gmv_num > 0 AND e.discount_num > e.gmv_num) OR e.discount_num < 0 OR e.delivery_fee_num < 0) AS f_financial_invalid,
            (UPPER(TRIM(COALESCE(e.status,''))) = 'DELIVERED' AND (e.delivered_min_num IS NULL OR e.delivered_min_num <= 0 OR e.promised_min_num IS NULL OR e.promised_min_num <= 0)) AS f_duration_invalid,
            (s.store_id IS NULL OR c.customer_id IS NULL OR r.rider_id IS NULL) AS f_missing_fk
        FROM exact_dups e
        LEFT JOIN oid_status_cnts osc ON e.order_id = osc.order_id AND e.status = osc.status
        LEFT JOIN raw_stores s ON TRIM(e.store_id) = TRIM(s.store_id)
        LEFT JOIN raw_customers c ON TRIM(e.customer_id) = TRIM(c.customer_id)
        LEFT JOIN raw_riders r ON TRIM(e.rider_id) = TRIM(r.rider_id)
        """
    )

    total = int(con.execute("SELECT COUNT(*) FROM row_issue_flags").fetchone()[0])
    flags = [
        ("f_utc_timestamp", "correction_candidate", "UTC-stamped timestamp requiring IST conversion"),
        ("f_city_variant", "correction_candidate", "Non-canonical city spelling/casing"),
        ("f_city_unmapped", "quarantine_candidate", "City unmapped to canonical 4 cities"),
        ("f_exact_dup_excess", "exclusion_candidate", "Exact raw duplicate excess row"),
        ("f_other_same_oid_status", "review_candidate", "Survivor row sharing (order_id, status) with another row"),
        ("f_test_order", "exclusion_candidate", "Test order (is_test = True)"),
        ("f_refund_row", "separate_fact_table", "Negative REFUNDED event row (keep in refund ledger)"),
        ("f_other_status", "separate_outcome_table", "Non-DELIVERED, non-REFUNDED status row"),
        ("f_ts_parse_fail", "quarantine_candidate", "Unparseable or missing timestamp"),
        ("f_financial_invalid", "quarantine_candidate", "Invalid GMV / discount / delivery_fee"),
        ("f_duration_invalid", "review_candidate", "Missing or <=0 duration on DELIVERED order"),
        ("f_missing_fk", "quarantine_candidate", "Missing customer/store/rider foreign key"),
    ]

    out_rows: list[dict[str, Any]] = []
    for col, cat, desc in flags:
        cnt = int(con.execute(f"SELECT COUNT(*) FROM row_issue_flags WHERE {col}").fetchone()[0])
        out_rows.append(
            {
                "section": "single_issue",
                "issue_a": col,
                "issue_b": "",
                "category": cat,
                "row_count": cnt,
                "pct_of_raw_rows": round(100.0 * cnt / total, 4),
                "description": desc,
            }
        )

    # Multiplicity distribution (how many flags per row)
    mult_expr = " + ".join(f"CAST({c} AS INT)" for c, _, _ in flags)
    for n_issues, cnt in con.execute(
        f"""
        SELECT ({mult_expr}) AS n_flags, COUNT(*)
        FROM row_issue_flags
        GROUP BY 1
        ORDER BY 1
        """
    ).fetchall():
        out_rows.append(
            {
                "section": "issue_multiplicity",
                "issue_a": f"{int(n_issues)}_flags",
                "issue_b": "",
                "category": "multiplicity",
                "row_count": int(cnt),
                "pct_of_raw_rows": round(100.0 * int(cnt) / total, 4),
                "description": f"Rows carrying exactly {int(n_issues)} issue/lifecycle flags",
            }
        )

    # Pairwise overlaps (only report pairs > 0)
    flag_names = [c for c, _, _ in flags]
    for i in range(len(flag_names)):
        for j in range(i + 1, len(flag_names)):
            a, b = flag_names[i], flag_names[j]
            cnt = int(con.execute(f"SELECT COUNT(*) FROM row_issue_flags WHERE {a} AND {b}").fetchone()[0])
            if cnt > 0:
                out_rows.append(
                    {
                        "section": "pairwise_overlap",
                        "issue_a": a,
                        "issue_b": b,
                        "category": "overlap",
                        "row_count": cnt,
                        "pct_of_raw_rows": round(100.0 * cnt / total, 4),
                        "description": "Rows affected by both flags simultaneously (non-additive)",
                    }
                )

    return pd.DataFrame(out_rows)
