"""Group-setup commands. Phase 4: /settimezone (+ the gate it enables)."""

from __future__ import annotations

from contextlib import closing

from telegram import Update
from telegram.ext import ContextTypes

from .. import db, repo
from ..timeutil import format_in_zone, is_valid_timezone, now_utc

_USAGE = (
    "Usage: `/settimezone <zone>`\n"
    "Example: `/settimezone Europe/London`\n"
    "Find your zone name (the IANA form, like `America/New_York`) here:\n"
    "https://en.wikipedia.org/wiki/List_of_tz_database_time_zones"
)


async def settimezone_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Set or change the group's time zone. Anyone may run it (PRD §4)."""
    msg = update.effective_message
    chat = update.effective_chat
    if msg is None or chat is None:
        return

    args = context.args or []
    if not args:
        await msg.reply_text(_USAGE, parse_mode="Markdown")
        return

    tzname = args[0]
    if not is_valid_timezone(tzname):
        await msg.reply_text(
            f"`{tzname}` isn't a valid time zone. Use an IANA name like "
            "`Europe/London` or `America/New_York`.",
            parse_mode="Markdown",
        )
        return

    config = context.bot_data["config"]
    with closing(db.connect(config.db_path)) as conn:
        repo.set_group_timezone(conn, chat.id, tzname, now_utc().isoformat())

    await msg.reply_text(
        f"✅ Time zone set to *{tzname}*.\n"
        f"It's currently {format_in_zone(now_utc(), tzname)} here.\n\n"
        "You can now create a match with /match.",
        parse_mode="Markdown",
    )
