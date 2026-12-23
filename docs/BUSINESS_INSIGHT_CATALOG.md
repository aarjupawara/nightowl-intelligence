# Reusable Business Insight Catalog (Phase 8.5)

All insights are **deterministic and evidence-backed** (zero LLM required), rendered via `render_insight_box(what_happened, why_it_matters, action, tone)` in [ui_components.py](../dashboard/components/ui_components.py).

- **Overview — Financial Sustainability:** `+₹14.29 L` var contrib vs. `₹20.61 L` fixed cost → `−₹6.32 L` loss (*fixed-cost density problem, not negative unit margin*).
- **Overview — City Concentration:** Gurugram (`−₹2.65 L`) + Hyderabad (`−₹2.64 L`) = `83.8%` of net night losses; Bengaluru only `₹17.8k` (`+1.61 ord/store-night`) below BE.
- **Overview — Experiment Economics:** `+14.86%` lift vs. `+66.37%` BE needed (`−₹12.48/user`, `−30.96%`); W9 `+36.6%` → W16 `−0.03%` (consistent with novelty decay).
- **Overview — SLA Confounder:** Night `80.3%` on-time > Day `66.6%`, yet Day median `9.0m` is 4m faster than Night `13.0m` (`15m` vs `10m` promise).
- **Overview — 28d Forecast:** Base `14,152` orders → `−₹3.41 L` loss under unchanged unit economics (empirical P10–P90, NOT calibrated 95% PIs).
- **Business Answers (`Q01`–`Q12`):** Tailored 3-part insight (`what`, `why`, `action`) for every single official question (`QUESTION_INSIGHTS` in `business_answers.py`).
- **Bonus 1 — Spillover:** No statistically detectable daytime reduction (`+0.95%`, Holm `p=0.319`); NOT proof of zero cannibalization.
- **Decision Studio — Store Closure:** Unverified `+₹17.4k..+₹102.9k` modeled range; requires lease avoidability & coordinate data before action.
