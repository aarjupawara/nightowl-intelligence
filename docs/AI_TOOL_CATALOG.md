# Ask NightOwl — Approved Tool Catalog

Machine-readable source of truth: [outputs/ai_tool_catalog.json](../outputs/ai_tool_catalog.json) (26 allowlisted tools, exported by `scripts/build_knowledge_base.py`).

| Tool ID | Purpose | Primary Data Source | Public Mode |
|---|---|---|---|
| `TOOL_OFFICIAL_ANSWERS` | Locked official `Q01`–`Q12` | `outputs/business_answers.csv` | Yes |
| `TOOL_EXECUTIVE_KPIS` | Executive post-launch snapshot | `outputs/unit_economics_night_day.csv` | Yes |
| `TOOL_UNIT_ECONOMICS_ND` | Night vs Day unit economics | `outputs/unit_economics_night_day.csv` | Yes |
| `TOOL_CITY_PROFITABILITY` | City profitability & comparisons | `outputs/unit_economics_by_city.csv` | Yes |
| `TOOL_STORE_PROFITABILITY` | 16 night-enabled stores | `outputs/store_profitability.csv` | Yes |
| `TOOL_HOURLY_ECONOMICS` | 24-hour unit economics | `outputs/unit_economics_by_hour.csv` | Yes |
| `TOOL_REFUND_RATES` | Parent-cohort refund rates | `outputs/unit_economics_by_city.csv` | Yes |
| `TOOL_CANCELLATION_RATES` | Observed attempt cancellation rates | `outputs/operational_summary.csv` | Yes |
| `TOOL_SLA_DELIVERY` | SLA % & actual delivery speed | `outputs/delivery_sla_comparison.csv` | Yes |
| `TOOL_RIDER_WORKLOAD` | Observed orders/active rider | `outputs/rider_workload_summary.csv` | Yes |
| `TOOL_PROMOTION_ECONOMICS` | Descriptive promo comparison | `outputs/promotion_performance.csv` | Yes |
| `TOOL_CUSTOMER_REPEAT` | Exact precomputed distinct repeat rates | `outputs/public_repeat_rate_lookups.csv` | Yes |
| `TOOL_RETENTION_COHORTS` | 7/14/28-day complete-window retention | `outputs/customer_retention.csv` | Yes |
| `TOOL_EXPERIMENT_VALIDITY` | Assignment, SRM, balance, compliance | `outputs/experiment_validity.json` | Yes |
| `TOOL_EXPERIMENT_FREQ` | ITT frequency lift, CI, Holm p | `outputs/experiment_results.csv` | Yes |
| `TOOL_EXPERIMENT_ECON` | ITT economic effect & break-even lift | `outputs/experiment_economic_impact.csv` | Yes |
| `TOOL_EXPERIMENT_WEEKLY` | W9–W16 treatment effects & novelty | `outputs/experiment_weekly_effects.csv` | Yes |
| `TOOL_DAYTIME_SPILLOVER` | Day & Total ITT spillover (raw + Holm p) | `outputs/experiment_results.csv` | Yes |
| `TOOL_FORECAST_SUMMARY` | Coherent 28d forecast + financial bands | `outputs/forecast_financial_scenarios.csv` | Yes |
| `TOOL_FORECAST_MODELS` | Rolling-origin backtests (7/14/28d) | `outputs/forecast_model_comparison.csv` | Yes |
| `TOOL_BREAK_EVEN` | Advanced break-even volume/AOV/fee | `outputs/break_even_summary.csv` | Yes |
| `TOOL_SCENARIO_SIM` | Deterministic simulator | `src/decision_engine/simulator.py` | Yes |
| `TOOL_STORE_NETWORK` | Unverified store-closure scenarios | `src/decision_engine/strategy.py` | Yes |
| `TOOL_RECOMMENDATIONS` | Guardrailed strategic recommendations | `outputs/strategic_recommendations.json` | Yes |
| `TOOL_DATA_QUALITY` | M1 reconciliation & audit | `outputs/cleaning_reconciliation.json` | Yes |
| `TOOL_FILTERED_CUBE` | Joint City × Band × Week × Group cube | `outputs/public_filter_cube.csv` | Yes (+ DuckDB parity) |
