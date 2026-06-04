import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from tennis_bot import db, repo
from tennis_bot.timeutil import format_in_zone, is_valid_timezone


@pytest.fixture
def conn():
    tmp = Path(tempfile.mkdtemp()) / "t.db"
    c = db.connect(tmp)
    db.init_db(c)
    yield c
    c.close()


def test_valid_and_invalid_timezones():
    assert is_valid_timezone("Europe/London")
    assert is_valid_timezone("America/New_York")
    assert not is_valid_timezone("Mars/Phobos")
    assert not is_valid_timezone("not a zone")


def test_format_in_zone_has_label():
    # A fixed UTC instant, rendered in two zones, differs and carries the label.
    dt = datetime(2025, 6, 7, 8, 0, tzinfo=timezone.utc)  # 08:00 UTC
    london = format_in_zone(dt, "Europe/London")          # summer: UTC+1 -> 09:00
    tokyo = format_in_zone(dt, "Asia/Tokyo")              # UTC+9 -> 17:00
    assert "(Europe/London)" in london
    assert "09:00" in london
    assert "17:00" in tokyo


def test_timezone_gate_starts_unset(conn):
    # No row yet -> None -> the first-/match gate is closed.
    assert repo.get_group_timezone(conn, chat_id=-100) is None


def test_set_then_get_and_change(conn):
    repo.set_group_timezone(conn, -100, "Europe/London", "2025-01-01T00:00:00+00:00")
    assert repo.get_group_timezone(conn, -100) == "Europe/London"

    # Re-setting updates in place (UPSERT), doesn't create a second row.
    repo.set_group_timezone(conn, -100, "Asia/Tokyo", "2025-02-02T00:00:00+00:00")
    assert repo.get_group_timezone(conn, -100) == "Asia/Tokyo"
    count = conn.execute("SELECT COUNT(*) FROM groups").fetchone()[0]
    assert count == 1
