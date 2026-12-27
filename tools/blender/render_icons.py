# The game's small pictures of things: the Karat coin, Dust, Contraband, a pack, trophies, a lock ... Modelled with the arenas' tools, lit
# like a piece in a shop window, painted and inked like everything else (develop.py), cut out, with the comic's dark line round them.
# The game shows them with UI.icon(name, size) and wherever a line or a button begins with its
# sign (🪙, 🔒 ...: ui.gd SIGNS).
#   blender --background --factory-startup --python tools/blender/render_icons.py -- <folder> <pixels: 256> <full|look> [icon]...   (none: all)
# -> <icon>.png with a clear background (they go to assets/icons).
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
import render_arena as ra                   # noqa: E402
import render_rooms as rooms                # noqa: E402
from make_sets import Glow, RX, RY, RZ, S, Set, T, TAU, paint                       # noqa: E402
from set_dress import HALF, grid, slab, text                        # noqa: E402

ICONS, LOOKS = {}, {}
FACE = RX(HALF)                               # (what's turned lies flat; this stands it up to face us)


def icon(**look):
    """from_: where it's looked at from; front: a soft lamp straight on, for what has a hollow side to us (how strong)."""
    def keep(fn):
        ICONS[fn.__name__], LOOKS[fn.__name__] = fn, look
        return fn
    return keep


def rim(s, m, x, y, z, prof, steps=72, tilt=None):
    s.turned(m, x, y, z, prof, steps, tilt)


def prism(s, m, q, r, h, tip, sides=6, seed=0):
    """A crystal, growing along q's Z."""
    rr = random.Random(seed)
    at = [r * rr.uniform(0.82, 1.15) for _ in range(sides)]
    top = Vector((rr.uniform(-0.3, 0.3) * r, rr.uniform(-0.3, 0.3) * r, h + tip))
    b = bmesh.new()
    lo = [b.verts.new((at[i] * 0.72 * math.cos(TAU * i / sides), at[i] * 0.72 * math.sin(TAU * i / sides), 0)) for i in range(sides)]
    hi = [b.verts.new((at[i] * math.cos(TAU * i / sides), at[i] * math.sin(TAU * i / sides), h * rr.uniform(0.9, 1.1))) for i in range(sides)]
    e = b.verts.new(top)
    for i in range(sides):
        j = (i + 1) % sides
        b.faces.new((lo[i], lo[j], hi[j], hi[i]))
        b.faces.new((hi[i], hi[j], e))
    s.pour(b, m, q)


def solid(s, m, q, pts, deep, bevel=0.012):
    """A flat shape cut out of something this thick, its edges eased (pts: x, z going round; it faces -Y)."""
    b = bmesh.new()
    f = b.faces.new([b.verts.new((x, -deep / 2, z)) for x, z in pts])
    e = bmesh.ops.extrude_face_region(b, geom=[f])
    bmesh.ops.translate(b, vec=(0, deep, 0), verts=[v for v in e["geom"] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    if bevel:
        bmesh.ops.bevel(b, geom=[x for x in b.edges], offset=bevel, segments=2, affect="EDGES", profile=0.6)
    s.pour(b, m, q)


def coin(s, q, k=1.0, lit=2.6):
    """A Karat: a heavy gold rim, dark red enamel, its sign in neon (the main menu's own)."""
    q = q @ Matrix.Scale(k, 4)
    gold, dark = S("brass", "e8b850"), S("brass", "a87830")
    f = q @ FACE
    s.turned(gold, 0, 0, 0, [(0, -0.085), (0.46, -0.085), (0.50, -0.06), (0.50, 0.06), (0.47, 0.085), (0.445, 0.085), (0.43, 0.065), (0.405, 0.060), (0.40, 0.075), (0.375, 0.075), (0.36, 0.045), (0.355, 0.020)], 96, f)
    s.turned(S("plaster", "5a1014"), 0, 0, 0, [(0.357, 0.022), (0, 0.030)], 72, f)
    for i in range(60):                                                      # its milled edge
        a = TAU * i / 60
        slab(s, dark, f @ T(0.5 * math.cos(a), 0.5 * math.sin(a), 0) @ RZ(a), 0.012, 0.020, 0.10)
    for r, c, w in ((0.036, None, 0.0), (0.0175, "ff5a40", lit)):            # the K, a bar through its back: raised gold, neon laid in it
        m = Glow(c, w) if c else dark
        y = -0.066 if c else -0.030
        for pts in (((-0.105, 0.205), (-0.105, -0.205)), ((0.150, 0.205), (-0.085, 0.0), (0.150, -0.205)), ((-0.175, 0.0), (0.02, 0.0))):
            s.tube(m, [q @ Vector((x + 0.01, y, z)) for x, z in pts], r * k, 10)


@icon(from_=(0.5, -4.0, 0.35))
def karat(s):
    coin(s, RZ(-0.10))


@icon(from_=(0.7, -4.0, 1.9))
def karats(s):
    """What's won: a few of them."""
    r = random.Random(4)
    for x, y, n in ((-0.55, 0.30, 5), (0.50, 0.42, 7), (0.02, -0.02, 3)):
        for i in range(n):
            coin(s, T(x + r.uniform(-0.03, 0.03), y + r.uniform(-0.03, 0.03), 0.085 + 0.172 * i) @ RZ(r.uniform(-0.5, 0.5)) @ RX(-HALF), 1.0, 2.2)
    coin(s, T(0.62, -0.42, 0.47) @ RZ(0.35) @ RX(-0.30), 1.0)
    coin(s, T(-0.60, -0.55, 0.09) @ RZ(0.3) @ RX(-HALF), 1.0)


@icon(from_=(0.3, -4.0, 1.5), violet=True)
def dust(s):
    """What broken cards leave: violet crystals in a heap of powder."""
    r = random.Random(9)
    heap = [[Vector((ra_ * math.cos(TAU * i / 40), ra_ * math.sin(TAU * i / 40) * 0.8, 0.26 * (1 - (ra_ / 0.85) ** 1.5) + 0.02 * math.sin(i * 1.7 + ra_ * 9))) for i in range(40)] for ra_ in (0.85, 0.75, 0.6, 0.45, 0.3, 0.15, 0.02)]
    grid(s, S("sand", "8a50d8"), heap, False, True)
    for i, (x, y, a, b, k) in enumerate(((0.0, 0.02, 0.05, -0.05, 1.0), (-0.24, 0.0, -0.42, -0.12, 0.72), (0.25, 0.0, 0.40, -0.10, 0.80), (0.10, -0.20, 0.22, -0.45, 0.50), (-0.13, -0.22, -0.20, -0.42, 0.46), (0.42, -0.12, 0.75, -0.3, 0.40), (-0.42, -0.10, -0.80, -0.25, 0.42))):
        q = T(x, y, 0.05) @ RY(a) @ RX(-b)
        prism(s, S("ice", "c878ff"), q, 0.155 * k, 0.74 * k, 0.26 * k, 6, i)
        prism(s, Glow("c060ff", 1.8), q, 0.075 * k, 0.60 * k, 0.16 * k, 6, i)
    for i in range(26):
        a, d = r.uniform(0, TAU), r.uniform(0.35, 0.95)
        prism(s, S("ice", "d088ff") if i % 3 else Glow("d8a0ff", 2.4), T(d * math.cos(a), d * math.sin(a) * 0.8 - 0.05, max(0.01, 0.24 * (1 - (d / 0.85) ** 1.5))) @ RY(r.uniform(-1.2, 1.2)) @ RX(r.uniform(-1, 1)), r.uniform(0.018, 0.04), 0.05, 0.03, 5, i)


@icon(from_=(1.5, -4.0, 2.2), violet=True)
def contraband(s):
    rooms.case(s, 0, 0, 0, 0.0, "3c3a4c", "a03cff", 1.0, 1.9, 6)


@icon(from_=(0.75, -4.0, 0.7))
def pack(s):
    """A booster, sealed: foil, crimped top and bottom, the Alleyway's mark on it."""
    q = RZ(0.0) @ RY(0.09)
    w, h, n, m_ = 0.62, 1.10, 26, 40
    for side in (-1, 1):
        rows = []
        for j in range(m_ + 1):
            v = j / m_
            row = []
            for i in range(n + 1):
                u = i / n * 2 - 1
                puff = 0.105 * (1 - abs(u) ** 3) * math.sin(math.pi * min(1, max(0, (v - 0.07) / 0.86))) ** 0.45 if 0.07 < v < 0.93 else 0.0
                wave = 0.006 * math.sin(u * 7 + v * 5) + 0.010 * math.sin(v * 9 + u * 3) * abs(u) ** 2
                crimp = 0.007 * math.sin(v * m_ * 1.57 * 2) if v <= 0.07 or v >= 0.93 else 0
                row.append(q @ Vector((u * w / 2 * (1 - 0.018 * math.sin(math.pi * v)), side * (puff + 0.004 + (wave if puff else 0)) + crimp, (v - 0.5) * h)))
            rows.append(row if side < 0 else row[::-1])
        grid(s, paint("S|plates|7a34d8"), rows)
    f = q @ T(0, -0.112, 0)
    for z, t in ((0.330, 0.012), (-0.330, 0.012)):
        slab(s, S("brass", "e8b850"), q @ T(0, -0.093, z), 0.54, 0.02, t)
    for r, m, y in ((0.030, S("brass", "e8b850"), 0.0), (0.014, Glow("ff5aa0", 2.4), -0.026)):      # the mark: an A, in gold, neon laid in it
        for pts in (((-0.155, -0.19), (0.015, 0.20)), ((0.015, 0.20), (0.155, -0.19)), ((-0.21, -0.05), (0.16, -0.05))):
            s.tube(m, [f @ Vector((x, y, z)) for x, z in pts], r, 10)
    for i in range(16):                                                      # its teeth, top and bottom
        for z in (-0.553, 0.553):
            slab(s, S("plates", "7a34d8"), q @ T(-0.29 + 0.0387 * i, 0, z) @ RY(HALF / 2), 0.026, 0.008, 0.026)


def cup(name, metal, gem, kind="brass"):
    @icon(from_=(0.8, -4.0, 0.9), front=170)
    def made(s):
        m = S(kind, metal)
        rooms.cup(s, 0, 0, 0, 1.0, m)
        solid(s, m, T(0, -0.262, 0.84), [((0.115 if i % 2 == 0 else 0.050) * math.sin(TAU * i / 10), (0.115 if i % 2 == 0 else 0.050) * math.cos(TAU * i / 10)) for i in range(10)], 0.05, 0.010)
        slab(s, m, T(0, -0.214, 0.08), 0.26, 0.01, 0.09)
        text(s, S("plaster", "2a1c10"), gem, T(0, -0.221, 0.08), 0.10, 0.004)
    ICONS["cup_" + name], LOOKS["cup_" + name] = ICONS.pop("made"), LOOKS.pop("made")


cup("gold", "f0bc48", "1")
cup("silver", "dce4f4", "2", "plates")                                   # (brass wears yellow)
cup("bronze", "a05c40", "3")


@icon(from_=(0.7, -4.0, 0.7))
def lock(s):
    body, steel = S("brass", "d8a848"), S("plates", "b8c0cc")
    q = T(0, 0, 0.36)
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1.0, matrix=Matrix.Diagonal((0.80, 0.30, 0.66, 1)))
    bmesh.ops.bevel(b, geom=b.edges[:], offset=0.06, segments=3, affect="EDGES", profile=0.6)
    s.pour(b, body, q)
    for z in (-0.24, 0.24):
        slab(s, S("brass", "a87830"), q, 0.82, 0.32, 0.035, (0, 0, z))
    s.tube(steel, [(-0.25, 0, 0.66), (-0.25, 0, 0.92)] + [(-0.25 * math.cos(math.pi * i / 12), 0, 0.92 + 0.25 * math.sin(math.pi * i / 12)) for i in range(1, 12)] + [(0.25, 0, 0.92), (0.25, 0, 0.66)], 0.062, 16)
    rim(s, S("plates", "8a8c94"), 0, -0.150, 0.38, [(0.115, 0.0), (0.115, 0.02), (0.09, 0.028), (0, 0.028)], 32, FACE)
    rim(s, S("canvas", "08060a"), 0, -0.180, 0.41, [(0.042, 0.0), (0.0, 0.002)], 24, FACE)
    slab(s, S("canvas", "08060a"), T(0, -0.1805, 0.345), 0.036, 0.004, 0.13)


@icon(from_=(0.5, -4.0, 1.5))
def crown(s):
    gold = S("brass", "f0bc48")
    n, rows = 80, []
    for j in range(9):
        v, row = j / 8, []
        for i in range(n):
            a = TAU * i / n
            tooth = abs((i / n * 8) % 1 - 0.5) * 2                           # eight points
            top = 0.30 + 0.34 * tooth ** 1.3
            z = top * v
            r = 0.46 + 0.13 * z / 0.64
            row.append(Vector((r * math.cos(a + HALF), r * math.sin(a + HALF), z)))
        rows.append(row)
    grid(s, gold, rows, True, True)
    grid(s, S("brass", "a87830"), [[Vector((v.x * 0.955, v.y * 0.955, v.z)) for v in reversed(row)] for row in rows], True, True)
    for z, r in ((0.0, 0.475), (0.14, 0.505)):
        s.ring(gold, 0, 0, z, r, 0.030, RX(HALF), 72)
    for i in range(8):
        a = TAU * (i + 0.0) / 8 + HALF
        s.turned(gold, 0.60 * math.cos(a), 0.60 * math.sin(a), 0.66, [(0, -0.055), (0.039, -0.039), (0.055, 0), (0.039, 0.039), (0, 0.055)], 18)
        q = T(0.500 * math.cos(a), 0.500 * math.sin(a), 0.07) @ RZ(a + HALF)
        s.turned(Glow("ff2a5a", 1.0) if i % 2 == 0 else Glow("28b0ff", 1.0), 0, 0, 0, [(0.045, 0.0), (0.030, 0.026), (0, 0.030)], 8, q @ FACE)
    s.turned(S("canvas", "6a1430"), 0, 0, 0.02, [(0.44, 0.0), (0.46, 0.16), (0.34, 0.34), (0, 0.40)], 40)


@icon(from_=(0.3, -4.0, 0.3))
def clash(s):
    """A nailed bat and a crowbar, crossed."""
    q = RY(0.72)
    s.turned(S("planks", "c08a58"), 0, 0, 0, [(0, -0.80), (0.062, -0.79), (0.062, -0.755), (0.036, -0.73), (0.034, -0.30), (0.075, 0.12), (0.100, 0.45), (0.098, 0.68), (0.07, 0.76), (0, 0.775)], 28, q @ T(0, -0.08, 0))
    for i in range(9):
        s.ring(S("canvas", "b02028"), *(q @ Vector((0, -0.08, -0.70 + 0.045 * i))), 0.036, 0.013, q @ RX(HALF) , 18)
    for i in range(11):
        a, z = i * 2.4, 0.24 + 0.045 * i
        p, o = q @ Vector((0, -0.08, z)), (q.to_3x3() @ Vector((math.cos(a), math.sin(a), 0.1))).normalized()
        s.tube(S("plates", "c8ccd4"), [p + o * 0.05, p + o * 0.20], [0.013, 0.004], 7)
        s.tube(S("plates", "c8ccd4"), [p + o * 0.092, p + o * 0.100], [0.026, 0.024], 8)
    q = RY(-0.72)
    bar = [(0.0, 0.80), (0.0, -0.45), (0.0, -0.62), (0.05, -0.74), (0.15, -0.76), (0.23, -0.68)]
    s.tube(S("plates", "c03038"), [q @ Vector((x, 0.09, -z)) for x, z in bar], [0.040, 0.040, 0.040, 0.038, 0.036, 0.026], 8, 40)
    s.tube(S("plates", "d0d4dc"), [q @ Vector((0, 0.09, -0.78)), q @ Vector((0, 0.09, -0.92))], [0.040, 0.016], 8)


@icon(from_=(0.5, -4.0, 0.4))
def person(s):
    """Somebody, in neon on a round board."""
    s.turned(S("plates", "3a3c50"), 0, 0, 0, [(0, -0.05), (0.56, -0.05), (0.60, -0.02), (0.60, 0.02), (0.56, 0.05), (0, 0.05)], 72, FACE)
    s.neon("28d0ff", [Vector((0.50 * math.cos(TAU * i / 60), -0.08, 0.50 * math.sin(TAU * i / 60))) for i in range(60)], 0.028, 2.6, 0, False, True)
    s.turned(Glow("ff5aa0", 1.7), 0, 0, 0, [(0, -0.12), (0.085, -0.085), (0.125, 0), (0.09, 0.085), (0, 0.13)], 28, T(0, -0.07, 0.135) @ Matrix.Diagonal((1, 0.5, 1.15, 1)))
    solid(s, Glow("ff5aa0", 1.7), T(0, -0.075, -0.05), [(-0.27, -0.24)] + [(0.27 * math.cos(a), -0.12 + 0.17 * math.sin(a)) for a in [math.pi * (1 - i / 16) for i in range(17)]] + [(0.27, -0.24)], 0.06, 0.0)


@icon(from_=(0.6, -4.0, 1.4))
def crew(s):
    """Brass knuckles."""
    m = S("brass", "f0bc48")
    q = RZ(-0.1) @ RY(0.10)
    for i in range(4):
        x, z = -0.375 + 0.25 * i, 0.10 + (0.045 if i in (1, 2) else 0.0)
        s.turned(m, 0, 0, 0, [(0.088, -0.07), (0.135, -0.07), (0.152, -0.045), (0.152, 0.045), (0.135, 0.07), (0.088, 0.07), (0.078, 0.04), (0.078, -0.04), (0.088, -0.07)], 40, q @ T(x, 0, z) @ FACE)
        s.turned(m, 0, 0, 0, [(0.075, 0.0), (0.060, 0.06), (0, 0.085)], 18, q @ T(x, 0, z + 0.125))
    for sx in (-1, 1):
        s.tube(m, [q @ Vector(p) for p in ((sx * 0.40, 0, 0.0), (sx * 0.36, 0, -0.16), (sx * 0.24, 0, -0.30))], 0.058, 14, 16)
    s.tube(m, [q @ Vector(p) for p in ((-0.36, 0, -0.26), (-0.2, 0, -0.335), (0.0, 0, -0.36), (0.2, 0, -0.335), (0.36, 0, -0.26))], 0.085, 16, 24)
    slab(s, S("canvas", "6a1420"), q, 0.36, 0.178, 0.05, (0, 0, -0.355))


@icon(from_=(0.6, -4.0, 0.7))
def chat(s):
    """A speech balloon in neon on its board."""
    def balloon(k):
        pts = [(0.58 * k * abs(math.cos(a)) ** 0.62 * (1 if math.cos(a) > 0 else -1), 0.40 * k * abs(math.sin(a)) ** 0.62 * (1 if math.sin(a) > 0 else -1)) for a in [TAU * i / 48 for i in range(48)]]
        i = 31                                                               # (its tail, low on the left)
        return pts[:i] + [(-0.40 * k, -0.66 * k)] + pts[i + 3:]
    solid(s, S("plates", "3a3c50"), T(0, 0.04, 0.62), balloon(1.0), 0.10, 0.0)
    s.neon("28d0ff", [Vector((x, -0.06, z + 0.62)) for x, z in balloon(0.86)], 0.030, 2.6, 0, False, True)
    for i in range(3):
        s.turned(Glow("ff4a90", 2.6), 0, 0, 0, [(0, -0.075), (0.053, -0.053), (0.075, 0), (0.053, 0.053), (0, 0.075)], 20, T(-0.22 + 0.22 * i, -0.07, 0.62))


@icon(from_=(0.5, -4.0, 0.3))
def star(s):
    b = bmesh.new()
    pts = [Vector(((0.56 if i % 2 == 0 else 0.245) * math.sin(TAU * i / 10), 0, (0.56 if i % 2 == 0 else 0.245) * math.cos(TAU * i / 10))) for i in range(10)]
    ring = [b.verts.new(p) for p in pts]
    for y in (-0.17, 0.17):
        c = b.verts.new((0, y, 0))
        for i in range(10):
            b.faces.new((ring[i], ring[(i + 1) % 10], c) if y < 0 else (ring[(i + 1) % 10], ring[i], c))
    s.pour(b, S("brass", "f0bc48"), RZ(0.12))


def sheet(s, m, q, w, h, curl=0.05, folds=0, seed=0.0, back=None):
    """Paper facing -Y, its corners lifting (folds: creases down it, as a map has)."""
    n, k = 40, 24
    lie = lambda u, v: -curl * (abs(u) ** 3 * abs(v) ** 2) - 0.008 * math.sin(u * 3 + v * 2 + seed) - (0.035 * (abs((u * 0.5 + 0.5) * folds % 1 - 0.5) * 2) if folds else 0)      # noqa: E731
    at = lambda i, j: (i / n * 2 - 1, j / k * 2 - 1)                         # noqa: E731
    rows = [[q @ Vector((u * w / 2, lie(u, v), v * h / 2)) for u, v in (at(i, j) for i in range(n + 1))] for j in range(k + 1)]
    grid(s, m, rows, folds == 0)
    grid(s, back or m, [[p + q.to_3x3() @ Vector((0, 0.012, 0)) for p in reversed(r)] for r in rows], folds == 0)
    return lambda x, z, off=0.0: q @ Vector((x, lie(x / w * 2, z / h * 2) - 0.004 - off, z))


@icon(from_=(0.6, -4.0, 0.9))
def turf(s):
    """The city, folded, pins in it."""
    q = RY(-0.10)
    on = sheet(s, S("plaster", "d8c49c"), q, 1.30, 0.92, 0.0, 4)
    ink, red = S("plaster", "8a7452"), S("canvas", "c02030")
    for i in range(12):
        x = -0.60 + 0.109 * i
        s.tube(ink, [on(x + 0.02 * math.sin(i * 2.1 + t * 0.7), -0.43 + 0.0956 * t) for t in range(10)], 0.0032 if i % 3 else 0.0070, 5)
    for i in range(8):
        s.tube(ink, [on(-0.62 + 0.0624 * t, -0.38 + 0.109 * i + 0.012 * math.sin(i + t * 0.5)) for t in range(20)] + [on(0.625, -0.38 + 0.109 * i)], 0.0032 if i % 3 else 0.0070, 5)
    s.tube(S("plaster", "3a78a8"), [on(-0.64 + 0.064 * t, -0.18 + 0.20 * math.sin(t * 0.42 + 0.5), 0.004) for t in range(21)], 0.020, 8, 90)
    pins = [(-0.38, 0.16), (0.10, -0.16), (0.42, 0.20)]
    s.tube(red, [on(x, z, 0.02) for x, z in pins], 0.011, 6)
    for (x, z), c in zip(pins, ("ff3a50", "ffc030", "28d0ff")):
        p = on(x, z)
        s.tube(S("plates", "c0c4cc"), [p, p + Vector((0.02, -0.14, 0.09))], 0.010, 7)
        s.turned(Glow(c, 1.3), *(p + Vector((0.022, -0.155, 0.10))), [(0, -0.062), (0.044, -0.044), (0.062, 0), (0.044, 0.044), (0, 0.062)], 18)


@icon(from_=(1.0, -4.0, 1.0))
def story(s):
    """A comic, its page turning."""
    q = RZ(0.12) @ RY(0.10)
    w, h = 0.80, 1.12
    for i in range(6):
        slab(s, S("plaster", "d8d0bc" if i % 2 else "b8ae98"), q, w - 0.02, 0.010, h - 0.02, (0.01, 0.045 - 0.011 * i, 0))
    slab(s, S("plaster", "2a1c4a"), q, w, 0.012, h, (0, 0.058, 0))
    slab(s, S("plaster", "4a24a0"), q, w, 0.014, h, (0, -0.030, 0))
    f = lambda y: q @ T(0, -0.040 - y, 0)                                    # noqa: E731
    slab(s, S("plaster", "ffc030"), f(0), w - 0.08, 0.006, 0.20, (0, 0, 0.42))
    text(s, S("plaster", "20102c"), "BRAWL!", f(0.004) @ T(0, 0, 0.42), 0.20, 0.008, 0.66, 0.0, "BarlowCondensed-ExtraBoldItalic.ttf")
    n = 13                                                                   # a burst, a fist through it
    solid(s, S("plaster", "ff3a70"), f(0.004) @ T(0, 0, -0.13), [((0.37 if i % 2 == 0 else 0.23) * math.sin(TAU * i / 2 / n), (0.42 if i % 2 == 0 else 0.27) * math.cos(TAU * i / 2 / n)) for i in range(2 * n)], 0.010, 0.0)
    solid(s, S("plaster", "ffd84a"), f(0.012) @ T(0, 0, -0.13), [((0.27 if i % 2 == 0 else 0.17) * math.sin(TAU * (i + 0.5) / 2 / n), (0.31 if i % 2 == 0 else 0.20) * math.cos(TAU * (i + 0.5) / 2 / n)) for i in range(2 * n)], 0.010, 0.0)
    text(s, S("plaster", "20102c"), "POW", f(0.020) @ T(0, 0, -0.13) @ RY(-0.16), 0.26, 0.012, 0.36, 0.0, "BarlowCondensed-ExtraBoldItalic.ttf")


@icon(from_=(0.6, -4.0, 0.8))
def contract(s):
    """Signed, sealed, a knife through it."""
    q = RY(0.08)
    on = sheet(s, S("plaster", "dccca4"), q, 0.84, 1.12, 0.10)
    ink = S("plaster", "5a4630")
    r = random.Random(3)
    slab(s, ink, q @ T(0, -0.012, 0.40), 0.52, 0.006, 0.055)
    for i in range(7):
        s.tube(ink, [on(-0.32 + 0.064 * t, 0.26 - 0.085 * i) for t in range(11 if i < 6 else 6)], 0.008, 5)
    s.tube(S("plaster", "2a2a5a"), [on(-0.28 + 0.03 * t, -0.42 + 0.045 * math.sin(t * 1.9) * (1 - t / 14)) for t in range(12)], 0.009, 6, 60)
    p = on(0.24, -0.38)
    s.turned(S("tiles", "a81828"), 0, 0, 0, [(0, 0.030), (0.09, 0.028), (0.105, 0.040), (0.135, 0.030), (0.15, 0.0)], 22, T(*p) @ FACE)
    s.turned(S("tiles", "a81828"), 0, 0, 0, [(0.0, 0.05), (0.05, 0.034)], 5, T(*p) @ FACE)
    k = T(0.13, -0.02, 0.44) @ RZ(0.25) @ RX(-0.75)                            # (the knife stands out of it toward us)
    b = [(-0.055, 0.0), (0.0, -0.20), (0.055, 0.0), (0.055, 0.34), (-0.055, 0.34)]
    solid(s, S("plates", "d0d6e0"), k @ T(0, 0, 0.05), b, 0.022, 0.006)
    slab(s, S("brass", "d8a848"), k, 0.24, 0.07, 0.05, (0, 0, 0.41))
    s.turned(S("planks", "5a2c1c"), 0, 0, 0, [(0, 0.0), (0.045, 0.0), (0.055, 0.10), (0.045, 0.22), (0.058, 0.30), (0, 0.33)], 18, k @ T(0, 0, 0.43))


@icon(from_=(0.6, -4.0, 0.7))
def shield(s):
    def out(k):
        top = [(-0.46, 0.44), (-0.24, 0.50), (0.0, 0.58), (0.24, 0.50), (0.46, 0.44)]
        side = [(0.47, 0.10), (0.40, -0.18), (0.24, -0.42), (0.0, -0.60), (-0.24, -0.42), (-0.40, -0.18), (-0.47, 0.10)]
        return [(x * k, z * k) for x, z in top + side]
    solid(s, S("plates", "c0c8d4"), T(0, 0, 0), out(1.0), 0.14, 0.03)
    solid(s, S("plates", "2458c0"), T(0, -0.050, 0), out(0.84), 0.10, 0.02)
    for z in (0.16, -0.06, -0.28):
        s.neon("58d8ff", [Vector((x, -0.125, z + dz)) for x, dz in ((-0.22 + 0.04 * (z < -0.2), 0.10), (0.0, -0.05), (0.22 - 0.04 * (z < -0.2), 0.10))], 0.024, 2.4, 0, False)
    for x, z in ((-0.40, 0.39), (0.40, 0.39), (0.0, -0.52), (-0.385, -0.13), (0.385, -0.13)):
        s.turned(S("brass", "e8b850"), 0, 0, 0, [(0.040, 0), (0.030, 0.022), (0, 0.030)], 14, T(x, -0.07, z) @ FACE)


@icon(from_=(0.8, -4.0, 0.6))
def bolt(s):
    pts = [(0.12, 0.62), (-0.34, -0.06), (-0.06, -0.06), (-0.16, -0.62), (0.34, 0.14), (0.05, 0.14), (0.26, 0.62)]
    solid(s, S("brass", "f0bc48"), T(0, 0.03, 0), pts, 0.20, 0.025)
    solid(s, Glow("ffd040", 1.5), T(0, -0.085, 0), [(x * 0.78 + 0.0, z * 0.84) for x, z in pts], 0.03, 0.0)


@icon(from_=(0.7, -4.0, 0.7))
def puzzle(s):
    """A jigsaw piece, a knob on two of its sides and a hole in two, a target in neon on it (the Daily Puzzle)."""
    half, neck, ball, far = 0.42, 0.078, 0.128, 0.140

    def side(way):
        """From (-half, 0) to (half, 0), y out of the piece: a round knob on its neck (way 1), or the hole one goes into (-1)."""
        a0 = math.asin(neck / ball)
        pts = [(-half, 0.0), (-neck, 0.0)]
        for i in range(21):
            a = -HALF - a0 - (TAU - 2 * a0) * i / 20
            pts.append((ball * math.cos(a), far + ball * math.sin(a)))
        return [(x, y * way) for x, y in pts + [(neck, 0.0)]]

    pts = []
    for turn, way in ((0, 1), (1, 1), (2, -1), (3, -1)):                     # (its top, right, bottom and left: going round clockwise)
        a = -turn * HALF
        pts += [(x * math.cos(a) - (y + half) * math.sin(a), x * math.sin(a) + (y + half) * math.cos(a)) for x, y in side(way)]
    solid(s, S("plates", "b48cff"), T(0, 0, 0), pts, 0.24, 0.011)
    s.neon("38e8ff", [Vector((0.165 * math.cos(TAU * i / 40), -0.135, 0.165 * math.sin(TAU * i / 40))) for i in range(40)], 0.024, 2.6, 0, False, True)
    s.turned(Glow("ff4a90", 2.8), 0, 0, 0, [(0, -0.062), (0.044, -0.044), (0.062, 0), (0.044, 0.044), (0, 0.062)], 28, T(0, -0.135, 0))


@icon(from_=(0.9, -4.0, 0.7))
def ghost(s):
    """A brawler's ghost: a sheet with its hem in the wind, a red bandana tied over its mouth (another player's deck, played by the CPU)."""
    q = T(0, 0, 0.02) @ RY(0.10)
    rows, around = 44, 96

    def on(i, j, out=0.0):
        t, a = i / rows, TAU * j / around
        r = 0.345 * math.sin(min(1.0, t / 0.34) * HALF) ** 0.62 + 0.13 * max(0.0, t - 0.34) ** 1.3
        wave = max(0.0, t - 0.42) ** 1.5
        r += wave * (0.17 * math.cos(6 * a + 2.2 * t) + 0.05 * math.cos(11 * a + 1.0)) + out
        z = 0.60 - 1.08 * t - 0.10 * wave * math.cos(6 * a + 0.9)
        return Vector((r * math.cos(a) * 1.04 + 0.16 * wave * math.sin(3 * t), r * math.sin(a) * 0.92, z))
    b = bmesh.new()
    top = b.verts.new((0, 0, 0.602))
    ring = [[b.verts.new(on(i, j)) for j in range(around)] for i in range(1, rows + 1)]
    for j in range(around):
        k = (j + 1) % around
        b.faces.new((top, ring[0][k], ring[0][j]))
        for u, v in zip(ring, ring[1:]):
            b.faces.new((u[j], u[k], v[k], v[j]))
    s.pour(b, S("plaster", "bdf5ee"), q)
    front = -0.335
    for x, h in ((-0.125, 0.100), (0.135, 0.112)):                             # (its eyes: two dark hollows, a cold light far in)
        s.turned(S("tiles", "06141c"), 0, 0, 0, [(0.078, 0), (0.066, 0.018), (0, 0.026)], 30, q @ T(x, front + 0.035, 0.265) @ RZ(0.42 * x) @ Matrix.Diagonal((1, 1, h / 0.078, 1)) @ FACE)
        s.turned(Glow("58ffe8", 3.2), 0, 0, 0, [(0.024, 0), (0.018, 0.012), (0, 0.016)], 18, q @ T(x + 0.012, front + 0.006, 0.250) @ FACE)
    red, r = S("plaster", "d01c30"), []                                        # (the bandana: a band round it, its corner hanging, the knot's two ends behind)
    c = bmesh.new()
    for i in range(7):
        z = 0.150 - 0.030 * i
        t = (0.60 - z) / 1.08
        r.append([c.verts.new(on(t * rows, j, 0.020 + 0.010 * math.sin(i * 1.9 + j * 0.5)) + Vector((0, 0, -0.045 * max(0.0, math.cos(TAU * j / around + HALF)) ** 2 * i / 2))) for j in range(around)])
    for u, v in zip(r, r[1:]):
        for j in range(around):
            k = (j + 1) % around
            c.faces.new((u[j], u[k], v[k], v[j]))
    s.pour(c, red, q)
    for dx, dz in ((0.16, 0.10), (0.20, -0.06)):
        solid(s, red, q @ T(0.36, -0.02, 0.075) @ RZ(-0.35), [(0.0, 0.03), (0.03 + dx, dz + 0.06), (0.05 + dx, dz - 0.05), (0.0, -0.03)], 0.030, 0.008)
    s.turned(red, 0, 0, 0, [(0, -0.05), (0.045, -0.03), (0.055, 0.0), (0.045, 0.03), (0, 0.05)], 16, q @ T(0.375, -0.02, 0.080))
    for x, z in ((-0.17, 0.045), (0.02, 0.005), (0.20, 0.055), (-0.07, 0.085), (0.12, 0.095)):
        s.turned(S("plaster", "f4e8d8"), 0, 0, 0, [(0.017, 0), (0.012, 0.007), (0, 0.009)], 12, q @ T(x, front - 0.030 + 0.30 * x * x, z) @ FACE)


# ── What an event gives each day: a present in winter, a pumpkin at Halloween, shut and opened ──

def bow(s, m, q, k=1.0):
    """A ribbon's bow: two loops, two tails, the knot."""
    for side in (-1, 1):
        rows = []
        for i in range(29):
            t = i / 28 * TAU
            x, z = side * (0.03 + 0.150 * (1 - math.cos(t))), 0.115 * math.sin(t) + 0.055 * (1 - math.cos(t))
            w = 0.055 + 0.030 * (1 - math.cos(t)) / 2
            rows.append([q @ Vector((x * k, (y * w) * k, z * k)) for y in (-1, -0.5, 0, 0.5, 1)])
        grid(s, m, rows)
        grid(s, m, [[v + (q.to_3x3() @ Vector((0, 0, 0.012 * k))) for v in r[::-1]] for r in rows])
        solid(s, m, q @ T(side * 0.10 * k, -0.05 * k, -0.005) @ RZ(side * -0.5) @ RX(-0.25), [(-0.045 * k, 0.03 * k), (0.045 * k, 0.03 * k), (side * 0.13 * k + 0.055 * k, -0.20 * k), (side * 0.13 * k, -0.150 * k), (side * 0.13 * k - 0.055 * k, -0.20 * k)], 0.014, 0.003)
    b = bmesh.new()
    bmesh.ops.create_uvsphere(b, u_segments=24, v_segments=14, radius=1.0, matrix=Matrix.Diagonal((0.058 * k, 0.070 * k, 0.050 * k, 1)))
    s.pour(b, m, q @ T(0, 0, 0.045 * k), smooth=True)


def chest(s, q, w, h, m, ribbon, lid=False):
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1.0, matrix=Matrix.Translation((0, 0, h / 2)) @ Matrix.Diagonal((w, w, h, 1)))
    bmesh.ops.bevel(b, geom=b.edges[:], offset=0.014, segments=2, affect="EDGES", profile=0.6)
    s.pour(b, m, q)
    for turn in (0, HALF):                                                     # the ribbon, round both ways
        slab(s, ribbon, q @ RZ(turn) @ T(0, 0, h / 2), 0.125, w + 0.016, h + 0.004 + (0.012 if lid else 0))


def present(s, opened):
    paper_, dark_ = S("canvas", "d02430"), S("canvas", "981622")
    gold_ = S("brass", "f0c050")
    q = RZ(0.42)
    chest(s, q, 0.80, 0.56, paper_, gold_)
    for i in range(4):                                                        # its pattern: small gold stars, a few on each side
        for turn in (0, -HALF):
            x, z = (-0.28, -0.24, 0.24, 0.28)[i], (0.13, 0.40, 0.17, 0.43)[i]
            solid(s, gold_, q @ RZ(turn) @ T(x, -0.403, z) @ RY(0.3 * i), [((0.046 if j % 2 == 0 else 0.020) * math.sin(TAU * j / 10), (0.046 if j % 2 == 0 else 0.020) * math.cos(TAU * j / 10)) for j in range(10)], 0.010, 0.002)
    if not opened:
        chest(s, q @ T(0, 0, 0.545), 0.88, 0.17, dark_, gold_, True)
        bow(s, gold_, q @ T(0, 0, 0.735) @ RZ(-0.42), 1.25)
        return
    slab(s, Glow("ffd870", 3.4), q @ T(0, 0, 0.566), 0.72, 0.72, 0.02)         # what's in it shines
    lid = T(0.34, 0.12, 0.92) @ RY(0.62) @ RZ(0.42)
    chest(s, lid, 0.88, 0.17, dark_, gold_, True)
    bow(s, gold_, lid @ T(0, 0, 0.19) @ RZ(-0.42), 1.25)
    for x, y, z, r, k in ((-0.24, -0.10, 0.86, 0.3, 0.30), (0.02, -0.22, 0.98, -0.4, 0.26), (-0.10, 0.05, 1.20, 0.2, 0.22)):
        coin(s, T(x, y, z) @ RY(r) @ RZ(r), k)


@icon(from_=(0.35, -4.0, 1.9))
def gift(s):
    present(s, False)


@icon(from_=(0.35, -4.0, 1.7))
def gift_open(s):
    present(s, True)


def lantern(s, opened):
    """A jack-o'-lantern: dark till it's opened, then its candle's lit and what was in it comes out of the top."""
    skin, inside = S("plaster", "e8701c"), Glow("ffb040", 3.6) if opened else S("canvas", "1c0c06")
    cols, rows = 420, 220

    def cut_out(pts, x, z):
        odd, d = False, 9.0
        for (ax, az), (bx, bz) in zip(pts, pts[1:] + pts[:1]):
            ex, ez = bx - ax, bz - az
            t = min(1, max(0, ((x - ax) * ex + (z - az) * ez) / (ex * ex + ez * ez)))
            d = min(d, math.hypot(x - ax - t * ex, z - az - t * ez))
            if (az > z) != (bz > z) and x < ex * (z - az) / ez + ax:
                odd = not odd
        return -d if odd else d
    eye = [(0.08, 0.06), (0.34, 0.22), (0.31, 0.03), (0.20, 0.0)]
    grin = [(-0.40, -0.02), (-0.27, -0.10), (-0.22, -0.05), (-0.13, -0.13), (-0.02, -0.08), (0.05, -0.15), (0.13, -0.08), (0.22, -0.12), (0.28, -0.04), (0.40, -0.02),
            (0.30, -0.22), (0.18, -0.29), (0.15, -0.22), (0.04, -0.23), (0.02, -0.31), (-0.10, -0.30), (-0.12, -0.22), (-0.20, -0.28), (-0.32, -0.20)]
    holes = [eye, [(-x, z) for x, z in reversed(eye)], grin]
    top = 0.36 if opened else 0.0
    at, deep = {}, {}
    for i in range(rows + 1):
        a = top + (math.pi - top) * i / rows
        for j in range(cols):
            u = TAU * j / cols
            r = 0.58 * (0.80 + 0.20 * abs(math.cos(u * 4.5 + 0.35)) ** 0.75) * math.sin(a) ** 0.86 if a > 0 else 0.0
            dip = 0.26 * math.exp(-(a / 0.34) ** 2) + 0.16 * math.exp(-((math.pi - a) / 0.32) ** 2)
            x, y, z = r * math.cos(u), r * math.sin(u), 0.47 * math.cos(a) * (1 - dip)
            k = 0.0
            if y < -0.05 and z < 0.30:
                k = min(1.0, max(0.0, -min(cut_out(h, x, z) for h in holes) / 0.012))
            at[i, j], deep[i, j] = Vector((x * (1 - 0.17 * k), y * (1 - 0.17 * k), z)), k
    sk, lit = bmesh.new(), bmesh.new()
    seen = ({}, {})
    for i in range(rows):
        for j in range(cols):
            f = (i, j), (i + 1, j), (i + 1, (j + 1) % cols), (i, (j + 1) % cols)
            n = 1 if min(deep[q] for q in f) > 0.9 else 0
            b, own = (sk, lit)[n], seen[n]
            vs = []
            for q in f:
                if q not in own:
                    own[q] = b.verts.new(at[q])
                vs.append(own[q])
            if len({tuple(round(c, 6) for c in v.co) for v in vs}) > 2:
                b.faces.new(vs)
    s.pour(sk, skin, T(0, 0, 0.5), smooth=True)
    s.pour(lit, inside, T(0, 0, 0.5), smooth=True)
    stalk = S("plaster", "5c7a30")
    cap = T(0, 0, 0.5)
    if opened:
        s.turned(Glow("ffc850", 3.6), 0, 0, 0, [(0.225, 0.40), (0, 0.41)], 48, T(0, 0, 0.5))
        cap = T(0.36, 0.06, 0.80) @ RY(0.75)
        s.turned(skin, 0, 0, 0, [(0.0, 0.335), (0.10, 0.350), (0.19, 0.360), (0.235, 0.345), (0.22, 0.31), (0, 0.30)], 48, cap @ T(0, 0, -0.10))
        cap = cap @ T(0, 0, -0.06)
        for x, z, r, c in ((-0.24, 1.10, 0.5, "7a34d8"), (-0.02, 1.26, -0.3, "e02848"), (-0.12, 0.99, 1.1, "30b8a0")):       # sweets, in their papers
            w, m = T(x, -0.12, z) @ RY(r), S("plaster", c)
            s.turned(m, 0, 0, 0, [(0, -0.085), (0.055, -0.065), (0.078, 0.0), (0.055, 0.065), (0, 0.085)], 26, w @ RY(HALF))
            for side in (-1, 1):
                solid(s, m, w @ T(side * 0.075, 0, 0), [(0.0, 0.012), (side * 0.095, 0.070), (side * 0.080, 0.0), (side * 0.095, -0.070), (0.0, -0.012)][::side], 0.018, 0.003)
    s.tube(stalk, [cap @ Vector(p) for p in ((0, 0, 0.32), (0.01, 0, 0.44), (0.05, -0.01, 0.55), (0.13, -0.02, 0.62))], [0.085, 0.062, 0.056, 0.070], 12)


@icon(from_=(0.30, -4.0, 0.9))
def pumpkin(s):
    lantern(s, False)


@icon(from_=(0.30, -4.0, 0.9))
def pumpkin_open(s):
    lantern(s, True)


# ── Rock, paper, scissors: a brawler's glove ─────────────────────────────────

def digit(s, m, pts, r0, r1, bands=(0.36, 0.68), band=None):
    """A finger along these points, thick at its root, round at its tip, the seams of the glove round its joints."""
    pts, n = [Vector(p) for p in pts], 44
    ends = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]

    def on(t):
        t *= len(pts) - 1
        i = min(int(t), len(pts) - 2)
        a, b, c, d = ends[i:i + 4]
        t -= i
        return 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t)
    at = [on(i / n) for i in range(n + 1)]
    far = [0.0]
    for p, q in zip(at, at[1:]):
        far.append(far[-1] + (q - p).length)

    def thick(d):
        t = d / far[-1]
        r = r0 + (r1 - r0) * t + 0.05 * r0 * sum(math.exp(-((t - b) / 0.07) ** 2) for b in bands)
        e = min(far[-1] - d, d)
        return r * math.sqrt(max(0.0, 1 - ((r - e) / r) ** 2)) if e < r else r
    s.tube(m, at, [max(0.004, thick(d)) for d in far], 26)
    for b in bands:
        i = min(range(n + 1), key=lambda i: abs(far[i] / far[-1] - b))
        way = (at[min(n, i + 1)] - at[max(0, i - 1)]).normalized()
        s.tube(band, [at[i] - way * 0.016, at[i] + way * 0.016], thick(far[i]) * 1.035, 26)


def blob(s, m, mid, size, square=3.2, shape=None):
    """Something soft, between a ball (2) and a block. shape: what its waist does (from its height, -1 to 1)."""
    b = bmesh.new()
    bmesh.ops.create_icosphere(b, subdivisions=5, radius=1.0)
    for v in b.verts:
        p = v.co / (sum(abs(c) ** square for c in v.co) ** (1 / square))
        w = shape(p.z) if shape else 1.0
        v.co = Vector((mid[0] + p.x * size[0] * w, mid[1] + p.y * size[1] * (0.5 + 0.5 * w), mid[2] + p.z * size[2]))
    s.pour(b, m, smooth=True)


def glove(s, colour, lit):
    """The palm, its pads, the strap round the wrist, the cuff. -> what the fingers are made of, and their seams"""
    skin, seam = S("canvas", colour), S("canvas", "2a2430")
    blob(s, skin, (0, 0.02, -0.06), (0.44, 0.17, 0.42), 3.4, lambda z: 0.90 + 0.10 * z)
    oval = lambda r, z, k: [Vector((r * math.cos(TAU * i / 40), 0.02 + r * k * math.sin(TAU * i / 40), z)) for i in range(41)]      # noqa: E731
    rows = [(0.335, -0.36, 0.62), (0.325, -0.46, 0.66), (0.33, -0.56, 0.70), (0.37, -0.68, 0.72), (0.43, -0.80, 0.72), (0.44, -0.83, 0.72), (0.41, -0.84, 0.72)]
    grid(s, skin, [oval(*r) for r in rows])
    grid(s, seam, [oval(0.345, -0.60, 0.72), oval(0.362, -0.595, 0.73), oval(0.362, -0.455, 0.71), oval(0.345, -0.45, 0.70)])     # the strap
    s.neon(lit, oval(0.372, -0.525, 0.72), 0.016, 2.4, 0, False)
    slab(s, S("brass", "e8b850"), T(-0.12, -0.262, -0.525) @ RZ(-0.18), 0.17, 0.05, 0.19)                                         # its buckle
    slab(s, seam, T(-0.12, -0.285, -0.525) @ RZ(-0.18), 0.09, 0.03, 0.10)
    for i in range(26):                                                      # stitches round the cuff
        a = TAU * i / 26
        r = 0.425
        q = Vector((r * math.cos(a), 0.02 + r * 0.72 * math.sin(a), -0.765))
        s.tube(S("canvas", "e8d8b8"), [q + Vector((0, 0, -0.018)), q + Vector((0, 0, 0.018))], 0.010, 6)
    return skin, seam


def curled(s, skin, seam, x, top, r=0.118):
    digit(s, skin, [(x, 0.06, 0.10), (x, 0.05, top - 0.12), (x, -0.10, top), (x, -0.27, top - 0.10), (x * 0.98, -0.31, top - 0.31), (x * 0.96, -0.20, top - 0.42)], r, r * 0.94, (0.44, 0.74), seam)


@icon(from_=(-0.9, -4.0, 0.35))
def rock(s):
    skin, seam = glove(s, "d8702c", "ffa040")
    for x, top in ((-0.335, 0.47), (-0.115, 0.53), (0.110, 0.52), (0.325, 0.45)):
        curled(s, skin, seam, x, top)
    digit(s, skin, [(0.34, -0.02, -0.26), (0.42, -0.20, -0.14), (0.30, -0.40, -0.02), (0.02, -0.46, 0.04), (-0.17, -0.45, 0.05)], 0.150, 0.118, (0.50, 0.76), seam)
    blob(s, S("canvas", "a84c1c"), (0.20, -0.10, -0.20), (0.17, 0.12, 0.17), 2.2)


@icon(from_=(-0.7, -4.0, 0.3))
def paper(s):
    skin, seam = glove(s, "2c9cc4", "60e8ff")
    for x, lean, l, r in ((-0.335, -0.26, 0.60, 0.100), (-0.115, -0.07, 0.76, 0.110), (0.110, 0.06, 0.73, 0.112), (0.325, 0.22, 0.62, 0.106)):
        way = Vector((math.sin(lean), 0, math.cos(lean)))
        p = Vector((x, 0.02, 0.16))
        digit(s, skin, [p, p + way * (0.2 + l * 0.35) + Vector((0, 0.01, 0)), p + way * (0.2 + l * 0.7), p + way * (0.2 + l) + Vector((0, -0.05, 0))], r * 1.08, r * 0.90, (0.45, 0.71), seam)
    digit(s, skin, [(0.26, -0.02, -0.28), (0.46, -0.08, -0.14), (0.62, -0.11, 0.06), (0.74, -0.13, 0.27)], 0.150, 0.106, (0.52, 0.76), seam)
    pad = S("canvas", "1c6c94")
    blob(s, pad, (0.21, -0.105, -0.20), (0.17, 0.10, 0.19), 2.2)
    for x in (-0.30, -0.105, 0.10, 0.295):
        blob(s, pad, (x, -0.125, 0.19), (0.088, 0.055, 0.075), 2.6)
    blob(s, pad, (-0.20, -0.115, -0.20), (0.14, 0.08, 0.17), 2.4)


@icon(from_=(-0.7, -4.0, 0.3))
def scissors(s):
    skin, seam = glove(s, "cc2c40", "ff5070")
    for x, lean, l, r in ((-0.05, -0.27, 0.80, 0.110), (0.20, 0.21, 0.78, 0.112)):
        way = Vector((math.sin(lean), 0, math.cos(lean)))
        p = Vector((x, 0.03, 0.14))
        digit(s, skin, [p, p + way * (0.2 + l * 0.35), p + way * (0.2 + l * 0.7), p + way * (0.2 + l) + Vector((0, -0.03, 0))], r * 1.08, r * 0.90, (0.43, 0.70), seam)
    for x, top in ((-0.345, 0.38), (-0.165, 0.42)):
        curled(s, skin, seam, x, top, 0.108)
    digit(s, skin, [(0.33, -0.02, -0.26), (0.38, -0.20, -0.13), (0.22, -0.38, 0.00), (-0.03, -0.43, 0.09), (-0.20, -0.42, 0.13)], 0.148, 0.112, (0.50, 0.76), seam)
    blob(s, S("canvas", "8c1c30"), (0.20, -0.10, -0.20), (0.17, 0.12, 0.17), 2.2)


# ── Filming ──────────────────────────────────────────────────────────────────

def lamp(name, where, to, colour, power, w, h, seen=True):
    d = bpy.data.lights.new(name, "AREA")
    d.shape, d.size, d.size_y, d.color, d.energy = "RECTANGLE", w, h, film.lin(colour), power
    o = ra.put(name, d)
    where, to = Vector(where), Vector(to)
    o.matrix_world = Matrix.Translation(where) @ (to - where).to_track_quat("-Z", "Y").to_matrix().to_4x4()
    o.visible_camera, o.visible_glossy = False, seen


def middle(pts):
    return Vector([(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in range(3)])


def shot(name, out, px, quick):
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s, look = Set(name, sum(ord(c) for c in name)), LOOKS[name]
    ICONS[name](s)
    objs, small = [], Matrix.Translation((0.5, 0.5, 0.5)) @ Matrix.Scale(0.42, 4) @ Matrix.Translation(-middle([v.co for bm in s.bm.values() for v in bm.verts]))
    for key, bm in s.bm.items():
        bmesh.ops.transform(bm, matrix=small, verts=bm.verts)                # (between one plate's seam and the next)
        me = bpy.data.meshes.new(key.split("|")[0])
        bm.to_mesh(me)
        if me.polygons:
            me.materials.append(bpy.data.materials[key])
            objs.append(ra.put(key, me))
    for m in bpy.data.materials:
        if m.name.split("|")[0] in ("S", "Glow", "Glass"):
            film.make(m, look)
    lo, hi = (Vector([min((o.matrix_world @ v.co)[i] for o in objs for v in o.data.vertices) for i in range(3)]), Vector([max((o.matrix_world @ v.co)[i] for o in objs for v in o.data.vertices) for i in range(3)]))
    lo, hi = Vector(lo), Vector(hi)
    mid, r = (lo + hi) / 2, (hi - lo).length / 2
    ra.light({"ambient": "8078a8", "level": 1.0, "power": 0.0}, {"sky": 0.35})
    k = r * r
    at = lambda x, y, z: mid + Vector((x, y, z)) * r                         # noqa: E731
    lamp("key", at(-2.2, -2.6, 2.6), mid, "fff0dc", 190 * k, 2.2 * r, 2.2 * r)
    lamp("fill", at(3.0, -2.6, 0.2), mid, "7088ff", 70 * k, 1.2 * r, 3.4 * r)
    lamp("rim l", at(-2.6, 2.4, 1.4), mid, "ff3ca0" if not look.get("violet") else "c060ff", 210 * k, 0.8 * r, 3.0 * r)
    lamp("rim r", at(2.8, 2.2, 1.8), mid, "38c8ff" if not look.get("violet") else "e080ff", 210 * k, 0.8 * r, 3.0 * r)
    if look.get("front"):
        lamp("front", at(0.7, -3.2, 0.5), mid, "ffffff", look["front"] * k, 2.4 * r, 2.8 * r)
    ra.cycles(200)
    sc = bpy.context.scene
    v = bpy.context.view_layer
    v.use_pass_z = v.use_pass_normal = v.use_pass_emit = v.use_pass_ambient_occlusion = True
    for n in ("wet", "hot"):
        a = v.aovs.add()
        a.name, a.type = n, "VALUE"
    sc.render.film_transparent = True
    w = 512 if quick else 1024
    cam = bpy.data.cameras.new("cam")
    cam.sensor_fit, cam.angle, cam.clip_start = "VERTICAL", math.radians(24), 0.01
    c = ra.put("cam", cam)
    way = Vector(look["from_"]).normalized()
    c.matrix_world = Matrix.Translation(mid + way * r / math.sin(math.radians(12)) * 1.04) @ way.to_track_quat("Z", "Y").to_matrix().to_4x4()
    sc.camera = c
    sc.render.resolution_x = sc.render.resolution_y = w
    sc.render.resolution_percentage = 100
    sc.cycles.samples = 40 if quick else 90
    f = os.path.join(out, name + ".exr")
    sc.render.filepath = f
    bpy.ops.render.render(write_still=True)
    a = develop.read(f)
    os.remove(f)
    al = np.clip(a["alpha"], 0, 1)
    a["Combined"] = a["Combined"] / np.maximum(al, 0.05)[..., None]
    a["Depth"] = np.where(al > 0.5, a["Depth"], a["Depth"][al > 0.5].max() + 0.2) / r * 4   # (as far off as things in an arena: its ink is drawn by that)
    p = develop.develop(a, {"exposure": look.get("exposure", 1.0), "thick": 0.0, "edge": 0.0, "rich": 1.2, "ink": 0.8}, w / 1000)
    p = ra.fill(p, np.where(al > 0.9, 1.0, 0.0), 12 * w / 512)
    # Cut out, the dark line round it
    line = develop.ease(develop.blur((al > 0.35).astype(np.float32), 5.5 * w / 512), 0.02, 0.30)
    rgb = p * al[..., None] + np.array((0.035, 0.02, 0.06), np.float32) * (1 - al[..., None])
    cover = np.maximum(al, line)
    got = np.concatenate([rgb, cover[..., None]], -1)
    # Trimmed square, small
    ys, xs = np.nonzero(cover > 0.02)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    n = max(x1 - x0, y1 - y0)
    sq = np.zeros((n, n, 4), np.float32)
    sq[(n - (y1 - y0)) // 2:][:y1 - y0, (n - (x1 - x0)) // 2:][:, :x1 - x0] = got[y0:y1, x0:x1]
    sq[..., :3] *= sq[..., 3:]
    im = bpy.data.images.new("small", n, n, alpha=True, float_buffer=True)
    im.pixels.foreach_set(sq[::-1].ravel())
    im.scale(px, px)
    b = np.empty(px * px * 4, np.float32)
    im.pixels.foreach_get(b)
    b = b.reshape(px, px, 4)[::-1].copy()
    b[..., :3] = np.where(b[..., 3:] > 0.004, b[..., :3] / np.maximum(b[..., 3:], 0.004), 0)
    develop.write(os.path.join(out, name + ".png"), b)
    print("%s: done in %.1f s" % (name, time.time() - t0), flush=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    for name in args[3:] or list(ICONS):
        shot(name, args[0], int(args[1]), args[2] == "look")
