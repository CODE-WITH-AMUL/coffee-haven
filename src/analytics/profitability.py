"""Product and store profitability analytics using actual unit cost data."""

from __future__ import annotations

from typing import Tuple

import numpy as np
import pandas as pd


def product_performance_summary(sales_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate product-level units, net revenue, COGS, gross profit, and margin %."""
    if sales_df.empty:
        return pd.DataFrame()

    agg = (
        sales_df.groupby(
            ["product_id", "product_name", "category", "subcategory", "size", "is_active"],
            as_index=False,
        )
        .agg(
            units_sold=("quantity", "sum"),
            transactions=("transaction_id", "nunique"),
            gross_item_amount=("gross_item_amount", "sum"),
            discount_amount=("discount_amount", "sum"),
            net_item_revenue=("net_item_revenue", "sum"),
            total_revenue=("total_revenue", "sum"),
            cogs=("cogs", "sum"),
            gross_profit=("gross_profit", "sum"),
            loss_making_records=("is_loss_making", "sum"),
        )
    )

    agg["profit_margin_pct"] = np.where(
        agg["net_item_revenue"] > 0,
        (agg["gross_profit"] / agg["net_item_revenue"]) * 100.0,
        0.0,
    ).round(2)
    agg["avg_selling_price"] = np.where(
        agg["units_sold"] > 0,
        agg["net_item_revenue"] / agg["units_sold"],
        0.0,
    ).round(2)
    for col in ["gross_item_amount", "discount_amount", "net_item_revenue", "total_revenue", "cogs", "gross_profit"]:
        agg[col] = agg[col].round(2)
    return agg.sort_values("gross_profit", ascending=False).reset_index(drop=True)


def top_and_bottom_products(
    sales_df: pd.DataFrame,
    metric: str = "gross_profit",
    n: int = 10,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Return top-N and bottom-N products ranked by the selected performance metric."""
    prod = product_performance_summary(sales_df)
    if prod.empty or metric not in prod.columns:
        return pd.DataFrame(), pd.DataFrame()
    top_df = prod.sort_values(metric, ascending=False).head(n).reset_index(drop=True)
    bottom_df = prod.sort_values(metric, ascending=True).head(n).reset_index(drop=True)
    return top_df, bottom_df


def category_profitability_summary(sales_df: pd.DataFrame) -> pd.DataFrame:
    """Summarize revenue, COGS, gross profit, and margin % across categories and subcategories."""
    if sales_df.empty:
        return pd.DataFrame()

    agg = (
        sales_df.groupby(["category", "subcategory"], as_index=False)
        .agg(
            units_sold=("quantity", "sum"),
            transactions=("transaction_id", "nunique"),
            net_item_revenue=("net_item_revenue", "sum"),
            total_revenue=("total_revenue", "sum"),
            cogs=("cogs", "sum"),
            gross_profit=("gross_profit", "sum"),
        )
    )
    agg["profit_margin_pct"] = np.where(
        agg["net_item_revenue"] > 0,
        (agg["gross_profit"] / agg["net_item_revenue"]) * 100.0,
        0.0,
    ).round(2)
    for col in ["net_item_revenue", "total_revenue", "cogs", "gross_profit"]:
        agg[col] = agg[col].round(2)
    return agg.sort_values("gross_profit", ascending=False).reset_index(drop=True)


def store_performance_ranking(sales_df: pd.DataFrame) -> pd.DataFrame:
    """Rank stores and online fulfilment nodes by revenue, profit, AOV, and efficiency."""
    if sales_df.empty:
        return pd.DataFrame()

    df = sales_df.copy()
    df["pos_rev_part"] = np.where(df["channel_group"] == "POS", df["total_revenue"], 0.0)
    df["online_rev_part"] = np.where(df["channel_group"] == "Online", df["total_revenue"], 0.0)

    agg = (
        df.groupby("store_label", as_index=False)
        .agg(
            total_revenue=("total_revenue", "sum"),
            pos_revenue=("pos_rev_part", "sum"),
            online_revenue=("online_rev_part", "sum"),
            net_item_revenue=("net_item_revenue", "sum"),
            cogs=("cogs", "sum"),
            gross_profit=("gross_profit", "sum"),
            transactions=("transaction_id", "nunique"),
            units_sold=("quantity", "sum"),
            loyalty_txns=("is_loyalty_member", "sum"),
            loss_making_records=("is_loss_making", "sum"),
        )
    )
    agg["aov"] = np.where(agg["transactions"] > 0, agg["total_revenue"] / agg["transactions"], 0.0).round(2)
    agg["profit_margin_pct"] = np.where(
        agg["net_item_revenue"] > 0,
        (agg["gross_profit"] / agg["net_item_revenue"]) * 100.0,
        0.0,
    ).round(2)

    median_rev = agg["total_revenue"].median()
    median_margin = agg["profit_margin_pct"].median()

    def _status(row: pd.Series) -> str:
        if row["total_revenue"] >= median_rev and row["profit_margin_pct"] >= median_margin:
            return "Strong Performer"
        if row["total_revenue"] < median_rev and row["profit_margin_pct"] < median_margin:
            return "Needs Attention"
        return "Mixed / Monitor"

    agg["performance_tier"] = agg.apply(_status, axis=1)
    for col in ["total_revenue", "pos_revenue", "online_revenue", "net_item_revenue", "cogs", "gross_profit"]:
        agg[col] = agg[col].round(2)

    return agg.sort_values("total_revenue", ascending=False).reset_index(drop=True)


def loss_making_summary(sales_df: pd.DataFrame) -> pd.DataFrame:
    """Summarize negative-margin transactions by source system and category."""
    if sales_df.empty:
        return pd.DataFrame()

    losses = sales_df[sales_df["is_loss_making"]].copy()
    if losses.empty:
        return pd.DataFrame()

    agg = (
        losses.groupby(["source_system", "category"], as_index=False)
        .agg(
            loss_records=("record_id", "count"),
            net_item_revenue=("net_item_revenue", "sum"),
            cogs=("cogs", "sum"),
            gross_loss=("gross_profit", "sum"),
        )
    )
    for col in ["net_item_revenue", "cogs", "gross_loss"]:
        agg[col] = agg[col].round(2)
    return agg.sort_values("gross_loss", ascending=True).reset_index(drop=True)
