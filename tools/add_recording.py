#!/usr/bin/env python3
"""Add frames from another recording of the same routine to existing move folders.

The move timeline (start/end of each move, in seconds of the reference recording)
is read from training/<song>/clip_times.md. Given this recording's offset against
that timeline, each move's time range is cut from it, cropped to the dancer, and
written into the matching class folder next to the frames already there
(nothing is deleted).

Usage:
  python3 tools/add_recording.py --song rasputin --tag r1024 \
      --offset 50.95 --crop 100,580,812,788 --from 1 --to 27.5 \
      "~/Downloads/Screen Recording ... 10.24.33 AM.mov"

  --offset S      reference time = this recording's time + S
  --crop x,y,w,h  region of this recording that holds the dancer
  --from/--to     only use this part of the recording (its own seconds)
  --trim S        seconds dropped at each end of a move, to skip transitions (0.25)
  --min S         skip moves with less than this much usable footage (1.5)
  --tag NAME      goes in the filenames, so re-running replaces only these frames
"""

import argparse
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read_timeline(song):
    rows = []
    for line in (ROOT / "training" / song / "clip_times.md").read_text().splitlines():
        m = re.match(r"\|\s*\d+\s*\|\s*([^|]+?)\s*\|\s*([\d.]+)\s*\|\s*([\d.]+)\s*\|", line)
        if m:
            rows.append((m.group(1), float(m.group(2)), float(m.group(3))))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--song", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--offset", type=float, required=True)
    ap.add_argument("--crop", required=True)
    ap.add_argument("--from", dest="t0", type=float, default=0)
    ap.add_argument("--to", dest="t1", type=float, default=1e9)
    ap.add_argument("--trim", type=float, default=0.25)
    ap.add_argument("--min", dest="min_len", type=float, default=1.5)
    ap.add_argument("--fps", type=float, default=10)
    ap.add_argument("--size", type=int, default=400)
    ap.add_argument("source")
    args = ap.parse_args()

    src = Path(args.source).expanduser()
    length = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
        capture_output=True, text=True, check=True).stdout.strip())
    args.t1 = min(args.t1, length - 0.1)
    x, y, w, h = args.crop.split(",")
    s = args.size
    chain = (f"crop={w}:{h}:{x}:{y},scale={s}:{s}:force_original_aspect_ratio=decrease,"
             f"pad={s}:{s}:(ow-iw)/2:(oh-ih)/2:color=black")

    total = 0
    for name, ref_start, ref_end in read_timeline(args.song):
        start = max(ref_start - args.offset + args.trim, args.t0)
        end = min(ref_end - args.offset - args.trim, args.t1)
        folder = ROOT / "training" / args.song / name
        for old in folder.glob(f"*_{args.tag}_*.jpg"):
            old.unlink()
        if end - start < args.min_len:
            continue
        subprocess.run(
            ["ffmpeg", "-v", "error", "-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", str(src),
             "-vf", f"fps={args.fps},{chain}", "-q:v", "3",
             str(folder / f"{name}_{args.tag}_%04d.jpg")],
            check=True,
        )
        n = len(list(folder.glob(f"*_{args.tag}_*.jpg")))
        total += n
        print(f"{n:4d} frames  {name}  ({start:.2f}-{end:.2f}s of this recording)")
    print(f"{total} frames added")


if __name__ == "__main__":
    main()
