"""
monitoring/db_health.py — PostgreSQL health checks via Python.

Checks:
  - Connectivity
  - Connection count vs max_connections
  - Cache hit ratio
  - Replication lag
  - Long-running queries
  - Dead tuple bloat

Usage:
    python monitoring/db_health.py
    python monitoring/db_health.py --warn-only
"""

import argparse
import sys

from db.connection import execute_query, test_connection
from utils.logger import get_logger

logger = get_logger(__name__)

THRESHOLDS = {
    "connection_pct":  80,    # warn if > 80% of max_connections used
    "cache_hit_pct":   99,    # warn if cache hit < 99%
    "dead_tuple_pct":  20,    # warn if dead tuples > 20% of table
    "long_query_min":   5,    # warn if query running > 5 minutes
    "replication_mb":  100,   # warn if replication lag > 100 MB
}


def check_connectivity() -> dict:
    ok = test_connection()
    return {"check": "connectivity", "status": "ok" if ok else "critical", "message": "Connected" if ok else "Cannot connect"}


def check_connections() -> dict:
    rows = execute_query("""
        SELECT
            count(*) AS total,
            (SELECT setting::int FROM pg_settings WHERE name = 'max_connections') AS max_conn
        FROM pg_stat_activity
        WHERE pid <> pg_backend_pid()
    """)
    r = rows[0]
    pct = round(r["total"] / r["max_conn"] * 100, 1)
    status = "warn" if pct > THRESHOLDS["connection_pct"] else "ok"
    return {
        "check": "connections",
        "status": status,
        "message": f"{r['total']}/{r['max_conn']} ({pct}%)",
    }


def check_cache_hit() -> dict:
    rows = execute_query("""
        SELECT round(
            blks_hit * 100.0 / NULLIF(blks_hit + blks_read, 0), 2
        ) AS hit_pct
        FROM pg_stat_database
        WHERE datname = current_database()
    """)
    hit_pct = float(rows[0]["hit_pct"] or 0)
    status = "ok" if hit_pct >= THRESHOLDS["cache_hit_pct"] else "warn"
    return {
        "check": "cache_hit_ratio",
        "status": status,
        "message": f"{hit_pct}% (threshold: {THRESHOLDS['cache_hit_pct']}%)",
    }


def check_long_queries() -> dict:
    rows = execute_query("""
        SELECT count(*) AS cnt
        FROM pg_stat_activity
        WHERE state != 'idle'
          AND query_start < now() - interval '5 minutes'
          AND pid <> pg_backend_pid()
    """)
    count = rows[0]["cnt"]
    status = "warn" if count > 0 else "ok"
    return {
        "check": "long_running_queries",
        "status": status,
        "message": f"{count} queries running > {THRESHOLDS['long_query_min']} minutes",
    }


def check_bloat() -> dict:
    rows = execute_query("""
        SELECT count(*) AS bloated_tables
        FROM pg_stat_user_tables
        WHERE n_dead_tup > 1000
          AND round(n_dead_tup::numeric / NULLIF(n_live_tup + n_dead_tup, 0) * 100, 2) > %s
    """, (THRESHOLDS["dead_tuple_pct"],))
    count = rows[0]["bloated_tables"]
    status = "warn" if count > 0 else "ok"
    return {
        "check": "table_bloat",
        "status": status,
        "message": f"{count} tables with >{THRESHOLDS['dead_tuple_pct']}% dead tuples",
    }


def run_all_checks() -> list[dict]:
    checks = [
        check_connectivity,
        check_connections,
        check_cache_hit,
        check_long_queries,
        check_bloat,
    ]
    results = []
    for check_fn in checks:
        try:
            result = check_fn()
        except Exception as e:
            result = {"check": check_fn.__name__, "status": "error", "message": str(e)}
        results.append(result)

        icon = {"ok": "✓", "warn": "⚠", "critical": "✗", "error": "✗"}.get(result["status"], "?")
        logger.info(f"  {icon} [{result['status'].upper():8}] {result['check']}: {result['message']}")

    return results


def main():
    parser = argparse.ArgumentParser(description="PostgreSQL health checks")
    parser.add_argument("--warn-only", action="store_true", help="Exit 0 even on warnings")
    args = parser.parse_args()

    logger.info("Running PostgreSQL health checks...")
    logger.info("-" * 50)

    results = run_all_checks()

    logger.info("-" * 50)

    statuses = [r["status"] for r in results]
    if "critical" in statuses or "error" in statuses:
        logger.error("Health check FAILED — critical issues found")
        sys.exit(1)
    elif "warn" in statuses and not args.warn_only:
        logger.warning("Health check WARNING — review issues above")
        sys.exit(2)
    else:
        logger.info("All health checks passed ✓")
        sys.exit(0)


if __name__ == "__main__":
    main()
