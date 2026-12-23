# Requirement Traceability Matrix

## Mandatory Requirements (100 Points)

| ID | Requirement | Points | Planned Implementation | Evidence Location | Status |
|---|---|---:|---|---|---|
| M1 | Data cleaning and quality audit | 12 | Production Data Trust Engine (`src/cleaning/*`, `src/validation/reconciliation.py`), 12 curated Parquet datasets, row-level lineage, M1 audit | `outputs/data_quality_audit.csv`, `outputs/cleaning_reconciliation.json`, Data Trust Center | **Completed (Phase 2)** |
| M2 | Unit economics by city and hour band | 18 | DuckDB warehouse (`fact_store_night_costs`, `mart_city_profitability`, `mart_hourly_economics`, `mart_city_hour_economics`), break-even, promos, Financial Intelligence page | `outputs/unit_economics_*.csv`, `outputs/store_break_even.csv`, Financial Intelligence page | **Completed (Phase 3)** |
| M3 | Twelve business questions with reproducible SQL | 20 | `sql/business_questions/Q01.sql`..`Q12.sql` + independent Pandas cross-verification (`0.0` diff on all 12) + Verified Business Answers page | `outputs/business_answers.csv`, `outputs/business_answer_verification.csv` | **Completed (12/12 PASS)** |
| M4 | Experiment analysis (significance, CIs, weekly novelty) | 20 | ITT analysis, Welch/bootstrap CIs, p-values, weekly novelty trends | Phase 3 analytics & Experiment Lab page | Not Started (Phase 3) |
| M5 | Interactive dashboard | 12 | 9-page Streamlit + Plotly enterprise app | `dashboard/` (skeleton completed in Phase 0) | Skeleton Only (Phase 0) |
| M6 | One-page CFO memo | 10 | ReportLab PDF + web memo grounded in verified metrics | Phase 6 `outputs/` | Not Started (Phase 6) |
| M7 | AI judgment and verification | 8 | Live AI judgment log with real checks & corrections | `docs/AI_JUDGMENT.md` | In Progress (Phase 0 active) |

## Bonus Requirements (up to 30 Points)

| ID | Bonus Feature | Planned Implementation | Evidence Location | Status |
|---|---|---|---|---|
| B1 | Daytime behaviour of night users | Pre/post & night-vs-day cohort comparison | Phase 3 Customer Intelligence page | Not Started |
| B2 | Four-week night-order demand forecast | Time-series baseline/ETS/SARIMAX with uncertainty bands | Phase 4 `src/forecasting/` & Decision Studio | Not Started |
| B3 | Ask-the-data AI chat | Hybrid copilot: approved SQL tools + BM25 retrieval + deterministic scenarios | Phase 6 `ai/` & Ask NightOwl page | Not Started |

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
