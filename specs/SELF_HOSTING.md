# Self-Hosting Guide — Tennis Match Organizer Bot

Run your own private copy of the bot for your group. This is the **non-custodial** setup: the bot only coordinates and tracks — it never holds or moves money, so you do **not** need Stripe or any payment processor to run it. Each organizer just shares their own payment link via `/setpayment`. (Escrow is a separate, advanced, opt-in setup and is **not** covered here.)

Roughly 20–30 minutes if you're comfortable with a terminal.

---

## What you'll end up with

Your own Telegram bot (its own name and @username) running on your own hosting, added to your group, where any member can organize and split tennis matches by command.

## Prerequisites

- A Telegram account.
- A **GitHub account** (to get the code) and `git` installed.
- **Node.js 20+** installed (for the recommended TypeScript build).
- A free **Postgres** database — [Neon](https://neon.tech) has a free tier.
- A hosting account for the webhook. Recommended free-at-idle option: **Cloudflare Workers**, **Railway**, or **Render**. (A small VPS works too — see the alternative in Step 5.)

---

## Step 1 — Create your bot with BotFather

1. In Telegram, open a chat with **@BotFather**.
2. Send `/newbot`, then follow the prompts to choose a display name and a **username** (must end in `bot`, e.g. `MyClubTennisBot`).
3. BotFather replies with an **API token** — copy it and keep it secret (treat it like a password).
4. Still in BotFather, send `/mybots` → pick your bot → **Bot Settings**, and configure:
   - **Group Privacy:** leave it **ON** (the default). The bot is designed to work this way and only reads commands, not your group's chatter.
   - **Allow Groups:** make sure the bot is allowed to be added to groups (default).
   - **Edit Commands** (or send `/setcommands`): paste the command list below so the "/" menu appears.
   - Optionally set a description (`/setdescription`), an about text (`/setabouttext`), and a profile picture.

**Command list to paste into `/setcommands`:**
```
match - Create a new match
matches - List active matches
join - Join a match by id
paid - Tell the bot you've paid
status - Show a match's details
leave - Drop your slot before lock
paymentinfo - Resend payment details
dispute - Flag a payment/refund problem
settimezone - Set the group's time zone
help - Show commands
```
(The organizer-only commands — confirm, proceed, cancel, etc. — work without being in this menu.)

---

## Step 2 — Get the code

```bash
git clone https://github.com/<owner>/<repo>.git
cd <repo>
npm install
```

---

## Step 3 — Create the database

1. Create a free Postgres database (e.g. a new Neon project).
2. Copy its connection string (looks like `postgresql://user:pass@host/db`).
3. Run the migrations to create the tables:
   ```bash
   npm run migrate
   ```

---

## Step 4 — Configure your secrets

Create a `.env` file in the project root (and set the same values in your host's dashboard for production). Never commit this file.

```
BOT_TOKEN=<the token from BotFather>
DATABASE_URL=<your Postgres connection string>
WEBHOOK_SECRET=<a long random string you make up>
PUBLIC_URL=<your deployed https URL, filled in after Step 5>
```

The `WEBHOOK_SECRET` is a shared password between Telegram and your bot so nobody else can send it fake updates.

---

## Step 5 — Deploy (pick one)

**Option A — Serverless (recommended, ~free at idle).**
Deploy to Cloudflare Workers, Railway, or Render. Connect the repo, set the four environment variables from Step 4, and deploy. The platform gives you a public **HTTPS URL** — put it in `PUBLIC_URL`. With no usage, this costs essentially nothing; you only pay if it gets busy.

**Option B — VPS (always-on, flat ~$5–10/month).**
Run the bot as a long-lived process (e.g. with `pm2` or a `systemd` service) behind a reverse proxy (Caddy or nginx) that terminates HTTPS with a real certificate (Let's Encrypt). You'll need a domain pointed at the server. Use this if you expect steady traffic.

Either way, Telegram requires a valid public HTTPS endpoint — serverless gives you one automatically; a VPS needs the domain + certificate.

---

## Step 6 — Tell Telegram where to send updates

Register your webhook once (replace the placeholders):

```bash
curl "https://api.telegram.org/bot<BOT_TOKEN>/setWebhook?url=<PUBLIC_URL>/webhook&secret_token=<WEBHOOK_SECRET>"
```

You should get `{"ok":true,...}`. To check later, visit `https://api.telegram.org/bot<BOT_TOKEN>/getWebhookInfo`.

---

## Step 7 — Add the bot to your group and do first-run setup

1. Open your Telegram group → add member → search your bot's **@username** → add it. Keep it a **normal member** (no admin needed). *Optional:* grant it admin only if you want it to auto-notice when a paid player leaves the group.
2. The bot posts a short welcome. Set the group's time zone first: `/settimezone` (the first `/match` is blocked until this is done).
3. Each organizer sets their payment link once, in a **direct message** to the bot: `/setpayment` (e.g. a Revolut.me or PayPal.me link).
4. Create a match: `/match`, then others `/join <id>`, pay the organizer directly, and `/paid <id>`; the organizer confirms with `/confirm <id> @player`.

---

## Step 8 — Verify it works

- `/help` lists the commands.
- `/settimezone` saves your zone; `/status <id>` shows a match.
- Create a test match and join from a second Telegram account to see the two-sided confirmation and `/status` progress.

---

## Maintenance & security

- **Keep `BOT_TOKEN` and `WEBHOOK_SECRET` secret.** If a token leaks, regenerate it in BotFather (`/revoke`) and update your config.
- **Updating:** `git pull`, redeploy, and run `npm run migrate` again if there are new migrations.
- **Backups:** your Postgres provider's snapshots cover match/roster data; the bot stores no message content.
- **Costs:** on serverless, idle ≈ $0; you only pay as usage grows. A VPS bills a flat monthly fee regardless of use.

## Troubleshooting

- **Bot doesn't respond in the group:** this is normal for non-command messages — it only answers slash commands. If it ignores commands too, check that the webhook is set (`getWebhookInfo`), that `PUBLIC_URL` is correct and reachable over HTTPS, and that you registered the commands in Step 1.
- **`/match` says set a time zone first:** run `/settimezone` — it's required once per group.
- **A command works for some members but not others:** organizer-only commands (confirm, proceed, cancel, etc.) only work for the person who created that match.

---

*This guide covers the standard non-custodial bot. Holding/guaranteeing funds (escrow) is a separate, advanced configuration that turns you into a payment operator with extra setup and obligations — it is intentionally out of scope here.*
