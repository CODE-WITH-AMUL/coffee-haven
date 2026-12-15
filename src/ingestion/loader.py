"""Dynamic CSV ingestion for Coffee Haven raw datasets."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

from src.config import DATASET_FILES, RAW_DATA_DIR
from src.utils.helpers import get_logger

logger = get_logger("coffee_haven.ingestion")


class DataIngestionError(Exception):
    """Raised when required source datasets cannot be located or read."""


@dataclass
class RawDatasets:
    """Container holding all untouched raw DataFrames and ingestion metadata."""

    loyalty_members: pd.DataFrame
    loyalty_points: pd.DataFrame
    online_customers: pd.DataFrame
    online_orders: pd.DataFrame
    pos_products: pd.DataFrame
    pos_header: pd.DataFrame
    pos_line: pd.DataFrame
    source_dir: Path
    loaded_at: str
    file_metadata: Dict[str, Dict[str, object]] = field(default_factory=dict)
    ingestion_logs: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, pd.DataFrame]:
        """Return raw DataFrames keyed by canonical dataset name."""
        return {
            "loyalty_members": self.loyalty_members,
            "loyalty_points": self.loyalty_points,
            "online_customers": self.online_customers,
            "online_orders": self.online_orders,
            "pos_products": self.pos_products,
            "pos_header": self.pos_header,
            "pos_line": self.pos_line,
        }


def resolve_data_dir(data_dir: Optional[Path | str] = None) -> Path:
    """Resolve the directory containing the 7 Coffee Haven CSV files."""
    if data_dir is not None:
        candidate = Path(data_dir)
        if not candidate.exists():
            raise DataIngestionError(f"Specified data directory does not exist: {candidate}")
        return candidate

    if RAW_DATA_DIR.exists() and all((RAW_DATA_DIR / fname).exists() for fname in DATASET_FILES.values()):
        return RAW_DATA_DIR

    raise DataIngestionError(
        f"Unable to locate all required Coffee Haven CSV files in the project data directory: {RAW_DATA_DIR}."
    )


def load_csv_safely(file_path: Path, dataset_key: str) -> pd.DataFrame:
    """Load a CSV preserving raw string fields so validation inspects unmodified values."""
    if not file_path.exists():
        raise DataIngestionError(f"Missing required dataset '{dataset_key}': {file_path}")
    if file_path.stat().st_size == 0:
        raise DataIngestionError(f"Dataset file '{dataset_key}' is empty (0 bytes): {file_path}")

    try:
        df = pd.read_csv(file_path, dtype=str, keep_default_na=False)
    except Exception as exc:
        raise DataIngestionError(f"Failed to parse CSV '{file_path.name}': {exc}") from exc

    if df.empty:
        raise DataIngestionError(f"Dataset '{dataset_key}' contains headers but 0 rows: {file_path}")

    logger.info("Loaded %-18s | rows=%d | cols=%d | file=%s", dataset_key, len(df), len(df.columns), file_path.name)
    return df


def load_all_raw_datasets(data_dir: Optional[Path | str] = None) -> RawDatasets:
    """Load all seven raw Coffee Haven CSV files without modifying the source files."""
    resolved_dir = resolve_data_dir(data_dir)
    loaded_frames: Dict[str, pd.DataFrame] = {}
    file_metadata: Dict[str, Dict[str, object]] = {}
    logs: List[str] = []

    for key, filename in DATASET_FILES.items():
        path = resolved_dir / filename
        df = load_csv_safely(path, key)
        loaded_frames[key] = df
        size_kb = round(path.stat().st_size / 1024.0, 2)
        file_metadata[key] = {
            "filename": filename,
            "path": str(path),
            "rows": len(df),
            "columns": len(df.columns),
            "size_kb": size_kb,
        }
        logs.append(f"Ingested {filename}: {len(df):,} rows, {len(df.columns)} columns ({size_kb} KB)")

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    return RawDatasets(
        loyalty_members=loaded_frames["loyalty_members"],
        loyalty_points=loaded_frames["loyalty_points"],
        online_customers=loaded_frames["online_customers"],
        online_orders=loaded_frames["online_orders"],
        pos_products=loaded_frames["pos_products"],
        pos_header=loaded_frames["pos_header"],
        pos_line=loaded_frames["pos_line"],
        source_dir=resolved_dir,
        loaded_at=timestamp,
        file_metadata=file_metadata,
        ingestion_logs=logs,
    )
