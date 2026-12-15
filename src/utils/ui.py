"""Shared Streamlit styling, caching, sidebar filters, and enterprise UI components."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

import pandas as pd
import streamlit as st

from src.config import ASSETS_DIR, PALETTE, AppMetadata
from src.integration.integration import (
    IntegratedWarehouse,
    apply_global_filters,
    build_integrated_warehouse,
)
from src.utils.helpers import format_currency, format_integer, format_percent


@st.cache_data(show_spinner="Loading and integrating Coffee Haven datasets...")
def load_cached_warehouse(data_dir_str: str | None = None) -> IntegratedWarehouse:
    """Cache the deterministic ETL integration pipeline for fast page navigation."""
    return build_integrated_warehouse(data_dir=data_dir_str, save_processed=True)


def inject_enterprise_css() -> None:
    """Apply clean SaaS BI styling with subtle borders and dark charcoal typography."""
    st.markdown(
        f"""
        <style>
            .stApp {{
                background-color: {PALETTE["background"]};
                color: {PALETTE["text_primary"]};
            }}
            .block-container {{
                padding-top: 1.5rem;
                padding-bottom: 2.5rem;
                max-width: 1400px;
            }}
            section[data-testid="stSidebar"] {{
                background-color: {PALETTE["surface"]};
                border-right: 1px solid {PALETTE["border"]};
            }}
            .ch-header-card {{
                background-color: {PALETTE["surface"]};
                border: 1px solid {PALETTE["border"]};
                border-radius: 8px;
                padding: 1.15rem 1.4rem;
                margin-bottom: 1.1rem;
                box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
            }}
            .ch-header-top {{
                display: flex;
                flex-wrap: wrap;
                justify-content: space-between;
                align-items: flex-start;
                gap: 0.75rem;
            }}
            .ch-page-title {{
                font-size: 1.45rem;
                font-weight: 700;
                color: {PALETTE["text_primary"]};
                margin: 0;
                letter-spacing: -0.01em;
            }}
            .ch-page-subtitle {{
                font-size: 0.88rem;
                color: {PALETTE["text_secondary"]};
                margin-top: 0.25rem;
            }}
            .ch-meta-strip {{
                display: flex;
                flex-wrap: wrap;
                gap: 1.25rem;
                margin-top: 0.85rem;
                padding-top: 0.75rem;
                border-top: 1px solid #F1F3F5;
                font-size: 0.80rem;
                color: {PALETTE["text_muted"]};
            }}
            .ch-status-pill {{
                display: inline-block;
                padding: 0.15rem 0.55rem;
                border-radius: 999px;
                background-color: #ECFDF5;
                color: #065F46;
                border: 1px solid #A7F3D0;
                font-size: 0.75rem;
                font-weight: 600;
            }}
            .ch-kpi-card {{
                background-color: {PALETTE["surface"]};
                border: 1px solid {PALETTE["border"]};
                border-top: 3px solid {PALETTE["accent_primary"]};
                border-radius: 8px;
                padding: 0.9rem 1rem;
                box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
                height: 100%;
            }}
            .ch-kpi-label {{
                font-size: 0.76rem;
                font-weight: 600;
                text-transform: uppercase;
                letter-spacing: 0.04em;
                color: {PALETTE["text_muted"]};
                margin-bottom: 0.35rem;
            }}
            .ch-kpi-value {{
                font-size: 1.45rem;
                font-weight: 700;
                color: {PALETTE["text_primary"]};
                line-height: 1.2;
            }}
            .ch-kpi-sub {{
                font-size: 0.78rem;
                color: {PALETTE["text_secondary"]};
                margin-top: 0.35rem;
            }}
            .ch-insight-box {{
                background-color: {PALETTE["surface"]};
                border: 1px solid {PALETTE["border"]};
                border-left: 4px solid {PALETTE["accent_secondary"]};
                border-radius: 6px;
                padding: 0.9rem 1.1rem;
                margin-bottom: 0.75rem;
                font-size: 0.88rem;
                color: {PALETTE["text_secondary"]};
            }}
            .ch-insight-title {{
                font-weight: 700;
                color: {PALETTE["text_primary"]};
                margin-bottom: 0.25rem;
            }}
            .ch-section-label {{
                font-size: 1.02rem;
                font-weight: 700;
                color: {PALETTE["text_primary"]};
                margin: 1.1rem 0 0.55rem 0;
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_branding_and_filters(
    warehouse: IntegratedWarehouse,
) -> Tuple[pd.DataFrame, Dict[str, object]]:
    """Render sidebar logo, global analytical filters, and refresh control."""
    sales = warehouse.sales
    logo_path: Path = ASSETS_DIR / "logo.png"

    with st.sidebar:
        col_logo, col_brand = st.columns([1, 3.2], vertical_alignment="center")
        with col_logo:
            if logo_path.exists():
                st.image(str(logo_path), width=44)
        with col_brand:
            st.markdown(
                f"<div style='font-weight:700;font-size:1.05rem;color:{PALETTE['text_primary']};line-height:1.2;'>"
                f"{AppMetadata.app_name}</div>"
                f"<div style='font-size:0.74rem;color:{PALETTE['text_muted']};'>Business Intelligence</div>",
                unsafe_allow_html=True,
            )

        st.divider()
        st.markdown("**Global Filters**")

        min_date = sales["order_date"].min()
        max_date = sales["order_date"].max()
        selected_dates = st.date_input(
            "Reporting Date Range",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
            key="filter_date_range",
        )
        if isinstance(selected_dates, tuple) and len(selected_dates) == 2:
            date_range = selected_dates
        else:
            date_range = (min_date, max_date)

        all_channels = sorted(sales["sales_channel"].dropna().unique().tolist())
        selected_channels = st.multiselect(
            "Sales Channels",
            options=all_channels,
            default=all_channels,
            key="filter_channels",
        )

        all_stores = sorted(sales["store_label"].dropna().unique().tolist())
        selected_stores = st.multiselect(
            "Stores & Fulfilment Nodes",
            options=all_stores,
            default=all_stores,
            key="filter_stores",
        )

        all_categories = sorted(sales["category"].dropna().unique().tolist())
        selected_categories = st.multiselect(
            "Product Categories",
            options=all_categories,
            default=all_categories,
            key="filter_categories",
        )

        loyalty_option = st.selectbox(
            "Customer Loyalty Segment",
            options=["All", "Loyalty Members Only", "Non-Loyalty Only"],
            index=0,
            key="filter_loyalty",
        )

        include_cancelled = st.checkbox(
            "Include Cancelled Online Orders",
            value=False,
            help="Online orders with status 'Cancelled' are excluded from realized revenue by default.",
            key="filter_include_cancelled",
        )

        st.divider()
        if st.button("Refresh Data Pipeline", use_container_width=True):
            load_cached_warehouse.clear()
            st.rerun()

        st.caption(f"Source: `{warehouse.raw.source_dir.name}` | Processed: {warehouse.processed_at}")

    filtered_sales = apply_global_filters(
        sales,
        date_range=date_range,
        sales_channels=selected_channels,
        store_labels=selected_stores,
        categories=selected_categories,
        loyalty_filter=loyalty_option,
        include_cancelled=include_cancelled,
    )

    filter_meta = {
        "date_range": date_range,
        "selected_channels": selected_channels,
        "selected_stores": selected_stores,
        "selected_categories": selected_categories,
        "loyalty_option": loyalty_option,
        "include_cancelled": include_cancelled,
    }
    return filtered_sales, filter_meta


def render_page_header(
    title: str,
    subtitle: str,
    warehouse: IntegratedWarehouse,
    filter_meta: Dict[str, object],
    filtered_df: pd.DataFrame,
) -> None:
    """Render standardized enterprise dashboard header with reporting period and data status."""
    d_start, d_end = filter_meta["date_range"]
    period_str = f"{d_start} to {d_end}"
    status_label = "Realized Orders (Excl. Cancelled)" if not filter_meta["include_cancelled"] else "All Orders (Incl. Cancelled)"
    record_count = len(filtered_df)
    txn_count = int(filtered_df["transaction_id"].nunique()) if not filtered_df.empty else 0

    st.markdown(
        f"""
        <div class="ch-header-card">
            <div class="ch-header-top">
                <div>
                    <div class="ch-page-title">{title}</div>
                    <div class="ch-page-subtitle">{subtitle}</div>
                </div>
                <span class="ch-status-pill">Pipeline Validated &amp; Integrated</span>
            </div>
            <div class="ch-meta-strip">
                <span><strong>Reporting Period:</strong> {period_str}</span>
                <span><strong>Order Scope:</strong> {status_label}</span>
                <span><strong>Active Scope:</strong> {record_count:,} line items / {txn_count:,} transactions</span>
                <span><strong>Last Processed:</strong> {warehouse.processed_at}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, subtext: str = "", accent_color: str = PALETTE["accent_primary"]) -> None:
    """Render an individual enterprise KPI card."""
    st.markdown(
        f"""
        <div class="ch-kpi-card" style="border-top-color:{accent_color};">
            <div class="ch-kpi-label">{label}</div>
            <div class="ch-kpi-value">{value}</div>
            <div class="ch-kpi-sub">{subtext}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_executive_kpi_strip(kpis: Dict[str, float | int]) -> None:
    """Render the six primary executive KPI cards required across overview dashboards."""
    cols = st.columns(6)
    with cols[0]:
        render_kpi_card(
            "Total Revenue",
            format_currency(kpis["total_revenue"]),
            f"Gross Profit: {format_currency(kpis['gross_profit'])} ({format_percent(kpis['gross_margin_pct'])})",
            PALETTE["accent_primary"],
        )
    with cols[1]:
        render_kpi_card(
            "Total Transactions",
            format_integer(kpis["total_transactions"]),
            f"POS: {format_integer(kpis['pos_transactions'])} | Online: {format_integer(kpis['online_transactions'])}",
            PALETTE["accent_secondary"],
        )
    with cols[2]:
        render_kpi_card(
            "Average Order Value",
            format_currency(kpis["average_order_value"]),
            f"{format_integer(kpis['total_units'])} total units sold",
            PALETTE["accent_tertiary"],
        )
    with cols[3]:
        render_kpi_card(
            "Identified Customers",
            format_integer(kpis["identified_customers"]),
            f"{format_integer(kpis['unique_online_accounts'])} online IDs | {format_integer(kpis['active_loyalty_ids'])} transacting loyalty IDs",
            PALETTE["accent_secondary"],
        )
    with cols[4]:
        render_kpi_card(
            "Loyalty Txn Share",
            format_percent(kpis["loyalty_txn_pct"]),
            f"{format_percent(kpis['loyalty_revenue_pct'])} of total revenue",
            PALETTE["accent_amber"],
        )
    with cols[5]:
        render_kpi_card(
            "Online vs POS Split",
            f"{format_percent(kpis['online_revenue_pct'], 0)} / {format_percent(kpis['pos_revenue_pct'], 0)}",
            f"Online {format_currency(kpis['online_revenue'])} | POS {format_currency(kpis['pos_revenue'])}",
            PALETTE["accent_primary"],
        )


def render_insight_box(title: str, body: str, border_color: str = PALETTE["accent_secondary"]) -> None:
    """Render a clean management insight callout card."""
    st.markdown(
        f"""
        <div class="ch-insight-box" style="border-left-color:{border_color};">
            <div class="ch-insight-title">{title}</div>
            <div>{body}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
