"""Bounded DuckDB connection and schema profiling utilities for Phase 1."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw"
TMP_SPILL_DIR = REPO_ROOT / "data" / "processed" / "_tmp_duckdb_spill"

NUMERIC_COLUMNS: dict[str, set[str]] = {
    "orders": {"gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"},
    "cost_rider_by_hour": {"hour", "rider_cost_per_order"},
}

DATE_OR_TS_COLUMNS: dict[str, set[str]] = {
    "orders": {"created_at"},
    "customers": {"signup_date"},
    "experiment_assignment": {"assigned_at"},
}

CANDIDATE_KEYS: dict[str, list[str]] = {
    "orders": ["order_id"],
    "customers": ["customer_id"],
    "stores": ["store_id"],
    "riders": ["rider_id"],
    "experiment_assignment": ["customer_id"],
    "cost_rider_by_hour": ["hour"],
}

EXPECTED_TYPES: dict[str, dict[str, str]] = {
    "orders": {
        "order_id": "VARCHAR",
        "customer_id": "VARCHAR",
        "store_id": "VARCHAR",
        "rider_id": "VARCHAR",
        "city": "VARCHAR",
        "created_at": "TIMESTAMP_OR_ISO_STRING",
        "source_system": "VARCHAR",
        "status": "VARCHAR",
        "gmv": "DOUBLE",
        "discount": "DOUBLE",
        "delivery_fee": "DOUBLE",
        "promo_code": "VARCHAR",
        "promised_minutes": "DOUBLE",
        "delivered_minutes": "DOUBLE",
        "is_test": "BOOLEAN",
    },
    "customers": {
        "customer_id": "VARCHAR",
        "city": "VARCHAR",
        "signup_date": "DATE",
    },
    "stores": {
        "store_id": "VARCHAR",
        "city": "VARCHAR",
        "night_enabled": "BOOLEAN",
    },
    "riders": {
        "rider_id": "VARCHAR",
        "city": "VARCHAR",
    },
    "experiment_assignment": {
        "customer_id": "VARCHAR",
        "experiment_group": "VARCHAR",
        "assigned_at": "DATE",
    },
    "cost_rider_by_hour": {
        "hour": "INTEGER",
        "rider_cost_per_order": "DOUBLE",
    },
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def create_bounded_duckdb(memory_limit: str = "512MB", threads: int = 2) -> duckdb.DuckDBPyConnection:
    """Create an in-memory DuckDB connection bounded for low-RAM workstations."""
    TMP_SPILL_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(":memory:")
    con.execute(f"SET memory_limit = '{memory_limit}'")
    con.execute(f"SET threads = {int(threads)}")
    spill_posix = TMP_SPILL_DIR.resolve().as_posix().replace("'", "''")
    con.execute(f"SET temp_directory = '{spill_posix}'")
    con.execute("SET preserve_insertion_order = false")
    return con


def load_raw_tables_as_varchar(con: duckdb.DuckDBPyConnection, raw_dir: Path = RAW_DIR) -> dict[str, int]:
    """Load all official CSVs as raw VARCHAR temp tables so nothing is silently coerced."""
    tables = {
        "orders": "orders.csv",
        "customers": "customers.csv",
        "stores": "stores.csv",
        "riders": "riders.csv",
        "experiment_assignment": "experiment_assignment.csv",
        "cost_rider_by_hour": "cost_rider_by_hour.csv",
    }
    counts: dict[str, int] = {}
    for table_name, filename in tables.items():
        path = (raw_dir / filename).resolve().as_posix().replace("'", "''")
        con.execute(
            f"""
            CREATE OR REPLACE TEMP TABLE raw_{table_name} AS
            SELECT * FROM read_csv(
                '{path}',
                header = true,
                all_varchar = true,
                nullstr = '__NIGHTOWL_NO_NULL__',
                strict_mode = false,
                ignore_errors = false
            )
            """
        )
        counts[table_name] = int(con.execute(f"SELECT COUNT(*) FROM raw_{table_name}").fetchone()[0])
    return counts


def _q(ident: str) -> str:
    return '"' + ident.replace('"', '""') + '"'


def build_source_inventory(raw_dir: Path = RAW_DIR, row_counts: dict[str, int] | None = None) -> pd.DataFrame:
    """Return file-level inventory with checksums, sizes, and row counts."""
    manifest_path = raw_dir / "download_manifest.json"
    manifest_hashes: dict[str, str] = {}
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for entry in manifest.get("extracted_files", []):
            manifest_hashes[entry["path"]] = entry["sha256"]

    rows: list[dict[str, Any]] = []
    for p in sorted(raw_dir.iterdir()):
        if not p.is_file() or p.name in {".gitkeep", "download_manifest.json", "source_inventory.json"}:
            continue
        digest = sha256_file(p)
        stem = p.stem
        rc = row_counts.get(stem) if (row_counts and p.suffix == ".csv") else None
        rows.append(
            {
                "file_name": p.name,
                "file_type": p.suffix.lstrip(".").lower() or "other",
                "size_bytes": p.stat().st_size,
                "sha256": digest,
                "matches_manifest": (manifest_hashes.get(p.name) == digest) if p.name in manifest_hashes else None,
                "data_rows": rc,
            }
        )
    return pd.DataFrame(rows)


def infer_column_type(con: duckdb.DuckDBPyConnection, table_name: str, col: str) -> str:
    """Infer logical type strictly via regex + TRY_CAST so floats/timestamps aren't mislabeled."""
    qc = _q(col)
    tbl = f"raw_{table_name}"
    stats = con.execute(
        f"""
        SELECT
            COUNT(*) FILTER (WHERE {qc} IS NOT NULL AND TRIM({qc}) <> '') AS non_empty,
            COUNT(*) FILTER (WHERE {qc} IS NOT NULL AND TRIM({qc}) <> '' AND REGEXP_MATCHES(TRIM({qc}), '^-?[0-9]+$')) AS n_int,
            COUNT(*) FILTER (WHERE {qc} IS NOT NULL AND TRIM({qc}) <> '' AND REGEXP_MATCHES(TRIM({qc}), '^-?[0-9]+(\\.[0-9]+)?$')) AS n_dbl,
            COUNT(*) FILTER (WHERE {qc} IS NOT NULL AND TRIM({qc}) <> '' AND LOWER(TRIM({qc})) IN ('true','false','0','1','yes','no')) AS n_bool,
            COUNT(*) FILTER (WHERE {qc} IS NOT NULL AND TRIM({qc}) <> '' AND REGEXP_MATCHES(TRIM({qc}), '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}$')) AS n_date,
            COUNT(*) FILTER (WHERE {qc} IS NOT NULL AND TRIM({qc}) <> '' AND (TRY_CAST({qc} AS TIMESTAMPTZ) IS NOT NULL OR TRY_CAST({qc} AS TIMESTAMP) IS NOT NULL)) AS n_ts
        FROM {tbl}
        """
    ).fetchone()
    non_empty, n_int, n_dbl, n_bool, n_date, n_ts = stats
    if non_empty == 0:
        return "EMPTY"
    if n_bool == non_empty and col in {"is_test", "night_enabled"}:
        return "BOOLEAN"
    if n_int == non_empty:
        return "INTEGER"
    if n_dbl == non_empty:
        return "DOUBLE"
    if n_date == non_empty:
        return "DATE"
    if n_ts == non_empty:
        return "TIMESTAMP_MIXED"
    return "VARCHAR"


def profile_all_columns(
    con: duckdb.DuckDBPyConnection,
    table_names: list[str],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build column_profiles and missing_values DataFrames across all tables."""
    col_rows: list[dict[str, Any]] = []
    miss_rows: list[dict[str, Any]] = []

    for table in table_names:
        tbl = f"raw_{table}"
        total_rows = int(con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
        cols = [r[0] for r in con.execute(f"DESCRIBE {tbl}").fetchall()]
        cand_key = CANDIDATE_KEYS.get(table, [])
        key_expr = ", ".join(_q(k) for k in cand_key) if cand_key else None
        dup_key_excess = 0
        if key_expr:
            dup_key_excess = int(
                con.execute(
                    f"""
                    SELECT COALESCE(SUM(cnt - 1), 0)
                    FROM (SELECT {key_expr}, COUNT(*) AS cnt FROM {tbl} GROUP BY {key_expr} HAVING COUNT(*) > 1)
                    """
                ).fetchone()[0]
            )

        for col in cols:
            qc = _q(col)
            null_cnt, blank_cnt, distinct_cnt = con.execute(
                f"""
                SELECT
                    COUNT(*) FILTER (WHERE {qc} IS NULL) AS null_cnt,
                    COUNT(*) FILTER (WHERE {qc} IS NOT NULL AND TRIM({qc}) = '') AS blank_cnt,
                    COUNT(DISTINCT NULLIF(TRIM({qc}), '')) AS distinct_cnt
                FROM {tbl}
                """
            ).fetchone()
            inferred = infer_column_type(con, table, col)
            expected = EXPECTED_TYPES.get(table, {}).get(col, "UNKNOWN")
            missing_total = int(null_cnt) + int(blank_cnt)
            missing_pct = round(100.0 * missing_total / total_rows, 4) if total_rows else 0.0

            rec: dict[str, Any] = {
                "table_name": table,
                "column_name": col,
                "row_count": total_rows,
                "col_count": len(cols),
                "expected_type": expected,
                "inferred_type": inferred,
                "is_candidate_pk": col in cand_key,
                "table_pk_excess_duplicates": dup_key_excess if col in cand_key else None,
                "null_count": int(null_cnt),
                "blank_string_count": int(blank_cnt),
                "missing_total": missing_total,
                "missing_pct": missing_pct,
                "distinct_non_empty": int(distinct_cnt),
                "invalid_numeric_count": None,
                "parse_failure_count": None,
                "num_min": None,
                "num_p01": None,
                "num_p25": None,
                "num_median": None,
                "num_mean": None,
                "num_p75": None,
                "num_p95": None,
                "num_p99": None,
                "num_max": None,
                "date_min": None,
                "date_max": None,
            }

            if col in NUMERIC_COLUMNS.get(table, set()):
                num_stats = con.execute(
                    f"""
                    SELECT
                        COUNT(*) FILTER (WHERE NULLIF(TRIM({qc}), '') IS NOT NULL AND TRY_CAST({qc} AS DOUBLE) IS NULL) AS invalid_num,
                        MIN(TRY_CAST({qc} AS DOUBLE)),
                        QUANTILE_CONT(TRY_CAST({qc} AS DOUBLE), 0.01),
                        QUANTILE_CONT(TRY_CAST({qc} AS DOUBLE), 0.25),
                        QUANTILE_CONT(TRY_CAST({qc} AS DOUBLE), 0.50),
                        AVG(TRY_CAST({qc} AS DOUBLE)),
                        QUANTILE_CONT(TRY_CAST({qc} AS DOUBLE), 0.75),
                        QUANTILE_CONT(TRY_CAST({qc} AS DOUBLE), 0.95),
                        QUANTILE_CONT(TRY_CAST({qc} AS DOUBLE), 0.99),
                        MAX(TRY_CAST({qc} AS DOUBLE))
                    FROM {tbl}
                    """
                ).fetchone()
                (
                    rec["invalid_numeric_count"],
                    rec["num_min"],
                    rec["num_p01"],
                    rec["num_p25"],
                    rec["num_median"],
                    rec["num_mean"],
                    rec["num_p75"],
                    rec["num_p95"],
                    rec["num_p99"],
                    rec["num_max"],
                ) = [
                    int(num_stats[0]),
                    *[round(float(x), 4) if x is not None else None for x in num_stats[1:]],
                ]

            if col in DATE_OR_TS_COLUMNS.get(table, set()):
                dt_stats = con.execute(
                    f"""
                    SELECT
                        COUNT(*) FILTER (WHERE NULLIF(TRIM({qc}), '') IS NOT NULL AND TRY_CAST({qc} AS TIMESTAMPTZ) IS NULL AND TRY_CAST({qc} AS TIMESTAMP) IS NULL AND TRY_CAST({qc} AS DATE) IS NULL) AS parse_fail,
                        MIN(NULLIF(TRIM({qc}), '')),
                        MAX(NULLIF(TRIM({qc}), ''))
                    FROM {tbl}
                    """
                ).fetchone()
                rec["parse_failure_count"] = int(dt_stats[0])
                rec["date_min"] = dt_stats[1]
                rec["date_max"] = dt_stats[2]

            col_rows.append(rec)
            miss_rows.append(
                {
                    "table_name": table,
                    "column_name": col,
                    "row_count": total_rows,
                    "null_count": int(null_cnt),
                    "blank_string_count": int(blank_cnt),
                    "missing_total": missing_total,
                    "missing_pct": missing_pct,
                }
            )

    return pd.DataFrame(col_rows), pd.DataFrame(miss_rows)


def profile_categorical_distributions(con: duckdb.DuckDBPyConnection) -> dict[str, list[dict[str, Any]]]:
    """Capture exact distributions for bounded categorical fields."""
    targets = [
        ("orders", "status"),
        ("orders", "city"),
        ("orders", "source_system"),
        ("orders", "is_test"),
        ("orders", "promo_code"),
        ("customers", "city"),
        ("stores", "city"),
        ("stores", "night_enabled"),
        ("riders", "city"),
        ("experiment_assignment", "experiment_group"),
        ("experiment_assignment", "assigned_at"),
    ]
    out: dict[str, list[dict[str, Any]]] = {}
    for table, col in targets:
        qc = _q(col)
        rows = con.execute(
            f"""
            SELECT
                CASE
                    WHEN {qc} IS NULL THEN '<NULL>'
                    WHEN TRIM({qc}) = '' THEN '<BLANK>'
                    ELSE {qc}
                END AS val,
                COUNT(*) AS row_count
            FROM raw_{table}
            GROUP BY 1
            ORDER BY row_count DESC, val ASC
            LIMIT 50
            """
        ).fetchall()
        total = sum(int(r[1]) for r in rows)
        out[f"{table}.{col}"] = [
            {
                "value": str(r[0]),
                "row_count": int(r[1]),
                "pct": round(100.0 * int(r[1]) / total, 4) if total else 0.0,
            }
            for r in rows
        ]
    return out
