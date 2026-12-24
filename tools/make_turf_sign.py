"""The TURF MAP sign on the main menu (assets/turf_map_menu.png): draws the real city inside its red outline.

  python tools/make_turf_sign.py [out.png]          (needs numpy and pillow; then godot/tools/sync_assets)

Where the districts and the river are comes from tools/blender/set_turf.py, so run it again when a district is added. Each
district is a territory, outlined in its own neon, with the river between them. The sign's frame, its letters, the outline
and the pin are left as they are: only what's inside the outline is painted, so it can be run on its own work again.
"""
import ast
import os
import sys
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIGN = os.path.join(ROOT, "assets", "turf_map_menu.png")
AT, SIZE = (60, 240), (480, 440)                # the part of the sign that's worked on
K = 4                                           # drawn this much bigger, then brought down
# The outline's middle, as it runs on the sign
LINE = [(265, 386), (302, 386), (316, 395), (345, 393), (420, 393), (437, 400), (460, 406), (485, 390), (512, 389), (529, 401), (529, 471), (519, 517), (530, 532),
        (520, 566), (529, 612), (474, 624), (459, 645), (426, 637), (387, 637), (376, 646), (320, 646), (305, 624), (247, 616), (215, 618), (199, 607),
        (204, 562), (191, 544), (191, 445), (205, 430), (210, 415), (252, 413)]
PIN, PIN_R, TIP, FOOT = (381.5, 365), 60, (381.5, 462), (381.5, 463.5, 42, 18)      # the pin, and the ring round its foot
HUES = ["ff4a1c", "ff9a1e", "ffd23c", "8cff3a", "2affb0", "36b8ff", "8a62ff", "ff3cc8"]
RIVER_HUE = "18a8ff"


def city():
    out = {}
    for n in ast.parse(open(os.path.join(ROOT, "tools", "blender", "set_turf.py"), encoding="utf-8").read()).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("DISTRICTS", "RIVER", "WIDE"):
            out[n.targets[0].id] = ast.literal_eval(n.value)
    return out["DISTRICTS"], out["RIVER"], out["WIDE"]


def seg(x, y, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = np.clip(((x - a[0]) * dx + (y - a[1]) * dy) / max(dx * dx + dy * dy, 1e-6), 0, 1)
    return np.hypot(x - a[0] - dx * t, y - a[1] - dy * t)


def ease(v, a, b):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def rgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


def tube(d, colour, w):
    """A neon tube seen d pixels from its middle: a white-hot core, its colour, its light around it."""
    core = np.exp(-(d / (0.55 * w)) ** 2)[..., None]
    body = np.exp(-(d / (1.05 * w)) ** 4)[..., None]
    glow = np.exp(-d / (2.6 * w))[..., None]
    return colour * (body * 0.95 + glow * 0.34) + (1 - colour) * core * 0.80


def main(out):
    districts, river, wide = city()
    sign = np.asarray(Image.open(SIGN).convert("RGBA")).astype(np.float32) / 255
    y, x = np.mgrid[0:SIZE[1] * K, 0:SIZE[0] * K].astype(np.float32)
    x, y = (x + 0.5) / K + AT[0], (y + 0.5) / K + AT[1]
    # Inside the outline, and how far from it
    inside = np.zeros(x.shape, bool)
    edge = np.full(x.shape, 1e9, np.float32)
    for a, b in zip(LINE, LINE[1:] + LINE[:1]):
        edge = np.minimum(edge, seg(x, y, a, b))
        inside ^= ((a[1] > y) != (b[1] > y)) & (x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1] + 1e-9) + a[0])
    # The city laid out in it
    xs, ys = [p[0] for p in districts.values()], [p[1] for p in districts.values()]
    x0, x1, y0, y1 = min(xs) - 9, max(xs) + 9, min(ys) - 9, max(ys) + 9
    left, right, top, bottom = 197, 524, 400, 640
    kx, ky = (right - left) / (x1 - x0), (bottom - top) / (y1 - y0)
    put = lambda p: (left + (p[0] - x0) * kx, bottom - (p[1] - y0) * ky)       # noqa: E731
    d = np.stack([np.hypot(x - q[0], (y - q[1])) for q in map(put, districts.values())])
    order = np.argsort(d, 0)
    near, far = (np.take_along_axis(d, order[i:i + 1], 0)[0] for i in (0, 1))
    whose = order[0]
    c = np.array([put(p) for p in districts.values()], np.float32)
    apart = np.hypot(c[whose, 0] - c[order[1], 0], c[whose, 1] - c[order[1], 1])
    border = (far ** 2 - near ** 2) / (2 * apart)                               # (how far it is to the next one's ground)
    water = np.min([seg(x, y, put(a), put(b)) for a, b in zip(river, river[1:])], 0)
    bank = water - wide * kx * 0.95
    room = np.minimum(np.minimum(border - 2.6, bank - 2.6), edge - 10.5)        # (how deep in its own ground)
    # Neighbours never in the same colour
    hue = {}
    for i in range(len(c)):
        next_to = sorted(range(len(c)), key=lambda j: np.hypot(*(c[i] - c[j])))[1:7]
        taken = [hue[j] for j in next_to if j in hue]
        hue[i] = next(h for k in range(len(HUES)) for h in [(i * 3 + k) % len(HUES)] if h not in taken)
    colour = np.stack([rgb(HUES[hue[i]]) for i in range(len(c))])[whose]
    p = np.zeros(x.shape + (3,), np.float32) + np.array((0.030, 0.012, 0.030), np.float32)
    p += rgb("ff1830") * (np.exp(-edge / 9.0) * 0.55)[..., None]                # (the outline's own light)
    p += colour * (0.17 * ease(room, -1, 4))[..., None]
    p += tube(np.abs(room - 1.2), colour, 2.3) * ease(edge, 5.0, 8.5)[..., None]
    p += tube(water, rgb(RIVER_HUE), 2.5) * (ease(edge, 6.0, 10.0))[..., None]
    # What stays: the outline, the pin and its foot
    pin = np.hypot(x - PIN[0], y - PIN[1]) - PIN_R
    t = np.clip((y - PIN[1]) / (TIP[1] - PIN[1]), 0, 1)
    pin = np.minimum(pin, np.where(y > PIN[1], np.abs(x - TIP[0]) - PIN_R * (1 - t) - 6, 1e9) + np.where(y > TIP[1] + 6, 99, 0))
    foot = (np.hypot((x - FOOT[0]) / FOOT[2], (y - FOOT[1]) / FOOT[3]) - 1) * FOOT[3]
    keep = np.maximum(1 - ease(pin, -3, 1), 1 - ease(foot, -2, 1))
    a = inside * ease(edge, 3.5, 5.5) * (1 - keep)
    down = lambda v: v.reshape(SIZE[1], K, SIZE[0], K, -1).mean((1, 3))         # noqa: E731
    p, a = down(np.clip(p, 0, 1) * a[..., None]), down(a)
    part = sign[AT[1]:AT[1] + SIZE[1], AT[0]:AT[0] + SIZE[0]]
    part[..., :3] = part[..., :3] * (1 - a) + p
    part[..., 3:] = np.maximum(part[..., 3:], a)
    Image.fromarray((np.clip(sign, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(out, optimize=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else SIGN)
