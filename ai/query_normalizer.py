"""Lightweight generalizable query normalizer for Ask NightOwl (Task H).

Runs AFTER ai/security.py so untrusted raw attack tokens are never obscured before security checks.
Performs unicode/case/currency/abbreviation normalization plus controlled domain typo correction.
"""

from __future__ import annotations

import difflib
import re
import unicodedata

# Controlled business abbreviations (preserves semantic distinctions — never equates profit == contribution).
ABBREVIATIONS: dict[str, str] = {
    "wks": "weeks",
    "wk": "week",
    "ord": "orders",
    "ords": "orders",
    "avg": "average",
    "contrib": "contribution",
    "freq": "frequency",
    "disc": "discount",
    "exp": "experiment",
    "ctrl": "control",
    "pct": "percent",
    "rs": "inr",
    "rs.": "inr",
    "be": "break-even",
    "mom": "month-over-month",
    "wow": "week-over-week",
}

# Curated domain vocabulary for controlled fuzzy typo correction (len >= 5, cutoff = 0.82).
DOMAIN_VOCAB: tuple[str, ...] = (
    "bengaluru", "bangalore", "mumbai", "bombay", "gurugram", "gurgaon", "hyderabad",
    "delivered", "delivery", "duplicate", "duplicates", "removed", "refund", "refunded",
    "refunds", "cancelled", "cancellation", "contribution", "operating", "variable",
    "margin", "profit", "profitability", "discount", "discounts", "experiment", "frequency",
    "economic", "economics", "significance", "statistical", "forecast", "forecasting",
    "accuracy", "backtest", "baseline", "retention", "repeat", "cohort", "cohorts",
    "spillover", "cannibalization", "daytime", "midnight", "overnight", "scenario",
    "simulate", "recommendation", "recommendations", "available", "availability",
    "timestamp", "timestamps", "november", "december", "september", "average", "order", "orders",
    "rider", "riders", "store", "stores", "control", "treatment", "conversion", "interval", "confidence",
    "holiday", "penalty", "subsidy", "waiver", "waiving", "favorite", "opinion", "share", "night",
    "rates", "weeks", "clean", "cleaned", "losses", "loses", "actually", "idle",
    "operations",
)

# Never alter these tokens (exact IDs, numbers, canonical short names, or unknown-city tests!).
PROTECTED_TOKENS = {
    "delhi", "pune", "chennai", "kolkata", "noida", "jaipur", "lucknow", "kochi",
    "indore", "surat", "london", "dubai", "singapore", "night15", "save15",
}


def normalize_query(raw_text: str) -> str:
    """Normalize unicode, currency symbols, business abbreviations, and close domain typos."""
    txt = unicodedata.normalize("NFKC", raw_text).lower().strip()
    txt = txt.replace("\u20b9", " inr ")
    txt = re.sub(r"\brs\.?\s*(?=\d)", "inr ", txt)
    txt = re.sub(r"[\u2013\u2014]", "-", txt)

    tokens = re.findall(r"[a-z0-9_.\-%+₹']+", txt)
    out: list[str] = []
    for tok in tokens:
        clean_tok = tok.strip(".,?!;:")
        if not clean_tok:
            continue
        if clean_tok in ABBREVIATIONS:
            out.append(ABBREVIATIONS[clean_tok])
            continue
        # Preserve official question IDs, store IDs, possessives, numbers, and protected tokens
        if (
            re.match(r"^(q\d{1,2}|w\d{1,2}|s(?:ben|gur|hyd|mum)\d{2}|[+\-]?\d+(?:\.\d+)?%?)$", clean_tok)
            or "'" in clean_tok
            or clean_tok in PROTECTED_TOKENS
            or clean_tok in DOMAIN_VOCAB
            or len(clean_tok) < 5
            or "_" in clean_tok
        ):
            out.append(clean_tok)
            continue
        matches = difflib.get_close_matches(clean_tok, DOMAIN_VOCAB, n=1, cutoff=0.82)
        out.append(matches[0] if matches else clean_tok)

    return " ".join(out)
