"""Workspace-local conversation references. Only the host can verify or open a thread."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import errno
import json
import os
from pathlib import Path
import re
import secrets
import tempfile
import time

if __package__:
    from . import onboard
else:
    import onboard


REGISTRY = ".channelcraft-threads.json"
LOCK = ".channelcraft-threads.lock"


def slug(value: str) -> str:
    try:
        return onboard.desk.slug(value)
    except (TypeError, argparse.ArgumentTypeError):
        raise ValueError("Use a valid channel or episode slug.") from None


def parse_slot(slot: str) -> tuple[str, str | None]:
    if slot in ("hq", "operations"):
        return slot, None
    if isinstance(slot, str) and slot.startswith("production/"):
        return "production", slug(slot.split("/", 1)[1])
    raise ValueError("Use hq, operations or production/EPISODE.")


def read_record(path: Path, channel: str | None = None) -> dict:
    """Read a schema 1 file under an already checked local directory."""
    if not onboard.ordinary(path, directory=False):
        raise ValueError(f"Missing {path.name}. Check the selected workspace.")
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=onboard.unique_keys)
    except (ValueError, RecursionError):
        raise ValueError(f"Invalid or duplicate fields in {path.name}.") from None
    if not isinstance(data, dict) or type(data.get("schema")) is not int or data["schema"] != 1:
        raise ValueError(f"Expected schema 1 in {path.name}.")
    if channel is not None and (data.get("channel") != channel or data.get("style") not in onboard.desk.STYLES
                                or data.get("format") not in onboard.desk.FORMATS):
        raise ValueError("Check the desk identity, style and format.")
    return data


def _workspace(root, channel, slot="hq"):
    root = Path(root)
    if not root.is_absolute() or root.name != "channels" or ".." in root.parts:
        raise ValueError("Use the absolute path to this workspace's channels folder.")
    folder = onboard.local_path(root / slug(channel), workspace=True)
    read_record(folder / "profile.json", channel)
    _, episode = parse_slot(slot)
    if episode:
        directory = onboard.local_path(folder / "episodes" / episode, workspace=True)
        data = read_record(directory / "episode.json", channel)
        if (data.get("slug") != episode
                or type(data.get("revision")) is not int or data["revision"] < 1
                or data.get("stage") not in (*onboard.desk.STAGES, "complete")):
            raise ValueError("Check the started episode's identity, revision and stage.")
    return root.parent


def _thread_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value):
        raise ValueError("Use a verified thread ID with 1–128 letters, digits, hyphens or underscores.")


def _validate(channels):
    """Validate the entire index before using or replacing any part of it."""
    tickets, ids = set(), set()
    if not isinstance(channels, dict):
        raise ValueError("Invalid channel index.")
    for channel, slots in channels.items():
        slug(channel)
        if not isinstance(slots, dict) or "hq" not in slots:
            raise ValueError("Every registered channel needs a bound HQ.")
        for slot, record in slots.items():
            parse_slot(slot)
            state = record.get("state") if isinstance(record, dict) else None
            if state not in ("bound", "pending") or (slot == "hq" and state != "bound"):
                raise ValueError("Invalid conversation state.")
            fields = {"state", "ticket", "thread_id"} if state == "bound" else {"state", "ticket"}
            if set(record) != fields:
                raise ValueError("Invalid conversation fields.")
            ticket = record["ticket"]
            if not isinstance(ticket, str) or not re.fullmatch("[0-9a-f]{32}", ticket) or ticket in tickets:
                raise ValueError("Invalid or repeated reservation ticket.")
            tickets.add(ticket)
            if state == "bound":
                _thread_id(record["thread_id"])
                if record["thread_id"] in ids:
                    raise ValueError("Thread already assigned to another channel, role or episode.")
                ids.add(record["thread_id"])


def _load(path):
    if not onboard.ordinary(path, directory=False):
        return {}
    data = read_record(path)
    if set(data) != {"schema", "channels"}:
        raise ValueError("Unexpected conversation registry. Preserve it and check the workspace.")
    _validate(data["channels"])
    return data["channels"]


@contextmanager
def _locked(workspace, *, create):
    """Keep a stable lock inode across JSON replacements. Process exit releases it."""
    path = workspace / LOCK
    if not onboard.ordinary(path, directory=False) and not create:
        yield
        return
    flags = os.O_RDWR | getattr(os, "O_NOFOLLOW", 0) | (os.O_CREAT if create else 0)
    fd = os.open(path, flags, 0o600)
    try:
        if os.fstat(fd).st_size or not onboard.ordinary(path, directory=False):
            raise ValueError("Unexpected conversation lock file. Check the workspace.")
        deadline = time.monotonic() + 5
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as exc:
                if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                    raise
                if time.monotonic() >= deadline:
                    raise ValueError("Conversation registry busy. Check its state before retrying.") from exc
                time.sleep(0.02)
        yield
    finally:
        os.close(fd)


def _store(path, channels):
    _validate(channels)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as tmp:
        try:
            json.dump({"schema": 1, "channels": channels}, tmp, indent=2, sort_keys=True)
            tmp.write("\n")
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp.close()
            onboard.ordinary(path, directory=False)
            os.replace(tmp.name, path)
            if os.name == "posix":
                # Flush the directory entry as well before returning 'create'.
                fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
        finally:
            tmp.close()
            Path(tmp.name).unlink(missing_ok=True)


def read(root: Path, channel: str) -> dict:
    """Reading an unbound desk creates no files or implied conversations."""
    workspace = _workspace(root, channel)
    with _locked(workspace, create=False):
        return _load(workspace / REGISTRY).get(channel, {})


@contextmanager
def _edit(root, channel, slot):
    workspace = _workspace(root, channel, slot)
    path = workspace / REGISTRY
    with _locked(workspace, create=True):
        channels = _load(path)
        slots = channels.setdefault(channel, {})
        if slot != "hq" and "hq" not in slots:
            raise ValueError("Bind the observed HQ thread first.")
        before = slots.copy()
        yield slots
        if slots != before:
            _store(path, channels)


def claim(root: Path, channel: str, slot: str) -> dict:
    """Only the caller receiving 'create' may attempt creation, once, after commit."""
    if slot == "hq":
        raise ValueError("Adopt the current HQ conversation. Never create another HQ.")
    with _edit(root, channel, slot) as slots:
        if slot in slots:
            action = "reuse" if slots[slot]["state"] == "bound" else "pending"
        else:
            slots[slot] = {"state": "pending", "ticket": secrets.token_hex(16)}
            action = "create"
        return {"action": action, **slots[slot]}


def bind(root: Path, channel: str, slot: str, thread_id: str, ticket: str | None = None) -> dict:
    """Record an observed thread. The caller checks evidence and scope before binding."""
    _thread_id(thread_id)
    with _edit(root, channel, slot) as slots:
        record = slots.get(slot)
        if ticket is not None and (not record or record["ticket"] != ticket):
            raise ValueError("Reservation ticket mismatch. Check the current slot.")
        if record and record["state"] == "bound":
            if record["thread_id"] != thread_id:
                raise ValueError("A bound conversation cannot be replaced.")
            return record
        if record and ticket is None:
            raise ValueError("Binding a pending conversation requires its reservation ticket.")
        slots[slot] = {"state": "bound", "ticket": ticket or secrets.token_hex(16), "thread_id": thread_id}
        return slots[slot]


def release(root: Path, channel: str, slot: str, ticket: str) -> None:
    """Caller must first verify that no thread was created. An unknown result stays pending."""
    with _edit(root, channel, slot) as slots:
        record = slots.get(slot)
        if not record or record["state"] != "pending" or record["ticket"] != ticket:
            raise ValueError("Only the exact pending reservation can be released.")
        del slots[slot]
