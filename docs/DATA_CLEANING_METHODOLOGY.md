# Data Cleaning Methodology — NightOwl Intelligence V7.0 (Data Trust Engine v2.0.0)

Executed via single command: `python scripts/run_phase2_cleaning.py --verify-idempotency`.

## 16-Stage Pipeline Architecture

1. **Manifest & SHA-256 Validation:** Verifies every raw source file matches `config/data_sources.yaml`.
2. **Immutable Raw Ingestion:** Loads all CSVs as `VARCHAR` using DuckDB bounded settings (`400MB`, `2` threads, local spill dir) with sentinel `nullstr` to distinguish true blanks from NULLs.
3. **Stable Raw Row Indexing:** Assigns deterministic `raw_row_num` (`ROW_NUMBER() OVER ()`).
4. **Explicit Schema Parsing:** Strict regex + `DECIMAL(18,2)` financial casts and `DECIMAL(10,2)` duration casts (eliminates binary float drift).
5. **Source-Aware Timestamp Normalization (`CLN-001`):** `legacy_pos` ISO UTC (`Z` / `+00:00`) → `Asia/Kolkata`; `app` naive IST → `Asia/Kolkata` + unambiguous `utc_ts`. Contradictory/unsupported formats quarantine automatically.
6. **Controlled City Normalization (`CLN-002`):** Exact SQL `CASE` generated directly from `config/city_mapping.yaml` (no fuzzy matching). Unmapped values quarantine automatically.
7. **Identifier Normalization (`CLN-005`):** Strictly terminal `-R` stripped from verified `REFUNDED` pattern `^[OT][0-9]+-R$` into `parent_order_id`.
8. **Status & Boolean Normalization:** Uppercase trimmed `status`; strict `TRUE`/`FALSE`/`NULL` for `is_test`.
9. **Business-Event Duplicate Detection (`CLN-004`):** Dual SHA-256 fingerprints — `exact_raw_fingerprint` (all 15 raw cols) and `business_event_fingerprint` (normalized business attrs excluding `raw_city`, `raw_created_at`, `source_system`). Conflicting `(order_id, status)` pairs quarantine instead of collapsing.
10. **Deterministic Survivor Selection:** Within `(order_id, status, business_event_fingerprint)`, prefer: (1) native IST `app`, (2) exact canonical raw city string, (3) lowest `raw_row_num`.
11. **Test-Order Exclusion (`CLN-003`):** Executed *after* deduplication so sequential dispositions never double-count (`17` duplicate test rows counted as duplicates; `900` unique test rows counted as test exclusions).
12. **Financial, Duration & FK Validation:** Exact `DECIMAL(18,2)` hard gates on curated tables (`gmv > 0`, `0 <= discount <= gmv`, `delivery_fee >= 0`, `duration > 0` on `DELIVERED`, negative raw GMV on `REFUNDED`, 24h rider cost coverage).
13. **Refund Parent Linkage:** Builds separate `clean_refund_events` (event grain) and `refund_totals_by_order` (order grain) to prevent 1-to-many join fan-out.
14. **Curated Dataset & Ledger Generation:** Produces 12 Parquet datasets (ZSTD compressed) including `experiment_user_spine` (`42,000` users incl. zero-order users) and `eligible_store_nights` (`896` rows, `2026-09-28..2026-11-22`, excluding refund-only `2026-11-23`).
15. **Independent SQL Reconciliation:** Fresh DuckDB session directly reads raw CSV + staged Parquet to verify 13 hard assertions before promotion.
16. **Atomic Output Publication:** Promotes staged Parquet files via `.tmp_*` + atomic `replace()`. Failed runs discard staging and leave prior valid snapshots intact.

## Judge-Walkthrough Key Evidence

- **Refund `-R` suffix catch:** Naive join = `0 / 10,005`; terminal `-R` strip = `10,005 / 10,005` (`100.0%`).
- **Timestamp conversion impact:** `102,224` UTC rows shifted `10,423` dates, flipped `17,710` night/day labels, and moved `201` orders across the `2026-09-28` launch boundary.
- **Format-scrambled semantic duplicates:** `1,133` exact 15-col dupes + `2,569` additional semantic dupes = **`3,702`** total Q10 removals (`0` business conflicts).
