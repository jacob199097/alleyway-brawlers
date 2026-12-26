"""Finds the painted fire in a card's picture, for make_layers.py: so the flames the artist painted are what moves, rather than
others drawn over them. -> how far each part of the picture may be carried by its fire, 0..1 (1: REACH of the picture's height):
nothing at a flame's foot, most at its tips, and a little beyond them, where they'll lick.

A card's line (godot/data/live_art.json) says where to look, and for what:
  flame x y size [palette] [a30] [x.5]     one flame, by its foot (a lighter's, a torch's, a barrel's; it lights what's round it too)
  burn x y rx ry [palette] [a30] [x.5]     all the fire in there
a30: which way it burns (degrees, 90: to the right; else up); behind / far: only what's far off; x.5: half as wild (a lantern's).
"""
import math, re
import numpy as np
from scipy import ndimage as nd

REACH = 0.05
# Hues (degrees), how strong a colour and how bright, for each palette's flames
KINDS = {'fire': (0, 64, .72, .62), 'gold': (15, 66, .5, .62), 'red': (340, 62, .62, .55), 'pink': (318, 372, .45, .62), 'magenta': (285, 345, .42, .62),
         'violet': (238, 325, .34, .60), 'blue': (178, 252, .42, .60), 'ice': (170, 240, .25, .66), 'ghost': (120, 195, .35, .55), 'teal': (150, 210, .35, .55),
         'toxic': (55, 140, .55, .58)}


def hsv(a):
    mx, mn = a.max(2), a.min(2)
    d = np.maximum(mx - mn, 1e-5)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    h = np.where(mx == r, (g - b) / d % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return h, (mx - mn) / np.maximum(mx, 1e-5), mx


def flames(a, kind):
    """Which pixels are fire of this kind: its bright, strong colours, and the white heat in the middle of them."""
    lo, hi, sat, val = KINDS.get(kind, KINDS['fire'])
    h, s, v = hsv(a)
    inhue = ((h - lo) % 360) <= (hi - lo) % 360 if hi - lo < 360 else np.ones(h.shape, bool)
    grow = inhue & (s > sat) & (v > val)
    seed = inhue & (s > sat * .8) & (v > max(.88, val + .2))
    core = (v > .93) & (s < .55)
    around = nd.binary_dilation(grow, iterations=max(2, a.shape[0] // 110))
    if kind == 'fire':   # (skin and cloth in a fire's light are its colours too, but fire has its yellow heat close by, everywhere)
        heat = (a[..., 0] > .93) & (a[..., 1] > .56) & (s > .45) | core
        heat = nd.binary_opening(heat, iterations=1)
        grow &= nd.uniform_filter(heat.astype(np.float32), a.shape[0] // 14) > .055
    m = grow | (core & around)
    m = nd.binary_opening(m, iterations=1) | (m & seed & (nd.uniform_filter(m.astype(np.float32), 9) > .4))   # (no tracers, no drizzle)
    lab, n = nd.label(m, np.ones((3, 3)))
    if n == 0:
        return m
    ok = np.zeros(n + 1, bool)   # (only what has something burning hot in it)
    hot = np.bincount(lab[seed | (core & around)], minlength=n + 1)
    ok[1:] = hot[1:] >= max(4, a.shape[0] * a.shape[0] // 60000)
    return ok[lab]


def spots(line):
    """The places a line names: (flame or burn, its numbers, how far it's turned, its palette, only far things, how wild)."""
    out = []
    for item in line.split(';'):
        w = item.split()
        if not w or w[0] not in ('flame', 'burn'):
            continue
        n = [float(x) for x in w[1:] if re.match(r'^-?\d*\.?\d+$', x)]
        turn = next((math.radians(float(x[1:])) for x in w[1:] if re.match(r'^a-?\d+$', x)), 0.0)
        kind = next((x for x in w[1:] if x in KINDS), 'fire')
        wild = next((float(x[1:]) for x in w[1:] if re.match(r'^x\d*\.?\d+$', x)), 1.0)
        out.append((w[0], n, turn, kind, 'behind' in w or 'far' in w, min(wild, 1.0)))
    return out


def reach(a, line, depth=None, face=None, found=None):
    """-> the picture's burn map, 0..1, or None when nothing's burning in it. depth: make_layers' (what's near isn't the fire
    behind it); face: comic.json's (across, down, how tall: never touched); found: a list, given how much fire each place had."""
    H, W = a.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    total = np.zeros((H, W), np.float32)
    kinds = {}
    keep = np.ones((H, W), bool)
    if face:
        keep = ((xx - face[0] * W) / (.52 * face[2] * H)) ** 2 + ((yy - face[1] * H) / (.68 * face[2] * H)) ** 2 > 1
    for verb, n, turn, kind, far, wild in spots(line):
        if kind not in kinds:
            kinds[kind] = flames(a, kind)
        ux, uy = math.sin(turn), -math.cos(turn)
        px, py = xx - n[0] * W, yy - n[1] * H
        up, side = px * ux + py * uy, px * -uy + py * ux
        if verb == 'flame':
            s = n[2] * H
            box = (up > -.12 * s) & (up < 1.25 * s) & (np.abs(side) < .55 * s)
            foot = np.clip((up + .06 * s) / (.5 * s), 0, 1)
            most = min(1.0, .30 * n[2] / REACH)
        else:
            box = ((px / (n[2] * W)) ** 2 + (py / (n[3] * H)) ** 2) < 1
            foot, most = None, 1.0
        m = kinds[kind] & box & (keep if verb == 'burn' or n[2] > .2 else True)
        if far and depth is not None:
            m &= depth < .42
        if found is not None:
            found.append(float(m.sum()) / max(1.0, .3 * (n[2] * H) ** 2 if verb == 'flame' else float(box.sum())))
        if not m.any():
            continue
        if verb == 'burn':
            # How far it is down to the foot of the flame, along the way it burns: the higher, the freer
            t = nd.rotate(m.astype(np.float32), math.degrees(turn), reshape=True, order=1) > .5 if turn else m
            run = np.zeros(t.shape, np.float32)
            acc = np.zeros(t.shape[1], np.float32)
            gap = np.zeros(t.shape[1], np.float32)
            for y in range(t.shape[0] - 1, -1, -1):
                gap = np.where(t[y], 0, gap + 1)
                acc = np.where(t[y], acc + 1, np.where(gap > H * .012, 0, acc))
                run[y] = acc
            if turn:
                back = nd.rotate(run, -math.degrees(turn), reshape=True, order=1)
                oy, ox = (back.shape[0] - H) // 2, (back.shape[1] - W) // 2
                run = back[oy:oy + H, ox:ox + W]
            run = nd.gaussian_filter1d(run, H * .008, axis=1)
            foot = np.clip(run * .34 / (REACH * H), 0, 1)
        total = np.maximum(total, np.where(m, foot * most * wild, 0))
    if total.max() < .02:
        return None
    # And round them, as far as each can reach
    k = 4 if H > 500 else 2
    small = nd.zoom(nd.maximum_filter(total, k), 1 / k, order=0, mode='nearest', grid_mode=True)
    step = k / (REACH * H) * .9
    for _ in range(int(1 / step) + 1):
        small = np.maximum(small, nd.grey_dilation(small, footprint=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])) - step)
    wide = nd.zoom(small, (H / small.shape[0], W / small.shape[1]), order=1, mode='nearest', grid_mode=True)[:H, :W]
    return np.clip(nd.gaussian_filter(np.maximum(wide, 0), H * .006), 0, 1)
