"""Shared formatting, logging, and safe numerical utility functions."""

from __future__ import annotations

import logging
from typing import Optional

import pandas as pd

from src.config import CURRENCY_SYMBOL


def get_logger(name: str = "coffee_haven") -> logging.Logger:
    """Return a configured logger without attaching duplicate stream handlers."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Divide numerator by denominator safely, returning default when denominator is 0 or NaN."""
    if denominator is None or pd.isna(denominator) or denominator == 0:
        return default
    if numerator is None or pd.isna(numerator):
        return default
    return float(numerator) / float(denominator)


def format_currency(value: Optional[float], decimals: int = 2) -> str:
    """Format a numeric monetary amount using the configured currency symbol."""
    if value is None or pd.isna(value):
        return f"{CURRENCY_SYMBOL}0.00"
    sign = "-" if value < 0 else ""
    return f"{sign}{CURRENCY_SYMBOL}{abs(float(value)):,.{decimals}f}"


def format_integer(value: Optional[float]) -> str:
    """Format an integer count with thousands separators."""
    if value is None or pd.isna(value):
        return "0"
    return f"{int(round(float(value))):,}"


def format_percent(value: Optional[float], decimals: int = 1) -> str:
    """Format a percentage already expressed on a 0-100 scale."""
    if value is None or pd.isna(value):
        return "0.0%"
    return f"{float(value):.{decimals}f}%"


def parse_bool_series(series: pd.Series) -> pd.Series:
    """Parse string boolean representations ('TRUE'/'FALSE', '1'/'0', etc.) cleanly."""
    normalized = series.astype(str).str.strip().str.upper()
    mapping = {"TRUE": True, "1": True, "YES": True, "FALSE": False, "0": False, "NO": False}
    return normalized.map(mapping).fillna(False).astype(bool)
