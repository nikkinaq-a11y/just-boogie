#!/usr/bin/env python3
"""Moves and pictograms from key-pose screenshots.

  python3 tools/make_pose_moves.py <song> [--min 0.80]

Needs training/<song>/poses/times.json (tools/find_poses_image.py): when each screenshot's
pose happens. For every 2-beat step of the routine it finds which pose the reference dancer
hits (either side), merges runs of the same pose into one move named "Pose N" (N = the
screenshot number), and writes:
  - the move table in training/<song>/clip_times.md (then run tools/make_choreo.py <song>)
  - game/songs/<song>/pictos.json: one figure per pose, so repeated moves share a figure.
Rename moves later by replacing "Pose N" in both files.
"""
import json, math, re, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
song = sys.argv[1]
MIN = float(sys.argv[sys.argv.index("--min") + 1]) if "--min" in sys.argv else 0.80
# cost of switching to a different move between two steps (in similarity units): higher = longer moves
MIN_STEPS = float(sys.argv[sys.argv.index("--min-steps") + 1]) if "--min-steps" in sys.argv else 1
SWITCH = float(sys.argv[sys.argv.index("--switch") + 1]) if "--switch" in sys.argv else 0.04
LIMBS = [(5, 7), (7, 9), (6, 8), (8, 10), (11, 13), (13, 15), (12, 14), (14, 16), (5, 11), (6, 12)]
SWAP = [0, 2, 1, 4, 3, 6, 5, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15]

ref = json.loads((ROOT / "game" / "songs" / song / "reference.json").read_text())
F = np.array(ref["frames"], float)
rt = ref["start"] + np.arange(len(F)) / ref["fps"]
choreo = json.loads((ROOT / "game" / "songs" / song / "choreo.json").read_text())
js = (ROOT / "game" / "songs.js").read_text()
bpm = float(re.search(r'id: "%s",.*?bpm: ([\d.]+)' % re.escape(song), js, re.S).group(1))
times = json.loads((ROOT / "training" / song / "poses" / "times.json").read_text())

def mirror(kp):
    k = kp[SWAP].copy(); k[:, 0] = -k[:, 0]; return k

def D(kp):
    v = kp[..., [b for a, b in LIMBS], :2] - kp[..., [a for a, b in LIMBS], :2]
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6)

def frame(t):
    return F[int(np.clip(round((t - ref["start"]) * ref["fps"]), 0, len(F) - 1))]

# hand-posed overrides (angle specs) -> keypoints with the same geometry as game/pictos.js
LEN = dict(torso=0.3, head=0.11, shoulder=0.085, hip=0.055, ua=0.14, fa=0.13, th=0.2, sh=0.2)
IDX = dict(head=0, shoulderR=5, shoulderL=6, elbowR=7, elbowL=8, wristR=9, wristL=10, hipR=11, hipL=12,
           kneeR=13, kneeL=14, ankleR=15, ankleL=16)
def build(p):
    lean = math.radians(p.get("lean", 0)); up = np.array([math.sin(lean), -math.cos(lean)]); right = np.array([-up[1], up[0]])
    dr = lambda a: np.array([math.sin(math.radians(a)), math.cos(math.radians(a))])
    hip = np.array([0.5, 0.55]); sh = hip + up * LEN["torso"]; J = {"head": sh + up * LEN["head"]}
    for s, sg in (("L", -1), ("R", 1)):
        J["shoulder" + s] = sh + right * sg * LEN["shoulder"]; J["hip" + s] = hip + right * sg * LEN["hip"]
        J["elbow" + s] = J["shoulder" + s] + dr(p.get("ua" + s, 0)) * LEN["ua"]; J["wrist" + s] = J["elbow" + s] + dr(p.get("fa" + s, 0)) * LEN["fa"]
        J["knee" + s] = J["hip" + s] + dr(p.get("th" + s, 0)) * LEN["th"]; J["ankle" + s] = J["knee" + s] + dr(p.get("sh" + s, 0)) * LEN["sh"]
    kp = np.tile(np.append(J["head"], 1.0), (17, 1))
    for k, i in IDX.items(): kp[i, :2] = J[k]
    return kp
nm_file = ROOT / "training" / song / "poses" / "names.json"
NAMES = {k: v for k, v in json.loads(nm_file.read_text()).items() if not k.startswith("_")} if nm_file.exists() else {}
# {"from": t[, "to": t2]}: a move with no screenshot, fixed in time (to the end if no "to")
TAIL = [(v["from"], v.get("to", 1e9), k) for k, v in NAMES.items() if isinstance(v, dict) and "from" in v]
# {"same_as": name, "after": t}: a repeat of a move under another name from time t on
ALIAS = [(k, v["same_as"], v.get("after", 0)) for k, v in NAMES.items() if isinstance(v, dict) and "same_as" in v]
SEQUENCE = NAMES.pop("sequence", None) if isinstance(NAMES.get("sequence"), list) else None
NAMES = {k: v for k, v in NAMES.items() if isinstance(v, list)}
def move_name(n):
    return next((k for k, v in NAMES.items() if n in v), f"Pose {n}")
hp_file = ROOT / "training" / song / "poses" / "hand_poses.json"
HAND = {k: v for k, v in json.loads(hp_file.read_text()).items() if not k.startswith("_")} if hp_file.exists() else {}

W = np.array([2.0, 2.0, 2.0, 2.0, 0.7, 0.7, 0.7, 0.7, 0.3, 0.3])   # arms tell poses apart
RD = D(F)
poses = {}
for name, m in sorted(times.items()):
    n = int(re.search(r"(\d+)", name).group(1))
    kp = frame(m["t"])          # matching always uses the dancer's real skeleton at the screenshot
    poses[n] = {"kp": kp, "t": m["t"], "mirror": m["mirror"], "dirs": [D(kp), D(mirror(kp))], "hand": HAND.get(f"Pose {n}")}

def sim(d, frames):
    return ((RD[frames] * d[None]).sum(-1) * W).sum(-1) / W.sum()

# 2-beat steps over the routine
step = 2 * 60 / bpm
edges = np.arange(choreo["start"], choreo["end"] + 1e-6, step)
if choreo["end"] - edges[-1] > step * 0.3: edges = np.append(edges, choreo["end"])
else: edges[-1] = choreo["end"]
ids = sorted(poses)
M = np.full((len(edges) - 1, len(ids)), -1.0)
for i, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
    fr = np.nonzero((rt >= a) & (rt < b))[0]
    if len(fr):
        for j, n in enumerate(ids):
            M[i, j] = max(sim(poses[n]["dirs"][0], fr).max(), sim(poses[n]["dirs"][1], fr).max())
# score each pose relative to how well it matches in general (z-score per pose), so a generic
# pose (arms hanging down) only wins where it clearly fits better than usual
if "--z" in sys.argv:
    M = (M - M.mean(0)) / np.maximum(M.std(0), 1e-6) * 0.1
# --intro-order: screenshots were taken where each move first appears, so a pose can't be
# used before its own screenshot's step
if "--intro-order" in sys.argv:
    for j, n in enumerate(ids):
        # (allow 4 s of slack: a screenshot is often taken a little after the move begins)
        first = int(np.clip(np.searchsorted(edges, poses[n]["t"] - 4.0, side="right") - 1, 0, len(M) - 1))
        M[:first, j] = -5
ANCHORED = set()
# anchor: the step where a screenshot was taken shows that pose
for j, n in enumerate(ids):
    i = int(np.clip(np.searchsorted(edges, poses[n]["t"], side="right") - 1, 0, len(M) - 1))
    while i < len(M) - 1 and (M[i] > 5).any(): i += 1   # two screenshots in one step: next step
    M[i, j] += 10
    ANCHORED.add(i)
# columns = named moves (best pose inside each) when names.json exists, else single poses
groups = []
for j, n in enumerate(ids):
    g = move_name(n)
    if g not in [x[0] for x in groups]: groups.append((g, []))
    next(x for x in groups if x[0] == g)[1].append(j)
G = np.stack([M[:, js].max(1) for _, js in groups], 1)
# best label sequence: total similarity minus SWITCH per change (Viterbi)
T, K = G.shape
acc = G[0].copy(); back = np.zeros((T, K), int)
for i in range(1, T):
    stay = acc; move = acc.max() - SWITCH
    back[i] = np.where(stay >= move, np.arange(K), acc.argmax())
    acc = np.maximum(stay, move) + G[i]
gpath = [int(acc.argmax())]
for i in range(T - 1, 0, -1): gpath.append(back[i][gpath[-1]])
gpath = gpath[::-1]
if "--show" in sys.argv:
    best = G.max(1); 
    print("step best score:", " ".join(f"{edges[i]:.0f}:{best[i]:.2f}" for i in range(0, T, 4 if "--all" not in sys.argv else 1)))
# names.json "sequence": the user's exact move order (with repeats). Fit it to the steps in
# order (each item at least one step), maximising the match; overrides the labels above.
SEQ_LABELS = None
if SEQUENCE:
    gname = [g for g, _ in groups]
    # in sequence mode the user's order is the main guide: screenshot anchors only nudge
    ANCHOR_PULL = float(sys.argv[sys.argv.index("--anchor") + 1]) if "--anchor" in sys.argv else 0.15
    ANY_COST = float(sys.argv[sys.argv.index("--any-cost") + 1]) if "--any-cost" in sys.argv else 0.0
    G = np.where(G > 5, G - 10 + ANCHOR_PULL, G)
    cols = []
    for nm in SEQUENCE:
        if isinstance(nm, dict):          # {"any": [names]}: a free stretch of these moves
            cols.append(G[:, [gname.index(x) for x in nm["any"]]].max(1) - ANY_COST); continue
        same = next((sm for an, sm, _ in ALIAS if an == nm), nm)
        rng = next(((a, b) for a, b, tn in TAIL if tn == nm), None)
        if rng:
            cols.append(np.where((edges[:-1] >= rng[0] - 1e-3) & (edges[:-1] < rng[1] - 1e-3), 20.0, -20.0))
        else:
            if same not in gname: sys.exit(f"sequence name {nm!r} has no screenshots in names.json")
            c = G[:, gname.index(same)].copy()
            for a, b, tn in TAIL:     # keep pose moves out of fixed no-screenshot stretches
                c[(edges[:-1] >= a - 1e-3) & (edges[:-1] < b - 1e-3)] = -20.0
            cols.append(c)
    S = np.stack(cols, 1); K = S.shape[1]
    D = np.full((T, K), -1e18); B = np.zeros((T, K), int)
    D[0, 0] = S[0, 0]
    for i in range(1, T):
        stay = D[i - 1]; adv = np.concatenate([[-1e18], D[i - 1][:-1]])
        B[i] = np.where(adv > stay, 1, 0)
        D[i] = np.maximum(stay, adv) + S[i]
    k = K - 1; SEQ_ITEM = [0] * T
    for i in range(T - 1, -1, -1):
        SEQ_ITEM[i] = k
        if i: k -= B[i][k]
    SEQ_LABELS = []
    for i in range(T):
        it = SEQUENCE[SEQ_ITEM[i]]
        if isinstance(it, dict):          # best of the allowed moves, smoothed below
            js = [gname.index(x) for x in it["any"]]
            SEQ_LABELS.append(it["any"][int(np.argmax(G[i, js]))])
        else:
            SEQ_LABELS.append(it)
    # smooth "any" stretches: a single-step label between two equal ones takes their label
    for i in range(1, T - 1):
        if isinstance(SEQUENCE[SEQ_ITEM[i]], dict) and SEQ_LABELS[i - 1] == SEQ_LABELS[i + 1] != SEQ_LABELS[i]:
            SEQ_LABELS[i] = SEQ_LABELS[i - 1]
# within a move, the pose it hits best (for the printout)
path = [max(groups[g][1], key=lambda j: M[i, j]) for i, g in enumerate(gpath)]
labels = [ids[j] for j in path]
scores = [M[i, j] if M[i, j] < 5 else M[i, j] - 10 for i, j in enumerate(path)]
moves = []    # [name, start, end, holds a screenshot moment]
for i, l in enumerate(labels):
    nm = move_name(l)
    if SEQ_LABELS:
        nm = SEQ_LABELS[i]
    for t0, t1, tn in TAIL:
        if t0 - 1e-3 <= edges[i] < t1 - 1e-3: nm = tn
    for an, same, after in ALIAS:
        if nm == same and edges[i] >= after: nm = an
    if moves and moves[-1][0] == nm: moves[-1][2] = edges[i + 1]; moves[-1][3] |= i in ANCHORED
    else: moves.append([nm, edges[i], edges[i + 1], i in ANCHORED])
# a sliver shorter than MIN_STEPS steps (default 1) joins the move before it
k = 1
while k < len(moves):
    if moves[k][2] - moves[k][1] < step * (MIN_STEPS - 0.01) and not moves[k][3] and not SEQ_LABELS:
        moves[k - 1][2] = moves[k][2]; del moves[k]
        if k < len(moves) and moves[k][0] == moves[k - 1][0]:
            moves[k - 1][2] = moves[k][2]; del moves[k]
    else:
        k += 1
print(f"{len(labels)} steps -> {len(moves)} moves")
print(" ".join(f"P{l}" for l in labels))
unused = sorted(set(poses) - set(labels))
if unused: print("poses never chosen:", unused)

# move table into clip_times.md
cm = ROOT / "training" / song / "clip_times.md"
text = cm.read_text()
table = ["| Clip | Move folder        | Start  | End    |", "|------|--------------------|--------|--------|"]
table += [f"| {i + 1:<4} | {i + 1:02d} {l:<16} | {a:6.2f} | {b:6.2f} |" for i, (l, a, b, _) in enumerate(moves)]
head = "## Moves (from the key-pose screenshots in training/%s/poses, made by tools/make_pose_moves.py)" % song
new_block = head + "\n\n" + "\n".join(table) + "\n"
text = re.sub(r"## Moves.*?(?=\n## |\Z)", lambda _: new_block, text, flags=re.S) if "## Moves" in text else text + "\n" + new_block
cm.write_text(text)

# pictos.json: angle spec from each pose's skeleton (as the screenshot shows it)
def ang(a, b):
    d = b - a; return round(math.degrees(math.atan2(d[0], d[1])))
spec = {"_about": [
    "Made by tools/make_pose_moves.py from the key-pose screenshots (training/%s/poses)." % song,
    "Same format as songs/rasputin/pictos.json: angles in degrees, 0 = down, 90 = screen-right, 180 = up;",
    "L / R = limb on the screen's left / right.",
    "mirror: false = each move always shows its own figure as posed (repeats look the same)."], "mirror": False, "moves": {}}
for n, p in poses.items():
    if p["hand"]:
        spec["moves"].setdefault(move_name(n), []).append({"pose": p["hand"], "shot": n}); continue
    kp = mirror(p["kp"]) if p["mirror"] else p["kp"]
    P = kp[:, :2]
    hip = (P[11] + P[12]) / 2; sh = (P[5] + P[6]) / 2
    d = sh - hip
    pose = {"lean": round(math.degrees(math.atan2(d[0], -d[1]))),
            "uaL": ang(P[6], P[8]), "faL": ang(P[8], P[10]), "uaR": ang(P[5], P[7]), "faR": ang(P[7], P[9]),
            "thL": ang(P[12], P[14]), "shL": ang(P[14], P[16]), "thR": ang(P[11], P[13]), "shR": ang(P[13], P[15])}
    spec["moves"].setdefault(move_name(n), []).append({"pose": pose, "shot": n})
for an, same, _ in ALIAS:
    if same in spec["moves"]: spec["moves"][an] = spec["moves"][same]
(ROOT / "game" / "songs" / song / "pictos.json").write_text(json.dumps(spec, indent=1))
print(f"wrote pictos.json ({len(poses)} figures in {len(spec['moves'])} moves) and the move table in {cm.relative_to(ROOT)}")
