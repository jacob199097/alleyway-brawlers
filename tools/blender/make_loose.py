# The loose things of the arenas: what a player can pick up and throw about in a match (chips, cans, skulls ...), one model each,
# assets/models/loose_<name>.glb. godot/data/loose.json says which lie in which arena and how each flies, bounces and sounds;
# godot/scripts/duel/arena_loose.gd does the throwing.
#   blender --background --factory-startup --python tools/blender/make_loose.py -- [name ...] [--preview <folder>]
# Each is about a metre across, its middle on the origin, lying the way it comes to rest (Z up), its length along X.
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Matrix, Vector                          # noqa: E402
import sculpt                                                  # noqa: E402
from make_totems import TAU, FACE_FRONT, ball, box, lathe, mat, plate, ring, tube     # noqa: E402
from make_finishers import build, put                         # noqa: E402
from make_props import gold, lit, rivets, rock, rx, ry, rz, steel, wood               # noqa: E402

R = random.Random(11)
ALONG = ry(math.pi / 2)                                        # (what's turned about Z lies along X)


def scaled(x, y, z):
    return Matrix.Diagonal((x, y, z, 1.0))


def inlay(points, z, material, k=1.0, middle=(0.0, 0.0)):
    """A flat shape let into a face at z, seen from outside it: a fan about its middle."""
    import bmesh
    from make_totems import add
    b = bmesh.new()
    up = 1 if z > 0 else -1
    c, rim = b.verts.new((middle[0] * k, middle[1] * k, z)), [b.verts.new((x * k * up, y * k, z)) for x, y in points]
    for i in range(len(rim)):
        f = b.faces.new((c, rim[i], rim[(i + 1) % len(rim)]))
        f.normal_update()
        if f.normal.z * up < 0:
            f.normal_flip()
    add(b, material)


def hoop(r, thick, material, matrix=Matrix.Identity(4), steps=40):
    """A ring lying flat (its middle on Z)."""
    ring(r, thick, material, matrix @ rx(math.pi / 2), steps=steps)


def clean(name, colour, metal=0.0, rough=0.4):
    """Paint with no wear on it."""
    return mat(name, colour, metal, rough, kind="lacquer")


def bands(rows, matrix, steps=40):
    """A round thing in bands along it, [(height, radius, material up to the next)], closed at both ends."""
    for (a, r, m), (b, q, _) in zip(rows, rows[1:]):
        lathe([(0, a), (r, a), (q, b), (0, b)], m, steps, matrix=matrix)


HEART = [(0, -0.62), (0.34, -0.22), (0.56, 0.10), (0.52, 0.38), (0.30, 0.50), (0.10, 0.42), (0, 0.26), (-0.10, 0.42), (-0.30, 0.50), (-0.52, 0.38), (-0.56, 0.10), (-0.34, -0.22)]
SPADE = [(0, 0.62)] + [(x, -y - 0.05) for x, y in HEART[1:6]] + [(0.05, -0.36), (0.18, -0.64), (-0.18, -0.64), (-0.05, -0.36)] + [(x, -y - 0.05) for x, y in HEART[7:]]


# ── The casino ───────────────────────────────────────────────────────────────

def chip(body, mark, suit, middle=(0.0, 0.0)):
    lathe([(0, -0.09), (0.47, -0.09), (0.5, -0.06), (0.5, 0.06), (0.47, 0.09), (0, 0.09)], body, 48)
    for i in range(8):
        a = TAU * i / 8
        box((0.13, 0.17, 0.188), mark, 0.006, rz(a) @ put(0.441, 0, 0))
    for z in (-0.092, 0.092):
        hoop(0.315, 0.016, mark, put(0, 0, z), 48)
        inlay(suit, z + 0.004 * (1 if z > 0 else -1), mark, 0.36, middle)


def chip_red():
    chip(mat("ChipRed", (0.55, 0.02, 0.03), 0.1, 0.35), mat("ChipMark", (0.85, 0.78, 0.62), 0.0, 0.45), HEART)


def chip_black():
    chip(mat("ChipInk", (0.012, 0.016, 0.05), 0.1, 0.3), mat("ChipGilt", (0.95, 0.62, 0.16), 0.25, 0.35), SPADE, (0.0, -0.2))


def die():
    red, white = mat("DiceRed", (0.6, 0.01, 0.03), 0.1, 0.15), mat("Pip", (0.9, 0.88, 0.8), 0, 0.5)
    box((0.8, 0.8, 0.8), red, 0.09)
    spots = {1: [(0, 0)], 2: [(-1, 1), (1, -1)], 3: [(-1, 1), (0, 0), (1, -1)], 4: [(-1, 1), (1, 1), (-1, -1), (1, -1)], 5: [(-1, 1), (1, 1), (-1, -1), (1, -1), (0, 0)], 6: [(-1, y) for y in (-1, 0, 1)] + [(1, y) for y in (-1, 0, 1)]}
    for n, face in ((1, Matrix.Identity(4)), (6, rx(math.pi)), (2, rx(math.pi / 2)), (5, rx(-math.pi / 2)), (3, ry(math.pi / 2)), (4, ry(-math.pi / 2))):
        for x, y in spots[n]:
            ball(0.075, white, face @ put(x * 0.21, y * 0.21, 0.39), scale=(1, 1, 0.35))


# ── The street ───────────────────────────────────────────────────────────────

def can():
    tin, red, cream = steel((0.62, 0.63, 0.65), 0.28), clean("CanRed", (0.55, 0.02, 0.03), 0.3, 0.3), clean("CanCream", (0.8, 0.72, 0.5), 0.1, 0.4)
    lathe([(0, -0.46), (0.19, -0.46), (0.24, -0.40), (0, -0.40)], tin, 40, matrix=ALONG)
    bands([(-0.40, 0.24, red), (-0.12, 0.24, cream), (0.02, 0.24, red), (0.36, 0.24, None)], ALONG)
    lathe([(0, 0.36), (0.24, 0.36), (0.24, 0.40), (0.20, 0.45), (0.20, 0.47), (0.18, 0.47), (0.17, 0.445), (0, 0.44)], tin, 40, matrix=ALONG)
    box((0.09, 0.05, 0.012), tin, 0.004, ALONG @ put(0.05, 0, 0.452))
    ball(0.075, red, ALONG @ put(-0.232, 0, -0.05), scale=(0.2, 1, 1))


def bottle():
    g = mat("Glass", (0.02, 0.16, 0.06), 0.1, 0.08)
    lathe([(0, -0.5), (0.16, -0.5), (0.175, -0.47), (0.175, 0.08), (0.14, 0.18), (0.065, 0.27), (0.06, 0.43), (0.075, 0.44), (0.075, 0.47), (0.05, 0.48), (0, 0.48)], g, 36, matrix=ALONG)
    label, dark = clean("Label", (0.72, 0.6, 0.36), 0.0, 0.8), clean("LabelInk", (0.35, 0.04, 0.03), 0.0, 0.7)
    bands([(-0.36, 0.182, dark), (-0.32, 0.182, label), (-0.08, 0.182, dark), (-0.04, 0.182, None)], ALONG, 36)
    lathe([(0, 0.46), (0.045, 0.46), (0.045, 0.53), (0, 0.53)], wood((0.3, 0.17, 0.08)), 18, matrix=ALONG)


def cone():
    o, w = clean("ConeOrange", (0.85, 0.16, 0.01), 0.0, 0.5), clean("ConeWhite", (0.85, 0.85, 0.85), 0.0, 0.45)
    t = put(0, 0, -0.42)
    box((0.72, 0.72, 0.07), o, 0.02, t @ put(0, 0, 0.035))
    r = lambda z: 0.292 - 0.29 * (z - 0.07)                    # noqa: E731
    bands([(z, r(z), m) for z, m in ((0.06, o), (0.28, w), (0.42, o), (0.54, w), (0.66, o), (0.86, None))], t, 36)


def spray():
    tin, lime = steel((0.5, 0.5, 0.53), 0.35), clean("SprayLime", (0.25, 0.7, 0.05), 0.1, 0.35)
    lathe([(0, -0.48), (0.17, -0.48), (0.185, -0.46), (0.185, 0.22), (0.17, 0.27), (0.09, 0.32), (0.08, 0.34), (0, 0.34)], tin, 36, matrix=ALONG)
    black = clean("SprayInk", (0.02, 0.02, 0.025), 0.1, 0.4)
    bands([(-0.42, 0.190, lime), (-0.16, 0.190, black), (-0.06, 0.190, lime), (0.17, 0.190, None)], ALONG, 36)
    lathe([(0, 0.33), (0.065, 0.33), (0.06, 0.45), (0.045, 0.47), (0, 0.47)], lime, 20, matrix=ALONG)
    for i in range(5):                                         # (paint run down it)
        a, l = i * 1.3, R.uniform(0.08, 0.3)
        tube([(0.18 * math.cos(a), 0.18 * math.sin(a), 0.24), (0.196 * math.cos(a), 0.196 * math.sin(a), 0.2 - l * 0.5), (0.196 * math.cos(a), 0.196 * math.sin(a), 0.2 - l)], [0.014, 0.017, 0.02], lime, 8, matrix=ALONG)


def tyre():
    m = mat("Rubber", (0.022, 0.022, 0.025), 0.0, 0.7)
    lathe([(0.25, -0.13), (0.42, -0.15), (0.5, -0.10), (0.5, 0.10), (0.42, 0.15), (0.25, 0.13), (0.27, 0), (0.25, -0.13)], m, 44)
    for i in range(26):
        for s in (-1, 1):
            box((0.05, 0.03, 0.12), m, 0.004, rz(TAU * i / 26 + 0.06 * s) @ put(0.495, 0, 0.065 * s) @ rx(0.4 * s))
    lathe([(0.10, -0.06), (0.26, -0.08), (0.27, 0.08), (0.10, 0.05)], steel((0.32, 0.33, 0.36), 0.45), 32)
    rivets(0.17, 0.066, 5, steel((0.5, 0.5, 0.5)), 0.02)


def nut():
    s = steel((0.36, 0.35, 0.33), 0.4)
    pts = [(0.5 * math.cos(TAU * i / 6), 0.5 * math.sin(TAU * i / 6)) for i in range(6)]
    hole = [(0.24 * math.cos(TAU * i / 24), 0.24 * math.sin(TAU * i / 24)) for i in range(24)]
    import bmesh
    from make_totems import add
    b = bmesh.new()
    for z, face in ((-0.17, -1), (0.17, 1)):
        o, h = [b.verts.new((x, y, z)) for x, y in pts], [b.verts.new((x, y, z)) for x, y in hole]
        for i in range(24):
            j, k = i // 4, ((i + 1) // 4) % 6
            b.faces.new([h[i], h[(i + 1) % 24], o[k], o[j]] if j != k else [h[i], h[(i + 1) % 24], o[j]])
    b.verts.ensure_lookup_table()
    n = 30
    for i in range(6):
        b.faces.new((b.verts[i], b.verts[(i + 1) % 6], b.verts[n + (i + 1) % 6], b.verts[n + i]))
    for i in range(24):
        b.faces.new((b.verts[6 + i], b.verts[6 + (i + 1) % 24], b.verts[n + 6 + (i + 1) % 24], b.verts[n + 6 + i]))
    add(b, s, bevel=0.03)
    for z in (-0.1, -0.03, 0.04, 0.11):
        hoop(0.235, 0.014, s, put(0, 0, z), 30)


# ── The dead ─────────────────────────────────────────────────────────────────

def bone():
    b = mat("Bone", (0.74, 0.67, 0.52), 0.0, 0.6)
    parts = [tube([(-0.38, 0, 0), (-0.2, 0.01, 0.01), (0, 0.015, 0), (0.2, 0.01, 0.01), (0.38, 0, 0)], [0.1, 0.066, 0.058, 0.066, 0.1], b, 18)]
    for s in (-1, 1):
        for y in (-1, 1):
            parts.append(ball(0.115, b, put(0.42 * s, 0.075 * y, 0)))
    sculpt.fuse(parts, 0.012, 3, [], [(0.008, 0.12)], 3000)


def skull():
    b, d = mat("Bone", (0.74, 0.67, 0.52), 0.0, 0.6), mat("Black", (0.012, 0.01, 0.012), 0.0, 0.9)
    sculpt.human_skull(b, d, None, put(0, 0.02, -0.02) @ rx(-0.25), 7000)


def goblet():
    g = gold()
    lathe([(0, -0.5), (0.26, -0.5), (0.27, -0.46), (0.08, -0.38), (0.05, -0.3), (0.085, -0.22), (0.05, -0.15), (0.09, -0.08), (0.24, 0.06), (0.28, 0.3), (0.27, 0.48), (0.25, 0.48), (0.25, 0.3), (0.2, 0.1), (0, 0.02)], g, 40, matrix=ALONG)
    hoop(0.27, 0.018, g, ALONG @ put(0, 0, 0.46))
    for i in range(6):
        a = TAU * i / 6
        ball(0.04, mat("Jewel%d" % (i % 2), (0.5, 0.01, 0.05) if i % 2 else (0.02, 0.12, 0.5), 0.2, 0.1), ALONG @ put(0.275 * math.cos(a), 0.275 * math.sin(a), 0.26), scale=(0.7, 0.7, 1.1))


def pumpkin():
    o, st, li = mat("PumpkinCap", (0.62, 0.20, 0.02), 0.0, 0.5), mat("Stalk", (0.16, 0.2, 0.06), 0, 0.8), lit("Candle", (1.0, 0.62, 0.12), 1.3)
    for i in range(10):
        a = TAU * i / 10
        ball(0.27, o, rz(a) @ put(0.23, 0, 0), scale=(1.0, 0.62, 1.32))
    tube([(0, 0, 0.3), (0.01, 0.02, 0.42), (0.07, 0.03, 0.5)], [0.06, 0.045, 0.05], st, 10)
    front = put(0, -0.462, 0.0)
    for s in (-1, 1):
        plate([(0.05 * s, 0.02), (0.22 * s, 0.05), (0.15 * s, 0.19)], 0.06, li, 0.0, front @ rz(0.32 * s))
    plate([(-0.24, -0.06), (-0.13, -0.12), (-0.10, -0.07), (-0.02, -0.13), (0.04, -0.08), (0.13, -0.12), (0.24, -0.06), (0.14, -0.21), (0, -0.25), (-0.14, -0.21)], 0.07, li, 0.0, front)


# ── The base, the pit ────────────────────────────────────────────────────────

def helmet():
    o, k = mat("Olive", (0.10, 0.13, 0.05), 0.2, 0.7), mat("Strap", (0.12, 0.09, 0.05), 0.0, 0.8)
    lathe([(0.5, -0.24), (0.485, -0.20), (0.44, -0.02), (0.36, 0.14), (0.22, 0.25), (0, 0.29), (0, 0.27), (0.21, 0.23), (0.34, 0.12), (0.42, -0.02), (0.46, -0.21), (0.5, -0.24)], o, 44, matrix=scaled(1.0, 0.86, 1.0))
    hoop(0.445, 0.02, k, scaled(1.0, 0.86, 1.0) @ put(0, 0, -0.05), 44)
    plate([(0.11 * (1 if i % 2 == 0 else 0.42) * math.sin(TAU * i / 10), 0.11 * (1 if i % 2 == 0 else 0.42) * math.cos(TAU * i / 10)) for i in range(10)], 0.02, clean("Star", (0.8, 0.8, 0.74), 0, 0.6), 0.0, put(0, -0.352, 0.02) @ rx(-0.42))


def grenade():
    o, s = mat("Olive", (0.08, 0.11, 0.04), 0.3, 0.6), steel((0.34, 0.34, 0.33), 0.4)
    for j in range(5):
        z = -0.3 + 0.13 * j
        r = 0.25 * math.sqrt(max(0.05, 1 - ((z + 0.04) / 0.42) ** 2))
        for i in range(8):
            box((0.10, r * 0.72, 0.115), o, 0.02, ALONG @ rz(TAU * i / 8) @ put(r * 0.88, 0, z))
    ball(0.25, o, ALONG @ put(0, 0, -0.04), scale=(0.86, 0.86, 1.4))
    lathe([(0, 0.26), (0.1, 0.26), (0.1, 0.38), (0.07, 0.42), (0, 0.42)], s, 22, matrix=ALONG)
    tube([(0.07, 0, 0.4), (0.16, 0, 0.36), (0.29, 0, 0.1), (0.31, 0, -0.16)], [0.035, 0.035, 0.03, 0.026], s, 8, matrix=ALONG)
    ring(0.09, 0.014, s, ALONG @ put(-0.12, 0, 0.43) @ rx(1.2), steps=24)


def glove():
    r, w = mat("PadRed", (0.5, 0.02, 0.03), 0.1, 0.4), clean("CuffWhite", (0.82, 0.78, 0.7), 0.0, 0.6)
    parts = [ball(0.27, r, put(0.2, 0, 0.0), scale=(1.12, 0.92, 0.88)), ball(0.22, r, put(-0.04, 0, -0.02), scale=(1.1, 0.95, 0.9)), tube([(-0.02, -0.2, 0.02), (0.12, -0.27, 0.05), (0.27, -0.2, 0.08)], [0.10, 0.105, 0.09], r, 16)]
    sculpt.fuse(parts, 0.016, 14, [], [], 5000, 6)
    lathe([(0.15, -0.5), (0.2, -0.48), (0.185, -0.3), (0.17, -0.2), (0.14, -0.2), (0.15, -0.3), (0.16, -0.48)], w, 30, matrix=ALONG)
    for x in (-0.44, -0.37, -0.30):
        hoop(0.197 - 0.08 * (x + 0.44), 0.012, r, put(x, 0, 0) @ ALONG, 30)


# ── Machines, and the lab ────────────────────────────────────────────────────

def gear():
    b = mat("Brass", (0.62, 0.40, 0.13), 0.95, 0.35)
    lathe([(0.17, -0.09), (0.40, -0.09), (0.40, 0.09), (0.17, 0.09)], b, 44)
    for i in range(12):
        box((0.15, 0.115, 0.18), b, 0.014, rz(TAU * i / 12) @ put(0.44, 0, 0))
    for i in range(5):
        a = TAU * i / 5
        lathe([(0, -0.094), (0.05, -0.094), (0.05, 0.094), (0, 0.094)], mat("Dark", (0.03, 0.025, 0.02), 0.2, 0.9), 18, matrix=put(0.285 * math.cos(a), 0.285 * math.sin(a), 0))
    hoop(0.17, 0.032, b, put(0, 0, 0.085), 32)
    hoop(0.17, 0.032, b, put(0, 0, -0.085), 32)


def flask():
    g, goo = mat("Glass", (0.35, 0.55, 0.5), 0.05, 0.06), lit("Goo", (0.18, 1.0, 0.25), 0.9)
    t = put(0, 0, -0.02)
    lathe([(0, -0.36), (0.30, -0.36), (0.34, -0.32), (0.33, -0.27), (0.21, -0.05), (0, -0.05)], goo, 36, matrix=t)
    lathe([(0.21, -0.04), (0.10, 0.18), (0.085, 0.38), (0.12, 0.42), (0.11, 0.44), (0.07, 0.40), (0.07, 0.18), (0.17, -0.04)], g, 36, matrix=t)
    lathe([(0, 0.36), (0.075, 0.36), (0.095, 0.5), (0, 0.5)], wood((0.3, 0.17, 0.08)), 18, matrix=t)
    for i in range(6):
        ball(0.022 + 0.01 * (i % 3), lit("Bubble", (0.6, 1.0, 0.6), 1.2), t @ put(0.27 * math.cos(i * 1.7), 0.27 * math.sin(i * 1.7), -0.27 + 0.03 * i))


def globe():
    sea, land = mat("PlanetSea", (0.03, 0.08, 0.3), 0.1, 0.4), mat("PlanetLand", (0.45, 0.30, 0.60), 0.0, 0.7)
    ball(0.36, sea)
    for i in range(13):
        a, b = i * 2.4, math.acos(1 - 2 * (i + 0.5) / 13)
        p = Vector((math.sin(b) * math.cos(a), math.sin(b) * math.sin(a), math.cos(b)))
        ball(R.uniform(0.07, 0.15), land, Matrix.Translation(p * 0.318) @ p.to_track_quat("Z", "Y").to_matrix().to_4x4(), scale=(1.0, R.uniform(0.6, 1.3), 0.42))
    for r0, r1, c in ((0.42, 0.47, (0.75, 0.6, 0.35)), (0.48, 0.54, (0.5, 0.36, 0.5))):
        lathe([(r0, -0.008), (r1, -0.008), (r1, 0.008), (r0, 0.008)], mat("PlanetRing%d" % int(r0 * 100), c, 0.2, 0.5), 60, matrix=rx(0.35))


def crystal():
    m = mat("Violet", (0.30, 0.06, 0.75), 0.1, 0.12, (0.45, 0.12, 1.0), 0.4)
    for i, (x, y, z, a, b, l, r) in enumerate(((0, 0, 0, 0, 0, 0.96, 0.17), (-0.05, 0.12, 0, 0.35, 0.3, 0.6, 0.11), (0.02, -0.13, 0.0, -0.4, -0.25, 0.56, 0.10), (0.1, 0.03, 0.09, 0.2, -0.5, 0.42, 0.08))):
        lathe([(0, -l / 2), (r * 0.8, -l * 0.38), (r, l * 0.18), (0, l / 2)], m, 6, False, put(x, y, z) @ rz(a) @ ry(b) @ ALONG)


# ── The water, the ice ───────────────────────────────────────────────────────

def fish():
    s, f, k = mat("LacquerScale", (0.22, 0.34, 0.42), 0.5, 0.25), mat("LacquerFin", (0.45, 0.2, 0.12), 0.2, 0.4), mat("Black", (0.01, 0.01, 0.012), 0, 0.2)
    ball(0.2, s, put(0.04, 0, 0), scale=(1.95, 0.52, 0.95))
    ball(0.1, mat("LacquerBelly", (0.6, 0.62, 0.6), 0.4, 0.3), put(0.08, 0, -0.09), scale=(2.9, 0.9, 1.0))
    plate([(-0.28, 0), (-0.42, 0.10), (-0.5, 0.22), (-0.46, 0.02), (-0.5, -0.2), (-0.42, -0.09)], 0.035, f, 0.008)
    plate([(0.14, 0.17), (-0.02, 0.31), (-0.16, 0.24), (-0.16, 0.13)], 0.03, f, 0.008)
    for y in (-1, 1):
        plate([(0.12, -0.06), (-0.03, -0.15), (-0.06, -0.05), (0.08, 0.0)], 0.02, f, 0.004, put(0, 0.105 * y, 0) @ rx(0.4 * y))
        ball(0.036, clean("FishEye", (0.85, 0.85, 0.8), 0, 0.3), put(0.30, 0.066 * y, 0.05), scale=(1, 0.5, 1))
        ball(0.02, k, put(0.31, 0.083 * y, 0.052), scale=(1, 0.5, 1))
        for i in range(3):
            tube([(0.2 - 0.02 * i, 0.094 * y, 0.08), (0.18 - 0.02 * i, 0.103 * y, 0), (0.2 - 0.02 * i, 0.09 * y, -0.08)], [0.007, 0.009, 0.007], k, 6)


def buoy():
    r, w, p = clean("BuoyRed", (0.62, 0.04, 0.02), 0.0, 0.45), clean("BuoyWhite", (0.85, 0.84, 0.8), 0, 0.45), mat("Rope", (0.45, 0.33, 0.18), 0, 0.9)
    hoop(0.36, 0.13, w, steps=56)
    for i in range(4):
        a = TAU * i / 4
        pts = [(0.36 * math.cos(a + d), 0.36 * math.sin(a + d), 0) for d in (-0.3, -0.15, 0, 0.15, 0.3)]
        tube(pts, [0.1345] * 5, r, 20)
        q = a + TAU / 8
        tube([(0.40 * math.cos(q + d), 0.40 * math.sin(q + d), 0.13 - 0.02 * abs(d)) for d in (-0.5, -0.25, 0, 0.25, 0.5)], [0.017] * 5, p, 8)


def snowball():
    s = mat("Snow", (0.20, 0.25, 0.36), 0.0, 0.9)
    lumps = [ball(0.40, s)]
    for i in range(16):
        a, b = i * 2.4, math.acos(1 - 2 * (i + 0.5) / 16)
        lumps.append(ball(R.uniform(0.15, 0.21), s, put(0.28 * math.sin(b) * math.cos(a), 0.28 * math.sin(b) * math.sin(a), 0.28 * math.cos(b))))
    sculpt.fuse(lumps, 0.022, 3, [], [(0.02, 0.10), (0.01, 0.03)], 4000)


# ── Out of town ──────────────────────────────────────────────────────────────

def tumbleweed():
    m = [mat("Stalk%d" % i, c, 0.0, 0.9) for i, c in enumerate(((0.40, 0.27, 0.11), (0.30, 0.19, 0.08), (0.52, 0.38, 0.17)))]
    for i in range(46):
        q = rz(R.uniform(0, TAU)) @ rx(R.uniform(0, TAU)) @ ry(R.uniform(0, TAU))
        r, a = R.uniform(0.30, 0.48), R.uniform(1.6, 4.6)
        tube([(r * math.cos(a * k / 6), r * math.sin(a * k / 6), 0.05 * math.sin(k * 1.9 + i)) for k in range(7)], [0.014, 0.013, 0.012, 0.011, 0.010, 0.008, 0.005], m[i % 3], 5, matrix=q)


def horseshoe():
    s = steel((0.30, 0.27, 0.25), 0.5)
    pts = [(0.36 * math.sin(a) * (1.0 + 0.10 * math.cos(a)), 0.06 + 0.42 * -math.cos(a), 0) for a in [0.55 + (TAU - 1.1) * i / 16 for i in range(17)]]
    tube(pts, [0.085] + [0.10] * 15 + [0.085], s, 14, flat=1.0, matrix=scaled(1, 1, 0.55))
    for i in (2, 4, 6, 10, 12, 14):
        x, y, _ = pts[i]
        box((0.05, 0.05, 0.02), mat("Dark", (0.02, 0.02, 0.02), 0.3, 0.8), 0.004, put(x, y, 0.052) @ rz(i))


def stone():
    rock(0.46, mat("Stone", (0.30, 0.31, 0.32), 0, 0.85), put(0, 0, 0), 4, flat=0.62)
    m = mat("Stalk", (0.10, 0.2, 0.05), 0, 0.95)
    for i in range(12):                                        # (moss)
        a = i * 0.55
        ball(R.uniform(0.05, 0.1), m, put(0.24 * math.cos(a) * R.uniform(0.3, 1.1), 0.24 * math.sin(a), 0.19 + 0.015 * math.sin(i * 3)), scale=(1.3, 1.1, 0.5))


def toadstool():
    c, w = mat("PinkCap", (0.12, 0.5, 0.62), 0.0, 0.4, (0.1, 0.9, 1.0), 0.35), mat("StalkPale", (0.72, 0.68, 0.62), 0, 0.7)
    t = put(0, 0, -0.04)
    lathe([(0, -0.44), (0.12, -0.44), (0.145, -0.36), (0.09, -0.15), (0.085, 0.05), (0, 0.05)], w, 28, matrix=t)
    lathe([(0.08, 0.0), (0.40, -0.02), (0.44, 0.02), (0.42, 0.12), (0.32, 0.28), (0.16, 0.38), (0, 0.41)], c, 40, matrix=t)
    for i in range(24):
        box((0.29, 0.007, 0.05), w, 0.0, t @ rz(TAU * i / 24) @ put(0.24, 0, -0.012))
    for a, r, k in ((0.3, 0.30, 0.055), (1.7, 0.34, 0.045), (2.9, 0.28, 0.06), (4.2, 0.33, 0.05), (5.3, 0.22, 0.045), (0.9, 0.10, 0.05), (3.6, 0.13, 0.04)):
        z = 0.02 + 0.39 * math.sqrt(max(0.0, 1 - (r / 0.45) ** 2))
        ball(k, lit("Spot", (0.75, 1.0, 1.0), 0.9), t @ put(r * math.cos(a), r * math.sin(a), z), scale=(1, 1, 0.45))


def crane():
    p, q = clean("CranePaper", (0.88, 0.85, 0.78), 0.0, 0.85), clean("CraneRed", (0.66, 0.04, 0.05), 0.0, 0.8)
    import bmesh
    from make_totems import add
    def fold(m, *faces):
        b = bmesh.new()
        for f in faces:
            b.faces.new([b.verts.new(v) for v in f])
        o = add(b, m)
        s = o.modifiers.new("Thick", "SOLIDIFY")
        s.thickness, s.offset = 0.012, 0
    top, tail, neck = (0, 0, 0.10), (-0.46, 0, 0.26), (0.34, 0, 0.32)
    for y in (-1, 1):
        fold(p, [(0.17, 0.02 * y, -0.12), top, (-0.17, 0.02 * y, -0.12)], [(0.17, 0.02 * y, -0.12), (0.15, 0.10 * y, 0.0), top])
        fold(q if y > 0 else p, [(0.13, 0.03 * y, 0.02), (0.05, 0.30 * y, 0.22), (-0.02, 0.5 * y, 0.17), (-0.05, 0.26 * y, 0.12), (-0.13, 0.03 * y, 0.02)])
        fold(p, [(-0.10, 0.03 * y, -0.08), tail, (-0.05, 0.0, 0.08)], [(0.10, 0.03 * y, -0.08), neck, (0.05, 0.0, 0.08)])
    fold(q, [neck, (0.47, 0, 0.24), (0.36, 0.02, 0.25)], [neck, (0.47, 0, 0.24), (0.36, -0.02, 0.25)])


def cinder():
    crust, hot = mat("CrustRock", (0.035, 0.028, 0.03), 0.0, 0.85), lit("Lava", (1.0, 0.16, 0.0), 1.6)
    ball(0.37, hot, scale=(1, 1, 0.92))
    for i in range(20):
        a, b = i * 2.4, math.acos(1 - 2 * (i + 0.5) / 20)
        rock(0.155, crust, put(0.31 * math.sin(b) * math.cos(a), 0.31 * math.sin(b) * math.sin(a), 0.29 * math.cos(b)), i + 60)


LOOSE = {f.__name__: f for f in (chip_red, chip_black, die, can, bottle, cone, spray, tyre, nut, bone, skull, goblet, pumpkin, helmet, grenade, glove,
                                 gear, flask, globe, crystal, fish, buoy, snowball, tumbleweed, horseshoe, stone, toadstool, crane, cinder)}

if __name__ == "__main__":
    build(LOOSE, "loose_", sizes={n: (512, 1.0) for n in LOOSE})
