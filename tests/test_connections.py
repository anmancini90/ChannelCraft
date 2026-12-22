"""Exercise private snapshots against disposable synthetic records only."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import connections

CLI = Path(connections.__file__).resolve()


class Connections(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name).resolve()
        self.root = self.base / "channels"
        self.channel = self.root / "tiny-home"
        self.episodes = self.channel / "episodes"
        self.episodes.mkdir(parents=True)
        self.profile = dict(schema=1, channel="tiny-home", name="Small Rooms",
                            format="short", style="host", promise="Show one real test.",
                            token="unshared", exclusions="withheld")
        self.save_profile()
        self.out = self.base / "Private Map"
        self.plane = self.base / "Tickets.md"

    def save_profile(self):
        (self.channel / "profile.json").write_text(json.dumps(self.profile), encoding="utf-8-sig")

    def add(self, name, **changes):
        folder = self.episodes / name
        folder.mkdir()
        record = dict(schema=1, channel="tiny-home", slug=name, stage="05-review",
                      revision=3, title="Abrir la ventana", next_action="Which angle shows the light?",
                      history=["withheld"], review="reviews/withheld.png", token="unshared")
        (folder / "episode.json").write_text(json.dumps({**record, **changes}), encoding="utf-8")
        return folder

    def call(self, *flags, ok=True):
        proc = subprocess.run([sys.executable, "-B", str(CLI), "--root", self.root, "--channel",
                               "tiny-home", *flags], cwd=self.base, capture_output=True, text=True)
        if not ok:
            self.assertNotEqual(proc.returncode, 0)
            self.assertNotIn("Traceback", proc.stderr)
            return
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn(str(self.base), proc.stdout)
        return json.loads(proc.stdout)

    def test_explicit_one_destination_and_read_only_check(self):
        self.add("test-cut")
        before = set(self.base.rglob("*"))
        self.call(ok=False)
        self.call("--plane", self.plane, "--obsidian", self.out, ok=False)
        for opt, path in [("--plane", self.plane), ("--obsidian", self.out)]:
            stats = self.call(opt, path, "--check")
            self.assertEqual((stats["mode"], stats["episodes"], stats["external_actions"]),
                             ("check", 1, "none"))
        self.assertEqual(before, set(self.base.rglob("*")))

    def test_canvas_links_positions_and_references(self):
        self.add("light-test")
        self.add("second-cut", stage="03-script", style="screen", format="long")
        self.add("final-cut", stage="complete", next_action="stale request")
        stats = self.call("--obsidian", self.out)
        self.assertEqual(stats["files"], 5)
        canvas = json.loads((self.out / "Pipeline.canvas").read_text(encoding="utf-8"))
        nodes, edges = canvas["nodes"], canvas["edges"]
        ids = {n["id"] for n in nodes}
        self.assertEqual(len({n["id"] for n in nodes + edges}), len(nodes + edges))
        self.assertTrue(edges and all(e["fromNode"] in ids and e["toNode"] in ids for e in edges))
        notes = {p.relative_to(self.out).as_posix() for p in self.out.rglob("*.md")}
        self.assertEqual({n["file"] for n in nodes if n["type"] == "file"}, notes)
        for i, n in enumerate(nodes):
            for m in nodes[:i]:
                self.assertTrue(any(a[axis] + a[size] <= b[axis] for a, b in [(n, m), (m, n)]
                                    for axis, size in [("x", "width"), ("y", "height")]))
        body = "\n".join((self.out / path).read_text(encoding="utf-8") for path in notes)
        for ref in re.findall(r"\[\[([^|\]]+)", body):
            self.assertTrue((self.out / (ref if ref.endswith(".canvas") else ref + ".md")).is_file())
        for phrase in ["Small Rooms", "tiny-home / light-test", "Which angle", "Long · Screen"]:
            self.assertIn(phrase, body)
        for phrase in ["withheld", "stale request", "unshared", str(self.base)]:
            self.assertNotIn(phrase, body)

    def test_plane_draft_includes_real_decision_and_no_local_references(self):
        self.add("light-test")
        self.add("bad-link", title="![[hostile]] <script>", next_action="file:///private/foo")
        self.add("bad-id", title="tiny-home", next_action="Review light-test")
        self.add("bad-code", title="token unshared", next_action="Bearer sample")
        self.add("unsafe-data", title="Verify 0123456789abcdef", next_action="Check sk-placeholder")
        self.add("closed-cut", stage="complete", next_action="stale request")
        self.call("--plane", self.plane)
        body = self.plane.read_text(encoding="utf-8")
        self.assertIn("Small Rooms", body)
        self.assertIn("Abrir la ventana", body)
        self.assertIn("Review · Short · Host · Record v3", body)
        self.assertLess(body.index("**Preview**"), body.index("**Next decision**"))
        self.assertIn("Which angle shows the light?", body)
        self.assertEqual(body.count("**Next decision**"), 6)
        for phrase in ["tiny-home", "light-test", "bad-id", "unshared", "withheld", "stale request",
                       "file:", "hostile", "script>", "Bearer", "0123456789abcdef", "sk-placeholder",
                       str(self.base)]:
            self.assertNotIn(phrase, body)

    def test_unsafe_text_is_never_active(self):
        payload = "Click\n## Spoof ![[external]](https://outside) <html>"
        self.profile.update(promise=payload, name=payload)
        self.save_profile()
        self.add("hostile", title=payload, next_action=payload)
        self.call("--obsidian", self.out)
        for file in self.out.rglob("*.md"):
            self.assertNotIn("Spoof", file.read_text(encoding="utf-8"))

    def test_empty_and_invalid_are_different(self):
        self.call("--plane", self.plane)
        self.assertIn("Pilot", self.plane.read_text(encoding="utf-8"))
        self.call("--obsidian", self.out)
        self.assertIn("one pilot", (self.out / "Overview.md").read_text(encoding="utf-8"))
        self.add("wrong", channel="elsewhere")
        self.add("copied", slug="elsewhere")
        self.add("future", stage=["complete"])
        (self.add("bad-json") / "episode.json").write_bytes(b"\xff")
        sample = self.base / "Other.md"
        stats = self.call("--plane", sample)
        self.assertEqual((stats["episodes"], stats["skipped"]), (0, 4))
        self.assertNotIn("Pilot", sample.read_text(encoding="utf-8"))
        self.profile.update(channel="elsewhere")
        self.save_profile()
        self.call("--plane", self.base / "No.md", ok=False)
        self.assertFalse((self.base / "No.md").exists())

    def test_reject_existing_vault_wrong_suffix_and_hidden_destinations(self):
        self.plane.write_bytes(b"existing")
        self.out.mkdir()
        (self.out / ".obsidian").mkdir()
        (self.base / ".agents").mkdir()
        self.call("--obsidian", self.out, ok=False)
        for target in [self.plane, self.out / "New.md", self.root / "New.md", self.base / ".hidden.md",
                       self.base / "invalid.html", self.base / "absent" / "New.md", self.out / ".." / "x.md",
                       self.base / ".agents" / "settings.md"]:
            self.call("--plane", target, ok=False)
        self.assertEqual(self.plane.read_bytes(), b"existing")
        self.assertEqual(list(self.out.iterdir()), [self.out / ".obsidian"])

    def test_reparse_points_not_followed(self):
        folder = self.add("test-cut")
        real = Path.lstat
        for blocked in (folder, folder / "episode.json"):
            with patch.object(Path, "lstat", lambda p: SimpleNamespace(st_file_attributes=0x400)
                              if p == blocked else real(p)):
                _, items, skipped = connections.records(self.channel)
                self.assertEqual((items, skipped), ([], 1))
                with self.assertRaises(ValueError):
                    connections.local(blocked / "new")
