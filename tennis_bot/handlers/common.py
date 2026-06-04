"""Common commands: /help, the BotFather menu, and the unknown-command fallback."""

from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

# Commands that actually work today → these populate the "/" menu (set on startup).
IMPLEMENTED_COMMANDS: list[tuple[str, str]] = [
    ("match", "Create a new match"),
    ("matches", "List open matches"),
    ("status", "Show a match's details"),
    ("settimezone", "Set the group's time zone"),
    ("help", "Show commands"),
]

# Spec'd but not built yet (Phases 6+). Listed in /help, but they get the
# "not available yet" fallback rather than silent failure.
COMING_SOON: list[str] = ["join", "paid", "leave", "paymentinfo", "dispute"]


def build_help_text() -> str:
    lines = ["\U0001f3be *Tennis Match Organizer*", "", "*Available now:*"]
    lines += [f"/{name} — {desc}" for name, desc in IMPLEMENTED_COMMANDS]
    lines += ["", "*Coming soon:* " + " ".join(f"/{c}" for c in COMING_SOON)]
    lines += [
        "",
        "_Organizer-only commands (confirm, proceed, cancel, …) will gate to "
        "whoever created a match._",
    ]
    return "\n".join(lines)


HELP_TEXT = build_help_text()


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Reply with the command list. Matches both /help and /help@BotName."""
    if update.effective_message:
        await update.effective_message.reply_text(HELP_TEXT, parse_mode="Markdown")


async def unknown_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Catch any command without its own handler, so it never fails silently.

    Ignores commands explicitly addressed to a *different* bot (e.g. /foo@OtherBot),
    which Telegram still delivers to us in groups.
    """
    msg = update.effective_message
    if msg is None or not msg.text:
        return
    token = msg.text.split()[0]
    if "@" in token:
        target = token.split("@", 1)[1].lower()
        if target != (context.bot.username or "").lower():
            return
    await msg.reply_text(
        "That command isn't available yet. Send /help to see what I can do."
    )
