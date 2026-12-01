#!/usr/bin/env python3
"""Pin down when each key-pose screenshot was taken by comparing it with the neon coach video.

  python3 tools/find_poses_image.py <song> <coach.webm>

For every coach frame (10 fps) whose skeleton roughly matches the screenshot's, the coach
frame is scaled and moved onto the screenshot (using the joints MoveNet is sure of) and
the glowing white skin areas are compared (IoU). Writes training/<song>/poses/times.json
and a check sheet training/<song>/poses/check.png (screenshot | matched coach frame).
"""
import json, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from find_poses import LIMBS, dirs

ROOT = Path(__file__).resolve().parent.parent
song, webm = sys.argv[1], sys.argv[2]
cj = json.loads((ROOT / "game" / "songs" / song / "coach.json").read_text())
ref = json.loads((ROOT / "game" / "songs" / song / "reference.json").read_text())
RF = np.array(ref["frames"], float)
W, H, pad = cj["width"], cj["height"], cj["pad"]
unit = H / (1 + 2 * pad)
FPS = 10
raw = subprocess.run(["ffmpeg", "-v", "error", "-c:v", "libvpx-vp9", "-i", webm, "-vf", f"fps={FPS}",
                      "-f", "rawvideo", "-pix_fmt", "rgba", "-"], capture_output=True, check=True).stdout
C = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 4)
ctimes = cj["start"] + (np.arange(len(C)) + 0.5) / FPS
print(f"{len(C)} coach frames")

def white(rgb, a=None):
    m = rgb.min(-1) > 215
    return m if a is None else m & (a > 230)

def ref_kp(t):
    f = int(np.clip(round((t - ref["start"]) * ref["fps"]), 0, len(RF) - 1))
    return RF[f]

shots = json.loads((ROOT / "training" / song / "poses" / "poses.json").read_text())

SWAP = [0, 2, 1, 4, 3, 6, 5, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15]

def search(name, v, lo=-1e9, hi=1e9, skel=0.75):
    """best match of the screenshot or its mirror image (the picto shows either side)"""
    a, img = search1(name, v, lo, hi, skel, False)
    b, imgm = search1(name, v, lo, hi, skel, True)
    return (b + ("mirror",), imgm) if b[0] > a[0] + 0.02 else (a + ("",), img)

def search1(name, v, lo, hi, skel, mirror):
    img = np.asarray(Image.open(ROOT / "training" / song / "poses" / name).convert("RGB"))
    if mirror:
        img = img[:, ::-1]
        if v["kp"]:
            k = np.array(v["kp"], float)[SWAP]; k[:, 0] = v["w"] - k[:, 0]
            v = {"w": v["w"], "kp": k.tolist()}
    hs, ws = img.shape[:2]
    Ws = white(img)
    kp = np.array(v["kp"], float) if v["kp"] else None
    sure = [i for i in range(5, 17) if kp is not None and kp[i, 2] >= 0.3]
    best = (-1, None, None)
    for ci, t in enumerate(ctimes):
        if not lo <= t <= hi:
            continue
        rk = ref_kp(t)
        rp = (pad + rk[:, :2]) * unit                    # coach px
        if len(sure) >= 3:
            sv, conf = dirs(kp)
            rv, _ = dirs(rk)
            w = conf >= 0.2
            if ((sv * rv).sum(-1)[w].mean()) < skel:
                continue
            A = rp[sure]; B = kp[sure, :2] * hs           # screenshot px
            Ac, Bc = A.mean(0), B.mean(0)
            s = np.sqrt(((B - Bc) ** 2).sum() / max(((A - Ac) ** 2).sum(), 1e-6))
            off = Bc - s * Ac
        else:                                            # no usable joints: fit coach bbox to the white bbox
            ys, xs = np.nonzero(white(C[ci, ..., :3], C[ci, ..., 3]))
            ys2, xs2 = np.nonzero(Ws)
            if len(ys) < 50 or len(ys2) < 50: continue
            s = (ys2.max() - ys2.min()) / max(ys.max() - ys.min(), 1)
            off = np.array([xs2.mean() - s * xs.mean(), ys2.mean() - s * ys.mean()])
        # warp coach white mask into the screenshot frame (nearest neighbour)
        yy, xx = np.mgrid[0:hs, 0:ws]
        cx = ((xx - off[0]) / s).astype(int); cy = ((yy - off[1]) / s).astype(int)
        ok = (cx >= 0) & (cx < W) & (cy >= 0) & (cy < H)
        Wc = np.zeros((hs, ws), bool)
        fr = C[ci]
        Wc[ok] = white(fr[..., :3], fr[..., 3])[cy[ok], cx[ok]]
        # compare only around the figure
        box = np.zeros_like(Wc); ys, xs = np.nonzero(Wc)
        if len(ys) < 30: continue
        m = int(0.15 * hs)
        box[max(0, ys.min() - m):ys.max() + m, max(0, xs.min() - m):xs.max() + m] = True
        iou = (Wc & Ws & box).sum() / max(((Wc | Ws) & box).sum(), 1)
        if iou > best[0]:
            best = (iou, t, (s, off, ci))
    return best, img

# pass 1: anywhere. pass 2: the screenshots were taken in song order, so a weak match is
# searched again between its neighbours' (good) times with a looser skeleton filter.
names = list(shots)
found = {n: search(n, shots[n]) for n in names}
GOOD = 0.3
for k, n in enumerate(names):
    if found[n][0][0] >= GOOD:
        continue
    before = [found[m][0][1] for m in names[:k] if found[m][0][0] >= GOOD and found[m][0][1] is not None]
    after = [found[m][0][1] for m in names[k + 1:] if found[m][0][0] >= GOOD and found[m][0][1] is not None]
    lo = max(before) if before else -1e9
    hi = min(after) if after else 1e9
    if lo < hi:
        again = search(n, shots[n], lo, hi, skel=0.4)
        if again[0][1] is not None:
            print(f"{n}: re-searched {lo:.2f}-{hi:.2f}s: iou {found[n][0][0]:.2f} -> {again[0][0]:.2f}")
            if again[0][0] > found[n][0][0] * 0.8:
                found[n] = again

result, sheet = {}, []
for name in names:
    best, img = found[name]
    hs, ws = img.shape[:2]
    if best[1] is None:
        print(name, "no match"); continue
    iou, t, (s, off, ci), mir = best
    result[name] = {"t": round(float(t), 2), "iou": round(float(iou), 3), "mirror": bool(mir)}
    print(f"{name}: {t:.2f}s  iou {iou:.2f} {mir}")
    a = Image.fromarray(img).resize((int(ws * 300 / hs), 300))
    fr = C[ci]; bg = np.zeros((H, W, 3)); al = fr[..., 3:4] / 255
    b = Image.fromarray((fr[..., :3] * al + np.array([26, 15, 58]) * (1 - al)).astype(np.uint8)).resize((int(W * 300 / H), 300))
    tile = Image.new("RGB", (a.width + b.width, 300)); tile.paste(a, (0, 0)); tile.paste(b, (a.width, 0))
    sheet.append(tile)
(ROOT / "training" / song / "poses" / "times.json").write_text(json.dumps(result, indent=1))
cols = 5; tw = max(t.width for t in sheet); rows = (len(sheet) + cols - 1) // cols
S = Image.new("RGB", (cols * tw, rows * 300), "white")
for i, t in enumerate(sheet): S.paste(t, ((i % cols) * tw, (i // cols) * 300))
S.save(ROOT / "training" / song / "poses" / "check.png")
