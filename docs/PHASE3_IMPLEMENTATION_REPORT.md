# NightOwl Intelligence V7.0 — Phase 3 Implementation Report

**Status:** Phase 3 Completed — Stopped awaiting user approval to begin Phase 4.  
**Date:** 2026-12-23 (IST)  
**Baseline:** Phase 2 checkpoint `b4a2dc1e710deb8f5f1ba9e34a6637949f0814cc` (CI Green — run `51283639403`)

---

## A. Executive Summary

Phase 3 built the persistent **DuckDB analytical warehouse (`33.04 MB`, built in `4.14s`, `96.64 MB` peak RSS)**, completed **M2** (unit economics by city, hour, store, promo & break-even) and **M3** (**all 12/12 official business answers independently cross-verified with `0.0` diff**), prepared the **42,000-user / 336,000-user-week experiment spine**, and shipped **4 live interactive dashboard pages** (`Executive Command Center`, `Financial Intelligence`, `Verified Business Answers`, `Data Trust Center`) powered 100% by safe aggregate outputs.

**Core Strategic Finding:** Night delivery is **variable-contribution positive in every city and every single store** (`+INR 1,429,286.57` total, `+INR 48.71/order`), but fixed night-store costs (`INR 2,060,800.00` across `896` store-nights) pull operating contribution to **`-INR 631,513.43` (`-INR 21.52/order`)**. **Gurugram (`-₹265,380`) and Hyderabad (`-₹263,896`, worst per order `-₹52.14`) drive `83.8%` of total losses**, while **`SBEN01` (Bengaluru) is already profitable (`+₹636.62`, `46.21` vs `46` break-even orders/night)**.

## B–D. Warehouse Architecture, Grains & Reconciliation

Built atomically via `python scripts/run_phase3_warehouse.py` → `data/processed/nightowl.duckdb` (git-ignored):
- **9 Dimensions:** `dim_city` (`4`), `dim_customer` (`42,000`), `dim_store` (`28`), `dim_rider` (`240`), `dim_date` (`112`), `dim_hour` (`24`), `dim_experiment_group` (`2`), `dim_promotion` (`3`), `dim_rider_cost` (`24`).
- **4 Facts:** `fact_delivered_orders` (`316,981`, exact `DECIMAL(18,4)` intermediate financials), `fact_order_outcomes` (`325,642`), `fact_refund_events` (`10,005`), `fact_store_night_costs` (`896`, fixed `INR 2,060,800.00`).
- **2 Experiment Spines:** `mart_experiment_user_activity` (`42,000`), `mart_experiment_user_week` (`336,000`).
- **Fixed-cost reconciliation:** Ledger **`INR 2,060,800.00`** == Allocated order sum **`INR 2,060,800.00`** (**`Diff: 0.00`**).
- **16-week GMV reconciliation:** Gross `179,631,206.20` − Refunded `3,374,553.45` = Net `176,256,652.75`.

## E & F. All 12 Official Business Answers & Independent Verification

Every SQL query (`sql/business_questions/Q01.sql`..`Q12.sql`) was independently verified via a separate Pandas/NumPy script reading curated Parquet directly (`outputs/business_answer_verification.csv`): **12/12 `PASS` with `abs_diff = 0.0`!**

See [docs/BUSINESS_ANSWERS.md](BUSINESS_ANSWERS.md) for the complete table.

## G & H. Night vs. Day & City Unit Economics (Post-Launch, Official Formula)

| Segment | Orders | Gross GMV | Net GMV | AOV | Var. Contrib | Fixed Cost | Operating Contrib | Contrib / Ord | Refund % | On-Time % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Day** | 144,383 | ₹83,063,651.18 | ₹81,559,868.43 | ₹575.30 | ₹14,030,313.76 | ₹0.00 | **₹14,030,313.76** | **₹97.17** | 1.81% | 66.58% |
| **Night** | 29,343 | ₹13,940,154.26 | ₹13,561,155.98 | ₹475.08 | ₹1,429,286.57 | ₹2,060,800.00 | **-₹631,513.43** | **-₹21.52** | 2.72% | 80.31% |
| Bengaluru (Night) | 10,070 | ₹4,806,626.25 | ₹4,672,821.09 | ₹477.32 | ₹497,384.28 | ₹515,200.00 | -₹17,815.72 | **-₹1.77** | 2.78% | 80.26% |
| Mumbai (Night) | 8,973 | ₹4,243,680.65 | ₹4,124,152.04 | ₹472.94 | ₹430,778.42 | ₹515,200.00 | -₹84,421.58 | **-₹9.41** | 2.82% | 80.73% |
| Gurugram (Night) | 5,239 | ₹2,469,618.56 | ₹2,402,155.15 | ₹471.39 | ₹249,820.05 | ₹515,200.00 | **-₹265,379.95** | -₹50.65 | 2.73% | 79.92% |
| Hyderabad (Night) | 5,061 | ₹2,420,228.80 | ₹2,362,027.70 | ₹478.21 | ₹251,303.83 | ₹515,200.00 | -₹263,896.17 | **-₹52.14** | 2.40% | 80.08% |

## I–M. Store Break-Even, Promos & Operational Foundations

- **Store break-even (`outputs/store_break_even.csv`):** All `16` night-enabled stores are `ACHIEVABLE_WITH_VOLUME` (`46–51` orders/night break-even). `SBEN01` is profitable (`+₹636.62`, `46.21/night`). Bengaluru stores need only `2.9–3.5` more orders/night; Mumbai needs `5.7–10.9`; Gurugram & Hyderabad need `22.8–27.1`.
- **Promotions (`outputs/promotion_performance.csv`):** `NIGHT15` (`5,317` orders, `₹318,078.94` discount, avg `₹59.82`) cuts variable contribution/order from `₹51.21` (`NO_PROMO`) to `₹37.41`. `SAVE15` (`25,832` day orders, `₹1,693,106.82` discount) drops day variable contribution/order from `₹99.79` to `₹85.18`. Non-causal descriptive association.
- **Operations (`outputs/order_outcome_summary.csv`, `outputs/operational_metrics.csv`):** Night cancellation rate (`3.73%–4.26%`) exceeds day (`2.41%–2.79%`). **Crucial SLA confounder:** Night median duration (`13.0m`) is slower than Day (`9.0m`), yet Night on-time % (`80.31%`) beats Day (`66.58%`) because night promised SLA is `15 min` vs day `10 min`. Observed rider workload tracks distinct `rider_id`s (`60`/city) without claiming capacity/utilization.

## N. Q12 Experiment Result & Spine Validation

- `mart_experiment_user_activity`: `42,000` assigned users (incl. zero-order users). `mart_experiment_user_week`: `336,000` rows (`42,000 × 8` post-launch weeks).
- **`free_delivery`:** `0.746706` night orders/assigned user (`15,754 / 21,098`).
- **`control`:** `0.650129` night orders/assigned user (`13,589 / 20,902`).
- **Relative lift:** **`+14.86%`** (`+14.8550%`). Statistical significance, CIs, and weekly novelty belong to **Phase 4 (M4)**.

## O–R. Dashboard Pages & Metric/Filter Engine

All 4 live pages wired in [dashboard/app.py](../dashboard/app.py):
- `Executive Command Center` ([executive_overview.py](../dashboard/components/executive_overview.py))
- `Financial Intelligence` ([financial_intelligence.py](../dashboard/components/financial_intelligence.py)) — includes interactive refund-adjusted sensitivity slider, waterfall, city×hour heatmap, hourly dual-axis, break-even gap, promo table, CSV downloads
- `Verified Business Answers` ([business_answers.py](../dashboard/components/business_answers.py)) — 12/12 locked answers with expandable SQL & independent verification diff
- `Data Trust Center` ([data_trust_center.py](../dashboard/components/data_trust_center.py))
- Reusable filters ([filters.py](../dashboard/components/filters.py)) and safe parameterized metric engine ([filter_policy.py](../src/metrics/filter_policy.py), [metric_engine.py](../src/metrics/metric_engine.py)).

## S. Public Deployment Readiness

All 4 live pages load only safe aggregate CSV/JSONs (`< 100 KB` total) — **100% Streamlit Community Cloud ready** with zero raw/customer data required. **Blocked pending user connecting GitHub repo in Streamlit Community Cloud** (see [docs/DEPLOYMENT_RUNBOOK.md](DEPLOYMENT_RUNBOOK.md)). No public URL claimed.

## T–W. Tests, Resources, AI Judgment & Checkpoint

- **Warehouse build:** `4.14s`, `33.04 MB`, `96.64 MB` peak RSS.
- **Tests & Streamlit probe:** Exact final counts executed and reported in final assistant response.
- **AI judgment:** Logged `AJ-013` (independent 12/12 `0.0`-diff verification) and `AJ-014` (SLA promised-time confounder) in [docs/AI_JUDGMENT.md](AI_JUDGMENT.md).
- **Phase 2 CI:** Verified green (`51283639403`). Phase 3 committed and pushed to `origin/main`.

## X–Z. Competition Status & Readiness for Phase 4

- **M1 (12 pts):** Completed (Phase 2).
- **M2 (18 pts):** Completed (Phase 3).
- **M3 (20 pts):** Completed — **12/12 PASS, `0.0` diff** (Phase 3).
- **M5 (12 pts):** 4 of 9 enterprise pages LIVE (remaining 5 in Phases 4–5).
- **Ready for Phase 4:** M4 statistical experiment analysis (Welch/bootstrap CIs, p-values, weekly novelty), daytime spillover (Bonus 1), 4-week demand forecast (Bonus 2), Decision Intelligence Studio, and Customer/Ops/Experiment pages. **Stopped after Phase 3 awaiting approval.**
