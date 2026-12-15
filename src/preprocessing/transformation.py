"""Data transformation and feature engineering for Coffee Haven tables."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.utils.helpers import get_logger

logger = get_logger("coffee_haven.transformation")


def derive_loyalty_member_features(
    loyalty_members: pd.DataFrame,
    loyalty_points: pd.DataFrame,
) -> pd.DataFrame:
    """Enrich loyalty members with aggregated points balances and empirical activity tiers."""
    members = loyalty_members.copy()

    if loyalty_points.empty:
        members["points_earned"] = 0
        members["points_redeemed"] = 0
        members["points_adjusted"] = 0
        members["net_points"] = 0
        members["points_txn_count"] = 0
        members["pos_points_txns"] = 0
        members["online_points_txns"] = 0
        members["loyalty_tier"] = "No Activity"
        return members

    pts = loyalty_points.copy()
    pts["earn_pts"] = np.where(pts["activity_type"] == "Earn", pts["points"], 0)
    pts["redeem_pts"] = np.where(pts["activity_type"] == "Redeem", pts["points"].abs(), 0)
    pts["adjust_pts"] = np.where(pts["activity_type"] == "Adjust", pts["points"], 0)
    pts["is_pos_pts"] = (pts["source_system"] == "POS").astype(int)
    pts["is_online_pts"] = (pts["source_system"] == "ONLINE").astype(int)

    agg = (
        pts.groupby("loyalty_member_id", as_index=False)
        .agg(
            points_earned=("earn_pts", "sum"),
            points_redeemed=("redeem_pts", "sum"),
            points_adjusted=("adjust_pts", "sum"),
            net_points=("points", "sum"),
            points_txn_count=("points_txn_id", "count"),
            pos_points_txns=("is_pos_pts", "sum"),
            online_points_txns=("is_online_pts", "sum"),
        )
    )

    enriched = members.merge(agg, on="loyalty_member_id", how="left", validate="one_to_one")
    fill_cols = [
        "points_earned",
        "points_redeemed",
        "points_adjusted",
        "net_points",
        "points_txn_count",
        "pos_points_txns",
        "online_points_txns",
    ]
    for col in fill_cols:
        enriched[col] = enriched[col].fillna(0).astype(int)

    # Derive empirical engagement tiers from points_earned among active earners
    active_earned = enriched.loc[enriched["points_earned"] > 0, "points_earned"]
    if len(active_earned) >= 4:
        q25, q50, q75 = active_earned.quantile([0.25, 0.50, 0.75]).tolist()
    else:
        q25, q50, q75 = 25.0, 75.0, 150.0

    def _assign_tier(earned: int, txn_cnt: int) -> str:
        if txn_cnt == 0:
            return "No Activity"
        if earned >= q75 and earned > 0:
            return "Platinum"
        if earned >= q50 and earned > 0:
            return "Gold"
        if earned >= q25 and earned > 0:
            return "Silver"
        return "Bronze"

    enriched["loyalty_tier"] = [
        _assign_tier(e, c) for e, c in zip(enriched["points_earned"], enriched["points_txn_count"])
    ]
    return enriched


def enrich_pos_lines(
    pos_lines: pd.DataFrame,
    pos_header: pd.DataFrame,
    pos_products: pd.DataFrame,
    loyalty_enriched: pd.DataFrame,
) -> pd.DataFrame:
    """Build POS line-level analytical table via strict many-to-one joins."""
    if pos_lines.empty or pos_header.empty:
        return pd.DataFrame()

    # Strict 1-to-many join: deduplicated header (unique pos_receipt_id) -> lines
    pos = pos_lines.merge(pos_header, on="pos_receipt_id", how="inner", validate="many_to_one")
    pos = pos.merge(
        pos_products[
            ["product_id", "product_name", "category", "subcategory", "size", "unit_cost", "list_price", "is_active"]
        ],
        on="product_id",
        how="left",
        validate="many_to_one",
    )
    pos = pos.merge(
        loyalty_enriched[["loyalty_member_id", "loyalty_tier", "primary_store_id"]],
        on="loyalty_member_id",
        how="left",
        validate="many_to_one",
    )

    pos["gross_item_amount"] = (pos["quantity"] * pos["unit_price"]).round(2)
    pos["discount_amount"] = pos["line_discount"].clip(lower=0.0).round(2)
    pos["net_item_revenue"] = (pos["gross_item_amount"] - pos["discount_amount"]).clip(lower=0.0).round(2)
    pos["delivery_fee"] = 0.0
    pos["total_revenue"] = pos["net_item_revenue"]
    pos["cogs"] = (pos["quantity"] * pos["unit_cost"].fillna(0.0)).round(2)
    pos["gross_profit"] = (pos["net_item_revenue"] - pos["cogs"]).round(2)
    pos["profit_margin_pct"] = np.where(
        pos["net_item_revenue"] > 0,
        (pos["gross_profit"] / pos["net_item_revenue"]) * 100.0,
        0.0,
    ).round(2)
    pos["was_over_discounted"] = False

    pos["record_id"] = "POSL-" + pos["pos_line_id"].astype(str)
    pos["transaction_id"] = "POS-" + pos["pos_receipt_id"].astype(str)
    pos["source_system"] = "POS"
    pos["channel_group"] = "POS"
    pos["sales_channel"] = pos["order_channel"]
    pos["fulfilment_type"] = np.where(pos["order_channel"] == "Click-and-Collect", "Pickup", "In-Store")
    pos["order_status"] = "Completed"
    pos["is_realized"] = True
    pos["order_datetime"] = pos["trans_datetime"]
    pos["store_label"] = "Store " + pos["store_id"].astype(str)
    pos["online_customer_id"] = pd.Series(pd.NA, index=pos.index, dtype="Int64")
    pos["is_loyalty_member"] = pos["loyalty_member_id"].notna()
    pos["loyalty_tier"] = pos["loyalty_tier"].fillna("Non-Loyalty")
    pos["customer_id"] = np.where(
        pos["is_loyalty_member"],
        "LOY-" + pos["loyalty_member_id"].astype(str),
        "POS-GUEST-" + pos["pos_receipt_id"].astype(str),
    )
    pos["is_identified_customer"] = pos["is_loyalty_member"]

    logger.info("Transformed %d POS line items across %d unique receipts.", len(pos), pos["transaction_id"].nunique())
    return pos


def enrich_online_orders(
    online_orders: pd.DataFrame,
    online_customers: pd.DataFrame,
    pos_products: pd.DataFrame,
    loyalty_enriched: pd.DataFrame,
) -> pd.DataFrame:
    """Build Online order-level analytical table via strict many-to-one joins."""
    if online_orders.empty:
        return pd.DataFrame()

    oo = online_orders.merge(
        online_customers[["online_customer_id", "city", "loyalty_member_id"]],
        on="online_customer_id",
        how="left",
        validate="many_to_one",
    )
    oo = oo.merge(
        pos_products[
            ["product_id", "product_name", "category", "subcategory", "size", "unit_cost", "list_price", "is_active"]
        ],
        on="product_id",
        how="left",
        validate="many_to_one",
    )
    oo = oo.merge(
        loyalty_enriched[["loyalty_member_id", "loyalty_tier", "primary_store_id"]],
        on="loyalty_member_id",
        how="left",
        validate="many_to_one",
    )

    oo["quantity"] = 1
    oo["unit_price"] = oo["list_price"].fillna(0.0).round(2)
    oo["gross_item_amount"] = oo["unit_price"]
    oo["was_over_discounted"] = oo["discount_amount"] > oo["gross_item_amount"]
    oo["is_realized"] = oo["order_status"] != "Cancelled"
    oo["quantity"] = np.where(oo["is_realized"], oo["quantity"], 0)
    oo["net_item_revenue"] = np.where(
        oo["is_realized"],
        (oo["gross_item_amount"] - oo["discount_amount"]).clip(lower=0.0),
        0.0,
    ).round(2)
    oo["total_revenue"] = np.where(
        oo["is_realized"], oo["net_item_revenue"] + oo["delivery_fee"], 0.0
    ).round(2)
    oo["cogs"] = np.where(oo["is_realized"], oo["unit_cost"].fillna(0.0), 0.0).round(2)
    oo["gross_profit"] = (oo["net_item_revenue"] - oo["cogs"]).round(2)
    oo["profit_margin_pct"] = np.where(
        oo["net_item_revenue"] > 0,
        (oo["gross_profit"] / oo["net_item_revenue"]) * 100.0,
        0.0,
    ).round(2)

    oo["record_id"] = "ONLO-" + oo["online_order_id"].astype(str)
    oo["transaction_id"] = "ONL-" + oo["online_order_id"].astype(str)
    oo["source_system"] = "Online"
    oo["channel_group"] = "Online"
    oo["store_label"] = np.where(
        oo["store_id"].notna(),
        "Store " + oo["store_id"].astype(str),
        np.where(oo["fulfilment_type"] == "Delivery", "Online Delivery Hub", "Online Pickup (Unspecified Store)"),
    )
    oo["is_loyalty_member"] = oo["loyalty_member_id"].notna()
    oo["loyalty_tier"] = oo["loyalty_tier"].fillna("Non-Loyalty")
    oo["customer_id"] = np.where(
        oo["is_loyalty_member"],
        "LOY-" + oo["loyalty_member_id"].astype(str),
        "ONL-" + oo["online_customer_id"].astype(str),
    )
    oo["is_identified_customer"] = True

    logger.info("Transformed %d online orders (%d realized, %d cancelled).", len(oo), oo["is_realized"].sum(), (~oo["is_realized"]).sum())
    return oo
