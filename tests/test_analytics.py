"""Unit tests for sales, customer loyalty, and profitability analytics."""

from __future__ import annotations

import pandas as pd

from src.analytics.customers import (
    loyalty_tier_summary,
    loyalty_vs_non_loyalty_summary,
    online_repeat_frequency_comparison,
)
from src.analytics.profitability import product_performance_summary, store_performance_ranking
from src.analytics.sales import compute_kpis, sales_time_series
from src.integration.integration import apply_global_filters, build_integrated_warehouse


def test_empty_dataframe_analytics_are_safe() -> None:
    """Analytics functions return safe empty structures or zero KPIs for empty DataFrames."""
    empty_df = pd.DataFrame()
    kpis = compute_kpis(empty_df)
    assert kpis["total_revenue"] == 0.0
    assert kpis["total_transactions"] == 0
    assert sales_time_series(empty_df).empty
    assert loyalty_vs_non_loyalty_summary(empty_df).empty
    assert product_performance_summary(empty_df).empty
    assert store_performance_ranking(empty_df).empty


def test_kpi_and_profit_consistency_on_real_data() -> None:
    """Verify KPIs, POS+Online revenue sum, and COGS-based gross profit on realized sales."""
    wh = build_integrated_warehouse(save_processed=False)
    realized = apply_global_filters(wh.sales, include_cancelled=False)
    kpis = compute_kpis(realized)

    assert kpis["total_transactions"] == 2135
    assert round(kpis["pos_revenue"] + kpis["online_revenue"], 2) == round(kpis["total_revenue"], 2)
    assert round(kpis["net_item_revenue"] - kpis["total_cogs"], 2) == round(kpis["gross_profit"], 2)
    assert kpis["gross_profit"] < kpis["total_revenue"]


def test_loyalty_tier_and_online_frequency_metrics() -> None:
    """Verify loyalty tier counts sum to 2,000 members and online frequency separates segments."""
    wh = build_integrated_warehouse(save_processed=False)
    realized = apply_global_filters(wh.sales, include_cancelled=False)

    tiers = loyalty_tier_summary(wh.loyalty_members, realized)
    assert int(tiers["member_count"].sum()) == 2000

    freq = online_repeat_frequency_comparison(realized)
    assert set(freq["customer_segment"]) == {"Loyalty Member", "Non-Loyalty"}
    assert (freq["avg_orders_per_customer"] > 1.0).all()
