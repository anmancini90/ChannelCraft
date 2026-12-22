"""The workstation check is optional and never needs a real editor or account."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import channelcraft as desk


class CreativeTools(unittest.TestCase):
    def test_windows_separate_app_and_cli(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(desk.sys, "platform", "win32"), \
                patch.dict(os.environ, {"LOCALAPPDATA": tmp}), \
                patch.object(Path, "home", return_value=Path(tmp)), \
                patch.object(desk.shutil, "which", return_value=None):
            base = Path(tmp) / "Programs" / "ArtCraft"
            for name, binary in [("PhotoCraft", "photocraft.exe"),
                                 ("EffectCraft", "effectcraft-cli.exe")]:
                (base / name).mkdir(parents=True)
                (base / name / binary).touch()
            found = desk.artcraft_tools()
            self.assertEqual(found["PhotoCraft"], {"app_found": True, "cli_found": False})
            self.assertEqual(found["EffectCraft"], {"app_found": False, "cli_found": True})
            self.assertEqual(found["FilmCraft"], {"app_found": False, "cli_found": False})
            self.assertNotIn(tmp, str(found))

    def test_macos_app_and_standalone_cli(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(desk.sys, "platform", "darwin"), \
                patch.object(Path, "home", return_value=Path(tmp)), \
                patch.object(desk.shutil, "which", side_effect=lambda s: s == "filmcraft-cli"):
            (Path(tmp) / "Applications/FilmCraft.app").mkdir(parents=True)
            self.assertEqual(desk.artcraft_tools()["FilmCraft"],
                             {"app_found": True, "cli_found": True})

    def test_path_only_and_no_tools(self):
        with patch.object(desk.sys, "platform", "linux"), \
                patch.object(desk.shutil, "which", side_effect=lambda s: s == "effectcraft-cli"):
            self.assertEqual(desk.artcraft_tools()["EffectCraft"],
                             {"app_found": False, "cli_found": True})
        with patch.object(desk.sys, "platform", "linux"), \
                patch.object(desk.shutil, "which", return_value=None):
            result = desk.artcraft_tools()
            self.assertEqual(len(result), 3)
            self.assertTrue(all(not any(row.values()) for row in result.values()))
