"""Centralized light pastel design tokens for NightOwl Intelligence (Phase 8.5)."""

from __future__ import annotations

# Core surfaces & typography
BG_CANVAS = "#F7F8FC"
BG_CARD = "#FFFFFF"
BG_SUBTLE = "#F0F2F9"
TEXT_PRIMARY = "#263247"
TEXT_SECONDARY = "#64748B"
TEXT_MUTED = "#7B89A1"
BORDER = "#DCE2EB"
BORDER_SOFT = "#E8ECF3"

# Pastel categorical & accent palette
LAVENDER = "#A99BE8"
MINT = "#A8DCC9"
SKY = "#A7C7ED"
ROSE = "#F2B8B5"
AMBER = "#F5D6A0"
PEACH = "#F7C7AA"
LILAC = "#C8B9E8"
TEAL = "#83C5BE"

# Accessible dark semantic text & strong markers
POSITIVE_TEXT = "#287653"
NEGATIVE_TEXT = "#A63E45"
ACCENT_TEXT = "#6250A5"
WARNING_TEXT = "#8F6018"

# Soft tinted pill backgrounds
POSITIVE_BG = "#E6F4EE"
NEGATIVE_BG = "#FBEBEC"
ACCENT_BG = "#EFEBF9"
WARNING_BG = "#FDF3E2"
INFO_BG = "#EAF2FB"

FONT_FAMILY = "Inter, Manrope, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"

PASTEL_SEQUENCE = [LAVENDER, SKY, MINT, PEACH, TEAL, AMBER, LILAC, ROSE]

CITY_COLORS = {
    "Bengaluru": MINT,
    "Mumbai": SKY,
    "Gurugram": PEACH,
    "Hyderabad": ROSE,
}

NIGHT_DAY_COLORS = {
    "Night": LAVENDER,
    "Day": SKY,
}

GROUP_COLORS = {
    "free_delivery": LAVENDER,
    "control": TEAL,
}
