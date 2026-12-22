"""Save a private research brief, compare agent-supplied evidence and return a chosen setup."""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import unicodedata
from urllib.parse import parse_qs, urlsplit

if __package__:
    from . import onboard
else:
    sys.dont_write_bytecode = True
    import onboard


DEFAULTS = {"interests": "", "style": "decide", "format": "decide", "time": "decide", "budget": "free"}
OPTION = {"name", "format", "angle", "fit", "risk", "pilot", "evidence"}
EXTRA = {"runway", "revenue", "competition"}
VIDEO = {"title", "creator", "url", "published", "views"}
LIMIT = 512 * 1024


def text(value, field, limit=1000, blank=False):
    if not isinstance(value, str) or len(value) > limit or (not blank and not value.strip()):
        raise ValueError(f"Check {field}. Use text up to {limit} characters.")
    value = " ".join(value.split())
    if any(unicodedata.category(c) in ("Cc", "Cs") for c in value):
        raise ValueError(f"Invalid character in {field}.")
    return value


def fields(data, required, optional=()):
    if not isinstance(data, dict) or not required <= data.keys() or data.keys() - required - set(optional):
        raise ValueError(f"Expected fields {', '.join(sorted(required))}. Check for missing or extra keys.")


def brief(data):
    fields(data, {"schema", "route"}, DEFAULTS)
    result = {**DEFAULTS, **data}
    if type(result["schema"]) is not int or result["schema"] != 1:
        raise ValueError("Expected discovery schema 1.")
    for key, values in (("route", ("discover", "existing")), ("style", (*onboard.desk.STYLES, "decide")),
                        ("format", (*onboard.desk.FORMATS, "decide")), ("time", ("light", "regular", "flexible", "decide")),
                        ("budget", ("free", "flexible"))):
        if result[key] not in values:
            raise ValueError(f"Check {key}. Choose from {', '.join(values)}.")
    result["interests"] = text(result["interests"], "interests", 320, blank=result["route"] == "discover")
    return result


def dated(value, field):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError(f"Use YYYY-MM-DD for {field}.")
    return date.fromisoformat(value)


def video_link(url):
    """Collapse aliases and remove tracking parameters. Never visit the supplied URL."""
    link = urlsplit(text(url, "url", 2048))
    host = link.netloc.lower()
    path = link.path.rstrip("/")
    short = False
    key = ""
    if host == "youtu.be":
        key = path[1:]
    elif host in ("youtube.com", "www.youtube.com", "m.youtube.com"):
        if path.startswith("/shorts/"):
            key = path[len("/shorts/"):]
            short = True
        elif path == "/watch":
            ids = parse_qs(link.query, keep_blank_values=True).get("v", [])
            if len(ids) == 1:
                key = ids[0]
    if link.scheme != "https" or not re.fullmatch(r"[A-Za-z0-9_-]{11}", key):
        raise ValueError("Provide an HTTPS YouTube video or Short URL.")
    return key, short


def observation(item, seen, as_of):
    fields(item, VIDEO, {"format", "subscribers", "method", "multiple"})
    key, short = video_link(item["url"])
    if key in seen:
        raise ValueError("Use each video only once across the comparison.")
    seen.add(key)
    fmt = item.get("format", "short" if short else "long")
    if fmt not in onboard.desk.FORMATS or (short and fmt != "short"):
        raise ValueError("Check video format against the YouTube URL.")
    entry = dict(item, title=text(item["title"], "title", 320),
                 creator=text(item["creator"], "creator", 160), format=fmt,
                 url="https://www.youtube.com/" + ("shorts/" if fmt == "short" else "watch?v=") + key)
    age = (as_of - dated(entry["published"], "published")).days
    if age < 0:
        raise ValueError("Publication cannot follow the observation date.")
    for field in ("views", "subscribers"):
        n = entry.get(field)
        if n is not None and (type(n) is not int or n < 0):
            raise ValueError(f"Use a nonnegative integer or null for {field}.")
    if "multiple" in entry or "method" in entry:
        n = entry.get("multiple")
        if type(n) not in (float, int) or n <= 0 or not math.isfinite(n):
            raise ValueError("Supply a positive, finite multiple with its source and method.")
        entry["method"] = text(entry.get("method"), "method")
    creator = unicodedata.normalize("NFKC", entry["creator"]).casefold().lstrip("@").strip()
    if not creator:
        raise ValueError("Supply a stable creator handle or channel ID.")
    return entry, creator, age


def direction(item, key, request, as_of, seen):
    fields(item, OPTION, EXTRA)
    fmt = item["format"]
    if fmt not in onboard.desk.FORMATS or request["format"] not in (fmt, "decide"):
        raise ValueError("Match each direction to the requested format.")
    if not isinstance(item["evidence"], list):
        raise ValueError("Supply a list of observations, or [] if none are available.")
    option = {k: text(v, k, 320 if k == "name" else 1000) for k, v in item.items() if k != "evidence"}
    evidence, caveats = [], []
    recent, breakouts = set(), set()
    for row in item["evidence"]:
        video, creator, age = observation(row, seen, as_of)
        evidence.append(video)
        if age <= 90 and video["format"] == fmt:
            recent.add(creator)
            if video["views"] and video.get("multiple", 0) >= 5:
                breakouts.add(creator)
    if len(recent) < 3:
        signal = "Exploratory"
        caveats.append("Fewer than three independent creators with same-format examples in the last 90 days.")
    elif len(breakouts) >= 3:
        signal = "Repeated 5× examples"
    else:
        signal = "Repeated coverage"
    if len(evidence) > len(recent):
        caveats.append("Older uploads, different formats and repeat creators do not increase the count.")
    if any(not video["views"] for video in evidence):
        caveats.append("Missing or zero views show coverage only. They cannot support a performance claim.")
    if not breakouts:
        caveats.append("No documented recent 5× comparison. Raw views alone cannot establish an outlier.")
    return dict(option, key=key, signal=signal, evidence=evidence, recent_creators=len(recent),
                breakouts=len(breakouts), caveats=caveats)


def flag_age(report):
    """Recheck on display and choice, keeping the original dated comparison on disk."""
    warning = "Research is over 30 days old. Refresh it before relying on performance claims."
    if (date.today() - dated(report["as_of"], "as_of")).days > 30:
        for option in report["options"]:
            option["signal"] = "Exploratory"
            if warning not in option["caveats"]:
                option["caveats"].insert(0, warning)
    return report


def shortlist(data, request):
    fields(data, {"as_of", "options", "recommendation", "reason"})
    as_of = dated(data["as_of"], "as_of")
    if as_of > date.today():
        raise ValueError("Use an observation date no later than today.")
    items = data["options"]
    if not isinstance(items, list) or not 3 <= len(items) <= 5:
        raise ValueError("Compare three to five distinct directions.")
    seen = set()
    options = [direction(row, key, request, as_of, seen) for key, row in zip("ABCDE", items)]
    if len({unicodedata.normalize("NFKC", o["name"]).casefold() for o in options}) != len(options):
        raise ValueError("Use a distinct name for each direction.")
    if data["recommendation"] not in [o["key"] for o in options]:
        raise ValueError("Recommend one of the listed option letters.")
    return flag_age(dict(data, options=options, reason=text(data["reason"], "reason")))


def encode(data):
    return (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode()


def token(data):
    return hashlib.sha256(encode(data)).hexdigest()[:16]


def read_input(source, *, saved=False):
    if source == "-":
        raw = sys.stdin.buffer.read(LIMIT + 1)
    else:
        with onboard.local_path(source).open("rb") as stream:
            raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("Discovery input exceeds 512 KiB.")
    data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=onboard.unique_keys)
    if saved and raw != encode(data):
        raise ValueError("Saved discovery file changed. Check the original evidence.")
    return data


def save(path, data):
    raw = encode(data)
    if len(raw) > LIMIT:
        raise ValueError("Reduce the comparison to representative evidence under 512 KiB.")
    # Single writer. A collision must fail, even if another process wins a race.
    with open(path, "xb", opener=lambda p, flags: os.open(p, flags, 0o600)) as stream:
        stream.write(raw)


def directory(workspace, identifier):
    if not isinstance(identifier, str) or not re.fullmatch(r"[a-f0-9]{16}", identifier):
        raise ValueError("Use the discovery ID returned by prepare.")
    return onboard.local_path(Path(workspace) / "discovery" / identifier, workspace=True)


def prepare(workspace, data):
    request = brief(data)
    identifier = token(request)
    folder = directory(workspace, identifier)
    path = folder / "request.json"
    if onboard.ordinary(folder):
        if (not onboard.ordinary(path, directory=False) or path.stat().st_size > LIMIT
                or path.read_bytes() != encode(request)):
            raise ValueError("Discovery request changed or folder already in use.")
        status = "existing"
    else:
        folder.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        folder.mkdir(mode=0o700)
        save(path, request)
        status = "prepared"
    return dict(status=status, id=identifier, path=str(path), request=request, external_actions="none")


def current(workspace, identifier):
    folder = directory(workspace, identifier)
    request = read_input(folder / "request.json", saved=True)
    if brief(request) != request or token(request) != identifier:
        raise ValueError("Discovery request changed.")
    versions = sorted(folder.glob("comparison-*.json"))
    if not versions:
        return folder, request, None
    path = versions[-1]
    report = read_input(path, saved=True)
    if (not isinstance(report, dict) or report.get("id") != identifier or report.get("request") != request
            or report.get("version") != len(versions) or path.name != f"comparison-{len(versions):06}.json"
            or report.get("revision") != token({k: v for k, v in report.items() if k != "revision"})):
        raise ValueError("Discovery comparison changed. Check the saved evidence.")
    return folder, request, report


def compare(workspace, identifier, data):
    folder, request, previous = current(workspace, identifier)
    checked = shortlist(data, request)
    if previous and checked["as_of"] < previous["as_of"]:
        raise ValueError("The latest comparison has newer evidence.")
    if previous and all(previous.get(k) == v for k, v in checked.items()):
        report, status = previous, "existing"
    else:
        version = previous["version"] + 1 if previous else 1
        report = dict(checked, id=identifier, request=request, version=version)
        report["revision"] = token(report)
        save(folder / f"comparison-{version:06}.json", report)
        status = "compared"
    path = folder / f"comparison-{report['version']:06}.json"
    return dict(status=status, id=identifier, revision=report["revision"], path=str(path), external_actions="none")


def load_report(workspace, identifier, revision):
    _, _, report = current(workspace, identifier)
    if not report or revision != report["revision"]:
        raise ValueError("Missing or stale comparison. Show the latest options before choosing.")
    return flag_age(report)


def choose(workspace, identifier, revision, pick):
    report = load_report(workspace, identifier, revision)
    selected = next((o for o in report["options"] if o["key"] == pick), None)
    if not selected:
        raise ValueError("Choose one of the displayed option letters.")
    request = report["request"]
    setup = onboard.validate(dict(schema=1, idea=selected["name"], style=request["style"], format=selected["format"]))
    path = directory(workspace, identifier) / f"comparison-{report['version']:06}.json"
    return dict(status="chosen", id=identifier, revision=revision, pick=pick, name=selected["name"],
                path=str(path), request=request, setup=setup, external_actions="none",
                signal=selected["signal"], caveats=selected["caveats"], provisional=selected["signal"] == "Exploratory")


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(1, json.dumps({"status": "error", "error": message}) + "\n")


def main():
    parser = Parser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for cmd in ("prepare", "compare", "choose"):
        sub = commands.add_parser(cmd, allow_abbrev=False)
        sub.add_argument("--workspace", type=Path, required=True, help="Private project root outside Git.")
        if cmd != "prepare":
            sub.add_argument("--id", required=True)
        if cmd == "choose":
            sub.add_argument("--revision", required=True)
            sub.add_argument("--pick", required=True)
        else:
            sub.add_argument("--input", required=True, help="UTF-8 JSON file, or - for stdin.")
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            result = prepare(args.workspace, read_input(args.input))
        elif args.command == "compare":
            result = compare(args.workspace, args.id, read_input(args.input))
        else:
            result = choose(args.workspace, args.id, args.revision, args.pick)
    except (OSError, ValueError, RuntimeError, OverflowError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
