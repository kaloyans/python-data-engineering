"""
etl/pipeline.py — Full ETL pipeline orchestration.

Runs: Extract → Transform → Load

Usage:
    python etl/pipeline.py
    python etl/pipeline.py --source csv --file data/orders.csv
    python etl/pipeline.py --source api --dry-run
"""

import argparse
import sys
import time
from pathlib import Path

import pandas as pd

from etl.extract import extract_from_csv, extract_from_api, extract_from_db
from etl.transform import transform_orders
from etl.load import load_to_postgres, load_to_csv
from db.connection import test_connection
from utils.logger import get_logger

logger = get_logger(__name__)


def run_pipeline(
    source: str = "csv",
    filepath: str | None = None,
    api_url: str | None = None,
    dry_run: bool = False,
) -> dict:
    """
    Run the full ETL pipeline.

    Args:
        source:   Data source — 'csv', 'api', or 'db'
        filepath: Path to CSV/JSON file (if source='csv')
        api_url:  API endpoint URL (if source='api')
        dry_run:  If True, skip the load step

    Returns:
        Summary dict with stats
    """
    start_time = time.time()
    stats = {"source": source, "extracted": 0, "loaded": 0, "errors": []}

    logger.info("=" * 50)
    logger.info(f"ETL Pipeline starting (source={source}, dry_run={dry_run})")
    logger.info("=" * 50)

    # ── 1. Extract ────────────────────────────────────────────────────────────
    try:
        if source == "csv":
            filepath = filepath or "data/orders.csv"
            df = extract_from_csv(filepath)
        elif source == "api":
            url = api_url or "https://jsonplaceholder.typicode.com/posts"
            df = extract_from_api(url)
        elif source == "db":
            df = extract_from_db("SELECT * FROM orders LIMIT 10000")
        else:
            raise ValueError(f"Unknown source: {source}")

        stats["extracted"] = len(df)
        logger.info(f"✓ Extract: {len(df)} rows")

    except Exception as e:
        logger.error(f"Extract failed: {e}")
        stats["errors"].append(f"extract: {e}")
        return stats

    # ── 2. Transform ──────────────────────────────────────────────────────────
    try:
        df = transform_orders(df)
        logger.info(f"✓ Transform: {len(df)} rows after cleaning")
    except Exception as e:
        logger.error(f"Transform failed: {e}")
        stats["errors"].append(f"transform: {e}")
        return stats

    # ── 3. Load ───────────────────────────────────────────────────────────────
    if dry_run:
        logger.info("DRY RUN — skipping load step")
        logger.info(f"Sample output:\n{df.head(3).to_string()}")
        stats["loaded"] = 0
    else:
        try:
            stats["loaded"] = load_to_postgres(df, table="orders_transformed")
            logger.info(f"✓ Load: {stats['loaded']} rows into orders_transformed")
        except Exception as e:
            logger.error(f"Load failed: {e}")
            stats["errors"].append(f"load: {e}")

    # ── Summary ───────────────────────────────────────────────────────────────
    elapsed = round(time.time() - start_time, 2)
    stats["elapsed_sec"] = elapsed

    logger.info("=" * 50)
    logger.info(f"Pipeline complete in {elapsed}s")
    logger.info(f"  Extracted : {stats['extracted']}")
    logger.info(f"  Loaded    : {stats['loaded']}")
    logger.info(f"  Errors    : {len(stats['errors'])}")
    logger.info("=" * 50)

    return stats


def main():
    parser = argparse.ArgumentParser(description="Run ETL pipeline")
    parser.add_argument("--source", choices=["csv", "api", "db"], default="api")
    parser.add_argument("--file", help="CSV file path (if source=csv)")
    parser.add_argument("--url", help="API URL (if source=api)")
    parser.add_argument("--dry-run", action="store_true", help="Skip load step")
    args = parser.parse_args()

    if not args.dry_run:
        if not test_connection():
            logger.error("Database connection failed — aborting")
            sys.exit(1)

    stats = run_pipeline(
        source=args.source,
        filepath=args.file,
        api_url=args.url,
        dry_run=args.dry_run,
    )

    sys.exit(1 if stats["errors"] else 0)


if __name__ == "__main__":
    main()
