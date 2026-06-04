"""Data-access layer: SQL lives here, nothing else does.

Functions take a sqlite3.Connection and return plain values/rows. No Telegram
imports — this layer is framework-agnostic and unit-testable against a temp DB.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass


def get_group_timezone(conn: sqlite3.Connection, chat_id: int) -> str | None:
    """Return the group's IANA timezone, or None if never set.

    Doubles as the first-/match gate: a None here means match creation is blocked.
    """
    row = conn.execute(
        "SELECT timezone FROM groups WHERE telegram_chat_id = ?", (chat_id,)
    ).fetchone()
    return row["timezone"] if row and row["timezone"] else None


def set_group_timezone(
    conn: sqlite3.Connection, chat_id: int, tzname: str, created_at_iso: str
) -> None:
    """Insert the group with this timezone, or update it if the group exists.

    created_at is only written on first insert; an UPSERT update leaves it alone.
    """
    conn.execute(
        """
        INSERT INTO groups (telegram_chat_id, timezone, created_at)
        VALUES (?, ?, ?)
        ON CONFLICT(telegram_chat_id) DO UPDATE SET timezone = excluded.timezone
        """,
        (chat_id, tzname, created_at_iso),
    )
    conn.commit()


@dataclass(frozen=True)
class NewMatch:
    """Everything needed to create a match (keeps create_match call sites tidy)."""

    group_chat_id: int
    organizer_user_id: int
    organizer_username: str | None
    datetime_utc: str
    venue: str | None
    court_fee: float
    headcount: int
    per_head: float
    deadline_utc: str
    created_at: str


def create_match(conn: sqlite3.Connection, m: NewMatch) -> int:
    """Insert a match and seat the organizer as a confirmed slot #1. Returns id."""
    cur = conn.execute(
        """
        INSERT INTO matches (group_chat_id, organizer_user_id, datetime_utc, venue,
                             court_fee, headcount, per_head, deadline_utc, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open', ?)
        """,
        (m.group_chat_id, m.organizer_user_id, m.datetime_utc, m.venue, m.court_fee,
         m.headcount, m.per_head, m.deadline_utc, m.created_at),
    )
    match_id = cur.lastrowid
    # Organizer occupies slot #1 and is self-funded (counts as paid from the start).
    conn.execute(
        """
        INSERT INTO participants (match_id, user_id, username, role,
                                  paid_claimed, paid_confirmed, joined_at)
        VALUES (?, ?, ?, 'organizer', 1, 1, ?)
        """,
        (match_id, m.organizer_user_id, m.organizer_username, m.created_at),
    )
    conn.commit()
    return match_id


def get_match(
    conn: sqlite3.Connection, match_id: int, group_chat_id: int | None = None
) -> sqlite3.Row | None:
    """Fetch a match by id, optionally scoped to a group (per-group isolation)."""
    if group_chat_id is None:
        row = conn.execute("SELECT * FROM matches WHERE id = ?", (match_id,)).fetchone()
    else:
        row = conn.execute(
            "SELECT * FROM matches WHERE id = ? AND group_chat_id = ?",
            (match_id, group_chat_id),
        ).fetchone()
    return row


def get_participants(conn: sqlite3.Connection, match_id: int) -> list[sqlite3.Row]:
    """All participants for a match, organizer first, then by join time."""
    return conn.execute(
        """
        SELECT * FROM participants WHERE match_id = ?
        ORDER BY (role = 'organizer') DESC, (role = 'waitlist') ASC, joined_at ASC
        """,
        (match_id,),
    ).fetchall()


def list_open_matches(conn: sqlite3.Connection, group_chat_id: int) -> list[sqlite3.Row]:
    """Open matches in a group, soonest first."""
    return conn.execute(
        "SELECT * FROM matches WHERE group_chat_id = ? AND status = 'open' "
        "ORDER BY datetime_utc ASC",
        (group_chat_id,),
    ).fetchall()


def count_confirmed(conn: sqlite3.Connection, match_id: int) -> int:
    """How many participants the organizer has confirmed as paid (incl. organizer)."""
    return conn.execute(
        "SELECT COUNT(*) FROM participants WHERE match_id = ? AND paid_confirmed = 1",
        (match_id,),
    ).fetchone()[0]
