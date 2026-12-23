# Data Dictionary — Zippto Night Owl v1.1

All tables below reflect raw source schemas verified in Phase 1 (read as VARCHAR during profiling to avoid silent coercion).

## `orders.csv` (340,249 raw rows × 15 columns)
| Column | Raw / Expected Type | Missing / Blank | Distinct | Key Notes & Observed Domain |
|---|---|---:|---:|---|
| `order_id` | VARCHAR | 0 | 336,547 | Format `O######` (DELIVERED/CANCELLED), `T######` (test), `O######-R` (**REFUNDED** — strip `-R` to join parent!) |
| `customer_id` | VARCHAR | 0 | 40,403 | 917 orphan rows — **100% are `is_test = True`** |
| `store_id` | VARCHAR | 0 | 28 | 100% match to `stores.store_id` |
| `rider_id` | VARCHAR | 0 | 240 | 100% match to `riders.rider_id` |
| `city` | VARCHAR | 0 | 13 | 4 canonical + 9 variants (102,359 rows); 100% match `stores.city` after controlled mapping |
| `created_at` | TIMESTAMP_MIXED | 0 | 333,070 | `app`: naive IST `YYYY-MM-DD HH:MM:SS` (238,025); `legacy_pos`: ISO UTC `...Z` (102,224). 0 parse failures |
| `source_system` | VARCHAR | 0 | 2 | `app` (238,025 / 69.96%), `legacy_pos` (102,224 / 30.04%) |
| `status` | VARCHAR | 0 | 3 | `DELIVERED` (321,328), `REFUNDED` (10,128), `CANCELLED` (8,793) |
| `gmv` | DOUBLE | 0 | 105,242 | Range `[-3,166.67, 4,088.40]`; negative ONLY on `REFUNDED` (10,128 rows) |
| `discount` | DOUBLE | 0 | 5,120 | Range `[0.00, 75.00]`; 171 rows `discount > gmv` (100% `is_test=True`) |
| `delivery_fee` | DOUBLE | 0 | 3 | Observed values: `0.0`, `15.0`, `25.0` |
| `promo_code` | VARCHAR | 280,899 blank (82.56%) | 2 | `SAVE15` (53,726), `NIGHT15` (5,624) |
| `promised_minutes` | DOUBLE | 0 | 2 | Observed values: `10.0`, `15.0` |
| `delivered_minutes` | DOUBLE | 18,921 blank (5.56%) | 24 | Range `[4.0, 27.0]`; blank ONLY on `REFUNDED` (10,128) & `CANCELLED` (8,793) |
| `is_test` | BOOLEAN | 0 | 2 | `False` (339,332), `True` (917) |

## `customers.csv` (42,000 rows × 3 columns)
| Column | Type | Missing | Distinct | Notes |
|---|---|---:|---:|---|
| `customer_id` | VARCHAR (PK) | 0 | 42,000 | Unique non-blank PK |
| `city` | VARCHAR | 0 | 4 | Exact canonical only (`Bengaluru` 14,374, `Mumbai` 12,641, `Gurugram` 7,527, `Hyderabad` 7,458) |
| `signup_date` | DATE | 0 | 400 | `2025-06-30` to `2026-08-03` (strict `YYYY-MM-DD`) |

## `stores.csv` (28 rows × 3 columns)
| Column | Type | Missing | Distinct | Notes |
|---|---|---:|---:|---|
| `store_id` | VARCHAR (PK) | 0 | 28 | 7 stores per city |
| `city` | VARCHAR | 0 | 4 | Exact canonical only |
| `night_enabled` | BOOLEAN | 0 | 2 | `True`: 16 (4/city), `False`: 12 (3/city) |

## `riders.csv` (240 rows × 2 columns)
| Column | Type | Missing | Distinct | Notes |
|---|---|---:|---:|---|
| `rider_id` | VARCHAR (PK) | 0 | 240 | 60 riders per city (no shift/availability data) |
| `city` | VARCHAR | 0 | 4 | Exact canonical only |

## `experiment_assignment.csv` (42,000 rows × 3 columns)
| Column | Type | Missing | Distinct | Notes |
|---|---|---:|---:|---|
| `customer_id` | VARCHAR (PK) | 0 | 42,000 | 1:1 with `customers.csv` (0 orphans, 0 unassigned) |
| `experiment_group` | VARCHAR | 0 | 2 | `free_delivery` (21,098 / 50.23%), `control` (20,902 / 49.77%) |
| `assigned_at` | DATE | 0 | 1 | `2026-09-28` for all 42,000 rows |

## `cost_rider_by_hour.csv` (24 rows × 2 columns)
| Column | Type | Missing | Distinct | Notes |
|---|---|---:|---:|---|
| `hour` | INTEGER (PK) | 0 | 24 | Complete `0..23` IST coverage |
| `rider_cost_per_order` | DOUBLE | 0 | 3 | `0–3`: ₹58.0, `4–5 & 22–23`: ₹42.0, `6–21`: ₹34.0 |

## `cost_sheet.json`
- `gross_margin_on_goods`: `0.22`
- `packaging_cost_per_order`: `7.0` (INR)
- `night_store_cost_per_store_per_night_inr`: `2300.0` (INR)
