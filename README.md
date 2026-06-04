# 🎾 Tennis Match Organizer — Telegram Bot

[![CI](https://github.com/oscarpenny/tennis-organizer/actions/workflows/ci.yml/badge.svg)](https://github.com/oscarpenny/tennis-organizer/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-blue)
![Status](https://img.shields.io/badge/status-WIP-orange)
![Tests](https://img.shields.io/badge/tests-25%20passing-brightgreen)

A non-custodial Telegram group bot for organizing tennis matches — pick a time, split
the court fee, and track who's paid. The bot **never touches money**: it coordinates
and keeps an honest, group-visible record while players pay the organizer directly.

> ### ⚠️ Work in progress — not production-ready
> This is an active **learning project** built to practice shipping a small app *well*:
> CI/CD, evals, and real deployment. The **core flow works and is unit-tested + CI-gated**,
> but it is **not feature-complete and has not been integration- or end-to-end-tested** in
> live multi-user groups. The payment lifecycle (`/join`, `/paid`, `/confirm`, reminders,
> refunds) is **not built yet** — see [Roadmap](#roadmap). Don't rely on it for real money.

---

## What works today

| Area | Status |
| --- | --- |
| `/help`, group welcome on add | ✅ implemented |
| `/settimezone` — per-group timezone (UTC stored, local displayed) | ✅ implemented |
| `/match` — create a match from free text, locked per-head split | ✅ implemented |
| `/status <id>`, `/matches` — progress bar, roster, money-toward-fee | ✅ implemented |
| Honest `/` command menu + graceful "not available yet" fallback | ✅ implemented |
| `/join` · `/paid` · `/confirm` · two-sided payment confirmation | 🚧 planned |
| Reminders · deadline auto-resolution · refunds · disputes | 🚧 planned |
| Webhooks · horizontal scale · opt-in escrow | 🔭 future |

The product is fully specified in [`specs/`](specs/) (PRD + functional spec); only a
slice is built so far.

---

## Why this repo is interesting (engineering highlights)

Even as a WIP, the **engineering around the code** is the point:

- **CI gates on every push & PR** — `ruff` (lint) + `pytest` (25 tests) + a custom **eval
  gate**. Nothing red reaches `main`.
- **Evals, not vibes** — the free-text parser is scored against a [labeled dataset](evals/dataset.json)
  for per-field accuracy; CI fails if accuracy regresses below threshold. This turned a
  fuzzy parser from "seems fine" into a measured, defended number (and the eval *caught a
  real bug* during development).
- **Automated, green-gated continuous deployment** — merging to `main` auto-deploys to a
  VPS within ~2 min via a systemd timer that **only ships CI-green commits** (pull-based,
  so no SSH key is ever handed to CI).
- **Runs as a hardened service** — `systemd` with restart-on-crash, boot-persistence,
  env-file secrets, and `NoNewPrivileges`/`ProtectSystem` sandboxing.
- **Secrets discipline + incident response** — secrets live only in the environment;
  when an early deploy leaked the token into logs, it was rotated, the root cause fixed,
  and a **regression test** added so CI prevents a recurrence.
- **Right-sized infrastructure** — deliberately `systemd` on one VPS, **not** Kubernetes.
  See [Design decisions](#design-decisions).

---

## Architecture

```
Telegram  ──long-polling──▶  bot process (python-telegram-bot)
                                 │
                                 ▼
                           SQLite (state)        repository pattern: SQL isolated in repo.py
                                                 handlers stay free of SQL; pure logic is unit-tested

Dev → PR → CI (lint · test · eval) → merge main ──▶  systemd timer (every 2 min)
                                                       └─ deploys only CI-green commits
                                                          → git pull · restart · healthcheck
                                                       VPS: systemd service (self-healing, on-boot)
```

**Stack:** Python 3.12 · [`python-telegram-bot`](https://python-telegram-bot.org) · stdlib
`sqlite3` · GitHub Actions · `systemd`. Versions are pinned to match production
(`ubuntu-24.04`, `python-telegram-bot==22.7`).

### Repository layout

```
tennis_bot/          # the bot package
  app.py             #   Application assembly, handler registration, entrypoint
  config.py          #   env/secret loading (fails loudly if BOT_TOKEN missing)
  db.py              #   SQLite schema + connection (FK enforcement, versioned)
  repo.py            #   data-access layer (repository pattern — all SQL lives here)
  parser.py          #   free-text match parser (the eval target)
  timeutil.py        #   timezone + datetime helpers (store UTC, display local)
  handlers/          #   command handlers (common, setup, match, membership)
evals/               # labeled dataset + accuracy scorer (a CI gate)
deploy/              # systemd units + pull-based deploy script
specs/               # PRD, functional spec, self-hosting guide
tests/               # 25 unit tests
.github/workflows/   # CI pipeline
```

---

## Run it locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt

# create a bot token with @BotFather, then:
cp .env.example .env        # add BOT_TOKEN=... (gitignored, never committed)
python -m tennis_bot        # starts long-polling
```

### Tests, lint, evals (what CI runs)

```bash
pytest                       # 25 unit tests
ruff check .                 # lint
python -m evals.run_eval     # parser accuracy report
python -m evals.run_eval --check   # the CI gate (non-zero exit if below threshold)
```

---

## Deployment

Deployed to a single VPS as a `systemd` service, with **automated pull-based CD**: a
timer checks `main` every 2 minutes and deploys the latest **CI-green** commit
(fast-forward → restart → healthcheck). Units and the deploy script are in
[`deploy/`](deploy/). End-user self-hosting instructions: [`specs/SELF_HOSTING.md`](specs/SELF_HOSTING.md).

### Design decisions

- **`systemd`, not Kubernetes.** One long-polling process on one machine needs
  supervision (restart, boot, secrets) — exactly what `systemd` gives in ~25 lines.
  Telegram delivers long-poll updates to a *single* consumer, so the bot **can't be
  horizontally scaled as-is** — k8s would orchestrate nothing. Scaling would first
  require webhooks + a shared Postgres + a load balancer; *then* an orchestrator earns
  its complexity. Reaching for it now would be cost without benefit.
- **Pull-based CD over push-based.** The server reaches out to GitHub; CI is never handed
  an SSH key into production. The trade-off (CD doesn't trigger directly off CI) is
  handled by gating deploys on commit CI status.
- **Pinned dependencies & runner** so CI tests the *exact* environment production runs.

---

## Roadmap

- **Payment lifecycle:** `/join` → `/paid` → `/confirm` (two-sided confirmation),
  `/setpayment`, waitlist.
- **Resolution:** deadline auto-resolution, `/proceed` / `/cover` / `/cancel`, booking proof.
- **Reliability:** scheduled reminders, drops/refunds/disputes, rate-limit & idempotency
  hardening, **integration & end-to-end tests**.
- **Scale (if ever needed):** webhook transport, Postgres, multiple replicas.
- **Phase 2 (designed, not built):** opt-in escrow via Stripe Connect (self-host only).

---

## License

Not yet licensed (all rights reserved by default) — a license will be added before any
public release. Built as a personal learning project.
