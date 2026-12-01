#!/usr/bin/env python3
"""Draw each pictos.json figure next to its key-pose screenshot, to check the shapes.

  python3 tools/picto_sheet.py <song>   -> training/<song>/poses/pictos_check.png
"""
import json, math, re, sys
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
song = sys.argv[1]
spec = json.loads((ROOT / "game" / "songs" / song / "pictos.json").read_text())["moves"]
LEN = dict(torso=0.3, head=0.11, shoulder=0.085, hip=0.055, ua=0.14, fa=0.13, th=0.2, sh=0.2)

def build(p):   # same geometry as game/pictos.js build()
    lean = math.radians(p.get("lean", 0)); up = (math.sin(lean), -math.cos(lean)); right = (-up[1], up[0])
    add = lambda a, d, l: (a[0] + d[0] * l, a[1] + d[1] * l)
    dr = lambda a: (math.sin(math.radians(a)), math.cos(math.radians(a)))
    hip = (0.5, 0.55); sh = add(hip, up, LEN["torso"]); head = add(sh, up, LEN["head"])
    J = {"head": head, "sh": sh, "hip": hip}
    for s, sg in (("L", -1), ("R", 1)):
        J["s" + s] = add(sh, right, sg * LEN["shoulder"]); J["h" + s] = add(hip, right, sg * LEN["hip"])
        J["e" + s] = add(J["s" + s], dr(p.get("ua" + s, 0)), LEN["ua"]); J["w" + s] = add(J["e" + s], dr(p.get("fa" + s, 0)), LEN["fa"])
        J["k" + s] = add(J["h" + s], dr(p.get("th" + s, 0)), LEN["th"]); J["a" + s] = add(J["k" + s], dr(p.get("sh" + s, 0)), LEN["sh"])
    return J

# one tile per figure: (screenshot number, move name, pose)
figs = sorted(((v.get("shot") or int(re.search(r"\d+", name).group()), name, v["pose"])
               for name, vs in spec.items() for v in vs), key=lambda f: f[0])
tiles = []
for n, name, pose in figs:
    shot = Image.open(ROOT / "training" / song / "poses" / f"pose_{n:02d}.png").convert("RGB")
    shot = shot.resize((int(shot.width * 300 / shot.height), 300))
    J = build(pose)
    fig = Image.new("RGB", (240, 300), (26, 15, 58)); d = ImageDraw.Draw(fig)
    m = lambda p: (120 + (p[0] - 0.5) * 300, 20 + p[1] * 300 * 0.85)
    for a, b in [("sL", "sR"), ("sL", "hL"), ("sR", "hR"), ("hL", "hR"), ("sL", "eL"), ("eL", "wL"), ("sR", "eR"), ("eR", "wR"),
                 ("hL", "kL"), ("kL", "aL"), ("hR", "kR"), ("kR", "aR")]:
        d.line([m(J[a]), m(J[b])], fill=(65, 240, 255), width=12)
    hx, hy = m(J["head"]); d.ellipse([hx - 18, hy - 22, hx + 18, hy + 14], fill=(65, 240, 255))
    d.text((6, 6), f"{n}: {name}", fill="white")
    t = Image.new("RGB", (shot.width + 240, 300)); t.paste(shot, (0, 0)); t.paste(fig, (shot.width, 0)); tiles.append(t)
cols = 5; tw = max(t.width for t in tiles)
S = Image.new("RGB", (cols * tw, ((len(tiles) + cols - 1) // cols) * 300), "white")
for i, t in enumerate(tiles): S.paste(t, ((i % cols) * tw, (i // cols) * 300))
S.save(ROOT / "training" / song / "poses" / "pictos_check.png")
