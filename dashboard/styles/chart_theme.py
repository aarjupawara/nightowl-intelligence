"""Shared light pastel Plotly theme for consistent enterprise visual storytelling."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from dashboard.styles.design_tokens import (
    BG_CARD,
    BORDER_SOFT,
    FONT_FAMILY,
    PASTEL_SEQUENCE,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
)


def base_layout(
    title: str | None = None,
    xaxis_title: str | None = None,
    yaxis_title: str | None = None,
    height: int = 340,
    margin: dict[str, int] | None = None,
    showlegend: bool = True,
) -> dict[str, Any]:
    """Return clean light pastel Plotly layout dict."""
    return {
        "template": "plotly_white",
        "paper_bgcolor": BG_CARD,
        "plot_bgcolor": BG_CARD,
        "font": {"color": TEXT_PRIMARY, "family": FONT_FAMILY, "size": 12},
        "colorway": PASTEL_SEQUENCE,
        "height": height,
        "margin": margin or {"l": 46, "r": 24, "t": 46 if title else 24, "b": 44},
        "title": {
            "text": title or "",
            "font": {"size": 14, "color": TEXT_PRIMARY, "family": FONT_FAMILY},
            "x": 0.01,
            "xanchor": "left",
        } if title else None,
        "xaxis": {
            "title": xaxis_title,
            "gridcolor": BORDER_SOFT,
            "linecolor": "#DCE2EB",
            "tickfont": {"color": TEXT_SECONDARY, "size": 11},
            "title_font": {"color": TEXT_SECONDARY, "size": 11},
            "zeroline": False,
        },
        "yaxis": {
            "title": yaxis_title,
            "gridcolor": BORDER_SOFT,
            "linecolor": "#DCE2EB",
            "tickfont": {"color": TEXT_SECONDARY, "size": 11},
            "title_font": {"color": TEXT_SECONDARY, "size": 11},
            "zerolinecolor": "#94A3B8",
            "zerolinewidth": 1,
        },
        "hoverlabel": {
            "bgcolor": "#263247",
            "font": {"color": "#FFFFFF", "family": FONT_FAMILY, "size": 12},
            "bordercolor": "#263247",
        },
        "legend": {
            "orientation": "h",
            "y": -0.22,
            "x": 0.0,
            "font": {"size": 11, "color": TEXT_SECONDARY},
        },
        "showlegend": showlegend,
    }


def style_figure(
    fig: go.Figure,
    title: str | None = None,
    xaxis_title: str | None = None,
    yaxis_title: str | None = None,
    height: int = 340,
    showlegend: bool = True,
) -> go.Figure:
    """Apply consistent light pastel theme to any Plotly figure."""
    fig.update_layout(**base_layout(title=title, xaxis_title=xaxis_title, yaxis_title=yaxis_title, height=height, showlegend=showlegend))
    fig.update_annotations(font_color=TEXT_MUTED)
    return fig
