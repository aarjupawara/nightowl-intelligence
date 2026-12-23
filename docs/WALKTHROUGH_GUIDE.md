# NightOwl Intelligence V7.0 — 20-Minute Judge Walkthrough Guide

This guide structures a clear, evidence-backed 20-minute technical walkthrough (worth 50% of competition evaluation). It focuses on *understanding and defending decisions* — not memorizing scripts.

## 20-Minute Timing Plan

| Time | Segment | Live Screen / File to Show | Key Proof Point |
|---|---|---|---|
| `0:00–2:00` | Business problem & executive headline | **Executive Command Center** (`docs/CFO_MEMO.pdf`) | **RESTRUCTURE:** Positive var margin (`+₹48.71/ord`) vs fixed cost (`₹20.61L`) → `-₹6.32L` operating loss. |
| `2:00–5:00` | Data cleaning & reconciliation (M1) | **Data Trust Center** (`src/cleaning/`, `outputs/cleaning_reconciliation.json`) | `340,249 = 1,133 + 2,569 + 900 + 0 + 316,981 + 8,661 + 10,005`; `100%` `-R` refund linkage; `13/13` SQL assertions PASS. |
| `5:00–8:00` | Financial methodology & fixed costs (M2) | **Financial Intelligence** (`fact_store_night_costs`, `Q06.sql`) | Combined `City × Hour Band × Week × Group` filters (`14/14` DuckDB parity); `896` store-nights × `₹2,300` = `₹2,060,800`. |
| `8:00–12:00` | Experiment design & interpretation (M4) | **Experiment Intelligence Lab** (`src/analytics/experiments.py`) | ITT `42,000` users, SRM `p=0.339`, `+14.86%` lift vs `+66.37%` BE needed, `-₹12.48/user`, W9 `+36.6%` → W16 `-0.03%`, Holm `p=0.0814` nuance. |
| `12:00–14:00` | Customer & operational intelligence | **Customer & Operational** pages (`outputs/delivery_sla_comparison.csv`) | `85.72%` repeat (`79.36%` 28d complete window); Day faster at all thresholds (`≤10m/≤15m/≤20m`) despite `15m` night promise. |
| `14:00–16:00` | Forecast & Decision Simulator (B2) | **Decision Intelligence Studio** (`src/forecasting/`, `src/decision_engine/`) | Coherent `moving_avg_7` (`h=14` WAPE `3.957%`, `h=28` `4.507%` over 2 folds); `14,152` base orders → `-₹3.41L` projected. |
| `16:00–18:00` | Ask NightOwl & AI Judgment (B3, M7) | **Ask NightOwl** (`ai/`, `docs/AI_JUDGMENT_SUMMARY.md`) | Live demo of `Q06`, scenario `+20%`, and a blocked `DROP TABLE` prompt; honest `20/32` unseen first-pass vs `49/49` dev eval. |
| `18:00–20:00` | CFO recommendation & limitations (M6) | **`docs/CFO_MEMO.pdf`** & `docs/LIMITATIONS.md` | End blanket `₹25` waiver via controlled pilot; prioritize BLR (`+1.61/sn`) & MUM (`+7.85/sn`); review GUR/HYD before closures. |

## Concise Technical Defense FAQ ("Why?")

1. **Why DuckDB?** In-process columnar SQL engine; zero server overhead; handles 340k rows in ~4s and `<100 MB` RAM on a 7.65 GB laptop; produces directly reproducible SQL (`Q01.sql`–`Q12.sql`).
2. **Why Pandas too?** Used for *independent* cross-verification of SQL answers (`0.0` abs_diff on all 12!), bootstrap statistics, and compact dashboard cubes.
3. **Why ITT (Intention-to-Treat)?** Preserves randomization across all `42,000` assigned users (including zero-order users); avoids post-treatment selection bias from filtering to active buyers or promo users.
4. **Why customer-clustered bootstrap?** Repeated orders from the same customer are correlated. Using `customer_id` as the resampling unit (`B=3,000`) gives valid ratio/skewed-metric CIs.
5. **Why Holm correction?** Controls family-wise error rate across multiple exploratory outcomes (e.g., 5 spillover outcomes: `EXP_TOTAL_VAR_CONTRIB_USER` raw `p=0.0204` vs Holm `p=0.0814`).
6. **Why `moving_avg_7` instead of ML/DL?** With only 56 daily post-launch observations, deep learning overfits. `moving_avg_7` tied or beat `trend_weekday_ols` and `ses` on rolling-origin `h=14` & `h=28` backtests.
7. **Why BM25 instead of vector DB?** Lightweight, deterministic, zero-cost lexical retrieval (`rank-bm25`, `100%` hit@1 on curated queries) with a `BM25Plus` guard for small corpora.
8. **Why deterministic numerical tools?** LLMs must *never* become the source of financial truth. All numbers come from approved allowlisted Python/SQL tools.
9. **Why no unrestricted text-to-SQL?** Eliminates SQL injection, DDL/DML accidents, schema hallucination, and unauthorized row/PII exports.
10. **Why a separate store-night ledger?** Fixed `₹2,300` store-night cost occurs even on zero-order nights; driving it from a calendar grid (`16 × 56 = 896`) prevents hiding empty-night losses.
11. **Why no automatic store closures?** Source data lacks lease avoidability, customer coordinates, and inter-store distance; closure simulations (`+₹17.4k..+₹102.9k`) are explicitly `UNVERIFIED`.
12. **Why is contribution ≠ accounting profit?** Corporate overhead, CAC, payment fees, and refund recovery splits are absent from the source dataset.

## Likely Judge Challenges & Honest Answers
- *"Isn't Night faster because on-time % is 80.3% vs 66.6%?"* → No! Night uses a 15-minute promise vs 10 minutes by day. Day is faster at every common absolute threshold (`≤10m`: `66.6%` vs `28.4%`; `≤15m`: `96.8%` vs `80.3%`).
- *"Does the 49/49 AI score mean your bot handles anything?"* → No — that's our dev regression suite! On our **unseen 32-question held-out set**, first-pass was **`20/32 (62.5%)`** (`93.75%` status accuracy, `4/4` injections blocked), proving lexical routing misses creative paraphrases/typos and falls back to BM25 cleanly.
- *"Is `-₹524,050` real money Zippto lost?"* → No — it is the hypothetical contrast if all 42,000 assigned users received free delivery vs control (`-₹12.48 × 42,000`).
