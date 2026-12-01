"""How game/logo.png was made from style_refs/branding/Just Boogie 3 Tape Logo.png: remove the "3",
make the outer black transparent (the black letters on the tape stay), crop.
  python3 tools/clean_logo.py DIR   (DIR holds orig.png; writes DIR/logo.png). Needs numpy, ffmpeg."""
import numpy as np, subprocess, sys
W = sys.argv[1]
w = h = 1254
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f"{W}/orig.png", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
img = np.frombuffer(raw, np.uint8).reshape(h, w, 3).astype(float)
lum = img.mean(2)

def grow(seed, allowed):
    """constrained flood fill by repeated 4-neighbour dilation"""
    m = seed & allowed
    while True:
        n = m.copy()
        n[1:] |= m[:-1]; n[:-1] |= m[1:]; n[:, 1:] |= m[:, :-1]; n[:, :-1] |= m[:, 1:]
        n &= allowed
        if (n == m).all(): return m
        m = n

# 1. the "3": bright pixels connected to a point inside its lower bowl
# a solidly white pixel in the 3's lower half (y 1000-1180, x 800-1050 holds nothing else)
reg = lum[1000:1180, 800:1050]
sy, sx = np.unravel_index(np.argmax(reg), reg.shape); sy += 1000; sx += 800
assert lum[sy, sx] > 200, lum[sy, sx]
seed = np.zeros((h, w), bool); seed[sy, sx] = True
three = grow(seed, lum > 110)
ys, xs = np.where(three)
print("3 bbox x", xs.min(), xs.max(), "y", ys.min(), ys.max(), "pixels", three.sum())
assert ys.min() > 780 and xs.min() > 700, "flood fill leaked into the tape"
# its soft edge: 3 px around it, dark-ish pixels only (never the tape)
rim = three.copy()
for _ in range(8):
    r = rim.copy(); r[1:] |= rim[:-1]; r[:-1] |= rim[1:]; r[:, 1:] |= rim[:, :-1]; r[:, :-1] |= rim[:, 1:]; rim = r
rim &= (lum < 140) | three
img[rim] = 0
lum = img.mean(2)

# 2. transparency: the black background connected to the image border
edge = np.zeros((h, w), bool); edge[0] = edge[-1] = edge[:, 0] = edge[:, -1] = True
bg = grow(edge, lum < 60)
alpha = np.ones((h, w))
T = 60.0
alpha[bg] = np.clip((lum[bg] - 12) / (T - 12), 0, 1)  # anti-aliased rims fade out; near-black noise -> 0
rgb = img.copy()
a3 = np.maximum(alpha, 1e-3)[..., None]
rgb[bg] = np.clip(img[bg] / a3[bg], 0, 255)     # un-premultiply the rims over black
out = np.dstack([rgb, alpha * 255]).astype(np.uint8)

# 3. crop to the logo with a small margin
ys, xs = np.where(alpha > 0.05)
pad = 12
y0, y1 = max(0, ys.min() - pad), min(h, ys.max() + pad + 1)
x0, x1 = max(0, xs.min() - pad), min(w, xs.max() + pad + 1)
out = out[y0:y1, x0:x1]
print("cropped to", out.shape[1], "x", out.shape[0])
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{out.shape[1]}x{out.shape[0]}",
                "-i", "-", f"{W}/logo.png"], input=out.tobytes(), check=True)
