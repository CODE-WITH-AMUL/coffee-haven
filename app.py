"""Coffee Haven Business Intelligence Platform — Streamlit Entrypoint & Executive Overview."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

# Ensure project root is importable when launched via `streamlit run app.py`
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.analytics.profitability import store_performance_ranking, top_and_bottom_products
from src.analytics.sales import channel_breakdown, compute_kpis, sales_time_series
from src.config import PALETTE, AppMetadata
from src.utils.helpers import format_currency, format_integer, format_percent
from src.utils.ui import (
    inject_enterprise_css,
    load_cached_warehouse,
    render_executive_kpi_strip,
    render_insight_box,
    render_page_header,
    render_sidebar_branding_and_filters,
)
from src.visualization.sales_charts import (
    plot_channel_comparison,
    plot_revenue_trend_by_channel,
)

st.set_page_config(
    page_title=f"{AppMetadata.app_name} | Business Intelligence",
    page_icon=str(PROJECT_ROOT / "assets" / "logo.png"),
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_enterprise_css()


def executive_overview_page() -> None:
    """Render Page 1: Executive Overview."""
    warehouse = st.session_state["warehouse"]
    filtered_df = st.session_state["filtered_sales"]
    filter_meta = st.session_state["filter_meta"]

    render_page_header(
        title="Executive Overview",
        subtitle="Integrated omnichannel sales, customer loyalty reach, and store/product performance summary.",
        warehouse=warehouse,
        filter_meta=filter_meta,
        filtered_df=filtered_df,
    )

    if filtered_df.empty:
        st.warning("No records match the current sidebar filters. Adjust the date range or filter selections.")
        return

    kpis = compute_kpis(filtered_df)
    render_executive_kpi_strip(kpis)
    pos_rows = filtered_df[filtered_df["channel_group"] == "POS"]
    online_rows = filtered_df[filtered_df["channel_group"] == "Online"]
    pos_dates = pd.to_datetime(pos_rows["order_datetime"], errors="coerce")
    online_dates = pd.to_datetime(online_rows["order_datetime"], errors="coerce")
    pos_start = pos_dates.min().date() if not pos_dates.empty else None
    pos_end = pos_dates.max().date() if not pos_dates.empty else None
    online_start = online_dates.min().date() if not online_dates.empty else None
    online_end = online_dates.max().date() if not online_dates.empty else None
    cancel_count = int((~warehouse.sales["is_realized"]).sum())
    all_online_orders = int((warehouse.sales["channel_group"] == "Online").sum())
    cancel_rate = cancel_count / all_online_orders * 100 if all_online_orders else 0.0

    st.markdown("<div class='ch-section-label'>Revenue & Transaction Trajectory</div>", unsafe_allow_html=True)
    col_trend, col_channel = st.columns([1.45, 1.0])

    with col_trend:
        ts_daily = sales_time_series(filtered_df, freq="D", group_col="channel_group")
        st.plotly_chart(
            plot_revenue_trend_by_channel(ts_daily, group_col="channel_group", freq_label="Daily"),
            use_container_width=True,
        )

    with col_channel:
        ch_df = channel_breakdown(filtered_df)
        st.plotly_chart(plot_channel_comparison(ch_df), use_container_width=True)

    st.markdown("<div class='ch-section-label'>Top Products & Store Ranking</div>", unsafe_allow_html=True)
    col_prod, col_store = st.columns([1.0, 1.15])

    top_prods, _ = top_and_bottom_products(filtered_df, metric="gross_profit", n=8)
    store_rank = store_performance_ranking(filtered_df)

    with col_prod:
        st.markdown("**Top Performing Products (by Gross Profit)**")
        if not top_prods.empty:
            disp_prod = top_prods[
                ["product_name", "category", "units_sold", "net_item_revenue", "gross_profit", "profit_margin_pct"]
            ].rename(
                columns={
                    "product_name": "Product",
                    "category": "Category",
                    "units_sold": "Units",
                    "net_item_revenue": "Net Revenue ($)",
                    "gross_profit": "Gross Profit ($)",
                    "profit_margin_pct": "Margin (%)",
                }
            )
            st.dataframe(disp_prod, use_container_width=True, hide_index=True)

    with col_store:
        st.markdown("**Store & Fulfilment Performance Ranking**")
        if not store_rank.empty:
            disp_store = store_rank[
                ["store_label", "transactions", "total_revenue", "gross_profit", "profit_margin_pct", "aov", "performance_tier"]
            ].rename(
                columns={
                    "store_label": "Location",
                    "transactions": "Txns",
                    "total_revenue": "Revenue ($)",
                    "gross_profit": "Gross Profit ($)",
                    "profit_margin_pct": "Margin (%)",
                    "aov": "AOV ($)",
                    "performance_tier": "Status",
                }
            )
            st.dataframe(disp_store, use_container_width=True, hide_index=True)

    st.markdown("<div class='ch-section-label'>Key Management Insights</div>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    with c1:
        render_insight_box(
            "Omnichannel Coverage & Timing",
            (
                f"POS contributes {format_percent(kpis['pos_revenue_pct'])} of filtered realized revenue "
                f"({format_currency(kpis['pos_revenue'])}) across {format_integer(kpis['pos_transactions'])} receipts. "
                f"Online contributes {format_percent(kpis['online_revenue_pct'])} "
                f"({format_currency(kpis['online_revenue'])}) across {format_integer(kpis['online_transactions'])} orders. "
                f"Source coverage: POS {pos_start or 'not available'}–{pos_end or 'not available'}; "
                f"Online {online_start or 'not available'}–{online_end or 'not available'}."
            ),
            PALETTE["accent_primary"],
        )
    with c2:
        total_enrolled = len(warehouse.loyalty_members)
        pts_active = warehouse.loyalty_points["loyalty_member_id"].nunique()
        render_insight_box(
            "Loyalty Reach & Data Linkage",
            (
                f"Although {total_enrolled:,} members are enrolled and {pts_active:,} show points ledger activity, "
                f"only {format_integer(kpis['active_loyalty_ids'])} loyalty IDs appear directly in POS/Online checkout records. "
                "This linkage gap limits customer-level comparisons; improve checkout ID capture before interpreting member-level behaviour."
            ),
            PALETTE["accent_secondary"],
        )
    with c3:
        render_insight_box(
            "Profitability & Order Fulfilment",
            (
                f"Realized item gross margin stands at {format_percent(kpis['gross_margin_pct'])} "
                f"({format_currency(kpis['gross_profit'])} gross profit). The raw extract includes {cancel_count:,} cancelled "
                f"orders ({cancel_rate:.1f}% of online orders); cancelled orders contribute no realized revenue or COGS."
            ),
            PALETTE["accent_tertiary"],
        )


def main() -> None:
    """Initialize cached warehouse, render global sidebar filters, and dispatch pages."""
    try:
        warehouse = load_cached_warehouse(None)
    except Exception as exc:
        st.error(f"Failed to load Coffee Haven datasets: {exc}")
        st.stop()

    filtered_sales, filter_meta = render_sidebar_branding_and_filters(warehouse)
    st.session_state["warehouse"] = warehouse
    st.session_state["filtered_sales"] = filtered_sales
    st.session_state["filter_meta"] = filter_meta

    pages = [
        st.Page(executive_overview_page, title="Executive Overview", url_path="overview", default=True),
        st.Page("pages/1_Sales_Analytics.py", title="Sales Analytics"),
        st.Page("pages/2_Customer_Loyalty.py", title="Customer Loyalty"),
        st.Page("pages/3_Product_Store_Performance.py", title="Product & Store Performance"),
        st.Page("pages/4_Data_Quality.py", title="Data Quality & Processing"),
    ]
    nav = st.navigation(pages)
    nav.run()


if __name__ == "__main__":
    main()
