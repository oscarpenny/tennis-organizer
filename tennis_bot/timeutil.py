"""Time-zone helpers. Rule: store UTC, display local (PRD §4).

Pure functions over stdlib zoneinfo — no Telegram, fully unit-testable.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DAY_INDEX = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}


def is_valid_timezone(name: str) -> bool:
    """True if `name` is a real IANA zone (e.g. 'Europe/London')."""
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return False
    return True


def now_utc() -> datetime:
    """Current instant as a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def format_in_zone(dt_utc: datetime, tzname: str) -> str:
    """Render a UTC instant as a local, human string with a zone label.

    e.g. format_in_zone(<some UTC>, 'Europe/London') -> 'Sat 07 Jun 2025, 09:00 (Europe/London)'
    """
    local = dt_utc.astimezone(ZoneInfo(tzname))
    return local.strftime("%a %d %b %Y, %H:%M") + f" ({tzname})"


def parse_time_to_hm(time_str: str) -> tuple[int, int] | None:
    """Parse a parsed time token into (hour, minute), 24-hour. None if unparseable."""
    s = time_str.strip().lower()
    m = re.match(r"^(\d{1,2})(am|pm)$", s)
    if m:
        hour = int(m.group(1)) % 12
        if m.group(2) == "pm":
            hour += 12
        return (hour, 0)
    m = re.match(r"^(\d{1,2}):(\d{2})$", s)
    if m:
        hour, minute = int(m.group(1)), int(m.group(2))
        if 0 <= hour < 24 and 0 <= minute < 60:
            return (hour, minute)
    return None


def resolve_next_datetime(
    day: str, hour: int, minute: int, tzname: str, now: datetime | None = None
) -> datetime:
    """Next future occurrence of `day` at hour:minute in `tzname`, returned as UTC.

    'Sat 9am' on a Wednesday -> this coming Saturday 09:00 local -> the UTC instant.
    If today matches but the time has already passed, rolls to next week.
    """
    tz = ZoneInfo(tzname)
    base = (now or now_utc()).astimezone(tz)
    days_ahead = (DAY_INDEX[day] - base.weekday()) % 7
    candidate = base.replace(
        hour=hour, minute=minute, second=0, microsecond=0
    ) + timedelta(days=days_ahead)
    if candidate <= base:
        candidate += timedelta(days=7)
    return candidate.astimezone(timezone.utc)
