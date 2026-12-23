"""Build a fresh private handoff from one desk without rendering or writing anything."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import unicodedata

if __package__:
    from . import channelcraft as desk, onboard
    from .thread_registry import parse_slot, read_record, slug
else:
    import channelcraft as desk
    import onboard
    from thread_registry import parse_slot, read_record, slug


INVENTORY_LIMIT = 12


def _required(path, *, directory=False):
    if not onboard.ordinary(path, directory=directory):
        raise ValueError(f"Missing required desk item: {path.name}")
    return path


def _text(row, field, limit=320):
    value = row.get(field)
    if not isinstance(value, str) or not value.strip() or any(
            unicodedata.category(c) in ("Cc", "Cs") and c not in "\r\n\t" for c in value):
        raise ValueError(f"Check the desk field {field}.")
    value = " ".join(value.split())
    return value if len(value) <= limit else value[:limit - 1] + "…"


def _profile(data, role):
    if data.get("automation") != "off" or data.get("publishing") != "manual":
        raise ValueError("Check the profile. Automation must be off and publishing manual.")
    view = {key: _text(data, key) for key in ("name", "audience", "promise", "style", "format")}
    provisional = data.get("provisional", {})
    if not isinstance(provisional, dict) or any(
            key not in ("style", "format") or value != data[key] for key, value in provisional.items()):
        raise ValueError("Check the provisional channel defaults.")
    view["provisional"] = provisional
    if role != "operations":
        for key in ("budget", "tools", "creative_preferences", "exclusions"):
            if data.get(key):
                view[key] = _text(data, key)
    return view


def _episode(folder, channel):
    _required(folder, directory=True)
    row = read_record(folder / "episode.json", channel)
    if (row.get("slug") != folder.name or row.get("stage") not in (*desk.STAGES, "complete")
            or type(row.get("revision")) is not int or row["revision"] < 1):
        raise ValueError("Check the episode identity, stage and revision.")
    return row


def _production(folder, row, files, hashes):
    # Preflight all files the desk inspects, including hard links and Windows junctions.
    for stage in desk.STAGES:
        _required(folder / (stage + ".md"))
    review, preview = row.get("review"), None
    if review is not None:
        if (not isinstance(review, str) or not re.fullmatch(
                r"reviews/[A-Za-z0-9][A-Za-z0-9 _.-]*\.(mp4|webm|jpg|jpeg|png|webp)", review, re.I)
                or not desk.board._component(review.split("/")[1])):
            raise ValueError("Check the local review path.")
        # The desk always resolves the literal lowercase directory, even on POSIX.
        path = folder / "reviews" / review.split("/")[1]
        if (onboard.ordinary(path.parent) and onboard.ordinary(path, directory=False)
                and path.stat().st_size):
            preview = path
    try:
        fresh = desk.fresh_brief(folder, row)
    except (AttributeError, KeyError, TypeError) as exc:
        raise ValueError("Check the episode decisions and evidence.") from exc
    files["episode"] = str(folder / "episode.json")
    hashes["desk"] = fresh["token"]
    if fresh["contract"]:
        contract = Path(fresh["contract"])
        _required(contract.parent.parent, directory=True)
        _required(contract.parent, directory=True)
        hashes["contract"] = desk.digest(_required(contract))
        files.update(contract=str(contract), note=fresh["note"])
    if review and "review" not in fresh["changed"]:
        if preview is None or row.get("review_sha256") == "missing":
            raise ValueError("Check the attached review and its fingerprint.")
        files["preview"] = str(preview)
    brief = {k: fresh[k] for k in ("slug", "stage", "revision", "style", "format", "token",
                                   "changed", "contract", "note")}
    brief.update(title=_text(row, "title"), idea=_text(row, "idea"), updated=_text(row, "updated"),
                 next_action=_text(row, "next_action", 640), preview=files.get("preview"))
    history = row.get("history")
    if history:
        if not isinstance(history, list) or not isinstance(history[-1], dict):
            raise ValueError("Check the episode history.")
        brief["latest_record"] = _text(history[-1], "record", 640)
    return brief


def _inventory(episodes, channel, role, hashes):
    # Inventory only. Never open the working sheets or media to build a channel overview.
    items = []
    for folder in sorted(episodes.iterdir()):
        try:
            slug(folder.name)
        except ValueError:
            continue
        row = _episode(folder, channel)
        hashes["episode/" + folder.name] = desk.digest(folder / "episode.json")
        item = {k: row[k] for k in ("slug", "stage", "revision")}
        item.update(title=_text(row, "title", 160), updated=_text(row, "updated"))
        if role == "hq" and row["stage"] != "complete":
            item["next_action"] = _text(row, "next_action", 240)
        items.append(item)
    items.sort(key=lambda item: item["updated"], reverse=True)
    items.sort(key=lambda item: item["stage"] == "complete")
    return dict(episodes=items[:INVENTORY_LIMIT], episode_count=len(items),
                episodes_omitted=max(0, len(items) - INVENTORY_LIMIT))


def get(root: Path, channel: str, slot: str) -> dict:
    """Read ROOT/channels. Only brief.token is a desk update token."""
    role, episode = parse_slot(slot)
    slug(channel)
    root = Path(root).expanduser()
    if not root.is_absolute() or root.name != "channels" or ".." in root.parts:
        raise ValueError("Use the absolute path to this workspace's channels folder.")
    folder = onboard.local_path(root / channel, workspace=True)
    profile = _profile(read_record(folder / "profile.json", channel), role)
    episodes = _required(folder / "episodes", directory=True)
    sources = {"profile": "profile.json", "shared": "shared.md"}
    if role != "production":
        sources["operations"] = "operations.md"
    if role == "hq":
        sources.update(hq="HQ.md", pitches="pitches.md")
    files, hashes = {}, {}
    for key, name in sources.items():
        path = folder / name
        if onboard.ordinary(path, directory=False):
            files[key] = str(path)
            hashes[key] = desk.digest(path)
    result = dict(channel=channel, slot=slot, role=role, episode=episode, profile=profile,
                  files=files, changed=[], autopilot="off")
    if episode:
        target = episodes / episode
        brief = _production(target, _episode(target, channel), files, hashes)
        result.update(brief=brief, changed=brief["changed"])
    else:
        result.update(_inventory(episodes, channel, role, hashes))
    payload = json.dumps([str(folder), slot, hashes], sort_keys=True).encode("utf-8")
    result["token"] = hashlib.sha256(payload).hexdigest()[:20]
    return result
