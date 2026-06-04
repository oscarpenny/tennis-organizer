# Tennis Match Organizer — Telegram Bot Functional Spec

_Draft v5 — non-custodial by default, with a transparency/accountability trust layer and an opt-in escrow tier. The bot is purely reactive (every message is a reply to a command, except the scheduled reminders in §4) and holds no money in the default mode._

---

## 1. What this actually is

A single Telegram bot (Bot API), hosted by you, plus a database. Not a per-user downloadable or marketplace plugin — Telegram has no such unit. Any user who can add members to a group can add this one bot. There is no per-user install.

- **All interaction is via slash commands.** No inline buttons, no deep links.
- **The bot is reactive** — it replies only to commands and never originates a message, except the scheduled reminders in §4.

---

## 2. Roles & permissions

- **Anyone** in the group can create a match (not admin-restricted).
- The **organizer occupies slot #1 and is self-funded** — they don't collect their own share, so the funding target is the remaining `headcount − 1` slots, and they count as paid from the start.
- The **organizer is the sole collector and confirmer.** Restricted commands (§12) are gated against that specific match's creator — "organizer" is per-match, never group-admin.
- **Multiple matches run concurrently.** All state is scoped by a unique match ID; every command takes an `<id>`.

---

## 3. Core model

- **Non-custodial by default; escrow is an opt-in tier (§9).** The base bot, which anyone can add, never touches money — players pay the organizer directly. A group that wants *guaranteed* funds can separately enable escrow.
- **Pricing (Approach C).** The organizer enters the **total court fee** and the **headcount**; the bot computes the **per-head price = fee ÷ headcount**, exact, and locks it at creation. No "cap." `/status` shows money progress toward the fee.
- **Max roster = headcount.** Beyond it, joiners go to a waitlist.
- **Two-sided confirmation.** A player asserts payment with `/paid`; the organizer confirms receipt with `/confirm`. A match is "funded" on the organizer's confirmations, but both signals are shown so the record isn't unilaterally controlled (§7).
- **Reusable payment profile.** The organizer stores method(s) once via `/setpayment` (DM).

---

## 4. The flow

### Creation
1. The group's **time zone must be set first** via `/settimezone` (group-level, set once; the first `/match` is blocked until it's set; anyone can set/change it; changing re-confirms). Times stored as UTC, displayed with a zone label.
2. A member runs `/match` with date/time, **court fee**, and **headcount**. The bot computes and shows the per-head price, takes the organizer's stored payment method, and an optional **deadline** (a "decide-by" time). It replies with the match ID and how to join. The organizer is self-funded slot #1.

### Joining & paying (two-sided)
3. A member runs `/join <id>`. The bot replies in the thread with the amount due, the organizer's payment link, a payment reference, and a one-line note that **they are paying the organizer directly and the bot neither holds nor guarantees the funds** (honest terms). New joins accepted until the roster fills or the deadline passes.
4. The player pays the organizer directly, then runs `/paid <id>` to assert payment sent.
5. The organizer runs `/confirm <id> @player` when they see the transfer → ✅ paid. Reversible with `/unconfirm`. The player's claim and the organizer's confirmation are shown separately in `/status`; a claim without confirmation is visible to the whole group.
6. Once the roster is full, further `/join` calls go to the **waitlist**.

### Reminders (the one proactive exception)
- Two scheduled reminders post into the match thread, to the whole group: **T‑1 day** and **T‑2 hours before the deadline**.
- Each fires **only while the match is still open and unresolved**; once locked or cancelled they stop, and past-due windows are skipped.
- A reminder states the deadline, the current count, and the call to action.

### Deadline & resolution
- At the **deadline**, new joins close and the match resolves automatically: **fully funded → auto-proceed + lock**; **under target → auto-cancel** (organizer refunds paid players directly).
- The organizer can resolve **early**: `/proceed` (lock once funded), `/cover` (fund the shortfall themselves and lock), `/cancel` (cancel + refund all).
- After `/proceed` (or auto-proceed), the bot asks the organizer to record the booking via `/booked <id> <ref>`; `/status` then shows the booking reference, so players can see their money produced a real booking (§7).

---

## 5. Drops & refunds

- All refunds are **organizer-to-player, directly** in the default mode — the bot only updates state.
- **Before lock:** `/leave <id>` drops a player; the organizer refunds them and runs `/unconfirm`; the slot goes to the waitlist. Empty waitlist → match falls below target and awaits `/cover`/`/cancel` (or deadline auto-cancel).
- **After lock:** roster locked; further refunds are at the organizer's discretion.
- **Tracked refunds.** Any cancellation/drop that leaves a paid player owed money puts a persistent **refunds owed** entry in `/status`. The organizer clears each with `/refunded <id> @player`; a player who hasn't received it raises `/dispute <id>`, which flags the match visibly (§7).
- **Player leaves the Telegram group (best-effort hybrid).** Default (no admin): manual — organizer `/unconfirm` + offline refund if paid. If the bot is a group admin: auto-drop from unlocked matches, reopen the slot, and flag "refund owed." Refund manual either way; an unpaid leaver is just dropped.

---

## 6. Surfacing the organizer's payment details

**Setup (DM):** organizer runs `/setpayment`; the bot stores method(s) as **label + link/handle** (e.g. "Revolut → revolut.me/sarah").

**Format guidance (safest → least):** payment links (PayPal.me / Revolut.me / Monzo.me / Wise / Venmo) preferred; handles/usernames are low-sensitivity; raw bank details discouraged, since delivery is group-visible.

**Delivery:** the link, per-head amount, and reference are surfaced as the bot's reply to `/join` (re-fetchable via `/paymentinfo <id>`), in the match thread.

---

## 7. Trust & accountability (non-custodial)

Because the default mode moves no money, trust is **social** — but the design makes it transparent and accountable rather than blind:

- **Two-sided confirmation.** `/paid` (player) vs `/confirm` (organizer), both shown in `/status`. The organizer can't silently control the record; a mismatch is publicly visible.
- **Booking proof.** `/booked <id> <ref>` records the court reservation in `/status`, so players see their money produced a booking — and it exposes the real fee.
- **Tracked refunds.** A persistent visible "refunds owed" list, cleared only by `/refunded`, with `/dispute` as the player's public flag.
- **Organizer reputation.** The bot tracks per-organizer history (matches run, completed, cancelled, outstanding refunds/disputes) and surfaces a short track-record line at match creation and in `/status`.
- **Honest terms at join.** The `/join` reply states plainly that the bot doesn't hold or guarantee funds — no false sense of protection.

These make dishonesty visible and friction-free behavior the default. They **do not guarantee** funds; only escrow (§9) does.

---

## 8. No top-ups

Topping players up to cover an under-subscribed match would push them above the **locked per-head price** they agreed to. That price is firm, so top-ups are excluded; under-subscription resolves via `/cover` or `/cancel`.

---

## 9. Escrow (opt-in tier)

- **Off by default.** The base bot is non-custodial; escrow is a separate mode a group enables deliberately.
- **When enabled,** that group's matches run **custodially**: players pay into a held balance via a payment provider, funds release to the organizer on `/proceed`, and auto-refund on cancellation. This is the **only mode that guarantees** money is provided per match.
- **Rail:** Stripe Connect is the only viable option. Telegram Stars are unsuitable (~32% lost on mobile, 21-day withdrawal hold, crypto-only payout). EEA card processing is ~1.5% + €0.25 per transaction, plus chargeback (~€15–20) and Connect platform fees.
- **Costs and obligations fall on whoever opts in:** per-transaction fees, **organizer KYC onboarding** (a real friction gate), and the compliance/liability of routing other people's money.
- **[OPEN] Deployment & platform model.** Who *operates* the escrow platform — the canonical hosted bot (developer = platform for everyone's money) versus a self-hosted instance run by a group admin with their own provider account — determines who bears the regulatory/liability load. Under active discussion (see §14).

---

## 10. Edge cases handled

- Organizer is self-funded slot #1; funding target is the remaining slots.
- Over-subscription → waitlist, capped at headcount.
- Pre-lock drop → organizer refunds + `/unconfirm` + waitlist backfill.
- Two-sided confirmation surfaces paid-but-unconfirmed disputes publicly.
- Fully-funded match at the deadline with no explicit `/proceed` → auto-proceeds.
- Editing: money fields locked after first payment; time/venue editable with notice; notes/deadline always editable.
- Player leaves group → best-effort drop + refund flag.
- Refund obligations tracked and publicly visible until cleared.
- Reminders self-suppress once resolved and skip past-due windows.

---

## 11. Telegram platform constraints & notes

- **The bot reads nothing** (privacy mode ON); triggered only by commands.
- **Reactive, with one exception** — the two scheduled reminders (§4); sending doesn't require reading.
- **Discussion is human-to-human via reply chains;** the bot is deaf to it. Forum topics need forum mode + admin-controlled creation.
- **The bot cannot DM players,** so all player-facing output is in the thread. It can DM the organizer (they started it via `/setpayment`).
- **Admin is optional;** granting it only enables best-effort detection of players leaving (§5).
- **Time zone:** group-level via `/settimezone`; stored UTC, displayed with a label.
- **No payment-API obligations in default mode.** (`pre_checkout_query` etc. apply only if escrow via a provider is enabled.)
- **Default-mode liability minimal; trust social.** Escrow (§9) is the path to guarantees, at the cost of fees, KYC, and compliance.

---

## 12. Slash commands

"Organizer" is **per-match**; restricted commands gate against that match's creator. Every match command takes an `<id>`.

**Available to everyone**
- `/match` — create a match.
- `/matches` — list active matches with status.
- `/join <id>` — join; bot replies with amount, payment link, reference, and the honest-terms note.
- `/paid <id>` — assert you've sent your payment (player side of two-sided confirmation).
- `/status <id>` — detailed current view (§13).
- `/leave <id>` — drop your slot before lock.
- `/paymentinfo <id>` — re-send your amount, link, and reference.
- `/dispute <id>` — raise a visible flag (e.g. marked unpaid wrongly, or refund not received).
- `/settimezone` — set/change the group's time zone.
- `/help` — list commands.

**Restricted to that match's organizer**
- `/confirm <id> @player` / `/unconfirm <id> @player` — mark / un-mark a player paid.
- `/proceed <id>` — lock once funded.
- `/cover <id>` — proceed under-subscribed by covering the shortfall.
- `/cancel <id>` — cancel + refund everyone.
- `/booked <id> <ref>` — record the court booking reference.
- `/refunded <id> @player` — mark a refund as sent.
- `/edit <id> <field>` — field-tiered: money fields lock after first payment (cancel + recreate to change); time/venue editable with the `/edit` reply as in-thread notice + `/leave`; notes/deadline always editable.

**Setup, in DM**
- `/setpayment` — configure payment method(s).

---

## 13. Match display

- **No live feed, no buttons.** Progress is pull-only via `/status`; `/match` and `/join` return one-time replies.
- **`/status <id>`:**
  - Top: progress bar + count + money toward the fee, e.g. `▰▰▰▱ 3 of 4 paid · £33.75 of £45`.
  - Named checklist by `@username` with markers: ✅ confirmed paid · 🟡 player says paid, awaiting organizer · ⏳ joined, no claim yet · 🕓 waitlist · ↩ refund owed.
  - Booking reference (once `/booked`), deadline, per-head, date/time with zone, and the organizer's track-record line.
- **Identity:** `@username`, falling back to a tappable first-name inline mention.
- **Visibility note:** paid/pending state is public to the group (intended accountability).

---

## 14. Resolved decisions & remaining open items

**Resolved:** input model (Approach C); time zone (group-level); deadline behavior (auto-proceed if funded / auto-cancel if under); editing (field-tiered); player-leaves-group (best-effort hybrid); custody model (non-custodial default + trust layer + opt-in escrow).

**Open:**
- **Escrow deployment & platform model (§9)** — canonical hosted bot vs self-hosted-by-admin; who bears the regulatory/liability load. *Under interrogation now.*
- **Hosting note** — serverless-webhook (free at idle) vs always-on VPS; to be documented after the deployment-model discussion.
