"""Single-command CLI runner for NightOwl Intelligence V7.0 Phase 2 Data Trust Engine."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.cleaning.pipeline import run_phase2_pipeline  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the Phase 2 Data Trust Engine pipeline.")
    parser.add_argument("--memory-limit", default="400MB", help="Bounded DuckDB memory limit (default: 400MB).")
    parser.add_argument("--threads", type=int, default=2, help="DuckDB thread count (default: 2).")
    parser.add_argument(
        "--verify-idempotency",
        action="store_true",
        help="Run pipeline twice and assert identical logical outputs.",
    )
    args = parser.parse_args()

    print(f"Running Phase 2 Data Trust Engine (memory={args.memory_limit}, threads={args.threads})...")
    run1 = run_phase2_pipeline(memory_limit=args.memory_limit, threads=args.threads)
    print(
        f"Run 1 complete in {run1['resources']['runtime_seconds']}s | "
        f"Peak RSS: {run1['resources']['process_rss_peak_mb']} MB | "
        f"Reconciliation: {run1['reconciliation_passed']}"
    )
    print("Row reconciliation:", run1["row_reconciliation"])
    print("Financial reconciliation (INR):", run1["financial_reconciliation_inr"])
    print("M1 Answers:", run1["m1_business_answers"])

    if args.verify_idempotency:
        print("\nVerifying idempotency with Run 2...")
        run2 = run_phase2_pipeline(memory_limit=args.memory_limit, threads=args.threads)
        same_rows = run1["row_reconciliation"] == run2["row_reconciliation"]
        same_fin = run1["financial_reconciliation_inr"] == run2["financial_reconciliation_inr"]
        same_ans = run1["m1_business_answers"] == run2["m1_business_answers"]
        print(
            f"Run 2 complete in {run2['resources']['runtime_seconds']}s | "
            f"same_rows={same_rows} | same_fin={same_fin} | same_ans={same_ans}"
        )
        if not (same_rows and same_fin and same_ans):
            print("IDEMPOTENCY CHECK FAILED!", file=sys.stderr)
            return 1
        print("IDEMPOTENCY CHECK: PASS")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
