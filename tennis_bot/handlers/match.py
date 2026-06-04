"""Match commands: /match (create), /status, /matches (list).

Display/validation logic is kept in pure functions (build_*/missing_*) so it can
be unit-tested without Telegram or a database.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime

from telegram import Update
from telegram.ext import ContextTypes

from .. import db, repo
from ..parser import parse_match_request
from ..timeutil import (
    format_in_zone,
    now_utc,
    parse_time_to_hm,
    resolve_next_datetime,
)

REQUIRED_FIELDS = ("day", "time", "court_fee", "headcount")
_FIELD_LABEL = {"day": "day", "time": "time", "court_fee": "court fee", "headcount": "headcount"}

_EXAMPLE = "Try: `/match Sat 9am Tempelhof £45 for 4`"


def missing_match_fields(parsed: dict) -> list[str]:
    """Names of required fields the parser couldn't extract (for the clarify-back)."""
    missing = [f for f in REQUIRED_FIELDS if parsed.get(f) is None]
    # A time we can't convert to hh:mm is as good as missing.
    if "time" not in missing and parse_time_to_hm(parsed["time"]) is None:
        missing.append("time")
    return missing


def compute_per_head(court_fee: float, headcount: int) -> float:
    """Exact per-head split, locked at creation (PRD Approach C)."""
    return court_fee / headcount


def _participant_marker(p: sqlite3.Row) -> str:
    if p["refund_owed"] and not p["refunded"]:
        return "↩"
    if p["role"] == "waitlist":
        return "🕓"
    if p["paid_confirmed"]:
        return "✅"
    if p["paid_claimed"]:
        return "🟡"
    return "⏳"


def _name(p: sqlite3.Row) -> str:
    return f"@{p['username']}" if p["username"] else f"user {p['user_id']}"


def build_status_text(match: sqlite3.Row, participants: list[sqlite3.Row], tzname: str) -> str:
    confirmed = sum(1 for p in participants if p["paid_confirmed"])
    headcount = match["headcount"]
    per_head = match["per_head"]
    bar = "▰" * confirmed + "▱" * max(0, headcount - confirmed)
    money = per_head * confirmed
    dt = datetime.fromisoformat(match["datetime_utc"])

    lines = [
        f"🎾 *Match #{match['id']}* — {match['status']}",
        f"📅 {format_in_zone(dt, tzname)}",
        f"📍 {match['venue'] or 'TBD'}",
        f"{bar} {confirmed} of {headcount} paid · {money:.2f} of {match['court_fee']:.2f}",
        f"💷 {per_head:.2f} per head",
        "",
        "Roster:",
    ]
    for p in participants:
        role = "" if p["role"] == "player" else f" ({p['role']})"
        lines.append(f"  {_participant_marker(p)} {_name(p)}{role}")
    if match["booking_ref"]:
        lines.append(f"\n🎟 Booked: {match['booking_ref']}")
    return "\n".join(lines)


def build_matches_list(matches: list[sqlite3.Row], confirmed: dict[int, int], tzname: str) -> str:
    if not matches:
        return "No open matches. Create one with /match."
    lines = ["🎾 *Open matches:*"]
    for m in matches:
        dt = datetime.fromisoformat(m["datetime_utc"])
        when = format_in_zone(dt, tzname).split(",")[0]  # short "Sat 07 Jun"
        lines.append(
            f"  *#{m['id']}* · {when} · {m['venue'] or 'TBD'} · "
            f"{confirmed.get(m['id'], 0)}/{m['headcount']} paid  → /status {m['id']}"
        )
    return "\n".join(lines)


async def match_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg, chat, user = update.effective_message, update.effective_chat, update.effective_user
    if msg is None or chat is None or user is None:
        return

    config = context.bot_data["config"]
    with closing(db.connect(config.db_path)) as conn:
        tzname = repo.get_group_timezone(conn, chat.id)
        if tzname is None:
            await msg.reply_text(
                "Set the group's time zone first: `/settimezone Europe/London`.",
                parse_mode="Markdown",
            )
            return

        text = " ".join(context.args or [])
        if not text:
            await msg.reply_text(f"Tell me about the match.\n{_EXAMPLE}", parse_mode="Markdown")
            return

        parsed = parse_match_request(text)
        missing = missing_match_fields(parsed)
        if missing:
            have = [f"{_FIELD_LABEL[f]}" for f in REQUIRED_FIELDS if f not in missing]
            await msg.reply_text(
                f"I couldn't read the {', '.join(_FIELD_LABEL[f] for f in missing)}.\n"
                + (f"I did get: {', '.join(have)}.\n" if have else "")
                + _EXAMPLE,
                parse_mode="Markdown",
            )
            return

        if parsed["headcount"] < 2:
            await msg.reply_text("Headcount must be at least 2 (you + one other).")
            return

        hour, minute = parse_time_to_hm(parsed["time"])  # validated by missing_match_fields
        dt_utc = resolve_next_datetime(parsed["day"], hour, minute, tzname)
        per_head = compute_per_head(parsed["court_fee"], parsed["headcount"])
        now_iso = now_utc().isoformat()

        match_id = repo.create_match(
            conn,
            repo.NewMatch(
                group_chat_id=chat.id,
                organizer_user_id=user.id,
                organizer_username=user.username,
                datetime_utc=dt_utc.isoformat(),
                venue=parsed["location"],
                court_fee=float(parsed["court_fee"]),
                headcount=int(parsed["headcount"]),
                per_head=per_head,
                deadline_utc=dt_utc.isoformat(),  # default deadline = match time
                created_at=now_iso,
            ),
        )
        match = repo.get_match(conn, match_id)
        participants = repo.get_participants(conn, match_id)
        await msg.reply_text(
            f"✅ Created!\n\n{build_status_text(match, participants, tzname)}\n\n"
            f"Others can check it with /status {match_id}.",
            parse_mode="Markdown",
        )


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg, chat = update.effective_message, update.effective_chat
    if msg is None or chat is None:
        return
    args = context.args or []
    if not args or not args[0].lstrip("#").isdigit():
        await msg.reply_text("Usage: `/status <id>` — e.g. `/status 1`.", parse_mode="Markdown")
        return
    match_id = int(args[0].lstrip("#"))

    config = context.bot_data["config"]
    with closing(db.connect(config.db_path)) as conn:
        tzname = repo.get_group_timezone(conn, chat.id) or "UTC"
        match = repo.get_match(conn, match_id, group_chat_id=chat.id)
        if match is None:
            await msg.reply_text(f"No match #{match_id} in this group.")
            return
        participants = repo.get_participants(conn, match_id)
        await msg.reply_text(
            build_status_text(match, participants, tzname), parse_mode="Markdown"
        )


async def matches_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg, chat = update.effective_message, update.effective_chat
    if msg is None or chat is None:
        return
    config = context.bot_data["config"]
    with closing(db.connect(config.db_path)) as conn:
        tzname = repo.get_group_timezone(conn, chat.id) or "UTC"
        matches = repo.list_open_matches(conn, chat.id)
        confirmed = {m["id"]: repo.count_confirmed(conn, m["id"]) for m in matches}
        await msg.reply_text(
            build_matches_list(matches, confirmed, tzname), parse_mode="Markdown"
        )
