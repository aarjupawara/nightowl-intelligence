# Experiment Methodology & Statistical Limitations (M4)

- **Design:** Customer-level randomized experiment (`free_delivery`: `21,098`, `control`: `20,902`, assigned `2026-09-28`, `100%` fee compliance).
- **Estimands (ITT):** Primary frequency = difference in post-launch night orders per assigned user (`42,000` users incl. zero-order). Primary economic = difference in night variable contribution (INR) per assigned user. Shared store-night fixed costs are NOT causally assigned to randomized groups.
- **Inference:** `customer_id` is the independent unit. Welch unequal-variance t-test + `B=3,000` batched user-level bootstrap (`seed=42`, batch `500`); two-proportion z-test (Wald CI in pp) for conversion/repeat; user-clustered ratio bootstrap for conditional AOV/refund/fee ratios; Holm-Bonferroni adjustment within each outcome family (`primary`, `secondary`, `spillover`, `secondary_conditional`).
- **Multiple Testing & Preregistration:** Q12 and Phase 3 descriptives were observed prior to Phase 4 inference; no prospective preregistration is claimed.
- **Novelty Test:** Customer-clustered OLS (`night_orders ~ trt + week_idx + trt*week_idx`, `336,000` user-week rows).
- **SUTVA Limitations:** Riders and stores are shared across groups; dispatch/queue logs are absent, so interference cannot be completely ruled out even though city-night congestion correlation is near zero (`r=0.008, p=0.905`).
