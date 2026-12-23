"""Local, single-writer episode desk. No remote services or publishing code."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from datetime import datetime, timezone

if __package__:
    from . import board
else:
    import board

KIT = Path(__file__).resolve().parents[1]
DEFAULT_ROOT = Path.home() / "ChannelCraft-work"
TEMPLATES = KIT / "templates" / "episode"
STAGES = ("01-research", "02-package", "03-script", "04-production", "05-review",
          "06-handoff", "07-learn")
STYLES = ("host", "faceless", "screen", "hybrid")
FORMATS = ("short", "long")
GUIDE = dict(zip((*STAGES, "complete"), (
    "Check the audience need, strongest evidence and a comparable video.",
    "Compare two honest promises. Pick the package and opening together.",
    "Test the opening aloud. Verify the ending and each important claim.",
    "Make a short sample, review the performance and then finish a private cut.",
    "Review the exact cut on a phone. Record the creator's decision and open fixes.",
    "Prepare a private handoff. Confirm the final files, metadata and human owner.",
    "Check the outcome with evidence. Mark missing data explicitly.",
    "Archive the lesson. Start a separate episode for a new test.",
)))


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def slug(s):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", s) or len(s) > 55 or re.fullmatch(
            r"con|prn|aux|nul|com[0-9]|lpt[0-9]", s):
        raise argparse.ArgumentTypeError("Use 1–55 lowercase letters, digits and single hyphens.")
    return s


def content(s):
    if s.strip().lower() in ("", "tbd", "todo", "?", "pending", "...", "unknown"):
        raise argparse.ArgumentTypeError("Provide specific text.")
    return s.strip()


def child(parent, name):
    """Keep outputs in the selected directory, including on machines with junctions."""
    target = parent / name
    if target.is_symlink() or target.resolve() != parent.resolve() / name:
        raise ValueError(f"Unexpected linked path {target}")
    return target


def read(obj):
    data = json.loads(obj.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("schema") != 1:
        raise ValueError(f"Unexpected record in {obj}")
    return data


def save(path, data):
    payload = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False, encoding="utf-8",
                                     newline="\n") as tmp:
        try:
            tmp.write(payload)
            tmp.close()
            os.replace(tmp.name, path)
        finally:
            tmp.close()
            Path(tmp.name).unlink(missing_ok=True)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def review_file(folder, name):
    # Limit previews to a single directly owned file. No URLs or arbitrary absolute paths.
    if not re.fullmatch(r"reviews/[A-Za-z0-9][A-Za-z0-9 _.-]*\.(mp4|webm|jpg|jpeg|png|webp)", name, re.I):
        raise ValueError("Use reviews/name.mp4 (or webm, jpg, jpeg, png, webp).")
    file = child(child(folder, "reviews"), name.split("/")[1])
    if not file.is_file() or not file.stat().st_size:
        raise ValueError("The review file is missing or empty.")
    return file


def inspect(folder, record):
    """Detect intervening edits and changed evidence. No inference about authorization."""
    token = hashlib.sha256()
    token.update(child(folder.parent.parent, "profile.json").read_bytes())
    shared = child(folder.parent.parent, "shared.md")
    if shared.exists():
        token.update(b"shared:" + hashlib.sha256(shared.read_bytes()).digest())
    token.update(child(folder, "episode.json").read_bytes())
    changes = []
    for stage in STAGES:
        p = child(folder, stage + ".md")
        value = digest(p)
        token.update(value.encode())
        decision = record["decisions"].get(stage)
        if decision and decision["note_sha256"] != value:
            changes.append(stage)
    preview = record.get("review")
    if preview:
        try:
            fingerprint = digest(review_file(folder, preview))
        except (OSError, ValueError):
            fingerprint = "missing"
        token.update(fingerprint.encode())
        if fingerprint != record.get("review_sha256"):
            changes.append("review")
    return token.hexdigest()[:20], changes


def snapshots(channel):
    html, md = board.render(channel), board.markdown(channel)
    save(child(channel, "board.html"), html)
    save(child(channel, "index.md"), md)
    return {"board": str(channel / "board.html"), "notes": str(channel / "index.md")}


def fresh_brief(folder, record):
    token, changes = inspect(folder, record)
    stage = record["stage"]
    profile_path = child(folder.parent.parent, "profile.json")
    return {**record, "folder": str(folder), "token": token, "changed": changes,
            "profile_path": str(profile_path), "profile": read(profile_path),
            "contract": str(KIT / "stages" / stage / "CONTEXT.md") if stage in STAGES else None,
            "note": str(folder / (stage + ".md")) if stage in STAGES else None}


def update(folder, rec, args):
    token, changes = inspect(folder, rec)
    if args.token != token:
        raise ValueError("Stale handoff. Run brief again and reconcile the latest work first.")
    old = rec["stage"]
    current = (*STAGES, "complete").index(old)
    if args.cmd == "revise":
        target = STAGES.index(args.stage)
        if target > current:
            raise ValueError("Cannot skip forward. Use advance for the current stage.")
        for changed in changes:
            if changed == "review" and target > STAGES.index("05-review"):
                raise ValueError("Reopen 05-review or earlier to reconcile changed media.")
            if changed in STAGES and STAGES.index(changed) < target:
                raise ValueError(f"Reopen {changed} or earlier to reconcile changed evidence.")
        for stage in STAGES[target:]:
            rec["decisions"].pop(stage, None)
        rec["stage"] = args.stage
        if target <= STAGES.index("05-review"):
            rec.pop("review", None)
            rec.pop("review_sha256", None)
    elif changes:
        raise ValueError("Changed evidence. Use revise at the earliest affected stage.")
    elif old == "complete":
        raise ValueError("Episode closed. Reopen it with revise first.")
    elif args.cmd == "advance":
        note = child(folder, old + ".md")
        if note.read_text(encoding="utf-8-sig").strip() in (
                "", (TEMPLATES / note.name).read_text(encoding="utf-8-sig").strip()):
            raise ValueError(f"Complete {old}.md first. A template cannot be evidence.")
        if old == "05-review" and (not rec.get("review") or
                                   Path(rec["review"]).suffix.lower() not in {".mp4", ".webm"}):
            raise ValueError("Attach a reviewed local video with note --review first.")
        rec["decisions"][old] = {"note_sha256": digest(note), "record": args.record,
                                 "time": now(), "review_sha256": rec.get("review_sha256")}
        rec["stage"] = (*STAGES, "complete")[current + 1]
    elif args.review:
        # A new preview after final review invalidates the previous decision.
        if current > STAGES.index("05-review"):
            raise ValueError("Reopen 05-review before replacing the reviewed cut.")
        rec["review_sha256"] = digest(review_file(folder, args.review))
        rec["review"] = args.review
    rec["revision"] += 1
    rec["updated"] = now()
    rec["next_action"] = args.next_action or GUIDE[rec["stage"]]
    rec["history"].append({"when": rec["updated"], "action": args.cmd, "from": old,
                           "to": rec["stage"], "record": args.record,
                           "revision": rec["revision"], "review_sha256": rec.get("review_sha256")})
    save(child(folder, "episode.json"), rec)


def artcraft_tools():
    """Check local file names only. The desktop app and CLI can be installed separately."""
    roots = []
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA")
        if base:
            roots.append(Path(base) / "Programs" / "ArtCraft")
        roots.append(Path.home() / "AppData" / "Local" / "Programs" / "ArtCraft")
    elif sys.platform == "darwin":
        roots = [Path("/Applications"), Path.home() / "Applications"]
    tools = {}
    for name in ("PhotoCraft", "EffectCraft", "FilmCraft"):
        app, cli = name.lower(), name.lower() + "-cli"
        gui_found, cli_found = bool(shutil.which(app)), bool(shutil.which(cli))
        for root in roots:
            if sys.platform == "win32":
                gui_found |= (root / name / (app + ".exe")).is_file()
                cli_found |= (root / name / (cli + ".exe")).is_file()
            elif sys.platform == "darwin":
                gui_found |= (root / (name + ".app")).is_dir()
        tools[name] = {"app_found": gui_found, "cli_found": cli_found}
    return tools


def run(args):
    if args.cmd == "doctor":
        return {"python": sys.version.split()[0], "workspace": str(args.root.expanduser().resolve()),
                "templates_missing": [s for s in STAGES if not (TEMPLATES / (s+".md")).is_file()],
                "optional_on_path": {s: bool(shutil.which(s)) for s in
                                      ("ffmpeg", "ffprobe", "git", "obsidian", "blender", "node")},
                "artcraft": artcraft_tools(),
                "fallback": "Use existing editors and plain notes. Detection only checks names. Verify tools and permissions before use.",
                "external_actions": "none"}
    root = args.root.expanduser().resolve()
    if root == KIT or KIT in root.parents:
        raise ValueError("Keep your private workspace outside the ChannelCraft repository.")
    if args.cmd == "list":
        return {"root": str(root), "channels": sorted(p.name for p in root.glob("*")
                if p.is_dir() and not p.is_symlink() and (p / "profile.json").is_file())}
    channel = child(root, args.channel)
    profile_path = child(channel, "profile.json")
    episodes = child(channel, "episodes")
    if args.cmd == "init":
        channel.mkdir(parents=True, exist_ok=False)
        episodes.mkdir()
        profile = dict(schema=1, channel=args.channel, name=args.name or args.channel,
                       audience=args.audience, promise=args.promise, style=args.style, format=args.format,
                       tools="plain notes + local board", publishing="manual", automation="off",
                       budget="No paid actions", creative_preferences="", exclusions="", created=now())
        save(profile_path, profile)
        return {"profile": str(profile_path), **snapshots(channel)}
    profile = read(profile_path)
    if profile.get("channel") != args.channel or profile.get("style") not in STYLES or profile.get("format") not in FORMATS:
        raise ValueError("Check channel identity, presentation and format.")
    if args.cmd == "board":
        return snapshots(channel)
    folder = child(episodes, args.episode)
    path = child(folder, "episode.json")
    if args.cmd == "start":
        drafts = {s: (TEMPLATES / (s + ".md")).read_text(encoding="utf-8") for s in STAGES}
        folder.mkdir()
        for sub in ("assets", "reviews"):
            (folder / sub).mkdir()
        for stage, text in drafts.items():
            save(folder / (stage + ".md"), text)
        rec = dict(schema=1, channel=args.channel, slug=args.episode, idea=args.idea,
                   title=args.title or args.idea, style=args.style or profile["style"],
                   format=args.format or profile["format"], stage=STAGES[0],
                   revision=1, updated=now(), history=[], decisions={}, next_action=GUIDE[STAGES[0]])
        save(path, rec)
    else:
        rec = read(path)
        if rec["channel"] != args.channel or rec["slug"] != args.episode or rec["stage"] not in GUIDE:
            raise ValueError("Episode identity or stage mismatch.")
        if args.cmd == "brief":
            return fresh_brief(folder, rec)
        update(folder, rec, args)
    result = fresh_brief(folder, rec)
    result.update(snapshots(channel))
    return result


def cli():
    if __package__:
        from . import chats
    else:
        import chats
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="Private work folder outside this kit.")
    commands = ap.add_subparsers(dest="cmd", required=True)
    commands.add_parser("doctor", help="Look for optional binaries locally.")
    commands.add_parser("list", help="Show local channel folders.")
    for name in ("init", "board", "start", "brief", "note", "advance", "revise"):
        command = commands.add_parser(name)
        command.add_argument("channel", type=slug)
        if name not in ("init", "board"):
            command.add_argument("episode", type=slug)
        if name in ("init", "start"):
            command.add_argument("--style", choices=STYLES, required=name == "init")
            command.add_argument("--format", choices=FORMATS, required=name == "init")
        if name == "init":
            command.add_argument("--name", type=content)
            command.add_argument("--audience", required=True, type=content)
            command.add_argument("--promise", required=True, type=content)
        if name == "start":
            chats.request_options(command)
            command.add_argument("--idea", required=True, type=content)
            command.add_argument("--title", type=content)
        if name in ("note", "advance", "revise"):
            command.add_argument("--token", required=True, help="Current brief token after editing notes.")
            command.add_argument("--record", required=True, type=content, help="Evidence or human decision.")
            command.add_argument("--next-action", type=content, required=name == "note")
        if name == "note":
            command.add_argument("--review", help="A local path relative to this episode, e.g. reviews/cut1.mp4")
        if name == "revise":
            command.add_argument("--stage", choices=STAGES, required=True)
    try:
        args = ap.parse_args()
        if args.cmd == "start" and (args.chat_project or args.chat_projectless):
            chats.require_hq(args.root.expanduser().absolute(), args.channel)
        result = run(args)
        if args.cmd == "start":
            chats.route(args, result, "production/" + args.episode)
    except (KeyError, OSError, TypeError, ValueError) as exc:
        ap.exit(1, f"Check the workspace before retrying. {exc}\n")
    print(json.dumps(result, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    cli()
