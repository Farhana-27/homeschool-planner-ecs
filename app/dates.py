"""Dates shared by the planner's pages."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

LONDON = ZoneInfo("Europe/London")
DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def current_date():
    return datetime.now(LONDON).date()


def parse_date(value):
    try:
        day = date.fromisoformat(value or "")
    except ValueError:
        return None
    # Keeps out typing mistakes such as the year 0207
    return day if 2000 <= day.year <= 2100 else None
