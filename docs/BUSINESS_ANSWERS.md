# Official 12 Business Answers — NightOwl Intelligence V7.0

Generated via standalone SQL (`sql/business_questions/Q01.sql`..`Q12.sql`) and independently cross-verified via Pandas/NumPy (`outputs/business_answer_verification.csv`, **`0.0` diff on all 12**).

| QID | Answer | Scope | Status |
|---|---|---|---|
| Q01 | **`316,981`** | All 16 wks cleaned `DELIVERED` | PASS |
| Q02 | `#1 Bengaluru: ₹32,123,771.74` · `#2 Mumbai: ₹29,164,027.49` · `#3 Gurugram: ₹17,017,372.66` · `#4 Hyderabad: ₹16,815,852.52` | Post-launch Net GMV (parent cohort) | PASS |
| Q03 | **`16.8904%`** (`29,343 / 173,726`) | Post-launch night share | PASS |
| Q04 | Night **`₹475.08`** · Day **`₹575.30`** | Post-launch gross GMV AOV | PASS |
| Q05 | Night **`80.3122%`** · Day **`66.5840%`** | Post-launch on-time (`delivered <= promised`, 100% valid) | PASS |
| Q06 | Night **`₹-21.52/ord`** · Day **`₹97.17/ord`** | Post-launch official contrib (incl. 896 store-nights = ₹2,060,800) | PASS |
| Q07 | **`Hyderabad` (`₹-52.14/order`)** | Most negative night city per order | PASS |
| Q08 | **`85.7159%`** | Night repeat rate (≥2 night orders) | PASS |
| Q09 | Night **`2.7188%`** · Day **`1.8104%`** | Post-launch refund rate (parent cohort) | PASS |
| Q10 | **`3,702`** (`1,133` exact + `2,569` semantic) | Total excess duplicates removed pre-test-excl | PASS |
| Q11 | **`102,224`** | Raw UTC-stamped rows before exclusions | PASS |
| Q12 | `free_delivery`: **`0.746706`** · `control`: **`0.650129`** · Lift: **`+14.86%`** | ITT (`42,000` assigned users incl. zero-order) | PASS |
