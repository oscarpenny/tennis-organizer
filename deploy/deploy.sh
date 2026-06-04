#!/usr/bin/env bash
#
# Pull-based continuous deployment for tennis-bot.
#
# Run on a timer (see tennis-bot-deploy.timer). On each tick:
#   1. fetch origin/main
#   2. if main hasn't moved, do nothing (idempotent — safe to run constantly)
#   3. GATE: only deploy a commit CI has marked green (never ship red main)
#   4. fast-forward, reinstall deps iff requirements changed, restart, healthcheck
#
# No inbound access required: the server reaches OUT to GitHub. There is no
# private key handed to CI that could shell into this box.
set -euo pipefail

REPO="oscarpenny/tennis-organizer"
APP_DIR="/home/deploy/apps/tennis-organizer"
SERVICE="tennis-bot"

cd "$APP_DIR"

git fetch --quiet origin main
local_sha="$(git rev-parse HEAD)"
remote_sha="$(git rev-parse origin/main)"

if [[ "$local_sha" == "$remote_sha" ]]; then
  exit 0   # already up to date
fi

# Deploy only if CI is green for the target commit. Fail safe: if we can't
# confirm green (checks still running, API hiccup), we DON'T deploy — we just
# wait for the next tick.
green="$(gh api "repos/$REPO/commits/$remote_sha/check-runs" \
           --jq '.check_runs | (length > 0) and all(.conclusion == "success")' \
           2>/dev/null || echo "false")"
if [[ "$green" != "true" ]]; then
  echo "Skipping ${remote_sha:0:7}: CI not green yet."
  exit 0
fi

echo "Deploying ${local_sha:0:7} -> ${remote_sha:0:7}"

# Reinstall runtime deps only when requirements.txt actually changed.
if ! git diff --quiet "$local_sha" "$remote_sha" -- requirements.txt; then
  echo "requirements.txt changed; reinstalling."
  ./.venv/bin/pip install -q -r requirements.txt
fi

git merge --ff-only --quiet origin/main
sudo systemctl restart "$SERVICE"

# Healthcheck: a deploy that leaves the service dead is a failed deploy.
sleep 5
if systemctl is-active --quiet "$SERVICE"; then
  echo "Deploy OK: now at ${remote_sha:0:7}, $SERVICE active."
else
  echo "Deploy FAILED: $SERVICE not active after restart." >&2
  exit 1
fi
