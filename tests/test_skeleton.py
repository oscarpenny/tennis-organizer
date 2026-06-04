from pathlib import Path

import logging

from telegram.constants import ChatMemberStatus
from telegram.ext import ChatMemberHandler, CommandHandler

from tennis_bot.app import build_application, configure_logging
from tennis_bot.config import Config
from tennis_bot.handlers.common import IMPLEMENTED_COMMANDS, build_help_text
from tennis_bot.handlers.membership import is_newly_added


def test_help_lists_implemented_commands():
    text = build_help_text()
    for name, _desc in IMPLEMENTED_COMMANDS:
        assert f"/{name}" in text


def test_newly_added_detects_join():
    # left/banned -> member  == just added
    assert is_newly_added(ChatMemberStatus.LEFT, ChatMemberStatus.MEMBER)
    assert is_newly_added(ChatMemberStatus.BANNED, ChatMemberStatus.ADMINISTRATOR)


def test_newly_added_ignores_non_joins():
    # already a member, now promoted -> not a new add
    assert not is_newly_added(ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR)
    # being removed -> not a new add
    assert not is_newly_added(ChatMemberStatus.MEMBER, ChatMemberStatus.LEFT)


def test_logging_keeps_token_out_of_logs():
    # Regression test for the first-deploy token leak: httpx must be pinned to
    # WARNING so it never logs the token-bearing request URL.
    configure_logging()
    assert logging.getLogger("httpx").level >= logging.WARNING


def test_application_registers_handlers():
    config = Config(bot_token="123:dummy-token-for-build-only", db_path=Path("x.db"))
    app = build_application(config)
    handlers = app.handlers[0]  # group 0
    assert any(isinstance(h, CommandHandler) for h in handlers)
    assert any(isinstance(h, ChatMemberHandler) for h in handlers)
