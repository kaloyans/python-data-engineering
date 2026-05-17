# python-data-engineering

> Python toolkit for data engineering workflows — ETL pipelines, PostgreSQL integration, automated reporting, and database health monitoring.

## Overview

```
External Sources          Transform              Destination
──────────────           ──────────             ───────────
REST APIs      ──┐
CSV / JSON     ──┼──► extract.py ──► transform.py ──► load.py ──► PostgreSQL
Database       ──┘                                          └──► CSV / HTML Reports
```

## Structure

| Module | Purpose |
|---|---|
| `etl/extract.py` | Fetch data from REST APIs, CSV files, and databases |
| `etl/transform.py` | Clean, normalize, and enrich data with pandas |
| `etl/load.py` | Load transformed data into PostgreSQL |
| `etl/pipeline.py` | Orchestrate full ETL — extract → transform → load |
| `db/connection.py` | PostgreSQL connection manager with pooling |
| `db/queries.py` | Reusable parameterized SQL queries |
| `reports/generate_report.py` | Generate CSV and HTML reports from DB |
| `monitoring/db_health.py` | Database health checks via Python |
| `utils/logger.py` | Structured logging setup |
| `utils/config.py` | Config management via environment variables |

## Quick Start

```bash
# 1. Clone and install dependencies
git clone https://github.com/kaloyans/python-data-engineering.git
cd python-data-engineering
pip install -r requirements.txt

# 2. Configure environment
cp .env.example .env
# Edit .env with your DB credentials

# 3. Run the full ETL pipeline
python etl/pipeline.py

# 4. Generate a report
python reports/generate_report.py

# 5. Check database health
python monitoring/db_health.py
```

## Requirements

- Python 3.10+
- PostgreSQL 14+ (see [postgresql-dba-toolkit](https://github.com/kaloyans/postgresql-dba-toolkit))
- Dependencies: `pip install -r requirements.txt`

## Related Repos

- [postgresql-dba-toolkit](https://github.com/kaloyans/postgresql-dba-toolkit) — PostgreSQL administration
- [infra-monitoring-stack](https://github.com/kaloyans/infra-monitoring-stack) — Prometheus/Grafana monitoring
- [ansible-infrastructure-automation](https://github.com/kaloyans/ansible-infrastructure-automation) — Infrastructure automation
