"""Reproducible ReportLab PDF generator for NightOwl Intelligence submission reports.

Upgraded publication typography (Segoe UI + Consolas with native INR rupee & math glyphs,
graceful fallback to Helvetica/Courier when Windows system fonts are unavailable):
1. docs/CFO_MEMO.pdf        — Exactly 1-page A4 Executive CFO Decision Memo (M6)
2. docs/ANALYSIS_REPORT.pdf — Spacious, executive-grade A4 Final Analytical Report (M1–M7, B1–B3)

Note: docs/OFFICIAL_BUSINESS_ANSWERS.pdf is preserved unchanged unless --include-answers is passed.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import pandas as pd
from reportlab.graphics.charts.barcharts import HorizontalBarChart, VerticalBarChart
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as pdfcanvas
from reportlab.platypus import (
    Flowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT = REPO_ROOT / "outputs"
DOCS = REPO_ROOT / "docs"
SQL_DIR = REPO_ROOT / "sql" / "business_questions"

# NightOwl Pastel-Corporate Print Palette
DEEP_NAVY = colors.HexColor("#131C2E")
NAVY = colors.HexColor("#1E293B")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748B")
INDIGO = colors.HexColor("#5B4B9E")
INDIGO_SOFT = colors.HexColor("#EEF0FB")
TEAL = colors.HexColor("#0F766E")
TEAL_SOFT = colors.HexColor("#ECFEFF")
SKY_SOFT = colors.HexColor("#EFF6FF")
SKY_ACC = colors.HexColor("#2563EB")
EMERALD = colors.HexColor("#15803D")
EMERALD_SOFT = colors.HexColor("#F0FDF4")
RED = colors.HexColor("#B91C1C")
RED_SOFT = colors.HexColor("#FEF2F2")
AMBER = colors.HexColor("#B45309")
AMBER_FILL = colors.HexColor("#D97706")
AMBER_SOFT = colors.HexColor("#FEF3C7")
LIGHT_BG = colors.HexColor("#F8FAFC")
ROW_ALT = colors.HexColor("#F3F5FA")
BORDER = colors.HexColor("#CBD5E1")
GRID_LINE = colors.HexColor("#E2E8F0")

# ---------------------------------------------------------------------------
# Font Registration (native ₹, −, ≤, ≥, ×, →, χ support with cross-platform fallback)
# ---------------------------------------------------------------------------

def _register_fonts() -> tuple[str, str, str, str, str, bool]:
    win_fonts = Path(r"C:\Windows\Fonts")
    candidates = [
        (
            win_fonts / "segoeui.ttf",
            win_fonts / "segoeuib.ttf",
            win_fonts / "segoeuii.ttf",
            win_fonts / "segoeuiz.ttf",
            win_fonts / "consola.ttf",
        ),
        (
            win_fonts / "arial.ttf",
            win_fonts / "arialbd.ttf",
            win_fonts / "ariali.ttf",
            win_fonts / "arialbi.ttf",
            win_fonts / "consola.ttf",
        ),
    ]
    for reg, bld, ita, bi, mono in candidates:
        if all(p.exists() for p in (reg, bld, ita, bi, mono)):
            pdfmetrics.registerFont(TTFont("NO_SANS", str(reg)))
            pdfmetrics.registerFont(TTFont("NO_SANS_B", str(bld)))
            pdfmetrics.registerFont(TTFont("NO_SANS_I", str(ita)))
            pdfmetrics.registerFont(TTFont("NO_SANS_BI", str(bi)))
            pdfmetrics.registerFont(TTFont("NO_MONO", str(mono)))
            pdfmetrics.registerFontFamily(
                "NO_SANS",
                normal="NO_SANS",
                bold="NO_SANS_B",
                italic="NO_SANS_I",
                boldItalic="NO_SANS_BI",
            )
            return ("NO_SANS", "NO_SANS_B", "NO_SANS_I", "NO_SANS_BI", "NO_MONO", True)
    return ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Helvetica-BoldOblique", "Courier", False)


F_SANS, F_BOLD, F_ITAL, F_BI, F_MONO, HAS_UNICODE = _register_fonts()
CUR = "₹" if HAS_UNICODE else "INR "
MINUS = "−" if HAS_UNICODE else "-"
LE = "≤" if HAS_UNICODE else "<="
GE = "≥" if HAS_UNICODE else ">="
ARROW = "→" if HAS_UNICODE else "->"
MULT = "×" if HAS_UNICODE else "x"
CHI = "χ²" if HAS_UNICODE else "chi2"


def _xml_escape(text: str) -> str:
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _fmt_inr(val: float, decimals: int = 0, signed: bool = False) -> str:
    if val < 0:
        return f"{MINUS}{CUR}{abs(val):,.{decimals}f}"
    sign = "+" if signed and val > 0 else ""
    return f"{sign}{CUR}{val:,.{decimals}f}"


def _fmt_lakh(val: float, signed: bool = False) -> str:
    if val < 0:
        return f"{MINUS}{CUR}{abs(val) / 1e5:.2f} lakh"
    sign = "+" if signed and val > 0 else ""
    return f"{sign}{CUR}{val / 1e5:.2f} lakh"


def _load_data() -> dict[str, Any]:
    return {
        "nd": pd.read_csv(OUT / "unit_economics_night_day.csv").set_index("day_night_label"),
        "city": pd.read_csv(OUT / "unit_economics_by_city.csv"),
        "hr": pd.read_csv(OUT / "unit_economics_by_hour.csv"),
        "wf": pd.read_csv(OUT / "financial_waterfall.csv"),
        "ba": pd.read_csv(OUT / "business_answers.csv"),
        "ba_ver": pd.read_csv(OUT / "final_business_answer_verification.csv").set_index("question_id"),
        "rec": json.loads((OUT / "cleaning_reconciliation.json").read_text(encoding="utf-8")),
        "exp_res": pd.read_csv(OUT / "experiment_results.csv"),
        "exp_ec": pd.read_csv(OUT / "experiment_economic_impact.csv"),
        "exp_wk": pd.read_csv(OUT / "experiment_weekly_effects.csv"),
        "exp_val": json.loads((OUT / "experiment_validity.json").read_text(encoding="utf-8")),
        "spill_itt": pd.read_csv(OUT / "daytime_spillover_itt.csv"),
        "spill_obs": pd.read_csv(OUT / "daytime_spillover.csv"),
        "ret": pd.read_csv(OUT / "customer_retention.csv"),
        "promo_ret": pd.read_csv(OUT / "promotion_retention.csv"),
        "sla": pd.read_csv(OUT / "delivery_sla_comparison.csv"),
        "ops": pd.read_csv(OUT / "operational_summary.csv"),
        "store_prof": pd.read_csv(OUT / "store_profitability.csv"),
        "fc_fin": pd.read_csv(OUT / "forecast_financial_scenarios.csv"),
        "fc_meta": json.loads((OUT / "forecast_metadata.json").read_text(encoding="utf-8")),
        "fc_comp": pd.read_csv(OUT / "forecast_model_comparison.csv"),
        "fc_daily": pd.read_csv(OUT / "forecast_daily.csv"),
        "be": pd.read_csv(OUT / "break_even_summary.csv"),
        "sens": pd.read_csv(OUT / "sensitivity_analysis.csv"),
        "ai_eval": json.loads((OUT / "ai_evaluation_summary.json").read_text(encoding="utf-8")),
        "ai_ho": json.loads((OUT / "ai_heldout_evaluation_summary.json").read_text(encoding="utf-8")),
        "ai_post": json.loads((OUT / "ai_heldout_postfix_summary.json").read_text(encoding="utf-8")),
        "ai_ch": json.loads((OUT / "ai_challenge_evaluation_summary.json").read_text(encoding="utf-8")),
    }


def _make_numbered_canvas(header_left: str, header_right: str, footer_left: str):
    """Canvas subclass printing accurate 'Page X of Y' footers on A4 portrait."""
    class _NumberedCanvas(pdfcanvas.Canvas):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._saved_page_states: list[dict[str, Any]] = []

        def showPage(self):
            self._saved_page_states.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total_pages = len(self._saved_page_states)
            for state in self._saved_page_states:
                self.__dict__.update(state)
                self._draw_chrome(total_pages)
                super().showPage()
            super().save()

        def _draw_chrome(self, total_pages: int):
            w, h = A4
            m = 20 * mm
            if self._pageNumber == 1:
                # Keep cover clean with subtle bottom identifier only
                self.saveState()
                self.setFont(F_SANS, 9)
                self.setFillColor(MUTED)
                self.drawString(m, 11 * mm, footer_left)
                self.drawRightString(w - m, 11 * mm, f"Page {self._pageNumber} of {total_pages}")
                self.restoreState()
                return
            self.saveState()
            self.setStrokeColor(BORDER)
            self.setLineWidth(0.55)
            self.line(m, h - 14.5 * mm, w - m, h - 14.5 * mm)
            self.setFont(F_SANS, 9)
            self.setFillColor(MUTED)
            self.drawString(m, h - 12 * mm, header_left)
            self.drawRightString(w - m, h - 12 * mm, header_right)
            self.line(m, 14.5 * mm, w - m, 14.5 * mm)
            self.setFont(F_SANS, 9.2)
            self.drawString(m, 10.2 * mm, footer_left)
            self.drawRightString(w - m, 10.2 * mm, f"Page {self._pageNumber} of {total_pages}")
            self.restoreState()

    return _NumberedCanvas


class _SectionMarker(Flowable):
    """Zero-height flowable recording exact rendered page numbers for Table of Contents."""
    def __init__(self, key: str, registry: dict[str, int]):
        super().__init__()
        self.key = key
        self.registry = registry
        self.width = 0
        self.height = 0

    def draw(self):
        self.registry[self.key] = self.canv.getPageNumber()


def _report_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "cov_eyebrow": ParagraphStyle("cov_eyebrow", parent=base["Normal"], fontName=F_BOLD, fontSize=10.5, textColor=colors.HexColor("#A5B4FC"), leading=14),
        "cov_title": ParagraphStyle("cov_title", parent=base["Normal"], fontName=F_BOLD, fontSize=30, textColor=colors.white, leading=36),
        "cov_sub": ParagraphStyle("cov_sub", parent=base["Normal"], fontName=F_SANS, fontSize=16, textColor=colors.HexColor("#E2E8F0"), leading=22),
        "cov_desc": ParagraphStyle("cov_desc", parent=base["Normal"], fontName=F_SANS, fontSize=11.5, textColor=colors.HexColor("#CBD5E1"), leading=17),
        "h1": ParagraphStyle("h1", parent=base["Heading1"], fontName=F_BOLD, fontSize=20, textColor=DEEP_NAVY, spaceBefore=20, spaceAfter=8, leading=25, keepWithNext=True),
        "h1_top": ParagraphStyle("h1_top", parent=base["Heading1"], fontName=F_BOLD, fontSize=20, textColor=DEEP_NAVY, spaceBefore=2, spaceAfter=8, leading=25, keepWithNext=True),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontName=F_BOLD, fontSize=14.5, textColor=INDIGO, spaceBefore=15, spaceAfter=6, leading=19, keepWithNext=True),
        "h3": ParagraphStyle("h3", parent=base["Heading3"], fontName=F_BOLD, fontSize=12, textColor=DEEP_NAVY, spaceBefore=10, spaceAfter=4, leading=16, keepWithNext=True),
        "tag": ParagraphStyle("tag", parent=base["Normal"], fontName=F_BOLD, fontSize=10, textColor=INDIGO, leading=14, spaceAfter=8, keepWithNext=True),
        "body": ParagraphStyle("body", parent=base["Normal"], fontName=F_SANS, fontSize=11.5, textColor=SLATE, leading=16.2, spaceAfter=8.5),
        "bullet": ParagraphStyle("bullet", parent=base["Normal"], fontName=F_SANS, fontSize=11.5, textColor=SLATE, leading=16.0, leftIndent=14, firstLineIndent=-9, spaceAfter=5),
        "caption": ParagraphStyle("caption", parent=base["Normal"], fontName=F_ITAL, fontSize=10, textColor=MUTED, leading=13.5, spaceBefore=4, spaceAfter=14),
        "kpi_lbl": ParagraphStyle("kpi_lbl", parent=base["Normal"], fontName=F_BOLD, fontSize=9, textColor=MUTED, leading=12),
        "kpi_val": ParagraphStyle("kpi_val", parent=base["Normal"], fontName=F_BOLD, fontSize=17.5, textColor=DEEP_NAVY, leading=22),
        "kpi_sub": ParagraphStyle("kpi_sub", parent=base["Normal"], fontName=F_SANS, fontSize=9.5, textColor=SLATE, leading=12.5),
        "code": ParagraphStyle("code", parent=base["Normal"], fontName=F_MONO, fontSize=9.2, textColor=DEEP_NAVY, leading=12.2),
        "th": ParagraphStyle("th", parent=base["Normal"], fontName=F_BOLD, fontSize=10.5, textColor=colors.white, leading=13.5),
        "th_r": ParagraphStyle("th_r", parent=base["Normal"], fontName=F_BOLD, fontSize=10.5, textColor=colors.white, leading=13.5, alignment=2),
        "td": ParagraphStyle("td", parent=base["Normal"], fontName=F_SANS, fontSize=10.2, textColor=SLATE, leading=13.5),
        "td_r": ParagraphStyle("td_r", parent=base["Normal"], fontName=F_SANS, fontSize=10.2, textColor=SLATE, leading=13.5, alignment=2),
        "td_b": ParagraphStyle("td_b", parent=base["Normal"], fontName=F_BOLD, fontSize=10.2, textColor=DEEP_NAVY, leading=13.5),
        "td_br": ParagraphStyle("td_br", parent=base["Normal"], fontName=F_BOLD, fontSize=10.2, textColor=DEEP_NAVY, leading=13.5, alignment=2),
    }


def _section_rule(width_mm: float = 170) -> Table:
    t = Table([[""]], colWidths=[width_mm * mm], rowHeights=[2.2])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), INDIGO),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return t


def _callout(html_text: str, st: dict[str, ParagraphStyle], width_mm: float = 170, bg=INDIGO_SOFT, accent=INDIGO, pad: float = 10) -> Table:
    tbl = Table([[Paragraph(html_text, ParagraphStyle("cb", parent=st["body"], spaceAfter=0))]], colWidths=[width_mm * mm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("LINEBEFORE", (0, 0), (0, -1), 4.0, accent),
        ("LEFTPADDING", (0, 0), (-1, -1), pad + 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), pad),
        ("TOPPADDING", (0, 0), (-1, -1), pad),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
    ]))
    return tbl


def _styled_table(
    rows: list[list[Any]],
    col_widths_mm: list[float],
    st: dict[str, ParagraphStyle],
    align_right_cols: tuple[int, ...] = (),
    bold_rows: tuple[int, ...] = (),
    row_bg_overrides: dict[int, Any] | None = None,
    font_size: float = 10.2,
    hdr_font_size: float = 10.5,
    pad_v: float = 5.5,
    pad_h: float = 6.0,
) -> Table:
    th_l = ParagraphStyle("th_c", parent=st["th"], fontSize=hdr_font_size, leading=hdr_font_size + 3)
    th_r = ParagraphStyle("th_rc", parent=st["th_r"], fontSize=hdr_font_size, leading=hdr_font_size + 3)
    td_l = ParagraphStyle("td_c", parent=st["td"], fontSize=font_size, leading=font_size + 3.4)
    td_r = ParagraphStyle("td_rc", parent=st["td_r"], fontSize=font_size, leading=font_size + 3.4)
    td_bl = ParagraphStyle("td_bc", parent=st["td_b"], fontSize=font_size, leading=font_size + 3.4)
    td_br = ParagraphStyle("td_brc", parent=st["td_br"], fontSize=font_size, leading=font_size + 3.4)

    wrapped: list[list[Any]] = []
    for r_i, row in enumerate(rows):
        new_row = []
        for c_i, val in enumerate(row):
            if isinstance(val, Paragraph):
                new_row.append(val)
            elif r_i == 0:
                new_row.append(Paragraph(_xml_escape(str(val)), th_r if c_i in align_right_cols else th_l))
            elif r_i in bold_rows:
                new_row.append(Paragraph(_xml_escape(str(val)), td_br if c_i in align_right_cols else td_bl))
            else:
                new_row.append(Paragraph(_xml_escape(str(val)), td_r if c_i in align_right_cols else td_l))
        wrapped.append(new_row)

    tbl = Table(wrapped, colWidths=[w * mm for w in col_widths_mm], repeatRows=1, splitByRow=1)
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), DEEP_NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), pad_h),
        ("RIGHTPADDING", (0, 0), (-1, -1), pad_h),
        ("TOPPADDING", (0, 0), (-1, -1), pad_v),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad_v),
    ]
    if row_bg_overrides:
        for r_idx, clr in row_bg_overrides.items():
            cmds.append(("BACKGROUND", (0, r_idx), (-1, r_idx), clr))
    tbl.setStyle(TableStyle(cmds))
    return tbl


def _kpi_grid(cards: list[tuple[str, str, str, Any, Any]], st: dict[str, ParagraphStyle], width_mm: float = 170) -> Table:
    """Render 2-per-row or 4-per-row executive KPI highlight cards."""
    n = len(cards)
    cols = 2 if n in (2, 4) else n
    rows_out: list[list[Any]] = []
    col_w = (width_mm - (cols - 1) * 4) / cols
    widths: list[float] = []
    for c in range(cols):
        widths.append(col_w * mm)
        if c < cols - 1:
            widths.append(4 * mm)

    for i in range(0, n, cols):
        row_cells = []
        chunk = cards[i:i + cols]
        for j, (lbl, val, sub, val_clr, acc_clr) in enumerate(chunk):
            inner = Table(
                [[Paragraph(lbl.upper(), st["kpi_lbl"])],
                 [Paragraph(f"<font color='{val_clr}'>{val}</font>", st["kpi_val"])],
                 [Paragraph(sub, st["kpi_sub"])]],
                colWidths=[col_w * mm],
            )
            inner.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                ("LINEABOVE", (0, 0), (-1, 0), 3.0, acc_clr),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (0, 0), 7),
                ("BOTTOMPADDING", (0, 0), (0, 0), 1),
                ("TOPPADDING", (0, 1), (0, 1), 1),
                ("BOTTOMPADDING", (0, 1), (0, 1), 2),
                ("TOPPADDING", (0, 2), (0, 2), 0),
                ("BOTTOMPADDING", (0, 2), (0, 2), 7),
            ]))
            row_cells.append(inner)
            if j < cols - 1:
                row_cells.append("")
        rows_out.append(row_cells)
        if i + cols < n:
            rows_out.append([""] * len(widths))

    outer = Table(rows_out, colWidths=widths)
    outer.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return outer


def _wrap_sql(sql_text: str, max_len: int = 76) -> str:
    out: list[str] = []
    for line in sql_text.splitlines():
        if len(line) <= max_len:
            out.append(line)
            continue
        words = line.split(" ")
        cur = ""
        prefix = "-- " if line.lstrip().startswith("--") else "    "
        for w in words:
            cand = w if not cur else f"{cur} {w}"
            if len(cand) <= max_len:
                cur = cand
            else:
                out.append(cur)
                cur = prefix + w
        if cur:
            out.append(cur)
    return "\n".join(out)


def _sql_block(sql_text: str, st: dict[str, ParagraphStyle], width_mm: float = 170) -> Table:
    wrapped = _wrap_sql(sql_text.strip(), max_len=74)
    escaped = _xml_escape(wrapped).replace("\n", "<br/>").replace("  ", "&nbsp;&nbsp;")
    box = Table([[Paragraph(escaped, st["code"])]], colWidths=[width_mm * mm])
    box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
        ("LINEBEFORE", (0, 0), (0, -1), 3.0, INDIGO),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return box


# ---------------------------------------------------------------------------
# Large, High-Legibility Vector Charts (ReportLab Drawings, 13pt titles / 10pt axes)
# ---------------------------------------------------------------------------

def _chart_cleaning_funnel(rec: dict[str, Any], width: float = 480, height: float = 148) -> Drawing:
    rr = rec["row_reconciliation"]
    items = [
        ("Raw orders.csv", rr["raw_orders"], INDIGO),
        ("After dedup (-3,702)", rr["raw_orders"] - rr["total_duplicates_removed"], colors.HexColor("#7C6FD0")),
        ("After test excl. (-900)", rr["retained_total"], TEAL),
        ("Retained DELIVERED", rr["retained_delivered"], EMERALD),
    ]
    d = Drawing(width, height)
    d.add(String(2, height - 16, "Data Cleaning Flow: Raw Rows to Verified Delivered Orders", fontName=F_BOLD, fontSize=12.8, fillColor=DEEP_NAVY))
    plot_x, plot_y, plot_w, plot_h = 148, 16, width - 258, height - 46
    max_v = rr["raw_orders"]
    slot_h = plot_h / len(items)
    bh = slot_h * 0.58
    for idx, (lbl, val, clr) in enumerate(reversed(items)):
        cy = plot_y + (idx + 0.5) * slot_h
        bw = max(6.0, (val / max_v) * plot_w)
        d.add(Rect(plot_x, cy - bh / 2, bw, bh, fillColor=clr, strokeColor=None))
        d.add(String(2, cy - 3.5, lbl, fontName=F_SANS, fontSize=10, fillColor=SLATE))
        pct = 100.0 * val / max_v
        d.add(String(plot_x + bw + 8, cy - 3.5, f"{val:,} ({pct:.1f}%)", fontName=F_BOLD, fontSize=9.8, fillColor=DEEP_NAVY))
    return d


def _chart_night_vs_day(nd: pd.DataFrame, width: float = 480, height: float = 205) -> Drawing:
    d = Drawing(width, height)
    d.add(String(2, height - 16, f"Contribution per Order: Day vs. Night ({CUR})", fontName=F_BOLD, fontSize=12.8, fillColor=DEEP_NAVY))
    bc = VerticalBarChart()
    bc.x = 56
    bc.y = 38
    bc.width = width - 86
    bc.height = height - 74
    day_cpo = float(nd.loc["Day", "contribution_per_order_inr"])
    night_vc = float(nd.loc["Night", "variable_contribution_inr"]) / float(nd.loc["Night", "delivered_orders"])
    night_op = float(nd.loc["Night", "contribution_per_order_inr"])
    bc.data = [[round(day_cpo, 2), round(night_vc, 2), round(night_op, 2)]]
    bc.categoryAxis.categoryNames = ["Day (Operating)", "Night (Variable)", "Night (Operating)"]
    bc.categoryAxis.labelAxisMode = "low"
    bc.categoryAxis.labels.fontName = F_SANS
    bc.categoryAxis.labels.fontSize = 10.2
    bc.categoryAxis.labels.boxAnchor = "n"
    bc.categoryAxis.labels.dy = -9
    bc.valueAxis.labels.fontName = F_SANS
    bc.valueAxis.labels.fontSize = 9.8
    bc.valueAxis.valueMin = -45
    bc.valueAxis.valueMax = 125
    bc.valueAxis.valueStep = 40
    bc.bars[(0, 0)].fillColor = TEAL
    bc.bars[(0, 1)].fillColor = EMERALD
    bc.bars[(0, 2)].fillColor = RED
    bc.barLabelFormat = "%+.2f"
    bc.barLabels.fontName = F_BOLD
    bc.barLabels.fontSize = 10
    bc.barLabels.nudge = 9
    d.add(bc)
    return d


def _chart_waterfall(wf_df: pd.DataFrame, width: float = 480, height: float = 232) -> Drawing:
    wn = wf_df[wf_df["day_night_label"] == "Night"].sort_values("step_order").reset_index(drop=True)
    net_rev_rows = wn[wn["line_item"].str.contains("Official Net|Net Revenue", case=False, na=False)]
    start_idx = int(net_rev_rows.index[0]) if not net_rev_rows.empty else 0
    wn = wn.iloc[start_idx:].reset_index(drop=True)
    d = Drawing(width, height)
    d.add(String(2, height - 16, f"Night Contribution Bridge: Net Revenue to Operating Loss ({CUR} Lakhs, 56 Nights)", fontName=F_BOLD, fontSize=12.2, fillColor=DEEP_NAVY))
    n = len(wn)
    plot_x, plot_y, plot_w, plot_h = 52, 42, width - 72, height - 80
    min_v, max_v = -12.0, 44.0

    def _y(v: float) -> float:
        return plot_y + (v - min_v) / (max_v - min_v) * plot_h

    for tick in (-10, 0, 10, 20, 30, 40):
        ty = _y(tick)
        d.add(Line(plot_x, ty, plot_x + plot_w, ty, strokeColor=SLATE if tick == 0 else GRID_LINE, strokeWidth=1.0 if tick == 0 else 0.5))
        d.add(String(plot_x - 36, ty - 3.2, f"{tick}L", fontSize=9.2, fontName=F_SANS, fillColor=MUTED))
    bar_w = plot_w / n * 0.54
    running = 0.0
    for i, r in wn.iterrows():
        val = float(r["amount_inr"]) / 1e5
        meas = str(r["measure"])
        cx = plot_x + (i + 0.5) * (plot_w / n)
        if i == 0:
            y0, y1 = 0.0, val
            clr = EMERALD
            running = val
            lbl = f"{val:.2f}L"
        elif meas == "total":
            y0, y1 = min(0.0, val), max(0.0, val)
            clr = INDIGO
            running = val
            lbl = f"{val:+.2f}L"
        else:
            y0, y1 = min(running, running + val), max(running, running + val)
            clr = EMERALD if val >= 0 else RED
            running += val
            lbl = f"{val:+.2f}L"
        ry0, ry1 = _y(y0), _y(y1)
        d.add(Rect(cx - bar_w / 2, ry0, bar_w, max(2.0, ry1 - ry0), fillColor=clr, strokeColor=None))
        d.add(String(cx - 18, ry1 + 5, lbl, fontSize=8.8, fontName=F_BOLD, fillColor=DEEP_NAVY))
        raw_lbl = str(r["line_item"]).replace("\u20b9", "").replace("Official Net Revenue", "Net Revenue").replace("Variable Contribution", "Var. Contrib").replace("Operating Contribution", "Op. Contrib").replace("Store-Night Fixed", "Fixed Cost").replace("Less: ", "").replace("Cost", "").strip()
        short_lbl = raw_lbl[:13]
        d.add(String(cx - 28, plot_y - 17, short_lbl, fontSize=8.7, fontName=F_SANS, fillColor=SLATE))
    return d


def _chart_city_breakeven(be_df: pd.DataFrame, width: float = 480, height: float = 185) -> Drawing:
    sub = be_df[be_df["scope"] != "COMPANY"].sort_values("required_volume_increase_pct", ascending=True)
    d = Drawing(width, height)
    d.add(String(2, height - 16, "Additional Orders Needed to Reach Break-Even by City (%)", fontName=F_BOLD, fontSize=12.6, fillColor=DEEP_NAVY))
    plot_x, plot_y, plot_w, plot_h = 88, 22, width - 166, height - 50
    max_v = 122.0
    slot_h = plot_h / len(sub)
    bh = slot_h * 0.56
    for i, (_, r) in enumerate(sub.iterrows()):
        v = float(r["required_volume_increase_pct"])
        cy = plot_y + (i + 0.5) * slot_h
        bw = max(3.0, (v / max_v) * plot_w)
        clr = EMERALD if v < 10 else (AMBER_FILL if v < 30 else RED)
        d.add(Rect(plot_x, cy - bh / 2, bw, bh, fillColor=clr, strokeColor=None))
        d.add(String(4, cy - 3.5, str(r["scope"]), fontName=F_BOLD, fontSize=10.2, fillColor=SLATE))
        d.add(String(plot_x + bw + 8, cy - 3.5, f"+{v:.2f}% (+{int(r['additional_orders_needed']):,})", fontName=F_BOLD, fontSize=9.4, fillColor=clr))
    return d


def _chart_exp_comparison(exp_ec: pd.DataFrame, width: float = 480, height: float = 195, compact: bool = False) -> Drawing:
    row = exp_ec.iloc[0]
    title_sz = 9.0 if compact else 12.6
    lbl_sz = 7.8 if compact else 10.0
    val_sz = 7.6 if compact else 9.8
    d = Drawing(width, height)
    d.add(String(2, height - (12 if compact else 16), "Free-Delivery ITT: Lift vs. Economics (%)", fontName=F_BOLD, fontSize=title_sz, fillColor=DEEP_NAVY))
    bc = VerticalBarChart()
    bc.x = 34 if compact else 54
    bc.y = 26 if compact else 38
    bc.width = width - (48 if compact else 80)
    bc.height = height - (46 if compact else 74)
    vals = [round(float(row["observed_freq_lift_pct"]), 2), round(float(row["required_break_even_lift_pct"]), 2), -30.96]
    bc.data = [vals]
    bc.categoryAxis.categoryNames = ["Obs. Lift", "BE Needed", "VC/User"]
    bc.categoryAxis.labelAxisMode = "low"
    bc.categoryAxis.labels.fontName = F_SANS
    bc.categoryAxis.labels.fontSize = lbl_sz
    bc.categoryAxis.labels.boxAnchor = "n"
    bc.categoryAxis.labels.dy = -6 if compact else -9
    bc.valueAxis.labels.fontName = F_SANS
    bc.valueAxis.labels.fontSize = lbl_sz - 0.5
    bc.valueAxis.valueMin = -48
    bc.valueAxis.valueMax = 84
    bc.valueAxis.valueStep = 25
    bc.bars[(0, 0)].fillColor = TEAL
    bc.bars[(0, 1)].fillColor = AMBER_FILL
    bc.bars[(0, 2)].fillColor = RED
    bc.barLabelFormat = "%+.1f%%"
    bc.barLabels.fontName = F_BOLD
    bc.barLabels.fontSize = val_sz
    bc.barLabels.nudge = 6 if compact else 8
    d.add(bc)
    return d


def _chart_weekly_novelty(exp_wk: pd.DataFrame, width: float = 480, height: float = 215) -> Drawing:
    df = exp_wk.sort_values("week_num")
    d = Drawing(width, height)
    d.add(String(2, height - 16, "Weekly Night-Order Frequency Lift (%) — Weeks 9 to 16", fontName=F_BOLD, fontSize=12.6, fillColor=DEEP_NAVY))
    lp = LinePlot()
    lp.x = 50
    lp.y = 36
    lp.width = width - 78
    lp.height = height - 70
    pts = [(float(r["week_num"]), float(r["orders_rel_lift_pct"])) for _, r in df.iterrows()]
    zero_line = [(9.0, 0.0), (16.0, 0.0)]
    lp.data = [pts, zero_line]
    lp.lines[0].strokeColor = INDIGO
    lp.lines[0].strokeWidth = 2.6
    lp.lines[1].strokeColor = RED
    lp.lines[1].strokeDashArray = [4, 3]
    lp.lines[1].strokeWidth = 1.1
    lp.xValueAxis.valueMin = 9
    lp.xValueAxis.valueMax = 16
    lp.xValueAxis.valueStep = 1
    lp.xValueAxis.labels.fontName = F_SANS
    lp.xValueAxis.labels.fontSize = 9.8
    lp.yValueAxis.valueMin = -12
    lp.yValueAxis.valueMax = 50
    lp.yValueAxis.valueStep = 15
    lp.yValueAxis.labels.fontName = F_SANS
    lp.yValueAxis.labels.fontSize = 9.8
    d.add(lp)
    for w, y in pts:
        x_off = 2 if w == 9 else (-20 if w == 16 else -15)
        y_off = 8 if y >= 0 else -14
        d.add(String(lp.x + (w - 9) / 7 * lp.width + x_off, lp.y + (y + 12) / 62 * lp.height + y_off, f"{y:+.1f}%", fontSize=8.9, fontName=F_BOLD, fillColor=DEEP_NAVY))
    d.add(String(lp.x + lp.width / 2 - 22, 10, "Week Number", fontName=F_SANS, fontSize=9.6, fillColor=MUTED))
    return d


def _chart_retention(ret_df: pd.DataFrame, width: float = 480, height: float = 200) -> Drawing:
    all_row = ret_df[ret_df["slice_type"] == "ALL"].iloc[0]
    labels = ["7-Day\n(n=8,793)", "14-Day\n(n=8,504)", "28-Day\n(n=7,496)", "Official Q08\n(n=8,968)"]
    vals = [
        float(all_row["retention_7d_pct"]),
        float(all_row["retention_14d_pct"]),
        float(all_row["retention_28d_pct"]),
        float(all_row["official_repeat_rate_pct"]),
    ]
    d = Drawing(width, height)
    d.add(String(2, height - 16, "Night Customer Repeat Rate: Complete Windows vs. Official Q08 (%)", fontName=F_BOLD, fontSize=12.4, fillColor=DEEP_NAVY))
    bc = VerticalBarChart()
    bc.x = 54
    bc.y = 42
    bc.width = width - 82
    bc.height = height - 76
    bc.data = [[round(v, 2) for v in vals]]
    bc.categoryAxis.categoryNames = labels
    bc.categoryAxis.labels.fontName = F_SANS
    bc.categoryAxis.labels.fontSize = 9.5
    bc.valueAxis.valueMin = 0
    bc.valueAxis.valueMax = 108
    bc.valueAxis.valueStep = 25
    bc.valueAxis.labels.fontName = F_SANS
    bc.valueAxis.labels.fontSize = 9.6
    bc.bars[(0, 0)].fillColor = TEAL
    bc.bars[(0, 1)].fillColor = INDIGO
    bc.bars[(0, 2)].fillColor = colors.HexColor("#4338CA")
    bc.bars[(0, 3)].fillColor = EMERALD
    bc.barLabelFormat = "%.2f%%"
    bc.barLabels.fontName = F_BOLD
    bc.barLabels.fontSize = 9.5
    bc.barLabels.nudge = 8
    d.add(bc)
    return d


def _chart_sla(sla_df: pd.DataFrame, width: float = 480, height: float = 212) -> Drawing:
    d = Drawing(width, height)
    d.add(String(2, height - 16, "Delivery Speed at Common Absolute Thresholds (% Delivered)", fontName=F_BOLD, fontSize=12.6, fillColor=DEEP_NAVY))
    d.add(String(2, height - 31, "Teal = Day (10m promised SLA)     |     Amber = Night (15m promised SLA)", fontName=F_SANS, fontSize=9.6, fillColor=MUTED))
    bc = VerticalBarChart()
    bc.x = 52
    bc.y = 34
    bc.width = width - 78
    bc.height = height - 80
    sub_all = sla_df[sla_df["city"] == "ALL_CITIES"].set_index("day_night_label")
    day_vals = [float(sub_all.loc["Day", "within_10m_pct"]), float(sub_all.loc["Day", "within_15m_pct"]), float(sub_all.loc["Day", "within_20m_pct"])]
    night_vals = [float(sub_all.loc["Night", "within_10m_pct"]), float(sub_all.loc["Night", "within_15m_pct"]), float(sub_all.loc["Night", "within_20m_pct"])]
    bc.data = [day_vals, night_vals]
    bc.categoryAxis.categoryNames = [f"{LE} 10 min", f"{LE} 15 min", f"{LE} 20 min"]
    bc.categoryAxis.labels.fontName = F_SANS
    bc.categoryAxis.labels.fontSize = 10.2
    bc.valueAxis.valueMin = 0
    bc.valueAxis.valueMax = 118
    bc.valueAxis.valueStep = 25
    bc.valueAxis.labels.fontName = F_SANS
    bc.valueAxis.labels.fontSize = 9.6
    bc.bars[0].fillColor = TEAL
    bc.bars[1].fillColor = AMBER_FILL
    bc.barLabelFormat = "%.1f%%"
    bc.barLabels.fontName = F_BOLD
    bc.barLabels.fontSize = 9.2
    bc.barLabels.nudge = 8
    d.add(bc)
    return d


def _chart_forecast(fc_daily: pd.DataFrame, width: float = 480, height: float = 215) -> Drawing:
    df = fc_daily[fc_daily["series_name"] == "COMPANY"].sort_values("forecast_date").reset_index(drop=True)
    d = Drawing(width, height)
    d.add(String(2, height - 16, "28-Day Delivered Night-Order Forecast (Origin: 22 Nov 2026)", fontName=F_BOLD, fontSize=12.6, fillColor=DEEP_NAVY))
    d.add(String(2, height - 31, "Solid Teal = Base Forecast     |     Dashed Grey = Empirical P10 / P90 Sensitivity Band", fontName=F_SANS, fontSize=9.4, fillColor=MUTED))
    lp = LinePlot()
    lp.x = 54
    lp.y = 36
    lp.width = width - 80
    lp.height = height - 80
    base_pts = [(float(i + 1), float(r["forecast_base_orders"])) for i, r in df.iterrows()]
    lo_pts = [(float(i + 1), float(r["sensitivity_low_orders"])) for i, r in df.iterrows()]
    hi_pts = [(float(i + 1), float(r["sensitivity_high_orders"])) for i, r in df.iterrows()]
    lp.data = [base_pts, lo_pts, hi_pts]
    lp.lines[0].strokeColor = TEAL
    lp.lines[0].strokeWidth = 2.6
    lp.lines[1].strokeColor = colors.HexColor("#94A3B8")
    lp.lines[1].strokeDashArray = [3, 3]
    lp.lines[1].strokeWidth = 1.4
    lp.lines[2].strokeColor = colors.HexColor("#94A3B8")
    lp.lines[2].strokeDashArray = [3, 3]
    lp.lines[2].strokeWidth = 1.4
    lp.xValueAxis.valueMin = 1
    lp.xValueAxis.valueMax = 28
    lp.xValueAxis.valueStep = 3
    lp.xValueAxis.labels.fontName = F_SANS
    lp.xValueAxis.labels.fontSize = 9.5
    lp.yValueAxis.valueMin = 350
    lp.yValueAxis.valueMax = 650
    lp.yValueAxis.valueStep = 100
    lp.yValueAxis.labels.fontName = F_SANS
    lp.yValueAxis.labels.fontSize = 9.5
    d.add(lp)
    d.add(String(lp.x + lp.width / 2 - 32, 10, "Forecast Day (1–28)", fontName=F_SANS, fontSize=9.4, fillColor=MUTED))
    return d


def _chart_sensitivity(sens_df: pd.DataFrame, width: float = 480, height: float = 215) -> Drawing:
    df = sens_df.sort_values("swing_inr", ascending=True)
    d = Drawing(width, height)
    d.add(String(2, height - 16, f"One-Way Sensitivity Swing on Night Operating Contrib ({CUR} Lakhs)", fontName=F_BOLD, fontSize=12.4, fillColor=DEEP_NAVY))
    bc = HorizontalBarChart()
    bc.x = 186
    bc.y = 32
    bc.width = width - 242
    bc.height = height - 64
    bc.data = [[round(float(v) / 1e5, 2) for v in df["swing_inr"].tolist()]]
    bc.categoryAxis.categoryNames = [
        f"{str(r['lever']).replace(' (INR)', '')} ({str(r['low_label']).replace('₹', CUR)}..{str(r['high_label']).replace('₹', CUR)})"
        for _, r in df.iterrows()
    ]
    bc.categoryAxis.labels.fontName = F_SANS
    bc.categoryAxis.labels.fontSize = 9.3
    bc.valueAxis.valueMin = 0
    bc.valueAxis.valueMax = 8.6
    bc.valueAxis.valueStep = 2.0
    bc.valueAxis.labels.fontName = F_SANS
    bc.valueAxis.labels.fontSize = 9.5
    bc.bars[0].fillColor = INDIGO
    bc.barLabelFormat = "%.2fL"
    bc.barLabels.fontName = F_BOLD
    bc.barLabels.fontSize = 9.3
    bc.barLabels.nudge = 20
    d.add(bc)
    return d


def _chart_cfo_city(city_df: pd.DataFrame, width: float = 250, height: float = 112) -> Drawing:
    cn = city_df[city_df["day_night_label"] == "Night"].sort_values("operating_contribution_inr")
    d = Drawing(width, height)
    d.add(String(2, height - 12, f"Night Operating Contrib by City ({CUR} Lakhs)", fontName=F_BOLD, fontSize=9.0, fillColor=DEEP_NAVY))
    plot_x, plot_y, plot_w, plot_h = 62, 18, width - 110, height - 36
    vals = [float(v) / 1e5 for v in cn["operating_contribution_inr"].tolist()]
    cities = cn["city"].tolist()
    min_v = -3.0
    d.add(Line(plot_x + plot_w, plot_y, plot_x + plot_w, plot_y + plot_h, strokeColor=SLATE, strokeWidth=0.75))
    for tick in (-3, -2, -1, 0):
        tx = plot_x + (tick - min_v) / (0 - min_v) * plot_w
        d.add(Line(tx, plot_y, tx, plot_y - 3, strokeColor=MUTED, strokeWidth=0.5))
        d.add(String(tx - 7, plot_y - 11, f"{tick}L", fontName=F_SANS, fontSize=7.4, fillColor=MUTED))
    slot_h = plot_h / len(vals)
    bh = slot_h * 0.58
    for i, (city, v) in enumerate(zip(cities, vals)):
        cy = plot_y + (i + 0.5) * slot_h
        x0 = plot_x + (v - min_v) / (0 - min_v) * plot_w
        bw = (plot_x + plot_w) - x0
        d.add(Rect(x0, cy - bh / 2, max(2.0, bw), bh, fillColor=RED, strokeColor=None))
        d.add(String(2, cy - 2.8, city, fontName=F_SANS, fontSize=8.0, fillColor=SLATE))
        d.add(String(plot_x + plot_w + 5, cy - 2.8, f"{MINUS}{abs(v):.2f}L", fontName=F_BOLD, fontSize=7.7, fillColor=RED))
    return d


# ---------------------------------------------------------------------------
# 1. One-Page Executive CFO Decision Memo (M6 — 10 pts)
# ---------------------------------------------------------------------------

def build_cfo_memo_pdf(data: dict[str, Any], path: Path) -> None:
    """Build EXACTLY ONE PAGE A4 Executive CFO Decision Memo with crisp readable typography."""
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=13 * mm,
        rightMargin=13 * mm,
        topMargin=10.5 * mm,
        bottomMargin=10 * mm,
        title="Zippto Night Owl — CFO Decision Memo",
    )
    base = getSampleStyleSheet()
    s_title = ParagraphStyle("ct", parent=base["Normal"], fontName=F_BOLD, fontSize=18.2, textColor=colors.white, leading=22)
    s_sub = ParagraphStyle("cs", parent=base["Normal"], fontName=F_SANS, fontSize=8.7, textColor=colors.HexColor("#CBD5E1"), leading=11.5)
    s_badge_lbl = ParagraphStyle("cbl", parent=base["Normal"], fontName=F_BOLD, fontSize=7.4, textColor=DEEP_NAVY, alignment=1, leading=9.5)
    s_badge_val = ParagraphStyle("cbv", parent=base["Normal"], fontName=F_BOLD, fontSize=15.0, textColor=DEEP_NAVY, alignment=1, leading=18)
    s_h = ParagraphStyle("ch", parent=base["Normal"], fontName=F_BOLD, fontSize=12.2, textColor=DEEP_NAVY, spaceBefore=0, spaceAfter=2.5, leading=14.5)
    s_body = ParagraphStyle("cb", parent=base["Normal"], fontName=F_SANS, fontSize=9.4, textColor=SLATE, leading=12.5, spaceAfter=1.5)
    s_bul = ParagraphStyle("cbu", parent=base["Normal"], fontName=F_SANS, fontSize=9.2, textColor=SLATE, leading=12.1, leftIndent=10, firstLineIndent=-6.5, spaceAfter=2.0)
    s_ev_lbl = ParagraphStyle("cel", parent=base["Normal"], fontName=F_BOLD, fontSize=7.8, textColor=MUTED, leading=10)
    s_ev_num = ParagraphStyle("cen", parent=base["Normal"], fontName=F_BOLD, fontSize=14.8, textColor=DEEP_NAVY, leading=17.8)
    s_ev_txt = ParagraphStyle("cet", parent=base["Normal"], fontName=F_SANS, fontSize=8.7, textColor=SLATE, leading=11.4)
    s_note = ParagraphStyle("cn", parent=base["Normal"], fontName=F_SANS, fontSize=8.2, textColor=MUTED, leading=10.6)

    nd = data["nd"]
    night_vc = float(nd.loc["Night", "variable_contribution_inr"])
    night_fc = float(nd.loc["Night", "fixed_store_night_cost_inr"])
    night_op = float(nd.loc["Night", "operating_contribution_inr"])
    night_ord = int(nd.loc["Night", "delivered_orders"])
    night_cpo = float(nd.loc["Night", "contribution_per_order_inr"])
    exp_ec = data["exp_ec"].iloc[0]
    be_map = data["be"].set_index("scope")
    comp_fc = data["fc_fin"][(data["fc_fin"]["series_name"] == "COMPANY") & (data["fc_fin"]["scenario_band"] == "base")].iloc[0]
    fc_op = float(comp_fc["projected_operating_contrib_inr"])
    fc_ord = float(comp_fc["forecast_orders_28d"])
    fc_lo = float(data["fc_fin"][(data["fc_fin"]["series_name"] == "COMPANY") & (data["fc_fin"]["scenario_band"] == "low")].iloc[0]["forecast_orders_28d"])
    fc_hi = float(data["fc_fin"][(data["fc_fin"]["series_name"] == "COMPANY") & (data["fc_fin"]["scenario_band"] == "high")].iloc[0]["forecast_orders_28d"])

    story = []

    # Compact Header Banner with prominent RESTRUCTURE focal badge
    hdr = Table(
        [[
            Paragraph("Zippto Night Owl — CFO Decision Memo", s_title),
            Table(
                [[Paragraph("PRIMARY DECISION", s_badge_lbl)],
                 [Paragraph("RESTRUCTURE", s_badge_val)]],
                colWidths=[51 * mm],
                style=TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FDE68A")),
                    ("TOPPADDING", (0, 0), (0, 0), 5),
                    ("BOTTOMPADDING", (0, 0), (0, 0), 1),
                    ("TOPPADDING", (0, 1), (0, 1), 0),
                    ("BOTTOMPADDING", (0, 1), (0, 1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ]),
            ),
        ], [
            Paragraph("M6 — CFO Recommendation (10 pts)  |  India AI Open Round 2  |  56 Post-Launch Nights (28 Sep – 22 Nov 2026 IST)", s_sub),
            "",
        ]],
        colWidths=[129 * mm, 55 * mm],
    )
    hdr.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), DEEP_NAVY),
        ("SPAN", (1, 0), (1, 1)),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (0, -1), 10),
        ("RIGHTPADDING", (0, 0), (0, -1), 6),
        ("LEFTPADDING", (1, 0), (1, -1), 4),
        ("RIGHTPADDING", (1, 0), (1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
    ]))
    story.append(hdr)
    story.append(Spacer(1, 5.5))

    # 1. Management Decision
    story.append(Paragraph("Management Decision", s_h))
    dec_box = Table(
        [[Paragraph(
            f"<b>RESTRUCTURE — Retain core night delivery, improve city-level profitability, and reconsider blanket {CUR}25 free delivery before expansion.</b> "
            f"Night orders earn positive variable margin ({_fmt_inr(48.71, 2, signed=True)}/order), so operating losses reflect insufficient order density against fixed store-night costs — not a broken unit model.",
            s_body,
        )]],
        colWidths=[184 * mm],
    )
    dec_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), AMBER_SOFT),
        ("LINEBEFORE", (0, 0), (0, -1), 3.8, AMBER_FILL),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
    ]))
    story.append(dec_box)
    story.append(Spacer(1, 5.5))

    # 2. Supporting Evidence (3 crisp evidence groups)
    story.append(Paragraph("Supporting Evidence", s_h))
    ev_tbl = Table(
        [[
            Table(
                [[Paragraph("FINANCIAL SUSTAINABILITY (M2)", s_ev_lbl)],
                 [Paragraph(f"<font color='#B91C1C'>{_fmt_lakh(night_op)}</font>", s_ev_num)],
                 [Paragraph(
                     f"Total night operating loss ({night_ord:,} orders)<br/>"
                     f"Var. contrib: <b>{_fmt_lakh(night_vc, signed=True)}</b> (<b>+{CUR}48.71/ord</b>)<br/>"
                     f"Fixed costs: <b>{_fmt_lakh(night_fc)}</b> (896 store-nights)<br/>"
                     f"Operating contrib: <b>{_fmt_inr(night_cpo, 2)}/ord</b> (Q06)",
                     s_ev_txt,
                 )]],
                colWidths=[59 * mm],
                style=TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), RED_SOFT),
                    ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                    ("LINEABOVE", (0, 0), (-1, 0), 2.8, RED),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7.5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6.5),
                    ("TOPPADDING", (0, 0), (0, 0), 4),
                    ("BOTTOMPADDING", (0, -1), (0, -1), 4),
                ]),
            ),
            "",
            Table(
                [[Paragraph("FREE-DELIVERY EXPERIMENT (M4, ITT)", s_ev_lbl)],
                 [Paragraph(f"<font color='#B91C1C'>{MINUS}30.96%</font>", s_ev_num)],
                 [Paragraph(
                     "Night var. contrib / assigned user<br/>"
                     f"Order lift: <b>+{float(exp_ec['observed_freq_lift_pct']):.2f}%</b> (p = 1.66e-10)<br/>"
                     f"BE lift needed: <b>+{float(exp_ec['required_break_even_lift_pct']):.2f}%</b><br/>"
                     f"Impact: <b>{_fmt_inr(-12.48, 2)}/user</b> (Holm p = 1.10e-47)",
                     s_ev_txt,
                 )]],
                colWidths=[59 * mm],
                style=TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), SKY_SOFT),
                    ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                    ("LINEABOVE", (0, 0), (-1, 0), 2.8, SKY_ACC),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7.5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6.5),
                    ("TOPPADDING", (0, 0), (0, 0), 4),
                    ("BOTTOMPADDING", (0, -1), (0, -1), 4),
                ]),
            ),
            "",
            Table(
                [[Paragraph("DEMAND & 4-WEEK OUTLOOK", s_ev_lbl)],
                 [Paragraph("<font color='#15803D'>85.72% Repeat</font>", s_ev_num)],
                 [Paragraph(
                     f"Official Q08 repeat ({GE}2 night orders)<br/>"
                     "28d complete window: <b>79.36%</b><br/>"
                     f"28d base forecast: <b>{fc_ord:,.0f} orders</b><br/>"
                     f"Projected loss: <b>{_fmt_lakh(fc_op)}</b> (unchanged)",
                     s_ev_txt,
                 )]],
                colWidths=[59 * mm],
                style=TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), EMERALD_SOFT),
                    ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                    ("LINEABOVE", (0, 0), (-1, 0), 2.8, EMERALD),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7.5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6.5),
                    ("TOPPADDING", (0, 0), (0, 0), 4),
                    ("BOTTOMPADDING", (0, -1), (0, -1), 4),
                ]),
            ),
        ]],
        colWidths=[59 * mm, 3.5 * mm, 59 * mm, 3.5 * mm, 59 * mm],
    )
    ev_tbl.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(ev_tbl)
    story.append(Spacer(1, 5.5))

    # Compact Visual Strip
    chart_strip = Table(
        [[_chart_cfo_city(data["city"], width=250, height=90), _chart_exp_comparison(data["exp_ec"], width=250, height=90, compact=True)]],
        colWidths=[92 * mm, 92 * mm],
    )
    chart_strip.setStyle(TableStyle([
        ("BOX", (0, 0), (0, 0), 0.5, BORDER),
        ("BOX", (1, 0), (1, 0), 0.5, BORDER),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(chart_strip)
    story.append(Spacer(1, 5.5))

    # 3. Management Actions | 4. Risks & Conditions
    s_bul_c = ParagraphStyle("cbuc", parent=s_bul, fontSize=8.9, leading=11.5, spaceAfter=1.2)
    two_col = Table(
        [[
            Paragraph("Management Actions (90-Day Plan)", s_h),
            "",
            Paragraph("Risks &amp; Conditions", s_h),
        ], [
            Paragraph(
                f"• <b>Replace blanket free delivery:</b> Pilot partial fees or minimum-basket waivers; weekly lift fell from <b>+36.57% (W9)</b> to <b>{MINUS}0.03% (W16)</b>.<br/>"
                f"<font size='2'> </font><br/>"
                f"• <b>Retain Bengaluru (+{float(be_map.loc['Bengaluru','required_volume_increase_pct']):.2f}% to BE):</b> Keep all 4 stores; gap is only <b>+361 orders</b> (SBEN01 already profitable at +{CUR}637).<br/>"
                f"<font size='2'> </font><br/>"
                f"• <b>Optimize Mumbai (+{float(be_map.loc['Mumbai','required_volume_increase_pct']):.2f}% to BE):</b> Close the <b>+1,759-order</b> gap via density and fee discipline before expansion.<br/>"
                f"<font size='2'> </font><br/>"
                f"• <b>Restructure Hyderabad (+{float(be_map.loc['Hyderabad','required_volume_increase_pct']):.2f}%) &amp; Gurugram (+{float(be_map.loc['Gurugram','required_volume_increase_pct']):.2f}%):</b> Drive <b>83.8%</b> of net night loss. Audit avoidable lease/shift costs before selective closures.",
                s_bul_c,
            ),
            "",
            Paragraph(
                "• <b>Demand elasticity:</b> Raising fees may reduce short-term volume; evaluate total (day + night) contribution.<br/>"
                "<font size='2'> </font><br/>"
                "• <b>Coverage &amp; retention:</b> Closing stores blindly risks losing high-repeat night customers (<b>85.72%</b> Q08) and lengthening delivery times.<br/>"
                "<font size='2'> </font><br/>"
                f"• <b>Statistical nuance:</b> Total (D+N) var. contrib ({MINUS}2.01%) has raw p = 0.0204 but Holm-adjusted <b>p = 0.0814</b> (not significant at 5%). Shared riders create SUTVA risk.<br/>"
                "<font size='2'> </font><br/>"
                "• <b>Missing telemetry:</b> No lease-avoidability, cancellation-reason, live rider-shift, refund-recovery, or corporate overhead data. Only 56 post-launch days.",
                s_bul_c,
            ),
        ]],
        colWidths=[89 * mm, 6 * mm, 89 * mm],
    )
    two_col.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEABOVE", (0, 0), (0, 0), 1.0, INDIGO),
        ("LINEABOVE", (2, 0), (2, 0), 1.0, MUTED),
        ("TOPPADDING", (0, 0), (-1, 0), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 1),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(two_col)
    story.append(Spacer(1, 6))

    # 4. Conditions Before Expansion
    story.append(Paragraph("Conditions Before Expansion", s_h))
    p_cond_intro = ParagraphStyle("ci", parent=s_body, fontSize=8.7, leading=11.3, spaceAfter=2.5)
    p_cond_bul = ParagraphStyle("cb_i", parent=s_body, fontSize=8.6, leading=11.1, leftIndent=9, firstLineIndent=-6, spaceAfter=2.2)
    p_cond_end = ParagraphStyle("ce", parent=s_body, fontSize=8.6, leading=11.2, spaceBefore=1.5, spaceAfter=0)
    cond_box = Table(
        [[
            Paragraph("Before expanding night delivery to additional stores or cities, Zippto should conduct a controlled pilot and evaluate the following success criteria:", p_cond_intro),
        ], [
            Paragraph("• <b>Improved customer-level profitability:</b> Night variable contribution per assigned customer must improve compared with the control group, using intention-to-treat (ITT) analysis.", p_cond_bul),
        ], [
            Paragraph("• <b>Improved operating profitability:</b> Total operating contribution across piloted store-nights must improve after accounting for variable and fixed operating costs.", p_cond_bul),
        ], [
            Paragraph("• <b>Sustained customer retention:</b> Customer repeat rates should remain close to the existing baseline, ensuring that profitability improvements do not come at the expense of customer engagement.", p_cond_bul),
        ], [
            Paragraph("• <b>Maintained service quality:</b> Cancellation rates and delivery speed should not materially deteriorate. Compare delivery performance using identical time thresholds rather than relying solely on different daytime and nighttime SLA promises.", p_cond_bul),
        ], [
            Paragraph("Expansion should be considered only when the pilot demonstrates improved financial performance while maintaining customer retention and operational reliability.", p_cond_end),
        ]],
        colWidths=[184 * mm],
    )
    cond_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
        ("BOX", (0, 0), (-1, -1), 0.55, BORDER),
        ("LINEBEFORE", (0, 0), (0, -1), 3.2, TEAL),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (0, 0), 5),
        ("BOTTOMPADDING", (0, 0), (0, 0), 2),
        ("TOPPADDING", (0, 1), (0, -2), 1),
        ("BOTTOMPADDING", (0, 1), (0, -2), 1.2),
        ("TOPPADDING", (0, -1), (0, -1), 2),
        ("BOTTOMPADDING", (0, -1), (0, -1), 5),
    ]))
    story.append(cond_box)

    doc.build(story)


# ---------------------------------------------------------------------------
# 2. Spacious Executive Final Analytical Report (M1–M7 & Bonus 1–3)
# ---------------------------------------------------------------------------

def _build_analysis_story(data: dict[str, Any], st: dict[str, ParagraphStyle], toc_pages: dict[str, int], rec_registry: dict[str, int]) -> list[Any]:
    story: list[Any] = []
    nd = data["nd"]
    exp_ec = data["exp_ec"].iloc[0]
    ev = data["exp_val"]

    # ---- PAGE 1: COVER PAGE ----
    cover_banner = Table(
        [[Paragraph("INDIA AI OPEN ROUND 2  ·  FINAL SUBMISSION REPORT", st["cov_eyebrow"])],
         [Spacer(1, 10)],
         [Paragraph("NightOwl Intelligence", st["cov_title"])],
         [Spacer(1, 4)],
         [Paragraph("Final Analytical &amp; Business Decision Report", st["cov_sub"])],
         [Spacer(1, 14)],
         [Paragraph(
             "Evaluating Zippto's Late-Night Grocery Delivery Service (00:00–04:00 IST): "
             "Data Quality, Unit Economics, Twelve Verified Business Answers, Free-Delivery Experiment, "
             "Interactive Dashboard, Executive Recommendation, AI Oversight, and Bonus Intelligence.",
             st["cov_desc"],
         )]],
        colWidths=[170 * mm],
    )
    cover_banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), DEEP_NAVY),
        ("LEFTPADDING", (0, 0), (-1, -1), 22),
        ("RIGHTPADDING", (0, 0), (-1, -1), 22),
        ("TOPPADDING", (0, 0), (0, 0), 34),
        ("BOTTOMPADDING", (0, -1), (0, -1), 34),
    ]))
    story.append(Spacer(1, 18))
    story.append(cover_banner)
    story.append(Spacer(1, 22))

    story.append(_styled_table([
        ["Attribute", "Verified Specification"],
        ["Dataset & Scope", f"Zippto Night Owl v1.1 (340,249 raw rows {ARROW} 316,981 clean delivered orders; 16 weeks: 2026-08-03 to 2026-11-22 IST)"],
        ["Service Launch", "28 September 2026, 00:00 IST (Night window: 00:00 inclusive – 04:00 exclusive IST; 56 operating nights)"],
        ["Markets Covered", "Bengaluru, Mumbai, Hyderabad, and Gurugram (28 total stores; 16 night-enabled stores; 42,000 customers)"],
        ["Primary Decision", f"RESTRUCTURE — Retain core night delivery, reconsider blanket {CUR}25 free delivery, and fix city density before expansion"],
        ["Verification", "13/13 SQL reconciliation assertions PASS · 12/12 SQL answers PASS (0.0 diff vs. Pandas) · 106/106 automated tests PASS"],
        ["Bonus Coverage", "B1: Daytime Ordering Behaviour · B2: Four-Week Demand Forecast · B3: Ask NightOwl Data Assistant"],
        ["Companion Files", "CFO_MEMO.pdf (1-page M6) · OFFICIAL_BUSINESS_ANSWERS.pdf (standalone M3) · business_answers.csv"],
    ], [42, 128], st, bold_rows=(), font_size=10.2, hdr_font_size=10.8, pad_v=7.0, pad_h=8.0))
    story.append(PageBreak())

    # ---- PAGE 2: TABLE OF CONTENTS & REQUIREMENT COVERAGE ----
    story.append(Paragraph("Table of Contents", st["h1_top"]))
    story.append(_section_rule())
    story.append(Spacer(1, 12))

    toc_entries = [
        ("s1", "1. Executive Summary & Business Problem", "M6 (10 pts)"),
        ("s2", "2. Data Quality, Cleaning & Reconciliation", "M1 (12 pts) · Q01, Q10, Q11"),
        ("s3", "3. Unit Economics & Financial Sustainability", "M2 (18 pts) · Q04, Q06, Q07, Q09"),
        ("s4", "4. Twelve Official Business Answers", "M3 (20 pts) · Q01–Q12"),
        ("s5", "5. Free Delivery Experiment Analysis", "M4 (20 pts) · Q12"),
        ("s6", "6. Interactive Dashboard & Capabilities", "M5 (12 pts)"),
        ("s7", "7. Bonus 1 — Daytime Ordering Behaviour & Retention", "Bonus 1 · Q08"),
        ("s8", "8. Bonus 2 — Four-Week Night-Order Forecast", "Bonus 2"),
        ("s9", "9. Bonus 3 — Ask the Data (Ask NightOwl)", "Bonus 3"),
        ("s10", "10. AI Judgment, Human Oversight & Verification", "M7 (8 pts)"),
        ("s11", "11. Methodology, Limitations & Final Conclusion", "Governance & Action Plan"),
        ("appA", "Appendix A — Reproducible Official SQL Queries (Q01–Q12)", "M3 SQL Evidence"),
    ]
    toc_rows = [["Section", "Requirement Mapping", "Page"]]
    for key, label, req in toc_entries:
        pg = str(toc_pages.get(key, "—"))
        toc_rows.append([label, req, pg])
    story.append(_styled_table(toc_rows, [94, 58, 18], st, align_right_cols=(2,), font_size=10.4, hdr_font_size=10.8, pad_v=6.8, pad_h=7.0))
    story.append(Spacer(1, 16))
    story.append(_callout(
        "<b>How to Read This Report:</b> Each major section opens cleanly with its official requirement coverage, verified visual evidence, "
        "plain-language business interpretation, and transparent analytical limitations. Exact companion SQL outputs appear in Appendix A and "
        "in the standalone <b>OFFICIAL_BUSINESS_ANSWERS.pdf</b> document.",
        st, bg=SKY_SOFT, accent=SKY_ACC, pad=11,
    ))
    story.append(PageBreak())

    # ---- SECTION 1: EXECUTIVE SUMMARY ----
    story.append(_SectionMarker("s1", rec_registry))
    story.append(Paragraph("1. Executive Summary &amp; Business Problem", st["h1_top"]))
    story.append(_section_rule())
    story.append(Spacer(1, 6))
    story.append(Paragraph("Requirements Covered: M6 — CFO Recommendation (10 pts)  ·  Synthesizes M1–M4 &amp; Bonus 1–2", st["tag"]))

    story.append(Paragraph("Business Problem", st["h2"]))
    story.append(Paragraph(
        "Zippto launched late-night grocery delivery (00:00–04:00 IST) across Bengaluru, Mumbai, Hyderabad, and Gurugram on "
        "28 September 2026. Leadership faces a strategic trade-off: Finance flags operating losses during night hours, while Growth cites "
        "strong customer repeat rates and higher order volume from a free-delivery promotion. Management must decide whether to shut down, "
        "expand, or restructure Night Owl — and whether blanket free delivery is financially sustainable.",
        st["body"],
    ))

    story.append(Spacer(1, 4))
    story.append(_callout(
        f"<b>Primary Management Decision — RESTRUCTURE</b><br/>"
        f"Retain core night delivery, improve city-level profitability, and <b>reconsider blanket {CUR}25 free delivery</b> before expansion. "
        "The service has validated demand and positive order-level unit margin, but fixed store-night costs and an unprofitable promotion "
        "prevent overall profitability under current operating density.",
        st, bg=AMBER_SOFT, accent=AMBER_FILL, pad=11,
    ))
    story.append(Spacer(1, 14))

    story.append(_kpi_grid([
        ("Total Night Operating Contribution", _fmt_lakh(float(nd.loc["Night", "operating_contribution_inr"])), f"{_fmt_inr(float(nd.loc['Night', 'contribution_per_order_inr']), 2)}/order across 29,343 orders (Q06)", "#B91C1C", RED),
        ("Night Variable Contrib (Before Fixed)", f"+{CUR}48.71 / order", f"+{CUR}14.29 lakh total before fixed store-night costs", "#15803D", EMERALD),
        ("Free-Delivery Frequency Lift (ITT)", "+14.86%", f"vs. +66.37% required to break even (42,000 users; Q12)", "#0F766E", TEAL),
        ("Night Customer Repeat Rate (Q08)", "85.72%", "79.36% over complete 28-day window (8,968 adopters)", "#5B4B9E", INDIGO),
    ], st))
    story.append(Spacer(1, 12))

    story.append(Paragraph("Core Executive Findings", st["h2"]))
    for b in [
        f"<b>Fixed operating costs:</b> {CUR}20.61 lakh across 896 eligible store-nights ({CUR}2,300/store-night) turn a positive variable contribution into a <b>{MINUS}{CUR}6.32 lakh</b> net operating loss.",
        f"<b>Promotion trade-off:</b> Blanket {CUR}25 free delivery cut night variable contribution per assigned user by <b>{MINUS}30.96% ({MINUS}{CUR}12.48/user)</b>, while weekly lift decayed from <b>+36.57% (W9)</b> to <b>{MINUS}0.03% (W16)</b>.",
        "<b>Strong customer engagement:</b> Repeat demand remains high across all four cities (84.68%–85.96% official Q08 repeat), supporting targeted restructuring rather than blanket shutdown.",
        "<b>City divergence:</b> Bengaluru (+3.58% volume gap) is nearly at break-even, whereas Hyderabad (+105.02%) and Gurugram (+106.24%) account for <b>83.8%</b> of net night losses.",
    ]:
        story.append(Paragraph(f"• {b}", st["bullet"]))
    story.append(PageBreak())

    # ---- SECTION 2: DATA QUALITY & CLEANING (M1) ----
    story.append(_SectionMarker("s2", rec_registry))
    story.append(Paragraph("2. Data Quality, Cleaning &amp; Reconciliation (M1)", st["h1_top"]))
    story.append(_section_rule())
    story.append(Spacer(1, 6))
    story.append(Paragraph("Requirements Covered: M1 — Data Quality &amp; Cleaning (12 pts)  ·  Business Questions: Q01, Q10, Q11", st["tag"]))

    story.append(Paragraph(
        "The data quality pipeline ingests immutable raw files (<i>orders.csv</i>, <i>customers.csv</i>, <i>stores.csv</i>, <i>riders.csv</i>, "
        "<i>experiment_assignment.csv</i>, <i>cost_sheet.json</i>, and <i>cost_rider_by_hour.csv</i>). It removes duplicate events, "
        "excludes test orders, standardizes inconsistent city names, converts UTC timestamps to Indian Standard Time (IST), links refunds to "
        "parent orders, and validates every balance through 13 independent SQL reconciliation assertions.",
        st["body"],
    ))
    story.append(Spacer(1, 10))
    story.append(_chart_cleaning_funnel(data["rec"]))
    story.append(Paragraph("Figure 1: Raw-to-curated record funnel across all 16 weeks (2026-08-03 to 2026-11-22 IST). Every removed record is tracked in a mutually exclusive lineage table. Source: outputs/cleaning_reconciliation.json.", st["caption"]))

    rr = data["rec"]["row_reconciliation"]
    story.append(_styled_table([
        ["Reconciliation Category", "Rows", "Analytical Rule / Business Importance", "Status"],
        ["Raw orders.csv records", f"{rr['raw_orders']:,}", "Immutable source dataset; SHA-256 verified", "Baseline"],
        ["Exact duplicates removed", f"{MINUS}{rr['removed_duplicate_exact']:,}", "Identical across all raw fields (Q10 part 1)", "Removed"],
        ["Semantic duplicates removed", f"{MINUS}{rr['removed_duplicate_semantic']:,}", "Format/city/source-scrambled dupes (Q10 total: 3,702)", "Removed"],
        ["Test orders excluded (post-dedup)", f"{MINUS}{rr['removed_test_orders_after_dedup']:,}", "917 raw test rows (17 dupes); 100% of disc > GMV", "Excluded"],
        ["Quarantined records", f"{rr['quarantined_total']}", "Zero unresolved conflicts or invalid rows", "PASS"],
        ["Retained DELIVERED orders (Q01)", f"{rr['retained_delivered']:,}", "Official analytical order population", "Verified"],
        ["Retained CANCELLED orders", f"{rr['retained_cancelled']:,}", "Observed attempt cancellation denominator", "Verified"],
        ["Retained REFUNDED events", f"{rr['retained_refund_events']:,}", f"Terminal '-R' stripped; 100% linked ({CUR}3,374,553.45)", "Verified"],
        ["UTC timestamps converted (Q11)", f"{rr['raw_utc_rows_q11']:,}", "All legacy_pos rows normalized to IST before day/night split", "Verified"],
    ], [54, 21, 75, 20], st, align_right_cols=(1,), font_size=9.7, hdr_font_size=10.1, pad_v=3.4, pad_h=5.0))
    story.append(Paragraph(
        f"Table 1: Mutually exclusive reconciliation (340,249 = 1,133 + 2,569 + 900 + 0 + 316,981 + 8,661 + 10,005). "
        "All 36 trailing rows on 2026-11-23 are refund-only events (zero deliveries), preserving the exact 56-night / 896 store-night ledger. "
        "City names standardized across 9 raw variants (102,359 rows); 13/13 SQL reconciliation assertions PASS.",
        ParagraphStyle("t1_cap", parent=st["caption"], spaceAfter=2),
    ))
    story.append(PageBreak())

    # ---- SECTION 3: UNIT ECONOMICS (M2) ----
    story.append(_SectionMarker("s3", rec_registry))
    story.append(Paragraph("3. Unit Economics &amp; Financial Sustainability (M2)", st["h1_top"]))
    story.append(_section_rule())
    story.append(Spacer(1, 6))
    story.append(Paragraph("Requirements Covered: M2 — Unit Economics (18 pts)  ·  Business Questions: Q04, Q06, Q07, Q09", st["tag"]))

    story.append(Paragraph(
        f"Order-level contribution uses exact decimal arithmetic: <b>Official Net Revenue = 0.22 {MULT} (Gross GMV {MINUS} Discount) + Delivery Fee</b>. "
        f"<b>Variable Contribution = Net Revenue {MINUS} Rider Cost {MINUS} {CUR}7 Packaging</b> "
        f"(rider rate: {CUR}58 night 00:00–03:59, {CUR}42 late evening 22:00–23:59, {CUR}34 daytime). "
        f"<b>Night Operating Contribution</b> subtracts fixed costs across all <b>896 eligible store-nights</b> (16 night-enabled stores {MULT} 56 nights {MULT} {CUR}2,300 = <b>{CUR}20,60,800</b>), including zero-order nights.",
        st["body"],
    ))
    story.append(Spacer(1, 8))
    story.append(_kpi_grid([
        ("Contribution Before Fixed (Night)", f"+{CUR}48.71 / ord", f"Total: +{CUR}14.29 lakh across 29,343 orders", "#15803D", EMERALD),
        ("Fixed Store-Night Operating Cost", f"{CUR}20.61 lakh", f"896 eligible store-nights {MULT} {CUR}2,300", "#5B4B9E", INDIGO),
        ("Contribution After Fixed (Night)", f"{MINUS}{CUR}21.52 / ord", f"Total: {MINUS}{CUR}6.32 lakh operating loss (Q06)", "#B91C1C", RED),
        ("Daytime Reference Contrib", f"+{CUR}97.17 / ord", f"Total: +{CUR}140.30 lakh (144,383 orders)", "#0F766E", TEAL),
    ], st))
    story.append(Spacer(1, 14))
    story.append(_chart_night_vs_day(data["nd"]))
    story.append(Paragraph("Figure 2: Daytime operating contribution vs. Night variable contribution (before fixed costs) and Night operating contribution (after fixed costs). Source: outputs/unit_economics_night_day.csv.", st["caption"]))
    story.append(Spacer(1, 6))
    story.append(_chart_waterfall(data["wf"]))
    story.append(Paragraph(f"Figure 3: Night operating contribution waterfall moving from net revenue ({CUR}33.37 lakh) through rider, packaging, and fixed store-night costs to operating loss ({MINUS}{CUR}6.32 lakh). Source: outputs/financial_waterfall.csv.", st["caption"]))

    story.append(PageBreak())
    story.append(Paragraph("City-Level Profitability &amp; Break-Even Demand", st["h2"]))
    story.append(_chart_city_breakeven(data["be"]))
    story.append(Paragraph("Figure 4: Additional delivered night orders needed in each city to reach operating break-even under constant unit margins. Source: outputs/break_even_summary.csv.", st["caption"]))

    c_night = data["city"][data["city"]["day_night_label"] == "Night"].sort_values("operating_contribution_inr")
    city_rows = [["City", "Orders", f"Net GMV ({CUR})", "AOV", "Var. Contrib", "Op. Contrib", f"{CUR}/Order"]]
    for _, r in c_night.iterrows():
        city_rows.append([
            str(r["city"]), f"{int(r['delivered_orders']):,}", f"{r['net_gmv_inr']:,.0f}",
            f"{CUR}{r['aov_inr']:.2f}", f"{r['variable_contribution_inr']:,.0f}",
            _fmt_inr(float(r["operating_contribution_inr"])), _fmt_inr(float(r["contribution_per_order_inr"]), 2),
        ])
    nd_n = data["nd"].loc["Night"]
    nd_d = data["nd"].loc["Day"]
    city_rows.append([
        "ALL NIGHT", f"{int(nd_n['delivered_orders']):,}", f"{nd_n['net_gmv_inr']:,.0f}",
        f"{CUR}{nd_n['aov_inr']:.2f}", f"{nd_n['variable_contribution_inr']:,.0f}",
        _fmt_inr(float(nd_n["operating_contribution_inr"])), _fmt_inr(float(nd_n["contribution_per_order_inr"]), 2),
    ])
    city_rows.append([
        "ALL DAY (ref.)", f"{int(nd_d['delivered_orders']):,}", f"{nd_d['net_gmv_inr']:,.0f}",
        f"{CUR}{nd_d['aov_inr']:.2f}", f"{nd_d['variable_contribution_inr']:,.0f}",
        _fmt_inr(float(nd_d["operating_contribution_inr"])), _fmt_inr(float(nd_d["contribution_per_order_inr"]), 2),
    ])
    story.append(_styled_table(
        city_rows, [28, 19, 29, 22, 26, 25, 21], st,
        align_right_cols=(1, 2, 3, 4, 5, 6), bold_rows=(5, 6),
        row_bg_overrides={5: INDIGO_SOFT, 6: TEAL_SOFT},
        font_size=9.8, hdr_font_size=10.2, pad_v=5.5, pad_h=4.5,
    ))
    story.append(Paragraph(
        f"Table 2: Post-launch Night unit economics by city ({CUR}5,15,200 fixed store-night cost per city; {CUR}20,60,800 total Night fixed cost). "
        "Only 1 of 16 night-enabled stores (SBEN01 in Bengaluru, +₹636.62) was profitable over the 56-night period. Contribution excludes corporate overhead, payment fees, CAC, and unmeasured refund recovery splits."
        .replace("₹", CUR),
        st["caption"],
    ))

    story.append(Paragraph("Why Positive Variable Contribution Still Produces a Loss", st["h2"]))
    for b in [
        f"<b>Unit margin is positive in every city:</b> Variable contribution before fixed costs averages <b>+{CUR}48.71/order</b> (ranging from +{CUR}47.68 in Gurugram to +{CUR}49.66 in Hyderabad).",
        f"<b>Fixed costs punish low density:</b> Hyderabad (22.6 orders/store-night) and Gurugram (23.4) cannot spread {CUR}2,300/store-night over enough orders, producing <b>83.8%</b> of the net night operating loss.",
        f"<b>Core markets perform much better:</b> Bengaluru (44.9 orders/store-night; {MINUS}{CUR}1.77/order) is near break-even, and Mumbai (40.1 orders/store-night; {MINUS}{CUR}9.41/order) is moderately below break-even.",
    ]:
        story.append(Paragraph(f"• {b}", st["bullet"]))
    story.append(PageBreak())

    # ---- SECTION 4: TWELVE OFFICIAL BUSINESS ANSWERS (M3) ----
    story.append(_SectionMarker("s4", rec_registry))
    story.append(Paragraph("4. Twelve Official Business Answers (M3)", st["h1_top"]))
    story.append(_section_rule())
    story.append(Spacer(1, 6))
    story.append(Paragraph("Requirements Covered: M3 — Twelve Business Questions (20 pts)  ·  Standalone PDF: OFFICIAL_BUSINESS_ANSWERS.pdf", st["tag"]))
    story.append(Paragraph(
        "Every official answer below is loaded directly from <i>outputs/business_answers.csv</i> and independently verified against "
        "Pandas/NumPy recomputations (<b>abs_diff = 0.0</b> across all 12 questions). Full SQL listings appear in Appendix A.",
        st["body"],
    ))
    story.append(Spacer(1, 6))

    ba_ver = data["ba_ver"]
    for _, r in data["ba"].iterrows():
        qid = str(r["question_id"])
        ans = str(r["answer"]).replace("INR -", f"{MINUS}{CUR}").replace("INR ", CUR)
        scope = str(r["scope"])
        unit = str(r["unit"])
        sql_file = str(r["sql_file"])
        q_block = KeepTogether([
            Paragraph(f"<b>{qid} — {_xml_escape(str(r['official_question']))}</b>", ParagraphStyle("q_hdr", parent=st["h3"], textColor=DEEP_NAVY, spaceBefore=9, spaceAfter=3)),
            _callout(
                f"<b>Direct Answer:</b> <font color='#15803D'><b>{_xml_escape(ans)}</b></font><br/>"
                f"<font size='9.5' color='#475569'><b>Unit:</b> {_xml_escape(unit)}  ·  <b>Scope:</b> {_xml_escape(scope)}  ·  "
                f"<b>Evidence:</b> <i>{_xml_escape(sql_file)}</i> (PASS, 0.0 diff)</font>",
                st, bg=EMERALD_SOFT, accent=EMERALD, pad=7,
            ),
            Spacer(1, 5),
        ])
        story.append(q_block)
    story.append(PageBreak())

    # ---- SECTION 5: EXPERIMENT ANALYSIS (M4) ----
    story.append(_SectionMarker("s5", rec_registry))
    story.append(Paragraph("5. Free Delivery Experiment Analysis (M4)", st["h1_top"]))
    story.append(_section_rule())
    story.append(Spacer(1, 6))
    story.append(Paragraph("Requirements Covered: M4 — Experiment Analysis (20 pts)  ·  Business Question: Q12", st["tag"]))

    story.append(Paragraph(
        f"The randomized free-delivery experiment tests whether waiving the {CUR}25 night delivery fee increases customer demand enough "
        f"to cover the waived fee. All <b>{ev['total_assigned_users']:,}</b> assigned customers "
        f"(free_delivery: <b>{ev['free_delivery_users']:,}</b>; control: <b>{ev['control_users']:,}</b>) are evaluated under "
        "Intention-to-Treat (ITT), retaining zero-order users.",
        st["body"],
    ))
    for b in [
        f"<b>Randomization integrity:</b> Sample Ratio Mismatch test passed ({CHI} = <b>{ev['srm_chi2']:.4f}</b>, p = <b>{ev['srm_p_value']:.4f}</b>); all pre-launch covariates are balanced (|SMD| &lt; 0.10).",
        "<b>Fee compliance:</b> 100.0% zero-fee observed in treatment and 0.0% zero-fee in control.",
        "<b>Shared-resource caveat:</b> Riders and stores are shared across treatment and control customers, so SUTVA interference cannot be ruled out without dispatch logs.",
    ]:
        story.append(Paragraph(f"• {b}", st["bullet"]))
    story.append(Spacer(1, 8))

    story.append(_kpi_grid([
        ("Night Order Lift (ITT, Q12)", "+14.86%", "0.7467 vs. 0.6501 orders/user (p = 1.66e-10)", "#0F766E", TEAL),
        ("Night Var. Contrib / User (ITT)", f"{MINUS}30.96%", f"{MINUS}{CUR}12.48/user (Holm p = 1.10e-47)", "#B91C1C", RED),
        ("Break-Even Lift Required", "+66.37%", "Gap of −51.51 pp vs. observed lift".replace("−", MINUS), "#B45309", AMBER_FILL),
        ("Total (D+N) Var. Contrib / User", f"{MINUS}2.01%", f"Raw p = 0.0204 · Holm p = 0.0814 (not sig. at 5%)", "#5B4B9E", INDIGO),
    ], st))
    story.append(Spacer(1, 10))

    key_ids = [
        "EXP_NIGHT_ORDERS_USER",
        "EXP_NIGHT_VAR_CONTRIB_USER",
        "EXP_NIGHT_CONVERSION",
        "EXP_NIGHT_AOV_COND",
        "EXP_DAY_ORDERS_USER",
        "EXP_TOTAL_ORDERS_USER",
        "EXP_TOTAL_VAR_CONTRIB_USER",
    ]
    exp_names = {
        "EXP_NIGHT_ORDERS_USER": "Night orders / user",
        "EXP_NIGHT_VAR_CONTRIB_USER": f"Night var. contrib / user ({CUR})",
        "EXP_NIGHT_CONVERSION": "Night conversion (%)",
        "EXP_NIGHT_AOV_COND": f"Night AOV, cond. ({CUR})",
        "EXP_DAY_ORDERS_USER": "Day orders / user",
        "EXP_TOTAL_ORDERS_USER": "Total (D+N) orders / user",
        "EXP_TOTAL_VAR_CONTRIB_USER": f"Total (D+N) VC / user ({CUR})",
    }
    er = data["exp_res"]
    exp_rows = [["Outcome (ITT, 42k users)", "Free Del.", "Control", "Rel. %", "Raw p", "Holm p"]]
    for oid in key_ids:
        r = er[er["outcome_id"] == oid].iloc[0]
        exp_rows.append([
            exp_names[oid],
            f"{r['free_delivery_est']:.4f}",
            f"{r['control_est']:.4f}",
            f"{r['rel_lift_pct']:+.2f}%",
            f"{r['p_value_raw']:.2e}" if r["p_value_raw"] < 1e-3 else f"{r['p_value_raw']:.4f}",
            f"{r['p_value_holm_family']:.2e}" if r["p_value_holm_family"] < 1e-3 else f"{r['p_value_holm_family']:.4f}",
        ])
    story.append(_styled_table(exp_rows, [55, 22, 22, 21, 25, 25], st, align_right_cols=(1, 2, 3, 4, 5), font_size=9.9, hdr_font_size=10.3, pad_v=5.2, pad_h=5.0))
    story.append(Paragraph(
        "Table 3: Primary, secondary, and spillover ITT outcomes (Welch t-test + B=3,000 customer-clustered bootstrap). "
        "Important nuance: Night variable contribution/user (−30.96%) IS statistically significant after Holm adjustment (p = 1.10e-47), "
        "while Total (Day+Night) variable contribution/user (−2.01%; raw p = 0.0204) is NOT significant at the 5% level after 5-outcome Holm correction (p = 0.0814)."
        .replace("−", MINUS),
        st["caption"],
    ))

    story.append(PageBreak())
    story.append(Paragraph("Economic Trade-Off &amp; Weekly Novelty Decay", st["h2"]))
    story.append(_chart_exp_comparison(data["exp_ec"]))
    story.append(Paragraph("Figure 5: Observed ITT frequency lift (+14.86%) compared with required break-even lift (+66.37%; pure ₹25 waiver model: +67.59%) and resulting change in night variable contribution per assigned user (−30.96%).".replace("₹", CUR).replace("−", MINUS), st["caption"]))
    story.append(Spacer(1, 8))
    story.append(_chart_weekly_novelty(data["exp_wk"]))
    story.append(Paragraph(f"Figure 6: Weekly night orders/user lift declined from +36.57% (W9) to {MINUS}0.03% (W16); clustered OLS interaction slope = {MINUS}0.003375/week (p &lt; 0.0001), consistent with novelty decay (underlying mechanism not proven). Source: outputs/experiment_weekly_effects.csv.", st["caption"]))
    story.append(Spacer(1, 6))
    story.append(_callout(
        f"<b>Recommended Pilot:</b> Replace blanket {CUR}25 free delivery with a controlled experiment testing partial fees (e.g., {CUR}10), "
        f"minimum-basket waivers (e.g., free {GE} {CUR}599), and targeted segments measured by ITT variable contribution per assigned user.",
        st, bg=RED_SOFT, accent=RED, pad=10,
    ))
    story.append(PageBreak())

    # ---- SECTION 6: INTERACTIVE DASHBOARD (M5) ----
    story.append(_SectionMarker("s6", rec_registry))
    story.append(Paragraph("6. Interactive Dashboard &amp; Capabilities (M5)", st["h1_top"]))
    story.append(_section_rule())
    story.append(Spacer(1, 6))
    story.append(Paragraph("Requirements Covered: M5 — Interactive Dashboard (12 pts)", st["tag"]))
    story.append(Paragraph(
        "The NightOwl Intelligence web application translates all verified outputs into a calm, interactive decision platform that operates "
        "without raw customer-level files or paid API keys. Users can filter across <b>Cities</b>, <b>Day/Night windows</b>, "
        "<b>Active Hour Bands</b>, <b>Weeks 9–16</b>, and <b>Experiment Groups</b> with dynamic filter explanations and callback-safe Reset controls.",
        st["body"],
    ))
    story.append(Spacer(1, 6))
    story.append(_styled_table([
        ["Dashboard Section", "Key Capabilities & Interactive Features", "Business Decisions Supported"],
        ["Overview & Story Mode", "Executive KPIs, primary recommendation, 8-slide interactive walkthrough", "Fast executive alignment"],
        ["Business Answers (Q01–Q12)", "Verified answers, plain-language insights, verbatim SQL, CSV & Prev/Next nav", "Audit & requirement review"],
        ["Financial & City Intelligence", "Contribution bridge, store bubble chart, dynamic filter explanations", "Pricing, city & store strategy"],
        ["Experiment Intelligence", "ITT results, break-even vs. lift, novelty decay, SRM/SUTVA diagnostics", "Free-delivery policy"],
        ["Customer & Ops Intelligence", "Lifecycle segments, cohorts, SLA threshold audit, rider workload", "Retention & reliability"],
        ["Comparison Workshop", "Side-by-side Day/Night, City/City, Treatment/Control & Week/Week views", "Root-cause diagnostics"],
        ["Decision Studio", "One-way sensitivity tornado, city break-even gaps & store-night fixed costs", "Cost-density understanding"],
        ["Bonus Insights & Ask AI", "Daytime spillover, 28-day forecast, verified 60-question library (26 tools)", "Planning & self-service Q&A"],
        ["Reports & Evidence Hub", "PDF/CSV downloads, Data Trust (M1), AI Judgment (M7), Dictionary, Limitations", "Governance & submission"],
    ], [46, 78, 46], st, font_size=9.9, hdr_font_size=10.3, pad_v=5.4, pad_h=5.5))
    story.append(Paragraph("Table 4: Overview of interactive dashboard sections. Multi-filter financial metrics are powered by a safe 576-row aggregate cube reconciled against DuckDB (14/14 parity checks PASS).", st["caption"]))
    story.append(PageBreak())

    # ---- SECTION 7: BONUS 1 — DAYTIME ORDERING & RETENTION ----
    story.append(_SectionMarker("s7", rec_registry))
    story.append(Paragraph("7. Bonus 1 — Daytime Ordering Behaviour &amp; Retention", st["h1_top"]))
    story.append(_section_rule())
    story.append(Spacer(1, 6))
    story.append(Paragraph("Requirements Covered: Bonus 1 — Daytime Ordering Behaviour of Night Users  ·  Supports Q08", st["tag"]))
    story.append(Paragraph(
        "To evaluate whether night delivery cannibalizes daytime demand, NightOwl separates <b>randomized ITT spillover analysis</b> "
        "(all 42,000 assigned users) from <b>observational pre/post comparison</b> of Night Owl adopters (8,968) vs. non-adopters (33,032). "
        "Non-significant daytime tests do not prove zero cannibalization, and observational comparisons do not prove causation.",
        st["body"],
    ))
    story.append(Spacer(1, 4))
    sp_itt = data["spill_itt"].set_index("outcome_id")
    sp_obs = data["spill_obs"]
    story.append(_styled_table([
        ["Analysis / Group", "Metric", "Free Del. / Post", "Control / Pre", "Change", "Statistical Note"],
        ["Randomized ITT (42k)", "Day orders / user", f"{sp_itt.loc['EXP_DAY_ORDERS_USER','free_delivery_est']:.4f}", f"{sp_itt.loc['EXP_DAY_ORDERS_USER','control_est']:.4f}", f"{sp_itt.loc['EXP_DAY_ORDERS_USER','rel_lift_pct']:+.2f}%", "Holm p = 0.3186 (n.s.)"],
        ["Randomized ITT (42k)", "Day VC / user", _fmt_inr(float(sp_itt.loc["EXP_DAY_VAR_CONTRIB_USER", "free_delivery_est"]), 2), _fmt_inr(float(sp_itt.loc["EXP_DAY_VAR_CONTRIB_USER", "control_est"]), 2), f"{sp_itt.loc['EXP_DAY_VAR_CONTRIB_USER','rel_lift_pct']:+.2f}%", "Holm p = 0.3186 (n.s.)"],
        ["Randomized ITT (42k)", "Total orders / user", f"{sp_itt.loc['EXP_TOTAL_ORDERS_USER','free_delivery_est']:.4f}", f"{sp_itt.loc['EXP_TOTAL_ORDERS_USER','control_est']:.4f}", f"{sp_itt.loc['EXP_TOTAL_ORDERS_USER','rel_lift_pct']:+.2f}%", "Holm p = 0.0006 (sig.)"],
        ["Randomized ITT (42k)", "Total VC / user", _fmt_inr(float(sp_itt.loc["EXP_TOTAL_VAR_CONTRIB_USER", "free_delivery_est"]), 2), _fmt_inr(float(sp_itt.loc["EXP_TOTAL_VAR_CONTRIB_USER", "control_est"]), 2), f"{sp_itt.loc['EXP_TOTAL_VAR_CONTRIB_USER','rel_lift_pct']:+.2f}%", "Holm p = 0.0814 (n.s.)"],
        ["Observational (8,968)", "Adopter day ord/u", f"{sp_obs.iloc[0]['post_day_orders_per_user']:.4f}", f"{sp_obs.iloc[0]['pre_day_orders_per_user']:.4f}", f"{sp_obs.iloc[0]['day_orders_delta_post_minus_pre']:+.4f}", "Non-causal selection"],
        ["Observational (33,032)", "Non-adopter day/u", f"{sp_obs.iloc[1]['post_day_orders_per_user']:.4f}", f"{sp_obs.iloc[1]['pre_day_orders_per_user']:.4f}", f"{sp_obs.iloc[1]['day_orders_delta_post_minus_pre']:+.4f}", "Non-causal baseline"],
    ], [36, 31, 24, 24, 20, 35], st, align_right_cols=(2, 3, 4), font_size=9.5, hdr_font_size=10.0, pad_v=4.8, pad_h=4.5))
    story.append(Paragraph("Table 5: Randomized ITT spillover vs. observational pre/post comparison (56 days before vs. 56 days after launch). Sources: outputs/daytime_spillover_itt.csv &amp; daytime_spillover.csv.", st["caption"]))
    story.append(_chart_retention(data["ret"]))
    story.append(Paragraph("Figure 7: Official Q08 night repeat rate (85.72%) alongside complete observation-window cohorts excluding right-censored late adopters. Source: outputs/customer_retention.csv.", st["caption"]))
    story.append(_chart_sla(data["sla"]))
    story.append(Paragraph("Figure 8: Operational SLA audit — Night beats Day on promised-SLA compliance (80.31% vs. 66.58%, Q05), yet Day is faster at every common absolute threshold (median 9.0 min vs. 13.0 min), consistent with the 15-min night vs. 10-min day promise. Source: outputs/delivery_sla_comparison.csv.", st["caption"]))
    story.append(PageBreak())

    # ---- SECTION 8: BONUS 2 — FOUR-WEEK FORECAST ----
    story.append(_SectionMarker("s8", rec_registry))
    story.append(Paragraph("8. Bonus 2 — Four-Week Night-Order Forecast", st["h1_top"]))
    story.append(_section_rule())
    story.append(Spacer(1, 6))
    story.append(Paragraph("Requirements Covered: Bonus 2 — Four-Week Night-Order Demand Forecast  ·  Historical Origin: 2026-11-22", st["tag"]))
    fcm = data["fc_meta"]
    story.append(Paragraph(
        f"Projects daily delivered night orders from historical origin <b>{fcm['forecast_origin']}</b> over a 28-day horizon "
        f"(<b>{fcm['forecast_start']} to {fcm['forecast_end']}</b>). Five candidate models (<i>moving_avg_7</i>, <i>ses</i>, "
        "<i>trend_weekday_ols</i>, <i>naive_last</i>, <i>seasonal_naive_7</i>) were backtested using expanding-window rolling origins "
        "(minimum training window: 21 days). <b>moving_avg_7</b> was selected across all four cities for lowest error and parsimony.",
        st["body"],
    ))
    fc_comp_co = data["fc_comp"][(data["fc_comp"]["series_name"] == "COMPANY") & (data["fc_comp"]["model_name"] == "moving_avg_7")].sort_values("horizon_days")
    fc_tbl = [["Horizon", "Folds", "Obs.", "MAE (Ord/Day)", "RMSE", "WAPE (%)", "Mean Bias"]]
    for _, r in fc_comp_co.iterrows():
        fc_tbl.append([
            f"h = {int(r['horizon_days'])} days", f"{int(r['n_folds'])}", f"{int(r['n_eval_obs'])}",
            f"{r['mean_mae']:.2f}", f"{r['mean_rmse']:.2f}", f"{r['mean_wape_pct']:.3f}%", f"{r['mean_bias']:+.2f}",
        ])
    story.append(_styled_table(fc_tbl, [28, 18, 18, 30, 24, 26, 26], st, align_right_cols=(1, 2, 3, 4, 5, 6), font_size=10.0, hdr_font_size=10.4, pad_v=5.2, pad_h=5.0))
    story.append(Paragraph("Table 6: Selected model (moving_avg_7) pooled company backtest results. Note: 14-day WAPE (3.957%, 4 folds) must NOT be cited as 28-day accuracy (4.507%, 2 folds). Source: outputs/forecast_model_comparison.csv.", st["caption"]))
    story.append(_chart_forecast(data["fc_daily"]))
    story.append(Paragraph(
        f"Figure 9: Bottom-up 28-day delivered night-order forecast — Base: <b>14,151.76 orders ({MINUS}{CUR}3.41 lakh operating loss)</b>; "
        f"P10: 12,139 ({MINUS}{CUR}4.39 lakh); P90: 15,502 ({MINUS}{CUR}2.75 lakh); fixed cost: {CUR}10.30 lakh. "
        "Empirical P10/P90 bands are NOT calibrated 95% prediction intervals. This is a historical-origin forecast, not a live prediction.",
        st["caption"],
    ))

    story.append(PageBreak())
    story.append(Paragraph("Break-Even Requirements &amp; Sensitivity Analysis", st["h2"]))
    be_rows = [["Scope", "Actual", "VC/Ord", "BE Orders", "Gap (+Ord)", "Lift %", f"Fee/Cost +{CUR}"]]
    for _, r in data["be"].iterrows():
        be_rows.append([
            str(r["scope"]), f"{int(r['orders']):,}", f"{CUR}{r['var_contrib_per_order_inr']:.2f}",
            f"{int(r['break_even_orders']):,}", f"+{int(r['additional_orders_needed']):,}",
            f"+{r['required_volume_increase_pct']:.2f}%", f"+{CUR}{r['required_fee_or_cost_improvement_inr']:.2f}",
        ])
    story.append(_styled_table(be_rows, [28, 21, 22, 23, 25, 22, 29], st, align_right_cols=(1, 2, 3, 4, 5, 6), bold_rows=(1,), row_bg_overrides={1: INDIGO_SOFT}, font_size=9.9, hdr_font_size=10.3, pad_v=5.4, pad_h=4.5))
    story.append(Paragraph("Table 7: Break-even volume and per-order lever requirements under constant observed economics. City break-even targets sum to 42,344 vs. pooled company 42,308 due to rounding/mix. Source: outputs/break_even_summary.csv.", st["caption"]))
    story.append(Spacer(1, 8))
    story.append(_chart_sensitivity(data["sens"]))
    story.append(Paragraph(f"Figure 10: One-way sensitivity tornado around the 56-night baseline ({MINUS}{CUR}6,31,513). None of the six tested single-factor changes eliminates the operating loss on its own. Source: outputs/sensitivity_analysis.csv.", st["caption"]))
    story.append(PageBreak())

    # ---- SECTION 9: BONUS 3 — ASK THE DATA ----
    story.append(_SectionMarker("s9", rec_registry))
    story.append(Paragraph("9. Bonus 3 — Ask the Data (Ask NightOwl)", st["h1_top"]))
    story.append(_section_rule())
    story.append(Spacer(1, 6))
    story.append(Paragraph("Requirements Covered: Bonus 3 — Ask the Data  ·  Supports M7 AI Judgment &amp; Reliability", st["tag"]))
    story.append(Paragraph(
        "Ask NightOwl enables managers and judges to query verified metrics, strategic recommendations, store closures, experiment economics, "
        "forecasts, and methodology in plain English. It runs deterministically without requiring an external LLM API key: security guardrails run "
        "first, deterministic intent routing selects among <b>26 allowlisted analytical tools</b>, and lexical <b>BM25</b> retrieval with relevance "
        "gating serves methodology docs — abstaining rather than fabricating answers on out-of-scope queries.",
        st["body"],
    ))
    story.append(Spacer(1, 6))
    story.append(_styled_table([
        ["Evaluation Benchmark", "Recorded Result", "Honest Interpretation"],
        ["Development regression suite (49 cases)", f"{data['ai_eval']['overall_passed']}/{data['ai_eval']['total_cases']} ({data['ai_eval']['overall_pass_rate_pct']}%)", "15/15 adversarial & security tests PASS"],
        ["Frozen unseen held-out set (32 cases)", f"{data['ai_ho']['first_pass_passed']}/{data['ai_ho']['total_cases']} ({data['ai_ho']['first_pass_pass_rate_pct']}%)", "Historical first-pass baseline preserved unchanged"],
        ["Held-out post-fix regression (32 cases)", f"{data['ai_post']['passed']}/{data['ai_post']['total']} ({data['ai_post']['pass_rate_pct']}%)", "Frozen JSON record; current routing parity: 32/32"],
        ["Frozen challenge set (40 cases)", f"{data['ai_ch']['first_pass_passed']}/{data['ai_ch']['total_cases']} ({data['ai_ch']['first_pass_pass_rate_pct']}%)", "100% status accuracy; 4 lexical paraphrase misses"],
        ["Verified Question Library (60 questions)", "60/60 PASS", "Curated supported library — NOT a generalization score"],
    ], [64, 38, 68], st, font_size=9.9, hdr_font_size=10.3, pad_v=5.4, pad_h=5.5))
    story.append(Paragraph("Table 8: Multi-tier copilot evaluation results. Historical frozen baselines (outputs/ai_*_evaluation_summary.json) remain preserved unchanged. Lexical routing does not guarantee universal paraphrase coverage.", st["caption"]))
    story.append(PageBreak())

    # ---- SECTION 10: M7 AI JUDGMENT & VERIFICATION ----
    story.append(_SectionMarker("s10", rec_registry))
    story.append(Paragraph("10. AI Judgment, Human Oversight &amp; Verification (M7)", st["h1_top"]))
    story.append(_section_rule())
    story.append(Spacer(1, 6))
    story.append(Paragraph("Requirements Covered: M7 — AI Judgment &amp; Verification (8 pts)  ·  Full Log: docs/AI_JUDGMENT.md (AJ-001..AJ-023)", st["tag"]))

    story.append(Paragraph("AI-Assisted Development", ParagraphStyle("m7_h2a", parent=st["h2"], spaceBefore=8, spaceAfter=3)))
    story.append(Paragraph(
        "AI tools were used to assist with website development, dashboard design, visual presentation, and folder organization. "
        "They also helped review ideas, identify potential issues, and suggest improvements. This disclosure is distinct from the "
        "Ask NightOwl copilot evaluated in Section 9.",
        ParagraphStyle("m7_ba", parent=st["body"], fontSize=10.8, leading=14.6, spaceAfter=5),
    ))
    story.append(Paragraph("Human Judgment &amp; Verification", ParagraphStyle("m7_h2b", parent=st["h2"], spaceBefore=6, spaceAfter=3)))
    story.append(Paragraph(
        "Project direction, problem understanding, solution design, system architecture, analytical decision-making, business interpretation, "
        "failure analysis, solution refinement, validation, and user-experience decisions were guided by human judgment. "
        "AI suggestions were accepted only after verifying them against business requirements, data evidence, and automated checks.",
        ParagraphStyle("m7_bb", parent=st["body"], fontSize=10.8, leading=14.6, spaceAfter=5),
    ))
    story.append(Spacer(1, 3))
    story.append(_styled_table([
        ["Case", "Area", "What Went Wrong", "Correction & Verified Impact"],
        ["AJ-007", "Refund Matching", "Refund order IDs used '-R' suffix (0 exact joins).", "Stripped terminal '-R'; 100% of 10,005 refunds linked."],
        ["AJ-008", "Cost Period", "Refund-only date 2026-11-23 inflated ledger to 912 nights.", f"Excluded trailing date {ARROW} 896 nights (prevented {CUR}36,800 overstatement)."],
        ["AJ-014", "SLA Speed", "Higher night on-time % suggested faster night delivery.", f"Checked {LE}10/15/20m limits; Day is faster (9.0m vs. 13.0m)."],
        ["AJ-017", "Experiment", "Total VC looked significant before multiplicity control.", "Reported both raw p = 0.0204 and Holm p = 0.0814."],
        ["AJ-006", "CI Build", "Windows-only pywinpty broke Linux CI builds.", "Split platform dependencies; restored green Ubuntu CI."],
        ["AJ-019", "Copilot Safety", "Invalid inputs/edge phrasings bypassed checks or crashed.", "Tightened guardrails; 49/49 dev & 15/15 security PASS."],
        ["AJ-022", "NLU Regression", "Normalizer edits broke previously passing queries.", "Fixed language rules and re-ran regression benchmarks."],
        ["AJ-023", "UI & Chart", "Header overlap and waterfall direction display error.", "Fixed spacing and forced absolute base bar on bridge."],
    ], [18, 28, 59, 65], st, font_size=9.1, hdr_font_size=9.7, pad_v=3.2, pad_h=4.2))
    story.append(Paragraph("Table 9: Representative error catches and verification guardrails (8 key entries from 23 logged records AJ-001..AJ-023 in docs/AI_JUDGMENT.md). Note: AJ-006/007/008/019/023 reflect build/implementation/UI defects; AJ-022 was a normalization regression; AJ-014 and AJ-017 are analytical review guardrails.", ParagraphStyle("t9_cap", parent=st["caption"], fontSize=9.2, leading=12.0, spaceAfter=6)))
    story.append(_callout(
        "<b>Key Learning:</b> AI suggestions require independent verification. Results were cross-checked via <b>13/13 SQL reconciliation assertions</b>, "
        "<b>12/12 DuckDB vs. Pandas checks (0.0 diff)</b>, customer-clustered statistical inference, chronological backtesting, <b>106/106 automated tests</b>, "
        "and visual inspection of rendered UI and PDFs.",
        st, bg=EMERALD_SOFT, accent=EMERALD, pad=7,
    ))
    story.append(PageBreak())

    # ---- SECTION 11: METHODOLOGY, LIMITATIONS & FINAL CONCLUSION ----
    story.append(_SectionMarker("s11", rec_registry))
    story.append(Paragraph("11. Methodology, Limitations &amp; Final Conclusion", st["h1_top"]))
    story.append(_section_rule())
    story.append(Spacer(1, 6))

    story.append(Paragraph("Analytical Limitations", st["h2"]))
    for lim in [
        "<b>Cost model scope:</b> Excludes corporate overhead, payment gateway fees, marketing acquisition cost (CAC), support, spoilage/shrinkage, depreciation, and daytime store rent. Contribution is not company-wide net profit.",
        "<b>Operational telemetry gaps:</b> No cancellation reasons or initiators (customer/store/rider), no live rider shift or idle availability logs, and no store area, SKU stockout, or customer-coordinate data.",
        "<b>Closure &amp; refund gaps:</b> Lease avoidability, post-closure demand retention, and supplier/customer refund-recovery splits are unavailable; closure scenarios require financial due diligence.",
        "<b>Statistical &amp; forecast horizon:</b> Only 56 post-launch days exist (no festival or annual seasonality). Shared riders/stores create potential SUTVA interference. Observational comparisons cannot establish causation.",
    ]:
        story.append(Paragraph(f"• {lim}", st["bullet"]))

    story.append(Paragraph("Recommended Action Roadmap", st["h2"]))
    for act in [
        f"<b>1. End blanket free delivery via controlled pilot:</b> Test {CUR}10 fee, minimum-basket waiver, and targeted cohorts measured by ITT variable contribution per assigned user.",
        "<b>2. Protect &amp; grow Bengaluru (+3.58% gap) and Mumbai (+19.60% gap):</b> Focus on basket value, delivery-fee discipline, and peak-hour efficiency.",
        "<b>3. Conduct store-level due diligence in Hyderabad (+105.02%) and Gurugram (+106.24%):</b> Collect avoidable fixed-cost and customer-distance data before selective closures or hour reductions.",
        "<b>4. Instrument missing telemetry:</b> Add cancellation-reason codes, rider shift/dispatch logs, and refund-recovery attribution before scaling Night Owl.",
    ]:
        story.append(Paragraph(f"• {act}", st["bullet"]))

    story.append(Spacer(1, 14))
    story.append(_callout(
        f"<b>Final Conclusion</b><br/>"
        f"Zippto's Night Owl demonstrates strong customer demand (<b>85.72%</b> repeat rate) and positive order-level unit margin "
        f"(<b>+{CUR}48.71/order</b> before fixed costs), yet low order density in secondary cities and blanket free delivery keep the service unprofitable "
        f"(<b>{MINUS}{CUR}6.32 lakh</b> operating loss). The evidence supports a disciplined <b>RESTRUCTURE</b> — optimize pricing and density in core markets first, "
        "validate selective changes in high-loss cities, and expand only after unit profitability is demonstrated under controlled pilots.",
        st, bg=INDIGO_SOFT, accent=INDIGO, pad=13,
    ))
    story.append(PageBreak())

    # ---- APPENDIX A: REPRODUCIBLE SQL QUERIES (Q01–Q12) ----
    story.append(_SectionMarker("appA", rec_registry))
    story.append(Paragraph("Appendix A — Reproducible Official SQL Queries (Q01–Q12)", st["h1_top"]))
    story.append(_section_rule())
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "All twelve verified SQL queries below appear verbatim from <i>sql/business_questions/Q01.sql–Q12.sql</i>. "
        "For detailed narratives, calculation steps, and supporting charts per question, see the standalone <b>OFFICIAL_BUSINESS_ANSWERS.pdf</b>.",
        st["body"],
    ))
    for i in range(1, 13):
        qid = f"Q{i:02d}"
        sql_path = SQL_DIR / f"{qid}.sql"
        if not sql_path.exists():
            continue
        sql_txt = sql_path.read_text(encoding="utf-8").strip()
        story.append(KeepTogether([
            Paragraph(f"<b>{qid}</b> — sql/business_questions/{qid}.sql", st["h2"]),
            _sql_block(sql_txt, st, width_mm=170),
            Spacer(1, 6),
        ]))

    return story


def build_analysis_report_pdf(data: dict[str, Any], path: Path) -> None:
    """Two-pass build ensuring exact Table of Contents page numbers & 'Page X of Y' footers."""
    st = _report_styles()
    canvas_cls = _make_numbered_canvas(
        "NightOwl Intelligence — Final Analytical & Business Decision Report",
        "India AI Open Round 2",
        "",
    )

    def _new_doc(target_path: Path):
        return SimpleDocTemplate(
            str(target_path), pagesize=A4,
            leftMargin=20 * mm, rightMargin=20 * mm, topMargin=20 * mm, bottomMargin=19 * mm,
            title="NightOwl Intelligence — Final Analytical & Business Decision Report",
        )

    # Pass 1: discover exact section page numbers
    pass1_pages: dict[str, int] = {}
    tmp_path = path.with_suffix(".pass1.tmp")
    _new_doc(tmp_path).build(_build_analysis_story(data, st, {}, pass1_pages), canvasmaker=canvas_cls)
    tmp_path.unlink(missing_ok=True)

    # Pass 2: render final PDF with exact verified Table of Contents page numbers
    final_pages: dict[str, int] = {}
    _new_doc(path).build(_build_analysis_story(data, st, pass1_pages, final_pages), canvasmaker=canvas_cls)


def main() -> int:
    data = _load_data()
    DOCS.mkdir(parents=True, exist_ok=True)
    cfo_path = DOCS / "CFO_MEMO.pdf"
    rep_path = DOCS / "ANALYSIS_REPORT.pdf"
    build_cfo_memo_pdf(data, cfo_path)
    build_analysis_report_pdf(data, rep_path)
    for p in (cfo_path, rep_path):
        pages = len(re.findall(rb"/Type\s*/Page(?!s)\b", p.read_bytes()))
        print(f"Generated {p.relative_to(REPO_ROOT)} ({p.stat().st_size:,} bytes, {pages} page(s))")
    print(f"Font backend: {F_SANS} / {F_MONO} (unicode={HAS_UNICODE})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
