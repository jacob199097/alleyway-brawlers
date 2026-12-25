# The life of a city seen from the air: people, parked cars, stalls, trees, benches, what stands on roofs, boats. For the turf map (set_turf.py, a model
# at a fifth of life size) and Story Mode's city (make_city.py). Each thing is drawn once or a few times over (`kit`), life size in metres, standing on
# z = 0 and facing -Y, then stamped wherever there's room for it: `Town` drops a line on the finished city to see what's there.
import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import set_cards as sc
import sways
from make_sets import RX, RY, RZ, T, TAU, paint

HALF = math.pi / 2
S = lambda kind, tint: "S|%s|%s" % (kind, tint)                                  # noqa: E731  (only the name: it's made when it's poured)
Glow = lambda tint, k: "Glow|%s|%g" % (tint, k)                                  # noqa: E731
DARK, STEEL, GLASS = S("plates", "2c2c34"), S("plates", "8c8c96"), "Glass|0c1016"


def mesh_of(parts, smooth):
    """One mesh of many pieces: (corners, faces' corners, how many each face has)."""
    at, off = 0, []
    for v, l, n in parts:
        off.append(l + at)
        at += len(v)
    v, l, n = np.concatenate([p[0] for p in parts]), np.concatenate(off), np.concatenate([p[2] for p in parts])
    me = bpy.data.meshes.new("life")
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.astype(np.float32).ravel())
    me.loops.add(len(l))
    me.loops.foreach_set("vertex_index", l)
    me.polygons.add(len(n))
    me.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(n)[:-1]]).astype(np.int32))
    me.polygons.foreach_set("use_smooth", np.full(len(n), smooth))
    me.update(calc_edges=True)
    return me


class Bag:
    """Shapes, by what they're made of."""

    def __init__(self):
        self.got = {}

    def add(self, m, v, faces, smooth=False):
        n = np.fromiter((len(f) for f in faces), np.int32, len(faces))
        self.got.setdefault((m, smooth), []).append((np.asarray(v, np.float32).reshape(-1, 3), np.fromiter((i for f in faces for i in f), np.int32), n))

    def stamp(self, other, q):
        a = np.array(q, np.float32)
        turn, move = a[:3, :3].T, a[:3, 3]
        for k, parts in other.got.items():
            self.got.setdefault(k, []).extend((v @ turn + move, l, n) for v, l, n in parts)

    def pour(self, s):
        """Into the set."""
        for (m, smooth), parts in self.got.items():
            me = mesh_of(parts, smooth)
            s.mesh(paint(m)).from_mesh(me)
            bpy.data.meshes.remove(me)
        self.got = {}

    # ── Shapes. q: where, if not where it stands ─────────────────────────────

    def box(self, m, x, y, z, w, d, h, top=1.0, q=None, shift=(0.0, 0.0)):
        """Standing on z. top: how much of it is left up there (one number, or across and deep)."""
        kx, ky = top if isinstance(top, tuple) else (top, top)
        v = [(x + a * w / 2 * (kx if up else 1) + shift[0] * up, y + b * d / 2 * (ky if up else 1) + shift[1] * up, z + h * up) for up in (0, 1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        self.add(m, v if q is None else [q @ Vector(p) for p in v], ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)))

    def spun(self, m, prof, n=8, q=None, smooth=True, squash=(1.0, 1.0)):
        """A profile (how far out, how high) turned."""
        v, f, k = [], [], len(prof)
        for r, z in prof:
            v += [(r * math.cos(TAU * i / n) * squash[0], r * math.sin(TAU * i / n) * squash[1], z) for i in range(n)]
        for j in range(k - 1):
            for i in range(n):
                f.append((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i))
        if prof[0][0] > 0.001:
            f.append(tuple(range(n))[::-1])
        if prof[-1][0] > 0.001:
            f.append(tuple((k - 1) * n + i for i in range(n)))
        self.add(m, v if q is None else [q @ Vector(p) for p in v], f, smooth)

    def rod(self, m, a, b, r, n=5, r2=None):
        a, b = Vector(a), Vector(b)
        way = b - a
        self.spun(m, [(r, 0.0), (r if r2 is None else r2, way.length)], n, T(*a) @ way.to_track_quat("Z", "Y").to_matrix().to_4x4())

    def line(self, m, pts, r, n=4):
        for a, b in zip(pts, pts[1:]):
            self.rod(m, a, b, r, n)

    def ball(self, m, x, y, z, r, tall=1.0, n=8, q=None, rough=0.0, rnd=None):
        rows = max(3, n // 2)
        v, f = [], []
        for j in range(rows + 1):
            t = math.pi * j / rows - HALF
            for i in range(n):
                k = r * (1 + rough * (rnd.random() - 0.5) if rough and 0 < j < rows else 1)
                v.append((x + k * math.cos(t) * math.cos(TAU * i / n), y + k * math.cos(t) * math.sin(TAU * i / n), z + k * tall * math.sin(t)))
        for j in range(rows):
            for i in range(n):
                f.append((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i))
        self.add(m, v if q is None else [q @ Vector(p) for p in v], f, not rough)

    def sheet(self, m, rows):
        k = len(rows[0])
        self.add(m, [tuple(p) for r in rows for p in r], [(j * k + i, j * k + i + 1, (j + 1) * k + i + 1, (j + 1) * k + i) for j in range(len(rows) - 1) for i in range(k - 1)])

    def flat(self, m, x, y, w, d, z=0.012, turn=0.0):
        c, s = math.cos(turn) / 2, math.sin(turn) / 2
        self.add(m, [(x + a * w * c - b * d * s, y + a * w * s + b * d * c, z) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], ((0, 1, 2, 3),))

    def disc(self, m, x, y, r, z=0.012, n=20, inner=0.0):
        o = [(x + r * math.cos(TAU * i / n), y + r * math.sin(TAU * i / n), z) for i in range(n)]
        if inner:
            o += [(x + inner * math.cos(TAU * i / n), y + inner * math.sin(TAU * i / n), z) for i in range(n)]
            self.add(m, o, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)])
        else:
            self.add(m, o, [tuple(range(n))])


# ── People ───────────────────────────────────────────────────────────────────

SKIN = ["c89878", "a87858", "7c5440", "d8ac90", "5c4034", "b88868"]
HAIR = ["1c1816", "3c2820", "6c4424", "a88048", "5c5458", "8c3428", "c8c0b8"]
CLOTH = ["a83838", "38609c", "c8a040", "4c8858", "7c4898", "c8c0b8", "303038", "d87038", "3c8c98", "6c5848", "b04878", "54586c"]


def person(b, r, sort="folk", stride=None):
    skin, top, low = S("plaster", r.choice(SKIN)), r.choice(CLOTH), r.choice(["24283c", "302c30", "5c5448", "3c4c6c", "4c3c34"])
    hat, coat = None, r.random() < 0.3
    if sort == "worker":
        top, hat, coat = r.choice(["e88030", "c8d840"]), r.choice(["e8c030", "d8d8d8", "e07028"]), False
    elif sort == "guard":
        top, low, hat, coat = "5c6840", "4c5638", "4c5838", False
    elif sort == "hood":
        top, low, coat = r.choice(["5c3c80", "3c2c5c", "302838"]), "281c34", True
        skin = S("canvas", "0c080c")
    elif sort == "coat":
        top, low, coat = "d8dce0", "3c4450", True
    elif sort == "warm":
        top, hat, coat = r.choice(["b83838", "3868a8", "d8a038", "48886c", "8c58a8"]), r.choice(CLOTH), False
    elif sort == "smart":
        top, low, coat = r.choice(["202028", "7c1c28", "c8a850", "e0d8d0", "482058"]), "1c1c24", r.random() < 0.6
    elif sort == "robe":
        top, low, coat = r.choice(["b04848", "4c5c9c", "c89858", "d8c8c0", "58806c"]), "3c3440", True
    cloth, leg = S("canvas", top), S("canvas", low)
    step, sway = (r.uniform(0.14, 0.26) if r.random() < 0.6 else 0.02), r.uniform(-0.05, 0.05)
    step = step if stride is None else stride                                 # (somebody walking: render_city.py "movers")
    if coat:
        b.spun(cloth, [(0.23, 0.18 if sort in ("hood", "robe") else 0.45), (0.19, 0.95), (0.21, 1.30), (0.12, 1.48)], 7, squash=(1.0, 0.75))
    for e in (-1, 1):
        b.rod(leg, (e * 0.09, 0, 0.84), (e * 0.10, -e * step, 0.05), 0.085, 5, 0.06)
        b.box(DARK, e * 0.10, -e * step - 0.05, 0, 0.11, 0.26, 0.09)
        hand = (e * 0.30, e * step * 0.9 - 0.04, 0.82) if r.random() < 0.75 else (e * 0.18, -0.30, 1.12)
        b.rod(cloth, (e * 0.21, 0, 1.40), hand, 0.060, 5, 0.045)
        b.ball(skin, *hand, 0.05, 1.0, 5)
    if not coat:
        b.spun(cloth, [(0.17, 0.80), (0.17, 1.0), (0.22, 1.32), (0.11, 1.48)], 7, squash=(1.0, 0.62))
    b.ball(skin, sway, -0.02, 1.62, 0.125, 1.15, 7)
    if sort == "hood":
        b.spun(cloth, [(0.17, 1.44), (0.18, 1.62), (0.10, 1.82), (0, 1.86)], 7, T(0, 0.04, 0))
    elif hat:
        b.spun(S("canvas", hat), [(0.17, 1.66), (0.15, 1.72), (0.13, 1.80), (0, 1.84)], 8)
    elif r.random() < 0.9:
        b.ball(S("canvas", r.choice(HAIR)), sway, 0.035, 1.67, 0.135, 1.0, 7)
    if sort == "worker":
        for z in (1.0, 1.2):
            b.spun(S("plaster", "e8e8e0"), [(0.215, z), (0.215, z + 0.05)], 7, squash=(1.0, 0.66))
    elif sort == "guard":
        b.rod(DARK, (-0.24, -0.20, 0.95), (0.20, -0.26, 1.40), 0.03, 4)
    elif sort == "folk" and r.random() < 0.10:                                # rain or not
        u = S("canvas", r.choice(["a02c38", "2c3c68", "a87c30", "202028", "4c3460", "3c5c50", "8c4830"]))
        b.rod(DARK, (0.2, -0.2, 1.0), (0.12, -0.1, 2.15), 0.015, 4)
        b.spun(u, [(0.62, 1.93), (0.45, 2.10), (0.2, 2.20), (0, 2.23)], 8, T(0.12, -0.1, 0), False)
    elif r.random() < 0.3:                                                    # a bag
        b.box(S("canvas", r.choice(["6c4830", "b05838", "384058"])), 0.32, 0.0, 0.55, 0.12, 0.32, 0.30)


def sitter(b, r, z=0.45):
    """Somebody on a seat this high, their feet to -Y."""
    skin, cloth, leg = S("plaster", r.choice(SKIN)), S("canvas", r.choice(CLOTH)), S("canvas", r.choice(["24283c", "302c30", "5c5448", "3c4c6c"]))
    for e in (-1, 1):
        b.rod(leg, (e * 0.10, 0.05, z + 0.08), (e * 0.11, -0.40, z + 0.08), 0.08, 5)
        b.rod(leg, (e * 0.11, -0.40, z + 0.08), (e * 0.11, -0.44, 0.04), 0.06, 5)
        b.rod(cloth, (e * 0.21, 0.05, z + 0.62), (e * 0.16, -0.26, z + 0.30), 0.055, 5)
    b.spun(cloth, [(0.17, z), (0.20, z + 0.5), (0.10, z + 0.68)], 7, T(0, 0.06, 0), squash=(1.0, 0.65))
    b.ball(skin, 0, 0.02, z + 0.82, 0.125, 1.15, 7)
    b.ball(S("canvas", r.choice(HAIR)), 0, 0.06, z + 0.87, 0.13, 1.0, 7)


# ── What stands in streets ───────────────────────────────────────────────────

CARS = ["7a2028", "24406c", "8c8c94", "a87828", "2c2c34", "3c6a58", "a8a8b0", "6c3c5c", "c86430", "e0dcd0"]


def car(b, r, sort=None, lit=False, tint=None):
    """Its nose to -Y."""
    sort = sort or r.choice(["saloon"] * 5 + ["hatch"] * 3 + ["pickup", "van"])
    tint = tint or {"taxi": "e8a820", "police": "e0e0e8", "van": r.choice(["d8d8d8", "8c5c3c", "3c5c7c", "b03838"]), "jeep": "5c6840"}.get(sort) or r.choice(CARS)
    m = "Paint|0.05|" + tint
    l, w = {"van": (5.0, 1.95), "pickup": (5.0, 1.9), "hatch": (3.9, 1.75)}.get(sort, (4.5, 1.8))
    b.box(m, 0, 0, 0.30, w, l, 0.40, (0.98, 0.985))
    b.box(m, 0, 0, 0.70, w * 0.98, l * 0.985, 0.16, (0.90, 0.94))
    if sort == "van":
        b.box(m, 0, 0.45, 0.84, w * 0.95, l * 0.78, 1.15, (0.90, 0.95), shift=(0, 0.06))
        b.box(GLASS, 0, -1.62, 1.18, w * 0.84, 0.36, 0.60, (0.94, 0.4), shift=(0, 0.16))
    else:
        c, long = {"pickup": (-0.35, 1.7), "hatch": (0.35, 2.4), "jeep": (0.25, 2.4)}.get(sort, (0.2, 2.35))
        b.box(GLASS, 0, c, 0.84, w * 0.87, long, 0.50, (0.82, 0.70), shift=(0, 0.06))
        b.box(m, 0, c + 0.06, 1.33, w * 0.73, long * 0.71, 0.06, 0.94)
        for e in (-1, 1):                                                    # the pillars
            b.rod(m, (e * w * 0.43, c, 0.84), (e * w * 0.36, c + 0.04, 1.36), 0.04, 4)
            b.rod(m, (e * w * 0.42, c - long * 0.49, 0.84), (e * w * 0.35, c - long * 0.30, 1.36), 0.035, 4)
            b.rod(m, (e * w * 0.42, c + long * 0.49, 0.84), (e * w * 0.35, c + long * 0.40, 1.36), 0.05, 4)
            b.box(m, e * (w / 2 + 0.06), c - long * 0.38, 0.86, 0.14, 0.10, 0.12)
        if sort == "pickup":
            b.box(DARK, 0, 1.45, 0.70, w * 0.80, 1.7, 0.18)
            for _ in range(5):
                b.box(S(*r.choice([("planks", "9c7c58"), ("canvas", "6c6458"), ("plates", "a06038")])), r.uniform(-0.45, 0.45), r.uniform(0.8, 2.0), 0.86, r.uniform(0.3, 0.6), r.uniform(0.3, 0.6), r.uniform(0.2, 0.5))
    for e in (-1, 1):
        for y in (-l * 0.31, l * 0.31):
            q = T(e * (w / 2 - 0.09), y, 0.33) @ RY(HALF)
            b.spun(S("concrete", "18181c"), [(0.33, -0.11), (0.33, 0.11)], 10, q)
            b.spun(STEEL, [(0.18, -0.12), (0.18, 0.12)], 8, q)
        b.box(Glow("ffe8c0", 1.6 if lit else 0.35), e * w * 0.36, -l / 2 - 0.005, 0.55, 0.32, 0.05, 0.16)
        b.box(Glow("ff2818", 1.6 if lit else 0.35), e * w * 0.37, l / 2 - 0.02, 0.58, 0.30, 0.06, 0.14)
    for y in (-l / 2 - 0.05, l / 2 + 0.03):
        b.box(S("plates", "54545c"), 0, y, 0.34, w * 0.94, 0.12, 0.16)
        b.box(S("plaster", "d8d0b0"), 0, y * 1.03, 0.42, 0.45, 0.05, 0.11)
    if sort == "taxi":
        b.box(Glow("ffe090", 1.4), 0, 0.2, 1.39, 0.55, 0.22, 0.17)
        for e in (-1, 1):
            for i in range(8):
                b.box(S("plaster", "18181c" if i % 2 else "e0e0d8"), e * (w / 2 + 0.003), -0.8 + 0.22 * i, 0.60, 0.02, 0.22, 0.09)
    elif sort == "police":
        b.box(S("plaster", "20305c"), 0, 0.05, 0.50, w + 0.01, 1.9, 0.20)
        for e, c in ((-1, "ff2030"), (1, "3060ff")):
            b.box(Glow(c, 3.0), e * 0.28, 0.25, 1.39, 0.42, 0.24, 0.14)
    elif sort in ("saloon", "hatch") and r.random() < 0.12:                    # its luggage on top
        for i in range(3):
            b.box(S("canvas", r.choice(["8c5c3c", "3c4c6c", "7c3838"])), r.uniform(-0.2, 0.2), 0.0 + 0.45 * i, 1.39, 0.8, 0.4, r.uniform(0.2, 0.35))


def lorry(b, r, tint=None):
    m, side = "Paint|0.1|" + (tint or r.choice(CARS)), S("corrugated", r.choice(["8c4838", "3c6480", "9c8c5c", "6c7460", "a0a0a0"]))
    b.box(DARK, 0, 0.3, 0.45, 1.2, 7.4, 0.35)
    b.box(m, 0, -2.75, 0.55, 2.2, 1.7, 1.75, (0.94, 0.86), shift=(0, 0.08))
    b.box(GLASS, 0, -3.50, 1.45, 1.95, 0.30, 0.70, (0.96, 0.4), shift=(0, 0.14))
    b.box(side, 0, 1.15, 0.85, 2.35, 5.4, 2.2)
    b.box(STEEL, 0, 1.15, 3.05, 2.42, 5.46, 0.07)
    for e in (-1, 1):
        for y in (-2.6, 1.6, 2.9):
            b.spun(S("concrete", "18181c"), [(0.48, -0.15), (0.48, 0.15)], 10, T(e * 0.98, y, 0.48) @ RY(HALF))
        b.box(Glow("ffe8c0", 0.6), e * 0.8, -3.62, 0.72, 0.34, 0.05, 0.18)
        b.box(Glow("ff2818", 0.6), e * 0.9, 3.87, 0.75, 0.28, 0.05, 0.15)


def bus(b, r):
    m = "Paint|0.03|" + r.choice(["b03030", "2c5c8c", "3c7c54"])
    b.box(m, 0, 0, 0.35, 2.5, 10.0, 1.0)
    b.box(Glow("ffdca0", 0.9), 0, 0, 1.35, 2.42, 9.8, 0.85)
    b.box(m, 0, 0, 2.2, 2.5, 10.0, 0.55, (0.94, 0.985))
    for e in (-1, 1):
        for i in range(9):
            b.box(m, e * 1.21, -4.6 + 1.15 * i, 1.3, 0.08, 0.14, 0.95)
        for y in (-3.2, 3.0):
            b.spun(S("concrete", "18181c"), [(0.50, -0.15), (0.50, 0.15)], 10, T(e * 1.13, y, 0.50) @ RY(HALF))
        b.box(Glow("ffe8c0", 1.4), e * 0.95, -5.02, 0.6, 0.34, 0.05, 0.2)
        b.box(Glow("ff2818", 1.4), e * 1.0, 5.02, 0.7, 0.28, 0.05, 0.3)
    b.box(Glow("ffb040", 1.8), 0, -5.03, 2.28, 1.6, 0.05, 0.3)
    for y in (-2.5, 1.0, 3.4):
        b.box(S("plates", "a8a8b0"), 0, y, 2.72, 1.2, 0.9, 0.16)


def motorbike(b, r):
    m = "Paint|0.05|" + r.choice(["a82028", "20242c", "2c58a0", "d8a028"])
    for y in (-0.70, 0.70):
        b.spun(S("concrete", "18181c"), [(0.31, -0.07), (0.31, 0.07)], 10, T(0, y, 0.31) @ RY(HALF))
    b.box(m, 0, -0.10, 0.62, 0.34, 0.60, 0.26, 0.8)
    b.box(DARK, 0, 0.42, 0.66, 0.30, 0.68, 0.14)
    b.box(STEEL, 0, 0.0, 0.25, 0.36, 0.55, 0.36)
    b.rod(STEEL, (0, -0.70, 0.31), (0, -0.40, 0.98), 0.04)
    b.rod(DARK, (-0.36, -0.36, 1.0), (0.36, -0.36, 1.0), 0.03)


def bicycles(b, r):
    for i in range(r.randint(2, 5)):
        x, c = i * 0.45, "Paint|0.05|" + r.choice(CARS)
        for y in (-0.5, 0.5):
            b.spun(DARK, [(0.34, -0.02), (0.34, 0.02)], 10, T(x, y, 0.34) @ RY(HALF))
            b.spun(S("plates", "a8a8b0"), [(0.27, -0.025), (0.27, 0.025)], 10, T(x, y, 0.34) @ RY(HALF))
        b.line(c, [(x, -0.5, 0.34), (x, -0.38, 0.85), (x, 0.18, 0.80), (x, 0.5, 0.34), (x, 0.05, 0.32), (x, -0.36, 0.78)], 0.03)
        b.rod(DARK, (x - 0.25, -0.36, 0.95), (x + 0.25, -0.36, 0.95), 0.025)
    b.line(STEEL, [(-0.3, 0, 0), (-0.3, 0, 0.8), (2.0, 0, 0.8), (2.0, 0, 0)], 0.035)


def bench(b, r):
    for i in range(3):
        b.box(S("planks", "9c6c48"), 0, -0.16 + 0.16 * i, 0.44, 1.8, 0.13, 0.05)
    for i in range(2):
        b.box(S("planks", "9c6c48"), 0, 0.27, 0.62 + 0.18 * i, 1.8, 0.05, 0.14)
    for e in (-0.75, 0.75):
        b.box(DARK, e, 0.04, 0, 0.07, 0.5, 0.45)
        b.box(DARK, e, 0.30, 0.4, 0.07, 0.05, 0.55)
    if r.random() < 0.55:
        for e in r.sample([-0.55, 0.0, 0.55], r.randint(1, 2)):
            o = Bag()
            sitter(o, r, 0.48)
            b.stamp(o, T(e, 0.05, 0))


def litter_bin(b, r):
    b.spun(S("plates", r.choice(["3c6448", "3c3c44", "4c5c7c"])), [(0.26, 0), (0.30, 0.85), (0.32, 0.88), (0.32, 0.95), (0.18, 1.08), (0, 1.10)], 9)
    b.ball(S("canvas", "1c1c20"), 0.42, 0.1, 0.2, 0.26, 0.85, 7)


def tree(b, r, leaf=None, pit=True, h=None):
    h, leaf = h or r.uniform(4.2, 6.4), leaf or r.choice(["4c7c44", "5c8c48", "48784c", "6c8c40"])
    if pit:
        b.box(S("concrete", "8c8a90"), 0, 0, 0, 1.5, 1.5, 0.14)
        b.box(S("soil", "6c5848"), 0, 0, 0.14, 1.25, 1.25, 0.02)
    fork = Vector((r.uniform(-0.2, 0.2), r.uniform(-0.2, 0.2), h * 0.42))
    b.rod(S("planks", "6c5444"), (0, 0, 0), fork, 0.16, 6, 0.11)
    for i in range(r.randint(5, 7)):
        a, d = TAU * i / 6 + r.uniform(-0.4, 0.4), (h * 0.20 if i < 5 else 0.0)
        p = Vector((d * math.cos(a), d * math.sin(a), h * r.uniform(0.52, 0.72) if i < 5 else h * 0.84))
        b.rod(S("planks", "6c5444"), fork, p, 0.07, 4, 0.03)
        b.ball(S("grass", leaf), *p, h * r.uniform(0.15, 0.20), 0.82, 8, None, 0.34, r)
    for _ in range(14):                                                       # leaves the light catches
        a, t = r.uniform(0, TAU), r.uniform(0.1, 1.3)
        d = h * 0.33
        b.ball(S("grass", leaf), d * math.cos(a) * math.cos(t), d * math.sin(a) * math.cos(t), h * 0.66 + d * math.sin(t) * 0.8, h * 0.06, 0.8, 5, None, 0.4, r)


def fir(b, r, leaf="3c6048", snow=False):
    h = r.uniform(4.5, 7.5)
    b.rod(S("planks", "5c4438"), (0, 0, 0), (0, 0, h * 0.4), 0.16, 5)
    for i in range(5):
        k, u = h * (0.27 - 0.047 * i), h * (0.14 + 0.165 * i)
        b.spun(S("grass", leaf), [(k * 0.55, u + 0.05), (k, u), (k * 0.5, u + h * 0.12), (0.04, u + h * 0.24)], 9, RZ(i * 0.7) @ RX(r.uniform(-0.05, 0.05)), False)
        if snow:
            b.spun(S("snow", "a8b8d8"), [(k * 0.86, u + 0.09), (k * 0.45, u + h * 0.135), (0, u + h * 0.25)], 9, RZ(i * 0.7), False)


def bush(b, r, leaf=None, flowers=None):
    leaf = leaf or r.choice(["4c7844", "588048", "3c6848"])
    for i in range(r.randint(2, 4)):
        x, y, k = r.uniform(-0.5, 0.5), r.uniform(-0.4, 0.4), r.uniform(0.35, 0.6)
        b.ball(S("grass", leaf), x, y, k * 0.6, k, 0.8, 8, None, 0.3, r)
        if flowers:
            for _ in range(7):
                a, t = r.uniform(0, TAU), r.uniform(0.2, 1.4)
                b.ball(flowers, x + k * math.cos(a) * math.cos(t), y + k * math.sin(a) * math.cos(t), k * 0.6 + k * 0.8 * math.sin(t), 0.075, 1, 4)


def flowerbed(b, r):
    b.box(S("blocks", "a09890"), 0, 0, 0, 2.4, 1.0, 0.34)
    b.box(S("soil", "6c5444"), 0, 0, 0.34, 2.2, 0.8, 0.03)
    c = r.choice([("d84858", "e8a0b0"), ("e8c040", "e87830"), ("a868d8", "e0d0f0"), ("e0e0e0", "d84858")])
    for i in range(34):
        x, y, h = r.uniform(-1.0, 1.0), r.uniform(-0.32, 0.32), r.uniform(0.15, 0.32)
        b.ball(S("plaster", r.choice(c)) if i % 3 else S("grass", "5c8c48"), x, y, 0.36 + h * (0.9 if i % 3 else 0.4), 0.085 if i % 3 else 0.16, 1, 5)


def hydrant(b, r):
    b.spun("Paint|0.1|c02828", [(0.17, 0), (0.17, 0.05), (0.11, 0.08), (0.12, 0.55), (0.15, 0.57), (0.13, 0.68), (0.05, 0.76), (0, 0.78)], 9)
    b.rod("Paint|0.1|c02828", (-0.22, 0, 0.42), (0.22, 0, 0.42), 0.065, 7)


def postbox(b, r):
    b.box("Paint|0.05|2c4c8c", 0, 0, 0.2, 0.55, 0.5, 0.95)
    b.spun("Paint|0.05|2c4c8c", [(0.275, -0.25), (0.275, 0.25)], 10, T(0, 0, 1.15) @ RX(HALF))
    for e in (-0.2, 0.2):
        b.box(DARK, e, 0, 0, 0.07, 0.42, 0.2)
    b.box(DARK, 0, -0.26, 1.1, 0.34, 0.03, 0.05)


def phonebox(b, r):
    m = "Paint|0.05|c02830"
    b.box(m, 0, 0, 0, 0.95, 0.95, 0.12)
    b.box(Glow("ffe0a0", 0.9), 0, 0, 0.12, 0.80, 0.80, 2.05)
    for a in (-1, 1):
        for c in (-1, 1):
            b.box(m, a * 0.42, c * 0.42, 0.1, 0.10, 0.10, 2.2)
        for i in range(4):
            b.box(m, a * 0.42, 0, 0.3 + 0.5 * i, 0.05, 0.85, 0.05)
            b.box(m, 0, a * 0.42, 0.3 + 0.5 * i, 0.85, 0.05, 0.05)
    b.box(m, 0, 0, 2.25, 0.98, 0.98, 0.22, 0.85)


def bus_stop(b, r):
    for x in (-1.6, 1.6):
        for y in (0.0, 1.2):
            b.box(DARK, x, y, 0, 0.08, 0.08, 2.4)
    b.box("Glass|58708c", 0, 1.2, 0.35, 3.2, 0.04, 1.9)
    b.box(DARK, 0, 0.55, 2.4, 3.6, 1.7, 0.10)
    b.box(Glow("e0f0ff", 1.6), 0, 0.55, 2.36, 2.8, 0.12, 0.05)
    b.box(Glow(r.choice(["40c0ff", "ff60a0", "ffc040", "70e090"]), 1.1), 1.62, 0.6, 0.5, 0.10, 1.0, 1.7)
    b.box(S("planks", "9c6c48"), -0.3, 0.85, 0.45, 2.2, 0.4, 0.06)
    for x in r.sample([-1.0, -0.3, 0.4], r.randint(1, 3)):
        o = Bag()
        sitter(o, r, 0.5)
        b.stamp(o, T(x, 0.85, 0))


def bulbs(b, a, c, n=7, tint="ffd890", sag=0.35, k=2.4):
    """A string of lights."""
    a, c = Vector(a), Vector(c)
    pts = [a.lerp(c, i / n) - Vector((0, 0, sag * 4 * (i / n) * (1 - i / n))) for i in range(n + 1)]
    b.line(DARK, pts, 0.012, 3)
    for p in pts[1:-1]:
        b.ball(Glow(tint, k), p.x, p.y, p.z - 0.08, 0.085, 1.2, 5)


GOODS = [("d84030", "e8a030"), ("60a040", "a0c050"), ("e8c040", "e07830"), ("8c4898", "d060a0"), ("c89868", "8c6040"), ("e0d8c8", "a8c0d0")]


def stall(b, r, cloth=None, shine=True):
    """A market stall: its goods in boxes under a striped awning, somebody behind it."""
    w, c = r.choice([2.4, 3.0, 3.6]), cloth or r.choice(["b83038", "2c70a8", "3c8c58", "d89030", "8c48a0"])
    for x in (-w / 2, w / 2):
        for y in (-0.8, 0.8):
            b.rod(S("planks", "8c6c50"), (x, y, 0), (x, y, 2.5 if y > 0 else 2.15), 0.045)
    n = int(w / 0.3)
    for i in range(n):
        x0, x1 = -w / 2 - 0.15 + (w + 0.3) * i / n, -w / 2 - 0.15 + (w + 0.3) * (i + 1) / n
        m = S("canvas", c if i % 2 else "e8e0d0")
        b.sheet(m, [[(x0, 1.0, 2.58), (x1, 1.0, 2.58)], [(x0, 0.1, 2.52), (x1, 0.1, 2.52)], [(x0, -1.1, 2.12), (x1, -1.1, 2.12)], [(x0, -1.14, 1.88), (x1, -1.14, 1.88)]])
    b.box(S("planks", "9c7c58"), 0, -0.35, 0, w, 1.0, 0.8)
    k = int(w / 0.62)
    for i in range(k):
        x, g = -w / 2 + w * (i + 0.5) / k, r.choice(GOODS)
        b.box(S("planks", "a88860"), x, -0.40, 0.80, 0.54, 0.86, 0.13)
        for _ in range(9):
            b.ball(S("plaster", r.choice(g)), x + r.uniform(-0.18, 0.18), -0.40 + r.uniform(-0.32, 0.32), 0.95, r.uniform(0.07, 0.11), 1, 5)
    if shine:
        for x in (-w / 4, w / 4):
            b.ball(Glow("ffd890", 2.2), x, -0.5, 1.95, 0.12, 1.1, 6)
    o = Bag()
    person(o, r)
    b.stamp(o, T(r.uniform(-0.6, 0.6), 0.75, 0))


def parasol(b, r, c, x=0.0, y=0.0, h=2.3, k=1.35):
    b.rod(S("planks", "a88860"), (x, y, 0), (x, y, h + 0.2), 0.035)
    for i in range(8):
        a, d = TAU * i / 8, TAU * (i + 1) / 8
        b.add(S("canvas", c if i % 2 else "e8e0d0"), [(x, y, h + 0.35), (x + k * math.cos(a), y + k * math.sin(a), h - 0.12), (x + k * math.cos(d), y + k * math.sin(d), h - 0.12)], ((0, 1, 2),))


def cafe(b, r):
    """A table outside, its chairs, people at it."""
    c = r.choice(["b83038", "2c70a8", "3c8c58", "d89030"])
    b.spun(S("plaster", "d8d0c8"), [(0.03, 0.05), (0.03, 0.70), (0.48, 0.71), (0.48, 0.75)], 10)
    if r.random() < 0.7:
        parasol(b, r, c)
    for i in range(r.randint(2, 4)):
        q = RZ(TAU * i / 4 + r.uniform(-0.2, 0.2)) @ T(0, 0.85, 0)
        o = Bag()
        o.box(S("planks", "7c5840"), 0, 0.05, 0.42, 0.42, 0.42, 0.05)
        o.box(S("planks", "7c5840"), 0, 0.26, 0.42, 0.42, 0.04, 0.45)
        for a in (-0.18, 0.18):
            for d in (-0.13, 0.23):
                o.box(DARK, a, d, 0, 0.04, 0.04, 0.42)
        if r.random() < 0.7:
            sitter(o, r, 0.47)
        b.stamp(o, q)
    for _ in range(3):
        b.spun(S("plaster", r.choice(["e8e8e0", "c8a060", "d05050"])), [(0.06, 0.75), (0.06, 0.86)], 6, T(r.uniform(-0.25, 0.25), r.uniform(-0.25, 0.25), 0))


def cart(b, r):
    """Something hot to eat, off a barrow."""
    c = r.choice(["c03038", "d89828", "2c78a0"])
    b.box("Paint|0.05|" + c, 0, 0, 0.5, 1.7, 0.85, 0.6)
    b.box(S("plates", "c0c0c8"), 0, 0, 1.1, 1.8, 0.95, 0.06)
    for x in (-0.5, 0.0, 0.5):
        b.box(DARK, x, 0, 1.15, 0.36, 0.5, 0.08)
        b.ball(S("plaster", r.choice(["c87830", "a84828", "e8c868"])), x, 0, 1.24, 0.14, 0.6, 6)
    for x in (-0.6, 0.6):
        b.spun(DARK, [(0.32, -0.04), (0.32, 0.04)], 10, T(x, -0.46, 0.32) @ RX(HALF))
    parasol(b, r, c, 0.0, 0.2, 2.2, 1.25)
    b.ball(Glow("ffd890", 2.2), 0.5, -0.2, 1.9, 0.12, 1, 6)
    o = Bag()
    person(o, r)
    b.stamp(o, T(0, 0.85, 0))


def newsstand(b, r):
    b.box("Paint|0.1|" + r.choice(["2c5c4c", "7c2c38", "2c4470"]), 0, 0.3, 0, 2.6, 1.5, 2.3)
    b.box(DARK, 0, 0.2, 2.3, 3.0, 2.1, 0.14)
    b.box(Glow("ffe0a8", 1.3), 0, -0.44, 0.95, 2.3, 0.04, 1.2)
    for i in range(8):
        for j in range(2):
            b.box(S("plaster", r.choice(["d85050", "e8d060", "60a0c8", "e8e0d8", "a860b0"])), -1.0 + 0.29 * i, -0.62, 0.60 + 0.34 * j, 0.24, 0.05, 0.30)
    b.box(Glow(r.choice(["ffb040", "ff5080", "50c0ff"]), 1.6), 0, -0.86, 2.36, 2.2, 0.05, 0.3)


def vending(b, r):
    c = r.choice(["c02838", "2860b0", "289070"])
    b.box("Paint|0.05|" + c, 0, 0, 0, 0.95, 0.8, 1.9)
    b.box(Glow("e0f4ff", 1.4), -0.10, -0.41, 0.75, 0.62, 0.03, 0.95)
    for i in range(3):
        for j in range(3):
            b.box(S("plaster", r.choice(["d04040", "40a060", "e0b040", "4070c0"])), -0.31 + 0.21 * i, -0.44, 0.82 + 0.30 * j, 0.11, 0.03, 0.2)


def dumpster(b, r):
    m = "Paint|0.45|" + r.choice(["3c6c4c", "3c547c", "7c4838"])
    b.box(m, 0, 0, 0.18, 2.0, 1.2, 1.1, (1.08, 1.08))
    b.box(DARK, 0, 0.1, 1.28, 2.2, 1.2, 0.07, q=RX(0.08) if r.random() < 0.5 else None)
    for i in range(r.randint(2, 5)):
        b.ball(S("canvas", "1c1c22"), r.uniform(-1.5, 1.5), -0.95 - r.uniform(0, 0.3), 0.28, 0.36, 0.8, 7)


def rubbish(b, r):
    for _ in range(r.randint(4, 8)):
        x, y = r.uniform(-0.8, 0.8), r.uniform(-0.5, 0.5)
        if r.random() < 0.6:
            b.ball(S("canvas", r.choice(["1c1c22", "24282c", "d0ccc4"])), x, y, 0.26, r.uniform(0.28, 0.40), 0.8, 7)
        else:
            b.box(S("planks", "a88058"), x, y, 0, r.uniform(0.4, 0.7), r.uniform(0.4, 0.6), r.uniform(0.3, 0.6), q=RZ(r.uniform(0, 1)))


def crates(b, r):
    for i in range(r.randint(3, 7)):
        k = r.uniform(0.7, 1.0)
        x, y, z = (i % 3) * 1.05 - 1.0, (i // 3 % 2) * 1.05 - 0.5, 0.0 if i < 6 else 0.9
        q = T(x, y, z) @ RZ(r.uniform(-0.2, 0.2))
        b.box(S("planks", r.choice(["a88058", "9c7450", "8c6c50"])), 0, 0, 0, k, k, k, q=q)
        for e in (-1, 1):
            b.box(S("planks", "7c5c40"), 0, e * k / 2, 0, k + 0.05, 0.05, 0.10, q=q)
            b.box(S("planks", "7c5c40"), 0, e * k / 2, k - 0.1, k + 0.05, 0.05, 0.10, q=q)


def barrels(b, r, tint=None, glow=None):
    for i in range(r.randint(3, 7)):
        q = T((i % 3) * 0.72 - 0.7, (i // 3) * 0.70 - 0.5, 0)
        m = "Paint|0.5|" + (tint or r.choice(["3c5c84", "a83c30", "4c7050", "b08830"]))
        b.spun(m, [(0.30, 0), (0.31, 0.28), (0.33, 0.30), (0.31, 0.32), (0.31, 0.60), (0.33, 0.62), (0.31, 0.64), (0.30, 0.90)], 10, q)
        b.spun(glow or DARK, [(0.25, 0.905), (0.25, 0.92)], 10, q)


def tyres(b, r):
    for i in range(r.randint(3, 6)):
        x, y = r.uniform(-0.9, 0.9), r.uniform(-0.6, 0.6)
        for j in range(r.randint(1, 4)):
            b.spun(S("concrete", "1c1c20"), [(0.18, 0.02), (0.34, 0.0), (0.36, 0.10), (0.34, 0.20), (0.18, 0.18), (0.18, 0.02)], 12, T(x + r.uniform(-0.05, 0.05), y, 0.21 * j))


def cones(b, r, dig=True):
    """The road up: a hole, its barriers, a lamp."""
    if dig:
        b.box(S("soil", "4c3c34"), 0, 0, 0.0, 1.8, 1.3, 0.03)
        b.ball(S("soil", "8c6c54"), 1.4, 0.2, 0.05, 0.7, 0.6, 8, None, 0.3, r)
        o = Bag()
        person(o, r, "worker")
        b.stamp(o, T(-0.3, 0.1, -0.45))
    for x, y, t in ((0, -1.0, 0), (0, 1.0, 0)):
        for i in range(7):
            b.box(S("plaster", "e86820" if i % 2 else "f0f0e8"), x - 0.9 + 0.3 * i, y, 0.75, 0.3, 0.05, 0.24)
        for e in (-0.8, 0.8):
            b.box(DARK, x + e, y, 0, 0.06, 0.4, 0.8)
        b.ball(Glow("ffa020", 3), x + 0.9, y, 1.12, 0.10, 1, 6)
    for i in range(5):
        q = T(-1.9 + 0.9 * i, -1.5 - 0.1 * (i % 2), 0)
        b.box(S("plaster", "28282c"), 0, 0, 0, 0.36, 0.36, 0.04, q=q)
        b.spun(S("plaster", "e86820"), [(0.15, 0.04), (0.10, 0.28)], 8, q)
        b.spun(S("plaster", "f0f0e8"), [(0.10, 0.28), (0.075, 0.42)], 8, q)
        b.spun(S("plaster", "e86820"), [(0.075, 0.42), (0.03, 0.66)], 8, q)


def skip(b, r):
    b.box("Paint|0.4|d8a828", 0, 0, 0.1, 2.6, 1.6, 1.1, (1.25, 1.05))
    for _ in range(16):
        b.box(S(*r.choice([("planks", "9c7c58"), ("brick", "a86850"), ("concrete", "9c9c98"), ("plaster", "d0c8b8")])), r.uniform(-1.2, 1.2), r.uniform(-0.6, 0.6), r.uniform(1.0, 1.25), r.uniform(0.2, 0.9), r.uniform(0.15, 0.4), r.uniform(0.1, 0.3), q=T(0, 0, 0) @ RZ(r.uniform(-0.4, 0.4)))


def signal(b, r):
    b.rod(DARK, (0, 0, 0), (0, 0, 3.6), 0.07)
    b.rod(DARK, (0, 0, 3.5), (0, -2.6, 3.7), 0.05)
    for y, z in ((-2.5, 2.75), (0, 2.3)):
        b.box(S("plates", "202024"), 0, y, z, 0.34, 0.30, 0.95)
        go = r.randint(0, 2)
        for i, c in enumerate(("30ff70", "ffb020", "ff3020")):
            for e in (-1, 1):
                b.box(Glow(c, 3.0 if i == go else 0.12), e * 0.175, y, z + 0.08 + 0.29 * i, 0.02, 0.2, 0.2)


def lamp_post(b, r, tint="ffc878"):
    b.spun(DARK, [(0.16, 0), (0.12, 0.3), (0.05, 0.5), (0.045, 3.0), (0.12, 3.05)], 7)
    b.ball(Glow(tint, 2.8), 0, 0, 3.25, 0.21, 1.1, 8)
    b.spun(DARK, [(0.22, 3.44), (0.05, 3.60), (0, 3.7)], 7)


def fountain(b, r, water="3c88b0"):
    st = S("marble", "b8b0b8")
    b.spun(st, [(2.6, 0), (2.6, 0.5), (2.25, 0.5), (2.25, 0.3)], 24, smooth=False)
    b.disc("Water|" + water, 0, 0, 2.25, 0.40, 24)
    b.spun(st, [(0.4, 0.2), (0.25, 0.6), (0.22, 1.2), (1.1, 1.45), (1.15, 1.58), (0.3, 1.52), (0.16, 1.7), (0.15, 2.1), (0.5, 2.25), (0.5, 2.33), (0, 2.3)], 14)
    for i in range(12):
        a = TAU * i / 12
        b.line(S("snow", "d0e8ff"), [(0.95 * math.cos(a), 0.95 * math.sin(a), 1.56), (1.35 * math.cos(a), 1.35 * math.sin(a), 1.3), (1.5 * math.cos(a), 1.5 * math.sin(a), 0.42)], 0.045)
    b.spun(S("snow", "d0e8ff"), [(0.09, 2.3), (0.05, 3.0), (0, 3.1)], 6)


def statue(b, r):
    st, br = S("marble", "a8a0a8"), S("brass", "8ca088")
    b.box(st, 0, 0, 0, 2.6, 2.6, 0.3)
    b.box(st, 0, 0, 0.3, 1.5, 1.5, 1.9, 0.86)
    q = T(0, 0, 2.2) @ Matrix.Scale(1.7, 4)
    b.spun(br, [(0.26, 0), (0.20, 0.8), (0.24, 1.25), (0.12, 1.45)], 8, q, squash=(1, 0.7))
    b.ball(br, 0, 0, 1.62, 0.14, 1.15, 8, q)
    b.rod(br, q @ Vector((0.2, 0, 1.35)), q @ Vector((0.45, -0.25, 2.0)), 0.10)
    b.rod(br, q @ Vector((-0.2, 0, 1.35)), q @ Vector((-0.3, -0.1, 0.8)), 0.10)


def tent(b, r, c=None):
    m = S("canvas", c or r.choice(["6c7850", "8c8060", "a86848"]))
    b.sheet(m, [[(-1.6, -1.8, 0), (-1.6, 1.8, 0)], [(-0.75, -1.9, 1.35), (-0.75, 1.9, 1.35)], [(0, -1.95, 1.9), (0, 1.95, 1.9)], [(0.75, -1.9, 1.35), (0.75, 1.9, 1.35)], [(1.6, -1.8, 0), (1.6, 1.8, 0)]])
    b.add(Glow("ffc070", 0.7), [(-1.3, -1.7, 0.02), (1.3, -1.7, 0.02), (0, -1.8, 1.7)], ((0, 1, 2),))
    b.add(m, [(-1.6, 1.8, 0), (1.6, 1.8, 0), (0, 1.95, 1.9)], ((0, 1, 2),))
    for e in (-1, 1):
        for y in (-1.8, 1.8):
            b.rod(DARK, (e * 0.75, y, 1.35), (e * 2.4, y * 1.1, 0), 0.014, 3)


def campfire(b, r):
    for i in range(9):
        b.ball(S("rock", "8c8488"), 0.55 * math.cos(TAU * i / 9), 0.55 * math.sin(TAU * i / 9), 0.08, 0.16, 0.8, 6, None, 0.3, r)
    for i in range(4):
        b.rod(S("planks", "4c3428"), (0.35 * math.cos(1.6 * i), 0.35 * math.sin(1.6 * i), 0.05), (-0.05, 0, 0.45), 0.05)
    b.spun(Glow("ff9030", 3.5), [(0.20, 0.10), (0.24, 0.3), (0.10, 0.75), (0, 1.0)], 7, None, False)
    for i in range(r.randint(2, 4)):
        o = Bag()
        o.box(S("planks", "7c5c44"), 0, 0.1, 0, 0.7, 0.35, 0.34)
        sitter(o, r, 0.36)
        b.stamp(o, RZ(TAU * i / 4 + 0.4) @ T(0, 1.7, 0))


def container(b, r, tint=None, high=None):
    for i in range(high or r.randint(1, 3)):
        c = S("corrugated", tint or r.choice(["a84838", "3c6890", "c08838", "4c7858", "8c8c94", "70487c"]))
        q = T(r.uniform(-0.1, 0.1), 0, 2.6 * i)
        b.box(c, 0, 0, 0.05, 2.44, 6.06, 2.5, q=q)
        for x in (-1.2, 1.2):
            for y in (-3.0, 3.0):
                b.box(S("plates", "5c5860"), x, y, 0, 0.14, 0.14, 2.6, q=q)
        for x in (-0.7, -0.3, 0.3, 0.7):
            b.rod(STEEL, q @ Vector((x, -3.06, 0.2)), q @ Vector((x, -3.06, 2.4)), 0.03, 4)


def forklift(b, r):
    b.box("Paint|0.2|e0a020", 0, 0.2, 0.3, 1.1, 1.8, 0.7)
    b.box(DARK, 0, 0.9, 0.9, 1.0, 0.5, 0.35)
    for x in (-0.5, 0.5):
        for y in (-0.5, 0.75):
            b.rod(DARK, (x, y, 1.0), (x, y * 0.9 + 0.1, 2.1), 0.035)
        b.box(STEEL, x * 0.7, -0.85, 0, 0.09, 0.09, 2.6)
        b.box(STEEL, x * 0.7, -1.4, 0.55, 0.12, 1.1, 0.05)
        for y in (-0.45, 0.85):
            b.spun(DARK, [(0.28, -0.1), (0.28, 0.1)], 9, T(x, y, 0.28) @ RY(HALF))
    b.box(DARK, 0, 0.2, 2.1, 1.15, 1.5, 0.06)
    b.box(S("planks", "a88058"), 0, -1.45, 0.62, 1.0, 1.0, 0.85)
    o = Bag()
    sitter(o, r, 1.0)
    b.stamp(o, T(0, 0.3, 0))


def digger(b, r):
    m = "Paint|0.25|e0a020"
    for x in (-0.95, 0.95):
        b.box(DARK, x, 0, 0, 0.55, 3.2, 0.75, (1.0, 0.85))
    b.box(m, 0, 0.3, 0.85, 2.0, 2.4, 0.9, 0.95)
    b.box(GLASS, -0.55, -0.4, 1.7, 0.95, 1.2, 1.1, 0.9)
    b.box(m, -0.55, -0.4, 2.8, 0.95, 1.2, 0.07)
    arm = [Vector((0.5, -0.8, 1.3)), Vector((0.5, -2.4, 3.6)), Vector((0.5, -4.3, 2.6)), Vector((0.5, -4.5, 0.9))]
    for a, c, k in zip(arm, arm[1:], (0.22, 0.17, 0.13)):
        b.rod(m, a, c, k, 4)
    b.box(DARK, 0.5, -4.4, 0.0, 0.9, 0.8, 0.9, (1.0, 0.6))


def court(b, r):
    """Half of the neighbourhood's on it."""
    b.flat(S("concrete", r.choice(["48789c", "a85c48", "4c8c70"])), 0, 0, 9.4, 16.4, 0.02)
    b.flat(S("concrete", "b06848"), 0, -6.0, 3.6, 4.4, 0.03)
    b.flat(S("concrete", "b06848"), 0, 6.0, 3.6, 4.4, 0.03)
    w = S("plaster", "e8e4d8")
    for x in (-4.5, 4.5):
        b.flat(w, x, 0, 0.12, 16.0, 0.04)
    for y in (-8.0, 0, 8.0):
        b.flat(w, 0, y, 9.0, 0.12, 0.04)
    b.disc(w, 0, 0, 1.6, 0.04, 24, 1.48)
    for e in (-1, 1):
        b.disc(w, 0, e * 3.9, 1.6, 0.045, 24, 1.48)
        b.flat(w, 0, e * 3.85, 3.6, 0.12, 0.05)
        b.rod(DARK, (0, e * 8.6, 0), (0, e * 8.4, 3.4), 0.09)
        b.box(S("plaster", "e8e4e0"), 0, e * 7.9, 2.8, 1.8, 0.08, 1.1)
        b.spun("Paint|0.1|e06020", [(0.25, 0), (0.25, 0.04)], 10, T(0, e * 7.5, 3.0))
        for x in range(-2, 3):                                               # the fence behind
            b.rod(STEEL, (x * 2.35, e * 9.2, 0), (x * 2.35, e * 9.2, 3.2), 0.04, 4)
        for z in (1.0, 2.1, 3.2):
            b.rod(STEEL, (-4.7, e * 9.2, z), (4.7, e * 9.2, z), 0.022, 3)
    for _ in range(8):
        o = Bag()
        person(o, r)
        b.stamp(o, T(r.uniform(-4, 4), r.uniform(-7, 7), 0.04) @ RZ(r.uniform(0, TAU)))
    b.ball(S("plaster", "e07020"), r.uniform(-1, 1), -5, 2.2, 0.16, 1, 7)


def playground(b, r):
    b.disc(S("concrete", "b07058"), 0, 0, 4.4, 0.02, 24)
    p = [("Paint|0.05|" + c) for c in ("e03838", "3878d0", "e8b830", "40a060")]
    for x in (-2.6, -0.2):                                                    # swings
        for e in (-1, 1):
            b.rod(p[0], (x, 1.4 + e * 0.8, 0), (x, 1.4, 2.2), 0.05)
    b.rod(p[0], (-2.6, 1.4, 2.2), (-0.2, 1.4, 2.2), 0.05)
    for x in (-1.9, -0.9):
        for e in (-0.2, 0.2):
            b.rod(DARK, (x + e, 1.4, 2.2), (x + e, 1.4 + r.uniform(-0.5, 0.5), 0.6), 0.015, 3)
        b.box(DARK, x, 1.4, 0.55, 0.45, 0.2, 0.05)
    b.box(p[2], 2.0, 1.2, 1.5, 1.1, 1.1, 0.08)                               # a slide
    for x, y in ((1.5, 0.7), (2.5, 0.7), (1.5, 1.7), (2.5, 1.7)):
        b.rod(p[1], (x, y, 0), (x, y, 2.6), 0.05)
    b.spun(p[0], [(0.95, 2.6), (0, 3.4)], 4, T(2.0, 1.2, 0) @ RZ(TAU / 8), False)
    b.sheet(p[3], [[(1.65, 0.65, 1.55), (2.35, 0.65, 1.55)], [(1.65, -0.8, 0.6), (2.35, -0.8, 0.6)], [(1.65, -1.6, 0.2), (2.35, -1.6, 0.2)]])
    b.spun(p[1], [(1.1, 0.35), (1.1, 0.45)], 16, T(-1.4, -1.9, 0))           # a roundabout
    for i in range(4):
        a = TAU * i / 4
        b.rod(p[2], (-1.4 + math.cos(a), -1.9 + math.sin(a), 0.4), (-1.4, -1.9, 1.2), 0.035)
    for _ in range(4):
        o = Bag()
        person(o, r)
        b.stamp(o, T(r.uniform(-3, 3), r.uniform(-3, 0), 0) @ RZ(r.uniform(0, TAU)) @ Matrix.Scale(r.choice([0.65, 0.7, 1.0]), 4))


def bays(b, r):
    """A car park: its lines, and who's in it."""
    n = r.randint(4, 6)
    for i in range(n + 1):
        b.flat(S("plaster", "d8d4c8"), (i - n / 2) * 2.5, 0, 0.12, 4.8, 0.02)
    for i in range(n):
        if r.random() < 0.8:
            o = Bag()
            car(o, r)
            b.stamp(o, T((i - n / 2 + 0.5) * 2.5, r.uniform(-0.2, 0.2), 0.02) @ RZ(r.choice([0, math.pi]) + r.uniform(-0.03, 0.03)))


def manhole(b, r):
    b.disc(S("plates", "4c4848"), 0, 0, 0.42, 0.012, 14)
    b.disc(S("plates", "24242a"), 0, 0, 0.50, 0.008, 14, 0.42)


def patch(b, r):
    w, d = r.uniform(1.0, 3.0), r.uniform(0.8, 2.0)
    b.flat(S("asphalt", r.choice(["5c5c64", "4c4c54", "8c8c94"])), 0, 0, w, d, 0.010)


# ── What stands on roofs ─────────────────────────────────────────────────────

def cooler(b, r):
    b.box(STEEL, 0, 0, 0.25, 1.8, 1.3, 1.1)
    for x in (-0.42, 0.42):
        b.spun(DARK, [(0.38, 1.35), (0.38, 1.44), (0.33, 1.44), (0.33, 1.36), (0, 1.36)], 12, T(x, 0, 0))
        for i in range(4):
            b.box(STEEL, 0, 0, 0, 0.62, 0.08, 0.02, q=T(x, 0, 1.40) @ RZ(TAU * i / 8))
    for i in range(6):
        b.box(DARK, 0, -0.655, 0.36 + 0.15 * i, 1.6, 0.03, 0.06)
    for x in (-0.7, 0.7):
        b.box(DARK, x, 0, 0, 0.12, 1.2, 0.25)
    b.line(S("plates", "a09890"), [(0.9, 0.3, 0.6), (1.4, 0.3, 0.6), (1.4, 0.3, 0.1), (2.2, 0.3, 0.1)], 0.07, 6)


def ducts(b, r):
    m = S("plates", "a0a0a8")
    l = r.uniform(3.0, 5.0)
    b.box(m, 0, 0, 0.3, l, 0.7, 0.6)
    for i in range(int(l / 0.9)):
        b.box(S("plates", "78787f"), -l / 2 + 0.5 + 0.9 * i, 0, 0.27, 0.07, 0.76, 0.66)
        b.box(DARK, -l / 2 + 0.5 + 0.9 * i, 0, 0, 0.08, 0.5, 0.3)
    b.box(m, l / 2 - 0.35, 0, 0.3, 0.7, 0.7, 1.3)
    b.box(m, l / 2 - 0.35, -0.5, 1.1, 0.7, 0.9, 0.5)
    b.box(DARK, l / 2 - 0.35, -0.96, 1.16, 0.58, 0.02, 0.38)


def chimneys(b, r):
    n = r.randint(2, 4)
    b.box(S("brick", "a87868"), 0, 0, 0, 0.55 * n + 0.3, 0.8, 1.5)
    b.box(S("concrete", "a09c98"), 0, 0, 1.5, 0.55 * n + 0.45, 0.95, 0.12)
    for i in range(n):
        b.spun(S("tiles", "c07850"), [(0.17, 1.62), (0.14, 2.2), (0.18, 2.25), (0.14, 2.32)], 8, T((i - (n - 1) / 2) * 0.55, 0, 0))


def stairhead(b, r):
    b.box(S("brick", r.choice(["9c7c70", "a08c80", "8c8088"])), 0, 0, 0, 2.6, 2.4, 2.5)
    b.box(S("concrete", "8c8a90"), 0, 0, 2.5, 2.9, 2.7, 0.16)
    b.box("Paint|0.2|" + r.choice(["7c3c30", "3c5c50", "4c4c70"]), 0.3, -1.21, 0, 0.95, 0.04, 2.0)
    b.ball(Glow("ffc878", 2.6), 0.3, -1.35, 2.2, 0.12, 1, 6)
    b.box(S("planks", "8c7058"), -0.85, -1.3, 0, 0.5, 0.2, 1.3, q=RX(0.05))


def tank(b, r):
    for x in (-0.9, 0.9):
        for y in (-0.9, 0.9):
            b.rod(DARK, (x, y, 0), (x * 0.9, y * 0.9, 2.3), 0.09, 4)
        b.rod(DARK, (x, -0.9, 0.3), (x, 0.9, 2.1), 0.035, 4)
    b.box(DARK, 0, 0, 2.3, 2.3, 2.3, 0.12)
    b.spun(S("planks", r.choice(["8c6450", "9c7458", "7c5c4c"])), [(1.25, 2.42), (1.2, 5.0), (0, 5.0)], 16)
    b.spun(S("corrugated", "7c6860"), [(1.4, 4.95), (0.1, 6.2), (0, 6.25)], 16)
    for z in (2.8, 3.5, 4.2, 4.8):
        b.spun(DARK, [(1.26, z), (1.26, z + 0.06)], 16)
    for x in (-0.2, 0.2):
        b.rod(DARK, (x, -1.32, 0), (x, -1.30, 5.0), 0.025, 4)


def mast(b, r):
    h = r.uniform(4.0, 8.0)
    b.rod(STEEL, (0, 0, 0), (0, 0, h), 0.09, 5, 0.04)
    for i in range(4):
        z = h * (0.55 + 0.11 * i)
        b.rod(STEEL, (-0.7 + 0.1 * i, 0, z), (0.7 - 0.1 * i, 0, z), 0.03, 4)
    for i in range(3):
        a = TAU * i / 3
        b.rod(DARK, (0, 0, h * 0.8), (1.8 * math.cos(a), 1.8 * math.sin(a), 0), 0.012, 3)
    b.ball(Glow("ff3020", 4), 0, 0, h + 0.1, 0.13, 1, 6)


def dishes(b, r):
    for i in range(r.randint(1, 3)):
        q = T(i * 1.3 - 1.0, r.uniform(-0.3, 0.3), 0)
        b.rod(DARK, q @ Vector((0, 0, 0)), q @ Vector((0, 0, 0.8)), 0.05)
        b.spun(S("plates", "c0c0c8"), [(0, 0), (0.35, 0.05), (0.62, 0.2), (0.66, 0.26), (0.62, 0.24), (0.33, 0.09), (0, 0.04)], 14, q @ T(0, 0, 0.85) @ RZ(0.6) @ RX(0.9))


def skylight(b, r):
    b.box(S("concrete", "8c8a90"), 0, 0, 0, 2.6, 1.8, 0.3)
    c = r.choice(["ffc880", "ffb060", "a0d0ff"])
    for e in (-1, 1):
        b.sheet(Glow(c, r.choice([0.5, 0.9, 1.3])), [[(-1.2, e * 0.8, 0.3), (1.2, e * 0.8, 0.3)], [(-1.2, 0, 0.85), (1.2, 0, 0.85)]])
        for i in range(5):
            b.rod(DARK, (-1.2 + 0.6 * i, e * 0.82, 0.31), (-1.2 + 0.6 * i, 0, 0.88), 0.035, 4)
    b.rod(DARK, (-1.25, 0, 0.88), (1.25, 0, 0.88), 0.05, 4)


def solar(b, r):
    for i in range(r.randint(2, 4)):
        q = T(0, i * 1.5 - 1.6, 0.25) @ RX(0.5)
        b.box(S("plates", "5c6070"), 0, 0, 0, 3.4, 1.05, 0.05, q=q)
        for j in range(4):
            b.box("Glass|10204c", -1.26 + 0.84 * j, 0, 0.05, 0.78, 0.96, 0.015, q=q)


def allotment(b, r):
    """Somebody's garden up there."""
    for i in range(r.randint(2, 4)):
        q = T((i % 2) * 2.3 - 1.1, (i // 2) * 1.5 - 0.7, 0)
        b.box(S("planks", "8c6848"), 0, 0, 0, 1.9, 1.0, 0.42, q=q)
        b.box(S("soil", "6c5040"), 0, 0, 0.42, 1.75, 0.85, 0.02, q=q)
        c = r.choice(["5c8c48", "7ca050", "4c7c50"])
        for _ in range(12):
            p = q @ Vector((r.uniform(-0.75, 0.75), r.uniform(-0.32, 0.32), 0.52))
            b.ball(S("grass", c), *p, r.uniform(0.12, 0.22), 0.9, 5, None, 0.4, r)
            if r.random() < 0.4:
                b.ball(S("plaster", r.choice(["d84040", "e8b040", "e878a0"])), p.x, p.y, 0.70, 0.07, 1, 4)


def washing(b, r):
    for x in (-2.0, 2.0):
        b.rod(DARK, (x, 0, 0), (x, 0, 2.0), 0.04)
        b.rod(DARK, (x, -0.6, 1.95), (x, 0.6, 1.95), 0.03)
    for y in (-0.5, 0.0, 0.5):
        b.rod(DARK, (-2.0, y, 1.93), (2.0, y, 1.93), 0.01, 3)
        x = -1.7
        while x < 1.5:
            w, h = r.uniform(0.35, 0.9), r.uniform(0.5, 1.2)
            m = S("canvas", r.choice(["d8d0c8", "b84848", "4868a8", "d8b058", "58987c", "a868a0", "e8e4e0"]))
            b.sheet(m, [[(x + w * i / 3, y + 0.05 * math.sin(4 * i + h * (1 - j) * 9), 1.92 - h * j) for i in range(4)] for j in (0, 1)])
            x += w + 0.12


def terrace(b, r):
    """Drinks on the roof: a deck, loungers, parasols, lights on strings."""
    b.box(S("planks", "a87c58"), 0, 0, 0, 7.0, 5.0, 0.12)
    c = r.choice(["d84858", "3888b8", "e0a030"])
    for x in (-3.3, 3.3):
        for y in (-2.3, 2.3):
            b.rod(DARK, (x, y, 0), (x, y, 3.0), 0.05)
    for a, d in (((-3.3, -2.3, 3.0), (3.3, -2.3, 3.0)), ((3.3, -2.3, 3.0), (3.3, 2.3, 3.0)), ((3.3, 2.3, 3.0), (-3.3, 2.3, 3.0)), ((-3.3, 2.3, 3.0), (-3.3, -2.3, 3.0)), ((-3.3, -2.3, 3.0), (3.3, 2.3, 3.0))):
        bulbs(b, a, d, 8, r.choice(["ffd890", "ffc070"]))
    b.box(S("planks", "7c5440"), 0, 1.9, 0.12, 3.4, 0.6, 1.05)
    b.box(Glow("ffc070", 1.6), 0, 2.28, 0.5, 3.0, 0.06, 1.3)
    for i in range(7):
        b.spun(S("plaster", r.choice(["60a070", "a86030", "c0d0d8"])), [(0.06, 1.17), (0.06, 1.4), (0.025, 1.5)], 5, T(-1.2 + 0.4 * i, 1.8, 0))
    for x, y in ((-2.0, -1.0), (0.6, -1.2), (2.3, 0.0)):
        o = Bag()
        cafe(o, r)
        b.stamp(o, T(x, y, 0.12))
    for _ in range(5):
        o = Bag()
        person(o, r, "smart")
        b.stamp(o, T(r.uniform(-2.8, 2.8), r.uniform(0.2, 1.4), 0.12) @ RZ(r.uniform(0, TAU)))


def pool(b, r):
    b.box(S("tiles", "c0c8d0"), 0, 0, 0, 7.4, 4.8, 0.30)
    b.box(Glow("30b8e8", 0.75), 0, 0, 0.28, 5.4, 2.9, 0.04)
    for i in range(6):
        b.rod(S("plaster", "c8f0ff"), (-2.5 + r.uniform(0, 3.4), -1.2 + 0.45 * i, 0.325), (-1.4 + r.uniform(0, 3.4), -1.15 + 0.45 * i, 0.325), 0.02, 3)
    for x in (-2.8, -1.4, 0.0, 1.4, 2.8):
        b.box(S("canvas", r.choice(["e8e4e0", "d85868", "3c88b0"])), x, 1.95, 0.45, 0.65, 0.9, 0.08)
        b.box(S("canvas", "e8e4e0"), x, 2.45, 0.45, 0.65, 0.6, 0.08, q=T(0, 0, 0))
    parasol(b, r, "d85868", 2.1, 1.9, 2.4)
    parasol(b, r, "d85868", -2.1, 1.9, 2.4)
    for _ in range(3):
        o = Bag()
        person(o, r)
        b.stamp(o, T(r.uniform(-1.8, 1.8), r.uniform(-0.8, 0.8), -0.75))


def helipad(b, r):
    b.spun(S("concrete", "6c6c78"), [(4.2, 0), (4.2, 0.4)], 28, smooth=False)
    w = S("plaster", "e8e0c8")
    b.disc(w, 0, 0, 3.6, 0.42, 32, 3.25)
    for x in (-1.0, 1.0):
        b.flat(w, x, 0, 0.5, 3.2, 0.42)
    b.flat(w, 0, 0, 1.6, 0.5, 0.425)
    for i in range(12):
        b.ball(Glow("40ff90" if i % 2 else "ffd060", 3), 4.0 * math.cos(TAU * i / 12), 4.0 * math.sin(TAU * i / 12), 0.46, 0.13, 1, 5)


def pigeons(b, r):
    b.box(S("planks", "9c8468"), 0, 0, 0.4, 2.0, 1.1, 1.1)
    b.box(S("corrugated", "7c7068"), 0, 0, 1.5, 2.3, 1.4, 0.07)
    b.box(DARK, 0, -0.56, 0.6, 1.6, 0.03, 0.7)
    for i in range(8):
        b.ball(S("plaster", r.choice(["8c94a8", "c8c8d0", "5c6078"])), r.uniform(-1.8, 1.8), r.uniform(-1.8, -0.8), 0.12, 0.11, 1, 5)


def tar(b, r):
    """The roof mended."""
    for _ in range(r.randint(2, 4)):
        b.flat(S("roofing", r.choice(["4c4c54", "5c5860", "b0aca8"])), r.uniform(-1.5, 1.5), r.uniform(-1.5, 1.5), r.uniform(0.8, 2.6), r.uniform(0.6, 1.8), 0.012, r.choice([0, 0, 0.2]))


# ── On the water ─────────────────────────────────────────────────────────────

def rowing(b, r):
    m = "Paint|0.15|" + r.choice(["a84838", "3c6890", "c8c0b0", "4c7858"])
    rows = []
    for i in range(8):
        t = i / 7
        w = 0.62 * math.sin(math.pi * min(1, 0.16 + 0.84 * t)) ** 0.6 if i < 7 else 0.02
        rows.append([(x * w, -1.7 + 3.4 * t, z + 0.3 * abs(t - 0.4) ** 2) for x, z in ((-1, 0.42), (-0.8, 0.02), (0, -0.1), (0.8, 0.02), (1, 0.42))])
    b.sheet(m, rows)
    b.sheet(S("planks", "8c6c50"), [[tuple(Vector(x[1]) + Vector((0, 0, 0.06))), tuple(Vector(x[3]) + Vector((0, 0, 0.06)))] for x in rows])
    for y in (-0.8, 0.3):
        b.box(S("planks", "a88058"), 0, y, 0.25, 1.0, 0.26, 0.04)


def barge(b, r):
    m = "Paint|0.45|" + r.choice(["5c4848", "3c5468", "6c5c44"])
    b.box(m, 0, 0, -0.4, 4.0, 17.0, 1.4)
    b.box(m, 0, -9.0, -0.3, 4.0, 1.6, 1.5, (0.5, 0.6), shift=(0, -0.3))
    b.box(DARK, 0, -1.8, 1.0, 3.2, 11.2, 0.06)
    b.box(S("plates", "8c8478"), 0, 6.6, 1.0, 3.0, 2.8, 2.0)
    b.box(Glow("ffd090", 1.4), 0, 5.18, 1.9, 2.5, 0.04, 0.7)
    b.box(S("plates", "c0b8a8"), 0, 6.6, 3.0, 3.4, 3.3, 0.12)
    b.rod(STEEL, (0.9, 7.4, 3.0), (0.9, 7.4, 4.6), 0.14, 7)
    for i in range(3):
        o = Bag()
        r.choice([crates, crates, barrels])(o, r)
        b.stamp(o, T(r.uniform(-0.4, 0.4), -6.0 + 3.6 * i, 1.06) @ Matrix.Scale(1.25, 4))
    b.ball(Glow("ff4030", 3), -1.8, -8.6, 1.5, 0.16, 1, 6)
    b.ball(Glow("40ff70", 3), 1.8, -8.6, 1.5, 0.16, 1, 6)
    for y in (-7, -3, 1, 5):
        for e in (-1, 1):
            b.spun(DARK, [(0.2, -0.14), (0.38, -0.14), (0.38, 0.14), (0.2, 0.14)], 10, T(e * 2.1, y, 0.5) @ RY(HALF))


def cruiser(b, r):
    """A motor yacht, or a fishing boat."""
    c = "Paint|0.05|" + r.choice(["e0e0e4", "e0e0e4", "2c4870", "a83c38"])
    rows = []
    for i in range(10):
        t = i / 9
        w = 1.5 * math.sin(math.pi * min(1, 0.22 + 0.78 * (1 - t))) ** 0.55 if t > 0.0 else 0.03
        rows.append([(x * w, -4.5 + 8.6 * t, z + 0.5 * (1 - t) ** 2) for x, z in ((-1, 1.0), (-0.85, 0.1), (0, -0.3), (0.85, 0.1), (1, 1.0))])
    b.sheet(c, rows)
    b.sheet(S("planks", "b88c60"), [[tuple(Vector(x[0]) - Vector((0, 0, 0.08))), tuple(Vector(x[4]) - Vector((0, 0, 0.08)))] for x in rows])
    b.box(S("plates", "d8d8dc"), 0, 0.6, 0.9, 2.0, 3.8, 0.9, (0.9, 0.85))
    b.box(Glow("ffd8a0", 1.0), 0, 0.6, 1.15, 1.96, 3.3, 0.35, (0.96, 0.95))
    b.box(S("plates", "d8d8dc"), 0, 0.8, 1.8, 1.7, 2.4, 0.10)
    b.box(GLASS, 0, 0.2, 1.9, 1.3, 1.0, 0.6, (0.9, 0.6))
    b.rod(STEEL, (0, 1.4, 1.9), (0, 1.5, 4.0), 0.04)
    b.ball(Glow("ffffff", 3), 0, 1.5, 4.05, 0.12, 1, 6)
    for e in (-1, 1):
        b.line(STEEL, [(e * 0.2, -4.2, 2.0), (e * 1.0, -3.0, 1.85), (e * 1.45, -1.4, 1.7), (e * 1.5, 0.5, 1.6)], 0.025, 3)


def party(b, r):
    """A boat with a band on it."""
    b.box("Paint|0.05|a83040", 0, 0, -0.3, 3.8, 12.0, 1.3, (1.05, 1.02))
    for z, l in ((1.0, 10.0), (3.2, 7.6)):
        b.box(S("planks", "b88c60"), 0, 0.4, z, 3.8, l + 0.8, 0.12)
        b.box(Glow("ffc878", 1.5), 0, 0.8, z + 0.12, 2.6, l - 2.0, 1.7)
        for e in (-1, 1):
            for i in range(int(l)):
                b.box(S("plaster", "e8e0d0"), e * 1.75, -l / 2 + 0.6 + i, z + 0.1, 0.09, 0.09, 2.0 if z < 2 else 1.0)
            b.rod(S("plaster", "e8e0d0"), (e * 1.75, -l / 2 + 0.4, z + 1.05), (e * 1.75, l / 2 + 0.4, z + 1.05), 0.05, 4)
    b.box(S("canvas", "e8e0d0"), 0, 0.8, 5.0, 3.6, 6.4, 0.12)
    for e in (-1, 1):
        bulbs(b, (e * 1.9, -6.0, 2.6), (e * 1.7, -2.6, 5.4), 7, "ffd890", 0.3)
        bulbs(b, (e * 1.9, 6.2, 2.6), (e * 1.7, 4.2, 5.4), 7, "ff80b0", 0.3)
    for _ in range(9):
        o = Bag()
        person(o, r, "smart")
        b.stamp(o, T(r.uniform(-1.4, 1.4), r.uniform(-5.4, -3.6), 1.12) @ RZ(r.uniform(0, TAU)))


def buoy(b, r):
    b.spun("Paint|0.2|d83828", [(0, -0.3), (0.55, -0.2), (0.6, 0.2), (0.2, 0.9), (0.12, 1.5)], 10)
    b.ball(Glow("ff5030", 4), 0, 0, 1.7, 0.18, 1, 6)


# ── Odd corners of the map ───────────────────────────────────────────────────

def snowman(b, r):
    for z, k in ((0.45, 0.55), (1.15, 0.40), (1.70, 0.27)):
        b.ball(S("snow", "c8d8f0"), 0, 0, z, k, 0.95, 10)
    b.rod(S("plaster", "e87828"), (0, -0.24, 1.70), (0, -0.55, 1.68), 0.05, 5, 0.005)
    b.spun(S("canvas", "202028"), [(0.34, 1.90), (0.34, 1.93), (0.21, 1.94), (0.21, 2.25), (0, 2.26)], 10)
    b.spun(S("canvas", "c02838"), [(0.31, 1.45), (0.33, 1.53), (0.29, 1.58)], 9)
    for e in (-1, 1):
        b.rod(S("planks", "4c3428"), (e * 0.35, 0, 1.2), (e * 0.95, -0.1, 1.6), 0.025)


def igloo(b, r):
    for i in range(4):
        t, u = HALF * i / 4, HALF * (i + 1) / 4
        b.spun(S("snow", "b8cce8" if i % 2 else "d0e0f4"), [(1.8 * math.cos(t), 1.8 * math.sin(t)), (1.78 * math.cos(u), 1.78 * math.sin(u))], 14, None, False)
    b.spun(S("snow", "c0d0ec"), [(0.75, -2.3), (0.75, -1.2)], 12, RX(HALF) @ RY(0) @ Matrix.Scale(-1, 4, (0, 0, 1)), False)
    b.box(Glow("ffb060", 1.2), 0, -2.32, 0.0, 0.8, 0.04, 0.6)


def cactus(b, r):
    m = S("grass", "5c8858")
    h = r.uniform(1.6, 3.2)
    b.spun(m, [(0.22, 0), (0.25, h * 0.5), (0.20, h * 0.92), (0, h)], 8)
    for e in (-1, 1):
        if r.random() < 0.8:
            z = h * r.uniform(0.35, 0.6)
            b.rod(m, (0, 0, z), (e * 0.62, 0, z + 0.1), 0.13, 7)
            b.rod(m, (e * 0.62, 0, z + 0.05), (e * 0.64, 0, z + h * 0.35), 0.13, 7, 0.08)


def wagon(b, r):
    b.box(S("planks", "9c7048"), 0, 0, 0.75, 1.5, 3.0, 0.6, (1.12, 1.04))
    rows = [[(1.0 * math.cos(math.pi * i / 8), y, 1.45 + 1.25 * math.sin(math.pi * i / 8)) for i in range(9)] for y in (-1.6, -0.8, 0, 0.8, 1.6)]
    b.sheet(S("canvas", "d8c8a8"), rows)
    for e in (-1, 1):
        for y in (-1.0, 1.0):
            q = T(e * 0.95, y, 0.6) @ RY(HALF)
            b.spun(S("planks", "6c4c34"), [(0.60, -0.05), (0.60, 0.05), (0.50, 0.05), (0.50, -0.05), (0.60, -0.05)], 14, q)
            for i in range(4):
                b.box(S("planks", "6c4c34"), 0, 0, -0.03, 1.1, 0.06, 0.06, q=q @ RZ(math.pi * i / 4))


def horse(b, r):
    m, d = S("canvas", r.choice(["7c4c30", "4c3428", "a88460", "3c3434"])), S("canvas", "2c2020")
    b.ball(m, 0, 0.0, 1.15, 0.36, 0.95, 8, Matrix.Scale(1.9, 4, (0, 1, 0)))
    for x in (-0.18, 0.18):
        for y in (-0.5, 0.5):
            b.rod(m, (x, y, 1.0), (x, y + 0.05, 0), 0.09, 5, 0.06)
    b.rod(m, (0, -0.55, 1.3), (0, -0.95, 1.85), 0.18, 6, 0.12)
    b.rod(m, (0, -0.90, 1.88), (0, -1.35, 1.65), 0.14, 6, 0.08)
    b.box(d, 0, -0.70, 1.55, 0.07, 0.35, 0.45)
    b.rod(d, (0, 0.65, 1.3), (0, 0.85, 0.6), 0.07, 5, 0.03)
    b.box(S("canvas", "a84030"), 0, 0.0, 1.45, 0.66, 0.6, 0.08)


def toadstools(b, r, c=None):
    c = c or r.choice(["40e0d0", "c060ff", "ff70c0", "60a0ff"])
    for _ in range(r.randint(3, 6)):
        q, h = T(r.uniform(-0.9, 0.9), r.uniform(-0.9, 0.9), 0), r.uniform(0.5, 1.8)
        b.spun(S("plaster", "d8d0e0"), [(0.10, 0), (0.07, h)], 6, q)
        b.spun(Glow(c, 1.1), [(h * 0.45, h * 0.92), (h * 0.40, h * 1.10), (h * 0.2, h * 1.30), (0, h * 1.36)], 10, q)


def lantern(b, r):
    """Of stone, a flame in it."""
    m = S("rock", "a8a0a0")
    b.box(m, 0, 0, 0, 0.75, 0.75, 0.2)
    b.spun(m, [(0.16, 0.2), (0.14, 1.0), (0.36, 1.1), (0.36, 1.2)], 8, None, False)
    b.box(Glow("ffc070", 2.2), 0, 0, 1.2, 0.42, 0.42, 0.38)
    b.spun(m, [(0.62, 1.56), (0.30, 1.80), (0.08, 1.9), (0, 2.1)], 4, RZ(TAU / 8), False)


def grave(b, r):
    q = RZ(r.uniform(-0.2, 0.2)) @ RY(r.uniform(-0.12, 0.12))
    b.box(S("blocks", "a0a0b4"), 0, 0, 0, 0.8, 0.2, 1.0, q=q)
    b.spun(S("blocks", "a0a0b4"), [(0.4, -0.1), (0.4, 0.1)], 12, q @ T(0, 0, 1.0) @ RX(HALF), False)
    b.box(S("soil", "6c5c54"), 0, -0.9, 0, 0.8, 1.6, 0.12)
    if r.random() < 0.5:
        for _ in range(5):
            b.ball(S("plaster", r.choice(["d84858", "e8e0e8", "e8b050"])), r.uniform(-0.25, 0.25), -0.35 + r.uniform(-0.1, 0.1), 0.2, 0.08, 1, 4)
    if r.random() < 0.4:
        b.spun(Glow("ffb050", 2.6), [(0.05, 0.12), (0.07, 0.28), (0, 0.42)], 5, T(0.32, -0.3, 0))


def candles(b, r):
    for _ in range(r.randint(5, 10)):
        q, h = T(r.uniform(-0.6, 0.6), r.uniform(-0.5, 0.5), 0), r.uniform(0.15, 0.6)
        b.spun(S("plaster", "d8ccb8"), [(0.07, 0), (0.06, h)], 6, q)
        b.spun(Glow("ffb050", 3), [(0.04, h + 0.03), (0.055, h + 0.10), (0, h + 0.24)], 5, q)


def crystal(b, r, c="5c48f0"):
    for i in range(r.randint(3, 6)):
        h = r.uniform(0.5, 2.0)
        q = T(r.uniform(-0.4, 0.4), r.uniform(-0.4, 0.4), 0) @ RZ(r.uniform(0, TAU)) @ RX(r.uniform(0.0, 0.6))
        b.spun(S("ice", c) if r.random() < 0.75 else Glow("a890ff", 1.0), [(h * 0.14, -0.1), (h * 0.18, h * 0.65), (0, h)], 6, q, False)


def boulders(b, r, m=None):
    for i in range(r.randint(2, 5)):
        k = r.uniform(0.25, 0.8)
        b.ball(m or S("rock", "8c8488"), r.uniform(-0.9, 0.9), r.uniform(-0.9, 0.9), k * 0.4, k, 0.75, 8, None, 0.45, r)


def snag(b, r):
    """A tree that's been burnt."""
    m = S("planks", "2c2020")
    h = r.uniform(2.5, 4.5)
    b.rod(m, (0, 0, 0), (0.1, 0, h), 0.18, 6, 0.04)
    for i in range(6):
        a, z = r.uniform(0, TAU), h * r.uniform(0.35, 0.85)
        b.rod(m, (0, 0, z), ((h - z) * 0.6 * math.cos(a), (h - z) * 0.6 * math.sin(a), z + h * 0.2), 0.06, 4, 0.01)


def scrap(b, r):
    for _ in range(12):
        q = T(r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(0, 0.4)) @ RZ(r.uniform(0, TAU)) @ RX(r.uniform(-0.6, 0.6))
        b.box("Paint|0.8|" + r.choice(["8c4838", "50687c", "8c7c40", "a0a0a4", "4c6c54"]), 0, 0, 0, r.uniform(0.4, 1.4), r.uniform(0.3, 1.0), r.uniform(0.06, 0.4), q=q)
    b.spun(S("concrete", "1c1c20"), [(0.18, 0.0), (0.36, 0.0), (0.36, 0.2), (0.18, 0.2), (0.18, 0.0)], 12, T(0.8, -0.8, 0))


def market(b, r):
    """A whole night market: stalls down both sides, lights strung over it, everybody there."""
    for i in range(3):
        for e in (-1, 1):
            o = Bag()
            r.choice([stall, stall, stall, cart])(o, r)
            b.stamp(o, T(-4.4 + 4.4 * i, e * 2.6, 0) @ RZ(0 if e > 0 else math.pi))
    for i in range(4):
        for e in (-1, 1):
            b.rod(DARK, (-6.6 + 4.4 * i, e * 1.3, 0), (-6.6 + 4.4 * i, e * 1.3, 3.6), 0.045)
        bulbs(b, (-6.6 + 4.4 * i, -1.3, 3.6), (-6.6 + 4.4 * i, 1.3, 3.6), 4)
        if i < 3:
            for e in (-1, 1):
                bulbs(b, (-6.6 + 4.4 * i, e * 1.3, 3.6), (-2.2 + 4.4 * i, -e * 1.3, 3.6), 7, "ffd890" if e > 0 else "ffb070")
    for _ in range(16):
        o = Bag()
        person(o, r)
        b.stamp(o, T(r.uniform(-6.2, 6.2), r.uniform(-0.95, 0.95), 0) @ RZ(r.uniform(0, TAU)) @ Matrix.Scale(1.12, 4))


def lilies(b, r):
    for _ in range(r.randint(4, 8)):
        x, y, k = r.uniform(-1.4, 1.4), r.uniform(-1.4, 1.4), r.uniform(0.25, 0.5)
        a = r.uniform(0, TAU)
        b.add(S("grass", r.choice(["5c9050", "6ca058"])), [(x, y, 0.03)] + [(x + k * math.cos(a + 5.6 * i / 11), y + k * math.sin(a + 5.6 * i / 11), 0.03) for i in range(12)], [(0, i, i + 1) for i in range(1, 12)])
        if r.random() < 0.4:
            b.spun(S("plaster", r.choice(["f0a0c0", "f0e0e8"])), [(0.05, 0.04), (0.20, 0.16), (0.10, 0.20), (0, 0.12)], 7, T(x, y, 0), False)


def fireflies(b, r, c="c8ff80"):
    for _ in range(9):
        b.ball(Glow(c, 4), r.uniform(-2.5, 2.5), r.uniform(-2.5, 2.5), r.uniform(0.6, 3.5), 0.09, 1, 5)


def flags(b, r, c=None):
    b.rod(STEEL, (0, 0, 0), (0, 0, 6.0), 0.06)
    b.ball(S("brass", "e0c070"), 0, 0, 6.05, 0.12, 1, 6)
    m = S("canvas", c or r.choice(["b83038", "2c5ca0", "e0b040"]))
    b.sheet(m, [[(0.05 + 2.2 * i / 7, 0.18 * math.sin(i * 1.3), z) for i in range(8)] for z in (5.9, 5.2, 4.5)])


def palm(b, r):
    h = r.uniform(4.5, 6.5)
    top = Vector((r.uniform(-0.6, 0.6), r.uniform(-0.6, 0.6), h))
    b.line(S("planks", "8c7058"), [(0, 0, 0), tuple(top * 0.5 + Vector((0.12, 0, 0))), tuple(top)], 0.17, 6)
    for i in range(10):
        a, l = TAU * i / 10 + r.uniform(-0.2, 0.2), r.uniform(1.9, 2.6)
        c, d = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        rows = []
        for j in range(6):
            t = j / 5
            p = top + c * l * t + Vector((0, 0, 0.7 * math.sin(math.pi * t * 0.8) - 1.3 * t * t))
            w = 0.36 * math.sin(math.pi * min(1, 0.12 + 0.88 * t)) + 0.02
            rows.append([tuple(p - d * w - Vector((0, 0, 0.12))), tuple(p), tuple(p + d * w - Vector((0, 0, 0.12)))])
        b.sheet(S("grass", "5c9050"), rows)


def copter(b, r, tint="5c6840"):
    m = "Paint|0.1|" + tint
    b.ball(m, 0, 0, 1.5, 1.1, 1.0, 12, Matrix.Scale(1.7, 4, (0, 1, 0)))
    b.ball(GLASS, 0, -0.75, 1.65, 0.95, 0.95, 12)
    b.rod(m, (0, 1.2, 1.7), (0, 6.0, 2.2), 0.35, 8, 0.14)
    b.box(m, 0, 6.0, 2.1, 0.1, 0.8, 1.5, (1, 0.6))
    for i in range(2):
        b.box(DARK, 0, 0, 2.85, 10.0, 0.28, 0.05, q=RZ(0.4 + HALF * i))
    b.rod(DARK, (0, 0, 2.4), (0, 0, 2.95), 0.13)
    for e in (-1, 1):
        b.rod(DARK, (e * 0.9, -1.6, 0.1), (e * 0.9, 1.6, 0.1), 0.07)
        for y in (-0.8, 0.8):
            b.rod(DARK, (e * 0.9, y, 0.1), (e * 0.5, y, 0.9), 0.05)


# ── Where it all goes ────────────────────────────────────────────────────────

# What stirs by itself, which way and how far, metres (sways.py): only in a set that keeps a list of it (loose: the city's)
GOES = {"person": ("person", 0.26), "tree": ("plant", 0.45), "fir": ("plant", 0.35), "bush": ("plant", 0.14), "palm": ("plant", 0.55), "flags": ("cloth", 0.55), "washing": ("cloth", 0.25)}


class Town:
    """The finished city, and what's put in it. k: how big a metre is there."""

    def __init__(self, s, k=1.0, seed=5, extra=()):
        self.s, self.k, self.r, self.bag = s, k, random.Random(seed), Bag()
        one, self.names = bmesh.new(), []
        for name, bm in list(s.bm.items()) + [x for bms, _ in extra for x in bms.items()]:
            me = bpy.data.meshes.new("t")
            bm.to_mesh(me)
            me.polygons.foreach_set("material_index", np.full(len(me.polygons), len(self.names), np.int32))
            one.from_mesh(me)
            bpy.data.meshes.remove(me)
            self.names.append(name)
        one.faces.ensure_lookup_table()
        self.tree, self.what = BVHTree.FromBMesh(one), np.fromiter((f.material_index for f in one.faces), np.int32, len(one.faces))
        one.free()
        self.taken, self.kits, self.count, self.loose = {}, {}, 0, {}

    def under(self, x, y):
        """What's there from above: how high, what of (or nothing)."""
        p, n, i, _ = self.tree.ray_cast(Vector((x, y, 400.0)), Vector((0, 0, -1)))
        return (None, "", 0.0) if p is None else (p.z, self.names[self.what[i]], abs(n.z))

    def flat(self, x, y, r, on=None, z=None, tol=None, steep=0.9):
        """How high the ground is, if this much round there is level, and of the right kind."""
        h, m, up = self.under(x, y)
        if h is None or up < steep or on and not any(w in m for w in on) or z and not z[0] <= h <= z[1]:
            return None
        tol = tol or 0.16 * self.k
        for i in range(8):
            a = TAU * i / 8 + 0.3
            for q in ((1.0,) if r < 1.2 * self.k else (0.5, 1.0)):
                o = self.under(x + q * r * math.cos(a), y + q * r * math.sin(a))[0]
                if o is None or abs(o - h) > tol:
                    return None
        return h

    def free(self, x, y, r):
        c = 4.0 * self.k
        i, j = int(x // c), int(y // c)
        n = 1 + int((r + 9 * self.k) // c)
        return all((x - a) ** 2 + (y - b) ** 2 > (r + w) ** 2 for u in range(i - n, i + n + 1) for v in range(j - n, j + n + 1) for a, b, w in self.taken.get((u, v), ()))

    def take(self, x, y, r):
        c = 4.0 * self.k
        self.taken.setdefault((int(x // c), int(y // c)), []).append((x, y, r))

    def kit(self, make, n=6, **how):
        key = (make.__name__, n, tuple(sorted(how.items())))
        if key not in self.kits:
            self.kits[key] = []
            for i in range(n):
                b = Bag()
                make(b, random.Random(hash_(make.__name__) * 13 + i * 7919), **how)
                self.kits[key].append(b)
        return self.r.choice(self.kits[key])

    def stand(self, thing, x, y, z, turn, k=1.0, goes=None):
        q = T(x, y, z) @ RZ(turn) @ Matrix.Scale(self.k * k, 4)
        self.count += 1
        if goes is None or getattr(self.s, "loose", None) is None:
            self.bag.stamp(thing, q)
            return
        kind, much = goes
        a = np.array(q, np.float32)
        high = max(float(v[:, 2].max()) for parts in thing.got.values() for v, _, _ in parts)
        beat = math.modf(abs(x * 3.17 + y * 1.93 + z * 0.71))[0]
        for (m, smooth), parts in thing.got.items():
            for v, l, n in parts:
                up = np.clip(v[:, 2] / high, 0, 1)
                far = up ** 1.3 if kind != "cloth" else np.zeros_like(up) if not m.startswith("S|canvas") else np.clip(v[:, 0] / 2.2, 0, 1) if v[:, 2].min() > 3 else 1 - v[:, 2] / 2.0
                go = np.stack([far * much, np.full_like(up, sways.KINDS[kind]), np.full_like(up, beat)], -1)
                self.loose.setdefault((m, smooth), []).append((v @ a[:3, :3].T + a[:3, 3], l, n, go))

    def put(self, n, r, make, area, on=None, z=None, where=None, turn=None, k=1.0, tries=30, lamp=None, kits=6, tol=None, steep=0.9, **how):
        """n of them, each with this much room (in metres), wherever there is some in area: (x0, y0, x1, y1), or a circle (x, y, r), or a list of places.
        turn: which way they face, or fn(x, y). lamp: colour, how strong, how high. -> how many"""
        got, rr = 0, r * self.k * k
        for i in range(n * tries if not isinstance(area, list) else len(area)):
            if got >= n:
                break
            if isinstance(area, list):
                x, y = area[i][:2]
            elif len(area) == 3:
                a, d = self.r.uniform(0, TAU), area[2] * math.sqrt(self.r.random())
                x, y = area[0] + d * math.cos(a), area[1] + d * math.sin(a)
            else:
                x, y = self.r.uniform(area[0], area[2]), self.r.uniform(area[1], area[3])
            if where and not where(x, y) or not self.free(x, y, rr):
                continue
            h = self.flat(x, y, rr, on, z, tol, steep)
            if h is None:
                continue
            self.take(x, y, rr)
            t = area[i][2] if isinstance(area, list) and len(area[i]) > 2 and turn is None else turn(x, y) if callable(turn) else turn if turn is not None else self.r.uniform(0, TAU)
            one = self.r.choice(make) if isinstance(make, (list, tuple)) else make
            self.stand(self.kit(one, kits, **how), x, y, h, t, k, GOES.get(one.__name__))
            if lamp:
                self.s.lamp(x, y, h + lamp[2] * self.k, lamp[0], lamp[1] * self.k * self.k, 0.15 * self.k, 0)
            got += 1
        return got

    def crowd(self, n, area, sort="folk", on=None, z=None, where=None, k=1.15, kits=22, tol=None, steep=0.9):
        """People, by twos and threes as often as not."""
        got = 0
        for _ in range(n * 6):
            if got >= n:
                break
            if len(area) == 3:
                a, d = self.r.uniform(0, TAU), area[2] * math.sqrt(self.r.random())
                x, y = area[0] + d * math.cos(a), area[1] + d * math.sin(a)
            else:
                x, y = self.r.uniform(area[0], area[2]), self.r.uniform(area[1], area[3])
            if where and not where(x, y):
                continue
            t = self.r.uniform(0, TAU)
            for i in range(self.r.choice((1, 1, 2, 2, 3))):
                got += self.put(1, 0.34, person, [(x + 0.8 * i * self.k * math.cos(t), y + 0.8 * i * self.k * math.sin(t), t + self.r.uniform(-0.5, 0.5))], on, z, None, None, k, kits=kits, tol=tol, steep=steep, sort=sort)
        return got

    def path(self, m, pts, w, up=0.012, step=None):
        """A path over whatever's there: it lies on it."""
        line, step = [Vector((*pts[0], 0))], step or 1.2 * self.k
        for a, b in zip(pts, pts[1:]):
            a, b = Vector((*a, 0)), Vector((*b, 0))
            n = max(1, int((b - a).length / step))
            line += [a.lerp(b, i / n) for i in range(1, n + 1)]
        ground = self.under(*pts[0])[0] or 0.0
        for _ in range(4):
            line = [line[0]] + [(a + b * 2 + c) / 4 for a, b, c in zip(line, line[1:], line[2:])] + [line[-1]]
        rows, runs = [], []
        for i, p in enumerate(line):
            t = (line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]).normalized()
            row = []
            for e in (-1, -0.5, 0, 0.5, 1):
                q = p + Vector((-t.y, t.x, 0)) * e * w / 2 * (1 + 0.10 * math.sin(i * 1.7 + e))
                h = self.under(q.x, q.y)[0]
                row.append((q.x, q.y, (h if h is not None else 0.0) + up))
            low, high = min(v[2] for v in row), max(v[2] for v in row)
            if high - low > 0.5 * self.k or rows and abs(low - rows[-1][0][2]) > 0.8 * self.k:       # (something's standing on it: it goes on the other side)
                runs.append(rows)
                rows = []
                if high - low > 0.5 * self.k or low > ground + 1.6 * self.k:
                    continue
            elif low > ground + 1.6 * self.k and not rows:
                continue
            rows.append(row)
        for rows in runs + [rows]:
            if len(rows) > 1:
                self.bag.sheet(m, rows)

    def poster(self, q, w, h, lit=0.5, name=None):
        """One of the game's own pictures, as big as a house. q: its middle, facing -Y."""
        name = name or self.r.choice(sorted(sc.FACES))
        crop = sc.portrait(name, w / h, 3.4)
        sc.pic(self.s, q, w, h, name, lit, "card", crop)

    def done(self):
        self.bag.pour(self.s)
        for (m, smooth), parts in self.loose.items():
            me = mesh_of([p[:3] for p in parts], smooth)
            me.attributes.new("sway", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.concatenate([p[3] for p in parts]).astype(np.float32).ravel())
            self.s.loose.append((paint(m), me))
        self.loose = {}
        return self.count


def hash_(t):
    """The same number for a name every time (Python's own changes)."""
    n = 7
    for c in t:
        n = (n * 131 + ord(c)) % 1000003
    return n
