"""Check the two renderers share a single, blank first-run card."""
import tempfile
import unittest
from pathlib import Path

from scripts import present


class PresentationTests(unittest.TestCase):
    def test_browser_copy_is_current_and_offline(self):
        html = present.OFFLINE.read_text(encoding="utf-8")
        self.assertEqual(html, present.browser())
        self.assertIn("data-channelcraft-local", html)
        self.assertIn("connect-src 'none'", html)
        self.assertIn(present.source().strip(), html)

    def test_card_can_be_shown_twice_without_reusing_answers(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder).resolve()
            first = Path(present.inline(output))
            self.assertEqual(first.parent, output)
            self.assertEqual(first.read_text(encoding="utf-8"), present.source())
            first.write_text("existing user revision", encoding="utf-8")
            second = Path(present.inline(output))
            self.assertNotEqual(first, second)
            self.assertEqual(first.read_text(encoding="utf-8"), "existing user revision")
            self.assertEqual(second.read_text(encoding="utf-8"), present.source())

    def test_requires_separate_existing_output_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            missing = Path(folder) / "missing"
            for bad in (missing, present.KIT, present.FRAGMENT.parent):
                with self.assertRaises(ValueError):
                    present.inline(bad)
            self.assertFalse(missing.exists())


if __name__ == "__main__":
    unittest.main()
