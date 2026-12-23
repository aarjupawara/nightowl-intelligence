# Data Profiling Report — Phase 1 Forensic Findings

Generated from executed DuckDB SQL profiling (`outputs/profiling/`, 34.86s runtime, 373.94 MB peak RSS, bounded 512MB / 2 threads). **All findings below are diagnostic; no raw records were modified and no production warehouse or final business answers have been published.**

## 1. Major Forensic Discoveries

1. **Refund `order_id` `-R` Suffix Schema Quirk (`CLN-005`):**
   - Naive join `r.order_id = d.order_id` matches **`0 / 10,128`** refund rows.
   - All `10,128` `REFUNDED` rows follow pattern `O######-R`. Stripping `-R` (`SPLIT_PART(order_id, '-', 1)`) links **`10,128 / 10,128` (100.00%)** cleanly to `DELIVERED` non-test orders with `0` customer mismatches, `0` store mismatches, `0` refunds before parent order, and `0` single-row refunds exceeding parent GMV.
2. **Duplicate Refund Evidence (`123` pairs):**
   - `10,128` raw refund rows contain `10,005` distinct refund IDs (`123` repeated pairs).
   - Summing raw duplicate refund pairs pushes **`79`** order IDs above 100% of parent GMV, whereas **`0`** individual refund rows exceed parent GMV — proving the `123` pairs are duplicate emissions, not legitimate second refunds.
   - Deduped refund magnitude: **`INR 3,374,553.45`** across `10,005` rows (vs. raw `INR 3,414,789.14` across `10,128` rows).
3. **True Observation Window is 56 Post-Launch Nights (`2026-09-28..2026-11-22`), Not 57:**
   - `2026-11-23` contains **`36` raw rows — ALL `REFUNDED` events**, with **`0` `DELIVERED` and `0` `CANCELLED` orders**.
   - True 16-week order window: `2026-08-03` through `2026-11-22` (`112` days; `56` post-launch nights).
   - Eligible store-night ledger: `16` night-enabled stores × `56` nights = **`896` store-nights** (`INR 2,060,800.00` fixed cost). Provisionally, **all `896/896`** have delivered orders (`0` zero-order store-nights).
4. **All `640` Raw Night Rows at Non-Enabled Stores Are Refunds:**
   - `0` deduped delivered night orders occur at non-night-enabled stores.
   - `4,357` of `10,128` refund rows land in a different night/day band than their parent order (`3,894` on a different calendar date; `34` crossing the `2026-09-28` launch boundary).
5. **100% Overlap of Test Orders with Orphan Customers & `discount > gmv`:**
   - `is_test = True`: `917` rows (`886` DELIVERED, `31` CANCELLED, `0` REFUNDED).
   - `917 / 917` orphan `customer_id` rows = `is_test = True`.
   - `171 / 171` `discount > gmv` rows = `is_test = True`.
6. **Exact Q11 UTC Alignment (`102,224` rows):**
   - `ISO_UTC_Z` (`'Z'` suffix) == `source_system = 'legacy_pos'` == **`102,224`** rows (`30.04%`). Zero mismatches!
   - Converting UTC → IST changes `10,423` dates, `102,224` hours, flips **`17,710`** night/day labels (`10,206` day→night, `7,504` night→day), flips **`201`** pre→post launch orders, and changes `1,484` week numbers.
7. **Duplicate Format-Scrambling Pattern (`3,702` pairs):**
   - Exact 15-col raw duplicates = only `1,133` pairs (`1,053` DELIVERED, `42` REFUNDED, `38` CANCELLED).
   - True duplicate `(order_id, status)` pairs = **`3,702`** (`3,477` DELIVERED, `123` REFUNDED, `102` CANCELLED), max multiplicity = `2`.
   - Why `1,133 < 3,702`? Duplicate rows vary `city_raw`, `created_at_raw`, and `source_system` (`0` conflicts on ANY business attribute: customer, store, rider, normalized city, IST timestamp, GMV, discount, delivery fee, promo, promised/delivered mins, `is_test`).
8. **Experiment Randomization & Compliance Diagnostics Look Clean:**
   - `free_delivery`: `21,098` (`50.23%`), `control`: `20,902` (`49.77%`), all assigned `2026-09-28`.
   - SRM chi-square (`50:50`): `χ² = 0.9147`, `p = 0.3389` (no SRM).
   - City balance chi-square: `χ² = 2.4062`, `p = 0.4925` (balanced).
   - Post-launch night delivery-fee compliance proxy (provisional deduped delivered): `control` = `0 / 13,589` (`0%` zero fee, avg ₹25.00, promo `18.25%`); `free_delivery` = `15,754 / 15,754` (`100%` zero fee, avg ₹0.00, promo `18.01%`).

## 2. Diagnostic Visualizations

Interactive Plotly HTML charts (NightOwl midnight-navy theme) saved in `outputs/profiling/charts/`:
- `01_missingness.html`
- `02_status_distribution.html`
- `03_duplicate_patterns.html`
- `04_city_variants.html`
- `05_timestamp_impact.html`
- `06_refund_diagnostics.html`
- `07_issue_ranking.html`

## 3. Non-Additive Anomaly Overlap Warning

Issue flags overlap heavily (e.g., `30,520` rows carry both `f_utc_timestamp` and `f_city_variant`; `917` rows carry both `f_test_order` and `f_missing_fk`). **Do NOT sum overlapping issue counts.** Phase 2 will publish a mutually exclusive row-disposition reconciliation (`raw = clean_delivered + refund_events + cancelled_outcomes + duplicate_dropped + test_quarantined`).
