"""Phase 0 foundation tests for NightOwl Intelligence V7.0."""

from __future__ import annotations

import hashlib
import importlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import pytest

from src.config_loader import (
    PROJECT_ROOT,
    get_cost_policies_config,
    get_data_sources_config,
    get_metric_definitions_config,
    get_project_config,
)


REQUIRED_DIRS = [
    "config",
    "data/raw",
    "data/processed",
    "data/quarantine",
    "data/sample",
    "src/ingestion",
    "src/cleaning",
    "src/validation",
    "src/warehouse",
    "src/metrics",
    "src/analytics",
    "src/forecasting",
    "src/decision_engine",
    "sql/staging",
    "sql/facts",
    "sql/dimensions",
    "sql/marts",
    "sql/business_questions",
    "ai/knowledge_base",
    "ai/evaluation",
    "dashboard/pages",
    "dashboard/components",
    "dashboard/assets",
    "dashboard/styles",
    "notebooks",
    "tests",
    "outputs",
    "docs",
    "scripts",
    ".github/workflows",
]

REQUIRED_IMPORTS = [
    "pandas",
    "numpy",
    "duckdb",
    "pyarrow",
    "scipy",
    "statsmodels",
    "streamlit",
    "plotly",
    "pytest",
    "yaml",
    "pydantic",
    "rank_bm25",
    "reportlab",
]


def test_required_directories_exist() -> None:
    missing = [d for d in REQUIRED_DIRS if not (PROJECT_ROOT / d).is_dir()]
    assert not missing, f"Missing required directories: {missing}"


def test_required_dependencies_importable() -> None:
    missing = []
    for mod in REQUIRED_IMPORTS:
        try:
            importlib.import_module(mod)
        except ImportError as exc:
            missing.append(f"{mod}: {exc}")
    assert not missing, f"Failed to import required dependencies: {missing}"


def test_project_config_loads_and_matches_official_definitions() -> None:
    cfg = get_project_config()
    assert cfg["project"]["name"] == "NightOwl Intelligence"
    assert cfg["project"]["version"] == "7.0.0"
    assert cfg["time"]["timezone"] == "Asia/Kolkata"
    assert cfg["time"]["night_hour_start_inclusive"] == 0
    assert cfg["time"]["night_hour_end_exclusive"] == 4
    assert cfg["time"]["launch_date_ist"] == "2026-09-28"
    assert cfg["entities"]["experiment_groups"] == ["free_delivery", "control"]


def test_timezone_and_launch_timestamp_valid() -> None:
    cfg = get_project_config()
    tz = ZoneInfo(cfg["time"]["timezone"])
    launch_dt = datetime.fromisoformat(cfg["time"]["launch_timestamp_ist"])
    assert launch_dt.utcoffset() == tz.utcoffset(launch_dt)
    assert launch_dt.year == 2026 and launch_dt.month == 9 and launch_dt.day == 28
    assert launch_dt.hour == 0 and launch_dt.minute == 0


def test_cost_and_metric_configs_load() -> None:
    sources = get_data_sources_config()
    costs = get_cost_policies_config()
    metrics = get_metric_definitions_config()
    assert sources["dataset"]["version"] == "v1.1"
    assert costs["parameters"]["gross_margin_on_goods"] == 0.22
    assert costs["parameters"]["packaging_cost_per_order"] == 7.0
    assert costs["parameters"]["night_store_cost_per_store_per_night_inr"] == 2300.0
    assert metrics["global_policies"]["timezone"] == "Asia/Kolkata"
    assert "DELIVERED" in metrics["global_policies"]["official_population"]


def test_duckdb_in_memory_query() -> None:
    con = duckdb.connect(":memory:")
    try:
        result = con.execute("SELECT 42 AS answer, 'NightOwl' AS app").fetchone()
        assert result == (42, "NightOwl")
    finally:
        con.close()


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


@pytest.mark.dataset
def test_local_dataset_manifest_and_source_hashes() -> None:
    raw_dir = PROJECT_ROOT / "data" / "raw"
    manifest_path = raw_dir / "download_manifest.json"
    if not manifest_path.exists():
        pytest.skip("Local raw dataset manifest not present in this environment.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    archive_path = raw_dir / manifest["archive_name"]
    assert archive_path.exists(), f"Archive missing: {archive_path}"
    assert _sha256(archive_path) == manifest["archive_sha256"]

    sources_cfg = get_data_sources_config()["files"]
    for key, spec in sources_cfg.items():
        fpath = PROJECT_ROOT / spec["path"]
        assert fpath.exists(), f"Expected source file missing for {key}: {fpath}"
        assert _sha256(fpath) == spec["sha256"], f"Checksum mismatch for {key}"
