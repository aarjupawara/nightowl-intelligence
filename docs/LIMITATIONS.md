# Known Data & Analytical Limitations

This document records verified and structural limitations of the **Zippto Night Owl v1.1** dataset and the resulting analytical boundaries. It will be expanded as Phase 1 profiling reveals empirical anomalies.

## 1. Observed Source-Level Limitations (Verified in Phase 0)

- **Cost model scope:** `cost_sheet.json` provides only three parameters (`gross_margin_on_goods = 0.22`, `packaging_cost_per_order = 7.0`, `night_store_cost_per_store_per_night_inr = 2300.0`) plus hourly `rider_cost_per_order` in `cost_rider_by_hour.csv`. Overhead, payment gateway fees, customer support, marketing acquisition cost (CAC), stockout/spoilage losses, dark-store depreciation, and fixed daytime store rent are not measured in the source files.
- **Unobserved cancellation initiator:** Order status tracks outcomes (`DELIVERED`, `REFUNDED`, etc., to be fully profiled in Phase 1), and sample columns do not include a cancellation-reason or cancellation-initiator field (`customer` vs `store` vs `rider` vs `system`).
- **Missing rider availability & capacity logs:** `riders.csv` contains only `rider_id` and `city` (240 rows). There are no shift schedules, active online hours, acceptance rates, batching flags, or surge-pricing logs, so true rider utilization or supply-constrained demand cannot be directly measured.
- **Missing store operating & capacity metadata:** `stores.csv` contains only `store_id`, `city`, and `night_enabled` (28 rows). There is no store area, SKU assortment, inventory stockout log, or latitude/longitude for distance modeling.
- **Missing customer acquisition / marketing metadata:** `customers.csv` contains only `customer_id`, `city`, and `signup_date` (42,000 rows). No acquisition channel, cohort marketing spend, or app-open/session funnel data is provided.

## 2. Methodological & Causal Limitations

- **Observational vs. causal claims:** Only the night `free_delivery` vs `control` experiment (`experiment_assignment.csv`) supports direct causal inference on the assigned population (Intent-to-Treat). City comparisons, hour-band comparisons, promotion-code patterns, and daytime-behavior correlations of night users are observational and subject to selection bias and confounding.
- **Experiment spillover / SUTVA risk:** Riders and stores are shared across `free_delivery` and `control` customers within the same city/night. Heavy free-delivery demand could congest riders and affect control delivery times (SUTVA interference); this will be checked explicitly in Phase 3.
- **Short post-launch window:** Night delivery launches in week 9 (`2026-09-28`) of a 16-week dataset, giving roughly 8 post-launch weeks. Long-term habit formation, seasonality (e.g., festivals, monsoon, exams), and steady-state unit economics cannot be guaranteed from 8 weeks alone.
- **Forecast uncertainty:** A 4-week night-order demand forecast will extrapolate from ~8 weeks of post-launch history; wide prediction intervals and explicit sensitivity caveats will be required.

## 3. Data Quality Messiness (Flagged by Official README — To Quantify in Phase 1)

The official `README.md` flags known raw data issues in `orders.csv` that are **not yet quantified** in Phase 0:
- Duplicate order rows
- Inconsistent city spellings (sample row already shows lowercase `'mumbai'`)
- Mixed UTC and IST timestamps linked to `source_system` (sample row shows `'2026-08-24T13:17:47Z'` with `legacy_pos`)
- Test orders (`is_test` column)
- Separate negative refund rows (`status = REFUNDED`) linked by `order_id`

## 4. Redistribution & Licensing

- The official dataset `README.md` does not explicitly specify public redistribution rights. Raw, processed customer-level, and quarantined datasets are strictly excluded from Git until permissions are verified.
