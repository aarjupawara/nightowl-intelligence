"""Single-command CLI runner for NightOwl Intelligence V7.0 Phase 1 profiling."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.ingestion.profile_data import run_phase1_profiling  # noqa: E402


def main() -> int:
    print("Starting Phase 1 forensic profiling (DuckDB bounded: 512MB, 2 threads)...")
    summary = run_phase1_profiling(memory_limit="512MB", threads=2)
    res = summary["resources"]
    print(f"Completed in {res['runtime_seconds']}s | Peak RSS: {res['process_rss_peak_mb']} MB")
    print(f"System RAM avail: {res['system_available_ram_start_gb']} GB -> {res['system_available_ram_end_gb']} GB")
    print("Row counts:", summary["row_counts"])
    print("Q11 UTC candidates:", summary["timestamp_q11_candidates"])
    print("Timestamp shifts:", summary["timestamp_shifts"])
    print("Store-night meta (provisional):", summary["store_night_meta"])
    print("SRM diagnostic:", summary["experiment_assignment_meta"]["srm_diagnostic"])
    print(f"Generated {len(summary['charts_generated'])} charts in outputs/profiling/charts/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
