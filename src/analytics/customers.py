"""Customer behaviour, loyalty programme, and segmentation analytics."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.utils.helpers import safe_divide


def loyalty_vs_non_loyalty_summary(sales_df: pd.DataFrame) -> pd.DataFrame:
    """Compare Loyalty vs Non-Loyalty purchasing metrics without inferring causality."""
    if sales_df.empty:
        return pd.DataFrame()

    df = sales_df.copy()
    df["customer_segment"] = np.where(df["is_loyalty_member"], "Loyalty Member", "Non-Loyalty")

    agg = (
        df.groupby("customer_segment", as_index=False)
        .agg(
            total_revenue=("total_revenue", "sum"),
            net_item_revenue=("net_item_revenue", "sum"),
            gross_profit=("gross_profit", "sum"),
            transactions=("transaction_id", "nunique"),
            units=("quantity", "sum"),
            customer_entities=("customer_id", "nunique"),
            avg_discount=("discount_amount", "mean"),
        )
    )

    total_rev = agg["total_revenue"].sum()
    total_txns = agg["transactions"].sum()

    agg["aov"] = np.where(agg["transactions"] > 0, agg["total_revenue"] / agg["transactions"], 0.0).round(2)
    agg["txns_per_entity"] = np.where(
        agg["customer_entities"] > 0, agg["transactions"] / agg["customer_entities"], 0.0
    ).round(2)
    agg["revenue_per_entity"] = np.where(
        agg["customer_entities"] > 0, agg["total_revenue"] / agg["customer_entities"], 0.0
    ).round(2)
    agg["revenue_share_pct"] = np.where(total_rev > 0, (agg["total_revenue"] / total_rev) * 100.0, 0.0).round(2)
    agg["transaction_share_pct"] = np.where(total_txns > 0, (agg["transactions"] / total_txns) * 100.0, 0.0).round(2)
    agg["avg_discount"] = agg["avg_discount"].round(2)
    for col in ["total_revenue", "net_item_revenue", "gross_profit"]:
        agg[col] = agg[col].round(2)
    return agg.sort_values("customer_segment").reset_index(drop=True)


def online_repeat_frequency_comparison(sales_df: pd.DataFrame) -> pd.DataFrame:
    """Compare per-customer order frequency within Online channel where all customers have IDs."""
    online = sales_df[sales_df["channel_group"] == "Online"].copy()
    if online.empty:
        return pd.DataFrame()

    online["customer_segment"] = np.where(online["is_loyalty_member"], "Loyalty Member", "Non-Loyalty")
    per_cust = (
        online.groupby(["online_customer_id", "customer_segment"], as_index=False)
        .agg(
            orders=("transaction_id", "nunique"),
            total_spend=("total_revenue", "sum"),
        )
    )
    summary = (
        per_cust.groupby("customer_segment", as_index=False)
        .agg(
            unique_online_customers=("online_customer_id", "nunique"),
            total_orders=("orders", "sum"),
            avg_orders_per_customer=("orders", "mean"),
            median_orders_per_customer=("orders", "median"),
            avg_spend_per_customer=("total_spend", "mean"),
        )
    )
    summary["avg_orders_per_customer"] = summary["avg_orders_per_customer"].round(2)
    summary["avg_spend_per_customer"] = summary["avg_spend_per_customer"].round(2)
    return summary


def channel_preference_by_loyalty(sales_df: pd.DataFrame) -> pd.DataFrame:
    """Measure sales channel distribution (%) within Loyalty and Non-Loyalty segments."""
    if sales_df.empty:
        return pd.DataFrame()

    df = sales_df.copy()
    df["customer_segment"] = np.where(df["is_loyalty_member"], "Loyalty Member", "Non-Loyalty")
    agg = (
        df.groupby(["customer_segment", "sales_channel"], as_index=False)
        .agg(
            total_revenue=("total_revenue", "sum"),
            transactions=("transaction_id", "nunique"),
        )
    )
    seg_totals = agg.groupby("customer_segment")["transactions"].transform("sum")
    seg_rev_totals = agg.groupby("customer_segment")["total_revenue"].transform("sum")
    agg["txn_share_pct"] = np.where(seg_totals > 0, (agg["transactions"] / seg_totals) * 100.0, 0.0).round(2)
    agg["rev_share_pct"] = np.where(seg_rev_totals > 0, (agg["total_revenue"] / seg_rev_totals) * 100.0, 0.0).round(2)
    agg["total_revenue"] = agg["total_revenue"].round(2)
    return agg


def category_preference_by_loyalty(sales_df: pd.DataFrame) -> pd.DataFrame:
    """Compare product category revenue share between Loyalty and Non-Loyalty purchases."""
    if sales_df.empty:
        return pd.DataFrame()

    df = sales_df.copy()
    df["customer_segment"] = np.where(df["is_loyalty_member"], "Loyalty Member", "Non-Loyalty")
    agg = (
        df.groupby(["customer_segment", "category"], as_index=False)
        .agg(
            total_revenue=("total_revenue", "sum"),
            units=("quantity", "sum"),
            transactions=("transaction_id", "nunique"),
        )
    )
    seg_rev = agg.groupby("customer_segment")["total_revenue"].transform("sum")
    agg["rev_share_pct"] = np.where(seg_rev > 0, (agg["total_revenue"] / seg_rev) * 100.0, 0.0).round(2)
    agg["total_revenue"] = agg["total_revenue"].round(2)
    return agg


def loyalty_tier_summary(
    loyalty_members_df: pd.DataFrame,
    sales_df: pd.DataFrame,
) -> pd.DataFrame:
    """Summarize enrolled member counts, points engagement, and linked sales by loyalty tier."""
    if loyalty_members_df.empty:
        return pd.DataFrame()

    tier_order = ["Platinum", "Gold", "Silver", "Bronze", "No Activity"]
    member_agg = (
        loyalty_members_df.groupby("loyalty_tier", as_index=False)
        .agg(
            member_count=("loyalty_member_id", "nunique"),
            avg_points_earned=("points_earned", "mean"),
            avg_points_redeemed=("points_redeemed", "mean"),
            avg_net_points=("net_points", "mean"),
            total_points_txns=("points_txn_count", "sum"),
            marketing_opt_in_pct=("consent_marketing", "mean"),
        )
    )
    member_agg["marketing_opt_in_pct"] = (member_agg["marketing_opt_in_pct"] * 100.0).round(1)

    loy_sales = sales_df[sales_df["is_loyalty_member"]].copy()
    if not loy_sales.empty:
        sales_tier = (
            loy_sales.groupby("loyalty_tier", as_index=False)
            .agg(
                transacting_members=("loyalty_member_id", "nunique"),
                linked_transactions=("transaction_id", "nunique"),
                linked_revenue=("total_revenue", "sum"),
            )
        )
        sales_tier["linked_aov"] = np.where(
            sales_tier["linked_transactions"] > 0,
            sales_tier["linked_revenue"] / sales_tier["linked_transactions"],
            0.0,
        ).round(2)
        merged = member_agg.merge(sales_tier, on="loyalty_tier", how="left")
    else:
        merged = member_agg.copy()
        merged["transacting_members"] = 0
        merged["linked_transactions"] = 0
        merged["linked_revenue"] = 0.0
        merged["linked_aov"] = 0.0

    for col in ["transacting_members", "linked_transactions"]:
        merged[col] = merged[col].fillna(0).astype(int)
    for col in ["avg_points_earned", "avg_points_redeemed", "avg_net_points", "linked_revenue", "linked_aov"]:
        merged[col] = merged[col].fillna(0.0).round(2)

    merged["loyalty_tier"] = pd.Categorical(merged["loyalty_tier"], categories=tier_order, ordered=True)
    return merged.sort_values("loyalty_tier").reset_index(drop=True)


def points_activity_summary(loyalty_points_df: pd.DataFrame) -> pd.DataFrame:
    """Summarize loyalty points Earn, Redeem, and Adjust activity by source system."""
    if loyalty_points_df.empty:
        return pd.DataFrame()

    agg = (
        loyalty_points_df.groupby(["source_system", "activity_type"], as_index=False)
        .agg(
            events=("points_txn_id", "count"),
            unique_members=("loyalty_member_id", "nunique"),
            total_points=("points", "sum"),
            avg_points=("points", "mean"),
        )
    )
    agg["avg_points"] = agg["avg_points"].round(2)
    return agg.sort_values(["source_system", "activity_type"]).reset_index(drop=True)
