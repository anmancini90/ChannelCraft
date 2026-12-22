"""Exercise only disposable local folders, including on an installed second copy."""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import install


class Installer(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name).resolve()
        self.dest = self.base / "Studio café"

    def call(self, script, *args, ok=True):
        p = subprocess.run([sys.executable, "-B", str(script), *map(str, args)],
                           cwd=self.base, capture_output=True, text=True)
        if not ok:
            self.assertEqual(p.returncode, 1, p.stderr)
            self.assertEqual(json.loads(p.stderr)["status"], "error")
            return
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def test_new_project_then_resume_in_a_fresh_process(self):
        # Freeze one release for the duration of the test, even during documentation edits.
        checkout = self.base / "release"
        for name in install.FILES:
            target = checkout / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(install.checked_file(install.KIT, name))
        source = checkout / "scripts/install.py"
        args = ("--dest", self.dest)
        plan = self.call(source, *args, "--check")
        self.assertEqual(plan["status"], "ready")
        self.assertEqual(list(self.base.iterdir()), [checkout])
        result = self.call(source, *args)
        self.assertEqual(result["status"], "installed")
        self.assertEqual(result["root"], str(self.dest))
        skill = self.dest / ".agents/skills/channelcraft"
        self.assertEqual(Path(result["skill"]), skill / "SKILL.md")
        self.assertIn("name: channelcraft", Path(result["skill"]).read_text(encoding="utf-8"))
        self.assertTrue((skill / "agents/openai.yaml").is_file())
        self.assertTrue(Path(result["onboard"]).is_file())
        self.assertEqual(Path(result["planner"]).read_bytes(),
                         (checkout / "setup/start.html").read_bytes())
        for name in ("AGENTS.md", "CLAUDE.md"):
            route = (self.dest / name).read_text(encoding="utf-8")
            self.assertIn(".agents/skills/channelcraft/SKILL.md", route)
            self.assertIn("--root channels", route)
        if os.name == "posix":
            self.assertEqual(self.dest.stat().st_mode & 0o077, 0)
        channels = Path(result["channels"])
        self.assertEqual(channels, self.dest / "channels")
        self.assertEqual(list(channels.iterdir()), [])
        cmd = (result["desk"], "--root", channels)
        setup = self.base / "answers.json"
        setup.write_text(json.dumps({"schema": 1, "channel": "demo", "style": "host",
                                     "format": "short", "idea": "Lighting for renters"}),
                         encoding="utf-8")
        channel = self.call(result["onboard"], "--root", channels, "--input", setup)
        self.assertTrue(Path(channel["hq"]).is_file())
        self.assertEqual(self.call(*cmd, "list")["channels"], ["demo"])
        first = self.call(*cmd, "start", "demo", "lamp", "--idea", "Bounce a desk lamp")
        note = Path(first["note"])
        note.write_text("Keep this private test note.", encoding="utf-8")
        self.assertTrue(Path(first["contract"]).is_relative_to(skill))
        stamp = Path(result["manifest"]).stat().st_mtime_ns
        self.assertEqual(self.call(source, *args)["status"], "unchanged")
        installed = skill / "scripts/install.py"
        self.assertEqual(self.call(installed, *args, "--check")["status"], "unchanged")
        self.assertEqual(Path(result["manifest"]).stat().st_mtime_ns, stamp)
        self.assertEqual(note.read_text(encoding="utf-8"), "Keep this private test note.")
        self.assertEqual(self.call(*cmd, "brief", "demo", "lamp")["idea"], "Bounce a desk lamp")

    def fixture(self):
        """A deliberately dirty checkout, separate from both source and destination."""
        source = self.base / "kit"
        for name in install.FILES:
            p = source / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"sample")
        mock = patch.object(install, "KIT", source)
        mock.start()
        self.addCleanup(mock.stop)
        return source

    def test_only_release_files_travel(self):
        source = self.fixture()
        for name in (".env", "scripts/__pycache__/x.pyc", "scripts/unrelated.py",
                     "setup/.secret", "docs/extra.md", "examples/profile.json",
                     "examples/demo.mp4", "channels/other/profile.json"):
            p = source / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"do not copy")
        child = self.dest / "nested"
        install.install(child, check=True)
        self.assertFalse(self.dest.exists())
        installed = install.install(child)
        kit = Path(installed["kit"])
        actual = {p.relative_to(kit).as_posix() for p in kit.rglob("*") if p.is_file()}
        self.assertEqual(actual, set(install.FILES))
        self.assertEqual([p for p in child.rglob("*") if p.is_file() and
                          b"do not copy" in p.read_bytes()], [])

    def test_unrelated_destination_and_source_protected(self):
        source = self.fixture()
        self.dest.mkdir()
        repo = self.base / "repo"
        repo.mkdir()
        (repo / ".git").touch()
        for path in (source, source / "sub", self.base, self.dest,
                     self.base / ".agents/skills/demo", self.base / ".codex/work", repo / "private"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                install.install(path)
        old = self.dest / "AGENTS.md"
        old.write_bytes(b"owner")
        for path in (old, self.dest):
            with self.assertRaises(ValueError):
                install.install(path)
        self.assertEqual(list(self.dest.iterdir()), [old])
        self.assertEqual(old.read_bytes(), b"owner")

    def test_no_repair_or_upgrade_over_user_changes(self):
        source = self.fixture()
        result = install.install(self.dest)
        for name in ("skill", "planner", "manifest"):
            path = Path(result[name])
            old = path.read_bytes()
            path.write_bytes(b"x" * len(old))
            with self.subTest(name=name), self.assertRaises(ValueError):
                install.install(self.dest)
            self.assertEqual(path.read_bytes(), b"x" * len(old))
            path.write_bytes(old)
        (source / "SKILL.md").write_bytes(b"different release")
        with self.assertRaises(ValueError):
            install.install(self.dest)
        self.assertEqual(Path(result["skill"]).read_bytes(), b"sample")
        (source / "SKILL.md").write_bytes(b"sample")
        Path(result["planner"]).unlink()
        with self.assertRaises(FileNotFoundError):
            install.install(self.dest)
        self.assertFalse(Path(result["planner"]).exists())

    def test_missing_or_failed_copy_has_no_partial_result(self):
        source = self.fixture()
        target = self.dest / "nested"
        with patch.object(install, "verify", side_effect=OSError("verification failed")):
            with self.assertRaises(OSError):
                install.install(target)
        self.assertEqual(list(self.base.iterdir()), [source])
        (source / "scripts/board.py").unlink()
        with self.assertRaises(FileNotFoundError):
            install.install(target)
        self.assertFalse(self.dest.exists())

    def test_transient_windows_lock_and_collision_during_retry(self):
        self.fixture()
        locked = PermissionError("brief Windows file lock")
        locked.winerror = 5
        rename = Path.rename
        attempts = []

        def briefly_locked(tree, dest):
            attempts.append(dest)
            if len(attempts) == 1:
                raise locked
            return rename(tree, dest)

        with patch.object(Path, "rename", briefly_locked), patch.object(install.time, "sleep"):
            self.assertEqual(install.install(self.dest)["status"], "installed")
        self.assertEqual(attempts, [self.dest, self.dest])
        self.assertEqual(install.install(self.dest)["status"], "unchanged")

        other = self.base / "Another project"
        with patch.object(Path, "rename", side_effect=locked) as move, \
                patch.object(install.time, "sleep", side_effect=lambda delay: other.mkdir()), \
                self.assertRaisesRegex(ValueError, "Destination changed"):
            install.install(other)
        self.assertEqual(move.call_count, 1)
        self.assertEqual(list(other.iterdir()), [])

    def test_persistent_access_failure_does_not_leave_a_partial_install(self):
        self.fixture()
        locked = PermissionError("Access denied")
        locked.winerror = 5
        with patch.object(Path, "rename", side_effect=locked) as move, \
                patch.object(install.time, "sleep"), self.assertRaises(PermissionError):
            install.install(self.dest)
        self.assertEqual(move.call_count, 4)
        self.assertFalse(self.dest.exists())

    def test_directory_appears_during_staging(self):
        self.fixture()

        def collision(*args):
            self.dest.mkdir()
            (self.dest / "keep.txt").write_bytes(b"owner")

        with patch.object(install, "verify", side_effect=collision), self.assertRaises(ValueError):
            install.install(self.dest)
        self.assertEqual((self.dest / "keep.txt").read_bytes(), b"owner")
        self.assertFalse((self.dest / ".agents").exists())

    def test_link_and_reparse_checks_without_windows_link_privileges(self):
        source = self.fixture()
        actual = Path.lstat
        for target, attributes in (
            (self.base, {"st_mode": stat.S_IFLNK}),
            (source / "SKILL.md", {"st_mode": stat.S_IFREG, "st_nlink": 2}),
            (source / "setup", {"st_mode": stat.S_IFDIR,
                                "st_file_attributes": stat.FILE_ATTRIBUTE_REPARSE_POINT}),
        ):
            def lookup(path):
                return SimpleNamespace(**attributes) if path == target else actual(path)

            with self.subTest(target=target), patch.object(Path, "lstat", lookup), \
                    self.assertRaises(ValueError):
                install.install(self.dest)
            self.assertFalse(self.dest.exists())

    def test_cli_failure_is_machine_readable(self):
        self.dest.mkdir()
        self.call(install.KIT / "scripts/install.py", "--dest", self.dest, "--check", ok=False)
        self.assertEqual(list(self.dest.iterdir()), [])
