"""
etl/load.py — Load transformed DataFrames into PostgreSQL.

Strategies:
  - append:   Add rows (default for incremental loads)
  - replace:  Drop and recreate table (full refresh)
  - upsert:   Insert or update on conflict
"""

import pandas as pd
from sqlalchemy import text

from db.connection import get_engine
from utils.logger import get_logger

logger = get_logger(__name__)


def load_to_postgres(
    df: pd.DataFrame,
    table: str,
    strategy: str = "append",
    schema: str = "public",
    chunksize: int = 1000,
) -> int:
    """
    Load a DataFrame into a PostgreSQL table.

    Args:
        df:        DataFrame to load
        table:     Target table name
        strategy:  'append', 'replace', or 'upsert'
        schema:    PostgreSQL schema (default: public)
        chunksize: Rows per batch (for large datasets)

    Returns:
        Number of rows loaded
    """
    if df.empty:
        logger.warning(f"Empty DataFrame — nothing to load into {table}")
        return 0

    engine = get_engine()

    if strategy == "upsert":
        raise ValueError("Use db/queries.py upsert_records() for upsert strategy")

    if_exists = "append" if strategy == "append" else "replace"

    logger.info(f"Loading {len(df)} rows → {schema}.{table} (strategy={strategy})")

    df.to_sql(
        name=table,
        con=engine,
        schema=schema,
        if_exists=if_exists,
        index=False,
        chunksize=chunksize,
        method="multi",   # faster bulk insert
    )

    # Verify row count
    with engine.connect() as conn:
        count = conn.execute(
            text(f"SELECT COUNT(*) FROM {schema}.{table}")
        ).scalar()

    logger.info(f"✓ Load complete — {schema}.{table} now has {count} total rows")
    return len(df)


def load_to_csv(df: pd.DataFrame, filepath: str, **kwargs) -> None:
    """Save DataFrame to CSV."""
    df.to_csv(filepath, index=False, **kwargs)
    logger.info(f"Saved {len(df)} rows to {filepath}")


def load_to_json(df: pd.DataFrame, filepath: str, orient: str = "records") -> None:
    """Save DataFrame to JSON."""
    df.to_json(filepath, orient=orient, indent=2, date_format="iso")
    logger.info(f"Saved {len(df)} rows to {filepath}")
