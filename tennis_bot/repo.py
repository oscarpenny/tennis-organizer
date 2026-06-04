"""Data-access layer: SQL lives here, nothing else does.

Functions take a sqlite3.Connection and return plain values/rows. No Telegram
imports — this layer is framework-agnostic and unit-testable against a temp DB.
"""

from __future__ import annotations

import sqlite3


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
