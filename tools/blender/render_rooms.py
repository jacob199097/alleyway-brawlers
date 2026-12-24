# Films the rooms behind the menus: a screen without a picture of its own (assets/bg_<screen>.jpg, ui.gd background()) gets the place it would be in.
# Built with the arenas' tools (make_sets.py, set_dress.py), filmed and inked like them (render_arena.py, film.py, develop.py). What a screen shows covers
# the middle, so a room keeps that dark and calm and puts what there is to see at its sides, above and below.
#   blender --background --factory-startup --python tools/blender/render_rooms.py -- <folder> <size: 1> <full|look> <screen>...
# Files: bg_<screen>.jpg, and bg_<screen>_z.png (how far off everything is, what's wet, what burns: living_bg.gd moves the picture by it).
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
from make_sets import Glow, RX, RY, RZ, S, Set, T, TAU, paint                                   # noqa: E402
from set_dress import HALF, bags, bottle, cans, cartons, cloth, figure, fusebox, grid, leaves, pallet, paper, poster, screen, shelf, slab, spots, text, tyres, vent, wallL, wallR   # noqa: E402
from set_table import bike, chain                                                               # noqa: E402

ra.ASIDE = 0.0                                # (the arenas' camera stands a little to one side: not here)
W, H = 3840, 2160
ROOMS, LOOKS = {}, {}
EYE, AT, FOV = (0.0, -7.6, 1.9), (0.0, 5.0, 1.75), 46.0


def room(**look):
    def keep(fn):
        ROOMS[fn.__name__], LOOKS[fn.__name__] = fn, look
        return fn
    return keep


# ── What rooms have ──────────────────────────────────────────────────────────

def beam(s, x, y, z, r, deep, colour, power=0.10, top=0.16, tilt=None):
    """Light standing in the air under a lamp."""
    s.turned(paint("Beam|%.3g|%.4g|%.4g|%s" % (power, z, deep, colour)), x, y, z, [(top, 0), (r * 0.6 + top * 0.4, -deep * 0.6), (r, -deep)], 40, tilt)


def pendant(s, x, y, z, colour="ffb060", power=90, up=4.6, shade="2c3038", k=1.0, air=0.10):
    """A tin lamp on its cord."""
    s.tube(S("plaster", "18181c"), [(x, y, up), (x, y, z + 0.3 * k)], 0.012, 5)
    s.turned(S("plates", shade), x, y, z, [(0.03 * k, 0.34 * k), (0.07 * k, 0.32 * k), (0.08 * k, 0.22 * k), (0.20 * k, 0.16 * k), (0.36 * k, 0.0), (0.345 * k, 0.0), (0.18 * k, 0.14 * k)], 28)
    s.turned(Glow(colour, 5.0), x, y, z + 0.02 * k, [(0, -0.05 * k), (0.06 * k, -0.01 * k), (0.07 * k, 0.05 * k), (0.03 * k, 0.12 * k)], 14)
    s.lamp(x, y, z - 0.10 * k, colour, power, 0.10, 0)
    if air:
        beam(s, x, y, z, 1.15 * k * min(2.0, z / 1.5), z * 0.96, colour, air, 0.34 * k)


def bulbs(s, a, b, sag=0.4, n=9, colour="ffb060", power=9):
    """A string of them."""
    a, b = Vector(a), Vector(b)
    s.cable(a, b, sag, 0.010, S("plaster", "18181c"))
    for i in range(n):
        t = (i + 0.5) / n
        p = a.lerp(b, t) - Vector((0, 0, sag * 4 * t * (1 - t)))
        s.turned(S("plaster", "18181c"), *p, [(0.018, 0.0), (0.02, -0.05)], 8)
        s.turned(Glow(colour, 4.5), p.x, p.y, p.z - 0.05, [(0.016, 0), (0.036, -0.04), (0.034, -0.07), (0, -0.095)], 12)
        if power:
            s.lamp(p.x, p.y - 0.05, p.z - 0.16, colour, power, 0.05, 0)


def words(s, colour, line, q, size, power=60, strength=2.6, thick=0.014, back=None):
    """In neon, on a wall (q faces -Y)."""
    text(s, Glow(colour, strength), line, q @ T(0, -0.07, 0), size, 0.02, None, thick)
    text(s, S("plates", "2c2c34"), line, q @ T(0, -0.03, 0), size, 0.02, None, thick * 0.8)
    if back:
        slab(s, S("plates", back), q, len(line) * size * 0.56 + 0.3, 0.05, size * 1.5, (0, 0.0, 0))
    p = q @ Vector((0, -0.6, 0))
    s.lamp(p.x, p.y, p.z, colour, power, 0.3, 0)


def line(s, colour, pts, power=40, strength=2.6, r=0.022, reach=0.35):
    """A neon tube, and the light it throws."""
    s.neon(colour, pts, r, strength)
    a, b = Vector(pts[0]), Vector(pts[-1])
    n = max(1, int((b - a).length / 1.6))
    for i in range(n):
        p = a.lerp(b, (i + 0.5) / n)
        s.lamp(p.x - math.copysign(reach, p.x) * (abs(p.x) > 1), p.y - reach, p.z, colour, power / n, 0.25, 0)


def city(s, y, seed=0, x0=-34, x1=34, low=2, high=24, n=80):
    """The town outside a window."""
    r = random.Random(seed)
    s.skyline(y + 4, y + 26, x0, x1, low, high, "4a4860", 30, -18)
    for i in range(n):
        x, d = r.uniform(x0, x1), r.uniform(y + 2, y + 14)
        h, z = r.uniform(1.0, 5.0), r.uniform(-6, high * 0.7)
        s.box(Glow(r.choice(["ff2a9a", "8a3cff", "28c8ff", "ff5a2a", "4060ff", "28e0c0"]), r.uniform(0.8, 2.4)), x, d, z, r.choice([0.14, 0.2, 0.7]), 0.1, h, bevel=0)
    for i in range(12):
        x, d, z = r.uniform(x0, x1), r.uniform(y + 2, y + 9), r.uniform(-3, high * 0.6)
        c = r.choice(["ff2a9a", "28c8ff", "ffb040"])
        s.box(S("plates", "20202a"), x, d, z, 2.6, 0.2, 1.3, bevel=0)
        for k in range(3):
            s.box(Glow(c, 1.8), x + r.uniform(-0.3, 0.3), d - 0.14, z + 0.22 + 0.36 * k, r.uniform(0.9, 2.1), 0.04, 0.14, bevel=0)


def pane(s, q, w, h, across=3, up=2, tint="3a3640", glass=False):
    """A factory window's iron, standing on q's origin."""
    m = S("plates", tint)
    for i in range(across + 1):
        slab(s, m, q, 0.09 if i in (0, across) else 0.05, 0.12, h, (-w / 2 + w * i / across, 0, h / 2))
    for i in range(up + 1):
        slab(s, m, q, w + 0.09, 0.12, 0.09 if i in (0, up) else 0.05, (0, 0, h * i / up))
    if glass:
        slab(s, paint("Glass|a8b8d8"), q, w, 0.012, h, (0, 0.03, h / 2))


def shell(s, floor, back, side, w=6.6, y=7.0, h=4.6, holes=(), beams="3a3438", left=(), right=()):
    """Floor, three walls (openings along each, from its left end), beams and pipes over it."""
    s.ground(floor, -w - 1, -10, w + 1, y + 0.4, 0)
    s.wall(back, -w, y, w, y, h, 0.3, 0, holes)
    s.wall(side, -w, -10, -w, y, h, 0.3, 0, left)
    s.wall(side, w, y, w, -10, h, 0.3, 0, right)
    s.box(S("concrete", "2c2a30"), 0, (y - 10) / 2, h, 2 * w, y + 10, 0.2, 0, 0)
    for i in range(6):
        s.box(S("planks", beams), 0, y - 1.2 - 2.4 * i, h - 0.26, 2 * w, 0.22, 0.26, 0, 0.01)
    for x, z, r_ in ((-w + 0.5, h - 0.45, 0.09), (-w + 0.8, h - 0.42, 0.05), (w - 0.55, h - 0.5, 0.11)):
        s.pipe(S("plates", "6c6460"), [(x, y - 0.1, z), (x, -9, z)], r_)
    for x in (-w + 0.16, w - 0.16):
        s.box(S("planks", "4a3a34"), x, (y - 10) / 2, 0, 0.06, y + 10, 0.22, 0, 0)
    s.box(S("planks", "4a3a34"), 0, y - 0.18, 0, 2 * w, 0.06, 0.22, 0, 0)


def busy(s, w, y, h, seed=0, duct=0, fine=False, gaps=()):
    """What gathers in a room: wires overhead, a duct (duct: which side), switchgear and grilles on the side walls, and along their feet whatever
    was put down and not picked up. gaps: (side, y0, y1) with a window or something else there. fine: a better class of room."""
    r = random.Random(seed)
    free = lambda sx, at: not any(g[0] == sx and g[1] <= at <= g[2] for g in gaps)      # noqa: E731
    for i in range(3 if fine else 7):
        a, b = r.uniform(-4.5, y - 1), r.uniform(-4.5, y - 1)
        s.cable((-w + 0.2, a, h - r.uniform(0.3, 0.7)), (w - 0.2, b, h - r.uniform(0.3, 0.7)), r.uniform(0.15, 0.55), r.uniform(0.008, 0.020), S("plaster", "15151a"))
    if duct:
        x, z, m = duct * (w - 1.55), h - 0.62, S("plates", "8a8c94")
        s.pipe(m, [(x, y - 0.1, z), (x, -7, z)], 0.27)
        for i in range(8):
            s.ring(S("plates", "5c5e66"), x, y - 1.0 - 1.4 * i, z, 0.275, 0.022, RX(HALF), 30)
            if i % 2:
                s.tube(S("plates", "5c5e66"), [(x - 0.29, y - 1.2 - 1.4 * i, h), (x - 0.29, y - 1.2 - 1.4 * i, z), (x, y - 1.2 - 1.4 * i, z - 0.29), (x + 0.29, y - 1.2 - 1.4 * i, z), (x + 0.29, y - 1.2 - 1.4 * i, h)], 0.012, 6, 22)
        for a in (2.6, -1.6):
            vent(s, T(x, a, z - 0.28) @ RX(-HALF), 0.42, 0.7)
    for sx, wall_ in ((-1, wallL), (1, wallR)):
        for i in range(5):
            at = -3.6 + 2.1 * i + r.uniform(-0.5, 0.5)
            if not free(sx, at):
                continue
            k = r.random()
            if fine:                                                         # a lamp in a bracket, a picture
                q = wall_(sx * (w - 0.17), at, 2.6)
                if i % 2:
                    s.tube(S("brass", "c8a868"), [q @ Vector(p) for p in ((0, 0, -0.10), (0, -0.16, -0.12), (0, -0.20, 0.0))], 0.014, 8, 10)
                    s.turned(S("brass", "c8a868"), 0, 0, 0, [(0, 0.03), (0.07, 0.02), (0.08, 0)], 18, q @ T(0, 0, -0.10) @ RX(HALF))
                    p = q @ Vector((0, -0.20, 0.02))
                    s.turned(Glow("ffb868", 3.2), p.x, p.y, p.z, [(0.05, 0), (0.075, 0.08), (0.06, 0.20), (0.0, 0.20)], 18)
                    p = q @ Vector((0, -0.42, 0.2))
                    s.lamp(p.x, p.y, p.z, "ffa850", 34, 0.10, 0)
                else:
                    pw, ph = r.uniform(0.9, 1.3), r.uniform(0.7, 1.1)
                    slab(s, S("canvas", r.choice(["2c3c4a", "4a3028", "34403a", "3c2c4a"])), q, pw, 0.02, ph)
                    for a, b, c, d in ((0, ph / 2, pw + 0.14, 0.09), (0, -ph / 2, pw + 0.14, 0.09), (pw / 2, 0, 0.09, ph + 0.14), (-pw / 2, 0, 0.09, ph + 0.14)):
                        slab(s, S("brass", "b89860"), q, c, 0.06, d, (a, -0.02, b))
            elif k < 0.55:
                q = wall_(sx * (w - 0.17), at, r.uniform(1.5, 2.1))
                fusebox(s, q, r.uniform(0.9, 1.4))
                for dx in (-0.1, 0.05, 0.13)[:r.randint(1, 3)]:
                    s.tube(S("plates", "5c5c60"), [q @ Vector((dx, -0.05, 0.3)), q @ Vector((dx, -0.05, h - 2.6))], 0.018, 7)
            else:
                vent(s, wall_(sx * (w - 0.17), at, h - 1.1), r.uniform(0.6, 1.0), 0.5)
        for i in range(0 if fine else 10):
            at = r.uniform(-4.0, y - 0.6)
            x = sx * (w - r.uniform(0.5, 1.0))
            if not free(sx, at):
                continue
            k = r.random()
            if k < 0.35:
                cartons(s, [(x, at)])
            elif k < 0.6:
                bottle(s, x, at, 0, r.choice(["2c5030", "6a3a14", "c8b890"]), r.random() < 0.4, 1.2)
            elif k < 0.8:
                s.box(S("planks", "8a6c50"), x, at, 0, r.uniform(0.3, 0.55), r.uniform(0.3, 0.5), r.uniform(0.2, 0.4), r.uniform(-0.4, 0.4), 0.012)
            else:
                cans(s, [(x + r.uniform(-0.2, 0.2), at + r.uniform(-0.2, 0.2)) for _ in range(3)])


def round_hole(s, m, x0, x1, z0, z1, y, cx, cz, r, n=64):
    """A wall facing -Y with a round opening."""
    rim, out = [], []
    for i in range(n):
        a = TAU * i / n
        d = Vector((math.cos(a), math.sin(a)))
        t = min((x1 - cx) / d.x if d.x > 1e-6 else (x0 - cx) / d.x if d.x < -1e-6 else 1e9, (z1 - cz) / d.y if d.y > 1e-6 else (z0 - cz) / d.y if d.y < -1e-6 else 1e9)
        rim.append(Vector((cx + d.x * r, y, cz + d.y * r)))
        out.append(Vector((cx + d.x * t, y, cz + d.y * t)))
    grid(s, m, [[a.lerp(b, k / 6) for a, b in zip(rim, out)] for k in range(7)], False, True)
    for x in (x0, x1):                                                       # (its corners: the ring's outline cuts them off)
        for z in (z0, z1):
            slab(s, m, T(x, y + 0.02, z), 1.2, 0.02, 1.2, (-math.copysign(0.6, x), 0, 0.6 if z == z0 else -0.6))


def case(s, x, y, z, turn=0.0, tint="34343e", colour=None, k=1.0, ajar=1.95, power=14):
    """A hard case; open, what's in it lights the lid."""
    q = T(x, y, z) @ RZ(turn) @ Matrix.Scale(k, 4)
    m, e = S("plates", tint), S("plates", "8c8c98")
    slab(s, m, q, 0.90, 0.56, 0.20, (0, 0, 0.10))
    for i in range(3):
        slab(s, m, q, 0.05, 0.60, 0.22, (-0.26 + 0.26 * i, 0, 0.10))
    for sx in (-1, 1):
        for sy in (-1, 1):
            slab(s, e, q, 0.08, 0.08, 0.22, (sx * 0.42, sy * 0.25, 0.10))
        slab(s, e, q, 0.07, 0.03, 0.09, (sx * 0.26, -0.295, 0.18))
    s.tube(S("plaster", "18181c"), [q @ Vector(p) for p in ((-0.11, -0.30, 0.12), (-0.09, -0.36, 0.12), (0.09, -0.36, 0.12), (0.11, -0.30, 0.12))], 0.014 * k, 6)
    lid = q @ T(0, 0.28, 0.20) @ RX(-ajar if colour else 0.0)
    slab(s, m, lid, 0.90, 0.56, 0.09, (0, -0.28, 0.05))
    for sx in (-1, 1):
        for sy in (0, 1):
            slab(s, e, lid, 0.08, 0.08, 0.10, (sx * 0.42, -0.03 - 0.5 * sy, 0.05))
    if colour:
        slab(s, S("canvas", "141018"), q, 0.80, 0.46, 0.01, (0, 0, 0.202))
        slab(s, Glow(colour, 0.35), lid, 0.78, 0.44, 0.006, (0, -0.28, -0.001))
        r = random.Random(x * 7 + y)
        for i in range(7):
            for j in range(2):
                for l in range(r.randint(1, 3)):
                    b = q @ T(-0.33 + 0.11 * i, -0.11 + 0.22 * j, 0.222 + 0.042 * l) @ RZ(r.uniform(-0.08, 0.08))
                    slab(s, S("plates", "3c2c54"), b, 0.095, 0.20, 0.038)
                    slab(s, Glow(colour, 1.7), b, 0.055, 0.150, 0.004, (0, 0, 0.019))
        p = q @ Vector((0, -0.10, 0.62))
        s.lamp(p.x, p.y, p.z, colour, power * k, 0.14, 0)


def rack(s, q, w, rows, step=0.62, deep=0.62, tint="4a4850"):
    """Steel shelving, its back to q's +Y. -> where each shelf's top is"""
    m = S("plates", tint)
    for sx in (-1, 1):
        for sy in (-1, 1):
            slab(s, m, q, 0.05, 0.05, rows * step + 0.25, (sx * w / 2, sy * deep / 2, (rows * step + 0.25) / 2))
        slab(s, m, q @ T(sx * w / 2, 0, rows * step * 0.5) @ RX(0.5), 0.015, 0.03, rows * step)
    tops = []
    for j in range(rows):
        z = 0.14 + step * j
        slab(s, m, q, w, deep, 0.035, (0, 0, z))
        slab(s, m, q, w, 0.025, 0.07, (0, -deep / 2, z))
        tops.append(z + 0.018)
    return tops


def locker(s, q, tint, seed=0, ajar=0.0):
    r = random.Random(seed)
    m, d = S("plates", tint), S("canvas", "0a0a0c")
    slab(s, m, q, 0.46, 0.5, 0.06, (0, 0.25, 0.03))
    for a, b, c, w, dd, h in ((-0.215, 0.25, 1.0, 0.03, 0.5, 2.0), (0.215, 0.25, 1.0, 0.03, 0.5, 2.0), (0, 0.25, 1.985, 0.46, 0.5, 0.03), (0, 0.49, 1.0, 0.46, 0.02, 2.0), (0, 0.25, 1.62, 0.44, 0.46, 0.02)):
        slab(s, m, q, w, dd, h, (a, b, c))
    if ajar:
        slab(s, S("canvas", r.choice(["8a2c2c", "2c3c6a", "c8b070"])), q @ T(0, 0.22, 1.14) @ RY(r.uniform(-0.08, 0.08)), 0.30, 0.10, 0.80)
        s.lamp(*(q @ Vector((0, 0.12, 1.80))), "ffb868", 5, 0.05, 0)
    p = q @ T(-0.21, -0.005, 0) @ RZ(-ajar)
    slab(s, m, p, 0.42, 0.022, 1.88, (0.21, 0, 1.02))
    slab(s, m, p, 0.36, 0.012, 1.0, (0.21, -0.014, 0.92))
    for z in (1.60, 0.30):
        for i in range(6):
            slab(s, d, p, 0.20, 0.006, 0.012, (0.21, -0.014, z + 0.036 * i))
    slab(s, S("plates", "a0a0a4"), p, 0.03, 0.03, 0.12, (0.37, -0.022, 1.12))
    if r.random() < 0.45:
        slab(s, S("plaster", r.choice(["d8c8a0", "b03028", "3a80a8", "d8a030", "c04890"])), p @ T(0.2, -0.022, r.uniform(0.75, 1.40)) @ RY(r.uniform(-0.3, 0.3)), r.uniform(0.12, 0.22), 0.004, r.uniform(0.10, 0.26))


def glove(s, x, y, z, turn=0.0, tint="a82028", k=1.0, tilt=0.0):
    q = T(x, y, z) @ RZ(turn) @ RX(tilt) @ Matrix.Scale(k, 4)
    m = S("canvas", tint)
    ball = [(0, -0.12), (0.06, -0.112), (0.105, -0.06), (0.125, 0.0), (0.115, 0.07), (0.07, 0.125), (0, 0.145)]
    s.turned(m, 0, 0, 0, ball, 24, q @ T(0, -0.02, 0) @ RX(HALF) @ Matrix.Diagonal((1.0, 0.86, 1.15, 1)))
    s.turned(m, 0, 0, 0, [(a * 0.42, b * 0.62) for a, b in ball], 16, q @ T(0.105, -0.03, 0.03) @ RZ(0.35) @ RX(HALF))
    s.turned(m, 0, 0, 0, [(0.078, 0), (0.082, 0.05), (0.088, 0.14), (0.076, 0.16)], 22, q @ T(0, 0.08, 0) @ RX(-HALF))
    s.turned(S("plaster", "d8d0c0"), 0, 0, 0, [(0.089, 0.055), (0.092, 0.06), (0.095, 0.115), (0.09, 0.12)], 22, q @ T(0, 0.08, 0) @ RX(-HALF))


def bench(s, x, y, w, turn=0.0, tint="8a5c3c"):
    q = T(x, y, 0) @ RZ(turn)
    for i in range(3):
        slab(s, S("planks", tint), q, w, 0.13, 0.05, (0, -0.15 + 0.15 * i, 0.47))
    for sx in (-1, 1):
        s.tube(S("plates", "5a5a60"), [q @ Vector(p) for p in ((sx * w * 0.42, -0.20, 0), (sx * w * 0.42, -0.16, 0.44), (sx * w * 0.42, 0.16, 0.44), (sx * w * 0.42, 0.20, 0))], 0.024, 8)


def cup(s, x, y, z, h, metal, handles=True):
    """A trophy."""
    k = h / 1.0
    s.box(S("marble", "2c2830"), x, y, z, 0.42 * k, 0.42 * k, 0.16 * k, 0, 0.012)
    z += 0.16 * k
    s.turned(S("brass", metal), x, y, z, [(a * k, b * k) for a, b in ((0.0, 0), (0.17, 0.0), (0.17, 0.03), (0.09, 0.07), (0.04, 0.13), (0.035, 0.24), (0.07, 0.27), (0.07, 0.30), (0.05, 0.32), (0.14, 0.38), (0.21, 0.50), (0.245, 0.68), (0.25, 0.80),
                                                                     (0.27, 0.82), (0.27, 0.84), (0.23, 0.84), (0.20, 0.60), (0.0, 0.42))], 36)
    for sx in (-1, 1) if handles else ():
        s.tube(S("brass", metal), [(x + sx * a * k, y, z + b * k) for a, b in ((0.24, 0.76), (0.36, 0.78), (0.40, 0.66), (0.34, 0.52), (0.18, 0.44))], 0.020 * k, 8, 20)


def chair(s, x, y, turn, tint="5a1c24", tall=1.35):
    """High-backed, buttoned."""
    q, wood, soft = T(x, y, 0) @ RZ(turn), S("planks", "4a2c20"), S("canvas", tint)
    for sx in (-1, 1):
        for sy, h in ((-0.24, 0.46), (0.26, tall)):
            slab(s, wood, q, 0.06, 0.06, h, (sx * 0.27, sy, h / 2))
        slab(s, wood, q, 0.05, 0.5, 0.045, (sx * 0.29, 0.0, 0.70))
        slab(s, wood, q, 0.045, 0.045, 0.24, (sx * 0.29, -0.22, 0.58))
    slab(s, soft, q, 0.54, 0.52, 0.10, (0, 0, 0.47))
    slab(s, soft, q, 0.48, 0.09, tall - 0.66, (0, 0.24, 0.58 + (tall - 0.62) / 2))
    slab(s, wood, q, 0.62, 0.08, 0.09, (0, 0.26, tall))
    for i in range(3):
        for j in range(4):
            s.turned(S("brass", "c8a868"), 0, 0, 0, [(0, 0.014), (0.014, 0.0)], 8, q @ T(-0.15 + 0.15 * i, 0.193, 0.72 + 0.14 * j) @ RX(HALF))


def envelope(s, q, k=1.0, tint="d8ccb0", seal="a82028"):
    m = S("plaster", tint)
    slab(s, m, q, 0.23 * k, 0.15 * k, 0.006 * k)
    for sx in (-1, 1):
        s.tube(S("plaster", "9a8c70"), [q @ Vector((sx * 0.112 * k, 0.07 * k, 0.004 * k)), q @ Vector((0, -0.01 * k, 0.005 * k))], 0.0016 * k, 4)
    s.turned(S("plaster", seal), 0, 0, 0, [(0.019 * k, 0.0), (0.017 * k, 0.005 * k), (0, 0.005 * k)], 12, q @ T(0, -0.008 * k, 0.003 * k))


def desk_lamp(s, x, y, z, turn=0.0, colour="ffb060", power=30, tint="2c4a3c"):
    q, b = T(x, y, z) @ RZ(turn), S("brass", "b89860")
    s.turned(b, x, y, z, [(0, 0.04), (0.10, 0.03), (0.12, 0.0)], 24)
    s.tube(b, [q @ Vector(p) for p in ((0, 0, 0.02), (0, 0.04, 0.24), (0, 0.0, 0.42), (0, -0.12, 0.46))], 0.012, 8, 16)
    p = q @ T(0, -0.16, 0.44) @ RY(HALF)
    s.turned(paint("S|tiles|" + tint), 0, 0, 0, [(0.0, -0.20), (0.055, -0.20), (0.085, -0.17), (0.085, 0.17), (0.055, 0.20), (0, 0.20)], 20, p @ Matrix.Diagonal((0.7, 1, 1, 1)))
    slab(s, Glow(colour, 5.0), q, 0.30, 0.07, 0.01, (0, -0.16, 0.382))
    c = q @ Vector((0, -0.18, 0.30))
    s.lamp(c.x, c.y, c.z, colour, power, 0.08, 0)


# ── The rooms ────────────────────────────────────────────────────────────────

@room(sky=0.05, fill=("8060d0", 130), wet=0.55, exposure=1.7, glow=1.8, rich=1.25, edge=0.25, rims=("8a40ff", "ff8a40", 90))
def contraband(s):
    """The strongroom, its door open."""
    s.ground(S("tiles", "6c6878"), -8, -10, 8, 7.2, 0)
    wall, steel, dark = S("plates", "6a6878"), S("plates", "9c9ca8"), S("plates", "3c3a46")
    round_hole(s, wall, -6.6, 6.6, 0, 4.8, 7.0, 0, 2.15, 1.72)
    for x in (-6.6, 6.6):
        s.wall(S("blocks", "5c5866"), x, -10 if x < 0 else 7, x, 7 if x < 0 else -10, 4.8, 0.3)
    s.box(S("concrete", "2c2a30"), 0, -1.5, 4.8, 13.2, 17, 0.2, 0, 0)
    for i in range(6):
        s.box(dark, 0, 5.8 - 2.4 * i, 4.5, 13.2, 0.26, 0.3, 0, 0.01)
    for i in range(12):                                                      # riveted plates
        x = -6.05 + 1.1 * i
        if abs(x) > 2.3:
            s.box(dark, x, 6.95, 0, 0.07, 0.06, 4.8, 0, 0)
            for k in range(14):
                s.turned(steel, 0, 0, 0, [(0, 0.02), (0.02, 0.01), (0.024, 0)], 8, T(x, 6.915, 0.2 + 0.33 * k) @ RX(HALF))
    # The way in: a ring of steel, the vault behind it
    ring = T(0, 6.9, 2.15) @ RX(HALF)
    s.turned(steel, 0, 0, 0, [(1.66, -1.2), (1.66, 0.22), (1.72, 0.30), (1.98, 0.30), (2.06, 0.22), (2.10, 0.0)], 72, ring)
    for i in range(24):
        a = TAU * i / 24
        s.turned(dark, 0, 0, 0, [(0.045, 0), (0.045, 0.05), (0.03, 0.06), (0, 0.06)], 10, ring @ T(1.88 * math.cos(a), 1.88 * math.sin(a), 0.29))
    s.box(S("tiles", "4a4654"), 0, 9.6, 0.28, 6, 4.4, 0.1, 0, 0)
    s.wall(S("plates", "4c4a58"), -3.0, 12.0, 3.0, 12.0, 4.6, 0.2)
    for x in (-3, 3):
        s.wall(S("plates", "4c4a58"), x, 7.2 if x > 0 else 12, x, 12 if x > 0 else 7.2, 4.6, 0.2)
    for q in (T(0, 11.5, 0.35), wallL(-2.55, 9.6, 0.35), wallR(2.55, 9.6, 0.35)):
        for j, z in enumerate(rack(s, q, 4.0, 5, 0.7, 0.6, "6c6a78")):
            for i in range(9):
                for l in range(s.r.randint(1, 4)):
                    b = q @ T(-1.75 + 0.44 * i, 0, z + 0.03 + 0.065 * l) @ RZ(s.r.uniform(-0.06, 0.06))
                    slab(s, S("plates", "3c2c54"), b, 0.38, 0.36, 0.058)
                    slab(s, Glow("a03cff", 1.8), b, 0.30, 0.004, 0.026, (0, -0.181, 0))
    s.lamp(0, 9.4, 3.2, "a040ff", 420, 0.4, 0)
    s.lamp(0, 7.6, 2.6, "c070ff", 90, 0.3, 0)
    s.lamp(-0.6, 3.6, 3.6, "d8c8ff", 40, 0.4, 0)
    # Its door, swung back
    d = T(-2.16, 6.55, 2.15) @ RZ(-1.02) @ T(1.72, 0, 0) @ RX(HALF)
    s.turned(steel, 0, 0, 0, [(0, -0.30), (1.36, -0.30), (1.44, -0.24), (1.50, 0.0), (1.70, 0.02), (1.72, 0.16), (1.66, 0.22), (1.2, 0.24), (1.15, 0.28), (0, 0.28)], 64, d)
    for i in range(16):
        a = TAU * i / 16
        s.tube(S("plates", "c0c0c8"), [d @ Vector((1.30 * math.cos(a), 1.30 * math.sin(a), -0.14)), d @ Vector((1.66 * math.cos(a), 1.66 * math.sin(a), -0.14))], 0.055, 12)
        s.tube(dark, [d @ Vector((0.42 * math.cos(a), 0.42 * math.sin(a), -0.33)), d @ Vector((1.2 * math.cos(a), 1.2 * math.sin(a), -0.33))], 0.022, 7)
    s.turned(dark, 0, 0, 0, [(0, -0.42), (0.42, -0.42), (0.46, -0.36), (0.46, -0.28)], 36, d)
    s.ring(S("brass", "c8b080"), *(d @ Vector((0, 0, -0.42))), 0.30, 0.03, RZ(-1.02), 40)
    # Shelves of it down both sides, cases everywhere
    for x, turn, wall_ in ((-6.05, HALF, wallL), (6.05, -HALF, wallR)):
        for y in (-3.4, -0.4, 2.6, 5.4):
            q = wall_(x, y, 0)
            for j, z in enumerate(rack(s, q, 2.7, 5)):
                at = -1.0
                while at < 1.05:
                    p = q @ Vector((at, 0, z))
                    w = s.r.random()
                    if w < 0.34:
                        case(s, p.x, p.y, p.z, turn + s.r.uniform(-0.08, 0.08), s.r.choice(["34343e", "3c3448", "2c3438"]), "a03cff" if s.r.random() < 0.55 else None, 0.72, 1.5, 9)
                        at += 0.86
                    elif w < 0.75:
                        s.box(S("plates", s.r.choice(["4a4654", "3a4450", "54402c"])), p.x, p.y, p.z, 0.5, 0.5, s.r.uniform(0.22, 0.42), turn + s.r.uniform(-0.1, 0.1), 0.012)
                        at += 0.66
                    else:
                        s.box(S("planks", "8a6c50"), p.x, p.y, p.z, 0.46, 0.46, 0.36, turn + s.r.uniform(-0.15, 0.15), 0.01)
                        at += 0.62
    for x, y, k, a in ((-3.3, 4.7, 1.0, 0.3), (3.5, 5.0, 1.0, -0.4), (4.2, 3.4, 0.8, 0.2), (-2.75, -3.3, 0.78, 0.25), (2.85, -3.35, 0.80, -0.3), (3.75, -2.6, 0.8, 0.4), (-3.8, -2.5, 0.75, -0.2)):
        s.crate(x, y, 0, k, a, "8a7058")
    case(s, 2.75, -3.4, 0.80, -0.32, "3a3648", "a03cff", 0.95, 1.9, 40)
    case(s, -2.72, -3.32, 0.78, 0.30, "34343e", None, 0.92)
    case(s, -2.70, -3.30, 1.02, 0.42, "3c3448", "a03cff", 0.86, 1.9, 36)
    case(s, 3.7, -2.6, 0.8, 0.1, "2c3438", "a03cff", 0.85, 1.8, 26)
    busy(s, 6.6, 7.0, 4.8, 3, 0, False, [(-1, -9, 9), (1, -9, 9)])
    case(s, -3.3, 4.65, 1.0, 0.3, "34343e", "a03cff", 1.0, 1.9, 26)
    case(s, 3.5, 5.0, 1.0, -0.4, "34343e", "a03cff", 1.0, 1.8, 26)
    for x, y, k in ((-1.9, 5.3, 0.9), (2.3, 6.0, 0.85), (1.7, 5.4, 0.8)):
        case(s, x, y, 0, s.r.uniform(-0.5, 0.5), "34343e", None, k)
    pendant(s, -4.0, 1.4, 3.3, "ffb060", 70, 4.6)
    pendant(s, 4.0, 1.4, 3.3, "ffb060", 70, 4.6)
    for sx in (-1, 1):
        line(s, "8a30ff", [(sx * 6.35, -6, 4.2), (sx * 6.35, 6.6, 4.2)], 150)
        s.turned(Glow("ff3020", 3.0), sx * 2.7, 6.75, 4.05, [(0.09, 0), (0.09, 0.10), (0.05, 0.16), (0, 0.17)], 16)
        s.lamp(sx * 2.7, 6.5, 4.0, "ff3020", 24, 0.1, 0)
    slab(s, S("plaster", "c89020"), T(0, 5.0, 0.004), 4.4, 0.12, 0.002)
    paper(s, spots(s, 14, -4, -4, 4, 5, None))


@room(sky=0.06, fill=("7088b8", 110), wet=0.6, exposure=1.6, glow=1.8, rich=1.2, edge=0.25, rims=("28a0ff", "ff2a8a", 110))
def profile(s):
    """A locker room, the way out to the ring at the end of it."""
    shell(s, S("tiles", "7c8488"), S("tiles", "8c9c98"), S("brick", "8a807c"), 5.6, 7.0, 4.4, [(4.15, 0, 2.9, 3.1)])
    for sx, q in ((-1, wallL), (1, wallR)):
        for i in range(22):
            y = -4.0 + 0.47 * i
            if sx > 0 and 9 < i < 12:
                continue
            locker(s, q(sx * 5.42, y, 0.10) @ T(0, -0.5, 0), s.r.choice(["5c7078", "5c7078", "54686c", "7a4a44"]), i * 3 + (sx > 0) * 50, s.r.uniform(0.7, 1.9) if i in ((5, 13, 18) if sx < 0 else (3, 14, 19)) else 0.0)
        s.box(S("concrete", "5a5a60"), sx * 5.15, 1.2, 0, 0.6, 10.6, 0.10, 0, 0.01)
        for i in range(9):                                                   # what's been left on top
            if s.r.random() < 0.75:
                s.box(S("canvas", s.r.choice(["2c3448", "4a2c2c", "3c3c30", "54503c"])), sx * 5.15, -3.2 + 1.1 * i, 2.1, 0.4, s.r.uniform(0.5, 0.8), s.r.uniform(0.2, 0.34), s.r.uniform(-0.1, 0.1), 0.06)
    # The ring through the doorway, lit
    s.box(S("plates", "4c4c54"), -1.5, 6.9, 0, 0.14, 0.4, 3.2, 0, 0.01)
    s.box(S("plates", "4c4c54"), 1.5, 6.9, 0, 0.14, 0.4, 3.2, 0, 0.01)
    s.box(S("plates", "4c4c54"), 0, 6.9, 3.1, 3.1, 0.4, 0.16, 0, 0.01)
    s.ground(S("concrete", "5a5460"), -9, 7, 9, 22, 0)
    s.box(S("canvas", "c8c0b8"), 0, 13.5, 0, 5.2, 5.2, 0.9, 0, 0.03)
    for x in (-2.45, 2.45):
        for y in (11.05, 15.95):
            s.tube(S("plates", "c03028"), [(x, y, 0.9), (x, y, 2.3)], 0.07, 10)
    for k in range(3):
        for a, b in (((-2.45, 11.05), (2.45, 11.05)), ((-2.45, 15.95), (2.45, 15.95)), ((-2.45, 11.05), (-2.45, 15.95)), ((2.45, 11.05), (2.45, 15.95))):
            s.tube(S("canvas", ["d8d0c8", "c03028", "3050a0"][k]), [(*a, 1.3 + 0.38 * k), (*b, 1.3 + 0.38 * k)], 0.03, 8)
    s.wall(S("brick", "4a3c48"), -9, 21, 9, 21, 7, 0.3)
    for x, c in ((-1.6, "ff80c0"), (0.0, "ffe0b0"), (1.6, "80c0ff")):
        beam(s, x, 13.2, 6.2, 1.5, 5.2, c, 0.10, 0.2)
        s.lamp(x, 13.2, 6.0, c, 500, 0.3, 0)
    s.lamp(0, 9.0, 2.6, "ff50a0", 150, 0.5, 0)
    words(s, "ff2a70", "LAST ONE STANDING", T(0, 6.82, 3.72), 0.46, 60)
    # Bench, gloves, wraps, a belt won somewhere
    bench(s, -1.7, 1.5, 3.0, HALF + 0.03)
    bench(s, 2.1, 3.0, 3.0, HALF - 0.05)
    bench(s, 2.75, -3.75, 2.6, 0.12)
    glove(s, 2.10, -3.72, 0.61, 0.5, "b02028", 1.05)
    glove(s, 2.46, -3.80, 0.61, -0.35, "b02028", 1.05)
    glove(s, -1.74, 0.6, 0.61, 0.2)
    q = T(3.25, -3.72, 0.51) @ RZ(0.2)
    grid(s, S("canvas", "241c1c"), [[q @ Vector((-0.55 + 1.1 * i / 24, -0.09 + 0.18 * j, 0.012 + 0.05 * math.sin(i * 0.26) ** 2)) for i in range(25)] for j in range(2)])
    for dx, r_ in ((0, 0.15), (-0.29, 0.085), (0.29, 0.085)):
        s.turned(S("brass", "d8b860"), 0, 0, 0, [(0, 0.028), (r_ * 0.5, 0.026), (r_ * 0.55, 0.016), (r_ * 0.9, 0.014), (r_, 0.0)], 28, q @ T(dx, 0, 0.055))
    s.turned(S("plaster", "d8d0c0"), 2.80, -3.86, 0.50, [(0, 0.06), (0.05, 0.06), (0.05, 0), (0, 0)], 18)
    bottle(s, 1.72, -3.6, 0.50, "30406a", False, 1.1)
    cloth(s, S("canvas", "c8c0b8"), T(-1.62, 2.55, 0.52) @ RZ(HALF), 0.6, 0.40, 2, 0.03, 0, 0, 2, 12, 8)
    # Heavy bags on their chains
    for x, y, t in ((3.35, 0.6, "6a2420"), (-3.4, 3.7, "3a3430")):
        for a in range(4):
            c, d_ = math.cos(TAU * a / 4 + 0.6), math.sin(TAU * a / 4 + 0.6)
            chain(s, (x, y, 2.62), (x + 0.17 * c, y + 0.17 * d_, 2.26), 0.0, None, 0.6)
        chain(s, (x, y, 4.3), (x, y, 2.62), 0.0)
        s.turned(S("canvas", t), x, y, 0.92, [(0, 0), (0.17, 0.0), (0.205, 0.06), (0.21, 0.6), (0.20, 1.28), (0.17, 1.34), (0, 1.34)], 30)
        for z in (1.25, 1.95):
            s.turned(S("plaster", "c8c0b0"), x, y, z, [(0.212, 0), (0.216, 0.01), (0.216, 0.09), (0.212, 0.10)], 30)
    for i, (x, z) in enumerate(((-3.9, 2.2), (-3.2, 2.35), (-2.5, 2.15), (2.5, 2.3), (3.2, 2.2), (3.9, 2.35))):
        poster(s, T(x, 6.83, z) @ RY(0.05 * (i % 3 - 1)), 1.05, i + 2)
    for x, y in ((-2.4, 4.4), (2.4, 4.4), (-2.6, -0.6), (2.6, -1.2)):
        pendant(s, x, y, 3.25, "ffc080" if x < 0 else "c8e0ff", 60, 4.3, "3c4448", 0.9, 0.07)
    line(s, "28b0ff", [(-5.2, -5, 3.75), (-5.2, 6.6, 3.75)], 120)
    line(s, "ff2a9a", [(5.2, -5, 3.75), (5.2, 6.6, 3.75)], 120)
    vent(s, T(-4.6, 6.83, 3.7), 0.9, 0.5)
    paper(s, spots(s, 12, -3, -4, 3, 6, None))
    busy(s, 5.6, 7.0, 4.4, 5, 1, False, [(-1, -9, 9), (1, -9, 9)])
    for i, (x, y, k, c) in enumerate(((-2.55, -3.25, 1.0, "2c2c34"), (-2.35, -3.0, 0.8, "8a2424"), (-3.0, -2.9, 1.1, "2c2c34"))):      # kettlebells
        s.turned(S("plates", c), x, y, 0, [(0, 0), (0.09 * k, 0), (0.13 * k, 0.05 * k), (0.145 * k, 0.13 * k), (0.11 * k, 0.22 * k), (0.05 * k, 0.26 * k), (0, 0.26 * k)], 26)
        s.tube(S("plates", c), [(x - 0.075 * k, y, 0.20 * k), (x - 0.09 * k, y, 0.32 * k), (x, y, 0.37 * k), (x + 0.09 * k, y, 0.32 * k), (x + 0.075 * k, y, 0.20 * k)], 0.022 * k, 9, 16)
    bar = T(-3.1, -1.9, 0.225) @ RZ(0.35) @ RY(HALF)                         # a loaded bar
    s.turned(S("plates", "a8a8b0"), 0, 0, 0, [(0.014, -1.0), (0.014, 1.0)], 10, bar)
    for sx in (-1, 1):
        for at, r_, c in ((0.62, 0.225, "8a2424"), (0.68, 0.225, "24406a"), (0.735, 0.17, "2c2c34")):
            s.turned(S("canvas", c), 0, 0, 0, [(0.03, -0.024), (r_ * 0.55, -0.018), (r_ * 0.6, -0.026), (r_, -0.026), (r_, 0.026), (r_ * 0.6, 0.026), (r_ * 0.55, 0.018), (0.03, 0.024)], 36, bar @ T(0, 0, sx * at))
    bag = T(3.35, -2.55, 0.24) @ RZ(0.3) @ RY(HALF)                          # somebody's kit
    s.turned(S("canvas", "24406a"), 0, 0, 0, [(0, -0.46), (0.17, -0.45), (0.23, -0.40), (0.25, 0), (0.23, 0.40), (0.17, 0.45), (0, 0.46)], 30, bag @ Matrix.Diagonal((0.92, 1.1, 1, 1)))
    for a in (-0.16, 0.16):
        s.tube(S("canvas", "d8c8a0"), [bag @ Vector(p) for p in ((0.05, -0.26, a), (-0.24, -0.12, a), (-0.44, 0.0, a * 0.7), (-0.24, 0.12, a), (0.05, 0.26, a))], 0.016, 6, 18)
    s.turned(S("plates", "808890"), -3.55, -3.9, 0, [(0, 0.02), (0.20, 0.0), (0.24, 0.42), (0.26, 0.42), (0.25, 0.44), (0.23, 0.40), (0.18, 0.03)], 26)          # a bucket, a towel over it
    cloth(s, S("canvas", "b84048"), T(-3.55, -4.10, 0.46), 0.42, 0.34, 1, 0.03, 0.1, 0, 5, 10, 6)


@room(sky=0.05, fill=("a060b0", 100), wet=0.35, exposure=1.5, glow=1.8, rich=1.2, edge=0.25, rims=("ff3a8a", "ff9a40", 80))
def social(s):
    """The bar everybody ends up in."""
    shell(s, S("planks", "6a4a3c"), S("planks", "5a3834"), S("brick", "7a5c58"), 6.6, 7.0, 4.4, [(9.8, 1.2, 2.6, 2.4)], "3c2824", left=[(9.6, 1.2, 4.0, 2.3)])
    city(s, 9, 3)
    pane(s, T(4.5, 7.0, 1.2), 2.6, 2.4)
    pane(s, T(-6.6, 1.6, 1.2) @ RZ(HALF), 4.0, 2.3, 4)
    s.lamp(-8.5, 1.6, 2.6, "ff3ca0", 260, 0.8, 0)
    s.lamp(5.0, 8.2, 2.6, "4080ff", 200, 0.8, 0)
    brass, wood, red = S("brass", "c8a868"), S("planks", "6a3426"), S("canvas", "8a1c28")
    # The bar: bottles with the light behind them, glasses hung over it
    for x in (-3.6, -1.2, 1.2):
        shelf(s, T(x, 6.85, 1.25), 2.1, 4, "ffa848")
        for sx in (-1.18, 1.18):
            s.box(wood, x + sx, 6.75, 0, 0.16, 0.34, 3.7, 0, 0.015)
    s.box(wood, -1.2, 6.7, 3.55, 7.6, 0.44, 0.22, 0, 0.02)
    s.box(wood, -1.2, 4.9, 0, 7.8, 0.62, 1.05, 0, 0.02)
    s.box(S("marble", "3c3038"), -1.2, 4.8, 1.05, 8.2, 0.92, 0.07, 0, 0.02)
    for i in range(9):
        s.box(brass, -4.72 + 0.88 * i, 4.575, 0.14, 0.74, 0.02, 0.78, 0, 0)
        s.box(wood, -4.72 + 0.88 * i, 4.56, 0.19, 0.64, 0.02, 0.68, 0, 0)
    s.tube(brass, [(-5.1, 4.42, 0.2), (2.7, 4.42, 0.2)], 0.028, 8)
    line(s, "ff2a9a", [(-5.0, 4.36, 1.0), (2.6, 4.36, 1.0)], 60, 2.4, 0.014)
    s.lamp(-2.6, 6.0, 2.4, "ffa848", 150, 0.6, 0)
    s.lamp(0.6, 6.0, 2.4, "ffa848", 150, 0.6, 0)
    for i in range(16):                                                      # glasses upside down on their rail
        x = -4.6 + 0.44 * i
        s.turned(paint("Glass|d8e0e8"), x, 5.4, 3.0, [(0.035, 0.12), (0.006, 0.11), (0.006, 0.02), (0.03, -0.01), (0.042, -0.07), (0.036, -0.10)], 14)
    s.box(wood, -1.2, 5.4, 3.12, 7.6, 0.3, 0.05, 0, 0.01)
    for x in (-4.4, 2.0):
        s.tube(brass, [(x, 5.4, 4.4), (x, 5.4, 3.17)], 0.018, 7)
    for i in range(3):                                                       # taps
        x = -1.5 + 0.22 * i
        s.tube(brass, [(x, 4.95, 1.12), (x, 4.95, 1.52), (x, 4.80, 1.55), (x, 4.77, 1.48)], 0.02, 8, 14)
        s.turned(S("plaster", ["b02828", "d8a830", "2c6a90"][i]), x, 4.95, 1.55, [(0.012, 0), (0.026, 0.05), (0.028, 0.16), (0, 0.19)], 12)
    for x, t in ((-3.7, "6a3a14"), (-3.5, "c8b890"), (0.4, "2c5030"), (0.62, "6a3a14"), (2.2, "7a2020")):
        bottle(s, x, 4.75, 1.12, t, False, 1.2)
    for i in range(7):
        x = -4.6 + 1.12 * i
        s.turned(brass, x, 3.9, 0, [(0, 0), (0.22, 0), (0.22, 0.02), (0.035, 0.05), (0.035, 0.72), (0.10, 0.76)], 20)
        s.turned(red, x, 3.9, 0.76, [(0.18, 0), (0.20, 0.03), (0.19, 0.09), (0, 0.11)], 22)
        s.ring(brass, x, 3.9, 0.30, 0.15, 0.011, RX(HALF), 20)
    folks = [("2c2430", "1c1c24"), ("4a2c24", "20242c"), ("24343c", "1c1c20")]
    for (x, y, a), (top, legs) in zip(((-3.85, 3.55, 0.0), (0.45, 3.5, 0.2), (1.2, 3.55, -0.3)), folks):       # some of the regulars, seen from behind
        figure(s, T(x, y, 0) @ RZ(a + math.pi), lambda k, t=top, l=legs: {"skin": S("plaster", "8a6048"), "top": S("canvas", t), "legs": S("canvas", l), "shoes": S("canvas", "141214"), "hair": S("canvas", "18100c")}[k], (0.0, 0.0))
    # Booths down the right, a table in each
    for y in (1.2, -1.9):
        for sy in (-1, 1):
            s.box(red, 5.35, y + sy * 0.95, 0.0, 2.1, 0.5, 0.48, 0, 0.05)
            s.box(red, 5.35, y + sy * 1.24, 0.30, 2.1, 0.18, 1.0, 0, 0.06)
            s.box(wood, 5.35, y + sy * 1.24, 1.28, 2.2, 0.22, 0.07, 0, 0.02)
        s.box(S("planks", "7a4430"), 5.45, y, 0.72, 1.7, 0.80, 0.05, 0, 0.02)
        s.tube(brass, [(5.45, y, 0), (5.45, y, 0.72)], 0.05, 10)
        pendant(s, 5.2, y, 2.15, "ff9848", 34, 4.3, "6a1c20", 0.8, 0.09)
        for k in range(3):
            bottle(s, 5.0 + 0.3 * k, y + s.r.uniform(-0.2, 0.2), 0.77, s.r.choice(["2c5030", "6a3a14", "c8b890"]))
        q = T(4.85, y - 0.1, 0.775)
        for k in range(5):
            slab(s, S("plaster", "e0dccc"), q @ RZ(-0.4 + 0.2 * k) @ T(0, 0.10, 0.001 * k), 0.063, 0.088, 0.001)
    # A pool table, near
    q = T(-3.35, -2.1, 0) @ RZ(0.42)
    for sx in (-1, 1):
        for sy in (-1, 1):
            s.turned(wood, *(q @ Vector((sx * 0.52, sy * 1.0, 0))), [(0.06, 0), (0.05, 0.1), (0.09, 0.4), (0.07, 0.7)], 14)
        slab(s, wood, q, 0.14, 2.5, 0.15, (sx * 0.66, 0, 0.79))
        slab(s, wood, q, 1.46, 0.14, 0.15, (0, sx * 1.22, 0.79))
    slab(s, S("canvas", "1c6a48"), q, 1.22, 2.34, 0.06, (0, 0, 0.78))
    for i in range(6):
        s.turned(S("canvas", "08080a"), 0, 0, 0, [(0, 0.012), (0.065, 0.012)], 16, q @ T((-1 if i % 2 else 1) * 0.60, -1.14 + 1.14 * (i // 2), 0.86))
    for i, c in enumerate(["d8a830", "2c50a8", "b82828", "5a2c80", "d86a28", "287a48", "181818", "e8e0d0"]):
        x, y = s.r.uniform(-0.45, 0.45), s.r.uniform(-0.9, 0.9)
        s.turned(S("tiles", c), 0, 0, 0, [(0, -0.03), (0.0212, -0.0212), (0.03, 0), (0.0212, 0.0212), (0, 0.03)], 16, q @ T(x, y, 0.842))
    s.tube(S("planks", "c8a070"), [q @ Vector((0.1, -1.0, 0.86)), q @ Vector((0.42, 0.55, 0.90))], [0.007, 0.015], 8)
    pendant(s, *(q @ Vector((0, 0.1, 2.35))), "ffd8a0", 60, 4.3, "1c4a34", 1.2, 0.09)
    busy(s, 6.6, 7.0, 4.4, 8, 0, True, [(-1, -1.2, 4.2), (1, -9, -1.2)])
    # A table near on the right: somebody's hand, face down, what they were drinking, an ashtray
    q = T(2.55, -3.35, 0) @ RZ(-0.2)
    s.turned(wood, *q.translation, [(0.34, 0), (0.30, 0.05), (0.06, 0.10), (0.05, 0.66), (0.20, 0.72), (0.66, 0.74), (0.68, 0.76), (0.66, 0.79), (0, 0.79)], 48)
    for a, c in ((0.0, "4a1c5a"), (0.25, "4a1c5a"), (-0.25, "4a1c5a"), (1.7, "e0dccc"), (2.0, "e0dccc")):
        e = q @ T(-0.16 if c[0] == "4" else 0.24, -0.22 if c[0] == "4" else 0.02, 0.793 + abs(a) * 0.002) @ RZ(a) @ T(0, 0.08, 0)
        slab(s, S("plaster", "e0dccc"), e, 0.128, 0.178, 0.002)
        slab(s, S("plaster", c), e, 0.108, 0.158, 0.0026)
    for x, y, t, k in ((-0.40, 0.22, "6a3a14", 1.25), (-0.26, 0.34, "2c5030", 1.25), (0.44, 0.20, "6a3a14", 1.25)):
        p = q @ Vector((x, y, 0.79))
        bottle(s, p.x, p.y, p.z, t, False, k)
    for x, y in ((-0.48, -0.10), (0.38, -0.30)):
        p = q @ Vector((x, y, 0.79))
        s.turned(paint("Glass|c89048"), *p, [(0, 0.006), (0.040, 0.006), (0.043, 0.06), (0, 0.06)], 18)
        s.turned(paint("Glass|d8e0e8"), *p, [(0, 0), (0.045, 0), (0.05, 0.11), (0.046, 0.11), (0.042, 0.008)], 18)
    p = q @ Vector((0.08, 0.32, 0.79))
    s.turned(S("tiles", "2c5a6a"), *p, [(0, 0.01), (0.06, 0.012), (0.075, 0.04), (0.085, 0.04), (0.08, 0.0), (0, 0.0)], 22)
    pendant(s, 2.55, -2.9, 2.55, "ffb060", 60, 4.3, "6a1c20", 0.9, 0.06)
    # A jukebox, a dartboard, the club's sign
    x, y = -5.7, 5.2
    s.box(wood, x, y, 0, 0.95, 0.66, 1.1, 0.5, 0.03)
    j = T(x, y, 1.1) @ RZ(0.5) @ RX(HALF)
    s.turned(wood, 0, 0, 0, [(0, -0.33), (0.475, -0.33), (0.475, 0.33), (0, 0.33)], 40, j, False)
    for r_, c in ((0.44, "ff2a70"), (0.38, "ffb030"), (0.32, "28c8ff")):
        s.tube(Glow(c, 2.6), [j @ Vector((r_ * math.cos(a), r_ * math.sin(a), 0.35)) for a in [math.pi * i / 20 for i in range(21)]] + [j @ Vector((-r_, -0.9, 0.35))], 0.016, 7)
        s.tube(Glow(c, 2.6), [j @ Vector((r_, 0, 0.35)), j @ Vector((r_, -0.9, 0.35))], 0.016, 7)
    slab(s, Glow("ffb868", 0.8), T(x, y, 1.05) @ RZ(0.5), 0.56, 0.02, 0.5, (0, -0.335, 0.05))
    s.lamp(x + 0.6, y - 0.9, 1.2, "ff6060", 50, 0.3, 0)
    words(s, "28d0ff", "OPEN LATE", T(-1.2, 6.55, 3.98), 0.42, 40)
    words(s, "ff2a9a", "NO TABS", wallR(6.42, -3.6, 2.5), 0.46, 40)
    for i, (y, z) in enumerate(((3.6, 2.4), (4.4, 2.2), (-3.4, 2.3))):
        poster(s, wallL(-6.42, y - 0.4, z) @ RY(0.04 * (i - 1)), 1.1, i + 4)
    bulbs(s, (-6.4, -3.0, 4.0), (6.4, -2.2, 4.0), 0.35, 15)
    bulbs(s, (-6.4, 2.8, 4.1), (6.4, 2.4, 4.1), 0.35, 15)


@room(sky=0.05, fill=("9080a8", 120), exposure=1.8, glow=1.8, rich=1.12, edge=0.25, rims=("ffa050", "a040ff", 100))
def mailbox(s):
    """The lobby of somebody's old hotel: a wall of brass letterboxes, a desk to read at."""
    shell(s, S("tiles", "7a6a5c"), S("planks", "5c3c30"), S("planks", "543830"), 6.2, 6.6, 4.4, [], "3c2824", right=[(4.2, 1.2, 4.6, 2.5)])
    s.nook = 1.0
    brass, dark, wood = S("brass", "c8a868"), S("canvas", "0a0808"), S("planks", "6a3c2a")
    pane(s, T(6.2, 0.1, 1.2) @ RZ(-HALF), 4.6, 2.5, 4)
    r = random.Random(2)
    for i in range(24):
        s.front(r.uniform(12, 34), r.uniform(-14, 22), 6, 6, r.uniform(14, 34), "4a4860", 0, -16)
        s.box(Glow(r.choice(["ff2a9a", "8a3cff", "28c8ff", "ff5a2a"]), 2.0), r.uniform(9.5, 12), r.uniform(-8, 12), r.uniform(-3, 7), 0.1, 0.18, r.uniform(1, 4), bevel=0)
    s.lamp(8.0, 0.1, 2.7, "a040ff", 420, 0.9, 0)
    s.lamp(8.2, 2.4, 2.2, "ff3090", 160, 0.6, 0)
    # The boxes
    n, m, w, h = 20, 9, 0.47, 0.30
    x0, z0 = -n * w / 2, 1.12
    s.box(wood, 0, 6.42, 0, n * w + 0.5, 0.30, z0, 0, 0.02)
    s.box(S("marble", "4a3c3c"), 0, 6.30, z0 - 0.07, n * w + 0.7, 0.62, 0.07, 0, 0.02)
    s.box(wood, 0, 6.42, z0 + m * h, n * w + 0.5, 0.34, 0.20, 0, 0.03)
    for sx in (-1, 1):
        s.box(wood, sx * (n * w / 2 + 0.13), 6.42, z0, 0.22, 0.34, m * h, 0, 0.02)
    slab(s, dark, T(0, 6.44, z0 + m * h / 2), n * w, 0.02, m * h)
    for i in range(n):
        for j in range(m):
            q = T(x0 + (i + 0.5) * w, 6.28, z0 + (j + 0.5) * h)
            for a, b, c, d in ((0, h / 2, w, 0.022), (-w / 2, 0, 0.022, h)):
                slab(s, brass, q, c, 0.16, d, (a, 0.06, b))
            k = r.random()
            open_ = k < 0.07
            p = q @ T(-w / 2 + 0.02, 0, 0) @ RZ(-r.uniform(0.6, 1.7) if open_ else 0)
            slab(s, S("brass", r.choice(["c8a868", "b89858", "c0a070"])), p, w - 0.045, 0.018, h - 0.045, (w / 2 - 0.02, 0, 0))
            slab(s, dark, p, 0.19, 0.004, 0.018, (w / 2 - 0.02, -0.010, 0.065))
            slab(s, S("plaster", "d8ccb0"), p, 0.10, 0.004, 0.05, (w / 2 - 0.02, -0.010, -0.005))
            s.turned(brass, 0, 0, 0, [(0, 0.022), (0.014, 0.018), (0.016, 0)], 8, p @ T(w - 0.10, -0.008, -0.06) @ RX(HALF))
            if open_:
                for e in range(r.randint(2, 4)):
                    slab(s, S("plaster", r.choice(["d8ccb0", "c8b890", "b8c0c8"])), q @ T(0, 0.04 - 0.03 * e, -0.03) @ RX(0.25), 0.26, 0.012, 0.17)
                s.lamp(q.translation.x, 6.1, q.translation.z, "ffc070", 5, 0.05, 0)
            elif k < 0.22:
                slab(s, S("plaster", r.choice(["d8ccb0", "c8b890", "b86048"])), q @ T(0, -0.045, 0.075) @ RX(-0.4), 0.17, 0.10, 0.008)
    for i in range(5):                                                       # picture lights along the top
        x = -4.0 + 2.0 * i
        s.tube(brass, [(x, 6.3, z0 + m * h + 0.12), (x, 6.0, z0 + m * h + 0.26), (x, 5.86, z0 + m * h + 0.16)], 0.014, 7, 10)
        slab(s, Glow("ffc070", 4.0), T(x, 5.85, z0 + m * h + 0.12), 0.5, 0.05, 0.02)
        s.lamp(x, 5.72, z0 + m * h, "ffb860", 44, 0.12, 0)
    # Post comes and goes by tube
    for sx, xs in ((-1, (-5.75, -5.5, -5.25)), (1, (5.25, 5.5))):
        for i, x in enumerate(xs):
            z = 3.55 + 0.18 * i
            s.tube(brass, [(x, 6.0, 0.9), (x, 6.0, z - 0.3), (x, 5.9, z - 0.05), (x, 5.6, z), (x, -8, z)], 0.075, 14)
            for y in (4.4, 2.2, 0.0, -2.2):
                s.turned(S("plates", "6a5a40"), 0, 0, 0, [(0.077, -0.05), (0.095, -0.045), (0.095, 0.045), (0.077, 0.05)], 16, T(x, y, z) @ RX(HALF))
            s.turned(paint("Glass|c8b890"), x, 6.0, 1.5, [(0.085, 0), (0.09, 0.02), (0.09, 0.5), (0.085, 0.52)], 16)
            s.turned(Glow("ffa040", 1.6), x, 6.0, 1.6 + 0.1 * i, [(0, 0), (0.04, 0.01), (0.05, 0.05), (0.05, 0.2), (0.04, 0.24), (0, 0.25)], 14)
    busy(s, 6.2, 6.6, 4.4, 12, 0, True, [(1, -3.2, 3.2)])
    # The desk
    q = T(-2.75, -3.3, 0) @ RZ(0.16)
    slab(s, wood, q, 3.3, 1.3, 0.09, (0, 0, 0.86))
    slab(s, S("canvas", "2c4a38"), q, 1.3, 0.72, 0.006, (0.25, -0.06, 0.907))
    for sx in (-1, 1):
        slab(s, wood, q, 0.7, 1.1, 0.80, (sx * 1.15, 0, 0.41))
    p = q @ Vector((-0.10, 0.36, 0.905))
    desk_lamp(s, p.x, p.y, p.z, 0.15, "ffb060", 50)
    rr = random.Random(5)
    for i in range(15):
        e = q @ T(rr.uniform(-0.35, 1.35), rr.uniform(-0.42, 0.40), 0.914 + 0.004 * i) @ RZ(rr.uniform(-1.2, 1.2))
        envelope(s, e, rr.uniform(0.9, 1.25), rr.choice(["d8ccb0", "c8b890", "b8c0c8", "d8c8c0"]), rr.choice(["a82028", "6a2c90", "2c5a90"]))
    for i in range(9):
        envelope(s, q @ T(-0.28 + rr.uniform(-0.02, 0.02), 0.32, 0.914 + 0.011 * i) @ RZ(rr.uniform(-0.1, 0.1)), 1.1, rr.choice(["d8ccb0", "c8b890", "b8c0c8"]))
    s.turned(S("plates", "2c2c34"), *(q @ Vector((1.35, 0.38, 0.905))), [(0, 0.09), (0.045, 0.09), (0.06, 0.0)], 18)
    s.tube(S("plaster", "d8d0c8"), [q @ Vector((1.35, 0.38, 0.97)), q @ Vector((1.46, 0.46, 1.24))], [0.004, 0.016], 6)
    # Parcels, a trolley's worth
    for x, y, z, a, b, c, t in ((3.0, -2.9, 0, 0.9, 0.7, 0.5, 0.3), (2.95, -2.85, 0.5, 0.6, 0.5, 0.36, 0.1), (2.9, -2.8, 0.86, 0.4, 0.34, 0.22, -0.3), (2.25, -2.6, 0, 0.5, 0.5, 0.42, -0.4), (3.7, -1.7, 0, 0.8, 0.6, 0.6, -0.1), (3.7, -1.7, 0.6, 0.5, 0.5, 0.3, 0.3), (4.9, 4.6, 0, 0.9, 0.7, 0.6, 0.2), (4.8, 4.6, 0.6, 0.6, 0.6, 0.4, 0.5), (-4.6, 4.6, 0, 0.8, 0.7, 0.5, -0.2), (-4.5, 4.7, 0.5, 0.5, 0.4, 0.3, 0.3)):
        s.box(S("plaster", rr.choice(["b08c5c", "a88454", "b89868"])), x, y, z, a, b, c, t, 0.012)
        for u in (0, 1):
            s.box(S("canvas", "6a2420"), x, y, z - 0.002, a + 0.008 if u else 0.03, 0.03 if u else b + 0.008, c + 0.006, t, 0)
    cloth(s, S("canvas", "6a1c24"), T(6.0, 2.55, 4.0) @ RZ(-HALF), 0.7, 3.6, 3, 0.08, 0, 0, 1, 24, 12)
    cloth(s, S("canvas", "6a1c24"), T(6.0, -2.35, 4.0) @ RZ(-HALF), 0.7, 3.6, 3, 0.08, 0, 0, 2, 24, 12)
    pendant(s, 0, 3.2, 3.1, "ffc080", 80, 4.3, "4a3a28", 1.3, 0.05)
    paper(s, spots(s, 16, -4, -3, 4, 5, None), ("d8ccb0", "c8b890"), 0.23, 0.15)
    s.ground(S("carpet", "5a1c24"), -1.6, -9, 1.6, 6.0, 0.012)


@room(sky=0.04, lamps=1.3, fill=("6050c0", 50), wet=0.5, exposure=1.15, glow=1.8, rich=1.2, edge=0.25, rims=("28a0ff", "ff2a8a", 60))
def leaderboard(s):
    """The stage where they crown them."""
    s.ground(S("concrete", "5c5868"), -11, -10, 11, 12, 0)
    s.wall(S("brick", "4c4254"), -11, 11, 11, 11, 9, 0.3)
    for x in (-9.5, 9.5):
        s.wall(S("brick", "4c4254"), x, -10 if x < 0 else 11, x, 11 if x < 0 else -10, 9, 0.3)
    steel, dark = S("plates", "8c8c98"), S("plates", "34323c")
    s.box(S("planks", "3c3440"), 0, 6.2, 0, 13, 6.4, 0.5, 0, 0.02)
    line(s, "8a30ff", [(-6.4, 2.98, 0.42), (6.4, 2.98, 0.42)], 90, 2.6, 0.02)
    # Three steps, each its own metal
    for x, h, w, c, m, k in ((0, 1.35, 2.3, "ffc030", "f0c860", 1.35), (-2.35, 0.95, 2.2, "a0c8ff", "c8d0dc", 1.05), (2.35, 0.70, 2.2, "ff7a38", "d08858", 1.0)):
        s.box(S("blocks", "5a5664"), x, 5.6, 0.5, w, 1.9, h, 0, 0.03)
        s.box(dark, x, 4.64, 0.56, w - 0.24, 0.04, h - 0.14, 0, 0.01)
        line(s, c, [(x - w / 2 + 0.06, 4.60, 0.5 + h - 0.03), (x + w / 2 - 0.06, 4.60, 0.5 + h - 0.03)], 30, 2.6, 0.018)
        for sx in (-1, 1):
            s.neon(c, [(x + sx * (w / 2 - 0.05), 4.60, 0.56), (x + sx * (w / 2 - 0.05), 4.60, 0.5 + h - 0.06)], 0.014, 2.2)
        cup(s, x, 5.6, 0.5 + h, k, m)
        beam(s, x, 5.2, 7.8, 1.3, 7.2 - h, c if x else "ffe8c0", 0.13, 0.18)
        s.lamp(x, 4.3, 6.6, c if x else "ffe0a8", 420, 0.25, 0)
        # what hangs over each: a long banner, a star for each place
        cloth(s, S("canvas", {"ffc030": "6a4a10", "a0c8ff": "34424e", "ff7a38": "5a2c18"}[c]), T(x, 10.4, 7.6), 1.9, 4.6, 2, 0.08, 0.18, 0, x, 30, 20)
    # Lights on a truss
    for y, z in ((4.6, 7.7), (5.1, 7.7), (4.85, 8.1)):
        s.tube(steel, [(-9, y, z), (9, y, z)], 0.05, 8)
    for i in range(37):
        a = -9 + 0.5 * i
        s.tube(steel, [(a, 4.6 if i % 2 else 5.1, 7.7), (a + 0.5, 4.85, 8.1)], 0.022, 5)
    for i, c in enumerate(["ff2a9a", "8a3cff", "28c8ff", "ffe0a8", "ffe0a8", "28c8ff", "8a3cff", "ff2a9a"]):
        x = -7.7 + 2.2 * i
        tilt = RY(0.35 * (1 if x < 0 else -1) * abs(x) / 7.7)
        q = T(x, 4.85, 7.55) @ tilt
        s.turned(dark, 0, 0, 0, [(0, 0.12), (0.14, 0.10), (0.18, -0.30), (0.16, -0.30)], 20, q)
        s.turned(Glow(c, 5), 0, 0, 0, [(0, -0.27), (0.15, -0.27)], 20, q)
        if abs(x) > 3:
            beam(s, x, 4.85, 7.25, 1.2, 7.0, c, 0.12, 0.16, tilt)
            s.lamp(*(q @ Vector((0, 0, -0.7))), c, 260, 0.2, 0)
    # Boards of names either side, lit behind
    for sx, c in ((-1, "28c8ff"), (1, "ff2a9a")):
        q = T(sx * 6.6, 8.8, 3.6) @ RZ(-sx * 0.35)
        slab(s, dark, q, 3.4, 0.24, 5.0)
        for j in range(9):
            for a, w in ((-1.35, 0.26), (-0.2, s.r.uniform(1.0, 1.6)), (1.2, 0.5)):
                slab(s, Glow(c if j % 3 else "ffd070", 1.3 if j > 0 else 2.4), q, w, 0.02, 0.17, (a if a != -0.2 else -0.95 + w / 2, -0.135, 1.95 - 0.5 * j))
        for a, b, cc, d in ((0, 2.5, 3.4, 0.05), (0, -2.5, 3.4, 0.05), (-1.7, 0, 0.05, 5.0), (1.7, 0, 0.05, 5.0)):
            slab(s, Glow(c, 2.4), q, cc, 0.03, d, (a, -0.135, b))
        s.lamp(sx * 5.6, 7.4, 3.6, c, 160, 0.6, 0)
        # speakers
        for k in range(3):
            q2 = T(sx * 7.9, 4.6, 0.5 + 1.05 * k) @ RZ(-sx * 0.3)
            slab(s, dark, q2, 1.2, 0.9, 1.0, (0, 0, 0.5))
            for dx in (-0.28, 0.28):
                s.turned(S("canvas", "141216"), 0, 0, 0, [(0, -0.06), (0.10, -0.05), (0.22, 0.02), (0.25, 0.03), (0.26, 0.0)], 24, q2 @ T(dx, -0.46, 0.5) @ RX(HALF))
    # The front rows, hands up
    dark_ = {"skin": S("plaster", "4a3440"), "top": S("canvas", "1c1824"), "legs": S("canvas", "141218"), "shoes": S("canvas", "0c0a10"), "hair": S("canvas", "100c14")}
    for i in range(26):
        x = -8.4 + 16.8 * i / 25 + s.r.uniform(-0.2, 0.2)
        y = -2.6 - 2.2 * (1 - (abs(x) / 8.4) ** 1.4) * 0 + s.r.uniform(-0.9, 0.9) + (0.8 if abs(x) > 4 else -0.9)
        up = (s.r.uniform(0.75, 1.1) if s.r.random() < 0.5 else 0.0, s.r.uniform(0.75, 1.1) if s.r.random() < 0.4 else 0.0) if abs(x) > 2.4 else (0.0, 0.0)
        figure(s, T(x, y, -0.55 if abs(x) < 2.6 else -0.35 + 0.0 * i) @ RZ(math.pi + s.r.uniform(-0.3, 0.3)), lambda k: dark_[k], up)
    for x, y in spots(s, 240, -7, -1, 7, 6.5, None):                          # confetti
        z = 0.012 if s.r.random() < 0.5 else s.r.uniform(0.6, 6.0)
        slab(s, S("plaster", s.r.choice(["f0c040", "ff4a90", "40b0ff", "e8e0d0"])), T(x, y, z + (0.5 if y > 3 and z < 0.1 else 0)) @ RZ(s.r.uniform(0, 3)) @ RX(s.r.uniform(-1, 1) if z > 0.1 else 0), 0.05, 0.03, 0.002)


@room(sky=0.06, fill=("6080c0", 110), wet=0.7, exposure=1.45, glow=1.8, rich=1.2, edge=0.25, rims=("a040ff", "ff7a30", 90))
def crew(s):
    """A crew's place: a warehouse with a map of the city on the wall."""
    shell(s, S("concrete", "7a7674"), S("brick", "8a6a60"), S("brick", "7c625c"), 7.4, 7.6, 5.4, [(10.2, 0, 3.4, 3.6)], "4a3a34", left=[(8.4, 2.2, 5.6, 2.2)])
    city(s, 13, 7, high=20)
    s.ground(S("asphalt", "5a5a64"), 1, 7.6, 9, 20, -0.02)
    s.lamp(4.8, 9.4, 3.2, "3c80ff", 420, 0.6, 0)
    s.lamp(4.2, 11.0, 4.0, "ff3ca0", 300, 0.6, 0)
    for k in range(8):                                                       # the shutter, up
        s.box(S("corrugated", "6a6c74"), 4.5, 7.5, 3.6 + 0.12 * k, 3.6, 0.10, 0.10, 0, 0.01)
    pane(s, T(-7.4, 1.2, 2.2) @ RZ(HALF), 5.6, 2.2, 5)
    s.lamp(-9.0, 1.2, 3.6, "a040ff", 420, 0.9, 0)
    # The map: streets, pins, string
    q = T(-1.4, 7.42, 2.55)
    slab(s, S("planks", "6a4a34"), q, 4.7, 0.08, 2.7)
    slab(s, S("plaster", "a89c80"), q, 4.4, 0.02, 2.4, (0, -0.05, 0))
    r = random.Random(4)
    for i in range(11):
        slab(s, S("plaster", "6a6454"), q @ RY(r.uniform(-0.05, 0.05)), 0.02 + 0.03 * (i % 4 == 0), 0.004, 2.3, (-2.0 + 0.4 * i, -0.063, 0))
    for i in range(7):
        slab(s, S("plaster", "6a6454"), q @ RY(r.uniform(-0.04, 0.04)), 4.3, 0.004, 0.02 + 0.03 * (i % 3 == 0), (0, -0.064, -1.0 + 0.33 * i))
    grid(s, S("plaster", "4a6a80"), [[q @ Vector((-2.2 + 4.4 * i / 20, -0.066, -0.55 + 0.35 * math.sin(i * 0.5) + 0.22 * e)) for i in range(21)] for e in (0, 1)])
    pins = [q @ Vector((r.uniform(-1.9, 1.9), -0.11, r.uniform(-1.0, 1.0))) for _ in range(9)]
    for i, p in enumerate(pins):
        s.turned(S("tiles", r.choice(["c02020", "d8a020", "2060b0"])), 0, 0, 0, [(0, 0.05), (0.035, 0.03), (0.035, 0.0), (0.008, -0.02), (0.004, -0.06)], 12, T(*p) @ RX(HALF))
        if i:
            s.tube(S("canvas", "b01c1c"), [pins[i - 1], p], 0.006, 4)
    for i in range(7):
        w = q @ T(r.uniform(-2.0, 2.0), -0.075 - 0.003 * i, r.uniform(-0.95, 0.95)) @ RY(r.uniform(-0.2, 0.2))
        slab(s, S("plaster", "d8d0c0"), w, 0.34, 0.004, 0.26)
        slab(s, S("plaster", r.choice(["3a3438", "4a4038", "2c3440"])), w, 0.30, 0.004, 0.19, (0, -0.003, 0.015))
    for x in (-3.0, -1.4, 0.2):
        s.tube(S("plates", "3a3a40"), [(x, 7.4, 4.25), (x, 6.95, 4.35), (x, 6.8, 4.22)], 0.014, 7, 10)
        s.turned(S("plates", "2c3038"), x, 6.78, 4.05, [(0.03, 0.18), (0.16, 0.02), (0.15, 0.02)], 20)
        s.turned(Glow("ffc070", 5), x, 6.78, 4.06, [(0, 0), (0.05, 0.02), (0.04, 0.08)], 12)
        s.lamp(x, 6.7, 3.95, "ffb860", 55, 0.08, 0)
    # A table made of a door on drums: plans, cash, a lamp over it
    s.box(S("planks", "7a5840"), 0.2, 3.3, 0.86, 3.0, 1.3, 0.07, 0.05, 0.01)
    for x in (-0.9, 1.3):
        s.turned(S("plates", "2c4a6a"), x, 3.3, 0, [(0, 0), (0.29, 0), (0.30, 0.02), (0.29, 0.28), (0.30, 0.30), (0.29, 0.32), (0.29, 0.56), (0.30, 0.58), (0.29, 0.60), (0.30, 0.85), (0, 0.85)], 26)
    for i in range(9):
        slab(s, S("plaster", r.choice(["d8d0c0", "b8c4d0", "c8b890"])), T(0.2 + r.uniform(-1.2, 1.2), 3.3 + r.uniform(-0.45, 0.45), 0.934 + 0.003 * i) @ RZ(r.uniform(-0.6, 0.6)), 0.42, 0.30, 0.002)
    for i in range(12):
        slab(s, S("plaster", "7a9a70"), T(1.0 + 0.17 * (i % 3), 3.1 + 0.09 * (i // 6), 0.96 + 0.03 * (i // 3)) @ RZ(r.uniform(-0.1, 0.1)), 0.15, 0.07, 0.028)
    pendant(s, 0.2, 3.3, 2.75, "ffc080", 110, 5.2, "2c3038", 1.35, 0.09)
    for x, y, a in ((-1.6, 2.5, 0.5), (1.9, 2.4, -0.4), (2.3, 4.0, -1.8), (-1.7, 4.2, 2.4)):
        s.turned(S("plates", "5a5a60"), x, y, 0, [(0.19, 0), (0.17, 0.02), (0.16, 0.44), (0, 0.45)], 18)
        s.turned(S("canvas", "7a2c24"), x, y, 0.45, [(0.18, 0), (0.19, 0.03), (0.17, 0.07), (0, 0.08)], 20)
    # Bikes in from the rain, a couch, what they've got piled up
    bike(s, 4.7, 4.9, 2.5, "a82830", 1.15)
    bike(s, 6.1, 3.0, 2.2, "2c5a90", 1.15, "a0d0ff")
    couch = S("canvas", "5a3028")
    s.box(couch, -5.9, 0.2, 0.12, 1.0, 2.8, 0.36, 0, 0.07)
    s.box(couch, -6.35, 0.2, 0.30, 0.34, 2.8, 0.72, 0, 0.09)
    for y in (-1.25, 1.65):
        s.box(couch, -5.9, y, 0.12, 1.0, 0.30, 0.62, 0, 0.08)
    for y in (-0.45, 0.85):
        s.box(couch, -5.82, y, 0.46, 0.84, 1.18, 0.16, 0, 0.06)
    s.container(-6.0, 5.4, 0, 0.0, "3a5a6a", 2.6)
    s.container(-6.1, 5.4, 2.6, 0.08, "7a3a2a", 2.4)
    for x, y, z, k, a in ((-4.0, 5.9, 0, 0.9, 0.2), (-3.9, 5.9, 0.9, 0.7, -0.1), (-3.0, 6.5, 0, 0.7, 0.4), (-3.5, -2.7, 0, 0.9, 0.3), (-2.55, -3.2, 0, 0.62, -0.3), (2.75, -3.2, 0, 0.8, -0.2), (3.8, -2.3, 0, 0.9, 0.3), (3.8, -2.35, 0.9, 0.6, 0.0)):
        s.crate(x, y, z, k, a, "9a7c60")
    case(s, 2.72, -3.22, 0.8, -0.28, "3c4438", "ffb040", 0.9, 1.9, 30)
    busy(s, 7.4, 7.6, 5.4, 21, -1, False, [(-1, -1.8, 9), (1, -9, -1)])
    for i, c in enumerate(["ff2a70", "28c8ff", "e8e0d0", "ffb030", "7a3cff"]):       # spray cans
        x, y = -2.72 + 0.13 * i, -3.28 + 0.10 * (i % 2)
        s.turned(S("plates", c), x, y, 0.62, [(0, 0), (0.036, 0), (0.036, 0.19), (0.026, 0.215), (0.014, 0.22), (0.014, 0.25), (0, 0.25)], 16)
    p = T(-3.5, -2.7, 0.9) @ RZ(0.5)                                         # a radio
    slab(s, S("plates", "3a3c44"), p, 0.72, 0.22, 0.36, (0, 0, 0.18))
    for sx in (-1, 1):
        s.turned(S("canvas", "101014"), 0, 0, 0, [(0, 0.0), (0.05, 0.012), (0.12, 0.004), (0.13, 0.014), (0.14, 0)], 28, p @ T(sx * 0.21, -0.11, 0.15) @ RX(HALF))
    slab(s, Glow("ffb040", 1.8), p, 0.16, 0.01, 0.05, (0, -0.112, 0.29))
    s.tube(S("plates", "9a9aa4"), [p @ Vector(v) for v in ((-0.3, 0, 0.36), (-0.28, 0, 0.44), (0.28, 0, 0.44), (0.3, 0, 0.36))], 0.014, 7)
    tyres(s, 6.4, 0.6, 5, 1.1)
    tyres(s, 6.5, -0.7, 3, 1.1)
    tyres(s, 3.0, 6.9, 4, 1.0)
    # A fire in a drum
    s.turned(S("plates", "6a4434"), -3.7, 1.3, 0, [(0.29, 0), (0.30, 0.3), (0.29, 0.32), (0.30, 0.6), (0.29, 0.62), (0.30, 0.88), (0.27, 0.88), (0.27, 0.6)], 26)
    s.fires = [(-3.7, 1.3, 0.72, 0.95, "ffa040")]
    s.turned(Glow("ff7a20", 2.0, "lava"), -3.7, 1.3, 0.74, [(0, 0.03), (0.27, 0)], 20)
    s.lamp(-3.7, 1.0, 1.35, "ff8a30", 130, 0.14, 0)
    # Colours on the wall, nobody's yet
    text(s, S("plaster", "d8d0c8"), "OUR", T(2.05, 7.43, 3.9) @ RY(-0.08), 0.62, 0.004, None, 0.034, "BarlowCondensed-ExtraBoldItalic.ttf")
    text(s, S("plaster", "ff4a50"), "BLOCK", T(2.0, 7.43, 3.2) @ RY(-0.08), 0.68, 0.004, None, 0.036, "BarlowCondensed-ExtraBoldItalic.ttf")
    words(s, "28c8ff", "24 / 7", wallR(7.22, 5.4, 3.6), 0.6, 60)
    line(s, "ff2a9a", [(7.2, -5, 4.4), (7.2, 4.4, 4.4)], 140)
    bulbs(s, (-7.2, 5.6, 4.9), (7.2, 4.8, 4.9), 0.5, 17)
    bulbs(s, (-7.2, -1.6, 4.9), (7.2, -2.4, 4.9), 0.5, 17)
    for i, (y, z) in enumerate(((3.2, 2.0), (2.4, 2.2), (-2.2, 2.1), (-3.0, 1.9))):
        poster(s, wallR(7.22, y, z) @ RY(0.05 * (i % 3 - 1)), 1.2, i)
    pallet(s, 5.9, 6.3, 0, 0.1)
    bags(s, [(6.6, 6.9), (6.1, 7.1)])
    cans(s, spots(s, 14, -4, -4, 4, 6, None))
    paper(s, spots(s, 26, -5, -4, 6, 7, None))


@room(sky=0.04, fill=("9070c0", 170), exposure=2.0, glow=1.8, rich=1.18, edge=0.25, rims=("ff3ca0", "28b0ff", 170))
def clan_select(s):
    """Where the clans sit down together: a round table, a chair kept for you."""
    shell(s, S("marble", "5c5464"), S("planks", "4c3430"), S("planks", "483230"), 7.4, 8.4, 5.6, [(1.5, 1.0, 2.6, 3.6), (6.1, 1.0, 2.6, 3.6), (10.7, 1.0, 2.6, 3.6)], "34242a")
    city(s, 14, 11, high=26)
    brass, wood = S("brass", "c8a868"), S("planks", "5a3226")
    for x in (-4.6, 0.0, 4.6):
        pane(s, T(x, 8.4, 1.0), 2.6, 3.6, 3, 4)
        for sx in (-1, 1):
            cloth(s, S("canvas", "4a1c3c"), T(x + sx * 1.55, 8.15, 5.0), 0.75, 4.9, 3, 0.08, 0, 0, x + sx, 26, 14, 0.12)
        s.lamp(x, 10.0, 3.2, {-4.6: "ff3ca0", 0.0: "6a50ff", 4.6: "28b0ff"}[x], 380, 0.9, 0)
    for x in (-2.3, 2.3, -6.7, 6.7):
        s.column(S("marble", "8a8090"), x, 7.9, 0.26, 5.6)
    # The table
    cx, cy, rr = 0.0, 2.7, 2.35
    s.turned(wood, cx, cy, 0, [(0.9, 0), (0.95, 0.08), (0.5, 0.2), (0.42, 0.55), (0.8, 0.72), (rr, 0.74), (rr + 0.05, 0.78), (rr, 0.83), (0, 0.83)], 72)
    s.ring(brass, cx, cy, 0.832, rr - 0.22, 0.012, RX(HALF), 96)
    s.turned(S("canvas", "2a1c3c"), cx, cy, 0.834, [(0, 0), (rr - 0.32, 0)], 72)
    n = 7
    for i in range(n):                                                       # (one of them's turned out: yours)
        a = -HALF + TAU * i / n
        d = rr + (0.85 if i == 0 else 0.42)
        chair(s, cx + d * math.cos(a), cy + d * math.sin(a), a - HALF + (0.5 if i == 0 else 0.0), "5a1c34", 1.5)
        x, y = cx + (rr - 0.62) * math.cos(a), cy + (rr - 0.62) * math.sin(a)
        for k in range(5):
            slab(s, S("plaster", "241c30"), T(x, y, 0.838 + 0.002 * k) @ RZ(a + HALF + 0.12 * (k - 2)) @ T(0.05 * (k - 2), 0, 0), 0.13, 0.19, 0.0018)
            slab(s, brass, T(x, y, 0.8392 + 0.002 * k) @ RZ(a + HALF + 0.12 * (k - 2)) @ T(0.05 * (k - 2), 0, 0), 0.05, 0.05, 0.0018)
        x, y = cx + (rr - 0.5) * math.cos(a + 0.24), cy + (rr - 0.5) * math.sin(a + 0.24)
        s.turned(paint("Glass|c89048"), x, y, 0.836, [(0, 0.004), (0.036, 0.004), (0.036, 0.05), (0, 0.05)], 16)
        s.turned(paint("Glass|d8e0e8"), x, y, 0.836, [(0, 0), (0.04, 0), (0.043, 0.10), (0.040, 0.10), (0.037, 0.006)], 16)
    s.turned(S("brass", "b89860"), cx, cy, 0.836, [(0.5, 0), (0.52, 0.02), (0.44, 0.05), (0.42, 0.03), (0, 0.03)], 48)
    for i in range(26):
        a, d = s.r.uniform(0, TAU), s.r.uniform(0.0, 0.36)
        for k in range(s.r.randint(1, 5)):
            s.turned(S("brass", "e0b850"), cx + d * math.cos(a), cy + d * math.sin(a), 0.868 + 0.009 * k, [(0, 0), (0.032, 0), (0.032, 0.008), (0, 0.008)], 14, None, False)
    for z, r_ in ((3.5, 1.3), (3.9, 0.8)):                                   # what hangs over it
        s.ring(brass, cx, cy, z, r_, 0.035, RX(HALF), 64)
        for i in range(int(r_ * 11)):
            a = TAU * i / int(r_ * 11)
            x, y = cx + r_ * math.cos(a), cy + r_ * math.sin(a)
            s.turned(brass, x, y, z, [(0.05, 0.0), (0.06, 0.04), (0.02, 0.05)], 12)
            s.turned(Glow("ffc878", 5.0), x, y, z + 0.05, [(0.018, 0), (0.024, 0.03), (0.012, 0.10), (0, 0.13)], 10)
    for i in range(4):
        a = TAU * i / 4 + 0.5
        chain(s, (cx, cy, 5.3), (cx + 1.3 * math.cos(a), cy + 1.3 * math.sin(a), 3.55), 0.0, brass, 0.9)
    s.lamp(cx, cy, 3.2, "ffb868", 330, 0.5, 0)
    beam(s, cx, cy, 3.6, 2.6, 2.8, "ffb868", 0.05, 1.1)
    for i in range(5):                                                       # candles down the middle
        a = TAU * i / 5 + 0.4
        x, y, h_ = cx + 0.78 * math.cos(a), cy + 0.78 * math.sin(a), s.r.uniform(0.16, 0.30)
        s.turned(brass, x, y, 0.836, [(0.07, 0), (0.07, 0.012), (0.02, 0.03), (0.02, 0.06), (0.034, 0.07)], 16)
        s.turned(S("plaster", "d8ccb0"), x, y, 0.90, [(0.024, 0), (0.024, h_), (0, h_ - 0.01)], 12)
        s.turned(Glow("ffc060", 6.0), x, y, 0.91 + h_, [(0.004, 0), (0.014, 0.02), (0.004, 0.06), (0, 0.065)], 8)
        s.lamp(x, y, 1.1 + h_, "ffa850", 16, 0.05, 0)
    for sx in (-1, 1):                                                       # panelling, a lamp between the windows
        for x in (2.3, 6.7):
            s.tube(brass, [(sx * x, 7.62, 2.5), (sx * x, 7.40, 2.48), (sx * x, 7.36, 2.62)], 0.018, 8, 10)
            s.turned(Glow("ffb868", 3.4), sx * x, 7.36, 2.64, [(0.05, 0), (0.09, 0.10), (0.075, 0.26), (0, 0.26)], 18)
            s.lamp(sx * x, 7.1, 2.9, "ffa850", 70, 0.12, 0)
        for i in range(14):
            slab(s, S("planks", "6a4638"), T(sx * 7.22, -5.4 + 1.0 * i, 0.75), 0.05, 0.78, 1.0)
        s.box(S("planks", "7a5240"), sx * 7.2, -1.3, 1.36, 0.14, 17, 0.09, 0, 0.01)
    # Along the sides: a fire each, long banners with nothing on them yet
    s.fires = []
    for sx, wall_ in ((-1, wallL), (1, wallR)):
        x, y = sx * 7.0, 3.4
        s.box(S("marble", "6a6070"), x, y, 0, 0.8, 3.0, 0.16, 0, 0.02)
        for dy in (-1.2, 1.2):
            s.box(S("marble", "8a8090"), x, y + dy, 0.16, 0.6, 0.45, 1.6, 0, 0.03)
        s.box(S("marble", "8a8090"), x, y, 1.76, 0.8, 3.1, 0.22, 0, 0.03)
        s.box(S("canvas", "08060a"), sx * 7.2, y, 0.16, 0.1, 2.0, 1.6, 0, 0)
        for k in range(5):
            s.tube(S("planks", "3a2820"), [(x, y - 0.6 + 0.3 * k, 0.24), (x + s.r.uniform(-0.1, 0.1), y - 0.3 + 0.2 * k, 0.42)], 0.06, 8)
        for dy, h in ((-0.4, 0.9), (0.05, 1.15), (0.45, 0.85)):
            s.fires.append((x - sx * 0.1, y + dy, 0.26, h, "ffa040"))
        s.lamp(x - sx * 0.6, y, 0.9, "ff8a30", 260, 0.25, 0)
        s.box(brass, x - sx * 0.1, y - 0.9, 1.98, 0.16, 0.16, 0.05, 0, 0.01)      # (on the mantel: a clock, two candlesticks)
        s.turned(brass, x - sx * 0.05, y, 1.98, [(0, 0), (0.18, 0), (0.18, 0.04), (0.13, 0.08), (0.17, 0.24), (0.12, 0.38), (0.03, 0.44), (0, 0.5)], 24)
        for dy in (-1.0, 1.0):
            s.turned(brass, x - sx * 0.05, y + dy, 1.98, [(0.08, 0), (0.02, 0.04), (0.018, 0.24), (0.04, 0.26)], 14)
            s.turned(Glow("ffc878", 5.0), x - sx * 0.05, y + dy, 2.24, [(0.018, 0), (0.024, 0.03), (0.012, 0.10), (0, 0.13)], 10)
        for y2 in (-0.6, -3.6, 6.4):
            cloth(s, S("canvas", s.r.choice(["3c2c54", "4a1c34", "24344a"])), wall_(sx * 7.1, y2, 4.9), 1.5, 3.4, 2, 0.07, 0.14, 0, y2 + sx, 26, 18)
            s.tube(brass, [(sx * 7.0, y2 - 0.85, 4.92), (sx * 7.0, y2 + 0.85, 4.92)], 0.03, 8)
        # somebody's man by each door
        figure(s, T(sx * 5.5, 6.6, 0) @ RZ(-sx * 0.5), lambda k: {"skin": S("plaster", "7a5848"), "top": S("canvas", "18161e"), "legs": S("canvas", "121016"), "shoes": S("canvas", "0a080c"), "hair": S("canvas", "120c0c")}[k], (0.0, 0.0), 1.08)
    s.ground(S("carpet", "4a1c3c"), -3.9, -10, 3.9, 7.4, 0.012)
    for sx in (-1, 1):
        s.box(S("brass", "a08850"), sx * 3.9, -1.3, 0.0, 0.05, 17, 0.02, 0, 0)


def notes(s, q, n=1, tint="7c9474"):
    """A bundle of banknotes, a band round it."""
    for l in range(n):
        b = q @ Matrix.Scale(1.7, 4) @ T(0, 0, 0.018 + 0.036 * l) @ RZ(s.r.uniform(-0.12, 0.12))
        slab(s, S("plaster", tint), b, 0.17, 0.075, 0.034)
        slab(s, S("plaster", "d8d0bc"), b, 0.030, 0.078, 0.036)
        slab(s, S("plaster", "5c7458"), b, 0.10, 0.045, 0.002, (0, 0, 0.0175))


def coins(s, x, y, z, n, metal="d0a050"):
    for i in range(n):
        s.turned(S("brass", metal), x + s.r.uniform(-0.004, 0.004), y + s.r.uniform(-0.004, 0.004), z + 0.0144 * i, [(a * 1.6, b * 1.6) for a, b in ((0, 0.008), (0.028, 0.008), (0.031, 0.006), (0.031, 0.001), (0.029, 0))], 22)


def wrapper(s, x, y, z, tint):
    """A pack that's been opened: foil, torn and crumpled."""
    q, r = T(x, y, z) @ RZ(s.r.uniform(0, TAU)) @ Matrix.Scale(1.9, 4), s.r
    rows = [[q @ Vector((-0.09 + 0.18 * i / 6, -0.13 + 0.24 * j / 8 + (r.uniform(0, 0.05) if j == 8 else 0), 0.012 + r.uniform(0, 0.030) * (1 if 0 < i < 6 else 0.2))) for i in range(7)] for j in range(9)]
    grid(s, S("plates", tint), rows)


@room(sky=0.10, ambient="8c8c98", lamps=3.4, fill=("e8ecff", 150), rims=("ffffff", "ffffff", 130), wet=0.3, exposure=1.9, glow=1.3, rich=0.95, edge=0.3, eye=(0.0, -6.1, 2.25), at=(0.0, 5.0, 0.70), fov=46.0)
def pack(s):
    """The back of the stall, where packs get opened: lit by nothing but what's in the middle, a white light the game gives the pack's own
    colour (pack_opening.gd, pack_stage.gdshader). Greys, so any colour takes."""
    shell(s, S("planks", "6c6660"), S("brick", "7c7674"), S("planks", "6a6460"), 5.6, 5.4, 3.9)
    # The shutter at the back, a fan in the wall over it
    for i in range(26):
        s.box(S("plates", "8a8a90"), 0, 5.12 - 0.02 * (i % 2), 0.10 + 0.093 * i, 3.4, 0.05, 0.088, 0, 0.006)
    for x in (-1.76, 1.76):
        s.box(S("plates", "5c5c62"), x, 5.06, 0, 0.14, 0.16, 2.65, 0, 0.01)
    s.box(S("plates", "5c5c62"), 0, 5.02, 2.55, 3.7, 0.34, 0.34, 0, 0.02)
    fan = T(0, 5.18, 3.36) @ RX(HALF)
    s.turned(S("plates", "6c6c72"), 0, 0, 0, [(0.40, -0.02), (0.40, 0.10), (0.44, 0.10), (0.44, -0.02)], 40, fan)
    for i in range(5):
        slab(s, S("plates", "8c8c92"), fan @ RZ(TAU * i / 5 + 0.3) @ T(0.20, 0, 0.03) @ RX(0.5), 0.34, 0.17, 0.010)
    s.turned(S("plates", "a0a0a6"), 0, 0, 0, [(0, 0.10), (0.06, 0.09), (0.07, 0.0)], 18, fan)
    # Racks of stock down both sides
    for sx, wall_, turn in ((-1, wallL, HALF), (1, wallR, -HALF)):
        for y in (-1.6, 1.0, 3.6):
            q = wall_(sx * 5.1, y, 0)
            for z in rack(s, q, 2.4, 5, 0.66, 0.6, "6c6a70"):
                at = -0.95
                while at < 1.0:
                    p, w = q @ Vector((at, s.r.uniform(-0.05, 0.05), z)), s.r.random()
                    if w < 0.30:
                        case(s, p.x, p.y, p.z, turn + s.r.uniform(-0.1, 0.1), s.r.choice(["5c5c64", "6c6460"]), None, 0.62)
                        at += 0.72
                    elif w < 0.62:
                        s.box(S("plaster", s.r.choice(["a88c68", "987c5c", "b09878"])), p.x, p.y, p.z, 0.46, 0.44, s.r.uniform(0.20, 0.42), turn + s.r.uniform(-0.15, 0.15), 0.01)
                        at += 0.56
                    elif w < 0.82:
                        for i in range(4):                                   # a display box of packs, standing in a row
                            slab(s, S("plates", s.r.choice(["8c8c98", "a08c8c", "8c9c8c"])), T(p.x, p.y, p.z + 0.15) @ RZ(turn) @ T(-0.15 + 0.10 * i, 0, 0) @ RY(0.12), 0.05, 0.20, 0.29)
                        slab(s, S("plaster", "b0a090"), T(p.x, p.y, p.z + 0.06) @ RZ(turn), 0.46, 0.26, 0.12)
                        at += 0.58
                    else:
                        for i in range(3):
                            bottle(s, p.x + s.r.uniform(-0.05, 0.05), p.y - 0.14 + 0.14 * i, p.z, s.r.choice(["7c8c80", "a09078"]), False, 1.15)
                        at += 0.42
    for x, y, k, a in ((-3.3, 4.2, 0.95, 0.3), (3.4, 4.3, 0.95, -0.35), (2.6, 4.7, 0.75, 0.2), (-2.5, 4.7, 0.7, -0.15)):
        s.crate(x, y, 0, k, a, "9c8a74")
    s.crate(-3.3, 4.2, 0.95, 0.72, 0.6, "9c8a74")
    s.crate(3.4, 4.3, 0.95, 0.66, 0.1, "9c8a74")
    # Overhead: chains, hooks, wires, lamps nobody's lit
    for x, y, z in ((-2.9, 1.8, 2.25), (-2.1, 3.2, 2.55), (2.5, 2.4, 2.3), (3.2, 0.8, 2.15), (-3.5, -0.4, 2.3)):
        chain(s, (x, y, 3.9), (x, y, z), 0.0, S("plates", "7c7a78"), 1.0)
        s.tube(S("plates", "8c8a88"), [(x, y, z), (x, y, z - 0.10), (x + 0.07, y, z - 0.17), (x + 0.10, y, z - 0.09)], 0.016, 8, 14)
    for i in range(7):
        s.cable((-5.4, s.r.uniform(-1, 5), 3.6), (5.4, s.r.uniform(-1, 5), 3.6), s.r.uniform(0.2, 0.6), s.r.uniform(0.008, 0.018), S("plaster", "2c2c30"))
    for x in (-1.9, 1.9):
        s.tube(S("plaster", "2c2c30"), [(x, 0.8, 3.9), (x, 0.8, 3.14)], 0.012, 5)
        s.turned(S("plates", "6c747c"), x, 0.8, 2.86, [(0.03, 0.34), (0.07, 0.32), (0.08, 0.22), (0.20, 0.16), (0.36, 0.0), (0.345, 0.0), (0.18, 0.14)], 28)
    # The counter, and what's been left on it (its middle bare: the pack hangs over it)
    top = 0.96
    for i in range(9):
        s.box(S("planks", s.r.choice(["8c7c6c", "7c6e60", "948472"])), 0, -4.82 + 0.29 * i, top - 0.07, 8.4, 0.282, 0.07, 0, 0.008)
    s.box(S("planks", "6c6054"), 0, -2.33, 0, 8.4, 0.06, top - 0.07, 0, 0)
    s.box(S("plates", "7c7a7c"), 0, -2.33, top - 0.10, 8.5, 0.10, 0.12, 0, 0.012)
    case(s, -2.55, -2.95, top, 0.42, "6c6c74", None, 0.80)
    case(s, -2.52, -2.92, top + 0.18, 0.62, "7c7470", None, 0.66)
    case(s, 2.72, -2.78, top, -0.36, "6c6c74", "fff0e0", 0.86, 1.9, 6)
    for x, y, n, a in ((-1.72, -2.86, 5, 0.2), (-1.36, -2.80, 3, -0.1), (-1.50, -3.16, 1, 0.9), (1.78, -2.92, 4, 0.5), (1.52, -2.70, 2, -0.3), (-1.95, -3.72, 3, 0.4), (-1.62, -3.70, 1, -0.5)):
        notes(s, T(x, y, top) @ RZ(a), n)
    for x, y, n in ((1.70, -2.82, 7), (1.78, -2.78, 4), (1.63, -2.74, 2), (-1.36, -3.12, 5), (-1.28, -3.08, 1), (1.42, -3.22, 1), (1.53, -3.30, 1), (-1.05, -3.38, 1)):
        coins(s, x, y, top, n)
    for x, y, c in ((-0.98, -2.76, "a0a0ac"), (1.10, -2.66, "ac9c9c"), (1.52, -3.36, "9cac9c"), (-1.40, -3.95, "aca49c"), (-2.35, -3.95, "b0a8a0")):
        wrapper(s, x, y, top, c)
    for i in range(6):                                                       # cards, face down
        slab(s, S("plates", "a49c94"), T(1.95 + 0.10 * i, -3.72 - 0.018 * i, top + 0.004 + 0.003 * i) @ RZ(0.35 - 0.16 * i), 0.21, 0.31, 0.003)
        slab(s, S("canvas", "5c5458"), T(1.95 + 0.10 * i, -3.72 - 0.018 * i, top + 0.006 + 0.003 * i) @ RZ(0.35 - 0.16 * i), 0.19, 0.29, 0.002)
    bottle(s, -3.12, -2.78, top, "8c9c90", False, 1.35)
    bottle(s, 3.42, -2.80, top, "a89478", False, 1.25)
    bottle(s, -3.30, -2.98, top, "a89478", False, 1.1)
    q = T(1.05, -3.60, top + 0.02) @ RZ(0.7) @ Matrix.Scale(1.8, 4)                                # a knife
    slab(s, S("planks", "7c6858"), q, 0.13, 0.028, 0.022, (-0.07, 0, 0))
    slab(s, S("plates", "d0d0d8"), q, 0.15, 0.022, 0.004, (0.07, 0, 0))
    for x, y, a in ((-1.02, -3.42, 0.3), (-0.86, -3.52, 0.9)):               # dice
        d = T(x, y, top + 0.045) @ RZ(a) @ Matrix.Scale(1.9, 4)
        slab(s, S("plaster", "d8d4cc"), d, 0.046, 0.046, 0.046)
        for u, v in ((-0.012, -0.012), (0.012, 0.012), (0, 0)):
            s.turned(S("plaster", "28282c"), 0, 0, 0, [(0, 0.001), (0.005, 0.0)], 8, d @ T(u, v, 0.023))
    for x, y, k, a in ((-2.12, -3.28, 0.40, 0.25), (2.22, -3.34, 0.42, -0.3)):   # display boxes, packs standing in them
        b = T(x, y, top) @ RZ(a)
        slab(s, S("plaster", "a89880"), b, k * 1.25, k * 0.62, k * 0.34, (0, 0, k * 0.17))
        for i in range(7):
            slab(s, S("plates", s.r.choice(["a8a8b4", "b4a4a4", "a4b4a4"])), b @ T(k * (-0.5 + 0.166 * i), 0, k * 0.42) @ RY(0.14), k * 0.10, k * 0.46, k * 0.66)
    s.turned(paint("Glass|a8a8a0"), -1.12, -3.86, top, [(0, 0.012), (0.10, 0.012), (0.12, 0.05), (0.13, 0.05), (0.11, 0.0), (0, 0)], 28)      # an ashtray
    s.tube(S("plaster", "d8d0c0"), [(-1.02, -3.88, top + 0.055), (-0.90, -3.95, top + 0.075)], 0.011, 8)
    # What lights it all: where the pack hangs
    s.lamp(0, -2.6, 2.1, "ffffff", 150, 0.22, 0)
    s.lamp(0, 1.2, 2.1, "ffffff", 300, 0.30, 0)
    for sx in (-1, 1):
        s.lamp(sx * 3.4, 2.2, 3.2, "ffffff", 60, 0.35, 0)


# ── Filming them ─────────────────────────────────────────────────────────────

def air(m, colour, power, z, deep):
    """What a beam's made of: brightest looked at through its thick, fading on the way down."""
    s = film.Nodes(m.node_tree)
    s.n.clear()
    g = s.new("NewGeometry")
    face = s.math("ABSOLUTE", s.vec("DOT_PRODUCT", g.outputs["Normal"], g.outputs["Incoming"], 1))
    down = s.math("DIVIDE", s.sub(z, s.split(g.outputs["Position"])[2]), deep)
    f = s.mul(s.math("POWER", face, 1.7), s.mul(s.step(down, 1.0, 0.25), s.step(down, 0.0, 0.04)))
    f = s.mul(f, s.add(0.7, s.mul(s.noise(g.outputs["Position"], 1.1, 4), 0.6)))
    e, t, a = s.new("Emission"), s.new("BsdfTransparent"), s.new("AddShader")
    s.put(e.inputs[0], film.lin(colour))
    s.put(e.inputs[1], s.mul(s.mul(f, power * 0.8), s.new("LightPath").outputs["Is Camera Ray"]))
    s.t.links.new(e.outputs[0], a.inputs[0])
    s.t.links.new(t.outputs[0], a.inputs[1])
    s.t.links.new(a.outputs[0], s.new("OutputMaterial").inputs[0])


def shot(name, out, k, look_only):
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s, look = Set(name, sum(map(ord, name))), dict(LOOKS[name])
    ROOMS[name](s)
    objs = []
    for key, bm in list(s.bm.items()) + [(key, bm) for how, _, where, bms, _ in s.movers for key, bm in bms.items() if not bmesh.ops.transform(bm, matrix=where, verts=bm.verts)]:
        me = bpy.data.meshes.new(key.split("|")[0])
        bm.to_mesh(me)
        if me.polygons:
            me.materials.append(bpy.data.materials[key])
            objs.append(ra.put(key, me))
    for m in bpy.data.materials:
        p = m.name.split("|")
        if p[0] == "Beam":
            m.use_nodes = True
            air(m, p[4], float(p[1]), float(p[2]), float(p[3]))
        elif p[0] in ("S", "Glow", "City", "Water", "Glass"):
            film.make(m, look)
    ra.light({"ambient": look.get("ambient", "504878"), "level": 1.0, "power": 0.0}, look)
    v = bpy.context.view_layer
    v.use_pass_z = v.use_pass_normal = v.use_pass_emit = v.use_pass_ambient_occlusion = True
    for n in ("wet", "hot"):
        a = v.aovs.add()
        a.name, a.type = n, "VALUE"
    for o in bpy.data.objects:
        if o.type == "LIGHT" and o.data.type == "POINT":
            o.data.energy *= look.get("lamps", 3.4)
            if o.data.shadow_soft_size >= 0.12:
                o.visible_glossy = o.visible_transmission = o.visible_camera = False
    if look.get("fill"):                                                     # (a big soft light from over the camera's shoulder: colour, how strong)
        d = bpy.data.lights.new("fill", "AREA")
        d.shape, d.size, d.size_y, d.color, d.energy = "RECTANGLE", 9.0, 2.0, film.lin(look["fill"][0]), look["fill"][1]
        o = ra.put("fill", d)
        o.matrix_world = T(0, -7.0, 4.0) @ RX(math.radians(66))
        o.visible_glossy = o.visible_camera = False
    for sx, c in zip((-1, 1), look.get("rims", ())):                         # (coloured light from high up at the far end, each side its own: it draws edges round things)
        d = bpy.data.lights.new("rim", "AREA")
        d.shape, d.size, d.size_y, d.color, d.energy = "RECTANGLE", 0.6, 4.0, film.lin(c), look["rims"][2]
        o = ra.put("rim", d)
        o.matrix_world = Matrix.Translation((sx * 4.6, 3.6, 4.0)) @ (Vector((0, -2.2, 0.8)) - Vector((sx * 4.6, 3.6, 4.0))).to_track_quat("-Z", "Y").to_matrix().to_4x4()
        o.visible_glossy = o.visible_camera = False
    ra.cycles(256)
    g = lambda p: (p[0], p[2], -p[1])                                        # noqa: E731  (Blender's axes to Godot's, as the arenas' tables have them)
    table = {"eye": g(look.get("eye", EYE)), "look": g(look.get("at", AT)), "fov": look.get("fov", FOV)}
    print("%s: built in %.1f s, %d faces" % (name, time.time() - t0, sum(len(o.data.polygons) for o in objs)), flush=True)
    w, h = int(W * k), int(H * k)
    a = ra.shoot(name, w, h, 1.0, table, objs, [], 64 if look_only else 110, out)
    pic = develop.develop(a, look, k * H / 1600)
    fires = []
    at = ra.view(None, 1.0, w, h)
    ty = math.tan(bpy.context.scene.camera.data.angle_y / 2)
    for i, (x, y, z, tall, c) in enumerate(getattr(s, "fires", [])):
        u, d, far = at((x, y, z))
        fires.append((u * w, d * h, far, tall * 1.5 / far / ty / 2 * h, film_rgb(c), (i * 11) % 48))
    if fires:
        sheet = develop.read_picture(os.path.join(ra.ROOT, "assets", "live", "fx.webp"))[..., 0]
        pic = develop.burn(pic, a["Depth"], sorted(fires, key=lambda f: -f[2]), sheet)
    if look_only:
        develop.write(os.path.join(out, "bg_%s_look.webp" % name), pic, 90)
    else:
        develop.write(os.path.join(out, "bg_%s.jpg" % name), pic, 90)
        far = np.clip(np.log(np.clip(a["Depth"], 1.5, 45.0) / 1.5) / math.log(30.0), 0, 1)[::4, ::4]
        half = lambda c: develop.blur(np.clip(c, 0, 1), 2)[::4, ::4]         # noqa: E731
        glow = develop.ease(develop.lum(a["Emission"]), 0.6, 2.0)
        develop.write(os.path.join(out, "bg_%s_z.png" % name), np.stack([far, half(a["wet"]), half(glow)], -1))
    print("%s: done in %.1f s" % (name, time.time() - t0), flush=True)


def film_rgb(c):
    return [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    for name in args[3:]:
        shot(name, args[0], float(args[1]), args[2] == "look")
