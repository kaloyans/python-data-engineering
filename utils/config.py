"""
utils/config.py — Configuration management via environment variables.
Loads .env file automatically. Fails fast if required vars are missing.
"""

import os
from dotenv import load_dotenv

load_dotenv()


def get(key: str, default: str | None = None, required: bool = False) -> str | None:
    """Get an environment variable."""
    value = os.getenv(key, default)
    if required and value is None:
        raise EnvironmentError(f"Required environment variable not set: {key}")
    return value


# Database
DB_HOST     = get("DB_HOST", "localhost")
DB_PORT     = int(get("DB_PORT", "5432"))
DB_NAME     = get("DB_NAME", required=True)
DB_USER     = get("DB_USER", "postgres")
DB_PASSWORD = get("DB_PASSWORD", required=True)

DB_URL = f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# Notifications
SLACK_WEBHOOK_URL = get("SLACK_WEBHOOK_URL")

# External APIs
OPENWEATHER_API_KEY = get("OPENWEATHER_API_KEY")
