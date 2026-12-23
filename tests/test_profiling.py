"""Phase 1 profiling tests: synthetic edge cases (CI-safe) + real dataset checks."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import pandas as pd
import pytest

from src.validation.profile_anomalies import (
    PROPOSED_CITY_MAP,
    build_normalized_orders_temp_table,
    run_city_diagnostics,
    run_duplicate_diagnostics,
    run_refund_diagnostics,
    run_timestamp_diagnostics,
)
from src.validation.schema_checks import REPO_ROOT, infer_column_type, sha256_file

IST = ZoneInfo("Asia/Kolkata")
PROF_DIR = REPO_ROOT / "outputs" / "profiling"


def _make_synthetic_con() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(":memory:")
    con.execute(
        """
        CREATE TEMP TABLE raw_orders (
            order_id VARCHAR, customer_id VARCHAR, store_id VARCHAR, rider_id VARCHAR,
            city VARCHAR, created_at VARCHAR, source_system VARCHAR, status VARCHAR,
            gmv VARCHAR, discount VARCHAR, delivery_fee VARCHAR, promo_code VARCHAR,
            promised_minutes VARCHAR, delivered_minutes VARCHAR, is_test VARCHAR
        );
        INSERT INTO raw_orders VALUES
        ('O000001', 'C1', 'S1', 'R1', 'Bombay', '2026-09-27T18:30:00Z', 'legacy_pos', 'DELIVERED', '500.50', '0', '25', '', '10', '8', 'False'),
        ('O000001', 'C1', 'S1', 'R1', 'Mumbai', '2026-09-28 00:00:00', 'app', 'DELIVERED', '500.50', '0', '25', '', '10', '8', 'False'),
        ('O000001-R', 'C1', 'S1', 'R1', 'mumbai', '2026-09-28 02:15:00', 'app', 'REFUNDED', '-100.00', '0', '0', '', '10', '', 'False'),
        ('O000002', 'C2', 'S2', 'R2', 'Bangalore', '2026-09-28 03:59:59', 'app', 'DELIVERED', '300.00', '50', '0', 'SAVE15', '15', '12', 'False'),
        ('O000003', 'C2', 'S2', 'R2', 'BLR', '2026-09-27T22:30:00Z', 'legacy_pos', 'DELIVERED', '200.00', '0', '15', '', '10', '10', 'False');

        CREATE TEMP TABLE raw_customers AS SELECT * FROM (VALUES ('C1','Mumbai','2026-01-01'),('C2','Bengaluru','2026-02-01')) t(customer_id, city, signup_date);
        CREATE TEMP TABLE raw_stores AS SELECT * FROM (VALUES ('S1','Mumbai','True'),('S2','Bengaluru','True')) t(store_id, city, night_enabled);
        CREATE TEMP TABLE raw_riders AS SELECT * FROM (VALUES ('R1','Mumbai'),('R2','Bengaluru')) t(rider_id, city);
        CREATE TEMP TABLE raw_experiment_assignment AS SELECT * FROM (VALUES ('C1','control','2026-09-28'),('C2','free_delivery','2026-09-28')) t(customer_id, experiment_group, assigned_at);
        """
    )
    return con


def test_synthetic_utc_and_launch_boundaries() -> None:
    con = _make_synthetic_con()
    try:
        build_normalized_orders_temp_table(con)
        ts_diag = run_timestamp_diagnostics(con)
        assert ts_diag["q11_candidates"]["explicit_utc_marker_rows"] == 2
        assert ts_diag["raw_vs_normalized_shifts"]["flipped_pre_to_post_launch"] == 2
        assert ts_diag["raw_vs_normalized_shifts"]["flipped_night_to_day"] == 0
        assert ts_diag["raw_vs_normalized_shifts"]["flipped_day_to_night"] == 1
        # Verify boundary logic on 2026-09-27T18:30:00Z -> 2026-09-28 00:00:00 IST
        row = con.execute(
            "SELECT ist_ts, is_night_ist, is_post_launch_ist FROM norm_orders WHERE order_id='O000001' AND source_system='legacy_pos'"
        ).fetchone()
        assert row == (datetime(2026, 9, 28, 0, 0, 0), True, True)
    finally:
        con.close()


def test_synthetic_duplicate_groups_vs_excess_and_refund_separation() -> None:
    con = _make_synthetic_con()
    try:
        build_normalized_orders_temp_table(con)
        dup_df = run_duplicate_diagnostics(con)
        biz = dup_df[dup_df["pattern_id"] == "SEMANTIC_DUP_BIZ_COLS_ONLY"].iloc[0]
        assert biz["duplicate_groups"] == 1
        assert biz["excess_duplicate_rows"] == 1
        # Refund must link via -R stripping, NOT exact match
        ref = run_refund_diagnostics(con)
        assert ref["order_id_linkage_discovery"]["exact_order_id_matches_to_delivered"] == 0
        assert ref["order_id_linkage_discovery"]["normalized_base_order_id_matches_to_delivered"] == 1
        assert ref["parent_linkage"]["single_row_partial_refund"] == 1
    finally:
        con.close()


def test_synthetic_city_mapping_deterministic() -> None:
    assert PROPOSED_CITY_MAP["bombay"] == "Mumbai"
    assert PROPOSED_CITY_MAP["blr"] == "Bengaluru"
    assert PROPOSED_CITY_MAP["gurgaon"] == "Gurugram"
    assert PROPOSED_CITY_MAP["hyd"] == "Hyderabad"
    con = _make_synthetic_con()
    try:
        build_normalized_orders_temp_table(con)
        city_df = run_city_diagnostics(con)
        xtab = city_df[city_df["source_table"] == "xtable_orders_vs_stores"].iloc[0]
        assert xtab["row_count"] == 0
    finally:
        con.close()


def test_strict_type_inference_distinguishes_double_and_timestamp() -> None:
    con = _make_synthetic_con()
    try:
        assert infer_column_type(con, "orders", "gmv") == "DOUBLE"
        assert infer_column_type(con, "orders", "created_at") == "TIMESTAMP_MIXED"
        assert infer_column_type(con, "orders", "is_test") == "BOOLEAN"
        assert infer_column_type(con, "customers", "signup_date") == "DATE"
    finally:
        con.close()


def test_phase1_profiling_artifacts_exist_and_contain_no_pii() -> None:
    expected = [
        "source_inventory.csv",
        "column_profiles.csv",
        "missing_values.csv",
        "status_distribution.csv",
        "timestamp_diagnostics.json",
        "duplicate_summary.csv",
        "city_variants.csv",
        "refund_diagnostics.json",
        "financial_anomalies.csv",
        "foreign_key_checks.csv",
        "store_night_diagnostics.csv",
        "experiment_assignment_summary.csv",
        "issue_overlap_summary.csv",
        "profile_summary.json",
    ]
    for name in expected:
        path = PROF_DIR / name
        assert path.exists(), f"Missing profiling output: {path}"
        if path.suffix == ".csv":
            df = pd.read_csv(path)
            assert "customer_id" not in df.columns
            assert "order_id" not in df.columns


def test_phase1_verified_summary_invariants() -> None:
    summary = json.loads((PROF_DIR / "profile_summary.json").read_text(encoding="utf-8"))
    assert summary["row_counts"]["orders"] == 340249
    assert summary["row_counts"]["customers"] == 42000
    assert summary["row_counts"]["stores"] == 28
    assert summary["row_counts"]["riders"] == 240
    assert summary["row_counts"]["experiment_assignment"] == 42000
    assert summary["row_counts"]["cost_rider_by_hour"] == 24
    assert summary["timestamp_q11_candidates"]["explicit_utc_marker_rows"] == 102224
    assert summary["refund_linkage"]["linked_to_delivered"] == 10128
    assert summary["refund_linkage"]["orphan_no_delivered_parent"] == 0
    assert summary["store_night_meta"]["post_launch_delivered_nights_count"] == 56
    assert summary["experiment_assignment_meta"]["srm_diagnostic"]["srm_flag_p_lt_0_01"] is False

    # Verify strict type inference succeeded in column_profiles.csv
    cols = pd.read_csv(PROF_DIR / "column_profiles.csv")
    gmv_type = cols[(cols["table_name"] == "orders") & (cols["column_name"] == "gmv")]["inferred_type"].iloc[0]
    ts_type = cols[(cols["table_name"] == "orders") & (cols["column_name"] == "created_at")]["inferred_type"].iloc[0]
    assert gmv_type == "DOUBLE"
    assert ts_type == "TIMESTAMP_MIXED"


@pytest.mark.dataset
def test_raw_source_files_unchanged_after_profiling() -> None:
    inv = pd.read_csv(PROF_DIR / "source_inventory.csv")
    raw_dir = REPO_ROOT / "data" / "raw"
    for _, row in inv.iterrows():
        fpath = raw_dir / row["file_name"]
        assert fpath.exists(), f"Missing raw file: {fpath}"
        assert sha256_file(fpath) == row["sha256"], f"Raw file modified: {row['file_name']}"
