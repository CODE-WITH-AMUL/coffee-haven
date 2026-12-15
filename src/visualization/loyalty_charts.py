"""Interactive Plotly charts for Loyalty vs Non-Loyalty behaviour and tier analytics."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.config import CHANNEL_COLORS, CURRENCY_SYMBOL, LOYALTY_COLORS, PALETTE
from src.visualization.theme import apply_enterprise_layout, empty_chart_figure


def plot_loyalty_spend_and_aov(summary_df: pd.DataFrame, online_freq_df: pd.DataFrame) -> go.Figure:
    """Plot Loyalty vs Non-Loyalty AOV, revenue share, and Online repeat frequency."""
    if summary_df.empty:
        return empty_chart_figure("Loyalty vs Non-Loyalty Purchasing Behaviour")

    fig = make_subplots(
        rows=1,
        cols=3,
        subplot_titles=(
            "Total Revenue ($)",
            "Average Order Value ($)",
            "Online Orders per Customer",
        ),
        horizontal_spacing=0.10,
    )

    colors = [LOYALTY_COLORS.get(s, PALETTE["neutral_bar"]) for s in summary_df["customer_segment"]]
    fig.add_trace(
        go.Bar(
            x=summary_df["customer_segment"],
            y=summary_df["total_revenue"],
            marker_color=colors,
            text=[f"{CURRENCY_SYMBOL}{v:,.0f}" for v in summary_df["total_revenue"]],
            textposition="auto",
            name="Revenue",
            hovertemplate=f"<b>%{{x}}</b><br>Revenue: {CURRENCY_SYMBOL}%{{y:,.2f}}<extra></extra>",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Bar(
            x=summary_df["customer_segment"],
            y=summary_df["aov"],
            marker_color=colors,
            text=[f"{CURRENCY_SYMBOL}{v:,.2f}" for v in summary_df["aov"]],
            textposition="auto",
            name="AOV",
            hovertemplate=f"<b>%{{x}}</b><br>AOV: {CURRENCY_SYMBOL}%{{y:,.2f}}<extra></extra>",
        ),
        row=1,
        col=2,
    )

    if not online_freq_df.empty:
        freq_colors = [LOYALTY_COLORS.get(s, PALETTE["neutral_bar"]) for s in online_freq_df["customer_segment"]]
        fig.add_trace(
            go.Bar(
                x=online_freq_df["customer_segment"],
                y=online_freq_df["avg_orders_per_customer"],
                marker_color=freq_colors,
                text=[f"{v:.2f}x" for v in online_freq_df["avg_orders_per_customer"]],
                textposition="auto",
                name="Online Frequency",
                hovertemplate="<b>%{x}</b><br>Avg Online Orders: %{y:.2f}<extra></extra>",
            ),
            row=1,
            col=3,
        )

    apply_enterprise_layout(
        fig,
        title="Loyalty vs Non-Loyalty Spend, Basket Value & Online Frequency",
        subtitle="Descriptive comparison only; observed differences do not establish causal programme effects",
        height=380,
        show_legend=False,
    )
    fig.update_layout(hovermode="closest")
    fig.update_yaxes(tickprefix=CURRENCY_SYMBOL, row=1, col=1)
    fig.update_yaxes(tickprefix=CURRENCY_SYMBOL, row=1, col=2)
    return fig


def plot_channel_preference_by_loyalty(pref_df: pd.DataFrame) -> go.Figure:
    """Plot 100%-normalized channel mix comparing Loyalty vs Non-Loyalty transactions."""
    if pref_df.empty:
        return empty_chart_figure("Channel Preference by Loyalty Status")

    fig = px.bar(
        pref_df,
        x="customer_segment",
        y="txn_share_pct",
        color="sales_channel",
        barmode="stack",
        color_discrete_map=CHANNEL_COLORS,
        text=[f"{v:.1f}%" for v in pref_df["txn_share_pct"]],
        custom_data=["transactions", "total_revenue"],
    )
    fig.update_traces(
        textposition="inside",
        hovertemplate=(
            "<b>%{x}</b> — %{fullData.name}<br>"
            "Transaction Share: %{y:.1f}%<br>"
            "Transactions: %{customdata[0]:,}<br>"
            f"Revenue: {CURRENCY_SYMBOL}%{{customdata[1]:,.2f}}<extra></extra>"
        ),
    )
    apply_enterprise_layout(
        fig,
        title="Sales Channel Preference: Loyalty vs Non-Loyalty",
        subtitle="Share of recorded transactions by channel within each customer segment",
        xaxis_title="Customer Segment",
        yaxis_title="Share of Transactions (%)",
        height=390,
    )
    fig.update_layout(hovermode="closest")
    return fig


def plot_loyalty_tier_performance(tier_df: pd.DataFrame) -> go.Figure:
    """Plot enrolled members and average points earned/redeemed across engagement tiers."""
    if tier_df.empty:
        return empty_chart_figure("Loyalty Tier Distribution & Points Balance")

    active_tiers = tier_df[tier_df["loyalty_tier"] != "No Activity"].copy()
    if active_tiers.empty:
        active_tiers = tier_df.copy()

    fig = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=("Active Tier Member Count", "Avg Points Earned vs Redeemed"),
        horizontal_spacing=0.14,
    )
    fig.add_trace(
        go.Bar(
            x=active_tiers["loyalty_tier"].astype(str),
            y=active_tiers["member_count"],
            marker_color=PALETTE["accent_secondary"],
            text=active_tiers["member_count"],
            textposition="auto",
            name="Members",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Bar(
            x=active_tiers["loyalty_tier"].astype(str),
            y=active_tiers["avg_points_earned"],
            marker_color=PALETTE["accent_tertiary"],
            name="Avg Earned",
        ),
        row=1,
        col=2,
    )
    fig.add_trace(
        go.Bar(
            x=active_tiers["loyalty_tier"].astype(str),
            y=active_tiers["avg_points_redeemed"],
            marker_color=PALETTE["accent_amber"],
            name="Avg Redeemed",
        ),
        row=1,
        col=2,
    )
    apply_enterprise_layout(
        fig,
        title="Loyalty Engagement Tiers (Points Ledger Cohort)",
        subtitle="Tier membership is derived from points-ledger activity and is not a causal measure of sales lift",
        height=380,
    )
    fig.update_layout(barmode="group", hovermode="closest")
    return fig


def plot_category_preference_by_loyalty(cat_df: pd.DataFrame) -> go.Figure:
    """Compare product category spend share between Loyalty and Non-Loyalty segments."""
    if cat_df.empty:
        return empty_chart_figure("Category Mix by Loyalty Status")

    fig = px.bar(
        cat_df,
        x="category",
        y="rev_share_pct",
        color="customer_segment",
        barmode="group",
        color_discrete_map=LOYALTY_COLORS,
        text=[f"{v:.1f}%" for v in cat_df["rev_share_pct"]],
        custom_data=["total_revenue", "units"],
    )
    fig.update_traces(
        textposition="outside",
        hovertemplate=(
            "<b>%{x}</b> — %{fullData.name}<br>"
            "Revenue Share: %{y:.1f}%<br>"
            f"Revenue: {CURRENCY_SYMBOL}%{{customdata[0]:,.2f}}<br>"
            "Units: %{customdata[1]:,}<extra></extra>"
        ),
    )
    apply_enterprise_layout(
        fig,
        title="Product Category Spend Share: Loyalty vs Non-Loyalty",
        subtitle="Compares each category's share of revenue within the two customer segments",
        xaxis_title="Product Category",
        yaxis_title="Segment Revenue Share (%)",
        height=390,
    )
    fig.update_layout(hovermode="closest")
    return fig
