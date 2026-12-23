"""Tests validating Phase 2 outputs, reconciliation, M1 answers, dashboard loading, and privacy."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from dashboard.components.data_trust_center import load_trust_center_bundle
from src.config_loader import PROJECT_ROOT
from src.validation.schema_checks import sha256_file

OUTPUTS_DIR = PROJECT_ROOT / "outputs"


def test_phase2_public_outputs_exist_and_no_pii() -> None:
    expected = [
        "data_quality_audit.csv",
        "row_disposition_summary.csv",
        "cleaning_reconciliation.json",
        "duplicate_removal_summary.csv",
        "refund_reconciliation.json",
        "timestamp_correction_summary.csv",
        "city_correction_summary.csv",
        "test_order_exclusion_summary.csv",
        "store_night_summary.csv",
        "curated_dataset_manifest.json",
        "phase2_business_answers.csv",
        "pipeline_run_summary.json",
    ]
    for name in expected:
        p = OUTPUTS_DIR / name
        assert p.exists(), f"Missing Phase 2 output: {p}"
        if p.suffix == ".csv":
            df = pd.read_csv(p)
            assert "customer_id" not in df.columns
            assert "order_id" not in df.columns
            assert "refund_order_id" not in df.columns
            assert "raw_order_id" not in df.columns


def test_reconciliation_and_m1_answers_invariants() -> None:
    recon = json.loads((OUTPUTS_DIR / "cleaning_reconciliation.json").read_text(encoding="utf-8"))
    assert recon["all_assertions_passed"] is True
    rr = recon["row_reconciliation"]
    assert rr["raw_orders"] == (
        rr["removed_duplicate_exact"]
        + rr["removed_duplicate_semantic"]
        + rr["removed_test_orders_after_dedup"]
        + rr["quarantined_total"]
        + rr["retained_delivered"]
        + rr["retained_cancelled"]
        + rr["retained_refund_events"]
    )
    assert rr["raw_orders"] == 340249
    assert rr["total_duplicates_removed"] == 3702
    assert rr["retained_delivered"] == 316981
    assert rr["retained_refund_events"] == 10005
    assert recon["dimensions_and_ledgers"]["eligible_store_nights"] == 896
    assert recon["dimensions_and_ledgers"]["store_night_fixed_cost_total_inr"] == "2060800.00"
    assert recon["dimensions_and_ledgers"]["experiment_user_spine"] == 42000

    bq = pd.read_csv(OUTPUTS_DIR / "phase2_business_answers.csv").set_index("question_id")["answer_value"].to_dict()
    assert bq["Q01"] == 316981
    assert bq["Q10"] == 3702
    assert bq["Q11"] == 102224


def test_dashboard_data_trust_center_bundle_and_apptest() -> None:
    bundle = load_trust_center_bundle()
    assert bundle is not None
    assert bundle["recon"]["all_assertions_passed"] is True

    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(PROJECT_ROOT / "dashboard" / "app.py")).run(timeout=20)
    at.sidebar.radio[0].set_value("Data Trust Center").run(timeout=20)
    assert len(at.exception) == 0
    assert any("Raw Order Rows" == m.label for m in at.metric)


@pytest.mark.dataset
def test_raw_checksums_preserved_after_phase2() -> None:
    manifest = json.loads((PROJECT_ROOT / "data" / "raw" / "download_manifest.json").read_text(encoding="utf-8"))
    for entry in manifest["extracted_files"]:
        fpath = PROJECT_ROOT / "data" / "raw" / entry["path"]
        assert sha256_file(fpath) == entry["sha256"], f"Raw file mutated: {entry['path']}"
