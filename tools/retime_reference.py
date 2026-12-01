#!/usr/bin/env python3
"""Put a choreography danced to one song onto another song's beats.

A skeleton track (tools/make_reference.mjs --out) is in the source video's time. Both songs'
beat grids are given as FIRST:PERIOD (seconds). Source beat k is mapped onto target beat
k - SHIFT, so the moves keep landing on the beat even though the tempos differ a little.

  python3 tools/retime_reference.py --song cascada --track training/cascada/track_applause_right.json \\
      --src-beats 0.202:0.42904 --dst-beats 0.193:0.42283 --shift 41 --from-beat 4 --to-beat 316

  --from-beat/--to-beat   part of the target song to fill, in target beats
  --fps N                 output frames per second (default 15)

Writes game/songs/<song>/reference.json in target (routine) time.
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("--song", required=True)
ap.add_argument("--track", required=True)
ap.add_argument("--src-beats", required=True)
ap.add_argument("--dst-beats", required=True)
ap.add_argument("--shift", type=float, required=True)
ap.add_argument("--from-beat", type=float, required=True)
ap.add_argument("--to-beat", type=float, required=True)
ap.add_argument("--fps", type=float, default=15)
a = ap.parse_args()

tr = json.loads(Path(a.track).read_text())
F, tfps, t0 = tr["frames"], tr["fps"], tr["start"]
sb0, sp = map(float, a.src_beats.split(":"))
db0, dp = map(float, a.dst_beats.split(":"))

start = db0 + a.from_beat * dp
end = db0 + a.to_beat * dp
frames = []
n = int((end - start) * a.fps)
for i in range(n + 1):
    t = start + i / a.fps
    src = sb0 + ((t - db0) / dp + a.shift) * sp  # target time -> source time, beat for beat
    f = (src - t0) * tfps
    j = max(0, min(len(F) - 2, int(f)))
    u = max(0.0, min(1.0, f - j))
    A, B = F[j], F[j + 1]
    frames.append([[round(p[0] + (q[0] - p[0]) * u, 4), round(p[1] + (q[1] - p[1]) * u, 4), min(p[2], q[2])] for p, q in zip(A, B)])

out = ROOT / "game" / "songs" / a.song / "reference.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({"fps": a.fps, "start": round(start, 3), "aspect": tr["aspect"], "frames": frames}))
src0 = sb0 + (a.from_beat + a.shift) * sp
src1 = sb0 + (a.to_beat + a.shift) * sp
print(f"wrote {out.relative_to(ROOT)}: routine {start:.2f}-{end:.2f}s from source {src0:.2f}-{src1:.2f}s "
      f"(x{sp / dp:.4f} speed), {len(frames)} frames")
