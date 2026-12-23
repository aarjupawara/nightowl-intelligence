# M4 Experiment Results & Economic Impact Summary

- **Validity:** SRM `χ² = 0.9147, p = 0.3389` (no SRM). All baseline features balanced (`|SMD| < 0.10`). Compliance: `free_delivery` `100.0%` zero fee (`₹0.00`), `control` `0.0%` zero fee (`₹25.00`).
- **Primary Frequency (`EXP_NIGHT_ORDERS_USER`):** `0.746706` vs `0.650129` → **`+0.096577` (`+14.86%`)**, 95% bootstrap CI `[+0.0671, +0.1274]`, Holm **`p = 1.66 × 10⁻¹⁰`**.
- **Primary Economic (`EXP_NIGHT_VAR_CONTRIB_USER`):** `₹27.82` vs `₹40.30` → **`-₹12.48/user` (`-30.96%`)**, 95% bootstrap CI `[-₹14.29, -₹10.81]`, Holm **`p = 1.10 × 10⁻⁴⁷`** (`-₹524,050.25` extrapolated across 42,000 users).
- **Break-Even Gap:** Observed lift **`+14.86%`** vs required **`+66.37%`** (observed group economics) / **`+67.59%`** (pure ₹25 waiver model) → **`-51.51 pp` shortfall**.
- **Conversion vs. Repeat:** Initial conversion difference is `+0.35 pp` (NS, Holm `p = 0.377`); conditional repeat rate among adopters jumped `+4.85 pp` (`88.11%` vs `83.26%`, Holm `p = 2.58 × 10⁻¹⁰`).
- **Novelty Decay (336,000 User-Weeks):** Weekly lift fell from **`+36.57%` (Week 9)** to **`-0.03%` (Week 16, `p = 0.994`)**. Customer-clustered OLS `trt × week` slope = **`-0.003375` ord/user/week (`p < 0.0001`)**. Contribution loss widened every week from `-₹0.77/user` (W9) to **`-₹2.17/user` (W16)**.
- **Daytime Spillover (Bonus 1 — ITT):** Day orders `+0.0326` (`+0.95%`, Holm `p = 0.319`), Day var contrib `+₹5.01` (`p = 0.319`), Total (Day+Night) orders **`+0.1292` (`+3.17%`, Holm `p = 5.77 × 10⁻⁴`)**, Total var contrib **`-₹7.47`** (bootstrap CI `[-13.87, -1.20]`, Welch Holm `p = 0.0814` — reported transparently!).
