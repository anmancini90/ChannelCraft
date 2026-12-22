"""Black-box checks of both offline review formats, using only temporary fixtures."""
import json
from html.parser import HTMLParser
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from urllib.parse import unquote
from unittest.mock import patch

from scripts.board import markdown, render


class _Links(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.tags = []
        self.paths = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.paths.extend(value for key, value in attrs if key in ("src", "href"))


class BoardTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / "channel"
        (self.root / "episodes").mkdir(parents=True)
        self.profile = self.root / "profile.json"
        self.profile.write_text(json.dumps({
            "channel": self.root.name, "name": "Tea & Type", "audience": "bookbinders", "promise": "One repair per week.",
            "format": "short", "style": "faceless",
        }), encoding="utf-8")

    def episode(self, slug, **values):
        folder = self.root / "episodes" / slug
        folder.mkdir()
        record = {"title": slug, "revision": 2, "stage": "05-review",
                  "updated": "2026-08-01", "next_action": "Listen for the page turn."}
        record.update(values)
        record.update(channel=self.root.name, slug=slug)
        (folder / "episode.json").write_text(json.dumps(record), encoding="utf-8")
        return folder

    def test_misfiled_episode_and_profile_stay_private(self):
        item = self.episode("ours", title="Private listing") / "episode.json"
        original = json.loads(item.read_text(encoding="utf-8"))
        for wrong in ({"channel": "another"}, {"slug": "theirs"}, {"channel": None}):
            item.write_text(json.dumps({**original, **wrong}), encoding="utf-8")
            for page in (render(self.root), markdown(self.root)):
                self.assertNotIn("Private listing", page)
        item.write_text(json.dumps(original), encoding="utf-8")
        self.profile.write_text(json.dumps({"channel": "another", "name": "Other identity"}), encoding="utf-8")
        for page in (render(self.root), markdown(self.root)):
            self.assertNotIn("Private listing", page)
            self.assertNotIn("Other identity", page)

    def test_empty_channel_is_read_only(self):
        expected = set(self.root.rglob("*"))
        for text in (render(self.root), markdown(self.root)):
            self.assertIn("Start with one episode idea", text)
            self.assertIn("bookbinders", text)
        self.assertEqual(set(self.root.rglob("*")), expected)
        self.assertEqual(_Links(render(self.root)).paths, [])

    def test_matching_local_video_and_notes_first(self):
        folder = self.episode("red-book", title="Inside the red cover",
                              review=r"reviews\Take #1 (wide).MP4", format="long", style="host")
        (folder / "reviews").mkdir()
        (folder / "reviews" / "Take #1 (wide).MP4").write_bytes(b"video")
        for file in ("01-research.md", "05-review.md", "unrelated.md"):
            (folder / file).touch()
        self.episode("old", stage="complete", title="Prior story", next_action="Stale direction")
        self.episode("planning", stage="02-package", title="Future idea", updated="2027-02-01")
        html, index = render(self.root), markdown(self.root)
        for text in (html, index):
            self.assertLess(text.index("Inside the red cover"), text.index("Future idea"))
            self.assertLess(text.index("Future idea"), text.index("Prior story"))
            self.assertIn("Listen for the page turn", text)
            self.assertNotIn("Stale direction", text)
            self.assertIn("episodes/red-book/reviews/Take%20%231%20%28wide%29.MP4", text)
            self.assertIn("episodes/red-book/05-review.md", text)
            self.assertIn("episodes/red-book/01-research.md", text)
            self.assertIn("episodes/red-book/episode.json", text)
            self.assertNotIn("unrelated.md", text)
            self.assertNotIn(str(self.root), text)
            self.assertIn("Long", text)
            self.assertIn("Host", text)
        links = _Links(html)
        self.assertIn("video", links.tags)
        self.assertIn("controls playsinline", html)
        self.assertNotIn("autoplay", html)
        self.assertTrue(all((self.root / unquote(url)).is_file() for url in links.paths))

    def test_image_and_missing_media(self):
        folder = self.episode("blue", review="thumb-a.jpg")
        (folder / "thumb-a.jpg").write_bytes(b"photo")
        self.episode("missing", review="lost.mp4", updated="2027-02-01")
        (self.episode("empty", review="empty.mp4") / "empty.mp4").touch()
        html = render(self.root)
        self.assertIn("img", _Links(html).tags)
        for text in (html, markdown(self.root)):
            self.assertIn("episodes/blue/thumb-a.jpg", text)
            self.assertIn("Review unavailable", text)
            self.assertNotIn("lost.mp4", text)
            self.assertNotIn("empty.mp4", text)

    def test_dangerous_urls_and_browser_active_files(self):
        outside = self.root / "episodes" / "outside.jpg"
        outside.write_bytes(b"outside")
        urls = ("../outside.jpg", r"..\outside.jpg", str(outside), "//localhost/share/x.jpg",
                "javascript:alert(1)", "data:text/html,hello", "https://example.org/p.jpg",
                "file:///tmp/t.jpg", "%2E%2E/outside.jpg", "image.svg", "movie.html",
                "image.jpg#fragment", "C:photo.gif", "image.jpg:stream.png", "nul.jpg",
                ["file.mp4"], {"src": "file.jpg"})
        for i, url in enumerate(urls):
            folder = self.episode(f"ep-{i}", review=url)
            for name in ("image.svg", "movie.html"):
                (folder / name).write_bytes(b"unsafe")
        links = _Links(render(self.root))
        self.assertEqual(len(links.paths), len(urls))
        self.assertTrue(all(path.endswith("/episode.json") for path in links.paths))
        self.assertNotIn("[Open review]", markdown(self.root))

    def test_untrusted_text_cannot_add_tags_links_or_lines(self):
        payload = '</title><script>alert(1)</script><img src="https://a/b">\n## Added\n![[bad]] [x](file:///a)'
        self.profile.write_text(json.dumps({"channel": self.root.name, "name": payload}), encoding="utf-8")
        self.episode("safe", title=payload, next_action=payload, idea=payload, style=payload)
        html, index = render(self.root), markdown(self.root)
        self.assertNotIn("script", _Links(html).tags)
        self.assertNotIn("img", _Links(html).tags)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("default-src 'none'", html)
        for fragment in ("\n## Added", "<script", "![", "[[", "[x](", "file://", "https://"):
            self.assertNotIn(fragment, index)

    def test_completed_work(self):
        self.episode("done", stage="complete", title="Finished story")
        for text in (markdown(self.root), render(self.root)):
            self.assertIn("All episodes are complete", text)
            self.assertIn("Finished story", text)

    def test_corrupt_record_does_not_imply_everything_completed(self):
        (self.episode("broken") / "episode.json").write_bytes(b"\xff{")
        self.episode("done", stage="complete", title="Finished story")
        for text in (markdown(self.root), render(self.root)):
            self.assertIn("Check files", text)
            self.assertNotIn("All episodes are complete", text)
            self.assertIn("Finished story", text)
            self.assertNotIn("episodes/broken", text)

    def test_symlinked_records_notes_and_review_are_ignored(self):
        folder = self.episode("clean", review="reviews/bad.jpg")
        other = self.episode("linked")
        outside = self.root.parent / "outside"
        outside.mkdir()
        (outside / "bad.jpg").write_bytes(b"outside")
        (outside / "episode.json").write_text('{"stage":"05-review","title":"Secret"}', encoding="utf-8")
        def check():
            for text in (render(self.root), markdown(self.root)):
                for fragment in ("Secret", "bad.jpg", "05-review.md", "episodes/alias", "episodes/linked"):
                    self.assertNotIn(fragment, text)

        try:
            (folder / "reviews").symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            # Some Windows users cannot create symlinks. Build real targets
            # with synthetic link metadata and exercise the same paths.
            (folder / "reviews").mkdir()
            (folder / "reviews" / "bad.jpg").write_bytes(b"outside")
            (folder / "05-review.md").touch()
            alias = self.episode("alias", title="Secret")
            linked = {folder / "reviews", folder / "05-review.md", other / "episode.json", alias}
            original = Path.lstat
            with patch.object(Path, "lstat", lambda p: SimpleNamespace(st_mode=stat.S_IFLNK)
                              if p in linked else original(p)):
                check()
        else:
            (folder / "05-review.md").symlink_to(outside / "bad.jpg")
            (other / "episode.json").unlink()
            (other / "episode.json").symlink_to(outside / "episode.json")
            (self.root / "episodes" / "alias").symlink_to(outside, target_is_directory=True)
            check()

    def test_windows_reparse_point_is_never_descended(self):
        folder = self.episode("clean", review="reviews/secret.jpg")
        reviews = folder / "reviews"
        reviews.mkdir()
        (reviews / "secret.jpg").write_bytes(b"outside")
        original = Path.lstat

        def simulated(path):
            if path == reviews:
                return type("Junction", (), {"st_file_attributes": 0x400})()
            if path.parent == reviews:
                self.fail("Checked a child of a reparse point")
            return original(path)

        with patch.object(Path, "lstat", simulated):
            self.assertNotIn("secret.jpg", render(self.root))
            self.assertNotIn("secret.jpg", markdown(self.root))
