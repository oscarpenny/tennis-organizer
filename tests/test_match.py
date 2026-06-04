import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from tennis_bot import db, repo
from tennis_bot.handlers.match import (
    build_matches_list,
    build_status_text,
    compute_per_head,
    missing_match_fields,
)
from tennis_bot.parser import parse_match_request
from tennis_bot.timeutil import parse_time_to_hm, resolve_next_datetime


@pytest.fixture
def conn():
    tmp = Path(tempfile.mkdtemp()) / "t.db"
    c = db.connect(tmp)
    db.init_db(c)
    # a group must exist for the FK on matches.group_chat_id
    repo.set_group_timezone(c, -100, "Europe/London", "2025-01-01T00:00:00+00:00")
    yield c
    c.close()


# ---- timeutil ---------------------------------------------------------------

def test_parse_time_to_hm():
    assert parse_time_to_hm("9am") == (9, 0)
    assert parse_time_to_hm("12pm") == (12, 0)
    assert parse_time_to_hm("12am") == (0, 0)
    assert parse_time_to_hm("7pm") == (19, 0)
    assert parse_time_to_hm("18:00") == (18, 0)
    assert parse_time_to_hm("nonsense") is None


def test_resolve_next_datetime_is_future_and_correct_weekday():
    # A Wednesday 12:00 UTC; ask for "sat 9am" Europe/London (summer = UTC+1).
    now = datetime(2025, 6, 4, 12, 0, tzinfo=timezone.utc)  # Wed
    dt = resolve_next_datetime("sat", 9, 0, "Europe/London", now=now)
    assert dt > now
    assert dt.weekday() == 5  # still Saturday in UTC here
    assert dt == datetime(2025, 6, 7, 8, 0, tzinfo=timezone.utc)  # 09:00 BST = 08:00 UTC


def test_resolve_rolls_to_next_week_if_passed():
    now = datetime(2025, 6, 7, 10, 0, tzinfo=timezone.utc)  # Sat, after 9am
    dt = resolve_next_datetime("sat", 9, 0, "Europe/London", now=now)
    assert dt.date() == datetime(2025, 6, 14).date()  # next Saturday


# ---- validation / pricing ---------------------------------------------------

def test_missing_fields_flags_gaps():
    parsed = parse_match_request("Anyone for tennis Sunday 7pm?")  # no fee/headcount
    missing = missing_match_fields(parsed)
    assert "court_fee" in missing and "headcount" in missing
    assert "day" not in missing and "time" not in missing


def test_no_missing_fields_for_complete_request():
    parsed = parse_match_request("Sat 9am Tempelhof £45 for 4")
    assert missing_match_fields(parsed) == []


def test_per_head_exact():
    assert compute_per_head(45.0, 4) == 11.25


# ---- repo + display ---------------------------------------------------------

def _make_match(conn):
    return repo.create_match(
        conn,
        repo.NewMatch(
            group_chat_id=-100, organizer_user_id=1, organizer_username="sarah",
            datetime_utc="2025-06-07T08:00:00+00:00", venue="Tempelhof",
            court_fee=45.0, headcount=4, per_head=11.25,
            deadline_utc="2025-06-07T08:00:00+00:00", created_at="2025-06-04T00:00:00+00:00",
        ),
    )


def test_create_match_seats_organizer(conn):
    mid = _make_match(conn)
    match = repo.get_match(conn, mid)
    assert match["headcount"] == 4
    parts = repo.get_participants(conn, mid)
    assert len(parts) == 1
    assert parts[0]["role"] == "organizer"
    assert parts[0]["paid_confirmed"] == 1  # self-funded slot #1
    assert repo.count_confirmed(conn, mid) == 1


def test_status_text_shows_progress_and_roster(conn):
    mid = _make_match(conn)
    text = build_status_text(repo.get_match(conn, mid), repo.get_participants(conn, mid),
                             "Europe/London")
    assert f"#{mid}" in text
    assert "1 of 4 paid" in text
    assert "11.25 of 45.00" in text
    assert "@sarah" in text


def test_get_match_is_group_scoped(conn):
    mid = _make_match(conn)
    assert repo.get_match(conn, mid, group_chat_id=-100) is not None
    assert repo.get_match(conn, mid, group_chat_id=-999) is None  # other group can't see it


def test_matches_list_empty_and_populated(conn):
    assert "No open matches" in build_matches_list([], {}, "Europe/London")
    mid = _make_match(conn)
    text = build_matches_list(repo.list_open_matches(conn, -100),
                              {mid: 1}, "Europe/London")
    assert f"#{mid}" in text and "/status" in text
