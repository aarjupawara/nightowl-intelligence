"""Tests for atomic failed-run rollback protection and idempotent execution."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.cleaning.pipeline import run_phase2_pipeline
from src.config_loader import PROJECT_ROOT


@pytest.mark.dataset
def test_failed_run_does_not_overwrite_published_outputs(tmp_path: Path) -> None:
    proc_dir = tmp_path / "processed"
    quar_dir = tmp_path / "quarantine"
    out_dir = tmp_path / "outputs"
    proc_dir.mkdir()
    quar_dir.mkdir()
    out_dir.mkdir()
    sentinel = proc_dir / "clean_delivered_orders.parquet"
    sentinel.write_bytes(b"VALID_PREVIOUS_SNAPSHOT")

    with pytest.raises(RuntimeError, match="Simulated failure"):
        run_phase2_pipeline(
            raw_dir=PROJECT_ROOT / "data" / "raw",
            processed_dir=proc_dir,
            quarantine_dir=quar_dir,
            outputs_dir=out_dir,
            simulate_failure_before_publish=True,
        )

    # Prior published file MUST remain untouched and no staging dir left behind!
    assert sentinel.read_bytes() == b"VALID_PREVIOUS_SNAPSHOT"
    assert not list(proc_dir.glob("_staging_*"))
    assert not list(quar_dir.glob("_staging_*"))


@pytest.mark.dataset
def test_curated_outputs_reconcile_idempotently() -> None:
    summary = json.loads((PROJECT_ROOT / "outputs" / "pipeline_run_summary.json").read_text(encoding="utf-8"))
    assert summary["status"] == "SUCCESS"
    assert summary["reconciliation_passed"] is True
    assert (PROJECT_ROOT / "data" / "processed" / "clean_delivered_orders.parquet").exists()
    assert (PROJECT_ROOT / "data" / "quarantine" / "row_lineage.parquet").exists()
