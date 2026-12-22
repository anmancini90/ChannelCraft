from pathlib import Path
import tempfile
import unittest

from scripts.compare import load, score


class Comparison(unittest.TestCase):
    def setUp(self):
        self.rows = load(Path(__file__).resolve().parents[1] / "examples" / "observations.csv")

    def test_peer_selection(self):
        result = score(self.rows, "desk-test")
        self.assertEqual((result["multiple"], result["peer_count"], result["typical_example"]),
                         (7, 5, "one-window"))
        self.assertNotIn("desk-test", result["peers"])
        self.assertTrue(result["review_at_5x"])

    def test_missing_data_and_zero(self):
        with self.assertRaisesRegex(ValueError, "eligible"):
            score(self.rows[:5], "desk-test")
        for row in self.rows[1:]:
            row["views"] = 0
        with self.assertRaisesRegex(ValueError, "zero"):
            score(self.rows, "desk-test")

    def test_age_controls(self):
        self.rows[0]["age"] = 200
        with self.assertRaisesRegex(ValueError, "window"):
            score(self.rows, "desk-test")
        self.assertEqual(score(self.rows, "desk-test", True)["mode"], "exploratory")
        self.rows[0]["age"] = 10
        with self.assertRaises(ValueError):
            score(self.rows, "desk-test", True)

    def test_no_duplicate_or_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            csv = Path(folder) / "input.csv"
            h = "channel,video,format,published_at,observed_at,views\n"
            row = "a,b,long,2025-01-01T10:00Z,2025-01-02T10:00Z,5\n"
            for bad in (row * 2, row[:-2], row.replace("Z", "")):
                csv.write_text(h + bad, encoding="utf-8")
                with self.assertRaises(ValueError):
                    load(csv)
