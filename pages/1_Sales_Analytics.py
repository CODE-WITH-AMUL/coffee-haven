"""Page 2: Omnichannel Sales Analytics."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.analytics.profitability import category_profitability_summary, store_performance_ranking
from src.analytics.sales import (
    channel_breakdown,
    compute_kpis,
    payment_type_breakdown,
    sales_time_series,
    weekday_hour_matrix,
)
from src.config import PALETTE
from src.utils.helpers import format_currency, format_integer, format_percent
from src.utils.ui import (
    load_cached_warehouse,
    render_insight_box,
    render_kpi_card,
    render_page_header,
    render_sidebar_branding_and_filters,
)
from src.visualization.sales_charts import (
    plot_category_product_drilldown,
    plot_channel_comparison,
    plot_revenue_trend_by_channel,
    plot_store_channel_breakdown,
    plot_weekday_hour_heatmap,
)


def _get_context():
    if "warehouse" not in st.session_state:
        wh = load_cached_warehouse(None)
        filtered, meta = render_sidebar_branding_and_filters(wh)
        st.session_state["warehouse"] = wh
        st.session_state["filtered_sales"] = filtered
        st.session_state["filter_meta"] = meta
    return (
        st.session_state["warehouse"],
        st.session_state["filtered_sales"],
        st.session_state["filter_meta"],
    )


def render() -> None:
    """Render Sales Analytics page."""
    warehouse, filtered_df, filter_meta = _get_context()

    render_page_header(
        title="Sales Analytics — Integrated Omnichannel View",
        subtitle="Compares In-Store, Click-and-Collect, Web, and Mobile App sales across time, products, and stores.",
        warehouse=warehouse,
        filter_meta=filter_meta,
        filtered_df=filtered_df,
    )

    if filtered_df.empty:
        st.warning("No sales records match the current filter selection.")
        return

    kpis = compute_kpis(filtered_df)
    ch_df = channel_breakdown(filtered_df)

    # Top KPI summary strip
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Total Revenue", format_currency(kpis["total_revenue"]), f"Delivery Fees: {format_currency(kpis['delivery_fees'])}", PALETTE["accent_primary"])
    with c2:
        render_kpi_card("POS Revenue (In-Store + C&C)", format_currency(kpis["pos_revenue"]), f"{format_integer(kpis['pos_transactions'])} receipts | {format_percent(kpis['pos_revenue_pct'])} share", PALETTE["accent_primary"])
    with c3:
        render_kpi_card("Online Revenue (Web + App)", format_currency(kpis["online_revenue"]), f"{format_integer(kpis['online_transactions'])} orders | {format_percent(kpis['online_revenue_pct'])} share", PALETTE["accent_secondary"])
    with c4:
        render_kpi_card("Overall AOV", format_currency(kpis["average_order_value"]), f"{format_integer(kpis['total_transactions'])} total transactions", PALETTE["accent_tertiary"])

    st.markdown("<div class='ch-section-label'>Visualisation 1: Sales by Channel, Store, Product & Time</div>", unsafe_allow_html=True)

    ctrl1, ctrl2, ctrl3 = st.columns([1, 1, 1.2])
    with ctrl1:
        granularity = st.radio("Time Granularity", ["Daily", "Weekly", "Monthly"], horizontal=True)
    with ctrl2:
        channel_dim = st.radio("Channel Grouping", ["Channel Group (POS vs Online)", "Granular Sales Channel"], horizontal=True)
    with ctrl3:
        trend_metric = st.radio("Trend Metric", ["Revenue ($)", "Transactions"], horizontal=True)

    freq_code = {"Daily": "D", "Weekly": "W", "Monthly": "M"}[granularity]
    group_col = "channel_group" if channel_dim.startswith("Channel Group") else "sales_channel"
    metric_col = "total_revenue" if trend_metric.startswith("Revenue") else "transactions"

    ts_df = sales_time_series(filtered_df, freq=freq_code, group_col=group_col)
    st.plotly_chart(
        plot_revenue_trend_by_channel(ts_df, group_col=group_col, freq_label=granularity, metric=metric_col),
        use_container_width=True,
    )

    col_a, col_b = st.columns([1.0, 1.15])
    with col_a:
        st.plotly_chart(plot_channel_comparison(ch_df), use_container_width=True)
    with col_b:
        st.plotly_chart(plot_store_channel_breakdown(filtered_df), use_container_width=True)

    col_c, col_d = st.columns([1.15, 1.0])
    with col_c:
        cat_sub = category_profitability_summary(filtered_df)
        st.plotly_chart(plot_category_product_drilldown(cat_sub), use_container_width=True)
    with col_d:
        heat_df = weekday_hour_matrix(filtered_df)
        st.plotly_chart(plot_weekday_hour_heatmap(heat_df), use_container_width=True)

        st.markdown("**Payment Method Distribution**")
        pay_df = payment_type_breakdown(filtered_df)
        if not pay_df.empty:
            st.dataframe(
                pay_df.rename(
                    columns={
                        "payment_type": "Payment Type",
                        "channel_group": "Channel",
                        "total_revenue": "Revenue ($)",
                        "transactions": "Txns",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )

    st.markdown("<div class='ch-section-label'>Channel & Store Drill-Down Table</div>", unsafe_allow_html=True)
    tab_ch, tab_st = st.tabs(["Channel Summary", "Store Performance"])
    with tab_ch:
        st.dataframe(
            ch_df.rename(
                columns={
                    "channel_group": "Channel Group",
                    "sales_channel": "Sales Channel",
                    "total_revenue": "Total Revenue ($)",
                    "net_item_revenue": "Net Item Revenue ($)",
                    "delivery_fee": "Delivery Fees ($)",
                    "gross_profit": "Gross Profit ($)",
                    "transactions": "Transactions",
                    "units": "Units",
                    "aov": "AOV ($)",
                    "revenue_share_pct": "Rev Share (%)",
                    "margin_pct": "Margin (%)",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )
    with tab_st:
        st.dataframe(store_performance_ranking(filtered_df), use_container_width=True, hide_index=True)

    pos_rows = filtered_df[filtered_df["channel_group"] == "POS"]
    online_rows = filtered_df[filtered_df["channel_group"] == "Online"]
    pos_dates = pd.to_datetime(pos_rows["order_datetime"], errors="coerce").dropna()
    online_dates = pd.to_datetime(online_rows["order_datetime"], errors="coerce").dropna()
    if not pos_dates.empty and not online_dates.empty:
        overlap_start = max(pos_dates.min().date(), online_dates.min().date())
        overlap_end = min(pos_dates.max().date(), online_dates.max().date())
        overlap_text = (
            f"The date ranges overlap from {overlap_start} to {overlap_end}; "
            "use the sidebar date filter for a like-for-like period comparison."
            if overlap_start <= overlap_end
            else "There is no overlapping date coverage in the current selection, so channel comparisons are not period-matched."
        )
    else:
        overlap_text = "At least one channel has no records in the current selection, so a period-matched comparison is unavailable."
    pos_units_per_txn = (
        float(pos_rows["quantity"].sum() / pos_rows["transaction_id"].nunique())
        if not pos_rows.empty and pos_rows["transaction_id"].nunique()
        else 0.0
    )
    online_units_per_txn = (
        float(online_rows["quantity"].sum() / online_rows["transaction_id"].nunique())
        if not online_rows.empty and online_rows["transaction_id"].nunique()
        else 0.0
    )

    render_insight_box(
        "Analytical Note on Online vs POS Comparison",
        (
            f"Current-scope average units per transaction: POS {pos_units_per_txn:.2f}; Online {online_units_per_txn:.2f}. "
            f"{overlap_text} These are descriptive comparisons, not evidence of channel-driven causality."
        ),
        PALETTE["accent_secondary"],
    )


render()
