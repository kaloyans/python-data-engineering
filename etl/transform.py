"""
etl/transform.py — Data cleaning, normalization, and enrichment.

All transform functions:
  - Accept a DataFrame
  - Return a transformed DataFrame
  - Log what changed
  - Never mutate the input (work on copies)
"""

import pandas as pd
import numpy as np

from utils.logger import get_logger

logger = get_logger(__name__)


def drop_duplicates(df: pd.DataFrame, subset: list[str] | None = None) -> pd.DataFrame:
    """Remove duplicate rows. Logs how many were dropped."""
    before = len(df)
    df = df.drop_duplicates(subset=subset)
    dropped = before - len(df)
    if dropped:
        logger.info(f"Dropped {dropped} duplicate rows (subset={subset})")
    return df


def drop_nulls(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Drop rows where any of the specified columns are null."""
    before = len(df)
    df = df.dropna(subset=columns)
    dropped = before - len(df)
    if dropped:
        logger.warning(f"Dropped {dropped} rows with nulls in {columns}")
    return df


def normalize_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Lowercase, strip, and replace spaces/hyphens with underscores."""
    df = df.copy()
    df.columns = (
        df.columns
        .str.lower()
        .str.strip()
        .str.replace(r"[\s\-]+", "_", regex=True)
        .str.replace(r"[^\w]", "", regex=True)
    )
    return df


def cast_types(df: pd.DataFrame, type_map: dict[str, str]) -> pd.DataFrame:
    """
    Cast DataFrame columns to specified types.

    Example:
        cast_types(df, {"amount": "float", "created_at": "datetime", "id": "int"})
    """
    df = df.copy()
    for col, dtype in type_map.items():
        if col not in df.columns:
            logger.warning(f"Column not found for casting: {col}")
            continue
        try:
            if dtype == "datetime":
                df[col] = pd.to_datetime(df[col], utc=True, errors="coerce")
            elif dtype == "date":
                df[col] = pd.to_datetime(df[col], errors="coerce").dt.date
            else:
                df[col] = df[col].astype(dtype, errors="ignore")
        except Exception as e:
            logger.warning(f"Could not cast {col} to {dtype}: {e}")
    return df


def fill_nulls(df: pd.DataFrame, fill_map: dict[str, any]) -> pd.DataFrame:
    """Fill null values per column."""
    df = df.copy()
    df = df.fillna(fill_map)
    logger.info(f"Filled nulls: {list(fill_map.keys())}")
    return df


def clip_outliers(
    df: pd.DataFrame,
    column: str,
    lower_quantile: float = 0.01,
    upper_quantile: float = 0.99,
) -> pd.DataFrame:
    """Clip numeric outliers to quantile bounds."""
    df = df.copy()
    lower = df[column].quantile(lower_quantile)
    upper = df[column].quantile(upper_quantile)
    before = df[column].copy()
    df[column] = df[column].clip(lower=lower, upper=upper)
    clipped = (before != df[column]).sum()
    if clipped:
        logger.info(f"Clipped {clipped} outliers in '{column}' [{lower:.2f}, {upper:.2f}]")
    return df


def add_audit_columns(df: pd.DataFrame, source: str = "etl") -> pd.DataFrame:
    """Add etl_loaded_at and etl_source columns for data lineage."""
    df = df.copy()
    df["etl_loaded_at"] = pd.Timestamp.utcnow()
    df["etl_source"] = source
    return df


def transform_orders(df: pd.DataFrame) -> pd.DataFrame:
    """
    Full transformation pipeline for orders data.
    Example of composing individual transform functions.
    """
    logger.info(f"Transforming orders: {len(df)} rows input")

    df = normalize_column_names(df)
    df = drop_duplicates(df, subset=["id"])
    df = drop_nulls(df, columns=["id", "amount"])
    df = cast_types(df, {
        "id":         "int",
        "amount":     "float",
        "created_at": "datetime",
    })
    df = fill_nulls(df, {"status": "unknown"})
    df = clip_outliers(df, "amount")

    # Derived columns
    df["amount_usd"] = df["amount"].round(2)
    df["year_month"] = df["created_at"].dt.to_period("M").astype(str)
    df["is_high_value"] = df["amount"] > df["amount"].quantile(0.9)

    df = add_audit_columns(df, source="orders_pipeline")

    logger.info(f"Transform complete: {len(df)} rows output")
    return df
