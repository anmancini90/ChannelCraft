"""Exercise a private kickoff with synthetic answers and disposable workspaces."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import onboard


KIT = Path(__file__).resolve().parents[1]
SETUP = {"schema": 1, "idea": "Can a paper shade soften light?", "style": "decide", "format": "decide"}


class Onboard(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.home = Path(scratch.name).resolve()
        self.root = self.home / "Private work"

    def call(self, *args, raw=None, ok=True, script="onboard.py"):
        proc = subprocess.run([sys.executable, "-B", str(KIT / "scripts" / script),
                               "--root", str(self.root), *args], input=raw, capture_output=True,
                              cwd=self.home)
        if ok:
            self.assertEqual(proc.returncode, 0, proc.stderr)
            return json.loads(proc.stdout)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stderr)["status"], "error")
        self.assertNotIn(b"Traceback", proc.stderr)

    def test_preview_utf8_stdin_and_real_empty_desk(self):
        data = dict(SETUP, idea="Can a 灯笼 glow in a café?")
        raw = json.dumps(data, ensure_ascii=False).encode()
        preview = self.call("--input", "-", "--check", raw=raw)
        self.assertEqual(preview["status"], "planned")
        self.assertFalse(self.root.exists())
        result = self.call("--input", "-", raw=raw)
        self.assertEqual(result["status"], "created")
        self.assertEqual(result["channel"], preview["channel"])
        self.assertEqual(result["external_actions"], "none")
        self.assertEqual(result["doctor"]["templates_missing"], [])
        self.assertIn("artcraft", result["doctor"])
        self.assertEqual(result["provisional"], {"style": "faceless", "format": "short"})
        folder = Path(result["folder"])
        self.assertEqual(folder.parent, self.root)
        self.assertEqual(list((folder / "episodes").iterdir()), [])
        for key, name in onboard.FILES.items():
            self.assertEqual(Path(result[key]), folder / name)
            self.assertTrue((folder / name).stat().st_size)
        profile = json.loads(Path(result["profile"]).read_text(encoding="utf-8"))
        self.assertEqual(profile["setup"], data)
        self.assertEqual(profile["provisional"], result["provisional"])
        self.assertEqual(profile["publishing"], "manual")
        self.assertEqual(profile["automation"], "off")
        hq = Path(result["hq"]).read_text(encoding="utf-8")
        for fragment in ("(board.html)", "(index.md)", "(pitches.md)", "provisional", "three", data["idea"]):
            self.assertIn(fragment, hq)
        self.assertEqual(Path(result["pitches"]).read_text(encoding="utf-8").count("## Pitch "), 3)
        self.assertEqual(self.call("list", script="channelcraft.py")["channels"], [result["channel"]])
        for key in ("board", "notes"):
            text = Path(result[key]).read_text(encoding="utf-8")
            self.assertIn(data["idea"], text)
            self.assertNotIn(str(self.root), text)

    def test_bom_file_optional_fields_and_later_episode(self):
        setup = {**SETUP, "name": "Café Lights", "audience": "New hosts",
                 "promise": "Record in a small room", "style": "host", "format": "long"}
        source = self.home / "answers.json"
        source.write_text(json.dumps(setup, ensure_ascii=False), encoding="utf-8-sig")
        result = self.call("--input", str(source))
        self.assertEqual(result["channel"], "cafe-lights")
        self.assertFalse(result["provisional"])
        self.assertIn("Record in a small room", Path(result["board"]).read_text(encoding="utf-8"))
        # A later, separately chosen pilot can use the existing desk in a fresh session.
        self.call("start", "cafe-lights", "shade", "--idea", setup["idea"], script="channelcraft.py")
        brief = self.call("brief", "cafe-lights", "shade", script="channelcraft.py")
        self.assertEqual(brief["profile"]["setup"], setup)
        self.assertEqual((brief["stage"], brief["style"], brief["format"]), ("01-research", "host", "long"))
        self.assertEqual(brief["profile"]["audience"], "New hosts")

    def test_replay_preserves_work_conflicts_fail_and_channels_are_isolated(self):
        data = dict(SETUP, style="screen", channel="lights")
        result = onboard.activate(self.root, data)
        self.assertEqual(result["provisional"], {"format": "short"})
        folder = Path(result["folder"])
        Path(result["pitches"]).write_text("Human selection", encoding="utf-8")
        Path(result["hq"]).write_text("Handwritten notes", encoding="utf-8")

        def snapshot():
            return {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in folder.rglob("*") if p.is_file()}

        before = snapshot()
        self.assertEqual(onboard.activate(self.root, data)["status"], "existing")
        with self.assertRaisesRegex(ValueError, "Different setup"):
            onboard.activate(self.root, dict(data, style="host"))
        second = onboard.activate(self.root, dict(data, channel="cameras", idea="How do sensors work?"))
        self.assertNotIn("paper shade", Path(second["board"]).read_text(encoding="utf-8"))
        self.assertEqual(before, snapshot())
        owned = self.root / "kept"
        owned.mkdir()
        (owned / "HQ.md").write_bytes(b"original")
        with self.assertRaises(ValueError):
            onboard.activate(self.root, dict(data, channel="kept"))
        self.assertEqual(list(owned.iterdir()), [owned / "HQ.md"])
        self.assertEqual((owned / "HQ.md").read_bytes(), b"original")

    def test_untrusted_text_stays_data(self):
        text = "</title><script>run()</script>\n# Extra\n![[bad]] [open](file:///x)"
        result = onboard.activate(self.root, dict(SETUP, name=text, idea=text, audience=text))
        html = Path(result["board"]).read_text(encoding="utf-8")
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)
        self.assertNotIn('href="file:', html)
        for key in ("notes", "hq", "pitches"):
            content = Path(result[key]).read_text(encoding="utf-8")
            for fragment in ("<script>", "\n# Extra", "![[", "[open]("):
                self.assertNotIn(fragment, content)
        self.assertNotIn("file://", Path(result["hq"]).read_text(encoding="utf-8"))

    def test_rejects_bad_json_or_extra_authority_before_writing(self):
        for raw in (b'{"schema":1,"schema":1,"idea":"foo","format":"long","style":"screen"}',
                    b"\xff", b"x" * (onboard.LIMIT + 1)):
            self.call("--input", "-", raw=raw, ok=False)
        for bad in ({"schema": True}, {"schema": 1.0}, {"idea": ""}, {"idea": " "}, {"idea": None},
                    {"idea": "x" * 321}, {"idea": "x\0y"}, {"style": ["host"]}, {"format": "both"},
                    {"channel": "../outside"}, {"channel": "nul"}, {"channel": "C:/folder"},
                    {"name": 1}, {"root": "other"}, {"publishing": "auto"}, {"permissions": "all"}):
            with self.subTest(bad=bad), self.assertRaises((ValueError, argparse.ArgumentTypeError)):
                onboard.activate(self.root, {**SETUP, **bad})
        self.assertFalse(self.root.exists())

    def test_rejects_source_trees_and_reparse_points(self):
        project = self.home / "unrelated"
        (project / ".git").mkdir(parents=True)
        for root in (KIT / "inside", project / "inside"):
            with self.assertRaisesRegex(ValueError, "outside"):
                onboard.activate(root, SETUP, check=True)
        saved = onboard.activate(self.root, SETUP)
        original = Path.lstat
        for linked in (self.root, Path(saved["folder"]), Path(saved["hq"]), Path(saved["profile"])):
            def reparse(path):
                if path == linked:
                    return SimpleNamespace(st_file_attributes=0x400)
                if linked in path.parents:
                    self.fail("Descended through a reparse point")
                return original(path)

            with patch.object(Path, "lstat", reparse), self.assertRaises(ValueError):
                onboard.activate(self.root, SETUP)

    def test_missing_generated_view_resumes_same_channel(self):
        original = onboard.activate(self.root, SETUP)
        pitches = Path(original["pitches"])
        pitches.write_text("My decision", encoding="utf-8")
        for key in ("board", "notes"):
            view = Path(original[key])
            view.unlink()
            with self.assertRaisesRegex(ValueError, "board " + original["channel"]):
                onboard.activate(self.root, SETUP)
            self.assertFalse(view.exists())
            self.call("board", original["channel"], script="channelcraft.py")
            self.assertTrue(view.exists())
            self.assertEqual(onboard.activate(self.root, SETUP)["status"], "existing")
            self.assertEqual(pitches.read_text(encoding="utf-8"), "My decision")

    def test_failed_render_leaves_no_partial_channel(self):
        with patch.object(onboard.desk, "snapshots", side_effect=OSError("test failure")):
            with self.assertRaisesRegex(OSError, "test failure"):
                onboard.activate(self.root, SETUP)
        self.assertEqual(list(self.root.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
