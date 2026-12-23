# NightOwl Intelligence V7.0 — Phase 1 Implementation Report

**Status:** Phase 1 Completed — Stopped awaiting user approval to begin Phase 2.  
**Date:** 2026-12-23 (IST)  
**Baseline:** Phase 0 checkpoint `dfab09c23f459ae54f59437c3110cf3897988849`

---

## A. Executive Summary

Phase 1 executed a complete forensic investigation of the official **Zippto Night Owl v1.1** dataset using bounded DuckDB SQL (`memory_limit='512MB'`, `threads=2`, local spill dir). No raw files were modified, no production warehouse tables were created, and no final business answers were published.

**Four headline discoveries reshaped our Phase 2 design:**
1. **`REFUNDED` `order_id` uses an `-R` suffix (`O######-R`)** — naive exact join matches **`0 / 10,128`**, while stripping `-R` matches **`10,128 / 10,128` (100.00%)** cleanly to non-test `DELIVERED` orders.
2. **All `36` rows on `2026-11-23` are trailing `REFUNDED` events** — the true 16-week order window is **`2026-08-03..2026-11-22`** (`56` post-launch nights × `16` night-enabled stores = **`896` eligible store-nights** = **`INR 2,060,800.00`**, provisionally all `896/896` active).
3. **100% of orphan `customer_id` (`917`) and `discount > gmv` (`171`) rows are `is_test = True`** — non-test orders have zero orphan FKs and zero financial invalids.
4. **Duplicate emitter scrambles formatting/source (`3,702` pairs vs `1,133` exact raw)** — zero business-field conflicts across duplicate `(order_id, status)` pairs, and the `123` duplicate `REFUNDED` pairs double-count `79` orders past 100% of parent GMV.

Additionally, checking the Phase 0 GitHub Actions run revealed a real CI failure caused by Windows-only `pywinpty==3.1.2` in `requirements.txt`. We preserved the exact Windows lock in `requirements-lock-win.txt`, created cross-platform `requirements.txt` and `requirements-dev.txt`, and updated `.github/workflows/ci.yml`.

## B. Actual Source Inventory & Counts

Verified SHA-256 checksums match `data/raw/download_manifest.json` 100% (`matches_manifest = True` for every extracted file):

| File | Size (bytes) | Data Rows | SHA-256 (prefix) |
|---|---:|---:|---|
| `orders.csv` | 36,922,116 | **340,249** | `edc4f4fe3445...` |
| `customers.csv` | 1,172,579 | **42,000** | `27f8a912c857...` |
| `experiment_assignment.csv` | 1,260,629 | **42,000** | `93f293de82d9...` |
| `riders.csv` | 4,094 | **240** | `08f1467ad0ae...` |
| `stores.csv` | 628 | **28** (`16` night-enabled) | `1cb786716e2d...` |
| `cost_rider_by_hour.csv` | 208 | **24** (hours `0..23`) | `4f8ba6517b8b...` |
| `cost_sheet.json` | 324 | JSON | `fc6edd8559a5...` |
| `questions.md` / `README.md` | 1,811 / 810 | Markdown | `182127572eda...` / `a26302af0458...` |

## C. Schema & Missing-Value Findings

Full per-column stats: [outputs/profiling/column_profiles.csv](../outputs/profiling/column_profiles.csv) and [outputs/profiling/missing_values.csv](../outputs/profiling/missing_values.csv).
- **Zero SQL NULLs and zero parse failures** across all 6 CSV tables (read strictly as `VARCHAR`).
- **Only two columns contain blank strings:**
  - `orders.promo_code`: `280,899` blanks (`82.56%`) — non-promo orders.
  - `orders.delivered_minutes`: `18,921` blanks (`5.56%`) — exactly `10,128` `REFUNDED` + `8,793` `CANCELLED` (`0` blanks on `DELIVERED`).
- **Strict regex type inference** confirms `orders.gmv`, `discount`, `delivery_fee`, `promised_minutes`, `delivered_minutes`, and `rider_cost_per_order` are `DOUBLE`; `orders.created_at` is `TIMESTAMP_MIXED`; `orders.is_test` and `stores.night_enabled` are `BOOLEAN`; `customers.signup_date` and `experiment_assignment.assigned_at` are `DATE`.

## D. Categorical Values & Distributions

- `orders.status`: `DELIVERED` `321,328` (`94.44%`), `REFUNDED` `10,128` (`2.98%`), `CANCELLED` `8,793` (`2.58%`).
- `orders.source_system`: `app` `238,025` (`69.96%`), `legacy_pos` `102,224` (`30.04%`).
- `orders.is_test`: `False` `339,332` (`99.73%`), `True` `917` (`0.27%`).
- `orders.promo_code`: `<BLANK>` `280,899` (`82.56%`), `SAVE15` `53,726` (`15.79%`), `NIGHT15` `5,624` (`1.65%`).
- `orders.city`: `13` distinct values (4 canonical + 9 variants).
- `customers.city`: Bengaluru `14,374`, Mumbai `12,641`, Gurugram `7,527`, Hyderabad `7,458`.
- `stores.night_enabled`: `True` `16` (4/city), `False` `12` (3/city).
- `riders.city`: `60` per city (`240` total).
- `experiment_assignment.experiment_group`: `free_delivery` `21,098` (`50.23%`), `control` `20,902` (`49.77%`).
- `experiment_assignment.assigned_at`: `2026-09-28` (`42,000` / `100%`).

## E. Timestamp Formats, Source Conventions & Raw UTC Count (Q11)

- Exact 1:1 mapping verified — zero exceptions:
  - `app` (`238,025` rows): `NAIVE_SPACE_YMD_HMS` (`2026-08-03 06:00:31` to `2026-11-23 04:33:26` IST).
  - `legacy_pos` (`102,224` rows): `ISO_UTC_Z` (`2026-08-03T00:30:34Z` to `2026-11-22T23:33:47Z` UTC).
- Missing timestamps: `0`. Parse failures: `0`.
- **Q11 UTC-stamped raw rows:** **`102,224`** under every valid criterion (`explicit_utc_marker_rows == iso_utc_z_rows == legacy_pos_rows == 102,224`). Breakdown: `DELIVERED/False`: `96,340`; `REFUNDED/False`: `2,996`; `CANCELLED/False`: `2,634`; `DELIVERED/True`: `244`; `CANCELLED/True`: `10`.
- `customers.signup_date`: strict `YYYY-MM-DD`, `2025-06-30`..`2026-08-03` (`42,000/42,000`).
- `experiment_assignment.assigned_at`: `2026-09-28` (`42,000/42,000`).

## F. Timestamp Normalization Impact

Converting UTC → IST changes:
- Calendar date: **`10,423`** rows (all UTC crossing midnight IST).
- Hour of day: **`102,224`** rows.
- Night/day classification: **`17,710`** rows (`10,206` day→night, `7,504` night→day).
- Pre/post-launch (`2026-09-28 00:00 IST`): **`201`** rows (all `pre → post`).
- Week number: **`1,484`** rows.
- All 7 synthetic boundary assertions (`27 Sep 23:59:59 IST`, `28 Sep 00:00:00`, `28 Sep 03:59:59`, `28 Sep 04:00:00`, `27 Sep 18:30:00Z`, `27 Sep 22:29:59Z`, `27 Sep 22:30:00Z`) passed.

## G. Duplicate Patterns & Proposed Q10 Policy (`CLN-004`, Provisional)

Full breakdown: [outputs/profiling/duplicate_summary.csv](../outputs/profiling/duplicate_summary.csv).
- Exact 15-col raw duplicates: **`1,133`** pairs (`1,053` DELIVERED, `42` REFUNDED, `38` CANCELLED).
- Repeated `(order_id, status)` pairs: **`3,702`** pairs (`3,477` DELIVERED, `123` REFUNDED, `102` CANCELLED); max multiplicity = `2`.
- Non-test `DELIVERED` duplicate pairs: **`3,461`**.
- **Zero business-attribute conflicts** (`SEMANTIC_DUP_BIZ_COLS_ONLY = 3,702`). Differences exist *only* in `city_raw`, `created_at_raw`, and `source_system`.
- **Proposed survivor rule:** Prefer `source_system='app'` (native IST), exact canonical city spelling, then lowest `raw_row_num`.
- **Provisional Q10 scope note:** Exact wording of Q10 (`3,702` total excess vs `3,477` delivered excess vs `3,461` non-test delivered excess vs `1,133` exact raw) will be reconciled explicitly in Phase 2.

## H. City Variants & Canonical Mapping (`CLN-002`)

`102,359` raw `orders` rows (`30.08%`) use `9` non-canonical variants (`Bombay` `15,687`, `mumbai` `15,577`, `'bengaluru '` `11,624`, `Bangalore` `11,578`, `BLR` `11,501`, `Gurgaon` `9,228`, `gurugram` `9,088`, `'hyderabad '` `9,041`, `Hyd` `9,035`). Unmapped rows: `0`. Cross-table disagreements after controlled mapping: **`0`** vs `stores.city` (`340,249/340,249`), **`0`** vs `riders.city` (`340,249/340,249`), **`0`** vs `customers.city` (`339,332/339,332` non-test). All dimension tables use canonical city names exclusively. See [config/city_mapping.yaml](../config/city_mapping.yaml).

## I. Order Statuses & Cancellation Availability (`CLN-007`)

- `DELIVERED`: `321,328` (`320,442` non-test, `886` test).
- `REFUNDED`: `10,128` (`10,128` non-test, `0` test).
- `CANCELLED`: `8,793` (`8,762` non-test, `31` test) — all positive GMV, all `NULL` `delivered_minutes`.
- **No cancellation initiator, reason, prep stage, or sunk-cost field exists.** Cancelled rows will live in a separate descriptive `fact_order_outcomes` table without causal/initiator claims.

## J. Refund Patterns & Accounting Policy (`CLN-005`)

Full detail: [outputs/profiling/refund_diagnostics.json](../outputs/profiling/refund_diagnostics.json).
- All `10,128` `REFUNDED` rows have `gmv < 0`, `discount = 0`, `delivery_fee = 0`, and pattern `O######-R`.
- Exact join to `DELIVERED`: **`0`**. Join after stripping `-R`: **`10,128 / 10,128` (100%)** (`0` orphans, `0` customer/store mismatches, `0` test-order refunds, `0` before parent timestamp, `0` single-row GMV over-refunds).
- Partial single-row refunds: `10,062`; full single-row refunds: `66`.
- `123` repeated refund pairs → summing raw pairs pushes **`79` orders** past 100% of parent GMV, proving duplicate emission.
- Raw refund GMV sum: `-INR 3,414,789.14` (`10,128` rows). **Deduped refund magnitude: `INR 3,374,553.45` (`10,005` rows).**
- Timing shifts vs parent: `3,894` different calendar date, `4,357` different night/day band, `34` cross `2026-09-28` launch boundary.
- **Policy:** Store deduplicated refunds in `fact_refund_events` with `parent_order_id = SPLIT_PART(order_id, '-', 1)`; attribute to parent `DELIVERED` cohort for Q02/Q09. Preserve official Q06 formula unchanged; show refund-adjusted contribution separately (`CLN-008`).

## K. Test-Order Findings (`CLN-003`)

- Only `'True'` (`917`) and `'False'` (`339,332`); `0` invalid/null values; `0` conflicts across repeated `order_id`.
- `917` test rows = `886` `DELIVERED` + `31` `CANCELLED` + `0` `REFUNDED`.
- `100%` of orphan `customer_id` (`917`) and `100%` of `discount > gmv` (`171`) belong to `is_test = True`.

## L. Financial & Duration Anomalies

Full table: [outputs/profiling/financial_anomalies.csv](../outputs/profiling/financial_anomalies.csv).
- `gmv`: `0` zero, `0` null, `0` `> 5,000`; `10,128` negative (100% `REFUNDED`).
- `discount`: `0` negative, `0` null, `171` `discount > gmv` (100% `is_test = True`: `163` DELIVERED, `8` CANCELLED).
- `delivery_fee`: `0` negative, `0` null, `0` `> 100`; values `{0.0, 15.0, 25.0}`.
- `promised_minutes`: `{10.0, 15.0}`, `0` nulls/invalids.
- `delivered_minutes`: `[4.0, 27.0]`, `0` nulls on `DELIVERED`, `0` `<= 0`, `0` `> 60`.
- `cost_rider_by_hour.csv`: `24/24` hours covered, `0` invalid values.

## M. Foreign-Key Integrity & Join Cardinality

Full table: [outputs/profiling/foreign_key_checks.csv](../outputs/profiling/foreign_key_checks.csv).
- All dimension PKs (`customers`, `stores`, `riders`, `experiment_assignment`, `cost_rider_by_hour`) are **100% unique & non-blank** (`0` duplicates).
- `orders` null/blank FKs: **`0`**.
- Orphan `store_id`: **`0`**. Orphan `rider_id`: **`0`**. Orphan `customer_id`: **`917`** (`100%` `is_test = True`).
- Join multiplier deltas for `stores`, `riders`, `customers`, `experiment_assignment`: **all `0`** (no fan-out).
- `customers` ↔ `experiment_assignment`: exact 1:1 (`0` orphans, `0` unassigned).
- Orders before `signup_date`: **`0`**. Orders before `assigned_at` (`2026-09-28`): **`152,917`** (expected pre-launch weeks 1–8).

## N. Observation Period & Eligible Store-Night Diagnostics (Provisional)

- Earliest IST order timestamp: `2026-08-03 06:00:31`.
- Latest IST timestamp overall: `2026-11-23 05:03:47` (`36` rows on `2026-11-23` — **ALL 36 are `REFUNDED` rows**).
- **Latest `DELIVERED` order date:** **`2026-11-22`** (`112` full days = `16` weeks; **`56` post-launch nights**).
- **Provisional eligible store-night grid:** `16` night-enabled stores × `56` nights = **`896` store-nights** × `INR 2,300` = **`INR 2,060,800.00`**. All `896/896` provisionally have delivered orders (`0` zero-order store-nights).
- Night orders at non-enabled stores: **`0`** deduped delivered (`640` raw rows = 100% `REFUNDED` from daytime orders).

## O. Experiment Assignment & Preliminary Validity Diagnostics

- `42,000` unique assigned users (`0` duplicates, `0` conflicts, all `assigned_at = 2026-09-28`).
- `free_delivery`: `21,098` (`50.2333%`), `control`: `20,902` (`49.7667%`).
- **SRM check (50:50):** `χ² = 0.9147`, **`p = 0.3389`** (no SRM).
- **City balance:** `χ² = 2.4062`, **`p = 0.4925`** (balanced).
- **Preliminary compliance proxy** (provisional deduped post-launch night delivered orders, NO treatment lift computed): `control` = `0 / 13,589` (`0%` zero fee, avg ₹25.00, promo `18.25%`); `free_delivery` = `15,754 / 15,754` (`100%` zero fee, avg ₹0.00, promo `18.01%`). Total = `29,343` (matches `store_night_diagnostics.csv` identically).

## P. Operational & Customer Evidence Availability

| Capability | Supported? | Notes |
|---|---|---|
| On-time delivery & lateness | Yes | 0 null durations on `DELIVERED` |
| Observed rider workload | Partial | Orders per observed `rider_id` only; NO shift/availability/capacity logs |
| Store throughput & store-night volume | Yes | 28 stores, 16 night-enabled |
| Night repeat & signup cohorts | Yes | `42,000` customers, `2025-06-30..2026-08-03` |
| Daytime spillover of night users | Yes | 16 weeks of day+night orders |
| Promotion usage | Yes | `SAVE15`, `NIGHT15`, blank |
| Cancellation rates | Partial | Attempt counts only; NO initiator/reason/sunk costs |
| 4-week night demand forecast | Yes (caveated) | ~8 post-launch weeks; wide uncertainty intervals required |

## Q. Anomaly Overlap Counts (Non-Additive)

Top overlapping flags across `340,249` raw rows:
- `f_city_variant`: `102,359` (`30.08%`)
- `f_utc_timestamp`: `102,224` (`30.04%`)
- `f_refund_row`: `10,128` (`2.98%`)
- `f_other_status`: `8,793` (`2.58%`)
- `f_test_order`: `917` (`0.27%`) — **100% overlap** with `f_missing_fk` (`917`) and contains **100%** of `f_financial_invalid` (`171`)
- `f_utc_timestamp` ∩ `f_city_variant`: `30,520` (`8.97%`)
- Multiplicity: `0` flags = `153,206` (`45.03%`); `1` flag = `144,465`; `2` flags = `39,518`; `3+` flags = `3,060`.

## R. Final Proposed Cleaning Policies

See [config/cleaning_policies.yaml](../config/cleaning_policies.yaml) and [docs/CLEANING_DECISION_REGISTRY.md](CLEANING_DECISION_REGISTRY.md) (`CLN-001` through `CLN-008`).

## S. Unresolved / Ambiguous Decisions (For User Sign-Off in Phase 2)

1. **`CLN-004` / Q10 scope:** Confirm whether Q10 reports `3,702` (all `(order_id, status)` excess duplicates), `3,477` (all `DELIVERED` excess duplicates), `3,461` (non-test `DELIVERED` excess duplicates), or `1,133` (exact 15-col raw duplicates). We recommend `3,702` with a full breakdown table.
2. **`CLN-008` / refund-adjusted margin:** Official Q06 formula excludes refund deduction; we will report both official and explicitly labeled refund-adjusted contribution separately.

## T & U. Analytical Data Contracts & Metric Policy Contracts

- **14 data contracts:** [config/data_contracts.yaml](../config/data_contracts.yaml)
- **18 metric contracts:** [config/metric_definitions.yaml](../config/metric_definitions.yaml) & [docs/METRIC_CATALOG.md](METRIC_CATALOG.md)

## V. Created Files & Output Locations

- Code: `src/validation/schema_checks.py`, `src/validation/profile_anomalies.py`, `src/validation/integrity_checks.py`, `src/ingestion/profile_data.py`, `scripts/run_phase1_profiling.py`
- Configs: `config/city_mapping.yaml`, `config/cleaning_policies.yaml`, `config/data_contracts.yaml`, expanded `config/metric_definitions.yaml`
- Deps/CI fix: `requirements-lock-win.txt`, cross-platform `requirements.txt`, `requirements-dev.txt`, updated `.github/workflows/ci.yml`
- Notebook: `notebooks/01_data_exploration.ipynb`
- Profiling outputs (`outputs/profiling/`): all 14 CSV/JSON artifacts + 7 Plotly HTML charts in `outputs/profiling/charts/`
- Tests: `tests/test_profiling.py`, `tests/test_data_contracts.py`
- Docs: `docs/DATA_DICTIONARY.md`, `docs/DATA_PROFILING_REPORT.md`, `docs/CLEANING_DECISION_REGISTRY.md`, `docs/METRIC_CATALOG.md`, `docs/PHASE1_IMPLEMENTATION_REPORT.md`

## W. Test Execution Results

Executed immediately after final test edits; exact counts reported in final response (and logged to git commit).

## X. Runtime & Resource Observations

- **Final profiling run:** `26.48s` total runtime.
- **DuckDB limits:** `memory_limit = '512MB'`, `threads = 2`, local spill dir cleaned up on exit.
- **Process peak RSS:** `365.67 MB`.
- **System RAM available:** `0.77 GB` start → `0.32 GB` end (out of `7.65 GB`). Close heavy apps before large Phase 2/3 plotting if free RAM stays under `0.5 GB`.

## Y. AI Judgment Updates

Logged 5 real Phase 1 discoveries/bug fixes (`AJ-006` through `AJ-010`) in [docs/AI_JUDGMENT.md](AI_JUDGMENT.md): CI `pywinpty` fix, `-R` refund suffix discovery, `2026-11-23` refund-only boundary catch, DuckDB `TRY_CAST` strict type-inference fix, and diagnostic `DISTINCT ON (order_id)` reconciliation fix.

## Z. GitHub Checkpoint & Phase 2 Readiness

Committed and pushed cleanly to `origin/main` as `feat: complete dataset profiling and analytical data contracts`. **Stopped after Phase 1 awaiting user approval to begin Phase 2** (production Data Trust Engine, DuckDB warehouse, M1 cleaning audit, M2 unit economics, and M3 all 12 official SQL answers).
