# Requirement Traceability Matrix

## Mandatory Requirements (100 Points)

| ID | Requirement | Points | Planned Implementation | Evidence Location | Status |
|---|---|---:|---|---|---|
| M1 | Data cleaning and quality audit | 12 | Production Data Trust Engine (`src/cleaning/*`, `src/validation/reconciliation.py`), 12 curated Parquet datasets, row-level lineage, M1 audit | `outputs/data_quality_audit.csv`, `outputs/cleaning_reconciliation.json`, Data Trust Center | **Completed (Phase 2)** |
| M2 | Unit economics by city and hour band | 18 | DuckDB warehouse (`fact_store_night_costs`, `mart_city_profitability`, `mart_hourly_economics`, `mart_city_hour_economics`), break-even, promos, Financial Intelligence page | `outputs/unit_economics_*.csv`, `outputs/store_break_even.csv`, Financial Intelligence page | **Completed (Phase 3)** |
| M3 | Twelve business questions with reproducible SQL | 20 | `sql/business_questions/Q01.sql`..`Q12.sql` + independent Pandas cross-verification (`0.0` diff on all 12) + Verified Business Answers page | `outputs/business_answers.csv`, `outputs/business_answer_verification.csv` | **Completed (12/12 PASS)** |
| M4 | Experiment analysis (significance, CIs, weekly novelty) | 20 | ITT `42,000` users, SRM, balance SMDs, `B=3,000` batched bootstrap CIs, Holm adj., economic break-even, 336k-row clustered OLS novelty | `outputs/experiment_*.csv`, `docs/EXPERIMENT_RESULTS.md`, Experiment Intelligence Lab page | **Completed (Phase 4)** |
| M5 | Interactive dashboard | 12 | 9-page Streamlit + Plotly enterprise app (**9/9 live** + combined M5 filters on Financial Intelligence) | `dashboard/app.py`, `dashboard/components/*.py`, `outputs/public_filter_cube.csv` | **9/9 Pages LIVE (Phase 6)** |
| M6 | One-page CFO memo | 10 | Evidence package ready in `docs/PHASE6_IMPLEMENTATION_REPORT.md` & `outputs/decision_evidence.json`; PDF pending review | Phase 7 final submission | Evidence Ready |
| M7 | AI judgment and verification | 8 | Live AI judgment log (`AJ-001`–`AJ-020`) + walkthrough pack | `docs/AI_JUDGMENT.md`, `docs/AI_JUDGMENT_SUMMARY.md` | **Completed (Continuous)** |

## Bonus Requirements (up to 30 Points)

| ID | Bonus Feature | Planned Implementation | Evidence Location | Status |
|---|---|---|---|---|
| B1 | Daytime behaviour of night users | Randomized ITT spillover + observational pre/post adopter comparison | `outputs/daytime_spillover*.csv`, Customer & Experiment pages | **Completed (Phase 4)** |
| B2 | Four-week night-order demand forecast | Coherent bottom-up `moving_avg_7` + rolling-origin backtest + empirical P10/P90 bands | `outputs/forecast_*.csv`, Decision Intelligence Studio Tab 1 | **Completed (Phase 5)** |
| B3 | Ask-the-data AI chat | Hybrid copilot: 26 allowlisted tools + BM25 retrieval + deterministic scenarios + security guardrails (`49/49` eval) | `ai/`, `dashboard/components/ask_nightowl.py`, `outputs/ai_evaluation_summary.json` | **Completed (Phase 6)** |

## Phase 0 Deliverables Traceability

| Item | Evidence Location | Status |
|---|---|---|
| Public GitHub repository (`main`) | `https://github.com/aarjupawara/nightowl-intelligence` | Completed |
| Modular directory layout & `.gitignore` | Repository root | Completed |
| Verified Python 3.12 `.venv` & `requirements.txt` | `.venv/`, `requirements.txt` | Completed (see Phase 0 report) |
| Reproducible dataset downloader & manifest | `scripts/download_dataset.py`, `data/raw/download_manifest.json` (local, ignored) | Completed |
| Lightweight source inspection | `scripts/inspect_sources.py`, `data/raw/source_inventory.json` (local, ignored) | Completed |
| Central config foundation | `config/*.yaml` | Completed |
| Initial docs & traceability | `README.md`, `PROJECT_SPEC.md`, `PROGRESS.md`, `DECISIONS.md`, `docs/*.md` | Completed |
| Foundation tests & CI | `tests/`, `.github/workflows/ci.yml` | Completed |
| Minimal Streamlit skeleton | `dashboard/app.py` | Completed |
