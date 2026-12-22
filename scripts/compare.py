"""Rank manually collected YouTube view counts without an account, API or subscription."""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from math import log

COLUMNS = {"channel", "video", "format", "published_at", "observed_at", "views"}
WINDOWS = ((24, 48), (60, 84), (168, 192), (672, 696))


def when(s):
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("Include UTC Z or a time offset.")
    return t.astimezone(timezone.utc)


def load(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not COLUMNS <= set(reader.fieldnames or []):
            raise ValueError("Missing columns. See examples/observations.csv.")
        found = set()
        rows = []
        for n, raw in enumerate(reader, 2):
            r = {key: (raw.get(key) or "").strip() for key in COLUMNS}
            if not all(r.values()):
                raise ValueError(f"Row {n}: omit incomplete observations. Do not fill missing views with zero.")
            if r["format"] not in {"short", "long"} or r["video"] in found:
                raise ValueError(f"Row {n}: expected short/long and one observation per unique video.")
            found.add(r["video"])
            r["time"] = when(r["observed_at"])
            r["age"] = (r["time"] - when(r["published_at"])).total_seconds() / 3600
            r["views"] = int(r["views"])
            if r["age"] <= 0 or r["views"] < 0:
                raise ValueError(f"Row {n}: check age and view count.")
            rows.append(r)
        return rows


def score(rows, key, exploratory=False):
    ref = next((row for row in rows if row["video"] == key), None)
    if not ref:
        raise ValueError("Candidate video missing.")
    age = ref["age"]
    if exploratory:
        if age < 48:
            raise ValueError("Exploratory mode needs an observation at least 48 hours old.")
        bounds, limit = (age / 2, age * 2), 20
    else:
        bounds = next((b for b in WINDOWS if b[0] <= age <= b[1]), None)
        if not bounds:
            raise ValueError("No matching age window. Use --exploratory only for rough discovery after 48 hours.")
        limit = 30
    peers = [r for r in rows if r["channel"] == ref["channel"] and r["format"] == ref["format"]
             and r["video"] != key and bounds[0] <= r["age"] <= bounds[1]
             and 0 <= (ref["time"] - r["time"]).total_seconds() <= 90 * 86400]
    peers.sort(key=lambda r: (abs(log(r["age"] / age)), r["video"]))
    peers = peers[:limit]
    if len(peers) < 5:
        raise ValueError(f"Only {len(peers)} eligible peers. Five are needed. Leave the multiple unknown.")
    base = median(r["views"] for r in peers)
    if base == 0:
        raise ValueError("The baseline is zero. No meaningful multiple.")
    ratio = ref["views"] / base
    return dict(candidate=key, views=ref["views"], age_hours=round(age, 1),
                mode="exploratory" if exploratory else "matched window",
                age_bounds_hours=[round(b, 1) for b in bounds], peer_count=len(peers),
                peers=[r["video"] for r in peers], median_views=base,
                multiple=round(ratio, 3), review_at_5x=ratio >= 5,
                typical_example=min(peers, key=lambda r: abs(r["views"] - base))["video"],
                caution="A comparison for research. It cannot establish the cause or predict your views.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("candidate")
    parser.add_argument("--exploratory", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(score(load(args.csv), args.candidate, args.exploratory), indent=2))
    except (ValueError, OSError, csv.Error) as e:
        parser.exit(1, str(e) + "\n")
