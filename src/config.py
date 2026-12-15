"""Configuration constants and dataset metadata for the Coffee Haven BI platform."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

# Directory paths
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
DATA_DIR: Path = PROJECT_ROOT / "data"
RAW_DATA_DIR: Path = DATA_DIR / "raw"
PROCESSED_DATA_DIR: Path = DATA_DIR / "processed"
ASSETS_DIR: Path = PROJECT_ROOT / "assets"

# Expected source dataset filenames and required columns
DATASET_FILES: Dict[str, str] = {
    "loyalty_members": "loyalty_members_2000.csv",
    "loyalty_points": "loyalty_points_activity_2000.csv",
    "online_customers": "online_customers_2000.csv",
    "online_orders": "online_orders_2000.csv",
    "pos_products": "pos_products_1000.csv",
    "pos_header": "pos_transactions_header_1000_v2.csv",
    "pos_line": "pos_transactions_line_2000.csv",
}

REQUIRED_COLUMNS: Dict[str, List[str]] = {
    "loyalty_members": [
        "loyalty_member_id",
        "enrolment_date",
        "first_name",
        "last_name",
        "email",
        "date_of_birth",
        "gender",
        "primary_store_id",
        "consent_marketing",
    ],
    "loyalty_points": [
        "points_txn_id",
        "loyalty_member_id",
        "source_system",
        "source_reference",
        "activity_type",
        "points",
        "activity_datetime",
    ],
    "online_customers": [
        "online_customer_id",
        "first_name",
        "last_name",
        "email",
        "phone",
        "city",
        "loyalty_member_id",
    ],
    "online_orders": [
        "online_order_id",
        "online_customer_id",
        "order_datetime",
        "order_status",
        "sales_channel",
        "fulfilment_type",
        "store_id",
        "delivery_fee",
        "discount_amount",
        "payment_type",
        "product_id",
    ],
    "pos_products": [
        "product_id",
        "product_name",
        "category",
        "subcategory",
        "size",
        "unit_cost",
        "list_price",
        "is_active",
    ],
    "pos_header": [
        "store_id",
        "trans_datetime",
        "staff_id",
        "payment_type",
        "order_channel",
        "loyalty_member_id",
        "pos_receipt_id",
    ],
    "pos_line": [
        "pos_receipt_id",
        "line_number",
        "product_id",
        "quantity",
        "unit_price",
        "line_discount",
    ],
}

# Enterprise palette (Restrained coffee-house charcoal, warm espresso, slate, sage)
PALETTE: Dict[str, str] = {
    "background": "#F8F9FA",
    "surface": "#FFFFFF",
    "border": "#E5E7EB",
    "text_primary": "#1F2937",
    "text_secondary": "#4B5563",
    "text_muted": "#6B7280",
    "accent_primary": "#6F4E37",      # Warm espresso brown
    "accent_secondary": "#1E3A5F",    # Deep slate navy
    "accent_tertiary": "#2E7D6B",     # Restrained sage teal
    "accent_amber": "#B45309",        # Muted amber
    "accent_coral": "#B91C1C",        # Muted brick red for negative/cancelled
    "neutral_bar": "#9CA3AF",
}

CHANNEL_COLORS: Dict[str, str] = {
    "In-Store": "#6F4E37",
    "Click-and-Collect": "#A67B5B",
    "Mobile App": "#1E3A5F",
    "Web": "#3B82A6",
    "POS": "#6F4E37",
    "Online": "#1E3A5F",
}

LOYALTY_COLORS: Dict[str, str] = {
    "Loyalty Member": "#1E3A5F",
    "Non-Loyalty": "#9CA3AF",
}

CURRENCY_SYMBOL: str = "$"


@dataclass(frozen=True)
class AppMetadata:
    """Static application metadata displayed in headers and reports."""

    app_name: str = "Coffee Haven Analytics"
    app_subtitle: str = "Enterprise Omnichannel & Loyalty Intelligence Platform"
    version: str = "1.0.0"
