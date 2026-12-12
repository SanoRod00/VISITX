"""Shrink the sign clips in cloud/media for phones on slow links.

Each cloud/media/<name>.mp4 is re-encoded with ffmpeg to H.264, 480 px
wide, CRF 28, preset veryfast, no sound, +faststart, under the SAME file
name, so every URL and cache key stays right. The original is kept in
cloud/media/originals/<name>.mp4 (gitignored with the rest of
cloud/media). A clip with an original there is already done and skipped.
If the new file would be bigger, the original stays in place.

    py scripts/compress_clips.py            all clips
    py scripts/compress_clips.py --dry-run  list what it would do

Afterwards press "Make ... stops ready" in the Studio's Setup, which writes
each clip's new size, then Publish.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / "cloud" / "media"
ORIGINALS = MEDIA / "originals"


def find_ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    # winget puts its alias here; a shell opened before the install has no PATH to it.
    links = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links" / "ffmpeg.exe"
    if links.is_file():
        return str(links)
    sys.exit("ffmpeg not found. Install it: winget install Gyan.FFmpeg")


def kb(size: int) -> str:
    return f"{size / 1_000_000:.1f} MB" if size >= 1_000_000 else f"{max(1, round(size / 1000))} kB"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="List the clips without encoding.")
    args = parser.parse_args()
    clips = sorted(path for path in MEDIA.glob("*.mp4") if path.is_file())
    if not clips:
        print("No clips in cloud/media.")
        return 0
    ffmpeg = "" if args.dry_run else find_ffmpeg()
    ORIGINALS.mkdir(exist_ok=True)
    before_total = after_total = 0
    failed = 0
    for clip in clips:
        original = ORIGINALS / clip.name
        size = clip.stat().st_size
        if original.exists():
            print(f"skip {clip.name[:12]}: already done, {kb(original.stat().st_size)} -> {kb(size)}")
            continue
        if args.dry_run:
            print(f"would compress {clip.name[:12]}: {kb(size)}")
            continue
        temporary = clip.with_name(clip.stem + ".compressing.mp4")
        command = [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(clip),
            "-vf", "scale=480:-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "28",
            "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", str(temporary),
        ]
        done = subprocess.run(command, capture_output=True, text=True, check=False)
        if done.returncode != 0 or not temporary.is_file():
            temporary.unlink(missing_ok=True)
            print(f"FAILED {clip.name[:12]}: {done.stderr.strip()[-300:]}", file=sys.stderr)
            failed += 1
            continue
        new_size = temporary.stat().st_size
        shutil.copy2(clip, original)                 # the original is safe before anything moves
        if new_size < size:
            os.replace(temporary, clip)              # same name: URLs and keys stay right
            print(f"compressed {clip.name[:12]}: {kb(size)} -> {kb(new_size)} ({100 * new_size // size}%)")
        else:
            temporary.unlink()
            new_size = size
            print(f"kept {clip.name[:12]}: {kb(size)}, the encode was not smaller")
        before_total += size
        after_total += new_size
    if before_total:
        print(f"total: {kb(before_total)} -> {kb(after_total)}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
