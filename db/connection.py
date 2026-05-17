"""
db/connection.py — PostgreSQL connection manager.

Provides:
  - get_engine()      → SQLAlchemy engine (for pandas read_sql / to_sql)
  - get_connection()  → raw psycopg2 connection (for custom queries)
  - execute_query()   → run a query and return results as a list of dicts
"""

from contextlib import contextmanager
from typing import Any

import psycopg2
import psycopg2.extras
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from utils.config import DB_URL, DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD
from utils.logger import get_logger

logger = get_logger(__name__)

_engine: Engine | None = None


def get_engine() -> Engine:
    """Return a cached SQLAlchemy engine."""
    global _engine
    if _engine is None:
        logger.info(f"Connecting to PostgreSQL: {DB_HOST}:{DB_PORT}/{DB_NAME}")
        _engine = create_engine(
            DB_URL,
            pool_size=5,
            max_overflow=10,
            pool_pre_ping=True,   # test connections before use
            echo=False,
        )
    return _engine


@contextmanager
def get_connection():
    """Context manager for raw psycopg2 connection with auto-commit/rollback."""
    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        cursor_factory=psycopg2.extras.RealDictCursor,
    )
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def execute_query(sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    """Execute a SELECT query and return results as a list of dicts."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return [dict(row) for row in cur.fetchall()]


def test_connection() -> bool:
    """Test database connectivity. Returns True if successful."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            result = conn.execute(text("SELECT version()"))
            version = result.scalar()
            logger.info(f"Connected: {version}")
            return True
    except Exception as e:
        logger.error(f"Connection failed: {e}")
        return False
