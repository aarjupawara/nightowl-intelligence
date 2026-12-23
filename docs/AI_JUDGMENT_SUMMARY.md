# M7 AI Judgment & Verification Summary (Judge Walkthrough Pack)

NightOwl Intelligence maintains a genuine, chronological log of **20 real AI-assisted judgments, catches, and fixes** (`AJ-001`–`AJ-020` in [AI_JUDGMENT.md](AI_JUDGMENT.md)). No mistakes were fabricated. Below are the **7 strongest competition examples**:

| ID | Category | Original AI Proposal / Issue | Independent Verification | Real Correction & Impact |
|---|---|---|---|---|
| **AJ-006** | CI / Engineering | `pip freeze` pinned Windows-only `pywinpty==3.1.2` in `requirements.txt`. | Checked live GitHub Actions Ubuntu build log (`dfab09c`). | Split cross-platform `requirements.txt`, `requirements-dev.txt`, and `requirements-lock-win.txt` → 5 consecutive green CI runs. |
| **AJ-007** | Forensic Data | Initial refund join matched exact `order_id` (`0 / 10,128` linked). | Inspected ID format masks by status in raw data. | Discovered terminal `-R` suffix; strict regex strip linked `10,005 / 10,005` (100%) deduped refunds (`0` over-refunds). |
| **AJ-008** | Boundary Audit | Initial store-night grid used `MAX(ist_date)` across all rows (`2026-11-23`), inflating ledger to 912 nights. | Audited all `36` rows on `2026-11-23`. | Proved all 36 were trailing `REFUNDED` events (`0` delivered); true ledger = `896` store-nights (`INR 2,060,800`). |
| **AJ-013** | Independent Math | Verified SQL `Q01`–`Q12` warehouse answers. | Separate Pandas/NumPy script reading curated Parquet directly + raw regex scan for `Q11`. | `12/12` PASS with `abs_diff = 0.0` on every official answer; fixed-cost allocation diff = `0.00`. |
| **AJ-014** | Analytical Guardrail | Night on-time % (`80.31%`) looked higher than Day (`66.58%`). | Checked `promised_minutes` & absolute thresholds (`≤10m/≤15m/≤20m`). | Caught 15m vs 10m promise confounder: Day is faster at *every* absolute threshold (median `9m` vs `13m`). |
| **AJ-017** | Statistical Nuance | Nominal 95% bootstrap CI `[-13.87, -1.20]` disagreed with Holm `p = 0.0814` on total contribution. | Recomputed raw Welch `p = 0.0204` vs 5-outcome Holm family correction. | Reported raw & adjusted results transparently without cherry-picking significance. |
| **AJ-019** | AI Safety & Eval | Initial Ask NightOwl crashed on `-₹15` discount and missed `"described as profitable"` + plural `"phone numbers"` + `fact_\w*` SQL regex. | Ran 49-case benchmark & `pytest` adversarial suite. | Added `ValueError` handler in `query_executor.py` and tightened regexes in `security.py` → `49/49` eval & `15/15` security tests PASS. |
