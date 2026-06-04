"""Configuration loading.

The bot token is a secret: it comes from the environment, never from code
(see specs/PRD.md §9 and the Module 3 secrets lesson). Locally we read a
gitignored `.env`; in production the same variables are set by systemd's
EnvironmentFile or the host's secret store.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# Repo root = two levels up from this file (tennis_bot/config.py -> repo/).
REPO_ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path | None = None) -> None:
    """Minimal .env loader — no dependency.

    Reads `KEY=value` lines from `.env` and sets them in os.environ *only if
    not already set* (real environment variables always win, which is how
    production overrides the dev file). Lines that are blank or start with `#`
    are ignored. Intentionally tiny: we don't need python-dotenv's full feature
    set, and writing it ourselves shows exactly what "loading .env" means.
    """
    env_path = path or (REPO_ROOT / ".env")
    if not env_path.exists():
        return
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


@dataclass(frozen=True)
class Config:
    """Everything the bot needs to run, resolved once at startup."""

    bot_token: str
    db_path: Path


def load_config() -> Config:
    """Build the Config from the environment, failing loudly on a missing token."""
    load_dotenv()

    token = os.environ.get("BOT_TOKEN")
    if not token:
        raise RuntimeError(
            "BOT_TOKEN is not set. Create a token with @BotFather, then either "
            "add `BOT_TOKEN=...` to a local .env file (gitignored) or export it "
            "in the environment. See specs/SELF_HOSTING.md Step 1."
        )

    db_path = Path(os.environ.get("DB_PATH", REPO_ROOT / "tennis_bot.db"))
    return Config(bot_token=token, db_path=db_path)
