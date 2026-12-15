"""Sales performance and omnichannel trend analytics."""

from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd

from src.utils.helpers import safe_divide


def compute_kpis(sales_df: pd.DataFrame) -> Dict[str, float | int]:
    """Compute core executive KPIs from a filtered unified sales DataFrame."""
    if sales_df.empty:
        return {
            "total_revenue": 0.0,
            "net_item_revenue": 0.0,
            "delivery_fees": 0.0,
            "total_cogs": 0.0,
            "gross_profit": 0.0,
            "gross_margin_pct": 0.0,
            "total_transactions": 0,
            "total_line_records": 0,
            "total_units": 0,
            "average_order_value": 0.0,
            "identified_customers": 0,
            "unique_online_accounts": 0,
            "active_loyalty_ids": 0,
            "loyalty_transactions": 0,
            "non_loyalty_transactions": 0,
            "loyalty_txn_pct": 0.0,
            "loyalty_revenue": 0.0,
            "non_loyalty_revenue": 0.0,
            "loyalty_revenue_pct": 0.0,
            "pos_revenue": 0.0,
            "online_revenue": 0.0,
            "pos_revenue_pct": 0.0,
            "online_revenue_pct": 0.0,
            "pos_transactions": 0,
            "online_transactions": 0,
        }

    total_revenue = float(sales_df["total_revenue"].sum())
    net_item_revenue = float(sales_df["net_item_revenue"].sum())
    delivery_fees = float(sales_df["delivery_fee"].sum())
    total_cogs = float(sales_df["cogs"].sum())
    gross_profit = float(sales_df["gross_profit"].sum())
    gross_margin_pct = safe_divide(gross_profit, net_item_revenue) * 100.0

    total_transactions = int(sales_df["transaction_id"].nunique())
    total_units = int(sales_df["quantity"].sum())
    aov = safe_divide(total_revenue, total_transactions)

    identified_customers = int(
        sales_df.loc[sales_df["is_identified_customer"], "customer_id"].nunique()
    )
    unique_online_accounts = int(sales_df["online_customer_id"].dropna().nunique())
    active_loyalty_ids = int(sales_df["loyalty_member_id"].dropna().nunique())

    loy_df = sales_df[sales_df["is_loyalty_member"]]
    non_loy_df = sales_df[~sales_df["is_loyalty_member"]]
    loyalty_txns = int(loy_df["transaction_id"].nunique())
    non_loyalty_txns = int(non_loy_df["transaction_id"].nunique())
    loyalty_txn_pct = safe_divide(loyalty_txns, total_transactions) * 100.0

    loyalty_rev = float(loy_df["total_revenue"].sum())
    non_loyalty_rev = float(non_loy_df["total_revenue"].sum())
    loyalty_rev_pct = safe_divide(loyalty_rev, total_revenue) * 100.0

    pos_df = sales_df[sales_df["channel_group"] == "POS"]
    online_df = sales_df[sales_df["channel_group"] == "Online"]
    pos_rev = float(pos_df["total_revenue"].sum())
    online_rev = float(online_df["total_revenue"].sum())

    return {
        "total_revenue": round(total_revenue, 2),
        "net_item_revenue": round(net_item_revenue, 2),
        "delivery_fees": round(delivery_fees, 2),
        "total_cogs": round(total_cogs, 2),
        "gross_profit": round(gross_profit, 2),
        "gross_margin_pct": round(gross_margin_pct, 2),
        "total_transactions": total_transactions,
        "total_line_records": int(len(sales_df)),
        "total_units": total_units,
        "average_order_value": round(aov, 2),
        "identified_customers": identified_customers,
        "unique_online_accounts": unique_online_accounts,
        "active_loyalty_ids": active_loyalty_ids,
        "loyalty_transactions": loyalty_txns,
        "non_loyalty_transactions": non_loyalty_txns,
        "loyalty_txn_pct": round(loyalty_txn_pct, 2),
        "loyalty_revenue": round(loyalty_rev, 2),
        "non_loyalty_revenue": round(non_loyalty_rev, 2),
        "loyalty_revenue_pct": round(loyalty_rev_pct, 2),
        "pos_revenue": round(pos_rev, 2),
        "online_revenue": round(online_rev, 2),
        "pos_revenue_pct": round(safe_divide(pos_rev, total_revenue) * 100.0, 2),
        "online_revenue_pct": round(safe_divide(online_rev, total_revenue) * 100.0, 2),
        "pos_transactions": int(pos_df["transaction_id"].nunique()),
        "online_transactions": int(online_df["transaction_id"].nunique()),
    }


def sales_time_series(
    sales_df: pd.DataFrame,
    freq: str = "D",
    group_col: str = "channel_group",
) -> pd.DataFrame:
    """Aggregate revenue, transactions, and AOV by time bucket ('D', 'W', or 'M') and channel."""
    if sales_df.empty:
        return pd.DataFrame(columns=["period", group_col, "total_revenue", "transactions", "units", "aov"])

    df = sales_df.copy()
    dt = pd.to_datetime(df["order_datetime"])
    if freq == "W":
        df["period"] = dt.dt.to_period("W-MON").apply(lambda p: p.start_time)
    elif freq == "M":
        df["period"] = dt.dt.to_period("M").apply(lambda p: p.start_time)
    else:
        df["period"] = dt.dt.floor("D")

    agg = (
        df.groupby(["period", group_col], as_index=False)
        .agg(
            total_revenue=("total_revenue", "sum"),
            net_item_revenue=("net_item_revenue", "sum"),
            gross_profit=("gross_profit", "sum"),
            transactions=("transaction_id", "nunique"),
            units=("quantity", "sum"),
        )
        .sort_values(["period", group_col])
    )
    agg["aov"] = np.where(agg["transactions"] > 0, agg["total_revenue"] / agg["transactions"], 0.0).round(2)
    agg["total_revenue"] = agg["total_revenue"].round(2)
    agg["gross_profit"] = agg["gross_profit"].round(2)
    return agg


def channel_breakdown(sales_df: pd.DataFrame) -> pd.DataFrame:
    """Summarize revenue, transaction volume, AOV, and gross profit by channel."""
    if sales_df.empty:
        return pd.DataFrame()

    total_rev = sales_df["total_revenue"].sum()
    agg = (
        sales_df.groupby(["channel_group", "sales_channel"], as_index=False)
        .agg(
            total_revenue=("total_revenue", "sum"),
            net_item_revenue=("net_item_revenue", "sum"),
            delivery_fee=("delivery_fee", "sum"),
            gross_profit=("gross_profit", "sum"),
            transactions=("transaction_id", "nunique"),
            units=("quantity", "sum"),
        )
        .sort_values("total_revenue", ascending=False)
        .reset_index(drop=True)
    )
    agg["aov"] = np.where(agg["transactions"] > 0, agg["total_revenue"] / agg["transactions"], 0.0).round(2)
    agg["revenue_share_pct"] = np.where(total_rev > 0, (agg["total_revenue"] / total_rev) * 100.0, 0.0).round(2)
    agg["margin_pct"] = np.where(
        agg["net_item_revenue"] > 0, (agg["gross_profit"] / agg["net_item_revenue"]) * 100.0, 0.0
    ).round(2)
    for col in ["total_revenue", "net_item_revenue", "delivery_fee", "gross_profit"]:
        agg[col] = agg[col].round(2)
    return agg


def payment_type_breakdown(sales_df: pd.DataFrame) -> pd.DataFrame:
    """Summarize sales volume and revenue by payment method and channel group."""
    if sales_df.empty:
        return pd.DataFrame()
    agg = (
        sales_df.groupby(["payment_type", "channel_group"], as_index=False)
        .agg(
            total_revenue=("total_revenue", "sum"),
            transactions=("transaction_id", "nunique"),
        )
        .sort_values("total_revenue", ascending=False)
    )
    agg["total_revenue"] = agg["total_revenue"].round(2)
    return agg


def weekday_hour_matrix(sales_df: pd.DataFrame) -> pd.DataFrame:
    """Build day-of-week x hour-of-day transaction and revenue matrix."""
    if sales_df.empty:
        return pd.DataFrame()
    day_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    agg = (
        sales_df.groupby(["day_of_week", "hour_of_day"], as_index=False)
        .agg(
            total_revenue=("total_revenue", "sum"),
            transactions=("transaction_id", "nunique"),
        )
    )
    agg["day_of_week"] = pd.Categorical(agg["day_of_week"], categories=day_order, ordered=True)
    agg = agg.sort_values(["day_of_week", "hour_of_day"]).reset_index(drop=True)
    agg["total_revenue"] = agg["total_revenue"].round(2)
    return agg
