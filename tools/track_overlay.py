#!/usr/bin/env python3
"""Draw a song's reference skeleton over the video it was captured from, to check the tracking.

  python3 tools/track_overlay.py <song> <video> X,Y,W,H [--out FILE]

Uses game/songs/<song>/reference.json (routine time = video time + offset 0) and
game/songs/<song>/song.mp3. Writes training/<song>/tracking_check.mp4 by default.
Joints are coloured by confidence (bright = sure, dim red = guessed / filled in).
"""
import json, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
song, video, crop = sys.argv[1], sys.argv[2], [int(v) for v in sys.argv[3].split(",")]
out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else ROOT / "training" / song / "tracking_check.mp4"
ref = json.loads((ROOT / "game" / "songs" / song / "reference.json").read_text())
fps, start, F = ref["fps"], ref["start"], ref["frames"]
H = 720; cx, cy, cw, ch = crop; W = round(cw * H / ch) // 2 * 2; s = H  # ref coords are / crop height
BONES = [(5, 7), (7, 9), (6, 8), (8, 10), (5, 6), (5, 11), (6, 12), (11, 12), (11, 13), (13, 15), (12, 14), (14, 16), (0, 5), (0, 6)]
LEFT, RIGHT = (255, 79, 163), (65, 240, 255)
dec = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(start), "-i", video, "-frames:v", str(len(F)),
                        "-vf", f"fps={fps},crop={cw}:{ch}:{cx}:{cy},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       stdout=subprocess.PIPE)
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
                        "-ss", str(start), "-i", str(ROOT / "game" / "songs" / song / "song.mp3"), "-map", "0:v", "-map", "1:a",
                        "-shortest", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", str(out)], stdin=subprocess.PIPE)
for kp in F:
    raw = dec.stdout.read(W * H * 3)
    if len(raw) < W * H * 3: break
    img = Image.fromarray((np.frombuffer(raw, np.uint8).reshape(H, W, 3) * 0.55).astype(np.uint8))
    d = ImageDraw.Draw(img)
    P = [(x * s, y * s, c) for x, y, c in kp]
    for a, b in BONES:
        col = LEFT if a % 2 and b % 2 else RIGHT if not a % 2 and not b % 2 and a else (255, 255, 255)
        if min(P[a][2], P[b][2]) < 0.3: col = (150, 40, 40)
        d.line([P[a][:2], P[b][:2]], fill=col, width=6)
    for x, y, c in P:
        r = 7; d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255) if c >= 0.3 else (150, 40, 40))
    enc.stdin.write(img.tobytes())
enc.stdin.close(); enc.wait(); dec.kill()
print("wrote", out)
