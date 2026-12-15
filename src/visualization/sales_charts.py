"""Interactive Plotly charts for omnichannel sales, store, and product analytics."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.config import CHANNEL_COLORS, CURRENCY_SYMBOL, PALETTE
from src.visualization.theme import apply_enterprise_layout, empty_chart_figure


def plot_revenue_trend_by_channel(
    ts_df: pd.DataFrame,
    group_col: str = "channel_group",
    freq_label: str = "Daily",
    metric: str = "total_revenue",
) -> go.Figure:
    """Plot integrated time-series revenue or transaction trend across channels."""
    if ts_df.empty:
        return empty_chart_figure(f"{freq_label} Sales Trend by Channel")

    metric_label = "Revenue ($)" if metric == "total_revenue" else "Transactions"
    fig = px.line(
        ts_df,
        x="period",
        y=metric,
        color=group_col,
        markers=True,
        color_discrete_map=CHANNEL_COLORS,
        custom_data=["transactions", "aov", "gross_profit"],
    )
    hover_val = f"{CURRENCY_SYMBOL}%{{y:,.2f}}" if metric == "total_revenue" else "%{y:,}"
    fig.update_traces(
        line=dict(width=2.4),
        marker=dict(size=5),
        hovertemplate=(
            "<b>%{fullData.name}</b><br>"
            "Period: %{x|%Y-%m-%d}<br>"
            f"{metric_label}: {hover_val}<br>"
            "Transactions: %{customdata[0]:,}<br>"
            f"AOV: {CURRENCY_SYMBOL}%{{customdata[1]:,.2f}}<br>"
            f"Gross Profit: {CURRENCY_SYMBOL}%{{customdata[2]:,.2f}}<extra></extra>"
        ),
    )
    apply_enterprise_layout(
        fig,
        title=f"{freq_label} {metric_label.replace(' ($)', '')} Trend by Channel",
        subtitle="Date coverage follows the filtered source records",
        xaxis_title="Date",
        yaxis_title=metric_label,
        height=390,
    )
    if metric == "total_revenue":
        fig.update_yaxes(tickprefix=CURRENCY_SYMBOL)
    return fig


def plot_channel_comparison(channel_df: pd.DataFrame) -> go.Figure:
    """Plot dual-metric comparison of total revenue and AOV across all four channels."""
    if channel_df.empty:
        return empty_chart_figure("Revenue & AOV by Sales Channel")

    ordered = channel_df.sort_values("total_revenue", ascending=True)
    colors = [CHANNEL_COLORS.get(ch, PALETTE["accent_secondary"]) for ch in ordered["sales_channel"]]

    fig = make_subplots(
        rows=1,
        cols=2,
        shared_yaxes=True,
        horizontal_spacing=0.12,
        subplot_titles=("Total Revenue ($)", "Average Order Value ($)"),
    )
    fig.add_trace(
        go.Bar(
            y=ordered["sales_channel"],
            x=ordered["total_revenue"],
            orientation="h",
            marker_color=colors,
            text=[f"{CURRENCY_SYMBOL}{v:,.0f} ({s:.1f}%)" for v, s in zip(ordered["total_revenue"], ordered["revenue_share_pct"])],
            textposition="auto",
            name="Revenue",
            hovertemplate=(
                "<b>%{y}</b><br>"
                f"Revenue: {CURRENCY_SYMBOL}%{{x:,.2f}}<br>"
                "Transactions: %{customdata[0]:,}<br>"
                "Margin: %{customdata[1]:.1f}%<extra></extra>"
            ),
            customdata=ordered[["transactions", "margin_pct"]].values,
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Bar(
            y=ordered["sales_channel"],
            x=ordered["aov"],
            orientation="h",
            marker_color=colors,
            opacity=0.82,
            text=[f"{CURRENCY_SYMBOL}{v:,.2f}" for v in ordered["aov"]],
            textposition="auto",
            name="AOV",
            hovertemplate=f"<b>%{{y}}</b><br>AOV: {CURRENCY_SYMBOL}%{{x:,.2f}}<extra></extra>",
        ),
        row=1,
        col=2,
    )
    apply_enterprise_layout(
        fig,
        title="Sales Channel Revenue & Basket Value Comparison",
        subtitle="Revenue and transaction value are aggregated from the integrated sales records",
        height=350,
        show_legend=False,
    )
    fig.update_layout(hovermode="closest")
    fig.update_xaxes(tickprefix=CURRENCY_SYMBOL, row=1, col=1)
    fig.update_xaxes(tickprefix=CURRENCY_SYMBOL, row=1, col=2)
    return fig


def plot_store_channel_breakdown(sales_df: pd.DataFrame) -> go.Figure:
    """Plot stacked store & fulfilment node revenue split by sales channel."""
    if sales_df.empty:
        return empty_chart_figure("Revenue by Store & Sales Channel")

    grouped = (
        sales_df.groupby(["store_label", "sales_channel"], as_index=False)
        .agg(
            total_revenue=("total_revenue", "sum"),
            transactions=("transaction_id", "nunique"),
        )
    )
    store_totals = grouped.groupby("store_label")["total_revenue"].sum().sort_values(ascending=False).index.tolist()
    fig = px.bar(
        grouped,
        x="store_label",
        y="total_revenue",
        color="sales_channel",
        barmode="stack",
        category_orders={"store_label": store_totals},
        color_discrete_map=CHANNEL_COLORS,
        custom_data=["transactions"],
    )
    fig.update_traces(
        hovertemplate=(
            "<b>%{x}</b> — %{fullData.name}<br>"
            f"Revenue: {CURRENCY_SYMBOL}%{{y:,.2f}}<br>"
            "Transactions: %{customdata[0]:,}<extra></extra>"
        )
    )
    apply_enterprise_layout(
        fig,
        title="Revenue Mix by Store & Channel",
        subtitle="Store and fulfilment labels are taken from the source transaction records",
        xaxis_title="Store / Fulfilment Node",
        yaxis_title="Total Revenue ($)",
        height=390,
    )
    fig.update_yaxes(tickprefix=CURRENCY_SYMBOL)
    return fig


def plot_category_product_drilldown(cat_sub_df: pd.DataFrame) -> go.Figure:
    """Plot product category and subcategory revenue & gross margin comparison."""
    if cat_sub_df.empty:
        return empty_chart_figure("Product Category & Subcategory Performance")

    ordered = cat_sub_df.sort_values("total_revenue", ascending=True)
    fig = px.bar(
        ordered,
        x="total_revenue",
        y="subcategory",
        color="category",
        orientation="h",
        color_discrete_sequence=[
            PALETTE["accent_primary"],
            PALETTE["accent_secondary"],
            PALETTE["accent_tertiary"],
            PALETTE["accent_amber"],
        ],
        custom_data=["gross_profit", "profit_margin_pct", "units_sold"],
    )
    fig.update_traces(
        hovertemplate=(
            "<b>%{y}</b> (%{fullData.name})<br>"
            f"Revenue: {CURRENCY_SYMBOL}%{{x:,.2f}}<br>"
            f"Gross Profit: {CURRENCY_SYMBOL}%{{customdata[0]:,.2f}}<br>"
            "Margin: %{customdata[1]:.1f}%<br>"
            "Units Sold: %{customdata[2]:,}<extra></extra>"
        )
    )
    apply_enterprise_layout(
        fig,
        title="Subcategory Revenue & Margin Breakdown",
        subtitle="Hover bars for COGS-adjusted gross profit and unit volume",
        xaxis_title="Total Revenue ($)",
        yaxis_title="Subcategory",
        height=490,
    )
    fig.update_layout(hovermode="closest")
    fig.update_xaxes(tickprefix=CURRENCY_SYMBOL)
    return fig


def plot_top_bottom_products(top_df: pd.DataFrame, bottom_df: pd.DataFrame, metric: str = "gross_profit") -> go.Figure:
    """Plot side-by-side Top-N and Bottom-N products by profit or revenue."""
    if top_df.empty and bottom_df.empty:
        return empty_chart_figure("Top vs Underperforming Products")

    label = "Gross Profit ($)" if metric == "gross_profit" else "Total Revenue ($)"
    fig = make_subplots(
        rows=1,
        cols=2,
        horizontal_spacing=0.22,
        subplot_titles=(f"Top {len(top_df)} Products", f"Bottom {len(bottom_df)} Products"),
    )

    t_ord = top_df.sort_values(metric, ascending=True)
    fig.add_trace(
        go.Bar(
            y=[f"{n} (#{pid})" for n, pid in zip(t_ord["product_name"], t_ord["product_id"])],
            x=t_ord[metric],
            orientation="h",
            marker_color=PALETTE["accent_tertiary"],
            name="Top",
            hovertemplate=f"<b>%{{y}}</b><br>{label}: {CURRENCY_SYMBOL}%{{x:,.2f}}<extra></extra>",
        ),
        row=1,
        col=1,
    )

    b_ord = bottom_df.sort_values(metric, ascending=False)
    b_colors = [PALETTE["accent_coral"] if v < 0 else PALETTE["accent_amber"] for v in b_ord[metric]]
    fig.add_trace(
        go.Bar(
            y=[f"{n} (#{pid})" for n, pid in zip(b_ord["product_name"], b_ord["product_id"])],
            x=b_ord[metric],
            orientation="h",
            marker_color=b_colors,
            name="Bottom",
            hovertemplate=f"<b>%{{y}}</b><br>{label}: {CURRENCY_SYMBOL}%{{x:,.2f}}<extra></extra>",
        ),
        row=1,
        col=2,
    )

    apply_enterprise_layout(
        fig,
        title=f"Product Performance Extremes ({label.replace(' ($)', '')})",
        subtitle="Negative bars indicate unit cost exceeded net selling price after discounts",
        height=420,
        show_legend=False,
    )
    fig.update_layout(hovermode="closest")
    fig.update_xaxes(tickprefix=CURRENCY_SYMBOL)
    return fig


def plot_store_profitability_scatter(store_df: pd.DataFrame) -> go.Figure:
    """Plot Revenue vs Gross Margin % quadrant chart for stores and online nodes."""
    if store_df.empty:
        return empty_chart_figure("Store Revenue vs Profit Margin Quadrant")

    tier_colors = {
        "Strong Performer": PALETTE["accent_tertiary"],
        "Mixed / Monitor": PALETTE["accent_amber"],
        "Needs Attention": PALETTE["accent_coral"],
    }
    fig = px.scatter(
        store_df,
        x="total_revenue",
        y="profit_margin_pct",
        size="transactions",
        color="performance_tier",
        text="store_label",
        color_discrete_map=tier_colors,
        size_max=34,
        custom_data=["gross_profit", "aov", "transactions"],
    )
    fig.update_traces(
        textposition="top center",
        hovertemplate=(
            "<b>%{text}</b><br>"
            f"Revenue: {CURRENCY_SYMBOL}%{{x:,.2f}}<br>"
            "Gross Margin: %{y:.1f}%<br>"
            f"Gross Profit: {CURRENCY_SYMBOL}%{{customdata[0]:,.2f}}<br>"
            f"AOV: {CURRENCY_SYMBOL}%{{customdata[1]:,.2f}}<br>"
            "Transactions: %{customdata[2]:,}<extra></extra>"
        ),
    )
    fig.add_vline(x=store_df["total_revenue"].median(), line_dash="dot", line_color=PALETTE["text_muted"])
    fig.add_hline(y=store_df["profit_margin_pct"].median(), line_dash="dot", line_color=PALETTE["text_muted"])

    apply_enterprise_layout(
        fig,
        title="Store Performance Matrix: Revenue vs Gross Margin %",
        subtitle="Dashed lines show medians; bubble size reflects transaction volume",
        xaxis_title="Total Revenue ($)",
        yaxis_title="Gross Margin (%)",
        height=410,
    )
    fig.update_layout(hovermode="closest")
    fig.update_xaxes(tickprefix=CURRENCY_SYMBOL)
    return fig


def plot_weekday_hour_heatmap(matrix_df: pd.DataFrame) -> go.Figure:
    """Plot transaction density across day of week and hour of day."""
    if matrix_df.empty:
        return empty_chart_figure("Transaction Volume by Day & Hour")

    piv = matrix_df.pivot(index="day_of_week", columns="hour_of_day", values="transactions").fillna(0)
    fig = go.Figure(
        data=go.Heatmap(
            z=piv.values,
            x=[f"{int(h):02d}:00" for h in piv.columns],
            y=piv.index.astype(str).tolist(),
            colorscale=[[0.0, "#F3F4F6"], [0.5, "#A67B5B"], [1.0, "#6F4E37"]],
            hovertemplate="<b>%{y} at %{x}</b><br>Transactions: %{z:,}<extra></extra>",
        )
    )
    apply_enterprise_layout(
        fig,
        title="Trading Intensity by Day of Week & Hour",
        subtitle="Darker cells highlight peak transaction windows",
        xaxis_title="Hour of Day",
        yaxis_title="Day of Week",
        height=350,
        show_legend=False,
    )
    fig.update_layout(hovermode="closest")
    return fig
