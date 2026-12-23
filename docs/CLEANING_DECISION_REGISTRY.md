# Cleaning Decision Registry — NightOwl Intelligence V7.0

Machine-readable master registry: [config/cleaning_policies.yaml](../config/cleaning_policies.yaml).

| ID | Issue | Affected Raw Rows | Proposed Action | Status |
|---|---|---:|---|---|
| CLN-001 | UTC timestamps (`legacy_pos` / ISO `Z`) | 102,224 | Convert to `Asia/Kolkata` (`TIMESTAMPTZ AT TIME ZONE 'Asia/Kolkata'`); keep raw string | **Confirmed** |
| CLN-002 | City spelling/casing/whitespace variants (9 strings) | 102,359 | Map via controlled dictionary `config/city_mapping.yaml`; verify 100% match to `stores.city` | **Confirmed** |
| CLN-003 | Test orders (`is_test = True`) | 917 | Exclude from analytical marts; quarantine with `TEST_ORDER` (removes 100% of orphan customers & `discount > gmv`) | **Confirmed** |
| CLN-004 | Duplicate `(order_id, status)` pairs (format/source scrambled) | 3,702 excess | Deduplicate within `(order_id, status)` preferring `source_system='app'` + exact canonical city + lowest `raw_row_num`. Confirm Q10 exact scope in Phase 2 (`3,702` total vs `3,477` delivered vs `3,461` non-test delivered vs `1,133` exact raw). | **Provisional** |
| CLN-005 | `REFUNDED` `order_id` `-R` suffix (`O######-R`) | 10,128 raw (10,005 dedup) | Separate into `fact_refund_events` with `parent_order_id = SPLIT_PART(order_id, '-', 1)`; attribute to parent delivered cohort | **Confirmed** |
| CLN-006 | Trailing refund-only date `2026-11-23` | 36 refund rows | Exclude from store-night ledger spine (`2026-09-28..2026-11-22` = 56 nights × 16 stores = 896 store-nights = ₹2,060,800) | **Confirmed** |
| CLN-007 | `CANCELLED` rows (no initiator/reason) | 8,793 (8,762 non-test + 31 test) | Separate into descriptive `fact_order_outcomes`; exclude from official delivered metrics | **Confirmed** |
| CLN-008 | Refund deduction in official contribution margin | Policy | Preserve official `cost_sheet.json` formula unchanged; report refund-adjusted contribution separately | **Provisional** |
