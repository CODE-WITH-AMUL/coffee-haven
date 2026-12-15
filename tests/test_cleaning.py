"""Unit tests for data ingestion, validation, and cleaning modules."""

from __future__ import annotations

import pandas as pd
import pytest

from src.ingestion.loader import DataIngestionError, load_all_raw_datasets
from src.preprocessing.cleaning import (
    clean_loyalty_members,
    clean_pos_header,
    clean_pos_lines,
    clean_pos_products,
)
from src.preprocessing.validation import SchemaValidationError, validate_required_columns


def test_missing_data_directory_raises_ingestion_error(tmp_path) -> None:
    """Loading from a nonexistent directory raises DataIngestionError."""
    missing_dir = tmp_path / "does_not_exist"
    with pytest.raises(DataIngestionError):
        load_all_raw_datasets(missing_dir)


def test_missing_required_column_raises_schema_error() -> None:
    """Schema validation raises SchemaValidationError when mandatory columns are absent."""
    bad_df = pd.DataFrame({"product_id": ["1"], "product_name": ["Latte"]})
    with pytest.raises(SchemaValidationError):
        validate_required_columns(bad_df, "pos_products")


def test_clean_pos_products_removes_spurious_receipt_col() -> None:
    """Product cleaning drops spurious pos_receipt_id and fills blank size."""
    raw = pd.DataFrame(
        {
            "product_id": ["1", "2"],
            "product_name": ["Latte L", "Cake"],
            "category": ["Coffee", "Food"],
            "subcategory": ["Latte", "Cake"],
            "size": ["L", ""],
            "unit_cost": ["1.10", "2.00"],
            "list_price": ["3.50", "5.00"],
            "is_active": ["TRUE", "FALSE"],
            "pos_receipt_id": ["90001", "90002"],
        }
    )
    cleaned, summary = clean_pos_products(raw)
    assert "pos_receipt_id" not in cleaned.columns
    assert cleaned.loc[1, "size"] == "Standard"
    assert bool(cleaned.loc[0, "is_active"]) is True
    assert bool(cleaned.loc[1, "is_active"]) is False
    assert summary.cleaned_rows == 2


def test_clean_pos_header_deduplicates_receipt_ids() -> None:
    """Duplicate pos_receipt_id headers are resolved deterministically without data inflation."""
    raw = pd.DataFrame(
        {
            "store_id": ["4", "1"],
            "trans_datetime": ["09/03/2024 14:38", "14/03/2024 03:13"],
            "staff_id": ["5002", "5006"],
            "payment_type": ["Voucher", "Voucher"],
            "order_channel": ["Click-and-Collect", "In-Store"],
            "loyalty_member_id": ["", "3001"],
            "Unnamed: 6": ["", ""],
            "pos_receipt_id": ["90002", "90002"],
        }
    )
    canonical, dups, summary = clean_pos_header(raw)
    assert "Unnamed: 6" not in canonical.columns
    assert len(canonical) == 1
    assert len(dups) == 1
    assert int(canonical.loc[0, "loyalty_member_id"]) == 3001
    assert summary.duplicate_keys_resolved == 1


def test_clean_pos_lines_preserves_colliding_line_numbers_and_splits_orphans() -> None:
    """Line cleaning retains distinct products with colliding line_number and isolates orphans."""
    raw = pd.DataFrame(
        {
            "pos_receipt_id": ["90002", "90002", "99999"],
            "line_number": ["1", "1", "2"],
            "product_id": ["778", "501", "10"],
            "quantity": ["2", "1", "3"],
            "unit_price": ["4.00", "3.00", "2.50"],
            "line_discount": ["0.00", "0.25", "0.00"],
        }
    )
    valid_receipts = pd.Series([90002], dtype="Int64")
    matched, orphan, summary = clean_pos_lines(raw, valid_receipts)
    assert len(matched) == 2
    assert len(orphan) == 1
    assert matched["pos_line_id"].is_unique
    assert summary.dropped_or_quarantined_rows == 1


def test_clean_loyalty_members_flags_underage() -> None:
    """Loyalty cleaner parses dates and flags members younger than 13 at enrolment."""
    raw = pd.DataFrame(
        {
            "loyalty_member_id": ["3001", "3007"],
            "enrolment_date": ["02/04/2021", "20/06/2023"],
            "first_name": ["Daniel", "Isabella"],
            "last_name": ["Patel", "Rossi"],
            "email": ["D@EXAMPLE.COM", "i@example.com"],
            "date_of_birth": ["20/12/1981", "25/05/2016"],
            "gender": ["F", "Other"],
            "primary_store_id": ["3", "3"],
            "consent_marketing": ["TRUE", "FALSE"],
        }
    )
    cleaned, _ = clean_loyalty_members(raw)
    assert bool(cleaned.loc[0, "is_underage_flag"]) is False
    assert bool(cleaned.loc[1, "is_underage_flag"]) is True
    assert cleaned.loc[0, "email"] == "d@example.com"
