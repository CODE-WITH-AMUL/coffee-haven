"""Three-source data integration pipeline and unified filtering utilities."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List, Optional

import pandas as pd

from src.config import PROCESSED_DATA_DIR
from src.ingestion.loader import RawDatasets, load_all_raw_datasets
from src.preprocessing.cleaning import CleanedDatasets, run_cleaning_pipeline
from src.preprocessing.transformation import (
    derive_loyalty_member_features,
    enrich_online_orders,
    enrich_pos_lines,
)
from src.preprocessing.validation import ValidationReport, validate_all_raw
from src.utils.helpers import get_logger

logger = get_logger("coffee_haven.integration")

CANONICAL_SALES_COLUMNS: List[str] = [
    "record_id",
    "transaction_id",
    "source_system",
    "channel_group",
    "sales_channel",
    "fulfilment_type",
    "order_status",
    "is_realized",
    "order_datetime",
    "store_id",
    "store_label",
    "product_id",
    "product_name",
    "category",
    "subcategory",
    "size",
    "is_active",
    "quantity",
    "unit_price",
    "unit_cost",
    "gross_item_amount",
    "discount_amount",
    "net_item_revenue",
    "delivery_fee",
    "total_revenue",
    "cogs",
    "gross_profit",
    "profit_margin_pct",
    "was_over_discounted",
    "payment_type",
    "customer_id",
    "online_customer_id",
    "loyalty_member_id",
    "is_loyalty_member",
    "is_identified_customer",
    "loyalty_tier",
]


@dataclass
class IntegratedWarehouse:
    """Unified analytical warehouse returned by the Coffee Haven ETL pipeline."""

    sales: pd.DataFrame
    loyalty_members: pd.DataFrame
    loyalty_points: pd.DataFrame
    products: pd.DataFrame
    raw: RawDatasets
    cleaned: CleanedDatasets
    validation: ValidationReport
    processed_at: str
    pipeline_logs: List[str] = field(default_factory=list)


def _add_temporal_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add standardized calendar and time-of-day attributes for time-series analytics."""
    out = df.copy()
    dt = pd.to_datetime(out["order_datetime"], errors="coerce")
    out["order_datetime"] = dt
    out["order_date"] = dt.dt.date
    out["order_week"] = dt.dt.to_period("W-MON").apply(lambda p: p.start_time.date() if pd.notna(p) else None)
    out["order_month"] = dt.dt.to_period("M").astype(str)
    out["day_of_week"] = dt.dt.day_name()
    out["day_of_week_num"] = dt.dt.dayofweek
    out["hour_of_day"] = dt.dt.hour
    out["is_loss_making"] = out["gross_profit"] < 0
    return out


def build_integrated_warehouse(
    data_dir: Optional[Path | str] = None,
    save_processed: bool = True,
) -> IntegratedWarehouse:
    """Execute end-to-end ingestion, validation, cleaning, transformation, and integration."""
    raw = load_all_raw_datasets(data_dir=data_dir)
    validation = validate_all_raw(raw)
    cleaned = run_cleaning_pipeline(raw)

    loyalty_enriched = derive_loyalty_member_features(
        cleaned.loyalty_members,
        cleaned.loyalty_points,
    )
    pos_fact = enrich_pos_lines(
        cleaned.pos_line_matched,
        cleaned.pos_header,
        cleaned.pos_products,
        loyalty_enriched,
    )
    online_fact = enrich_online_orders(
        cleaned.online_orders,
        cleaned.online_customers,
        cleaned.pos_products,
        loyalty_enriched,
    )

    pos_aligned = pos_fact.reindex(columns=CANONICAL_SALES_COLUMNS) if not pos_fact.empty else pd.DataFrame(columns=CANONICAL_SALES_COLUMNS)
    online_aligned = online_fact.reindex(columns=CANONICAL_SALES_COLUMNS) if not online_fact.empty else pd.DataFrame(columns=CANONICAL_SALES_COLUMNS)

    combined = pd.concat([pos_aligned, online_aligned], ignore_index=True)
    combined = _add_temporal_features(combined)
    combined = combined.sort_values(["order_datetime", "transaction_id", "record_id"]).reset_index(drop=True)

    processed_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    logs = list(raw.ingestion_logs) + list(cleaned.processing_logs)
    logs.append(
        f"Integrated {len(combined):,} unified sales records "
        f"({combined['transaction_id'].nunique():,} unique transactions) at {processed_at}."
    )

    if save_processed:
        PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
        combined.to_csv(PROCESSED_DATA_DIR / "integrated_sales.csv", index=False)
        loyalty_enriched.to_csv(PROCESSED_DATA_DIR / "loyalty_members_enriched.csv", index=False)
        cleaned.summaries_dataframe().to_csv(PROCESSED_DATA_DIR / "data_quality_summary.csv", index=False)
        logger.info("Persisted processed analytical tables to %s", PROCESSED_DATA_DIR)

    return IntegratedWarehouse(
        sales=combined,
        loyalty_members=loyalty_enriched,
        loyalty_points=cleaned.loyalty_points,
        products=cleaned.pos_products,
        raw=raw,
        cleaned=cleaned,
        validation=validation,
        processed_at=processed_at,
        pipeline_logs=logs,
    )


def apply_global_filters(
    sales_df: pd.DataFrame,
    date_range: Optional[tuple] = None,
    channel_groups: Optional[Iterable[str]] = None,
    sales_channels: Optional[Iterable[str]] = None,
    store_labels: Optional[Iterable[str]] = None,
    categories: Optional[Iterable[str]] = None,
    loyalty_filter: str = "All",
    include_cancelled: bool = False,
) -> pd.DataFrame:
    """Apply consistent global sidebar filters to the unified sales dataset."""
    if sales_df.empty:
        return sales_df.copy()

    mask = pd.Series(True, index=sales_df.index)

    if not include_cancelled:
        mask &= sales_df["is_realized"].fillna(True)

    if date_range and len(date_range) == 2:
        start_date, end_date = date_range
        if start_date is not None:
            mask &= sales_df["order_date"] >= start_date
        if end_date is not None:
            mask &= sales_df["order_date"] <= end_date

    if channel_groups is not None:
        cg_list = list(channel_groups)
        mask &= sales_df["channel_group"].isin(cg_list)

    if sales_channels is not None:
        sc_list = list(sales_channels)
        mask &= sales_df["sales_channel"].isin(sc_list)

    if store_labels is not None:
        st_list = list(store_labels)
        mask &= sales_df["store_label"].isin(st_list)

    if categories is not None:
        cat_list = list(categories)
        mask &= sales_df["category"].isin(cat_list)

    if loyalty_filter == "Loyalty Members Only":
        mask &= sales_df["is_loyalty_member"]
    elif loyalty_filter == "Non-Loyalty Only":
        mask &= ~sales_df["is_loyalty_member"]

    return sales_df.loc[mask].copy()
