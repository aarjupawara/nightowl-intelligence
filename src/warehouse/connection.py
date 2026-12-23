"""Bounded DuckDB warehouse connection manager for NightOwl Intelligence V7.0."""

from __future__ import annotations

from pathlib import Path

import duckdb

from src.config_loader import PROJECT_ROOT

WAREHOUSE_PATH = PROJECT_ROOT / "data" / "processed" / "nightowl.duckdb"
SPILL_DIR = PROJECT_ROOT / "data" / "processed" / "_tmp_warehouse_spill"


def connect_warehouse(
    db_path: Path = WAREHOUSE_PATH,
    read_only: bool = True,
    memory_limit: str = "400MB",
    threads: int = 2,
) -> duckdb.DuckDBPyConnection:
    """Open a bounded DuckDB connection to the analytical warehouse."""
    if read_only and not db_path.exists():
        raise FileNotFoundError(f"DuckDB warehouse not found at {db_path}. Run scripts/run_phase3_warehouse.py first.")
    SPILL_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path), read_only=read_only)
    con.execute(f"SET memory_limit = '{memory_limit}'")
    con.execute(f"SET threads = {int(threads)}")
    spill_posix = SPILL_DIR.resolve().as_posix().replace("'", "''")
    con.execute(f"SET temp_directory = '{spill_posix}'")
    con.execute("SET preserve_insertion_order = false")
    return con
