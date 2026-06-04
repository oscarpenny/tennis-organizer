"""Application assembly and entrypoint.

Builds the Telegram Application, registers handlers, ensures the database
exists, and runs via long-polling (no public URL needed — we switch to
webhooks at deploy time, per specs/SELF_HOSTING.md Step 5/6).
"""

from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import Application, ChatMemberHandler, CommandHandler

from . import db
from .config import Config, load_config
from .handlers.common import help_command
from .handlers.membership import on_my_chat_member
from .handlers.setup import settimezone_command

logger = logging.getLogger(__name__)


def build_application(config: Config) -> Application:
    """Construct the Application and register all handlers.

    Kept separate from run() so tests can build it without starting polling.
    """
    application = Application.builder().token(config.bot_token).build()
    application.bot_data["config"] = config

    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("settimezone", settimezone_command))
    application.add_handler(
        ChatMemberHandler(on_my_chat_member, ChatMemberHandler.MY_CHAT_MEMBER)
    )
    return application


def run() -> None:
    """Production entrypoint: load config, prepare the DB, and poll."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    config = load_config()

    conn = db.connect(config.db_path)
    db.init_db(conn)
    conn.close()
    logger.info("Database ready at %s", config.db_path)

    application = build_application(config)
    logger.info("Starting bot (long-polling)…")
    # allowed_updates must include my_chat_member so we hear about being added.
    application.run_polling(allowed_updates=Update.ALL_TYPES)
