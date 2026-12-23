# M1 Data Quality Report — NightOwl Intelligence V7.0

All results generated deterministically by `src/cleaning/pipeline.py` (v2.0.0) and independently reconciled in `outputs/cleaning_reconciliation.json` (**13/13 assertions PASS**).

## Mutually Exclusive Row Disposition (`340,249` Raw Order Rows)

| Final Disposition | Reason Code | Rows | Share of Raw |
|---|---|---:|---:|
| `RETAINED_DELIVERED` | `RETAINED` | **316,981** | 93.16% |
| `RETAINED_REFUND_EVENT` | `RETAINED` | **10,005** | 2.94% |
| `RETAINED_CANCELLED` | `RETAINED` | **8,661** | 2.55% |
| `REMOVED_DUPLICATE_SEMANTIC` | `SEMANTIC_FORMAT_OR_SOURCE_DUPLICATE` | **2,569** | 0.76% |
| `REMOVED_DUPLICATE_EXACT` | `EXACT_RAW_DUPLICATE` | **1,133** | 0.33% |
| `REMOVED_TEST_ORDER` | `TEST_ORDER` | **900** | 0.26% |
| `QUARANTINED_CONFLICT` / `INVALID` | — | **0** | 0.00% |
| **Total Reconciled** | — | **340,249** | **100.00%** |

## Exact `DECIMAL(18,2)` Financial Reconciliation (INR)

- **Gross GMV (all 16 weeks, `316,981` delivered orders):** `179,631,206.20`
- **Deduped Refunded GMV (all 16 weeks, `10,005` events):** `3,374,553.45`
- **Net GMV (all 16 weeks):** `176,256,652.75`
- **Post-launch Gross GMV (parent cohort):** `97,003,805.44`
- **Post-launch Refunded GMV (parent cohort):** `1,882,781.03`
- **Post-launch Net GMV (parent cohort):** `95,121,024.41`

## Verified M1 Business Answers (`outputs/phase2_business_answers.csv`)

- **Q01 (`sql/business_questions/Q01.sql`):** **`316,981`** cleaned delivered orders (all 16 weeks).
- **Q10 (`sql/business_questions/Q10.sql`):** **`3,702`** excess duplicate rows removed (`1,133` exact + `2,569` semantic).
- **Q11 (`sql/business_questions/Q11.sql`):** **`102,224`** raw UTC-stamped rows.

## Refund Reconciliation Highlights

- `10,005 / 10,005` (`100.0%`) linked to valid non-test `DELIVERED` parent orders (`0` orphans, `0` customer/store mismatches, `0` over-refunds).
- `9,939` partial refunds + `66` full refunds = `10,005`.
- `36` trailing refund events on `2026-11-23` retained in `clean_refund_events` without extending the 56-night operating calendar.

## Store-Night & Experiment Readiness

- `eligible_store_nights`: **`896`** rows (`16` night-enabled stores × `56` nights, `2026-09-28..2026-11-22`), fixed cost **`INR 2,060,800.00`**.
- `experiment_user_spine`: **`42,000`** users (`free_delivery`: `21,098`, `control`: `20,902`), including zero-order customers.
