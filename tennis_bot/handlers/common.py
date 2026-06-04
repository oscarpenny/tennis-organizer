"""Common commands available to everyone. Starts with /help."""

from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

# The "everyone" command surface (PRD §6). Organizer-only commands are
# deliberately omitted from /help and the BotFather menu (spec/SELF_HOSTING.md):
# they still work, they're just not advertised.
EVERYONE_COMMANDS: list[tuple[str, str]] = [
    ("match", "Create a new match"),
    ("matches", "List active matches"),
    ("join", "Join a match by id"),
    ("paid", "Tell the bot you've paid"),
    ("status", "Show a match's details"),
    ("leave", "Drop your slot before lock"),
    ("paymentinfo", "Resend payment details"),
    ("dispute", "Flag a payment/refund problem"),
    ("settimezone", "Set the group's time zone"),
    ("help", "Show commands"),
]


def build_help_text() -> str:
    """Render the /help message. Pure function — unit-testable without Telegram."""
    lines = ["\U0001f3be *Tennis Match Organizer*", "", "Commands anyone can use:"]
    lines += [f"/{name} — {desc}" for name, desc in EVERYONE_COMMANDS]
    lines += [
        "",
        "_Organizer-only commands (confirm, proceed, cancel, booked, refunded, "
        "edit) work for whoever created a given match._",
    ]
    return "\n".join(lines)


HELP_TEXT = build_help_text()


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Reply with the command list. Matches both /help and /help@BotName."""
    if update.effective_message:
        await update.effective_message.reply_text(HELP_TEXT, parse_mode="Markdown")
