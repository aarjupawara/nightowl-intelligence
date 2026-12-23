"""Single-command CLI runner for NightOwl Intelligence V7.0 Phase 3 warehouse build."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.warehouse.build_warehouse import build_warehouse  # noqa: E402


def main() -> int:
    print("Building persistent DuckDB analytical warehouse (bounded 400MB, 2 threads)...")
    summary = build_warehouse(memory_limit="400MB", threads=2)
    out = REPO_ROOT / "outputs" / "warehouse_build_summary.json"
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Warehouse built in {summary['runtime_seconds']}s | Size: {summary['warehouse_size_bytes']:,} bytes | Peak RSS: {summary['peak_rss_mb']} MB")
    print(f"Fixed cost ledger: INR {summary['fixed_cost_ledger_inr']} | Allocated sum: INR {summary['fixed_cost_allocated_sum_inr']} | Diff: {summary['fixed_cost_allocation_diff_inr']}")
    print("Tables:", summary["table_row_counts"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
