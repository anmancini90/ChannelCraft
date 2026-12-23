"""Exercise only local synthetic conversations and disposable workspaces."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import channelcraft as desk, thread_registry as registry


class Registry(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.home = Path(scratch.name).resolve() / "Café studio"
        self.root = self.home / "channels"
        self.index = self.home / registry.REGISTRY
        self.lock = self.home / registry.LOCK
        self.scope = self.root, "light"
        self.slot = "production/lamp"
        self.episode = self.root / "light/episodes/lamp"
        for channel in ("light", "sound"):
            desk.run(argparse.Namespace(cmd="init", root=self.root, channel=channel, name=channel,
                                        audience="Beginners", promise="A demonstration",
                                        style="host", format="short"))
            desk.run(argparse.Namespace(cmd="start", root=self.root, channel=channel, episode="lamp",
                                        idea="Which lamp?", title=None, style=None, format=None))

    def hq(self):
        return registry.bind(*self.scope, "hq", "observed-hq")

    def test_no_implicit_actions_or_changes_to_notes(self):
        note = self.root / "light/HQ.md"
        note.write_bytes(b"Human decisions stay here.")
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(registry.read(*self.scope), {})
        self.assertEqual(list(self.home.iterdir()), [self.root])
        with self.assertRaises(ValueError):
            registry.claim(*self.scope, "hq")
        for slot in ("operations", self.slot):
            with self.assertRaisesRegex(ValueError, "HQ"):
                registry.claim(*self.scope, slot)
            with self.assertRaisesRegex(ValueError, "HQ"):
                registry.bind(*self.scope, slot, "observed")
        self.assertFalse(self.index.exists())
        hq = self.hq()
        self.assertEqual(set(hq), {"state", "ticket", "thread_id"})
        self.assertEqual(hq["state"], "bound")
        self.assertEqual(self.hq(), hq)
        registry.bind(*self.scope, "operations", "observed-operations")
        manual = registry.bind(*self.scope, self.slot, "observed_production")
        self.assertEqual(registry.claim(*self.scope, self.slot), {"action": "reuse", **manual})
        self.assertEqual({p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}, before)
        self.assertNotIn("Human decisions", self.index.read_text(encoding="utf-8"))

    def test_pending_survives_lost_result_and_recovers_only_with_matching_ticket(self):
        self.hq()
        save = registry._store

        def lose_reply(*args):
            save(*args)
            raise OSError("lost reply")

        with patch.object(registry, "_store", lose_reply), self.assertRaisesRegex(OSError, "lost reply"):
            registry.claim(*self.scope, self.slot)
        held = registry.claim(*self.scope, self.slot)
        self.assertEqual(held["action"], "pending")
        ticket = held["ticket"]
        self.assertEqual(registry.read(*self.scope)[self.slot], {"state": "pending", "ticket": ticket})
        for other in (None, "wrong", self.hq()["ticket"]):
            with self.assertRaises(ValueError):
                registry.bind(*self.scope, self.slot, "found", other)
            with self.assertRaises(ValueError):
                registry.release(*self.scope, self.slot, other)
        self.assertEqual(registry.claim(*self.scope, self.slot), held)
        bound = registry.bind(*self.scope, self.slot, "found", ticket)
        self.assertEqual(bound, {"state": "bound", "ticket": ticket, "thread_id": "found"})
        self.assertEqual(registry.bind(*self.scope, self.slot, "found", ticket), bound)
        with self.assertRaises(ValueError):
            registry.release(*self.scope, self.slot, ticket)
        with self.assertRaises(ValueError):
            registry.bind(*self.scope, self.slot, "replacement", ticket)
        self.assertEqual(registry.claim(*self.scope, self.slot), {"action": "reuse", **bound})

    def test_known_noncreation_can_release_only_that_attempt(self):
        self.hq()
        slot = (*self.scope, "operations")
        old = registry.claim(*slot)["ticket"]
        registry.release(*slot, old)
        self.assertNotIn("operations", registry.read(*self.scope))
        with self.assertRaises(ValueError):
            registry.bind(*slot, "late", old)
        new = registry.claim(*slot)
        self.assertEqual(new["action"], "create")
        self.assertNotEqual(old, new["ticket"])
        with self.assertRaises(ValueError):
            registry.release(*slot, old)
        with self.assertRaises(ValueError):
            registry.bind(*slot, "late", old)
        self.assertEqual(registry.claim(*slot)["ticket"], new["ticket"])

    def test_channels_and_roles_have_exclusive_threads(self):
        self.hq()
        registry.bind(*self.scope, "operations", "ops")
        registry.bind(self.root, "sound", "hq", "sound-hq")
        held = registry.claim(*self.scope, self.slot)
        before = self.index.read_bytes()
        for channel, slot in (("sound", self.slot), ("sound", "operations"), ("light", self.slot)):
            ticket = held["ticket"] if channel == "light" else None
            with self.assertRaisesRegex(ValueError, "already assigned"):
                registry.bind(self.root, channel, slot, "ops", ticket)
        self.assertEqual(self.index.read_bytes(), before)
        registry.bind(self.root, "sound", self.slot, "sound-production")
        self.assertEqual(registry.read(*self.scope)[self.slot]["state"], "pending")
        self.assertEqual(set(registry.read(self.root, "sound")), {"hq", self.slot})

    def test_concurrent_processes_get_exactly_one_create(self):
        self.hq()
        source = ("import json, sys; from scripts import thread_registry as r; "
                  "print(json.dumps(r.claim(sys.argv[1], 'light', 'production/lamp')))")

        def reserve(_):
            result = subprocess.run([sys.executable, "-B", "-c", source, str(self.root)], cwd=desk.KIT,
                                    capture_output=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(reserve, range(6)))
        self.assertCountEqual([row["action"] for row in results], ["create"] + ["pending"] * 5)
        self.assertEqual(len({row["ticket"] for row in results}), 1)

    def test_racing_channels_cannot_share_a_thread_or_lose_a_binding(self):
        gate = Barrier(2, timeout=10)

        def bind_hq(channel):
            gate.wait()
            try:
                registry.bind(self.root, channel, "hq", "same-thread")
            except ValueError as exc:
                self.assertIn("already assigned", str(exc))
                registry.bind(self.root, channel, "hq", "separate-thread")

        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(bind_hq, ("light", "sound")))
        self.assertEqual({registry.read(self.root, c)["hq"]["thread_id"] for c in ("light", "sound")},
                         {"same-thread", "separate-thread"})

    def test_failed_replace_preserves_previous_data_and_pending_ticket(self):
        self.hq()
        ticket = registry.claim(*self.scope, self.slot)["ticket"]
        before = {p: p.read_bytes() for p in self.home.iterdir() if p.is_file()}
        with patch.object(registry.os, "replace", side_effect=OSError("interrupted")), self.assertRaises(OSError):
            registry.bind(*self.scope, self.slot, "observed", ticket)
        self.assertEqual({p: p.read_bytes() for p in self.home.iterdir() if p.is_file()}, before)
        self.assertEqual(registry.claim(*self.scope, self.slot)["action"], "pending")

    def test_bad_input_and_unstarted_or_misfiled_episodes(self):
        self.hq()
        before = self.index.read_bytes()
        for bad in ("../light", "missing", "nul", 1):
            with self.assertRaises(ValueError):
                registry.read(self.root, bad)
        for bad in ("HQ", None, "production/", "production/prn", "production/../lamp",
                    "production/missing", "operations/lamp", "production/lamp/extra"):
            with self.assertRaises(ValueError):
                registry.claim(*self.scope, bad)
        for bad in ("", "x" * 129, "two words", "id\n", "https://service", "灯", None, 4):
            with self.assertRaises(ValueError):
                registry.bind(*self.scope, "operations", bad)
        path = self.episode / "episode.json"
        episode = json.loads(path.read_bytes())
        for change in ({"channel": "sound"}, {"slug": "other"}, {"schema": True}, {"stage": []},
                       {"revision": True}, {"revision": 0}, {"format": "other"}, {"style": []}):
            path.write_text(json.dumps({**episode, **change}), encoding="utf-8")
            with self.assertRaises(ValueError):
                registry.claim(*self.scope, self.slot)
        self.assertEqual(self.index.read_bytes(), before)

    def test_unrecognized_or_contradictory_registry_is_never_overwritten(self):
        hq = self.hq()
        for bad in (b"Private notes", b'{"schema":1,"schema":1,"channels":{}}',
                    b'{"schema":true,"channels":{}}', b'{"schema":1,"channels":{},"notes":"keep"}',
                    b'{"schema":1,"channels":[]}', b'{"schema":1,"channels":{"light":{}}}'):
            self.index.write_bytes(bad)
            with self.assertRaises(ValueError):
                self.hq()
            self.assertEqual(self.index.read_bytes(), bad)
        for change in ({"state": "pending"}, {"unexpected": "keep"}, {"ticket": "bad"},
                       {"thread_id": "https://service"}, {"ticket": "f" * 32}):
            slots = {"hq": hq, "operations": {**hq, **change}}
            raw = json.dumps({"schema": 1, "channels": {"sound": slots}}).encode()
            self.index.write_bytes(raw)
            with self.assertRaises(ValueError):
                self.hq()
            self.assertEqual(self.index.read_bytes(), raw)

    def test_rejects_git_linked_files_and_junctions(self):
        self.hq()
        original = Path.lstat
        for linked in (self.home, self.root, self.root / "light", self.root / "light/profile.json",
                       self.episode.parent, self.episode, self.episode / "episode.json", self.index, self.lock):
            def reparse(path):
                if path == linked:
                    return SimpleNamespace(st_file_attributes=0x400)
                if linked in path.parents:
                    self.fail("Descended through a reparse point")
                return original(path)

            with patch.object(Path, "lstat", reparse), self.assertRaises(ValueError):
                registry.claim(*self.scope, self.slot)
        self.lock.write_bytes(b"Private note")
        with self.assertRaises(ValueError):
            registry.claim(*self.scope, self.slot)
        self.assertEqual(self.lock.read_bytes(), b"Private note")
        (self.home / ".git").write_bytes(b"gitdir: elsewhere")
        with self.assertRaisesRegex(ValueError, "outside"):
            registry.read(*self.scope)


if __name__ == "__main__":
    unittest.main()
