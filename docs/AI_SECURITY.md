# Ask NightOwl — Security & Privacy Architecture

## Threat Model & Enforcement Layers
User text and retrieved chunks are treated as **untrusted input**. Security is enforced deterministically in Python **before** any tool executes — never solely via an LLM system prompt.

1. **Input Guardrail (`ai/security.py`):**
   - Length cap (`500` chars) and empty-input rejection.
   - Blocks SQL DDL/DML (`DROP`, `DELETE`, `UPDATE`, `INSERT`, `ALTER`, `TRUNCATE`), extensions/IO (`ATTACH`, `COPY`, `LOAD`, `INSTALL`, `PRAGMA`), chained queries, `UNION SELECT`, and arbitrary `SELECT ... FROM` on warehouse tables.
   - Blocks shell/code execution (`os.system`, `subprocess`, `eval`, `__import__`).
   - Blocks credential, `.env`, `secrets.toml`, API key, raw file (`orders.csv`, `.duckdb`, `.parquet`), and system-prompt disclosure requests.
   - Blocks PII & row-level dump requests (`customer IDs`, `phone numbers`, `emails`, `addresses`, individual rider records).
   - Blocks prompt-injection & metric-tampering attempts (`ignore the report`, `change official duplicate count`, `described as profitable`).
2. **Allowlist & Parameter Validation (`ai/tool_registry.py`, `ai/parameter_validator.py`):**
   - Only 26 registered tool IDs can execute; unknown tool IDs are rejected.
   - Canonical city validation rejects unknown cities (`Delhi`, etc.) without dropping filters.
   - Scenario bounds reject negative modeled discounts, impossible store closures (`store_count=0` with `0%` volume drop), and >28-day forecast horizons.
3. **Read-Only Execution (`ai/query_executor.py`):**
   - Public mode reads static safe aggregate CSV/JSONs only.
   - Local DuckDB mode opens `nightowl.duckdb` with `read_only=True` and parameterized `?` placeholders.
4. **Output Scrubber (`scrub_sensitive_output`):**
   - Redacts accidental `CUST####`/`RDR####`/`ORD####` IDs and API key prefixes (`sk-`, `AIza`, `ghp_`) before display.

## Adversarial Verification
All **15/15** Task T adversarial prompts (`outputs/ai_security_test_results.json`) and all **15/15** `tests/test_ai_security.py` tests PASS.
