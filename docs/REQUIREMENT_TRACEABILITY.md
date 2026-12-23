# Final Requirement Traceability Matrix (Phase 7)

Machine-readable CSV: [outputs/final_requirement_traceability.csv](../outputs/final_requirement_traceability.csv).  
*(Note: No official competition marks are claimed. Public dashboard URL is pending user connection at Streamlit Community Cloud.)*

| ID | Requirement | Points | Evidence / Artifacts | Status | Remaining Limitations |
|---|---|---:|---|---|---|
| **M1** | Data cleaning & quality audit | 12 | `src/cleaning/*`, `outputs/cleaning_reconciliation.json` (13/13 PASS), Data Trust Center | `IMPLEMENTED BUT NOT PUBLICLY VERIFIED` | Awaiting public URL check |
| **M2** | Unit economics by city & hour band | 18 | `fact_store_night_costs`, `outputs/unit_economics_*.csv`, Financial Intelligence (14/14 parity) | `IMPLEMENTED BUT NOT PUBLICLY VERIFIED` | Excludes corporate overhead & refund recovery |
| **M3** | 12 official SQL business questions | 20 | `sql/business_questions/Q01.sql`..`Q12.sql`, `outputs/final_business_answer_verification.csv` (0.0 diff) | `IMPLEMENTED BUT NOT PUBLICLY VERIFIED` | Awaiting public URL check |
| **M4** | Randomized experiment analysis | 20 | `src/analytics/experiments.py`, `outputs/experiment_*.csv`, Experiment Lab | `IMPLEMENTED BUT NOT PUBLICLY VERIFIED` | Shared-rider SUTVA unmeasured |
| **M5** | Interactive dashboard | 12 | `dashboard/app.py` (9/9 pages live), `outputs/public_filter_cube.csv` (576 rows, 5 active hour bands) | `IMPLEMENTED BUT NOT PUBLICLY VERIFIED` | Streamlit Cloud connection pending |
| **M6** | One-page CFO decision memo | 10 | [docs/CFO_MEMO.pdf](CFO_MEMO.pdf) (verified **1 page, A4**, vector charts) | `VERIFIED` | None for PDF artifact |
| **M7** | AI judgment & verification | 8 | [docs/AI_JUDGMENT.md](AI_JUDGMENT.md) (`AJ-001`–`AJ-021`), [docs/AI_JUDGMENT_SUMMARY.md](AI_JUDGMENT_SUMMARY.md) | `VERIFIED` | Ongoing review in Phase 8 |
| **B1** | Daytime behaviour of night users | Bonus | `outputs/daytime_spillover_itt.csv`, Customer & Experiment pages | `IMPLEMENTED BUT NOT PUBLICLY VERIFIED` | Non-sig ≠ proof of zero cannibalization |
| **B2** | Four-week night demand forecast | Bonus | `src/forecasting/*`, `outputs/forecast_*.csv`, Decision Studio | `IMPLEMENTED BUT NOT PUBLICLY VERIFIED` | 56-day history; empirical bands only |
| **B3** | Ask-the-data AI assistant | Bonus | `ai/*` (26 tools, 36 BM25 chunks), Ask NightOwl (`49/49` dev, `20/32` unseen first-pass) | `IMPLEMENTED BUT NOT PUBLICLY VERIFIED` | Deterministic mode (no LLM key active) |
