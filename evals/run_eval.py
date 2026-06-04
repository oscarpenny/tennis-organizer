"""Evaluate parse_match_request against the labeled dataset.

Run from the repo root:  python -m evals.run_eval
Reports per-field accuracy. With --check, exits non-zero if any field is below
its threshold (so CI can gate on it). Measure first, improve second.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from tennis_bot.parser import parse_match_request

DATASET_PATH = Path(__file__).resolve().parent / "dataset.json"

# expected-field -> the key the parser returns it under
FIELD_TO_PARSER_KEY = {
    "day": "day",
    "time": "time",
    "venue": "location",      # parser names the venue "location"
    "court_fee": "court_fee",
    "headcount": "headcount",
    "spots_needed": "spots_needed",
}

# Minimum accuracy each field must hit for `--check` to pass. Set BELOW what we
# currently achieve (100% on this set) to leave headroom: the gate catches
# regressions without pretending the heuristic is perfect on unseen input.
THRESHOLDS: dict[str, float] = {
    "day": 0.90,
    "time": 0.90,
    "venue": 0.80,
    "court_fee": 0.90,
    "headcount": 0.90,
    "spots_needed": 0.90,
}


def values_match(expected, actual) -> bool:
    """Equality with a little float tolerance for money."""
    if isinstance(expected, float) or isinstance(actual, float):
        if expected is None or actual is None:
            return expected == actual
        return abs(float(expected) - float(actual)) < 0.005
    return expected == actual


def evaluate(dataset: list[dict]) -> dict[str, dict]:
    """Return {field: {"correct": int, "total": int, "accuracy": float}}."""
    scores = {f: {"correct": 0, "total": 0} for f in FIELD_TO_PARSER_KEY}
    for case in dataset:
        parsed = parse_match_request(case["text"])
        for field, parser_key in FIELD_TO_PARSER_KEY.items():
            if field not in case["expected"]:
                continue
            scores[field]["total"] += 1
            if values_match(case["expected"][field], parsed.get(parser_key)):
                scores[field]["correct"] += 1
    for f in scores:
        t = scores[f]["total"]
        scores[f]["accuracy"] = (scores[f]["correct"] / t) if t else 1.0
    return scores


def find_misses(dataset: list[dict]) -> list[str]:
    """Human-readable lines for every field the parser still gets wrong."""
    misses = []
    for case in dataset:
        parsed = parse_match_request(case["text"])
        for field, parser_key in FIELD_TO_PARSER_KEY.items():
            if field not in case["expected"]:
                continue
            want, got = case["expected"][field], parsed.get(parser_key)
            if not values_match(want, got):
                misses.append(
                    f"    [{field}] {case['text']!r}\n"
                    f"        expected {want!r}, got {got!r}"
                )
    return misses


def load_dataset(path: Path = DATASET_PATH) -> list[dict]:
    return json.loads(path.read_text())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true",
                    help="exit non-zero if any field is below its threshold")
    args = ap.parse_args()

    dataset = load_dataset()
    scores = evaluate(dataset)

    print(f"\nparse_match_request — eval over {len(dataset)} cases\n")
    print(f"  {'field':<14}{'accuracy':>10}   correct/total")
    print(f"  {'-' * 40}")
    overall_c = overall_t = 0
    for field, s in scores.items():
        overall_c += s["correct"]
        overall_t += s["total"]
        print(f"  {field:<14}{s['accuracy'] * 100:>9.0f}%   {s['correct']}/{s['total']}")
    print(f"  {'-' * 40}")
    print(f"  {'OVERALL':<14}{overall_c / overall_t * 100:>9.0f}%   {overall_c}/{overall_t}\n")

    misses = find_misses(dataset)
    if misses:
        print(f"  remaining misses ({len(misses)}):")
        print("\n".join(misses) + "\n")

    if args.check:
        failures = [
            f"{f}: {scores[f]['accuracy'] * 100:.0f}% < {thr * 100:.0f}%"
            for f, thr in THRESHOLDS.items()
            if scores[f]["accuracy"] < thr
        ]
        if failures:
            print("EVAL GATE FAILED:")
            for line in failures:
                print(f"  - {line}")
            return 1
        print("EVAL GATE PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
