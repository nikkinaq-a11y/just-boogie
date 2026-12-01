#!/usr/bin/env python3
"""Turn move clips into folders of frames for a Teachable Machine pose project.

Each clip becomes one class folder. Frames are cropped to the dancer, an optional
box is blacked out (e.g. where on-screen pictograms appear), and the result is
padded to a square.

Usage:
  python3 tools/extract_frames.py --song rasputin --fps 10 \
      --crop 898,120,1417,1615 --mask 1110,1085,9999,9999 \
      "clip.mov=01 Move Name" "other.mov=02 Other Move" ...

  --crop x,y,w,h      region of the source video to keep (source pixels)
  --mask x,y,w,h      region inside the crop to fill with black
  --size N            output square size in pixels (default 400)

Output: training/<song>/<class name>/<class name>_0001.jpg ...
plus training/<song>/_previews/<class name>.jpg (a 6-frame contact sheet).
"""

import argparse
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--song", required=True)
    ap.add_argument("--fps", type=float, default=10)
    ap.add_argument("--crop")
    ap.add_argument("--mask")
    ap.add_argument("--size", type=int, default=400)
    ap.add_argument("clips", nargs="+", help='"path=Class Name"')
    args = ap.parse_args()

    filters = []
    if args.crop:
        x, y, w, h = args.crop.split(",")
        filters.append(f"crop={w}:{h}:{x}:{y}")
    if args.mask:
        x, y, w, h = args.mask.split(",")
        filters.append(f"drawbox=x={x}:y={y}:w={w}:h={h}:color=black:t=fill")
    s = args.size
    filters.append(f"scale={s}:{s}:force_original_aspect_ratio=decrease")
    filters.append(f"pad={s}:{s}:(ow-iw)/2:(oh-ih)/2:color=black")
    chain = ",".join(filters)

    out_root = ROOT / "training" / args.song
    previews = out_root / "_previews"
    previews.mkdir(parents=True, exist_ok=True)

    for item in args.clips:
        src, name = item.rsplit("=", 1)
        src = Path(src)
        folder = out_root / name
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)

        subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(src), "-vf", f"fps={args.fps},{chain}",
             "-q:v", "3", str(folder / f"{name}_%04d.jpg")],
            check=True,
        )
        n = len(list(folder.glob("*.jpg")))

        sheet_fps = 6 / duration(src)
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf",
             f"fps={sheet_fps},{chain},scale=200:200,tile=6x1", "-frames:v", "1",
             str(previews / f"{name}.jpg")],
            check=True,
        )
        print(f"{n:4d} frames  {name}")


if __name__ == "__main__":
    main()
