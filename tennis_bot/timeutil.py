"""Time-zone helpers. Rule: store UTC, display local (PRD §4).

Pure functions over stdlib zoneinfo — no Telegram, fully unit-testable.
"""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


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
