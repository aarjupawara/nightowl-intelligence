# M7 — AI Judgment, Human Oversight & Verification Summary

> **Note:** This page summarizes how AI assistance was used and independently checked across the project. It is distinct from the **Ask NightOwl** AI copilot inside the application, whose evaluation is summarized in the last section below. The complete chronological audit log (`AJ-001`–`AJ-023`) remains preserved intact in [AI_JUDGMENT.md](AI_JUDGMENT.md).

---

### AI-Assisted Development

AI tools were used to assist with website development, dashboard design, visual presentation and folder organization. They also helped review ideas, identify potential issues and suggest improvements during development.

### Human Judgment & Verification

The development of NightOwl Intelligence was guided by human understanding of the business problem, solution planning, architectural decisions and analytical requirements.

The primary responsibilities included:

- **Problem Understanding:** Understanding Zippto's night-delivery challenges, business requirements and operational limitations.
- **Solution Design:** Planning the overall solution, defining its objectives and identifying the features required to address the business problem.
- **System Architecture:** Designing the project architecture, data flow, analytical workflow and integration between different components.
- **Analytical Decision-Making:** Selecting appropriate analytical methods, business metrics, statistical approaches and forecasting strategies.
- **Business Intelligence:** Interpreting analytical findings, identifying meaningful business insights and developing practical recommendations.
- **Failure Analysis:** Reviewing the proposed solution with AI assistance to identify potential failures, overlooked scenarios, edge cases and limitations.
- **Solution Refinement:** Evaluating suggested improvements and deciding which changes were relevant to the business objectives.
- **Validation & Verification:** Reviewing numerical results, data consistency, analytical accuracy and system reliability through established verification methods.
- **User Experience:** Defining dashboard requirements, evaluating visual clarity and ensuring that the application communicates meaningful insights effectively.

AI suggestions were reviewed against business requirements, data evidence and verification results before being accepted. The focus remained on developing a reliable, understandable and business-oriented solution.

### Where AI Helped

AI assistance was used as a supporting resource in the following areas:

- **Website Development:** Assistance with application features and interactive components.
- **UI/UX Design:** Suggestions for dashboard layouts, styling and visual improvements.
- **Data Visualization:** Assistance with chart presentation and readability.
- **Folder Organization:** Suggestions for maintaining a structured and organized repository.
- **Solution Review:** Identifying potential edge cases, failures and areas for improvement.
- **Development Support:** Assistance with debugging, selected analytical scripts, queries, testing and documentation.

AI served as a supporting tool for development, review and refinement, while the project's direction, design choices and acceptance of results were guided by human judgment.

### Where AI Was Wrong

Real mistakes, regressions, and misleading proposals caught during verification (no errors fabricated):

| ID | Category | Original AI Proposal / Issue | Independent Verification | Real Correction & Impact |
|---|---|---|---|---|
| **AJ-006** | CI / Packaging | `pip freeze` pinned Windows-only `pywinpty==3.1.2` in `requirements.txt`. | Inspected live GitHub Actions Ubuntu build log. | Split cross-platform `requirements.txt`, `requirements-dev.txt`, and `requirements-lock-win.txt` → green Ubuntu CI. |
| **AJ-007** | Data Linkage | Initial refund join matched exact `order_id` (`0 / 10,128` linked). | Inspected raw `order_id` format masks by status. | Discovered terminal `-R` suffix; strict regex strip linked `10,005 / 10,005` (100%) deduped refunds (`0` over-refunds). |
| **AJ-008** | Boundary Audit | Initial store-night grid used `MAX(ist_date)` across all rows (`2026-11-23`), inflating ledger to `912` nights. | Audited all `36` rows on `2026-11-23`. | Proved all `36` were trailing `REFUNDED` events (`0` delivered); true ledger = `896` store-nights (`INR 2,060,800`). |
| **AJ-014** | Analytical Guardrail | Night on-time % (`80.31%`) initially appeared to outperform Day (`66.58%`). | Checked `promised_minutes` and absolute thresholds (`≤10m/≤15m/≤20m`). | Caught `15m` vs `10m` SLA promise confounder: Day is faster at every common threshold (median `9.0m` vs `13.0m`). |
| **AJ-017** | Statistical Nuance | Nominal 95% bootstrap CI `[-13.87, -1.20]` disagreed with Holm-adjusted `p = 0.0814` on total contribution. | Recomputed raw Welch `p = 0.0204` vs 5-outcome Holm correction. | Reported both raw and Holm-adjusted results transparently instead of cherry-picking significance. |
| **AJ-019** | Copilot Safety | Initial copilot crashed on `-₹15` discount and missed `"described as profitable"`, plural `"phone numbers"`, and `fact_\w*` SQL regex. | Ran 49-case benchmark and adversarial `pytest` suite. | Added `ValueError` handling and tightened guardrails → `49/49` dev eval and `15/15` security tests PASS. |
| **AJ-022** | NLU Regression | Query normalizer rewrote singular `"order"` → `"orders"` and split `"CEO's"`, breaking prior passing cases. | Re-ran dev regression and unseen challenge benchmarks. | Fixed singular vocabulary and apostrophe handling while keeping frozen baselines honest. |
| **AJ-023** | Rendered UI & Chart | Automated `AppTest` missed header overlap, radio-circle styling, and a waterfall chart plotting `+INR 33.37L` downward. | Live rendered-browser DOM & screenshot audit across desktop/tablet/mobile viewports. | Fixed header clearance, scoped radio CSS, and forced `measures[0]="absolute"` on the financial bridge. |

### Verification & Reliability

- **Reconciliation & Data Trust (`M1`):** `13/13` SQL reconciliation assertions PASS, zero unresolved quarantined rows, `100%` refund parent linkage, exact `DECIMAL(18,2)` accounting, and idempotent pipeline runs.
- **Independent Business-Answer Validation (`M3`):** All `12/12` official SQL answers (`Q01`–`Q12`) independently recomputed in Pandas/NumPy reading curated Parquet directly (`AJ-013`, `abs_diff = 0.0` on every answer).
- **Statistical & Forecast Rigor (`M4` / `B2`):** Customer-clustered bootstrap, SRM and covariate-balance checks, Holm multiplicity adjustment, and expanding-window chronological backtesting (favoring parsimonious `moving_avg_7` over overfitting).
- **Automated Testing & CI:** Cross-platform `pytest` suite covering cleaning, timezones, refunds, warehouse contracts, unit economics, experiment inference, forecasting, simulator, AI security, retrieval, and UI navigation (92 tests passing).

### Ask NightOwl — AI Copilot Evaluation

*(This section evaluates the **in-app AI assistant**, separate from AI tools used during project development above.)*

- **Grounded Architecture:** Deterministic hybrid pipeline using **26 allowlisted analytical tools** (`outputs/ai_tool_catalog.json`), **36 BM25 lexical documentation chunks** (`ai/knowledge_base/chunks.json`), and strict security guardrails — zero arbitrary SQL execution and zero hallucinated financial numbers.
- **Multi-Tier Evaluation (Metrics Shown Above):**
  - **Dev regression (49 cases):** `49/49` (`100%`), including `15/15` adversarial security cases.
  - **Held-out first-pass (32 cases):** `20/32` (`62.5%`), frozen honest baseline (`outputs/ai_heldout_evaluation_summary.json`).
  - **Challenge first-pass (40 cases):** `35/40` (`87.5%`), with `100%` execution-status accuracy (`outputs/ai_challenge_evaluation_summary.json`).
- **Limitations & Safeguards:** Operates deterministically without requiring an external API key; abstains on unsupported/out-of-scope questions; uses lexical BM25 (not dense vector embeddings); exposes exact `tool_id`, `sql_ref`, evidence sources, and limitations on every answer.
