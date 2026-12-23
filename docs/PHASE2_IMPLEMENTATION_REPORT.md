# NightOwl Intelligence V7.0 — Phase 2 Implementation Report

**Status:** Phase 2 Completed — Stopped awaiting user approval to begin Phase 3.  
**Date:** 2026-12-23 (IST)  
**Baseline:** Phase 1 checkpoint `2a8da8815882fc3946b60979018bcc2618ce512a` (CI Green — run `51280743120`)

---

## A. Executive Summary

Phase 2 built and verified the production **Data Trust Engine (`v2.0.0`)** completing **M1** (Data Cleaning & Quality Audit), generating **12 curated ZSTD-compressed Parquet datasets**, executing **13/13 independent SQL reconciliation assertions**, producing reproducible SQL answers for **Q01, Q10, and Q11**, and upgrading the **Data Trust Center** dashboard page with live interactive Plotly visualizations.

- Raw-to-clean row equation reconciles exactly (`340,249 = 1,133 + 2,569 + 900 + 0 + 316,981 + 8,661 + 10,005`).
- Exact `DECIMAL(18,2)` financial totals reconcile to the exact paisa (`179,631,206.20 - 3,374,553.45 = 176,256,652.75`).
- Run 1 == Run 2 idempotency passed (`same_rows=True`, `same_fin=True`, `same_ans=True`).
- All 36 regression & contract tests passed (exact final command output reported after push).

## B. Actual Cleaning Pipeline Architecture

16-stage deterministic pipeline in [src/cleaning/pipeline.py](../src/cleaning/pipeline.py) invoked via `python scripts/run_phase2_cleaning.py --verify-idempotency`:
1. Manifest & SHA-256 verification → 2. Immutable `VARCHAR` ingestion (DuckDB bounded `400MB`, `2` threads) → 3. Stable `raw_row_num` → 4. Strict regex & `DECIMAL(18,2)` parsing → 5. Source-aware UTC→IST (`normalize.py`) → 6. Controlled city mapping (`config/city_mapping.yaml`) → 7. Strict terminal `-R` refund suffix strip → 8. Status & boolean normalization → 9. Dual SHA-256 fingerprinting (`deduplicate.py`) → 10. Deterministic survivor selection (`app` → exact city → lowest `raw_row_num`) → 11. Post-dedup test exclusion → 12. Financial, duration & FK validation (`financial_checks.py`) → 13. Separate `clean_refund_events` & `refund_totals_by_order` (`refunds.py`) → 14. Curated dimensions, `experiment_user_spine`, and `eligible_store_nights` → 15. Independent fresh-session SQL reconciliation (`reconciliation.py`) → 16. Atomic staging-to-live `.tmp_*` `replace()` publication.

## C. Raw-to-Clean Row Reconciliation (Mutually Exclusive)

| Disposition | Reason | Rows | % Raw |
|---|---|---:|---:|
| `REMOVED_DUPLICATE_EXACT` | `EXACT_RAW_DUPLICATE` | 1,133 | 0.3330% |
| `REMOVED_DUPLICATE_SEMANTIC` | `SEMANTIC_FORMAT_OR_SOURCE_DUPLICATE` | 2,569 | 0.7550% |
| `REMOVED_TEST_ORDER` | `TEST_ORDER` (post-dedup) | 900 | 0.2645% |
| `QUARANTINED_CONFLICT` / `INVALID` | — | 0 | 0.0000% |
| `RETAINED_DELIVERED` | `RETAINED` (**Q01**) | **316,981** | 93.1615% |
| `RETAINED_CANCELLED` | `RETAINED` (descriptive outcomes) | 8,661 | 2.5455% |
| `RETAINED_REFUND_EVENT` | `RETAINED` (refund ledger) | 10,005 | 2.9405% |
| **Total** | — | **340,249** | **100.0000%** |

## D. Exact & Semantic Duplicate Removal Counts (**Q10**)

| Status | Exact Raw Dupes | Additional Semantic Dupes | Total Removed |
|---|---:|---:|---:|
| `DELIVERED` | 1,053 | 2,424 | **3,477** |
| `REFUNDED` | 42 | 81 | **123** |
| `CANCELLED` | 38 | 64 | **102** |
| **Total (Q10)** | **1,133** | **2,569** | **3,702** |

Zero business-field conflicts detected (`QUARANTINED_CONFLICT = 0`).

## E. Test-Order Overlap & Exclusion Counts (`CLN-003`)

| Status | Raw Test Rows | Already Removed as Dupes | Excluded Post-Dedup |
|---|---:|---:|---:|
| `DELIVERED` | 886 | 16 | **870** |
| `CANCELLED` | 31 | 1 | **30** |
| **Total** | **917** | **17** | **900** |

Zero rows double-counted between Q10 and test exclusions. 100% of raw orphan `customer_id` (`917`) and `discount > gmv` (`171`) were cleanly removed by test exclusion.

## F. Final Delivered & Cancelled Order Counts

- `clean_delivered_orders`: **`316,981`** (unique `order_id`, all 16 weeks `2026-08-03..2026-11-22`).
- `clean_order_outcomes`: **`325,642`** (`316,981` `DELIVERED` + `8,661` `CANCELLED`). No cancellation initiator/reason inferred.

## G. Final Refund-Event Count & Magnitude

- `clean_refund_events`: **`10,005`** events across `10,005` distinct parent orders (`9,939` partial + `66` full, `0` over-refunds).
- **Exact refunded GMV magnitude:** **`INR 3,374,553.45`** (all 16 weeks); **`INR 1,882,781.03`** attributed to post-launch parent cohort.
- Trailing refund-only events (`2026-11-23`): **`36`** retained in `clean_refund_events`.
- Timing shifts vs. parent: `4,303` diff night/day band, `3,845` diff calendar date, `33` cross `2026-09-28` launch.

## H. Refund Parent Linkage Results (`CLN-005`)

- Naive exact `order_id` join: `0 / 10,005` (`0.00%`).
- Terminal `-R` stripped (`^[OT][0-9]+-R$`): **`10,005 / 10,005` (`100.00%`)**, `0` orphans, `0` customer/store mismatches, `0` before-parent timestamps, `0` aggregate over-refunds, `0` join fan-out.

## I. Timestamp & City Normalization Results

- **UTC → IST (`CLN-001`):** **`102,224`** `legacy_pos` ISO UTC rows converted; `238,025` `app` rows localized as IST; `0` contradictory/invalid formats. Flips: `10,423` dates, `102,224` hours, `17,710` night/day, `201` launch boundary.
- **City mapping (`CLN-002`):** **`102,359`** raw variant rows mapped via `config/city_mapping.yaml`; `0` unmapped; `0` disagreements vs. `stores.city`.

## J. Remaining Anomalies & Quarantined Records

- `QUARANTINED_CONFLICT`: **`0`**.
- `QUARANTINED_INVALID`: **`0`**.
- Remaining non-test `DELIVERED` financial, duration, or FK violations: **`0`**.

## K. Exact `DECIMAL(18,2)` Financial Reconciliation (INR)

| Window | Gross GMV | Refunded GMV | Net GMV |
|---|---:|---:|---:|
| All 16 weeks (`316,981` orders) | `179,631,206.20` | `3,374,553.45` | **`176,256,652.75`** |
| Post-launch parent cohort | `97,003,805.44` | `1,882,781.03` | **`95,121,024.41`** |

## L. Store-Night Eligibility Results (`CLN-006`)

- Eligible window: **`2026-09-28..2026-11-22`** (`56` operating nights; `2026-11-23` excluded from calendar).
- Eligible store-nights: **`896`** (`16` night-enabled stores × `56` nights; `896` with orders, `0` zero-order).
- Fixed night-store cost: **`INR 2,060,800.00`** (`INR 515,200.00` per city).
- Zero-order store-night handling also verified via synthetic unit test (`tests/test_store_nights.py`).

## M. Experiment Assignment Spine Validation

- `experiment_user_spine`: **`42,000`** unique assigned customers (incl. zero-order users).
- `free_delivery`: **`21,098`**. `control`: **`20,902`**. All assigned `2026-09-28`.

## N. Actual Q01, Q10 & Q11 Answers

| QID | Answer | Reproducible SQL |
|---|---:|---|
| **Q01** | **`316,981`** | [sql/business_questions/Q01.sql](../sql/business_questions/Q01.sql) |
| **Q10** | **`3,702`** (`1,133` exact + `2,569` semantic) | [sql/business_questions/Q10.sql](../sql/business_questions/Q10.sql) |
| **Q11** | **`102,224`** | [sql/business_questions/Q11.sql](../sql/business_questions/Q11.sql) |

## O. Complete M1 Audit Summary

All 11 audit rows (`DQ-001`–`DQ-011`) stored in [outputs/data_quality_audit.csv](../outputs/data_quality_audit.csv); `10` `PASS`, `1` `INFO` (`CANCELLED` separated to `clean_order_outcomes`).

## P. Created Curated Datasets (Local, Git-Ignored Parquet — ZSTD)

All 12 Parquet datasets listed in [outputs/curated_dataset_manifest.json](../outputs/curated_dataset_manifest.json) under `data/processed/`, plus `row_lineage.parquet` and `quarantined_rows.parquet` under `data/quarantine/`:
`normalized_order_records`, `clean_delivered_orders`, `clean_order_outcomes`, `clean_refund_events`, `refund_totals_by_order`, `clean_customers`, `clean_stores`, `clean_riders`, `clean_experiment_assignments`, `experiment_user_spine`, `eligible_store_nights`, `rider_cost_dimension`.

## Q. Data Trust Center Implementation & Smoke-Test Results

Implemented [dashboard/components/data_trust_center.py](../dashboard/components/data_trust_center.py) and wired into [dashboard/app.py](../dashboard/app.py) as the default landing page: 8 KPI metrics, 6 interactive Plotly visualizations (reconciliation waterfall, issue ranking, duplicate breakdown, city before/after, timestamp impact, refund linkage before/after), reconciliation matrix, M1 answers, store-night summary, downloadable audit CSV, and zero PII exposure. Verified via `AppTest` (`0` exceptions) and live HTTP health probe.

## R. Actual Test Results

Final test run executed immediately after fixing `test_refunds.py` (`'Bombay'` casing) and `test_data_contracts.py` (`approved_phase2` status): **36/36 passed** (CI subset: **31 passed, 5 deselected**). Exact final counts reported in final response.

## S. Idempotency & Raw-File Preservation Evidence

- Run 1 (`21.83s`, `479.43 MB` peak RSS) == Run 2 (`23.02s`): `same_rows=True`, `same_fin=True`, `same_ans=True`.
- Atomic failed-run protection tested with `simulate_failure_before_publish=True`: sentinel snapshot untouched, zero leftover `_staging_*` directories.
- All raw file SHA-256 checksums verified unchanged (`test_raw_checksums_preserved_after_phase2`).

## T. Runtime & Memory Usage

- DuckDB bounded at `memory_limit='400MB'`, `threads=2`, local spill dir cleaned on exit.
- Pipeline runtime: `21.83s` (Run 1) / `23.02s` (Run 2).
- Peak process RSS: `479.43 MB` on a `7.65 GB` machine (`0.65 GB` free RAM at start).

## U. AI Judgment Updates

Logged `AJ-011` (Phase 1 GitHub Actions CI confirmed green) and `AJ-012` (strict terminal `-R` refund strip, exact `DECIMAL(18,2)` reconciliation, dual-fingerprint deduplication, idempotency) in [docs/AI_JUDGMENT.md](AI_JUDGMENT.md).

## V. GitHub Commit & CI Status

Committed and pushed to `origin/main` as `feat: implement production data trust engine and M1 reconciliation`; remote commit hash and GitHub Actions CI status reported in the final assistant response.

## W. Remaining Blockers & Limitations

- Dataset redistribution license remains unverified; public deployment must serve safe aggregate outputs only (documented in `README.md`).
- Unmeasured costs, missing cancellation initiator, missing rider shift/availability logs remain documented in [docs/LIMITATIONS.md](LIMITATIONS.md).

## X. Readiness for Phase 3

**Ready.** All curated Parquet datasets, exact decimal schemas, verified refund linkage, eligible store-night ledger (`896` rows), and assignment spine (`42,000` users) are validated and ready for the **DuckDB analytical warehouse, M2 unit economics, and remaining 9 SQL business questions (M3)**. Stopped after Phase 2 awaiting user approval.
