# Card backs made here (the clans' own were painted): the ones an event gives (godot/data/events.json: "back").
#   winter      a snowflake forged out of knives, ice on its frame, the city under the snow
#   halloween   a pumpkin in a fedora over crossed bats, the moon behind it, a graveyard below
#   alpha       Season 0's: the city's own blueprint, a drafting compass and a set of brass knuckles making its A
# Made with the emblems' parts, light and ink (render_ranks.py, render_levels.py) in a frame like the clans' backs have.
#   blender --background --factory-startup --python tools/blender/render_backs.py -- <folder> <full|look> [back]...     (none: all)
# -> card_back_<back>.png, 1060 x 1484 (they go to assets, then sync_assets; the server sends them to the game by itself).
import math
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh                                # noqa: E402
import bpy                                  # noqa: E402
import numpy as np                          # noqa: E402
from mathutils import Matrix, Vector        # noqa: E402
import develop                              # noqa: E402
import film                                 # noqa: E402
import make_sets                            # noqa: E402
import make_totems as mt                    # noqa: E402
import render_arena as ra                   # noqa: E402
import render_levels as rl                  # noqa: E402
import render_ranks as rr                   # noqa: E402
import render_veterans as rv                # noqa: E402
from make_totems import FACE_FRONT, TAU, at, ball, bolt, box, curve, gem, lathe, mat, outline, plate, ring, star, tube   # noqa: E402
from render_ranks import MOVE, blade, dark, feather, gold, light, mesh, set_stone, spin, steel, stone      # noqa: E402

mt.add = make_sets._add                     # (the sets' quick one doesn't put a part in the scene by itself)
W, H = 3.36, 4.704                          # half the card, wide and high (a card's own shape: 1060 x 1484)
SIZE = (1060, 1484)
BACKS = {}


def back(glow):
    def add(fn):
        BACKS[fn.__name__] = (fn, glow)
        return fn
    return add


# ── What's painted behind it ─────────────────────────────────────────────────

def cloud(h, w, size, seed, rows=5):
    """Soft noise, 0..1, its biggest shapes this many pixels across."""
    rng = np.random.default_rng(seed)
    out, k, all_ = np.zeros((h, w), np.float32), 1.0, 0.0
    for _ in range(rows):
        gh, gw = int(h / size) + 3, int(w / size) + 3
        g = rng.random((gh, gw)).astype(np.float32)
        y, x = np.arange(h) / size, np.arange(w) / size
        iy, ix = y.astype(int), x.astype(int)
        fy, fx = (y - iy)[:, None], (x - ix)[None]
        fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
        a, b = g[iy][:, ix], g[iy][:, ix + 1]
        c, d = g[iy + 1][:, ix], g[iy + 1][:, ix + 1]
        out += k * ((a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy)
        all_ += k
        size, k = max(2.0, size / 2), k * 0.5
    return out / all_


def ease(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lay(p, c, k):
    return p * (1 - k[..., None]) + np.array(c, np.float32) * k[..., None]


def where(h, w):
    """Every pixel's place, in the scene's own units (x to the right, z up)."""
    return np.meshgrid(np.linspace(-W, W, w, dtype=np.float32), np.linspace(H, -H, h, dtype=np.float32))


def sheet(paint, light_=0.55, y=0.55):
    """The back itself: a painting (what it's drawn over), cut to the card's shape; it's lit, but shows its own colours in the dark too."""
    h, w = 1484, 1060
    p = np.clip(paint(h, w), 0, 1).astype(np.float32) ** 1.7                # (it's painted as it's seen, and lit as light is)
    im = bpy.data.images.new("painting", w, h, float_buffer=True)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(np.concatenate([p, np.ones((h, w, 1), np.float32)], -1)[::-1].ravel())
    m = bpy.data.materials.new("Painting")
    m.use_nodes = True
    n = film.Nodes(m.node_tree)
    n.n.clear()
    t = n.new("TexImage")
    t.image, t.extension = im, "EXTEND"
    uv = n.new("UVMap")
    n.t.links.new(uv.outputs[0], t.inputs[0])
    b = n.new("BsdfPrincipled")
    b.inputs["Roughness"].default_value = 0.9
    n.put(b.inputs["Base Color"], t.outputs[0])
    n.put(b.inputs["Emission Color"], t.outputs[0])
    b.inputs["Emission Strength"].default_value = light_
    n.t.links.new(b.outputs[0], n.new("OutputMaterial").inputs[0])
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new((x, y, z)) for x, z in card(0.02)])
    layer = bm.loops.layers.uv.new("UVMap")
    for l in f.loops:
        l[layer].uv = (l.vert.co.x / W / 2 + 0.5, l.vert.co.z / H / 2 + 0.5)
    me = bpy.data.meshes.new("sheet")
    bm.to_mesh(me)
    me.materials.append(m)
    if me.polygons[0].normal.y > 0:
        me.flip_normals()
    ra.put("sheet", me)


# ── Parts ────────────────────────────────────────────────────────────────────

def card(in_, cut=0.42):
    """The card's outline, its corners cut, this far in from its edge."""
    w, h, c = W - in_, H - in_, cut - in_ * 0.41
    return [(-w + c, h), (w - c, h), (w, h - c), (w, -h + c), (w - c, -h), (-w + c, -h), (-w, -h + c), (-w, h - c)]


def band(outer, inner, y0, y1, material):
    """A flat frame between two outlines with as many corners."""
    n, v, f = len(outer), [], []
    for pts, y in ((outer, y0), (inner, y0), (inner, y1), (outer, y1)):
        v += [(x, y, z) for x, z in pts]
    for i in range(n):
        j = (i + 1) % n
        for a in range(4):
            b = (a + 1) % 4
            f.append((a * n + i, a * n + j, b * n + j, b * n + i))
    mesh(v, f, material, bevel=0.02)


def frame(metal, edge, lit, off):
    """The frame every back has: cut corners, a line of light, three bars in the corners and at its sides."""
    band(card(0.03), card(0.27), 0.0, 0.62, metal)
    outline(card(0.045), 0.040, edge, at(0, 0.0, 0))
    outline(card(0.265), 0.034, edge, at(0, 0.0, 0))
    outline(card(0.345), 0.018, lit, at(0, 0.10, 0))
    for sx in (-1, 1):
        for sz in (-1, 1):
            corner = [(sx * (W - 0.03 - x), sz * (H - 0.03 - z)) for x, z in ((0.0, 1.06), (0.0, 0.36), (0.36, 0.0), (1.12, 0.0), (0.96, 0.20), (0.46, 0.24), (0.24, 0.46), (0.20, 0.92))]
            plate(corner, 0.10, off, 0.02, at(0, -0.04, 0))
            outline(corner, 0.022, edge, at(0, -0.09, 0))
            for i in range(3):
                x = W - 1.44 - 0.17 * i
                plate([(sx * x, sz * (H - 0.07)), (sx * (x - 0.09), sz * (H - 0.07)), (sx * (x + 0.01), sz * (H - 0.225)), (sx * (x + 0.10), sz * (H - 0.225))], 0.06, lit, 0.0, at(0, -0.02, 0))
            bolt(sx * (W - 0.33), sz * (H - 0.33), -0.09, 0.050, edge)
        for i in range(4):
            z = 0.42 - 0.24 * i
            plate([(sx * (W - 0.075), z), (sx * (W - 0.075), z + 0.11), (sx * (W - 0.225), z + 0.19), (sx * (W - 0.225), z + 0.08)], 0.06, lit, 0.0, at(0, -0.02, 0))


def snow(line, thick, material, y=0.0, seed=1, matrix=None):
    """Snow lying along a line of (x, z), heaped a little unevenly."""
    rng = random.Random(seed)
    pts = curve([(x, y, z) for x, z in line], max(24, len(line) * 14))
    n = len(pts) - 1
    radii = [max(0.012, thick * min(1.0, 3.2 * min(i, n - i) / n) * (0.72 + 0.28 * math.sin(i * 0.61 + seed) + 0.25 * rng.random())) for i in range(n + 1)]
    tube([tuple(p + Vector((0, 0, r * 0.55))) for p, r in zip(pts, radii)], radii, material, 14, matrix=matrix)


def icicle(x, z, y, length, r, material, seed):
    rng = random.Random(seed)
    prof = [(0, 0.10), (r * 1.1, 0.09)]
    for i in range(1, 9):
        t = i / 9
        prof.append((r * (1 - t) ** 0.8 * (1 + 0.16 * math.sin(i * 2.3 + seed)), -length * t))
    prof.append((0, -length))
    lathe(prof, material, 20, matrix=at(x, y, z, rng.uniform(-0.04, 0.04)))


def fedora(felt, hatband, lit, place, plume=None):
    """The Shot Caller's hat (render_levels.py), to go on anybody."""
    for prof, wide in ((((0.60, 0.02), (0.80, -0.01), (1.02, -0.02), (1.22, 0.03), (1.30, 0.10), (1.30, 0.13), (1.21, 0.075), (1.02, 0.03), (0.80, 0.045), (0.60, 0.08)), True),
                       (((0.66, 0.0, 0), (0.655, 0.16, 0), (0.62, 0.42, 0.05), (0.56, 0.64, 0.16), (0.44, 0.76, 0.24), (0.24, 0.70, 0.20), (0.02, 0.60, 0.0)), False)):
        bm, rows = bmesh.new(), []
        for q in prof:
            r, z, row = q[0], q[1], []
            for j in range(96):
                a = TAU * j / 96
                front = max(0.0, -math.sin(a)) ** 2
                if wide:
                    row.append(bm.verts.new((r * 1.02 * math.cos(a), r * 0.80 * math.sin(a), z - 0.16 * front * (r - 0.6) + 0.20 * math.cos(a) ** 2 * (r - 0.6))))
                else:
                    pinch = 1.0 - q[2] * math.exp(-((abs(math.cos(a)) - 0.62) / 0.22) ** 2) * front
                    row.append(bm.verts.new((r * 1.02 * pinch * math.cos(a), r * 0.82 * pinch * math.sin(a), z + 0.10 * front * (z / 0.7))))
            rows.append(row)
        for a, b in zip(rows, rows[1:]):
            for j in range(96):
                bm.faces.new((a[j], a[(j + 1) % 96], b[(j + 1) % 96], b[j]))
        if not wide:
            bm.faces.new(rows[-1])
        mt.add(bm, felt, "Body", 0.0, True, place)
    oval = place @ Matrix.Diagonal((1.02, 0.82, 1, 1))
    lathe([(0.662, 0.05), (0.682, 0.06), (0.676, 0.20), (0.654, 0.21)], hatband, 72, matrix=oval)
    lathe([(0.684, 0.055), (0.692, 0.065), (0.684, 0.075)], lit, 72, matrix=oval)
    if plume:
        feather(1.0, 0.26, 0.03, plume[0], plume[1], place @ MOVE((0.56, -0.24, 0.10)) @ spin(0.55), 0.16, 3, 2)


def far_off(pts, inside=False):
    """How far each of x, z is from an outline: under 0 inside it."""
    def of(x, z):
        d, odd = np.full(x.shape, 1e9), np.zeros(x.shape, bool)
        for (ax, az), (bx, bz) in zip(pts, pts[1:] + pts[:1]):
            ex, ez = bx - ax, bz - az
            t = np.clip(((x - ax) * ex + (z - az) * ez) / max(1e-9, ex * ex + ez * ez), 0, 1)
            d = np.minimum(d, np.hypot(x - ax - t * ex, z - az - t * ez))
            odd ^= ((az > z) != (bz > z)) & (x < (bx - ax) * (z - az) / (bz - az if bz != az else 1e-9) + ax)
        return np.where(odd, -d, d)
    return of


def pumpkin(skin, flesh, fire, stem, place, holes, ribs=9, r=1.0, squash=0.82):
    """A jack-o'-lantern: its face (outlines of x, z) cut right into it, the candle's light in the holes."""
    cols, rows = 720, 400
    u = np.linspace(0, TAU, cols, endpoint=False)
    t = np.linspace(0.02, math.pi - 0.02, rows)
    u, t = np.meshgrid(u, t)
    rib = np.abs(np.cos(u * ribs / 2 + 0.35)) ** 0.75                           # (0 in the creases)
    out = r * (0.80 + 0.20 * rib) * (1 + 0.012 * np.sin(u * 47 + 3 * np.sin(t * 3)))
    dip = 0.26 * np.exp(-(t / 0.34) ** 2) + 0.16 * np.exp(-((math.pi - t) / 0.32) ** 2)
    x, y = out * np.sin(t) ** 0.86 * np.cos(u), out * np.sin(t) ** 0.86 * np.sin(u)
    z = out * squash * np.cos(t) * (1 - dip) / 1.0
    d = np.min([far_off(h)(x, z) for h in holes], 0)
    d = np.where(y < -0.1, d, 1.0)

    # Cut along the outline itself, not along the mesh's squares (their steps showed): the skin outside it, the light inside
    # it and further in, and the wall between the two
    def spot(a, deep):
        k = 0.80 if deep else 1.0
        if len(a) == 2:
            return float(x[a]) * k, float(y[a]) * k, float(z[a]) * (0.97 if deep else 1.0)
        p, q = a[:2], a[2:]
        s = float(d[p] / (d[p] - d[q]))
        return tuple(float(g[p] + (g[q] - g[p]) * s) * (k if n < 2 else 0.97 if deep else 1.0) for n, g in enumerate((x, y, z)))
    meshes = [(bmesh.new(), {}) for _ in range(3)]

    def face(n, corners):
        b, seen = meshes[n]
        f = []
        for a, deep in corners:
            if (a, deep) not in seen:
                seen[a, deep] = b.verts.new(spot(a, deep))
            if seen[a, deep] not in f:
                f.append(seen[a, deep])
        if len(f) > 2:
            b.faces.new(f)
    out_ = d >= 0
    for i in range(rows - 1):
        for j in range(cols):
            q = (i, j), (i, (j + 1) % cols), (i + 1, (j + 1) % cols), (i + 1, j)
            o = [bool(out_[a]) for a in q]
            if all(o):
                face(0, [(a, False) for a in q])
            elif not any(o):
                face(2, [(a, True) for a in q])
            else:
                sides, cut = ([], []), []
                for n in range(4):
                    a, b_ = q[n], q[(n + 1) % 4]
                    sides[0 if o[n] else 1].append(a)
                    if o[n] != o[(n + 1) % 4]:
                        c = min(a, b_) + max(a, b_)      # (one point for both squares it's between)
                        sides[0].append(c)
                        sides[1].append(c)
                        cut.append(c)
                face(0, [(a, False) for a in sides[0]])
                face(2, [(a, True) for a in sides[1]])
                for a, b_ in zip(cut[::2], cut[1::2]):
                    face(1, [(a, False), (b_, False), (b_, True), (a, True)])
    for (b, _), m in zip(meshes, (skin, flesh, fire)):
        bmesh.ops.recalc_face_normals(b, faces=b.faces)
        mt.add(b, m, "Body", 0.0, True, place)
    path = curve([(0, 0, 0.50 * r), (0.02, -0.02, 0.78 * r), (0.10, -0.05, 0.98 * r), (0.26, -0.08, 1.08 * r)], 20)
    if stem:
        tube([tuple(p) for p in path], [0.15 - 0.004 * i for i in range(21)], stem, 9, matrix=place)


def flat(shape, material, y, matrix=None, thick=0.04):
    plate(shape, thick, material, 0.0, at(0, y, 0) @ (matrix or Matrix.Identity(4)))


def bat_shape(k=1.0):
    half = [(0.0, 0.10), (0.05, 0.20), (0.09, 0.10), (0.16, 0.12), (0.30, 0.30), (0.62, 0.36), (1.0, 0.14), (0.80, 0.10), (0.66, -0.06), (0.52, 0.02), (0.38, -0.12), (0.24, -0.02), (0.10, -0.14), (0.0, -0.26)]
    return [(x * k, z * k) for x, z in half] + [(-x * k, z * k) for x, z in reversed(half[1:-1])]


def towers(rng, wall, windows, y, low, high, wide, foot, top=None, lamps=0.3, edge=None):
    """A street of them across the card; top: what's lying on their roofs. windows: what's lit in them."""
    x = -W - 0.1
    while x < W + 0.1:
        w = rng.uniform(*wide)
        z = foot + rng.uniform(low, high)
        shape = [(x, foot), (x, z), (x + w, z), (x + w, foot)]
        if rng.random() < 0.35:      # (stepped)
            shape = [(x, foot), (x, z - 0.3), (x + w * 0.2, z - 0.3), (x + w * 0.2, z), (x + w * 0.8, z), (x + w * 0.8, z - 0.3), (x + w, z - 0.3), (x + w, foot)]
        flat(shape, wall, y)
        if edge:
            outline(shape, 0.012, edge, at(0, y - 0.03, 0))
        if rng.random() < 0.5:       # a water tank, or a mast
            c = x + w * rng.uniform(0.3, 0.7)
            if rng.random() < 0.5:
                flat([(c - 0.09, z), (c - 0.09, z + 0.20), (c, z + 0.29), (c + 0.09, z + 0.20), (c + 0.09, z)], wall, y)
            else:
                flat([(c - 0.012, z), (c - 0.006, z + 0.42), (c + 0.006, z + 0.42), (c + 0.012, z)], wall, y)
        n, m = max(2, int(w / 0.15)), int((z - foot - 0.5) / 0.20)
        for i in range(n):
            for j in range(m):
                if rng.random() < lamps:
                    a, b = x + (i + 0.5) * w / n, foot + 0.30 + j * 0.20
                    flat([(a - 0.030, b), (a - 0.030, b + 0.085), (a + 0.030, b + 0.085), (a + 0.030, b)], rng.choice(windows), y - 0.03, thick=0.02)
        if top:
            lo, hi = (x + w * 0.2, x + w * 0.8) if len(shape) == 8 else (x, x + w)
            tube([(lo, y - 0.02, z + 0.005), ((lo + hi) / 2, y - 0.02, z + 0.03), (hi, y - 0.02, z + 0.005)], [0.030, 0.050, 0.030], top, 10)
        x += w + rng.uniform(-0.02, 0.05)


# ── The backs ────────────────────────────────────────────────────────────────

@back("5cc4ff")
def winter():
    st = steel("Knife", (0.62, 0.72, 0.84), 0.14)
    blue = steel("KnifeBlue", (0.16, 0.32, 0.56), 0.20)
    metal = steel("Frame", (0.085, 0.130, 0.210), 0.26)
    off = dark("FrameDark", (0.030, 0.045, 0.075), 0.35)
    ice = mat("Ice", (0.30, 0.56, 0.80), 0.0, 0.10, (0.20, 0.52, 0.85), 0.16, kind="lacquer")
    pale = mat("IcePale", (0.55, 0.76, 0.92), 0.0, 0.14, (0.32, 0.62, 0.90), 0.16, kind="lacquer")
    white = mat("SnowWhite", (0.62, 0.71, 0.82), 0.0, 0.9, (0.35, 0.52, 0.80), 0.10, kind="plain")
    lit = light("Cold", (0.16, 0.66, 1.0), 2.6)
    sapphire = stone("Sapphire", (0.004, 0.030, 0.16), (0.012, 0.12, 0.46), (0.05, 0.38, 0.95), (0.62, 0.90, 1.0))
    wall, nearer = mat("NightWall", (0.012, 0.026, 0.060), 0.0, 0.7, kind="plain"), mat("NearWall", (0.006, 0.013, 0.032), 0.0, 0.7, kind="plain")
    warm, dim = light("WindowWarm", (1.0, 0.60, 0.20), 1.7), light("WindowDim", (0.30, 0.62, 1.0), 0.7)

    def night(h, w):
        x, z = where(h, w)
        up = (z + H) / (2 * H)
        p = np.zeros((h, w, 3), np.float32) + np.array((0.010, 0.026, 0.075), np.float32)
        p = lay(p, (0.030, 0.095, 0.210), ease(0.75 - up, 0.0, 0.6))
        n, f = cloud(h, w, 420, 3), cloud(h, w, 60, 5)
        for c, mid, seed, much in (((0.03, 0.42, 0.50), 2.55, 11, 0.85), ((0.05, 0.62, 0.46), 1.55, 17, 0.60), ((0.22, 0.20, 0.72), 3.45, 23, 0.62)):    # curtains of light, over the roofs
            wave = mid + 0.62 * np.sin(x * 1.1 + seed) + 1.5 * (cloud(h, w, 520, seed) - 0.5) + 0.25 * np.sin(x * 3.1 + seed * 2)
            above = z - wave
            veil = ease(above, -0.10, 0.06) * np.exp(-np.maximum(above, 0) * 0.85) * (0.45 + 0.75 * cloud(h, w, 34, seed + 1, 2)[h // 2][None])
            p = p + np.array(c, np.float32) * (veil * much)[..., None]
        d = np.hypot(x, z)
        p = p + np.array((0.05, 0.24, 0.42), np.float32) * (np.exp(-(d / 2.3) ** 2) * (0.75 + 0.5 * n))[..., None]
        ray = 0.5 + 0.5 * np.cos(np.arctan2(x, z) * 24)
        p = p + np.array((0.03, 0.11, 0.18), np.float32) * (ease(ray, 0.55, 0.9) * np.exp(-(d / 3.4) ** 2))[..., None]
        rng = np.random.default_rng(4)
        for _ in range(150):                                                    # stars, up where it's dark
            a, b = int(rng.uniform(0, h * 0.62)), int(rng.uniform(0, w))
            p[a:a + 2, b:b + 2] += rng.uniform(0.15, 0.8)
        return p * (0.86 + 0.28 * f)[..., None]
    sheet(night, 0.62)
    rng = random.Random(9)
    towers(rng, wall, [warm, dim], 0.46, 1.10, 2.15, (0.44, 0.80), -H + 0.2, white, 0.26)
    towers(rng, nearer, [warm, warm, dim], 0.36, 0.45, 1.20, (0.55, 0.95), -H + 0.2, white, 0.32)
    # The snowflake: six knives out from a stone, their guards and side blades its branches
    ring(1.86, 0.085, metal, at(0, 0.14, 0), steps=120, sides=12)
    ring(1.86, 0.020, lit, at(0, 0.04, 0), steps=120, sides=8)
    ring(2.02, 0.022, st, at(0, 0.16, 0), steps=120, sides=8)
    for i in range(48):
        a = TAU * (i + 0.5) / 48
        ball(0.026, st, spin(a) @ MOVE((0, 0.05, 1.86)))
    for i in range(6):
        m = spin(TAU * i / 6)
        q = m @ spin(TAU / 12)
        blade([(0, 0.30), (0, 0.95), (0, 1.40), (0, 1.72)], [0.05, 0.17, 0.12, 0.0], 0.07, blue, q @ at(0, 0.02, 0))        # between them
        gem([(0, 1.42), (0.10, 1.16), (0, 0.90), (-0.10, 1.16)], 0.16, ice, (0, 1.16), q @ at(0, -0.06, 0))
        blade([(0, 0.55), (0, 1.10), (0, 1.95), (0, 2.34), (0, 2.74)], [0.105, 0.135, 0.150, 0.115, 0.0], 0.11, st, m @ at(0, -0.12, 0))
        blade([(0, 0.62), (0, 1.90)], [0.022, 0.012], 0.03, off, m @ at(0, -0.225, 0))
        for z, l, w in ((0.92, 0.52, 0.085), (1.36, 0.74, 0.105), (1.80, 0.56, 0.085), (2.18, 0.30, 0.060)):                  # its branches
            for s in (-1, 1):
                b = m @ MOVE((s * 0.06, -0.10, z)) @ spin(s * 1.02)
                blade([(0, 0), (0, l * 0.35), (0, l * 0.72), (0, l)], [0.035, w, w * 0.72, 0.0], 0.055, st if z != 1.36 else pale, b)
        ring(0.115, 0.034, metal, m @ at(0, -0.14, 0.60), steps=30, sides=10)
        gem([(0, 0.18), (0.075, 0), (0, -0.18), (-0.075, 0)], 0.15, lit, matrix=m @ at(0, -0.26, 1.56))
        ball(0.050, pale, m @ at(0, -0.10, 2.76))
    lathe([(0, 0.24), (0.58, 0.22), (0.66, 0.12), (0.66, -0.1), (0, -0.1)], metal, 6, False, FACE_FRONT)
    for i in range(6):
        a = TAU * i / 6 + TAU / 12
        ball(0.048, st, spin(a) @ MOVE((0, -0.22, 0.53)))
    set_stone(0.38, sapphire, st, at(0, -0.32, 0), 6, 8)
    # The frame, with the winter on it
    frame(metal, st, lit, off)
    for i, (x, l) in enumerate(((-2.62, 0.52), (-2.38, 0.88), (-2.16, 0.46), (-1.80, 0.66), (-1.56, 0.34), (-1.02, 0.44), (-0.70, 0.30), (-0.30, 0.52), (0.02, 0.30), (0.46, 0.42), (0.92, 0.30), (1.30, 0.50),
                                (1.62, 0.78), (1.86, 0.44), (2.14, 0.96), (2.40, 0.58), (2.62, 0.72))):
        icicle(x, H - 0.28, 0.02, l, 0.052 + 0.030 * l, ice if i % 3 else pale, i)
    for s in (-1, 1):
        icicle(s * 2.90, H - 0.62, 0.0, 0.62, 0.062, ice, 31 + s)
    snow([(-W + 0.44, -H + 0.27), (-1.9, -H + 0.32), (-0.6, -H + 0.25), (0.7, -H + 0.30), (2.0, -H + 0.27), (W - 0.44, -H + 0.31)], 0.150, white, 0.02, 3)
    snow([(-W + 0.42, H - 0.03), (-1.8, H - 0.05), (-0.9, H - 0.04)], 0.085, white, 0.16, 5)
    snow([(0.6, H - 0.05), (1.7, H - 0.04), (W - 0.40, H - 0.03)], 0.080, white, 0.16, 8)
    snow([(1.86 * math.sin(a), 1.86 * math.cos(a)) for a in (-0.42, -0.24, -0.09)], 0.075, white, 0.10, 2)
    snow([(1.86 * math.sin(a), 1.86 * math.cos(a)) for a in (0.12, 0.27, 0.40)], 0.070, white, 0.10, 6)
    for i in range(120):                                                       # it's still coming down
        x, z = rng.uniform(-W + 0.45, W - 0.45), rng.uniform(-H + 0.5, H - 0.7)
        if math.hypot(x, z) > 0.9:
            ball(rng.choice((0.014, 0.018, 0.024, 0.034)), white, at(x, rng.uniform(-0.35, 0.40), z))


@back("ff7a1e")
def halloween():
    metal = steel("Frame", (0.070, 0.048, 0.095), 0.30)
    edge = gold("FrameEdge", (0.92, 0.44, 0.12), 0.24)
    off = dark("FrameDark", (0.036, 0.020, 0.050), 0.4)
    lit = light("Ember", (1.0, 0.30, 0.02), 2.8)
    skin = mat("PumpkinSkin", (0.66, 0.145, 0.010), 0.0, 0.34, kind="lacquer")
    flesh = mat("PumpkinFlesh", (0.95, 0.42, 0.06), 0.0, 0.5, (1.0, 0.36, 0.03), 0.9, kind="plain")
    fire = light("Candle", (1.0, 0.52, 0.08), 3.6)
    felt, hatband = mat("HatFelt", (0.030, 0.022, 0.040), 0.0, 0.85, kind="cloth"), mat("HatBand", (0.34, 0.03, 0.60), 0.0, 0.4, kind="lacquer")
    violet = light("Violet", (0.55, 0.10, 1.0), 2.0)
    st = steel("NailSteel", (0.50, 0.50, 0.56), 0.22)
    wood, tape = mat("BatWood", (0.40, 0.19, 0.075), 0.0, 0.45, kind="wood"), mat("BatTape", (0.030, 0.026, 0.034), 0.0, 0.7, kind="leather")
    tooth = gold("Tooth", (1.0, 0.66, 0.20), 0.14)
    black = mat("Shade", (0.012, 0.007, 0.020), 0.0, 0.8, kind="plain")
    farther = mat("ShadeFar", (0.050, 0.022, 0.075), 0.0, 0.8, kind="plain")
    lamp = light("Lamp", (1.0, 0.50, 0.10), 1.8)
    rng = random.Random(13)

    def night(h, w):
        x, z = where(h, w)
        up = (z + H) / (2 * H)
        p = np.zeros((h, w, 3), np.float32) + np.array((0.030, 0.010, 0.062), np.float32)
        p = lay(p, (0.120, 0.030, 0.170), ease(0.72 - up, 0.0, 0.5))
        p = lay(p, (0.330, 0.075, 0.120), ease(0.34 - up, 0.0, 0.34) * 0.80)
        big, mid, fine = cloud(h, w, 380, 2), cloud(h, w, 150, 7), cloud(h, w, 40, 9)
        d = np.hypot(x, z - 0.55)
        moon = ease(-d, -2.62, -2.585)
        face = 0.74 + 0.36 * mid - 0.30 * ease(cloud(h, w, 230, 31), 0.50, 0.66) - 0.22 * ease(cloud(h, w, 90, 41), 0.56, 0.70)
        p = p + np.array((0.50, 0.15, 0.10), np.float32) * (np.exp(-np.maximum(d - 2.55, 0) * 1.7) * (1 - moon) * 0.80)[..., None]
        p = p * (1 - moon[..., None]) + np.array((1.00, 0.56, 0.17), np.float32) * (moon * face * (0.62 + 0.38 * ease(z, -2.2, 2.6)))[..., None]
        s = cloud(h, w, 300, 51)[:, ::2]                                        # clouds, blown across it
        s = np.repeat(s, 2, 1)[:, :w]
        s = ease(s + 0.10 * (fine - 0.5), 0.52, 0.66) * ease(np.abs(z - 0.4), 3.4, 0.8)
        p = lay(p, (0.075, 0.022, 0.095), s * 0.80)
        mist = ease(-3.0 - z + 1.1 * (big - 0.5) + 0.5 * (mid - 0.5), 0.0, 1.2)
        return lay(p, (0.30, 0.130, 0.330), mist * 0.55) * (0.88 + 0.24 * fine)[..., None]
    sheet(night, 0.66)
    towers(rng, farther, [lamp], 0.48, 0.55, 1.25, (0.40, 0.72), -H + 0.75, None, 0.10)
    # The graveyard: a hill, stones, a fence, two dead trees
    hill = [(-W, -H)] + [(-W + 2 * W * i / 40, -H + 0.86 + 0.20 * math.sin(i * 0.31 + 1.0) + 0.05 * math.sin(i * 1.3)) for i in range(41)] + [(W, -H)]
    flat(hill, black, 0.30)
    for x, z, k, lean, kind in ((-2.42, -3.88, 1.0, -0.12, 0), (-1.52, -3.82, 0.82, 0.08, 1), (1.46, -3.98, 0.86, -0.06, 0), (2.38, -3.80, 1.05, 0.12, 1), (-0.52, -3.96, 0.62, 0.10, 0), (0.50, -4.02, 0.66, -0.10, 0)):
        m = at(x, 0.24, z, lean, k)
        if kind:
            shape = [(-0.09, -0.3), (-0.09, 0.42), (-0.30, 0.42), (-0.30, 0.60), (-0.09, 0.60), (-0.09, 0.86), (0.09, 0.86), (0.09, 0.60), (0.30, 0.60), (0.30, 0.42), (0.09, 0.42), (0.09, -0.3)]
        else:
            shape = [(-0.28, -0.3), (-0.28, 0.42)] + [(-0.28 * math.cos(math.pi * i / 10), 0.42 + 0.26 * math.sin(math.pi * i / 10)) for i in range(1, 10)] + [(0.28, 0.42), (0.28, -0.3)]
        plate(shape, 0.12, farther, 0.012, m)
        outline(shape, 0.016, edge, m @ at(0, -0.06, 0))
    for s in (False, True):
        m = at(0, 0.34, 0, flip=s)

        def limb(a, turn, length, r, left):
            path, p, d = [a], Vector(a), turn
            for i in range(6):
                d += rng.uniform(-0.28, 0.28)
                p = p + Vector((math.sin(d) * length / 6, 0, math.cos(d) * length / 6))
                path.append(tuple(p))
            tube(path, [r * (1 - 0.11 * i) for i in range(7)], black, 8, matrix=m)
            if left:
                for j in (2, 4, 5, 6):
                    limb(path[j], d + rng.choice((-1, 1)) * rng.uniform(0.5, 1.0), length * rng.uniform(0.42, 0.66), r * (1 - 0.11 * j) * 0.72, left - 1)
        limb((2.72, 0, -4.1), -0.10, 2.7, 0.135, 3)
    for x, z, k, a in ((-2.35, 3.25, 0.52, 0.20), (2.10, 3.62, 0.40, -0.25), (2.55, 2.55, 0.30, 0.15), (-1.55, 3.90, 0.26, -0.1), (-2.75, 1.95, 0.24, 0.3), (0.62, 3.95, 0.22, 0.1), (2.86, 0.72, 0.24, -0.2)):
        flat(bat_shape(k), black, 0.26, at(x, 0, z, a))
    # Two bats crossed behind it, nails in them
    for s, seed in ((False, 3), (True, 4)):
        rl.bat(wood, tape, st, 13, True, s, 0.10, seed)
    # The pumpkin
    k = 1.0
    eye = [(0.17, 0.10), (0.66, 0.40), (0.60, 0.07), (0.38, 0.02)]
    grin = [(-0.80, -0.02), (-0.62, -0.17), (-0.54, -0.10), (-0.44, -0.25), (-0.27, -0.28), (-0.24, -0.17), (-0.09, -0.18), (-0.07, -0.31), (0.10, -0.31), (0.12, -0.19), (0.27, -0.18), (0.30, -0.28), (0.46, -0.24),
            (0.55, -0.10), (0.63, -0.17), (0.80, -0.02), (0.68, -0.34), (0.50, -0.50), (0.38, -0.53), (0.35, -0.42), (0.20, -0.44), (0.18, -0.58), (-0.16, -0.58), (-0.19, -0.44), (-0.34, -0.42), (-0.37, -0.53), (-0.50, -0.50), (-0.68, -0.34)]
    holes = [eye, [(-x, z) for x, z in reversed(eye)], [(0.0, 0.08), (0.09, -0.07), (0.03, -0.055), (0.0, -0.08), (-0.03, -0.055), (-0.09, -0.07)], grin]
    body = at(0, -0.42, -0.30, 0.0, 1.62 * k)
    pumpkin(skin, flesh, fire, None, body, holes)
    plate([(0.175, -0.435), (0.352, -0.415), (0.345, -0.30), (0.185, -0.295)], 0.10, tooth, 0.02, body @ at(0.0, -0.80, 0.055, 0, 0.98))       # one gold tooth
    fedora(felt, hatband, violet, MOVE((0.10, -0.52, 0.86)) @ spin(0.13) @ spin(-0.26, "X") @ Matrix.Scale(1.30, 4), (hatband, st))
    frame(metal, edge, lit, off)
    for i in range(46):                                                        # sparks going up
        x, z = rng.uniform(-W + 0.45, W - 0.45), rng.uniform(-H + 0.6, H - 0.7)
        if math.hypot(x, z) > 1.9:
            ball(rng.choice((0.010, 0.015, 0.021)), lit, at(x, rng.uniform(-0.2, 0.3), z))


@back("5fa8ff")
def alpha():
    metal = steel("Frame", (0.060, 0.100, 0.190), 0.26)
    st = steel("Bright", (0.62, 0.68, 0.76), 0.14)
    off = dark("FrameDark", (0.020, 0.040, 0.085), 0.35)
    g, old = gold("AlphaGold", (1.0, 0.62, 0.19), 0.13), gold("AlphaOld", (0.72, 0.38, 0.10), 0.24)
    lit = light("Plan", (0.20, 0.62, 1.0), 2.6)
    warm = light("Neon", (1.0, 0.16, 0.10), 3.0)
    navy = mat("Navy", (0.012, 0.040, 0.115), 0.1, 0.35, kind="lacquer")
    wood, lead = mat("Pencil", (0.80, 0.36, 0.03), 0.0, 0.35, kind="lacquer"), mat("Lead", (0.03, 0.03, 0.035), 0.3, 0.4, kind="plain")
    ruby = stone("Ruby", (0.10, 0.0, 0.006), (0.40, 0.006, 0.02), (0.90, 0.05, 0.06), (1.0, 0.62, 0.55))

    def plan(h, w):
        x, z = where(h, w)
        f, big = cloud(h, w, 14, 3, 3), cloud(h, w, 420, 5)
        p = np.zeros((h, w, 3), np.float32) + np.array((0.020, 0.105, 0.300), np.float32)
        p = lay(p, (0.045, 0.200, 0.470), np.exp(-(np.hypot(x, z) / 3.1) ** 2) * 0.9)
        p = p * (0.80 + 0.26 * big + 0.16 * f)[..., None]
        px = 2 * W / w
        chalk = np.zeros((h, w), np.float32)

        def ink(d, k, wide=1.0):                                               # a line this many pixels wide, where d is 0
            nonlocal chalk
            chalk = np.maximum(chalk, k * np.clip(1.1 * wide - np.abs(d) / px, 0, 1))
        near = lambda v, s: (v + s / 2) % s - s / 2                            # noqa: E731
        for s, k in ((0.12, 0.10), (0.60, 0.24)):
            ink(near(x, s), k)
            ink(near(z, s), k)
        r, a = np.hypot(x, z), np.arctan2(x, z)
        for q, k, dash in ((2.62, 0.55, 0), (2.74, 0.30, 0), (3.02, 0.36, 46), (1.12, 0.30, 0)):
            ink(np.where((a * dash / TAU) % 1 < 0.55, r - q, 9.0) if dash else r - q, k, 1.3)
        turn = near(np.degrees(a), 5.0) / 180 * math.pi * r                     # degrees round it
        ink(np.where((r > 2.62) & (r < 2.74), turn, 9.0), 0.5)
        ink(np.where((r > 2.62) & (r < 2.86), near(np.degrees(a), 30.0) / 180 * math.pi * r, 9.0), 0.75, 1.4)
        for t in (0.0, math.pi / 2, math.pi / 6, -math.pi / 6, math.pi / 3, -math.pi / 3):
            u, v = x * math.sin(t) + z * math.cos(t), x * math.cos(t) - z * math.sin(t)
            ink(np.where((u % 0.42 < 0.26) | ((u % 0.42 > 0.31) & (u % 0.42 < 0.36)), v, 9.0), 0.34 if t in (0.0, math.pi / 2) else 0.20)
        # the city, as it was drawn: front elevations, with their floors and what they measure
        rng = random.Random(5)
        for foot, up, much in ((-H + 0.62, 1.0, 1.0), (H - 0.62, -1.0, 0.75)):
            q = -W + 0.55
            while q < W - 0.62:
                b, t = rng.uniform(0.34, 0.62), rng.uniform(0.45, 1.25)
                b = min(b, W - 0.55 - q)
                zz = (z - foot) * up
                in_x, in_z = (x > q) & (x < q + b), (zz > 0) & (zz < t)
                ink(np.where(in_z, np.minimum(np.abs(x - q), np.abs(x - q - b)), 9.0), 0.80 * much, 1.3)
                ink(np.where(in_x, zz - t, 9.0), 0.80 * much, 1.3)
                ink(np.where(in_x & in_z & (zz > 0.10), near(zz, 0.13), 9.0), 0.24 * much)
                n = max(2, int(b / 0.13))
                ink(np.where(in_z & in_x & (zz > 0.10), near(x - q, b / n), 9.0), 0.20 * much)
                if rng.random() < 0.55:
                    c, m = q + b * rng.uniform(0.3, 0.7), rng.uniform(0.18, 0.42)
                    ink(np.where((zz > t) & (zz < t + m), x - c, 9.0), 0.7 * much, 1.2)
                    ink(np.where(np.abs(x - c) < 0.07, zz - t - m * 0.55, 9.0), 0.55 * much)
                q += b + rng.uniform(0.0, 0.07)
            ink(z - foot, 0.85 * much, 1.6)
            mark = foot - up * 0.12
            ink(np.where(np.abs(x) < W - 0.62, z - mark, 9.0), 0.5 * much)
            ink(np.where((np.abs(z - mark) < 0.05), near(x, 0.60) - 0.4 * (z - mark), 9.0), 0.7 * much, 1.3)
        crease = np.exp(-(np.abs(x - 1.12 + 0.02 * np.sin(z * 4)) / 0.016) ** 1.4) + np.exp(-(np.abs(x + 1.12 + 0.02 * np.sin(z * 3)) / 0.016) ** 1.4) + np.exp(-(np.abs(z - 0.02 * np.sin(x * 4)) / 0.016) ** 1.4)
        p = lay(p, (0.78, 0.90, 1.0), chalk * (0.72 + 0.28 * cloud(h, w, 9, 8, 2)))
        p = lay(p, (0.30, 0.50, 0.78), np.clip(crease, 0, 1) * 0.30 * cloud(h, w, 26, 21, 3))
        return p
    sheet(plan, 0.60)
    # The plate behind it: navy enamel in a gold rim, its laurels
    lathe([(0, 0.10), (1.86, 0.10), (1.90, 0.02), (1.90, -0.10), (0, -0.10)], navy, 120, matrix=at(0, 0.22, 0) @ FACE_FRONT)
    ring(1.90, 0.105, old, at(0, 0.14, 0), steps=120, sides=14)
    ring(1.90, 0.030, g, at(0, 0.025, 0), steps=120, sides=8)
    ring(1.66, 0.020, lit, at(0, 0.10, 0), steps=120, sides=8)
    for i in range(60):
        a = TAU * i / 60
        tube([(1.72 * math.sin(a), 0.105, 1.72 * math.cos(a)), ((1.78 if i % 5 else 1.795) * math.sin(a), 0.105, (1.78 if i % 5 else 1.795) * math.cos(a))], [0.010 if i % 5 else 0.018] * 2, g, 6, False)
    for i in range(24):
        a = TAU * (i + 0.5) / 24
        ball(0.040, g, spin(a) @ MOVE((0, 0.045, 1.90)), scale=(1, 0.7, 1))
    # Crossed behind it: a steel rule, and what doesn't go by any plan
    rule = at(0, 0.34, -0.10) @ spin(-0.80)
    box((0.62, 0.07, 6.1), st, 0.012, rule)
    for i in range(1, 61):
        z = -3.05 + 0.1 * i
        deep = 0.26 if i % 10 == 0 else 0.18 if i % 5 == 0 else 0.11
        box((deep, 0.02, 0.018), lead, 0.0, rule @ MOVE((-0.30 + deep / 2, -0.040, z)))
    for z in (-2.80, 2.80):
        lathe([(0, 0.004), (0.10, 0.004), (0.10, -0.01), (0, -0.01)], navy, 24, matrix=rule @ at(0.06, -0.036, z) @ FACE_FRONT)
    bar_ = mat("Crowbar", (0.62, 0.030, 0.022), 0.35, 0.35, kind="paint")
    m = at(0, 0.52, -0.10) @ spin(0.80)
    path = curve([(0, 0, -2.95), (0, 0, -1.2), (0, 0, 0.6), (0, 0, 2.35), (0.06, 0, 2.70), (0.32, 0, 2.98), (0.62, 0, 2.93), (0.84, 0, 2.66)], 60)
    tube([tuple(p) for p in path], [0.185] * (len(path) - 6) + [0.18, 0.175, 0.165, 0.15, 0.13, 0.11], bar_, 6, matrix=m)
    blade([(0, -2.88), (0, -3.04), (0, -3.24)], [0.18, 0.25, 0.23], 0.09, st, m)
    for z in (-1.9, 1.95):
        ring(0.19, 0.030, st, m @ at(0, 0, z) @ FACE_FRONT, steps=24, sides=8)
    # The compass: the A's two legs, one a needle, one a pencil, on a big hinge
    top = 2.36
    for s in (-1, 1):
        m = at(0, -0.30 - 0.03 * s, top) @ spin(math.pi - s * 0.375)            # (down and out from the hinge)
        tube([(0, 0, 0.05), (0, 0, 0.55), (0, 0, 1.6), (0, 0, 2.70)], [0.16, 0.200, 0.170, 0.125], g, 28, matrix=m)
        for z in (0.62, 0.72, 2.50, 2.60):
            ring(0.195 if z < 1 else 0.150, 0.030, old, m @ at(0, 0, z) @ FACE_FRONT, steps=30, sides=8)
        plate([(-0.062, 0.90), (0.062, 0.90), (0.045, 2.34), (-0.045, 2.34)], 0.08, off, 0.008, m @ (at(0, -0.155, 0)))
        tube([(0, -0.205, 0.97), (0, -0.195, 2.27)], [0.022, 0.018], warm, 8, matrix=m)
        lathe([(0, 2.66), (0.165, 2.68), (0.175, 2.78), (0.175, 2.94), (0.150, 3.02), (0, 3.02)], st, 32, matrix=m)
        for i in range(20):
            a = TAU * i / 20
            box((0.018, 0.018, 0.17), old, 0.0, m @ MOVE((0.176 * math.cos(a), 0.176 * math.sin(a), 2.86)))
        if s < 0:
            lathe([(0, 3.0), (0.085, 3.0), (0.070, 3.40), (0.030, 3.80), (0.0, 4.16)], st, 24, matrix=m)
        else:
            tube([(0, 0, 3.0), (0, 0, 3.62)], [0.112, 0.112], wood, 6, False, m)
            lathe([(0.108, 3.60), (0.042, 3.93), (0, 3.93)], mat("PencilWood", (0.72, 0.50, 0.28), 0.0, 0.6, kind="wood"), 24, matrix=m)
            lathe([(0.044, 3.92), (0.0, 4.14)], lead, 16, matrix=m)
    lathe([(0, 0.30), (0.33, 0.28), (0.40, 0.20), (0.40, -0.22), (0, -0.22)], old, 48, matrix=at(0, -0.30, top) @ FACE_FRONT)
    set_stone(0.225, ruby, g, at(0, -0.60, top), 6, 8)
    tube([(0, -0.30, top + 0.32), (0, -0.30, top + 0.78)], [0.085, 0.085], st, 20)
    for i in range(6):
        ring(0.090, 0.018, old, at(0, -0.30, top + 0.42 + 0.055 * i) @ FACE_FRONT, steps=24, sides=6)
    ball(0.11, g, at(0, -0.30, top + 0.82))
    # Brass knuckles, the A's bar
    z = -0.52
    for i in range(4):
        x = (i - 1.5) * 0.46
        up = 0.05 * (1 - abs(i - 1.5) / 1.5)
        ring(0.205, 0.095, g, at(x, -0.62, z + up + 0.10), steps=44, sides=16, flat=1.1)
        ball(0.115, g, at(x, -0.62, z + up + 0.375), scale=(1.25, 1.0, 0.72))
    bar = curve([(-1.02, -0.62, z - 0.12), (-0.62, -0.62, z - 0.30), (0, -0.62, z - 0.36), (0.62, -0.62, z - 0.30), (1.02, -0.62, z - 0.12)], 30)
    tube([tuple(p) for p in bar], [0.10 + 0.03 * math.sin(math.pi * i / 30) for i in range(31)], g, 16)
    for s in (-1, 1):
        ball(0.10, g, at(s * 1.02, -0.62, z - 0.12))
    # Its plate: which season
    m = at(0, -0.46, -3.02)
    shape = [(-1.62, 0.40), (1.62, 0.40), (2.00, 0.0), (1.62, -0.40), (-1.62, -0.40), (-2.00, 0.0)]
    plate(shape, 0.18, navy, 0.03, m)
    outline(shape, 0.050, g, m @ at(0, -0.09, 0))
    for s, word in ((-1, "SEASON"), (1, "ZERO")):
        rl.words(word, 0.0, 0.02, 0.0, mat("Letters", (1.0, 0.86, 0.58), 0.0, 0.35, (1.0, 0.80, 0.45), 0.40, kind="plain"), m @ at((-0.62 if s < 0 else 0.90) - 0.04, -0.12, 0.0), 0.44)
    for s in (-1, 1):
        plate(star(5, 0.115, 0.050), 0.05, g, 0.008, m @ at(s * 1.72, -0.11, -0.01))
    frame(metal, st, lit, off)


# ── Photographed ─────────────────────────────────────────────────────────────

def shoot(name, out, quick):
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    fn, glow = BACKS[name]
    random.seed(7)
    mt.own_place.count = 0
    fn()
    for m in bpy.data.materials:
        if "spec" in m:
            rv.dressed(m)
    rr.window(glow)
    ra.cycles(48 if quick else 200)
    sc = bpy.context.scene
    v = bpy.context.view_layer
    v.use_pass_z = v.use_pass_normal = v.use_pass_emit = v.use_pass_ambient_occlusion = True
    sc.render.film_transparent = True
    k = 0.75 if quick else 1.5
    w, h = round(SIZE[0] * k), round(SIZE[1] * k)
    cam = bpy.data.cameras.new("cam")
    cam.type, cam.ortho_scale, cam.sensor_fit = "ORTHO", 2 * H, "VERTICAL"
    c = ra.put("cam", cam)
    c.matrix_world = Matrix.Translation((0, -rr.FAR, 0)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    sc.camera = c
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    f = os.path.join(out, name + ".exr")
    sc.render.filepath = f
    bpy.ops.render.render(write_still=True)
    a = develop.read(f)
    os.remove(f)
    got = rr.finish(a, h / 1900.0, glow)
    # Only the card: what shines past its edge is cut off with it
    z, x = np.meshgrid(np.linspace(H, -H, h), np.linspace(-W, W, w), indexing="ij")
    in_ = np.clip(0.5 - far_off(card(0.015))(x, z) / (2 * H / h), 0, 1).astype(np.float32)
    rgb = got[..., :3] / np.maximum(got[..., 3:], 0.05)
    b = np.concatenate([np.clip(rgb, 0, 1) * in_[..., None], in_[..., None]], -1).astype(np.float32)
    im = bpy.data.images.new("small", w, h, alpha=True, float_buffer=True)
    im.pixels.foreach_set(b[::-1].ravel())
    im.scale(*SIZE)
    b = np.empty(SIZE[0] * SIZE[1] * 4, np.float32)
    im.pixels.foreach_get(b)
    b = b.reshape(SIZE[1], SIZE[0], 4)[::-1].copy()
    b[..., :3] = np.where(b[..., 3:] > 0.004, b[..., :3] / np.maximum(b[..., 3:], 0.004), 0)
    develop.write(os.path.join(out, "card_back_%s.png" % name), np.clip(b, 0, 1))
    print("%s: done in %.1f s, %d objects" % (name, time.time() - t0, len(sc.objects)), flush=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    os.makedirs(args[0], exist_ok=True)
    for name in args[2:] or list(BACKS):
        shoot(name, os.path.abspath(args[0]), args[1] == "look")
