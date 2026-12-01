#!/usr/bin/env python3
"""Build a reference skeleton from a slow (broken-down) video, timed by a full-speed one.

The slow video gives clean poses; the full-speed video only says WHEN each pose happens.
Both are first turned into skeleton tracks with tools/make_reference.mjs --out. This tool
matches them with dynamic time warping on limb directions, then plays the slow poses back
at full-speed timing, in routine time.

  python3 tools/warp_reference.py --song cruisin \\
      --slow training/cruisin/track_slow.json --flip-slow \\
      --timing training/cruisin/track_full_left.json:49.51:3.0:20.6 \\
      --timing training/cruisin/track_full_right.json:31.94:20.6:38.2

  --slow FILE          slow track (its own time)
  --flip-slow          the slow video is mirrored (text on the wall reads backwards): flip it
  --slow-range A:B     use only these seconds of the slow track (e.g. one clean run-through)
  --timing F:OFF:A:B   a full-speed track; routine time = its time + OFF; use its A..B seconds.
                       Several runs of the same section can be given; where they overlap their
                       costs are averaged, elsewhere the run that covers the moment is used.
  --fps N              output frames per second (default 15)
  --out FILE           write the reference here instead of game/songs/<song>/reference.json
                       (to warp sections separately and join them with tools/join_references.py)

Writes game/songs/<song>/reference.json and training/<song>/warp.json (the time mapping and
per-second match quality, for checking). Needs numpy.
"""
import argparse
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SEGMENTS = [(5, 7, 1.3), (7, 9, 1.1), (6, 8, 1.3), (8, 10, 1.1),
            (11, 13, 0.7), (13, 15, 0.5), (12, 14, 0.7), (14, 16, 0.5)]
SWAP = [(1, 2), (3, 4), (5, 6), (7, 8), (9, 10), (11, 12), (13, 14), (15, 16)]
MIN_SCORE = 0.3


def load(path):
    t = json.loads(Path(path).read_text())
    t["frames"] = np.array(t["frames"], dtype=float)  # (n, 17, 3)
    return t


def flip(track):
    f = track["frames"].copy()
    f[:, :, 0] = track["aspect"] - f[:, :, 0]
    for a, b in SWAP:
        f[:, [a, b]] = f[:, [b, a]]
    return {**track, "frames": f}


def directions(frames):
    """(n, 9, 2) unit limb directions (8 limbs + torso), NaN where a joint is weak."""
    n = len(frames)
    out = np.full((n, 9, 2), np.nan)
    ok = frames[:, :, 2] >= MIN_SCORE
    for i, (a, b, _) in enumerate(SEGMENTS):
        d = frames[:, b, :2] - frames[:, a, :2]
        good = ok[:, a] & ok[:, b]
        out[good, i] = d[good] / (np.linalg.norm(d[good], axis=1, keepdims=True) + 1e-9)
    sh = (frames[:, 5, :2] + frames[:, 6, :2]) / 2
    hp = (frames[:, 11, :2] + frames[:, 12, :2]) / 2
    d = sh - hp
    good = ok[:, 5] & ok[:, 6] & ok[:, 11] & ok[:, 12]
    out[good, 8] = d[good] / (np.linalg.norm(d[good], axis=1, keepdims=True) + 1e-9)
    return out


WEIGHTS = np.array([s[2] for s in SEGMENTS] + [0.6])


def cost_matrix(A, B):
    """Weighted mean of (1 - cos) between limb directions, frames of A x frames of B."""
    cos = np.einsum("isk,jsk->ijs", np.nan_to_num(A), np.nan_to_num(B))
    valid = (~np.isnan(A[:, None, :, 0])) & (~np.isnan(B[None, :, :, 0]))
    w = valid * WEIGHTS
    c = ((1 - cos) * w).sum(2) / np.maximum(w.sum(2), 1e-9)
    c[w.sum(2) < WEIGHTS.sum() / 2] = 0.5  # too little visible: neutral cost
    return c


def similarity(A, B):
    """Per-frame 0..1 match like the game's (45 degree tolerance), for reporting."""
    ang = np.degrees(np.arccos(np.clip((np.nan_to_num(A) * np.nan_to_num(B)).sum(2), -1, 1)))
    valid = ~np.isnan(A[:, :, 0]) & ~np.isnan(B[:, :, 0])
    w = valid * WEIGHTS
    return (np.maximum(0, 1 - ang / 45) * w).sum(1) / np.maximum(w.sum(1), 1e-9)


def subsequence_dtw(C, slope_penalty=0.02):
    """Path through C (timing frames x slow frames) that may start and end anywhere in the
    slow track. Moves: both advance, or only the slow one (the slow video is slower), or
    only the timing one (a held pose), each with a small penalty for the uneven steps."""
    n, m = C.shape
    D = np.full((n, m), np.inf)
    P = np.zeros((n, m), dtype=np.int8)
    D[0] = C[0]
    for i in range(1, n):
        prev = D[i - 1]
        diag = np.concatenate([[np.inf], prev[:-1]])
        up = prev + slope_penalty
        best = np.minimum(diag, up)
        P[i] = np.where(diag <= up, 0, 1)
        row = best + C[i]
        # slow-only steps, left to right along the row
        for j in range(1, m):
            v = row[j - 1] + C[i, j] + slope_penalty * 0.25
            if v < row[j]:
                row[j] = v
                P[i, j] = 2
        D[i] = row
    j = int(np.argmin(D[-1]))
    i = n - 1
    path = [(i, j)]
    while i > 0:
        step = P[i, j]
        if step == 0:
            i, j = i - 1, j - 1
        elif step == 1:
            i -= 1
        else:
            j -= 1
        path.append((i, j))
    return path[::-1], D[-1, path[-1][1]] / n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--song", required=True)
    ap.add_argument("--slow", required=True)
    ap.add_argument("--flip-slow", action="store_true")
    ap.add_argument("--slow-range")
    ap.add_argument("--timing", action="append", required=True)
    ap.add_argument("--fps", type=float, default=15)
    ap.add_argument("--out")
    a = ap.parse_args()

    slow = load(a.slow)
    if a.slow_range:
        r0, r1 = map(float, a.slow_range.split(":"))
        i0 = max(0, int(round((r0 - slow["start"]) * slow["fps"])))
        i1 = min(len(slow["frames"]), int(round((r1 - slow["start"]) * slow["fps"])))
        slow = {**slow, "start": slow["start"] + i0 / slow["fps"], "frames": slow["frames"][i0:i1]}
    if a.flip_slow:
        slow = flip(slow)
    S = directions(slow["frames"])
    s_times = slow["start"] + np.arange(len(S)) / slow["fps"]

    # routine-time grid covered by every timing run
    runs = []
    for spec in a.timing:
        f, off, t0, t1 = spec.rsplit(":", 3)
        tr = load(f)
        runs.append((tr, float(off), float(t0), float(t1)))
    g0 = min(t0 + off for _, off, t0, _ in runs)
    g1 = max(t1 + off for _, off, _, t1 in runs)
    grid = np.arange(g0, g1, 1 / a.fps)

    csum = np.zeros((len(grid), len(S)))
    cnt = np.zeros((len(grid), 1))
    run_dirs = []  # (directions, mask of grid frames this run covers)
    for tr, off, t0, t1 in runs:
        cover = (grid >= t0 + off) & (grid <= t1 + off)
        idx = np.clip(np.round((grid - off - tr["start"]) * tr["fps"]).astype(int), 0, len(tr["frames"]) - 1)
        R = directions(tr["frames"][idx])
        run_dirs.append((R, cover))
        csum[cover] += cost_matrix(R[cover], S)
        cnt[cover] += 1
    C = csum / np.maximum(cnt, 1)

    path, mean_cost = subsequence_dtw(C)
    # slow time for each grid frame: median of the slow frames it was matched with,
    # then smoothed and forced to keep moving forward
    match = {}
    for i, j in path:
        match.setdefault(i, []).append(j)
    sj = np.array([np.median(match[i]) for i in range(len(grid))])
    k = 5
    sj = np.convolve(np.pad(sj, k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), "valid")
    sj = np.maximum.accumulate(sj)
    st = slow["start"] + sj / slow["fps"]

    # resample the slow poses at those times
    F = slow["frames"]
    i0 = np.clip(np.floor(sj).astype(int), 0, len(F) - 1)
    i1 = np.clip(i0 + 1, 0, len(F) - 1)
    u = (sj - i0)[:, None, None]
    out = F[i0] * (1 - u) + F[i1] * u
    out[:, :, 2] = np.minimum(F[i0][:, :, 2], F[i1][:, :, 2])

    W = directions(out)
    ssum = np.zeros(len(grid)); scnt = np.zeros(len(grid))
    for R, cover in run_dirs:
        ssum[cover] += similarity(W[cover], R[cover]); scnt[cover] += 1
    sim = ssum / np.maximum(scnt, 1)
    per_sec = [round(float(sim[int(s * a.fps):int((s + 1) * a.fps)].mean()), 2) for s in range(int(len(grid) / a.fps))]
    both = run_dirs[0][1].copy()
    for _, cover in run_dirs[1:]:
        both &= cover
    raw = [float(similarity(run_dirs[0][0][both], R[both]).mean()) for R, _ in run_dirs[1:]] if both.any() else []

    ref = {"fps": a.fps, "start": round(float(grid[0]), 3), "aspect": slow["aspect"],
           "frames": [[[round(float(x), 4), round(float(y), 4), round(float(c), 2)] for x, y, c in fr] for fr in out]}
    out_file = Path(a.out) if a.out else ROOT / "game" / "songs" / a.song / "reference.json"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(ref))
    info = {
        "routine": [round(float(g0), 3), round(float(g1), 3)],
        "slow_used": [round(float(st[0]), 2), round(float(st[-1]), 2)],
        "speedup": round(float((g1 - g0) / max(1e-6, st[-1] - st[0])), 2),
        "dtw_mean_cost": round(float(mean_cost), 4),
        "match_per_second": per_sec,
        "match_mean": round(float(sim.mean()), 3),
        "full_runs_agree": [round(r, 3) for r in raw],
        "map_every_second": [[round(float(grid[i]), 2), round(float(st[i]), 2)] for i in range(0, len(grid), int(a.fps))],
    }
    info_file = out_file.with_name(out_file.stem + "_warp.json") if a.out else ROOT / "training" / a.song / "warp.json"
    info_file.write_text(json.dumps(info, indent=1))
    # the full routine -> slow-video time map, one row per output frame (used by tools/make_neon.py)
    map_file = info_file.with_name(info_file.stem.replace("_warp", "") + "_map.json")
    map_file.write_text(json.dumps([[round(float(g), 4), round(float(t), 4)] for g, t in zip(grid, st)]))
    print(json.dumps({k: v for k, v in info.items() if k != "map_every_second"}, indent=1))


if __name__ == "__main__":
    main()
