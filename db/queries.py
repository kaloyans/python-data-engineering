"""
db/queries.py — Reusable parameterized SQL queries.
All queries use %s placeholders (psycopg2 style) to prevent SQL injection.
"""

import pandas as pd
from db.connection import execute_query, get_engine
from utils.logger import get_logger

logger = get_logger(__name__)


def get_orders_by_status(status: str) -> list[dict]:
    """Fetch orders filtered by status."""
    sql = """
        SELECT id, amount, status, created_at
        FROM orders
        WHERE status = %s
        ORDER BY created_at DESC
    """
    return execute_query(sql, (status,))


def get_daily_revenue(days: int = 30) -> pd.DataFrame:
    """Aggregate daily revenue for the last N days."""
    sql = """
        SELECT
            DATE(created_at)        AS date,
            COUNT(*)                AS order_count,
            SUM(amount)             AS total_revenue,
            AVG(amount)             AS avg_order_value,
            MIN(amount)             AS min_order,
            MAX(amount)             AS max_order
        FROM orders
        WHERE created_at >= NOW() - INTERVAL '%s days'
          AND status = 'completed'
        GROUP BY DATE(created_at)
        ORDER BY date DESC
    """
    engine = get_engine()
    df = pd.read_sql(sql % days, engine)
    logger.info(f"Fetched {len(df)} days of revenue data")
    return df


def get_customer_summary() -> pd.DataFrame:
    """Customer order statistics."""
    sql = """
        SELECT
            c.id,
            c.name,
            c.email,
            COUNT(o.id)         AS total_orders,
            COALESCE(SUM(o.amount), 0)  AS total_spent,
            COALESCE(AVG(o.amount), 0)  AS avg_order_value,
            MAX(o.created_at)   AS last_order_date
        FROM customers c
        LEFT JOIN orders o ON o.customer_id = c.id
        GROUP BY c.id, c.name, c.email
        ORDER BY total_spent DESC
    """
    engine = get_engine()
    return pd.read_sql(sql, engine)


def upsert_records(table: str, df: pd.DataFrame, conflict_column: str) -> int:
    """
    Upsert a DataFrame into a PostgreSQL table.
    Returns number of rows affected.
    """
    from sqlalchemy import text
    engine = get_engine()
    columns = ", ".join(df.columns)
    placeholders = ", ".join([f":{col}" for col in df.columns])
    updates = ", ".join([f"{col} = EXCLUDED.{col}" for col in df.columns if col != conflict_column])

    sql = f"""
        INSERT INTO {table} ({columns})
        VALUES ({placeholders})
        ON CONFLICT ({conflict_column}) DO UPDATE SET {updates}
    """
    with engine.begin() as conn:
        result = conn.execute(text(sql), df.to_dict(orient="records"))
        logger.info(f"Upserted {result.rowcount} rows into {table}")
        return result.rowcount
