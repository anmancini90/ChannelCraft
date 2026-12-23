"""Only disposable, synthetic channel work. No host or account APIs."""
from argparse import Namespace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import channelcraft as desk, chat_brief


class ChatBrief(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "channels"
        self.channel = self.root / "studio"
        self.folder = self.channel / "episodes" / "lamp"
        self.run_desk("init", style="host", format="short", name="Café",
                      audience="Renters", promise="One room, one lighting test")
        self.first = self.run_desk("start", idea="Bounce the lamp?", title="Lamp test",
                                   format="long", style="screen")
        for name in ("HQ.md", "pitches.md", "shared.md", "operations.md"):
            desk.save(self.channel / name, "Withheld note body " + name)
        self.record = self.folder / "episode.json"
        self.profile = self.channel / "profile.json"

    def run_desk(self, cmd, **args):
        return desk.run(Namespace(root=self.root, channel="studio", cmd=cmd, episode="lamp", **args))

    def get(self, slot="production/lamp"):
        return chat_brief.get(self.root, "studio", slot)

    def test_read_only_roles_no_note_bodies_or_prior_chats(self):
        desk.save(self.profile, dict(desk.read(self.profile), provisional={"format": "short"},
                                     discovery={"signal": "Raw observation"}, arbitrary="Private field"))
        (self.root.parent / ".channelcraft-threads.json").write_bytes(b"unreadable registry")
        (self.channel / "index.md").write_bytes(b"stale snapshot")

        def snapshot():
            return {p: (p.read_bytes(), p.stat().st_mtime_ns) if p.is_file() else None
                    for p in self.root.parent.rglob("*")}

        before = snapshot()
        hq, ops, prod = self.get("hq"), self.get("operations"), self.get()
        self.assertEqual(snapshot(), before)
        self.assertEqual(set(hq["files"]), {"profile", "shared", "hq", "pitches", "operations"})
        self.assertEqual(set(ops["files"]), {"profile", "shared", "operations"})
        self.assertEqual(set(prod["files"]), {"profile", "shared", "episode", "contract", "note"})
        self.assertEqual(hq["profile"]["promise"], "One room, one lighting test")
        self.assertEqual(hq["profile"]["provisional"], {"format": "short"})
        self.assertEqual(hq["episodes"][0]["next_action"], self.first["next_action"])
        self.assertNotIn("next_action", ops["episodes"][0])
        self.assertNotIn("episodes", prod)
        self.assertEqual((prod["episode"], prod["brief"]["format"], prod["brief"]["style"]),
                         ("lamp", "long", "screen"))
        self.assertEqual(len({hq["token"], ops["token"], prod["token"]}), 3)
        for result in (hq, ops, prod):
            self.assertEqual(result["autopilot"], "off")
            self.assertEqual(result["changed"], [])
            self.assertEqual(result, self.get(result["slot"]))
            for value in ("Withheld note body", "Raw observation", "Private field", "stale snapshot"):
                self.assertNotIn(value, json.dumps(result))

    def test_refresh_scope_and_hashes(self):
        slots = ("hq", "operations", "production/lamp")

        def tokens():
            return [self.get(slot)["token"] for slot in slots]

        before = tokens()
        edit_token = self.get()["brief"]["token"]
        for name, affected in (("HQ.md", [0]), ("pitches.md", [0]), ("operations.md", [0, 1]),
                               ("shared.md", [0, 1, 2])):
            desk.save(self.channel / name, "New working note")
            after = tokens()
            self.assertEqual([i for i in range(3) if before[i] != after[i]], affected)
            self.assertEqual(self.get()["brief"]["token"] != edit_token, name == "shared.md")
            before = after
        # Removing the new guidance also changes the role and edit tokens.
        (self.channel / "shared.md").unlink()
        self.assertEqual(self.get()["brief"]["token"], self.first["token"])
        self.assertNotIn("shared", self.get()["files"])
        self.assertFalse((self.channel / "shared.md").exists())

    def test_current_stage_preview_and_changed_evidence(self):
        note = Path(self.first["note"])
        note.write_text("Tested two different paper shades.", encoding="utf-8")
        fresh = self.get()
        self.assertNotEqual(self.first["token"], fresh["brief"]["token"])
        advanced = self.run_desk("advance", token=fresh["brief"]["token"],
                                 record="Confirmed the viewer question", next_action=None)
        preview = self.folder / "reviews" / "cut 1.mp4"
        preview.write_bytes(b"test data only")
        current = self.run_desk("note", token=advanced["token"], record="Check framing",
                                next_action="Compare two openings", review="reviews/cut 1.mp4")
        result = self.get()
        brief = result["brief"]
        for key in ("stage", "note", "contract", "next_action", "token", "revision"):
            self.assertEqual(brief[key], current[key])
        self.assertEqual(brief["latest_record"], "Check framing")
        self.assertNotIn("Confirmed the viewer question", json.dumps(result))
        self.assertEqual(Path(brief["preview"]), preview)
        note.write_bytes(b"new evidence")
        preview.write_bytes(b"unreviewed replacement")
        changed = self.get()
        self.assertNotEqual(changed["token"], result["token"])
        self.assertEqual(changed["changed"], ["01-research", "review"])
        self.assertEqual(changed["brief"]["changed"], changed["changed"])
        self.assertNotIn("preview", changed["files"])
        self.assertIsNone(changed["brief"]["preview"])
        preview.unlink()
        self.assertIn("review", self.get()["changed"])

    def test_complete_has_no_active_sheet_and_unstarted_slots_stay_absent(self):
        desk.save(self.record, dict(desk.read(self.record), stage="complete",
                                    next_action=desk.GUIDE["complete"]))
        closed = self.get()
        for key in ("note", "contract"):
            self.assertIsNone(closed["brief"][key])
            self.assertNotIn(key, closed["files"])
        self.assertNotIn("next_action", self.get("hq")["episodes"][0])
        with self.assertRaises(ValueError):
            self.get("production/unstarted")
        self.assertFalse((self.folder.parent / "unstarted").exists())

    def test_review_uses_desk_directory_and_cannot_claim_missing_media(self):
        preview = self.folder / "reviews" / "cut.mp4"
        preview.write_bytes(b"synthetic evidence")
        desk.save(self.record, dict(desk.read(self.record), review="REVIEWS/cut.mp4",
                                    review_sha256=desk.digest(preview)))
        self.assertEqual(self.get()["files"]["preview"], str(preview))
        preview.unlink()
        desk.save(self.record, dict(desk.read(self.record), review_sha256="missing"))
        with self.assertRaises(ValueError):
            self.get()

    def test_no_other_episodes_channels_or_raw_observations_read(self):
        sibling = self.channel / "episodes" / "window"
        sibling.mkdir()
        (sibling / "episode.json").write_bytes(b"broken sibling")
        (self.root / "other").mkdir()
        real = Path.lstat

        def scoped(path):
            if (sibling == path or sibling in path.parents or self.root / "other" in path.parents
                    or path.name in ("HQ.md", "operations.md", "pitches.md", "analytics.csv")):
                self.fail("Opened unrelated evidence")
            return real(path)

        with patch.object(Path, "lstat", scoped), patch.object(
                Path, "iterdir", side_effect=AssertionError("Scanned other episodes")):
            self.assertEqual(self.get()["brief"]["title"], "Lamp test")
        with self.assertRaises(ValueError):
            self.get("hq")

    def test_bounded_inventory_keeps_freshness_for_hidden_records(self):
        for n in range(chat_brief.INVENTORY_LIMIT + 1):
            folder = self.folder.parent / f"closed-{n:03d}"
            folder.mkdir()
            old = folder / "episode.json"
            desk.save(old, dict(desk.read(self.record), slug=folder.name, stage="complete"))
        with patch.object(desk, "fresh_brief", side_effect=AssertionError("Inspected unrelated files")):
            first = self.get("operations")
            self.assertEqual(len(first["episodes"]), chat_brief.INVENTORY_LIMIT)
            self.assertEqual(first["episode_count"], chat_brief.INVENTORY_LIMIT + 2)
            self.assertEqual(first["episodes_omitted"], 2)
            self.assertEqual(first["episodes"][0]["slug"], "lamp")
            self.assertNotIn(old.parent.name, [r["slug"] for r in first["episodes"]])
            desk.save(old, dict(desk.read(old), revision=2))
            second = self.get("operations")
            self.assertEqual(first["episodes"], second["episodes"])
            self.assertNotEqual(first["token"], second["token"])

    def test_reject_invalid_paths_identities_and_authority(self):
        for slot in ("production", "production/", "production/../other", "production/NUL",
                     "production/lamp\n", "hq/other", "operations/other", None):
            with self.subTest(slot=slot), self.assertRaises(ValueError):
                self.get(slot)
        for channel in ("../other", "studio\x00", "studio/other", "CON", ""):
            with self.subTest(channel=channel), self.assertRaises(ValueError):
                chat_brief.get(self.root, channel, "hq")
        for path, bad in ((self.profile, [{"channel": "other"}, {"automation": "on"}, {"publishing": "auto"},
                                         {"schema": True}, {"promise": "bad\x00text"}]),
                          (self.record, [{"slug": "another"}, {"channel": "elsewhere"}, {"stage": ["complete"]},
                                         {"review": "../other/cut.mp4"}, {"review": "reviews/NUL.mp4"},
                                         {"revision": False}, {"stage": "../../path"}])):
            record = desk.read(path)
            for change in bad:
                with self.subTest(change=change), self.assertRaises(ValueError):
                    desk.save(path, {**record, **change})
                    self.get()
            desk.save(path, record)

    def test_linked_inputs_never_followed(self):
        preview = self.folder / "reviews" / "cut.mp4"
        preview.write_bytes(b"test data only")
        desk.save(self.record, dict(desk.read(self.record), review="reviews/cut.mp4"))
        real = Path.lstat
        for linked in (self.root, self.channel, self.profile, self.channel / "shared.md",
                       self.folder.parent, self.folder, self.record, self.folder / "07-learn.md",
                       preview.parent, preview):
            def guard(path):
                if path == linked:
                    return SimpleNamespace(st_file_attributes=0x400)
                if linked in path.parents:
                    self.fail("Descended into a linked folder")
                return real(path)

            with self.subTest(linked=linked), patch.object(Path, "lstat", guard), self.assertRaises(ValueError):
                self.get()
        # Sandboxed Windows and some filesystems prohibit creating hard links.
        linked_file = SimpleNamespace(st_mode=preview.stat().st_mode, st_nlink=2)
        with patch.object(Path, "lstat", lambda p: linked_file if p == preview else real(p)), \
                self.assertRaises(ValueError):
            self.get()


if __name__ == "__main__":
    unittest.main()
