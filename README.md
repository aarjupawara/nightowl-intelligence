# NightOwl Intelligence V7.0

> **Turning Late-Night Orders into Sustainable Business Decisions.**

NightOwl Intelligence is an AI-powered quick-commerce profitability, customer growth, operational, and strategic decision intelligence platform built for the **India AI Open Round 2 — Data Analyst (Gen AI) Build** competition.

## Business Context

Zippto launched late-night grocery delivery (`00:00`–`04:00` IST) across four Indian cities (Bengaluru, Mumbai, Gurugram, and Hyderabad) on **28 September 2026**. The CFO is concerned about financial losses, while the Growth team believes night delivery is creating customer habits and incremental demand. A randomized experiment assigned customers to `free_delivery` and `control` groups.

NightOwl Intelligence will evaluate unit economics, operational reliability, customer retention, experimental lift, and demand forecasts — backed by reproducible SQL, statistical rigor, and a grounded hybrid AI copilot.

## Current Implementation Status

**Phase 2 — Production Data Trust Engine & M1 Complete (Pending Approval for Phase 3)**

- [x] Public GitHub repository initialized (`main`) & green GitHub Actions CI
- [x] Official Zippto Night Owl v1.1 dataset verified & safely extracted (git-ignored)
- [x] Phase 1 forensic profiling, data contracts, city mapping & cleaning registry
- [x] **Phase 2 Data Trust Engine (`src/cleaning/*`):** 16-stage atomic pipeline, 12 curated Parquet datasets, exact `DECIMAL(18,2)` math, independent SQL reconciliation (13/13 PASS), idempotency verified
- [x] **M1 Data Quality Audit & Answers:** `Q01 = 316,981`, `Q10 = 3,702`, `Q11 = 102,224` (`sql/business_questions/`)
- [x] **Data Trust Center Dashboard LIVE:** interactive reconciliation waterfall, duplicate/city/timestamp/refund charts, audit download (zero PII)
- [ ] Phase 3+: Full DuckDB analytical warehouse, M2 unit economics, remaining 9 SQL questions, Experiment Lab, forecasting, AI copilot, CFO memo

> **Deployment Data-Access Strategy:** Raw/processed customer-level data redistribution permissions remain unverified. For public cloud deployment, deploy **only** safe aggregate CSV/JSON artifacts (as the Data Trust Center already does) or mount the dataset via private credentials/runtime download from the official source URL — never commit raw CSVs or `.parquet` files to GitHub.

## Planned Capabilities

1. Data Trust and Reliability Engine (profiling, cleaning, deduplication, IST normalization, refund linkage, quarantine)
2. Financial Intelligence Engine (unit economics by city & hour band, fixed store-night allocation including zero-order nights)
3. Promotion and Revenue Leakage Intelligence
4. Operational Intelligence Engine (on-time SLA, delivery duration, store/rider loads)
5. Customer Growth and Retention Intelligence (night repeat rates, cohorts, daytime spillover)
6. Experiment Intelligence Lab (ITT, confidence intervals, p-values, weekly novelty)
7. Forecasting Intelligence (4-week night-order demand forecast with uncertainty bands)
8. Decision Intelligence Studio & Strategic Recommendation Engine
9. Hybrid AI Business Copilot (`Ask NightOwl` using approved SQL tools, BM25 retrieval, and deterministic scenario tools)
10. One-page CFO Memo (PDF & web report) and Automated Insight Engine

## Technology Stack

- **Data & Storage:** Python 3.12, DuckDB, Pandas, NumPy, PyArrow, Parquet
- **Statistics & Forecasting:** SciPy, Statsmodels
- **App & Visualization:** Streamlit, Plotly
- **Validation & Config:** Pydantic, PyYAML, Pytest
- **Retrieval & Reporting:** `rank-bm25`, ReportLab, Jupyter
- **CI & VCS:** Git, GitHub, GitHub Actions

## Local Setup

```powershell
# 1. Clone repository
git clone https://github.com/aarjupawara/nightowl-intelligence.git
cd nightowl-intelligence

# 2. Create and activate virtual environment (Python 3.11 or 3.12 recommended)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies
python -m pip install -r requirements.txt

# 4. Configure optional environment variables (never commit .env)
Copy-Item .env.example .env

# 5. Download and verify the official dataset into data/raw/ (ignored by Git)
python scripts/download_dataset.py

# 6. Run lightweight source verification
python scripts/inspect_sources.py

# 7. Run foundation tests (CI-safe subset excludes dataset-dependent tests)
pytest -m "not dataset"

# 8. Run dataset-dependent foundation tests locally
pytest

# 9. Launch the Streamlit application skeleton
streamlit run dashboard/app.py
```

## Dataset Acquisition & Data Policy

The official competition dataset is **Zippto Night Owl v1.1** (`zippto_night_owl_v1.1.zip`, 9,098,609 bytes). Run `python scripts/download_dataset.py` to download it directly from the official CloudFront URL, verify archive integrity, validate against path traversal, extract safely into `data/raw/`, and generate `data/raw/download_manifest.json`.

Raw data, processed customer-level data, quarantined rows, local DuckDB databases, and secrets are excluded from Git via `.gitignore` until redistribution permissions are verified.

## Repository Structure

See [PROJECT_SPEC.md](PROJECT_SPEC.md) for the complete architecture, module list, 12 official business questions, and phased roadmap.
