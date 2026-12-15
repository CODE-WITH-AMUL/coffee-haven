"""Consistent Plotly enterprise chart styling and empty-state helpers."""

from __future__ import annotations

import plotly.graph_objects as go

from src.config import PALETTE


def apply_enterprise_layout(
    fig: go.Figure,
    title: str,
    subtitle: str = "",
    height: int = 390,
    xaxis_title: str = "",
    yaxis_title: str = "",
    show_legend: bool = True,
) -> go.Figure:
    """Apply clean, minimal SaaS BI typography, gridlines, and hover formatting."""
    full_title = (
        f"<b>{title}</b><br><span style='font-size:12px;color:{PALETTE['text_muted']};font-weight:normal'>{subtitle}</span>"
        if subtitle
        else f"<b>{title}</b>"
    )
    fig.update_layout(
        title=dict(
            text=full_title,
            x=0.0,
            xanchor="left",
            font=dict(size=15, color=PALETTE["text_primary"], family="Inter, Segoe UI, sans-serif"),
        ),
        height=height,
        margin=dict(l=16, r=16, t=58 if subtitle else 44, b=16),
        paper_bgcolor=PALETTE["surface"],
        plot_bgcolor=PALETTE["surface"],
        font=dict(size=12, color=PALETTE["text_secondary"], family="Inter, Segoe UI, sans-serif"),
        showlegend=show_legend,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            bgcolor="rgba(255,255,255,0)",
            font=dict(size=11, color=PALETTE["text_secondary"]),
        ),
        hovermode="x unified",
        hoverlabel=dict(
            bgcolor="#FFFFFF",
            bordercolor=PALETTE["border"],
            font=dict(size=12, color=PALETTE["text_primary"]),
        ),
    )
    fig.update_xaxes(
        title_text=xaxis_title,
        showgrid=False,
        linecolor=PALETTE["border"],
        tickfont=dict(size=11, color=PALETTE["text_muted"]),
        title_font=dict(size=11, color=PALETTE["text_secondary"]),
    )
    fig.update_yaxes(
        title_text=yaxis_title,
        showgrid=True,
        gridcolor="#F1F3F5",
        zeroline=True,
        zerolinecolor=PALETTE["border"],
        tickfont=dict(size=11, color=PALETTE["text_muted"]),
        title_font=dict(size=11, color=PALETTE["text_secondary"]),
    )
    return fig


def empty_chart_figure(title: str, message: str = "No data matches the active filter selection.") -> go.Figure:
    """Return a clean placeholder figure when filtered data is empty."""
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        x=0.5,
        y=0.5,
        xref="paper",
        yref="paper",
        showarrow=False,
        font=dict(size=13, color=PALETTE["text_muted"]),
    )
    return apply_enterprise_layout(fig, title=title, height=300, show_legend=False)
