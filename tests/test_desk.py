"""Exercise the public commands in new processes against a disposable workspace."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
import unittest

KIT = Path(__file__).resolve().parents[1]
CLI = KIT / "scripts" / "channelcraft.py"


class Desk(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.home = Path(scratch.name).resolve()
        self.call("init", "studio", "--style", "host", "--format", "short", "--name", "Small Studio",
                  "--audience", "Renters", "--promise", "Better light using things at home")
        self.e = ("studio", "lamp")
        self.first = self.call("start", *self.e, "--idea", "Why bother bouncing a desk lamp?")
        self.folder = Path(self.first["folder"])

    def call(self, *args, ok=True):
        p = subprocess.run([sys.executable, "-B", str(CLI), "--root", str(self.home), *args],
                           cwd=self.home, text=True, capture_output=True)
        if not ok:
            self.assertNotEqual(p.returncode, 0)
            return p.stderr
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def brief(self):
        return self.call("brief", *self.e)

    def test_new_session_and_isolation(self):
        self.assertEqual(self.brief()["style"], "host")
        self.assertEqual(self.brief()["profile"]["audience"], "Renters")
        self.assertTrue(Path(self.brief()["profile_path"]).is_file())
        self.call("init", "screen", "--format", "long", "--style", "screen",
                  "--promise", "Teach an app", "--audience", "Editors")
        self.call("start", "screen", "lamp", "--idea", "Tracking color")
        self.assertEqual(self.call("list")["channels"], ["screen", "studio"])
        self.assertEqual(self.call("brief", "screen", "lamp")["style"], "screen")
        self.assertNotIn("Tracking color", (self.home / "studio/board.html").read_text(encoding="utf-8"))
        self.assertEqual(self.brief()["token"], self.first["token"])
        self.call("start", *self.e, "--idea", "overwrite", ok=False)
        self.assertEqual(self.brief()["idea"], self.first["idea"])
        self.assertFalse(self.brief()["changed"])

    def test_paths_and_unsafe_writes(self):
        self.call("board", "../escape", ok=False)
        self.call("start", "studio", "nul", "--idea", "x", ok=False)
        self.call("--root", str(KIT / "examples"), "list", ok=False)
        self.call("note", *self.e, "--token", self.first["token"], "--record", "hold",
                  "--next-action", "check", "--review", "reviews/../../file.mp4", ok=False)
        self.call("revise", *self.e, "--token", self.first["token"], "--record", "skip",
                  "--stage", "06-handoff", ok=False)

    def test_changes_and_reopening(self):
        a = self.first
        stage = Path(a["note"])
        cmd = ["advance", *self.e, "--record", "Owner accepted scope", "--token"]
        self.assertIn("template", self.call(*cmd, a["token"], ok=False))
        stage.write_text("Observed a cast shadow. Repeat from another angle.", encoding="utf-8")
        self.assertIn("Stale", self.call(*cmd, a["token"], ok=False))
        b = self.call(*cmd, self.brief()["token"])
        self.assertEqual(b["stage"], "02-package")
        stage.write_text("Conflicting result", encoding="utf-8")
        self.assertEqual(self.brief()["changed"], ["01-research"])
        self.assertIn("Changed evidence", self.call(*cmd, self.brief()["token"], ok=False))
        c = self.call("revise", *self.e, "--record", "Check again", "--token",
                      self.brief()["token"], "--stage", "01-research")
        self.assertEqual(c["decisions"], {})
        self.assertEqual(len(c["history"]), 2)

    def test_walk_and_changed_review(self):
        # The desk records a human decision. Technical validation belongs in media_check.
        for i in range(7):
            a = self.brief()
            self.assertTrue(Path(a["contract"]).is_file())
            Path(a["note"]).write_text(f"Test fixture, stage {i} evidence.", encoding="utf-8")
            cmd = ["advance", *self.e, "--record", "Test human decision", "--token"]
            if i == 4:
                self.assertIn("reviewed local video", self.call(*cmd, self.brief()["token"], ok=False))
                p = self.folder / "reviews/cut1.mp4"
                p.write_bytes(b"synthetic change-detection fixture")
                self.call("note", *self.e, "--review", "reviews/cut1.mp4", "--token",
                          self.brief()["token"], "--record", "Private screening", "--next-action", "Compare")
            self.call(*cmd, self.brief()["token"])
        self.assertEqual(self.brief()["stage"], "complete")
        intact = self.call("revise", *self.e, "--record", "Adjust credits", "--token",
                           self.brief()["token"], "--stage", "06-handoff")
        self.assertEqual(intact["review"], "reviews/cut1.mp4")
        p.write_bytes(b"unreviewed replacement")
        self.assertIn("review", self.brief()["changed"])
        self.assertIn("05-review", self.call("revise", *self.e, "--record", "Only credits",
                      "--token", self.brief()["token"], "--stage", "06-handoff", ok=False))
        reopened = self.call("revise", *self.e, "--record", "Master changed", "--token",
                             self.brief()["token"], "--stage", "05-review")
        self.assertNotIn("05-review", reopened["decisions"])
        self.assertNotIn("review", reopened)
        self.assertIn("04-production", reopened["decisions"])
