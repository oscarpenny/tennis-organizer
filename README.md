# tennis-organizer

A Telegram bot for organizing tennis matches. Built as the running example for a
learning syllabus on shipping a small bot well.

**Current status (Module 3 — CI):** a thin vertical slice. One pure function,
`parse_match_request`, that turns free text like `"Tennis Sat 9am Tempelhof, need 3
more"` into structured fields — plus a CI pipeline that lints and tests it on every
push and PR.

## Development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt

pytest          # run tests
ruff check .    # lint
```

## Roadmap

- **Module 2 — Evals:** `parse_match_request` is intentionally lossy (it never
  extracts `location`). We'll measure its accuracy, improve it, and wire the eval
  into CI.
- **Module 4 — Deployment:** Dockerfile, build the image in this same CI pipeline,
  push to a registry, deploy to the VPS.
