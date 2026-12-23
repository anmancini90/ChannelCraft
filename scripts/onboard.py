"""Turn a UTF-8 setup answer into a private, local ChannelCraft HQ."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import unicodedata

if __package__:
    from . import channelcraft as desk
else:
    sys.dont_write_bytecode = True
    import channelcraft as desk


LIMIT = 16_384
FIELDS = {"schema", "idea", "style", "format", "name", "channel", "audience", "promise"}
DEFAULTS = {"style": "faceless", "format": "short"}
FILES = {"profile": "profile.json", "hq": "HQ.md", "pitches": "pitches.md",
         "shared": "shared.md", "operations": "operations.md",
         "board": "board.html", "notes": "index.md"}


def unique_keys(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate setup fields.")
    return data


def validate(data):
    """The setup payload carries preferences only. It cannot select paths or grant access."""
    if not isinstance(data, dict) or data.keys() - FIELDS:
        raise ValueError("Expected a setup object with only the supported fields.")
    if type(data.get("schema")) is not int or data["schema"] != 1:
        raise ValueError("Expected setup schema 1.")
    if data.get("style") not in (*desk.STYLES, "decide"):
        raise ValueError("Choose host, faceless, screen, hybrid or decide.")
    if data.get("format") not in (*desk.FORMATS, "decide"):
        raise ValueError("Choose short, long or decide.")
    result = dict(data)
    for key in ("idea", "name", "audience", "promise"):
        if key != "idea" and key not in data:
            continue
        value = data.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > 320:
            raise ValueError(f"Use 1–320 characters for {key}.")
        value = " ".join(value.split())
        if any(unicodedata.category(c) in ("Cc", "Cs") for c in value):
            raise ValueError(f"Remove invalid characters from {key}.")
        result[key] = value
    if "channel" in data:
        if not isinstance(data["channel"], str):
            raise ValueError("Expected a channel slug.")
        desk.slug(data["channel"])
    return result


def identity(setup):
    if "channel" in setup:
        return setup["channel"]
    name = unicodedata.normalize("NFKD", setup.get("name", "")).encode("ascii", "ignore").decode()
    slug = re.sub("[^a-z0-9]+", "-", name.lower()).strip("-")[:55].rstrip("-")
    try:
        return desk.slug(slug)
    except argparse.ArgumentTypeError:
        # Never put the full idea, which can contain private details, in a path.
        return "channel-" + hashlib.sha256(setup["idea"].encode()).hexdigest()[:12]


def ordinary(path, *, directory=True):
    """Return False for a missing path and reject unexpected file types and links."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    if (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not kind(info.st_mode) or (not directory and info.st_nlink != 1)):
        raise ValueError(f"Use ordinary local files and directories. Check {path}")
    return True


def local_path(path, *, workspace=False):
    path = Path(path).expanduser()
    if str(path).startswith(("//", "\\\\")):
        raise ValueError("Use a local path.")
    path = Path(os.path.abspath(path))
    if os.name == "nt" and (path.drive.startswith("\\\\") or any(
            part.endswith((" ", ".")) or ":" in part or Path(part).is_reserved() for part in path.parts[1:])):
        raise ValueError("Choose a valid local Windows path.")
    for part in [*reversed(path.parents), path]:
        if not ordinary(part, directory=workspace or part != path):
            if workspace:
                break
            raise ValueError("Setup input file is missing.")
        if workspace and (part == desk.KIT or os.path.lexists(part / ".git")):
            raise ValueError("Keep private work outside the kit and source repositories.")
    return path


def read_setup(source):
    if source == "-":
        raw = sys.stdin.buffer.read(LIMIT + 1)
    else:
        with local_path(source).open("rb") as stream:
            raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("Setup input exceeds 16 KiB.")
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)


def hq(profile):
    setup = profile["setup"]
    quote = desk.board._md
    lines = [f"# {quote(profile['name'])} · Private HQ", "",
             "[Pilot pitches](pitches.md) · [Offline board](board.html) · "
             "[Episode index](index.md) · [Channel profile](profile.json)", "",
             "[Shared decisions](shared.md) · [Operations](operations.md)", "",
             "## Starting point", "",
             f"**Idea**  {quote(setup['idea'])}", "",
             "**Audience**  " + quote(setup.get("audience", "Identify the first viewer in research.")), "",
             "**Viewer promise**  " + quote(setup.get("promise", "Test a promise against the evidence.")), ""]
    if "discovery" in profile:
        chosen = profile["discovery"]
        hours = {"light": "Up to 2 hours a week", "regular": "2–5 hours a week",
                 "flexible": "Over 5 hours a week", "decide": "Weekly time open"}
        budget = "Free tools only" if chosen["budget"] == "free" else "Paid suggestions allowed, no spending"
        lines.extend(["## Chosen direction", "",
                      f"**{chosen['pick']}** · {quote(chosen['angle'])}", "",
                      f"**Constraints**  {hours[chosen['time']]} · {budget}", "",
                      f"**Fit**  {quote(chosen['fit'])}", "",
                      f"**Initial test**  {quote(chosen['pilot'])}", "",
                      f"**Biggest risk**  {quote(chosen['risk'])}", "",
                      f"**Evidence at selection**  {quote(chosen['signal'])}", "",
                      *[f"- {quote(c)}" for c in chosen["caveats"]], "",
                      f"Review the [comparison from {chosen['as_of']}]({chosen['source']}) "
                      "and its limits before proposing three pilots.", ""])
    for key, label in (("style", "Presentation"), ("format", "Format")):
        value = profile[key]
        if key in profile["provisional"]:
            value = f"Undecided. The provisional desk default is {value}."
        lines.extend([f"**{label}**  {value}", ""])
    lines.extend([
        "## Choose a pilot", "",
        "1. Check viewer needs, sources and what can be filmed. Keep private details out of searches.",
        "2. Write three distinct [pilot pitches](pitches.md). Recommend one and explain the tradeoff.",
        "3. Wait for the creator to choose. Record that decision before opening an episode.", "",
        "Keep drafts local. Publishing is manual. Automation is off. No paid actions or service sync.", "",
        "## Resume in a fresh chat", "",
        "Give the assistant this folder and the ChannelCraft kit. Use this prompt.", "",
        f"> Resume ChannelCraft channel `{profile['channel']}`. Read HQ.md, profile.json and pitches.md. "
        "Check the latest decision and episode index. If an episode exists, get its current brief. "
        "Otherwise, show me the research and three pitches before starting a pilot.", "",
    ])
    return "\n".join(lines)


def pitches():
    lines = ["# Choose a pilot", "", "[Channel HQ](HQ.md) · [Offline board](board.html)", "",
             "## Research notes", "",
             "- Who has this question, and where did it come up?",
             "- Which sources or tests support an answer? Record links, dates and limits.",
             "- What do comparable videos miss? What can we show with the material we have?", "",
             "Drop unsupported claims and repeated payoffs before presenting the choices.", ""]
    for number in range(1, 4):
        lines.extend([f"## Pitch {number}", "",
                      "- Working title and viewer question",
                      "- Opening image and first proof",
                      "- Original takeaway, sources and biggest uncertainty",
                      "- Format, presentation and what to film", ""])
    lines.extend(["## Recommendation and decision", "",
                  "- Recommended pitch and tradeoff",
                  "- Creator’s choice, date and scope",
                  "- Open questions or holds",
                  "- Episode link once the creator chooses", ""])
    return "\n".join(lines)


def resolve_choice(root, message):
    """Resolve only a specific user pick against this workspace’s latest shortlist."""
    if __package__:
        from . import discover
    else:
        import discover
    if (set(message) != {"schema", "route", "id", "revision", "pick"}
            or type(message["schema"]) is not int or message["schema"] != 1
            or root.name != "channels"):
        raise ValueError("Use the confirmed choice and the installed workspace’s channels path.")
    identifier, revision, pick = (message[k] for k in ("id", "revision", "pick"))
    result = discover.choose(root.parent, identifier, revision, pick)
    report = discover.load_report(root.parent, identifier, revision)
    selected = next(row for row in report["options"] if row["key"] == pick)
    evidence = {**message, "as_of": report["as_of"], "angle": selected["angle"],
                "fit": selected["fit"], "suggested_format": selected["format"],
                "signal": selected["signal"], "caveats": selected["caveats"],
                "risk": selected["risk"], "pilot": selected["pilot"],
                "budget": result["request"]["budget"], "time": result["request"]["time"],
                "source": f"../../discovery/{identifier}/{Path(result['path']).name}"}
    # A direction can suggest a video length while the channel preference stays open.
    return {**result["setup"], "format": result["request"]["format"]}, evidence


def activate(root, setup, check=False):
    root = local_path(root, workspace=True)
    discovery = None
    if isinstance(setup, dict) and setup.get("route") == "choose":
        setup, discovery = resolve_choice(root, setup)
    setup = validate(setup)
    slug = identity(setup)
    folder = root / slug
    paths = {key: str(folder / name) for key, name in FILES.items()}
    provisional = {key: value for key, value in DEFAULTS.items() if setup[key] == "decide"}
    if discovery and "format" in provisional:
        provisional["format"] = discovery["suggested_format"]
    doctor = desk.run(argparse.Namespace(cmd="doctor", root=root))
    if doctor["templates_missing"]:
        raise ValueError("Episode templates are missing. Check the ChannelCraft kit.")
    if ordinary(folder):
        if (not ordinary(folder / "episodes")
                or not all(ordinary(folder / FILES[key], directory=False)
                           for key in ("profile", "hq", "pitches"))):
            raise ValueError("Channel folder already in use. Inspect existing work before proceeding.")
        profile = desk.read(folder / FILES["profile"])
        # Evidence notes reflect the selection date. Only compare the immutable choice on replay.
        prior = profile.get("discovery")
        same_pick = (discovery is None and prior is None) or (
            discovery is not None and isinstance(prior, dict) and
            all(prior.get(k) == discovery[k] for k in ("id", "revision", "pick")))
        if profile.get("channel") != slug or profile.get("setup") != setup or not same_pick:
            raise ValueError("Different setup already exists. Resume it or choose a different channel slug.")
        if profile.get("style") not in desk.STYLES or profile.get("format") not in desk.FORMATS:
            raise ValueError("Check the existing channel presentation and format.")
        views = [ordinary(folder / FILES[key], directory=False) for key in ("board", "notes")]
        if not all(views):
            raise ValueError("Missing a generated view. Preserve any manual edits, then run "
                             f'python -B scripts/channelcraft.py --root "CHANNELS_PATH" board {slug} '
                             "with the same channels path and retry.")
        status = "existing"
    elif check:
        status = "planned"
    else:
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        # The desk is single-writer. Finish all files in an isolated folder before
        # exposing this channel to list, start or a future onboarding attempt.
        with tempfile.TemporaryDirectory(dir=root, prefix=".setup-") as tmp:
            staging = Path(tmp)
            draft = staging / slug
            desk.run(argparse.Namespace(
                cmd="init", root=staging, channel=slug, name=setup.get("name", "Untitled channel"),
                audience=setup.get("audience", "viewers to identify in research"),
                promise=setup.get("promise", "Working idea · " + setup["idea"]),
                style=provisional.get("style", setup["style"]),
                format=provisional.get("format", setup["format"])))
            if os.name == "posix":
                draft.chmod(0o700)
            profile = desk.read(draft / FILES["profile"])
            profile.update(setup=setup, provisional=provisional)
            if discovery:
                profile["discovery"] = discovery
            desk.save(draft / FILES["profile"], profile)
            desk.save(draft / FILES["hq"], hq(profile))
            desk.save(draft / FILES["pitches"], pitches())
            for key in ("shared", "operations"):
                template = desk.KIT / "templates" / "channel" / FILES[key]
                desk.save(draft / FILES[key], template.read_text(encoding="utf-8"))
            desk.snapshots(draft)
            if ordinary(folder):
                raise ValueError("Channel folder already in use.")
            draft.rename(folder)
        status = "created"
    return {"status": status, "channel": slug, "root": str(root), "folder": str(folder),
            **paths, "provisional": provisional, "doctor": doctor, "external_actions": "none"}


def main():
    if __package__:
        from . import chats
    else:
        import chats
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path, help="Private workspace outside source repositories.")
    parser.add_argument("--input", required=True, help="UTF-8 setup JSON file, or - for stdin.")
    parser.add_argument("--check", action="store_true", help="Validate and preview paths without writing.")
    chats.request_options(parser, setup=True)
    args = parser.parse_args()
    try:
        result = activate(args.root, read_setup(args.input), args.check)
        chats.route(args, result, "operations")
    except (argparse.ArgumentTypeError, OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, json.dumps({"status": "error", "error": str(exc)}) + "\n")
    print(json.dumps(result, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
