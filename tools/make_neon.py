#!/usr/bin/env python3
"""Turn the reference dancer's video into a glowing neon coach video for the game.

  python3 tools/make_neon.py training/<song>/neon.json [--from T --to T]   (routine seconds, for tests)

The config lists the routine time span and one or more source segments:

  { "song": "rasputin", "start": 20.0, "end": 98.6, "fps": 30, "height": 720, "pad": 0.08,
    "segments": [
      { "from": 20.0, "to": 98.6,
        "video": "~/Downloads/Screen Recording ... 10.27.57 AM.mov",
        "crop": [100, 0, 912, 1118],        # same crop as the skeleton track
        "time": {"a": -13.15, "b": 1.0},    # source time = a + b * routine time
                                            #   or {"table": "file.json"}: [[routine, source], ...]
        "track": "game/songs/rasputin/reference.json", "track_offset": 13.15,
                                            # track time = source time + track_offset
        "hflip": false,                     # mirror the output (a mirrored source video)
        "place": null }                     # or "anchor": continue from the previous segment
    ] }

Look: skin and face glow white (the face is filled, so no features), clothes and hair keep
their colour but brighter and more saturated, a white rim light, and a neon outer glow in the
song's two colours. Output: game/songs/<song>/coach.webm (VP9 with alpha) + coach.json, whose
frame covers the reference's coordinate box (x 0..aspect, y 0..1, both / crop height) plus
`pad` on every side, so the game can draw it exactly where the reference skeleton is.

Needs numpy, ffmpeg (with libvpx-vp9), Node + tools/segment_frames.mjs.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy import ndimage

ROOT = Path(__file__).resolve().parent.parent
SONGS_JS = ROOT / "game" / "songs.js"


def hex_rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float) / 255


def song_colors(song):
    import re
    s = SONGS_JS.read_text()
    m = re.search(r'id:\s*"%s".*?colors:\s*\[\s*"(#[0-9a-fA-F]{6})"\s*,\s*"(#[0-9a-fA-F]{6})"' % re.escape(song), s, re.S)
    return (hex_rgb(m.group(1)), hex_rgb(m.group(2))) if m else (hex_rgb("#ff4fa3"), hex_rgb("#41f0ff"))


# ---------------------------------------------------------------- image helpers

def box_blur(a, r):
    """separable box blur, radius r (pixels), edges clamped"""
    if r < 1:
        return a
    out = a
    for axis in (0, 1):
        pad = [(0, 0)] * out.ndim
        pad[axis] = (r + 1, r)
        c = np.cumsum(np.pad(out, pad, mode="edge"), axis=axis)
        n = out.shape[axis]
        hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=axis)
        lo = np.take(c, np.arange(0, n), axis=axis)
        out = (hi - lo) / (2 * r + 1)
    return out


def blur(a, r):
    """~gaussian: three box passes"""
    r3 = max(1, int(round(r / 1.7)))
    return box_blur(box_blur(box_blur(a, r3), r3), r3)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def read_png(path):
    """-> (h, w, 3) uint8 via ffmpeg"""
    info = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(path)],
                          capture_output=True, text=True, check=True).stdout.strip().split(",")
    w, h = int(info[0]), int(info[1])
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3)


def write_png(path, rgb):
    h, w = rgb.shape[:2]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-i", "-",
                    str(path)], input=np.ascontiguousarray(rgb).tobytes(), check=True)


def resize(img, w, h):
    """nearest-ish bilinear resize with numpy (small images only)"""
    H, W = img.shape[:2]
    ys = np.clip((np.arange(h) + 0.5) * H / h - 0.5, 0, H - 1)
    xs = np.clip((np.arange(w) + 0.5) * W / w - 0.5, 0, W - 1)
    y0 = np.floor(ys).astype(int); x0 = np.floor(xs).astype(int)
    y1 = np.minimum(y0 + 1, H - 1); x1 = np.minimum(x0 + 1, W - 1)
    fy = (ys - y0)[:, None, None] if img.ndim == 3 else (ys - y0)[:, None]
    fx = (xs - x0)[None, :, None] if img.ndim == 3 else (xs - x0)[None, :]
    a = img[y0][:, x0] * (1 - fx) + img[y0][:, x1] * fx
    b = img[y1][:, x0] * (1 - fx) + img[y1][:, x1] * fx
    return a * (1 - fy) + b * fy


BONES = [(5, 7), (7, 9), (6, 8), (8, 10), (5, 6), (11, 12), (5, 11), (6, 12), (11, 13), (13, 15), (12, 14), (14, 16)]


def body_zone(kp, hh, ww, grow=1.0, head=1.05, unit=None, head_up=0.25):
    """soft 0..1 area within reach of the skeleton: thick bones, hands and feet extended,
    a big circle for the head and hair. grow scales the bone thickness, head the head circle.
    unit = pixels per track unit (default hh, the frame the track was made on)."""
    ys, xs = np.mgrid[0:hh, 0:ww].astype(float)
    unit = hh if unit is None else unit
    P = kp[:, :2] * unit
    ok = kp[:, 2] >= 0.15
    sw = np.linalg.norm(P[5] - P[6]) if ok[5] and ok[6] else 0.12 * unit
    rad = max(0.035 * unit, 0.33 * sw) * grow
    d = np.full((hh, ww), 1e9)
    segs = list(BONES)
    # extend forearms and shins past the wrist / ankle for hands, gloves and shoes
    ext = []
    for a, b in [(7, 9), (8, 10), (13, 15), (14, 16)]:
        if ok[a] and ok[b]:
            ext.append((P[b], P[b] + (P[b] - P[a]) * 0.35))
    lines = [(P[a], P[b]) for a, b in segs if ok[a] and ok[b]] + ext
    for A, B in lines:
        AB = B - A
        L = max(float(AB @ AB), 1e-6)
        t = np.clip(((xs - A[0]) * AB[0] + (ys - A[1]) * AB[1]) / L, 0, 1)
        d = np.minimum(d, np.hypot(xs - (A[0] + t * AB[0]), ys - (A[1] + t * AB[1])))
    face = [i for i in range(5) if ok[i]]
    if face:
        hc = P[face].mean(0) - np.array([0, head_up * sw])
        d = np.minimum(d, np.maximum(0, np.hypot(xs - hc[0], ys - hc[1]) - head * sw))
    if not lines and not face:
        return np.ones((hh, ww))
    return 1 - smoothstep(rad, rad * 1.35, d)


def build_plate(s, Hc, work, k, n=320, half=360):
    """Clean background plate for a segment: per pixel, the median colour over frames where the
    dancer's skeleton is far from that pixel (so she never ends up in it). Also returns a 0..1
    validity map: 0 where she never left the pixel or the background itself moves (an animated
    game stage, a moving camera), so the plate is only used where it can be trusted."""
    lo = min(s["src"](s["from"]), s["src"](s["to"]))
    hi = max(s["src"](s["from"]), s["src"](s["to"]))
    rate = n / max(hi - lo, 1e-3)
    d = work / f"plate{k}"
    if not d.exists() or not any(d.iterdir()):
        d.mkdir(exist_ok=True)
        x, y, w, h = s["crop"]
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{lo:.3f}", "-to", f"{hi:.3f}", "-i", s["video"],
                        "-vf", f"fps={rate:.5f},crop={w}:{h}:{x}:{y},scale=-2:{half}", str(d / "p_%05d.png")], check=True)
    files = sorted(d.glob("p_*.png"))
    stack = []
    for j, f in enumerate(files):
        img = read_png(f).astype(np.float32) / 255
        hh, ww = img.shape[:2]
        kp = track_pose(s["trk"], lo + (j + 0.5) / rate + s.get("track_offset", 0))
        near = body_zone(kp, hh, ww, grow=1.6, head=1.25) > 0.01   # her, hair and motion blur
        img[near] = np.nan
        stack.append(img)
    A = np.stack(stack)
    count = np.isfinite(A[..., 0]).sum(0)
    with np.errstate(all="ignore"):
        import warnings
        warnings.simplefilter("ignore")
        plate = np.nanmedian(A, 0)
        spread = np.nanmedian(np.abs(A - plate[None]).mean(3), 0)
    # steady pixels need only a few clear views; noisier ones more
    valid = ((count >= 4) & (spread < 0.025)) | ((count >= 8) & (spread < 0.045))
    plate = np.nan_to_num(plate)
    valid = blur(valid.astype(float), 3)                         # soft edges between trusted / not
    full_h = Hc
    full_w = int(round(plate.shape[1] * Hc / plate.shape[0]))
    print(f"  plate {k}: {len(files)} frames, trusted on {valid.mean() * 100:.0f}% of the frame")
    return resize(plate, full_w, full_h), resize(valid, full_w, full_h)


# ---------------------------------------------------------------- plan

def load_track(path):
    t = json.loads(Path(path).read_text())
    t["frames"] = np.array(t["frames"], float)
    return t


def track_pose(track, t):
    f = (t - track["start"]) * track["fps"]
    i = int(np.clip(np.floor(f), 0, len(track["frames"]) - 2))
    u = float(np.clip(f - i, 0, 1))
    return track["frames"][i] * (1 - u) + track["frames"][i + 1] * u


def anchor(kp):
    hip = (kp[11, :2] + kp[12, :2]) / 2
    sh = (kp[5, :2] + kp[6, :2]) / 2
    return hip, np.linalg.norm(sh - hip)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--from", dest="t_from", type=float)
    ap.add_argument("--to", dest="t_to", type=float)
    ap.add_argument("--keep", help="keep the work folder here (frames, masks) to inspect or resume")
    a = ap.parse_args()
    cfg = json.loads(Path(a.config).read_text())
    song = cfg["song"]
    fps = cfg.get("fps", 30)
    H = cfg.get("height", 720)
    pad = cfg.get("pad", 0.08)
    t0 = a.t_from if a.t_from is not None else cfg["start"]
    t1 = a.t_to if a.t_to is not None else cfg["end"]
    c1, c2 = song_colors(song)
    ref = load_track(ROOT / "game" / "songs" / song / "reference.json")
    aspect = ref["aspect"]

    # canvas: reference box plus padding; px per normalized unit
    unit = H / (1 + 2 * pad)
    Wc = int(round((aspect + 2 * pad) * unit)) // 2 * 2
    Hc = H // 2 * 2

    work = Path(a.keep) if a.keep else Path(tempfile.mkdtemp(prefix="neon-"))
    (work / "crops").mkdir(parents=True, exist_ok=True)
    (work / "masks").mkdir(exist_ok=True)

    segs = []
    for s in cfg["segments"]:
        s = dict(s)
        s["video"] = os.path.expanduser(s["video"])
        if not Path(s["video"]).is_absolute():
            s["video"] = str(ROOT / s["video"])
        s["trk"] = load_track(ROOT / s["track"])
        if "table" in s["time"]:
            tab = np.array(json.loads((ROOT / s["time"]["table"]).read_text()), float)
            s["src"] = lambda t, tab=tab: float(np.interp(t, tab[:, 0], tab[:, 1]))
        else:
            s["src"] = lambda t, A=s["time"]["a"], B=s["time"]["b"]: A + B * t
        segs.append(s)

    # where each segment's crop box lands on the canvas (normalized ref coords): x' = ox + sc * x
    for k, s in enumerate(segs):
        s["sc"], s["ox"], s["oy"] = 1.0, 0.0, 0.0
        if s.get("place") == "anchor" and k > 0:
            prev_ref = track_pose(ref, s["from"])          # where the reference is at the seam
            mine = track_pose(s["trk"], s["src"](s["from"]) + s.get("track_offset", 0))
            if s.get("hflip"):
                mine = mine.copy(); mine[:, 0] = s["trk"]["aspect"] - mine[:, 0]
            (ah, al), (bh, bl) = anchor(prev_ref), anchor(mine)
            s["sc"] = al / bl
            s["ox"], s["oy"] = ah[0] - bh[0] * s["sc"], ah[1] - bh[1] * s["sc"]

    times = np.arange(t0, t1, 1 / fps)
    plan = []
    for i, t in enumerate(times):
        s = next((s for s in segs if s["from"] <= t < s["to"]), segs[-1])
        plan.append((i, float(t), s, s["src"](t)))

    # 1. source frames: one ffmpeg seek per segment, extract at a rate fine enough, pick nearest
    print(f"{len(plan)} frames, routine {t0:.2f}-{t1:.2f}s, canvas {Wc}x{Hc}")
    cache = {}
    for k, s in enumerate(segs):
        need = [p for p in plan if p[2] is s]
        if not need:
            continue
        src_lo = min(p[3] for p in need) - 0.1
        src_hi = max(p[3] for p in need) + 0.1
        rate = 60
        d = work / f"src{k}"
        if not d.exists() or not any(d.iterdir()):
            d.mkdir(exist_ok=True)
            x, y, w, h = s["crop"]
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{src_lo:.3f}", "-to", f"{src_hi:.3f}", "-i", s["video"],
                            "-vf", f"fps={rate},crop={w}:{h}:{x}:{y},scale=-2:{Hc}", str(d / "f_%06d.png")], check=True)
        cache[k] = (d, src_lo, rate, sorted(d.iterdir()))
        print(f"  segment {k}: source {src_lo:.2f}-{src_hi:.2f}s, {len(cache[k][3])} frames")

    # 1b. clean background plates (skip with "plate": false in a segment)
    plates = {}
    for k, s in enumerate(segs):
        if s.get("plate", True) and any(p[2] is s for p in plan):
            plates[k] = build_plate(s, Hc, work, k)

    # 2. tight crops around the dancer for the segmenter
    jobs = []
    for i, t, s, src in plan:
        k = segs.index(s)
        d, lo, rate, files = cache[k]
        j = int(np.clip(round((src - lo) * rate), 0, len(files) - 1))
        frame_path = files[j]
        kp = track_pose(s["trk"], src + s.get("track_offset", 0))
        jobs.append((i, t, s, frame_path, kp))
        cp = work / "crops" / f"c_{i:06d}.png"
        if cp.exists() and (work / "masks" / cp.name).exists():
            continue
        img = read_png(frame_path)
        hh, ww = img.shape[:2]
        px = hh  # track coords are / crop height
        good = kp[kp[:, 2] >= 0.2]
        pts = good[:, :2] if len(good) >= 5 else kp[:, :2]
        bx0, by0 = pts.min(0) * px
        bx1, by1 = pts.max(0) * px
        bw, bh = bx1 - bx0, by1 - by0
        bx0 -= bw * 0.3 + 0.06 * px; bx1 += bw * 0.3 + 0.06 * px
        by0 -= bh * 0.12 + 0.08 * px; by1 += bh * 0.08 + 0.04 * px
        bx0, by0 = max(0, int(bx0)), max(0, int(by0))
        bx1, by1 = min(ww, int(bx1)), min(hh, int(by1))
        write_png(cp, img[by0:by1, bx0:bx1])
        (work / "crops" / f"c_{i:06d}.json").write_text(json.dumps([bx0, by0, bx1, by1]))

    print("segmenting...")
    subprocess.run(["node", str(ROOT / "tools" / "segment_frames.mjs"), str(work / "crops"), str(work / "masks")], check=True)

    # 3. composite + encode
    out_dir = ROOT / "game" / "songs" / song
    out_webm = out_dir / ("coach.webm" if a.t_from is None and a.t_to is None else "coach_test.webm")
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{Wc}x{Hc}",
                            "-r", str(fps), "-i", "-", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "2500k",
                            "-row-mt", "1", "-deadline", "good", "-cpu-used", "4", "-auto-alt-ref", "0", str(out_webm)],
                           stdin=subprocess.PIPE)
    yy = np.linspace(0, 1, Hc)[:, None, None]
    glow_col = c2[None, None, :] * (1 - yy) + c1[None, None, :] * yy   # top colour 2 -> bottom colour 1
    prev = None
    for n, (i, t, s, frame_path, kp) in enumerate(jobs):
        img = read_png(frame_path).astype(float) / 255
        hh, ww = img.shape[:2]
        m = read_png(work / "masks" / f"c_{i:06d}.png").astype(float) / 255
        bx0, by0, bx1, by1 = json.loads((work / "crops" / f"c_{i:06d}.json").read_text())
        full = np.zeros((hh, ww, 3))
        full[by0:by1, bx0:bx1] = m[: by1 - by0, : bx1 - bx0]
        # keep the dancer only: mask near her limbs (drops posters, toys, other people)
        full *= body_zone(kp, hh, ww)[..., None]
        # drop what looks like the empty room (toys, posters behind her), except right on her
        # skeleton, where her own colours can happen to match the wall
        k = segs.index(s)
        # protected core: her whole limb/torso width, and a head circle centred on the face
        # (not above it, where wall things like Rasputin's red mask sit)
        nof = kp.copy(); nof[:5, 2] = 0                       # bones only, no head circle
        core = body_zone(nof, hh, ww, grow=1.15)
        face = [j for j in range(5) if kp[j, 2] >= 0.15]
        if face:
            fc = kp[face, :2].mean(0) * hh
            sw = np.linalg.norm(kp[5, :2] - kp[6, :2]) * hh if kp[5, 2] >= 0.15 and kp[6, 2] >= 0.15 else 0.12 * hh
            yy_, xx_ = np.mgrid[0:hh, 0:ww]
            core = np.maximum(core, 1 - smoothstep(0.42 * sw, 0.55 * sw, np.hypot(xx_ - fc[0], yy_ - fc[1])))
        if k in plates:
            plate, valid = plates[k]
            if plate.shape[:2] != (hh, ww):
                plates[k] = plate, valid = resize(plate, ww, hh), resize(valid, ww, hh)
            if True:
                # allow for exposure changes: compare with the plate scaled to the frame's brightness
                g = np.clip((img * plate).sum(2) / np.maximum((plate * plate).sum(2), 1e-4), 0.7, 1.45)[..., None]
                diff = blur(np.sqrt(((img - g * plate) ** 2).mean(2)), 2)
                keep = np.maximum(smoothstep(0.05, 0.11, diff), core)
                v = smoothstep(0.15, 0.45, valid)
                full *= (keep * v + (1 - v))[..., None]
        # segment option "drop_red_above_shoulders": pure red things above her shoulders are wall
        # decorations (Rasputin's red toy); her orange-red hair has far more green, so it stays
        if s.get("drop_red_above_shoulders") and kp[5, 2] >= 0.15 and kp[6, 2] >= 0.15:
            r, gch, b = img[..., 0], img[..., 1], img[..., 2]
            red = smoothstep(0.30, 0.18, gch / np.maximum(r, 1e-3)) * smoothstep(0.35, 0.5, r) * (b < 0.5 * r)
            ys_ = np.arange(hh)[:, None] / hh
            above = smoothstep(min(kp[5, 1], kp[6, 1]) - 0.01, min(kp[5, 1], kp[6, 1]) - 0.04, ys_)
            red = blur(red * above, 2)
            full *= np.clip(1 - red * 2.5, 0, 1)[..., None]
        if prev is not None and prev.shape == full.shape:
            full = 0.65 * full + 0.35 * prev          # calm the flicker (not across a segment change)
        prev = full
        # solid body: moderately-sure pixels count fully (baggy dark clothes get low confidence),
        # then close small holes and gaps
        P = smoothstep(0.12, 0.42, full[..., 0])
        P = np.maximum(P, smoothstep(0.5, 0.8, blur(P, 6)))
        # keep only the pieces attached to her (loose blobs = background things)
        lab, nlab = ndimage.label(P > 0.25)
        if nlab > 1:
            ids = np.unique(lab[(core > 0.5) & (lab > 0)])
            P = P * np.clip(blur(np.isin(lab, ids).astype(float), 1.5) * 1.6, 0, 1)
        S =smoothstep(0.3, 0.7, full[..., 1]) * P
        F = full[..., 2]
        # face: grow and soften so eyes / mouth / brows disappear into the glow
        F = smoothstep(0.15, 0.45, blur(F, 5)) * P
        F = np.maximum(F, smoothstep(0.3, 0.6, blur((F > 0.5).astype(float), 7)) * P)

        # colours: clothes / hair brighter and more saturated, dark areas tinted with the song colour
        mx = img.max(2, keepdims=True); mn = img.min(2, keepdims=True)
        grey = img.mean(2, keepdims=True)
        sat = np.clip(grey + (img - grey) * 1.7, 0, 1)
        v = mx
        col = np.clip(sat * 1.15 + 0.06, 0, 1)
        dark = np.clip(1 - v * 2.2, 0, 1)
        col = col * (1 - dark * 0.8) + (c1 * 0.75 + 0.1)[None, None, :] * dark * 0.8
        # skin and face glow white
        white = np.array([1.0, 0.97, 1.0])
        col = col * (1 - S[..., None] * 0.92) + white * S[..., None] * 0.92
        col = col * (1 - F[..., None]) + white * F[..., None]
        # rim light just inside the silhouette
        rim = np.clip(P - blur(P, 4), 0, 1)
        col = np.clip(col + rim[..., None] * 1.6, 0, 1)

        # place on the canvas (segment transform + padding)
        sc_px = unit * s["sc"]                       # canvas px per source-normalized unit
        scale = sc_px / hh                           # canvas px per source px
        ox = (pad + s["ox"]) * unit
        oy = (pad + s["oy"]) * unit
        nw, nh = max(1, int(round(ww * scale))), max(1, int(round(hh * scale)))
        rgbP = np.dstack([col * P[..., None], P])
        if (nw, nh) != (ww, hh):
            rgbP = resize(rgbP, nw, nh)
        canvas = np.zeros((Hc, Wc, 4))
        x0, y0 = int(round(ox)), int(round(oy))
        cx0, cy0 = max(0, x0), max(0, y0)
        cx1, cy1 = min(Wc, x0 + nw), min(Hc, y0 + nh)
        if cx1 > cx0 and cy1 > cy0:
            canvas[cy0:cy1, cx0:cx1] = rgbP[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0]
        Pc = canvas[..., 3]
        body = canvas[..., :3] / np.maximum(Pc[..., None], 1e-4)
        if s.get("hflip"):
            Pc = Pc[:, ::-1]; body = body[:, ::-1]

        # neon glow outside the silhouette: a tight bright ring and a wide soft halo
        near_ring = np.clip(blur(Pc, 5) * 2.6, 0, 1)
        halo = np.clip(blur(Pc, 38) * 2.8, 0, 1)
        ga = np.clip(near_ring + halo, 0, 1) * (1 - Pc)
        # bloom: the bright (white) parts of the body light up their surroundings a little
        lumP = body.mean(2) * Pc
        bloom = np.clip(blur(lumP, 10) * 0.55, 0, 1)
        body = np.clip(body + bloom[..., None] * 0.25, 0, 1)
        gcol = glow_col * (1 - near_ring[..., None] * 0.3) + near_ring[..., None] * 0.3
        rgb = body * Pc[..., None] + gcol * ga[..., None]
        alpha = np.clip(Pc + ga, 0, 1)
        rgb = rgb / np.maximum(alpha[..., None], 1e-4)
        out = np.dstack([np.clip(rgb, 0, 1), alpha])
        enc.stdin.write((out * 255).astype(np.uint8).tobytes())
        if n % 30 == 0:
            print(f"\rcomposited {n + 1}/{len(jobs)}", end="", flush=True)
    enc.stdin.close()
    enc.wait()
    print()
    meta = {"start": round(float(times[0]), 3), "fps": fps, "aspect": aspect, "pad": pad,
            "width": Wc, "height": Hc, "frames": len(jobs)}
    (out_dir / (out_webm.stem + ".json")).write_text(json.dumps(meta, indent=1))
    print(f"wrote {out_webm.relative_to(ROOT)} ({out_webm.stat().st_size // 1024} KB) + {out_webm.stem}.json")
    if not a.keep:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
