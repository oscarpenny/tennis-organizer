# PRD — Tennis Match Organizer Telegram Bot

> **For the agent (Claude Code):** This is the build brief. Work in phases (§11). Stop at every **⏸ CHECKPOINT — ASK THE USER** and wait for an answer before continuing. The full functional detail lives in the companion `tennis-match-bot-spec.md`, and end-user setup instructions in `SELF_HOSTING.md`; commit all three files to the repo as your first action (§12). Prefer small, reviewable commits with clear messages.

---

## 1. Summary

A Telegram **group** bot that lets any member organize a tennis match: pick a time, set the court fee and headcount, and let others join and pay their share. The bot is **non-custodial** (it never holds money), **conversational/command-driven** (no buttons, no deep links), and **reactive** (it only replies to slash commands, with two narrow proactive exceptions: scheduled reminders and a one-time welcome when added to a group). Trust is built through transparency (two-sided payment confirmation, booking proof, tracked refunds, organizer reputation), not through holding funds. Escrow is a deliberately separate, opt-in, self-host-only tier (Phase 2).

Target: a single canonical bot anyone can add to a Telegram group. Must be cheap to run at idle and safe to expose to strangers.

## 2. Product principles (do not violate)

- **Groups, not channels.** All flows assume a Telegram group/supergroup with conversing members.
- **Non-custodial by default.** Players pay the organizer directly via the organizer's own payment link. The bot stores state only; it never processes, holds, or moves money in v1.
- **Reactive.** The bot replies only to slash commands. The *only* proactive messages allowed: (a) the two scheduled match reminders, (b) a one-time welcome message when the bot is added to a group.
- **Privacy mode ON.** The bot must never depend on reading ordinary group chatter. It works entirely from commands.
- **No admin required.** Core function must work with the bot as a normal member. Admin rights are optional and only enable best-effort detection of members leaving (§ functional).
- **Per-match, per-group isolation.** "Organizer" is a per-match role (the creator). All state is scoped by group + match ID; never leak one group's or match's data into another.

## 3. Scope

**In scope (v1):** match lifecycle (create → join → pay → confirm → resolve), two-sided confirmation, reminders, deadline auto-resolution, drops/ref-tracking, editing rules, the trust/accountability layer, the full command surface, group time-zone setup, public-bot operational hardening, and repository setup with documentation.

**Out of scope (v1):** holding/processing money, Telegram Stars, any payment provider integration, channels, multi-language. 

**Phase 2 (optional, designed but not built in v1):** opt-in escrow, self-host-only, via Stripe Connect (§15).

## 4. Users & roles

- **Organizer** — per match, the creator. Sole collector and confirmer. Occupies slot #1 and is self-funded (does not pay themselves; funding target is the remaining `headcount − 1` slots).
- **Player** — any group member who joins a match and pays the organizer.
- **Group** — the container; multiple concurrent matches allowed.

## 5. Functional requirements

Authoritative detail is in `tennis-match-bot-spec.md` §§3–8, 13. Summary of behavior to implement:

- **Pricing (Approach C):** organizer enters total court fee + headcount; bot computes `per_head = fee / headcount`, exact, locked at creation. No "cap."
- **Join & pay (two-sided):** `/join` returns amount + organizer's payment link + a payment reference + an honest-terms note ("you are paying the organizer directly; the bot does not hold or guarantee funds"). Player asserts `/paid`; organizer confirms `/confirm`. Both signals shown separately; a player claim without organizer confirmation is publicly visible.
- **Roster & waitlist:** roster size = headcount; further joiners waitlisted.
- **Reminders:** post into the match thread at **T‑1 day** and **T‑2 hours before the deadline**; only while the match is open and unresolved; skip past-due windows.
- **Deadline auto-resolution:** at the deadline, new joins close; **fully funded → auto-proceed + lock**, **under target → auto-cancel** (organizer refunds manually). Organizer may resolve early via `/proceed`, `/cover`, `/cancel`.
- **Booking proof:** after proceed/auto-proceed, prompt organizer to record the booking via `/booked <id> <ref>`; show it in `/status`.
- **Drops & refunds:** `/leave` before lock (organizer refunds + `/unconfirm`; slot → waitlist). Tracked refunds: a persistent "refunds owed" list in `/status`, cleared only by `/refunded`; `/dispute` is the player's public flag. Bot never moves money.
- **Player leaves group (best-effort):** default manual; if the bot is a group admin, auto-drop from unlocked matches + reopen slot + flag refund-owed.
- **Editing (field-tiered):** money fields (fee, headcount) lock after first confirmed payment (cancel + recreate to change); time/venue editable, with the `/edit` reply as the in-thread notice + `/leave`; notes and deadline always editable (deadline edits reschedule reminders/auto-resolve).
- **Trust layer:** two-sided confirmation, booking proof, tracked refunds, organizer reputation (per-organizer history surfaced at creation and in `/status`), honest terms at join.
- **Time zone:** group-level, set once via `/settimezone`; first `/match` blocked until set; store UTC, display with zone label.

## 6. Command surface

Implement exactly these. Accept both `/cmd` and `/cmd@BotName` forms in groups. Gate organizer-only commands against the match creator's Telegram user ID.

Everyone: `/match`, `/matches`, `/join <id>`, `/paid <id>`, `/status <id>`, `/leave <id>`, `/paymentinfo <id>`, `/dispute <id>`, `/settimezone`, `/help`
Organizer-only: `/confirm <id> @player`, `/unconfirm <id> @player`, `/proceed <id>`, `/cover <id>`, `/cancel <id>`, `/booked <id> <ref>`, `/refunded <id> @player`, `/edit <id> <field>`
DM only: `/setpayment`

## 7. Data model (guidance — adapt as needed)

- **Group**: telegram_chat_id (PK), timezone, created_at.
- **PaymentProfile**: telegram_user_id (PK), methods [{label, link}], updated_at.
- **Match**: id (PK), group_chat_id (FK), organizer_user_id, datetime_utc, venue, court_fee, headcount, per_head, deadline_utc, status (open|locked|cancelled|expired), booking_ref, created_at.
- **Participant**: match_id (FK), user_id, role (organizer|player|waitlist), paid_claimed (bool), paid_confirmed (bool), refund_owed (bool), refunded (bool), joined_at. (organizer row is paid_confirmed=true by default.)
- **Reminder**: match_id (FK), fire_at_utc, kind (t_minus_1d|t_minus_2h), sent (bool).
- **Dispute**: match_id (FK), user_id, opened_at, resolved (bool).
- **OrganizerStats**: derived/materialized — matches_run, completed, cancelled, outstanding_refunds, outstanding_disputes.

## 8. Architecture & tech stack

Recommended default (optimized for free-at-idle, scales with use):
- **Runtime:** TypeScript with the **grammY** bot framework (works on serverless). Python with `aiogram` is an acceptable alternative — pick one and note it.
- **Transport:** **webhooks**, not long-polling (required for free-at-idle scaling). Set a webhook **secret token** and verify it on every request.
- **Hosting:** a serverless platform (e.g. Cloudflare Workers, or a function host) so idle cost ≈ $0; a small always-on VPS is the alternative once traffic is steady.
- **Database:** serverless Postgres (e.g. Neon) for the hosted multi-group bot; SQLite acceptable for single-instance/dev.
- **Scheduler:** persist each reminder's `fire_at_utc`; a cron trigger (e.g. Workers Cron / scheduled function) checks for due, unsent reminders and posts them. No always-on polling.

State the final choices in the README and keep the code stateless per-update (all state in DB) so it can scale horizontally.

## 9. Non-functional requirements

- **Privacy mode ON** in BotFather; never require reading non-command messages.
- **Rate limiting:** respect ~30 messages/sec global and per-chat limits; implement a send queue and handle `429 retry_after`.
- **Idempotency:** Telegram may redeliver updates — dedupe by update_id.
- **Security:** bot token and all secrets in env/secret store (never in code); verify the webhook secret; validate all command arguments; rate-limit per user to resist spam (anyone can add the bot).
- **Data minimization:** store only what's needed (IDs + match state); do not log message content; on bot removal from a group, purge that group's data; provide a way to delete data on request.
- **Resilience:** handle 403 (blocked/removed), missing post permissions, and malformed input with clear messages.

## 10. Telegram platform setup (BotFather)

- Create the bot, capture the token into secrets.
- Enable **Allow Groups**; keep **privacy mode ON**.
- Register the **command menu** via `/setcommands` (use the everyone-commands from §6 so the "/" menu is discoverable). Set name, profile picture, `/setdescription`, `/setabouttext`.
- Implement a **one-time welcome** when the bot is added to a group (triggered by the `my_chat_member` update): a short "here's how to use me + run /help" message, optionally pinned.

## 11. Build phases (work in order; stop at checkpoints)

1. **Repo & version control** (§12) — initialize, commit this PRD + the spec, push to GitHub.
2. **⏸ CHECKPOINT — ASK THE USER about documentation** (§13) before generating README and repo docs.
3. **Skeleton:** bot framework, webhook handler with secret verification, DB schema/migrations, `/help`, on-add welcome, command routing (both `/cmd` and `/cmd@Bot`).
4. **Group setup:** `/settimezone`, the first-`/match` gate, UTC storage + labeled display.
5. **Match creation & display:** `/match` (Approach C pricing), `/status` (progress bar + money-toward-fee + named checklist with markers), `/matches`.
6. **Join & pay (two-sided):** `/join` (honest-terms reply), `/paid`, `/setpayment` (DM), `/paymentinfo`, waitlist.
7. **Confirmation & resolution:** `/confirm`, `/unconfirm`, `/proceed`, `/cover`, `/cancel`, `/booked`, deadline auto-resolution.
8. **Reminders:** scheduling + cron delivery with suppression rules.
9. **Drops, refunds, disputes:** `/leave`, `/refunded`, `/dispute`, tracked refunds, best-effort leave detection (admin-gated).
10. **Trust layer polish:** organizer reputation surfacing, honest-terms copy.
11. **Hardening:** rate-limit queue, idempotency, 403/permission handling, per-user spam limits, tests.
12. **Docs generation** (from the §13 answers) + final commit/push.

## 12. Repository & version control workflow

- If a git remote isn't already configured, **⏸ ASK THE USER** for the GitHub repo (owner/name) and whether it should be public or private; do not create accounts. Use the user's existing `gh`/git auth.
- First commit: this `PRD.md`, `tennis-match-bot-spec.md`, and `SELF_HOSTING.md` at repo root (create a `/docs` folder if preferred).
- Use a sensible `.gitignore` (Node or Python), feature branches, and clear commit messages. Push after each phase; open a PR per phase if the user prefers a review flow (ask).

## 13. ⏸ CHECKPOINT — ASK THE USER: documentation for a public-facing repo

Before generating any repo documents, ask the user the following and wait for answers. Then generate the docs accordingly.

- **Project identity:** final project name, one-line description, and any tagline.
- **Visibility & license:** public or private repo? Which license (MIT / Apache-2.0 / GPL-3.0 / none)?
- **README sections wanted:** which of — overview, features, how to add the bot to a group, command reference, self-hosting/deploy guide, architecture overview, configuration/env vars, contributing, roadmap, screenshots/badges?
- **Self-hosting instructions:** `SELF_HOSTING.md` already contains a full step-by-step setup guide for someone running the bot for their own group. Ask whether to keep it as a separate file linked from the README, or inline it as the README's "Setup / Self-hosting" section. If the final stack differs from the recommended default (TypeScript / grammY / serverless / Neon), update the guide's stack-specific steps (Steps 2–6) to match before publishing.
- **CONTRIBUTING.md:** include one? Any contribution rules or commit/PR conventions?
- **CODE_OF_CONDUCT.md:** include (e.g. Contributor Covenant) or skip?
- **SECURITY.md:** include a vulnerability-reporting policy? Contact address?
- **Privacy policy & terms:** given the payment surface, do they want a PRIVACY.md / TERMS.md, and what contact/jurisdiction details to include?
- **Issue/PR templates:** include `.github` templates?
- **Tone & audience:** end-users adding the bot, or developers self-hosting, or both?

Generate only what the user approves, matching their requested sections and tone.

## 14. Acceptance criteria

- A user can add the bot to a group; it posts a welcome and `/help` lists all commands.
- The first `/match` is blocked until `/settimezone` is set; thereafter `/match` locks an exact per-head split from fee + headcount.
- A second member can `/join`, receive the organizer's payment link + reference + honest-terms note, `/paid`, and the organizer can `/confirm`; `/status` shows two-sided state and money progress toward the fee.
- Reminders fire at T‑1d and T‑2h before the deadline and stop once resolved.
- At the deadline, a funded match auto-proceeds and an under-target match auto-cancels.
- `/leave`, `/refunded`, `/dispute`, `/booked`, `/edit` behave per spec; refunds owed remain visible until cleared.
- Bot runs with privacy mode ON, no admin, webhook secret verified, idempotent updates, and ≈ $0 idle cost on the chosen host.
- PRD + spec committed; repo docs generated from the user's §13 answers; everything pushed to GitHub.

## 15. Phase 2 — opt-in escrow (self-host-only) — design notes (do not build in v1)

- The canonical hosted bot stays non-custodial. Escrow is available only to **self-hosted** instances: the operator brings their own BotFather token, their own server, and their own Stripe account, and by doing so becomes the money-routing operator bearing KYC/compliance/disputes.
- Single codebase, escrow behind a config flag + provider credentials (not a separate build). When enabled, `/setpayment` becomes a Stripe Connect onboarding (KYC) step, funds are held and released on `/proceed`, and cancellations auto-refund.
- EEA processing ≈ 1.5% + €0.25/txn plus chargeback (~€15–20) and Connect fees, borne by the opting group. Telegram Stars are unsuitable (~32% mobile loss, 21-day hold, crypto-only payout).
- **Partially open:** exact self-host setup flow and the operator-responsibility acknowledgment step are still under design — capture decisions before building Phase 2.

## 16. Open items

- Escrow deployment/platform model and self-host setup flow (Phase 2) — partially resolved (self-host-only direction).
- Final hosting choice (serverless vs VPS) — recommend serverless-webhook for free-at-idle.
- Documentation specifics — resolved interactively at the §13 checkpoint.
