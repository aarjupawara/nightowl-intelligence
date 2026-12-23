# NightOwl Intelligence — Light Pastel Design System (Phase 8.5)

Implemented in [design_tokens.py](../dashboard/styles/design_tokens.py), [theme.css](../dashboard/styles/theme.css), [chart_theme.py](../dashboard/styles/chart_theme.py), and [ui_components.py](../dashboard/components/ui_components.py), paired with light [config.toml](../.streamlit/config.toml).

## Color Palette
| Role | Hex | Usage |
|---|---|---|
| Background canvas | `#F7F8FC` | Calm workspace backdrop |
| Card surface | `#FFFFFF` | KPI cards, hero banners, chart panels, expanders |
| Primary text | `#263247` | Headings, body, KPI numerals (high contrast) |
| Secondary text | `#64748B` | Subtitles, metadata, captions |
| Borders | `#DCE2EB` | Crisp subtle 1px card dividers |
| Lavender / Accent | `#A99BE8` / `#6250A5` | Primary brand mark, active nav pills, forecast/lift lines |
| Mint / Positive | `#A8DCC9` / `#287653` | Profitable / passed checks, positive delta text |
| Soft Rose / Negative | `#F2B8B5` / `#A63E45` | Operating loss, negative impact, blocked alerts |
| Sky Blue | `#A7C7ED` | Day window comparisons, secondary series |
| Amber / Warning | `#F5D6A0` / `#8F6018` | `RESTRUCTURE` banner, hypothetical caveats |
| Peach / Teal | `#F7C7AA` / `#83C5BE` | City series (`Gurugram`, `control` arm), frequency bars |

## Accessibility Rule
Pastel hues are **never** used alone to communicate positive/negative status — every status pairs a **sign (`+`/`−`), explicit text label, and accessible dark semantic ink (`#287653` / `#A63E45` / `#6250A5`)**.

## Typography
`Inter` & `Manrope` (with clean system fallbacks) — crisp 1.85rem hero title, 1.55rem tabular KPI values, 1.2rem question-oriented section titles, 0.84rem subtitles.
