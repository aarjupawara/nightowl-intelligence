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
    """Return clean light pastel Plotly layout dict with non-overlapping top legends."""
    top_margin = 68 if (title and showlegend) else (48 if (title or showlegend) else 24)
    return {
        "template": "plotly_white",
        "paper_bgcolor": BG_CARD,
        "plot_bgcolor": BG_CARD,
        "font": {"color": TEXT_PRIMARY, "family": FONT_FAMILY, "size": 12},
        "colorway": PASTEL_SEQUENCE,
        "height": height,
        "margin": margin or {"l": 48, "r": 24, "t": top_margin, "b": 48},
        "title": {
            "text": title or "",
            "font": {"size": 13.5, "color": TEXT_PRIMARY, "family": FONT_FAMILY},
            "x": 0.0,
            "xanchor": "left",
            "y": 0.96,
            "yanchor": "top",
            "yref": "container",
        } if title else None,
        "xaxis": {
            "title": xaxis_title,
            "gridcolor": BORDER_SOFT,
            "linecolor": "#DCE2EB",
            "tickfont": {"color": TEXT_SECONDARY, "size": 11},
            "title_font": {"color": TEXT_SECONDARY, "size": 11},
            "zeroline": False,
            "automargin": True,
        },
        "yaxis": {
            "title": yaxis_title,
            "gridcolor": BORDER_SOFT,
            "linecolor": "#DCE2EB",
            "tickfont": {"color": TEXT_SECONDARY, "size": 11},
            "title_font": {"color": TEXT_SECONDARY, "size": 11},
            "zerolinecolor": "#94A3B8",
            "zerolinewidth": 1,
            "automargin": True,
        },
        "hoverlabel": {
            "bgcolor": "#263247",
            "font": {"color": "#FFFFFF", "family": FONT_FAMILY, "size": 12},
            "bordercolor": "#263247",
        },
        "legend": {
            "orientation": "h",
            "title_text": "",
            "y": 1.02,
            "yanchor": "bottom",
            "x": 0.0,
            "xanchor": "left",
            "font": {"size": 11, "color": TEXT_SECONDARY},
            "bgcolor": "rgba(255,255,255,0)",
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
