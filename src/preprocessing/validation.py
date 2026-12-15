"""Schema and referential-integrity validation for raw Coffee Haven datasets."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

import pandas as pd

from src.config import REQUIRED_COLUMNS
from src.ingestion.loader import RawDatasets
from src.utils.helpers import get_logger

logger = get_logger("coffee_haven.validation")


class SchemaValidationError(Exception):
    """Raised when a mandatory schema contract is violated."""


@dataclass
class ValidationCheck:
    """Represents a single schema, completeness, or referential integrity check."""

    dataset: str
    check_name: str
    status: str  # "PASS", "WARN", "FAIL"
    affected_records: int
    details: str


@dataclass
class ValidationReport:
    """Aggregated validation outcome across all source tables."""

    checks: List[ValidationCheck] = field(default_factory=list)
    passed: bool = True

    def to_dataframe(self) -> pd.DataFrame:
        """Convert validation findings into a displayable DataFrame."""
        if not self.checks:
            return pd.DataFrame(columns=["dataset", "check_name", "status", "affected_records", "details"])
        return pd.DataFrame([c.__dict__ for c in self.checks])


def validate_required_columns(df: pd.DataFrame, dataset_key: str) -> List[ValidationCheck]:
    """Verify required columns exist and detect unnamed or unexpected columns."""
    checks: List[ValidationCheck] = []
    required = REQUIRED_COLUMNS.get(dataset_key, [])
    missing = [col for col in required if col not in df.columns]

    if missing:
        raise SchemaValidationError(
            f"Dataset '{dataset_key}' is missing mandatory columns: {', '.join(missing)}"
        )

    checks.append(
        ValidationCheck(
            dataset=dataset_key,
            check_name="Required Schema Columns",
            status="PASS",
            affected_records=0,
            details=f"All {len(required)} mandatory columns present.",
        )
    )

    unnamed_cols = [col for col in df.columns if str(col).startswith("Unnamed:")]
    if unnamed_cols:
        checks.append(
            ValidationCheck(
                dataset=dataset_key,
                check_name="Spurious Unnamed Columns",
                status="WARN",
                affected_records=len(df),
                details=f"Detected trailing empty column(s): {', '.join(unnamed_cols)}. Dropped during cleaning.",
            )
        )

    if dataset_key == "pos_products" and "pos_receipt_id" in df.columns:
        checks.append(
            ValidationCheck(
                dataset=dataset_key,
                check_name="Schema Anomaly (pos_receipt_id in product catalogue)",
                status="WARN",
                affected_records=len(df),
                details="Product master contains spurious 'pos_receipt_id' column unrelated to SKU attributes; removed in cleaning.",
            )
        )

    return checks


def validate_all_raw(raw: RawDatasets) -> ValidationReport:
    """Execute schema, uniqueness, and cross-table referential validation."""
    report = ValidationReport()
    raw_map = raw.as_dict()

    for key, df in raw_map.items():
        if df.empty:
            raise SchemaValidationError(f"Dataset '{key}' is empty.")
        report.checks.extend(validate_required_columns(df, key))

    # 1. POS header receipt uniqueness
    ph = raw.pos_header
    dup_receipt_rows = int(ph.duplicated(subset=["pos_receipt_id"], keep="first").sum())
    report.checks.append(
        ValidationCheck(
            dataset="pos_header",
            check_name="Primary Key Uniqueness (pos_receipt_id)",
            status="WARN" if dup_receipt_rows > 0 else "PASS",
            affected_records=dup_receipt_rows,
            details=(
                f"{dup_receipt_rows} excess colliding receipt rows across "
                f"{ph['pos_receipt_id'].nunique()} unique receipt IDs. Resolved before joining to prevent many-to-many inflation."
            ),
        )
    )

    # 2. POS lines -> POS header referential integrity & line_number collisions
    pl = raw.pos_line
    orphan_lines = int((~pl["pos_receipt_id"].isin(ph["pos_receipt_id"])).sum())
    report.checks.append(
        ValidationCheck(
            dataset="pos_line",
            check_name="Referential Integrity (pos_receipt_id -> pos_header)",
            status="WARN" if orphan_lines > 0 else "PASS",
            affected_records=orphan_lines,
            details=f"{orphan_lines} line items reference receipt IDs absent from POS header table.",
        )
    )

    dup_line_num = int(pl.duplicated(subset=["pos_receipt_id", "line_number"], keep=False).sum())
    report.checks.append(
        ValidationCheck(
            dataset="pos_line",
            check_name="Composite Key Uniqueness (pos_receipt_id, line_number)",
            status="WARN" if dup_line_num > 0 else "PASS",
            affected_records=dup_line_num,
            details="Line numbers collide on distinct products; preserved via synthetic pos_line_id.",
        )
    )

    # 3. Online orders -> Products & Over-discount check
    oo = raw.online_orders
    pp = raw.pos_products
    oo_merged = oo.merge(pp[["product_id", "list_price"]], on="product_id", how="left")
    over_discounted = int(
        (pd.to_numeric(oo_merged["discount_amount"], errors="coerce") > pd.to_numeric(oo_merged["list_price"], errors="coerce")).sum()
    )
    report.checks.append(
        ValidationCheck(
            dataset="online_orders",
            check_name="Discount <= Product List Price",
            status="WARN" if over_discounted > 0 else "PASS",
            affected_records=over_discounted,
            details=f"{over_discounted} online orders have discount_amount > list_price; net item revenue floored at 0.00.",
        )
    )

    cancelled_orders = int((oo["order_status"].str.strip() == "Cancelled").sum())
    report.checks.append(
        ValidationCheck(
            dataset="online_orders",
            check_name="Cancelled Order Share",
            status="WARN" if cancelled_orders > 0 else "PASS",
            affected_records=cancelled_orders,
            details=f"{cancelled_orders} of {len(oo)} online orders ({cancelled_orders / len(oo) * 100:.1f}%) have status 'Cancelled'.",
        )
    )

    # 4. Online customers duplicate emails
    oc = raw.online_customers
    dup_emails = int(oc.duplicated(subset=["email"], keep="first").sum())
    report.checks.append(
        ValidationCheck(
            dataset="online_customers",
            check_name="Customer Email Uniqueness",
            status="WARN" if dup_emails > 0 else "PASS",
            affected_records=dup_emails,
            details=f"{dup_emails} duplicate email addresses found across {len(oc)} online customer profiles.",
        )
    )

    # 5. Loyalty members DOB / age sanity
    lm = raw.loyalty_members
    enr = pd.to_datetime(lm["enrolment_date"], format="%d/%m/%Y", errors="coerce")
    dob = pd.to_datetime(lm["date_of_birth"], format="%d/%m/%Y", errors="coerce")
    underage = int((((enr - dob).dt.days / 365.25) < 13).sum())
    report.checks.append(
        ValidationCheck(
            dataset="loyalty_members",
            check_name="Minimum Age at Enrolment (>= 13 yrs)",
            status="WARN" if underage > 0 else "PASS",
            affected_records=underage,
            details=f"{underage} member records show age < 13 at enrolment; retained with quality flag.",
        )
    )

    # 6. Loyalty points source_reference integrity
    lp = raw.loyalty_points
    pos_unmatched = int(
        (~lp.loc[lp["source_system"] == "POS", "source_reference"].isin(ph["pos_receipt_id"])).sum()
    )
    online_unmatched = int(
        (~lp.loc[lp["source_system"] == "ONLINE", "source_reference"].isin(oo["online_order_id"])).sum()
    )
    total_unmatched_refs = pos_unmatched + online_unmatched
    report.checks.append(
        ValidationCheck(
            dataset="loyalty_points",
            check_name="Source Reference Traceability",
            status="WARN" if total_unmatched_refs > 0 else "PASS",
            affected_records=total_unmatched_refs,
            details=(
                f"{pos_unmatched} POS and {online_unmatched} ONLINE points events reference IDs outside the current Q1 transaction extracts."
            ),
        )
    )

    logger.info("Validation completed with %d checks.", len(report.checks))
    return report
