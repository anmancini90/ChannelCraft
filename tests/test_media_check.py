"""Local synthetic files only. The integration test is optional."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import media_check as media


CUE = "1\n00:00:00,000 --> 00:00:00,500\nStart.\n"
VIDEO = {"codec_type": "video", "width": 120, "height": 80, "duration": "1.0"}
AUDIO = {"codec_type": "audio", "sample_rate": "44100", "channels": 1}


class CheckMedia(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.video = Path(temp.name) / "a local cut.mp4"
        self.video.write_bytes(b"synthetic placeholder")
        self.srt = self.video.with_suffix(".srt")
        self.srt.write_text(CUE, encoding="utf-8-sig")

    def invoke(self, *args):
        out = StringIO()
        with redirect_stdout(out):
            status = media.main([str(self.video), "--captions", str(self.srt), *args])
        return status, out.getvalue()

    def test_no_tools_still_checks_srt(self):
        with patch.object(shutil, "which", return_value=None):
            status, message = self.invoke("--decode")
            self.assertEqual(status, 2)
            for phrase in ("ffprobe", "ffmpeg", "local editor", "1 cue", "Cannot compare"):
                self.assertIn(phrase, message)
            self.srt.write_text("bad", encoding="utf-8")
            self.assertEqual(self.invoke()[0], 1)

    def test_missing_decode_tool_and_unreadable_probe_output(self):
        valid = json.dumps({"streams": [VIDEO, AUDIO]})
        with patch.object(media, "run_tool", side_effect=[valid, media.Incomplete("no ffmpeg")]):
            self.assertEqual(self.invoke("--decode")[0], 2)
        for raw in ("not JSON", "{}", '{"streams": null}'):
            with patch.object(media, "run_tool", return_value=raw):
                self.assertEqual(self.invoke()[0], 2)

    def test_covers_missing_frames_and_invalid_durations(self):
        for stream in (AUDIO, dict(VIDEO, disposition={"attached_pic": 1}),
                       dict(VIDEO, nb_frames="0"), dict(VIDEO, duration="NaN")):
            with patch.object(media, "run_tool", return_value=json.dumps({"streams": [stream]})):
                self.assertEqual(self.invoke()[0], 1)
        for streams in ([dict(VIDEO, width=0)], [dict(VIDEO, duration="N/A")],
                        [VIDEO, dict(AUDIO, channels=0)]):
            with patch.object(media, "run_tool", return_value=json.dumps({"streams": streams})):
                self.assertEqual(self.invoke()[0], 2)

    def test_silent_video_and_overlap_are_reported_for_review(self):
        self.srt.write_text(CUE + "\n2\n00:00:00,400 --> 00:00:00,990\nEnd.\n", encoding="utf-8")
        data = {"streams": [dict(VIDEO, duration="N/A")], "format": {"duration": "1"}}
        with patch.object(media, "run_tool", return_value=json.dumps(data)):
            status, message = self.invoke("--format", "long")
        self.assertEqual(status, 0)
        for phrase in ("overlap", "container duration", "No audio stream", "long cut", "skipped"):
            self.assertIn(phrase, message)

    def test_caption_errors(self):
        for text in ("", CUE.replace(",500", ",000"), CUE.replace("00,500", "01,100"),
                     CUE.replace("Start.", ""), CUE.replace("00,500", "60,000"),
                     CUE + CUE, CUE.replace("00,000", "00,100") + "\n" + CUE):
            with self.subTest(text=text):
                self.srt.write_text(text, encoding="utf-8")
                with self.assertRaises(ValueError):
                    media.captions(self.srt, 1.0)

    def test_local_inputs_only_and_failed_decode(self):
        for name in ("https://example.invalid/export.mp4", r"\\server\share\cut", "//server/share"):
            with self.assertRaises(ValueError):
                media.local_file(name)
        info = json.dumps({"streams": [VIDEO, AUDIO]})
        with patch.object(shutil, "which", side_effect=lambda name: name), \
             patch.object(subprocess, "run", side_effect=[
                 subprocess.CompletedProcess([], 0, info, ""),
                 subprocess.CompletedProcess([], 1, "", "decode failed"),
             ]) as run:
            status, message = self.invoke("--decode")
        self.assertEqual(status, 1)
        self.assertIn("decode failed", message)
        for call in run.call_args_list:
            command = call.args[0]
            self.assertEqual(command[command.index("-protocol_whitelist") + 1], "file")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                         "optional integration needs ffmpeg and ffprobe on PATH")
    def test_real_video_with_and_without_audio(self):
        for sound in (True, False):
            with self.subTest(sound=sound):
                command = [shutil.which("ffmpeg"), "-v", "error", "-nostdin", "-y",
                           "-f", "lavfi", "-i", "color=blue:s=80x96:r=10:d=1"]
                if sound:
                    command += ["-f", "lavfi", "-i", "sine=duration=1", "-c:a", "aac"]
                subprocess.run(command + ["-c:v", "mpeg4", str(self.video)], check=True)
                original = self.video.read_bytes()
                status, message = self.invoke("--format", "short", "--decode")
                self.assertEqual(status, 0, message)
                self.assertIn("Decoded video", message)
                self.assertIn("Audio:" if sound else "No audio stream", message)
                self.assertEqual(self.video.read_bytes(), original)
