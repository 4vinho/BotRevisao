from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo


def get_yesterday(timezone_name: str) -> date:
    return datetime.now(ZoneInfo(timezone_name)).date() - timedelta(days=1)


def parse_target_date(raw_value: str) -> date:
    value = raw_value.strip()
    formats = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y")
    for fmt in formats:
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Unsupported target date format: {raw_value}")
