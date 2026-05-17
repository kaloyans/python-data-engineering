"""
etl/extract.py — Data extraction from multiple sources.

Supports:
  - REST APIs (with pagination and retry)
  - CSV / JSON files
  - PostgreSQL (via SQLAlchemy)
"""

import time
from pathlib import Path

import pandas as pd
import requests

from utils.logger import get_logger

logger = get_logger(__name__)


def extract_from_csv(filepath: str, **kwargs) -> pd.DataFrame:
    """
    Load a CSV file into a DataFrame.
    Accepts any kwargs supported by pd.read_csv (sep, encoding, etc.)
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"CSV not found: {filepath}")

    df = pd.read_csv(path, **kwargs)
    logger.info(f"Extracted {len(df)} rows from {path.name}")
    return df


def extract_from_json(filepath: str) -> pd.DataFrame:
    """Load a JSON file (records or lines format) into a DataFrame."""
    path = Path(filepath)
    df = pd.read_json(path, lines=filepath.endswith(".jsonl"))
    logger.info(f"Extracted {len(df)} rows from {path.name}")
    return df


def extract_from_api(
    url: str,
    params: dict | None = None,
    headers: dict | None = None,
    paginate: bool = False,
    page_param: str = "page",
    max_pages: int = 10,
    retry_count: int = 3,
    retry_delay: float = 2.0,
) -> pd.DataFrame:
    """
    Fetch data from a REST API with retry logic and optional pagination.

    Args:
        url:         API endpoint
        params:      Query parameters
        headers:     HTTP headers (auth, content-type)
        paginate:    Whether to paginate through all results
        page_param:  Parameter name for page number
        max_pages:   Safety limit on pagination
        retry_count: Number of retries on failure
        retry_delay: Seconds between retries
    """
    params = params or {}
    headers = headers or {"Accept": "application/json"}
    all_records = []

    pages = range(1, max_pages + 1) if paginate else [None]

    for page in pages:
        if page is not None:
            params[page_param] = page

        for attempt in range(1, retry_count + 1):
            try:
                logger.info(f"GET {url} (page={page}, attempt={attempt})")
                response = requests.get(url, params=params, headers=headers, timeout=30)
                response.raise_for_status()
                break
            except requests.RequestException as e:
                logger.warning(f"Request failed (attempt {attempt}/{retry_count}): {e}")
                if attempt == retry_count:
                    raise
                time.sleep(retry_delay * attempt)

        data = response.json()

        # Handle common API response shapes
        if isinstance(data, list):
            records = data
        elif isinstance(data, dict):
            # Try common keys: results, data, items, records
            for key in ("results", "data", "items", "records"):
                if key in data:
                    records = data[key]
                    break
            else:
                records = [data]

        if not records:
            logger.info(f"No more records at page {page} — stopping pagination")
            break

        all_records.extend(records)
        logger.info(f"Page {page}: {len(records)} records (total: {len(all_records)})")

        if not paginate:
            break

    df = pd.DataFrame(all_records)
    logger.info(f"Extraction complete: {len(df)} total records from {url}")
    return df


def extract_from_db(sql: str, connection_url: str | None = None) -> pd.DataFrame:
    """
    Extract data from a PostgreSQL database via SQL query.
    Uses the default connection from config if no URL provided.
    """
    from db.connection import get_engine
    engine = get_engine() if connection_url is None else __import__(
        "sqlalchemy"
    ).create_engine(connection_url)

    df = pd.read_sql(sql, engine)
    logger.info(f"Extracted {len(df)} rows from database query")
    return df
