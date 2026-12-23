# Semantic Metric Catalog — NightOwl Intelligence V7.0

Machine-readable source of truth: [config/metric_definitions.yaml](../config/metric_definitions.yaml).

| Metric ID | Metric | Official Formula Summary | Window / Population | Official Questions |
|---|---|---|---|---|
| `M01_DELIVERED_ORDERS` | Delivered Orders | `COUNT(order_id)` | All 16 wks (`clean_delivered_orders`) | Q01 |
| `M02_GROSS_GMV` | Gross GMV | `SUM(gmv)` | Delivered orders | Q02, Q04, Q09 |
| `M03_NET_GMV` | Net GMV (after refunds) | `SUM(gmv) - SUM(COALESCE(refund_gmv_abs, 0))` | Since launch (parent cohort) | Q02 |
| `M04_AOV` | Average Order Value | `SUM(gmv) / COUNT(order_id)` | Since launch | Q04 |
| `M05_NIGHT_ORDER_SHARE` | Night Order Share (%) | `COUNT(is_night_ist) / COUNT(*)` | Since launch | Q03 |
| `M06_ON_TIME_PCT` | On-Time Delivery (%) | `COUNT(delivered_min <= promised_min) / COUNT(*)` | Since launch | Q05 |
| `M07_REFUND_RATE` | Refund Rate (%) | `SUM(refund_gmv_abs) * 100 / SUM(gmv)` | Since launch (parent cohort) | Q09 |
| `M08_NIGHT_REPEAT_RATE` | Night Repeat Rate (%) | `Users(>=2 night) * 100 / Users(>=1 night)` | Since launch (night) | Q08 |
| `M09_NET_REVENUE` | Net Revenue | `SUM(0.22 * (gmv - discount) + delivery_fee)` | `cost_sheet.json` exact | Q06, Q07 |
| `M10_RIDER_COST` | Rider Cost | `SUM(dim_rider_cost.rider_cost_per_order)` | `0–3`: ₹58, `4–5/22–23`: ₹42, `6–21`: ₹34 | Q06, Q07 |
| `M11_PACKAGING_COST` | Packaging Cost | `COUNT(order_id) * 7.0` | Delivered orders | Q06, Q07 |
| `M12_VARIABLE_CONTRIBUTION` | Variable Contribution | `net_revenue - rider_cost - packaging_cost` | Delivered orders | Q06, Q07 |
| `M13_STORE_NIGHT_FIXED_COST` | Fixed Night-Store Cost | `896 store-nights * 2300.0` (incl. zero-order) | Night post-launch only | Q06, Q07 |
| `M14_OPERATING_CONTRIBUTION` | Operating Contribution | `variable_contribution - store_night_fixed_cost` | Night / Day separated | Q06, Q07 |
| `M15_CONTRIBUTION_PER_ORDER` | Contribution / Order | `operating_contribution / COUNT(order_id)` | Since launch | Q06, Q07 |
| `M16_ORDERS_PER_ASSIGNED_USER` | Night Orders / Assigned User | `COUNT(night delivered) / COUNT(DISTINCT assigned)` | Includes zero-order users | Q12 |
| `M17_EXPERIMENT_RELATIVE_LIFT` | Experiment Lift (%) | `(rate_fd - rate_ctrl) * 100 / rate_ctrl` | ITT groups | Q12 |
| `M18_OBSERVED_RIDER_WORKLOAD` | Observed Rider Workload | `COUNT(orders) / COUNT(DISTINCT observed rider_id)` | Descriptive only | — |

**Governance rule:** Official question outputs (Q01–Q12) remain locked to their official definitions and scopes. Dashboard filters may power exploratory views but never silently overwrite official answers.
