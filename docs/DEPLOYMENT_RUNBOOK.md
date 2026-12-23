# Deployment Runbook — Streamlit Community Cloud Readiness

- **Entry point:** `dashboard/app.py` (uses repository-relative paths via `Path(__file__).resolve().parent.parent`).
- **Requirements:** Cross-platform `requirements.txt` (verified green on Ubuntu in GitHub Actions CI — 5 consecutive green runs through Phase 5 `51343584454`).
- **Data Access Strategy:** All **9/9 live dashboard pages** (including `Ask NightOwl` and combined City × Day/Night × Week × Experiment Group filters on `Financial Intelligence`) load **only safe aggregate CSV/JSON outputs committed under `outputs/`** (`public_filter_cube.csv`, `public_store_night_ledger_cube.csv`, `public_repeat_rate_lookups.csv`, etc.). Zero raw CSVs, customer-level Parquet files, `.duckdb` files, or paid LLM API keys are required at runtime on Streamlit Community Cloud.
- **Public Deployment Status:** **Pending user connection** on Streamlit Community Cloud (connecting GitHub repo `aarjupawara/nightowl-intelligence`, branch `main`, main file `dashboard/app.py` at https://share.streamlit.io). No public URL is claimed until live URL is verified.
- **Optional LLM Key:** Not required. To enable optional narrative polishing, set `OPENAI_API_KEY` or `GEMINI_API_KEY` in Streamlit Secrets; otherwise `Ask NightOwl` runs transparently in API-independent deterministic mode.
- **Memory & Startup:** Loads compact aggregate CSVs + 36-chunk BM25 index — comfortably under Streamlit Community Cloud's 1 GB RAM limit.
