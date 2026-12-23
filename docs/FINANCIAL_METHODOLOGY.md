# Financial Methodology & Fixed-Cost Policy — NightOwl Intelligence V7.0

- **Official Net Revenue (`cost_sheet.json`):** `0.22 * (GMV - discount) + delivery_fee` computed in exact `DECIMAL(18,4)` without premature per-order rounding.
- **Variable Costs:** Hour-specific rider payout (`0–3`: ₹58, `4–5 & 22–23`: ₹42, `6–21`: ₹34) + Packaging `₹7.00/order`.
- **Official Night Operating Contribution:** `SUM(variable_contribution) - SUM(fact_store_night_costs.fixed_store_night_cost_inr)` (`896 × ₹2,300 = ₹2,060,800.00`).
- **Allocation Policy (Zero Double-Counting):**
  1. Direct store-night ledger aggregation for city/store/week slices.
  2. Proportional delivered-order allocation (`v_delivered_orders_with_alloc`) for hour/experiment/promo slices (`SUM(allocated) = INR 2,060,800.00`, diff = `0.00`).
  3. Empty store-nights stay strictly in the ledger (no fabricated orders, no division by zero).
- **Refund-Adjusted Sensitivity (`CLN-008`):** Kept strictly separate from official Q06/Q07 via `src/analytics/profitability.py`.
