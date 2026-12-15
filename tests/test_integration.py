"""Integration tests verifying non-inflating joins and real Coffee Haven warehouse output."""

from __future__ import annotations

import pandas as pd

from src.integration.integration import apply_global_filters, build_integrated_warehouse
from src.preprocessing.transformation import enrich_online_orders


def test_full_warehouse_integration_prevents_pos_inflation() -> None:
    """Ensure POS line count matches 1,628 matched lines rather than 2,992 inflated join rows."""
    wh = build_integrated_warehouse(save_processed=False)
    pos_rows = wh.sales[wh.sales["channel_group"] == "POS"]
    online_rows = wh.sales[wh.sales["channel_group"] == "Online"]

    assert len(pos_rows) == 1628
    assert pos_rows["transaction_id"].nunique() == 638
    assert len(online_rows) == 2000
    assert online_rows["transaction_id"].nunique() == 2000
    assert int(online_rows["is_realized"].sum()) == 1497
    cancelled = online_rows[~online_rows["is_realized"]]
    assert not cancelled.empty
    assert float(cancelled["total_revenue"].sum()) == 0.0
    assert float(cancelled["cogs"].sum()) == 0.0
    assert int(cancelled["quantity"].sum()) == 0


def test_over_discounted_online_order_floors_revenue_at_zero() -> None:
    """When discount_amount exceeds product list_price, net_item_revenue is floored at 0.00."""
    orders = pd.DataFrame(
        {
            "online_order_id": pd.Series([80001], dtype="Int64"),
            "online_customer_id": pd.Series([10001], dtype="Int64"),
            "order_datetime": pd.to_datetime(["2024-03-10 10:00"]),
            "order_status": ["Completed"],
            "sales_channel": ["Web"],
            "fulfilment_type": ["Delivery"],
            "store_id": pd.Series([pd.NA], dtype="Int64"),
            "delivery_fee": [2.50],
            "discount_amount": [2.00],
            "payment_type": ["Card"],
            "product_id": pd.Series([1], dtype="Int64"),
        }
    )
    customers = pd.DataFrame(
        {
            "online_customer_id": pd.Series([10001], dtype="Int64"),
            "city": ["TestCity"],
            "loyalty_member_id": pd.Series([pd.NA], dtype="Int64"),
        }
    )
    products = pd.DataFrame(
        {
            "product_id": pd.Series([1], dtype="Int64"),
            "product_name": ["Espresso"],
            "category": ["Coffee"],
            "subcategory": ["Espresso"],
            "size": ["S"],
            "unit_cost": [0.60],
            "list_price": [1.50],
            "is_active": [True],
        }
    )
    loyalty = pd.DataFrame(
        {
            "loyalty_member_id": pd.Series([], dtype="Int64"),
            "loyalty_tier": pd.Series([], dtype="object"),
            "primary_store_id": pd.Series([], dtype="Int64"),
        }
    )

    enriched = enrich_online_orders(orders, customers, products, loyalty)
    assert bool(enriched.loc[0, "was_over_discounted"]) is True
    assert float(enriched.loc[0, "net_item_revenue"]) == 0.0
    assert float(enriched.loc[0, "total_revenue"]) == 2.50


def test_global_filters_handle_empty_and_channel_slices() -> None:
    """Global filters accurately slice by channel and gracefully handle empty selections."""
    wh = build_integrated_warehouse(save_processed=False)
    web_only = apply_global_filters(wh.sales, sales_channels=["Web"], include_cancelled=False)
    assert not web_only.empty
    assert set(web_only["sales_channel"].unique()) == {"Web"}

    empty_slice = apply_global_filters(wh.sales, sales_channels=[])
    assert empty_slice.empty
