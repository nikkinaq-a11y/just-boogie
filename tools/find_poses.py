#!/usr/bin/env python3
"""Find when each key-pose screenshot happens in a song, by matching its (partial) MoveNet
skeleton against the song's reference track.

  python3 tools/find_poses.py <song>        (needs training/<song>/poses/poses.json from pose_images.mjs)

Prints the best few times per pose and writes training/<song>/poses/matches.json.
Only limbs MoveNet is fairly sure of in the screenshot are compared.
"""
import json, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
LIMBS = [(5, 7), (7, 9), (6, 8), (8, 10), (11, 13), (13, 15), (12, 14), (14, 16), (5, 11), (6, 12), (5, 6), (11, 12)]

def dirs(kp):
    kp = np.asarray(kp, float)
    v = kp[[b for a, b in LIMBS], :2] - kp[[a for a, b in LIMBS], :2]
    v /= np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6)
    conf = np.minimum(kp[[a for a, b in LIMBS], 2], kp[[b for a, b in LIMBS], 2])
    return v, conf

def main(song, thr=0.2):
    ref = json.loads((ROOT / "game" / "songs" / song / "reference.json").read_text())
    F = np.array(ref["frames"], float)
    RV = F[:, [b for a, b in LIMBS], :2] - F[:, [a for a, b in LIMBS], :2]
    RV /= np.maximum(np.linalg.norm(RV, axis=-1, keepdims=True), 1e-6)
    times = ref["start"] + np.arange(len(F)) / ref["fps"]
    shots = json.loads((ROOT / "training" / song / "poses" / "poses.json").read_text())
    out = {}
    for name, v in shots.items():
        if not v["kp"]:
            print(name, "no person found"); continue
        sv, conf = dirs(v["kp"])
        w = (conf >= thr).astype(float)
        w[:8] *= 1.5                                    # arms and legs matter most
        sim = ((RV * sv[None]).sum(-1) * w[None]).sum(1) / max(w.sum(), 1e-6)
        order = np.argsort(-sim)
        picks = []
        for i in order:
            if all(abs(times[i] - times[j]) > 1.0 for j in picks):
                picks.append(i)
            if len(picks) == 4: break
        out[name] = [{"t": round(float(times[i]), 2), "sim": round(float(sim[i]), 3)} for i in picks]
        print(name, f"limbs used {int((conf >= thr).sum())}/12 ", "  ".join(f"{times[i]:.2f}s:{sim[i]:.2f}" for i in picks))
    (ROOT / "training" / song / "poses" / "matches.json").write_text(json.dumps(out, indent=1))

if __name__ == "__main__":
    main(sys.argv[1])
