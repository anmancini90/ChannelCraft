"""Confirm only a deliberate selection crosses from research to the private desk."""
from datetime import date
import json
from pathlib import Path
import tempfile
import unittest

from scripts import discover, onboard, present


class PhaseZero(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.channels = self.root / "channels"
        self.channels.mkdir()
        request = {"schema": 1, "route": "discover", "time": "light", "style": "faceless",
                   "interests": "private setup preference"}
        self.id = discover.prepare(self.root, request)["id"]
        self.data = {
            "as_of": date.today().isoformat(),
            "recommendation": "A", "reason": "Lowest cost",
            "options": [
                {"name": name, "format": "short", "angle": "Show two alternatives",
                 "pilot": "A controlled test", "risk": "No evidence yet", "fit": "One hour",
                 "evidence": []}
                for name in ("Small gardens", "Travel maps", "Home lighting")
            ]
        }
        self.record = discover.compare(self.root, self.id, self.data)
        self.rev = self.record["revision"]
        self.pick = {"schema": 1, "route": "choose", "id": self.id, "revision": self.rev, "pick": "B"}

    def test_selection_is_explicit_persisted_and_replay_safe(self):
        html = present.shortlist(self.root, self.id, self.rev)
        self.assertNotIn("private setup preference", html)
        self.assertIn("Exploratory", html)
        self.assertNotIn("__CC_REPORT__", html)
        preview = onboard.activate(self.channels, self.pick, check=True)
        self.assertEqual(preview["status"], "planned")
        self.assertEqual(list(self.channels.iterdir()), [])
        saved = onboard.activate(self.channels, self.pick)
        profile = json.loads(Path(saved["profile"]).read_text(encoding="utf-8"))
        self.assertEqual(profile["setup"]["idea"], "Travel maps")
        self.assertEqual((profile["style"], profile["format"]), ("faceless", "short"))
        self.assertEqual(profile["setup"]["format"], "decide")
        self.assertEqual(profile["provisional"]["format"], "short")
        self.assertEqual(profile["discovery"]["pick"], "B")
        self.assertEqual(profile["discovery"]["time"], "light")
        self.assertEqual(profile["discovery"]["budget"], "free")
        origin = profile["discovery"]["source"]
        self.assertEqual((Path(saved["folder"]) / origin).resolve(), Path(self.record["path"]))
        hq = Path(saved["hq"]).read_text(encoding="utf-8")
        for content in (origin, "Up to 2 hours", "Free tools only", "Exploratory", "One hour"):
            self.assertIn(content, hq)
        self.assertFalse(list((Path(saved["folder"]) / "episodes").iterdir()))
        pitches = Path(saved["pitches"])
        pitches.write_text("Keep my review", encoding="utf-8")
        self.assertEqual(onboard.activate(self.channels, self.pick)["status"], "existing")
        self.assertEqual(pitches.read_text(encoding="utf-8"), "Keep my review")

    def test_follow_long_suggestion_without_setting_a_channel_default(self):
        self.data["options"][1]["format"] = "long"
        report = discover.compare(self.root, self.id, self.data)
        result = onboard.activate(self.channels, dict(self.pick, revision=report["revision"]))
        profile = json.loads(Path(result["profile"]).read_text(encoding="utf-8"))
        self.assertEqual(profile["setup"]["format"], "decide")
        self.assertEqual(profile["format"], "long")
        self.assertEqual(profile["provisional"], {"format": "long"})

    def test_reject_wrong_folder_unissued_and_outdated_picks(self):
        for msg in ({"schema": 1, "route": "discover"}, dict(self.pick, pick="D"),
                    dict(self.pick, extra="go"), dict(self.pick, schema=True)):
            with self.assertRaises(ValueError):
                onboard.activate(self.channels, msg)
        with self.assertRaises(ValueError):
            onboard.activate(self.root, self.pick)
        self.data["reason"] = "Different evidence"
        discover.compare(self.root, self.id, self.data)
        with self.assertRaisesRegex(ValueError, "stale"):
            onboard.activate(self.channels, self.pick)
        with self.assertRaisesRegex(ValueError, "stale"):
            present.shortlist(self.root, self.id, self.rev)
        self.assertFalse(list(self.channels.iterdir()))

    def test_untrusted_title_and_local_browser(self):
        title = "</script><script>untrusted()</script>"
        self.data["options"][2]["evidence"] = [{
            "url": "https://www.youtube.com/shorts/synthetic01", "title": title,
            "creator": "@fiction", "views": None, "published": date.today().isoformat()
        }]
        record = discover.compare(self.root, self.id, self.data)
        thumbs = Path(record["path"]).parent / "thumbs"
        thumbs.mkdir()
        (thumbs / "synthetic01.jpg").write_bytes(b"<svg>not a photo</svg>")
        raw = present.shortlist(self.root, self.id, record["revision"], thumbnails=True)
        self.assertNotIn(title, raw)
        self.assertNotIn("not a photo", raw)
        data = raw.split('id="cc-report">', 1)[1].split("</script>", 1)[0]
        self.assertEqual(json.loads(data)["options"][2]["evidence"][0]["title"], title)
        html = Path(present.inline(self.root, raw, standalone=True)).read_text(encoding="utf-8")
        self.assertIn("data-channelcraft-local", html)
        self.assertIn("connect-src 'none'", html)
        self.assertFalse(list(self.channels.iterdir()))


if __name__ == "__main__":
    unittest.main()
