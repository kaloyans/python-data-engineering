"""
reports/generate_report.py — Generate CSV and HTML reports from PostgreSQL data.

Usage:
    python reports/generate_report.py --format html --output reports/output/
    python reports/generate_report.py --format csv
"""

import argparse
from datetime import datetime
from pathlib import Path

import pandas as pd

from db.connection import get_engine
from utils.logger import get_logger

logger = get_logger(__name__)

OUTPUT_DIR = Path("reports/output")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def get_summary_stats(engine) -> pd.DataFrame:
    sql = """
        SELECT
            status,
            COUNT(*)                        AS order_count,
            ROUND(SUM(amount)::numeric, 2)  AS total_revenue,
            ROUND(AVG(amount)::numeric, 2)  AS avg_order_value,
            ROUND(MIN(amount)::numeric, 2)  AS min_order,
            ROUND(MAX(amount)::numeric, 2)  AS max_order
        FROM orders
        GROUP BY status
        ORDER BY total_revenue DESC
    """
    return pd.read_sql(sql, engine)


def get_daily_trend(engine, days: int = 30) -> pd.DataFrame:
    sql = f"""
        SELECT
            DATE(created_at)                AS date,
            COUNT(*)                        AS orders,
            ROUND(SUM(amount)::numeric, 2)  AS revenue
        FROM orders
        WHERE created_at >= NOW() - INTERVAL '{days} days'
        GROUP BY DATE(created_at)
        ORDER BY date DESC
    """
    return pd.read_sql(sql, engine)


def save_csv(df: pd.DataFrame, name: str) -> Path:
    filepath = OUTPUT_DIR / f"{name}_{datetime.now().strftime('%Y%m%d')}.csv"
    df.to_csv(filepath, index=False)
    logger.info(f"Saved CSV: {filepath}")
    return filepath


def save_html(dataframes: dict[str, pd.DataFrame], title: str = "Data Report") -> Path:
    """Generate a simple HTML report with multiple tables."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M UTC")
    filepath = OUTPUT_DIR / f"report_{datetime.now().strftime('%Y%m%d_%H%M')}.html"

    tables_html = ""
    for section_title, df in dataframes.items():
        tables_html += f"""
        <h2>{section_title}</h2>
        {df.to_html(classes='table', border=0, index=False)}
        """

    html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>{title}</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 40px; color: #333; }}
        h1 {{ color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px; }}
        h2 {{ color: #34495e; margin-top: 30px; }}
        .table {{ border-collapse: collapse; width: 100%; margin-bottom: 30px; }}
        .table th {{ background: #3498db; color: white; padding: 10px; text-align: left; }}
        .table td {{ padding: 8px 10px; border-bottom: 1px solid #ddd; }}
        .table tr:hover {{ background: #f5f5f5; }}
        .meta {{ color: #888; font-size: 0.9em; margin-bottom: 20px; }}
    </style>
</head>
<body>
    <h1>{title}</h1>
    <p class="meta">Generated: {timestamp}</p>
    {tables_html}
</body>
</html>"""

    filepath.write_text(html, encoding="utf-8")
    logger.info(f"Saved HTML report: {filepath}")
    return filepath


def main():
    parser = argparse.ArgumentParser(description="Generate data reports")
    parser.add_argument("--format", choices=["csv", "html", "both"], default="both")
    args = parser.parse_args()

    engine = get_engine()
    logger.info("Generating report...")

    summary = get_summary_stats(engine)
    trend = get_daily_trend(engine)

    if args.format in ("csv", "both"):
        save_csv(summary, "order_summary")
        save_csv(trend, "daily_trend")

    if args.format in ("html", "both"):
        save_html(
            {
                "Order Summary by Status": summary,
                "Daily Trend (Last 30 Days)": trend,
            },
            title="Orders Report",
        )

    logger.info("Report generation complete.")


if __name__ == "__main__":
    main()
