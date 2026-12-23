# Deployment Runbook — Streamlit Community Cloud Readiness

- **Entry point:** `dashboard/app.py` (uses repository-relative paths via `Path(__file__).resolve().parent.parent`).
- **Requirements:** Cross-platform `requirements.txt` (verified green on Ubuntu in GitHub Actions CI runs `51280743120` and `51283639403`).
- **Data Access Strategy:** All 4 live dashboard pages (`Executive Command Center`, `Financial Intelligence`, `Verified Business Answers`, `Data Trust Center`) load **only safe aggregate CSV/JSON outputs committed under `outputs/`**. Zero raw CSVs, customer-level Parquet files, `.duckdb` files, or secrets are required at runtime on Streamlit Community Cloud.
- **Public Deployment Status:** **Blocked pending user authentication / Streamlit Community Cloud connection** (connecting GitHub repo `aarjupawara/nightowl-intelligence`, branch `main`, main file `dashboard/app.py` in https://share.streamlit.io). No public URL claimed until live URL is verified.
- **Memory & Startup:** Loads compact aggregate CSVs (`< 100 KB` total) — comfortably under Streamlit Community Cloud's 1 GB RAM limit.
