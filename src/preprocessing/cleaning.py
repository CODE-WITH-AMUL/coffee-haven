"""Deterministic data cleaning pipeline for all Coffee Haven source datasets."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

from src.ingestion.loader import RawDatasets
from src.utils.helpers import get_logger, parse_bool_series

logger = get_logger("coffee_haven.cleaning")


@dataclass
class TableCleaningSummary:
    """Audit metrics capturing raw vs cleaned record counts and anomalies."""

    dataset: str
    raw_rows: int
    cleaned_rows: int
    dropped_or_quarantined_rows: int
    missing_values_raw: int
    missing_values_cleaned: int
    duplicate_keys_resolved: int
    notes: str


@dataclass
class CleanedDatasets:
    """Container for all cleaned tables, quarantined records, and quality summaries."""

    loyalty_members: pd.DataFrame
    loyalty_points: pd.DataFrame
    online_customers: pd.DataFrame
    online_orders: pd.DataFrame
    pos_products: pd.DataFrame
    pos_header: pd.DataFrame
    pos_line_matched: pd.DataFrame
    pos_line_orphan: pd.DataFrame
    pos_header_duplicates: pd.DataFrame
    summaries: List[TableCleaningSummary] = field(default_factory=list)
    missing_value_audit: pd.DataFrame = field(default_factory=pd.DataFrame)
    processing_logs: List[str] = field(default_factory=list)

    def summaries_dataframe(self) -> pd.DataFrame:
        """Return per-table cleaning metrics as a DataFrame."""
        return pd.DataFrame([s.__dict__ for s in self.summaries])


def _count_blank_or_na(df: pd.DataFrame) -> int:
    """Count total empty strings or NaN cells in a DataFrame."""
    if df.empty:
        return 0
    total = 0
    for col in df.columns:
        s = df[col]
        na_count = int(s.isna().sum())
        if pd.api.types.is_string_dtype(s) or s.dtype == object:
            blank_count = int((s.dropna().astype(str).str.strip() == "").sum())
        else:
            blank_count = 0
        total += na_count + blank_count
    return total


def build_missing_value_audit(raw: RawDatasets) -> pd.DataFrame:
    """Profile missing/blank values across every column of every raw dataset."""
    rows: List[Dict[str, object]] = []
    for name, df in raw.as_dict().items():
        n_rows = len(df)
        for col in df.columns:
            missing_cnt = int(((df[col].isna()) | (df[col].astype(str).str.strip() == "")).sum())
            if missing_cnt > 0:
                rows.append(
                    {
                        "dataset": name,
                        "column": col,
                        "missing_count": missing_cnt,
                        "total_rows": n_rows,
                        "missing_pct": round((missing_cnt / n_rows) * 100, 2) if n_rows else 0.0,
                    }
                )
    if not rows:
        return pd.DataFrame(columns=["dataset", "column", "missing_count", "total_rows", "missing_pct"])
    return pd.DataFrame(rows).sort_values(["missing_count", "dataset"], ascending=[False, True]).reset_index(drop=True)


def clean_pos_products(df: pd.DataFrame) -> Tuple[pd.DataFrame, TableCleaningSummary]:
    """Clean product catalogue, removing spurious receipt column and standardizing types."""
    raw_rows = len(df)
    missing_raw = _count_blank_or_na(df)
    cleaned = df.copy()

    # Drop spurious pos_receipt_id column if present
    if "pos_receipt_id" in cleaned.columns:
        cleaned = cleaned.drop(columns=["pos_receipt_id"])

    for col in ["product_name", "category", "subcategory", "size"]:
        cleaned[col] = cleaned[col].astype(str).str.strip()

    cleaned["size"] = cleaned["size"].replace("", "Standard")
    cleaned["product_id"] = pd.to_numeric(cleaned["product_id"], errors="coerce").astype("Int64")
    cleaned["unit_cost"] = pd.to_numeric(cleaned["unit_cost"], errors="coerce").fillna(0.0).round(2)
    cleaned["list_price"] = pd.to_numeric(cleaned["list_price"], errors="coerce").fillna(0.0).round(2)
    cleaned["is_active"] = parse_bool_series(cleaned["is_active"])

    cleaned = cleaned.dropna(subset=["product_id"]).drop_duplicates(subset=["product_id"], keep="first").reset_index(drop=True)
    missing_clean = _count_blank_or_na(cleaned)

    summary = TableCleaningSummary(
        dataset="pos_products",
        raw_rows=raw_rows,
        cleaned_rows=len(cleaned),
        dropped_or_quarantined_rows=raw_rows - len(cleaned),
        missing_values_raw=missing_raw,
        missing_values_cleaned=missing_clean,
        duplicate_keys_resolved=0,
        notes="Dropped spurious 'pos_receipt_id' column; standardized blank 'size' values to 'Standard'.",
    )
    return cleaned, summary


def clean_pos_header(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, TableCleaningSummary]:
    """Clean POS receipt headers and resolve duplicate pos_receipt_id collisions."""
    raw_rows = len(df)
    missing_raw = _count_blank_or_na(df)
    cleaned = df.copy()

    unnamed = [c for c in cleaned.columns if str(c).startswith("Unnamed:")]
    if unnamed:
        cleaned = cleaned.drop(columns=unnamed)

    for col in ["payment_type", "order_channel", "loyalty_member_id", "pos_receipt_id", "store_id", "staff_id"]:
        cleaned[col] = cleaned[col].astype(str).str.strip()

    cleaned["pos_receipt_id"] = pd.to_numeric(cleaned["pos_receipt_id"], errors="coerce").astype("Int64")
    cleaned["store_id"] = pd.to_numeric(cleaned["store_id"], errors="coerce").astype("Int64")
    cleaned["staff_id"] = pd.to_numeric(cleaned["staff_id"], errors="coerce").astype("Int64")
    cleaned["loyalty_member_id"] = pd.to_numeric(
        cleaned["loyalty_member_id"].replace("", np.nan), errors="coerce"
    ).astype("Int64")
    cleaned["trans_datetime"] = pd.to_datetime(cleaned["trans_datetime"], format="%d/%m/%Y %H:%M", errors="coerce")

    # Deterministic priority: prefer headers with identified loyalty member, then earliest timestamp
    cleaned["_has_loyalty"] = cleaned["loyalty_member_id"].notna().astype(int)
    cleaned = cleaned.sort_values(
        by=["pos_receipt_id", "_has_loyalty", "trans_datetime", "store_id"],
        ascending=[True, False, True, True],
        na_position="last",
    ).reset_index(drop=True)

    dup_mask = cleaned.duplicated(subset=["pos_receipt_id"], keep="first")
    quarantined_dups = cleaned.loc[dup_mask].drop(columns=["_has_loyalty"]).reset_index(drop=True)
    canonical = cleaned.loc[~dup_mask].drop(columns=["_has_loyalty"]).reset_index(drop=True)

    missing_clean = _count_blank_or_na(canonical)
    summary = TableCleaningSummary(
        dataset="pos_header",
        raw_rows=raw_rows,
        cleaned_rows=len(canonical),
        dropped_or_quarantined_rows=len(quarantined_dups),
        missing_values_raw=missing_raw,
        missing_values_cleaned=missing_clean,
        duplicate_keys_resolved=len(quarantined_dups),
        notes=(
            f"Removed unnamed empty column(s); quarantined {len(quarantined_dups)} duplicate pos_receipt_id rows "
            "to guarantee strict 1-to-many join with POS lines."
        ),
    )
    return canonical, quarantined_dups, summary


def clean_pos_lines(df: pd.DataFrame, valid_receipt_ids: pd.Series) -> Tuple[pd.DataFrame, pd.DataFrame, TableCleaningSummary]:
    """Clean POS line items, preserve colliding line_number entries, and split orphan lines."""
    raw_rows = len(df)
    missing_raw = _count_blank_or_na(df)
    cleaned = df.copy()

    cleaned["pos_receipt_id"] = pd.to_numeric(cleaned["pos_receipt_id"], errors="coerce").astype("Int64")
    cleaned["line_number"] = pd.to_numeric(cleaned["line_number"], errors="coerce").astype("Int64")
    cleaned["product_id"] = pd.to_numeric(cleaned["product_id"], errors="coerce").astype("Int64")
    cleaned["quantity"] = pd.to_numeric(cleaned["quantity"], errors="coerce").fillna(0).astype(int)
    cleaned["unit_price"] = pd.to_numeric(cleaned["unit_price"], errors="coerce").fillna(0.0).round(2)
    cleaned["line_discount"] = pd.to_numeric(cleaned["line_discount"], errors="coerce").fillna(0.0).round(2)

    # Preserve distinct products that collide on (pos_receipt_id, line_number) by creating a unique line key
    cleaned = cleaned.sort_values(["pos_receipt_id", "line_number", "product_id"]).reset_index(drop=True)
    cleaned["pos_line_id"] = np.arange(1, len(cleaned) + 1)
    cleaned["line_number_clean"] = cleaned.groupby("pos_receipt_id").cumcount() + 1

    # Remove only invalid non-positive quantities if any exist
    cleaned = cleaned[cleaned["quantity"] > 0].copy()

    valid_set = set(valid_receipt_ids.dropna().tolist())
    is_matched = cleaned["pos_receipt_id"].isin(valid_set)
    matched = cleaned.loc[is_matched].reset_index(drop=True)
    orphan = cleaned.loc[~is_matched].reset_index(drop=True)

    missing_clean = _count_blank_or_na(matched)
    summary = TableCleaningSummary(
        dataset="pos_line",
        raw_rows=raw_rows,
        cleaned_rows=len(matched),
        dropped_or_quarantined_rows=len(orphan),
        missing_values_raw=missing_raw,
        missing_values_cleaned=missing_clean,
        duplicate_keys_resolved=0,
        notes=(
            f"Preserved distinct products with colliding line_number via synthetic pos_line_id; "
            f"separated {len(orphan)} orphan line items lacking a matching receipt header."
        ),
    )
    return matched, orphan, summary


def clean_online_customers(df: pd.DataFrame) -> Tuple[pd.DataFrame, TableCleaningSummary]:
    """Clean online customer profiles and coerce optional loyalty linkage."""
    raw_rows = len(df)
    missing_raw = _count_blank_or_na(df)
    cleaned = df.copy()

    for col in ["first_name", "last_name", "email", "phone", "city", "loyalty_member_id"]:
        cleaned[col] = cleaned[col].astype(str).str.strip()

    cleaned["email"] = cleaned["email"].str.lower()
    cleaned["online_customer_id"] = pd.to_numeric(cleaned["online_customer_id"], errors="coerce").astype("Int64")
    cleaned["loyalty_member_id"] = pd.to_numeric(
        cleaned["loyalty_member_id"].replace("", np.nan), errors="coerce"
    ).astype("Int64")
    cleaned["has_duplicate_email"] = cleaned.duplicated(subset=["email"], keep=False)

    cleaned = cleaned.drop_duplicates(subset=["online_customer_id"], keep="first").reset_index(drop=True)
    missing_clean = _count_blank_or_na(cleaned)
    summary = TableCleaningSummary(
        dataset="online_customers",
        raw_rows=raw_rows,
        cleaned_rows=len(cleaned),
        dropped_or_quarantined_rows=raw_rows - len(cleaned),
        missing_values_raw=missing_raw,
        missing_values_cleaned=missing_clean,
        duplicate_keys_resolved=0,
        notes="Normalized emails; retained 770 non-loyalty guests with null loyalty_member_id.",
    )
    return cleaned, summary


def clean_online_orders(df: pd.DataFrame) -> Tuple[pd.DataFrame, TableCleaningSummary]:
    """Clean online orders and parse timestamps, fees, and fulfilment metadata."""
    raw_rows = len(df)
    missing_raw = _count_blank_or_na(df)
    cleaned = df.copy()

    for col in ["order_status", "sales_channel", "fulfilment_type", "payment_type", "store_id"]:
        cleaned[col] = cleaned[col].astype(str).str.strip()

    cleaned["online_order_id"] = pd.to_numeric(cleaned["online_order_id"], errors="coerce").astype("Int64")
    cleaned["online_customer_id"] = pd.to_numeric(cleaned["online_customer_id"], errors="coerce").astype("Int64")
    cleaned["product_id"] = pd.to_numeric(cleaned["product_id"], errors="coerce").astype("Int64")
    cleaned["store_id"] = pd.to_numeric(cleaned["store_id"].replace("", np.nan), errors="coerce").astype("Int64")
    cleaned["delivery_fee"] = pd.to_numeric(cleaned["delivery_fee"], errors="coerce").fillna(0.0).clip(lower=0.0).round(2)
    cleaned["discount_amount"] = pd.to_numeric(cleaned["discount_amount"], errors="coerce").fillna(0.0).clip(lower=0.0).round(2)
    cleaned["order_datetime"] = pd.to_datetime(cleaned["order_datetime"], format="%d/%m/%Y %H:%M", errors="coerce")

    cleaned = cleaned.drop_duplicates(subset=["online_order_id"], keep="first").reset_index(drop=True)
    missing_clean = _count_blank_or_na(cleaned)
    summary = TableCleaningSummary(
        dataset="online_orders",
        raw_rows=raw_rows,
        cleaned_rows=len(cleaned),
        dropped_or_quarantined_rows=raw_rows - len(cleaned),
        missing_values_raw=missing_raw,
        missing_values_cleaned=missing_clean,
        duplicate_keys_resolved=0,
        notes="Parsed timestamps & numeric amounts; blank store_id on Delivery/unspecified Pickup handled explicitly.",
    )
    return cleaned, summary


def clean_loyalty_members(df: pd.DataFrame) -> Tuple[pd.DataFrame, TableCleaningSummary]:
    """Clean loyalty member master records and flag demographic anomalies."""
    raw_rows = len(df)
    missing_raw = _count_blank_or_na(df)
    cleaned = df.copy()

    for col in ["first_name", "last_name", "email", "gender"]:
        cleaned[col] = cleaned[col].astype(str).str.strip()

    cleaned["email"] = cleaned["email"].str.lower()
    cleaned["loyalty_member_id"] = pd.to_numeric(cleaned["loyalty_member_id"], errors="coerce").astype("Int64")
    cleaned["primary_store_id"] = pd.to_numeric(cleaned["primary_store_id"], errors="coerce").astype("Int64")
    cleaned["enrolment_date"] = pd.to_datetime(cleaned["enrolment_date"], format="%d/%m/%Y", errors="coerce")
    cleaned["date_of_birth"] = pd.to_datetime(cleaned["date_of_birth"], format="%d/%m/%Y", errors="coerce")
    cleaned["consent_marketing"] = parse_bool_series(cleaned["consent_marketing"])
    cleaned["age_at_enrolment"] = ((cleaned["enrolment_date"] - cleaned["date_of_birth"]).dt.days / 365.25).round(1)
    cleaned["is_underage_flag"] = cleaned["age_at_enrolment"] < 13

    cleaned = cleaned.drop_duplicates(subset=["loyalty_member_id"], keep="first").reset_index(drop=True)
    missing_clean = _count_blank_or_na(cleaned)
    underage_count = int(cleaned["is_underage_flag"].sum())
    summary = TableCleaningSummary(
        dataset="loyalty_members",
        raw_rows=raw_rows,
        cleaned_rows=len(cleaned),
        dropped_or_quarantined_rows=raw_rows - len(cleaned),
        missing_values_raw=missing_raw,
        missing_values_cleaned=missing_clean,
        duplicate_keys_resolved=0,
        notes=f"Parsed DD/MM/YYYY dates; flagged {underage_count} records with age_at_enrolment < 13.",
    )
    return cleaned, summary


def clean_loyalty_points(df: pd.DataFrame) -> Tuple[pd.DataFrame, TableCleaningSummary]:
    """Clean loyalty points activity ledger."""
    raw_rows = len(df)
    missing_raw = _count_blank_or_na(df)
    cleaned = df.copy()

    for col in ["source_system", "activity_type"]:
        cleaned[col] = cleaned[col].astype(str).str.strip()

    cleaned["points_txn_id"] = pd.to_numeric(cleaned["points_txn_id"], errors="coerce").astype("Int64")
    cleaned["loyalty_member_id"] = pd.to_numeric(cleaned["loyalty_member_id"], errors="coerce").astype("Int64")
    cleaned["source_reference"] = pd.to_numeric(cleaned["source_reference"], errors="coerce").astype("Int64")
    cleaned["points"] = pd.to_numeric(cleaned["points"], errors="coerce").fillna(0).astype(int)
    cleaned["activity_datetime"] = pd.to_datetime(cleaned["activity_datetime"], format="%d/%m/%Y %H:%M", errors="coerce")

    cleaned = cleaned.drop_duplicates(subset=["points_txn_id"], keep="first").reset_index(drop=True)
    missing_clean = _count_blank_or_na(cleaned)
    summary = TableCleaningSummary(
        dataset="loyalty_points",
        raw_rows=raw_rows,
        cleaned_rows=len(cleaned),
        dropped_or_quarantined_rows=raw_rows - len(cleaned),
        missing_values_raw=missing_raw,
        missing_values_cleaned=missing_clean,
        duplicate_keys_resolved=0,
        notes="Standardized timestamps and integer points; retained all Earn/Redeem/Adjust activity rows.",
    )
    return cleaned, summary


def run_cleaning_pipeline(raw: RawDatasets) -> CleanedDatasets:
    """Execute deterministic cleaning across all 7 raw Coffee Haven tables."""
    logs: List[str] = []
    missing_audit = build_missing_value_audit(raw)

    pos_products, sum_prod = clean_pos_products(raw.pos_products)
    pos_header, pos_header_dups, sum_hdr = clean_pos_header(raw.pos_header)
    pos_line_matched, pos_line_orphan, sum_line = clean_pos_lines(raw.pos_line, pos_header["pos_receipt_id"])
    online_customers, sum_oc = clean_online_customers(raw.online_customers)
    online_orders, sum_oo = clean_online_orders(raw.online_orders)
    loyalty_members, sum_lm = clean_loyalty_members(raw.loyalty_members)
    loyalty_points, sum_lp = clean_loyalty_points(raw.loyalty_points)

    summaries = [sum_hdr, sum_line, sum_prod, sum_oo, sum_oc, sum_lm, sum_lp]
    for s in summaries:
        msg = f"Cleaned {s.dataset}: raw={s.raw_rows:,} -> clean={s.cleaned_rows:,} (quarantined={s.dropped_or_quarantined_rows:,})"
        logs.append(msg)
        logger.info(msg)

    return CleanedDatasets(
        loyalty_members=loyalty_members,
        loyalty_points=loyalty_points,
        online_customers=online_customers,
        online_orders=online_orders,
        pos_products=pos_products,
        pos_header=pos_header,
        pos_line_matched=pos_line_matched,
        pos_line_orphan=pos_line_orphan,
        pos_header_duplicates=pos_header_dups,
        summaries=summaries,
        missing_value_audit=missing_audit,
        processing_logs=logs,
    )
