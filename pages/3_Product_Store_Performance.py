"""Page 4: Product and Store Profitability Performance."""

from __future__ import annotations

import streamlit as st

from src.analytics.profitability import (
    category_profitability_summary,
    loss_making_summary,
    product_performance_summary,
    store_performance_ranking,
    top_and_bottom_products,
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
    plot_store_profitability_scatter,
    plot_top_bottom_products,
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
    """Render Product & Store Performance page."""
    warehouse, filtered_df, filter_meta = _get_context()

    render_page_header(
        title="Product & Store Profitability Performance",
        subtitle="Evaluates true COGS-adjusted gross profit, margin %, store rankings, and loss-making items.",
        warehouse=warehouse,
        filter_meta=filter_meta,
        filtered_df=filtered_df,
    )

    if filtered_df.empty:
        st.warning("No sales records match the active filter selection.")
        return

    prod_df = product_performance_summary(filtered_df)
    store_df = store_performance_ranking(filtered_df)
    cat_df = category_profitability_summary(filtered_df)
    loss_df = loss_making_summary(filtered_df)

    total_net_item_rev = float(filtered_df["net_item_revenue"].sum())
    total_cogs = float(filtered_df["cogs"].sum())
    total_profit = float(filtered_df["gross_profit"].sum())
    margin_pct = (total_profit / total_net_item_rev * 100.0) if total_net_item_rev else 0.0
    loss_records = int(filtered_df["is_loss_making"].sum())
    loss_amount = float(filtered_df.loc[filtered_df["is_loss_making"], "gross_profit"].sum())

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Net Item Revenue", format_currency(total_net_item_rev), f"Total COGS: {format_currency(total_cogs)}", PALETTE["accent_primary"])
    with c2:
        render_kpi_card("Gross Profit", format_currency(total_profit), f"Item Gross Margin: {format_percent(margin_pct)}", PALETTE["accent_tertiary"])
    with c3:
        render_kpi_card("Active SKUs Sold", format_integer(len(prod_df)), f"Across {cat_df['category'].nunique()} categories", PALETTE["accent_secondary"])
    with c4:
        render_kpi_card("Loss-Making Line Items", format_integer(loss_records), f"Gross loss impact: {format_currency(loss_amount)}", PALETTE["accent_coral"])

    st.markdown("<div class='ch-section-label'>Store Performance & Margin Quadrant</div>", unsafe_allow_html=True)
    col_quad, col_rank = st.columns([1.15, 1.0])
    with col_quad:
        st.plotly_chart(plot_store_profitability_scatter(store_df), use_container_width=True)
    with col_rank:
        st.markdown("**Store & Fulfilment Node Ranking**")
        st.dataframe(
            store_df[
                ["store_label", "total_revenue", "pos_revenue", "online_revenue", "gross_profit", "profit_margin_pct", "aov", "performance_tier"]
            ].rename(
                columns={
                    "store_label": "Location",
                    "total_revenue": "Total Rev ($)",
                    "pos_revenue": "POS ($)",
                    "online_revenue": "Online ($)",
                    "gross_profit": "Profit ($)",
                    "profit_margin_pct": "Margin (%)",
                    "aov": "AOV ($)",
                    "performance_tier": "Tier",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )

    st.markdown("<div class='ch-section-label'>Top vs Underperforming Products</div>", unsafe_allow_html=True)
    ctrl_metric, ctrl_n = st.columns([1.2, 1])
    with ctrl_metric:
        rank_metric = st.radio("Rank Products By", ["gross_profit", "total_revenue"], format_func=lambda x: "Gross Profit ($)" if x == "gross_profit" else "Total Revenue ($)", horizontal=True)
    with ctrl_n:
        top_n = st.slider("Number of Top / Bottom SKUs", min_value=5, max_value=20, value=10, step=1)

    top_p, bottom_p = top_and_bottom_products(filtered_df, metric=rank_metric, n=top_n)
    st.plotly_chart(plot_top_bottom_products(top_p, bottom_p, metric=rank_metric), use_container_width=True)

    tab_prod, tab_cat, tab_loss = st.tabs(["Full SKU Profitability", "Category & Subcategory Margins", "Loss-Making Items Audit"])
    with tab_prod:
        st.dataframe(prod_df, use_container_width=True, hide_index=True)
    with tab_cat:
        st.dataframe(cat_df, use_container_width=True, hide_index=True)
    with tab_loss:
        if loss_df.empty:
            st.info("No negative-margin line items exist in the current filter selection.")
        else:
            st.dataframe(loss_df, use_container_width=True, hide_index=True)

    render_insight_box(
        "Cost Basis & Margin Methodology",
        (
            "Profitability is calculated strictly from Net Item Revenue (excluding pass-through delivery fees) minus standard "
            "product COGS (quantity x unit_cost from pos_products_1000.csv). Negative gross margins occur where POS unit_price "
            "was discounted below catalogue list_price/unit_cost or where online order discounts exceeded product margin."
        ),
        PALETTE["accent_tertiary"],
    )


render()
