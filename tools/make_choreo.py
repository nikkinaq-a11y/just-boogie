#!/usr/bin/env python3
"""Write game/songs/<song>/choreo.json from training/<song>/clip_times.md.

Keeps only the moves that the song's reference.json fully covers, so every move in the
game has a reference skeleton to score against.

  python3 tools/make_choreo.py rasputin
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
song = sys.argv[1]
ref = json.loads((ROOT / "game" / "songs" / song / "reference.json").read_text())
r0, r1 = ref["start"], ref["start"] + (len(ref["frames"]) - 1) / ref["fps"]

moves, skipped = [], []
for line in (ROOT / "training" / song / "clip_times.md").read_text().splitlines():
    m = re.match(r"\|\s*\d+\s*\|\s*\d+\s+([^|]+?)\s*\|\s*([\d.]+)\s*\|\s*([\d.]+)\s*\|", line)
    if not m:
        continue
    name, start, end = m.group(1), float(m.group(2)), float(m.group(3))
    (moves if start >= r0 and end <= r1 else skipped).append({"name": name, "start": start, "end": end})

choreo = {"start": moves[0]["start"], "end": moves[-1]["end"], "moves": moves}
(ROOT / "game" / "songs" / song / "choreo.json").write_text(json.dumps(choreo, indent=1))
print(f"{len(moves)} moves, {choreo['start']}-{choreo['end']}s")
if skipped:
    print("not covered by the reference (skipped):", ", ".join(m["name"] for m in skipped))
