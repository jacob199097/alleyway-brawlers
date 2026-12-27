# What makes the places in set_places.py look lived in: litter, grass, posters, cables, screens, cloth, wrecks, a crowd.
# dress(set, name) adds each place's own. Nothing tall goes where people stand (clear()).
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

from make_sets import Glow, RX, RY, RZ, S, T, TAU, paint
from make_totems import ROOT
from sways import airy, goes

FONTS = os.path.join(ROOT, "godot", "fonts")
HALF = math.pi / 2


def ramp(x, pts):
    for (a, p), (b, q) in zip(pts, pts[1:]):
        if x <= b:
            return p if x <= a else p + (q - p) * (x - a) / (b - a)
    return pts[-1][1]


def clear(x, y):
    """Where people stand and cameras pass."""
    return abs(x) < 2.5 and -9 < y < 1.3


def spots(s, n, x0, y0, x1, y1, no=clear):
    out, tries = [], 0
    while len(out) < n and tries < n * 20:
        tries += 1
        x, y = s.r.uniform(x0, x1), s.r.uniform(y0, y1)
        if not (no and no(x, y)):
            out.append((x, y))
    return out


def grid(s, m, rows, smooth=True, wrap=False):
    """A sheet of points."""
    b = bmesh.new()
    g = [[b.verts.new(p) for p in r] for r in rows]
    for a, c in zip(g, g[1:]):
        k = len(a)
        for i in range(k if wrap else k - 1):
            b.faces.new((a[i], a[(i + 1) % k], c[(i + 1) % k], c[i]))
    me = bpy.data.meshes.new("t")
    for f in b.faces:
        f.smooth = smooth
    b.to_mesh(me)
    b.free()
    s.mesh(m).from_mesh(me)
    bpy.data.meshes.remove(me)


def slab(s, m, q, w, d, h, at=(0, 0, 0)):
    """A plain box in q's own space, its middle at `at`."""
    b = s.mesh(m)
    v = [b.verts.new(q @ Vector((at[0] + x * w / 2, at[1] + y * d / 2, at[2] + z * h / 2))) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]
    for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        b.faces.new([v[i] for i in f])


def text(s, m, words, q, size, deep=0.01, fit=None, neon=0.0, font="BarlowCondensed-Bold.ttf"):
    """Words facing q's -Y, centred on it. fit: no wider than this. neon: drawn in tubes this thick instead of solid."""
    path = os.path.join(FONTS, font)
    c = bpy.data.curves.new("words", "FONT")
    c.font = bpy.data.fonts.load(path, check_existing=True)
    c.body, c.size, c.align_x, c.align_y, c.resolution_u = words, size * 1.3, "CENTER", "CENTER", 3
    if neon:
        c.fill_mode, c.bevel_depth, c.bevel_resolution = "NONE", neon, 1
    else:
        c.extrude = deep / 2
    o = bpy.data.objects.new("words", c)
    bpy.context.collection.objects.link(o)
    bpy.context.view_layer.update()
    k = min(1.0, fit / max(0.01, o.dimensions.x)) if fit else 1.0
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    # (the line's own height isn't its capitals': centred on what's really there)
    if me.vertices:
        zs = [v.co.y for v in me.vertices]
        mid = (min(zs) + max(zs)) / 2
        me.transform(q @ RX(HALF) @ Matrix.Diagonal((k, max(k, 0.75) if k < 1 else 1, 1, 1)) @ T(0, -mid, 0))
        s.mesh(m).from_mesh(me)
    bpy.data.meshes.remove(me)
    bpy.data.objects.remove(o)
    bpy.data.curves.remove(c)


# ── On the ground ────────────────────────────────────────────────────────────

@goes("plant", 0.035, lambda a, k: (a[2] if len(a) > 2 else k.get("h", 0.25)) > 0.12)
def grass(s, m, places, h=0.25, blades=9, wide=0.10):
    """Tufts of it."""
    b = s.mesh(m)
    for x, y, *z in places:
        z = z[0] if z else 0.0
        k = s.r.uniform(0.6, 1.3)
        for _ in range(blades):
            a, l, w = s.r.uniform(0, TAU), h * k * s.r.uniform(0.5, 1.1), s.r.uniform(0.005, 0.010) * (1 + h)
            o = Vector((x + s.r.gauss(0, wide * 0.5), y + s.r.gauss(0, wide * 0.5), z - 0.02))
            d, u = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
            lean = s.r.uniform(0.15, 0.75)
            rows = [(o + d * l * lean * t * t + Vector((0, 0, l * t * (1 - 0.25 * lean * t))), w * (1 - t * 0.9)) for t in (0, 0.4, 0.75, 1.0)]
            v = [(b.verts.new(p - u * r), b.verts.new(p + u * r)) for p, r in rows]
            for p, r in zip(v, v[1:]):
                b.faces.new((p[0], p[1], r[1], r[0])).smooth = True


def leaves(s, places, tints, size=0.05, z=0.012):
    for x, y in places:
        b = s.mesh(S("canvas", s.r.choice(tints)))
        a, k = s.r.uniform(0, TAU), size * s.r.uniform(0.6, 1.3)
        q = T(x, y, z + s.r.uniform(0, 0.012)) @ RZ(a) @ RX(s.r.uniform(-0.35, 0.35))
        b.faces.new([b.verts.new(q @ Vector(p)) for p in ((-k, 0, 0), (-k * 0.1, -k * 0.45, k * 0.12), (k, 0, 0.0), (-k * 0.1, k * 0.45, k * 0.12))])


def paper(s, places, tints=("98948a", "8c8470"), w=0.21, h=0.29):
    """Sheets and wrappers, blown about."""
    for x, y in places:
        m, q = S("plaster", s.r.choice(tints)), T(x, y, 0.012) @ RZ(s.r.uniform(0, TAU))
        k, sd = s.r.uniform(0.5, 1.1), s.r.random() * 50
        grid(s, m, [[q @ Vector(((i / 3 - 0.5) * w * k, (j / 3 - 0.5) * h * k, 0.035 * max(0, noise.noise(Vector((i * 0.7, j * 0.7, sd)))) * k)) for i in range(4)] for j in range(4)], True)


def cans(s, places, tints=("b02828", "2c58a0", "a0a0a4", "2c7a48")):
    for x, y in places:
        s.turned(S("plates", s.r.choice(tints)), x, y, 0.033, [(0, -0.06), (0.026, -0.06), (0.033, -0.052), (0.033, 0.05), (0.026, 0.06), (0, 0.058)], 10, RZ(s.r.uniform(0, TAU)) @ RX(HALF))


def bottle(s, x, y, z=0.0, tint="2c5030", lying=False, k=1.0):
    q = RZ(s.r.uniform(0, TAU)) @ RX(HALF) if lying else Matrix()
    s.turned(paint("Glass|" + tint), x, y, z + (0.037 * k if lying else 0), [(r * k, h * k) for r, h in ((0, 0), (0.035, 0), (0.037, 0.02), (0.037, 0.16), (0.014, 0.21), (0.013, 0.27), (0.016, 0.275), (0.0, 0.28))], 12, q)


def bags(s, places, k=1.0, tint="1c1c22"):
    """Rubbish, tied up."""
    for x, y in places:
        w, sd, turn = k * s.r.uniform(0.42, 0.62), s.r.random() * 99, s.r.random() * 6
        rows, m = [], S("canvas", tint)
        for j in range(17):                                                   # (sat down, gathered at the neck: every crease runs up to the knot)
            v = j / 16
            rad = ramp(v, [(0, 0.30), (0.05, 0.42), (0.22, 0.53), (0.45, 0.50), (0.66, 0.36), (0.80, 0.16), (0.86, 0.065), (0.90, 0.055), (1.0, 0.17)]) * w
            z = ramp(v, [(0, 0.0), (0.05, 0.01), (0.22, 0.20), (0.45, 0.46), (0.66, 0.68), (0.80, 0.80), (0.86, 0.86), (0.90, 0.89), (1.0, 1.02)]) * w
            row = []
            for i in range(30):
                a = TAU * i / 30
                c = 0.15 * v * (1 if v < 0.88 else 1.6) * math.sin(a * 6 + sd + 1.5 * noise.noise(Vector((a, v * 3, sd)))) + 0.17 * noise.noise(Vector((math.cos(a) * 1.4 + sd, math.sin(a) * 1.4, v * 2.6)))
                row.append(Vector((x + math.cos(a + turn) * rad * (1 + c) + 0.10 * w * v * v, y + math.sin(a + turn) * rad * (1 + c) * 0.92, max(0.0, z * (1 + 0.10 * noise.noise(Vector((a, v * 4, sd))))))))
            rows.append(row + row[:1])
        grid(s, m, rows)
        s.tube(S("canvas", "a02828" if s.r.random() < 0.5 else "c8b040"), [p.lerp(sum(rows[14][:-1], Vector()) / 30, -0.06) for p in rows[14]], 0.010 * k, 5)


def cartons(s, places, tint="a88454"):
    m = S("plaster", tint)
    for x, y, *z in places:
        w, d, h, a = s.r.uniform(0.3, 0.55), s.r.uniform(0.3, 0.45), s.r.uniform(0.22, 0.4), s.r.uniform(0, TAU)
        z = z[0] if z else 0
        s.box(m, x, y, z, w, d, h, a, 0.006)
        s.box(S("canvas", "c8b080"), x, y, z + h, w * 0.98, 0.05, 0.003, a, 0)
        q = T(x, y, z + h) @ RZ(a)
        if s.r.random() < 0.6:
            for sy in (-1, 1):
                slab(s, m, q @ T(0, sy * d / 2, 0) @ RX(sy * s.r.uniform(0.5, 1.6)), w, d * 0.5, 0.005, (0, sy * d * 0.25, 0))


def pallet(s, x, y, z=0.0, turn=0.0, tint="8c7458"):
    q, m = T(x, y, z) @ RZ(turn), S("planks", tint)
    for i in range(3):
        slab(s, m, q, 0.09, 1.0, 0.09, (-0.5 + 0.5 * i, 0, 0.055))
    for i in range(7):
        slab(s, m, q, 1.12, 0.10, 0.02, (0, -0.45 + 0.15 * i, 0.112))


def tyres(s, x, y, n, k=1.0):
    for i in range(n):
        q = T(x + s.r.uniform(-0.05, 0.05), y + s.r.uniform(-0.05, 0.05), 0.11 * k + 0.2 * k * i)
        s.ring(S("concrete", "28282c"), q.translation.x, q.translation.y, q.translation.z, 0.27 * k, 0.105 * k, RX(HALF), 26)
        for a in range(20):
            p = q @ RZ(TAU * a / 20)
            slab(s, S("concrete", "202024"), p, 0.02, 0.05 * k, 0.15 * k, (0.372 * k, 0, 0))


@airy
def cable(s, pts, r=0.012, tint="202024", n=0):
    s.tube(S("plaster", tint), pts, r, 6, n or len(pts) * 4)


def bones(s, places):
    m = S("plaster", "d0c4a4")
    for x, y in places:
        a, l = s.r.uniform(0, TAU), s.r.uniform(0.12, 0.38)
        d = Vector((math.cos(a), math.sin(a), 0))
        o = Vector((x, y, 0.025))
        s.tube(m, [o - d * l / 2, o - d * l * 0.42, o, o + d * l * 0.42, o + d * l / 2], [0.026, 0.017, 0.012, 0.017, 0.026], 8)


def skull(s, x, y, z=0.0, turn=0.0, k=1.0, tint="d0c4a4"):
    m, q = S("plaster", tint), T(x, y, z) @ RZ(turn) @ Matrix.Scale(k, 4)
    for prof, o, sq in (([(0.0, -0.075), (0.045, -0.065), (0.072, -0.02), (0.075, 0.02), (0.05, 0.062), (0, 0.078)], (0, 0.015, 0.125), (1, 1.2, 1)), ([(0.0, 0.0), (0.040, 0.002), (0.052, 0.03), (0.055, 0.09), (0, 0.10)], (0, -0.035, 0.0), (1, 0.85, 1))):
        s.turned(m, 0, 0, 0, prof, 18, q @ T(*o) @ Matrix.Diagonal((*sq, 1)))
    dark = S("canvas", "0c0a0a")
    for sx in (-1, 1):
        s.turned(dark, 0, 0, 0, [(0, -0.02), (0.016, -0.012), (0.020, 0), (0.016, 0.012), (0, 0.02)], 10, q @ T(0.027 * sx, -0.068, 0.108))
    slab(s, dark, q, 0.016, 0.03, 0.022, (0, -0.076, 0.075))
    for i in range(7):
        slab(s, dark, q, 0.0022, 0.02, 0.020, (-0.027 + 0.009 * i, -0.078, 0.030))


def flagstone_edge(s, m, x, y0, y1, k=0.24):
    y = y0
    while y < y1:
        l = s.r.uniform(0.7, 1.4) * k * 1.6
        s.rock(m, x + s.r.uniform(-0.04, 0.04), y + l / 2, -0.10, k, l, 0.26, s.r.random() * 99, 0.25, 2, s.r.uniform(-0.1, 0.1))
        y += l * 0.96


# ── On walls ─────────────────────────────────────────────────────────────────

WORDS = [("FIGHT", "NIGHT"), ("LOST", "CAT"), ("NO", "REFUNDS"), ("THE", "PIT"), ("WANTED",), ("LIVE", "TONIGHT"), ("RENT", "DUE"), ("CASH", "4 GOLD"), ("BACK", "ALLEY"), ("KEEP", "OUT")]


def poster(s, q, k=1.0, seed=0, words=None):
    """Pasted up, facing q's -Y: paper, a band of colour, big type, small print, a corner coming away."""
    import random
    r = random.Random(seed)
    w, h = 0.52 * k, 0.76 * k
    bg, ink = r.choice([("d8c8a0", "8a1c1c"), ("b03028", "f0e4c8"), ("20304a", "e8c860"), ("d8d4c8", "1c1c20"), ("e0b040", "28201c"), ("385c50", "f0e4c8")])
    paper_, ink_ = S("plaster", bg), S("plaster", ink)
    curl = r.choice([0, 3, 12, 15])
    grid(s, paper_, [[q @ Vector(((i / 3 - 0.5) * w, -0.006 - (0.05 if j * 4 + i == curl else 0.0), (j / 3 - 0.5) * h)) for i in range(4)] for j in range(4)])
    words = words or WORDS[seed % len(WORDS)]
    n = len(words)
    for i, line in enumerate(words):
        text(s, ink_, line, q @ T(0, -0.010, h * (0.34 - 0.21 * i)), h * 0.19, 0.002, w * 0.84)
    if r.random() < 0.6:                                       # a fist, a face, a star: a round thing with something in it
        s.turned(ink_, 0, 0, 0, [(0, 0), (w * 0.26, 0), (w * 0.26, 0.002)], 24, q @ T(0, -0.008, -h * 0.14) @ RX(HALF), False)
        slab(s, paper_, q @ RY(r.uniform(-0.6, 0.6)), w * 0.10, 0.003, w * 0.34, (0, -0.0125, -h * 0.14))
    else:
        for i in range(3):
            slab(s, ink_, q, w * 0.8, 0.002, h * 0.05, (0, -0.009, -h * (0.02 + 0.09 * i)))
    for i in range(4):
        slab(s, ink_, q, w * r.uniform(0.4, 0.8), 0.002, h * 0.012, (0, -0.009, -h * (0.36 + 0.03 * i)))


def fusebox(s, q, k=1.0):
    m, d = S("plates", "7c8078"), S("plates", "4a4c4a")
    slab(s, m, q, 0.46 * k, 0.18 * k, 0.62 * k, (0, -0.09 * k, 0))
    slab(s, d, q, 0.40 * k, 0.02, 0.54 * k, (0, -0.19 * k, 0))
    slab(s, S("plaster", "d8b020"), q, 0.12 * k, 0.004, 0.12 * k, (0.08 * k, -0.202 * k, 0.12 * k))
    slab(s, d, q, 0.03, 0.03, 0.10, (-0.15 * k, -0.21 * k, 0))
    for dx in (-0.12, 0, 0.12):
        s.tube(d, [q @ Vector((dx * k, -0.09 * k, 0.3 * k)), q @ Vector((dx * k, -0.07 * k, 1.6 * k)), q @ Vector((dx * k * 2.4, -0.05 * k, 2.4 * k))], 0.016, 7)


def vent(s, q, w=0.7, h=0.5):
    m = S("plates", "8c8e90")
    for a, b, c, d in ((0, h / 2, w, 0.05), (0, -h / 2, w, 0.05), (-w / 2, 0, 0.05, h), (w / 2, 0, 0.05, h)):
        slab(s, m, q, c, 0.08, d, (a, -0.04, b))
    slab(s, S("canvas", "0c0c0e"), q, w, 0.02, h, (0, -0.01, 0))
    for i in range(int(h / 0.07)):
        slab(s, m, q @ T(0, -0.05, -h / 2 + 0.05 + 0.07 * i) @ RX(0.6), w, 0.06, 0.006)


@goes("cloth", 0.05)
def cloth(s, m, q, w, h, folds=7, deep=0.09, torn=0.0, sag=0.0, seed=0.0, nx=36, nz=12, narrow=0.0):
    """Hanging from q's origin (its top edge along X, facing -Y): curtains, banners, tarpaulins."""
    rows = []
    for j in range(nz + 1):
        v, row = j / nz, []
        for i in range(nx + 1):
            u = i / nx
            f = math.sin(u * folds * TAU + 1.6 * noise.noise(Vector((u * 3, v * 1.2, seed)))) * deep * (0.35 + 0.65 * v) if folds else 0.0
            f += deep * 0.8 * noise.noise(Vector((u * 2.3, v * 2.0, seed + 4)))
            drop = h * v * (1 - torn * max(0, noise.noise(Vector((u * 9, 0, seed))) + 0.3) if torn else 1.0)
            row.append(q @ Vector(((u - 0.5) * w * (1 - narrow * math.sin(v * math.pi)), -f, -drop - sag * 4 * u * (1 - u) * (1 - v * 0.5))))
        rows.append(row)
    grid(s, m, rows)


def tarp(s, m, x, y, w, d, h, turn=0.0, seed=0.0, n=22):
    """A sheet thrown over something square."""
    q, rows = T(x, y, 0) @ RZ(turn), []
    for j in range(n + 1):
        row = []
        for i in range(n + 1):
            u, v = (i / n - 0.5) * 2 * 1.18, (j / n - 0.5) * 2 * 1.18
            e = max(abs(u), abs(v))
            z = h if e < 0.80 else h * (1 - min(1, (e - 0.80) / 0.34) ** 1.4)
            pull = 0.80 + (min(e, 1.18) - 0.80) * 0.62 if e > 0.80 else e
            k = pull / max(e, 1e-6)
            z += 0.05 * h * noise.noise(Vector((u * 2.2, v * 2.2, seed))) + 0.03 * math.sin((u + v) * 9 + seed) * (e > 0.8)
            wob = 1 + 0.05 * math.sin(math.atan2(v, u) * 13 + seed) * (e > 0.85)
            row.append(q @ Vector((u * k * w / 2 * wob, v * k * d / 2 * wob, max(0.012, z))))
        rows.append(row)
    grid(s, m, rows)


def screen(s, q, w, h, colour, kind=None):
    """A monitor facing q's -Y with something going on on it."""
    r = s.r
    slab(s, S("plates", "2c3036"), q, w, 0.07, h, (0, 0.03, 0))
    slab(s, Glow(colour, 0.14), q, w - 0.05, 0.01, h - 0.05, (0, -0.008, 0))
    g, dim = Glow(colour, 1.9), Glow(colour, 0.55)
    W, H = w - 0.09, h - 0.09
    P = lambda x, z, y=-0.016: q @ Vector((x, y, z))                       # noqa: E731
    for i in range(1, 6):
        slab(s, dim, q, 0.002, 0.002, H, (-W / 2 + W * i / 6, -0.014, 0))
    for i in range(1, 4):
        slab(s, dim, q, W, 0.002, 0.002, (0, -0.014, -H / 2 + H * i / 4))
    kind = kind if kind is not None else r.randint(0, 3)
    if kind == 0:                                                         # a trace
        pts = [(-W / 2 + W * i / 40, H * 0.32 * math.sin(i * 0.55) * math.exp(-((i % 13) - 6) ** 2 / 9.0) + H * 0.02 * r.uniform(-1, 1)) for i in range(41)]
        for (a, b), (c, d) in zip(pts, pts[1:]):
            l = math.hypot(c - a, d - b)
            slab(s, g, q @ T((a + c) / 2, -0.017, (b + d) / 2) @ RY(-math.atan2(d - b, c - a)), l * 1.06, 0.002, 0.007)
    elif kind == 1:                                                       # bars
        for i in range(11):
            b = H * r.uniform(0.15, 0.85)
            slab(s, g if i % 4 else Glow("ffb040", 1.6), q, W / 11 * 0.6, 0.002, b, (-W / 2 + W * (i + 0.5) / 11, -0.017, -H / 2 + b / 2))
    elif kind == 2:                                                       # lines of text, a warning
        text(s, g, r.choice(["SUBJECT 22", "CORE TEMP", "SIGNAL LOST", "CONTAINED", "NO CARRIER"]), q @ T(0, -0.017, H * 0.34), H * 0.17, 0.002, W * 0.9)
        for i in range(6):
            l = W * r.uniform(0.25, 0.9)
            slab(s, dim if i % 3 else g, q, l, 0.002, H * 0.035, (-W / 2 + l / 2, -0.017, H * (0.14 - 0.105 * i)))
    else:                                                                 # something found, ringed
        for k in (0.16, 0.30, 0.42):
            s.take(__import__("make_totems").ring(H * k, 0.0025, g, matrix=q @ T(0, -0.017, 0), steps=30, sides=4))
        slab(s, g, q @ T(0, -0.017, 0) @ RY(-0.7), H * 0.42, 0.002, 0.004, (H * 0.21, 0, 0))
        for _ in range(4):
            slab(s, Glow("ff5040", 2.4), q, 0.016, 0.002, 0.016, (H * r.uniform(-0.35, 0.35), -0.018, H * r.uniform(-0.35, 0.35)))


# ── Big things ───────────────────────────────────────────────────────────────

def wreck(s, x, y, z, turn, tint, crush=0.8, seed=0):
    """A car that's been in the press (crush 0: one that hasn't): panels off other cars, rust, crazed glass, somebody's mark on the roof."""
    r = random.Random(seed * 31 + 7)
    body, dark, st = paint("Paint|%.1f|%s" % (0.15 if crush < 0.2 else r.choice([0.5, 0.8, 1.0]), tint)), paint("Paint|0.0|0a0b0e"), S("plates", "8c8c90")
    other = paint("Paint|0.9|%s" % r.choice(["8c8a84", "7c4030", "46566a", "a08a50", "4c5c48", "c0b8a8"]))
    clear = paint("Window|0a0d14")
    glass = paint("Shatter|40545a") if crush > 0.2 else clear
    swaps = {n: crush > 0.2 and r.random() < 0.34 for n in ("hood", "boot", "doorL", "doorR", "wing")}
    bare = crush > 0.2 and r.random() < 0.35                               # (no bonnet: the engine's there to be seen)
    panes = [glass if crush < 0.2 or r.random() < 0.6 else clear if r.random() < 0.6 else dark for _ in range(4)]
    q = T(x, y, z) @ RZ(turn)
    TOP = [(-1, 0.60), (-0.97, 0.74), (-0.5, 0.86), (-0.26, 1.32), (-0.08, 1.42), (0.34, 1.41), (0.60, 0.98), (0.96, 0.92), (1, 0.64)]

    def f(p):
        """What the press does to a point."""
        zz = p.z if p.z < 0.85 else 0.85 + (p.z - 0.85) * (1 - crush * 0.92)
        zz *= 1 - 0.34 * crush
        n = Vector((noise.noise(p * 1.3 + Vector((seed, 0, 0))), noise.noise(p * 1.3 + Vector((0, seed, 7))), noise.noise(p * 1.6 + Vector((3, 0, seed)))))
        n2, n3 = noise.noise(p * 5.0 + Vector((seed, 2, 2))), abs(noise.noise(p * 8.5 + Vector((1, seed, 4))))      # (the metal folds sharp, not round)
        return q @ Vector((p.x + 0.16 * crush * n.x, p.y + (0.15 * n.y + 0.03 * n2) * crush, max(0.02, zz + (0.12 * n.z + 0.035 * n2 - 0.05 * n3) * crush)))
    n = 68
    rows, cab = [], []
    for i in range(n + 1):
        u = -1 + 2 * i / n
        top = ramp(u, TOP)
        c = max(0.0, min(1.0, (top - 0.88) / 0.5))
        end = 1 - 0.10 * max(0, abs(u) - 0.8) / 0.2
        sunk = 0.20 if bare and -0.93 < u < -0.53 else 0.0
        half = [(0.72, 0.24), (0.84, 0.31), (0.872, 0.44), (0.888, 0.60), (0.868, min(top - 0.05, 0.75)), (0.85, min(top - 0.03, 0.84)), (0.83 - 0.22 * c, top - 0.035), (0.70 - 0.16 * c, top - 0.008 - sunk), (0.36, top + 0.012 - sunk)]
        ring = [Vector((u * 2.1, -a * end, b)) for a, b in half] + [Vector((u * 2.1, 0, top + 0.02 - sunk))] + [Vector((u * 2.1, a * end, b)) for a, b in half[::-1]]
        rows.append([f(p) for p in ring])
        cab.append(c)
    parts, wide = {}, len(rows[0]) - 1
    for i in range(n):
        u = -1 + 2 * (i + 0.5) / n
        c = (cab[i] + cab[i + 1]) / 2
        for j in range(wide):
            k, left = min(j, wide - 1 - j), j < wide / 2
            m = body
            if k == 5 and c > 0.30 and abs(u - 0.13) > 0.030 and u < 0.44:
                m = panes[0 if left else 1]                              # side windows
            elif k >= 6 and (-0.47 < u < -0.28 or 0.37 < u < 0.58):
                m = panes[2 if u < 0 else 3]                             # the screens
            elif k <= 2 and abs(abs(u) - 0.62) < 0.15 - 0.022 * k * k:
                m = dark                                                 # wheel arches
            elif k >= 6 and u < -0.53:
                m = dark if bare and u > -0.93 else other if swaps["hood"] else body
            elif k >= 6 and u > 0.62:
                m = other if swaps["boot"] else body
            elif 1 <= k <= 4 and -0.29 < u < 0.13:
                m = other if swaps["doorL" if left else "doorR"] else body
            elif 1 <= k <= 5 and u < -0.45 and left and swaps["wing"]:
                m = other
            parts.setdefault(m, []).append((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))
    for m, faces in parts.items():
        b = bmesh.new()
        for fc in faces:
            b.faces.new([b.verts.new(p) for p in fc])
        bmesh.ops.remove_doubles(b, verts=b.verts, dist=0.0005)
        s.pour(b, m, None, crush < 0.6)
    for e in (rows[0], rows[-1]):
        b = s.mesh(dark)
        b.faces.new([b.verts.new(p) for p in e])
    b = s.mesh(dark)
    for a, c in zip(rows, rows[1:]):
        b.faces.new([b.verts.new(p) for p in (a[0], c[0], c[-1], a[-1])])
    up = lambda u, yy, lift=0.006: f(Vector((u * 2.1, yy, ramp(u, TOP) + 0.012 - 0.03 * max(0, abs(yy) - 0.4)))) + Vector((0, 0, lift))      # noqa: E731 (on top of it, there)
    for a, b_ in (((-0.95, -0.72), (-0.52, -0.74)), ((-0.95, 0.72), (-0.52, 0.74)), ((-0.52, -0.74), (-0.52, 0.74)), ((0.63, -0.72), (0.95, -0.68)), ((0.63, 0.72), (0.95, 0.68)), ((0.63, -0.72), (0.63, 0.72))):
        s.tube(dark, [up(a[0] + (b_[0] - a[0]) * t / 5, a[1] + (b_[1] - a[1]) * t / 5, -0.004) for t in range(6)], 0.011, 4)      # (bonnet and boot: where they shut)
    for sx in (-1, 1):                                                     # bumpers, lamps, seams of the doors, sills
        s.tube(st, [f(Vector((2.16 * sx, yy, 0.42 + 0.02 * math.sin(yy * 7)))) for yy in (-0.8, -0.4, 0, 0.4, 0.8)], 0.05, 6)
        s.tube(st, [f(Vector((2.13 * sx, yy, 0.52))) for yy in (-0.7, 0, 0.7)], 0.022, 5)
        slab(s, S("plaster", "c8b860" if sx < 0 else "c8c4b8"), T(*f(Vector((2.225 * sx, 0.0, 0.43)))) @ RZ(turn + r.uniform(-0.1, 0.1)) @ RY(r.uniform(-0.3, 0.3) * crush), 0.012, 0.42, 0.12)
        for l in range(6):
            slab(s, S("plaster", "22222a"), T(*f(Vector((2.232 * sx, 0.0, 0.43)))) @ RZ(turn), 0.008, 0.032, 0.066, (sx * 0.004, -0.15 + 0.06 * l, 0))
        for yy in (-0.58, 0.58):
            p = f(Vector((2.08 * sx, yy, 0.62)))
            s.turned(st, p.x, p.y, p.z, [(0.07, -0.04), (0.10, 0.0), (0.10, 0.03), (0.085, 0.03), (0.05, -0.02), (0, -0.03)], 14, RZ(turn) @ RY(HALF * sx))
            s.turned(S("ice", "b8b0a0" if sx < 0 else "a02820"), p.x, p.y, p.z, [(0, 0.028), (0.05, 0.022), (0.083, 0.0)], 14, RZ(turn) @ RY(HALF * sx))
        for uu in (-0.30, 0.13, 0.45):
            s.tube(dark, [f(Vector((uu * 2.1, sx * 0.886, zz))) for zz in (0.32, 0.5, 0.7, 0.83)], 0.010, 4)
        s.tube(dark, [f(Vector((uu * 2.1, sx * 0.872, 0.80))) for uu in (-0.3, -0.1, 0.13, 0.3, 0.45)], 0.008, 4)
        s.tube(st, [f(Vector((uu * 2.1, sx * 0.90, 0.50))) for uu in (-0.44, -0.2, 0.1, 0.44)], 0.014, 4)
        for uu in (0.05, 0.37):                                            # handles
            s.tube(st, [f(Vector((uu * 2.1 + d, sx * 0.905, 0.70))) for d in (0, 0.08, 0.16)], 0.014, 5)
        if r.random() < 0.7:                                               # a mirror
            p = f(Vector((-0.60, sx * 0.93, 0.92)))
            s.tube(st, [f(Vector((-0.58, sx * 0.85, 0.86))), p], 0.014, 5)
            slab(s, body, T(*p) @ RZ(turn + r.uniform(-0.4, 0.4)), 0.07, 0.17, 0.11)
        for uu in (-0.62, 0.62):
            if r.random() < 0.62 or crush < 0.2:
                p = f(Vector((uu * 2.1, sx * 0.80, 0.30)))
                tilt = RZ(turn + r.uniform(-0.2, 0.2) * min(1, crush * 3)) @ RX(HALF + r.uniform(-0.3, 0.3) * min(1, crush * 3))
                s.turned(S("concrete", "242428"), p.x, p.y, p.z, [(0.15, -0.09), (0.24, -0.09), (0.28, -0.05), (0.28, 0.05), (0.24, 0.09), (0.15, 0.09)], 18, tilt)
                s.turned(st, p.x, p.y, p.z, [(0, 0.03), (0.05, 0.05), (0.08, 0.0), (0.15, 0.07), (0.16, 0.0), (0.15, -0.07), (0, -0.05)], 14, tilt)
                for l in range(5):
                    a = TAU * l / 5
                    s.turned(dark, 0, 0, 0, [(0.022, 0.0), (0.022, 0.06), (0, 0.062)], 8, T(*p) @ tilt @ T(0.105 * math.cos(a), 0.105 * math.sin(a), 0.015))
            else:                                                          # (only the hub's left)
                p = f(Vector((uu * 2.1, sx * 0.76, 0.32)))
                s.turned(S("plates", "7c5040"), p.x, p.y, p.z, [(0, 0.05), (0.05, 0.05), (0.06, 0.01), (0.13, 0.0), (0.13, -0.03)], 14, RZ(turn) @ RX(HALF * sx))
    for i in range(9):
        slab(s, st, T(*f(Vector((-2.12, -0.40 + 0.10 * i, 0.58)))) @ RZ(turn), 0.02, 0.035, 0.16)
    for yy in (-0.35, 0.25):                                               # wipers, or one of them
        if r.random() < 0.7:
            s.tube(dark, [up(-0.485, yy), up(-0.40, yy + 0.14, 0.03), up(-0.31, yy + 0.34)], 0.011, 4)
    if bare:                                                               # what's in there
        iron, brass = S("plates", "6c6860"), S("brass", "a09070")
        e = lambda a, b_, h=0.0: up(a, b_, -0.16 + h)                        # noqa: E731
        slab(s, iron, T(*e(-0.73, 0.0, 0.06)) @ RZ(turn), 0.52, 0.36, 0.20)
        slab(s, S("plates", "a03028"), T(*e(-0.73, 0.0, 0.18)) @ RZ(turn), 0.48, 0.16, 0.07)
        for i in range(4):
            s.tube(brass, [e(-0.82 + 0.06 * i, 0.10, 0.21), e(-0.82 + 0.06 * i, 0.26, 0.18), e(-0.84 + 0.06 * i, 0.34, 0.04)], 0.016, 5, 8)
        s.turned(S("plates", "2c2c30"), 0, 0, 0, [(0.17, 0), (0.17, 0.08), (0.14, 0.10), (0, 0.10)], 18, T(*e(-0.70, -0.30, 0.12)) @ RZ(turn))
        slab(s, S("plaster", "28282c"), T(*e(-0.62, 0.50, 0.06)) @ RZ(turn), 0.24, 0.18, 0.18)
        s.tube(dark, [e(-0.90, -0.30, 0.12), e(-0.84, -0.42, 0.2), e(-0.72, -0.5, 0.1)], 0.03, 7, 10)
    elif crush > 0.2 and r.random() < 0.7:                                 # the yard's number on it, or a cross
        white, mark = S("plaster", r.choice(["b8b0a0", "a88438", "984030"])), r.choice(["X", "7", "4", "X", "K"])
        lines = {"X": [((-1, -1), (1, 1)), ((-1, 1), (1, -1))], "7": [((-1, 1), (-1, -1)), ((-1, -1), (1, 0.3))], "4": [((-1, -0.2), (0.3, 1)), ((0.3, 1), (0.3, -1)), ((-1, -0.2), (1, -0.2))], "K": [((-1, 0.8), (1, 0.8)), ((0, 0.6), (-1, -0.8)), ((0, 0.6), (1, -0.8))]}[mark]
        for (a, b_), (c, d) in lines:
            band = []
            for t in range(25):
                u_, v_ = 0.13 + 0.17 * (a + (c - a) * t / 24), 0.42 * (b_ + (d - b_) * t / 24)
                side_ = Vector((-(d - b_) * 0.42, (c - a) * 0.36)).normalized() * 0.055 * (1 + 0.25 * noise.noise(Vector((t * 0.3, seed, 1))))
                band.append([up(u_ + side_.x / 2.1 * w, v_ + side_.y * w, 0.014) for w in (-1, -0.5, 0, 0.5, 1)])
            grid(s, white, band)
        for t in range(3):                                                 # (it ran)
            p = Vector((0.13 + r.uniform(-0.15, 0.15), r.uniform(-0.3, 0.3)))
            s.tube(white, [up(p.x, p.y), up(p.x + 0.05, p.y + 0.01), up(p.x + r.uniform(0.07, 0.14), p.y + 0.015)], 0.010, 4)


def folk(s):
    """The bodies the cast is made from, thinned right down."""
    from body import BASE
    if not hasattr(s, "folk"):
        s.folk = []
        with bpy.data.libraries.load(BASE, link=False) as (src, dst):
            dst.objects = ["male", "female"]
        for o in dst.objects:
            bpy.context.collection.objects.link(o)
            bpy.context.view_layer.objects.active = o
            for m in list(o.modifiers):
                o.modifiers.remove(m)
            m = o.modifiers.new("d", "DECIMATE")
            m.ratio = 2000 / sum(len(f.vertices) - 2 for f in o.data.polygons)
            bpy.context.view_layer.update()
            s.folk.append(bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())))
            bpy.data.objects.remove(o)
    return s.folk


@goes("person", 0.055)
def figure(s, q, mats, arms=(0.0, 0.0), wide=1.0, coat=0.024, long=0.9, which=None):
    """Somebody standing: mats(where: skin, top, legs, shoes, hair) names what each part is of. arms: how far each is raised."""
    from body import JOINTS
    r = s.r
    b = bmesh.new()
    b.from_mesh(which or r.choice(folk(s)))
    if not b.verts.layers.float_color:
        b.verts.layers.float_color.new("none")
    b.normal_update()
    long_ = {e: e.calc_length() for e in b.edges}
    A, E, H = (Vector(JOINTS[k]) for k in ("arm", "elbow", "hand"))
    where = b.verts.layers.int.new("where")
    KIND = ["skin", "top", "legs", "shoes", "hair"]
    sd = r.random() * 60
    for v in b.verts:
        c = v.co.copy()
        side = 1 if c.x > 0 else -1
        a, d = Vector((A.x * side, A.y, A.z)), None
        arm = c.z > 0.65 and c.x * side > 0.165 + max(0.0, 1.33 - c.z) * 0.36
        e, h = Vector((E.x * side, E.y, E.z)), Vector((H.x * side, H.y, H.z))
        hand = arm and (c - e).dot((h - e).normalized()) > (h - e).length - 0.03
        w = 0 if c.z > 1.44 and not arm or hand else 1 if c.z > long or arm else 3 if c.z < 0.09 else 2
        if c.z > 1.605 and c.y > -0.115 or c.z > 1.53 and c.y > 0.005 and not arm:
            w = 4
        v[where] = w
        puff = {0: 0.0, 1: coat * (1.0 + 0.8 * noise.noise(c * 7 + Vector((sd, 0, 0)))), 2: 0.016 * (1 + noise.noise(c * 8)), 3: 0.012, 4: 0.016 * (1.0 + 0.9 * noise.noise(c * 24 + Vector((0, sd, 0))))}[w]
        if w == 1 and not arm and c.z < long + 0.12:
            puff += 0.030 * (1 - (c.z - long) / 0.12)
        v.co = c + v.normal * puff
        if arm:
            sh = Vector((A.x * side, 0, A.z - 0.04))
            v.co = sh + Matrix.Rotation(-side * (arms[side < 0] * 2.35 if arms[side < 0] else -0.17), 3, "Y") @ (v.co - sh)
        if c.z < 1.42:
            v.co.x *= wide
            v.co.y *= wide
    # (skin pulled from the ribs up to a raised arm would hang there like a wing)
    bmesh.ops.delete(b, geom=[f for f in b.faces if any(e.calc_length() > long_[e] * 2.2 + 0.10 for e in f.edges)], context="FACES")
    for f in b.faces:
        f.smooth = True
    for i, k in enumerate(KIND):
        part = b.copy()
        lay = part.verts.layers.int["where"]
        bmesh.ops.delete(part, geom=[f for f in part.faces if max(v[lay] for v in f.verts) != i], context="FACES")
        bmesh.ops.transform(part, matrix=q, verts=part.verts)
        me = bpy.data.meshes.new("w")
        part.to_mesh(me)
        part.free()
        while me.color_attributes:
            me.color_attributes.remove(me.color_attributes[0])
        s.mesh(mats(k)).from_mesh(me)
        bpy.data.meshes.remove(me)
    b.free()


def jacket(s, q, m, r, wide=1.0, long=False):
    """A jacket or (long) a coat hanging off the shoulders of a figure at q: folds down it, a hem that stands off. r: its own dice."""
    hem, sd = r.uniform(0.46, 0.64) if long else r.uniform(0.80, 0.90), r.uniform(0, 50)
    rows = []
    for j in range(13):
        v = j / 12
        z = 1.44 + (hem - 1.44) * v
        rad = wide * (0.118 + 0.112 * min(1.0, v / 0.14) ** 0.6 + 0.004 * math.sin(v * 9) + (0.045 if long else 0.014) * v)
        row = []
        for i in range(28):
            a = TAU * i / 28
            f = 1 + 0.085 * v * math.sin(a * 7 + 2.4 * noise.noise(Vector((a, v * 2, sd)))) + 0.10 * noise.noise(Vector((math.cos(a) * 1.6, math.sin(a) * 1.6 + v * 2.2, sd)))
            row.append(q @ Vector((rad * f * math.cos(a), rad * f * math.sin(a) * 0.86 - 0.006, z)))
        rows.append(row + row[:1])
    grid(s, m, rows)
    for z in ((1.36, 1.41) if long else (hem + 0.035, 1.41)):                # its waistband or its shoulders' seam, and its collar
        s.ring(m, *(q @ Vector((0, -0.004, z))), 0.096 if z > 1.4 else wide * 0.232, 0.020, RX(0), 22)


def watcher(s, x, y, z):
    """Somebody in the crowd."""
    r = s.r
    up = [r.uniform(0.75, 1.1) if r.random() < 0.40 else 0.0 for _ in range(2)]
    tint = {"skin": S("plaster", r.choice(["b08468", "8c6248", "64442f", "b8907a"])), "top": S("canvas", r.choice(["34343e", "5a3a30", "303c46", "4a3850", "6a5c40", "702c2c", "2c4a3c", "8a8478", "24242a"])),
            "legs": S("canvas", r.choice(["24242c", "2c2824", "2c3444"])), "shoes": S("canvas", "18161a"), "hair": S("canvas", r.choice(["18120e", "2a1c12", "0e0c0c", "5a4028", "6a6660"]))}
    k = r.uniform(0.93, 1.06)
    q = T(x, y, z - 0.04) @ RZ(math.atan2(-x, y + 1.5) * -0.8 + r.uniform(-0.3, 0.3)) @ Matrix.Scale(k, 4)
    wide = r.uniform(1.0, 1.2)
    figure(s, q, tint.get, up, wide, 0.026)
    own = random.Random(x * 31.7 + y * 7.3)                              # (dice of its own: nothing built after them moves)
    jacket(s, q, S("canvas", own.choice(["7c2c2c", "2c4a7c", "6a5030", "3c3c48", "2c5a48", "7a6844", "503868", "8c4c28", "28282e"])), own, 0.94 * wide, own.random() < 0.25)
    hat = r.random()
    m = S("canvas", r.choice(["5a2424", "24304a", "2c2c30", "4a4a30", "7a6a48"]))
    c = q @ T(0, -0.035, 1.60)
    if hat < 0.22:                                                       # a cap and its peak
        s.turned(m, 0, 0, 0, [(0.100, 0.02), (0.103, 0.06), (0.07, 0.115), (0, 0.128)], 16, c @ Matrix.Diagonal((0.88, 1.06, 1, 1)))
        slab(s, m, c @ RX(0.12), 0.13, 0.10, 0.008, (0, -0.135, 0.035))
    elif hat < 0.42:                                                     # a beanie
        s.turned(m, 0, 0, 0, [(0.104, 0.0), (0.108, 0.02), (0.106, 0.04), (0.100, 0.045), (0.085, 0.10), (0, 0.14)], 16, c @ Matrix.Diagonal((0.88, 1.06, 1, 1)))
    if r.random() < 0.35:
        s.ring(S("canvas", r.choice(["8a2828", "c0a040", "305a80"])), *(q @ Vector((0, -0.01, 1.44))), 0.082 * k, 0.03, RX(HALF), 18)
    if up[0] and up[1] and r.random() < 0.5:                             # a card held up over their head
        p = q @ T(0, -0.05, 2.12) @ RY(r.uniform(-0.12, 0.12))
        slab(s, S("plaster", "d0c8b0"), p, 0.8, 0.015, 0.45)
        text(s, S("plaster", r.choice(["8a1c1c", "1c1c20", "1c3a6a"])), r.choice(["K.O.", "10-0", "ROUND 2", "FINISH IT", "MY CHAMP"]), p @ T(0, -0.012, 0), 0.24, 0.004, 0.7)


def angel(s, x, y, turn=0.0, k=1.15, tint="98a0ac"):
    """A stone one, on her plinth."""
    m = S("plaster", tint)
    q = T(x, y, 0) @ RZ(turn)
    for w, h, z in ((1.0, 0.2, 0.0), (0.8, 0.62, 0.2), (0.95, 0.12, 0.82)):
        p = q @ Vector((0, 0, 0))
        s.box(S("blocks", tint), p.x, p.y, z, w, w, h, turn, 0.03)
    q = q @ T(0, 0, 0.9) @ Matrix.Scale(k, 4)
    figure.__wrapped__(s, q, lambda _: m, (0.0, 0.0), 1.05, 0.012, 0.9, folk(s)[1])    # (stone: it doesn't sway)
    rows = []
    for i in range(15):                                                  # her robe
        t = i / 14
        row = []
        for j in range(48):
            a = TAU * j / 48
            rr = ramp(t, [(0, 0.155), (0.35, 0.20), (1, 0.33)]) * (1 + 0.10 * t * math.sin(a * 11 + 2 * math.sin(a * 3)))
            row.append(q @ Vector((rr * math.cos(a) * 1.05, 0.01 + rr * math.sin(a), 1.10 - 1.09 * t)))
        rows.append(row)
    grid(s, m, rows, True, True)
    for sx in (-1, 1):                                                   # and her wings, a feather at a time
        for layer, n, l0 in ((0, 11, 0.95), (1, 9, 0.55), (2, 7, 0.32)):
            for i in range(n):
                t = i / (n - 1)
                root = Vector((sx * (0.07 + 0.42 * t), 0.13 + 0.05 * layer * -0.3, 1.32 + 0.30 * math.sin(t * 1.9)))
                a = -0.15 + 0.75 * t
                d = Vector((sx * math.sin(a), 0.10, -math.cos(a)))
                l = l0 * (0.75 + 0.35 * math.sin(t * 2.6))
                u = Vector((d.z, 0, -d.x)).normalized() * 0.050
                row = [[q @ (root + d * l * v + u * w_ * e + Vector((0, 0.02 * (1 - abs(w_)) - 0.02 * layer, 0))) for w_ in (-1, 0, 1)] for v, e in ((0, 0.7), (0.4, 1.0), (0.8, 0.85), (1.0, 0.15))]
                grid(s, m, row)


# What stands behind a bar: the glass, the label and its band, what stops it, and its shape
SPIRITS = [("2c7038", "e8dcc0", "a82830", "c8a868", 0), ("a85818", "e0c890", "2c1c14", "2c1c14", 1), ("d8d0c0", "2c4c80", "c8a868", "a8a8b0", 2), ("3050a0", "d8dce8", "a83038", "c8a868", 0), ("a02828", "f0e0c0", "c8a868", "181818", 1),
           ("c87828", "f0e4c8", "6c2018", "c8a868", 3), ("e0a838", "3c2414", "e0c060", "e0c060", 3), ("4c8c50", "e8d050", "2c5030", "181818", 2), ("7038a0", "e0d0f0", "e0c060", "c8a868", 0), ("28889c", "e8e8e0", "1c3c50", "a8a8b0", 2)]
SHAPES = [[(0, 0), (0.035, 0), (0.037, 0.02), (0.037, 0.16), (0.014, 0.21), (0.013, 0.27)], [(0, 0), (0.042, 0), (0.044, 0.02), (0.044, 0.11), (0.040, 0.14), (0.016, 0.17), (0.014, 0.24)],
          [(0, 0), (0.031, 0), (0.033, 0.02), (0.033, 0.20), (0.013, 0.24), (0.012, 0.29)], [(0, 0), (0.030, 0), (0.046, 0.03), (0.050, 0.07), (0.044, 0.12), (0.018, 0.16), (0.014, 0.23)]]


def spirit(s, p, kind, k=1.0):
    """A bottle of something, with its label."""
    tint, label, band, stop, form = kind
    prof = SHAPES[form]
    s.turned(paint("Glass|" + tint), *p, [(r * k, h * k) for r, h in prof], 12)
    top = prof[-1][1]
    s.turned(S("brass" if stop in ("c8a868", "e0c060") else "plaster", stop), p[0], p[1], p[2] + (top - 0.012) * k, [(0.0165 * k, 0), (0.0175 * k, 0.005 * k), (0.0165 * k, 0.036 * k), (0, 0.038 * k)], 10)
    fat = max(r for r, _ in prof) * k * 1.025
    lo, hi = (0.045, 0.115) if form != 3 else (0.052, 0.088)
    for a, b, c, out in ((lo, hi, label, 1.0), (lo + (hi - lo) * 0.62, lo + (hi - lo) * 0.84, band, 1.012)):
        s.turned(S("plaster", c), *p, [(fat * out, a * k), (fat * out, b * k)], 14)


def shelf(s, q, w, rows, lit=None):
    """Bottles on shelves, light behind them."""
    wood = S("planks", "5a3426")
    if lit:
        slab(s, Glow(lit, 0.26), q, w, 0.02, rows * 0.5, (0, -0.02, rows * 0.25))
    for j in range(rows):
        slab(s, wood, q, w + 0.1, 0.30, 0.04, (0, -0.17, 0.5 * j))
        x = -w / 2 + 0.08
        while x < w / 2 - 0.05:
            p = q @ Vector((x, -0.17 + s.r.uniform(-0.05, 0.05), 0.5 * j + 0.02))
            k = s.r.uniform(1.0, 1.35)
            spirit(s, p, s.r.choice(SPIRITS), k)
            x += s.r.uniform(0.09, 0.15) * (1.15 if k > 1.2 else 1.0)


def drum(s, x, y, k=1.0, turn=0.0):
    """A cable drum on its side."""
    m = S("planks", "9a8060")
    q = T(x, y, 0.55 * k) @ RZ(turn)
    for sx in (-1, 1):
        s.turned(m, 0, 0, 0, [(0, -0.03), (0.55 * k, -0.03), (0.55 * k, 0.03), (0, 0.03)], 28, q @ T(sx * 0.33 * k, 0, 0) @ RY(HALF), False)
    for i in range(9):
        s.take(__import__("make_totems").ring((0.31 + 0.01 * (i % 2)) * k, 0.035 * k, S("plaster", "1c1c20"), matrix=q @ T((-0.26 + 0.065 * i) * k, 0, 0) @ RZ(HALF), steps=26, sides=6))


# ── Each place's own ─────────────────────────────────────────────────────────

DRESS = {}


def own(fn):
    DRESS[fn.__name__] = fn
    return fn


def dress(s, name):
    if name in DRESS:
        DRESS[name](s)


def wallL(x, y, z):
    """On a wall to the left (it faces +X)."""
    return T(x, y, z) @ RZ(HALF)


def wallR(x, y, z):
    return T(x, y, z) @ RZ(-HALF)


@own
def alley(s):
    for i, (y, z) in enumerate(((-0.6, 1.5), (0.02, 1.62), (0.7, 1.45), (3.6, 1.7), (4.2, 1.5), (9.2, 1.6))):
        poster(s, wallL(-4.94, y, z) @ RY(0.05 * (i % 3 - 1)), 1.1, i)
    for i, (y, z) in enumerate(((-3.0, 1.6), (-2.4, 1.5), (3.2, 1.7), (9.0, 1.6), (9.7, 1.7))):
        poster(s, wallR(4.94, y, z) @ RY(0.06 * (i % 3 - 1)), 1.1, i + 6)
    text(s, S("plaster", "d8307a"), "RUN", wallL(-4.93, 7.4, 2.1) @ RY(-0.16), 1.0, 0.004, None, 0.028, "BarlowCondensed-ExtraBoldItalic.ttf")
    text(s, S("plaster", "40c0d0"), "NO KINGS", wallR(4.93, 10.8, 2.3) @ RY(0.1), 0.7, 0.004, None, 0.022, "BarlowCondensed-ExtraBoldItalic.ttf")
    text(s, Glow("ffb040", 2.6), "NOODLES", wallR(4.78, -0.7, 3.3), 0.42, 0.02, None, 0.014)
    slab(s, S("plates", "3a3a40"), wallR(4.9, -0.7, 3.3), 2.0, 0.06, 0.62, (0, -0.02, 0))
    s.lamp(4.3, -0.7, 3.0, "ffb040", 90, 0.4, 1.6, 6)
    # A skip, bags round it, what the wind left
    g = S("plates", "3c5a4c")
    q = T(-3.7, 10.2, 0) @ RZ(HALF)
    for a, b, c, w, d, h in ((0, 0, 0.62, 2.0, 1.15, 0.06), (0, 0.55, 0.75, 2.0, 0.06, 1.0), (0, -0.55, 0.65, 2.0, 0.06, 0.8), (-1.0, 0, 0.7, 0.06, 1.1, 0.95), (1.0, 0, 0.7, 0.06, 1.1, 0.95), (0, 0, 0.3, 1.9, 1.05, 0.2)):
        slab(s, g, q, w, d, h, (a, b, c))
    slab(s, S("canvas", "18181c"), q @ T(0, 0.55, 1.28) @ RX(-0.55), 2.05, 1.2, 0.05, (0, -0.55, 0))
    bags(s, [(-2.9, 9.0), (-3.4, 8.7), (-2.8, 11.2), (3.9, 2.6), (3.5, 2.9), (-3.9, 2.2)])
    cartons(s, [(3.7, 5.2), (3.3, 5.6), (3.75, 5.25, 0.36), (-3.9, 6.6), (-3.4, 6.4)])
    pallet(s, -3.9, -1.6, 0, 0.1)
    pallet(s, -3.88, -1.55, 0.125, 0.22)
    paper(s, spots(s, 34, -4.4, -4, 4.4, 12, None))
    cans(s, spots(s, 16, -3.6, -3, 3.6, 10, None))
    leaves(s, spots(s, 90, -4.6, -4, 4.6, 12, None), ["6a4a28", "4a3a28", "7a5a30"], 0.035)
    for x, y in ((3.0, 2.2), (-3.2, 6.9), (2.7, 8.2)):
        bottle(s, x, y, 0, "2c5030", True)
    bottle(s, 3.9, 6.6, 0.13, "6a3a14")
    grass(s, S("grass", "a8a878"), [(x * 3.55, s.r.uniform(-5, 12)) for x in (-1, 1) for _ in range(22)], 0.13, 7, 0.10)
    for y in (-2.6, 5.2):                                                  # drains by the kerb
        q = T(-3.35, y, 0.004)
        slab(s, S("canvas", "08080a"), q, 0.36, 0.62, 0.01)
        for i in range(8):
            slab(s, S("plates", "5a5a5e"), q, 0.36, 0.03, 0.024, (0, -0.27 + 0.077 * i, 0.006))
    fusebox(s, wallL(-4.95, 2.9, 1.5))
    fusebox(s, wallR(4.95, 0.9, 1.4), 0.8)
    vent(s, wallL(-4.94, -2.4, 2.6))
    vent(s, wallR(4.94, 4.4, 2.6), 0.9, 0.6)
    cloth(s, S("canvas", "8a2c3a"), T(4.45, 6.2, 3.0) @ RZ(-HALF) @ RX(-0.95), 3.2, 1.0, 5, 0.03, 0, 0.02, 3)     # the shop's awning
    for a, b in ((-1.8, 4.9), (2.0, 5.3), (6.4, 5.4)):                       # washing
        s.cable((-5, a, b), (5, a + 0.8, b + 0.2), 0.35)
        for i in range(4):
            t = 0.22 + 0.17 * i + s.r.uniform(-0.03, 0.03)
            z = b + 0.2 * t - 0.35 * 4 * t * (1 - t)
            cloth(s, S("canvas", s.r.choice(["b0a8a0", "4a5a7a", "7a3a3a", "8a8a70"])), T(-5 + 10 * t, a + 0.8 * t, z), 0.6, s.r.uniform(0.5, 0.95), 2, 0.05, 0.12, 0, i + a, 10, 6)


def attic(s, q):
    """A skylight with a room under it: a bed, a desk with its lamp on, a rug, books. (Smaller than life, to look a floor further down.)"""
    for w, d, x, y in ((1.8, 0.1, 0, -0.55), (1.8, 0.1, 0, 0.55), (0.1, 1.0, -0.85, 0), (0.1, 1.0, 0.85, 0)):
        slab(s, S("concrete", "7c7c80"), q, w, d, 0.36, (x, y, 0.18))
    for i in range(11):
        slab(s, S("planks", ["8c6848", "7c5a3e", "946e4c"][i % 3]), q, 1.62, 0.088, 0.012, (0, -0.46 + 0.092 * i, 0.012))
    slab(s, S("carpet", "a03c4c"), q, 0.62, 0.46, 0.010, (0.06, -0.06, 0.022))
    slab(s, S("carpet", "d8b878"), q, 0.50, 0.34, 0.010, (0.06, -0.06, 0.026))
    b = q @ T(-0.55, 0.05, 0.02) @ RZ(0.06)                                  # the bed, not made
    slab(s, S("planks", "5c4030"), b, 0.36, 0.74, 0.08, (0, 0, 0.04))
    slab(s, S("canvas", "d8d4cc"), b, 0.33, 0.70, 0.06, (0, 0, 0.10))
    slab(s, S("canvas", "f0ece4"), b, 0.24, 0.13, 0.05, (0.01, 0.26, 0.15))
    grid(s, S("canvas", "3c5c94"), [[b @ Vector((-0.19 + 0.38 * i / 10, -0.37 + 0.48 * j / 8, 0.145 + 0.022 * noise.noise(Vector((i * 0.7, j * 0.8, 3.0))) - (0.06 if i in (0, 10) else 0))) for i in range(11)] for j in range(9)])
    d = q @ T(0.58, 0.20, 0.02) @ RZ(-HALF)                                  # the desk
    slab(s, S("planks", "6c4a34"), d, 0.50, 0.24, 0.02, (0, 0, 0.19))
    for sx in (-1, 1):
        slab(s, S("planks", "5c3e2c"), d, 0.10, 0.22, 0.18, (sx * 0.19, 0, 0.09))
    slab(s, S("plaster", "e8e0cc"), d @ RZ(0.2), 0.12, 0.09, 0.004, (0.0, -0.03, 0.203))
    s.turned(S("brass", "a08850"), 0, 0, 0, [(0, 0), (0.035, 0), (0.008, 0.01), (0.008, 0.10)], 12, d @ T(-0.16, 0.02, 0.20))
    s.turned(Glow("ffc070", 1.5), 0, 0, 0, [(0.055, 0.0), (0.030, 0.055)], 16, d @ T(-0.16, 0.02, 0.28))
    slab(s, S("canvas", "4c6c58"), q @ RZ(0.5), 0.13, 0.13, 0.12, (0.28, 0.02, 0.07))
    for i in range(9):                                                       # books, along the wall and in heaps
        slab(s, S("plaster", ["a83c34", "3c6c8c", "c89c40", "5c7c4c"][i % 4]), q @ T(0.02 + 0.055 * i, 0.44, 0.02), 0.045, 0.09, 0.13 + 0.02 * (i % 3), (0, 0, 0.07))
    for i in range(4):
        slab(s, S("plaster", ["3c6c8c", "a83c34", "c89c40", "5c7c4c"][i]), q @ T(-0.18, -0.33, 0.03 + 0.024 * i) @ RZ(0.3 * i), 0.13, 0.09, 0.022)
    s.turned(S("grass", "7ca858"), 0, 0, 0, [(0, 0.05), (0.07, 0.09), (0.05, 0.16), (0, 0.19)], 9, q @ T(0.70, -0.36, 0.02))
    s.turned(S("plaster", "b0603c"), 0, 0, 0, [(0, 0), (0.045, 0), (0.055, 0.07)], 12, q @ T(0.70, -0.36, 0.02))
    p = q @ Vector((0.52, 0.30, 0.44))
    s.lamp(p.x, p.y, p.z, "ffb860", 7, 0.05, 0)
    p = q @ Vector((-0.25, -0.15, 0.62))
    s.lamp(p.x, p.y, p.z, "ffc888", 7, 0.10, 0)


def shopfront(s, q, w, h, kind="bottles", deep=0.36, colour="ffc890", power=13):
    """A shop's window with its light on and what it sells in it: bottles, pies, games, goods. q: the middle of its foot, on the wall, facing -Y."""
    r, fr, wd = s.r, S("plates", "3c342c"), S("planks", "6c4c34")
    slab(s, S("plaster", {"bottles": "7c3c30", "pies": "a88050", "games": "3c4068"}.get(kind, "8c7858")), q, w, 0.02, h, (0, -0.012, h / 2))
    slab(s, wd, q, w + 0.16, deep + 0.10, 0.09, (0, -deep / 2, -0.045))
    slab(s, fr, q, w + 0.16, deep + 0.10, 0.09, (0, -deep / 2, h + 0.045))
    for i in range(5 if w > 1.6 else 3):                                     # (posts in front, a rail across: panes)
        n = 4 if w > 1.6 else 2
        slab(s, fr, q, 0.055 if i % n else 0.085, 0.055, h, (-w / 2 + w * i / n, -deep, h / 2))
    slab(s, fr, q, w, 0.045, 0.045, (0, -deep, h * 0.74))
    for sx in (-1, 1):
        slab(s, fr, q, 0.03, deep, h, (sx * (w / 2 + 0.015), -deep / 2, h / 2))
    rows = [0.0, h * 0.36, h * 0.66]
    for k, z in enumerate(rows):
        dp = deep * (0.80 - 0.22 * k)
        if k:
            slab(s, wd, q, w * 0.98, dp, 0.03, (0, -dp / 2 - 0.02, z))
        n = int(w / (0.13 if kind == "bottles" else 0.34 if kind == "pies" else 0.26))
        for i in range(n):
            at = q @ T((i + 0.5) / n * w * 0.92 - w * 0.46 + r.uniform(-0.01, 0.01), -dp * 0.62 - 0.02, z + 0.017)
            if r.random() < 0.08:
                continue
            if kind == "bottles":
                g, m = r.uniform(0.85, 1.15), S("plaster", r.choice(["2c6c40", "8c4c1c", "a88830", "304c7c", "7c2430", "b8b0a0"]))
                s.turned(m, 0, 0, 0, [(a * g, b * g) for a, b in ((0, 0), (0.042, 0), (0.044, 0.17), (0.018, 0.24), (0.018, 0.32), (0, 0.32))], 12, at)
                s.turned(S("plaster", r.choice(["d8c8a0", "c0402c", "d8d8d8"])), 0, 0, 0, [(0.046 * g, 0.06 * g), (0.046 * g, 0.13 * g)], 12, at)
            elif kind == "pies":
                if k == 0 or r.random() < 0.5:
                    p = at @ T(0, 0, 0.13) @ RX(HALF - 0.55)
                    s.turned(S("sand", "c89050"), 0, 0, 0, [(0, 0), (0.145, 0), (0.150, 0.02), (0.128, 0.024)], 22, p)
                    s.turned(S("plaster", "d8a030"), 0, 0, 0, [(0, 0.022), (0.130, 0.020)], 22, p)
                    for j in range(6):
                        t = TAU * j / 6 + i
                        s.turned(S("plaster", "a82c20"), 0, 0, 0, [(0, 0.008), (0.024, 0.0)], 9, p @ T(0.075 * math.cos(t), 0.075 * math.sin(t), 0.022))
                else:
                    for j in range(r.randint(2, 5)):
                        slab(s, S("plaster", ["d8d0bc", "c8402c"][j % 2]), at @ RZ(r.uniform(-0.1, 0.1)), 0.28, 0.26, 0.036, (0, 0.02, 0.02 + 0.04 * j))
            else:
                c = r.choice(["c84038", "3c7ca8", "d0a038", "5c8c50", "8c5ca0", "d8d0c0"])
                if i % 3 == 2:
                    s.turned(S("plaster", c), 0, 0, 0, [(0, 0), (0.075, 0), (0.08, 0.12), (0.055, 0.16), (0.06, 0.19), (0, 0.19)], 14, at)
                else:
                    slab(s, S("plaster", c), at @ RZ(r.uniform(-0.2, 0.2)), 0.19, 0.12, 0.22, (0, 0, 0.11))
                    slab(s, S("plaster", "e0d8c0"), at @ RZ(0.0), 0.11, 0.125, 0.07, (0, -0.004, 0.13))
    slab(s, Glow(colour, 1.5), q, w * 0.86, 0.05, 0.03, (0, -deep + 0.09, h - 0.02))
    for u in ((0.0,) if w < 1.7 else (-0.27, 0.27)):
        p = q @ Vector((u * w, -deep * 0.72, h * 0.90))
        s.lamp(p.x, p.y, p.z, colour, power, 0.06, 0)


def shop_door(s, q, w=0.86, h=2.1, tint="5c2c28", word="OPEN", colour="40ff90"):
    """A door with a light behind its glass and a sign in it."""
    m, fr = S("plates", tint), S("plates", "2c2824")
    slab(s, fr, q, w + 0.14, 0.10, h + 0.07, (0, -0.03, h / 2 + 0.035))
    slab(s, m, q, w, 0.05, h, (0, -0.085, h / 2))
    slab(s, S("plaster", "c89058"), q, w * 0.66, 0.02, h * 0.46, (0, -0.108, h * 0.66))
    slab(s, Glow("ffb870", 0.22), q, w * 0.62, 0.02, h * 0.43, (0, -0.112, h * 0.66))
    slab(s, m, q, 0.035, 0.03, h * 0.46, (0, -0.118, h * 0.66))
    slab(s, m, q, w * 0.66, 0.03, 0.035, (0, -0.118, h * 0.60))
    slab(s, S("brass", "a08850"), q, 0.03, 0.05, 0.26, (w * 0.40, -0.13, h * 0.46))
    slab(s, S("brass", "8c7c60"), q, w * 0.8, 0.015, 0.20, (0, -0.115, 0.16))
    text(s, Glow(colour, 2.2), word, q @ T(0, -0.135, h * 0.80), 0.15, 0.008, w * 0.5)


@own
def rooftop(s):
    for x, y, a in ((-3.05, 4.62, 0.2), (2.6, 3.8, -0.3)):                   # skylights, one lit
        lit = x < 0
        q = T(x, y, 0) @ RZ(a)
        if lit:
            attic(s, q)
        else:
            s.box(S("concrete", "7c7c80"), x, y, 0, 1.8, 1.2, 0.35, a, 0.02)
            b = s.mesh(paint("Window|141a26"))
            v = [b.verts.new(q @ Vector(p)) for p in ((-0.8, -0.5, 0.35), (0.8, -0.5, 0.35), (0.8, 0.5, 0.35), (-0.8, 0.5, 0.35), (-0.5, 0, 0.85), (0.5, 0, 0.85))]
            for f in ((0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)):
                b.faces.new([v[i] for i in f])
        fr = S("plates", "5a5a60")
        P = lambda *p: q @ Vector(p)                                         # noqa: E731
        for a_, b_ in (((-0.8, -0.5, 0.35), (-0.5, 0, 0.85)), ((0.8, -0.5, 0.35), (0.5, 0, 0.85)), ((0.8, 0.5, 0.35), (0.5, 0, 0.85)), ((-0.8, 0.5, 0.35), (-0.5, 0, 0.85)), ((-0.5, 0, 0.85), (0.5, 0, 0.85)),
                       ((-0.27, -0.5, 0.35), (-0.17, 0, 0.85)), ((0.27, -0.5, 0.35), (0.17, 0, 0.85))):
            s.tube(fr, [P(*a_), P(*b_)], 0.02, 5)
        if lit:
            s.lamp(x, y, 1.25, "ffc070", 34, 0.4, 1.4, 5)
    for x, y in ((3.0, 7.2), (-6.9, -1.6)):                                  # turning ventilators
        s.turned(S("plates", "a0a0a4"), x, y, 0, [(0.2, 0), (0.2, 0.5), (0.24, 0.52)], 18)
        for i in range(16):
            a = TAU * i / 16
            s.tube(S("plates", "b0b0b4"), [(x + 0.2 * math.cos(a), y + 0.2 * math.sin(a), 0.52), (x + 0.34 * math.cos(a + 0.35), y + 0.34 * math.sin(a + 0.35), 0.74), (x + 0.06 * math.cos(a + 0.7), y + 0.06 * math.sin(a + 0.7), 0.98)], [0.03, 0.05, 0.02], 4)
    # Somebody's evening up here: chairs, a crate of beer, a string of bulbs, plants
    for x, y, a, t in ((-2.7, 6.0, 0.5, "b04038"), (-1.7, 6.3, -0.2, "406a90")):
        q = T(x, y, 0) @ RZ(a)
        fr = S("plates", "b0b0b4")
        for sx in (-0.27, 0.27):
            s.tube(fr, [q @ Vector((sx, -0.28, 0.0)), q @ Vector((sx, 0.24, 0.42)), q @ Vector((sx, 0.42, 0.86))], 0.013, 6, 6)
            s.tube(fr, [q @ Vector((sx, 0.32, 0.0)), q @ Vector((sx, -0.24, 0.40))], 0.013, 6)
            s.tube(fr, [q @ Vector((sx, -0.26, 0.60)), q @ Vector((sx, 0.30, 0.62))], 0.018, 6)
        grid(s, S("canvas", t), [[q @ Vector((-0.26 + 0.52 * i / 6, yy, zz - 0.03 * math.sin(math.pi * i / 6))) for i in range(7)] for yy, zz in ((-0.24, 0.40), (-0.05, 0.36), (0.18, 0.37), (0.28, 0.50), (0.35, 0.68), (0.41, 0.84))])
    s.crate(-2.2, 5.5, 0, 0.38, 0.3)
    for i in range(3):
        bottle(s, -2.3 + 0.1 * i, 5.46 + 0.05 * (i % 2), 0.38, "6a3a14")
    for x, y in ((-1.9, 4.9), (-2.9, 5.1)):
        bottle(s, x, y, 0, "2c5030", True)
    pts = [(-3.9, 4.4, 3.0), (-1.2, 6.6, 2.7), (1.6, 7.5, 3.2)]
    for a, b in zip(pts, pts[1:]):
        s.cable(a, b, 0.35)
        for i in range(1, 9):
            t = i / 9
            p = Vector(a).lerp(Vector(b), t) - Vector((0, 0, 0.35 * 4 * t * (1 - t) + 0.05))
            s.turned(Glow("ffd080", 3), p.x, p.y, p.z, [(0, -0.05), (0.026, -0.03), (0.02, 0.01), (0, 0.03)], 8)
    for x, y in ((-7.3, 2.0), (-7.3, 0.9), (0.6, 7.3), (-0.2, 7.35)):          # tomatoes, or something
        s.box(S("planks", "7a6048"), x, y, 0, 0.7, 0.4, 0.3, 0, 0.01)
        grass(s, S("grass", "b0c888"), [(x + s.r.uniform(-0.28, 0.28), y + s.r.uniform(-0.12, 0.12), 0.3) for _ in range(8)], 0.5, 8, 0.12)
    for a, b in (((-6.6, 0.6, 0.02), (-3.0, 5.0, 0.02)), ((5.3, 3.4, 0.02), (1.6, 7.3, 0.02)), ((7.6, -1.0, 0.02), (4.0, 2.2, 0.02))):
        a, b = Vector(a), Vector(b)
        cable(s, [a.lerp(b, i / 6) + Vector((s.r.uniform(-0.25, 0.25), s.r.uniform(-0.25, 0.25), 0)) for i in range(7)], 0.016)
    paper(s, spots(s, 14, -7, -5, 7, 7, None))
    leaves(s, spots(s, 70, -7.6, -5, 7.6, 7.6, None), ["5a4a38", "4a4038"], 0.035)
    cans(s, spots(s, 8, -7, -4, 7, 7, None))
    s.rubble(S("roofing", "a0a0a8"), -7.6, -5, 7.6, 7.6, 60, 0.02, 0.06)
    fusebox(s, T(-6.6, 3.78, 1.5))
    poster(s, T(-4.1, 3.77, 1.5) @ RY(0.05), 0.9, 3)
    q = T(-6.3, 3.66, 2.52) @ RY(-0.05)                                      # somebody's sign, on boards
    for i in range(3):
        slab(s, S("planks", ["5c4638", "4c3a30", "64503e"][i]), q, 1.72 - 0.06 * (i % 2), 0.035, 0.185, (0.02 * i, 0, 0.19 * (i - 1)))
    for sx in (-0.62, 0.62):
        slab(s, S("planks", "3c2e26"), q, 0.07, 0.05, 0.62, (sx, 0.03, 0))
    text(s, S("plaster", "40c0d0"), "UP HERE", q @ T(0, -0.022, 0), 0.42, 0.004, 1.5, 0.014, "BarlowCondensed-ExtraBoldItalic.ttf")


@own
def base(s):
    y_ = S("plaster", "d0a828")
    for x in (-2.95, 2.95):                                                 # the hangar's lines, worn
        for i in range(12):
            slab(s, y_, T(x, -8 + 1.6 * i, 0.004), 0.12, 1.15 * s.r.uniform(0.6, 1.0), 0.006)
    for i in range(11):
        slab(s, y_ if i % 2 else S("plaster", "1c1c1c"), T(-3.0 + 0.6 * i, 10.35, 0.005) @ RZ(0.6), 0.2, 0.55, 0.007)
    text(s, S("plaster", "c8c8b8"), "07", T(4.6, 1.8, 0.012) @ RZ(-0.2) @ RX(-HALF), 1.3, 0.004)
    text(s, S("plaster", "c8c8b0"), "HANGAR 7", T(0, 10.86, 5.2), 0.8, 0.01)
    for sx in (-1, 1):                                                      # tyre tracks
        for tr in range(2):
            for i in range(60):
                y = -7 + 0.28 * i
                slab(s, S("soil", "6c6450"), T(sx * 0.9 + 5.2 + 0.9 * math.sin(y * 0.14) + 0.12 * tr, y, 0.003) @ RZ(0.5 if tr else -0.5), 0.13, 0.05, 0.007)
    # A tent open on a map table; a mast; crates under a sheet; drums, cans, a generator
    c = S("canvas", "7c8460")
    q = T(-6.9, 7.6, 0) @ RZ(0.35)
    for sx in (-1, 1):
        grid(s, c, [[q @ Vector((sx * (1.75 * t + 0.03 * math.sin(v * 25)), -1.6 + 3.2 * v, 2.5 - 1.25 * t ** 1.1 + 0.05 * math.sin(v * 9) - 0.10 * math.sin(math.pi * v))) for v in [i / 14 for i in range(15)]] for t in (0, 0.25, 0.5, 0.75, 1.0)])
        cloth(s, c, q @ T(sx * 1.75, 0, 1.28) @ RZ(HALF), 3.2, 1.26, 6, 0.04, 0, 0, sx)
        cloth(s, c, q @ T(sx * 1.45, -1.62, 2.0) @ RY(sx * 0.18), 0.6, 1.95, 3, 0.07, 0, 0, sx + 3, 14)
        s.tube(S("planks", "8a7a58"), [q @ Vector((sx * 1.72, -1.6, 0)), q @ Vector((sx * 1.72, -1.6, 1.35))], 0.03, 6)
        s.cable(q @ Vector((sx * 1.72, -1.6, 1.3)), q @ Vector((sx * 2.5, -2.4, 0)), 0.02, 0.008)
    cloth(s, c, q @ T(0, 1.6, 2.4), 3.4, 2.4, 6, 0.05, 0, 0, 9)
    for a in (-1.6, 1.6):
        s.tube(S("planks", "8a7a58"), [q @ Vector((0, a, 0)), q @ Vector((0, a, 2.55))], 0.035, 7)
    p = q @ Vector((0, -0.6, 0))
    s.box(S("planks", "8c7c60"), p.x, p.y, 0.74, 1.6, 0.9, 0.05, 0.35, 0.01)
    for a in (-0.7, 0.7):
        for b in (-0.38, 0.38):
            r = q @ Vector((a, -0.6 + b, 0))
            s.tube(S("planks", "8c7c60"), [r, r + Vector((0, 0, 0.74))], 0.025, 5)
    slab(s, S("plaster", "c8b890"), q @ T(0, -0.6, 0.795) @ RZ(0.1), 1.1, 0.7, 0.004)
    for i in range(9):
        slab(s, S("plaster", s.r.choice(["7a3028", "3a5a4a", "3a4a6a"])), q @ T(s.r.uniform(-0.45, 0.45), -0.6 + s.r.uniform(-0.28, 0.28), 0.80) @ RZ(s.r.uniform(0, 3)), s.r.uniform(0.1, 0.4), 0.012, 0.003)
    p = q @ Vector((0.6, -0.4, 0.8))
    s.turned(Glow("ffd890", 2.8), p.x, p.y, p.z, [(0.05, 0), (0.05, 0.14), (0.0, 0.16)], 12)
    s.lamp(p.x, p.y, 1.4, "ffd080", 120, 0.2, 2.2, 6)
    tarp(s, S("canvas", "5c6848"), 5.6, 7.8, 2.6, 1.9, 1.3, -0.3, 3.0)
    s.cable((4.3, 7.4, 0.9), (6.9, 7.9, 0.9), 0.02, 0.012, S("canvas", "b0a070"))
    m = S("plates", "7c8468")                                               # the mast
    for a in range(3):
        t = TAU * a / 3
        s.tube(m, [(8.0 + 0.55 * math.cos(t), 9.6 + 0.55 * math.sin(t), 0), (8.0 + 0.08 * math.cos(t), 9.6 + 0.08 * math.sin(t), 11)], 0.03, 5)
        for i in range(14):
            k0, k1 = 0.55 - 0.47 * i / 14, 0.55 - 0.47 * (i + 1) / 14
            u = t + TAU / 3
            s.tube(m, [(8.0 + k0 * math.cos(t), 9.6 + k0 * math.sin(t), 11 * i / 14), (8.0 + k1 * math.cos(u), 9.6 + k1 * math.sin(u), 11 * (i + 1) / 14)], 0.014, 4)
    s.box(Glow("ff3020", 4), 8.0, 9.6, 11, 0.14, 0.14, 0.16, bevel=0)
    s.box(S("plates", "6c7850"), 7.0, 4.4, 0.1, 1.5, 0.85, 0.85, -0.5, 0.04)   # the generator, its lead
    vent(s, T(6.85, 4.0, 0.55) @ RZ(-0.5), 0.8, 0.45)
    s.tube(m, [(7.4, 4.6, 0.9), (7.4, 4.6, 1.35), (7.55, 4.7, 1.42)], 0.045, 8)
    cable(s, [(6.4, 4.4, 0.3), (5.2, 4.0, 0.02), (4.0, 4.7, 0.02), (3.0, 6.4, 0.02), (3.4, 10.6, 0.02)], 0.022)
    cable(s, [(6.4, 4.6, 0.3), (3.5, 5.0, 0.02), (-0.5, 5.4, 0.02), (-4.0, 6.0, 0.02), (-6.2, 6.6, 0.02)], 0.018)
    drum(s, 3.5, 7.2, 1.0, 0.5)
    for i, (x, y) in enumerate(((4.4, 3.2), (4.65, 3.3), (4.5, 3.55), (-6.6, 3.4))):   # fuel cans
        g = S("plates", "5c6840" if i % 2 else "704030")
        a = s.r.uniform(-0.4, 0.4)
        s.box(g, x, y, 0, 0.32, 0.16, 0.42, a, 0.03)
        s.tube(g, [(x - 0.09, y, 0.42), (x - 0.07, y, 0.48), (x + 0.07, y, 0.48), (x + 0.09, y, 0.42)], 0.013, 6)
    for i in range(6):
        s.crate(-3.0 + 0.85 * (i % 3), 8.8 + 0.1 * (i % 2), 0.8 * (i // 3), 0.78, 0.08 * (i % 3 - 1), "78805c")
    text(s, S("plaster", "d0d0b8"), "MEDICAL", T(-2.15, 8.40, 0.46), 0.16, 0.004)
    net = S("canvas", "4c5838")                                             # camouflage netting off the hangar's side
    for i in range(150):
        u, v = s.r.random(), s.r.random()
        p = Vector((5.0 + 4.6 * u, 11.0 - 3.4 * v, 4.2 - 1.8 * v - 0.6 * math.sin(math.pi * u)))
        b = s.mesh(net if i % 3 else S("canvas", "7a7448"))
        a, k = s.r.uniform(0, TAU), s.r.uniform(0.12, 0.26)
        b.faces.new([b.verts.new(p + Vector((k * math.cos(a + t) * w, k * math.sin(a + t) * w, s.r.uniform(-0.10, 0.02)))) for t, w in ((0, 1), (0.8, 0.5), (1.7, 0.9), (2.6, 0.4), (3.5, 1), (4.6, 0.5), (5.4, 0.8))])
    grass(s, S("grass", "a0a068"), spots(s, 60, -11, -5, 11, 13.4, lambda x, y: abs(x) < 6.5 or clear(x, y)), 0.3, 8, 0.14)
    grass(s, S("grass", "a0a068"), spots(s, 70, -10, 1.5, 10, 10, lambda x, y: s.r.random() < 0.3), 0.10, 6, 0.08)
    paper(s, spots(s, 14, -7, -3, 7, 9, None))
    s.rubble(S("concrete", "8c8c80"), -9, -4, 9, 10, 80, 0.02, 0.08)
    for i in range(40):                                                     # spent brass
        x, y = s.r.gauss(-3.2, 0.7), s.r.gauss(3.0, 0.5)
        slab(s, S("brass", "c8b080"), T(x, y, 0.008) @ RZ(s.r.uniform(0, 3)), 0.055, 0.012, 0.012)


@own
def junkyard(s):
    tyres(s, -4.4, 3.2, 5)
    tyres(s, -5.0, 3.6, 3)
    tyres(s, 3.0, 3.4, 2)
    for x, y, a in ((-2.6, 3.6, 0.6), (4.6, 4.6, -0.4), (-7.0, 2.8, 1.2)):     # washing machines, a fridge
        w = S("plates", "c0c0c0")
        s.box(w, x, y, -0.02, 0.62, 0.6, 0.86, a, 0.025, tilt=s.r.uniform(-0.1, 0.1))
        q = T(x, y, 0) @ RZ(a)
        s.turned(S("plates", "8c8c90"), 0, 0, 0, [(0.16, 0), (0.22, 0.02), (0.22, 0.04), (0.17, 0.05)], 24, q @ T(0, -0.29, 0.42) @ RX(HALF))
        s.turned(S("canvas", "0c0c10"), 0, 0, 0, [(0, 0.022), (0.17, 0.02)], 20, q @ T(0, -0.29, 0.42) @ RX(HALF))
        slab(s, S("plates", "50545c"), q, 0.5, 0.01, 0.08, (0, -0.306, 0.76))
    b = S("plates", "6c6860")                                                # an engine, hoisted out and left
    x, y = 2.9, 2.5
    s.box(b, x, y, 0.05, 0.75, 0.45, 0.42, 0.4, 0.03)
    s.box(b, x, y, 0.45, 0.66, 0.24, 0.14, 0.4, 0.03)
    for i in range(4):
        q = T(x, y, 0) @ RZ(0.4)
        p = q @ Vector((-0.27 + 0.18 * i, -0.22, 0.35))
        s.tube(b, [p, p + q.to_3x3() @ Vector((0, -0.12, 0.02)), p + q.to_3x3() @ Vector((0.05, -0.17, -0.16))], 0.032, 7)
        s.turned(S("brass", "a09070"), p.x, p.y, 0.59, [(0.02, 0), (0.02, 0.06), (0.03, 0.06), (0.012, 0.12), (0, 0.12)], 8)
    s.turned(b, 0, 0, 0, [(0, 0), (0.13, 0), (0.13, 0.05), (0.05, 0.05), (0.05, 0.09), (0, 0.09)], 18, T(x, y, 0.3) @ RZ(0.4) @ T(-0.38, 0, 0) @ RY(-HALF))
    wreck(s, 6.4, 10.4, 2.75, 0.3, "8a4030", 0.35, 77)                        # one on the magnet
    for i in range(26):                                                      # panels and pipes stuck out of the heaps
        x, y = s.r.choice(((-6.6, 5.0), (-3.0, 7.6), (4.4, 7.4), (7.2, 4.0), (-8.0, 1.6)))
        p = Vector((x + s.r.uniform(-1.6, 1.6), y + s.r.uniform(-0.9, 0.3), 0.0))
        d = Vector((s.r.uniform(-0.6, 0.6), s.r.uniform(-0.8, 0.1), s.r.uniform(0.3, 1.0))).normalized()
        if i % 2:
            s.tube(S("plates", s.r.choice(["7a5a48", "8c8c8c", "5a5048"])), [p, p + d * s.r.uniform(0.6, 1.7)], s.r.uniform(0.015, 0.045), 7)
        else:
            s.box(S("corrugated" if i % 4 else "plates", s.r.choice(["8a5a40", "6a7a80", "9a8a50"])), p.x, p.y, 0, s.r.uniform(0.5, 1.1), 0.03, s.r.uniform(0.5, 1.2), s.r.uniform(-0.8, 0.8), 0, tilt=s.r.uniform(-0.7, -0.2), lean=s.r.uniform(-0.5, 0.5))
    # A watchman's hut out of a container, its window lit, its sign
    s.container(-0.6, 11.4, 0, 0.0, "6a7a50", 4.4)
    window_ = Glow("ffc070", 0.9)
    s.box(window_, 0.4, 10.18, 1.3, 1.1, 0.03, 0.8, bevel=0)
    for a in (-0.18, 0.36, 0.95):
        s.box(S("planks", "4a3c30"), a, 10.16, 1.26, 0.05, 0.05, 0.9, bevel=0)
    s.sign("ff8a30", -0.6, 10.2, 3.15, 3.0, 0.7, 0, words=["SCRAP & PARTS"])
    s.lamp(-0.4, 9.3, 2.6, "ff9a40", 260, 0.5, 2.0, 8)
    for i in range(3):
        q = T(-0.9 + 0.02 * i, 9.4, 0.06 * i)
    poster(s, T(-1.9, 10.18, 1.6), 0.8, 9, ("BEWARE", "OF DOG"))
    grass(s, S("grass", "a89858"), spots(s, 110, -9, 0.5, 9, 12), 0.32, 9, 0.14)
    grass(s, S("grass", "a89858"), spots(s, 80, -8, -4, 8, 6, None), 0.09, 6, 0.09)
    for x, y in spots(s, 60, -6, -3, 6, 7, None):                            # nuts, bolts, hub caps
        slab(s, S("plates", "8c8078"), T(x, y, 0.015) @ RZ(s.r.uniform(0, 3)), s.r.uniform(0.03, 0.14), 0.02, 0.018)
    for x, y in spots(s, 7, -6, 1, 6, 6):
        s.turned(S("plates", "b0b0b4"), x, y, 0.02, [(0, 0.06), (0.05, 0.055), (0.07, 0.02), (0.15, 0.04), (0.19, 0.0)], 20, RX(s.r.uniform(-0.2, 0.2)))
    cans(s, spots(s, 14, -6, -3, 6, 7, None))
    paper(s, spots(s, 12, -7, -3, 7, 8, None))


@own
def docks(s):
    net, rope = S("canvas", "5c5c48"), S("canvas", "b8a078")
    for x, y, w, seed in ((-5.4, 5.0, 1.7, 1.0), (4.6, 1.6, 1.4, 6.0)):       # nets in heaps, their floats
        tarp(s, net, x, y, w, w * 0.7, 0.42, seed, seed, 18)
        for i in range(12):
            a = TAU * i / 12
            s.turned(S("plaster", "c86a30"), x + w * 0.52 * math.cos(a), y + w * 0.36 * math.sin(a), 0.05, [(0, -0.05), (0.045, -0.03), (0.045, 0.03), (0, 0.05)], 10, RX(1.2) @ RZ(a))
        s.tube(rope, [(x + w * 0.5 * math.cos(TAU * i / 20), y + w * 0.35 * math.sin(TAU * i / 20), 0.10 + 0.03 * math.sin(i * 2)) for i in range(21)], 0.016, 5)
    for i, (x, y, z, a) in enumerate(((-3.9, 5.3, 0, 0.1), (-3.9, 5.32, 0.42, 0.25), (3.0, 3.2, 0, -0.3))):      # lobster pots
        q = T(x, y, z) @ RZ(a)
        wd = S("planks", "8a7a64")
        slab(s, wd, q, 0.8, 0.5, 0.03, (0, 0, 0.02))
        for k in range(4):
            s.tube(wd, [q @ Vector((-0.38 + 0.253 * k, 0.24 * math.cos(math.pi * j / 8), 0.03 + 0.36 * math.sin(math.pi * j / 8))) for j in range(9)], 0.013, 5)
        for j in range(1, 8):
            u = math.pi * j / 8
            slab(s, wd, q @ T(0, 0.245 * math.cos(u), 0.03 + 0.365 * math.sin(u)) @ RX(u - HALF), 0.8, 0.025, 0.012)
    for i in range(3):                                                       # boxes of fish on ice
        q = T(5.0 + 0.1 * i, 4.6, 0.26 * i) @ RZ(0.1 * i - 0.1)
        w = S("planks", "8c7c68")
        for a, b, c, d in ((0, -0.24, 0.8, 0.02), (0, 0.24, 0.8, 0.02), (-0.4, 0, 0.02, 0.5), (0.4, 0, 0.02, 0.5)):
            slab(s, w, q, c, d, 0.24, (a, b, 0.12))
        slab(s, S("snow", "b0b8c0"), q, 0.78, 0.46, 0.16, (0, 0, 0.10))
    for j in range(7):
        fish(s, T(4.95 + 0.10 * j, 4.6, 0.75) @ RZ(HALF + s.r.uniform(-0.2, 0.2)), 0.30, "9098a0")
    for x, y, t in ((-7.0, 6.1, "c03828"), (6.9, 6.0, "d8d0b0"), (3.9, 6.15, "c03828")):       # buoys and rings
        s.turned(S("plaster", t), x, y, 0.0, [(0, 0.0), (0.16, 0.06), (0.24, 0.26), (0.2, 0.46), (0.06, 0.62), (0.03, 0.75), (0, 0.76)], 20)
    s.ring(S("plaster", "d8d0c0"), -7.4, 4.62, 1.5, 0.27, 0.055, None, 28)
    for a in range(4):
        slab(s, S("plaster", "b03028"), T(-7.4, 4.62, 1.5) @ RY(TAU * a / 4 + 0.5), 0.12, 0.125, 0.10, (0.27, 0, 0))
    for (x0, x1) in ((-7.9, -4.3), (4.2, 7.9)):                               # rope along the quay's edge
        n = int((x1 - x0) / 1.2) + 1
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            s.turned(S("planks", "5a4c40"), x, 6.25, 0, [(0.07, 0), (0.07, 0.8), (0.09, 0.84), (0.05, 0.92), (0, 0.92)], 10)
        for i in range(n):
            a = Vector((x0 + (x1 - x0) * i / n, 6.25, 0.72))
            s.cable(a, a + Vector(((x1 - x0) / n, 0, 0)), 0.16, 0.022, rope)
    for a, b in (((-4.2, 6.2, 0.4), (-6.6, 12.6, 2.4)), ((0.0, 5.6, 0.4), (1.8, 12.3, 1.9)), ((3.4, 6.2, 0.4), (4.4, 12.6, 2.9))):      # moorings
        s.cable(a, b, 0.7, 0.03, rope)
    for x, y, z, a in ((-6.7, 2.3, 1.45, 0.4), (5.2, 6.2, 0.92, -0.5), (-5.5, 6.25, 0.92, 0.2), (6.0, 2.4, 2.62, 1.0)):      # gulls asleep
        q = T(x, y, z) @ RZ(a)
        w = S("plaster", "d0d0d0")
        s.turned(w, 0, 0, 0, [(0, -0.17), (0.03, -0.14), (0.065, -0.02), (0.055, 0.07), (0, 0.13)], 14, q @ T(0, 0, 0.12) @ RX(HALF - 0.25))
        s.turned(w, 0, 0, 0, [(0, -0.045), (0.036, 0), (0, 0.05)], 12, q @ T(0, -0.10, 0.24))
        s.turned(S("plaster", "d09030"), 0, 0, 0, [(0.012, 0), (0.0, 0.06)], 6, q @ T(0, -0.13, 0.235) @ RX(HALF))
        slab(s, S("canvas", "4a4a50"), q @ RX(-0.2), 0.12, 0.2, 0.02, (0, 0.06, 0.165))
        for sx in (-0.02, 0.02):
            s.tube(S("plaster", "d09030"), [q @ Vector((sx, 0, 0)), q @ Vector((sx, 0, 0.07))], 0.005, 4)
    drum(s, 6.9, 5.2, 0.8, 1.2)
    s.container(9.6, 6.0, 0, 1.3, "3a5a6a", 5)
    for i in range(3):
        cable(s, [(6.9 - i * 0.3, 4.6, 0.02), (5.2 - i, 3.6 + i * 0.4, 0.02), (2.8, 4.2 + 0.2 * i, 0.02), (1.0 - i, 5.8, 0.02)], 0.02, "8a7858")
    text(s, S("plaster", "c8c0a8"), "PIER 9", T(-6.7, 1.88, 0.5), 0.2, 0.004)
    paper(s, spots(s, 12, -7, -5, 7, 6, None))
    s.rubble(S("rock", "9a9a90"), -7, -5, 7, 6, 30, 0.02, 0.05)
    leaves(s, spots(s, 60, -7.8, -5, 7.8, 6.2, None), ["3a5a40", "4a4a38"], 0.05)         # weed, dried on
    # Shacks and a crane along the far quay
    for x, w, h, t in ((-16, 5, 4, "6a5a50"), (-24, 7, 6, "5a5a60"), (14, 6, 5, "5a5450")):
        s.front(x, 40, w, 4, h, t, 0.1, -0.6)


def fish(s, q, l, tint, mark=None):
    """Its nose along q's -Y."""
    rows = []
    for i in range(11):
        t = i / 10
        w = 0.17 * l * math.sin(math.pi * min(1, (t * 0.92 + 0.06)) ** 0.75)
        sway = 0.06 * l * math.sin(t * 4.4)
        rows.append([q @ Vector((w * math.cos(TAU * j / 10) + sway * t, (t - 0.5) * l, w * 1.15 * math.sin(TAU * j / 10))) for j in range(10)])
    m = S("plaster", tint)
    grid(s, m, rows, True, True)
    sway = 0.06 * l * math.sin(4.4)
    grid(s, m, [[q @ Vector((sway, 0.46 * l, 0)), q @ Vector((sway + 0.01, 0.48 * l, 0.01))], [q @ Vector((sway - 0.13 * l, 0.72 * l, 0.03 * l)), q @ Vector((sway + 0.13 * l, 0.72 * l, -0.02 * l))]])
    for sx in (-1, 1):
        grid(s, m, [[q @ Vector((sx * 0.13 * l, -0.18 * l, 0)), q @ Vector((sx * 0.13 * l, -0.06 * l, 0))], [q @ Vector((sx * 0.30 * l, -0.04 * l, 0.01)), q @ Vector((sx * 0.24 * l, 0.04 * l, 0.01))]])
    if mark:
        for t in (0.25, 0.5, 0.72):
            grid(s, S("plaster", mark), [[p + Vector((0, 0, 0.004)) for p in rows[k][1:5]] for k in (int(t * 10) - 1, int(t * 10), int(t * 10) + 1)])


def ribs(s, x, y, turn, n=7, k=1.0, tint="6c6458"):
    """What's left of a boat: her keel and her ribs, some of her planks."""
    m, q = S("planks", tint), T(x, y, 0) @ RZ(turn)
    s.tube(m, [q @ Vector((-0.75 * n * k / 2, 0, 0.05)), q @ Vector((0, 0, 0.0)), q @ Vector((0.75 * n * k / 2, 0, 0.12)), q @ Vector((0.75 * n * k / 2 + 0.5 * k, 0, 0.9 * k))], 0.11 * k, 7)
    for i in range(n):
        t = (i + 0.5) / n
        px, wide = (t - 0.5) * 0.75 * n * k, (0.55 + 0.75 * math.sin(math.pi * (0.15 + 0.7 * t))) * k
        for side in (-1, 1):
            h = s.r.uniform(0.45, 1.0) * 1.5 * k
            s.tube(m, [q @ Vector((px, side * wide * math.sin(min(1.0, u * 1.25) * HALF), h * u ** 1.7)) for u in [j / 8 for j in range(9)]], [0.075 * k * (1 - 0.055 * j) for j in range(9)], 7)
    for z, a, b in ((0.10, 0.1, 0.9), (0.26, 0.15, 0.7), (0.46, 0.3, 0.6)):
        for side in (-1, 1):
            u = (z / (1.1 * k)) ** (1 / 1.7)
            pts = []
            for j in range(8):
                t = a + (b - a) * j / 7
                pts.append(q @ Vector(((t - 0.5) * 0.75 * n * k, side * ((0.55 + 0.75 * math.sin(math.pi * (0.15 + 0.7 * t))) * k * math.sin(min(1, u * 1.25) * HALF) + 0.05), z)))
            grid(s, m, [[p + Vector((0, 0, -0.08)) for p in pts], [p + Vector((0, 0, 0.08)) for p in pts]], False)


def coral(s, x, y, k=1.0, tint="b06058", seed=0):
    """A bush of it, dead or dying."""
    m = S("plaster", tint)

    def grow(p, d, l, r, n):
        q = p + d * l
        s.tube(m, [p, p.lerp(q, 0.5) + Vector((s.r.uniform(-1, 1), s.r.uniform(-1, 1), 0)) * l * 0.10, q], [r, r * 0.88, r * 0.78], 7)
        if n == 0:
            s.turned(m, q.x, q.y, q.z, [(0, -r * 0.8), (r * 0.95, 0), (0, r * 0.8)], 8)
            return
        for _ in range(s.r.choice((2, 2, 3))):
            grow(q, (d + Vector((s.r.uniform(-0.8, 0.8), s.r.uniform(-0.8, 0.8), s.r.uniform(-0.1, 0.5)))).normalized(), l * s.r.uniform(0.62, 0.85), r * 0.76, n - 1)
    for i in range(4):
        a = TAU * i / 4 + seed
        grow(Vector((x + 0.08 * k * math.cos(a), y + 0.08 * k * math.sin(a), -0.02)), Vector((0.5 * math.cos(a), 0.5 * math.sin(a), 1)).normalized(), 0.20 * k, 0.042 * k, 3)


def kelp(s, m, p, l, wide=0.09, way=None):
    """A ribbon of weed lying where the water left it, or (way) hanging."""
    d, rows, q = s.r.uniform(0, TAU), [], Vector(p)
    for i in range(15):
        t = i / 14
        w = wide * math.sin(math.pi * (0.08 + 0.88 * t)) ** 0.6
        if way:
            u = Vector((math.cos(d), math.sin(d), 0))
            q = q + Vector((0.02 * math.sin(i * 1.1), 0.01 * math.cos(i * 0.9), -l / 14))
            f = Vector((-u.y, u.x, 0)) * 0.03 * math.sin(i * 1.9)
        else:
            d += s.r.uniform(-0.35, 0.35)
            q = q + Vector((math.cos(d), math.sin(d), 0)) * l / 14
            u = Vector((-math.sin(d), math.cos(d), 0))
            f = Vector((0, 0, 0.02 + 0.025 * abs(math.sin(i * 1.7))))
        rows.append([q - u * w + f * 0.4, q + f, q + u * w + f * 0.2])
    grid(s, m, rows)


@own
def edge(s):
    r, weed, dark = s.r, S("canvas", "34503c"), S("canvas", "2c3a34")
    ribs(s, 6.6, 1.4, 1.25, 7, 1.15)
    ribs(s, -7.6, -1.2, 1.9, 6, 0.9, "5c5448")
    for i in range(26):                                                      # weed where it fell
        x, y = r.uniform(-9, 9), r.uniform(-5, 6.0)
        kelp(s, weed if i % 3 else dark, (x, y, 0.012), r.uniform(0.5, 1.5) * (0.6 if clear(x, y) else 1), 0.05 if clear(x, y) else 0.09)
    for i in range(30):                                                      # and hung on what's standing
        x = r.uniform(-9.4, -7.4) if i % 2 else r.uniform(7.8, 9.6)
        kelp(s, weed if i % 3 else dark, (x, 2.3 + r.uniform(-0.2, 0.3), r.uniform(1.3, 2.1)), r.uniform(0.5, 1.1), 0.05, True)
    for x, y, k, t in ((-5.4, 4.9, 1.5, "a8584c"), (-4.7, 5.6, 1.1, "c09070"), (5.2, 5.6, 1.4, "a05878"), (7.6, 4.6, 1.2, "c07848"), (-8.0, 2.0, 1.2, "905070"), (2.0, 6.0, 0.8, "b08868"), (-6.9, 0.8, 0.9, "b06050"), (8.4, -1.2, 1.3, "a86050")):
        coral(s, x, y, k, t, x)
    for i in range(60):                                                      # shells and starfish
        x, y = r.uniform(-8, 8), r.uniform(-5, 6)
        k = r.uniform(0.02, 0.05)
        if i % 4:
            s.turned(S("plaster", r.choice(["d8c8b0", "c0a898", "e0d8d0"])), x, y, 0.004, [(k * 1.3, 0), (k * 1.1, k * 0.3), (k * 0.5, k * 0.62), (0, k * 0.72)], 9, RX(r.uniform(-0.4, 0.4)))
        else:
            m, q = S("plaster", r.choice(["b05838", "a04848", "c08848"])), T(x, y, 0.02) @ RZ(r.uniform(0, TAU))
            for a in range(5):
                u = TAU * a / 5
                s.tube(m, [q @ Vector((0, 0, 0.01)), q @ Vector((0.09 * math.cos(u), 0.09 * math.sin(u), 0.0)), q @ Vector((0.16 * math.cos(u + 0.1), 0.16 * math.sin(u + 0.1), -0.008))], [0.034, 0.024, 0.006], 7)
    s.rubble(S("rock", "7c8890"), -9, -5, 9, 6.2, 150, 0.02, 0.12)
    for i in range(9):                                                       # pools the sea forgot
        x, y = ((-2.6, 4.1), (2.0, 3.6), (4.4, 1.0), (-4.6, 1.6), (-1.0, -2.4), (3.0, -2.6), (-5.6, -1.6), (0.6, 5.2), (6.0, -2.0))[i]
        b = s.mesh(paint("Water|0c2a34"))
        k = 0.5 + 0.12 * (i % 4)
        b.faces.new([b.verts.new((x + k * 1.5 * math.cos(TAU * j / 28) * (1 + 0.18 * math.sin(j * 1.3 + i)), y + k * 0.8 * math.sin(TAU * j / 28) * (1 + 0.18 * math.cos(j * 0.9 + i)), 0.010 + 0.0006 * i)) for j in range(28)])
    for j in range(6):                                                       # fish that stayed
        x, y = r.uniform(-5, 5), r.uniform(2.2, 5.6)
        fish(s, T(x, y, 0.04) @ RZ(r.uniform(0, TAU)) @ RY(HALF), r.uniform(0.18, 0.34), "98a4b0")
    # A chest, open; what spilled out of it
    w, br = S("planks", "7a5c44"), S("brass", "c8a868")
    q = T(4.7, 3.1, 0.0) @ RZ(-0.5) @ RX(-0.10)
    for a, b_, c, d in ((0, -0.25, 0.86, 0.04), (0, 0.25, 0.86, 0.04), (-0.41, 0, 0.04, 0.5), (0.41, 0, 0.04, 0.5)):
        slab(s, w, q, c, d, 0.42, (a, b_, 0.21))
    slab(s, w, q, 0.84, 0.5, 0.04, (0, 0, 0.02))
    lid = q @ T(0, 0.26, 0.42) @ RX(-1.05)
    grid(s, w, [[lid @ Vector((x, -0.26 - 0.26 * math.cos(u), 0.20 * math.sin(u))) for u in [math.pi * j / 10 for j in range(11)]] for x in (-0.43, 0.43)])
    for x in (-0.3, 0.3):
        slab(s, br, q, 0.06, 0.55, 0.43, (x, 0, 0.215))
        grid(s, br, [[lid @ Vector((x + dx, -0.26 - 0.272 * math.cos(u), 0.212 * math.sin(u))) for u in [math.pi * j / 10 for j in range(11)]] for dx in (-0.03, 0.03)])
    for i in range(150):
        in_ = i < 90
        p = q @ Vector((r.uniform(-0.36, 0.36), r.uniform(-0.2, 0.2), 0.36 + r.uniform(0, 0.09))) if in_ else Vector((4.7 + r.gauss(-0.25, 0.32), 2.65 + r.gauss(0, 0.26), 0.012 + r.uniform(0, 0.02)))
        s.turned(br, p.x, p.y, p.z, [(0, -0.004), (0.024, -0.004), (0.024, 0.004), (0, 0.004)], 10, RX(r.uniform(-0.5, 0.5) * (1 if in_ else 0.3)) @ RY(r.uniform(-0.4, 0.4)))
    # A cannon, half sunk; her chain running over the lip
    iron = S("plates", "5a5c60")
    s.turned(iron, -5.0, 3.4, 0.22, [(0, -0.85), (0.07, -0.84), (0.09, -0.74), (0.21, -0.70), (0.23, -0.55), (0.20, -0.5), (0.18, 0.1), (0.20, 0.12), (0.20, 0.18), (0.155, 0.2), (0.13, 0.95), (0.17, 1.02), (0.17, 1.10), (0.10, 1.11), (0.09, 0.8), (0, 0.8)], 24, RZ(0.9) @ RX(HALF - 0.16))
    for i in range(34):
        t = i / 33
        p = Vector((3.4 - 2.8 * t, 5.2 + 3.1 * t, 0.07 + 0.10 * math.sin(t * 9) ** 2 * (t < 0.55) - 5.0 * max(0, t - 0.62) ** 1.3))
        s.take(__import__("make_totems").ring(0.085, 0.020, iron, matrix=T(*p) @ RZ(0.83) @ RX(HALF if i % 2 else 0.25) @ Matrix.Diagonal((1.5, 1, 1, 1)), steps=14, sides=6))
    skull(s, -4.1, 3.0, 0.0, 0.6, 1.0)
    skull(s, 3.4, 2.4, -0.02, -0.7, 0.95)
    bones(s, spots(s, 26, -7, -4, 7, 5.6))
    # Lanterns on poles, the last ones anyone put up
    for x, y, a in ((5.4, 4.6, -0.10), (-6.6, 2.8, 0.12)):
        pole = S("planks", "6a5a4c")
        top = Vector((x + a * 2.4, y, 2.4))
        s.tube(pole, [(x, y, -0.1), (x + a * 1.2, y + 0.03, 1.2), top], [0.06, 0.05, 0.04], 8)
        s.tube(pole, [top + Vector((0, 0, -0.15)), top + Vector((-0.45 * math.copysign(1, x), 0, 0.0))], 0.028, 6)
        l = top + Vector((-0.42 * math.copysign(1, x), 0, -0.42))
        s.cable(top + Vector((-0.42 * math.copysign(1, x), 0, 0)), l + Vector((0, 0, 0.18)), 0.0, 0.008)
        s.turned(Glow("ffb050", 3.2), l.x, l.y, l.z, [(0, -0.10), (0.06, -0.09), (0.07, 0), (0.05, 0.09), (0, 0.10)], 12)
        for j in range(4):
            u = TAU * j / 4 + 0.4
            s.tube(iron, [l + Vector((0.09 * math.cos(u), 0.09 * math.sin(u), -0.13)), l + Vector((0.09 * math.cos(u), 0.09 * math.sin(u), 0.13))], 0.008, 4)
        for z0, z1 in ((-0.16, -0.12), (0.12, 0.20)):
            s.turned(iron, l.x, l.y, l.z, [(0, z0), (0.11, z0), (0.11 if z0 < 0 else 0.03, z1), (0, z1)], 14)
    ice = S("ice", "a8c8d8")                                                 # the last of the ice, away to the left
    for i in range(16):
        x, y, h = r.uniform(-17, -10.5), r.uniform(1.5, 7.5), r.uniform(0.6, 2.4)
        s.tube(ice, [(x, y, -0.2), (x + r.uniform(-0.4, 0.4), y, h)], [0.4 * h * 0.5, 0.01], 5)


@own
def crypt(s):
    st, dk = S("blocks", "a09cac"), S("blocks", "7c788c")
    for x in (-1, 1):                                                        # niches down the walls: the dead in rows
        for y in (-1.4, 2.6, 6.6, 10.0):
            for z in (1.75, 2.55, 3.35):
                q = (wallL if x < 0 else wallR)(x * 7.68, y, z)
                slab(s, S("canvas", "08060c"), q, 1.9, 0.03, 0.56, (0, -0.005, 0.08))
                for a, b, c, d in ((0, 0.40, 2.1, 0.12), (0, -0.24, 2.1, 0.10), (-1.0, 0.08, 0.12, 0.6), (1.0, 0.08, 0.12, 0.6)):
                    slab(s, dk, q, c, 0.22, d, (a, -0.09, b))
                for i in range(5):
                    if s.r.random() < 0.8:
                        p = q @ Vector((-0.72 + 0.36 * i, -0.13, -0.18))
                        skull(s, p.x, p.y, p.z, x * -HALF + s.r.uniform(-0.4, 0.4), 1.25)
    for y in (0.6, 8.6):                                                     # torn banners between the piers
        for x in (-1, 1):
            cloth(s, S("canvas", "4c1c6a"), T(x * 6.45, y - 0.32, 5.3), 1.25, 2.9, 2, 0.06, 0.35, 0.0, y + x, 20, 14)
            s.tube(S("planks", "4a3a34"), [(x * 6.45 - 0.75, y - 0.32, 5.32), (x * 6.45 + 0.75, y - 0.32, 5.32)], 0.035, 7)
            q = T(x * 6.45, y - 0.42, 4.3)
            s.take(__import__("make_totems").ring(0.24, 0.014, S("brass", "b8a070"), matrix=q @ T(0, -0.06, 0), steps=28, sides=5))
            slab(s, S("brass", "b8a070"), q, 0.03, 0.02, 0.6, (0, -0.06, 0))
    g = Glow("b060ff", 1.3)                                                  # a circle cut in the floor, still warm
    for r, th in ((2.35, 0.012), (2.05, 0.008)):
        s.ring(g, 0, 0.6, 0.012, r, th, RX(HALF), 72)
    for i in range(24):
        a = TAU * i / 24
        q = T(2.2 * math.cos(a), 0.6 + 2.2 * math.sin(a), 0.013) @ RZ(a)
        for k in range(s.r.randint(2, 3)):
            slab(s, g, q @ T(0, (k - 1) * 0.05, 0) @ RZ(s.r.choice([0, 0.7, -0.7, HALF])), 0.12, 0.012, 0.006)
    for i in range(5):
        a, b = HALF + TAU * i / 5, HALF + TAU * (i + 2) / 5
        s.tube(g, [(2.05 * math.cos(a), 0.6 + 2.05 * math.sin(a), 0.010), (2.05 * math.cos(b), 0.6 + 2.05 * math.sin(b), 0.010)], 0.007, 4)
    s.lamp(0, 2.4, 0.4, "a050ff", 60, 0.6, 1.2, 5)
    for x, y in ((-4.0, 5.8), (4.4, 2.6), (-4.3, 1.9), (2.9, 7.4), (-2.6, 7.6), (6.0, 4.6)):      # skulls and bones swept into the corners
        for _ in range(7):
            skull(s, x + s.r.gauss(0, 0.28), y + s.r.gauss(0, 0.2), s.r.choice([0, 0, 0.0, 0.12]), s.r.uniform(0, TAU), s.r.uniform(1.1, 1.35))
        bones(s, [(x + s.r.gauss(0, 0.45), y + s.r.gauss(0, 0.35)) for _ in range(9)])
    for x, y, k in ((-2.9, 4.9, 1.0), (3.9, 4.4, 1.2), (4.5, 7.6, 0.9), (-5.8, 3.0, 1.3)):         # urns
        s.turned(S("plaster", "7c7490"), x, y, 0, [(r * k, h * k) for r, h in ((0.0, 0), (0.12, 0), (0.09, 0.05), (0.18, 0.2), (0.21, 0.34), (0.15, 0.48), (0.09, 0.54), (0.13, 0.60), (0.10, 0.61), (0.07, 0.55))], 24)
    for x, y in [(x * 4.35, y) for x in (-1, 1) for y in (-3.4, 0.6, 4.6, 8.6)] + [(-1.9, 11.2), (1.9, 11.2)]:       # candles at every pier
        for _ in range(6):
            a, b, h = x + s.r.gauss(0, 0.17), y - 0.55 + s.r.gauss(0, 0.14), s.r.uniform(0.06, 0.26)
            s.turned(S("plaster", "d8ccb0"), a, b, 0, [(0.045, 0), (0.028, 0.012), (0.024, h), (0.018, h + 0.004), (0, h - 0.008)], 9)
            s.turned(Glow("ffb050", 4), a, b, h, [(0, 0), (0.008, 0.015), (0, 0.05)], 6)
    for x in (-1, 1):
        s.lamp(x * 4.2, 4.0, 0.7, "ffa050", 40, 0.2, 1.3, 4)
    root = S("rock", "5c4c48")                                               # roots down from the vault
    for i in range(9):
        x, y = s.r.choice((-1, 1)) * s.r.uniform(3.2, 7.4), s.r.uniform(0, 11)
        p, pts = Vector((x, y, 8.0)), []
        for k in range(8):
            pts.append(p.copy())
            p += Vector((s.r.uniform(-0.25, 0.25), s.r.uniform(-0.25, 0.25), -s.r.uniform(0.25, 0.6)))
        s.tube(root, pts, [0.06 * (1 - k / 8.5) for k in range(8)], 6)
    web = paint("Glass|b0a8c0")
    for x, y, z in ((-7.5, 11.5, 5.2), (7.5, 11.5, 5.0), (-4.7, 4.2, 5.0), (4.7, 0.3, 5.0)):
        sx = 1 if x < 0 else -1
        for k in range(6):
            u = HALF * k / 5
            s.tube(web, [(x, y, z), (x + sx * 1.0 * math.cos(u), y - 0.1, z - 1.0 * math.sin(u))], 0.003, 3)
        for r in (0.3, 0.5, 0.7, 0.9):
            s.tube(web, [(x + sx * r * math.cos(HALF * k / 5), y - 0.1 * r, z - r * math.sin(HALF * k / 5) * 0.97) for k in range(6)], 0.002, 3)
    s.rubble(dk, -7.4, -4, 7.4, 11, 90, 0.03, 0.14)
    leaves(s, spots(s, 60, -6, -3, 6, 10, None), ["3a3040", "4a4048"], 0.04)
    del st


def mound(x, y):
    """How the graveyard's ground rises (Set.ground's own sum)."""
    return noise.fractal(Vector((x * 0.28, y * 0.28, 0.0)), 1.0, 2.0, 5) * 0.55 * min(1.0, max(0.0, math.hypot(x / 1.5, y) - 1.6) / 2.0)


@own
def graveyard(s):
    lie = lambda x, y: mound(x, y) * min(1.0, max(0.0, (abs(x) - 1.7) / 1.5))      # noqa: E731
    path = lambda x, y: abs(x) < 1.65                                                                                                                                    # noqa: E731
    g, dry = S("grass", "98a898"), S("grass", "b0a880")
    grass(s, g, [(x, y, lie(x, y)) for x, y in spots(s, 520, -13, -5, 13, 15, path)], 0.24, 9, 0.16)
    grass(s, dry, [(x, y, lie(x, y)) for x, y in spots(s, 170, -13, -4, 13, 15, path)], 0.42, 7, 0.14)
    grass(s, g, [(s.r.choice((-1, 1)) * s.r.uniform(1.45, 1.75), s.r.uniform(-6, 13), 0.03) for _ in range(120)], 0.16, 8, 0.10)
    for x in (-1.55, 1.55):
        flagstone_edge(s, S("rock", "98a0a8"), x, 4.6, 13)                  # (not where the match's old flags lie: set_table.py)
    for x, y in spots(s, 420, -9, -4, 9, 13, None):
        leaves(s, [(x, y)], ["6a4a30", "4a3a30", "7a5838", "3c3430"], 0.055, 0.045 if path(x, y) else lie(x, y) + 0.05)
    st = "98a0ac"
    angel(s, -4.4, 7.2, 0.25)
    angel(s, 4.6, 7.4, -0.25)
    # A grave dug and waiting, its earth beside it, the spade stood in it
    s.box(S("canvas", "060608"), -5.4, 2.6, lie(-5.4, 2.6) + 0.05, 0.9, 1.9, 0.03, 0.15, 0)
    for i in range(16):
        a = TAU * i / 16
        s.rock(S("soil", "8a8078"), -5.4 + 0.62 * math.cos(a), 2.6 + 1.12 * math.sin(a), lie(-5.4, 2.6) - 0.02, 0.42, 0.4, 0.22, i, 0.4, 2, i, True)
    s.rock(S("soil", "8a8078"), -4.0, 2.9, lie(-4.0, 2.9) - 0.12, 1.1, 1.7, 0.75, 5, 0.4, 4, 0.2, True)
    s.tube(S("planks", "8c7454"), [(-3.9, 2.7, 0.35), (-3.75, 2.5, 1.45)], 0.02, 7)
    s.tube(S("planks", "8c7454"), [(-3.87, 2.5, 1.46), (-3.63, 2.5, 1.44)], 0.022, 7)
    s.box(S("plates", "7c8088"), -3.93, 2.74, 0.18, 0.22, 0.02, 0.28, 0.1, 0, tilt=0.15)
    for x, y in ((-3.0, 2.6), (3.2, 3.2), (-6.2, 6.0), (6.6, 4.2), (3.9, 6.9), (-3.6, 6.7)):          # flowers, candles left
        z = lie(x, y)
        for _ in range(7):
            a, b, h = x + s.r.gauss(0, 0.10), y - 0.2 + s.r.gauss(0, 0.07), s.r.uniform(0.10, 0.22)
            s.tube(S("grass", "a0b890"), [(a, b, z), (a + 0.01, b, z + h)], 0.004, 4)
            s.turned(S("plaster", s.r.choice(["c03848", "d8d0d8", "8a50a8"])), a + 0.01, b, z + h, [(0, 0), (0.024, 0.012), (0.030, 0.03), (0.012, 0.022), (0, 0.03)], 9)
        s.turned(S("plaster", "c8c0b0"), x + 0.25, y - 0.2, z, [(0.03, 0), (0.03, 0.12), (0, 0.12)], 9)
        s.turned(Glow("ffb050", 4), x + 0.25, y - 0.2, z + 0.12, [(0, 0), (0.008, 0.015), (0, 0.05)], 6)
    ivy = ["3c5a48", "2c4a3c", "4a6a50"]                                      # ivy up the posts and the mausoleum
    for x0, y0, w, h in ((-2.2, 8.9, 0.56, 1.9), (2.2, 8.9, 0.56, 1.7), (-6, 8.9, 0.56, 2.0), (6, 8.9, 0.56, 1.8), (-2.2, 15.15, 1.1, 3.6), (2.1, 15.15, 1.2, 2.8), (10, 8.9, 0.56, 2.0), (-10, 8.9, 0.56, 2.0)):
        for i in range(int(130 * w * h / 1.4)):
            u, v = s.r.uniform(-0.5, 0.5), s.r.random() ** 1.6
            if abs(u) > 0.5 - 0.42 * v * s.r.random():
                continue
            b = s.mesh(S("grass", s.r.choice(ivy)))
            a, k = s.r.uniform(0, TAU), s.r.uniform(0.035, 0.07)
            q = T(x0 + u * w * (1.15 - 0.6 * v), y0 - s.r.uniform(0.0, 0.05), 0.02 + v * h) @ RX(HALF + s.r.uniform(-0.6, 0.1)) @ RZ(a)
            b.faces.new([b.verts.new(q @ Vector(p)) for p in ((0, -k, 0), (k, -k * 0.1, 0.01), (0, k * 1.2, 0), (-k, -k * 0.1, 0.01))])
    for x, y, z, t in ((6.0, 5.2, 0, 0.4), (-8.0, 4.0, 0, 1.1)):               # fallen boughs
        pts = [Vector((x, y, lie(x, y) + 0.08))]
        for k in range(5):
            pts.append(pts[-1] + Vector((0.45 * math.cos(t), 0.45 * math.sin(t), s.r.uniform(-0.04, 0.08))))
        s.tube(S("rock", "8a7a70"), pts, [0.07, 0.06, 0.05, 0.035, 0.025, 0.01], 7)
    del st


@own
def clocktower(s):
    wd, br, ir = S("planks", "7c6248"), S("brass", "b0a088"), S("plates", "6a625a")
    # The clockmaker's bench, his tools, his drawings, a lamp
    s.box(wd, -5.9, 2.6, 0.80, 0.9, 2.4, 0.07, 0, 0.01)
    for a in (-0.38, 0.38):
        for b in (-1.1, 1.1):
            s.box(wd, -5.9 + a, 2.6 + b, 0, 0.08, 0.08, 0.8, 0, 0.01)
    s.box(wd, -6.5, 2.6, 1.0, 0.06, 2.4, 1.1, 0, 0.01)
    for i in range(9):
        z, y = 1.25 + 0.36 * (i % 2) + 0.1 * (i % 3), 1.6 + 0.25 * i
        s.tube(ir, [(-6.44, y, z), (-6.44, y, z + 0.24)], 0.012, 6)
        s.box(ir if i % 2 else br, -6.43, y, z + 0.22, 0.03, 0.09, 0.05, 0, 0)
    for i in range(12):
        s.gear(br, -5.9 + s.r.uniform(-0.3, 0.25), 1.7 + 0.16 * i, 0.89, s.r.uniform(0.05, 0.13), 0.014, s.r.choice([10, 12, 16]), RX(HALF))
    s.turned(br, -5.75, 3.6, 0.87, [(0.07, 0), (0.07, 0.02), (0.012, 0.03), (0.012, 0.34), (0, 0.34)], 16)
    s.turned(S("plates", "2c4a3c"), -5.65, 3.55, 1.12, [(0.12, 0), (0.10, 0.06), (0.03, 0.10)], 18)
    s.lamp(-5.6, 3.5, 1.1, "ffd080", 40, 0.1, 1.6, 4)
    paper(s, [(-4.9 + s.r.gauss(0, 0.8), 2.8 + s.r.gauss(0, 0.9)) for _ in range(16)] + spots(s, 10, -7, -4, 7, 7, None), ("d8ccac", "c8b890"), 0.34, 0.46)
    # Weights on their chains, ropes, a ladder, stairs climbing out of sight
    for x, y, z in ((-2.9, 7.2, 2.4), (-3.4, 7.3, 1.2), (3.5, 7.0, 3.0)):
        s.turned(ir, x, y, z, [(0, 0), (0.17, 0.02), (0.17, 0.75), (0.10, 0.82), (0.03, 0.84), (0.03, 0.95), (0, 0.95)], 20)
        for i in range(int((9 - z - 1) / 0.14)):
            s.ring(ir, x, y, z + 1.0 + 0.14 * i, 0.05, 0.014, RZ(HALF * (i % 2)), 9)
    for sx in (-0.24, 0.24):
        s.tube(wd, [(7.3, 3.6 + sx, 0), (7.65, 3.6 + sx, 4.6)], 0.035, 6)
    for i in range(13):
        s.tube(wd, [(7.32 + 0.027 * i, 3.36, 0.3 + 0.34 * i), (7.32 + 0.027 * i, 3.84, 0.3 + 0.34 * i)], 0.02, 5)
    for i in range(15):
        a = 0.6 + 0.34 * i
        s.box(wd, -6.3 + 0.75 * math.cos(a), -2.4 + 0.75 * math.sin(a), 0.32 * i, 1.0, 0.34, 0.05, a, 0.008)
        s.tube(ir, [(-6.3 + 1.2 * math.cos(a), -2.4 + 1.2 * math.sin(a), 0.32 * i), (-6.3 + 1.2 * math.cos(a), -2.4 + 1.2 * math.sin(a), 0.32 * i + 0.9)], 0.012, 5)
    s.tube(ir, [(-6.3, -2.4, 0), (-6.3, -2.4, 6)], 0.09, 10)
    s.tube(br, [(-6.3 + 1.2 * math.cos(0.6 + 0.34 * i), -2.4 + 1.2 * math.sin(0.6 + 0.34 * i), 0.32 * i + 0.9) for i in range(15)], 0.022, 6)
    for x, y in ((6.6, 1.2), (6.9, 5.0), (-3.0, 5.6)):                        # coils of rope, oil cans, crates of parts
        for k in range(5):
            s.ring(S("canvas", "b8a078"), x, y, 0.03 + 0.055 * k, 0.26 - 0.02 * (k % 2), 0.03, RX(HALF), 20)
    s.crate(5.6, 5.6, 0, 0.7, 0.3, "8a7050")
    s.crate(5.7, 5.7, 0.7, 0.5, 0.7, "8a7050")
    s.crate(-6.6, 5.0, 0, 0.7, 0.1, "8a7050")
    for i in range(9):
        s.gear(br, 5.3 + s.r.uniform(-1.6, 1.0), 4.2 + s.r.uniform(-1.2, 0.9), 0.02, s.r.uniform(0.08, 0.22), 0.03, s.r.choice([12, 16, 20]), RX(HALF))
    s.gear(br, -4.9, 5.0, 0.62, 0.62, 0.09, 20, RX(-0.25))
    for x, y in ((-5.4, 1.2), (6.2, 2.2)):
        s.turned(br, x, y, 0 if x > 0 else 0.0, [(0, 0), (0.09, 0), (0.09, 0.1), (0.02, 0.17), (0.015, 0.2), (0, 0.2)], 16)
        s.tube(br, [(x + 0.07, y, 0.07), (x + 0.16, y, 0.16), (x + 0.24, y, 0.25)], [0.014, 0.009, 0.004], 6)
    for i, (x, z) in enumerate(((-7.62, 1.4), (7.62, 1.6))):                  # charts of the stars, pinned up
        q = (wallL if x < 0 else wallR)(x, 0.2 if i else -0.2, z + 0.5)
        slab(s, S("plaster", "d0c098"), q, 1.3, 0.01, 0.95, (0, -0.06, 0))
        for r in (0.14, 0.26, 0.38):
            s.take(__import__("make_totems").ring(r, 0.009, S("plaster", "4a3828"), matrix=q @ T(0, -0.07, 0), steps=36, sides=4))
        text(s, S("plaster", "4a3828"), "ANNO XI", q @ T(-0.42, -0.07, 0.36), 0.10, 0.003)
        s.turned(S("plaster", "4a3828"), 0, 0, 0, [(0, 0), (0.05, 0)], 16, q @ T(0, -0.068, 0) @ RX(HALF), False)
        for k in range(12):
            slab(s, S("plaster", "4a3828"), q @ T(0, -0.069, 0) @ RY(TAU * k / 12), 0.12, 0.003, 0.014, (0.32, 0, 0))
    s.rubble(S("blocks", "a89c8c"), -7.4, -4, 7.4, 8, 50, 0.015, 0.05)
    leaves(s, spots(s, 40, -7, -4, 7, 8, None), ["7a6a50", "8a7a60"], 0.03)
    pigeon = S("plaster", "7c8088")
    for x, y, z, a in ((-3.2, 6.0, 8.02, 0.3), (-2.8, 6.0, 8.02, -0.3), (3.6, 6.0, 8.02, 0.1), (1.4, 1.5, 8.02, 0.5)):
        q = T(x, y, z) @ RZ(a)
        s.turned(pigeon, 0, 0, 0, [(0, -0.15), (0.03, -0.11), (0.06, 0.0), (0.045, 0.07), (0, 0.11)], 12, q @ T(0, 0, 0.09) @ RX(HALF - 0.4))
        s.turned(pigeon, 0, 0, 0, [(0, -0.035), (0.03, 0), (0, 0.04)], 10, q @ T(0, -0.07, 0.19))


@own
def frozen(s):
    sn, ice = S("snow", "a8b0c0"), S("ice", "b0c8d8")
    for i in range(46):                                                      # snow blown into drifts over the ice
        x, y = s.r.uniform(-10, 10), s.r.uniform(-5, 9)
        if abs(x) < 3.2 and -6 < y < 2.0:
            continue
        flat = False
        w = s.r.uniform(0.7, 2.6)
        s.rock(sn, x, y, -0.05 - (0.02 if flat else 0), w, w * s.r.uniform(0.4, 0.8), 0.13 if flat else s.r.uniform(0.18, 0.5), i, 0.25, 3, s.r.uniform(-0.6, 0.6), True)
    for x, y, k in ((-7.4, 3.6, 1.6), (7.6, 3.6, 1.7), (-3.2, 8.2, 1.5), (3.4, 8.4, 1.7), (-9, -2, 1.8), (9.4, 0, 2.0)):       # spears of it
        for i in range(8):
            a, d = s.r.uniform(0, TAU), s.r.uniform(0, 0.6)
            h = k * s.r.uniform(0.4, 1.0)
            o = Vector((x + d * math.cos(a), y + d * math.sin(a), -0.1))
            s.tube(ice, [o, o + Vector((0.28 * h * math.cos(a), 0.28 * h * math.sin(a), h))], [0.14 * k * 0.7, 0.004], 5)
    wreck_ = S("planks", "7a7480")                                            # more of the hull: planking, deck, a torn sail, barrels frozen in
    for z, a, b in ((0.35, -6.9, 0.2), (0.62, -6.8, -0.9), (1.25, -6.5, -2.4), (1.85, -6.5, -3.4), (2.2, -6.4, -4.4)):
        for k in range(int((b - a) / 1.3) + 1):
            x0 = a + 1.3 * k
            s.box(wreck_, x0 + 0.6, 7.70 - 0.05 * z, z, min(1.25, b - x0 + 0.4), 0.05, 0.24, s.r.uniform(-0.03, 0.03), 0.006, lean=s.r.uniform(-0.03, 0.03))
    cloth(s, S("canvas", "a8a8a8"), T(-2.1, 8.55, 5.2) @ RY(0.3), 3.2, 3.4, 3, 0.22, 0.6, 0.35, 3, 30, 18)
    for a, b in (((-1.0, 8.8, 7.0), (-6.4, 8.0, 2.4)), ((-1.0, 8.8, 7.0), (2.4, 9.6, 0.4)), ((-1.6, 8.7, 5.0), (-5.0, 8.0, 2.4))):
        s.cable(a, b, 0.3, 0.018, S("canvas", "8a8070"))
    for i in range(44):                                                      # icicles along it
        x = -6.8 + 0.14 * i
        s.tube(ice, [(x, 7.62, 0.98), (x + 0.01, 7.62, 0.98 - s.r.uniform(0.10, 0.45))], [0.022, 0.002], 5)
    for x, y, a in ((-3.4, 6.7, 0.4), (2.6, 7.0, 1.2)):
        s.turned(wreck_, x, y, 0.12, [(0, -0.4), (0.22, -0.4), (0.28, -0.1), (0.28, 0.1), (0.22, 0.4), (0, 0.4)], 20, RZ(a) @ RX(HALF - 0.15))
        for d in (-0.26, 0.26):
            s.turned(S("plates", "6a6a70"), x, y, 0.12, [(0.262, d - 0.025), (0.272, d), (0.262, d + 0.025)], 20, RZ(a) @ RX(HALF - 0.15))
        s.rock(sn, x, y, 0.22, 0.5, 0.7, 0.18, x, 0.2, 3, a, True)
    # A camp by the fire: a tent, furs, logs, a sledge
    c = S("canvas", "8a7a68")
    q = T(6.0, 6.6, 0) @ RZ(-0.5)
    for i in range(7):
        a = TAU * i / 7
        s.tube(S("planks", "7a6450"), [q @ Vector((1.25 * math.cos(a), 1.25 * math.sin(a), 0)), q @ Vector((-0.12 * math.cos(a), -0.12 * math.sin(a), 2.75))], 0.028, 5)
    grid(s, c, [[q @ Vector((1.27 * (1 - 0.93 * t) * math.cos(a) * (1 + 0.03 * math.sin(a * 7)), 1.27 * (1 - 0.93 * t) * math.sin(a) * (1 + 0.03 * math.sin(a * 7)), 2.45 * t - 0.08 * math.sin(math.pi * t))) for a in [-1.2 + 5.6 * k / 40 for k in range(41)]] for t in [j / 10 for j in range(11)]])
    for i in range(7):
        s.tube(S("planks", "7a6450"), [(3.2 + 0.12 * (i % 4), 5.2 + 0.13 * (i // 4) + 0.1 * i % 0.2, 0.07 + 0.12 * (i // 4)), (4.0 + 0.12 * (i % 4), 5.5 + 0.13 * (i // 4), 0.07 + 0.12 * (i // 4))], 0.062, 8)
    q = T(4.6, 3.0, 0) @ RZ(0.8)
    for sx in (-0.26, 0.26):
        s.tube(S("planks", "8a6c50"), [q @ Vector((sx, -0.95, 0.28)), q @ Vector((sx, -0.8, 0.05)), q @ Vector((sx, 0.0, 0.03)), q @ Vector((sx, 0.8, 0.04))], 0.02, 6)
        for a in (-0.5, 0.0, 0.5):
            s.tube(S("planks", "8a6c50"), [q @ Vector((sx, a, 0.04)), q @ Vector((sx, a, 0.24))], 0.015, 5)
    for i in range(7):
        slab(s, S("planks", "8a6c50"), q, 0.62, 0.08, 0.02, (0, -0.6 + 0.2 * i, 0.25))
    tarp(s, S("canvas", "6a5444"), *(q @ Vector((0, 0.1, 0))).xy, 0.62, 1.0, 0.52, 0.8, 2.0, 14)
    s.rubble(ice, -9, -4, 9, 8, 70, 0.02, 0.10)


@own
def casino(s):
    gold, red, wood = S("brass", "c8b48c"), S("canvas", "7a1420"), S("planks", "5a2c20")
    # Drapes between gilded panels, a swag over each
    for i in range(7):
        x = -7.8 + 2.6 * i
        for sx in (-0.42, 0.42):
            if abs(x + sx) < 8.6:
                cloth(s, red, T(x + sx, 10.62, 5.15), 0.62, 4.95, 3, 0.075, 0, 0, i + sx, 26, 12, 0.18)
        if i < 6:
            cloth(s, red, T(x + 1.3, 10.55, 5.35), 2.6, 0.62, 0, 0.05, 0, 0.42, i, 26, 8)
            s.tube(gold, [(x + 2.6 * k / 12, 10.50, 4.78 - 0.42 * 0.5 * 4 * (k / 12) * (1 - k / 12)) for k in range(13)], 0.022, 6)
    for sx in (-1, 1):                                                       # and pictures down the sides
        for y, t in ((-3.6, 0), (0.0, 1), (5.0, 2), (9.0, 3)):
            q = (wallL if sx < 0 else wallR)(sx * 8.82, y, 3.3)
            w, h = (1.5, 1.05) if t % 2 else (1.0, 1.4)
            slab(s, S("plaster", ["2c3a34", "4a3428", "24304a", "3a2430"][t]), q, w, 0.03, h, (0, -0.05, 0))
            if t % 2:                                                        # hills and a moon
                for k in range(3):
                    grid(s, S("plaster", ["5a6a50", "3c4c40", "24302c"][k]), [[q @ Vector((-w / 2 + w * i / 14, -0.068 - 0.002 * k, -h / 2 + (h * (0.55 - 0.15 * k) + 0.10 * math.sin(i * 0.8 + k * 2 + y)) * e)) for i in range(15)] for e in (0, 1)])
                s.turned(S("plaster", "e0d0a0"), 0, 0, 0, [(0, 0), (0.09, 0)], 20, q @ T(w * 0.25, -0.067, h * 0.28) @ RX(HALF), False)
            else:                                                            # somebody's founder
                s.turned(S("plaster", "1c1814"), 0, 0, 0, [(0, 0), (0.36, 0)], 26, q @ T(0, -0.067, -h * 0.42) @ Matrix.Diagonal((1, 1, 1.35, 1)) @ RX(HALF), False)
                s.turned(S("plaster", "a87c60"), 0, 0, 0, [(0, 0), (0.15, 0)], 24, q @ T(0, -0.070, h * 0.12) @ Matrix.Diagonal((0.86, 1, 1.2, 1)) @ RX(HALF), False)
                s.turned(S("plaster", "241a14"), 0, 0, 0, [(0, 0), (0.16, 0)], 24, q @ T(0, -0.069, h * 0.17) @ Matrix.Diagonal((0.95, 1, 1.15, 1)) @ RX(HALF), False)
                slab(s, S("plaster", "d8d0c0"), q, 0.10, 0.004, 0.16, (0, -0.070, -h * 0.12))
            for a, b, c, d in ((0, h / 2 + 0.05, w + 0.24, 0.12), (0, -h / 2 - 0.05, w + 0.24, 0.12), (-w / 2 - 0.05, 0, 0.12, h + 0.1), (w / 2 + 0.05, 0, 0.12, h + 0.1)):
                slab(s, gold, q, c, 0.09, d, (a, -0.06, b))
            for a in (-w / 2 - 0.06, w / 2 + 0.06):
                for b in (-h / 2 - 0.05, h / 2 + 0.05):
                    s.turned(gold, 0, 0, 0, [(0, 0.06), (0.06, 0.04), (0.10, 0.0)], 12, q @ T(a, -0.09, b) @ RX(HALF))
            p = q @ Vector((0, -0.28, h / 2 + 0.22))
            s.tube(gold, [q @ Vector((0, -0.05, h / 2 + 0.2)), p], 0.012, 5)
            slab(s, Glow("ffd890", 3), q, 0.4, 0.05, 0.03, (0, -0.28, h / 2 + 0.2))
    # The bar at the back, its bottles lit
    q = T(0, 10.55, 1.35)
    shelf(s, q, 3.4, 5, "ffb050")
    s.box(wood, 0, 9.7, 0, 4.4, 0.5, 1.06, 0, 0.02)
    s.box(S("marble", "4a3c3c"), 0, 9.62, 1.06, 4.7, 0.75, 0.06, 0, 0.015)
    for i in range(6):
        s.box(gold, -1.83 + 0.73 * i, 9.43, 0.12, 0.6, 0.02, 0.8, 0, 0)
        s.box(wood, -1.83 + 0.73 * i, 9.415, 0.17, 0.5, 0.02, 0.7, 0, 0)
    s.tube(gold, [(-2.2, 9.3, 0.2), (2.2, 9.3, 0.2)], 0.025, 8)
    s.lamp(0, 9.0, 2.4, "ffb860", 160, 0.8, 1.6, 6)
    for x, y in [(-1.6 + 0.8 * i, 9.0) for i in range(5)] + [(-5.4, 4.9), (-4.6, 4.0), (-3.0, 4.0), (-2.3, 4.6), (2.5, 4.6), (3.4, 4.2), (4.9, 4.2), (5.7, 4.9)] + [(sx * 7.45, y) for sx in (-1, 1) for y in (-0.6, 0.7, 4.4, 5.6)]:
        s.turned(gold, x, y, 0, [(0, 0), (0.2, 0), (0.2, 0.02), (0.03, 0.05), (0.03, 0.66), (0.10, 0.70)], 18)      # stools
        s.turned(red, x, y, 0.70, [(0.17, 0), (0.19, 0.03), (0.18, 0.08), (0, 0.10)], 20)
        s.ring(gold, x, y, 0.28, 0.13, 0.010, RX(HALF), 18)
    # Rope on posts, palms, cards and chips let fall, a trolley of champagne
    posts = [(-2.6, 6.9), (-1.3, 7.4), (0, 7.55), (1.3, 7.4), (2.6, 6.9)]
    for x, y in posts:
        s.turned(gold, x, y, 0, [(0, 0), (0.17, 0), (0.17, 0.02), (0.03, 0.06), (0.026, 0.9), (0.05, 0.94), (0.045, 1.0), (0, 1.02)], 18)
    for a, b in zip(posts, posts[1:]):
        s.cable((*a, 0.88), (*b, 0.88), 0.22, 0.026, red)
    for x, y in ((-8.0, 10.0), (8.0, 10.0), (-7.9, 2.4), (7.9, 2.4), (-2.9, 10.1), (2.9, 10.1)):
        s.turned(gold, x, y, 0, [(0, 0), (0.2, 0), (0.28, 0.5), (0.30, 0.52), (0.26, 0.52), (0, 0.46)], 20)
        s.tube(S("planks", "6a5a40"), [(x, y, 0.4), (x + 0.04, y, 1.3)], [0.05, 0.035], 7)
        b = s.mesh(S("grass", "90b070"))
        for i in range(13):
            a, up = TAU * i / 13 + s.r.uniform(-0.2, 0.2), s.r.uniform(0.2, 1.0)
            d, u = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
            o, l = Vector((x + 0.04, y, 1.3)), s.r.uniform(0.6, 0.95)
            spine = [o + d * l * t * (0.5 + 0.5 * t) + Vector((0, 0, l * (up * t - 1.05 * t * t))) for t in [k / 7 for k in range(8)]]
            for k, (p, r) in enumerate(zip(spine, spine[1:])):                # (a frond: leaves either side of its rib)
                w = 0.26 * math.sin(math.pi * (k + 1) / 8.5)
                for sg in (-1, 1):
                    b.faces.new([b.verts.new(c) for c in (p, r, r + u * sg * w + (r - p) * 0.9 - Vector((0, 0, 0.12 * w)))])
    for x, y in spots(s, 60, -7, -4, 7, 9, None):
        q = T(x, y, 0.006) @ RZ(s.r.uniform(0, 3))
        if s.r.random() < 0.4:
            slab(s, S("plaster", "e0dccc"), q, 0.063, 0.088, 0.002)
            slab(s, S("plaster", s.r.choice(["b02020", "181818"])), q, 0.022, 0.03, 0.003)
        else:
            s.turned(S("plaster", s.r.choice(["c02828", "28407a", "d8d0c0", "2a7a48", "d8a830"])), x, y, 0.004, [(0, 0), (0.02, 0), (0.02, 0.006), (0, 0.006)], 10, None, False)
    x, y = 1.9, 6.0
    s.turned(gold, x, y, 0.0, [(0, 0.72), (0.12, 0.72), (0.16, 0.98), (0.17, 0.99), (0.14, 0.98)], 20)
    s.tube(gold, [(x, y, 0), (x, y, 0.72)], 0.03, 8)
    s.turned(gold, x, y, 0, [(0.2, 0), (0.2, 0.02), (0.03, 0.05)], 18)
    bottle(s, x + 0.03, y, 0.86, "2c5030", False, 1.2)
    # A coffered ceiling, and a border let into the carpet
    for i in range(8):
        s.box(wood, -7.9 + 2.25 * i, 3.5, 6.22, 0.16, 15, 0.2, 0, 0.01)
    for i in range(7):
        s.box(wood, 0, -3.6 + 2.3 * i, 6.24, 18, 0.16, 0.18, 0, 0.01)
    for r in (2.7, 2.85, 3.35):
        s.ring(S("canvas", "c8a860"), 0, 1.0, -0.002 + 0.0, r, 0.022, RX(HALF), 80)
    for i in range(24):
        a = TAU * i / 24
        q = T(3.1 * math.cos(a), 1.0 + 3.1 * math.sin(a), 0.005) @ RZ(a + math.pi / 4)
        slab(s, S("canvas", "c8a860"), q, 0.16, 0.16, 0.006)


@own
def pit(s):
    for i in range(12):                                                      # sand swept up against the boards
        x = -6 + 1.1 * i
        s.rock(S("sand", "a4968a"), x, 5.95, -0.10, 1.6, 0.7, 0.3, i, 0.2, 3, 0, True)
    s.rubble(S("sand", "8c7c68"), -6, -6, 6, 5.8, 70, 0.02, 0.05)
    wd = S("planks", "8a6a4c")
    for x, y in ((-5.2, 4.8), (5.2, 4.8)):                                    # a corner each: stool, bucket, towel
        s.turned(wd, x, y, 0, [(0, 0.44), (0.2, 0.44), (0.2, 0.5), (0, 0.5)], 18)
        for k in range(4):
            a = TAU * k / 4 + 0.4
            s.tube(wd, [(x + 0.2 * math.cos(a), y + 0.2 * math.sin(a), 0), (x + 0.13 * math.cos(a), y + 0.13 * math.sin(a), 0.45)], 0.02, 6)
        s.turned(S("plates", "8c9094"), x - 0.5, y + 0.1, 0, [(0, 0.01), (0.12, 0.0), (0.16, 0.3), (0.17, 0.3), (0.13, 0.02)], 18)
        cloth(s, S("canvas", "c0b8a8"), T(x - 0.5, y - 0.07, 0.31), 0.24, 0.24, 2, 0.02, 0, 0, x, 8, 5)
        bottle(s, x + 0.42, y + 0.1, 0, "c8d0d8")
        s.ring(S("canvas", "b8a078"), x + 0.1, y - 0.55, 0.03, 0.2, 0.024, RX(HALF), 18)
    # Banners over the terraces, the odds chalked up, lamps on their wires, horns
    for i, (x, w) in enumerate(((-7.5, "NO MERCY"), (-2.6, "THE PIT"), (2.6, "EST. 1987"), (7.5, "LAST ONE UP"))):
        t = ["7a1c1c", "1c1c20", "7a1c1c", "24304a"][i]
        q = T(x, 13.6, 7.6)
        cloth(s, S("canvas", t), q, 3.6, 1.5, 3, 0.05, 0.08, 0.1, i, 26, 8)
        text(s, S("plaster", "d8c8a0"), w, q @ T(0, -0.16, -0.85), 0.72, 0.006, 3.2)
    q = T(0, 6.9, 3.9)
    slab(s, S("plaster", "20282a"), q, 3.4, 0.06, 1.3)
    for a, b, c, d in ((0, 0.68, 3.6, 0.1), (0, -0.68, 3.6, 0.1), (-1.75, 0, 0.1, 1.4), (1.75, 0, 0.1, 1.4)):
        slab(s, wd, q, c, 0.12, d, (a, 0, b))
    text(s, S("plaster", "d8d8d0"), "TONIGHT", q @ T(0, -0.04, 0.42), 0.26, 0.004)
    for i, (a, b) in enumerate((("THE BUTCHER", "3 : 1"), ("NEW BLOOD", "9 : 1"), ("DRAW", "20 : 1"))):
        text(s, S("plaster", "d8d8d0" if i != 1 else "e0b040"), a, q @ T(-0.65, -0.04, 0.12 - 0.24 * i), 0.17, 0.004, 1.8)
        text(s, S("plaster", "d8d8d0"), b, q @ T(1.15, -0.04, 0.12 - 0.24 * i), 0.17, 0.004)
    for x in (-1.6, 1.6):
        s.cable((x, 6.9, 4.6), (x, 6.9, 8.6), 0, 0.012)
    for sx in (-1, 1):
        for y in (-3, 3, 9):
            s.box(S("plates", "3c3c40"), sx * 10.5, y, 5.6, 0.7, 0.6, 1.1, 0, 0.03)
            for z in (5.88, 6.34):
                s.turned(S("canvas", "141416"), 0, 0, 0, [(0.2, 0.0), (0.17, -0.02), (0.06, -0.08), (0, -0.05)], 20, T(sx * 10.13, y, z) @ RY(-HALF * sx))
        s.cable((sx * 6.4, -4, 7.4), (sx * 2.7, 2.6, 7.4), 0.3)
    paper(s, [(s.r.uniform(-9, 9), 7.3 + s.r.randint(0, 5) + s.r.uniform(-0.1, 0.1)) for _ in range(1)])
    cans(s, [(s.r.uniform(-6, 6), s.r.uniform(4.4, 6.0)) for _ in range(9)])
    leaves(s, spots(s, 70, -6, -5, 6, 5.8, None), ["c8b890", "a03030", "d8d0c0"], 0.03)       # torn betting slips


@own
def koi(s):
    g = S("grass", "909a70")
    ring = lambda k=1.0: (lambda a: (9.6 * k * math.cos(a), 2.0 + 10.6 * k * math.sin(a)))(s.r.uniform(-0.15, math.pi + 0.15))      # noqa: E731
    grass(s, g, [(*ring(s.r.uniform(1.0, 1.6)), 0.1) for _ in range(420)], 0.30, 9, 0.18)
    grass(s, S("grass", "b8c070"), [(*ring(s.r.uniform(0.92, 0.99)), -0.1) for _ in range(110)], 0.9, 8, 0.14)      # reeds at the water
    for _ in range(26):
        x, y = ring(s.r.uniform(0.93, 1.0))
        h = s.r.uniform(0.7, 1.15)
        s.tube(S("grass", "a0b070"), [(x, y, -0.1), (x + 0.03, y, h)], 0.007, 4)
        s.tube(S("planks", "6a4c34"), [(x + 0.03, y, h), (x + 0.035, y, h + 0.16)], 0.018, 6)
    for i in range(34):                                                      # clipped bushes, moss on the stones
        x, y = ring(s.r.uniform(1.10, 1.5))
        k = s.r.uniform(0.6, 1.3)
        s.rock(S("grass", s.r.choice(["7c8c68", "6c8060", "90945c"])), x, y, 0.0, k * 1.2, k * 1.1, k * 0.85, i + 200, 0.30, 4, i, True)
    for i in range(30):
        x, y = ring(s.r.uniform(0.86, 0.95))
        s.rock(S("grass", "748450"), x, y, 0.12, 0.5, 0.45, 0.22, i + 300, 0.3, 2, i, True)
    for i in range(22):                                                      # lilies, open
        x, y = s.r.uniform(-6.2, 6.2), s.r.uniform(2.9, 7.2)
        k = s.r.uniform(0.16, 0.30)
        cut = s.r.uniform(0, TAU)
        rows = [[Vector((x + k * r * math.cos(cut + 0.18 + (TAU - 0.36) * j / 18), y + k * r * math.sin(cut + 0.18 + (TAU - 0.36) * j / 18), -0.104 + 0.018 * r ** 4)) for j in range(19)] for r in (0.02, 0.5, 0.85, 1.0)]
        grid(s, S("grass", "98c080"), rows)
        if i % 3 == 0:
            m = S("plaster", s.r.choice(["f0b0c8", "f0e8e8"]))
            for ln, n, up in ((0.13, 9, 0.35), (0.10, 7, 0.8), (0.07, 5, 1.2)):
                for j in range(n):
                    a = TAU * j / n + up
                    d, u = Vector((math.cos(a) * math.cos(up), math.sin(a) * math.cos(up), math.sin(up))), Vector((-math.sin(a), math.cos(a), 0))
                    o = Vector((x, y, -0.08))
                    grid(s, m, [[o + d * ln * t - u * w, o + d * ln * t + u * w] for t, w in ((0, 0.008), (0.5, 0.024), (0.85, 0.016), (1, 0.002))])
            s.turned(S("plaster", "e8b830"), x, y, -0.07, [(0, 0), (0.02, 0.01), (0, 0.03)], 8)
    for i in range(13):                                                      # the koi, their backs out of the water
        x, y = s.r.uniform(-5.6, 5.6), s.r.uniform(2.6, 6.6)
        a, b = s.r.choice([("f0ece4", "e05020"), ("e86020", None), ("f0ece4", "20202a"), ("e8a030", None), ("e86020", "f0ece4")])
        with s.moving("swim", s.r.uniform(0.22, 0.42), x * 0.8, min(max(y, 3.2), 6.0), -0.135):
            fish(s, RZ(math.pi), s.r.uniform(0.42, 0.7), a, b)
    for i in range(6):                                                       # stepping stones out to the bridge
        s.rock(S("rock", "a0a49c"), -4.2 - 0.12 * i, 2.3 + 0.95 * i, -0.36, 0.8, 0.7, 0.62, i + 80, 0.18, 3, i)
    leaves(s, spots(s, 420, -9, -4, 9, 1.6, None), ["f0a0b8", "f8c8d4", "e888a8"], 0.026, 0.03)       # blossom come down
    leaves(s, spots(s, 260, -7.5, 2.4, 7.5, 9, None), ["f0a0b8", "f8c8d4"], 0.026, -0.105)
    bam = S("planks", "9a9058")                                               # a bamboo fence behind it all, a deer-scarer
    for x0, x1, y in ((-11, -5.6, 11.8), (5.6, 11, 11.8)):
        n = int((x1 - x0) / 0.13)
        for i in range(n):
            s.tube(bam, [(x0 + 0.13 * i, y, 0.0), (x0 + 0.13 * i, y, 1.45 + 0.04 * (i % 3))], 0.045, 7)
        for z in (0.4, 1.1):
            s.tube(bam, [(x0, y - 0.07, z), (x1, y - 0.07, z)], 0.035, 7)
    s.tube(bam, [(4.0, 2.2, 0), (4.0, 2.2, 0.75)], 0.045, 8)
    s.tube(bam, [(4.35, 2.2, 0), (4.35, 2.2, 0.75)], 0.045, 8)
    s.tube(bam, [(4.17, 1.9, 0.86), (4.17, 3.0, 0.40)], 0.06, 9)
    s.turned(S("rock", "a0a49c"), 4.17, 3.1, -0.1, [(0, 0), (0.34, 0), (0.38, 0.32), (0.30, 0.34), (0.24, 0.24), (0, 0.22)], 22)
    for x, y, k in ((-6.2, 0.4, 1.0), (6.9, 1.2, 1.2), (-3.4, 1.0, 0.7)):
        s.rock(S("rock", "a4aca4"), x, y, -0.2, k, k * 0.8, k * 0.9, x + 20, 0.3, 4, x)
    s.rubble(S("rock", "a8a8a0"), -9, -4, 9, 1.4, 70, 0.02, 0.06)


@own
def lab(s):
    pl, dk = S("plates", "9ca4b0"), S("plates", "4a525a")
    for x in (-5.6, -3.6, 3.6, 5.6):                                          # something in every tank
        q = T(x, 7.9, 0.95)
        m = S("soil", "2c4a38")
        k = s.r.uniform(0.85, 1.0)
        figure(s, q @ RZ(s.r.uniform(-0.5, 0.5)) @ Matrix.Scale(1.18 * k, 4), lambda _: m, (0.0, 0.0), 0.9, 0.0, 0.9)
        for a in range(3):
            t = TAU * a / 3 + x
            s.tube(S("plaster", "1c2420"), [(x + 0.1 * math.cos(t), 7.9 + 0.1 * math.sin(t), 2.55), (x + 0.3 * math.cos(t), 7.9 + 0.3 * math.sin(t), 2.95), (x + 0.2 * math.cos(t), 7.9 + 0.2 * math.sin(t), 3.3)], 0.02, 6)
        slab(s, S("plates", "d0a030"), T(x, 7.24, 0.17), 0.5, 0.02, 0.2)
        text(s, S("plaster", "181818"), "0%d" % (int(x + 6) // 2 + 1), T(x, 7.225, 0.17), 0.15, 0.004)
        for a in range(4):                                                    # hoses out of the foot of it
            cable(s, [(x + 0.16 * a - 0.24, 7.2, 0.12), (x * 0.9 + 0.2 * a, 6.6 - 0.1 * a, 0.03), (x * 0.6 + 0.2 * a, 6.9 - 0.1 * a, 0.03), (0.5 * (1 if x > 0 else -1), 8.8, 0.03)], 0.028, s.r.choice(["1c1c20", "2c4a3c", "5a4a20"]))
    # Racks of machines, their lamps; hazard stripes; a trolley; an arm over it
    for x, y, a in ((-7.3, 6.7, HALF), (7.3, 6.7, -HALF), (-1.95, 9.05, 0), (1.95, 9.05, 0), (-7.3, -3.9, HALF), (7.3, -3.9, -HALF)):
        q = T(x, y, 0) @ RZ(a)
        slab(s, dk, q, 0.75, 0.7, 2.2, (0, 0, 1.1))
        for i in range(11):
            z = 0.24 + 0.18 * i
            slab(s, S("plates", "2c3238"), q, 0.66, 0.02, 0.15, (0, -0.355, z))
            for j in range(s.r.randint(3, 8)):
                slab(s, Glow(s.r.choice(["40ffa0", "40ffa0", "ffb040", "50c8ff", "ff4030"]), 3), q, 0.014, 0.01, 0.014, (-0.28 + 0.04 * j, -0.37, z + 0.03))
            for j in range(5):
                slab(s, S("canvas", "0c0e10"), q, 0.05, 0.01, 0.008, (0.06 + 0.055 * j, -0.368, z - 0.03))
    for i in range(18):
        slab(s, S("plaster", "d8a828" if i % 2 else "181818"), T(-2.55 + 0.3 * i, 6.05, 0.004) @ RZ(0.0), 0.3, 0.16, 0.006)
    for sx in (-1, 1):
        for i in range(24):
            slab(s, S("plaster", "d8a828" if i % 2 else "181818"), T(sx * 6.5, -4.0 + 0.4 * i, 0.004), 0.12, 0.4, 0.006)
    q = T(-3.3, 2.7, 0) @ RZ(0.35)                                            # an operating table, straps, a lamp over it
    slab(s, pl, q, 0.75, 1.9, 0.07, (0, 0, 0.86))
    slab(s, S("canvas", "a8b8b0"), q, 0.68, 1.8, 0.08, (0, 0, 0.93))
    for a in (-0.55, 0.0, 0.55):
        slab(s, S("canvas", "4a3420"), q, 0.80, 0.07, 0.10, (0, a, 0.93))
    for a in (-0.3, 0.3):
        for b in (-0.8, 0.8):
            s.tube(dk, [q @ Vector((a, b, 0.08)), q @ Vector((a, b, 0.84))], 0.022, 6)
            s.turned(S("concrete", "242428"), *(q @ Vector((a, b, 0.05))), [(0, -0.02), (0.05, -0.02), (0.05, 0.02), (0, 0.02)], 12, RZ(0.35) @ RY(HALF))
    s.tube(dk, [(-3.3, 2.7, 6.0), (-3.3, 2.7, 3.2), (-3.0, 2.6, 2.75)], 0.04, 8)
    s.turned(pl, -2.95, 2.55, 2.45, [(0, 0.24), (0.12, 0.22), (0.38, 0.08), (0.40, 0.0), (0.36, 0.0)], 28)
    for a in range(6):
        s.turned(Glow("e8fff4", 3), -2.95 + 0.2 * math.cos(TAU * a / 6), 2.55 + 0.2 * math.sin(TAU * a / 6), 2.47, [(0, 0), (0.07, 0.0), (0.07, 0.02)], 14)
    s.lamp(-2.95, 2.5, 2.2, "e0fff0", 130, 0.3, 2.0, 6)
    j = [Vector(p) for p in ((3.6, 4.7, 6.0), (3.6, 4.7, 4.4), (2.9, 4.0, 3.5), (3.3, 3.6, 2.5), (3.5, 3.9, 1.75))]        # the arm
    for a, b, r in zip(j, j[1:], (0.12, 0.09, 0.07, 0.045)):
        s.tube(S("plates", "c88a30"), [a, b], r, 10)
        s.turned(dk, *b, [(0, -r * 1.5), (r * 1.5, -r * 1.3), (r * 1.6, 0), (r * 1.5, r * 1.3), (0, r * 1.5)], 16, RX(HALF))
    for a in range(3):
        t = TAU * a / 3
        s.tube(dk, [j[-1], j[-1] + Vector((0.12 * math.cos(t), 0.12 * math.sin(t), -0.12)), j[-1] + Vector((0.03 * math.cos(t), 0.03 * math.sin(t), -0.27))], 0.014, 5)
    cable(s, [j[0], j[1] + Vector((0.2, 0, 0)), j[2] + Vector((0.16, 0.1, 0.1)), j[3] + Vector((0.1, 0.1, 0))], 0.022)
    # The end wall: big screens, a warning; keyboards, mugs, notes on the consoles; ducts, grilles in the floor
    screen(s, T(-3.0, 9.30, 4.55), 2.3, 1.2, "40ffa0", 0)
    screen(s, T(3.0, 9.30, 4.55), 2.3, 1.2, "50c8ff", 3)
    slab(s, S("plates", "d0a030"), T(0, 9.3, 4.35), 1.5, 0.04, 0.5)
    text(s, S("plaster", "181818"), "NO EXIT", T(0, 9.27, 4.35), 0.30, 0.006, 1.3)
    for y in (-1.6, 1.4, 4.4):
        for sx in (-1, 1):
            q = T(sx * 6.95, y + 0.1, 1.08) @ RZ(sx * -HALF)
            slab(s, S("plates", "20242a"), q, 0.44, 0.16, 0.025)
            for a in range(11):
                for b in range(4):
                    slab(s, S("plaster", "8c9498"), q, 0.028, 0.026, 0.012, (-0.19 + 0.038 * a, -0.052 + 0.036 * b, 0.018))
            s.turned(S("plaster", s.r.choice(["b03028", "d8d8d0", "30506a"])), sx * 6.85, y - 0.5, 1.07, [(0, 0.01), (0.035, 0), (0.038, 0.09), (0.032, 0.09), (0.03, 0.02)], 14)
            for a in range(3):
                slab(s, S("plaster", "d8d060"), T(sx * 7.69, y - 0.9 + 0.12 * a, 2.12 + 0.05 * (a % 2)), 0.01, 0.08, 0.08)
            x = sx * 6.1                                                      # a chair each
            s.turned(dk, x, y, 0, [(0, 0.40), (0.03, 0.40), (0.03, 0.08), (0.26, 0.05), (0.26, 0.03), (0, 0.03)], 10)
            s.box(S("canvas", "2c3438"), x, y, 0.42, 0.46, 0.46, 0.08, 0.3 * sx, 0.03)
            s.box(S("canvas", "2c3438"), x - 0.24 * sx, y, 0.60, 0.07, 0.42, 0.5, 0.3 * sx, 0.03)
    for x, y in ((-1.4, 3.4), (1.6, 3.2), (0, 7.4), (-5.0, -1.5), (5.0, -1.5)):
        q = T(x, y, 0.002)
        slab(s, S("canvas", "060a0a"), q, 0.95, 0.55, 0.004)
        for a in range(13):
            slab(s, dk, q, 0.02, 0.55, 0.02, (-0.45 + 0.075 * a, 0, 0.006))
    for x in (-1.2, 1.2):
        s.box(pl, x * 1.1, 3.0, 5.3, 0.7, 12.6, 0.5, 0, 0.02)
        for a in range(6):
            s.box(dk, x * 1.1, -2.6 + 2.1 * a, 5.27, 0.76, 0.07, 0.56, 0, 0.01)
    goo = Glow("30ff90", 0.75)
    for x, y, k in ((5.5, 2.4, 0.55), (5.0, 2.0, 0.22), (-5.6, 2.2, 0.4), (-3.9, 6.6, 0.45), (-3.4, 6.2, 0.18)):
        rows = [[Vector((x + k * r * (1 + 0.28 * noise.noise(Vector((math.cos(TAU * j / 26) * 1.6, math.sin(TAU * j / 26) * 1.6, x)))) * math.cos(TAU * j / 26), y + k * r * 0.8 * (1 + 0.28 * noise.noise(Vector((math.cos(TAU * j / 26) * 1.6, math.sin(TAU * j / 26) * 1.6, x)))) * math.sin(TAU * j / 26), 0.012 - 0.010 * r ** 3)) for j in range(26)] for r in (0.02, 0.6, 1.0)]
        grid(s, goo, rows, True, True)
    paper(s, spots(s, 22, -6, -3, 6, 6, None), ("d8dcd8", "c8d4d0"))
    for x, y in spots(s, 40, -5, 3.5, 5, 6.6, None):                          # glass from the one that broke
        b = s.mesh(paint("Glass|90ffc0"))
        k = s.r.uniform(0.02, 0.07)
        b.faces.new([b.verts.new((x + k * math.cos(a), y + k * math.sin(a), 0.01 + s.r.uniform(0, 0.02))) for a in (0, 2.0 + s.r.random(), 4.2)])


@own
def observatory(s):
    br, wd, pa = S("brass", "c0b090"), S("planks", "6a4a38"), ("d8ccac", "c8b890")
    # A desk under the stars: papers, a candle, a globe; books in towers; rugs; a great orrery hung over the floor
    q = T(-5.4, 2.4, 0) @ RZ(0.9)
    slab(s, wd, q, 1.9, 0.95, 0.07, (0, 0, 0.78))
    for a in (-0.7, 0.7):
        slab(s, wd, q, 0.42, 0.85, 0.72, (a, 0, 0.38))
        for z in (0.2, 0.42, 0.62):
            slab(s, S("planks", "7a5844"), q, 0.36, 0.02, 0.17, (a, -0.43, z))
            s.turned(br, 0, 0, 0, [(0.018, 0), (0.022, 0.02), (0, 0.03)], 8, q @ T(a, -0.44, z) @ RX(HALF))
    for i in range(9):
        slab(s, S("plaster", s.r.choice(pa)), q @ T(s.r.uniform(-0.7, 0.7), s.r.uniform(-0.3, 0.3), 0.82 + 0.002 * i) @ RZ(s.r.uniform(-0.6, 0.6)), 0.3, 0.42, 0.002)
    p = q @ Vector((0.7, 0.2, 0.82))
    s.turned(br, *p, [(0.07, 0), (0.07, 0.01), (0.015, 0.03), (0.015, 0.1), (0.03, 0.11)], 14)
    s.turned(S("plaster", "d8ccb0"), p.x, p.y, p.z + 0.11, [(0.016, 0), (0.016, 0.14), (0, 0.14)], 9)
    s.turned(Glow("ffb050", 4), p.x, p.y, p.z + 0.25, [(0, 0), (0.010, 0.018), (0, 0.06)], 7)
    s.lamp(p.x + 0.2, p.y - 0.2, 1.4, "ffb860", 45, 0.1, 1.6, 4)
    g = Vector((2.2, 5.0, 0))                                                # the globe in its cradle
    s.turned(S("plaster", "4a6a8c"), g.x, g.y, 0.95, [(0.36 * math.sin(math.pi * i / 16), -0.36 * math.cos(math.pi * i / 16)) for i in range(17)], 32)
    for i in range(16):
        a, b = s.r.uniform(0, TAU), s.r.uniform(-0.9, 0.9)
        d = Vector((math.cos(a) * math.cos(b), math.sin(a) * math.cos(b), math.sin(b)))
        s.rock(S("plaster", "a89868"), *(g + Vector((0, 0, 0.93)) + d * 0.335), 0.22, 0.22, 0.10, i, 0.5, 2, a, True)
    s.ring(br, g.x, g.y, 0.95, 0.41, 0.014, RX(0.4), 44)
    s.ring(br, g.x, g.y, 0.95, 0.44, 0.02, RX(HALF), 44)
    for a in range(4):
        t = TAU * a / 4 + 0.4
        s.tube(wd, [(g.x + 0.44 * math.cos(t), g.y + 0.44 * math.sin(t), 0.95), (g.x + 0.36 * math.cos(t), g.y + 0.36 * math.sin(t), 0.4), (g.x + 0.42 * math.cos(t), g.y + 0.42 * math.sin(t), 0)], [0.025, 0.04, 0.03], 7)
    book = ["6a2c2c", "2c3c6a", "6a5a30", "2c5a44", "5a3c6a", "8a7a60"]
    for x, y, n in ((-3.6, 5.4, 9), (-3.2, 5.2, 5), (3.4, 5.6, 7), (5.8, 3.4, 11), (-6.6, 1.2, 8), (2.9, 3.0, 4), (-2.8, 3.1, 3), (-6.2, 3.6, 6)):
        z = 0.0
        for i in range(n):
            h, a = s.r.uniform(0.03, 0.07), s.r.uniform(0, TAU)
            qq = T(x + s.r.uniform(-0.03, 0.03), y + s.r.uniform(-0.03, 0.03), z + h / 2) @ RZ(a)
            w, d = s.r.uniform(0.2, 0.28), s.r.uniform(0.28, 0.36)
            m = S("canvas", s.r.choice(book))
            slab(s, m, qq, w, d, 0.006, (0, 0, h / 2 - 0.003))
            slab(s, m, qq, w, d, 0.006, (0, 0, -h / 2 + 0.003))
            slab(s, m, qq, 0.008, d, h, (-w / 2, 0, 0))
            slab(s, S("plaster", "d0c4a4"), qq, w * 0.93, d * 0.94, h - 0.01)
            z += h
    for x, y, a in ((2.6, 2.4, 0.4), (-2.9, 2.2, 2.0), (4.2, 4.9, 1.0)):       # some left open
        qq = T(x, y, 0.02) @ RZ(a)
        for sx in (-1, 1):
            grid(s, S("plaster", "d8ccac"), [[qq @ Vector((sx * 0.21 * t, yy, 0.03 * math.sin(math.pi * t) + 0.012)) for t in (0, 0.25, 0.5, 0.75, 1)] for yy in (-0.15, 0.15)])
            slab(s, S("canvas", "5a2c2c"), qq, 0.22, 0.32, 0.008, (sx * 0.11, 0, 0))
    paper(s, spots(s, 34, -6.5, -3, 6.5, 6.5, None), pa, 0.3, 0.42)
    c = Vector((0, 2.6, 5.6))                                                # the orrery
    s.tube(br, [c + Vector((0, 0, 5.5)), c], 0.035, 8)
    s.turned(Glow("ffc060", 2.2), *c, [(0.30 * math.sin(math.pi * i / 14), -0.30 * math.cos(math.pi * i / 14)) for i in range(15)], 28)
    s.lamp(c.x, c.y, c.z - 0.6, "ffc070", 260, 0.4, 2.2, 9)
    for i, (r, k, t) in enumerate(((0.75, 0.07, "a08868"), (1.15, 0.11, "c89a60"), (1.6, 0.12, "4a7aa0"), (2.05, 0.09, "b05838"), (2.7, 0.24, "c8a880"), (3.4, 0.20, "b0a070"))):
        a = 1.0 + 2.1 * i
        s.ring(br, *c, r, 0.012, RX(HALF + 0.10 * math.sin(i)), 72)
        p = c + Vector((r * math.cos(a), r * math.sin(a) * math.cos(0.10 * math.sin(i)), 0))
        s.turned(S("plaster", t), *p, [(k * math.sin(math.pi * j / 12), -k * math.cos(math.pi * j / 12)) for j in range(13)], 24)
        s.tube(br, [c, p], 0.010, 5)
        if i == 5:
            for kk in (0.30, 0.36):
                s.ring(br, *p, kk, 0.014, RX(HALF + 0.4), 40)
    # Charts on the walls, rugs, a ladder on the shelves
    for a0 in (0.55, 1.05, 2.1, 2.6):
        x, y = 8.85 * math.cos(a0), 1 + 8.85 * math.sin(a0)
        q = T(x, y, 2.35) @ RZ(a0 - HALF)
        cloth(s, S("canvas", "24204a"), q @ T(0, 0, 0.8), 1.25, 1.7, 1, 0.03, 0.0, 0, a0, 12, 8)
        gd = S("brass", "e0c880")
        for r in (0.22, 0.38, 0.5):
            s.take(__import__("make_totems").ring(r, 0.006, gd, matrix=q @ T(0, -0.09, 0), steps=40, sides=4))
        for i in range(14):
            slab(s, gd, q @ T(s.r.uniform(-0.45, 0.45), -0.09, s.r.uniform(-0.6, 0.6)) @ RY(0.78), 0.022, 0.004, 0.022)
        for z in (0.8, -0.9):
            s.tube(wd, [q @ Vector((-0.68, -0.03, z)), q @ Vector((0.68, -0.03, z))], 0.025, 7)
    rug = lambda x, y, r, t: [s.ring(S("carpet", c_), x, y, 0.004, r * k, r * w, RX(HALF) @ Matrix.Diagonal((1, 0.04, 1, 1)), 60) for k, w, c_ in ((0.9, 0.10, "c8a860"), (0.68, 0.12, t), (0.42, 0.14, "3a2c5a"), (0.14, 0.14, t))]      # noqa: E731
    rug(-4.9, 3.6, 1.2, "6a2c4a")
    rug(4.9, 3.0, 1.3, "2c3c6a")
    for sx in (-0.22, 0.22):
        s.tube(wd, [(5.0 + sx, 5.1, 0), (5.2 + sx, 5.75, 3.2)], 0.026, 6)
    for i in range(10):
        t = (i + 0.5) / 10
        s.tube(wd, [(4.78 + 0.2 * t, 5.1 + 0.65 * t, 3.2 * t), (5.22 + 0.2 * t, 5.1 + 0.65 * t, 3.2 * t)], 0.016, 5)


@own
def mirror(s):
    r, br, g = s.r, S("brass", "9080a8"), Glow("c080ff", 1.5)
    vi = S("ice", "8c60c0")
    for i in range(12):                                                      # the floor's split; what's under it shows
        a = TAU * i / 12 + r.uniform(-0.15, 0.15)
        p, pts, d = Vector((2.7 * math.cos(a), 1 + 2.7 * math.sin(a), 0.006)), [], a
        for k in range(9):
            pts.append(p.copy())
            d += r.uniform(-0.6, 0.6)
            p += Vector((math.cos(d), math.sin(d), 0)) * r.uniform(0.35, 0.8)
            if (p - Vector((0, 1, 0))).length > 7.8:
                break
            if k == 4:
                e = d + r.choice((-0.9, 0.9))
                s.tube(g, [p, p + Vector((math.cos(e), math.sin(e), 0)) * 0.7, p + Vector((math.cos(e + 0.3), math.sin(e + 0.3), 0)) * 1.3], [0.010, 0.006, 0.001], 4)
        if len(pts) > 1:
            s.take(__import__("make_totems").tube(pts, [0.016 * (1 - k / (len(pts) + 1)) for k in range(len(pts))], g, 4, False))
    for i in range(130):                                                     # splinters, all over
        x, y = r.uniform(-7, 7), r.uniform(-4, 7.6)
        if math.hypot(x, y - 1) > 7.6:
            continue
        k = r.uniform(0.03, 0.12) * (0.5 if clear(x, y) else 1.6)
        b = s.mesh(paint("Glass|a070f0") if i % 2 else S("ice", "a888e0"))
        q = T(x, y, 0.012) @ RZ(r.uniform(0, TAU)) @ RX(r.uniform(-0.3, 0.3) * (0 if clear(x, y) else 1))
        b.faces.new([b.verts.new(q @ Vector((k * u, k * v, 0))) for u, v in ((-1, -0.3), (0.2, -0.6), (1.2, 0.1), (0.1, 0.7))])
    for i, (x, y, h, t) in enumerate(((-5.2, 5.6, 4.6, 0.12), (-3.4, 7.4, 6.4, -0.06), (4.0, 7.2, 6.8, 0.08), (5.8, 5.0, 4.4, -0.14), (0.4, 9.0, 7.6, 0.02))):
        q = T(x, y, 0) @ RZ(-x * 0.09) @ RY(t)                                # gilding round the great mirrors
        for a in (-0.86, 0.86):
            for k in range(int(h / 0.55)):
                p = q @ T(a, -0.13, 0.35 + 0.55 * k)
                s.take(__import__("make_totems").ring(0.075, 0.02, br, matrix=p, steps=14, sides=5))
                s.turned(br, 0, 0, 0, [(0, 0.05), (0.03, 0.03), (0.04, 0)], 8, p @ RX(HALF))
            s.tube(br, [q @ Vector((a * 1.02, -0.05, 0.1)), q @ Vector((a * 1.10, -0.05, h * 0.5)), q @ Vector((a * 1.02, -0.05, h - 0.1))], 0.045, 7)
        crest = q @ T(0, -0.05, h)
        for sg in (-1, 1):
            s.tube(br, [crest @ Vector((sg * 0.95, 0, 0.0)), crest @ Vector((sg * 0.75, 0, 0.28)), crest @ Vector((sg * 0.35, 0, 0.22)), crest @ Vector((sg * 0.22, 0, 0.42)), crest @ Vector((0, 0, 0.62))], [0.04, 0.06, 0.05, 0.05, 0.02], 7)
        s.turned(Glow("ff60e0", 1.8), 0, 0, 0, [(0, -0.12), (0.08, 0), (0, 0.12)], 6, crest @ T(0, -0.02, 0.24), False)
    stone = S("blocks", "7c6ca0")                                            # stairs with nothing under them, going nowhere
    for i in range(13):
        q = T(-7.4 + 0.32 * i * 0.4, 6.8 + 0.40 * i, 0.5 + 0.34 * i)
        s.box(stone, q.translation.x, q.translation.y, q.translation.z, 1.5, 0.5, 0.2, 0.25 + 0.02 * i, 0.02, lean=r.uniform(-0.04, 0.04))
    for i in range(22):
        a, far = r.uniform(-0.2, math.pi + 0.2), r.uniform(9.0, 20)
        k = r.uniform(0.3, 1.3)
        s.rock(stone if i % 2 else vi, far * math.cos(a), 1 + far * math.sin(a), r.uniform(-3, 5), k * 1.4, k, k, i, 0.4, 3, i)
    for x, y, z in ((-2.4, 13, 7.6), (3.6, 15, 9.0), (9.0, 12, 7.0), (-9.6, 11, 8.0)):      # another street's lamps, hanging down
        m = S("plates", "4a4060")
        s.tube(m, [(x, y, z + 4), (x, y, z + 0.6), (x + 0.2, y, z + 0.1), (x + 0.7, y, z)], 0.06, 8)
        s.turned(Glow("ffb0f0", 3), x + 0.7, y, z, [(0, 0.12), (0.12, 0.05), (0.14, 0), (0, -0.02)], 14)


@own
def caldera(s):
    rk, ob, iron = S("rock", "6c5c58"), S("ice", "2c2430"), S("plates", "5a4c48")
    hot = Glow("ff7a20", 1.6)
    for i, (x, y, k) in enumerate(((-5.6, 4.2, 1.5), (5.9, 4.4, 1.4), (-3.2, 6.6, 1.2), (3.6, 6.8, 1.3), (-7.2, 1.2, 1.4), (7.4, 0.8, 1.5))):       # obsidian, in blades
        for j in range(8):
            a, h = r_(s, 0, TAU), k * r_(s, 0.4, 1.15)
            o = Vector((x + r_(s, -0.45, 0.45), y + r_(s, -0.4, 0.4), -0.1))
            s.tube(ob, [o, o + Vector((0.35 * h * math.cos(a), 0.35 * h * math.sin(a), h))], [0.15 * k, 0.004], 5)
    s.rubble(rk, -8.4, -4, 8.4, 8, 130, 0.04, 0.26)
    s.rubble(ob, -8, -4, 8, 8, 50, 0.03, 0.10)
    # An old forge: the anvil, tongs, chains from a gibbet, swords stood in the crust; bones of who stayed
    x, y = 3.3, 3.0
    s.turned(S("planks", "4a3428"), x, y, 0, [(0.26, 0), (0.24, 0.5), (0, 0.5)], 16)
    s.box(iron, x, y, 0.5, 0.36, 0.22, 0.12, 0.4, 0.02)
    s.box(iron, x, y, 0.62, 0.20, 0.14, 0.12, 0.4, 0.02)
    s.box(iron, x, y, 0.74, 0.55, 0.20, 0.12, 0.4, 0.02)
    q = T(x, y, 0.80) @ RZ(0.4)
    s.tube(iron, [q @ Vector((0.26, 0, 0)), q @ Vector((0.42, 0, 0.02)), q @ Vector((0.56, 0, 0.05))], [0.085, 0.055, 0.008], 10)
    slab(s, hot, q, 0.34, 0.05, 0.02, (0, 0, 0.075))
    s.tube(iron, [q @ Vector((-0.2, -0.05, 0.1)), q @ Vector((-0.5, -0.25, 0.22))], 0.014, 5)
    for sx in (-1, 1):
        px = sx * 5.3
        s.tube(iron, [(px, 5.2, -0.2), (px, 5.2, 4.2), (px - sx * 0.3, 5.1, 4.55), (px - sx * 1.5, 5.0, 4.6)], 0.09, 8)
        for i in range(17):
            s.ring(iron, px - sx * 1.4, 5.0, 4.45 - 0.13 * i, 0.05, 0.015, RZ(HALF * (i % 2)), 9)
        s.turned(iron, px - sx * 1.4, 5.0, 1.75, [(0.0, 0.42), (0.1, 0.42), (0.34, 0.25), (0.36, 0.2), (0.30, 0.0), (0.0, -0.05)], 20)       # fire pots
        s.turned(hot, px - sx * 1.4, 5.0, 1.97, [(0, 0.04), (0.30, 0.0)], 18)
        s.lamp(px - sx * 1.4, 4.7, 2.3, "ff8a30", 170, 0.3, 2.2, 7)
    for i in range(9):
        a = -0.1 + 3.3 * i / 8
        x, y = 5.4 * math.cos(a) + r_(s, -0.4, 0.4), 1.6 + 4.2 * math.sin(a) + r_(s, -0.3, 0.3)
        q = T(x, y, 0.02) @ RZ(r_(s, 0, 3)) @ RX(r_(s, -0.25, 0.25))
        slab(s, S("plates", "8c8480"), q, 0.055, 0.010, 0.78, (0, 0, 0.39))
        slab(s, S("brass", "8a7050"), q, 0.24, 0.035, 0.035, (0, 0, 0.80))
        s.tube(S("canvas", "3a2820"), [q @ Vector((0, 0, 0.81)), q @ Vector((0, 0, 0.99))], 0.018, 6)
        s.turned(S("brass", "8a7050"), 0, 0, 0, [(0, -0.03), (0.03, 0), (0, 0.03)], 8, q @ T(0, 0, 1.01))
    for x, y in ((-3.6, 2.6), (4.6, 5.4), (-6.0, 5.6)):
        skull(s, x, y, 0, r_(s, -0.8, 0.8), 1.5, "a08c78")
        bones(s, [(x + s.r.gauss(0, 0.4), y + s.r.gauss(0, 0.3)) for _ in range(9)])
    for i in range(6):                                                       # ribs of something that size
        px = -7.6 + 0.62 * i
        k = math.sin(math.pi * (i + 1) / 7.5)
        for sx in (-1, 1):
            s.tube(S("plaster", "a89880"), [(px, 7.0, 0.1), (px + 0.05, 7.0 + sx * 0.9 * k, 0.7 * k + 0.2), (px + 0.1, 7.0 + sx * 0.85 * k, 1.5 * k + 0.2), (px + 0.2, 7.0 + sx * 0.25 * k, 2.1 * k + 0.2)], [0.09, 0.08, 0.06, 0.02], 8)
    for x, y in ((-2.9, 4.6), (2.4, 5.0), (6.2, 2.4), (-6.4, 3.2), (0.6, 7.6)):          # vents
        s.turned(S("lava", "bcbcbc"), x, y, -0.05, [(0.5, 0), (0.3, 0.22), (0.17, 0.36), (0.12, 0.34), (0.1, 0.1)], 16)
        s.turned(hot, x, y, 0.20, [(0, 0), (0.12, 0.0)], 12)


def r_(s, a, b):
    return s.r.uniform(a, b)


@own
def canyon(s):
    dry, wd, iron = S("grass", "d0b070"), S("planks", "a08468"), S("plates", "8a6a58")
    grass(s, dry, spots(s, 190, -8, 1.0, 8, 22), 0.36, 10, 0.14)
    grass(s, dry, spots(s, 70, -7, -5, 7, 3, None), 0.10, 6, 0.09)
    for x, y, k in ((-3.6, 6.4, 0.55), (1.8, 9.0, 0.7), (-6.6, 3.6, 0.45), (6.2, 7.6, 0.5), (0.4, 14, 0.6)):          # tumbleweed, scrub
        for i in range(34):
            u = Vector((s.r.gauss(0, 1), s.r.gauss(0, 1), s.r.gauss(0, 1))).normalized()
            v = u.orthogonal().normalized()
            v.rotate(Matrix.Rotation(s.r.uniform(0, TAU), 3, u))
            c = Vector((x, y, k * 0.92))
            s.take(__import__("make_totems").tube([c + (u * math.cos(t) + v * math.sin(t)) * k * s.r.uniform(0.75, 1.0) for t in (0, 0.5, 1.0, 1.5)], [0.007] * 4, S("planks", "b89868"), 3, False))
    s.rubble(S("rock", "d08a5c"), -8, -4, 8, 16, 170, 0.03, 0.20)
    # A mine cart on the rails, its ore; a lamp on the props; a sign, a wheel, a well-worn camp
    q = T(3.9, 5.2, 0.16)
    for a, b, c, d in ((0, -0.62, 0.95, 0.05), (0, 0.62, 0.95, 0.05), (-0.5, 0, 0.05, 1.3), (0.5, 0, 0.05, 1.3)):
        slab(s, iron, q @ T(a, b, 0.62) @ RX(0.12 * (1 if b > 0 else -1 if b < 0 else 0)) @ RY(-0.14 * (1 if a > 0 else -1 if a < 0 else 0) * -1), c, d, 0.72)
    slab(s, iron, q, 0.9, 1.2, 0.08, (0, 0, 0.26))
    for a in (-0.6, 0.6):
        for b in (-0.4, 0.4):
            s.turned(iron, 0, 0, 0, [(0, -0.05), (0.19, -0.05), (0.22, -0.02), (0.19, 0.03), (0.05, 0.05), (0, 0.05)], 20, q @ T(a, b, 0.13) @ RY(HALF))
    for i in range(26):
        k = s.r.uniform(0.14, 0.3)
        s.rock(S("rock", "8a7468") if i % 4 else S("brass", "e0c070"), 3.9 + s.r.uniform(-0.38, 0.38), 5.2 + s.r.uniform(-0.5, 0.5), 0.95 + s.r.uniform(0, 0.18), k, k, k * 0.8, i, 0.4, 2, i)
    for y in (17.3,):
        s.box(Glow("ffb050", 3), 3.9, y, 3.0, 0.16, 0.16, 0.24, 0, 0)
        s.tube(iron, [(3.9, y, 3.4), (3.9, y, 3.24)], 0.01, 4)
    slab(s, wd, T(3.9, 17.25, 4.05) @ RY(0.04), 2.3, 0.06, 0.45)
    text(s, S("plaster", "2c2018"), "SHAFT 9", T(3.9, 17.21, 4.05) @ RY(0.04), 0.30, 0.005)
    s.tube(wd, [(-2.8, 5.4, 0), (-2.75, 5.4, 2.1)], 0.055, 7)
    for z, w, a, sg in ((1.85, "NO WATER", 0.06, 1), (1.45, "TOWN 40", -0.08, -1)):
        q = T(-2.75, 5.33, z) @ RY(a)
        slab(s, wd, q, 1.25, 0.04, 0.28)
        text(s, S("plaster", "2c2018"), w, q @ T(0, -0.025, 0), 0.20, 0.004)
        del sg
    q = T(-6.0, 4.4, 0.0) @ RZ(0.4)                                          # a wagon that got this far
    slab(s, wd, q, 2.4, 1.2, 0.08, (0, 0, 0.75))
    for b in (-0.6, 0.6):
        for i in range(2):
            slab(s, wd, q, 2.4, 0.04, 0.2, (0, b, 0.92 + 0.24 * i))
    for a, b, t in ((-0.8, -0.72, 0), (-0.8, 0.72, 0), (0.85, 0.72, 0), (1.5, -1.2, 1.25)):
        p = q @ T(a, b, 0.5 if not t else 0.12) @ RX(t)
        s.take(__import__("make_totems").ring(0.48, 0.035, wd, matrix=p, steps=34, sides=6))
        s.turned(wd, 0, 0, 0, [(0, -0.09), (0.08, -0.07), (0.08, 0.07), (0, 0.09)], 12, p @ RX(HALF))
        for k in range(10):
            s.tube(wd, [p @ Vector((0.07 * math.cos(TAU * k / 10), 0, 0.07 * math.sin(TAU * k / 10))), p @ Vector((0.47 * math.cos(TAU * k / 10), 0, 0.47 * math.sin(TAU * k / 10)))], 0.016, 5)
    for i in range(4):
        s.tube(wd, [q @ Vector((-1.0 + 0.66 * i, 0.62 * math.cos(math.pi * j / 10), 0.95 + 1.05 * math.sin(math.pi * j / 10))) for j in range(11)], 0.014, 5)
    grid(s, S("canvas", "c0a888"), [[q @ Vector((-1.0 + 1.35 * u + 0.05 * math.sin(j * 1.7), 0.65 * math.cos(math.pi * j / 12), 0.97 + (1.07 - 0.12 * math.sin(u * math.pi)) * math.sin(math.pi * j / 12))) for u in [i / 10 for i in range(11)]] for j in range(1, 10)])
    for x, y in ((-3.4, 3.2), (5.2, 3.4)):
        skull(s, x, y, 0, 0.5, 1.2) if x > 0 else bones(s, [(x + s.r.gauss(0, 0.4), y + s.r.gauss(0, 0.3)) for _ in range(12)])
    for i in range(30):                                                      # tracks
        y = -4 + 0.5 * i
        x = -1.6 + 0.6 * math.sin(y * 0.3) + (0.12 if i % 2 else -0.12)
        s.turned(S("sand", "907860"), x, y, 0.010, [(0, 0), (0.07, 0), (0.09, 0.012), (0.105, 0.0)], 9, Matrix.Diagonal((0.6, 1.35, 1, 1)))
    for i in range(5):                                                       # buzzards on the wire
        p = Vector((-5.5 + 1.6 * (i % 2), 6.4 + 1.5 * i, 4.35))
        s.turned(S("canvas", "241c1c"), *p, [(0, -0.1), (0.06, 0), (0.05, 0.14), (0.0, 0.2)], 10, RX(0.3))
        s.turned(S("plaster", "a05048"), *(p + Vector((0, -0.10, 0.22))), [(0, -0.03), (0.03, 0), (0, 0.04)], 8)
