"""The one-time welcome when the bot is added to a group (PRD §10).

Telegram delivers a `my_chat_member` update whenever the bot's own membership
in a chat changes. We greet exactly once, on the transition from "not a member"
to "a member" of a group/supergroup.
"""

from __future__ import annotations

from telegram import Update
from telegram.constants import ChatMemberStatus, ChatType
from telegram.ext import ContextTypes

# The states that mean "currently in the chat". LEFT and BANNED mean not in.
_PRESENT = {
    ChatMemberStatus.MEMBER,
    ChatMemberStatus.ADMINISTRATOR,
    ChatMemberStatus.OWNER,
    ChatMemberStatus.RESTRICTED,
}

WELCOME_TEXT = (
    "\U0001f3be *Tennis Match Organizer* here!\n\n"
    "I help your group organize matches: pick a time, split the court fee, and "
    "track who's paid — I never touch the money myself.\n\n"
    "*First step:* set the group's time zone with /settimezone (required before "
    "the first match).\n"
    "Then run /help to see everything I can do."
)


def is_newly_added(old_status: str, new_status: str) -> bool:
    """True iff the bot just went from outside the chat to inside it.

    Pure function so the tricky transition logic is unit-testable.
    """
    return old_status not in _PRESENT and new_status in _PRESENT


async def on_my_chat_member(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send the welcome once, when added to a group."""
    change = update.my_chat_member
    chat = update.effective_chat
    if change is None or chat is None:
        return
    if chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
        return
    if is_newly_added(change.old_chat_member.status, change.new_chat_member.status):
        await context.bot.send_message(
            chat_id=chat.id, text=WELCOME_TEXT, parse_mode="Markdown"
        )
