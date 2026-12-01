#!/usr/bin/env python3
"""Join reference tracks made for consecutive sections into one reference.json.

  python3 tools/join_references.py --song cruisin A.json:T0:T1 B.json:T1:T2 ...

Each part is used from routine time T0 to T1 (its frames outside that are dropped). Parts must
share fps. Parts from different videos/crops are moved and scaled so the hips and torso length
carry on from where the previous part left off (no jump in the coach).
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("--song", required=True)
ap.add_argument("parts", nargs="+")
a = ap.parse_args()

def anchor(fr):
    """hip centre and torso length of one frame"""
    hx = (fr[11][0] + fr[12][0]) / 2; hy = (fr[11][1] + fr[12][1]) / 2
    sx = (fr[5][0] + fr[6][0]) / 2; sy = (fr[5][1] + fr[6][1]) / 2
    return hx, hy, ((sx - hx) ** 2 + (sy - hy) ** 2) ** 0.5


frames, fps, start, aspect = [], None, None, None
for spec in a.parts:
    f, t0, t1 = spec.rsplit(":", 2)
    t0, t1 = float(t0), float(t1)
    r = json.loads(Path(f).read_text())
    fps = fps or r["fps"]
    assert r["fps"] == fps, "parts need the same fps"
    aspect = aspect or r["aspect"]
    if start is None:
        start = t0
    # frames on the shared grid start + k/fps that fall in [t0, t1)
    k0 = round((t0 - start) * fps)
    k1 = round((t1 - start) * fps)
    part = []
    for k in range(k0, k1):
        i = round((start + k / fps - r["start"]) * fps)
        if 0 <= i < len(r["frames"]):
            part.append(r["frames"][i])
        elif part or frames:
            part.append((part or frames)[-1])
    if frames and part:
        ax, ay, al = anchor(frames[-1])
        bx, by, bl = anchor(part[0])
        sc = al / bl if bl > 1e-6 else 1
        part = [[[round(ax + (x - bx) * sc, 4), round(ay + (y - by) * sc, 4), c] for x, y, c in fr] for fr in part]
    frames += part
    print(f"{Path(f).name}: {t0}-{t1}s")

out = ROOT / "game" / "songs" / a.song / "reference.json"
out.write_text(json.dumps({"fps": fps, "start": round(start, 3), "aspect": aspect, "frames": frames}))
print(f"wrote {out.relative_to(ROOT)}: {len(frames)} frames, {start}-{start + len(frames) / fps:.2f}s")
