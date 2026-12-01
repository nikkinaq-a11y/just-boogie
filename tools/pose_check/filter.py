#!/usr/bin/env python3
"""Use PoseNet's results (from run.mjs) to pick training frames Teachable Machine can use.

  python3 tools/pose_check/filter.py rasputin [--min-joints 9] [--skip-tag r1024]

Reads training/<song>/_poses.json and writes:
  upload/<song>/<class>/...jpg          copies of the frames where PoseNet found at least
                                        --min-joints of the 12 body joints (shoulders,
                                        elbows, wrists, hips, knees, ankles) with score >= 0.5.
                                        Upload these folders to Teachable Machine.
  training/<song>/_skeletons/<class>.jpg contact sheet with PoseNet's skeleton drawn on
                                        (green = kept, red = dropped), for checking by eye.
The original frames in training/ are not touched.
"""
import argparse
import json
import random
import shutil
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
BODY = ["leftShoulder", "rightShoulder", "leftElbow", "rightElbow", "leftWrist", "rightWrist",
        "leftHip", "rightHip", "leftKnee", "rightKnee", "leftAnkle", "rightAnkle"]
BONES = [("leftShoulder", "rightShoulder"), ("leftShoulder", "leftElbow"), ("leftElbow", "leftWrist"),
         ("rightShoulder", "rightElbow"), ("rightElbow", "rightWrist"), ("leftShoulder", "leftHip"),
         ("rightShoulder", "rightHip"), ("leftHip", "rightHip"), ("leftHip", "leftKnee"),
         ("leftKnee", "leftAnkle"), ("rightHip", "rightKnee"), ("rightKnee", "rightAnkle")]


def joints_found(kp):
    return sum(1 for part, s, *_ in kp if part in BODY and s >= 0.5)


def draw(img_path, kp, keep, size=160):
    im = Image.open(img_path).convert("RGB")
    d = ImageDraw.Draw(im)
    pts = {part: (x, y, s) for part, s, x, y in kp}
    for a, b in BONES:
        if pts[a][2] >= 0.5 and pts[b][2] >= 0.5:
            d.line([pts[a][:2], pts[b][:2]], fill=(255, 255, 0), width=4)
    for part in BODY:
        x, y, s = pts[part]
        if s >= 0.5:
            d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(0, 220, 255))
    d.rectangle([0, 0, im.width - 1, im.height - 1], outline=(0, 200, 0) if keep else (230, 0, 0), width=10)
    return im.resize((size, size))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("song")
    ap.add_argument("--min-joints", type=int, default=9)
    ap.add_argument("--skip-tag", action="append", default=[],
                    help="leave out frames from a recording tag (e.g. r1024), repeatable")
    args = ap.parse_args()

    train = ROOT / "training" / args.song
    poses = json.loads((train / "_poses.json").read_text())
    out = ROOT / "upload" / args.song
    if out.exists():
        shutil.rmtree(out)
    sheets = train / "_skeletons"
    sheets.mkdir(exist_ok=True)

    by_class = defaultdict(list)
    for rel, r in poses.items():
        by_class[rel.split("/")[0]].append((rel, r))

    print(f"{'class':22s} {'kept':>5s} / total")
    for cls in sorted(by_class):
        items = sorted(by_class[cls])
        kept = [(rel, r) for rel, r in items if joints_found(r["kp"]) >= args.min_joints
                and not any(f"_{t}_" in rel for t in args.skip_tag)]
        (out / cls).mkdir(parents=True, exist_ok=True)
        for rel, _ in kept:
            shutil.copy2(train / rel, out / rel)
        print(f"{cls:22s} {len(kept):5d} / {len(items)}")

        sample = random.Random(0).sample(items, min(24, len(items)))
        sample.sort()
        kept_set = {rel for rel, _ in kept}
        tiles = [draw(train / rel, r["kp"], rel in kept_set) for rel, r in sample]
        cols = 8
        sheet = Image.new("RGB", (cols * 160, ((len(tiles) + cols - 1) // cols) * 160))
        for i, t in enumerate(tiles):
            sheet.paste(t, ((i % cols) * 160, (i // cols) * 160))
        sheet.save(sheets / f"{cls}.jpg", quality=85)
    print(f"\nupload folders: {out}\nskeleton sheets: {sheets}")


if __name__ == "__main__":
    main()
