"""Application assembly and entrypoint.

Builds the Telegram Application, registers handlers, ensures the database
exists, and runs via long-polling (no public URL needed — we switch to
webhooks at deploy time, per specs/SELF_HOSTING.md Step 5/6).
"""

from __future__ import annotations

import logging

from telegram import BotCommand, Update
from telegram.ext import (
    Application,
    ChatMemberHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from . import __version__, db
from .config import Config, load_config
from .handlers.common import (
    IMPLEMENTED_COMMANDS,
    help_command,
    unknown_command,
)
from .handlers.match import match_command, matches_command, status_command
from .handlers.membership import on_my_chat_member
from .handlers.setup import settimezone_command

logger = logging.getLogger(__name__)


async def _post_init(application: Application) -> None:
    """Register the visible '/' command menu with Telegram on startup."""
    await application.bot.set_my_commands(
        [BotCommand(name, desc) for name, desc in IMPLEMENTED_COMMANDS]
    )


def build_application(config: Config) -> Application:
    """Construct the Application and register all handlers.

    Kept separate from run() so tests can build it without starting polling.
    """
    application = (
        Application.builder().token(config.bot_token).post_init(_post_init).build()
    )
    application.bot_data["config"] = config

    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("settimezone", settimezone_command))
    application.add_handler(CommandHandler("match", match_command))
    application.add_handler(CommandHandler("matches", matches_command))
    application.add_handler(CommandHandler("status", status_command))
    application.add_handler(
        ChatMemberHandler(on_my_chat_member, ChatMemberHandler.MY_CHAT_MEMBER)
    )
    # MUST be registered last: catches any other command so none fail silently.
    application.add_handler(MessageHandler(filters.COMMAND, unknown_command))
    return application


def configure_logging() -> None:
    """Configure logging — and crucially keep the bot token OUT of the logs.

    httpx logs each request URL at INFO level, and the Telegram Bot API embeds
    the token directly in the URL (…/bot<TOKEN>/getUpdates). Left at INFO, the
    token is written to the journal on every poll. We pin httpx to WARNING so
    that can never happen. (This is a real leak we hit on first deploy.)
    """
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)


def run() -> None:
    """Production entrypoint: load config, prepare the DB, and poll."""
    configure_logging()
    logger.info("tennis-bot %s starting", __version__)
    config = load_config()

    conn = db.connect(config.db_path)
    db.init_db(conn)
    conn.close()
    logger.info("Database ready at %s", config.db_path)

    application = build_application(config)
    logger.info("Starting bot (long-polling)…")
    # allowed_updates must include my_chat_member so we hear about being added.
    application.run_polling(allowed_updates=Update.ALL_TYPES)
