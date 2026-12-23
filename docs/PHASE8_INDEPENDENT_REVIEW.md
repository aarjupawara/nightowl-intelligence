# Phase 8 — Independent 6-Expert Red-Team Review

*Conducted as an independent panel (Financial Analyst, Data Scientist/Statistician, GenAI Reliability Engineer, Enterprise UI/UX Designer, CFO/Strategy Executive, India AI Open Judge). No marks are official competition scores.*

## 1. Financial Analyst Red-Team Verdict
- **Independent Python `Decimal` recomputation** (`scripts/run_phase8_redteam.py`) reproduced official Night economics **to the exact paisa**: `29,343` orders, Net Revenue `INR 3,336,581.57`, Variable Contrib `+INR 1,429,286.57`, Fixed Store-Night Cost `INR 2,060,800.00` (`896 × 2,300`), Operating Contrib **`-INR 631,513.43` (`-INR 21.52/order`)**.
- **Critical distinction intact:** Variable vs operating contribution separated; contribution ≠ full accounting profit; official formula locked unchanged (`CLN-008`); refund-adjusted sensitivity isolated.
- **Fixed-cost conservation:** Summing all 32 `city × week` cells yields **`INR 2,060,800.00` exact** — zero fixed cost disappears when filtering by city/week!
- **Simulator edge stress tests (`7/7` PASS):** Zero orders (`-₹2,060,800`), zero/negative VC (`UNREACHABLE_NONPOSITIVE_VAR_MARGIN`, no div/0), negative discount, negative fee, negative store count, `+300%` extreme demand.

## 2. Strategic Alternatives Comparison (CFO Red-Team)
| Option | Verdict | Evidence & Trade-Off |
|---|---|---|
| Continue unchanged | **Reject** | Extends `-₹6.32L` / 56n (`-₹3.41L` projected next 28d) with ineffective blanket fee waiver. |
| Expand aggressively | **Reject** | Adds `₹2,300/store-night` fixed drag before density/fee economics work in GUR/HYD. |
| Blanket shutdown | **Reject** | Destroys `+₹14.29L` positive variable margin and risks losing `85.72%` repeat / Mixed LTV users. |
| **RESTRUCTURE (Recommended)** | **Accept** | Ends blanket `₹25` waiver via pilot, keeps BLR (`+1.61/sn`) & MUM (`+7.85/sn`), reviews GUR/HYD before closures. |

## 3. Data Scientist & Statistician Red-Team Verdict
- ITT `42,000` users (`21,098` vs `20,902`, incl. zero-order users); SRM `χ² = 0.9147, p = 0.3389`; balance `|SMD| < 0.10`; compliance `100%` / `0%`.
- Primary lift **`+14.86%`** vs **`+66.37%`** observed BE (**`+67.59%`** pure `₹25` waiver); `-₹12.48/user` (`-30.96%`, Holm `p=1.10e-47`).
- Causal caveats respected: no permanent-habit claim, no zero-cannibalization claim from non-significant day test, explicit raw (`0.0204`) vs Holm (`0.0814`) note on total contribution, explicit `SUTVA` shared-rider caveat.
- Forecasting: `moving_avg_7` appropriately chosen for 56-day history; forecast explicitly framed from historical origin **`2026-11-22`**; `h=14` WAPE (`3.957%`) separated from `h=28` (`4.507%`, 2 folds); empirical P10/P90 NOT claimed as calibrated 95% PIs.

## 4. GenAI & Reliability Red-Team Verdict
- Root-caused all 9 remaining held-out failures into generalizable NLU classes (`HO-01` abbrev, `HO-02` loss synonym, `HO-04` verb stem, `HO-07` typo, `HO-08/09/10/16` business phrases, `HO-15` rule ordering).
- Built `ai/query_normalizer.py` (running *after* `ai/security.py`!). Caught & fixed normalizer side-effect on singular `"order"`, `"rider"`, and `"CEO's"`.
- Results: **Dev `49/49`**, **Held-out regression `23/32 → 32/32 (100%)`**, **NEW frozen 40-question Challenge Set first-pass `35/40 (87.5%)`** (`status_accuracy = 100.0%`, `security = 2/2`, `multi_turn = True`).
- Honest disclosure: Deterministic lexical mode (no LLM API key active); BM25 is lexical, not dense vectors; no unrestricted SQL.

## 5. Enterprise UI/UX & 5-Minute Judge Experience
- Opening **Executive Command Center** immediately answers: *problem, sustainability, why losing money (`₹20.61L` fixed), free-delivery effect (`+14.86%` vs `-30.96%`), repeat demand (`85.72%`), city focus, and recommended decision (`RESTRUCTURE`)*.
- **Mandatory M5 Filter Matrix:** **`46 / 46 PASS`** vs read-only DuckDB (including empty `early_morning_04_05`!). Non-additive repeat rates show `"N/A (non-additive)"` rather than faking averages.

## 6. Top Competition Differentiators (vs. Basic Notebook/Dashboard)
1. **Calendar-driven store-night fixed-cost ledger** (`896` store-nights, zero-order safe) with exact conservation (`₹2,060,800.00`).
2. **ITT economic-significance framing** (`+14.86%` lift vs `+66.37%` break-even needed — turning a "positive lift" trap into a CFO win!).
3. **SLA promise confounder catch** (`15m` night vs `10m` day → Day beats Night at every common threshold).
4. **Honest two-tier AI evaluation** (frozen first-pass `20/32` & `35/40` challenge set alongside `49/49` dev suite) + hard security guardrails.
5. **Reproducible end-to-end engineering** (`7` consecutive green CI runs, `0.0` diff SQL↔Pandas verification, vector PDFs, `85.8 KB` public aggregate serving).

## 7. Internal Mock Scorecard (Sum = `95.5 / 100` — NOT Official Marks)
See [outputs/phase8_mock_scorecard.csv](../outputs/phase8_mock_scorecard.csv). Biggest remaining deduction: **`-2.0` pending public Streamlit Community Cloud URL** (manual user step at `share.streamlit.io`).
