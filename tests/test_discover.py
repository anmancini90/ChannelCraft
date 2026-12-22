"""Synthetic observations only. Never open a URL or a real creator workspace."""
from datetime import date, timedelta
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import discover, install, onboard


REQUEST = {"schema": 1, "route": "discover"}


def day(age=0):
    return (date.today() - timedelta(days=age)).isoformat()


def video(number, age=5, **extra):
    return {"title": f"Demonstration {number}", "creator": f"@Maker{number}", "views": None,
            "url": f"https://youtu.be/fixture{number:04}?si=discard", "published": day(age), **extra}


def sample(*evidence):
    options = [{"name": name, "angle": f"Show {name} in one room", "format": "long",
                "fit": "Uses a desk lamp", "risk": "Small audience", "pilot": f"Test {name} at home",
                "evidence": []} for name in ("Light diffusion", "Paper folding", "Shadow puppetry")]
    options[0]["evidence"] = list(evidence)
    return {"as_of": day(), "options": options, "recommendation": "A", "reason": "Easiest to test."}


class Discovery(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.home = Path(scratch.name).resolve()
        self.root = self.home / "Studio café"
        self.kit = install.KIT

    def cli(self, cmd, *args, raw=None, ok=True):
        proc = subprocess.run([sys.executable, "-B", str(self.kit / "scripts/discover.py"),
                               cmd, "--workspace", str(self.root), *args],
                              input=raw, cwd=self.home, capture_output=True)
        self.assertEqual(proc.returncode, 0 if ok else 1, proc.stderr)
        if not ok:
            self.assertEqual(json.loads(proc.stderr)["status"], "error")
            return
        result = json.loads(proc.stdout)
        self.assertEqual(result["external_actions"], "none")
        return result

    def test_guided_round_trip_is_private_and_stops_before_setup(self):
        self.kit = Path(install.install(self.root)["kit"])
        saved = self.root / "channels" / "previous" / "HQ.md"
        saved.parent.mkdir()
        saved.write_bytes(b"Private decisions")
        data = dict(REQUEST, route="existing", interests="@Fixture灯", style="screen", time="light")
        source = self.home / "answers.json"
        source.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8-sig")
        result = self.cli("prepare", "--input", str(source))
        identifier = result["id"]
        self.assertEqual(Path(result["path"]), self.root / "discovery" / identifier / "request.json")
        comparison = self.cli("compare", "--id", identifier, "--input", "-", raw=json.dumps(sample()).encode())
        self.assertTrue(Path(comparison["path"]).is_absolute())
        chosen = self.cli("choose", "--id", identifier, "--revision", comparison["revision"], "--pick", "B")
        self.assertEqual(chosen["request"]["interests"], data["interests"])
        self.assertEqual(chosen["request"]["budget"], "free")
        self.assertEqual(chosen["path"], comparison["path"])
        expected = {"schema": 1, "idea": "Paper folding", "style": "screen", "format": "long"}
        self.assertEqual(onboard.validate(chosen["setup"]), expected)
        self.assertEqual(list(saved.parent.parent.iterdir()), [saved.parent])
        self.assertEqual(list(saved.parent.iterdir()), [saved])
        self.assertEqual(saved.read_bytes(), b"Private decisions")
        self.assertEqual(len(list(Path(result["path"]).parent.iterdir())), 2)

    def test_empty_unknown_or_single_creator_is_exploratory(self):
        checked = discover.shortlist(sample(video(1), video(2, creator="  maker1 "), video(3, creator="@MAKER1")),
                                     discover.brief(REQUEST))
        first, second, _ = checked["options"]
        self.assertEqual(first["recent_creators"], 1)
        self.assertEqual(second["recent_creators"], 0)
        self.assertIsNone(first["evidence"][0]["views"])
        self.assertNotIn("?si=", first["evidence"][0]["url"])
        for option in (first, second):
            self.assertEqual((option["signal"], option["breakouts"]), ("Exploratory", 0))
            self.assertTrue(option["caveats"])

    def test_coverage_is_separate_from_method_backed_breakouts(self):
        metrics = {"multiple": 5, "method": "Matched window, median of seven peers", "views": 1000}
        data = sample(video(1, 90, **metrics), video(2, views=5000000), video(3, **metrics),
                      video(4, creator="@maker1", **metrics), video(5, 91, **metrics),
                      video(6, format="short", **metrics), video(7, url="https://youtube.com/shorts/fixture0007", **metrics))
        request = discover.brief(REQUEST)
        first = discover.shortlist(data, request)["options"][0]
        self.assertEqual((first["recent_creators"], first["breakouts"]), (3, 2))
        self.assertEqual(first["signal"], "Repeated coverage")
        data["options"][0]["evidence"][1].update(metrics)
        verified = discover.shortlist(data, request)["options"][0]
        self.assertEqual((verified["signal"], verified["breakouts"]), ("Repeated 5× examples", 3))
        self.assertTrue(verified["caveats"])

    def test_stale_data_warns_without_blocking_and_unknown_counts_never_prove_breakouts(self):
        request = discover.prepare(self.root, REQUEST)
        metrics = {"multiple": 8, "method": "Creator baseline"}
        data = sample(video(1, 39, **metrics), video(2, 38, views=0, **metrics), video(3, 37, views=71))
        data["as_of"] = day(31)
        result = discover.compare(self.root, request["id"], data)
        first = discover.load_report(self.root, result["id"], result["revision"])["options"][0]
        self.assertEqual((first["recent_creators"], first["breakouts"]), (3, 0))
        selected = discover.choose(self.root, result["id"], result["revision"], "A")
        self.assertTrue(selected["provisional"])
        self.assertIn("30 days", selected["caveats"][0])
        self.assertIn("zero views", " ".join(selected["caveats"]))

    def test_no_bad_input_or_authority_written(self):
        self.cli("choose", "--pick", "A", ok=False)
        for raw in (b'{"route":"discover","schema":1,"schema":1}', b"\xff", b"x" * (discover.LIMIT + 1)):
            self.cli("prepare", "--input", "-", raw=raw, ok=False)
        for invalid in ({"schema": True}, {"route": "auto"}, {"route": "existing"}, {"time": []}, {"publish": True},
                        {"style": "short"}, {"format": "both"}, {"budget": "paid"}, {"interests": "x" * 321}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                discover.prepare(self.root, {**REQUEST, **invalid})
        self.assertFalse(self.root.exists())

    def test_bad_observations_and_duplicate_video_aliases(self):
        for invalid in ({"views": -1}, {"views": True}, {"published": day(-1)}, {"subscribers": 1.5},
                        {"multiple": 7}, {"method": "test"}, {"multiple": float("inf"), "method": "test"},
                        {"url": "https://youtube.com@example.org/watch?v=fixture0002"},
                        {"url": "https://youtube.com/watch?v=fixture0001&list=test"},
                        {"url": "file:///example.mp4"}, {"url": "https://youtu.be/short"},
                        {"url": "https://youtube.com/shorts/fixture0002", "format": "long"}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                discover.shortlist(sample(video(1), video(2, **invalid)), discover.brief(REQUEST))

    def test_invalid_shortlist_writes_no_report(self):
        result = discover.prepare(self.root, dict(REQUEST, format="long"))
        for change in ({"name": " paper FOLDING "}, {"format": "short"}, {"pilot": ""},
                       {"evidence": None}, {"signal": "verified"}, {"script": True}):
            data = sample()
            data["options"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                discover.compare(self.root, result["id"], data)
        for change in ({"options": []}, {"options": sample()["options"] * 2}, {"as_of": day(-1)},
                       {"as_of": "yesterday"}, {"recommendation": "D"}, {"reason": "  "}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                discover.compare(self.root, result["id"], {**sample(), **change})
        self.assertEqual(list(Path(result["path"]).parent.iterdir()), [Path(result["path"])])

    def test_replay_and_revisions_never_overwrite_or_select_stale_options(self):
        result = discover.prepare(self.root, REQUEST)
        identifier = result["id"]
        again = discover.prepare(self.root, {**REQUEST, **discover.DEFAULTS})
        self.assertEqual((again["status"], again["id"]), ("existing", identifier))
        other = discover.prepare(self.root, dict(REQUEST, interests="Paper boats"))
        self.assertNotEqual(identifier, other["id"])
        first = discover.compare(self.root, identifier, sample())
        path = Path(first["path"])
        before = (path.stat().st_mtime_ns, path.read_bytes())
        repeated = discover.compare(self.root, identifier, sample())
        self.assertEqual(repeated, dict(first, status="existing"))
        second = discover.compare(self.root, identifier, sample(video(2)))
        self.assertNotEqual(first["revision"], second["revision"])
        self.assertEqual(before, (path.stat().st_mtime_ns, path.read_bytes()))
        for wrong_id, revision, pick in ((identifier, first["revision"], "A"), (other["id"], second["revision"], "A"),
                                         (identifier, second["revision"], "E"), ("../escape", second["revision"], "A")):
            with self.assertRaises(ValueError):
                discover.choose(self.root, wrong_id, revision, pick)
        report = Path(second["path"])
        original = report.read_bytes()
        report.write_bytes(original + b"\n")
        with self.assertRaisesRegex(ValueError, "changed"):
            discover.load_report(self.root, identifier, second["revision"])
        report.write_bytes(original.replace(b"Paper folding", b"Wrong direction"))
        with self.assertRaisesRegex(ValueError, "changed"):
            discover.choose(self.root, identifier, second["revision"], "B")
        Path(result["path"]).write_bytes(b"{}")
        with self.assertRaises(ValueError):
            discover.prepare(self.root, REQUEST)

    def test_private_workspace_and_reparse_boundaries(self):
        repo = self.home / "source"
        (repo / "discovery" / ".git").mkdir(parents=True)
        for workspace in (install.KIT, repo):
            with self.assertRaisesRegex(ValueError, "outside"):
                discover.prepare(workspace, REQUEST)
        result = discover.prepare(self.root, REQUEST)
        latest = discover.compare(self.root, result["id"], sample())
        original = Path.lstat
        for linked in (self.root / "discovery", Path(result["path"]), Path(latest["path"])):
            def reparse(path):
                if path == linked:
                    return SimpleNamespace(st_file_attributes=0x400)
                if linked in path.parents:
                    self.fail("Descended through a reparse point")
                return original(path)

            with patch.object(Path, "lstat", reparse), self.assertRaises(ValueError):
                discover.load_report(self.root, result["id"], latest["revision"])


if __name__ == "__main__":
    unittest.main()
