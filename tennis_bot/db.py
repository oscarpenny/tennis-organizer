"""SQLite access: connection helpers and the schema.

Plain stdlib sqlite3 with hand-written SQL — no ORM. All state lives here so
the bot itself stays stateless per update (PRD §8), which is what lets it scale
horizontally later. The schema mirrors specs/PRD.md §7.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

# Bump this when the schema changes, and add an `if version < N` migration step
# in init_db(). SQLite stores it inside the database file (PRAGMA user_version).
SCHEMA_VERSION = 1

# IF NOT EXISTS makes init_db() safe to run on every startup.
SCHEMA = """
CREATE TABLE IF NOT EXISTS groups (
    telegram_chat_id INTEGER PRIMARY KEY,
    timezone         TEXT,
    created_at       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS payment_profiles (
    telegram_user_id INTEGER PRIMARY KEY,
    methods          TEXT NOT NULL,   -- JSON: [{"label": ..., "link": ...}]
    updated_at       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS matches (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    group_chat_id     INTEGER NOT NULL REFERENCES groups(telegram_chat_id),
    organizer_user_id INTEGER NOT NULL,
    datetime_utc      TEXT NOT NULL,
    venue             TEXT,
    court_fee         REAL NOT NULL,
    headcount         INTEGER NOT NULL,
    per_head          REAL NOT NULL,
    deadline_utc      TEXT,
    status            TEXT NOT NULL DEFAULT 'open',  -- open|locked|cancelled|expired
    booking_ref       TEXT,
    created_at        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS participants (
    match_id       INTEGER NOT NULL REFERENCES matches(id),
    user_id        INTEGER NOT NULL,
    username       TEXT,
    role           TEXT NOT NULL,               -- organizer|player|waitlist
    paid_claimed   INTEGER NOT NULL DEFAULT 0,  -- bool (0/1)
    paid_confirmed INTEGER NOT NULL DEFAULT 0,
    refund_owed    INTEGER NOT NULL DEFAULT 0,
    refunded       INTEGER NOT NULL DEFAULT 0,
    joined_at      TEXT NOT NULL,
    PRIMARY KEY (match_id, user_id)
);

CREATE TABLE IF NOT EXISTS reminders (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    match_id     INTEGER NOT NULL REFERENCES matches(id),
    fire_at_utc  TEXT NOT NULL,
    kind         TEXT NOT NULL,                 -- t_minus_1d|t_minus_2h
    sent         INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS disputes (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    match_id  INTEGER NOT NULL REFERENCES matches(id),
    user_id   INTEGER NOT NULL,
    opened_at TEXT NOT NULL,
    resolved  INTEGER NOT NULL DEFAULT 0
);
"""


def connect(db_path: Path) -> sqlite3.Connection:
    """Open a connection with the settings we want on every use."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row          # rows behave like dicts: row["status"]
    conn.execute("PRAGMA foreign_keys = ON")  # SQLite leaves FKs off by default
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Create tables if absent and stamp the schema version (idempotent)."""
    conn.executescript(SCHEMA)
    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    conn.commit()
