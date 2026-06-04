import re

DAYS = {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}


def parse_match_request(text: str) -> dict:
    """Parse a free-text tennis match request into structured fields.

    Deliberately simple and lossy — this is exactly the thing we'll harden
    with evals in Module 2. Note `location` is intentionally unsolved.
    """
    lower = text.lower()

    day = next((d for d in DAYS if d in lower), None)

    time_match = re.search(r"\b(\d{1,2})\s*(am|pm)\b", lower)
    time = time_match.group(0).replace(" ", "") if time_match else None

    spots_match = re.search(r"need\s+(\d+)", lower)
    spots_needed = int(spots_match.group(1)) if spots_match else None

    return {
        "day": day,
        "time": time,
        "location": None,   # intentionally unsolved — see Module 2
        "spots_needed": spots_needed,
        "raw": text,
    }
