# Films the rooms behind the menus: a screen without a picture of its own (assets/bg_<screen>.jpg, ui.gd background()) gets the place it would be in.
# Built with the arenas' tools (make_sets.py, set_dress.py), filmed and inked like them (render_arena.py, film.py, develop.py). What a screen shows covers
# the middle, so a room keeps that dark and calm and puts what there is to see at its sides, above and below.
#   blender --background --factory-startup --python tools/blender/render_rooms.py -- <folder> <size: 1> <full|look|map> <screen>...
# Files: bg_<screen>.jpg, and bg_<screen>_z.png (how far off everything is, what's wet, what burns: living_bg.gd moves the picture by it);
# "look" makes one small picture to judge it by, "map" only the second file again; "bare" the first two without what hangs in the open (strings of lights,
# garlands, firs: sways.py airy), <picture>_bare.jpg and _bare_z.png, for tools/live_art/make_under.py: where there's a lot of that.
# alley@winter, alley@halloween: the main menu's alley at that time of the year (set_season.py), menu_background_winter.jpg...
import json
import math
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh                                # noqa: E402
import bpy                                  # noqa: E402
import numpy as np                          # noqa: E402
from mathutils import Matrix, Vector, noise   # noqa: E402
import clips                                # noqa: E402
import develop                              # noqa: E402
import film                                 # noqa: E402
import render_arena as ra                   # noqa: E402
import set_fine                             # noqa: E402
import set_cards as kit                     # noqa: E402
import set_season                           # noqa: E402
import sways                                # noqa: E402
from make_sets import Glow, RX, RY, RZ, S, Set, T, TAU, paint                                   # noqa: E402
from set_dress import HALF, bags, bottle, cans, cartons, cloth, figure, fusebox, grid, leaves, pallet, paper, poster, screen, shelf, slab, spots, text, tyres, vent, wallL, wallR   # noqa: E402
from set_dress import folk, wreck   # noqa: E402
from set_table import bike, chain, hoist                                                               # noqa: E402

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


@sways.goes("hang", 0.035)
def pendant(s, x, y, z, colour="ffb060", power=90, up=4.6, shade="2c3038", k=1.0, air=0.10):
    """A tin lamp on its cord."""
    s.tube(S("plaster", "18181c"), [(x, y, up), (x, y, z + 0.3 * k)], 0.012, 5)
    s.turned(S("plates", shade), x, y, z, [(0.03 * k, 0.34 * k), (0.07 * k, 0.32 * k), (0.08 * k, 0.22 * k), (0.20 * k, 0.16 * k), (0.36 * k, 0.0), (0.345 * k, 0.0), (0.18 * k, 0.14 * k)], 28)
    s.turned(Glow(colour, 5.0), x, y, z + 0.02 * k, [(0, -0.05 * k), (0.06 * k, -0.01 * k), (0.07 * k, 0.05 * k), (0.03 * k, 0.12 * k)], 14)
    s.lamp(x, y, z - 0.10 * k, colour, power, 0.10, 0)
    if air:
        beam(s, x, y, z, 1.15 * k * min(2.0, z / 1.5), z * 0.96, colour, air, 0.34 * k)


@sways.airy
@sways.goes("hang", 0.03)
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


def tufted(s, m, q, w, h, puff=0.045, cell=0.21, button=None):
    """A padded panel, buttoned in diamonds, standing on q's origin and facing its -Y."""
    nx, ny = max(1, round(w / cell)), max(1, round(h / cell))
    a, b = nx * 8, ny * 8
    rows = []
    for j in range(b + 1):
        row = []
        for i in range(a + 1):
            u, v = nx * i / a, ny * j / b
            d = abs(math.sin(math.pi * (u + v) * 0.5) * math.sin(math.pi * (u - v) * 0.5))
            rim = min(1.0, 5.0 * min(u / nx, 1 - u / nx, v / ny, 1 - v / ny) * min(nx, ny) / 2)
            row.append(q @ Vector((-w / 2 + w * i / a, -puff * (d ** 0.45) * rim - 0.012, h * j / b)))
        rows.append(row)
    grid(s, m, rows)
    for j in range(1, ny):
        for i in range(1, nx):
            if (i + j) % 2 == 0:
                s.turned(button or m, 0, 0, 0, [(0, 0.016), (0.011, 0.012), (0.017, 0.0)], 10, q @ T(-w / 2 + w * i / nx, -0.012, h * j / ny) @ RX(HALF))


def truss(s, m, a, b, r=0.022, w=0.26, n=None):
    """A stage's lattice, three tubes and what holds them, from a to b."""
    a, b = Vector(a), Vector(b)
    way = (b - a).normalized()
    side = way.cross(Vector((0, 0, 1)) if abs(way.z) < 0.9 else Vector((0, 1, 0))).normalized()
    up = side.cross(way)
    legs = [side * w * 0.5 - up * w * 0.29, side * -w * 0.5 - up * w * 0.29, up * w * 0.58]
    for l in legs:
        s.tube(m, [a + l, b + l], r, 8)
    n = n or max(2, int((b - a).length / (w * 1.1)))
    for i in range(n):
        p, q = a.lerp(b, i / n), a.lerp(b, (i + 1) / n)
        for j in range(3):
            s.tube(m, [p + legs[j], (p + q) / 2 + legs[(j + 1) % 3], q + legs[j]], r * 0.5, 5)
            s.tube(m, [p + legs[j], p + legs[(j + 1) % 3]], r * 0.5, 5)


def words(s, colour, line, q, size, power=60, strength=2.6, thick=0.014, back="1c1c26"):
    """In neon, on a dark board on a wall (q faces -Y)."""
    text(s, Glow(colour, strength * 0.72), line, q @ T(0, -0.07, 0), size, 0.02, None, thick * 0.62)
    text(s, S("plates", "2c2c34"), line, q @ T(0, -0.03, 0), size, 0.02, None, thick * 0.8)
    if back:
        slab(s, S("plates", back), q, len(line) * size * 0.56 + 0.3, 0.05, size * 1.5, (0, 0.0, 0))
        if s.signs is not None:
            s.signs.append((q.inverted(), len(line) * size * 0.28 + 0.15, size * 0.75))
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
                    who = r.choice(sorted(kit.FACES))                        # (an old painting of somebody)
                    kit.pic(s, q @ T(0, -0.0125, 0), pw, ph, who, 0.06, "photo", kit.portrait(who, pw / ph, 3.6))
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


def case(s, x, y, z, turn=0.0, tint="34343e", colour=None, k=1.0, ajar=1.95, power=14, inside=None):
    """A hard case; open, what's in it lights the lid. inside(q): what that is, if it isn't contraband."""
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
        slab(s, S("canvas", "1c1824"), lid, 0.80, 0.46, 0.008, (0, -0.28, 0.0))
        for i in range(6):                                                   # (the lid's padded; light runs round it)
            for j in range(3):
                e_ = lid @ T(-0.325 + 0.13 * i, -0.28 + 0.13 * (j - 1), -0.006) @ RZ(HALF / 2)
                s.turned(S("canvas", "241e30"), 0, 0, 0, [(0.080, 0.004), (0.066, -0.010), (0.030, -0.017), (0, -0.018)], 4, e_, False)
        for a, b_, c_, d_ in ((0, -0.055, 0.78, 0.010), (0, -0.505, 0.78, 0.010), (-0.392, -0.28, 0.010, 0.45), (0.392, -0.28, 0.010, 0.45)):
            slab(s, Glow(colour, 2.2), lid, c_, d_, 0.012, (a, b_, -0.008))
        p = lid @ Vector((0, -0.28, -0.16 / k))
        s.lamp(p.x, p.y, p.z, colour, power * k * 0.12, 0.10, 0)
        r = random.Random(x * 7 + y)
        if inside:
            inside(q)
        for i in range(0 if inside else 7):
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
    """A trophy (metal: its colour, or a surface of its own)."""
    k, metal = h / 1.0, S("brass", metal) if isinstance(metal, str) else metal
    s.box(S("marble", "2c2830"), x, y, z, 0.42 * k, 0.42 * k, 0.16 * k, 0, 0.012)
    z += 0.16 * k
    s.turned(metal, x, y, z, [(a * k, b * k) for a, b in ((0.0, 0), (0.17, 0.0), (0.17, 0.03), (0.09, 0.07), (0.04, 0.13), (0.035, 0.24), (0.07, 0.27), (0.07, 0.30), (0.05, 0.32), (0.14, 0.38), (0.21, 0.50), (0.245, 0.68), (0.25, 0.80),
                                                                     (0.27, 0.82), (0.27, 0.84), (0.23, 0.84), (0.20, 0.60), (0.0, 0.42))], 36)
    for sx in (-1, 1) if handles else ():
        s.tube(metal, [(x + sx * a * k, y, z + b * k) for a, b in ((0.24, 0.76), (0.36, 0.78), (0.40, 0.66), (0.34, 0.52), (0.18, 0.44))], 0.020 * k, 8, 20)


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

@room(sky=0.05, fill=("8060d0", 130), wet=0.55, exposure=1.36, glow=1.8, rich=1.25, edge=0.25, rims=("8a40ff", "ff8a40", 90))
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


@room(sky=0.06, fill=("7088b8", 110), wet=0.6, exposure=1.28, glow=1.8, rich=1.2, edge=0.25, rims=("28a0ff", "ff2a8a", 110))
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


@room(sky=0.05, fill=("a060b0", 100), wet=0.35, exposure=1.2, glow=1.8, rich=1.2, edge=0.25, rims=("ff3a8a", "ff9a40", 80))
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
    regulars = ("6a2c24", "2c4058", "4a4830", "4c3050", "28504c")            # (the regulars, and who's serving: clips.py STAY)
    away(s, [(-3.85, 3.62, 0, math.pi), (0.45, 3.58, 0, math.pi + 0.2), (1.2, 3.62, 0, math.pi - 0.3)], 0.0, tops=regulars, patch=1.0)
    away(s, [(-0.55, 5.75, 0, 0.15)], 0.0, tops=("30282c",), patch=0.0)
    away(s, [(4.0, 3.7, 0, -1.9), (3.35, 3.35, 0, 1.1)], 0.0, tops=regulars, patch=1.0)
    # Booths down the right, a table in each
    leather, piping = S("canvas", "a02430"), S("canvas", "e0b070")
    for y in (1.2, -1.9):
        for sy in (-1, 1):
            f = y + sy * 1.24
            s.box(wood, 5.35, y + sy * 0.98, 0.0, 2.0, 0.42, 0.12, 0, 0.01)                              # (a plinth, a seat of three cushions, a buttoned back)
            s.box(red, 5.35, y + sy * 0.97, 0.10, 2.06, 0.46, 0.24, 0, 0.03)
            for k in range(3):
                s.box(leather, 4.66 + 0.69 * k, y + sy * 0.94, 0.33, 0.675, 0.56, 0.17, 0, 0.055)
                s.tube(piping, [(4.34 + 0.69 * k, y + sy * 0.665, 0.475), (4.98 + 0.69 * k, y + sy * 0.665, 0.475)], 0.008, 5)
            s.box(red, 5.35, f, 0.30, 2.1, 0.16, 1.0, 0, 0.04)
            tufted(s, leather, T(5.35, f - sy * 0.08, 0.46) @ RZ(0 if sy > 0 else math.pi), 2.04, 0.80, 0.05, 0.20, brass)
            tufted(s, leather, T(5.35, f + sy * 0.08, 0.16) @ RZ(math.pi if sy > 0 else 0), 2.04, 1.06, 0.03, 0.34, brass)      # (its back, to the next one)
            tufted(s, leather, T(4.29, f, 0.14) @ RZ(-HALF), 0.16, 1.1, 0.012, 0.16)
            s.box(wood, 5.35, f, 1.28, 2.2, 0.22, 0.07, 0, 0.02)
            s.tube(brass, [(4.27, f, 1.41), (6.35, f, 1.41)], 0.016, 8)
            for x in (4.36, 5.3, 6.2):
                s.tube(brass, [(x, f, 1.34), (x, f, 1.41)], 0.010, 6)
            for k in range(7):
                s.turned(brass, 4.235, f - 0.075 + 0.15 * (k % 2), 0.2 + 0.17 * k, [(0, 0.008), (0.012, 0)], 8, RY(-HALF))
        s.box(S("plates", "a8a8b0"), 5.06, y + 0.30, 0.77, 0.16, 0.12, 0.15, 0, 0.01)                    # (napkins, sauce, a lamp of its own)
        s.turned(S("plaster", "b02828"), 5.24, y + 0.32, 0.77, [(0, 0), (0.028, 0), (0.030, 0.11), (0.008, 0.15), (0.006, 0.18), (0, 0.18)], 14)
        s.turned(S("plaster", "d8a830"), 5.32, y + 0.33, 0.77, [(0, 0), (0.028, 0), (0.030, 0.11), (0.008, 0.15), (0.006, 0.18), (0, 0.18)], 14)
        s.box(S("planks", "7a4430"), 5.45, y, 0.72, 1.7, 0.80, 0.05, 0, 0.02)
        s.tube(brass, [(5.45, y, 0), (5.45, y, 0.72)], 0.05, 10)
        pendant(s, 5.2, y, 2.15, "ff9848", 34, 4.3, "6a1c20", 0.8, 0.09)
        for k in range(3):
            bottle(s, 5.0 + 0.3 * k, y + s.r.uniform(-0.2, 0.2), 0.77, s.r.choice(["2c5030", "6a3a14", "c8b890"]))
        q = T(4.85, y - 0.1, 0.775)
        for k in range(5):
            slab(s, S("plaster", "e0dccc"), q @ RZ(-0.4 + 0.2 * k) @ T(0, 0.10, 0.001 * k), 0.063, 0.088, 0.001)
    # Cues on the wall, a row of them, and the slate the scores are kept on
    q = wallL(-6.42, -0.95, 1.0)
    for z in (0.12, 1.20):
        slab(s, wood, q, 1.15, 0.05, 0.09, (0, -0.02, z))
    for i in range(6):
        x = -0.45 + 0.18 * i
        if i != 3:
            s.tube(S("planks", ["c8a070", "8a4a30", "d0b080"][i % 3]), [q @ Vector((x, -0.06, 0.12)), q @ Vector((x, -0.055, 0.62)), q @ Vector((x, -0.05, 1.52))], [0.017, 0.013, 0.006], 8)
            s.turned(S("plaster", "18181c"), *(q @ Vector((x, -0.06, 0.13))), [(0.018, 0), (0.0185, 0.22)], 8)
    # A pool table, near
    q = T(-3.35, -2.1, 0) @ RZ(0.42)
    for i in range(9):                                                       # (the sights let into its rails, and a cube of chalk)
        for sx in (-1, 1):
            if i not in (4,):
                s.turned(S("plaster", "e8e0c8"), 0, 0, 0, [(0, 0.0015), (0.010, 0.0)], 8, q @ T(sx * 0.68, -1.0 + 0.25 * i, 0.866))
    slab(s, S("plaster", "3070b8"), q, 0.032, 0.032, 0.03, (0.66, 0.35, 0.882))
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


@room(sky=0.05, fill=("9080a8", 120), exposure=1.44, glow=1.8, rich=1.12, edge=0.25, rims=("ffa050", "a040ff", 100))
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


@room(sky=0.04, lamps=1.3, fill=("6050c0", 50), wet=0.5, exposure=0.92, glow=1.8, rich=1.2, edge=0.25, rims=("28a0ff", "ff2a8a", 60))
def leaderboard(s):
    """The stage where they crown them."""
    s.ground(S("concrete", "5c5868"), -11, -10, 11, 12, 0)
    s.wall(S("brick", "4c4254"), -11, 11, 11, 11, 9, 0.3)
    for x in (-9.5, 9.5):
        s.wall(S("brick", "4c4254"), x, -10 if x < 0 else 11, x, 11 if x < 0 else -10, 9, 0.3)
    steel, dark = S("plates", "8c8c98"), S("plates", "34323c")
    s.box(S("planks", "3c3440"), 0, 6.2, 0, 13, 6.4, 0.5, 0, 0.02)
    line(s, "8a30ff", [(-6.4, 2.94, 0.42), (6.4, 2.94, 0.42)], 90, 2.6, 0.02)
    # Its front: iron panels, bolted, a grille in every other one with a light behind it, footlights along the edge, steps up at the middle
    for i in range(13):
        x = -6.0 + i
        if abs(x) < 1.05:
            continue
        slab(s, S("plates", "4a4654"), T(x, 2.985, 0.20), 0.97, 0.03, 0.34)
        if i % 2:
            slab(s, Glow("ff2a9a" if x > 0 else "28a0ff", 0.8), T(x, 2.965, 0.20), 0.70, 0.01, 0.20)
            for k in range(9):
                slab(s, dark, T(x - 0.32 + 0.08 * k, 2.955, 0.20), 0.022, 0.02, 0.24)
        for dx in (-0.44, 0.44):
            for dz in (0.07, 0.33):
                s.turned(steel, 0, 0, 0, [(0, 0.012), (0.012, 0.008), (0.014, 0)], 8, T(x + dx, 2.965, dz) @ RX(HALF))
        q = T(x, 3.10, 0.50)
        slab(s, dark, q, 0.30, 0.16, 0.05, (0, 0.02, 0.025))
        s.turned(S("plates", "20202a"), 0, 0, 0, [(0, -0.09), (0.075, -0.09), (0.085, 0.09), (0.070, 0.09)], 16, q @ T(0, 0.02, 0.12) @ RX(-HALF * 0.55))
        s.turned(Glow("ffd8a0" if i % 3 else "ff80c0", 2.6), 0, 0, 0, [(0, 0.075), (0.068, 0.075)], 16, q @ T(0, 0.02, 0.12) @ RX(-HALF * 0.55))
    for k in range(3):
        s.box(S("blocks", "5a5664"), 0, 2.86 - 0.30 * k, 0, 2.0, 0.32, 0.42 - 0.14 * k, 0, 0.015)
        s.neon("ffb040", [(-0.98, 2.69 - 0.30 * k, 0.405 - 0.14 * k), (0.98, 2.69 - 0.30 * k, 0.405 - 0.14 * k)], 0.010, 2.0, 0, False)
    # Along the back, a wall of lamps that spells nothing, dim; and towers of lattice with more of them at either end
    for i in range(34):
        for j in range(5):
            x, z = -5.6 + 0.34 * i, 0.72 + 0.34 * j
            lit = 0.25 + 1.5 * max(0.0, math.sin(i * 0.55 + j * 0.9)) ** 3
            s.turned(Glow(["8a3cff", "28a0ff", "ff2a9a"][(i // 12) % 3], lit), 0, 0, 0, [(0, 0.03), (0.030, 0.022), (0.042, 0.0)], 10, T(x, 10.52, z) @ RX(HALF))
            s.turned(steel, 0, 0, 0, [(0.044, 0.0), (0.062, 0.012), (0.066, -0.01)], 10, T(x, 10.53, z) @ RX(HALF))
    slab(s, dark, T(0, 10.60, 1.40), 11.9, 0.08, 1.8)
    for sx, c in ((-1, "28c8ff"), (1, "ff2a9a")):
        truss(s, steel, (sx * 8.35, 8.2, 0.0), (sx * 8.35, 8.2, 8.6), 0.030, 0.36)
        for j in range(4):
            q = T(sx * 8.35, 7.86, 3.1 + 1.2 * j) @ RZ(-sx * 0.5) @ RX(-0.15)
            s.turned(dark, 0, 0, 0, [(0, -0.16), (0.10, -0.15), (0.13, 0.12), (0.12, 0.13), (0.115, 0.10)], 18, q @ RX(HALF))
            s.turned(Glow(c if j % 2 else "ffd8a0", 3.2), 0, 0, 0, [(0, 0.095), (0.112, 0.095)], 18, q @ RX(HALF))
            s.tube(dark, [q @ Vector(v) for v in ((-0.15, 0, -0.02), (-0.16, 0, 0.17), (0.16, 0, 0.17), (0.15, 0, -0.02))], 0.012, 6)
        # what stands about up there: wedges to hear themselves by, a flight case, cables taped down, a bottle or two of water
        for x, y, t in ((sx * 3.9, 3.7, 0.3 * sx), (sx * 5.2, 4.1, 0.55 * sx)):
            q = T(x, y, 0.5) @ RZ(t)
            grid(s, S("plates", "2a2830"), [[q @ Vector(v) for v in ((-0.36, -0.10, 0.02), (0.36, -0.10, 0.02))], [q @ Vector(v) for v in ((-0.36, -0.24, 0.10), (0.36, -0.24, 0.10))], [q @ Vector(v) for v in ((-0.36, 0.10, 0.44), (0.36, 0.10, 0.44))],
                                            [q @ Vector(v) for v in ((-0.36, 0.28, 0.40), (0.36, 0.28, 0.40))], [q @ Vector(v) for v in ((-0.36, 0.28, 0.0), (0.36, 0.28, 0.0))]], False)
            for e in (-0.36, 0.36):
                b = s.mesh(S("plates", "2a2830"))
                b.faces.new([b.verts.new(q @ Vector((e, *v))) for v in ((-0.10, 0.02), (-0.24, 0.10), (0.10, 0.44), (0.28, 0.40), (0.28, 0.0))])
            p = q @ T(0, -0.07, 0.27) @ RX(math.radians(45) - HALF * 0)
            s.turned(S("canvas", "1c1a20"), 0, 0, 0, [(0, -0.05), (0.06, -0.04), (0.13, 0.008), (0.15, 0.012)], 22, p)
            slab(s, Glow("28ff80", 2.0), q @ T(0.29, -0.247, 0.12), 0.03, 0.01, 0.015)
            s.tube(S("plaster", "141418"), [q @ Vector(v) for v in ((0.3, 0.29, 0.06), (0.5, 0.55, 0.012), (0.2, 1.0, 0.012), (0.6 * sx, 1.9, 0.012))], 0.014, 6, 18)
        q = T(sx * 5.55, 5.7, 0.5) @ RZ(0.2 * sx)
        slab(s, S("plates", "3c3a46"), q, 0.95, 0.60, 0.62, (0, 0, 0.36))
        for e in (-0.475, 0.475):
            for f in (-0.30, 0.30):
                slab(s, steel, q, 0.035, 0.035, 0.64, (e, f, 0.36))
        for z_ in (0.055, 0.44, 0.67):
            slab(s, steel, q, 0.98, 0.63, 0.03, (0, 0, z_))
        text(s, S("plaster", "d8d0c0"), "FRAGILE", q @ T(0, -0.306, 0.18), 0.16, 0.004)
    # A microphone, waiting for whoever wins
    s.turned(dark, 0.95, 4.05, 0.5, [(0, 0), (0.16, 0), (0.16, 0.015), (0.03, 0.035), (0.013, 0.06), (0.013, 1.30)], 22)
    s.tube(dark, [(0.95, 4.05, 1.78), (0.92, 3.97, 1.92)], 0.011, 7)
    s.turned(S("plates", "a8a8b0"), 0, 0, 0, [(0.012, -0.13), (0.021, 0.0), (0.030, 0.012), (0.036, 0.04), (0.028, 0.075), (0, 0.088)], 16, T(0.92, 3.95, 1.95) @ RX(0.9))
    # What keeps the crowd off it
    for i in range(9):
        x = -8.8 + 2.2 * i
        if abs(x) < 1.0:
            continue
        q = T(x, 1.75 + 0.05 * math.sin(i * 2.0), 0) @ RZ(0.03 * math.sin(i * 3.1))
        s.tube(steel, [q @ Vector(v) for v in ((-1.05, 0, 0.12), (-1.05, 0, 0.82), (-0.99, 0, 0.88), (0.99, 0, 0.88), (1.05, 0, 0.82), (1.05, 0, 0.12), (-1.05, 0, 0.12))], 0.021, 7)
        for k in range(14):
            s.tube(steel, [q @ Vector((-0.92 + 0.142 * k, 0, 0.12)), q @ Vector((-0.92 + 0.142 * k, 0, 0.88))], 0.009, 5)
        for e in (-0.8, 0.8):
            s.tube(steel, [q @ Vector(v) for v in ((e, -0.32, 0.01), (e, 0, 0.12), (e, 0.32, 0.01))], 0.018, 6)
    # Three steps, each its own metal
    for x, h, w, c, m, k in ((0, 1.35, 2.3, "ffc030", "f0c860", 1.35), (-2.35, 0.95, 2.2, "a0c8ff", "c8d0dc", 1.05), (2.35, 0.70, 2.2, "ff7a38", "d08858", 1.0)):
        s.box(S("blocks", "5a5664"), x, 5.6, 0.5, w, 1.9, h, 0, 0.03)
        s.box(dark, x, 4.64, 0.56, w - 0.24, 0.04, h - 0.14, 0, 0.01)
        rib = int((w - 0.5) / 0.11)                                          # (ribbed, its number let into the front of it, bolts at the corners)
        for i in range(rib + 1):
            slab(s, S("plates", "4c4a58"), T(x - (w - 0.5) / 2 + (w - 0.5) * i / rib, 4.605, 0.5 + h / 2), 0.034, 0.035, h - 0.26)
        slab(s, S("plates", "2a2832"), T(x, 4.585, 0.5 + h * 0.56), 0.62, 0.03, min(0.62, h - 0.22))
        text(s, Glow(c, 1.5), {0: "1", -2.35: "2", 2.35: "3"}[x], T(x, 4.56, 0.5 + h * 0.56 - min(0.20, h * 0.24)), min(0.56, h * 0.62), 0.012)
        for sx in (-1, 1):
            for z_ in (0.60, 0.5 + h - 0.10):
                s.turned(S("brass", "c8a868"), 0, 0, 0, [(0, 0.014), (0.020, 0.010), (0.024, 0)], 10, T(x + sx * (w / 2 - 0.17), 4.62, z_) @ RX(HALF))
        line(s, c, [(x - w / 2 + 0.06, 4.60, 0.5 + h - 0.03), (x + w / 2 - 0.06, 4.60, 0.5 + h - 0.03)], 30, 2.6, 0.018)
        for sx in (-1, 1):
            s.neon(c, [(x + sx * (w / 2 - 0.05), 4.60, 0.56), (x + sx * (w / 2 - 0.05), 4.60, 0.5 + h - 0.06)], 0.014, 2.2)
        cup(s, x, 5.6, 0.5 + h, k, m)
        beam(s, x, 5.2, 7.8, 1.3, 7.2 - h, c if x else "ffe8c0", 0.13, 0.18)
        s.lamp(x, 4.3, 6.6, c if x else "ffe0a8", 420, 0.25, 0)
        # what hangs over each: a long banner, a star for each place
        cloth(s, S("canvas", {"ffc030": "6a4a10", "a0c8ff": "34424e", "ff7a38": "5a2c18"}[c]), T(x, 10.4, 7.6), 1.9, 4.6, 2, 0.08, 0.18, 0, x, 30, 20)
        gold = S("canvas", {"ffc030": "9c7424", "a0c8ff": "566a7c", "ff7a38": "8c4c2c"}[c])     # (sewn on, near the cloth's own colour: the top three's cards hang in front, and bits of it showed)
        text(s, gold, {0: "I", -2.35: "II", 2.35: "III"}[x], T(x, 10.08, 5.75), 1.35, 0.01, 1.3)
        for z_ in (4.86, 6.66):
            slab(s, gold, T(x, 10.08, z_), 1.5, 0.01, 0.05)
        for i in range(5):                                                   # (a star over the number)
            a = TAU * i / 5
            slab(s, gold, T(x, 10.08, 6.98) @ RY(a), 0.075, 0.012, 0.20, (0, 0, 0.09))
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
            for dx in (-0.28, 0.28):                                          # (cones in their rings, a horn over them, handles, corners, a light on the top one)
                s.turned(S("canvas", "2c2a34"), 0, 0, 0, [(0, -0.035), (0.05, -0.03), (0.075, -0.055), (0.10, -0.05), (0.20, 0.012), (0.225, 0.02), (0.24, 0.012)], 28, q2 @ T(dx, -0.46, 0.42) @ RX(HALF))
                s.turned(steel, 0, 0, 0, [(0.236, 0.0), (0.244, 0.022), (0.262, 0.022), (0.268, 0.0)], 28, q2 @ T(dx, -0.46, 0.42) @ RX(HALF))
                for a in range(8):
                    s.turned(dark, 0, 0, 0, [(0, 0.010), (0.010, 0.0)], 6, q2 @ T(dx + 0.252 * math.cos(TAU * a / 8), -0.482, 0.42 + 0.252 * math.sin(TAU * a / 8)) @ RX(HALF))
            slab(s, S("plates", "1c1a22"), q2, 1.02, 0.03, 0.18, (0, -0.455, 0.82))
            for dx in (-0.34, 0.0, 0.34):
                slab(s, S("plates", "5a5866"), q2, 0.30, 0.02, 0.012, (dx, -0.478, 0.82))
            for ex in (-0.6, 0.6):
                for ez in (0.0, 1.0):
                    slab(s, steel, q2, 0.10, 0.94, 0.10, (ex * 0.985, 0, 0.5 + (ez - 0.5) * 0.97))
                s.tube(steel, [q2 @ Vector(v) for v in ((ex * 1.0, -0.12, 0.42), (ex * 1.09, -0.10, 0.44), (ex * 1.09, 0.10, 0.44), (ex * 1.0, 0.12, 0.42))], 0.016, 6)
            if k == 2:
                slab(s, Glow(c, 2.4), q2, 0.07, 0.02, 0.03, (0.48, -0.46, 0.94))
    # (the front rows, hands up: clips.py)
    for i in range(26):
        x = -8.4 + 16.8 * i / 25 + s.r.uniform(-0.2, 0.2)
        y = -2.6 - 2.2 * (1 - (abs(x) / 8.4) ** 1.4) * 0 + s.r.uniform(-0.9, 0.9) + (0.8 if abs(x) > 4 else -0.9)
        away(s, [(x, y, -0.55 if abs(x) < 2.6 else -0.35, math.pi)], 0.45 if abs(x) > 2.4 else 0.0, dark=True, patch=0.6)
    for x, y in spots(s, 240, -7, -1, 7, 6.5, None):                          # confetti
        z = 0.012 if s.r.random() < 0.5 else s.r.uniform(0.6, 6.0)
        slab(s, S("plaster", s.r.choice(["f0c040", "ff4a90", "40b0ff", "e8e0d0"])), T(x, y, z + (0.5 if y > 3 and z < 0.1 else 0)) @ RZ(s.r.uniform(0, 3)) @ RX(s.r.uniform(-1, 1) if z > 0.1 else 0), 0.05, 0.03, 0.002)


@room(sky=0.06, fill=("6080c0", 110), wet=0.7, exposure=1.16, glow=1.8, rich=1.2, edge=0.25, rims=("a040ff", "ff7a30", 90))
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


@room(sky=0.04, fill=("9070c0", 170), exposure=1.6, glow=1.8, rich=1.18, edge=0.25, rims=("ff3ca0", "28b0ff", 170))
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
    # Along the sides: a fire each, everybody's banner
    s.fires = []
    flags = 0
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
            kit.on_cloth(s, wall_(sx * 7.1, y2, 4.9), kit.MARKS[flags % len(kit.MARKS)], 1.02, 1.35, 1.5, 3.4, 2, 0.07, y2 + sx)
            flags += 1
            s.tube(brass, [(sx * 7.0, y2 - 0.85, 4.92), (sx * 7.0, y2 + 0.85, 4.92)], 0.03, 8)
        away(s, [(sx * 5.5, 6.5, 0, -sx * 0.5)], 0.0, (1.06, 1.12), ("12101a", "180e14"), patch=0.0, coats=0.0)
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


def wrapper(s, x, y, z, name=None, k=1.0, turn=None):
    """A pack that's been opened: its foil, torn off at the top, crumpled."""
    r = s.r
    q, h, n = T(x, y, z) @ RZ(r.uniform(0, TAU) if turn is None else turn) @ Matrix.Scale(k, 4), 0.40, r.uniform(0, 99)
    up = lambda u, v: 0.010 + 0.075 * abs(noise.noise(Vector((u * 3.1, v * 3.7, n)))) * (0.35 + 0.65 * math.sin(math.pi * u))                    # noqa: E731
    rows = [[q @ Vector((0.235 * (i / 12 - 0.5) * (1 - 0.10 * abs(noise.noise(Vector((j * 0.4, n, 0.0))))), h * (j / 16 - 0.5) + (0.05 * noise.noise(Vector((i * 0.9, n, 3.0))) if j == 16 else 0.0), up(i / 12, j / 16))) for i in range(13)] for j in range(17)]
    kit.sheet(s, kit.print_of(name or r.choice(kit.PACKS), 0.05, "foil"), rows, (0.121, 0.004, 0.881, 0.87))
    grid(s, S("plates", "b0aeb8"), [[p - Vector((0, 0, 0.004)) for p in row[::-1]] for row in rows])


PACK = {"eye": (0.0, -5.0, 2.0), "at": (0.0, 0.0, -0.226), "fov": 46.0, "ambient": "8c8c98", "wet": 0.3, "glow": 1.3, "rich": 0.95, "edge": 0.3}     # (sat at the table, looking down on it)


@room(sky=0.10, lamps=3.4, fill=("e8ecff", 60), rims=("ffffff", "ffffff", 110), exposure=0.80, **PACK)
def pack(s):
    """The back of the stall, where packs get opened: a table, the room behind it. Lit by nothing but what's over the middle of the table, a white
    light the game gives the pack's own colour (pack_opening.gd, pack_stage.gdshader). Greys, but for what's on the packs and cards, so any colour takes."""
    stall(s)
    s.lamp(0, -3.25, 1.62, "ffffff", 30, 0.16, 0)
    s.lamp(0, 1.2, 2.1, "ffffff", 260, 0.30, 0)
    for sx in (-1, 1):
        s.lamp(sx * 3.4, 2.2, 3.2, "ffffff", 60, 0.35, 0)


@room(file="bg_pack_lamp", sky=0.02, lamps=3.4, fill=("ffd8b0", 6), exposure=0.80, **PACK)
def pack_lamp(s):
    """The same table by its own lamps, with no pack on it yet: the game turns them down when something's about to happen."""
    s.r.seed(sum(map(ord, "pack")))
    stall(s, True)
    s.lamp(0.0, -3.15, 2.45, "ffcc98", 62, 0.16, 0)                                       # (one more over the table, above the picture)


def mat_on(s, x, y, z, w, d, r=0.08):
    """Something to deal on: felt, its corners round, a piped edge, stitched."""
    ring_ = [(x + sx * (w / 2 - r) + r * math.cos(a), y + sy * (d / 2 - r) + r * math.sin(a)) for sx, sy, at in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)) for a in [HALF * (at + k / 7) for k in range(8)]]
    b = s.mesh(paint("Felt|2c2934"))
    top, low = [b.verts.new((*p, z + 0.012)) for p in ring_], [b.verts.new((*p, z)) for p in ring_]
    b.faces.new(top)
    for i in range(len(top)):
        b.faces.new((low[i - 1], low[i], top[i], top[i - 1]))
    b, rows = s.mesh(paint("Felt|17141c")), []                                             # (its piping: once round, rounded over)
    for k in range(7):
        a = math.pi * k / 6
        out = 0.011 - 0.011 * math.cos(a)
        rows.append([b.verts.new((px + (px - x) / (w / 2) * out, py + (py - y) / (d / 2) * out, z + 0.006 + 0.012 * math.sin(a))) for px, py in ring_])
    for r0, r1 in zip(rows, rows[1:]):
        for i in range(len(ring_)):
            b.faces.new((r0[i - 1], r0[i], r1[i], r1[i - 1])).smooth = True
    inner = [(x + (px - x) * (1 - 0.075 / (w / 2)), y + (py - y) * (1 - 0.075 / (d / 2))) for px, py in ring_]
    pts, left = [], 0.0
    for (ax, ay), (bx, by) in zip(inner, inner[1:] + inner[:1]):
        l = math.hypot(bx - ax, by - ay)
        while left < l:
            pts.append((ax + (bx - ax) * left / l, ay + (by - ay) * left / l, math.atan2(by - ay, bx - ax)))
            left += 0.030
        left -= l
    for px, py, a in pts:
        slab(s, S("canvas", "a8a4a4"), T(px, py, z + 0.0125) @ RZ(a), 0.018, 0.0034, 0.002)


def stall(s, lit=False):
    """The set both are filmed in. lit: its own lamps on."""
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
    # Overhead: chains, hooks, wires
    for x, y, z, a in ((-2.95, 1.8, 1.35, 0.35), (2.75, 2.4, 1.45, -0.30), (-2.2, 3.6, 1.72, 0.15)):
        hoist(s, x, y, z + 0.18, 3.62, 1.25, a, y > 0)
    for i in range(7):
        s.cable((-5.4, s.r.uniform(-1, 5), 3.6), (5.4, s.r.uniform(-1, 5), 3.6), s.r.uniform(0.2, 0.6), s.r.uniform(0.008, 0.018), S("plaster", "2c2c30"))
    for x, y, z in ((-1.55, -1.15, 1.66), (1.62, -1.05, 1.63)):                           # (out, or on: the same shapes, so what's scattered about lies where it did)
        pendant(s, x, y, z, "ffc890" if lit else "0c0c0c", 15 if lit else 0.001, 3.9, "4c545c", 0.80, 0.12 if lit else 0.0001)
    # The table: old planks bound in iron, scorched and ringed by what's stood on it
    top = 0.96
    for i in range(10):
        s.box(S("planks", ["8c7c6c", "7c6e60", "948472", "84766a"][(i * 7) % 4]), 0, -5.05 + 0.29 * i, top - 0.07, 5.4, 0.283, 0.07, 0, 0.010)
    s.box(S("planks", "6c6054"), 0, -2.33, 0, 5.4, 0.06, top - 0.07, 0, 0)
    s.box(S("plates", "7c7a7c"), 0, -2.30, top - 0.085, 5.5, 0.035, 0.095, 0, 0.008)
    for i in range(12):
        s.turned(S("plates", "a0a0a4"), 0, 0, 0, [(0, 0.014), (0.012, 0.010), (0.017, 0)], 10, T(-2.5 + 0.455 * i, -2.345, top + 0.001))
    for x, y, r in ((-1.42, -3.30, 0.052), (-1.35, -3.36, 0.052), (1.30, -3.42, 0.047), (0.62, -2.47, 0.050), (-0.70, -2.42, 0.046)):
        s.turned(S("planks", "4c4038"), x, y, top, [(r - 0.006, 0.0006), (r - 0.004, 0.0012), (r + 0.003, 0.0012), (r + 0.005, 0.0006)], 40)
    mat_on(s, 0, -3.28, top, 1.98, 1.16)
    # What's been left round it: the packs still to open, what others got, what they paid with
    kit.packs_in(s, T(-0.30, -2.46, top) @ RZ(0.10), "mixed", 3, 3, 0.36, False, "5c5860", 0.05)       # (whichever pack is being opened, it could be out of this one)
    kit.packs_in(s, T(-1.82, -2.56, top) @ RZ(0.42), None, 3, 1, 0.36, False, "5c5860", 0.05)
    kit.pile(s, T(0.44, -2.50, top) @ RZ(-0.16), 22, 0.28, None, 0.02, False)
    slab(s, S("canvas", "a04040"), T(0.44, -2.50, top) @ RZ(-0.16), 0.202, 0.010, 0.107, (0, 0.03, 0.0535))
    kit.fan(s, T(0.86, -2.70, top) @ RZ(-0.24), 5, 0.27, 0.20)
    kit.card(s, T(-1.22, -3.02, top + 0.004) @ RZ(0.62) @ kit.FLAT, 0.28)
    kit.card(s, T(1.27, -3.36, top + 0.004) @ RZ(-0.40) @ kit.FLAT, 0.28)
    wrapper(s, -1.44, -2.78, top, None, 0.95, 0.9)
    wrapper(s, 1.46, -3.08, top, None, 0.90, -0.5)
    wrapper(s, -1.36, -3.44, top, None, 0.85, 2.3)
    for x, y, n, a in ((-1.18, -2.47, 2, 0.2), (-0.98, -2.42, 1, -0.3), (1.12, -2.44, 1, 0.5)):
        notes(s, T(x, y, top) @ RZ(a), n)
    for x, y, n in ((-1.13, -2.68, 6), (-1.06, -2.73, 3), (-1.17, -2.76, 1), (1.18, -3.02, 3), (1.25, -3.08, 1), (0.66, -2.43, 4), (0.73, -2.47, 1), (-1.14, -3.32, 1)):
        coins(s, x, y, top, n)
    # The cat's crate, a case of somebody's, bottles and a glass, a mug, an ashtray, a knife, a jeweller's glass, dice, a bell
    s.crate(1.42, -2.60, top, 0.235, 0.22, "9c8a74")
    case(s, 2.02, -2.52, top, -0.36, "6c6c74", None, 0.58)
    bottle(s, -2.18, -2.86, top, "8c9c90", False, 1.15)
    bottle(s, 1.72, -2.80, top, "a89478", False, 1.05)
    s.turned(paint("Glass|c8c8c0"), 1.64, -2.96, top, [(0, 0), (0.036, 0), (0.042, 0.095), (0.038, 0.095), (0.033, 0.008)], 20)
    s.turned(paint("Glass|a89070"), 1.64, -2.96, top, [(0, 0.008), (0.033, 0.008), (0.036, 0.042), (0, 0.042)], 20)
    kit.mug(s, T(-1.60, -3.14, top) @ RZ(2.4), "b8b4b0", 0.62)
    s.turned(paint("Glass|a8a8a0"), 1.10, -2.86, top, [(0, 0.010), (0.062, 0.010), (0.076, 0.034), (0.083, 0.034), (0.070, 0.0), (0, 0)], 28)
    s.tube(S("plaster", "d8d0c0"), [(1.16, -2.88, top + 0.036), (1.235, -2.915, top + 0.050)], 0.0065, 8)
    q = T(-1.28, -3.74, top + 0.012) @ RZ(0.9)
    slab(s, S("planks", "7c6858"), q, 0.13, 0.026, 0.020, (-0.07, 0, 0))
    slab(s, S("plates", "d0d0d8"), q, 0.14, 0.020, 0.004, (0.065, 0, 0))
    q = T(0.10, -2.44, top) @ RZ(0.5)
    s.turned(S("brass", "b0a898"), *(q @ Vector((0, 0, 0))), [(0.030, 0.0), (0.040, 0.0), (0.043, 0.040), (0.030, 0.052), (0.026, 0.050), (0.026, 0.0)], 26)
    s.turned(paint("Glass|d8e0e8"), *(q @ Vector((0, 0, 0))), [(0, 0.036), (0.026, 0.032)], 20)
    for x, y, a in ((-1.06, -2.90, 0.3), (-1.13, -2.97, 0.9), (1.20, -3.56, 0.5)):
        kit.die(s, T(x, y, top) @ RZ(a), 0.62)


# ── Out of doors: the main menu's alley, the rooftop behind the fight modes, the yard where people wait for a fight ──────────────

NEONS = ("ff2a9a", "8a3cff", "28c8ff", "ff5a2a", "4060ff", "28e0c0")
BOLD = "BarlowCondensed-ExtraBoldItalic.ttf"


def night(s, low, high, cloud, far=230.0, lift=0.0):
    """The sky, seen from below: what colour it is over the roofs, overhead, and where the town lights the clouds."""
    s.turned(paint("Night|%.3g|%s|%s|%s" % (lift, low, high, cloud)), 0, 0, -60, [(far, 0), (far, 240)], 64, None, True)


def tag(s, line, q, size, face, edge="141018", lean=0.0):
    """Sprayed on a wall: a fat dark outline, a light one inside it, then the colour."""
    q = q @ RY(lean) @ Matrix.Diagonal((1, 0.02, 1, 1))                      # (paint, not letters standing off it)
    light = "".join("%02x" % min(255, int(int(face[i:i + 2], 16) * 0.55 + 118)) for i in (0, 2, 4))
    text(s, S("plaster", edge), line, q @ T(0, -0.003, 0), size, 0.002, None, size * 0.075, BOLD)
    text(s, S("plaster", light), line, q @ T(0, -0.10 - size * 0.075, 0), size, 0.002, None, size * 0.030, BOLD)
    text(s, S("plaster", face), line, q @ T(0, -0.25 - size * 0.105, 0), size, 0.002, None, 0.0, BOLD)


def pane_in(s, q, w=1.1, h=1.75, lit=None, ac=False, blind=0.0):
    """A sash window on a wall: q's its middle, facing -Y; blind: how far down it's pulled."""
    st, fr = S("concrete", "8c8078"), S("planks", "3a3430")
    slab(s, st, q, w + 0.42, 0.26, 0.13, (0, -0.10, -h / 2 - 0.10))
    slab(s, st, q, w + 0.34, 0.18, 0.22, (0, -0.06, h / 2 + 0.13))
    slab(s, Glow(lit, 0.34) if lit else paint("Glass|10141c"), q, w, 0.02, h, (0, -0.012, 0))
    for x in (-w / 2, 0, w / 2):
        slab(s, fr, q, 0.06, 0.07, h, (x, -0.035, 0))
    for z in (-h / 2, 0, h / 2):
        slab(s, fr, q, w, 0.08, 0.06, (0, -0.035, z))
    if lit:                                                                  # curtains, what's on the sill
        for sx in (-1, 1):
            cloth(s, S("canvas", s.r.choice(["7a4a3c", "6a5a48", "4c4a60"])), q @ T(sx * w * 0.36, -0.020, h / 2), w * 0.28, h * 0.98, 3, 0.012, 0, 0, sx + h, 14, 4, 0.2)
        s.turned(S("canvas", "141014"), 0, 0, 0, [(0, 0), (0.07, 0.0), (0.09, 0.14), (0, 0.15)], 12, q @ T(w * 0.12, -0.03, -h / 2 + 0.02))
        s.rock(S("canvas", "141c14"), *(q @ Vector((w * 0.12, -0.03, -h / 2 + 0.16))), 0.26, 0.08, 0.30, 3, 0.4, 2, 0, True)
    if blind:
        slab(s, S("canvas", "8a7c68"), q, w - 0.05, 0.01, h * blind, (0, -0.026, h / 2 - h * blind / 2))
    if ac:
        slab(s, S("plates", "8c9098"), q, 0.74, 0.62, 0.46, (0, -0.30, -h / 2 + 0.24))
        for i in range(8):
            slab(s, S("canvas", "101014"), q, 0.62, 0.01, 0.022, (0, -0.615, -h / 2 + 0.08 + 0.046 * i))


def stairs_out(s, q, floors, first=3.2, up=3.0, tint="54504e"):
    """A fire escape: q stands at the wall's foot, facing -Y. Gratings, rails, steps, the ladder that's never quite let down."""
    m = S("plates", tint)
    P = lambda a, b, c: q @ Vector((a, b, c))                                # noqa: E731
    for f in range(floors):
        z = first + up * f
        for k in range(19):
            slab(s, m, q, 0.022, 1.15, 0.05, (-1.62 + 0.18 * k, -0.60, z))
        for y in (-0.05, -1.17):
            slab(s, m, q, 3.4, 0.05, 0.10, (0, y, z - 0.03))
        for h_ in (0.52, 1.0):
            s.tube(m, [P(-1.68, -0.02, z + h_), P(-1.68, -1.17, z + h_), P(1.68, -1.17, z + h_), P(1.68, -0.02, z + h_)], 0.020, 6)
        for a in [-1.68 + 0.28 * k for k in range(13)]:
            s.tube(m, [P(a, -1.17, z), P(a, -1.17, z + 1.0)], 0.011, 4)
        for a in (-1.5, 1.5):
            s.tube(m, [P(a, -1.1, z - 0.05), P(a, 0.0, z - 0.95)], 0.024, 6)
        if f < floors - 1:
            d = 1 if f % 2 else -1
            for y in (-0.30, -0.86):
                a, b = P(-1.25 * d, y, z), P(1.15 * d, y, z + up)
                s.tube(m, [a, b], 0.032, 6)
                s.tube(m, [a + Vector((0, 0, 0.85)), b + Vector((0, 0, 0.85))], 0.014, 5)
            for k in range(11):
                t = (k + 0.5) / 11
                slab(s, m, q, 0.24, 0.56, 0.025, ((-1.25 + 2.4 * t) * d, -0.58, z + up * t))
    for a in (0.9, 1.3):                                                     # its ladder
        s.tube(m, [P(a, -1.05, 1.75), P(a, -1.05, first + 1.0)], 0.020, 6)
    for k in range(8):
        s.tube(m, [P(0.9, -1.05, 1.9 + 0.3 * k), P(1.3, -1.05, 1.9 + 0.3 * k)], 0.014, 5)


def shopfront(s, q, w, h, line=None, colour="8a8078", seed=0):
    """A roller shutter in its box, down, somebody's name on it."""
    m = S("plates", colour)
    n = int(h / 0.10)
    for i in range(n):
        slab(s, m, q, w, 0.05, 0.088, (0, -0.05 - 0.018 * (i % 2), 0.05 + 0.10 * i))
    for sx in (-1, 1):
        slab(s, S("plates", "4c4a4c"), q, 0.14, 0.16, h + 0.1, (sx * (w / 2 + 0.05), -0.07, h / 2))
    slab(s, S("plates", "5c585a"), q, w + 0.3, 0.42, 0.42, (0, -0.16, h + 0.2))
    slab(s, S("concrete", "7c7672"), q, w + 0.5, 0.5, 0.14, (0, -0.1, h + 0.5))
    if line:
        tag(s, line[0], q @ T(0, -0.10, h * 0.48), min(h * 0.44, w / max(2, len(line[0])) * 1.5), line[1], "100c14", -0.05)


def blade(s, colour, x, y, z, w, h, word, sx=0):
    """A sign standing out from a wall, read from the street: a dark box, its letters in tubes, a line of light round it."""
    q = T(x, y, z + h / 2)
    slab(s, S("plates", "24222c"), q, w, 0.18, h)
    slab(s, S("plates", "3c3a46"), q, w + 0.06, 0.12, h + 0.06, (0, 0.03, 0))
    n = len(word)
    for i, c in enumerate(word):
        text(s, Glow(colour, 3.0), c, q @ T(0, -0.13, h * (0.5 - (i + 0.5) / n)), min(h / n * 0.62, w * 0.72), 0.02, None, 0.020)
    a, b = w / 2 - 0.06, h / 2 - 0.06
    s.neon(colour, [q @ Vector((u, -0.115, v)) for u, v in ((-a, -b), (a, -b), (a, b), (-a, b))], 0.016, 2.0, close=True, holder=False)
    for dz in (-0.32, 0.32):
        s.box(S("plates", "303036"), x + math.copysign(w / 2 + 0.2, x), y, z + h * (0.5 + dz), 0.5, 0.05, 0.05, bevel=0)
    s.lamp(x, y - 0.8, z + h / 2, colour, 70, 0.4, 0)


def skip(s, x, y, turn, tint="3c5a4c", full=True):
    """A dumpster with its lid up."""
    q, g = T(x, y, 0) @ RZ(turn), S("plates", tint)
    for a, b, c, w, d, h in ((0, 0.62, 0.78, 2.1, 0.07, 1.12), (0, -0.62, 0.68, 2.1, 0.07, 0.92), (-1.05, 0, 0.72, 0.07, 1.24, 1.0), (1.05, 0, 0.72, 0.07, 1.24, 1.0), (0, 0, 0.26, 2.0, 1.2, 0.10)):
        slab(s, g, q, w, d, h, (a, b, c))
    for i in range(6):
        slab(s, g, q, 0.07, 0.07, 0.86, (-0.9 + 0.36 * i, -0.68, 0.68))
    slab(s, g, q, 2.2, 0.12, 0.09, (0, -0.66, 1.14))
    for sx in (-1, 1):
        slab(s, S("plates", "2c2c30"), q, 0.10, 0.5, 0.16, (sx * 1.14, 0, 0.84))
        for sy in (-1, 1):
            s.turned(S("canvas", "121214"), 0, 0, 0, [(0, -0.04), (0.10, -0.04), (0.10, 0.04), (0, 0.04)], 16, q @ T(sx * 0.85, sy * 0.5, 0.10) @ RX(HALF))
    slab(s, S("canvas", "1a1a20"), q @ T(0, 0.64, 1.34) @ RX(-0.75), 2.14, 1.26, 0.05, (0, -0.62, 0))
    if full:
        for i in range(7):
            p = q @ Vector((s.r.uniform(-0.8, 0.8), s.r.uniform(-0.35, 0.3), 1.02))
            s.rock(S("canvas", "18181e"), p.x, p.y, p.z, 0.62, 0.55, 0.42, i, 0.25, 2, i, True)


def drum_fire(s, x, y, k=1.0, tall=1.0, power=130):
    """A fire in an oil drum."""
    s.turned(S("plates", "6a4434"), x, y, 0, [(a * k, b * k) for a, b in ((0.29, 0), (0.30, 0.3), (0.32, 0.31), (0.30, 0.33), (0.30, 0.6), (0.32, 0.61), (0.30, 0.63), (0.30, 0.90), (0.27, 0.90), (0.27, 0.6))], 28)
    for i in range(5):
        a = TAU * i / 5 + 0.4
        slab(s, Glow("ff6a18", 2.0), T(x, y, 0.20 * k) @ RZ(a) @ T(0, -0.296 * k, 0), 0.05 * k, 0.02, 0.11 * k)
    s.turned(Glow("ff7a20", 2.0, "lava"), x, y, 0.76 * k, [(0, 0.03), (0.27 * k, 0)], 20)
    s.fires += [(x + 0.03, y, 0.74 * k, tall, "ffa040"), (x - 0.08, y + 0.02, 0.74 * k, tall * 0.8, "ff9030")]
    s.lamp(x, y - 0.1, 1.45 * k, "ff8a30", power, 0.14, 0)


def lattice(s, m, a, b, r=0.05, w=0.5, n=8):
    """Two bars with bracing between them."""
    a, b = Vector(a), Vector(b)
    side = (b - a).cross(Vector((0, 1, 0))).normalized() * w / 2
    for k in (-1, 1):
        s.tube(m, [a + side * k, b + side * k], r, 7)
    for i in range(n):
        p, q = a.lerp(b, i / n), a.lerp(b, (i + 1) / n)
        s.tube(m, [p + side * (1 if i % 2 else -1), q - side * (1 if i % 2 else -1)], r * 0.55, 5)


def neon_town(s, y0, y1, x0, x1, low, high, n, seed, z=-20, tint="4a4868"):
    """Towers a way off, some with light up their edges, some with signs on them."""
    r = random.Random(seed)
    for i in range(n):
        x, y = x0 + (x1 - x0) * (i + r.uniform(-0.35, 0.35)) / n, r.uniform(y0, y1)
        w, d, h = r.uniform(4, 8.5), r.uniform(4, 8), r.uniform(low, high)
        s.front(x, y, w, d, h - z, tint, 0, z, roof=False)
        top, k = h, r.random()
        if k < 0.5:                                                          # stepped, a mast on it
            for j in range(r.randint(1, 3)):
                w, d = w * 0.68, d * 0.68
                e = r.uniform(1.4, 4.5)
                s.box(paint("City|" + tint), x, y, top, w, d, e, 0, 0)
                top += e
            s.tube(S("plates", "4a4a58"), [(x, y, top), (x, y, top + r.uniform(3, 8))], [0.12, 0.03], 5)
            s.turned(Glow("ff2a20", 5), x, y, top + 3.0, [(0, -0.12), (0.14, 0), (0, 0.12)], 8)
        c = r.choice(NEONS)
        if r.random() < 0.55:
            for sx in (-1, 1) if r.random() < 0.5 else (r.choice((-1, 1)),):
                s.box(Glow(c, r.uniform(1.2, 2.6)), x + sx * w * 0.42, y - d / 2 - 0.08, r.uniform(-2, h * 0.4), 0.16, 0.1, h * r.uniform(0.35, 0.6), bevel=0)
        if r.random() < 0.35:                                                # a sign down its front: marks, no words
            zz, ww = h * r.uniform(0.35, 0.8), r.uniform(1.0, 1.8)
            s.box(S("plates", "1c1c28"), x, y - d / 2 - 0.2, zz - 3.2, ww, 0.2, 5.2, bevel=0)
            for j in range(5):
                s.box(Glow(c, 1.7), x + r.uniform(-0.1, 0.1), y - d / 2 - 0.34, zz - 2.9 + j, ww * r.uniform(0.45, 0.8), 0.05, 0.5, bevel=0)


def crowd(s, places, up=0.25, k=(0.92, 1.06), tops=("1c1826", "18202c", "2a1a1a", "1c2420", "261622", "2c2a32", "3a1c24", "1c2c3c"), dark=False, patch=0.45, coats=0.45):
    """People: (x, y, z, which way they face), dressed for the night: coats, hoods, caps. dark: they stand against the light, shapes and an edge."""
    r = s.r
    for x, y, z, a in places:
        was = sways.mark(s)
        top, legs = r.choice(tops), r.choice(["14141a", "1a1c28", "1e1a18"])
        who = r.choice(folk(s))
        crown = max(v.co.z for v in who.vertices)
        mats = {"skin": S("plaster", r.choice(["6a4a3c", "8c6852", "4c3228", "7a5644"])), "top": S("canvas", top), "legs": S("canvas", legs), "shoes": S("canvas", "0c0c10"), "hair": S("canvas", r.choice(["100c0c", "1a120e", "38241a", "4a1a2a"]))}
        if dark:
            top = r.choice(["08080e", "0a0c12", "100a0e", "0c0a0a"])
            mats = {k_: S("canvas", c) for k_, c in {"skin": "20140e", "top": top, "legs": "07070a", "shoes": "050507", "hair": "060405"}.items()}
        arms = tuple(r.uniform(0.55, 1.05) if r.random() < up else r.uniform(0.0, 0.08) for _ in (0, 1))
        coat = r.random() < coats
        q = T(x, y, z) @ RZ(a + r.uniform(-0.25, 0.25)) @ Matrix.Scale(r.uniform(*k), 4)
        figure(s, q, lambda w, m=mats: m[w], arms, r.uniform(0.86, 0.98), 0.045 if coat else 0.030, r.uniform(0.42, 0.60) if coat else 0.88, who)
        # A jacket or a coat hanging off the shoulders
        hem, wide, sd = (r.uniform(0.40, 0.62) if coat else r.uniform(0.80, 0.90)), r.uniform(0.96, 1.08), r.uniform(0, 50)
        rows = []
        for j in range(13):
            v = j / 12
            zz = 1.44 + (hem - 1.44) * v
            rad = wide * (0.118 + 0.112 * min(1.0, v / 0.14) ** 0.6 + 0.004 * math.sin(v * 9) + (0.045 * v if coat else 0.012 * v))
            row = []
            for i in range(28):
                a_ = TAU * i / 28
                f = 1 + 0.085 * v * math.sin(a_ * 7 + 2.4 * noise.noise(Vector((a_, v * 2, sd)))) + 0.10 * noise.noise(Vector((math.cos(a_) * 1.6, math.sin(a_) * 1.6 + v * 2.2, sd)))
                row.append(q @ Vector((rad * f * math.cos(a_), rad * f * math.sin(a_) * 0.86 - 0.006, zz)))
            rows.append(row + row[:1])
        grid(s, mats["top"], rows)
        own = random.Random(x * 31.7 + y * 7.3)
        if own.random() < patch and kit.MARKS:                               # (their crew's colours across the back)
            def back(a_, zz):
                v = (zz - 1.44) / (hem - 1.44)
                rad = wide * (0.118 + 0.112 * min(1.0, v / 0.14) ** 0.6 + 0.004 * math.sin(v * 9) + (0.045 * v if coat else 0.012 * v))
                f = 1 + 0.085 * v * math.sin(a_ * 7 + 2.4 * noise.noise(Vector((a_, v * 2, sd)))) + 0.10 * noise.noise(Vector((math.cos(a_) * 1.6, math.sin(a_) * 1.6 + v * 2.2, sd)))
                return q @ Vector(((rad * f + 0.009) * math.cos(a_), (rad * f + 0.009) * math.sin(a_) * 0.86 - 0.006, zz))
            kit.sheet(s, kit.print_of(own.choice(kit.MARKS), 0.05 if dark else 0.03, "cloth"), [[back(HALF - 0.62 + 1.24 * i / 10, 1.045 + 0.028 * j) for i in range(11)] for j in range(11)])
        w = r.random()
        if w < 0.24:                                                         # a hood up
            s.turned(mats["top"], 0, 0, 0, [(0.158, 1.39), (0.136, 1.46), (0.122, crown - 0.24), (0.120, crown - 0.14), (0.100, crown - 0.05), (0.055, crown + 0.005), (0, crown + 0.022)], 18, q @ T(0, 0.045, 0) @ Matrix.Diagonal((0.88, 1.04, 1, 1)))
        elif w < 0.72:                                                       # a cap, or a woollen one
            m = S("canvas", r.choice(["0c0c12", "2a0c10", "0c1420"] if dark else ["2c2c34", "6a1c24", "1c3048", "3c3420"]))
            s.turned(m, 0, 0, 0, [(0.106, crown - 0.125), (0.110, crown - 0.085), (0.092, crown - 0.02), (0.05, crown + 0.012), (0, crown + 0.02)], 18, q @ T(0, 0.012, 0) @ Matrix.Diagonal((0.92, 1.08, 1, 1)))
            if w < 0.60:
                slab(s, m, q @ T(0, -0.150, crown - 0.112) @ RX(0.14), 0.17, 0.12, 0.012)
        sways.done(s, was, "person", 0.055)


def away(s, *of, **how):
    """Still figures who stood here before clips.py's people did: only their dice are thrown, so all that's built after them stays where it was."""
    gone = Set("away", 1)
    gone.r = s.r
    crowd(gone, *of, **how)


@room(file="menu_background", eye=(1.15, -8.2, 1.55), at=(-3.05, 4.0, 2.45), fov=50.0, sky=0.10, lamps=3.0, fill=("6070c8", 60), wet=0.9, exposure=1.5, glow=1.8, rich=1.24, edge=0.24, window=(1.0, 1.65), front=0.10, lit=2.4,
      haze=(0.085, 0.026, 0.115), clear_to=17.0, thick=0.018)
def alley(s):
    """Where it all starts. The street's at the far end, right of the middle: it shines up the wet floor between the menu's signs."""
    s.fires = []
    night(s, "4a1c70", "070a1c", "7a30a0")
    s.ground(S("asphalt", "8c8c98"), -4.6, -12, 4.6, 36, 0, 0.035, 1.4)
    for i in range(130):                                                     # setts down the middle, where the water runs
        for k in range(3):
            s.box(S("blocks", "7c7a84"), 0.55 + 0.20 * (k - 1) + s.r.uniform(-0.01, 0.01), -11.6 + 0.36 * i + 0.12 * (k % 2), -0.030, 0.185, 0.33, 0.05, s.r.uniform(-0.03, 0.03), 0.012)
    for sx in (-1, 1):
        s.box(S("concrete", "8c8a8c"), sx * 4.15, 12, 0, 1.0, 48, 0.13, bevel=0.02)
    # The left side: a shop with its shutter down, a door with a lamp, a loading bay
    lw = S("brick", "a88c84")
    s.wall(lw, -4.65, -12, -4.65, 9.0, 15, 0.4, 0, ())
    s.wall(S("brick", "8c8490"), -4.95, 9.0, -4.95, 21.0, 11, 0.4)
    s.wall(S("blocks", "7c7884"), -4.55, 21.0, -4.55, 36, 17, 0.4)
    for y in (-2.9, 3.3, 9.0):
        s.box(S("brick", "9c8078"), -4.40, y, 0, 0.24, 0.55, 15, 0, 0.015)
    s.box(S("concrete", "847c78"), -4.42, -1.5, 3.55, 0.26, 21, 0.26, 0, 0.02)
    shopfront(s, wallL(-4.44, 0.15, 0.13), 3.6, 2.75, ("NO KINGS", "e02c80"), "8c8890")
    shopfront(s, wallL(-4.73, 12.3, 0.13), 3.0, 2.7, ("OWED", "28a8c8"), "7c7880")
    q = wallL(-4.44, 6.2, 0.13)                                              # the door
    slab(s, S("plates", "4c6468"), q, 1.15, 0.07, 2.2, (0, -0.03, 1.1))
    for a in (-0.68, 0.68):
        slab(s, S("concrete", "8c847c"), q, 0.20, 0.14, 2.5, (a, -0.04, 1.25))
    slab(s, S("concrete", "8c847c"), q, 1.7, 0.30, 0.20, (0, -0.10, 2.55))
    slab(s, S("canvas", "0c0c10"), q, 0.34, 0.02, 0.24, (0, -0.075, 1.72))
    slab(s, S("plates", "b0b0b4"), q, 0.05, 0.07, 0.16, (0.42, -0.10, 1.05))
    s.turned(S("plates", "2c3038"), -4.12, 6.2, 2.95, [(0.03, 0.20), (0.20, 0.03), (0.19, 0.03)], 22)
    s.turned(Glow("ffb868", 6), -4.12, 6.2, 2.96, [(0, 0), (0.06, 0.02), (0.05, 0.09)], 14)
    s.lamp(-4.0, 6.2, 2.78, "ffa850", 80, 0.08, 0)
    beam(s, -4.05, 6.2, 2.95, 0.9, 2.7, "ffb060", 0.07, 0.16)
    for i in range(3):
        s.box(S("concrete", "8a8684"), -3.95 + 0.0 * i, 6.2, 0.13, 0.55 - 0.16 * i, 1.7, 0.0 + 0.10 * (i + 1), 0, 0.012)
    stairs_out(s, wallL(-4.45, 3.4, 0), 4, 3.95, 3.1)
    stairs_out(s, wallL(-4.75, 15.6, 0), 3, 3.4, 3.0)
    lit = {(0, 0): "ffb060", (2, 1): "ffc890", (4, 0): "a0c0ff", (3, 2): "ffa850", (5, 1): "ff70b0", (1, 2): "ffb868", (6, 0): "ffc070"}
    for i, y in enumerate((-4.6, -1.0, 1.6, 4.9, 7.4, 11.0, 14.0, 18.2)):
        for j, z in enumerate((5.05, 8.15, 11.2)):
            pane_in(s, wallL(-4.45 if y < 9 else -4.75, y, z), 1.15, 1.8, lit.get((i, j)), (i * 3 + j) % 4 == 1, s.r.choice([0, 0, 0.3, 0.6]))
    for (i, j), c in lit.items():
        s.lamp(-3.9, (-4.6, -1.0, 1.6, 4.9, 7.4, 11.0, 14.0, 18.2)[i], (5.05, 8.15, 11.2)[j], c, 16, 0.4, 0)
    # The right side
    s.wall(S("brick", "8c848c"), 4.65, 7.0, 4.65, -12, 13, 0.4)
    s.wall(S("brick", "a0887c"), 4.95, 19.5, 4.95, 7.0, 16, 0.4)
    s.wall(S("blocks", "6c6876"), 4.6, 36, 4.6, 19.5, 12, 0.4)
    for y in (-1.6, 7.0, 13.2):
        s.box(S("brick", "8c7c80"), 4.42, y, 0, 0.26, 0.6, 13, 0, 0.015)
    stairs_out(s, wallR(4.45, 3.0, 0), 4, 3.4, 3.0)
    stairs_out(s, wallR(4.75, 16.0, 0), 3, 3.8, 3.0)
    shopfront(s, wallR(4.73, 10.2, 0.13), 3.4, 2.8, ("RUN IT", "ff6a28"), "84807c")
    for i, y in enumerate((-0.2, 1.4, 4.8, 9.0, 11.6, 16.8)):
        for j, z in enumerate((4.7, 7.7, 10.7)):
            pane_in(s, wallR(4.45 if y < 7 else 4.75, y, z), 1.1, 1.75, {(1, 0): "ffb868", (3, 1): "a0c0ff", (4, 0): "ffb060", (2, 2): "ff80c0", (5, 1): "ffc070"}.get((i, j)), (i + j * 2) % 4 == 2, s.r.choice([0, 0, 0.4]))
    # The street at the end of it, the town going up behind
    s.ground(S("asphalt", "6c6c7c"), -34, 36, 40, 50, -0.03)
    r = random.Random(5)
    for x, y, w, h, c in ((-9.5, 56, 9, 30, "8a3cff"), (-0.5, 60, 7, 46, "ff2a9a"), (7.0, 54, 6, 24, "28c8ff"), (14, 62, 9, 40, "8a3cff"), (-20, 60, 10, 38, "28c8ff"), (24, 58, 10, 28, "ff2a9a"), (3.4, 74, 8, 62, "28c8ff"), (-7, 78, 8, 54, "ff2a9a"), (13, 82, 10, 70, "ff2a9a")):
        s.front(x, y, w, 7, h + 4, "50486c", 0, -4, roof=False)
        for sx in (-1, 1):
            s.box(Glow(c, 2.6), x + sx * (w / 2 - 0.5), y - 3.6, 1, 0.20, 0.12, h * r.uniform(0.55, 0.9), bevel=0)
        for k in range(int(h / 6)):
            if r.random() < 0.5:
                s.box(Glow(r.choice(NEONS), 1.8), x + r.uniform(-w * 0.2, w * 0.2), y - 3.62, 3 + 6 * k, r.uniform(0.8, 2.4), 0.1, r.uniform(0.5, 3.2), bevel=0)
    neon_town(s, 92, 150, -70, 90, 34, 86, 22, 4, -10)
    for x, y, c, a, n in ((-1.6, 38.5, "ff2a9a", 0.0, "a"), (3.0, 39, "28c8ff", 0, "b"), (0.6, 37.5, "ffb060", 0, "c")):
        s.lamp(x, y, 3.2, c, 900, 0.9, 0)
    s.lamp(1.0, 33, 4.0, "ff5ac0", 520, 0.9, 0)
    s.lamp(0.4, 24, 5.6, "8a60ff", 190, 0.8, 0)
    q = T(0.7, 50, 6.0)                                                      # the board over the street
    slab(s, S("plates", "1c1826"), q, 9.6, 0.4, 5.0)
    slab(s, Glow("ff2a9a", 0.10), q, 9.2, 0.1, 4.6, (0, -0.2, 0))
    text(s, Glow("fff0e0", 2.6), "ALLEYWAY", q @ T(0, -0.35, 1.05), 1.75, 0.05, 8.6, 0.0, BOLD)
    text(s, Glow("ff50b0", 3.0), "BRAWLERS", q @ T(0, -0.35, -1.05), 1.75, 0.05, 8.6, 0.0, BOLD)
    s.neon("28c8ff", [q @ Vector((u, -0.35, v)) for u, v in ((-4.6, -2.3), (4.6, -2.3), (4.6, 2.3), (-4.6, 2.3))], 0.07, 2.4, close=True, holder=False)
    for x in (-2.4, 3.8):
        s.tube(S("plates", "3c3a46"), [(x, 50.4, 0), (x, 50.4, 4)], 0.22, 8)
    wreck(s, -1.9, 38.2, 0, 0.10, "2c3c5a", 0.0, 3)                          # a car waiting across the way out, its lamps on
    for yy in (-0.58, 0.58):
        s.turned(Glow("fff0d0", 7), 0, 0, 0, [(0, 0.04), (0.10, 0.0)], 16, T(0.22, 38.2 + yy, 0.62) @ RY(HALF))
    s.lamp(1.4, 38.2, 0.8, "ffe8c8", 380, 0.1, 0)
    crowd(s, [(0.9, 33.0, 0, 0.3), (1.35, 33.4, 0, 0.0), (-2.4, 31, 0, 1.2), (2.7, 27.5, 0, -1.4)], 0.0)
    for sx, x, y0 in ((-1, -4.33, 22.6), (1, 4.38, 21.2)):
        w_ = wallL if sx < 0 else wallR
        for i in range(5):
            y = y0 + 2.7 * i
            s.box(S("concrete", "6c6872"), x, y + 1.35, 0, 0.22, 0.4, 16, 0, 0.015)
            for j in range(4):
                pane_in(s, w_(x, y, 3.6 + 3.0 * j), 1.1, 1.7, s.r.choice(["ffb060", "ffb060", "a0c0ff", "ff80c0"]) if s.r.random() < 0.28 else None, s.r.random() < 0.35, s.r.choice([0, 0.4]))
        for z in (2.3, 8.2):
            s.box(S("concrete", "7c7680"), x, y0 + 5.4, z, 0.30, 14, 0.20, 0, 0.015)
        shopfront(s, w_(x, y0 + 2.0, 0.13), 2.3, 1.9, None, "6c6a74")
    # Signs down the walls, small and further off
    for (x, y, z, w, h, c, a, line) in ((-3.95, 9.6, 4.2, 0.75, 2.5, "28c8ff", 0, "BAR"), (3.95, 13.6, 4.4, 0.8, 3.0, "ff2a9a", 0, "ROOMS"), (3.85, 6.6, 3.9, 0.7, 1.9, "ffa030", 0, "24H"), (-3.75, 21.6, 5.0, 0.9, 3.4, "a040ff", 0, "CLUB")):
        blade(s, c, x, y, z, w, h, line)
    s.neon("ff2a9a", [(-4.40, -2.4, 3.42), (-4.40, 2.7, 3.42)], 0.022, 2.4, holder=False)
    s.lamp(-4.0, 0.2, 3.3, "ff2a9a", 60, 0.8, 0)
    s.neon("28b0ff", [(4.36, 4.6, 0.7), (4.36, 4.6, 2.9), (4.36, 1.0, 2.9)], 0.020, 2.4, holder=False)
    s.lamp(3.9, 2.8, 2.4, "28b0ff", 70, 0.6, 0)
    # Pipes, boxes, wires, washing
    for x, y, h in ((-4.35, 2.55, 14), (-4.35, -3.4, 14), (4.35, 5.6, 12), (4.35, -0.95, 12), (-4.62, 10.1, 11), (4.62, 8.0, 15)):
        s.pipe(S("plates", s.r.choice(["7a6a60", "6c6c74"])), [(x, y, 0.1), (x, y, h)], s.r.uniform(0.06, 0.10))
    s.pipe(S("plates", "7c7470"), [(-4.33, -6, 3.9), (-4.33, 5.2, 3.9), (-4.33, 5.2, 9.0)], 0.07)
    for q, k in ((wallL(-4.44, 4.35, 1.55), 1.15), (wallL(-4.44, -2.25, 1.6), 0.9), (wallR(4.45, 6.3, 1.5), 1.1), (wallR(4.45, -2.3, 1.5), 1.2)):
        fusebox(s, q, k)
    for q in (wallL(-4.44, 7.9, 2.9), wallR(4.45, 0.2, 2.7), wallR(4.73, 12.6, 3.4)):
        vent(s, q, 0.9, 0.6)
    for a, b, z0, z1, sag in ((-5.0, -3.4, 6.6, 6.0, 0.7), (-1.0, 1.5, 7.2, 7.6, 0.8), (3.0, 2.0, 5.6, 6.6, 0.6), (6.5, 9.0, 6.4, 6.0, 0.9), (10, 11.5, 7.5, 6.8, 0.8), (14, 13, 5.8, 6.4, 0.7), (17, 19, 7.0, 7.4, 0.9), (22, 24, 6.0, 6.6, 0.7), (1.0, -2.0, 9.6, 10.0, 0.8)):
        s.cable((-4.5, a, z0), (4.5, b, z1), sag, s.r.uniform(0.010, 0.020))
    for a, z in ((8.0, 5.4), (17.5, 5.6), (0.6, 8.9)):
        s.cable((-4.5, a, z), (4.5, a + 0.7, z + 0.2), 0.35)
        for i in range(5):
            t = 0.18 + 0.15 * i
            cloth(s, S("canvas", s.r.choice(["b0a8a0", "4a5a7a", "7a3a3a", "8a8a70", "5c3c6a"])), T(-4.5 + 9 * t, a + 0.7 * t, z + 0.2 * t - 1.4 * t * (1 - t)), 0.62, s.r.uniform(0.5, 1.0), 2, 0.05, 0.12, 0, i + a, 12, 8)
    # On the walls
    tag(s, "RATS", wallL(-4.44, -4.3, 1.55), 1.05, "28c8a0", lean=0.08)
    tag(s, "ALLEY CATS", wallR(4.45, 0.0, 1.55), 0.72, "b040ff", lean=0.05)
    tag(s, "KEEP OUT", wallL(-4.74, 17.6, 1.7), 0.8, "ffb030")
    for i, (sx, y, z) in enumerate(((-1, 5.15, 1.75), (-1, 7.35, 1.7), (-1, 7.95, 1.6), (-1, -2.75, 1.0), (1, 4.0, 1.7), (1, 5.0, 1.55), (1, 7.7, 1.7), (-1, 9.6, 1.7), (1, -1.3, 2.3))):
        poster(s, (wallL if sx < 0 else wallR)(sx * (4.44 if abs(y) < 9 and not (sx > 0 and y > 7) else 4.73), y, z) @ RY(0.05 * (i % 3 - 1)), 1.15, i + 1)
    # On the ground: a skip, bags, crates, somebody's moped, a cat on a lid
    skip(s, -3.35, 9.3, HALF + 0.05)
    skip(s, 3.35, 7.5, -HALF - 0.06, "5a3c34")
    s.prop("bin", -3.75, 4.75, 0.13, 1.12, 0.5)
    s.prop("bin", -3.70, -2.35, 0.13, 1.12, 2.4)
    s.prop("bin", 3.65, 1.75, 0.13, 1.12, -0.6)
    s.prop("bin", 3.55, 5.75, 0.0, 1.1, 1.2)
    s.prop("hydrant", 3.55, 10.2, 0.13, 0.95, 0.4)
    bags(s, [(-3.2, 4.2), (-3.5, 7.7), (-3.0, 7.95), (3.1, 5.3), (3.4, 2.5), (-3.2, 11.1), (2.9, 9.2), (-3.3, -2.9)], 1.15)
    for x, y, z, k, a in ((-3.7, 1.9, 0.13, 0.74, 0.2), (-3.75, 1.95, 0.87, 0.56, -0.2), (-3.2, 2.5, 0, 0.6, 0.5), (3.6, 3.6, 0.13, 0.8, -0.3), (3.62, 3.62, 0.93, 0.6, 0.1), (3.4, 12.6, 0, 0.9, 0.2), (-3.4, 13.0, 0, 0.8, -0.3), (2.45, -3.15, 0, 0.7, 0.35)):
        s.crate(x, y, z, k, a, "9a7c60")
    cartons(s, [(-3.4, 3.3), (3.2, 4.4), (-3.65, 8.4), (2.95, 2.95), (2.9, 11.6)])
    pallet(s, -4.05, -0.1, 0.13, 0.12)
    pallet(s, 3.9, 0.7, 0.13, 0.05)
    tyres(s, 3.45, 14.5, 4, 1.1)
    bike(s, -2.75, 0.9, 1.25, "a82830", 1.15)
    drum_fire(s, -2.55, 14.6, 1.05, 1.0, 150)
    away(s, [(-3.2, 14.9, 0, HALF - 0.2), (-2.6, 15.7, 0, 0.1)], 0.0)
    bottle(s, 2.6, -3.1, 0.70, "2c5030", False, 1.2)
    bottle(s, 2.45, -2.95, 0.70, "6a3a14", False, 1.15)
    s.crate(-2.95, -1.25, 0, 0.78, 0.28, "a08468")                          # the cat
    s.lamp(-3.45, -0.75, 1.75, "ff50a8", 12, 0.12, 0)
    s.lamp(-2.3, -2.1, 1.7, "8090ff", 7, 0.25, 0)
    paper(s, spots(s, 44, -3.9, -4, 3.9, 20, None))
    cans(s, spots(s, 22, -3.6, -4, 3.6, 14, None))
    leaves(s, spots(s, 120, -4, -5, 4, 16, None), ["6a4a28", "4a3a28", "7a5a30"], 0.035)
    s.rubble(S("brick", "a09088"), -3.9, -3, 3.9, 16, 50, 0.03, 0.10)
    for x, y in ((-0.75, -0.6), (0.8, 9.0)):
        s.turned(S("plates", "6c6a70"), x, y, 0.0, [(0, 0.012), (0.34, 0.012), (0.36, 0.0)], 32)
        for i in range(5):
            slab(s, S("canvas", "101014"), T(x, y, 0.013), 0.5 - 0.05 * abs(i - 2), 0.025, 0.002, (0, -0.22 + 0.11 * i, 0))


@room(file="arena_rooftop", eye=(0.0, -8.4, 2.35), at=(0.0, 6.0, 3.55), fov=50.0, sky=0.12, lamps=2.6, fill=("6070d8", 70), wet=0.95, exposure=1.3, glow=1.7, rich=1.24, edge=0.24, window=(0.95, 1.55), front=0.09, lit=2.2,
      haze=(0.075, 0.030, 0.125), clear_to=40.0, thick=0.0075)
def rooftop(s):
    """Up over the town: its lights, a tank on legs, dishes, somebody's evening. The tiles cover its middle: what's seen is the sky, both sides and the floor."""
    s.fires = []
    night(s, "c0486a", "070a20", "8450d0", lift=0.10)
    s.ground(S("roofing", "8c8c9c"), -13, -12, 13, 8.2, 0, 0.02)
    for i in range(9):                                                       # felt, in strips, its seams tarred
        s.box(S("roofing", "5c5c6a"), -12 + 3.0 * i, -2, 0.002, 0.10, 21, 0.008, 0, 0)
    cap = S("concrete", "8c8c94")
    s.wall(S("brick", "a08c88"), -13, 8.2, 13, 8.2, 0.95, 0.36, cap=cap)
    s.wall(S("brick", "a08c88"), -13, -12, -13, 8.2, 0.95, 0.36, cap=cap)
    s.wall(S("brick", "a08c88"), 13, 8.2, 13, -12, 0.95, 0.36, cap=cap)
    for x, line_, c, a in ((-3.7, "WE RUN THIS", "e02c80", 0.02), (0.05, "UP HERE", "28b8d8", -0.03), (5.35, "NO KINGS", "8a50ff", 0.02)):
        tag(s, line_, T(x, 7.90, 0.47), 0.62, c, lean=a)
    # The town, in three rows, and the water with a bridge over it
    neon_town(s, 34, 60, -62, 62, -6, 13, 20, 11, -26)
    neon_town(s, 66, 105, -115, 115, 8, 40, 26, 12, -30)
    neon_town(s, 125, 190, -190, 190, 26, 88, 32, 13, -34, "464468")
    for x, h, c in ((-37, 58, "a03cff"), (-24, 44, "28c8ff"), (33, 62, "28c8ff"), (46, 50, "ff2a9a"), (21, 38, "8a3cff"), (-52, 66, "ff2a9a"), (60, 70, "8a3cff"), (-11, 36, "ff2a9a"), (9, 31, "28c8ff")):       # the ones everybody knows
        s.front(x, 82, 8, 8, h + 30, "50486c", 0, -30, roof=False)
        s.box(paint("City|50486c"), x, 82, h, 5.4, 5.4, 6, 0, 0)
        s.box(paint("City|50486c"), x, 82, h + 6, 3.0, 3.0, 5, 0, 0)
        s.tube(S("plates", "50505c"), [(x, 82, h + 11), (x, 82, h + 24)], [0.35, 0.06], 6)
        s.turned(Glow("ff2a20", 6), x, 82, h + 24, [(0, -0.35), (0.38, 0), (0, 0.35)], 10)
        for sx in (-1, 1):
            s.box(Glow(c, 3.0), x + sx * 3.6, 77.9, 0, 0.34, 0.2, h * 0.92, bevel=0)
            s.box(Glow(c, 2.4), x + sx * 2.4, 79.2, h, 0.24, 0.2, 5.6, bevel=0)
    for i in range(3):                                                       # airships going over
        x, y, z = ((-30, 96, 41), (13, 120, 52), (44, 100, 33))[i]
        q = T(x, y, z) @ RZ(0.25 * (i - 1)) @ RY(HALF)
        s.turned(S("plates", "4a4c5c"), 0, 0, 0, [(0, -6.5), (1.1, -5.4), (1.9, -2.5), (2.0, 0.5), (1.6, 3.6), (0.7, 5.8), (0, 6.6)], 26, q)
        slab(s, S("plates", "34343e"), T(x, y, z - 2.2), 3.0, 0.9, 0.7)
        for k in range(5):
            slab(s, Glow("ffc070", 3), T(x - 1.2 + 0.6 * k, y - 0.47, z - 2.15), 0.34, 0.05, 0.26)
        slab(s, Glow(NEONS[i], 2.0), T(x, y - 1.95, z), 6.5, 0.05, 0.34)
        s.turned(Glow("ff2020", 5), x - 6.4, y, z, [(0, -0.2), (0.22, 0), (0, 0.2)], 8)
    # The tank, left
    steel, wood = S("plates", "5c5450"), S("planks", "7a5038")
    x, y, h = -7.6, 4.1, 3.2
    for sx in (-1, 1):
        for sy in (-1, 1):
            s.tube(steel, [(x + sx * 1.35, y + sy * 1.35, 0), (x + sx * 1.05, y + sy * 1.05, h)], 0.085, 8)
            s.box(S("concrete", "7c7a80"), x + sx * 1.35, y + sy * 1.35, 0, 0.5, 0.5, 0.22, 0, 0.02)
        for a, b in ((0.4, 1.7), (1.7, 3.0)):
            for k in (-1, 1):
                s.tube(steel, [(x + sx * 1.25, y - 1.25 * k, a), (x + sx * 1.15, y + 1.15 * k, b)], 0.030, 6)
                s.tube(steel, [(x - 1.25 * k, y + sx * 1.25, a), (x + 1.15 * k, y + sx * 1.15, b)], 0.030, 6)
    for z in (1.7, h):
        for sx in (-1, 1):
            s.box(steel, x, y + sx * 1.15, z - 0.06, 2.5, 0.10, 0.14, 0, 0)
            s.box(steel, x + sx * 1.15, y, z - 0.06, 0.10, 2.5, 0.14, 0, 0)
    s.turned(S("planks", "4c3830"), x, y, h, [(0, 0.0), (1.78, 0.0), (1.78, 0.12), (0, 0.12)], 40)
    n = 44
    for i in range(n):                                                       # staves
        a = TAU * i / n
        t = s.r.choice(["7a5038", "6c4632", "845a40", "5c4030"])
        slab(s, S("planks", t), T(x, y, h + 1.72) @ RZ(a) @ T(0, -1.60, 0), 0.224, 0.07, 3.2)
    for k in range(7):
        s.ring(S("plates", "8c6c58"), x, y, h + 0.38 + 0.46 * k, 1.645, 0.024, RX(HALF), 64)
    s.turned(S("corrugated", "7c6c6c"), x, y, h + 3.30, [(1.82, 0.0), (1.80, 0.06), (0.22, 1.05), (0.16, 1.22), (0, 1.26)], 40)
    s.tube(steel, [(x + 0.4, y - 1.62, h - 0.1), (x + 0.4, y - 1.8, h + 0.4)], 0.02, 5)
    for dx in (-0.2, 0.2):
        s.tube(steel, [(x + 1.0 + dx, y - 1.55, 0.2), (x + 1.0 + dx, y - 1.42, h + 3.3)], 0.022, 6)
    for k in range(20):
        s.tube(steel, [(x + 0.8, y - 1.545 + 0.004 * k, 0.4 + 0.31 * k), (x + 1.2, y - 1.545 + 0.004 * k, 0.4 + 0.31 * k)], 0.014, 5)
    s.pipe(S("plates", "7c7478"), [(x, y, h), (x, y, 0.35), (x + 3.4, y + 0.6, 0.35), (x + 3.4, 7.9, 0.35)], 0.11)
    s.turned(Glow("ff2a20", 5), x, y, h + 4.62, [(0, -0.09), (0.10, 0), (0, 0.09)], 12)
    s.lamp(x + 2.6, y - 2.4, 0.9, "ff9a48", 210, 0.3, 0)                       # lit from below
    s.lamp(x + 2.4, y - 1.9, 5.2, "b050ff", 110, 0.5, 0)
    # The stair house, right: its door's lamp, dishes and a mast on its roof
    bx, by = 8.5, 5.0
    s.box(S("brick", "8c7674"), bx, by, 0, 4.6, 3.8, 3.15, 0, 0.02)
    s.box(cap, bx, by, 3.15, 5.0, 4.2, 0.22, 0, 0.03)
    q = T(bx - 0.9, by - 1.9, 0)
    slab(s, S("plates", "5a4448"), q, 1.1, 0.10, 2.15, (0, -0.02, 1.08))
    slab(s, S("plates", "8c8c94"), q, 0.05, 0.08, 0.16, (0.38, -0.10, 1.05))
    slab(s, S("concrete", "8c8a90"), q, 1.5, 0.5, 0.12, (0, -0.2, 2.30))
    slab(s, Glow("ffb868", 5), q, 0.44, 0.14, 0.12, (0, -0.16, 2.17))
    s.lamp(bx - 0.9, by - 2.5, 2.05, "ffa850", 120, 0.12, 0)
    beam(s, bx - 0.9, by - 2.15, 2.2, 1.0, 2.1, "ffb060", 0.06, 0.22)
    tag(s, "3RD FLOOR FALLS", T(bx + 1.0, by - 1.92, 1.9), 0.34, "ffb030", lean=0.06)
    fusebox(s, T(bx + 0.35, by - 1.91, 1.35), 1.1)
    vent(s, T(bx + 1.5, by - 1.91, 1.0), 0.9, 0.6)
    poster(s, T(bx - 1.85, by - 1.92, 1.5), 1.05, 4)
    dish_m, frame_m = S("plates", "9a9ca8"), S("plates", "4c4c54")
    for dx, dy, z, r_, az, el in ((-0.9, -0.5, 3.37, 1.35, 0.55, 0.95), (1.35, 0.2, 3.37, 0.95, 0.85, 1.05), (-2.55, -3.1, 0.0, 0.85, 0.40, 1.0)):
        x, y = bx + dx, by + dy
        s.tube(frame_m, [(x, y, z), (x, y, z + r_ * 1.1)], 0.07 * r_ + 0.02, 10)
        for k in range(3):
            a = TAU * k / 3 + 0.4
            s.tube(frame_m, [(x + 0.55 * r_ * math.cos(a), y + 0.55 * r_ * math.sin(a), z), (x, y, z + 0.6 * r_)], 0.022, 6)
        p = T(x, y, z + r_ * 1.25) @ RZ(az) @ RX(el)
        s.turned(dish_m, 0, 0, 0, [(0, 0.0), (0.35 * r_, 0.035 * r_), (0.7 * r_, 0.15 * r_), (r_, 0.33 * r_), (1.015 * r_, 0.33 * r_), (0.70 * r_, 0.125 * r_), (0.35 * r_, 0.005 * r_), (0, -0.03 * r_)], 48, p)
        for k in range(3):
            a = TAU * k / 3
            s.tube(frame_m, [p @ Vector((0.92 * r_ * math.cos(a), 0.92 * r_ * math.sin(a), 0.30 * r_)), p @ Vector((0, 0, 0.86 * r_))], 0.013, 5)
        s.turned(frame_m, 0, 0, 0, [(0, -0.08 * r_), (0.08 * r_, -0.08 * r_), (0.08 * r_, 0.06 * r_), (0, 0.06 * r_)], 14, p @ T(0, 0, 0.86 * r_))
    lattice(s, frame_m, (bx + 1.5, by + 1.1, 3.3), (bx + 1.5, by + 1.1, 9.4), 0.028, 0.36, 14)
    for k in range(5):
        s.tube(frame_m, [(bx + 0.7, by + 1.1, 6.2 + 0.6 * k), (bx + 2.3, by + 1.1, 6.2 + 0.6 * k)], 0.012, 4)
    s.turned(Glow("ff2a20", 6), bx + 1.5, by + 1.1, 9.5, [(0, -0.09), (0.10, 0), (0, 0.09)], 12)
    s.lamp(bx - 3.2, by - 3.2, 4.8, "28b0ff", 150, 0.6, 0)
    # Machines that hum, a skylight somebody's awake under
    for x, y, a, k in ((3.4, 6.6, 0.0, 1.35), (-7.6, 6.9, 0.1, 1.2), (10.4, -0.6, -0.5, 1.5), (-10.4, -0.4, 0.5, 1.5)):
        s.prop("aircon", x, y, 0, k, a)
    for x, y in ((2.6, 6.9), (-1.7, 7.0), (-9.9, 2.2), (6.3, 1.0)):
        s.turned(S("plates", "9a9aa2"), x, y, 0, [(0.17, 0), (0.17, 0.75), (0.32, 0.80), (0.32, 0.92), (0.02, 1.08)], 20)
    for x, y, a, on in ((-3.4, 2.3, 0.12, True), (3.3, 2.6, -0.1, False)):
        q = T(x, y, 0) @ RZ(a)
        slab(s, S("concrete", "7c7c84"), q, 2.3, 1.6, 0.34, (0, 0, 0.17))
        b = s.mesh(S("canvas", "2c1c14") if on else paint("Window|141a26"))
        v = [b.verts.new(q @ Vector(p)) for p in ((-1.05, -0.7, 0.35), (1.05, -0.7, 0.35), (1.05, 0.7, 0.35), (-1.05, 0.7, 0.35), (-0.7, 0, 0.92), (0.7, 0, 0.92))]
        for f in ((0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)):
            b.faces.new([v[i] for i in f])
        for c, d in (((-1.05, -0.7, 0.35), (-0.7, 0, 0.92)), ((1.05, -0.7, 0.35), (0.7, 0, 0.92)), ((1.05, 0.7, 0.35), (0.7, 0, 0.92)), ((-1.05, 0.7, 0.35), (-0.7, 0, 0.92)), ((-0.7, 0, 0.92), (0.7, 0, 0.92)), *[((-1.05 + 0.35 * i, -0.7, 0.35), (-0.7 + 0.2333 * i, 0, 0.92)) for i in range(1, 6)], ((-0.93, -0.467, 0.54), (0.93, -0.467, 0.54)), ((-0.82, -0.233, 0.73), (0.82, -0.233, 0.73)), ((-1.05, -0.7, 0.35), (1.05, -0.7, 0.35))):
            s.tube(S("plates", "50505a"), [q @ Vector(c), q @ Vector(d)], 0.026, 6)
        if on:                                                               # (lit from under, each pane its own: a blind, a plant, somebody's shelf in the way)
            for i in range(6):
                for j in range(3):
                    P = lambda u, v: q @ Vector(((-1.05 + 0.35 * u) * (1 - v / 3) + (-0.7 + 0.2333 * u) * v / 3, -0.7 + 0.2333 * v - 0.004, 0.35 + 0.19 * v + 0.004))      # noqa: E731
                    b = s.mesh(Glow("ffa050", [0.10, 0.16, 0.12, 0.20, 0.07, 0.14, 0.18][(i * 5 + j * 3) % 7]))
                    b.faces.new([b.verts.new(P(*p)) for p in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))])
            s.lamp(x, y - 0.2, 1.3, "ffb860", 130, 0.5, 0)
    # Somebody's evening: bulbs on a line, crates to sit on, a brazier
    for a, b in (((-6.2, 3.0, 4.4), (-1.2, 7.9, 3.3)), ((-1.2, 7.9, 3.3), (4.4, 7.9, 3.4)), ((4.4, 7.9, 3.4), (6.3, 3.2, 3.5))):
        bulbs(s, a, b, 0.42, 9, "ffc070", 6)
    for x in (-1.2, 4.4):
        s.tube(steel, [(x, 7.95, 0.9), (x, 7.95, 3.4)], 0.035, 7)
    drum_fire(s, 4.35, 0.1, 0.95, 0.9, 120)
    for x, y, k, a in ((3.75, -1.0, 0.55, 0.3), (5.5, -1.0, 0.6, -0.4), (-5.4, -1.0, 0.75, 0.2), (-5.35, -1.0, 0.0, 0.0), (-6.4, -1.6, 0.6, 0.6)):
        if k:
            s.crate(x, y, 0, k, a, "9a7c60")
    bottle(s, 3.70, -0.95, 0.55, "6a3a14", False, 1.2)
    bottle(s, 3.87, -1.10, 0.55, "2c5030", False, 1.2)
    away(s, [(1.35, 7.35, 0, math.pi + 0.15), (1.95, 7.4, 0, math.pi - 0.3)], 0.0)
    for i in range(7):                                                       # pigeons along the edge
        x = s.r.uniform(-5.4, 6.0)
        p = T(x, 8.15, 1.12) @ RZ(s.r.uniform(0, TAU))
        s.turned(S("canvas", "5a5c6a"), 0, 0, 0, [(0, -0.13), (0.045, -0.09), (0.062, 0.0), (0.045, 0.07), (0, 0.11)], 12, p @ T(0, 0, 0.09) @ RX(HALF - 0.35))
        s.turned(S("canvas", "4a5c58"), 0, 0, 0, [(0, -0.035), (0.032, 0), (0, 0.035)], 10, p @ T(0, -0.10, 0.17))
    for x, y in ((-10.9, 5.6), (10.9, 1.8)):                                 # pots
        for k in range(3):
            s.box(S("planks", "7a6048"), x + 0.0, y - 0.9 * k, 0, 0.5, 0.8, 0.36, 0, 0.012)
    for a, b in (((-9.5, -1.0), (-3.2, 3.2)), ((9.6, -1.2), (4.4, 6.0)), ((-2.6, 6.4), (2.2, 6.6))):
        s.cable((*a, 0.03), (*b, 0.03), 0.0, 0.020)
    s.pipe(S("plates", "8c8a92"), [(12.4, -1.0, 0.24), (6.9, -0.6, 0.24), (6.9, 3.0, 0.24)], 0.10)
    paper(s, spots(s, 18, -8, -5, 8, 7, None))
    cans(s, spots(s, 12, -8, -5, 8, 7, None))
    leaves(s, spots(s, 90, -9, -6, 9, 7.6, None), ["5a4a38", "4a4038"], 0.035)
    s.rubble(S("roofing", "a0a0a8"), -10, -6, 10, 7.6, 90, 0.02, 0.06)


@room(file="arena_lobby", eye=(0.0, -8.0, 2.05), at=(0.0, 5.0, 2.35), fov=50.0, sky=0.07, lamps=1.7, fill=("5060c8", 34), wet=0.95, exposure=1.2, glow=1.7, rich=1.26, edge=0.30, window=(1.0, 1.7), front=0.10, lit=2.0,
      haze=(0.055, 0.022, 0.095), clear_to=16.0, thick=0.016, rims=("28a0ff", "ff3a6a", 190))
def yard(s):
    """Behind the shops, where the fights are: a lamp over a bare patch of wet ground, everybody round it, waiting for two names."""
    s.fires = []
    night(s, "44206c", "060a1c", "5c30a0")
    s.ground(S("asphalt", "8c8c98"), -11, -12, 11, 26, 0, 0.03, 1.3)
    s.turned(S("concrete", "8c8a90"), 0, 3.4, 0.0, [(0, 0.014), (3.55, 0.014), (3.7, 0.0)], 72)
    s.ring(S("plaster", "d8c8b8"), 0, 3.4, 0.016, 3.05, 0.035, RX(HALF), 96)
    for a in (0.7, 2.1, 3.6, 5.2):                                           # (chalk: it's been scuffed)
        slab(s, S("concrete", "8c8a90"), T(0, 3.4, 0.03) @ RZ(a) @ T(0, -3.05, 0), 0.6, 0.12, 0.03)
    s.wall(S("brick", "6c5a60"), -8.3, -12, -8.3, 16, 12, 0.4)
    s.wall(S("brick", "60586a"), 8.3, 16, 8.3, -12, 13, 0.4)
    # The back: an old works, its yard door up, cars nosed in with their lamps on
    s.wall(S("brick", "6a565c"), -8.3, 16, 8.3, 16, 9.0, 0.4, 0, [(1.4, 0, 4.4, 3.9), (10.8, 0, 4.4, 3.9)])
    s.box(S("concrete", "7c7680"), 0, 15.8, 9.0, 17, 0.7, 0.4, 0, 0.03)
    for x, c in ((-4.7, "ff3a4a"), (4.7, "ff6a30")):
        s.box(S("brick", "8c6c70"), x, 21, 0, 4.8, 0.2, 4.6, 0, 0)
        for sx in (-1, 1):
            s.box(S("brick", "7c6468"), x + sx * 2.35, 18.5, 0, 0.2, 5, 4.6, 0, 0)
        s.box(S("concrete", "4c4850"), x, 18.5, 4.4, 4.8, 5, 0.2, 0, 0)
        for k in range(3):
            slab(s, Glow(c, 3.0), T(x - 1.4 + 1.4 * k, 18.2, 4.2), 0.9, 0.10, 0.06)
        s.lamp(x, 18.0, 3.2, c, 900, 0.5, 0)
        for k in range(6):
            s.box(S("corrugated", "6a6c74"), x, 15.9, 3.35 + 0.11 * k, 4.4, 0.08, 0.10, 0, 0.01)
    for x in (-1.9, 0.0, 1.9):
        pane_in(s, T(x, 15.78, 6.2), 1.3, 2.0, {-1.9: "ffb060", 0.0: None, 1.9: "a0b8ff"}[x])
    for x in (-6.4, -4.2, 4.2, 6.4):
        pane_in(s, T(x, 15.78, 6.5), 1.3, 1.9, "ffa850" if x == 6.4 else None, x == -4.2, 0.4)
    words(s, "ff2a50", "ONE ON ONE", T(0, 15.72, 4.5), 0.95, 130, 2.4, 0.030, "221c26")
    for x, a, t in ((-2.7, HALF + 0.22, "5a1c24"), (2.9, HALF - 0.26, "24405a")):
        wreck(s, x, 12.6, 0, a, t, 0.0, 3)
        for d in (-0.58, 0.58):
            p = T(x, 12.6, 0) @ RZ(a) @ Vector((-2.13, d, 0.62))
            s.turned(Glow("fff0d0", 8), 0, 0, 0, [(0, 0.03), (0.10, 0.0)], 16, T(*p) @ RZ(a) @ RY(-HALF))
        p = T(x, 12.6, 0) @ RZ(a) @ Vector((-3.1, 0, 0.7))
        s.lamp(p.x, p.y, p.z, "ffe8c8", 760, 0.10, 0)
    # The town over the roofs
    neon_town(s, 34, 60, -60, 60, 12, 34, 18, 7, -4)
    neon_town(s, 75, 130, -110, 110, 34, 84, 24, 9, -6)
    # Wire down the left, on posts; a walkway over the right with people on it
    m = S("plates", "7c7c88")
    for i in range(8):
        y = -6 + 2.2 * i
        s.tube(m, [(-6.35, y, 0), (-6.35, y, 3.1), (-6.0, y, 3.45)], 0.045, 8)
    for z in (0.08, 1.6, 3.05):
        s.tube(m, [(-6.35, -6, z), (-6.35, 9.4, z)], 0.026, 6)
    for i in range(150):
        y = -6 + 0.206 * i
        for d in (-1, 1):
            a, b = max(-6, min(9.4, y if d > 0 else y)), y + d * 3.0
            t = max(0.0, min(1.0, ((9.4 if d > 0 else -6) - a) / (b - a)))
            if t > 0.01 and a < 9.4:
                s.tube(S("plates", "9a9aa8"), [(-6.35 + 0.006 * d, a, 0.08), (-6.35 + 0.006 * d, a + (b - a) * t, 0.08 + 3.0 * t)], 0.0085, 3)
    for k in range(3):
        s.tube(m, [(-6.28 + 0.12 * k, -6, 3.15 + 0.13 * k), (-6.28 + 0.12 * k, 9.4, 3.15 + 0.13 * k)], 0.010, 4)
    plank = S("planks", "7a6048")
    for i in range(24):
        s.box(plank, 7.35, -5.6 + 0.62 * i, 3.0, 1.75, 0.56, 0.07, s.r.uniform(-0.02, 0.02), 0.008)
    for y in [-5.8 + 2.5 * i for i in range(7)]:
        for x in (6.55, 8.1):
            s.tube(m, [(x, y, 0), (x, y, 5.6 if x < 7 else 3.0)], 0.04, 8)
        s.tube(m, [(6.55, y, 0.3), (8.1, y, 2.7)], 0.026, 6)
    for z in (3.55, 4.05):
        s.tube(m, [(6.55, -5.8, z), (6.55, 9.2, z)], 0.030, 7)
    stairs_out(s, wallL(-8.1, 11.4, 0), 3, 3.4, 3.0)
    stairs_out(s, wallL(-8.1, 2.0, 0), 3, 3.9, 3.0)
    for i, y in enumerate((-2.0, 1.2, 4.6, 8.0, 12.6)):
        for j, z in enumerate((5.4, 8.6)):
            pane_in(s, wallL(-8.1, y, z), 1.15, 1.8, {(1, 0): "ffb060", (3, 0): "ff80b8", (4, 1): "ffb868"}.get((i, j)), (i + j) % 3 == 1, 0.3 * (i % 2))
            pane_in(s, wallR(8.1, y, z + 0.4), 1.15, 1.8, {(0, 0): "a0b8ff", (2, 0): "ffb060", (3, 1): "ffc070"}.get((i, j)), (i + j) % 3 == 2, 0.4 * (i % 2))
    # What hangs over it: a big tin lamp, bulbs strung across, flags
    pendant(s, 0, 3.4, 5.1, "ffd8a0", 470, 11.0, "3c4048", 2.1, 0.15)
    s.cable((-8.2, 3.0, 8.6), (8.2, 3.8, 8.9), 0.9, 0.022)
    for a, b in (((-8.1, 5.6, 6.0), (0, 3.6, 7.0)), ((0, 3.6, 7.0), (8.1, 6.4, 6.0)), ((-8.1, -0.6, 5.6), (0, 3.2, 7.0)), ((0, 3.2, 7.0), (8.1, 0.2, 5.8)), ((-8.1, 12, 5.6), (8.1, 12.8, 5.8))):
        bulbs(s, a, b, 0.5, 13, "ffb868", 1.6)
    for i in range(30):
        t = (i + 0.5) / 30
        x, z = -8 + 16 * t, 6.4 - 2.4 * t * (1 - t)
        b = s.mesh(S("canvas", ["c03040", "d8a030", "2c70a8", "d8d0c0"][i % 4]))
        b.faces.new([b.verts.new(p) for p in ((x - 0.16, 9.4, z), (x + 0.16, 9.4, z), (x + s.r.uniform(-0.05, 0.05), 9.34, z - 0.42))])
    # Everybody
    ring_ = []
    for i in range(34):
        a = math.pi * (-0.20 + 1.40 * (i + s.r.uniform(-0.25, 0.25)) / 33)
        d = 4.35 + s.r.uniform(-0.15, 0.35) + (i % 2) * 0.75
        ring_.append((d * 1.10 * math.cos(a), 3.4 + d * math.sin(a), 0, a - HALF))
    away(s, ring_, 0.30, dark=True)                                          # (who's round it, and on the gallery's rail: clips.py ringside())
    away(s, [(s.r.uniform(-5.6, 5.6), s.r.uniform(9.4, 11.0), 0, 0.0) for _ in range(12)], 0.3, dark=True)
    for y in (-0.9, -0.1, 1.5, 2.4, 3.1, 4.9, 6.0, 7.2):
        away(s, [(7.0 + s.r.uniform(-0.15, 0.5), y, 3.07, -HALF)], 0.4, dark=True)
    for y in (0.2, 1.1, 2.6, 4.4, 5.2, 7.3):
        away(s, [(-7.2, y, 0, HALF)], 0.2, dark=True)
    away(s, [(-5.3, -0.7, 0, HALF), (5.05, -0.5, 0, -HALF)], 0.12, (0.98, 1.06), dark=True)
    # Fires, signs, what they've brought
    drum_fire(s, -5.55, 1.3, 1.15, 1.15, 210)
    drum_fire(s, 5.65, 1.2, 1.15, 1.15, 210)
    drum_fire(s, 3.6, 9.6, 1.0, 1.0, 120)
    words(s, "28c8ff", "PLACE YOUR BETS", wallL(-8.08, 0.9, 3.1), 0.50, 90, 2.4, 0.018, "1c1c26")
    blade(s, "ff2a9a", 7.2, 9.7, 4.4, 0.9, 3.0, "PIT")
    line(s, "a040ff", [(-8.05, 6.6, 1.0), (-8.05, 6.6, 4.4)], 70)
    line(s, "ff2a9a", [(8.05, -1.0, 0.8), (8.05, -1.0, 2.8)], 70)
    tag(s, "HOUSE RULES", wallL(-8.08, 5.4, 1.5), 0.8, "28b8d8", lean=0.05)
    tag(s, "TWO GO IN", wallR(8.08, 3.6, 1.5), 1.1, "e02c80", lean=0.04)
    tag(s, "ONE WALKS", wallR(8.08, 8.6, 1.6), 1.1, "ffb030", lean=-0.04)
    for i, (sx, y, z) in enumerate(((-1, 9.0, 1.9), (-1, 9.8, 1.7), (1, 0.2, 1.8), (1, -0.3, 2.3), (-1, -2.7, 1.9), (1, 11.6, 1.8))):
        poster(s, (wallL if sx < 0 else wallR)(sx * 8.08, y, z) @ RY(0.05 * (i % 3 - 1)), 1.3, i)
    for x, y, z, k, a in ((-3.95, -3.5, 0, 0.80, 0.25), (-4.9, -3.35, 0, 0.95, -0.15), (-4.85, -3.35, 0.95, 0.62, 0.2), (4.15, -3.55, 0, 0.84, -0.3), (6.6, -3.0, 0, 1.0, 0.1), (6.6, -3.0, 1.0, 0.7, 0.4), (-6.0, 9.8, 0, 1.0, 0.1), (5.7, 10.2, 0, 1.0, -0.2)):
        s.crate(x, y, z, k, a, "9a7c60")
    q = T(4.15, -3.55, 0.84) @ RZ(-0.3)                                      # the bank: a tin of money, a slate, dice
    slab(s, S("plates", "3c4438"), q, 0.44, 0.30, 0.13, (0.05, 0.10, 0.065))
    for i in range(6):
        notes(s, q @ T(-0.22 + 0.11 * (i % 3), -0.18 + 0.10 * (i // 3), 0) @ RZ(0.3 * i) @ Matrix.Scale(0.6, 4), s.r.randint(1, 4))
    bottle(s, -4.05, -3.55, 0.80, "2c5030", False, 1.25)
    bottle(s, -3.82, -3.40, 0.80, "6a3a14", False, 1.25)
    glove(s, -4.75, -3.45, 1.60, 0.6, "b02028", 1.1)
    tyres(s, -6.9, -2.4, 4, 1.1)
    bike(s, 5.3, 8.3, 2.3, "a82830", 1.15)
    bike(s, -4.9, 10.6, 0.9, "2c5a90", 1.15, "a0d0ff")
    for x, y in ((-5.9, 8.2), (6.2, 9.2), (-7.4, 9.9)):
        s.prop("bin", x, y, 0, 1.1, x)
    bags(s, [(-6.9, 8.8), (-7.3, -1.0), (6.9, 10.6)], 1.15)
    grid_ = T(-3.3, -2.6, 0.010)                                             # steam comes up here
    slab(s, S("canvas", "08080a"), grid_, 1.3, 0.8, 0.004)
    for i in range(13):
        slab(s, S("plates", "70707a"), grid_, 0.03, 0.8, 0.02, (-0.6 + 0.1 * i, 0, 0.008))
    paper(s, spots(s, 40, -6, -4, 6, 11, lambda x, y: math.hypot(x, y - 3.4) < 3.0))
    cans(s, spots(s, 24, -6, -4, 6, 11, lambda x, y: math.hypot(x, y - 3.4) < 3.2))
    s.rubble(S("brick", "a09088"), -7, -4, 7, 14, 40, 0.03, 0.09)


# ── Where the cards are: the stall, the den, the table, the sale, the trophies ──────────────

def far_signs(s, n, x0, x1, y0, y1, z0, z1):
    """Neon out in the town: thin strokes, and boards with marks on them no one could read from here."""
    r = s.r
    for i in range(n):
        x, y, z, c = r.uniform(x0, x1), r.uniform(y0, y1), r.uniform(z0, z1), r.choice(NEONS)
        if r.random() < 0.6:
            s.box(Glow(c, r.uniform(1.4, 2.4)), x, y, z, r.uniform(0.09, 0.16), 0.1, r.uniform(1.6, 5.0), bevel=0)
        else:
            w, k = r.uniform(0.7, 1.3), r.randint(3, 6)
            s.box(S("plates", "181824"), x, y, z, w, 0.2, 0.62 * k + 0.2, bevel=0)
            for j in range(k):
                for m in range(r.randint(1, 3)):
                    s.box(Glow(c, 1.8), x + r.uniform(-0.25, 0.25) * w, y - 0.14, z + 0.2 + 0.62 * j + 0.13 * m, w * r.uniform(0.3, 0.6), 0.05, 0.07, bevel=0)


def foils(s, n=4, h=0.36):
    """A case's worth of packs, standing back in it."""
    def put(q):
        for i in range(n):
            kit.pack(s, q @ T((i - (n - 1) / 2) * h * 0.61, 0.04, 0.33) @ RX(-0.42) @ RZ(s.r.uniform(-0.05, 0.05)), None, h, 0.15, 0.16)
            kit.pack(s, q @ T((i - (n - 1) / 2) * h * 0.61 + 0.03, 0.13, 0.35) @ RX(-0.42), None, h, 0.15, 0.10)
    return put


def cased(s, n=5, h=0.34):
    """Cards in it instead, fanned against the foam."""
    def put(q):
        for i in range(n):
            kit.card(s, q @ T((i - (n - 1) / 2) * h * 0.48, 0.02 + 0.012 * i, 0.33) @ RX(-0.45) @ RY((i - (n - 1) / 2) * 0.07), h, None, 0.16)
    return put


def carton(s, q, h, name):
    """A carton of packs nobody has unpacked yet: taped shut, its label on the front. q: the middle of its bottom."""
    w, d, c, dark = 0.48, 0.50, S("canvas", "74563a"), S("canvas", "4c3826")
    slab(s, c, q, w, d, h, (0, 0, h / 2))
    for sx in (-1, 1):                                                       # its flaps, not quite shut
        slab(s, c, q @ T(sx * w / 4, 0, h + 0.006) @ RY(sx * 0.03), w / 2 - 0.004, d + 0.004, 0.008)
    tape = S("plaster", "8c7850")
    slab(s, tape, q, 0.07, d + 0.010, 0.003, (0, 0, h + 0.013))
    slab(s, tape, q, 0.07, 0.004, h * 0.26, (0, -d / 2 - 0.003, h * 0.88))
    slab(s, dark, q, w * 1.004, 0.004, 0.014, (0, -d / 2 - 0.001, 0.012))
    slab(s, S("plaster", "a8a094"), q, w * 0.72, 0.003, h * 0.50, (0, -d / 2 - 0.004, h * 0.42))
    kit.pic(s, q @ T(-w * 0.10, -d / 2 - 0.008, h * 0.42), w * 0.44, h * 0.44, name, 0.06, "card", (0.18, 0.36, 0.83, 0.79))
    for i in range(5):                                                       # what's in it, for whoever reads those
        slab(s, dark, q, w * (0.16 if i % 2 else 0.20), 0.003, h * 0.030, (w * 0.235, -d / 2 - 0.0065, h * (0.58 - 0.08 * i)))


@room(sky=0.10, lamps=3.0, fill=("7078c8", 85), wet=0.9, sheen=0.0, nook=1.4, exposure=1.42, glow=1.8, rich=1.24, edge=0.25, window=(1.0, 1.65), front=0.10, lit=2.4, haze=(0.070, 0.024, 0.105), clear_to=14.0, thick=0.018, rims=("8a40ff", "28a0ff", 110))
def shop(s):
    """A stall in the alley under a dripping tarpaulin: packs on the trestles, packs on the racks, and nobody says where from."""
    s.fires = []
    night(s, "4a1c70", "070a1c", "7a30a0")
    s.ground(S("asphalt", "8c8c98"), -7, -12, 7, 40, 0, 0.035, 1.4)
    for i in range(110):                                                     # where the water runs
        s.box(S("blocks", "7c7a84"), 0.35 + s.r.uniform(-0.01, 0.01), -11.6 + 0.42 * i, -0.030, 0.30, 0.39, 0.045, s.r.uniform(-0.03, 0.03), 0.012)
    s.wall(S("brick", "94808a"), -6.2, -12, -6.2, 11, 13, 0.4)
    s.wall(S("brick", "8c8490"), 6.2, 11, 6.2, -12, 12, 0.4)
    s.wall(S("blocks", "7c7884"), -5.2, 11, -5.2, 24, 15, 0.4)
    s.wall(S("brick", "7c7080"), 5.0, 26, 5.0, 11, 16, 0.4)
    for sx in (-1, 1):
        s.box(S("concrete", "8c8a8c"), sx * 5.75, 6, 0, 0.9, 40, 0.12, bevel=0.02)
        for y in (3.9, 10.8):
            s.box(S("brick", "8c7880"), sx * 6.0, y, 0, 0.3, 0.6, 12, 0, 0.015)
    # The walls' own: shutters, a way up, windows, pipes
    shopfront(s, wallL(-6.0, 7.2, 0.12), 3.4, 2.8, ("NO NAMES", "e02c80"), "8c8890")
    shopfront(s, wallR(6.0, 7.4, 0.12), 3.4, 2.8, ("CASH", "28a8c8"), "84807c")
    stairs_out(s, wallL(-6.0, 8.2, 0), 3, 4.1, 3.0)
    stairs_out(s, wallR(6.0, 8.6, 0), 3, 4.1, 3.0)
    for i, y in enumerate((1.6, 5.2, 8.9)):
        for j, z in enumerate((5.4, 8.4)):
            pane_in(s, wallL(-6.0, y, z), 1.15, 1.8, {(0, 0): "ffb060", (2, 0): "a0b8ff", (1, 1): "ff80b8"}.get((i, j)), (i + j) % 2 == 1, 0.3 * (i % 2))
            pane_in(s, wallR(6.0, y, z), 1.15, 1.8, {(1, 0): "ffb868", (2, 1): "ffc070"}.get((i, j)), (i + j) % 2 == 0, 0.4 * (i % 2))
    for i, y in enumerate((13.5, 17.0, 20.5)):
        for z in (4.8, 7.8, 10.8):
            pane_in(s, wallL(-5.0, y, z), 1.15, 1.8, s.r.choice([None, "ffb060", "a0b8ff", None]))
            pane_in(s, wallR(4.8, y + 0.6, z), 1.15, 1.8, s.r.choice([None, "ff80b8", "ffb060", None]))
    for x, y, r_ in ((-5.92, 4.4, 0.08), (5.92, 4.5, 0.09), (5.92, 0.1, 0.06), (-5.92, 0.9, 0.06)):
        s.pipe(S("plates", "6c6460"), [(x, y, 0), (x, y, 11)], r_)
    blade(s, "ff2a9a", -4.75, 12.2, 3.6, 0.9, 3.4, "PAWN")
    blade(s, "28c8ff", 4.55, 14.0, 3.2, 0.9, 3.6, "TRADE")
    blade(s, "ffb040", -4.45, 18.5, 4.0, 0.8, 3.0, "INN")
    neon_town(s, 40, 62, -44, 44, 12, 34, 13, 7, -4)
    neon_town(s, 75, 130, -90, 90, 34, 84, 22, 9, -6)
    for x, y, z, c, p in ((-2.0, 27, 4.0, "ff2a9a", 520), (2.2, 28, 4.0, "28c8ff", 520), (0.0, 16, 6.0, "8a60ff", 160), (0.4, 34, 5.0, "ff7ac0", 420)):
        s.lamp(x, y, z, c, p, 0.8, 0)
    who = [(-2.6, 14.0, 0, 0.3), (-1.9, 14.3, 0, -0.2), (2.4, 16.5, 0, 0.1), (0.7, 21, 0, 0.0), (-0.6, 24, 0, 3.0), (3.2, 12.6, 0, -1.2)]
    away(s, who, 0.0, dark=True)                                             # (clips.py has them)
    gone = Set("away", 1)
    gone.r = s.r
    for (x, y, _, a), t in zip(who[:4], ("1c1624", "2a1018", "10182a", "1a1a20")):
        kit.umbrella(gone, x + 0.12, y - 0.08, 1.12, 1.0, t)
    # The tarpaulin: its underside, full of rain, dripping off the far edge
    rows = []
    for j in range(61):
        v = j / 60
        row = []
        for i in range(181):
            x = -6.1 + 12.2 * i / 180
            sag = 0.30 * math.cos(math.pi * x / 9.8) * (0.55 + 0.45 * math.sin(math.pi * v)) + 0.20 * noise.noise(Vector((x * 0.7, v * 3.2, 4.0)))
            for px in (-4.95, 4.95):                                         # (it hangs in folds from where it's tied)
                sag += 0.055 * math.sin(math.atan2(v * 5.7 - 5.68, x - px) * 22) * max(0.0, 1 - math.hypot(x - px, v * 5.7 - 5.68) / 3.4)
            sag += 0.030 * math.sin(x * 5.2 + 3 * noise.noise(Vector((x, v * 4, 1)))) * v
            row.append(Vector((x, -6.4 + 5.7 * v, 4.12 - sag + 0.10 * abs(x) / 6 - 0.06 * abs(math.sin(x * 2.1)) * v ** 6)))
        rows.append(row)
    edge = rows[-1]
    rows.append([p + Vector((0, 0.02, -0.13 - 0.05 * noise.noise(Vector((p.x * 2.2, 1, 1))))) for p in edge])
    grid(s, S("canvas", "16409a"), rows)
    under = lambda x, v: rows[round(v * 60)][round((x + 6.1) / 12.2 * 180)] - Vector((0, 0, 0.010))      # noqa: E731
    for x in (-3.6, -1.2, 1.2, 3.6):                                         # its seams, sewn twice; patches
        for d in (-0.035, 0.035):
            s.tube(S("canvas", "0e2450"), [under(x + d, v / 30) for v in range(12, 31)], 0.006, 4)
        s.tube(S("canvas", "2450a8"), [under(x, v / 30) + Vector((0, 0, 0.004)) for v in range(12, 31)], 0.030, 4)
    for x, v, a, c in ((-2.4, 0.80, 0.55, "4a2038"), (0.35, 0.88, 0.42, "1c3c50"), (2.7, 0.74, 0.60, "382c60")):
        grid(s, S("canvas", c), [[under(x + a * (i / 8 - 0.5), v + 0.10 * (j / 6 - 0.5)) - Vector((0, 0, 0.004)) for i in range(9)] for j in range(7)])
        for i in range(12):
            t = i / 12
            for b in (under(x + a * (t - 0.5), v - 0.05), under(x + a * (t - 0.5), v + 0.05)):
                s.tube(S("canvas", "c8c0a8"), [b + Vector((0, -0.03, -0.008)), b + Vector((0.01, 0.03, -0.008))], 0.004, 3)
    for p in edge[5::15]:                                                     # eyelets, and the cord through them
        s.turned(S("brass", "b89860"), 0, 0, 0, [(0.012, 0.01), (0.028, 0.008), (0.032, 0)], 12, T(p.x, p.y + 0.012, p.z - 0.07) @ RX(HALF))
        s.tube(S("canvas", "a89878"), [p + Vector((0, 0.01, -0.07)), Vector((p.x + 0.06, -0.62, 4.06))], 0.008, 5)
    for i in range(46):
        p, l = s.r.choice(edge[8:-8]), s.r.uniform(0.03, 0.22)
        x, y, z = p.x + s.r.uniform(-0.08, 0.08), p.y + 0.02, p.z - 0.14
        s.tube(Glow("a8c0ff", 0.85), [(x, y, z), (x, y, z - l)], [0.006, 0.003], 5)
        if s.r.choice([0.0, 0.0, 0.25, 0.7, 1.4]) == 0:                       # (none on its way down: in a picture it would hang there)
            s.turned(Glow("a8c0ff", 1.0), x, y, z - l, [(0, -0.024), (0.013, -0.010), (0.009, 0.010), (0, 0.034)], 8)
    pole = S("planks", "6c5444")
    for x in (-4.95, 4.95):
        s.tube(pole, [(x, -0.72, 0), (x * 0.995, -0.72, 4.25)], 0.062, 10)
        for z in (3.96, 4.02, 4.08):
            s.ring(S("canvas", "b8a888"), x, -0.72, z, 0.068, 0.012, None, 18)
        s.tube(S("canvas", "a89878"), [(x, -0.72, 4.05), (math.copysign(6.0, x), 1.4, 5.0)], 0.012, 5)
    s.tube(pole, [(-6.0, -0.60, 4.08), (6.0, -0.60, 4.10)], 0.050, 9)
    s.tube(pole, [(-6.0, -3.4, 4.24), (6.0, -3.4, 4.24)], 0.050, 9)
    bulbs(s, (-6.0, 3.4, 3.7), (-4.95, -0.75, 3.78), 0.30, 5, "ffb060", 10)
    bulbs(s, (4.95, -0.75, 3.78), (6.0, 3.4, 3.7), 0.30, 5, "ffb060", 10)
    bulbs(s, (-4.95, -0.78, 3.80), (4.95, -0.78, 3.80), 0.42, 13, "ffb060", 5)
    # On the left: trestles under a cloth, boxes of packs in two tiers, the slate
    q, top = T(-3.80, -1.50, 0) @ RZ(0.36), 0.84
    for sx in (-1, 1):
        for sy in (-1, 1):
            s.tube(pole, [q @ Vector((sx * 1.15, sy * 0.46, 0)), q @ Vector((sx * 1.05, sy * 0.10, top))], 0.034, 7)
    slab(s, S("planks", "8a6c50"), q, 2.75, 1.10, 0.05, (0, 0, top - 0.03))
    velvet = S("canvas", "3a2050")
    grid(s, velvet, [[q @ Vector((-1.42 + 2.84 * i / 30, -0.60 + 1.2 * j / 8, top + 0.004 + 0.006 * noise.noise(Vector((i * 0.4, j * 0.6, 2))))) for i in range(31)] for j in range(9)])
    cloth(s, velvet, q @ T(0, -0.60, top + 0.004), 2.86, 0.70, 7, 0.055, 0.12, 0, 3, 90, 9)
    cloth(s, velvet, q @ T(1.42, 0, top + 0.004) @ RZ(HALF), 1.22, 0.66, 3, 0.05, 0.12, 0, 7, 40, 9)
    slab(s, S("planks", "7a5c44"), q, 2.6, 0.46, 0.30, (0, 0.34, top + 0.155))
    for i in range(4):
        kit.packs_in(s, q @ T(-0.96 + 0.64 * i, 0.34, top + 0.31), kit.PACKS[i % len(kit.PACKS)], 5, 2, 0.42, True, s.r.choice(["2c2832", "3a2c28", "28303a"]))
    for i in range(3):
        kit.packs_in(s, q @ T(-0.86 + 0.70 * i, -0.14, top + 0.01) @ RZ(s.r.uniform(-0.06, 0.06)), kit.PACKS[(i + 4) % len(kit.PACKS)], 4, 2, 0.40, False)
    for i in range(9):
        kit.pack(s, q @ T(s.r.uniform(-1.25, 1.2), s.r.uniform(-0.54, -0.40), top + 0.035) @ RZ(s.r.uniform(-0.6, 0.6)) @ kit.FLAT, None, 0.36, 0.13)
    kit.fan(s, q @ T(1.18, -0.10, top + 0.01) @ RZ(-0.2), 5, 0.30, 0.22)
    s.lamp(*(q @ Vector((0.1, -0.95, 2.0))), "ffd8b0", 26, 0.14, 0)
    pendant(s, *(q @ Vector((1.05, 0.05, 2.78))), "ffb868", 44, 4.1, "3c4448", 0.95, 0.07)
    b = T(-4.55, 0.55, 0.86) @ RZ(0.40)                                      # the slate, hung over it
    slab(s, S("planks", "7a5838"), b, 1.42, 0.06, 2.0, (0, 0.03, 1.72))
    slab(s, S("plaster", "161a1e"), b, 1.26, 0.02, 1.84, (0, -0.008, 1.72))
    for sx in (-1, 1):
        s.tube(S("canvas", "a89878"), [b @ Vector((sx * 0.6, 0.02, 2.70)), b @ Vector((sx * 0.5, 0.02, 3.5))], 0.012, 5)
    p = b @ Vector((0.0, -0.9, 2.9))
    s.lamp(p.x, p.y, p.z, "ffd0a0", 6, 0.12, 0)
    for i, (line_, c, z) in enumerate((("TODAY", "d8d0c0", 0.30), ("FRESH OFF", "c8c0b0", 0.21), ("THE BOAT", "c8c0b0", 0.21), ("NO REFUNDS", "c87078", 0.21), ("NO QUESTIONS", "c8c0b0", 0.17))):
        text(s, S("plaster", c), line_, b @ T(0, -0.022, 2.38 - 0.33 * i) @ RY(0.02 * (i % 2)), z, 0.002, 1.08)
    slab(s, S("plaster", "c8c0b0"), b, 0.5, 0.002, 0.012, (0, -0.020, 2.19))
    s.signs = [((b @ T(0, 0, 1.75)).inverted(), 0.80, 1.00)]
    # In front of it: crates with a tray on them, packs standing in that
    s.crate(-2.62, -3.55, 0, 0.72, 0.22, "9a7c60")
    s.crate(-3.40, -3.25, 0, 0.84, -0.12, "8a7058")
    s.crate(-3.42, -3.22, 0.84, 0.50, 0.3, "9a7c60")
    q = T(-2.60, -3.58, 0.72) @ RZ(0.24)
    wood = S("planks", "9c7450")
    slab(s, wood, q, 0.98, 0.66, 0.03, (0, 0, 0.015))
    for y, h in ((-0.33, 0.17), (0.33, 0.24)):
        slab(s, wood, q, 0.98, 0.03, h, (0, y, h / 2))
    for x in (-0.49, 0.49):
        slab(s, wood, q, 0.03, 0.66, 0.24, (x, 0, 0.12))
    for j in range(2):
        for i in range(3):
            for k in range(2):
                kit.pack(s, q @ T(-0.30 + 0.30 * i + 0.01 * k, -0.20 + 0.30 * j + 0.085 * k, 0.27 + 0.02 * j) @ RX(-0.20) @ RY(s.r.uniform(-0.05, 0.05)), kit.PACKS[(i + j * 2) % len(kit.PACKS)], 0.47, 0.16, 0.05)
    kit.packs_in(s, T(-3.42, -3.22, 1.345) @ RZ(0.34), kit.PACKS[2 % len(kit.PACKS)], 4, 1, 0.42, True)
    s.lamp(-2.45, -4.2, 2.0, "ffc890", 13, 0.12, 0)
    # On the right: steel shelves, their backs to the wall
    q = T(4.18, -0.70, 0) @ RZ(-0.40)
    lit = iter(("28e0a0", "a03cff", "ff8a30", "28a8ff", "ff3a90"))
    for j, z in enumerate(rack(s, q, 2.8, 4, 0.72, 0.72, "5a5862")):
        at = -1.24
        while at < 1.10:
            k = (j * 2 + int(at * 3)) % 4
            e = q @ T(at + 0.24, 0, z)
            if k == 0 or (k == 2 and j in (1, 3)):
                p, c = e @ Vector((0.14, 0, 0)), next(lit, None)
                case(s, p.x, p.y, p.z, -0.44 + s.r.uniform(-0.08, 0.08), s.r.choice(["34343e", "3c3448", "2c3438"]), c, 0.76, 1.85, 8, foils(s) if c else None)
                at += 0.84
            elif k == 1 or s.r.random() < 0.6:
                kit.packs_in(s, e @ RZ(s.r.uniform(-0.06, 0.06)), kit.PACKS[int(j * 2 + at * 2) % len(kit.PACKS)], 5, 2, 0.38, s.r.random() < 0.8)
                at += 0.60
            elif k == 2:
                kit.deck_box(s, e @ T(-0.10, -0.12, 0) @ RZ(0.05), s.r.choice(kit.PACKS), 0.38)
                kit.deck_box(s, e @ T(0.20, -0.08, 0) @ RZ(-0.08), None, 0.38)
                at += 0.62
            else:
                carton(s, e @ RZ(s.r.uniform(-0.12, 0.12)), s.r.uniform(0.30, 0.42), kit.PACKS[int(j * 2 + at * 2 + 3) % len(kit.PACKS)])
                at += 0.58
        for a in (-0.8, 0.0, 0.8):
            p = q @ Vector((a, -0.62, z + 0.56))
            s.lamp(p.x, p.y, p.z, "ffe0c0", 3.2, 0.12, 0)
    s.lamp(*(q @ Vector((-0.4, -1.2, 2.6))), "ffd8b0", 30, 0.14, 0)
    s.crate(2.70, -3.52, 0, 0.80, 0.18, "8a7058")
    case(s, 2.62, -3.48, 0.80, -0.30, "2c3438", "28e0a0", 0.92, 1.85, 9, foils(s))
    s.lamp(2.2, -4.5, 2.1, "ffe0c0", 9, 0.14, 0)
    s.crate(3.55, -3.0, 0, 0.92, -0.2, "8a7058")
    s.crate(3.60, -2.95, 0.92, 0.6, 0.25, "9a7c60")
    kit.packs_in(s, T(3.42, -3.18, 1.525) @ RZ(-0.34), kit.PACKS[-1], 4, 1, 0.44, True)
    # Signs on the walls, what's been dropped
    words(s, "28d0ff", "CARD PACKS", wallR(5.98, 1.95, 4.15), 0.55, 80, 2.6, 0.018, "1c1c26")
    line(s, "ff2a9a", [(5.96, 0.5, 3.62), (5.96, 3.4, 3.62)], 50)
    words(s, "ff2a9a", "NO REFUNDS", wallL(-5.98, 6.6, 4.15), 0.50, 80, 2.6, 0.018, "1c1c26")
    for i, (sx, y, z) in enumerate(((1, 3.4, 1.9), (-1, 5.2, 1.8), (1, 5.4, 2.0), (-1, 9.6, 2.0))):
        poster(s, (wallL if sx < 0 else wallR)(sx * 5.98, y, z) @ RY(0.05 * (i % 3 - 1)), 1.25, i + 3)
    for x, y in ((-4.9, 5.0), (4.8, 5.6), (-4.4, 10.0)):
        s.prop("bin", x, y, 0, 1.1, x)
    bags(s, [(-5.2, 4.1), (5.1, 4.6), (4.2, 10.4)], 1.1)
    pallet(s, 5.1, 3.0, 0, 0.2)
    for x, y, k, a in ((5.1, 3.0, 0.8, 0.2), (-5.2, 2.6, 0.9, -0.2)):
        s.crate(x, y, 0.14, k, a, "8a7058")
    for i in range(9):
        wrapper(s, s.r.uniform(-2.6, 2.6), s.r.uniform(-3.4, 3.0), 0.0, None, 1.2)
    paper(s, spots(s, 34, -5, -4, 5, 12, None))
    cans(s, spots(s, 14, -5, -3, 5, 10, None))
    for i in range(5):
        s.cable((-6.0, s.r.uniform(1, 9), s.r.uniform(5, 8)), (6.0, s.r.uniform(1, 9), s.r.uniform(5, 8)), s.r.uniform(0.4, 1.1), 0.016, S("plaster", "15151a"))


@room(sky=0.06, fill=("8088d8", 260), wet=0.0, polish=0.85, boards=(0.30, -10.0), nook=1.2, exposure=1.45, glow=1.8, rich=1.28, edge=0.25, rims=("a040ff", "28a0ff", 190), window=(1.0, 1.6), front=0.10, lit=2.4, haze=(0.085, 0.030, 0.135), clear_to=15.0, thick=0.020)
def card_library(s):
    """A collector's den, high over the town: cards on every wall, the best of them behind glass."""
    w, y, h = 6.4, 6.6, 6.4
    night(s, "4a1c70", "070a1c", "7a30a0", lift=-0.1)
    shell(s, S("planks", "6a4836"), S("planks", "3a3038"), S("planks", "3c2e34"), w, y, h, [(7.0, 0.55, 4.8, 5.1)], "34241e")
    neon_town(s, 40, 62, -50, 60, 2, 22, 19, 7, -30)
    neon_town(s, 72, 128, -90, 100, 22, 66, 28, 9, -30)
    far_signs(s, 26, -4, 22, 28, 38, -4, 14)
    for x, yy, z, c, p in ((1.6, 8.0, 3.4, "ff3ca0", 330), (4.6, 8.0, 3.8, "3a90ff", 420), (3.0, 11, 6.0, "8a50ff", 900)):
        s.lamp(x, yy, z, c, p, 0.8, 0)
    pane(s, T(3.0, y, 0.55), 4.8, 5.1, 4, 4, "2c2830")
    wood, dark = S("planks", "5c3a2a"), S("planks", "46302a")
    for sx in (-1, 1):                                                       # curtains, tied back
        cloth(s, S("canvas", "4a1c30"), T(3.0 + sx * 2.62, y - 0.14, 5.85), 0.80, 5.7, 4, 0.08, 0, 0, sx + 3, 40, 10, 0.55)
    s.tube(S("brass", "b89860"), [(0.0, y - 0.16, 5.90), (6.0, y - 0.16, 5.90)], 0.03, 9)
    # Binders to the waist all round, framed cards from there up
    for q, l in ((T(-3.0, y - 0.36, 0), 6.3), (wallL(-w + 0.36, 1.4, 0), 9.0), (wallR(w - 0.36, 1.4, 0), 9.0)):
        slab(s, wood, q, l, 0.42, 0.10, (0, 0, 0.05))
        slab(s, wood, q, l, 0.48, 0.06, (0, 0, 1.23))
        slab(s, dark, q, l, 0.03, 1.15, (0, 0.20, 0.62))
        n = round(l / 1.05)
        for i in range(n + 1):
            slab(s, wood, q, 0.05, 0.42, 1.2, (-l / 2 + l * i / n, 0, 0.62))
        slab(s, wood, q, l, 0.40, 0.035, (0, 0, 0.66))
        for i in range(n):
            for z in (0.10, 0.68):
                kit.binders(s, q @ T(-l / 2 + l * (i + 0.5) / n, -0.03, z), l / n - 0.10, 0.44 if z < 0.5 else 0.46)
        x = -l / 2 + 0.4
        while x < l / 2 - 0.3:                                               # what's been stood on top
            k = s.r.random()
            if k < 0.30:
                kit.easel(s, q @ T(x, 0.02, 1.26), 0.40)
            elif k < 0.50:
                kit.deck_box(s, q @ T(x, 0.03, 1.26) @ RZ(s.r.uniform(-0.3, 0.3)), s.r.choice([None, s.r.choice(kit.PACKS)]), 0.32)
            elif k < 0.62:
                kit.pile(s, q @ T(x, -0.02, 1.26) @ RZ(s.r.uniform(-0.4, 0.4)), s.r.randint(8, 34))
            elif k < 0.72:
                kit.long_box(s, q @ T(x + 0.15, 0.0, 1.26), 0.7)
                x += 0.4
            elif k < 0.80:
                p = q @ Vector((x, 0, 1.26))
                cup(s, p.x, p.y, p.z, 0.40, "c8a868")
            x += s.r.uniform(0.38, 0.62)
    frames = lambda: s.r.choice(["3c2820", "2a2428", "6a4c2c"])              # noqa: E731
    for i in range(9):                                                       # (the wall at the back, round one worth a frame of its own)
        for j in range(6):
            x, z = -6.0 + 0.66 * i, 1.98 + 0.72 * j
            if 2 <= i <= 4 and 2 <= j <= 3:
                continue
            kit.framed(s, T(x, y - 0.17, z), 0.56, None, frames(), 0.07)
    kit.framed(s, T(-4.02, y - 0.17, 3.78), 1.22, None, "c8a050", 0.10, kind="brass", bar=0.07, mat=0.05)
    s.lamp(-4.02, y - 1.1, 4.7, "ffd8a0", 40, 0.12, 0)
    s.tube(S("brass", "c8a868"), [(-4.32, y - 0.40, 4.63), (-3.72, y - 0.40, 4.63)], 0.035, 10)
    for sx, wall_ in ((-1, wallL), (1, wallR)):
        for i in range(11):
            for j in range(6):
                kit.framed(s, wall_(sx * (w - 0.17), -0.9 + 0.66 * i, 1.98 + 0.72 * j), 0.56, None, frames(), 0.07)
        s.tube(S("brass", "a08048"), [(sx * (w - 0.42), -4, 5.98), (sx * (w - 0.42), y - 0.3, 5.98)], 0.022, 8)
        for i in range(4):                                                   # brass lamps over them
            yy = -0.6 + 2.0 * i
            s.tube(S("brass", "c8a868"), [(sx * (w - 0.17), yy, 5.94), (sx * (w - 0.55), yy, 6.02), (sx * (w - 0.62), yy, 5.90)], 0.014, 7, 10)
            s.turned(S("brass", "c8a868"), sx * (w - 0.62), yy, 5.78, [(0.03, 0.12), (0.06, 0.09), (0.12, 0.0), (0.11, 0.0)], 18)
            s.turned(Glow("ffc070", 4.0), sx * (w - 0.62), yy, 5.79, [(0, 0), (0.05, 0.02), (0.03, 0.07)], 12)
            s.lamp(sx * (w - 1.0), yy, 5.40, "ffc078", 34, 0.12, 0)
            s.lamp(sx * (w - 1.7), yy, 3.2, "ffd0a8", 17, 0.25, 0)
    kit.ladder(s, wallL(-w + 0.56, 2.3, 0), 5.7, 0.5, 0.18)
    for i in range(min(6, len(kit.MARKS))):                                  # everybody's colours, off the beams
        x = (-5.1, -3.5, -1.9, 1.9, 3.5, 5.1)[i]
        q = T(x, 3.2, h - 0.34)
        s.tube(S("brass", "a08048"), [q @ Vector((-0.42, 0, 0)), q @ Vector((0.42, 0, 0))], 0.018, 8)
        cloth(s, S("canvas", "241c30"), q, 0.74, 0.98, 1, 0.02, 0, 0, i, 14, 8)
        kit.pic(s, q @ T(0, -0.055, -0.48), 0.54, 0.54, kit.MARKS[i], 0.05, "cloth")
    # Glass cases
    kit.cabinet(s, T(-3.95, 3.1, 0) @ RZ(0.40), 1.9, 0.72, 2.75, 3, "b050ff", 0.55, None, "2c2a34", 60)
    kit.cabinet(s, T(4.25, 1.9, 0) @ RZ(-0.52), 1.7, 0.70, 2.65, 3, "28d8d0", 0.55, None, "2c2a34", 60)
    # To sit in: a sofa under the window, a chair, a low table with somebody's binder on it
    kit.rug(s, 1.0, 3.5, 5.0, 3.0, 0.06)
    kit.sofa(s, T(2.9, 5.55, 0), 3.1, "4a2838", ("7a3448", "2c5468", "8a6a34"))
    kit.armchair(s, T(-0.35, 5.0, 0) @ RZ(0.5), "4a2418")
    q = T(1.8, 3.6, 0) @ RZ(0.10)
    slab(s, wood, q, 1.9, 0.95, 0.06, (0, 0, 0.44))
    slab(s, wood, q, 1.7, 0.78, 0.03, (0, 0, 0.16))
    for sx in (-1, 1):
        for sy in (-1, 1):
            slab(s, wood, q, 0.08, 0.08, 0.42, (sx * 0.86, sy * 0.38, 0.21))
    kit.binder(s, q @ T(-0.25, 0.0, 0.47) @ RZ(0.1), 0.72)
    kit.mug(s, q @ T(0.70, 0.18, 0.47), "8c5c4c", 0.6)
    kit.pile(s, q @ T(0.55, -0.22, 0.47) @ RZ(0.4), 22)
    kit.fan(s, q @ T(0.2, -0.40, 0.475) @ RZ(-0.5), 4, 0.24)
    kit.long_box(s, q @ T(-0.4, 0.0, 0.18), 0.8)
    kit.pot_plant(s, 0.15, 6.0, 0, 1.25)
    kit.pot_plant(s, 5.75, 5.75, 0, 1.45)
    for x, yy, n, a in ((-1.6, 5.9, 3, 0.1), (5.4, 3.9, 4, 1.5), (-5.2, 0.9, 2, 1.4), (5.45, 0.2, 3, 1.62), (-2.2, 5.7, 2, 0.5)):
        for k in range(n):
            kit.long_box(s, T(x, yy, 0.25 * k) @ RZ(a + s.r.uniform(-0.08, 0.08)), 0.9, s.r.choice(["b0a48c", "a8987c", "bcb4a4"]))
    # Near, on the left: the desk they're sorted at
    q, top = T(-2.95, -3.05, 0) @ RZ(0.30), 0.86
    slab(s, wood, q, 2.5, 1.45, 0.07, (0, 0, top - 0.035))
    slab(s, dark, q, 2.3, 1.25, 0.16, (0, 0, top - 0.15))
    for sx in (-1, 1):
        slab(s, dark, q, 0.62, 1.2, 0.72, (sx * 0.86, 0, 0.36))
    slope = q @ T(0.34, -0.16, top) @ RZ(0.04) @ RX(0.20)
    slab(s, dark, slope, 1.70, 1.0, 0.02, (0, 0, 0.09))
    kit.binder(s, slope @ T(0, 0, 0.10), 0.98, "3a2038", 0.10)
    desk_lamp(s, *(q @ Vector((-0.70, 0.36, top))), 0.30 - 0.5, "ffb868", 40, "2c5a48")
    line(s, "b040ff", [(-w + 0.30, -4.0, 1.30), (-w + 0.30, y - 0.7, 1.30)], 70, 2.0, 0.014)
    line(s, "28c8ff", [(w - 0.30, -4.0, 1.30), (w - 0.30, y - 0.7, 1.30)], 70, 2.0, 0.014)
    kit.deck_box(s, q @ T(-0.98, -0.30, top) @ RZ(0.35), kit.PACKS[0], 0.38)
    kit.deck_box(s, q @ T(-0.62, -0.42, top) @ RZ(-0.1), None, 0.38)
    kit.pile(s, q @ T(-1.05, -0.62, top) @ RZ(0.2), 26)
    kit.long_box(s, q @ T(0.75, 0.52, top) @ RZ(-0.05), 0.95)
    kit.mug(s, q @ T(1.10, 0.18, top), "4c6c7c", 0.62)
    s.lamp(-2.5, -4.1, 2.3, "ffd0a0", 14, 0.14, 0)
    # On the right: a trunk, what came in it
    q = T(2.95, -3.0, 0) @ RZ(-0.28)
    trunk, brass = S("planks", "5a3628"), S("brass", "b89860")
    slab(s, trunk, q, 1.55, 0.92, 0.74, (0, 0, 0.37))
    for x in (-0.74, -0.25, 0.25, 0.74):
        slab(s, brass if abs(x) > 0.5 else dark, q, 0.07, 0.95, 0.77, (x, 0, 0.375))
    for z in (0.06, 0.70):
        slab(s, brass, q, 1.58, 0.95, 0.05, (0, 0, z))
    slab(s, brass, q, 0.18, 0.03, 0.18, (0, -0.475, 0.58))
    kit.packs_in(s, q @ T(-0.42, 0.12, 0.76) @ RZ(0.12), kit.PACKS[1], 5, 2, 0.42, True)
    kit.pile(s, q @ T(0.22, -0.18, 0.76) @ RZ(-0.3), 30, 0.32)
    kit.pile(s, q @ T(0.55, 0.10, 0.76) @ RZ(0.2), 44, 0.32, None, 0.05, False)
    kit.fan(s, q @ T(-0.10, -0.42, 0.765) @ RZ(0.5), 3, 0.30)
    kit.easel(s, q @ T(0.36, 0.28, 0.76) @ RZ(-0.1), 0.52)
    for x, yy in ((-2.4, 1.2), (2.4, 1.2), (0.0, 5.0)):
        pendant(s, x, yy, 4.15, "ffb868", 110, h, "6a5030", 1.15, 0.07)
    busy(s, w, y, h, 4, 0, True, [(-1, -9, 9), (1, -9, 9)])


@room(eye=(0.0, -2.05, 1.90), at=(0.0, 0.75, 0.83), fov=46.0, sky=0.06, lamps=3.0, fill=("7078c8", 60), wet=0.0, polish=0.62, boards=(0.485, -1.8625), nook=0.8, exposure=1.42, glow=1.8, rich=1.22, edge=0.25, rims=("a040ff", "28a0ff", 26), window=(1.0, 1.6), front=0.10, lit=2.4, haze=(0.085, 0.030, 0.135), clear_to=9.0, thick=0.020)
def deck_builder(s):
    """The table it's all done on, by a window over the town: what's been cut from the deck pushed to its edges."""
    night(s, "4a1c70", "0a0c22", "7a30a0", lift=-0.12)
    top, r = 0.76, s.r
    for i in range(11):                                                      # boards, gone dark with use
        s.box(S("planks", r.choice(["7a4c34", "6c4230", "845238"])), r.uniform(-0.02, 0.02), -1.62 + 0.485 * i, top - 0.07, 9.4, 0.478, 0.07 + r.uniform(-0.002, 0.002), 0, 0.007)
    s.wall(S("brick", "5c4a50"), -7, 3.75, 7, 3.75, 4.0, 0.3, 0, [(3.9, 0.98, 6.2, 2.6)])
    s.box(S("planks", "4a3230"), 0, 3.52, 0.90, 6.7, 0.42, 0.07, 0, 0.015)
    pane(s, T(0, 3.70, 0.97), 6.2, 2.6, 4, 2, "2c2a34")
    neon_town(s, 40, 62, -56, 56, -8, 14, 22, 7, -60)
    neon_town(s, 72, 130, -110, 110, 0, 40, 30, 9, -60)
    far_signs(s, 34, -26, 26, 26, 38, -8, 0)
    for x, c, p in ((-1.7, "b040ff", 70), (0.6, "ff3a9a", 46), (2.3, "2890ff", 90)):
        s.lamp(x, 4.6, 1.75, c, p, 0.5, 0)
    at = lambda x, y, a=0.0: T(x, y, top) @ RZ(a)                            # noqa: E731
    # The lamp: a big tin shade on a sprung arm, over the left of it
    tin, arm = S("plates", "2c3a44"), S("plates", "8c8c94")
    s.turned(tin, -2.75, 2.35, top, [(0, 0.10), (0.10, 0.09), (0.26, 0.05), (0.29, 0.0)], 32)
    s.tube(arm, [(-2.75, 2.35, top + 0.08), (-2.95, 2.15, top + 0.80), (-2.05, 1.62, top + 1.34)], 0.022, 8)
    s.tube(arm, [(-2.68, 2.33, top + 0.08), (-2.88, 2.13, top + 0.78), (-2.02, 1.66, top + 1.28)], 0.014, 7)
    for p in ((-2.92, 2.14, top + 0.79), (-2.04, 1.64, top + 1.31)):
        s.turned(S("brass", "b89860"), 0, 0, 0, [(0, -0.05), (0.045, -0.05), (0.045, 0.05), (0, 0.05)], 14, T(*p) @ RX(HALF))
    shade = T(-1.92, 1.46, top + 1.06) @ RX(-0.30) @ RY(-0.25)
    s.turned(tin, 0, 0, 0, [(0.03, 0.34), (0.09, 0.32), (0.10, 0.22), (0.20, 0.17), (0.34, 0.02), (0.36, 0.0), (0.345, 0.0), (0.19, 0.15), (0.0, 0.18)], 36, shade)
    s.turned(Glow("ffc070", 6.0), 0, 0, 0, [(0, -0.02), (0.07, 0.02), (0.075, 0.08), (0.03, 0.14)], 18, shade)
    p = shade @ Vector((0, 0, -0.10))
    s.lamp(p.x, p.y, p.z, "ffb060", 44, 0.10, 0)
    beam(s, p.x, p.y, p.z + 0.08, 0.95, 1.0, "ffb868", 0.10, 0.33)
    # Down the left: cold coffee, the box it all lives in, a list, a knife through the last card to be cut
    kit.mug(s, at(-1.72, 0.62, 0.35) , "b0a898", 0.92, mark=kit.MARKS[2 % len(kit.MARKS)])
    s.ring(S("plaster", "2a1810"), -1.30, 0.98, top + 0.001, 0.125, 0.004, RX(HALF), 40)
    kit.paper_cup(s, at(-1.40, 2.45), 1.05)
    q = at(-2.52, 1.10, 0.30)
    kit.long_box(s, q @ RZ(1.2), 1.15)
    kit.long_box(s, q @ T(-0.42, 0.10, 0) @ RZ(1.3), 1.15, "a8987c")
    kit.deck_box(s, q @ T(0.36, 0.42, 0) @ RZ(-0.1), kit.PACKS[1], 0.44, "20242c")
    for x, y, a in ((-1.55, 1.52, 0.5), (-1.22, 1.72, 0.2), (-1.02, 1.38, -0.25), (-1.62, -0.18, 0.35), (-1.35, -0.42, 0.10), (-0.86, -0.62, -0.22), (-1.82, 0.10, 0.75), (-0.88, 1.88, 0.6)):
        kit.card(s, at(x, y, a) @ T(0, 0, 0.004 + r.uniform(0, 0.006)) @ RX(r.uniform(-0.012, 0.0)) @ kit.FLAT, 0.36, None, 0.03)
    hit = at(-1.02, 0.42, 0.30)
    kit.card(s, hit @ T(0, 0, 0.004) @ kit.FLAT, 0.40, None, 0.04)
    kit.knife(s, hit @ T(0.02, 0.02, 0.02) @ RZ(0.6) @ RY(0.20) @ RX(-0.14), 0.78)
    note = at(-1.93, 1.86, 0.32)                                             # the list, crossed out and begun again
    slab(s, S("plaster", "cfc8b4"), note, 0.52, 0.72, 0.03, (0, 0, 0.015))
    slab(s, S("plaster", "8a2c2c"), note, 0.52, 0.07, 0.034, (0, 0.33, 0.016))
    for i in range(12):
        l = r.uniform(0.18, 0.38)
        slab(s, S("plaster", "3a3e58"), note, l, 0.012, 0.001, (-0.20 + l / 2, 0.24 - 0.045 * i, 0.0306))
        if r.random() < 0.35:
            slab(s, S("plaster", "a03038"), note @ T(0, 0.24 - 0.045 * i, 0.0312) @ RZ(0.05), l + 0.05, 0.007, 0.001, (-0.20 + l / 2, 0, 0))
    for x, y, a, c in ((-1.45, 1.02, 0.9, "b08a30"), (1.32, 0.98, -0.6, "2c4a8a")):       # a pencil, a pen
        e = T(x, y, top + 0.013) @ RZ(a) @ RY(HALF)
        s.turned(S("plaster", c), 0, 0, 0, [(0, -0.24), (0.012, -0.24), (0.012, 0.20), (0.003, 0.25), (0, 0.255)], 6, e, False)
    # Down the right: what made it in, boxes for it, a telephone with its glass gone
    q = at(1.62, 0.60, -0.30)
    kit.pillow(s, S("plates", "20202a"), q @ T(0, 0, 0.022), 0.34, 0.68, 0.044, 0.18, 40, 10)
    slab(s, S("tiles", "0c0a14"), q, 0.315, 0.655, 0.004, (0, 0, 0.0435))
    slab(s, Glow("7a30c8", 0.30), q, 0.295, 0.62, 0.002, (0, 0, 0.0455))
    kit.pic(s, q @ T(0, -0.02, 0.0472) @ kit.FLAT, 0.295, 0.43, kit.BACKS[2 % len(kit.BACKS)], 0.55)
    hub = Vector((0.05, 0.10))
    for i in range(13):
        a = TAU * i / 13 + r.uniform(-0.15, 0.15)
        pts, p = [], Vector(hub)
        for k in range(5):
            pts.append(q @ Vector((max(-0.147, min(0.147, p.x)), max(-0.31, min(0.31, p.y)), 0.0478)))
            p = p + Vector((math.cos(a + r.uniform(-0.35, 0.35)), math.sin(a + r.uniform(-0.35, 0.35)))) * r.uniform(0.05, 0.12)
        s.tube(Glow("e0c8ff", 0.9), pts, 0.0016, 4)
    for r_ in (0.035, 0.075):
        s.tube(Glow("e0c8ff", 0.8), [q @ Vector((hub.x + r_ * math.cos(a) * r.uniform(0.8, 1.2), hub.y + r_ * math.sin(a) * r.uniform(0.8, 1.2), 0.0478)) for a in [TAU * i / 9 for i in range(10)]], 0.0013, 4)
    s.lamp(*(q @ Vector((0, 0, 0.35))), "9040ff", 4, 0.10, 0)
    kit.paper_cup(s, at(2.02, 0.98), 1.0, "8c5c40")
    kit.pile(s, at(1.18, -0.40, -0.22), 40, 0.36)
    kit.pile(s, at(1.52, -0.28, 0.12), 58, 0.36, None, 0.04, False)
    kit.fan(s, at(0.72, -0.62, 0.15), 3, 0.36, 0.20)
    kit.deck_box(s, at(2.36, 1.72, -0.42), kit.PACKS[2 % len(kit.PACKS)], 0.46)
    kit.deck_box(s, at(1.92, 2.02, -0.15), kit.PACKS[3 % len(kit.PACKS)], 0.46, "2a1c1c")
    kit.deck_box(s, at(2.78, 1.36, -0.5), None, 0.46, "1c2430")
    kit.packs_in(s, at(2.72, 2.42, -0.40), kit.PACKS[4 % len(kit.PACKS)], 6, 2, 0.50, True)
    for x, y, a in ((1.42, 1.56, -0.4), (1.12, 1.82, 0.1), (1.62, 1.26, -0.75), (0.92, 2.12, 0.35)):
        kit.card(s, at(x, y, a) @ T(0, 0, 0.004 + r.uniform(0, 0.006)) @ kit.FLAT, 0.36, None, 0.03)
    for x, y, a in ((1.10, 0.50, 0.4), (1.30, 0.80, 1.1), (-0.72, 1.55, 0.2)):
        kit.die(s, at(x, y, a), 1.35, r.choice(["d8d0c4", "8a2430", "d8d0c4"]))
    for x, y, n in ((1.22, 1.18, 6), (1.34, 1.22, 3), (-1.18, 0.98, 4)):
        coins(s, x, y, top, n)
    for x, y in ((0.55, 2.62), (0.95, 2.80), (-0.5, 2.9)):
        kit.pack(s, at(x, y, r.uniform(-0.6, 0.6)) @ T(0, 0, 0.045) @ kit.FLAT, None, 0.50, 0.16)
    wrapper(s, -0.55, 2.35, top, None, 1.1)
    # On the sill
    for i, x in enumerate((-2.2, -1.75, 1.45, 1.9)):
        kit.card(s, T(x, 3.62, 1.165) @ RX(-0.22) @ RY(r.uniform(-0.06, 0.06)), 0.40, None, 0.04)
    kit.pot_plant(s, 2.75, 3.50, 0.97, 0.62)
    bottle(s, -2.75, 3.46, 0.97, "2c5030", False, 1.5)
    bottle(s, -2.58, 3.52, 0.97, "6a3a14", False, 1.5)
    s.lamp(1.8, -0.6, 1.9, "ffd0b0", 7, 0.16, 0)


@room(eye=(0.0, -8.6, 1.95), at=(0.0, 5.0, 2.25), fov=48.0, sky=0.07, lamps=3.0, fill=("7078d8", 90), wet=0.9, nook=1.4, exposure=1.5, glow=1.8, rich=1.3, edge=0.25, rims=("a040ff", "28d0ff", 200), window=(1.0, 1.6), front=0.10, lit=2.4, haze=(0.085, 0.030, 0.135), clear_to=19.0, thick=0.020)
def auction_house(s):
    """A warehouse after hours: a stage, a gavel, whoever's got the money, and no lot with a paper to it."""
    w, y, h = 8.0, 10.0, 6.8
    s.signs = []
    night(s, "4a1c70", "070a1c", "7a30a0", lift=-0.05)
    s.ground(S("asphalt", "605e78"), -9, -12, 9, 10.4, 0, 0.02, 1.2)
    s.wall(S("brick", "7a6468"), -w, y, w, y, h, 0.35, 0, [(0.9, 3.9, 14.2, 2.2)])
    s.wall(S("brick", "74646c"), -w, -12, -w, y, h, 0.35)
    s.wall(S("brick", "74646c"), w, y, w, -12, h, 0.35)
    s.box(S("corrugated", "4a4c58"), 0, -1, h, 2 * w, 23, 0.12, 0, 0)
    pane(s, T(0, y, 3.9), 14.2, 2.2, 12, 3, "2c2a34")
    neon_town(s, 36, 60, -56, 56, 4, 24, 22, 7, -10)
    neon_town(s, 70, 128, -100, 100, 22, 66, 30, 9, -10)
    far_signs(s, 30, -26, 26, 26, 38, 4, 16)
    for x, c in ((-5, "b040ff"), (0, "3a80ff"), (5, "ff3a9a")):
        s.lamp(x, 12.4, 6.0, c, 420, 0.9, 0)
    steel = S("plates", "4c4c58")
    for i in range(5):                                                       # trusses over it
        yy = 8.4 - 3.0 * i
        s.box(steel, 0, yy, h - 0.12, 2 * w, 0.16, 0.12, 0, 0)
        s.box(steel, 0, yy, h - 0.98, 2 * w, 0.14, 0.10, 0, 0)
        for k in range(14):
            x0, x1 = -w + 2 * w * k / 14, -w + 2 * w * (k + 1) / 14
            s.tube(steel, [(x0, yy, h - (0.93 if k % 2 else 0.12)), (x1, yy, h - (0.12 if k % 2 else 0.93))], 0.030, 6)
        for sx in (-1, 1):
            s.box(steel, sx * (w - 0.18), yy, 0, 0.26, 0.26, h, 0, 0.01)
    for x, z, r_ in ((-w + 0.6, h - 1.3, 0.12), (w - 0.6, h - 1.25, 0.10), (w - 0.9, h - 1.22, 0.06)):
        s.pipe(S("plates", "6c6460"), [(x, y - 0.2, z), (x, -11, z)], r_)
    # The stage: boards, steps, a skirt; velvet behind it; the gavel in the light
    sx0, sx1, sy0, st = 1.3, 6.9, 5.4, 0.78
    boards, dark, brass = S("planks", "7a4c38"), S("planks", "4a2e28"), S("brass", "c8a868")
    for i in range(14):
        s.box(boards, (sx0 + sx1) / 2, sy0 + 0.15 + 0.30 * i, st - 0.06, sx1 - sx0, 0.292, 0.06, 0, 0.006)
    s.box(dark, (sx0 + sx1) / 2, sy0 + 2.2, 0, sx1 - sx0 - 0.06, 4.0, st - 0.06, 0, 0)
    cloth(s, S("canvas", "5a1420"), T((sx0 + sx1) / 2, sy0 - 0.02, st - 0.05), sx1 - sx0, st - 0.08, 22, 0.035, 0, 0, 5, 200, 4)
    s.box(brass, (sx0 + sx1) / 2, sy0 - 0.03, st - 0.07, sx1 - sx0 + 0.06, 0.05, 0.075, 0, 0.008)
    for i in range(3):
        s.box(boards, 3.1, sy0 - 0.24 - 0.30 * i, 0, 1.7, 0.34, st * (3 - i) / 4, 0, 0.01)
        s.box(brass, 3.1, sy0 - 0.41 - 0.30 * i, st * (3 - i) / 4 - 0.02, 1.7, 0.02, 0.03, 0, 0)
    kit.drapes(s, T((sx0 + sx1) / 2, 9.35, 5.3), sx1 - sx0 + 0.4, 4.55, "7a1424", 0.0, 3, 11)
    lx, ly = 4.75, 6.55                                                      # the lectern
    q = T(lx, ly, st)
    for a, b, c, d in ((0.98, 0.70, 0.10, 0.0), (0.80, 0.54, 0.94, 0.10), (0.96, 0.68, 0.07, 1.04), (1.08, 0.78, 0.06, 1.11)):
        slab(s, dark, q, a, b, c, (0, 0, d + c / 2))
    for sx in (-1, 1):
        s.turned(dark, lx + sx * 0.40, ly - 0.28, st + 0.10, [(0.05, 0), (0.05, 0.06), (0.036, 0.10), (0.044, 0.45), (0.036, 0.82), (0.05, 0.86), (0.05, 0.94)], 14)
    slab(s, boards, q, 0.58, 0.02, 0.70, (0, -0.275, 0.57))
    s.turned(brass, 0, 0, 0, [(0, 0.03), (0.12, 0.025), (0.15, 0.04), (0.19, 0.03), (0.20, 0)], 32, q @ T(0, -0.285, 0.58) @ RX(HALF))
    for i in range(12):
        slab(s, brass, q @ T(0, -0.300, 0.58) @ RY(TAU * i / 12), 0.018, 0.012, 0.10, (0, 0, 0.145))
    s.turned(boards, lx + 0.10, ly - 0.10, st + 1.17, [(0, 0.05), (0.10, 0.05), (0.12, 0.03), (0.12, 0.0)], 24)
    g = T(lx + 0.08, ly - 0.12, st + 1.30) @ RZ(0.5)                          # the gavel
    s.turned(S("planks", "9a5c3a"), 0, 0, 0, [(0, -0.16), (0.075, -0.16), (0.080, -0.13), (0.062, -0.09), (0.060, 0.09), (0.080, 0.13), (0.075, 0.16), (0, 0.16)], 24, g @ RX(HALF))
    s.ring(brass, 0, 0, 0, 0.063, 0.008, g @ RX(HALF), 24)
    s.tube(S("planks", "9a5c3a"), [g @ Vector((0.05, 0, 0)), g @ Vector((0.52, 0, -0.03))], [0.018, 0.026], 9)
    pendant(s, lx, ly - 0.1, 5.1, "ffc880", 190, h, "2c3038", 1.5, 0.24)
    s.lamp(lx - 0.6, ly - 1.6, 3.4, "ffd8a8", 60, 0.2, 0)
    # The lot: one card under glass on a plinth, everybody's eyes on it
    c = T(2.55, 6.75, st)
    slab(s, S("marble", "3c3444"), c, 0.86, 0.86, 0.10, (0, 0, 0.05))
    slab(s, S("marble", "4a4054"), c, 0.68, 0.68, 0.72, (0, 0, 0.46))
    slab(s, S("canvas", "5a1420"), c, 0.74, 0.74, 0.05, (0, 0, 0.845))
    for sx in (-1, 1):
        for sy in (-1, 1):
            slab(s, brass, c, 0.028, 0.028, 1.14, (sx * 0.335, sy * 0.335, 1.44))
    slab(s, brass, c, 0.72, 0.72, 0.04, (0, 0, 2.02))
    kit.easel(s, c @ T(0, 0.04, 0.87), 0.92, None, 0.30)
    s.lamp(2.55, 6.1, st + 2.0, "f4f0ff", 26, 0.12, 0)
    s.lamp(2.55, 5.4, st + 2.4, "f8f0ff", 60, 0.14, 0)
    for x, yy, z, a in ((1.75, 7.9, 1.0, 0.25), (6.2, 7.2, 1.0, -0.35), (6.35, 8.4, 1.2, -0.2)):          # pictures on easels: what's up next
        q = T(x, yy, st) @ RZ(a)
        for sx in (-1, 1):
            s.tube(dark, [q @ Vector((sx * 0.38, -0.05, 0)), q @ Vector((sx * 0.06, 0.05, 2.05))], 0.024, 7)
        s.tube(dark, [q @ Vector((0, 0.6, 0)), q @ Vector((0, 0.05, 1.95))], 0.024, 7)
        slab(s, dark, q, 0.9, 0.10, 0.05, (0, -0.06, 0.62))
        kit.framed(s, q @ T(0, -0.06, 1.25) @ RX(-0.10), 1.08, None, "c8a050", 0.10, kind="brass", bar=0.07, mat=0.04)
        s.lamp(*(q @ Vector((0, -0.95, 1.8))), "fff4ec", 26, 0.12, 0)
    hooks = [kit.stanchion(s, x, yy) for x, yy in ((1.25, 4.35), (2.05, 4.55), (4.15, 4.55), (5.45, 4.45), (6.85, 4.2))]
    for a, b in ((0, 1), (2, 3), (3, 4)):
        kit.rope(s, hooks[a], hooks[b])
    # Where they sit; most have gone, some are standing at the back in the dark
    for j in range(4):
        for i in range(6):
            if s.r.random() < 0.90:
                x, yy = -5.4 + 0.92 * i + 0.1 * (j % 2), 3.0 + 1.25 * j
                q = T(x + s.r.uniform(-0.05, 0.05), yy + s.r.uniform(-0.05, 0.05), 0) @ RZ(math.pi - 0.42 + s.r.uniform(-0.12, 0.12))
                for sx in (-1, 1):
                    s.tube(brass, [q @ Vector((sx * 0.21, -0.20, 0)), q @ Vector((sx * 0.20, -0.19, 0.46))], 0.015, 6)
                    s.tube(brass, [q @ Vector((sx * 0.21, 0.24, 0)), q @ Vector((sx * 0.20, 0.20, 0.46)), q @ Vector((sx * 0.20, 0.27, 0.98))], 0.015, 6)
                kit.pillow(s, S("canvas", "6a1824"), q @ T(0, 0, 0.48), 0.46, 0.46, 0.09, 0.35, 20, 8)
                kit.pillow(s, S("canvas", "6a1824"), q @ T(0, 0.255, 0.84) @ RX(-0.12), 0.40, 0.06, 0.32, 0.35, 20, 8)
    away(s, [(x, 8.7 + s.r.uniform(-0.3, 0.3), 0, 0.3) for x in (-5.9, -5.2, -3.7, -1.5, -0.7)], 0.0, dark=True)
    # A gallery down the left: the ones who'd rather not be seen bidding
    gz = 3.05
    for i in range(20):
        s.box(S("planks", "6c5444"), -w + 0.95, -5.0 + 0.76 * i, gz, 1.75, 0.74, 0.07, 0, 0.008)
    s.box(steel, -w + 1.80, 2.2, gz - 0.16, 0.12, 15.2, 0.22, 0, 0)
    for i in range(6):
        s.box(steel, -w + 1.78, -5.0 + 2.9 * i, 0, 0.14, 0.14, gz, 0, 0.008)
    s.rail(S("plates", "7c7a84"), [(-w + 1.80, -5.2, gz + 0.07), (-w + 1.80, 9.6, gz + 0.07)], 1.02, 0.42, 0.024, 2, 0.014)
    away(s, [(-w + 1.25 + s.r.uniform(-0.2, 0.15), yy, gz + 0.07, HALF) for yy in (0.3, 1.1, 2.6, 3.9, 4.6, 6.3, 7.2, 8.4)], 0.25, dark=True)
    for yy in (1.6, 5.4, 8.8):
        s.lamp(-w + 0.6, yy, gz + 1.9, "a050ff", 60, 0.3, 0)
    # A cage under it, lots with their numbers on
    m = S("plates", "7c7c88")
    for yy in (-0.4, 2.0, 4.4, 6.8, 9.2):
        s.tube(m, [(-6.05, yy, 0), (-6.05, yy, 2.85)], 0.036, 8)
    for z in (0.06, 1.45, 2.84):
        s.tube(m, [(-6.05, -0.4, z), (-6.05, 9.2, z)], 0.024, 6)
    for i in range(110):
        a = -3.2 + 0.115 * i
        for d in (-1, 1):
            y0, y1 = (a, a + 2.8) if d > 0 else (a + 2.8, a)
            lo, hi = 0.0, 1.0
            if y1 != y0:
                t0, t1 = sorted(((-0.4 - y0) / (y1 - y0), (9.2 - y0) / (y1 - y0)))
                lo, hi = max(lo, t0), min(hi, t1)
            if hi > lo:
                s.tube(S("plates", "9a9aa8"), [(-6.05 + 0.005 * d, y0 + (y1 - y0) * lo, 0.06 + 2.78 * lo), (-6.05 + 0.005 * d, y0 + (y1 - y0) * hi, 0.06 + 2.78 * hi)], 0.007, 3)
    for i in range(9):
        k = s.r.uniform(0.75, 1.15)
        x, yy = -7.0 + s.r.uniform(-0.3, 0.2), 0.3 + 1.02 * i
        s.crate(x, yy, 0, k, s.r.uniform(-0.2, 0.2), "8a7058")
        if s.r.random() < 0.7:
            s.crate(x + 0.05, yy, k, 0.62, s.r.uniform(-0.3, 0.3), "9a7c60")
        text(s, S("plaster", "d8d0c0"), "LOT %d" % (s.r.randint(11, 98)), wallL(x + k / 2 + 0.035, yy, k * 0.5), 0.22, 0.002)
    for yy in (1.2, 4.4, 7.6):
        s.lamp(-6.6, yy, 2.7, "ff50b0", 26, 0.12, 0)
    # Near, on the left: crates and an open case; on the right: shelves of what's to come
    for x, yy, z, k, a in ((-3.95, -3.30, 0, 1.02, 0.22), (-5.10, -2.75, 0, 1.15, -0.15), (-5.05, -2.75, 1.15, 0.72, 0.2), (-3.15, -3.55, 0, 0.62, -0.25)):
        s.crate(x, yy, z, k, a, "8a7058")
    text(s, S("plaster", "d8d0c0"), "LOT 7", T(-3.95, -3.30, 0) @ RZ(0.22) @ T(0, -0.55, 0.50), 0.26, 0.002)
    case(s, -3.90, -3.28, 1.02, 0.36, "3c3448", "c040ff", 1.02, 1.85, 40, cased(s))
    kit.pile(s, T(-3.15, -3.55, 0.62) @ RZ(0.3), 40, 0.34)
    case(s, -5.02, -2.72, 1.87, 0.30, "2c3438", None, 0.72)
    kit.easel(s, T(-5.02, -2.80, 2.02) @ RZ(0.4), 0.50)
    q = T(5.75, -0.4, 0) @ RZ(-0.50)
    glowing = iter(("28e0c8", "a03cff", "ff8a30", "28a8ff"))
    for j, z in enumerate(rack(s, q, 2.7, 4, 0.72, 0.72, "5a5862")):
        at = -1.10
        while at < 1.05:
            k, e = (j * 3 + int(at * 4)) % 5, q @ T(at + 0.24, 0, z)
            if k in (0, 3):
                p, col = e @ Vector((0.14, 0, 0)), next(glowing, None)
                case(s, p.x, p.y, p.z, -0.50 + s.r.uniform(-0.08, 0.08), s.r.choice(["34343e", "3c3448", "2c3438"]), col, 0.76, 1.85, 14, (cased(s) if j % 2 else foils(s)) if col else None)
                at += 0.84
            elif k == 1:
                kit.packs_in(s, e, None, 5, 2, 0.38, s.r.random() < 0.7)
                at += 0.60
            elif k == 2:
                kit.long_box(s, e @ T(0.10, 0, 0) @ RZ(s.r.uniform(-0.06, 0.06)), 0.66)
                at += 0.76
            else:
                kit.deck_box(s, e @ T(-0.10, -0.10, 0), None, 0.38)
                kit.easel(s, e @ T(0.22, 0.05, 0), 0.46)
                at += 0.64
    s.lamp(*(q @ Vector((-0.2, -1.0, 2.7))), "ffd0a0", 36, 0.12, 0)
    for x, yy, z, k, a in ((4.05, -3.15, 0, 1.0, -0.25), (5.15, -2.75, 0, 1.2, 0.12), (3.25, -3.55, 0, 0.60, 0.3)):
        s.crate(x, yy, z, k, a, "8a7058")
    case(s, 4.02, -3.15, 1.0, -0.38, "2c3438", "28e0c8", 1.0, 1.85, 38, foils(s))
    text(s, S("plaster", "d8d0c0"), "LOT 23", T(4.05, -3.15, 0) @ RZ(-0.25) @ T(0, -0.54, 0.50), 0.24, 0.002)
    coins(s, 3.18, -3.62, 0.60, 7)
    coins(s, 3.32, -3.55, 0.60, 4)
    notes(s, T(3.28, -3.72, 0.60) @ RZ(0.4), 3)
    kit.neon_cards(s, wallR(w - 0.22, 2.6, 4.45), 1.7, power=170)
    line(s, "ff2a9a", [(sx0, sy0 - 0.07, 0.06), (sx1, sy0 - 0.07, 0.06)], 60, 2.2, 0.018)
    line(s, "8a3cff", [(-w + 1.74, -5.0, gz - 0.02), (-w + 1.74, 9.4, gz - 0.02)], 90, 2.2, 0.018)
    words(s, "28d8e0", "GOING ONCE", T(-3.6, y - 0.24, 3.30), 0.60, 90, 2.6, 0.020, "1c1c26")
    words(s, "ff2a9a", "GOING TWICE", T(-3.6, y - 0.24, 2.45), 0.60, 90, 2.6, 0.020, "1c1c26")
    bulbs(s, (-w + 0.3, 2.0, 5.4), (0, 5.2, 5.5), 0.55, 11, "ffb060", 6)
    bulbs(s, (0, 5.2, 5.5), (w - 0.3, 2.4, 5.4), 0.55, 11, "ffb060", 6)
    paper(s, spots(s, 34, -4, -5, 5, 8, None))


@room(eye=(0.0, -6.9, 1.85), at=(0.0, 5.0, 1.85), fov=44.0, sky=0.05, fill=("8088d8", 230), wet=0.0, polish=0.80, boards=(0.30, -10.0), nook=1.2, exposure=1.35, glow=1.8, rich=1.28, edge=0.25, rims=("a040ff", "3a80ff", 190), window=(1.0, 1.6), front=0.10, lit=2.4, haze=(0.085, 0.030, 0.135), clear_to=13.0, thick=0.020)
def achievements(s):
    """The back room of the gym, where what's been won is kept."""
    w, y, h = 5.6, 4.6, 5.9
    night(s, "4a1c70", "070a1c", "7a30a0", lift=-0.1)
    shell(s, S("planks", "6a4836"), S("brick", "7c5c50"), S("brick", "745a54"), w, y, h, [], "3a281e", left=[(10.4, 1.3, 2.4, 3.6)], right=[(1.8, 1.3, 2.4, 3.6)])
    pane(s, T(-w, 1.6, 1.3) @ RZ(HALF), 2.4, 3.6, 3, 4)
    pane(s, T(w, 1.6, 1.3) @ RZ(-HALF), 2.4, 3.6, 3, 4)
    r = s.r
    for sx in (-1, 1):
        for i in range(16):
            s.front(sx * r.uniform(12, 40), r.uniform(-4, 40), 6, 6, r.uniform(18, 46), "50486c", 0, -14)
        for i in range(18):
            s.box(Glow(r.choice(NEONS), r.uniform(1.4, 2.4)), sx * r.uniform(14, 22), r.uniform(6, 34), r.uniform(-2, 12), 0.16, 0.16, r.uniform(1.5, 6), bevel=0)
        s.lamp(sx * 6.9, 1.7, 2.7, "a040ff" if sx < 0 else "3a80ff", 420, 0.6, 0)
        s.lamp(sx * 7.0, 3.2, 2.4, "ff3a9a" if sx < 0 else "8a50ff", 200, 0.5, 0)
    wood, dark, brass = S("planks", "6a4230"), S("planks", "46302a"), S("brass", "c8a868")
    for z in (0.92,):                                                        # panelling to the waist
        s.box(dark, 0, y - 0.20, 0.2, 2 * w, 0.05, z - 0.2, 0, 0)
        s.box(wood, 0, y - 0.22, z, 2 * w, 0.10, 0.09, 0, 0.012)
        for i in range(15):
            s.box(wood, -w + 0.4 + 0.8 * i - 0.4, y - 0.235, 0.22, 0.09, 0.05, z - 0.22, 0, 0.008)
    # The wall: everybody who ever won here, brown with age, and what they wore round their waists
    gold = ["d8b050", "c8ccd4", "c08048"]
    taken = [(-1.02, 1.02, 2.42, 3.82), (-2.36, -1.08, 1.2, 1.98), (-1.02, 1.02, 1.15, 2.28), (1.08, 2.36, 1.2, 1.98)]
    who = r.sample(sorted(kit.FACES), min(40, len(kit.FACES)))
    kit.framed(s, T(0, y - 0.17, 3.12), 1.06, who[0], "c8a050", 0.05, "photo", 1.64, kit.portrait(who[0], 1.64 / 1.06), 0.09, 0.05, "brass")
    done = []
    for _ in range(4000):
        fw, fh = r.choice([(0.84, 0.56), (0.66, 0.44), (0.96, 0.62), (0.52, 0.52), (0.52, 0.70), (0.44, 0.58)])
        x, z = r.uniform(-5.2, 5.2), r.uniform(1.25, 5.30)
        box = (x - fw / 2 - 0.075, x + fw / 2 + 0.075, z - fh / 2 - 0.075, z + fh / 2 + 0.075)
        if abs(x) > 2.7 and z < 3.6:                                         # (furniture in front of it)
            continue
        if any(box[0] < b[1] and box[1] > b[0] and box[2] < b[3] and box[3] > b[2] for b in taken + done):
            continue
        done.append(box)
        name = who[len(done) % len(who)]
        kit.framed(s, T(x, y - 0.17, z) @ RY(r.uniform(-0.02, 0.02)), fh, name, r.choice(["3c2820", "2a2024", "6a4c2c", "4a3428"]), 0.05, "photo", fw, kit.portrait(name, fw / fh), 0.030, 0.035)
    kit.belt(s, T(0, y - 0.24, 1.98), 1.02, kit.MARKS[0], round_=0.0)
    kit.belt(s, T(0, y - 0.24, 1.46), 0.94, kit.MARKS[2 % len(kit.MARKS)], "2a1014", "d0d0d8")
    for sx in (-1, 1):
        for i in range(5):
            kit.medal(s, T(sx * 1.72 + 0.22 * (i - 2), y - 0.24, 1.90), gold[i % 3], r.choice(["8a1c28", "1c3c7a", "2c5a34", "6a2c7a"]), 1.0, 0.30)
        s.box(wood, sx * 1.72, y - 0.23, 1.88, 1.16, 0.05, 0.07, 0, 0.008)
    # Shelves of cups in the corner, the case the good ones are in, across from them
    q = T(-4.15, 3.95, 0) @ RZ(0.34)
    tall, wide = 3.80, 2.35
    slab(s, dark, q, wide, 0.05, tall, (0, 0.28, tall / 2))
    for sx in (-1, 1):
        slab(s, wood, q, 0.09, 0.62, tall, (sx * wide / 2, 0, tall / 2))
    slab(s, wood, q, wide + 0.24, 0.70, 0.12, (0, 0, tall))
    for j, z in enumerate((0.10, 0.86, 1.60, 2.34, 3.08)):
        slab(s, wood, q, wide, 0.60, 0.05, (0, 0, z))
        for a in (-0.6, 0.6):
            p = q @ Vector((a, -0.42, z + 0.52))
            s.lamp(p.x, p.y, p.z, "ffc888", 7, 0.12, 0)
        slab(s, Glow("ffc070", 1.6), q, wide - 0.3, 0.03, 0.02, (0, -0.24, z + 0.69))
        x = -wide / 2 + 0.26
        while x < wide / 2 - 0.16:
            hh = r.uniform(0.40, 0.60)
            p = q @ Vector((x, r.uniform(-0.06, 0.04), z + 0.025))
            if r.random() < 0.80:
                cup(s, p.x, p.y, p.z, hh, r.choice(["d8b050", "d8b050", "c8ccd4", "c08048"]), r.random() < 0.75)
                x += hh * 0.52 + 0.12
            elif r.random() < 0.5:                                           # the card of whoever won it
                kit.easel(s, q @ T(x + 0.03, 0, z + 0.025), 0.50)
                x += 0.46
            else:                                                            # a plate with their names on
                slab(s, wood, q @ T(x + 0.03, 0.05, z + 0.28) @ RX(-0.22), 0.36, 0.03, 0.46)
                slab(s, brass, q @ T(x + 0.03, 0.05, z + 0.28) @ RX(-0.22), 0.28, 0.012, 0.36, (0, -0.02, 0))
                for i in range(5):
                    slab(s, S("plaster", "4a3018"), q @ T(x + 0.03, 0.05, z + 0.28) @ RX(-0.22), 0.20, 0.004, 0.018, (0, -0.028, 0.12 - 0.055 * i))
                x += 0.46
    for x, hh, m in ((-0.72, 0.62, "d8b050"), (0.0, 0.80, "d8b050"), (0.70, 0.62, "c8ccd4")):
        p = q @ Vector((x, 0, tall + 0.06))
        cup(s, p.x, p.y, p.z, hh * 0.9, m)

    def won(e, wide_, room_):                                                # what's in the case, a shelf at a time
        n = 3
        for i in range(n):
            p = e @ Vector(((i - 1) * wide_ / n, 0, 0))
            cup(s, p.x, p.y, p.z, min(0.52, room_ * 0.80) * (1.0 if i == 1 else 0.82), ("d8b050", "e0c060", "c8ccd4")[i])
    kit.cabinet(s, T(4.15, 3.85, 0) @ RZ(-0.36), 1.95, 0.68, 3.75, 4, "5a80ff", 0.42, won, "3a2c30", 60)
    # Three that wouldn't fit on a shelf
    for x, yy, z, hh, m in ((-2.55, 3.85, 0.62, 1.05, "d8b050"), (2.55, 3.85, 0.62, 1.05, "d0d4dc")):
        s.box(S("marble", "3c3440"), x, yy, 0, 0.66, 0.66, z - 0.06, 0, 0.015)
        s.box(S("marble", "4a4050"), x, yy, z - 0.06, 0.76, 0.76, 0.06, 0, 0.012)
        slab(s, brass, T(x, yy - 0.335, z * 0.5), 0.40, 0.012, 0.15)
        cup(s, x, yy, z, hh, m)
        s.lamp(x, yy - 0.9, 2.6, "ffd090", 26, 0.10, 0)
    kit.rug(s, 0.0, 1.4, 5.2, 3.0, 0.0, ("5a2028", "c8a868", "2a2038"))
    kit.armchair(s, T(-3.05, 1.05, 0) @ RZ(0.95), "5a2a1c")
    kit.armchair(s, T(3.15, 1.15, 0) @ RZ(-0.95), "5a2a1c")
    s.turned(wood, 3.95, 2.35, 0, [(0.26, 0), (0.22, 0.04), (0.04, 0.10), (0.04, 0.56), (0.30, 0.60), (0.32, 0.64), (0, 0.64)], 30)
    bottle(s, 3.90, 2.32, 0.64, "6a3a14", False, 1.25)
    for sx in (-1, 1):                                                       # chests along the panelling
        for i in range(2):
            q = T(sx * (0.62 + 0.95 * i), y - 0.62, 0)
            slab(s, S("planks", "54483a"), q, 0.84, 0.50, 0.46, (0, 0, 0.23))
            for a in (-0.38, 0.38):
                slab(s, brass, q, 0.05, 0.52, 0.48, (a, 0, 0.235))
            slab(s, brass, q, 0.14, 0.02, 0.12, (0, -0.26, 0.34))
    glove(s, -0.75, y - 0.68, 0.58, 0.5, "a82028", 1.0)
    glove(s, -0.42, y - 0.70, 0.58, -0.4, "a82028", 1.0)
    cup(s, 1.50, y - 0.62, 0.46, 0.46, "c08048")
    kit.easel(s, T(0.62, y - 0.62, 0.46), 0.46)
    # Near: a chair's back and a chest with rings on it, on the left; the big one, on the right
    s.crate(-2.62, -2.95, 0, 0.78, 0.25, "8a7058")
    slab(s, S("canvas", "5a1420"), T(-2.62, -2.95, 0.785) @ RZ(0.25), 0.84, 0.84, 0.012)
    cloth(s, S("canvas", "5a1420"), T(-2.62, -2.95, 0.79) @ RZ(0.25) @ T(0, -0.42, 0), 0.86, 0.34, 3, 0.04, 0.0, 0, 4, 30, 6)
    q = T(-2.62, -2.95, 0.80) @ RZ(0.25)
    kit.belt(s, q @ T(0.02, 0.08, 0.13) @ RX(-0.95), 0.72, kit.MARKS[3 % len(kit.MARKS)], "1c1618", "d8b050")
    for x, yy, m in ((-0.26, -0.28, "d8b050"), (-0.10, -0.32, "c8ccd4"), (0.22, -0.30, "d8b050")):         # rings in their boxes
        slab(s, S("canvas", "181420"), q, 0.13, 0.11, 0.06, (x, yy, 0.03))
        s.ring(S("brass", m), 0, 0, 0, 0.034, 0.009, q @ T(x, yy, 0.085) @ RX(HALF) @ RX(HALF), 22)
        s.turned(S("tiles", "a01c30"), 0, 0, 0, [(0, 0.018), (0.016, 0.010), (0.018, 0)], 8, q @ T(x, yy, 0.122), False)
    s.box(S("marble", "3c3440"), 2.70, -2.85, 0, 0.82, 0.82, 0.62, -0.25, 0.015)
    s.box(S("marble", "4a4050"), 2.70, -2.85, 0.62, 0.92, 0.92, 0.07, -0.25, 0.012)
    cup(s, 2.72, -2.76, 0.69, 1.02, "d8b050")
    glove(s, 2.42, -3.14, 0.80, 0.3, "a82028", 0.9)
    glove(s, 2.72, -3.20, 0.80, -0.4, "a82028", 0.9)
    s.lamp(2.2, -4.2, 2.7, "ffd8a0", 17, 0.12, 0)
    s.lamp(-2.4, -4.2, 2.4, "ffd0a0", 13, 0.12, 0)
    for x, yy, p in ((-3.6, 2.6, 120), (0.0, 3.0, 120), (3.6, 2.6, 110), (-1.9, 0.6, 70), (1.9, 0.6, 70)):
        pendant(s, x, yy, 4.55, "ffb868", p, h, "2c3432", 0.95, 0.08)
    busy(s, w, y, h, 9, 0, True, [(-1, -9, 9), (1, -9, 9)])
    paper(s, spots(s, 8, -3, -3, 3, 3, None))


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


def props(s):
    """The arenas' own things that stand about in it (assets/models/prop_*.glb)."""
    out = []
    for i, (name, x, y, z, k, turn, _) in enumerate(s.marks):
        was = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(ra.ROOT, "assets", "models", "prop_%s.glb" % name))
        e = ra.put("Prop_%d" % i, None)
        e.matrix_world = T(x, y, z) @ RZ(turn) @ Matrix.Scale(k, 4)
        for o in [o for o in bpy.data.objects if o not in was and o is not e]:
            if o.parent is None:
                o.parent = e
            if o.type == "MESH":
                out.append(o)
    bpy.context.view_layer.update()
    return out


def heavens(m, low, high, cloud, lift):
    """The night sky: the town's glow along the bottom of it, dark overhead, clouds lit from below."""
    s = film.Nodes(m.node_tree)
    s.n.clear()
    way = s.vec("NORMALIZE", s.new("NewGeometry").outputs["Position"])
    x, y, z = s.split(way)[:3]
    up = s.sub(z, lift)
    flat = s.join(s.math("DIVIDE", x, s.add(s.math("MAXIMUM", up, 0.0), 0.16)), s.math("DIVIDE", y, s.add(s.math("MAXIMUM", up, 0.0), 0.16)), 0.0)
    base = s.mix(s.math("POWER", s.step(up, -0.03, 0.42), 0.6), film.lin(low), film.lin(high))
    n = s.noise(s.vec("ADD", flat, s.vec("SCALE", s.join(s.noise(flat, 0.9, 4), s.noise(flat, 1.1, 4), 0.0), 0.9)), 0.62, 11, 0.60)
    puff = s.mul(s.step(n, 0.50, 0.74), s.step(up, 0.70, 0.05))
    under = s.mul(s.step(n, 0.60, 0.50), s.step(n, 0.44, 0.52))               # (the town's light catches their edges)
    c = s.vec("ADD", base, s.vec("SCALE", film.lin(cloud), s.add(s.mul(puff, 0.30), s.mul(under, 0.16))))
    e = s.new("Emission")
    s.put(e.inputs[0], c)
    s.put(e.inputs[1], 1.0)
    s.t.links.new(e.outputs[0], s.new("OutputMaterial").inputs[0])


def shot(name, out, k, how):
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    name, _, season = name.partition("@")                                     # ("alley@winter": set_season.py)
    s, look = Set(name, sum(map(ord, name))), dict(LOOKS[name])
    name_ = look.get("file", "bg_" + name) + ("_" + season if season else "")  # (what the picture's called)
    ROOMS[name](s)
    g = lambda p: (p[0], p[2], -p[1])                                        # noqa: E731  (Blender's axes to Godot's, as the arenas' tables have them)
    table = {"eye": g(look.get("eye", EYE)), "look": g(look.get("at", AT)), "fov": look.get("fov", FOV)}
    set_fine.fine(s, "room_" + name.removesuffix("_lamp"), ra.rays(table, 1.0, W, H), None, 40000)
    if season:
        look = set_season.room_look(name, season, look)
        set_season.dress_room(s, name, season, ra.rays(table, 1.0, W, H))
    if how == "bare":                                                        # (what's behind what hangs in the open: tools/live_art/make_under.py)
        sways.bared(s.bm.values())
        name_ += "_bare"
    objs = []
    for key, bm in list(s.bm.items()) + [(key, bm) for how, _, where, bms, _ in s.movers for key, bm in bms.items() if not bmesh.ops.transform(bm, matrix=where, verts=bm.verts)]:
        me = bpy.data.meshes.new(key.split("|")[0])
        bm.to_mesh(me)
        if me.polygons:
            me.materials.append(bpy.data.materials[key])
            objs.append(ra.put(key, me))
    if how == "sway":
        props(s)
        ra.cycles(1, False)
        w, h = W // 4, H // 4
        bpy.context.view_layer.use_pass_z = True
        ra.sways_map(name_, w, h, 1.0, table, out)
        print("%s: done in %.1f s" % (name, time.time() - t0), flush=True)
        return
    for m in bpy.data.materials:
        p = m.name.split("|")
        if p[0] == "Beam":
            m.use_nodes = True
            air(m, p[4], float(p[1]), float(p[2]), float(p[3]))
        elif p[0] == "Night":
            m.use_nodes = True
            heavens(m, *p[2:5], float(p[1]))
        elif p[0] in film.KINDS:
            film.make(m, look)
    objs += props(s)
    ra.light({"ambient": look.get("ambient", "504878"), "level": 1.0, "power": 0.0}, look)
    bpy.context.scene.world.light_settings.distance = look.get("nook", 1.3)  # (how near something has to be to shade a corner: a room's own walls are always near)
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
    print("%s: built in %.1f s, %d faces" % (name, time.time() - t0, sum(len(o.data.polygons) for o in objs)), flush=True)
    w, h = int(W * k), int(H * k)
    if how in ("clips", "clipslook"):
        clips.film(name, name_, season, table, objs, look, out, w, h, k * H / 1600, how == "clipslook")
        print("%s: done in %.1f s" % (name, time.time() - t0), flush=True)
        return
    if how == "fires":                                                       # (only where the flames are, again)
        ra.camera(table, w, h, 1.0)
        bpy.context.view_layer.update()
        f_ = os.path.join(out, name_ + "_q.json")
        with open(f_, encoding="utf8") as f:
            was = json.load(f)
        was["fires"] = clips.burning(getattr(s, "fires", []), w, h)
        with open(f_, "w", encoding="utf8") as f:
            json.dump(was, f, separators=(",", ":"))
        print("%s: %s" % (name, was["fires"]), flush=True)
        return
    if how in ("stay", "staylook"):
        clips.stay(name, name_, season, table, objs, look, out, w, h, k * H / 1600, getattr(s, "fires", []), how == "staylook")
        print("%s: done in %.1f s" % (name, time.time() - t0), flush=True)
        return
    a = ra.shoot(name, w, h, 1.0, table, objs, [], {"look": 64, "map": 4}.get(how, 110), out)
    if how == "map":
        depth_map(a, name_, out)
        return
    pic = develop.develop(a, look, k * H / 1600)
    fires = []                                                               # (burnt into the small picture only: the game has its own there, room.gdshader)
    at = ra.view(None, 1.0, w, h)
    ty = math.tan(bpy.context.scene.camera.data.angle_y / 2)
    for i, (x, y, z, tall, c) in enumerate(getattr(s, "fires", [])):
        u, d, far = at((x, y, z))
        fires.append((u * w, d * h, far, tall * 1.5 / far / ty / 2 * h, film_rgb(c), (i * 11) % 48))
    if fires and how == "look":
        sheet = develop.read_picture(os.path.join(ra.ROOT, "assets", "live", "fx.webp"))[..., 0]
        pic = develop.burn(pic, a["Depth"], sorted(fires, key=lambda f: -f[2]), sheet)
    # (the ink's lines reach round from the far edge: its first and last rows are taken from beside them)
    rim = math.ceil(6 * h / 2160)
    pic[:rim], pic[-rim:] = pic[rim], pic[-rim - 1]
    pic[:, :rim], pic[:, -rim:] = pic[:, rim:rim + 1], pic[:, -rim - 1:-rim]
    if how == "look":
        develop.write(os.path.join(out, "%s_look.webp" % name_), pic, 90)
    else:
        develop.write(os.path.join(out, "%s.jpg" % name_), pic, 90)
        depth_map(a, name_, out)
        if how == "bare":
            print("%s: done in %.1f s" % (name, time.time() - t0), flush=True)
            return
        turn = np.array(bpy.context.scene.camera.matrix_world.to_3x3(), np.float32)
        ao = a.get("Ambient Occlusion", a.get("AO"))                          # (which way it faces as the camera sees it, and how open it is)
        ra.faces(os.path.join(out, "%s_n.webp" % name_), a["Normal"] @ turn, None if ao is None else ao[..., 0] if ao.ndim == 3 else ao)
    print("%s: done in %.1f s" % (name, time.time() - t0), flush=True)


def depth_map(a, name_, out, step=2):
    """What living_bg.gd moves the picture by. Each of its points is as near as the nearest thing under it or beside it: an edge's
    ink goes with what it's the edge of."""
    far = np.clip(np.log(np.clip(a["Depth"], 1.5, 45.0) / 1.5) / math.log(30.0), 0, 1)
    for ax in (0, 1):
        far = np.minimum(np.minimum(far, np.roll(far, 2, ax)), np.roll(far, -2, ax))
    glow = develop.ease(develop.lum(a["Emission"]), 0.6, 2.0)
    h, w = far.shape[0] // step, far.shape[1] // step
    far = far[:h * step:step, :w * step:step]
    for ax in (0, 1):      # (an edge is a line and not steps of dots: the shader's smooth look between them then goes as a curve does)
        far = (np.take(far, np.r_[0, 0:far.shape[ax] - 1], ax) + 4 * far + np.take(far, np.r_[1:far.shape[ax], far.shape[ax] - 1], ax)) / 6
    mean = lambda c: np.clip(c, 0, 1)[:h * step, :w * step].reshape(h, step, w, step).mean((1, 3))      # noqa: E731
    develop.write(os.path.join(out, "%s_z.png" % name_), np.stack([far, mean(develop.blur(a["wet"], 2)), mean(develop.blur(glow, 2))], -1))


def film_rgb(c):
    return [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    for name in args[3:]:
        shot(name, args[0], float(args[1]), args[2])
