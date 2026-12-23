# Dashboard Information Architecture (Phase 8.5)

## Top Horizontal Navigation (7 Primary Destinations)
1. **Overview** — 1-minute executive briefing: `RESTRUCTURE` banner, 6 core Night KPIs, 5 question-oriented story sections with click-to-drill-down city bar & *Explore Details →* navigation.
2. **Business Answers** — Complete `Q01`–`Q12` workspace grouped into 5 business categories, search, jump pills, Prev/Next, visible direct answer hero card, custom pastel chart, insights, and expandable SQL/Pandas checks.
3. **Analytics** *(6 crisp pill sub-tabs)*:
   - *Financial Intelligence* — Global 5-filter toolbar (`City × Time Window × Hour Band × Week × Experiment Group`), waterfall bridge, city-hour heatmap, store bubble chart, break-even bars, refund sensitivity.
   - *City Intelligence* — Dedicated profiles for Bengaluru, Mumbai, Gurugram, Hyderabad + **Store Decision Quadrant** & store drill-down.
   - *Comparison Workspace* — Night vs. Day, City vs. City, Free Delivery vs. Control, Week vs. Week with safe `%` delta rules & CSV export.
   - *Experiment Intelligence* — Plain-language headline first, growth achieved vs. required, weekly CI trend, forest plot, Love plot, collapsed Holm/SUTVA details.
   - *Customer Intelligence* — Segment KPIs, cohort heatmap (blank incomplete windows), new vs. returning bars, frequency distribution, collapsed segment tables.
   - *Operational Intelligence* — Prominent SLA confounder hero (`15m` vs `10m`), common-threshold bars, cancellation heatmap, refund-by-delay bars, observed rider workload.
4. **Decision Studio** — Two-column scenario workspace with 5 quick strategy presets, live sliders, impact comparison, sensitivity tornado, break-even chart, store-closure & capacity helpers, recommendation cards.
5. **Bonus Insights** (*"Beyond the Questions"*) — Dedicated showcase for **Bonus 1** (Daytime Behaviour), **Bonus 2** (4-Week Demand Forecast), and **Bonus 3** (Ask the Data AI) with direct jump button to Ask AI.
6. **Ask AI** — Clean pastel `Ask NightOwl` workspace with suggestion cards, verified metric cards, inline pastel charts, follow-up buttons & expandable SQL/evidence.
7. **Reports** *(4 crisp pill sub-tabs)*:
   - *CFO Memo & Downloads* — Downloadable 1-page `CFO_MEMO.pdf`, 9-page `ANALYSIS_REPORT.pdf`, CSVs & key takeaway preview.
   - *Data Trust Center* — M1 KPIs, reconciliation waterfall, duplicate/UTC/refund-linkage charts & collapsed audit tables.
   - *AI Judgment & Evaluation* — `AJ-001`–`AJ-022` summary & multi-tier evaluation KPIs.
   - *Limitations & Methodology* — Honest boundaries & 20-minute walkthrough guide.

*(Collapsed sidebar retains a clean "Quick Jump" radio for power users and 100% AppTest backward compatibility.)*
