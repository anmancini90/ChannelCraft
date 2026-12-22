"""Read-only technical checks for a local video export. No publish or approval action."""

import argparse
import json
import math
from pathlib import Path
import re
import shutil
import subprocess


class Incomplete(Exception):
    """Some requested evidence could not be collected."""


def local_file(name):
    if name.startswith(("//", "\\\\")) or "://" in name:
        raise ValueError("Use a local file, not a network path or URL.")
    path = Path(name).absolute()
    if not path.is_file() or not path.stat().st_size:
        raise ValueError(f"Missing or empty file: {path.name}")
    return path


def run_tool(name, *args):
    binary = shutil.which(name)
    if not binary:
        raise Incomplete(f"{name} is unavailable on PATH.")
    try:
        result = subprocess.run(
            [binary, "-v", "error", "-protocol_whitelist", "file", *args],
            stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace",
        )
    except OSError as exc:
        raise Incomplete(f"Could not run {name}: {exc}") from exc
    if result.returncode < 0 or result.returncode >= 0xC0000000:
        raise Incomplete(f"{name} stopped unexpectedly (status {result.returncode}).")
    if result.returncode or result.stderr.strip():
        raise ValueError(f"{name}: {result.stderr.strip() or 'command failed'}")
    return result.stdout


def positive(value):
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return number if math.isfinite(number) and number > 0 else None


def probe(path):
    raw = run_tool("ffprobe", "-show_streams", "-show_format", "-of", "json", str(path))
    try:
        data = json.loads(raw)
        streams = data["streams"]
        video = [s for s in streams if s["codec_type"] == "video"
                 and not s.get("disposition", {}).get("attached_pic")]
        audio = [s for s in streams if s["codec_type"] == "audio"]
        container = data.get("format", {}).get("duration")
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise Incomplete("Cannot read stream information from ffprobe.") from exc
    if not video:
        raise ValueError("No video stream found. Cover artwork alone is insufficient.")
    for track in video:
        if not all(positive(track.get(k)) for k in ("width", "height")):
            raise Incomplete("Could not verify frame dimensions.")
        if str(track.get("nb_frames")) == "0":
            raise ValueError("Video stream reports zero frames.")
        print(f"Video: {track['width']}x{track['height']} pixels, "
              f"{track.get('codec_name', '?')}, average fps {track.get('avg_frame_rate', '?')}, "
              f"reported frames {track.get('nb_frames', '?')}")
    if not audio:
        print("REVIEW: No audio stream. Confirm that a silent export is intentional.")
    for track in audio:
        if not all(positive(track.get(k)) for k in ("channels", "sample_rate")):
            raise Incomplete("Could not verify audio channel count or sample rate.")
        print(f"Audio: {track.get('codec_name', '?')}, {track['channels']} channel(s), "
              f"{track['sample_rate']} Hz, duration {track.get('duration', '?')} s")
    duration = positive(video[0].get("duration"))
    if duration is None and video[0].get("duration") not in (None, "N/A"):
        raise ValueError("Invalid video duration.")
    if duration is None:
        duration = positive(container)
        if duration is None:
            raise Incomplete("No positive video or container duration. Check the timeline manually.")
        print("REVIEW: Using container duration. Confirm the actual final picture and cue.")
    if len(video) > 1:
        print("REVIEW: Multiple video streams. Caption bounds use the first picture stream.")
    print(f"Duration used for timing: {duration:.3f} s")
    return duration


STAMP = r"(\d{2,}):([0-5]\d):([0-5]\d),(\d{3})"


def milliseconds(parts):
    hours, minutes, seconds, ms = map(int, parts)
    return ((hours * 60 + minutes) * 60 + seconds) * 1000 + ms


def captions(path, duration):
    text = path.read_text(encoding="utf-8-sig").strip()
    if not text:
        raise ValueError("SRT has no cues.")
    blocks = re.split(r"\n\s*\n", text)
    previous_start = last_end = 0
    for index, block in enumerate(blocks, 1):
        lines = block.strip().splitlines()
        if len(lines) < 3 or not lines[0].strip().isdecimal() or not "".join(lines[2:]).strip():
            raise ValueError(f"SRT cue {index} needs a number, timing and text.")
        match = re.fullmatch(rf"{STAMP}\s+-->\s+{STAMP}", lines[1].strip())
        if not match or any(re.match(rf"{STAMP}\s*-->", line.strip()) for line in lines[2:]):
            raise ValueError(f"Check SRT timing or missing separator at cue {index}.")
        start = milliseconds(match.groups()[:4])
        end = milliseconds(match.groups()[4:])
        if start < previous_start or start >= end:
            raise ValueError(f"Reversed, empty or out-of-order SRT cue {index}.")
        if duration is not None and end > round(duration * 1000):
            raise ValueError(f"SRT cue {index} ends beyond the media duration.")
        if start < last_end:
            print(f"REVIEW: SRT cue {index} overlaps a previous cue.")
        previous_start, last_end = start, max(last_end, end)
    print(f"SRT: {len(blocks)} cue(s), final end {last_end / 1000:.3f} s")
    if duration is None:
        print("UNCHECKED: Cannot compare cues with the media duration.")


def decode(path):
    # Uppercase V excludes cover art. Require output from every mapped stream.
    run_tool("ffmpeg", "-nostdin", "-xerror", "-abort_on", "empty_output_stream",
             "-i", str(path), "-map", "0:V", "-map", "0:a?", "-f", "null", "-")
    print("Decoded video and any audio to the end without reported errors.")


def main(argv=None):
    parser = argparse.ArgumentParser(
        usage="python scripts/media_check.py FILE [--captions FILE.srt] [--format short|long] [--decode]",
        description=__doc__ + " Needs ffprobe on PATH. Use trusted local files only.",
        epilog="Exit 0: requested technical checks complete. 1: error. 2: missing evidence or "
               "usage error. If a tool is missing, inspect properties and play the full export "
               "in a local editor. Always verify the picture, sound and captions yourself.",
    )
    parser.add_argument("file", metavar="FILE", help="local video export")
    parser.add_argument("--captions", metavar="FILE.srt", help="check numbered UTF-8 SRT cues and times")
    parser.add_argument("--format", choices=("short", "long"), help="choose a manual viewing prompt only")
    parser.add_argument("--decode", action="store_true", help="also decode all video and audio via ffmpeg on PATH")
    args = parser.parse_args(argv)
    try:
        path = local_file(args.file)
    except (ValueError, OSError) as error:
        print(f"ERROR: {error}")
        return 1

    errors, incomplete = [], []

    def check(task, *params):
        try:
            return task(*params)
        except Incomplete as exc:
            incomplete.append(str(exc))
        except (ValueError, OSError) as exc:
            errors.append(str(exc))

    duration = check(probe, path)
    if args.captions:
        check(lambda: captions(local_file(args.captions), duration))
    else:
        print("UNCHECKED: No external SRT supplied.")
    if args.decode:
        check(decode, path)
    else:
        print("UNCHECKED: Full decode skipped. Use --decode to test playback data.")
    for message in errors:
        print(f"ERROR: {message}")
    for message in incomplete:
        print(f"INCOMPLETE: {message}")
    if incomplete:
        print("Inspect stream properties, timestamps and full playback in a local editor.")
    if args.format == "short":
        print("Review the short on a phone for cropping, captions and interface overlap.")
    elif args.format == "long":
        print("Review the long cut through scene changes, breaks and end credits.")
    print("Manual review required: watch the full cut, listen for sync and mix issues, "
          "and check caption accuracy and readability. This is not approval.")
    return 1 if errors else 2 if incomplete else 0


if __name__ == "__main__":
    raise SystemExit(main())
