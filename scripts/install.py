"""Create a private ChannelCraft project in a new local folder. Python 3.10+."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory
import time


KIT = Path(__file__).resolve().parents[1]
SKILL = ".agents/skills/channelcraft"
MANIFEST = ".channelcraft-install.json"
STAGES = ("01-research", "02-package", "03-script", "04-production", "05-review",
          "06-handoff", "07-learn")

# Release contents only. Never scan the checkout for other things to install.
FILES = (
    "README.md", "START.md", "SKILL.md", "CONTEXT.md", "AGENTS.md", "CLAUDE.md",
    "agents/openai.yaml", "templates/manual.md",
    *(f"stages/{stage}/CONTEXT.md" for stage in STAGES),
    *(f"templates/episode/{stage}.md" for stage in STAGES),
    "scripts/__init__.py", "scripts/board.py", "scripts/channelcraft.py",
    "scripts/compare.py", "scripts/connections.py", "scripts/install.py", "scripts/discover.py",
    "scripts/media_check.py", "scripts/onboard.py", "scripts/present.py",
    "scripts/chats.py", "scripts/chat_brief.py", "scripts/thread_registry.py",
    "docs/chats.md", "docs/roles.md", "templates/channel/shared.md", "templates/channel/operations.md",
    "docs/desk.md", "docs/integrations.md", "docs/listening.md", "docs/research.md",
    "docs/discovery.md", "docs/phase0.md", "setup/shortlist.html",
    "docs/scope.md", "docs/board.png", "docs/planner.png", "docs/shortlist.png",
    "setup/start.html", "setup/advanced.html", "setup/onboarding.html",
    "setup/questionnaire.md", "setup/tools.md",
    "examples/observations.csv", "examples/pilot.md",
)

ROUTING = f"""# Private ChannelCraft workspace

For channel work, read [ChannelCraft]({SKILL}/SKILL.md) and follow its
[route map]({SKILL}/CONTEXT.md). Opening the folder starts no work.
For an assigned role, start with [the role guide]({SKILL}/docs/roles.md) and refresh the saved brief.
For dedicated chats follow [sidebar setup]({SKILL}/docs/chats.md) at onboarding and pilot selection.
Only HQ executes a user-requested chat handoff. Keep automation off and publishing manual.
For a new channel, use [the starter]({SKILL}/START.md) or open [the planner](START.html).
For “ChannelCraft discovery” or “ChannelCraft choice”, follow [Phase 0]({SKILL}/docs/phase0.md).
Keep comparisons in this project's discovery/ folder. Wait for a choice before creating a channel.

Keep channel and episode files in `channels/`, separate from the installed kit. From this folder,
run `python -B {SKILL}/scripts/channelcraft.py --root channels list`.
Pass this folder as `--workspace` to Phase 0. For the desk, pass the absolute path to this workspace's
`channels/` as `--root` for both onboarding and the desk. To resume, replace `list` with
`brief CHANNEL EPISODE` and check the latest request, evidence and holds.
If there is no episode yet, read the chosen channel's HQ.md and pitches.md when present.
Never infer permission to install, connect, spend, schedule, upload or publish.
""".encode("utf-8")


def plain(path: Path) -> os.stat_result:
    """lstat also exposes junctions on Python versions before Path.is_junction."""
    info = path.lstat()
    if (stat.S_ISLNK(info.st_mode) or
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError(f"Refusing a linked path: {path}")
    return info


def directory(path: Path) -> None:
    if not stat.S_ISDIR(plain(path).st_mode):
        raise ValueError(f"Expected a local directory: {path}")


def checked_file(root: Path, name: str, expected: bytes | None = None) -> bytes:
    relative = Path(name)
    for parent in reversed(relative.parents):
        directory(root / parent)
    path = root / relative
    info = plain(path)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError(f"Expected a regular, unlinked file: {path}")
    if expected is None:
        if not info.st_size or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_HIDDEN:
            raise ValueError(f"Empty or hidden kit file: {path}")
    elif info.st_size != len(expected) or path.read_bytes() != expected:
        raise ValueError(f"Different kit version or local changes at {path}. Choose a new folder.")
    else:
        return expected
    return path.read_bytes()


def payload() -> dict[str, bytes]:
    files = {f"{SKILL}/{name}": checked_file(KIT, name) for name in FILES}
    files.update({"AGENTS.md": ROUTING, "CLAUDE.md": ROUTING,
                  "START.html": files[f"{SKILL}/setup/start.html"]})
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    record = {"schema": 1, "files": hashes}
    files[MANIFEST] = (json.dumps(record, sort_keys=True, indent=2) + "\n").encode("utf-8")
    return files


def destination(dest: Path) -> tuple[Path, Path | None]:
    """Find the first absent component so even nested installs can be staged."""
    dest = dest.expanduser()
    if str(dest).startswith(("\\\\", "//")):
        raise ValueError("Choose a local destination.")
    root = Path(os.path.abspath(dest))
    if os.name == "nt" and (root.drive.startswith("\\\\") or any(
            p.endswith((" ", ".")) or ":" in p or Path(p).is_reserved() for p in root.parts[1:])):
        raise ValueError("Choose a valid local Windows folder name.")
    if any(p.casefold() in {".agents", ".codex", ".claude"} for p in root.parts):
        raise ValueError("Choose a private project folder outside agent settings.")
    first_missing = None
    for folder in (*reversed(root.parents), root):
        try:
            directory(folder)
        except FileNotFoundError:
            first_missing = folder
            break
        if os.path.lexists(folder / ".git"):
            raise ValueError("Keep private work outside Git repositories.")
    canonical = root.resolve()
    if canonical == KIT or KIT in canonical.parents or (
            canonical in KIT.parents and canonical / SKILL != KIT):
        raise ValueError("Choose a new folder outside the ChannelCraft source.")
    return root, first_missing


def verify(root: Path, files: dict[str, bytes]) -> None:
    # Check only known paths. Never trust paths supplied by a local manifest.
    try:
        checked_file(root, MANIFEST, files[MANIFEST])
    except FileNotFoundError:
        raise ValueError(f"Destination already exists. Choose a new folder outside {root}.") from None
    directory(root / "channels")
    for name, data in files.items():
        if name != MANIFEST:
            checked_file(root, name, data)


def install(dest: Path, check: bool = False) -> dict:
    root, missing = destination(dest)
    files = payload()
    if missing is None:
        verify(root, files)
        status = "unchanged"
    elif check:
        status = "ready"
    else:
        # A failed write leaves no partial workspace. Stage on the same filesystem.
        with TemporaryDirectory(dir=missing.parent, prefix=".cc-") as scratch:
            tree = Path(scratch) / "new"
            tree.mkdir(mode=0o700)
            staged = tree / root.relative_to(missing)
            staged.mkdir(parents=True, mode=0o700, exist_ok=True)
            (staged / "channels").mkdir(mode=0o700)
            for name, data in files.items():
                path = staged / name
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as stream:
                    stream.write(data)
            verify(staged, files)
            # Windows can briefly hold a new file open. Recheck the destination
            # on every attempt, and never merge with another installation.
            delays = (0, 0.08, 0.25, 0.6)
            for attempt, delay in enumerate(delays, 1):
                if delay:
                    time.sleep(delay)
                    verify(staged, files)
                if destination(root) != (root, missing):
                    raise ValueError("Destination changed during setup. Choose a new folder.")
                try:
                    tree.rename(missing)
                    break
                except PermissionError as exc:
                    if getattr(exc, "winerror", None) not in (5, 32) or attempt == len(delays):
                        raise
        status = "installed"
    kit = root / SKILL
    return {"status": status, "check": check, "external_actions": "none",
            "root": str(root), "kit": str(kit),
            "skill": str(kit / "SKILL.md"), "channels": str(root / "channels"),
            "planner": str(root / "START.html"), "manifest": str(root / MANIFEST),
            "onboard": str(kit / "scripts/onboard.py"), "desk": str(kit / "scripts/channelcraft.py")}


def cli() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--dest", type=Path, required=True, help="New project folder outside this kit.")
    parser.add_argument("--check", action="store_true", help="Validate the plan without writing files.")
    args = parser.parse_args()
    try:
        result = install(args.dest, args.check)
    except (OSError, RuntimeError, ValueError) as exc:
        print(json.dumps({"status": "error", "error": str(exc)}), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(cli())
