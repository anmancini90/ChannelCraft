"""Prepare the in-chat card or verify the offline copy. No browser, network or user data."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import os
import stat
import tempfile


KIT = Path(__file__).resolve().parents[1]
FRAGMENT = KIT / "setup" / "onboarding.html"
OFFLINE = KIT / "setup" / "start.html"
TOP = """<!doctype html>
<html lang="en" data-channelcraft-local>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; connect-src 'none'">
<title>Start a channel · ChannelCraft</title>
<style>
  body{margin:0;padding:clamp(10px,7vw,86px) 0;background:light-dark(#edf2ec,#10211f);color:light-dark(#153a32,#faf8f1)}
  button,summary{cursor:pointer}button:disabled{cursor:default}
  .cc-offline{font:14px/1.5 system-ui;text-align:center;padding:8px 22px}
</style>
</head>
<body>
<noscript><p class="cc-offline">Enable JavaScript or tell your agent your channel idea in one sentence.</p></noscript>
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


def inline(directory):
    target = Path(os.path.abspath(directory.expanduser()))
    if not target.is_dir() or target.drive.startswith("\\\\"):
        raise ValueError("Supply the current chat's existing local visualization or output directory.")
    for part in (*reversed(target.parents), target):
        info = part.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Use a local directory without links.")
    if target == KIT or KIT in target.parents:
        raise ValueError("Choose a chat output directory outside the source kit.")
    raw = source()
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
    commands.add_argument("--check", action="store_true", help="Check that the offline planner is current.")
    commands.add_argument("--build-browser", action="store_true", help="For maintainers. Regenerate setup/start.html.")
    args = parser.parse_args()
    try:
        if args.inline:
            print(json.dumps({"fragment": inline(args.inline), "mode": "inline"}))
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
