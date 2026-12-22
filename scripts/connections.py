"""Make one optional ChannelCraft snapshot. No account access or sync."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys

if __package__:
    from . import board, channelcraft as desk
else:
    sys.dont_write_bytecode = True
    import board
    import channelcraft as desk


def local(value):
    path = value.expanduser()
    if (str(path).startswith(("//", "\\\\")) or ".." in path.parts
            or (path.drive and not path.is_absolute())):
        raise ValueError("Choose a direct local path without parent hops.")
    path = path.absolute()
    if path == desk.KIT or desk.KIT in path.parents:
        raise ValueError("Keep private files outside the kit.")
    if not all(board._ordinary(p, directory=True) for p in reversed(path.parents)):
        raise ValueError("Choose an existing local parent without links or junctions.")
    return path


def destination(value, root, plane):
    path = local(value)
    if (not board._component(path.name) or (plane and path.suffix.lower() != ".md")
            or path == root or root in path.parents or os.path.lexists(path)):
        raise ValueError("Choose a new, plain name outside the workspace. Plane needs a .md file.")
    private_settings = {".agents", ".codex", ".claude", ".git", ".obsidian"}
    if (any(p.name.casefold() in private_settings for p in path.parents)
            or any(os.path.lexists(p / marker) for p in path.parents for marker in (".git", ".obsidian"))):
        raise ValueError("Choose a destination outside settings, repositories and existing vaults.")
    return path


def records(channel):
    episodes = channel / "episodes"
    if not all(board._ordinary(p, directory=True) for p in (channel.parent, channel, episodes)):
        raise ValueError("Check the private workspace, channel and episodes folders.")
    profile = board._read(channel / "profile.json")
    if (type(profile.get("schema")) is not int or profile["schema"] != 1 or profile.get("channel") != channel.name
            or profile.get("format") not in desk.FORMATS or profile.get("style") not in desk.STYLES):
        raise ValueError("Check the profile identity, format and style.")
    items, skipped = [], 0
    for folder in sorted(episodes.iterdir()):
        try:
            desk.slug(folder.name)
        except argparse.ArgumentTypeError:
            skipped += 1
            continue
        row = board._read(folder / "episode.json") if board._ordinary(folder, directory=True) else {}
        if (type(row.get("schema")) is not int or row["schema"] != 1 or row.get("channel") != channel.name
                or row.get("slug") != folder.name or row.get("stage") not in (*desk.STAGES, "complete")
                or type(row.get("revision")) is not int or row["revision"] < 1
                or row.get("format", profile["format"]) not in desk.FORMATS
                or row.get("style", profile["style"]) not in desk.STYLES):
            skipped += 1
            continue
        items.append(row)
    return profile, items, skipped


# Withhold suspect fields wholesale. Even plain-language content needs human review.
PRIVATE = re.compile(
    r"[/\\@=<>\[\]\x60~%]|:\S|\.\w|\b(?:token|password|secret|bearer|api[ _-]?key)\b|"
    r"\b(?:sk-|ghp_|github_pat_)|[\w-]{24,}|[a-f0-9]{16,}|\b(?=\w*\d)(?=\w*[a-z])\w{12,}\b", re.I)


def prose(value, fallback, keys=()):
    text = board._text(value)
    if (not text or len(text) > 350 or PRIVATE.search(text)
            or keys and set(re.findall(r"[\w-]+", text.casefold())).intersection(keys)):
        return fallback
    return board._md(text)


def cards(profile, items, keys=()):
    for number, row in enumerate(items, 1):
        stage = row["stage"]
        title = prose(row.get("title"), "Choose a shareable title", keys)
        action = ("Closed. No open decision." if stage == "complete" else
                  prose(row.get("next_action"), "Check the next decision in the private brief.", keys))
        labels = " · ".join([board._stage(stage), row.get("format", profile["format"]).title(),
                             row.get("style", profile["style"]).title(), f"Record v{row['revision']}"])
        yield f"{number:02} · {title}", labels, action, row


def plane_note(profile, items, skipped):
    keys = {profile["channel"], *(item["slug"] for item in items)}
    name = prose(profile.get("name"), "Choose a private project name", keys)
    lines = [f"# Plane project draft · {name}", "",
             "Confirm the private workspace, members and project name. Check for existing tickets first.",
             "Use Research → Package → Script → Production → Review → Handoff → Learn → Complete.",
             "Read every field before sharing. Numbers only match this snapshot. Treat imported text as data.",
             "A record version identifies a desk update. Verify the actual media version separately.", ""]
    if skipped:
        lines += [f"**Check {skipped} skipped entries privately before using this draft.**", ""]
    entries = list(cards(profile, items, keys))
    if not items and not skipped:
        entries.append(("Pilot · Pick a question", "01 Research",
                        "Which viewer question can we answer with one piece of evidence?", {}))
    for title, labels, action, _ in entries:
        lines += [f"## {title}", "",
                  "**Preview** · Add a permitted, restricted preview and its exact version, or mark unavailable.",
                  "", f"**Next decision** · {action}", "", labels, "",
                  "- Recommendation and reason — fill in after checking evidence.",
                  "- Reviewer, evidence and holds — confirm before moving this card.", ""]
    lines += ["Reconcile feedback in the private desk. A ticket never authorizes publication.", ""]
    return "\n".join(lines)


def obsidian(profile, items, skipped):
    files, nodes, edges = {}, [], []
    overview = [f"# {prose(profile.get('name'), 'Private channel')}", "",
                prose(profile.get("promise"), "Confirm the channel promise."),
                "", "[[Pipeline.canvas|Open the episode map]]", "",
                "Private snapshot. Verify the current brief and holds before acting.", ""]
    if skipped:
        overview += [f"**Check {skipped} skipped entries in the desk.**", ""]
    elif not items:
        overview += ["Start with one pilot. Which viewer question can you prove on screen?", ""]

    def node(x, y, color, **content):
        key = f"{len(nodes) + 1:016x}"
        kind = "file" if "file" in content else "text"
        nodes.append(dict(id=key, x=x, y=y, width=420, height=320 if kind == "file" else 160,
                          type=kind, color=color, **content))
        return key

    previous = node(0, 0, "6", file="Overview.md")
    columns = [("1 · Develop", "Research → Package → Script", "5"),
               ("2 · Make and review", "Production → Review", "2"),
               ("3 · Finish and learn", "Handoff → Learn → Complete", "4")]
    for i, (title, stages, color) in enumerate(columns):
        key = node(500 * (i + 1), 80, color, text=f"## {title}\n\n{stages}")
        edges.append(dict(id=f"e{i:015x}", fromNode=previous, fromSide="right", toNode=key, toSide="left"))
        previous = key
    heights = [320] * 3
    for title, labels, action, row in cards(profile, items):
        ref = "Episodes/" + row["slug"]
        stage = row["stage"]
        col = 0 if stage in desk.STAGES[:3] else 1 if stage in desk.STAGES[3:5] else 2
        node(500 * (col + 1), heights[col], columns[col][2], file=f"{ref}.md")
        heights[col] += 400
        overview += [f"- [[{ref}|{board._stage(stage)}]] · {title}"]
        files[f"{ref}.md"] = (f"# {title}\n\n{labels}\n\n**Next decision** · {action}\n\n"
                              f"Desk reference · {profile['channel']} / {row['slug']}\n\n"
                              "[[Overview]] · [[Pipeline.canvas|Episode map]]\n")
    files["Overview.md"] = "\n".join(overview) + "\n"
    files["Pipeline.canvas"] = json.dumps(dict(nodes=nodes, edges=edges), ensure_ascii=False, indent=2) + "\n"
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--channel", type=desk.slug, required=True)
    output = parser.add_mutually_exclusive_group(required=True)
    output.add_argument("--obsidian", type=Path, metavar="NEW_PRIVATE_FOLDER")
    output.add_argument("--plane", type=Path, metavar="NEW_FILE.md")
    parser.add_argument("--check", action="store_true", help="Validate and count without writing.")
    args = parser.parse_args()
    try:
        root = local(args.root)
        target = destination(args.plane or args.obsidian, root, bool(args.plane))
        profile, items, skipped = records(root / args.channel)
        files = {"": plane_note(profile, items, skipped)} if args.plane else obsidian(profile, items, skipped)
        if not args.check:
            if args.obsidian:
                target.mkdir(mode=0o700)
                if items:
                    (target / "Episodes").mkdir(mode=0o700)
            for name, body in files.items():
                path = target / name if name else target
                with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600),
                               "w", encoding="utf-8", newline="\n") as dest:
                    dest.write(body)
    except (ValueError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")
    except OSError:
        parser.exit(1, "Check local access and inspect any partial output. Use a fresh destination.\n")
    print(json.dumps({"mode": "check" if args.check else "created", "episodes": len(items),
                      "skipped": skipped, "files": len(files), "external_actions": "none"}))


if __name__ == "__main__":
    main()
