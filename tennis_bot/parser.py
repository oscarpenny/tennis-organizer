import re

DAYS = {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}

# Capitalized words that look like venues but aren't — sentence openers, the
# sport, and day/time words. Used to avoid false-positive venue matches.
_NON_VENUE = {
    "tennis", "match", "doubles", "singles", "booking", "book", "who", "anyone",
    "casual", "hit", "court", "courts", "game", "play", "free", "up",
    "morning", "evening", "afternoon", "night", "today", "tomorrow", "tonight",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "mon", "tue", "wed", "thu", "fri", "sat", "sun",
}


def _extract_time(lower: str) -> str | None:
    # 12-hour first ("9am", "7 pm"), then 24-hour ("18:00").
    m = re.search(r"\b(\d{1,2})\s*(am|pm)\b", lower)
    if m:
        return m.group(0).replace(" ", "")
    m = re.search(r"\b(\d{1,2}):(\d{2})\b", lower)
    return m.group(0) if m else None


def _extract_fee(text: str) -> float | None:
    # A currency symbol + number, or a number + a currency word.
    m = re.search(r"[£€$]\s*(\d+(?:\.\d+)?)", text)
    if m:
        return float(m.group(1))
    m = re.search(
        r"\b(\d+(?:\.\d+)?)\s*(?:euros?|eur|pounds?|gbp|quid|dollars?|usd)\b",
        text,
        re.I,
    )
    return float(m.group(1)) if m else None


def _extract_headcount(text: str) -> int | None:
    # Total players. "need N more" is the *remaining* count (spots_needed), not this.
    for pattern in (
        r"\bfor\s+(\d+)\b",
        r"\b(\d+)\s+players?\b",
        r"\b(\d+)\s+of\s+us\b",
        r"\b(\d+)\s+people\b",
        r"\bsplit\s+(\d+)\s+ways\b",
    ):
        m = re.search(pattern, text, re.I)
        if m:
            return int(m.group(1))
    return None


def _extract_venue(text: str) -> str | None:
    # Strongest signal: "... at <Capitalized Place>".
    m = re.search(r"\bat\s+([A-Z][A-Za-z']*(?:\s+[A-Z][A-Za-z']*)*)", text)
    if m:
        return m.group(1)
    # Otherwise: the first run of capitalized words that isn't a stop/day word.
    for run in re.findall(r"[A-Z][A-Za-z']*(?:\s+[A-Z][A-Za-z']*)*", text):
        words = run.split()
        while words and words[0].lower().removesuffix("'s") in _NON_VENUE:
            words.pop(0)
        while words and words[-1].lower().removesuffix("'s") in _NON_VENUE:
            words.pop()
        if words:
            return " ".join(words)
    return None


def parse_match_request(text: str) -> dict:
    """Parse a free-text tennis match request into structured fields.

    Hardened in Module 2: venue, court_fee, headcount and 24-hour times are now
    extracted (measured by evals/run_eval.py). Still heuristic and lossy — a
    lowercase venue or an unusual phrasing will slip through.
    """
    lower = text.lower()

    return {
        "day": next((d for d in DAYS if d in lower), None),
        "time": _extract_time(lower),
        "location": _extract_venue(text),
        "court_fee": _extract_fee(text),
        "headcount": _extract_headcount(text),
        "spots_needed": (
            int(m.group(1))
            if (m := re.search(r"need\s+(\d+)", lower))
            else None
        ),
        "raw": text,
    }
