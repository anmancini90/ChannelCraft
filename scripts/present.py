"""Render a blank planner or a verified private shortlist without network calls."""
from __future__ import annotations

import argparse
from base64 import b64encode
import json
from pathlib import Path
import os
import stat
import tempfile


KIT = Path(__file__).resolve().parents[1]
FRAGMENT = KIT / "setup" / "onboarding.html"
OFFLINE = KIT / "setup" / "start.html"
SHORTLIST = KIT / "setup" / "shortlist.html"
TOP = """<!doctype html>
<html lang="en" data-channelcraft-local>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'; connect-src 'none'">
<title>Start a channel · ChannelCraft</title>
<style>
  body{margin:0;padding:clamp(10px,7vw,86px) 0;background:light-dark(#edf2ec,#10211f);color:light-dark(#153a32,#faf8f1)}
  button,summary{cursor:pointer}button:disabled{cursor:default}
  .cc-offline{font:14px/1.5 system-ui;text-align:center;padding:8px 22px}
</style>
</head>
<body>
<noscript><p class="cc-offline">Enable JavaScript or ask your agent to help you choose a niche.</p></noscript>
"""
END = """<p class="cc-offline">Offline planner · Save or copy your brief before closing.</p>
</body>
</html>
"""


def source():
    raw = FRAGMENT.read_text(encoding="utf-8")
    if not raw.startswith('<div ') or '<!doctype' in raw.lower() or len(raw.encode()) >= 1_000_000:
        raise ValueError("Missing or invalid onboarding card.")
    return raw


def browser():
    return TOP + source().rstrip() + "\n" + END


def shortlist(workspace, identifier, revision, thumbnails=False):
    if __package__:
        from . import discover
    else:
        import discover
    report = discover.load_report(workspace, identifier, revision)
    # Only the route is relevant in the UI. Exclude the raw personal brief.
    report["request"] = {"route": report["request"]["route"]}
    template = SHORTLIST.read_text(encoding="utf-8")
    if template.count("__CC_REPORT__") != 1:
        raise ValueError("Check the shortlist template.")

    def render():
        payload = json.dumps(report, ensure_ascii=False, separators=(",", ":"))
        # Never let titles or other external text close the JSON script block.
        return template.replace("__CC_REPORT__", payload.replace("<", "\\u003c"))

    remaining = 990_000 - len(render().encode())
    if remaining < 0:
        raise ValueError("Use fewer, shorter examples in this comparison.")
    if thumbnails:
        directory = discover.directory(workspace, identifier) / "thumbs"
        if discover.onboard.ordinary(directory):
            # Give the first example of every direction priority. No links, URL loading or SVG.
            rows = [o["evidence"] for o in report["options"]]
            for i in range(max(map(len, rows))):
                for group in rows:
                    if i >= len(group):
                        continue
                    row = group[i]
                    key, _ = discover.video_link(row["url"])
                    path = directory / (key + ".jpg")
                    if not discover.onboard.ordinary(path, directory=False):
                        continue
                    with path.open("rb") as stream:
                        data = stream.read(48_001)
                    if (len(data) > 48_000 or not data.startswith(b"\xff\xd8\xff")
                            or not data.endswith(b"\xff\xd9")):
                        continue
                    uri = "data:image/jpeg;base64," + b64encode(data).decode("ascii")
                    cost = len(uri) + 20
                    if cost <= remaining:
                        row["thumbnail"] = uri
                        remaining -= cost
    return render()


def inline(directory, raw=None, *, standalone=False, dedicated=False):
    target = Path(os.path.abspath(directory.expanduser()))
    if not target.is_dir() or target.drive.startswith("\\\\"):
        raise ValueError("Supply the current chat's existing local visualization or output directory.")
    for part in (*reversed(target.parents), target):
        info = part.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Use a local directory without links.")
    if target == KIT or KIT in target.parents:
        raise ValueError("Choose a chat output directory outside the source kit.")
    if raw is None:
        raw = source()
    if dedicated:
        raw = raw.replace("<div ", '<div data-cc-chats="dedicated" ', 1)
    if len(raw.encode()) >= 1_000_000:
        raise ValueError("Reduce the comparison before rendering.")
    if standalone:
        raw = TOP.replace("Start a channel", "Compare directions") + raw + "\n</body>\n</html>\n"
    with tempfile.NamedTemporaryFile(mode="w", prefix="channelcraft-", suffix=".html",
                                     dir=target, encoding="utf-8", newline="\n", delete=False) as f:
        f.write(raw)
        path = Path(f.name)
    if path.read_text(encoding="utf-8") != raw:
        raise ValueError("Incomplete card. Do not display.")
    return path.as_posix()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_mutually_exclusive_group(required=True)
    commands.add_argument("--inline", type=Path, metavar="CHAT_OUTPUT_DIR",
                          help="Write a fresh, unfilled HTML fragment for the host's inline renderer.")
    commands.add_argument("--browser", type=Path, metavar="PRIVATE_DIR",
                          help="Write a standalone local comparison in a private output directory.")
    parser.add_argument("--workspace", type=Path, help="Private installed workspace for a shortlist.")
    parser.add_argument("--id", help="Discovery ID.")
    parser.add_argument("--revision", help="Latest comparison revision.")
    parser.add_argument("--thumbnails", action="store_true", help="Embed approved local JPEG previews.")
    parser.add_argument("--dedicated", action="store_true",
                        help="Preselect dedicated chats only at the creator's request.")
    commands.add_argument("--check", action="store_true", help="Check that the offline planner is current.")
    commands.add_argument("--build-browser", action="store_true", help="For maintainers. Regenerate setup/start.html.")
    args = parser.parse_args()
    try:
        if args.workspace or args.id or args.revision or args.browser or args.thumbnails:
            if not ((args.inline or args.browser) and args.workspace and args.id and args.revision):
                raise ValueError("A comparison requires --workspace, --id, --revision and --inline or --browser.")
            raw = shortlist(args.workspace, args.id, args.revision, args.thumbnails)
            path = inline(args.inline or args.browser, raw, standalone=bool(args.browser), dedicated=args.dedicated)
            print(json.dumps({"mode": "browser", "path": path} if args.browser else
                             {"fragment": path, "mode": "inline"}))
        elif args.inline:
            print(json.dumps({"fragment": inline(args.inline, dedicated=args.dedicated), "mode": "inline"}))
        else:
            html = browser()
            if args.build_browser:
                if OFFLINE.is_symlink():
                    raise ValueError("Refusing a linked browser file.")
                OFFLINE.write_text(html, encoding="utf-8", newline="\n")
            if OFFLINE.read_text(encoding="utf-8") != html:
                raise ValueError("Rebuild the offline planner from setup/onboarding.html.")
            print(json.dumps({"mode": "offline", "status": "current"}))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Cannot prepare ChannelCraft. {exc}\n")


if __name__ == "__main__":
    main()
