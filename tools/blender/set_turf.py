# The turf map's city (godot/scripts/ui/turf_3d.gd), built like Story Mode's sets (make_sets.py: `-- turf`): every
# district is an arena, and here it's that place seen from the air, where the painted map (assets/turf_city.jpg) has it.
# A river, ring roads round the districts, bridges, blocks of flats between. Marks for the game: District_<id> (where it
# is), Road_<way>_<n> (what the traffic follows). One unit is a metre and a half or so: it's a model of a city.
import contextlib
import math

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

from make_sets import Glow, RX, RY, RZ, S, T, TAU, paint
from set_dress import HALF, angel, grid, leaves, slab, text, wreck
import set_life as sl
from set_places import place
from set_table import bike, candles, carp, fern, shroom, star

DISTRICTS = {"junkyard": (-36, 43), "rooftop": (-13, 45), "pit": (10, 42), "observatory": (36, 45), "casino": (-46, 27), "crypt": (-18, 26), "base": (19, 21), "graveyard": (46, 25),
             "alley": (-34, 12), "docks": (-44, -5), "frozen": (-17, 5), "lab": (12, 3), "grove": (42, 6), "canyon": (-36, -25), "clocktower": (-10, -17), "mirror": (16, -16),
             "koi": (40, -15), "caldera": (3, -34)}
RIVER = [(33, 125), (29, 95), (26, 62), (25, 50), (23, 34), (8, 31.5), (0, 25), (-2, 14), (-2.5, 3), (-4, -5), (-14, -6.5), (-26, -8), (-38, -12), (-52, -13)]
WIDE = 2.6                                                                  # half of it
R = 8.0                                                                     # a district
RING = 9.6                                                                  # the road round it


def _seg(p, a, b):
    d = b - a
    t = max(0.0, min(1.0, (p - a).dot(d) / max(d.length_squared, 1e-6)))
    return (p - a - d * t).length


def wet(x, y):
    """How far into the water (above 0) or away from it (below)."""
    p = Vector((x + 1.2 * noise.noise(Vector((x * 0.09, y * 0.09, 1))), y + 1.2 * noise.noise(Vector((x * 0.09, y * 0.09, 7)))))
    d = min(_seg(p, Vector(a), Vector(b)) for a, b in zip(RIVER, RIVER[1:])) - WIDE
    e = (math.hypot((x + 54) / 17, (y + 11.5) / 5.6) - 1) * 6
    return -min(d, e)


def on_road(x, y):
    p = Vector((x, y))
    return min([abs((p - Vector(c)).length - RING) for c in DISTRICTS.values()] + [_seg(p, a, b) for a, b in LINKS])


def _links():
    names = list(DISTRICTS)
    out = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            p, q = Vector(DISTRICTS[a]), Vector(DISTRICTS[b])
            l = (q - p).length
            if l < 30 and not any(_seg(Vector(DISTRICTS[c]), p, q) < RING + 1 for c in names if c not in (a, b)):
                d = (q - p) / l
                out.append((p + d * (RING - 0.6), q - d * (RING - 0.6)))
    return out


LINKS = _links()


@contextlib.contextmanager
def at(s, x, y, z=0.0, k=1.0, turn=0.0):
    """What's made inside is made round the middle of the world, then goes here, k times as big."""
    still, s.bm = s.bm, {}
    lamps, movers, touches = len(s.lamps), len(s.movers), len(s.touches)
    old = set(bpy.data.objects)
    yield
    m = T(x, y, z) @ RZ(turn) @ Matrix.Scale(k, 4)
    mine, s.bm = s.bm, still
    for name, bm in mine.items():
        bm.transform(m)
        me = bpy.data.meshes.new("t")
        bm.to_mesh(me)
        bm.free()
        s.mesh(bpy.data.materials[name]).from_mesh(me)
        bpy.data.meshes.remove(me)
    for i in range(movers, len(s.movers)):
        how, v, where, bms, only = s.movers[i]
        s.movers[i] = (how, v, m @ where, bms, only)
    for i in range(lamps, len(s.lamps)):
        a = s.lamps[i]
        p = m @ Vector(a[:3])
        s.lamps[i] = (*p, *a[3:5], a[5] * k, a[6])
    for i in range(touches, len(s.touches)):
        w, a, b, c, r = s.touches[i]
        s.touches[i] = (w, *(m @ Vector((a, b, c))), r * k)
    for o in set(bpy.data.objects) - old:
        if o.type == "LIGHT":
            o.matrix_world = m @ o.matrix_world
            o.data.energy *= k * k


def lot(s, m, z=0.0, rough=0.0, fn=None, r=8.3, pond=None):
    """A district's own ground: round, up to the road round it, its edge turned down into the pavement. pond: how far a place is from the
    middle of its pond, over how far its bank is: nothing sticks up in there."""
    rings, sides, rows = (30, 120) if fn else (13, 56) if rough else (5, 56), 0, []
    rings, sides = rings
    for i in range(rings + 1):
        d = r * i / rings
        row = []
        for j in range(sides + 1):
            x, y = d * math.cos(TAU * j / sides), d * math.sin(TAU * j / sides)
            h = noise.fractal(Vector((x * 0.4, y * 0.4, 0)), 1.0, 2.0, 5) * rough * min(1.0, max(0.0, d - 1.6) / 2.0) * min(1.0, (r - d) / 1.2) if rough else 0.0
            if pond:
                h *= max(0.0, min(1.0, (pond(x, y) - 0.95) * 4))
            row.append(Vector((x, y, z + max(h, -z + 0.01) + (fn(x, y) * min(1.0, (r - d) / 0.8) if fn else 0.0))))
        rows.append(row)
    grid(s, m, rows + [[Vector((p.x * 1.01, p.y * 1.01, -0.3)) for p in rows[-1]]])


def road(s, pts, w, n, close=False):
    """Tarmac along here, over the river on a bridge, lamps down its sides, and its marks for the traffic."""
    line = [Vector(pts[0])]
    for a, b in zip(pts, pts[1:]):
        a, b = Vector(a), Vector(b)
        k = max(1, int((b - a).length / 0.8))
        line += [a.lerp(b, i / k) for i in range(1, k + 1)]
    deep = [max(0.0, min(1.0, (wet(*p) + 1.3) / 2.6)) for p in line]
    for _ in range(3):
        deep = [(deep[max(0, i - 1)] + deep[i] + deep[min(len(deep) - 1, i + 1)]) / 3 for i in range(len(deep))]
    z = [0.07 + 1.0 * d for d in deep]
    asp, st, pave = S("asphalt", "8c8c98"), S("blocks", "8c8480"), S("concrete", "605e68")
    side = []
    for i, p in enumerate(line):
        d = (line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]).normalized()
        side.append(Vector((-d.y, d.x)))
    P = lambda i, off, up=0.0: Vector((*(line[i] + side[i] * off), z[i] + up))      # noqa: E731
    grid(s, asp, [[P(i, e * w / 2) for e in (-1, 0, 1)] for i in range(len(line))])
    for e in (-1, 1):
        grid(s, pave, [[P(i, e * w / 2, 0.07), P(i, e * (w / 2 + 0.42), 0.07), P(i, e * (w / 2 + 0.44), -0.12)] for i in range(len(line))])
    ye = Glow("ffb050", 0.55)
    for i in range(0, len(line) - 1, 3):
        grid(s, ye, [[P(j, e, 0.02) for e in (-0.035, 0.035)] for j in (i, i + 1)])
    for i in range(len(line)):
        if deep[i] > 0.25:                                                  # the bridge: a wall each side, its arches
            for e in (-1, 1):
                if i + 1 < len(line):
                    grid(s, st, [[P(j, e * (w / 2 + 0.45), 0.42), P(j, e * (w / 2 + 0.45), -0.42)] for j in (i, i + 1)])
                    s.tube(S("brass", "b08c60"), [P(i, e * (w / 2 + 0.45), 0.45), P(i + 1, e * (w / 2 + 0.45), 0.45)], 0.06, 5)
                if i % 3 == 0:
                    s.box(st, *P(i, e * (w / 2 + 0.45))[:2], -2.2, 0.5, 0.5, z[i] + 2.9, math.atan2(side[i].y, side[i].x), 0.04)
                    s.turned(Glow("ffb060", 2.6), *P(i, e * (w / 2 + 0.45), 0.75), [(0, 0), (0.14, 0.08), (0.14, 0.22), (0, 0.32)], 8)
            if i % 6 == 0:
                s.lamp(*P(i, 0, 1.6), "ff8830", 260, 0.3, 0)
        elif i % 7 == 3:
            e = 1 if (i // 7) % 2 else -1
            p = P(i, e * (w / 2 + 0.4))
            s.tube(S("plates", "3c3a48"), [p, p + Vector((0, 0, 1.5)), P(i, e * (w / 2 - 0.1), 1.6)], 0.035, 5)
            s.turned(Glow("ffb860", 3), *P(i, e * (w / 2 - 0.1), 1.45), [(0, 0), (0.10, 0.04), (0.10, 0.12), (0, 0.16)], 7)
            s.lamp(*P(i, e * (w / 2 - 0.3), 1.35), "ff8a30", 330, 0.15, 0)
    for i in sorted({*range(0, len(line), 3), len(line) - 1}):
        s.roads.append((n, *P(i, 0, 0.05)))


def roof(s, q, w, d, tint, busy, h):
    """What's on top of a block: q stands on it. busy: how many things."""
    r, c = s.r, S("concrete", tint)
    slab(s, S("roofing", r.choice(["8c8898", "7c7480", "98908c", "6c7484", "a09088"])), q, w, d, 0.08, (0, 0, 0.03))
    for sx, sy, a, b in ((0, d / 2, w + 0.16, 0.12), (0, -d / 2, w + 0.16, 0.12), (w / 2, 0, 0.12, d + 0.16), (-w / 2, 0, 0.12, d + 0.16)):
        slab(s, c, q, a, b, 0.30, (sx, sy, 0.12))
        slab(s, c, q, a + 0.06, b + 0.06, 0.05, (sx, sy, 0.28))
    steel, dark, taken = S("plates", r.choice(["8c8c98", "70707c", "9c948c"])), S("plates", "404048"), []
    for _ in range(busy * 4):
        if len(taken) >= busy:
            break
        a, b, k = r.uniform(-0.36, 0.36) * w, r.uniform(-0.34, 0.34) * d, r.random()
        if any(math.hypot(a - u, b - v) < 0.72 for u, v in taken):
            continue
        taken.append((a, b))
        p = q @ T(a, b, 0.07)
        if k < 0.26:                                                        # cooling: a box, its fan, a pipe off it
            slab(s, steel, p, 0.55, 0.45, 0.36, (0, 0, 0.20))
            for e in range(4):
                slab(s, dark, p, 0.012, 0.36, 0.05, (-0.29, 0, 0.10 + 0.07 * e))
            s.turned(dark, 0, 0, 0, [(0.17, 0), (0.17, 0.05), (0.14, 0.05), (0.14, 0.0)], 14, p @ T(0, 0, 0.38), False)
            for e in range(3):
                slab(s, steel, p @ T(0, 0, 0.40) @ RZ(TAU * e / 6), 0.28, 0.04, 0.01)
            s.tube(steel, [p @ Vector((0.27, 0, 0.12)), p @ Vector((0.42, 0, 0.12)), p @ Vector((0.42, 0.05, -0.02))], 0.035, 6)
        elif k < 0.36:                                                      # vents
            for e in range(r.randint(2, 4)):
                u, v, t = r.uniform(-0.25, 0.25), r.uniform(-0.2, 0.2), r.uniform(0.16, 0.36)
                s.turned(steel, 0, 0, 0, [(0.05, 0), (0.05, t), (0.10, t), (0.09, t + 0.06), (0, t + 0.09)], 9, p @ T(u, v, 0))
        elif k < 0.46 and h > 3 and min(w, d) > 1.6:                        # a water tank on its legs
            t = r.uniform(0.5, 0.8)
            for e in range(4):
                s.tube(S("plates", "5c4c44"), [p @ Vector((0.26 * (-1) ** e, 0.26 * (-1) ** (e // 2), 0)), p @ Vector((0.22 * (-1) ** e, 0.22 * (-1) ** (e // 2), t))], 0.03, 4)
            s.turned(S("planks", r.choice(["7c5c48", "8c6c50", "6c5048"])), 0, 0, 0, [(0, t), (0.34, t), (0.35, t + 0.6), (0.37, t + 0.6), (0, t + 0.94)], 16, p)
            for e in range(3):
                s.ring(dark, *(p @ Vector((0, 0, t + 0.12 + 0.18 * e))), 0.35, 0.012, None, 18)
            slab(s, dark, p, 0.02, 0.10, t + 0.6, (0.37, 0, (t + 0.6) / 2))
        elif k < 0.54:                                                      # a mast, wires, a red light on it
            t = r.uniform(0.9, 2.2)
            s.tube(steel, [p @ Vector((0, 0, 0)), p @ Vector((0, 0, t))], [0.03, 0.012], 5)
            for e in range(3):
                s.tube(steel, [p @ Vector((-0.16 + 0.03 * e, 0, t * (0.6 + 0.14 * e))), p @ Vector((0.16 - 0.03 * e, 0, t * (0.6 + 0.14 * e)))], 0.010, 4)
                s.tube(dark, [p @ Vector((0, 0, t * 0.8)), p @ Vector((0.4 * math.cos(TAU * e / 3), 0.4 * math.sin(TAU * e / 3), 0))], 0.006, 3)
            if r.random() < 0.5:
                s.turned(Glow("ff3020", 4), 0, 0, 0, [(0, -0.03), (0.035, 0), (0, 0.04)], 7, p @ T(0, 0, t + 0.02))
        elif k < 0.62:                                                      # a dish
            o = p @ T(0, 0, 0.25) @ RZ(r.uniform(0, TAU)) @ RX(0.9)
            s.tube(dark, [p @ Vector((0, 0, 0)), p @ Vector((0, 0, 0.25))], 0.02, 5)
            s.turned(S("plates", "b8b8c0"), 0, 0, 0, [(0, 0), (0.12, 0.02), (0.22, 0.08), (0.23, 0.08), (0.12, 0.0), (0, -0.02)], 16, o, False)
        elif k < 0.72:                                                      # a skylight, somebody up late
            slab(s, dark, p, 0.62, 0.44, 0.10, (0, 0, 0.05))
            for e in range(3):
                slab(s, Glow(r.choice(["ffc880", "ffb060", "a0d0ff"]), r.choice([0.5, 0.9, 1.4])), p, 0.16, 0.36, 0.02, (-0.19 + 0.19 * e, 0, 0.11))
        elif k < 0.80:                                                      # the way up
            slab(s, c, p, 0.72, 0.62, 0.62, (0, 0, 0.31))
            slab(s, steel, p, 0.80, 0.70, 0.05, (0, 0, 0.64))
            slab(s, Glow("ffc880", 0.9), p, 0.24, 0.02, 0.40, (0, -0.32, 0.24))
        elif k < 0.90:                                                      # somebody's garden
            slab(s, S("planks", "8c6c50"), p, 0.8, 0.5, 0.12, (0, 0, 0.06))
            slab(s, S("grass", "7c9858"), p, 0.74, 0.44, 0.04, (0, 0, 0.13))
            for e in range(6):
                o = p @ Vector((r.uniform(-0.3, 0.3), r.uniform(-0.16, 0.16), 0.2))
                s.turned(S("grass", r.choice(["5c8c48", "4c7c50", "88a048"])), *o, [(0, -0.1), (0.08, -0.04), (0.10, 0.03), (0, 0.13)], 6)
        else:                                                               # washing out
            for e in (-0.4, 0.4):
                s.tube(dark, [p @ Vector((e, 0, 0)), p @ Vector((e, 0, 0.5))], 0.015, 4)
            s.tube(dark, [p @ Vector((-0.4, 0, 0.48)), p @ Vector((0, 0, 0.44)), p @ Vector((0.4, 0, 0.48))], 0.006, 3)
            for e in range(5):
                slab(s, S("canvas", r.choice(["b8b0a8", "a84848", "4868a8", "c8a858", "508868"])), p, 0.11, 0.01, r.uniform(0.16, 0.28), (-0.28 + 0.14 * e, 0, 0.33))
    for _ in range(busy // 2):                                              # pipes across it
        a, b = r.uniform(-0.4, 0.4) * d, r.uniform(-0.4, 0.4) * w
        s.tube(steel, [q @ Vector((-w * 0.45, a, 0.11)), q @ Vector((b, a, 0.11)), q @ Vector((b, d * 0.45, 0.11))], 0.022, 5)


AWNINGS = ["a83838", "38689c", "c89038", "4c8858", "8c4898", "b8b0a0"]
SHOPS = ["ffb060", "ffd0a0", "ff70c0", "60c0ff", "a070ff", "70ffc8"]


def flat(s, x, y, w, d, h, tint, turn=0.0, neon=None, small=False):
    """A block: its windows, a street front, what's on its roof."""
    r, c, q0 = s.r, S("concrete", tint), T(x, y, 0) @ RZ(turn)
    wall = paint("City|" + tint)
    s.box(wall, x, y, -0.2, w, d, h + 0.2, turn, 0.0)
    q = q0 @ T(0, 0, h)
    sides = [(q0, w, d), (q0 @ RZ(HALF), d, w), (q0 @ RZ(-HALF), d, w), (q0 @ RZ(math.pi), w, d)]     # (each side's own: x along it, -y out of it)
    if not small or r.random() < 0.5:
        for f in range(1, max(2, int((h - 0.6) / 1.24) + 1)):               # a ledge every other floor
            if 0.62 + 1.24 * f < h - 0.3:
                slab(s, c, q0, w + 0.09, d + 0.09, 0.055, (0, 0, 1.24 * f))
        for sx in (-1, 1):                                                  # and its corners
            for sy in (-1, 1):
                slab(s, c, q0, 0.15, 0.15, h, (sx * (w / 2 - 0.045), sy * (d / 2 - 0.045), h / 2))
    # The street: shops lit under their awnings, doors
    for o, long, deep in sides[:3]:
        n = max(1, int(long / 0.85))
        slab(s, S("concrete", "3c3a42"), o, long + 0.05, 0.05, 0.52, (0, -deep / 2 - 0.01, 0.26))
        for i in range(n):
            a, k = (-0.5 + (i + 0.5) / n) * long, r.random()
            if k < 0.62:
                col = r.choice(SHOPS[:2] * 3 + SHOPS)
                slab(s, Glow(col, r.choice([0.5, 0.9, 1.5])), o, long / n * 0.72, 0.02, 0.30, (a, -deep / 2 - 0.045, 0.24))
                for e in (-1, 0, 1):
                    slab(s, S("plates", "2c2c34"), o, 0.018, 0.02, 0.32, (a + e * long / n * 0.36, -deep / 2 - 0.055, 0.24))
                if r.random() < 0.7:
                    slab(s, S("canvas", r.choice(AWNINGS)), o @ T(a, -deep / 2 - 0.16, 0.50) @ RX(0.42), long / n * 0.86, 0.32, 0.02)
                else:
                    slab(s, Glow(r.choice(SHOPS), 1.8), o, long / n * 0.62, 0.03, 0.09, (a, -deep / 2 - 0.05, 0.50))
            elif k < 0.8:
                slab(s, S("planks", r.choice(["7c3c30", "3c5c50", "4c4c70"])), o, 0.22, 0.03, 0.40, (a, -deep / 2 - 0.045, 0.20))
                slab(s, Glow("ffc070", 2.0), o, 0.05, 0.04, 0.05, (a, -deep / 2 - 0.06, 0.47))
        if h > 2.2 and r.random() < 0.35:                                   # an iron stair up it
            m, a, fl = S("plates", "4c4444"), r.uniform(-0.25, 0.25) * long, int((h - 0.6) / 0.62)
            for f in range(1, fl + 1):
                z = 0.62 * f
                slab(s, m, o, 0.62, 0.22, 0.025, (a, -deep / 2 - 0.12, z))
                for e in (-0.31, 0.31):
                    slab(s, m, o, 0.018, 0.22, 0.16, (a + e, -deep / 2 - 0.12, z + 0.08))
                slab(s, m, o, 0.62, 0.014, 0.018, (a, -deep / 2 - 0.23, z + 0.16))
                if f < fl:
                    slab(s, m, o @ T(a, -deep / 2 - 0.14, z + 0.31) @ RY(-0.95 if f % 2 else 0.95), 0.70, 0.09, 0.02)
    # A second block on top, set back
    busy = r.randint(1, 3) if small else r.randint(3, 7)
    if h > 3.4 and not small and r.random() < 0.45:
        k, up = r.uniform(0.5, 0.72), r.uniform(0.9, 2.6) * (1.6 if h > 9 else 1.0)
        a, b = r.uniform(-0.1, 0.1) * w, r.uniform(-0.1, 0.1) * d
        roof(s, q, w, d, tint, 0, h)
        p = q @ T(a, b, 0)
        slab(s, wall, p, w * k, d * k, up, (0, 0, up / 2))
        for sx in (-1, 1):
            for sy in (-1, 1):
                slab(s, c, p, 0.12, 0.12, up, (sx * w * k / 2, sy * d * k / 2, up / 2))
        q = p @ T(0, 0, up)
        w, d = w * k, d * k
        busy = r.randint(1, 3)
    roof(s, q, w, d, tint, busy, h)
    if neon:
        top = -r.uniform(0.4, 0.9) * h
        for sx in (-1, 1):
            s.tube(Glow(neon, 2.0), [q @ Vector((sx * w / 2 * 1.02, -d / 2 * 1.02, 0.1)), q @ Vector((sx * w / 2 * 1.02, -d / 2 * 1.02, top))], 0.032, 5)
        k = r.random()
        if k < 0.45 and h > 2:                                              # a sign down its front, lit letter by letter
            n, a = min(7, max(3, int(h / 0.7))), r.choice((-1, 1)) * w * 0.32
            slab(s, S("plates", "24242c"), q, 0.30, 0.10, 0.34 * n + 0.1, (a, -d / 2 - 0.12, -0.17 * n - 0.15))
            other = r.choice(SHOPS)
            for e in range(n):
                slab(s, Glow(neon if e % 2 else other, 1.7), q, r.choice([0.20, 0.16, 0.20]), 0.02, 0.05, (a, -d / 2 - 0.18, -0.26 - 0.34 * e))
                slab(s, Glow(neon if e % 2 else other, 1.7), q, 0.05, 0.02, 0.22, (a + r.choice([-0.07, 0, 0.07]), -d / 2 - 0.18, -0.30 - 0.34 * e))
        elif k < 0.8:                                                       # a hoarding on the roof, or a screen on its front
            up = 0.55 if r.random() < 0.6 else -h * 0.4
            ww, hh = w * 0.72, min(1.0, 0.34 * w)
            o = q @ T(0, -d / 2 + (0.18 if up > 0 else -0.09), up + hh / 2 - 0.2)
            slab(s, S("plates", "24242c"), o, ww + 0.1, 0.06, hh + 0.1)
            slab(s, Glow(neon, 0.9), o, ww, 0.02, hh, (0, -0.04, 0))
            for e in range(4):
                slab(s, Glow(r.choice(SHOPS), r.choice([0.6, 1.6])), o, ww * r.uniform(0.15, 0.4), 0.02, hh * r.uniform(0.12, 0.5), (ww * r.uniform(-0.28, 0.28), -0.055, hh * r.uniform(-0.24, 0.24)))
            if up > 0:
                for e in (-0.4, 0.4):
                    s.tube(S("plates", "4c4c54"), [o @ Vector((e * ww, 0.04, -hh / 2)), o @ Vector((e * ww, 0.3, -hh / 2 - 0.3))], 0.025, 4)
        s.lamp(x, y - d / 2 - 1.0, max(1.2, h * 0.6), neon, 160, 0.4, 0)


def car(s, x, y, turn, tint, z=0.0):
    q, m = T(x, y, z) @ RZ(turn), S("plates", tint)
    slab(s, m, q, 0.36, 0.86, 0.13, (0, 0, 0.13))
    slab(s, m, q, 0.32, 0.44, 0.10, (0, -0.03, 0.24))
    slab(s, S("plates", "181820"), q, 0.335, 0.40, 0.065, (0, -0.03, 0.235))
    slab(s, S("plates", "181820"), q, 0.27, 0.47, 0.06, (0, -0.03, 0.235))
    for sx in (-1, 1):
        for sy in (-1, 1):
            slab(s, S("concrete", "18181c"), q, 0.07, 0.17, 0.15, (sx * 0.16, sy * 0.27, 0.075))
        slab(s, Glow("ffe8c0", 1.4), q, 0.07, 0.01, 0.04, (sx * 0.12, 0.435, 0.14))
        slab(s, Glow("ff2818", 1.4), q, 0.07, 0.01, 0.035, (sx * 0.12, -0.435, 0.15))


def boat(s, x, y, turn, k, tint):
    q, m = T(x, y, -0.72) @ RZ(turn) @ Matrix.Scale(k, 4), S("planks", tint)
    rows = []
    for i in range(9):
        t = i / 8
        w = 0.42 * math.sin(math.pi * min(1, 0.18 + t * 0.82)) ** 0.6 if i < 8 else 0.02
        lift = 0.18 * abs(t - 0.4) ** 2 * 3
        rows.append([q @ Vector((sx * w, -1.1 + 2.3 * t, z + lift)) for sx, z in ((-1, 0.34), (-0.8, 0.02), (0, -0.12), (0.8, 0.02), (1, 0.34))])
    grid(s, m, rows)
    grid(s, S("planks", "a08868"), [[rows[i][0].lerp(rows[i][4], t) - Vector((0, 0, 0.06)) for t in (0, 0.5, 1)] for i in range(9)])
    slab(s, S("planks", "b8a890"), q, 0.44, 0.62, 0.42, (0, -0.35, 0.50))
    slab(s, S("plates", "5c6470"), q, 0.54, 0.74, 0.04, (0, -0.35, 0.73))
    for sx in (-1, 1):
        slab(s, Glow("ffc070", 1.6), q, 0.01, 0.36, 0.16, (sx * 0.226, -0.35, 0.54))
    s.tube(m, [q @ Vector((0, 0.35, 0.3)), q @ Vector((0, 0.35, 1.3))], 0.025, 5)
    s.turned(Glow("ffd890", 3), *(q @ Vector((0, 0.35, 1.32))), [(0, -0.05), (0.05, 0), (0, 0.06)], 7)


# ── The districts, each round (0, 0), 8 across from its middle ───────────────

def crane(s, x, y, h, l, turn, tint, hook="claw", v=0.5):
    m = S("plates", tint)
    for a in (-1, 1):
        for b in (-1, 1):
            s.tube(m, [(x + a * 0.75, y + b * 0.75, 0), (x + a * 0.45, y + b * 0.45, h)], 0.09, 5)
    for i in range(int(h / 0.9)):
        k = 0.75 - 0.3 * i * 0.9 / h
        for a, b, c, d in ((-1, -1, 1, -1), (1, -1, 1, 1), (1, 1, -1, 1), (-1, 1, -1, -1)):
            s.tube(m, [(x + a * k, y + b * k, i * 0.9), (x + c * (k - 0.04), y + d * (k - 0.04), i * 0.9 + 0.9)], 0.035, 4)
    q = T(x, y, h) @ RZ(turn)
    slab(s, m, q, 1.5, 1.1, 0.9, (-0.2, 0, 0.45))
    slab(s, Glow("ffc070", 1.1), q, 0.03, 0.7, 0.4, (0.56, 0, 0.6))
    slab(s, S("concrete", "7c7470"), q, 0.9, 0.9, 0.7, (-1.5, 0, 0.4))
    tip = Vector((l, 0, l * 0.45))
    for e, up in ((-0.3, 0), (0.3, 0), (0, 0.5)):
        s.tube(m, [q @ Vector((0.4, e, 0.6 + up)), q @ tip], 0.06, 5)
    for i in range(9):
        t = i / 9
        o = Vector((0.4, 0, 0.6)).lerp(tip, t)
        k = 1 - t
        s.tube(m, [q @ (o + Vector((0, -0.3 * k, 0))), q @ (o + Vector((0, 0.3 * k, 0))), q @ (o + Vector((0.2, 0, 0.5 * k)))], 0.03, 4)
    s.tube(S("plates", "302c30"), [q @ Vector((-1.5, 0, 0.9)), q @ Vector((0, 0, 2.0)), q @ tip], 0.025, 4)
    p = q @ tip
    with s.moving("swing", v, *p):
        d = h * 0.45
        s.tube(S("plates", "302c30"), [(0, 0, 0), (0, 0, -d)], 0.025, 4)
        if hook == "claw":
            for i in range(5):
                a = TAU * i / 5
                s.tube(m, [(0, 0, -d), (0.45 * math.cos(a), 0.45 * math.sin(a), -d - 0.35), (0.12 * math.cos(a), 0.12 * math.sin(a), -d - 0.95)], [0.09, 0.09, 0.02], 5)
        elif hook == "box":
            s.box(S("corrugated", "3c6a8a"), 0, 0, -d - 1.0, 2.2, 0.9, 0.9, 0.3, 0)
        else:
            s.box(m, 0, 0, -d - 0.8, 1.0, 0.7, 0.8, 0, 0.04)


def junkyard(s):
    lot(s, S("soil", "b09880"), 0.05, 0.3)
    for i in range(110):                                                    # the heap
        a, d = s.r.uniform(0, TAU), 3.2 * math.sqrt(s.r.random())
        z = 2.6 * (1 - d / 3.4)
        s.box(S("plates", s.r.choice(["a05c38", "7c7470", "6a7a80", "8a4a34", "50606a"])), 2.6 + d * math.cos(a), 1.0 + d * math.sin(a), z - 0.3, s.r.uniform(0.3, 1.1), s.r.uniform(0.3, 0.8), s.r.uniform(0.2, 0.7), a, 0.02, tilt=s.r.uniform(-0.6, 0.6), lean=s.r.uniform(-0.6, 0.6))
    s.rock(S("plates", "6c5044"), 2.6, 1.0, -0.6, 6.4, 6.2, 3.2, 3, 0.35, 4)
    for i in range(9):
        wreck(s, -5.8 + 1.7 * (i % 5), -5.2 + 1.5 * (i // 5), 0.75 * (i % 3 == 2), 0.2 * i, s.r.choice(["8a4030", "50606a", "8a7a40", "a0a0a8"]), 0.42, i)
    crane(s, -3.0, 2.0, 2.8, 4.6, 0.1, "d08a30", "claw", 0.7)
    for x, y in ((-5.6, -1.5), (-6.0, 4.6)):
        s.box(S("corrugated", "8c8c94"), x, y, 0, 2.2, 1.6, 1.3, 0.2, 0.02)
        slab(s, Glow("ffb860", 1.2), T(x, y - 0.83, 0.75) @ RZ(0.2), 0.6, 0.03, 0.5)
    for a in range(30):
        t = TAU * a / 30
        s.box(S("corrugated", "6c5c58"), 7.4 * math.cos(t), 7.4 * math.sin(t), 0, 0.08, 1.5, 0.95, t, 0)
    s.lamp(-1, -2.5, 4.5, "ffa050", 900, 0.4, 2.0, 14)
    s.lamp(4, -3, 3, "ff8040", 400, 0.4, 0)
    s.touch("clang", 2.6, 1.0, 2.0, 3.0)


def rooftop(s):
    for x, y, w, d, h in ((-1.8, 0.4, 9, 7, 3.2), (4.2, 1.8, 5, 6, 4.6), (2.0, -4.0, 8, 3.4, 2.4)):
        s.box(S("brick", "8c7484"), x, y, -0.1, w, d, h, 0, 0.02)
        s.box(paint("City|6a5a78"), x, y - 0.02, 0, w + 0.03, d + 0.03, h - 0.5, 0, 0)
        s.box(S("roofing", "9c98b0"), x, y, h - 0.1, w, d, 0.12, 0, 0)
        for sx, sy, a, b in ((0, d / 2, w + 0.2, 0.2), (0, -d / 2, w + 0.2, 0.2), (w / 2, 0, 0.2, d), (-w / 2, 0, 0.2, d)):
            s.box(S("concrete", "8c84a0"), x + sx, y + sy, h - 0.1, a, b, 0.45, 0, 0.02)
    st = S("plates", "a8a0b8")
    with at(s, -2.6, 1.0, 3.2):                                             # the water tower
        for a in range(4):
            t = TAU * a / 4 + 0.78
            s.tube(S("plates", "6c5044"), [(1.3 * math.cos(t), 1.3 * math.sin(t), 0), (1.0 * math.cos(t), 1.0 * math.sin(t), 2.4)], 0.09, 5)
            s.tube(S("plates", "6c5044"), [(1.25 * math.cos(t), 1.25 * math.sin(t), 0.3), (1.05 * math.cos(t + HALF), 1.05 * math.sin(t + HALF), 2.0)], 0.04, 4)
        s.turned(S("planks", "a0684c"), 0, 0, 0, [(0, 2.4), (1.25, 2.4), (1.3, 4.6), (0, 4.6)], 24)
        s.turned(S("corrugated", "8c6054"), 0, 0, 0, [(1.45, 4.55), (0.1, 5.8), (0, 5.8)], 24)
        for z in (2.7, 3.4, 4.1):
            s.ring(S("plates", "503c38"), 0, 0, z, 1.3, 0.04, RX(HALF), 28)
    for x, y, z, k, v in ((3.6, 3.2, 4.6, 1.5, 0.25), (5.2, 0.4, 4.6, 1.0, -0.3)):
        s.tube(st, [(x, y, z), (x, y, z + 0.9)], 0.1, 8)
        with s.moving("spin", v, x, y, z + 0.9):
            s.turned(st, 0, 0, 0, [(0, 0), (0.5 * k, 0.08), (0.9 * k, 0.28), (1.1 * k, 0.5)], 26, RY(0.9))
            s.tube(st, [(0, 0, 0), (0.95 * k, 0, 0.75 * k)], 0.03, 5)
            s.box(Glow("ff3050", 4), 0.95 * k, 0, 0.72 * k, 0.12, 0.12, 0.12, bevel=0)
    for x, y in ((0.4, 2.4), (-4.8, -1.6), (0.6, -0.8), (4.6, -4.2), (-0.6, -4.2)):
        z = 3.2 if y > -3 else 2.4
        s.box(st, x, y, z, 1.0, 0.8, 0.6, 0, 0.03)
        with s.moving("spin", 6.0, x, y, z + 0.63):
            for k in range(4):
                slab(s, S("plates", "404048"), RZ(TAU * k / 4), 0.36, 0.08, 0.015, (0.2, 0, 0))
    s.sign("ff40c0", 2.0, -5.75, 1.3, 3.4, 0.9, 0, words=["ROOFTOP"])
    s.neon("40c0ff", [(-6.2, -3.2, 3.3), (2.6, -3.2, 3.3)], 0.05, holder=False)
    s.lamp(1, -7.0, 2.0, "ff40c0", 420, 0.4, 1.6, 9)
    s.lamp(-2, -2.5, 5.0, "60a0ff", 500, 0.4, 1.6, 10)
    s.lamp(3.6, 1.0, 7.0, "c060ff", 400, 0.4, 0)
    s.touch("birds", -2.6, 1.0, 7.0, 2.5)


def pit(s):
    lot(s, S("concrete", "8c8494"), 0.04, 0.0)
    for k in range(4):                                                      # stands, all round but the gate
        r = 4.6 + 0.8 * k
        for i in range(40):
            a = HALF + TAU * (i - 19.5) / 47
            s.box(S("planks", "8c6c54"), r * math.cos(a), r * math.sin(a), 0, 0.82, 0.68, 0.55 + 0.6 * k, a, 0)
            if s.r.random() < 0.85:
                p = (r * math.cos(a), r * math.sin(a), 0.55 + 0.6 * k)
                s.turned(S("canvas", s.r.choice(["5c3c3c", "3c4058", "6c5c48", "8a2c2c", "484058"])), *p, [(0.16, 0), (0.18, 0.35), (0.07, 0.48), (0.10, 0.60), (0, 0.72)], 7)
    s.turned(S("sand", "9c8260"), 0, 0, 0.0, [(0, 0.5), (3.1, 0.5), (3.2, 0.0)], 40)
    for i in range(16):
        a = TAU * i / 16
        s.tube(S("plates", "9c948c"), [(3.1 * math.cos(a), 3.1 * math.sin(a), 0.4), (3.1 * math.cos(a), 3.1 * math.sin(a), 1.5)], 0.05, 6)
    for z in (0.8, 1.15, 1.5):
        s.ring(S("canvas", "b03028" if z > 1.4 else "c8b8a0"), 0, 0, z, 3.1, 0.035, RX(HALF), 48)
    for i in range(18):                                                     # the cage behind, banners, the big lights
        a = HALF + TAU * (i - 8.5) / 24
        s.tube(S("plates", "5c5058"), [(7.8 * math.cos(a), 7.8 * math.sin(a), 0), (7.8 * math.cos(a), 7.8 * math.sin(a), 5.0)], 0.07, 5)
        if i % 3 == 1:
            slab(s, S("canvas", "b02c34"), T(7.6 * math.cos(a), 7.6 * math.sin(a), 3.6) @ RZ(a + HALF), 1.3, 0.05, 1.7)
    for z in (2.6, 3.8, 5.0):
        s.tube(S("plates", "5c5058"), [(7.8 * math.cos(HALF + TAU * (i - 8.5) / 24), 7.8 * math.sin(HALF + TAU * (i - 8.5) / 24), z) for i in range(18)], 0.045, 5)
    for x in (-4.6, 4.6):
        s.tube(S("plates", "5c5058"), [(x, 6.2, 0), (x, 6.0, 6.2)], 0.1, 6)
        for k in range(3):
            slab(s, Glow("ffe0a0", 3), T(x - 0.6 + 0.6 * k, 5.8, 6.2) @ RX(-0.7), 0.46, 0.08, 0.4)
        s.lamp(x * 0.9, 5.0, 6.0, "ffc070", 700, 0.3, 0)
    s.lamp(0, 0, 5.5, "ffb868", 620, 0.4, 3.0, 12)
    s.lamp(0, -7, 2.4, "ff5040", 260, 0.4, 0)
    s.touch("cheer", 0, 2.0, 1.5, 4.0)
    s.touch("dust", 0, 0, 0.5, 2.5)


def observatory(s):
    s.rock(S("rock", "6c6484"), 0, 0, -3.6, 17, 16, 9.5, 12, 0.18, 6, 0, strata=0.10)
    z = 3.2
    s.turned(S("marble", "9890b8"), 0, 0.4, z, [(0, 0.5), (5.2, 0.5), (5.3, 0.2), (5.6, 0.1), (5.7, -2.5)], 48)
    s.turned(S("marble", "c0b8d0"), 0, 0.4, z + 0.5, [(3.7, 0), (3.6, 2.3), (4.0, 2.4), (4.0, 2.75), (3.5, 2.8)], 40)
    for i in range(14):
        a = TAU * i / 14
        s.turned(S("marble", "c8c0d8"), 3.95 * math.cos(a), 0.4 + 3.95 * math.sin(a), z + 0.5, [(0.24, 0), (0.18, 0.15), (0.16, 2.1), (0.26, 2.35)], 10)
        slab(s, Glow("ffc070", 1.6), T(3.70 * math.cos(a + 0.22), 0.4 + 3.70 * math.sin(a + 0.22), z + 1.6) @ RZ(a + 0.22), 0.06, 0.55, 1.1)
    dome = [(3.45 * math.cos(t), 3.45 * math.sin(t)) for t in [HALF * i / 12 for i in range(13)]]
    s.turned(S("plates", "9890c0"), 0, 0.4, z + 3.25, dome, 40)
    for i in range(12):
        a = TAU * i / 12
        s.tube(S("brass", "c8a870"), [(r * 1.01 * math.cos(a), 0.4 + r * 1.01 * math.sin(a), z + 3.25 + h * 1.01) for r, h in dome], 0.05, 4)
    slab(s, Glow("ffc878", 1.3), T(1.3, -1.6, z + 5.1) @ RZ(-0.85) @ RY(-0.75), 3.0, 1.1, 0.1)
    s.tube(S("brass", "d8b878"), [(0.5, -0.6, z + 4.8), (3.0, -3.2, z + 7.4)], [0.55, 0.75], 18)
    s.tube(S("brass", "f0d090"), [(2.85, -3.05, z + 7.25), (3.1, -3.3, z + 7.5)], 0.86, 18)
    for i in range(16):                                                     # the stair up
        s.box(S("marble", "a8a0c0"), -0.6 + 0.12 * i, -7.4 + 0.24 * i, -0.3, 1.6, 0.34, 0.3 + 0.24 * i, 0.3, 0)
    for i in range(34):
        a, d = s.r.uniform(0, TAU), s.r.uniform(6.0, 8.2)
        if -2.4 < a - TAU * 0.75 < 0.4:
            continue
        pine(s, d * math.cos(a), d * math.sin(a), 0.1 + max(0, (8.6 - d) * 0.8), s.r.uniform(1.3, 2.2))
    s.lamp(0, -5.0, z + 2.0, "ffb868", 700, 0.4, 2.0, 12)
    s.lamp(3.5, -4.0, z + 6.0, "a090ff", 700, 0.5, 1.5, 12)
    s.lamp(-6, -3, 4, "8070ff", 500, 0.5, 0)
    s.touch("stars", 0, 0, 7.5, 3.6)


def pine(s, x, y, z, h, snow=False):
    s.tube(S("planks", "4c3c3c"), [(x, y, z - 0.2), (x, y, z + h * 0.4)], 0.07, 5)
    for i in range(4):
        r, u = h * (0.30 - 0.062 * i), z + h * (0.16 + 0.21 * i)
        s.turned(S("grass", "4c6c60"), x, y, u, [(0, h * 0.32), (r * 0.55, h * 0.10), (r, 0), (r * 0.5, h * 0.03)], 9, RZ(i * 0.7 + x), False)
        if snow:
            s.turned(S("snow", "7c90b8"), x, y, u + 0.025, [(0, h * 0.325), (r * 0.52, h * 0.115), (r * 0.86, h * 0.035)], 9, RZ(i * 0.7 + x), False)


def pool(s, m, pts, z):
    """Water up to its own bank."""
    b = bmesh.new()
    b.faces.new([b.verts.new((x, y, z)) for x, y in pts])
    s.pour(b, m)


def casino(s):
    go, re, cr = S("brass", "f0c870"), S("plaster", "a82430"), S("plaster", "e0c8a0")
    lot(s, S("tiles", "b89878"), 0.05, 0)
    for x, w, h in ((-2.6, 2.6, 11.0), (0, 3.4, 13.5), (2.6, 2.6, 11.0)):   # the tower, fanned at the top
        s.box(paint("City|b08860"), x, 3.6, 0, w, 3.4, h, 0, 0)
        s.box(cr, x, 3.6, h, w + 0.2, 3.6, 0.3, 0, 0.03)
        for e in range(5):
            s.neon("ffb840", [(x - w / 2 + w * e / 4, 1.86, 1.5), (x - w / 2 + w * e / 4, 1.86, h)], 0.05, holder=False)
    for i in range(9):
        a = math.pi * (0.08 + 0.84 * i / 8)
        s.neon("ffc850", [(0, 1.8, 13.4), (2.9 * math.cos(a), 1.8, 13.4 + 2.9 * math.sin(a))], 0.06, holder=False)
    s.neon("ff5040", [(3.1 * math.cos(math.pi * i / 16), 1.8, 13.4 + 3.1 * math.sin(math.pi * i / 16)) for i in range(17)], 0.09, holder=False)
    s.box(cr, 0, -1.4, 0, 11, 5.2, 2.2, 0, 0.05)
    s.box(re, 0, -1.6, 2.2, 11.8, 5.8, 0.5, 0, 0.05)
    s.turned(re, 0, -1.6, 2.7, [(2.8, 0), (2.5, 0.95), (1.6, 1.75), (0.3, 2.15), (0, 2.2)], 36)
    for i in range(12):
        a = TAU * i / 12
        s.neon("ffc050", [((2.85 - 2.66 * (k / 6) ** 1.6) * math.cos(a), -1.6 + (2.85 - 2.66 * (k / 6) ** 1.6) * math.sin(a), 2.75 + 2.15 * math.sin(HALF * k / 6)) for k in range(7)], 0.05, holder=False)
    s.box(S("plates", "240810"), 0, -4.72, 2.72, 7.6, 0.2, 1.4, 0, 0.03)
    text(s, Glow("fff0c0", 3.2), "HIGH ROLLERS", T(0, -4.86, 3.42), 1.0, 0.03, 6.8)
    for i in range(34):
        s.turned(Glow("ffe8a0", 3), -5.6 + 11.2 * i / 33, -4.55, 2.3, [(0, 0), (0.08, 0.05), (0, 0.13)], 6)
    for i in range(8):
        x = -5.0 + 10 * i / 7
        s.turned(go, x, -4.3, 0, [(0.26, 0), (0.18, 0.2), (0.16, 1.9), (0.26, 2.15)], 12)
        if i < 7:
            slab(s, Glow("ffc070", 1.7), T(x + 0.7, -4.02, 1.0), 0.95, 0.04, 1.6)
    with s.moving("roll", 0.8, 6.0, -4.6, 4.2):                             # the wheel out in front
        s.ring(go, 0, 0, 0, 1.5, 0.10, None, 36)
        for i in range(16):
            slab(s, S("plaster", "c02030" if i % 2 else "201820"), RY(TAU * i / 16), 0.5, 0.10, 1.35, (0, 0, 0.75))
        s.turned(Glow("ffd880", 2), 0, 0, 0, [(0, -0.2), (0.3, -0.16), (0.3, 0.16), (0, 0.2)], 16, RX(HALF))
    s.tube(go, [(6.0, -4.4, 0), (6.0, -4.4, 4.2)], 0.14, 8)
    s.lamp(0, -7.2, 2.6, "ffb050", 1500, 0.5, 2.8, 13)
    s.lamp(0, -0.8, 9.0, "ff9040", 1600, 0.6, 2.0, 14)
    s.lamp(-6.5, 0, 3, "ff5040", 500, 0.4, 0)
    s.lamp(6.5, 0, 3, "ff5040", 500, 0.4, 0)
    s.touch("coins", 0, -2.0, 3.5, 4.0)


def crypt(s):
    m, d = S("blocks", "8c7ca0"), S("blocks", "6c6084")
    lot(s, S("soil", "6c6480"), 0.05, 0.5)
    for i in range(6):
        s.box(m, 0, 1.4, 0.26 * i, 9.0 - 0.5 * i, 7.4 - 0.5 * i, 0.27, 0, 0.02)
    s.box(m, 0, 1.8, 1.5, 5.6, 4.4, 3.4, 0, 0.04)
    b = bmesh.new()
    for sy in (-0.9, 4.4):
        b.verts.new((-3.4, sy, 4.9)), b.verts.new((3.4, sy, 4.9)), b.verts.new((0, sy, 6.7))
    v = list(b.verts)
    for f in ((0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)):
        b.faces.new([v[i] for i in f])
    s.pour(b, d)
    for i in range(6):
        x = -2.6 + 5.2 * i / 5
        if abs(x) > 0.7:
            s.column(m, x, -0.9, 0.27, 3.4, 1.5)
    s.box(Glow("a040ff", 1.2), 0, -0.42, 1.55, 1.5, 0.04, 2.3, bevel=0)
    s.ring(Glow("c070ff", 2.2), 0, -1.0, 5.6, 0.42, 0.06, None, 20)
    for i in range(9):
        s.box(m, 0, -2.7 - 0.34 * i, 0, 3.2, 0.36, 1.5 - 0.16 * i, 0, 0.01)
    for x in (-1.9, 1.9):
        for y in (-2.6, -5.2):
            s.box(d, x, y, 0, 0.6, 0.6, 1.6 if y > -3 else 1.0, 0, 0.03)
            s.turned(Glow("ffb050", 2.8), x, y, 1.6 if y > -3 else 1.0, [(0.2, 0), (0.17, 0.2), (0, 0.62)], 9)
    for x, y, k in ((-5.6, -1.0, 1.0), (5.6, -0.6, 1.1), (-5.2, 4.4, 0.9), (5.6, 4.6, 0.8), (-4.6, -5.0, 0.7), (5.2, -4.8, 0.8)):
        s.box(m, x, y, 0, 1.7 * k, 1.7 * k, 1.7 * k, 0.1, 0.03)
        s.turned(d, x, y, 1.7 * k, [(1.35 * k, 0), (0, 1.1 * k)], 4, RZ(0.88), False)
        s.box(Glow("9040ff", 0.9), x, y - 0.87 * k, 0, 0.5 * k, 0.03, 0.9 * k, 0.1, 0)
    for i in range(24):
        a, r = s.r.uniform(0, TAU), s.r.uniform(6.0, 7.8)
        x, y = r * math.cos(a), r * math.sin(a)
        if y > -4:
            s.turned(S("grass", "4c5470"), x, y, 0, [(0, 2.8), (0.28, 1.7), (0.42, 0.7), (0.30, 0.15), (0.06, 0)], 9)
    s.lamp(0, -2.4, 3.4, "a040ff", 1100, 0.4, 2.6, 12)
    s.lamp(0, -5.6, 1.8, "ff9040", 260, 0.3, 0)
    s.lamp(-5.6, -3.0, 2.4, "9040ff", 420, 0.4, 0)
    s.lamp(5.6, -3.0, 2.4, "9040ff", 420, 0.4, 0)
    s.touch("ghost", 0, 0, 3.0, 3.6)


def base(s):
    c, od, y_ = S("concrete", "98987c"), S("plates", "7c8458"), S("plaster", "d0a020")
    s.ground(S("concrete", "8c8c78"), -7.6, -6.6, 7.6, 6.6, 0.05, 0)
    for x0, y0, x1, y1 in ((-7.4, -6.2, -1.6, -6.2), (1.6, -6.2, 7.4, -6.2), (7.4, -6.2, 7.4, 6.2), (7.4, 6.2, -7.4, 6.2), (-7.4, 6.2, -7.4, -6.2)):
        s.wall(c, x0, y0, x1, y1, 1.5, 0.35)
        n = int(math.hypot(x1 - x0, y1 - y0) / 0.7)
        for i in range(n):
            t = (i + 0.5) / n
            s.box(c, x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, 1.5, 0.4, 0.4, 0.25, 0, 0)
    for x in (-7.4, 7.4):
        for y in (-6.2, 6.2):
            s.box(c, x, y, 0, 1.4, 1.4, 2.4, 0, 0.04)
            s.box(Glow("c0ff40", 1.5), x, y - 0.72, 1.5, 0.7, 0.03, 0.3, bevel=0)
    x, y = 2.2, 1.4                                                         # the watchtower, its light going round
    for a in (-1, 1):
        for b in (-1, 1):
            s.tube(S("planks", "7c6850"), [(x + a * 1.1, y + b * 1.1, 0), (x + a * 0.8, y + b * 0.8, 5.0)], 0.11, 5)
        for k in range(3):
            s.tube(S("planks", "7c6850"), [(x - a * (1.08 - 0.1 * k), y + a * (1.08 - 0.1 * k), 1.6 * k), (x + a * (1.0 - 0.1 * k), y + a * (1.0 - 0.1 * k), 1.6 * k + 1.6)], 0.05, 4)
    s.box(S("planks", "8c7858"), x, y, 5.0, 2.4, 2.4, 0.2, 0, 0.02)
    s.rail(S("planks", "7c6850"), [(x - 1.15, y - 1.15, 5.2), (x + 1.15, y - 1.15, 5.2), (x + 1.15, y + 1.15, 5.2), (x - 1.15, y + 1.15, 5.2), (x - 1.15, y - 1.15, 5.2)], 0.7, 0.6, 0.03, 2, 0.04)
    for a in (-1, 1):
        for b in (-1, 1):
            s.tube(S("planks", "7c6850"), [(x + a, y + b, 5.2), (x + a, y + b, 6.9)], 0.05, 5)
    s.turned(S("corrugated", "707858"), x, y, 6.9, [(1.9, 0), (0, 1.0)], 4, RZ(0.785), False)
    with s.moving("spin", 0.6, x, y, 6.0):
        s.turned(od, 0, 0, 0, [(0, -0.3), (0.32, -0.25), (0.36, 0.3)], 14, T(0.2, 0, 0) @ RY(HALF))
        s.turned(Glow("fff0b0", 3.4), 0, 0, 0, [(0, 0), (0.33, 0)], 14, T(0.5, 0, 0) @ RY(HALF))
    for a, b, w, d, h, t in ((-4.4, 3.4, 3.8, 2.6, 1.5, 0), (-4.6, -0.4, 3.0, 2.0, 1.2, 0), (5.4, -2.6, 2.2, 3.0, 1.4, 0)):
        s.box(c, a, b, 0, w, d, h, t, 0.03)
        for k in range(int(w / 0.8)):
            slab(s, Glow("ffd880", 1.3), T(a - w / 2 + 0.6 + 0.8 * k, b - d / 2 - 0.01, h * 0.6), 0.4, 0.03, 0.4)
        s.box(od, a, b, h, w + 0.15, d + 0.15, 0.12, t, 0.01)
    for i in range(4):
        s.box(od, -1.5 + 1.0 * i, -4.6, 0.2, 0.75, 1.7, 0.55, 0.1, 0.04)
        s.box(S("canvas", "6c7850"), -1.5 + 1.0 * i, -4.3, 0.7, 0.75, 1.1, 0.6, 0.1, 0.08)
    slab(s, S("canvas", "8c9840"), T(5.0, -6.45, 0.95), 2.6, 0.05, 1.5)
    bm = bmesh.new()
    bm.faces.new([bm.verts.new((5.0 + px, -6.50, 0.95 + pz)) for px, pz in star(5, 0.55, 0.22)])
    s.pour(bm, S("plaster", "20241c"))
    bm = bmesh.new()
    bm.faces.new([bm.verts.new((px - 1.2, py + 0.6, 0.08)) for px, py in star(5, 1.9, 0.75)])
    s.pour(bm, S("plaster", "c0c4a0"))
    s.lamp(x, y - 3.5, 5.5, "ffe8a0", 1500, 0.3, 2.4, 12)
    s.lamp(-3.5, -3, 3.2, "d0ff60", 500, 0.4, 0)
    s.lamp(0, -8.0, 2.4, "ffd080", 400, 0.4, 0)
    s.touch("cannon", 0, -4.6, 0.8, 1.6)
    s.touch("lamp", x, y, 5.5, 1.6)


def graveyard(s):
    lot(s, S("grass", "6c7484"), 0.08, 0.6)
    st = S("blocks", "9ca0b8")
    for i in range(62):
        x, y = -6.4 + 1.5 * (i % 9) + s.r.uniform(-0.3, 0.3), -6.2 + 1.85 * (i // 9) + s.r.uniform(-0.3, 0.3)
        if math.hypot(x, y) > 7.4 or math.hypot(x - 0.8, y - 0.6) < 1.9:
            continue
        q = T(x, y, 0) @ RZ(s.r.uniform(-0.25, 0.25)) @ RY(s.r.uniform(-0.15, 0.15))
        if i % 3 == 0:
            slab(s, st, q, 0.18, 0.16, 1.3, (0, 0, 0.65))
            slab(s, st, q, 0.72, 0.16, 0.18, (0, 0, 0.95))
        else:
            slab(s, st, q, 0.62, 0.18, 0.75, (0, 0, 0.38))
            s.turned(st, 0, 0, 0, [(0, -0.09), (0.31, -0.09), (0.31, 0.09), (0, 0.09)], 16, q @ T(0, 0, 0.75) @ RX(HALF), False)
    s.box(st, 0.8, 0.6, 0, 1.8, 1.8, 0.6, 0, 0.05)
    s.box(st, 0.8, 0.6, 0.6, 1.2, 1.2, 1.3, 0, 0.05)
    with at(s, 0.8, 0.6, 1.9, 1.7):
        angel(s, 0, 0, 0)
    for x, y, h, k in ((-5.6, 3.6, 4.0, 3), (5.8, 3.0, 4.4, 8), (6.0, -4.0, 3.4, 13), (-6.4, -3.4, 3.2, 17)):
        s.tree(S("planks", "4c4050"), x, y, h, k)
    for i in range(44):
        a = TAU * i / 44
        x, y = 7.7 * math.cos(a), 7.7 * math.sin(a)
        if abs(a - TAU * 0.75) > 0.12:
            s.tube(S("plates", "3c3a4c"), [(x, y, 0), (x, y, 1.15), (x, y, 1.35)], [0.035, 0.035, 0.004], 5)
    for z in (0.3, 1.0):
        s.ring(S("plates", "3c3a4c"), 0, 0, z, 7.7, 0.03, RX(HALF), 60)
    for x, y in ((-1.2, -7.4), (1.2, -7.4), (-3.4, 0.4), (4.2, -1.4)):
        s.box(st, x, y, 0, 0.5, 0.5, 1.4, 0, 0.03)
        s.turned(Glow("ffb050", 2.8), x, y, 1.4, [(0.12, 0), (0.18, 0.15), (0, 0.4)], 9)
        s.lamp(x, y - 0.6, 1.8, "ffa050", 170, 0.2, 0)
    s.lamp(0.8, -2.4, 4.4, "a070ff", 1300, 0.6, 2.0, 12)
    s.lamp(-5, 4, 3, "8060ff", 500, 0.5, 0)
    s.touch("ghost", 0.8, 0.6, 2.6, 3.0)


def alley(s):
    lot(s, S("asphalt", "a8a4b8"), 0.06, 0)
    for x, y, w, d, h, t, neon in ((-3.6, 1.6, 4.4, 5.0, 6.6, "8c5a68", "ff40c0"), (3.4, 2.6, 4.2, 4.0, 5.2, "6a5a7c", "30d0ff"), (-5.6, -4.0, 2.6, 3.0, 3.4, "7c5a5c", None), (5.2, -3.0, 3.0, 3.4, 4.0, "5c5a74", "ff40c0")):
        flat(s, x, y, w, d, h, t, 0, neon)
    from set_places import escape
    escape(s, -3.4, -0.98, 2, 0, "5a4c50")
    for x, y, z, w, h, c, word in ((-5.2, -0.98, 3.8, 1.2, 1.9, "ff40c8", ["GYM"]), (3.4, 0.55, 3.2, 2.4, 0.8, "30d0ff", ["NOODLES"]), (5.2, -4.76, 2.2, 2.0, 0.8, "ff50a0", ["BAR 24H"])):
        s.sign(c, x, y, z, w, h, 0, words=word)
        s.lamp(x, y - 1.4, z, c, 420, 0.4, 1.8, 8)
    for x, y in ((-0.6, -0.4), (0.8, 1.4), (1.2, -4.6), (-2.4, -4.6)):
        s.box(S("plates", "4c7058"), x, y, 0.05, 1.0, 0.6, 0.65, 0.1, 0.03)
    with at(s, 0.2, -3.0, 0.06, 1.25, 0.5):
        bike(s, 0, 0, 0, "a82030")
    s.neon("ff40c0", [(-1.2, 4.6, 0.8), (-1.2, 4.6, 4.8)], 0.06, holder=False)
    s.lamp(0, 3.4, 2.4, "c040ff", 600, 0.5, 1.6, 9)
    s.lamp(0, -6.0, 2.4, "ff9050", 300, 0.4, 0)
    s.touch("sign", 0, 0, 2.6, 4.0)


def docks(s):
    s.box(S("concrete", "7c7484"), 0.4, 3.0, -2.0, 15.0, 7.0, 2.35, 0, 0.05)
    s.box(S("planks", "8c7058"), 0.4, -1.0, -0.3, 15.0, 1.4, 0.5, 0, 0.02)
    for i in range(14):
        s.tube(S("planks", "5c4840"), [(-6.6 + 1.1 * i, -1.7, -2), (-6.6 + 1.1 * i, -1.7, 0.7)], 0.13, 7)
    cols = ["a83c30", "3c6a8a", "c08a30", "4c7a58", "8a4060", "b0b0b8"]
    for i in range(12):
        for k in range(s.r.randint(1, 3)):
            s.container(1.2 + 2.0 * (i % 4) * 0.98, 2.1 + 1.25 * (i // 4), 0.35 + 1.0 * k, 0, s.r.choice(cols), 1.8) if False else s.box(S("corrugated", s.r.choice(cols)), 1.2 + 1.98 * (i % 4), 1.9 + 1.25 * (i // 4), 0.35 + 0.98 * k, 1.85, 0.95, 0.95, 0, 0)
    crane(s, -4.6, 0.6, 4.6, 5.4, -1.1, "d09030", "box", 0.4)
    crane(s, -0.6, 1.2, 3.6, 4.6, -1.5, "d09030", "hook", 0.55)
    with s.moving("float", 0.5, -0.8, -4.0, -0.75):                         # the ship
        hull, rows = S("plates", "4c4a68"), []
        for i in range(17):
            t = i / 16
            w = 1.05 * min(1, math.sin(math.pi * (0.10 + 0.86 * t)) * 1.7) ** 0.7
            rows.append([Vector(((t - 0.5) * 11.0, w * e, z + 0.35 * (2 * t - 1) ** 2 * (z > 0.8))) for e, z in ((-1, 1.35), (-0.95, 0.7), (-0.7, 0), (0.7, 0), (0.95, 0.7), (1, 1.35))])
        grid(s, hull, rows)
        grid(s, S("planks", "8c6c58"), [[r[0] - Vector((0, 0, 0.12)), r[5] - Vector((0, 0, 0.12))] for r in rows])
        s.tube(S("plates", "b03838"), [r[0] for r in rows], 0.06, 5)
        s.tube(S("plates", "b03838"), [r[5] for r in rows], 0.06, 5)
        s.box(S("plates", "d0ccc8"), -3.6, 0, 1.2, 1.9, 1.5, 1.5, 0, 0.04)
        s.box(Glow("ffc070", 1.5), -3.6, 0, 1.9, 1.94, 1.54, 0.3, bevel=0)
        s.turned(S("plates", "b03838"), -3.8, 0, 2.7, [(0.26, 0), (0.26, 0.9), (0.2, 0.9)], 14)
        for i in range(6):
            for k in range(1 + i % 2):
                s.box(S("corrugated", cols[(i + k) % 6]), -1.8 + 1.1 * i, 0, 1.2 + 0.75 * k, 1.0, 1.4, 0.72, 0, 0)
        s.tube(S("plates", "c0b8b0"), [(4.6, 0, 1.4), (4.6, 0, 3.4)], 0.05, 5)
        s.box(Glow("ff4040", 4), 4.6, 0, 3.4, 0.14, 0.14, 0.14, bevel=0)
    for x in (-6.0, -2.4, 2.4, 6.4):
        s.tube(S("plates", "4c4450"), [(x, -0.6, 0.3), (x, -0.6, 2.6), (x, -1.2, 2.7)], 0.05, 5)
        s.turned(Glow("ffb050", 3), x, -1.2, 2.5, [(0, 0), (0.16, 0.05), (0.12, 0.2)], 8)
        s.lamp(x, -1.8, 2.3, "ff9c40", 420, 0.2, 1.4 if abs(x) < 3 else 0, 7)
    s.lamp(3.6, 1.0, 5, "ffb060", 600, 0.4, 0)
    s.touch("splash", -0.8, -4.0, 0.2, 3.0)
    s.touch("clang", -4.6, 0.6, 3.0, 2.0)


def frozen(s):
    lot(s, S("snow", "7c90b8"), 0.1, 0.7)
    pts = [((4.4 + 0.5 * math.sin(3 * t + 1)) * math.cos(t), -0.8 + (3.3 + 0.4 * math.sin(2 * t)) * math.sin(t)) for t in [TAU * i / 40 for i in range(40)]]
    pool(s, S("ice", "6ca8e0"), pts, 0.42)
    for i in range(40):
        s.rock(S("snow", "7c90b8"), pts[i][0] * 1.06, pts[i][1] * 1.06 + 0.04, 0.0, 0.9, 0.8, 0.75, i, 0.2, 3, i, True)
    g = Glow("90dcff", 1.1)
    for k in range(9):
        a, p = TAU * k / 9, Vector((0.3, -0.8))
        line = [p]
        for _ in range(int(s.r.uniform(4, 8))):
            a += s.r.uniform(-0.5, 0.5)
            p = p + Vector((math.cos(a), math.sin(a) * 0.8)) * 0.5
            line.append(p)
        s.tube(g, [(q.x, q.y, 0.44) for q in line], 0.022, 3)
    for i in range(52):
        a, d = s.r.uniform(0, TAU), s.r.uniform(5.8, 7.9)
        x, y = d * math.cos(a), -0.4 + d * math.sin(a) * 0.95
        if y > -5.2 or abs(x) > 3:
            pine(s, x, y, 0.2, s.r.uniform(1.5, 2.9) * (1.0 if y > -2 else 0.7), True)
    s.turned(S("planks", "a08070"), 3.6, 4.2, 0.4, [(0, 0.25), (1.3, 0.25), (1.35, 0)], 8, None, False)
    for k in range(8):
        a = TAU * k / 8
        s.tube(S("planks", "c0b0a8"), [(3.6 + 1.15 * math.cos(a), 4.2 + 1.15 * math.sin(a), 0.6), (3.6 + 1.15 * math.cos(a), 4.2 + 1.15 * math.sin(a), 2.0)], 0.06, 6)
    s.turned(S("snow", "7c90b8"), 3.6, 4.2, 2.0, [(1.6, 0), (1.5, 0.2), (0, 1.3)], 8, None, False)
    s.turned(Glow("ffc070", 2.0), 3.6, 4.2, 1.4, [(0, 0), (0.2, 0.15), (0, 0.4)], 8)
    s.lamp(3.6, 4.0, 1.5, "ffa858", 420, 0.2, 1.8, 7)
    for a in (0.6, 2.4, 3.7, 5.4):
        x, y = 5.3 * math.cos(a), -0.8 + 4.3 * math.sin(a)
        s.tube(S("plates", "3c4454"), [(x, y, 0.2), (x, y, 1.7)], 0.05, 5)
        s.turned(Glow("ffc070", 3), x, y, 1.7, [(0.08, 0), (0.16, 0.12), (0, 0.32)], 8)
        s.lamp(x * 0.9, y * 0.9, 1.7, "ffa858", 220, 0.2, 0)
    s.lamp(0, -0.8, 3.6, "60b8ff", 620, 1.0, 2.0, 12)
    s.touch("snow", 0, 3.6, 0.6, 2.4)
    s.touch("runes", 0, -0.8, 0.5, 2.6)


def lab(s):
    c, st, gn = S("concrete", "7c8c8c"), S("plates", "8c9c9c"), "60ff60"
    lot(s, S("concrete", "6c7c7c"), 0.06, 0)
    for x, y, w, d, h in ((-4.4, 2.6, 4.0, 3.6, 2.8), (4.2, 2.8, 4.2, 3.4, 2.4), (0, -4.4, 5.0, 3.0, 1.8), (5.4, -2.4, 2.8, 3.4, 1.6), (-5.6, -2.4, 2.6, 3.0, 1.6)):
        s.box(c, x, y, 0, w, d, h, 0, 0.04)
        s.box(S("roofing", "7c8c94"), x, y, h, w - 0.3, d - 0.3, 0.06, 0, 0)
        for k in range(int(w / 0.8)):
            slab(s, Glow("a0ff70" if (k + int(x)) % 3 else "ffe080", 1.3), T(x - w / 2 + 0.6 + 0.8 * k, y - d / 2 - 0.01, h * 0.55), 0.5, 0.03, 0.42)
        for k in range(3):
            s.box(st, x + s.r.uniform(-0.35, 0.35) * w, y + s.r.uniform(-0.3, 0.3) * d, h, 0.6, 0.5, 0.45, 0, 0.03)
    s.turned(st, 0, 4.2, 0, [(2.3, 0), (2.3, 2.8), (2.1, 3.6), (1.5, 4.4), (0.7, 4.8), (0, 4.9)], 32)
    for k in range(8):
        a = TAU * k / 8
        s.tube(S("plates", "5c6868"), [(2.32 * math.cos(a), 4.2 + 2.32 * math.sin(a), 0), (2.32 * math.cos(a), 4.2 + 2.32 * math.sin(a), 2.8), (1.55 * math.cos(a), 4.2 + 1.55 * math.sin(a), 4.4), (0, 4.2, 4.95)], 0.06, 5)
    for x, y, r, h in ((-0.2, 0.2, 0.95, 3.6), (-2.3, -0.6, 0.68, 2.5), (1.9, -0.8, 0.75, 2.8), (3.4, -0.2, 0.5, 2.0)):      # the vats
        for z in (0, h):
            s.turned(st, x, y, z, [(0, 0.45), (r * 1.12, 0.42), (r * 1.18, 0.2), (r * 1.18, 0)], 22)
        s.turned(Glow(gn, 0.85, "tank"), x, y, 0.4, [(r * 0.96, 0), (r * 0.96, h - 0.4)], 22)
        s.turned(S("plaster", "d8ffd0"), x, y, 0.8, [(0, 0), (r * 0.12, 0.05), (r * 0.10, h * 0.2), (r * 0.26, h * 0.36), (r * 0.08, h * 0.44), (r * 0.15, h * 0.52), (0, h * 0.6)], 10)
        for k in range(4):
            a = TAU * k / 4 + 0.4
            s.tube(S("plates", "505c5c"), [(x + r * 1.02 * math.cos(a), y + r * 1.02 * math.sin(a), 0.3), (x + r * 1.02 * math.cos(a), y + r * 1.02 * math.sin(a), h)], 0.05, 5)
        s.lamp(x, y - r - 0.8, h * 0.5, gn, 420, 0.4, 1.8, 7)
    for pts in ([(-2.3, 4.2, 2.6), (-3.4, 4.6, 3.6), (-4.4, 3.6, 3.6), (-4.4, 2.6, 2.8)], [(2.3, 4.2, 2.4), (3.4, 4.4, 3.2), (4.2, 3.6, 3.0), (4.2, 2.8, 2.4)], [(-0.2, 0.2, 4.0), (-0.2, 1.4, 4.6), (0, 2.4, 4.0)], [(1.9, -0.8, 3.2), (3.0, 0.6, 3.6), (4.2, 1.6, 2.4)], [(-2.3, -0.6, 2.9), (-3.4, 0.2, 3.3), (-4.4, 1.2, 2.8)]):
        s.tube(st, pts, 0.17, 9, 14)
    for x in (-6.8, 6.8):
        s.turned(st, x, 5.4, 0, [(0.42, 0), (0.34, 5.2), (0.42, 5.3), (0.42, 5.6)], 14)
        s.box(Glow("ff4040", 4), x, 5.0, 5.4, 0.16, 0.16, 0.16, bevel=0)
    s.lamp(0, -7.0, 2.6, "90ff60", 420, 0.4, 0)
    s.lamp(0, 0, 6.0, "60ff80", 700, 0.6, 0)
    s.touch("bubbles", 0, -0.2, 2.2, 2.6)
    s.touch("steam", 0, 4.2, 4.8, 2.2)


def grove(s):
    lot(s, S("grass", "5c7c80"), 0.08, 0.8, pond=lambda x, y: math.hypot((x + 0.4) / 2.1, (y + 3.3) / 3.8))
    pool(s, paint("Water|105868"), [(-0.4 + 2.1 * math.cos(TAU * i / 40), -3.3 + 3.8 * math.sin(TAU * i / 40)) for i in range(40)], 0.34)
    for i in range(24):
        t = TAU * i / 24
        s.rock(S("rock", "6c7490"), -0.4 + 2.1 * math.cos(t), -3.3 + 3.8 * math.sin(t), 0, 0.9, 0.8, 0.65, i, 0.3, 3, t)
    for x, y, h, r, k in ((3.8, 0.4, 2.8, 2.5, 1), (-1.6, 2.6, 3.0, 1.9, 0), (5.4, -3.2, 1.6, 1.2, 1), (2.6, -4.6, 1.5, 1.1, 0), (-4.4, -0.6, 1.8, 1.3, 0), (-3.6, -4.4, 1.2, 0.9, 1), (0.8, 4.8, 1.7, 1.2, 1)):
        c, d = (("60f8f8", "2098d8") if k == 0 else ("f090ff", "9040e0"))
        with s.moving("sway", 0.6, x, y, 0.1):
            shroom(s, 0, 0, h, r, c, d, int(x * 9))
        s.lamp(x, y - r * 0.5, h * 0.6, c, 420 * r, 0.5, 1.8, 7)
        s.touch("spores", x, y, h, r * 1.1)
    for i in range(16):
        shroom(s, s.r.uniform(-6, 6), s.r.uniform(-6.5, 5), s.r.uniform(0.4, 0.9), s.r.uniform(0.25, 0.5), *(("60f8f8", "2098d8") if i % 2 else ("f090ff", "9040e0")), i, 0.1)
    for i in range(15):                                                     # violet trees round it
        a = 0.1 + (math.pi - 0.2) * i / 14 if i < 11 else -0.5 - 0.55 * (i - 11) * 1.4
        x, y = 6.9 * math.cos(a), 6.6 * math.sin(a)
        s.tree(S("planks", "4c3850"), x, y, s.r.uniform(2.4, 3.6), i * 3 + 1, S("canvas", s.r.choice(["c060e0", "9048d0", "e070d8"])))
    s.lamp(0, 5, 5, "c050ff", 900, 0.8, 0)


def canyon(s):
    # Cut down in steps, each a cliff with a ledge over it, lower on the side it's seen from
    steps, sides, faces = 5, 132, ["b8683c", "8c4a30", "cc8450", "9c5434", "d49860"]
    edge = lambda i, a: (2.35 + 1.12 * i) * (1 + 0.17 * noise.noise(Vector((math.cos(a) * 1.9, math.sin(a) * 1.9, i * 0.75))) + 0.035 * noise.noise(Vector((math.cos(a) * 9, math.sin(a) * 9, i))))      # noqa: E731
    top = lambda i, a: 0.07 + i * 0.66 * (0.74 + 0.26 * math.sin(a))         # noqa: E731
    on = lambda d, a, z: Vector((d * math.cos(a), d * math.sin(a), z))       # noqa: E731
    turn = [TAU * j / sides for j in range(sides + 1)]

    def high(x, y):
        d, a = math.hypot(x, y), math.atan2(y, x)
        return top(sum(d > edge(i, a) for i in range(steps)), a)
    lot(s, S("sand", "a87850"), 0.05)
    for i in range(steps):
        rows = []
        for t in (0.0, 0.2, 0.28, 0.55, 0.62, 0.9, 1.0):                     # (a cliff of harder and softer beds)
            out = 0.10 * t + (0.07 if t in (0.28, 0.55) else 0.0)
            rows.append([on(edge(i, a) + out + 0.06 * noise.noise(Vector((math.cos(a) * 14, math.sin(a) * 14, t * 3 + i))), a, top(i, a) + (top(i + 1, a) - top(i, a)) * t) for a in turn])
        grid(s, S("rock", faces[i]), rows)
        far = (lambda a: edge(i + 1, a) + 0.05) if i < steps - 1 else (lambda a: 7.7)
        grid(s, S("sand", "b0744a" if i % 2 else "98603c"), [[on(edge(i, a) + 0.10 + (far(a) - edge(i, a) - 0.10) * t, a, top(i + 1, a) + 0.05 * noise.noise(Vector((math.cos(a) * 6, math.sin(a) * 6, t * 4 + i))) * (0 < t < 1)) for a in turn] for t in (0, 0.33, 0.66, 1)])
    grid(s, S("rock", "a8603c"), [[on(7.7, a, top(steps, a)) for a in turn], [on(8.0, a, top(steps, a) * 0.5) for a in turn], [on(8.25, a, 0.0) for a in turn]])
    for i in range(50):
        a = TAU * i / 50 + s.r.uniform(-0.04, 0.04)
        h = top(steps, a)
        s.rock(S("rock", s.r.choice(faces)), 7.75 * math.cos(a), 7.75 * math.sin(a), -0.2, s.r.uniform(0.7, 1.4), 0.9, h + s.r.uniform(0.0, 0.8), i, 0.30, 4, a, strata=0.12)
    for i in range(34):                                                     # what's come down, on the ledges
        a, k = s.r.uniform(0, TAU), s.r.randrange(steps)
        d = edge(k, a) - s.r.uniform(0.12, 0.34)
        s.rock(S("rock", faces[k]), d * math.cos(a), d * math.sin(a), top(k, a) - 0.05, s.r.uniform(0.16, 0.42), 0.3, s.r.uniform(0.14, 0.34), i, 0.4, 3, a)
    bed = [Vector((0.9 * math.sin(2.1 * t) * (1 - 0.3 * t), 2.35 - 4.7 * t)) for t in [i / 16 for i in range(17)]]       # the river that made it
    grid(s, paint("Water|208c98"), [[Vector((p.x + e * (0.34 + 0.08 * math.sin(i * 1.3)), p.y, 0.10)) for e in (-1, 0, 1)] for i, p in enumerate(bed)])
    for i in range(22):
        p = bed[s.r.randrange(17)]
        e = s.r.choice((-1, 1)) * s.r.uniform(0.5, 0.8)
        s.rock(S("canvas", s.r.choice(["6c8c4c", "88a05c", "587c48"])), p.x + e, p.y, 0.03, 0.3, 0.3, s.r.uniform(0.18, 0.36), i, 0.5, 3, i)
    for x, y, h, r in ((-1.45, 0.75, 3.3, 0.42), (1.25, -0.35, 2.2, 0.36), (-3.0, 3.1, 2.3, 0.44), (3.7, 2.5, 2.0, 0.40), (0.2, 4.9, 2.4, 0.46)):       # towers the wind left
        z = high(x, y) - 0.05
        for j in range(7):
            k = r * (1.0 - 0.06 * j + 0.20 * math.sin(j * 2.3 + x))
            s.turned(S("rock", faces[(j * 2 + int(x * 3)) % 5]), x + 0.03 * math.sin(j * 3), y, z + h * j / 7, [(k * 0.94, 0), (k, h / 28), (k * 0.96, h / 9), (k * 0.8, h / 7), (0, h / 7)], 13)
    crane(s, -3.7, 0.4, high(-3.7, 0.4), 3.4, -0.5, "a06c40", "box2", 0.5)
    for x, y, h in ((5.0, -2.6, 2.0), (5.7, -1.4, 1.7), (4.6, -3.8, 1.5)):
        s.turned(S("corrugated", "a08c80"), x, y, high(x, y) - 0.1, [(0.6, 0), (0.6, h), (0.35, h + 0.35), (0, h + 0.45)], 18)
    s.box(S("planks", "a87c54"), 3.4, 5.2, high(3.4, 5.2) - 0.1, 2.0, 1.3, 1.3, 0.2, 0.03)
    slab(s, Glow("ffb860", 1.5), T(3.52, 4.53, high(3.4, 5.2) + 0.6) @ RZ(0.2), 0.6, 0.03, 0.5)
    x, y = -5.4, -3.2
    h = high(x, y)
    for a in (-0.5, 0.5):
        for b in (-0.5, 0.5):
            s.tube(S("planks", "8c6848"), [(x + a, y + b, h - 0.4), (x + a * 0.2, y + b * 0.2, h + 3.2)], 0.05, 4)
    with s.moving("roll", 1.1, x, y - 0.3, h + 3.2):
        for i in range(12):
            slab(s, S("plates", "c0b0a0"), RY(TAU * i / 12) @ RZ(0.45), 0.24, 0.02, 0.95, (0, 0, 0.62))
    for i in range(9):
        a = TAU * i / 9 + 0.4
        x, y = 4.95 * math.cos(a), 4.95 * math.sin(a)
        h = high(x, y)
        s.tube(S("planks", "8c6848"), [(x, y, h - 0.1), (x, y, h + 0.9)], 0.05, 5)
        s.turned(Glow("ffc060", 3), x, y, h + 0.9, [(0.05, 0), (0.15, 0.1), (0, 0.3)], 8)
        s.lamp(x * 0.92, y * 0.92, h + 0.9, "ffa040", 200, 0.2, 0)
    s.lamp(0, 0, 2.6, "ff9838", 480, 0.8, 2.6, 13)
    s.touch("dust", 0, 0, 0.6, 4.0)


def clocktower(s):
    br, dk, st = S("brass", "e0b878"), S("blocks", "7c6470"), S("blocks", "94788c")
    lot(s, S("cobble", "8c7c8c"), 0.06, 0)
    s.box(st, 0, 1.0, 0, 4.6, 4.6, 1.0, 0, 0.05)
    s.box(dk, 0, 1.0, 1.0, 4.0, 4.0, 9.0, 0, 0.05)
    for x in (-2.0, 2.0):
        for y in (-1.0, 3.0):
            s.box(st, x, y, 0, 0.8, 0.8, 10.6, 0, 0.05)
            s.turned(br, x, y, 10.6, [(0.62, 0), (0.34, 0.8), (0.12, 2.4), (0, 3.4)], 8, None, False)
    for z in (4.6, 9.9):
        s.box(st, 0, 1.0, z, 4.9, 4.9, 0.35, 0, 0.04)
    s.box(dk, 0, 1.0, 10.2, 2.8, 2.8, 1.8, 0, 0.04)
    s.turned(S("corrugated", "8c6858"), 0, 1.0, 12.0, [(2.1, 0), (0.9, 1.6), (0.25, 4.0), (0, 5.2)], 8, RZ(0.39), False)
    s.turned(br, 0, 1.0, 17.0, [(0.12, 0), (0.2, 0.25), (0, 1.1)], 8)
    for y, t in ((-1.08, 0), (3.08, math.pi)):
        q = T(0, y, 7.5) @ RZ(t)
        s.turned(Glow("ffd890", 1.4), 0, 0, 0, [(0, 0), (1.62, 0)], 40, q @ RX(HALF))
        s.turned(br, 0, 0, 0, [(1.58, 0.02), (1.62, 0.22), (1.86, 0.22), (1.9, 0)], 40, q @ RX(HALF))
        for i in range(12):
            slab(s, S("plaster", "2c1c14"), q @ RY(TAU * i / 12), 0.10 if i % 3 else 0.18, 0.05, 0.34, (0, -0.05, 1.32))
        slab(s, S("plaster", "2c1c14"), q @ RY(-0.6), 0.14, 0.05, 1.0, (0, -0.08, 0.4))
        slab(s, S("plaster", "2c1c14"), q @ RY(1.1), 0.09, 0.05, 1.45, (0, -0.10, 0.6))
    for x, y, z, r, v in ((-3.4, -0.6, 2.2, 1.7, 0.4), (-1.5, -1.2, 3.4, 0.9, -0.75), (3.5, -0.4, 1.8, 1.5, -0.4), (1.3, -1.25, 3.2, 1.05, 0.6), (0, -1.3, 2.3, 0.75, -0.8), (-5.2, 1.0, 1.4, 1.2, -0.5)):
        with s.moving("roll", v, x, y, z):
            s.gear(br, 0, 0, 0, r, 0.3, int(r * 14))
    s.box(Glow("ffc060", 1.8), 0, -1.32, 0.9, 1.3, 0.04, 1.7, bevel=0)
    for x, w, h, t in ((-5.0, 3.4, 2.6, "8a6a5c"), (5.0, 3.4, 3.0, "7a6470")):
        s.box(S("brick", t), x, 2.8, 0, w, 4.4, h, 0, 0.03)
        s.box(paint("City|9a7458"), x, 2.79, 0, w + 0.03, 4.43, h - 0.4, 0, 0)
        s.box(S("corrugated", "7c5c50"), x, 2.8, h, w + 0.3, 4.7, 0.2, 0, 0.03)
        for k in range(2):
            s.turned(S("brick", "8a6050"), x - 0.8 + 1.6 * k, 3.6, h, [(0.36, 0), (0.28, 1.9), (0.36, 2.0), (0.36, 2.2)], 12)
    s.box(S("brick", "8a6a5c"), 0, -4.6, 0, 7.0, 2.2, 1.7, 0, 0.03)
    for k in range(7):
        slab(s, Glow("ffb850", 1.6), T(-3.0 + 1.0 * k, -5.71, 0.9), 0.55, 0.03, 0.9)
    s.pipe(br, [(-4.4, -1.6, 0.4), (-4.4, -3.2, 0.4), (-2.6, -3.2, 1.2), (-2.6, -1.4, 1.2)], 0.16)
    s.pipe(br, [(4.4, -1.6, 0.4), (4.4, -3.2, 0.4), (2.6, -3.2, 1.2), (2.6, -1.4, 1.2)], 0.16)
    s.lamp(0, -3.4, 7.4, "ffc060", 1500, 0.6, 2.4, 12)
    s.lamp(0, -3.0, 3.0, "ff9c40", 900, 0.4, 2.0, 9)
    s.lamp(0, -7.0, 2.4, "ffa848", 420, 0.4, 0)
    s.touch("gears", 0, -0.8, 3.0, 3.6)
    s.touch("steam", 5.0, 3.6, 5.0, 1.6)


def mirror(s):
    ro, li = S("rock", "5c4488"), Glow("c070ff", 2.0)
    lot(s, S("rock", "50407c"), 0.05, 0.9)
    line = [Vector((1.4, 7.6)), Vector((0.4, 5.2)), Vector((1.2, 3.4)), Vector((-0.4, 1.8)), Vector((0.6, 0.2)), Vector((-0.2, -1.8)), Vector((0.9, -3.4)), Vector((-0.5, -5.2)), Vector((0.2, -7.6))]
    s.tube(li, [(p.x, p.y, 0.55) for p in line], [0.10, 0.14, 0.18, 0.26, 0.40, 0.26, 0.18, 0.14, 0.08], 6, 40)
    for a, b in ((4, (3.6, 1.4)), (4, (-3.8, -0.8)), (6, (4.2, -5.0)), (2, (-3.6, 4.6))):
        p, q = line[a], Vector(b)
        s.tube(li, [(p.x, p.y, 0.5), *[((p.lerp(q, t)).x + s.r.uniform(-0.3, 0.3), (p.lerp(q, t)).y + s.r.uniform(-0.3, 0.3), 0.5) for t in (0.25, 0.5, 0.75)], (q.x, q.y, 0.4)], [0.16, 0.10, 0.08, 0.05, 0.01], 5)
    for i in range(30):
        t = s.r.random()
        p = line[int(t * 8)].lerp(line[min(8, int(t * 8) + 1)], t * 8 % 1)
        sx = s.r.choice((-1, 1)) * s.r.uniform(0.9, 2.4)
        s.rock(ro, p.x + sx, p.y, -0.2, s.r.uniform(0.7, 1.6), 0.9, s.r.uniform(0.6, 1.5), i, 0.45, 3, i)
    def pane(q, h, k=1.0):
        w = h * 0.17 * k
        prof = [(0, 0), (w * 0.62, 0), (w, h * 0.42), (w * 0.72, h * 0.72), (0, h)]
        s.turned(S("ice", s.r.choice(["7a44e0", "6438c8", "9458f0"])), 0, 0, 0, prof, 6, q, False)
        for i in range(6):                                                  # its edges catch the light
            c, d = math.cos(TAU * i / 6), math.sin(TAU * i / 6)
            s.tube(Glow("b070ff", 0.9), [q @ Vector((r * c, r * d, z)) for r, z in prof[1:]], 0.012 + 0.003 * h, 4)
    for x, y, h, a, t in ((3.4, 2.8, 7.2, -0.35, 0.28), (-2.8, 3.0, 6.0, 0.3, -0.22), (-5.0, -0.6, 3.6, 0.5, -0.4), (5.4, -0.6, 3.6, -0.5, 0.42), (-3.6, -4.4, 2.6, 0.4, -0.5), (3.8, -4.6, 2.6, -0.4, 0.5), (6.2, 4.4, 3.4, -0.2, 0.3), (-6.0, 4.0, 3.2, 0.2, -0.3)):
        pane(T(x, y, -0.3) @ RZ(a) @ RY(t) @ RX(-0.12), h * 1.12)
        for i in range(5):                                                  # and its little ones round its foot
            b = TAU * i / 5 + x
            pane(T(x + 0.16 * h * math.cos(b), y + 0.16 * h * math.sin(b), -0.2) @ RZ(b) @ RY(s.r.uniform(0.35, 0.75)), h * s.r.uniform(0.25, 0.5))
    for i in range(16):
        a, d = s.r.uniform(0, TAU), s.r.uniform(1.0, 6.4)
        with s.moving("float", s.r.uniform(0.4, 0.9), d * math.cos(a), d * math.sin(a), s.r.uniform(2.0, 6.5)):
            pane(RZ(s.r.uniform(0, TAU)) @ RY(s.r.uniform(-0.8, 0.8)), s.r.uniform(0.5, 1.3), 1.2)
    s.lamp(0, -0.6, 2.4, "c050ff", 1800, 0.6, 3.0, 13)
    s.lamp(0, 5, 3, "a040ff", 700, 0.5, 0)
    s.lamp(0, -5.5, 2.4, "e060ff", 600, 0.4, 0)
    s.touch("shard", 0, 0, 2.6, 4.0)


def koi(s):
    lot(s, S("grass", "7c9068"), 0.10, 0.7, pond=lambda x, y: math.hypot((x + 0.1) / 4.6, (y + 2.8) / 3.7))
    pool(s, paint("Water|1c6068"), [(-0.1 + 4.6 * math.cos(t) * (1 + 0.08 * math.sin(3 * t)), -2.8 + 3.7 * math.sin(t)) for t in [TAU * i / 48 for i in range(48)]], 0.42)
    for i in range(38):
        t = TAU * i / 38
        s.rock(S("rock", "8c94a0"), -0.1 + 4.6 * math.cos(t) * (1 + 0.08 * math.sin(3 * t)), -2.8 + 3.7 * math.sin(t), 0.0, s.r.uniform(0.8, 1.5), 0.9, s.r.uniform(0.6, 1.0), i, 0.3, 3, t)
    for i in range(8):
        with s.moving("swim", s.r.uniform(0.2, 0.4), s.r.uniform(-2.4, 2.4), s.r.uniform(-4.4, -1.4), 0.46):
            carp(s, 1.15, *[("e85828", "f0e8d8"), ("f0ece0", "d84020"), ("e8a828", "f0d890")][i % 3], i)
    red, tl = S("planks", "b83828"), S("corrugated", "5c6480")
    x, y = 2.4, 3.6                                                         # the pagoda
    s.box(S("blocks", "a0a0a8"), x, y, 0, 5.0, 4.4, 0.7, 0, 0.05)
    z = 0.7
    for w, h in ((3.6, 1.7), (2.8, 1.5), (2.0, 1.3)):
        s.box(Glow("ffc070", 1.1), x, y, z, w - 0.2, w - 0.6, h, bevel=0)
        for a in range(6):
            for sy in (-1, 1):
                s.box(red, x - w / 2 + w * a / 5, y + sy * (w / 2 - 0.22), z, 0.13, 0.13, h, 0, 0)
        for zz in (z + 0.08, z + h * 0.62, z + h - 0.12):
            for sy in (-1, 1):
                s.box(red, x, y + sy * (w / 2 - 0.22), zz, w, 0.12, 0.12, 0, 0)
        z += h
        rows = []
        for k in range(7):                                                  # a roof with its corners turned up
            t = k / 6
            r = (w * 0.5 + 0.95) * (1 - t) + w * 0.30 * t
            rows.append([Vector((x + sx * r, y + sy * (r - 0.2), z + 0.85 * t ** 1.6 + 0.35 * (1 - t) ** 3 * (abs(sx) == 1 and abs(sy) == 1))) for sx, sy in ((-1, -1), (-0.5, -1), (0, -1), (0.5, -1), (1, -1), (1, -0.5), (1, 0), (1, 0.5), (1, 1), (0.5, 1), (0, 1), (-0.5, 1), (-1, 1), (-1, 0.5), (-1, 0), (-1, -0.5), (-1, -1))])
        grid(s, tl, rows)
        s.tube(red, rows[0], 0.07, 5)
        z += 0.72
    s.turned(S("brass", "e0c080"), x, y, z, [(0.5, 0), (0.15, 0.3), (0.22, 0.5), (0.05, 0.8), (0, 1.5)], 10)
    n = 14                                                                  # the bridge
    for i in range(n + 1):
        t = i / n
        px, pz = -5.0 + 7.4 * t, 0.5 + 1.3 * math.sin(math.pi * t)
        s.box(red, px, 0.6, pz, 0.6, 1.2, 0.09, 0, 0, lean=-math.atan2(1.3 * math.pi * math.cos(math.pi * t), 7.4))
        for sy in (0.0, 1.2):
            if i % 2 == 0:
                s.box(red, px, sy, pz, 0.10, 0.10, 0.7, 0, 0)
    for sy in (0.0, 1.2):
        s.tube(red, [(-5.0 + 7.4 * i / 16, sy, 0.5 + 1.3 * math.sin(math.pi * i / 16) + 0.65) for i in range(17)], 0.05, 5)
    for px, py, h, k in ((-4.8, 4.2, 3.4, 3), (-6.4, -0.8, 3.0, 7), (6.2, 0.6, 3.6, 11), (6.0, -4.4, 3.0, 15), (6.6, 5.0, 3.0, 19), (-6.0, -5.2, 2.6, 23), (-1.8, 5.8, 3.0, 5)):
        s.tree(S("planks", "5c4448"), px, py, h, k, S("canvas", "f090c0" if k % 4 == 3 else "f8b0d0"))
    for px, py in ((-4.8, -3.0), (4.8, -2.0), (0.6, -6.8), (-2.6, 1.8)):
        s.turned(S("rock", "a8a8b0"), px, py, 0.1, [(0.4, 0), (0.16, 0.2), (0.15, 0.8), (0.38, 0.9), (0.38, 1.0)], 6, None, False)
        s.turned(Glow("ffc070", 2.4), px, py, 1.1, [(0.24, 0), (0.24, 0.42)], 6, None, False)
        s.turned(S("rock", "a8a8b0"), px, py, 1.5, [(0.6, 0), (0.2, 0.32), (0, 0.6)], 6, None, False)
        s.lamp(px * 0.9, py * 0.92, 1.6, "ffb060", 240, 0.2, 1.4 if px < 0 else 0, 6)
    s.lamp(x, 0.4, 3.4, "ffa050", 700, 0.4, 2.2, 10)
    s.lamp(-3, -3, 4.4, "ff90c0", 700, 0.8, 0)
    s.touch("petals", -5.2, 1.4, 2.8, 2.4)
    s.touch("splash", 0, -3.0, 0.5, 2.6)


def caldera(s):
    ro, hot = S("rock", "54403c"), Glow("ff6818", 2.0, "lava")
    runs, sides = [(4.45, 0.9), (5.35, 2.1), (0.10, 3.3), (3.05, 4.2), (3.80, 5.6), (1.6, 1.2)], 190
    way = lambda k, d: runs[k][0] + (0.26 * math.sin(d * 1.15 + runs[k][1]) + 0.10 * math.sin(d * 2.7 + 2 * runs[k][1])) * min(1.0, max(0.0, (d - 1.6) / 2))       # noqa: E731

    def z(x, y):
        """The mountain: steep at the top, ribbed, a crater in it, a gully for everything that runs down it."""
        d, a = math.hypot(x, y), math.atan2(y, x)
        rim = 1.95 + 0.22 * noise.noise(Vector((math.cos(a) * 1.7, math.sin(a) * 1.7, 7)))
        out = min(1.0, max(0.0, (d - rim) / 5.0))
        h = 5.7 * (1 - out) ** 1.5 + 0.35 * noise.noise(Vector((math.cos(a) * 2.4, math.sin(a) * 2.4, 3))) * (1 - out) if d > rim else 5.7 - 1.7 * min(1.0, (rim - d) / 0.5)
        h += (1.5 * noise.noise(Vector((math.cos(a) * 3.4, math.sin(a) * 3.4, d * 0.16))) + 0.5 * noise.noise(Vector((x * 1.5, y * 1.5, 2)))) * 3.2 * out * (1 - out)
        h += 0.10 * math.sin(h * 8.5) * min(1.0, out * 6) * (1 - out)
        for k in range(len(runs)):
            by = abs((a - way(k, d) + math.pi) % TAU - math.pi) * d
            h -= 0.62 * math.exp(-(by / 0.40) ** 2) * min(1.0, max(0.0, (d - 1.2) / 0.5)) * (1 - out)
        return max(-0.05, h)
    lot(s, S("lava", "a89890"), 0.07)
    grid(s, ro, [[Vector((d * math.cos(TAU * j / sides), d * math.sin(TAU * j / sides), z(d * math.cos(TAU * j / sides), d * math.sin(TAU * j / sides)))) for j in range(sides + 1)]
                 for d in [0.02 + 7.0 * i / 56 for i in range(57)]])
    s.turned(hot, 0, 0, 4.72, [(0, 0), (2.05, 0)], 36)
    for k in range(len(runs)):                                              # it runs down the sides
        rows = []
        for i in range(34):
            d = 1.55 + 5.35 * i / 33
            wide = 0.17 + 0.10 * math.sin(i * 0.9 + k) ** 2 + 0.24 * (i / 33) ** 3
            rows.append([])
            for e in (-1, -0.5, 0, 0.5, 1):
                a = way(k, d) + e * wide / d
                x, y = d * math.cos(a), d * math.sin(a)
                rows[-1].append(Vector((x, y, max(z(x, y) + 0.05 + 0.07 * (1 - e * e), 4.74 if d < 2.0 else 0.10))))
        grid(s, hot, rows)
        a = way(k, 6.9)
        s.turned(hot, 6.95 * math.cos(a), 6.95 * math.sin(a), 0.0, [(0, 0.15), (0.45, 0.13), (0.62, 0.0)], 14)
        for d in (2.9, 4.6, 6.4):
            x, y = d * math.cos(way(k, d)), d * math.sin(way(k, d))
            s.lamp(x, y, max(0.1, z(x, y)) + 0.7, "ff6018", 170, 0.3, 0)
    for i in range(34):
        a, d = s.r.uniform(0, TAU), s.r.uniform(6.2, 7.9)
        x, y = d * math.cos(a), d * math.sin(a)
        if min(abs((a - way(k, d) + math.pi) % TAU - math.pi) * d for k in range(len(runs))) > 0.7:
            s.rock(ro, x, y, -0.15, s.r.uniform(0.4, 1.2), 0.8, s.r.uniform(0.5, 1.5), i, 0.42, 4, a)
    s.lamp(0, 0, 6.6, "ff7020", 1500, 0.9, 3.4, 13)
    s.lamp(0, -8.0, 3.4, "ff7038", 700, 0.6, 0)
    s.touch("lava", 0, 0, 4.4, 3.4)


def shores(level=-0.72, step=0.6, x0=-73.0, y0=-28.0, x1=42.0, y1=92.0):
    """Along the water's edge, both banks: lines of points."""
    nx, ny = int((x1 - x0) / step), int((y1 - y0) / step)
    g = [[wet(x0 + i * step, y0 + j * step) - level for j in range(ny + 1)] for i in range(nx + 1)]
    at_, link = {}, {}

    def cross(i, j, a, b):
        u, v = g[i][j], g[i + a][j + b]
        if (u > 0) == (v > 0):
            return None
        key, t = (i, j, a), u / (u - v)
        at_[key] = Vector((x0 + (i + a * t) * step, y0 + (j + b * t) * step))
        return key
    for i in range(nx):
        for j in range(ny):
            k = [e for e in (cross(i, j, 1, 0), cross(i, j + 1, 1, 0), cross(i, j, 0, 1), cross(i + 1, j, 0, 1)) if e]
            for a, b in zip(k[::2], k[1::2]):
                link.setdefault(a, []).append(b)
                link.setdefault(b, []).append(a)
    out, seen = [], set()
    for start in sorted(link, key=lambda e: len(link[e])):                   # (from their ends first)
        if start in seen:
            continue
        run, here = [], start
        while here is not None:
            seen.add(here)
            run.append(at_[here])
            here = next((e for e in link[here] if e not in seen), None)
        out.append(run)
    return out


def quays(s):
    """The river's walls: a promenade, a kerb of big stones, a railing on it. -> where they go, and which way's the water"""
    runs = []
    for line in shores():
        for _ in range(3):
            line = [line[0]] + [(a + b * 2 + c) / 4 for a, b, c in zip(line, line[1:], line[2:])] + [line[-1]]
        run = []
        for p in line + [None]:
            if p is not None and on_road(*p) > 1.45:
                run.append(p)
            elif len(run) > 4:
                runs.append(run)
                run = []
            else:
                run = []
    pave, stone, steel, out = S("tiles", "8c8894"), S("blocks", "9c94a0"), S("plates", "3c3a48"), []
    with at(s, 0, 0):
        for run in runs:
            rows, rail = [], []
            for i, p in enumerate(run):
                t = (run[min(i + 1, len(run) - 1)] - run[max(i - 1, 0)]).normalized()
                n = Vector((-t.y, t.x))
                if wet(*(p + n * 0.4)) < wet(*(p - n * 0.4)):
                    n = -n
                rows.append([Vector((*(p + n * d), z)) for d, z in ((-1.35, -0.06), (-1.30, 0.035), (-0.36, 0.035), (-0.36, 0.15), (0.04, 0.15), (0.06, 0.05), (0.06, -1.3))])
                rail.append(p - n * 0.05)
                out.append((p.copy(), n.copy(), math.atan2(t.y, t.x)))
            grid(s, pave, [r[:3] for r in rows])
            grid(s, stone, [r[2:] for r in rows])
            for i, p in enumerate(rail):
                s.tube(steel, [(p.x, p.y, 0.14), (p.x, p.y, 0.37)], 0.016, 4)
            for z in (0.25, 0.365):
                s.tube(steel, [(p.x, p.y, z) for p in rail], 0.014, 4)
    return out


def streets(s, banks):
    """Everybody out for the night, and all their things (set_life.py: life size, so a fifth of it here)."""
    g, r = sl.Town(s, 0.2), s.r
    # The roads: who's parked, what's been mended
    for n, (cx, cy) in enumerate(DISTRICTS.values()):
        for e, way in ((-0.70, 0.0), (0.70, math.pi)):
            a, spots = r.uniform(0, 1), []
            while a < TAU:
                p = Vector((cx + (RING + e) * math.cos(a), cy + (RING + e) * math.sin(a)))
                if min(min((p - x).length, (p - y).length) for x, y in LINKS) > 2.0 and wet(*p) < -1.2:
                    spots.append((*p, a + way))
                a += r.choice((0.105, 0.105, 0.11, 0.4))
            g.put(26, 1.0, sl.car, spots, on=("asphalt",), kits=22)
            r.shuffle(spots)
            g.put(1, 1.05, sl.bus, spots, on=("asphalt",))
        ring = [(cx + (RING + r.uniform(-0.45, 0.45)) * math.cos(a), cy + (RING + r.uniform(-0.45, 0.45)) * math.sin(a), r.uniform(0, 3)) for a in (r.uniform(0, TAU) for _ in range(26))]
        g.put(16, 0.5, [sl.manhole, sl.patch, sl.patch], ring, on=("asphalt",), tol=0.02)
        for d in (RING - 1.16, RING + 1.16):                                 # the pavements
            walk = [(cx + d * math.cos(a), cy + d * math.sin(a), a + r.choice((0, math.pi))) for a in (r.uniform(0, TAU) for _ in range(60))]
            g.put(6 if d < RING else 10, 0.8, [sl.tree, sl.bench, sl.litter_bin, sl.flowerbed, sl.phonebox, sl.postbox, sl.hydrant], walk, on=("concrete",), kits=5)
            g.put(24, 0.34, sl.person, [(x + r.uniform(-0.12, 0.12), y + r.uniform(-0.12, 0.12), t) for x, y, t in walk] * 2, on=("concrete",), k=1.15, kits=22, sort="folk")
        stops = [(cx + (RING + 1.18) * math.cos(a), cy + (RING + 1.18) * math.sin(a), a - HALF) for a in (r.uniform(0, TAU) for _ in range(12))]
        g.put(1, 0.9, sl.bus_stop, stops, on=("concrete",), k=0.9, lamp=("c0e0ff", 900, 1.6))
    for x, y in LINKS:
        for t in (0.0, 1.0):
            d = (y - x).normalized()
            p = x.lerp(y, t) + Vector((-d.y, d.x)) * (1.22 if t else -1.22) + d * (0.5 if t < 0.5 else -0.5)
            g.put(1, 0.3, sl.signal, [(p.x, p.y, math.atan2(d.y, d.x) + (HALF if t else -HALF))], on=("concrete", "cobble"))
    # Along the river: lamps, people, benches looking out over it; what's tied up there
    for i, (p, n, t) in enumerate(banks):
        q, face = p - n * 0.75, math.atan2(n.y, n.x) + HALF
        if i % 9 == 4:
            g.put(1, 0.3, sl.lamp_post, [(*(p - n * 0.48), face)], lamp=("ffa850", 1600, 3.0), tol=0.2)
        elif i % 9 == 0:
            g.put(1, 0.8, r.choice([sl.bench, sl.bench, sl.tree, sl.flowerbed, sl.cart, sl.bicycles]), [(*(p - n * 0.95), face)], on=("tiles",))
        elif r.random() < 0.55:
            g.put(1, 0.34, sl.person, [(*(q + n * r.uniform(-0.4, 0.3)), r.uniform(0, TAU))], on=("tiles",), k=1.15, kits=22, sort="folk")
        if i % 7 == 2 and r.random() < 0.72:
            make, off = r.choice([(sl.rowing, 0.20), (sl.rowing, 0.20), (sl.cruiser, 0.42), (sl.cruiser, 0.42), (sl.barge, 0.52)])
            o = p + n * off
            if on_road(*o) > (2.6 if make is sl.barge else 1.9) and g.free(o.x, o.y, 0.55 if make is sl.rowing else 1.2):
                g.take(o.x, o.y, 0.55 if make is sl.rowing else 1.2)
                g.stand(g.kit(make, 5), o.x, o.y, -0.75, t + HALF + r.choice((0, math.pi)))
    for x, y, t, make in ((-46, -17.0, 1.2, sl.party), (3.2, 26.2, -0.9, sl.party), (24.4, 47.5, 0.05, sl.barge), (-3.2, 8.6, 0.0, sl.cruiser), (-20.5, -7.4, 1.4, sl.barge), (28.2, 84.0, 0.1, sl.barge), (-62.5, -7.2, 0.8, sl.cruiser),
                          (-57.0, -15.0, 2.0, sl.cruiser), (16.4, 32.9, 1.5, sl.rowing), (-31.5, -8.4, 1.9, sl.cruiser)):
        if g.free(x, y, 0.8):
            g.take(x, y, 1.3)
            g.stand(g.kit(make, 3), x, y, -0.75, t)
    g.put(20, 1.0, sl.buoy, (-64, -20, 34, 90), on=("Water|2c5aa8",))
    # Between the blocks: big things first, then whatever still fits
    town, co = (-68, -47, 68, 58), ("cobble",)
    g.put(9, 8.6, sl.market, town, on=co, kits=4, lamp=("ffb060", 9000, 4.0), tries=900)
    g.put(8, 8.8, sl.court, town, on=co, kits=3, lamp=("ffe8c0", 9000, 8.0), tries=900, turn=lambda x, y: r.choice((0, HALF)))
    g.put(10, 6.2, sl.bays, town, on=co, kits=6, tries=500, turn=lambda x, y: r.choice((0, HALF, 0.25)))
    g.put(8, 4.6, sl.playground, town, on=co, kits=2, tries=400)
    g.put(14, 3.2, [sl.fountain, sl.statue, sl.digger], town, on=co, kits=2, tries=300)
    g.put(60, 2.6, [sl.stall, sl.stall, sl.newsstand, sl.cones, sl.skip], town, on=co, kits=5, lamp=("ffb868", 1200, 2.4))
    g.put(230, 2.4, sl.car, town, on=co, kits=22)
    g.put(26, 3.6, sl.lorry, town, on=co, kits=5)
    g.put(320, 1.5, [sl.tree, sl.tree, sl.tree, sl.tree, sl.fir], town, on=co, kits=6)
    g.put(170, 1.3, [sl.cafe, sl.cart, sl.crates, sl.dumpster, sl.dumpster, sl.bicycles, sl.motorbike, sl.flowerbed], town, on=co, kits=5)
    g.put(420, 0.9, [sl.rubbish, sl.bench, sl.bush, sl.vending, sl.phonebox, sl.barrels], town, on=co, kits=5)
    g.put(260, 0.8, [sl.manhole, sl.patch, sl.litter_bin, sl.hydrant], town, on=co, kits=4)
    g.crowd(2300, town, on=co)
    # On the roofs, the biggest first
    top, high = ("roofing",), (0.8, 40.0)
    g.put(26, 4.2, [sl.terrace, sl.terrace, sl.pool, sl.helipad], town, top, high, kits=3, tries=400, lamp=("ffb868", 4200, 3.2), turn=lambda x, y: r.choice((0, 0, HALF)))
    g.put(230, 1.9, [sl.tank, sl.stairhead, sl.stairhead, sl.ducts, sl.washing, sl.solar, sl.allotment, sl.skylight, sl.tar], town, top, high, kits=5, turn=lambda x, y: r.choice((0, 0, 0, HALF, math.pi)))
    g.put(900, 1.15, [sl.cooler, sl.cooler, sl.chimneys, sl.dishes, sl.pigeons, sl.skylight, sl.mast, sl.tar], town, top, high, kits=5, tries=14, turn=lambda x, y: r.choice((0, 0, HALF, math.pi)))
    g.crowd(170, town, on=top, z=high)
    for i in range(6000):                                                    # hoardings: who's fighting tonight
        x, y = r.uniform(-58, 58), r.uniform(-48, 58)
        h = g.flat(x, y, 0.34, top, (1.4, 12.0)) if g.free(x, y, 0.34) else None
        if h is None or r.random() < 0.6:
            continue
        g.take(x, y, 0.8)
        w, up = r.uniform(1.5, 2.1), 0.42
        q = T(x, y, h) @ RZ(r.uniform(-0.25, 0.25))
        tall = w * r.choice((0.55, 0.62, 0.75))
        g.bag.box(sl.DARK, 0, 0.05, up - 0.06, w + 0.12, 0.08, tall + 0.12, q=q)
        for e in (-0.4, 0.0, 0.4):
            g.bag.rod(sl.STEEL, q @ Vector((e * w, 0.08, 0)), q @ Vector((e * w, 0.08, up)), 0.03, 4)
            g.bag.rod(sl.STEEL, q @ Vector((e * w, 0.45, 0)), q @ Vector((e * w, 0.10, up + tall * 0.7)), 0.022, 4)
            g.bag.box(sl.Glow("ffe8c0", 3.0), e * w, -0.24, up - 0.10, 0.14, 0.06, 0.05, q=q)
        g.poster(q @ T(0, 0.0, up + tall / 2), w, tall, 0.55)
        s.lamp(x, y - 0.6, h + up + 0.2, r.choice(["ffd0a0", "ff70c0", "80c0ff"]), 60, 0.1, 0)
        s.boards = getattr(s, "boards", 0) + 1
        if s.boards >= 34:
            break
    # And each district's own
    for name, (x, y) in DISTRICTS.items():
        if name in OWN:
            OWN[name](g, x, y, (x, y, 7.7))
    print("  streets: %d things, %d hoardings" % (g.done(), getattr(s, "boards", 0)), flush=True)


OWN = {}


def own(fn):
    OWN[fn.__name__[4:]] = fn
    return fn


HILLY = {"tol": 0.16, "steep": 0.72}                                         # (ground that isn't level)


@own
def own_junkyard(g, x, y, a):
    so = ("soil",)
    g.put(1, 3.0, sl.digger, a, so, **HILLY)
    g.put(3, 3.0, sl.lorry, a, so, **HILLY)
    g.put(3, 1.5, sl.forklift, a, so, kits=2, **HILLY)
    g.put(30, 1.3, [sl.scrap, sl.scrap, sl.tyres, sl.barrels], a, so, **HILLY)
    g.put(1, 2.4, sl.campfire, a, so, lamp=("ff8030", 1800, 1.4), **HILLY)
    g.crowd(18, a, "worker", so, **HILLY)


@own
def own_rooftop(g, x, y, a):
    co = ("cobble", "asphalt", "concrete")
    g.put(2, 6.2, sl.bays, a, co, tries=300, turn=0.0)
    g.put(16, 1.5, [sl.tree, sl.bench, sl.flowerbed, sl.motorbike], a, co)
    g.crowd(50, a, on=co)


@own
def own_pit(g, x, y, a):
    co = ("concrete",)
    gate = lambda u, v: v < y - 2.5                                          # noqa: E731
    g.put(5, 1.6, sl.cart, a, co, where=gate, lamp=("ffb868", 1200, 2.2))
    g.put(6, 1.0, sl.flags, a, co, turn=0.0)
    g.put(10, 1.2, [sl.barrels, sl.crates, sl.litter_bin, sl.motorbike], a, co)
    g.crowd(110, a, on=co, where=gate)
    g.crowd(26, a, on=("sand",), z=(0.2, 0.8))


@own
def own_observatory(g, x, y, a):
    g.put(18, 0.9, [sl.lantern, sl.bush, sl.boulders], a, ("rock", "marble"), **HILLY)
    g.crowd(30, (x, y, 5.6), "smart", ("marble",))
    g.put(6, 0.9, sl.bench, (x, y, 5.6), ("marble",))


@own
def own_casino(g, x, y, a):
    ti, front = ("tiles",), lambda u, v: v < y - 4.0                         # noqa: E731
    g.path(sl.S("carpet", "b02030"), [(x, y - 4.6), (x, y - 8.2)], 1.1)
    g.put(2, 2.9, sl.fountain, a, ti, where=front, water="30a0c8", lamp=("80d0ff", 2600, 1.4))
    g.put(4, 2.4, sl.car, a, ti, where=front, kits=2, sort="taxi", lit=True)
    g.put(6, 2.4, sl.car, a, ti, kits=4, tint="1c1c22", lit=True)
    g.put(16, 1.0, sl.palm, a, ti)
    g.put(16, 1.0, [sl.flowerbed, sl.lamp_post, sl.bush], a, ti)
    g.crowd(100, a, "smart", ti + ("carpet",))


@own
def own_crypt(g, x, y, a):
    so = ("soil",)
    g.path(sl.S("blocks", "8c80a0"), [(x, y - 5.8), (x + 0.2, y - 8.2)], 1.5)
    g.put(34, 0.9, sl.grave, a, so, turn=lambda u, v: g.r.uniform(-0.3, 0.3), kits=10, **HILLY)
    g.put(8, 1.0, sl.snag, a, so, **HILLY)
    g.put(9, 0.8, sl.lantern, a, so, lamp=("ffa050", 700, 1.4), **HILLY)
    g.put(24, 0.7, sl.candles, a, so + ("blocks",), **HILLY)
    g.crowd(34, a, "hood", so + ("blocks",), z=(-0.2, 1.7), **HILLY)


@own
def own_base(g, x, y, a):
    co, r = ("concrete", "plaster"), g.r
    for i in range(6):                                                       # on parade
        for j in range(4):
            g.put(1, 0.3, sl.person, [(x + 3.2 + 0.26 * i, y - 3.3 + 0.30 * j, 0.0)], co, k=1.15, kits=10, sort="guard")
    g.put(1, 4.6, sl.copter, (x - 1.0, y + 0.5, 3.4), co, tries=200)
    g.put(7, 2.4, sl.car, a, co, kits=3, sort="jeep")
    g.put(3, 3.4, sl.lorry, a, co, kits=2, tint="5c6840")
    g.put(6, 2.0, sl.tent, a, co, c="6c7850")
    g.put(2, 3.2, sl.container, a, co, kits=2, tint="6c7850")
    g.put(18, 1.2, [sl.crates, sl.barrels, sl.flags], a, co)
    g.crowd(40, a, "guard", co)


@own
def own_graveyard(g, x, y, a):
    gr = ("grass",)
    g.path(sl.S("cobble", "8c8a9c"), [(x, y - 7.9), (x + 0.1, y - 4.4), (x + 0.7, y - 1.6)], 0.95)
    g.path(sl.S("cobble", "8c8a9c"), [(x + 0.1, y - 4.4), (x - 2.6, y - 2.4), (x - 5.6, y - 0.4)], 0.6)
    g.path(sl.S("cobble", "8c8a9c"), [(x + 0.3, y - 3.4), (x + 3.4, y - 1.6), (x + 5.4, y + 1.6)], 0.6)
    g.put(26, 0.85, sl.grave, a, gr, turn=lambda u, v: g.r.uniform(-0.3, 0.3), kits=10, **HILLY)
    g.put(7, 1.0, sl.snag, a, gr, **HILLY)
    g.put(26, 0.6, sl.candles, a, gr + ("blocks",), z=(-0.2, 1.2), **HILLY)
    g.put(12, 0.9, [sl.boulders, sl.bush, sl.lantern], a, gr, **HILLY)
    g.crowd(20, a, "robe", gr + ("cobble",), **HILLY)


@own
def own_alley(g, x, y, a):
    co = ("asphalt",)
    g.put(1, 8.8, sl.court, a, co, tries=300, turn=0.0, lamp=("ffe8c0", 7000, 8.0))
    g.put(5, 2.0, [sl.stall, sl.cart], a, co, lamp=("ffb060", 1500, 2.2))
    g.put(4, 2.4, sl.car, a, co, kits=22)
    g.put(7, 1.2, sl.motorbike, a, co)
    g.put(26, 1.0, [sl.dumpster, sl.rubbish, sl.rubbish, sl.vending, sl.crates, sl.tyres], a, co)
    g.crowd(80, a, on=co)


@own
def own_docks(g, x, y, a):
    co = ("concrete", "planks")
    g.put(4, 1.7, sl.forklift, a, co, kits=3)
    g.put(3, 3.2, sl.lorry, a, co)
    g.put(24, 1.3, [sl.crates, sl.crates, sl.barrels, sl.tyres], a, co)
    g.crowd(40, a, "worker", co)


@own
def own_frozen(g, x, y, a):
    sn = ("snow",)
    g.path(sl.S("snow", "94a4c4"), [(x - 0.6, y - 7.9), (x - 0.9, y - 5.6), (x - 1.0, y - 4.4)], 0.8)
    g.put(2, 2.7, sl.igloo, a, sn, turn=0.0, kits=2, lamp=("ffb060", 900, 1.0), **HILLY)
    g.put(5, 0.9, sl.snowman, a, sn, turn=lambda u, v: g.r.uniform(-0.6, 0.6), **HILLY)
    g.put(3, 1.6, sl.cart, a, sn, lamp=("ffb868", 1500, 2.2), **HILLY)
    g.put(2, 2.4, sl.campfire, a, sn, lamp=("ff9040", 2200, 1.4), **HILLY)
    g.put(12, 1.2, sl.fir, a, sn, snow=True, **HILLY)
    g.put(9, 0.9, [sl.bench, sl.lamp_post, sl.boulders], a, sn, **HILLY)
    g.crowd(34, a, "warm", ("ice",))
    g.crowd(44, a, "warm", sn, **HILLY)


@own
def own_lab(g, x, y, a):
    co = ("concrete",)
    for k in (-1, 1):
        g.path(sl.S("plaster", "d8c040"), [(x + k * 6.4, y - 5.4), (x + k * 7.2, y), (x + k * 6.2, y + 4.4)], 0.09, step=0.3)
    g.put(3, 3.4, sl.lorry, a, co, kits=2, tint="d8dce0")
    g.put(5, 2.6, sl.car, a, co, kits=3, sort="van")
    g.put(18, 1.0, sl.barrels, a, co, tint="d8b828", glow=sl.Glow("60ff50", 1.6), lamp=("50ff60", 500, 1.4))
    g.put(14, 1.3, [sl.crates, sl.cooler, sl.ducts], a, co)
    g.crowd(36, a, "coat", co)
    g.crowd(14, a, "guard", co)


@own
def own_grove(g, x, y, a):
    gr = ("grass",)
    g.path(sl.S("soil", "8c7c74"), [(x + 1.4, y - 8.0), (x + 2.4, y - 5.0), (x + 3.0, y - 1.4), (x + 0.6, y + 1.6), (x - 2.8, y + 2.4), (x - 4.8, y + 5.4)], 0.7)
    g.put(46, 0.95, sl.toadstools, a, gr, kits=8, lamp=("50d0ff", 260, 1.2), **HILLY)
    g.put(30, 0.9, sl.bush, a, gr, kits=6, flowers=sl.Glow("ff80d0", 1.2), **HILLY)
    g.put(8, 0.8, sl.lantern, a, gr + ("soil",), lamp=("ffb060", 600, 1.4), **HILLY)
    g.put(18, 1.0, sl.fireflies, a, gr, **HILLY)
    g.put(14, 1.0, sl.boulders, a, gr, **HILLY)
    g.crowd(16, a, "robe", gr + ("soil",), **HILLY)


@own
def own_canyon(g, x, y, a):
    sa = ("sand", "rock")
    g.put(5, 2.0, sl.wagon, a, sa, **HILLY)
    g.put(5, 2.0, sl.tent, a, sa, c="d8c8a8", **HILLY)
    g.put(2, 2.3, sl.campfire, a, sa, lamp=("ff8030", 1800, 1.4), **HILLY)
    g.put(14, 1.2, sl.horse, a, sa, **HILLY)
    g.put(34, 0.8, sl.cactus, a, sa, **HILLY)
    g.put(22, 1.0, [sl.boulders, sl.crates, sl.barrels], a, sa, **HILLY)
    g.crowd(34, a, "folk", sa, **HILLY)


@own
def own_clocktower(g, x, y, a):
    co = ("cobble",)
    g.put(2, 8.6, sl.market, a, co, tries=500, turn=lambda u, v: g.r.choice((0, HALF)), lamp=("ffb060", 9000, 4.0))
    g.put(1, 3.0, sl.fountain, a, co, tries=200, lamp=("80c0ff", 1800, 1.4))
    g.put(2, 2.0, sl.statue, a, co, turn=0.0)
    g.put(8, 2.0, [sl.stall, sl.cart, sl.newsstand], a, co, lamp=("ffb868", 1200, 2.3))
    g.put(10, 1.5, sl.cafe, a, co)
    g.put(22, 1.1, [sl.tree, sl.bench, sl.flowerbed, sl.lamp_post, sl.bicycles], a, co)
    g.crowd(130, a, on=co)


@own
def own_mirror(g, x, y, a):
    ro = ("rock",)
    g.put(54, 0.9, sl.crystal, a, ro, kits=10, **HILLY)
    g.put(26, 1.0, sl.boulders, a, ro, m=sl.S("rock", "6c5c98"), **HILLY)
    g.put(10, 0.8, sl.lantern, a, ro, lamp=("c090ff", 600, 1.4), **HILLY)
    g.put(12, 1.0, sl.fireflies, a, ro, c="d0a0ff", **HILLY)
    g.crowd(22, a, "robe", ro, **HILLY)


@own
def own_koi(g, x, y, a):
    gr = ("grass",)
    g.path(sl.S("sand", "c0b498"), [(x + 1.0, y - 8.0), (x + 4.2, y - 6.4), (x + 6.0, y - 3.0), (x + 5.2, y + 0.8), (x + 3.4, y + 2.0)], 0.75)
    g.path(sl.S("sand", "c0b498"), [(x - 1.6, y - 7.9), (x - 4.8, y - 5.8), (x - 6.2, y - 2.0), (x - 5.0, y + 1.6), (x - 1.2, y + 2.2)], 0.75)
    g.put(12, 1.2, sl.lilies, a, ("Water|1c6068",))
    g.put(10, 0.8, sl.lantern, a, gr, lamp=("ffb060", 700, 1.4), **HILLY)
    g.put(26, 0.95, sl.bush, a, gr, kits=6, flowers=sl.S("plaster", "f0a0c0"), **HILLY)
    g.put(16, 1.0, [sl.boulders, sl.bench, sl.flowerbed], a, gr + ("sand",), **HILLY)
    g.put(8, 1.4, sl.tree, a, gr, leaf="e890b0", pit=False, **HILLY)
    g.crowd(44, a, "folk", gr + ("sand",), **HILLY)


@own
def own_caldera(g, x, y, a):
    ro = ("lava", "rock", "soil")
    g.put(18, 0.9, sl.snag, a, ro, **HILLY)
    g.put(34, 0.9, sl.boulders, a, ro, m=sl.S("rock", "5c4c4c"), **HILLY)
    g.put(3, 1.9, sl.tent, a, ro, c="a86848", **HILLY)
    g.crowd(16, a, "worker", ro, **HILLY)


@place
def turf(s):
    s.wide, s.nook = True, 4.0
    s.roads, s.names = [], DISTRICTS
    s.ground(S("cobble", "5a5a68"), -150, -58, 150, 112, 0.0, 0, step=1.3, fn=lambda x, y: -2.6 * max(0.0, min(1.0, (wet(x, y) + 0.9) / 1.4)) - 0.02)
    s.ground(paint("Water|2c5aa8"), -100, -30, 80, 112, -0.75, step=6)
    banks = quays(s)
    n = 0
    for c in DISTRICTS.values():
        k = 60
        with at(s, 0, 0):
            road(s, [(c[0] + RING * math.cos(TAU * i / k), c[1] + RING * math.sin(TAU * i / k)) for i in range(k + 1)], 1.9, n)
        n += 1
    for a, b in LINKS:
        with at(s, 0, 0):
            road(s, [a, b], 1.7, n)
        n += 1
    for name, (x, y) in DISTRICTS.items():
        with at(s, x, y, 0, 0.86 if name == "base" else 1.0):
            globals()[name](s)
    # The blocks between: as many as there's room for, higher the further back, towers along the skyline
    done = [(*c, R + 0.6) for c in DISTRICTS.values()]
    tints = ["5c5c70", "6c6068", "4c5470", "7c6460", "545c74", "6a5c58"]
    neons = ["ff40d0", "a050ff", "40b0ff", "ff60a0"]
    for i in range(40000):
        y = s.r.uniform(-56, 104)
        x = s.r.uniform(-1, 1) * (76 + 0.56 * (y + 56))                      # (as far to the sides as the picture sees)
        back = max(0.0, min(1.0, (y - 50) / 22))
        small = i > 4200                                                     # (then whatever still goes in between them)
        if small and back > 0.4:
            continue
        w, d = (s.r.uniform(1.3, 2.5), s.r.uniform(1.3, 2.3)) if small else (s.r.uniform(2.6, 4.4) * (1 + 0.5 * back), s.r.uniform(2.4, 4.0) * (1 + 0.5 * back))
        r = 0.5 * math.hypot(w, d)
        if any(math.hypot(x - a, y - b) < r * 0.86 + c for a, b, c in done) or on_road(x, y) < r * 0.9 + 1.35 or wet(x, y) > -r - 1.55:
            continue
        near = 0.75 if y < -30 else 1.0
        h = s.r.uniform(1.0, 3.4) if small else s.r.uniform(2.2, 5.5) * near + back * s.r.uniform(4, 22) + (s.r.uniform(2, 6) if s.r.random() < 0.18 else 0) * near
        with at(s, 0, 0):                                                    # (each in a mesh of its own first: a box in a big one is slow)
            flat(s, x, y, w, d, h, s.r.choice(tints), s.r.choice((0, 0, 0.25, -0.25)), s.r.choice(neons) if s.r.random() < (0.10 if small else 0.22 + 0.4 * back) else None, small)
        done.append((x, y, r * 0.86))
        if s.r.random() < 0.40:
            s.lamp(x, y - d / 2 - 0.7, 1.2, s.r.choice(["ff8828", "ff9038", "ff9838", "b048ff"]), 340, 0.25, 0)
    # What stands about between them: parked cars, bins, crates, lamps over back doors
    free = lambda x, y, r: wet(x, y) < -1.3 and on_road(x, y) > 1.5 + r and all(math.hypot(x - a, y - b) > c + r for a, b, c in done)      # noqa: E731
    for i in range(2600):
        x, y, k = s.r.uniform(-66, 66), s.r.uniform(-46, 58), s.r.random()
        if k < 0.0 and on_road(x, y) < 2.6 and free(x, y, 0.30):
            car(s, x, y, s.r.uniform(0, TAU), s.r.choice(["7a2028", "24406c", "8c8c94", "a87828", "2c2c34", "3c6a58", "a8a8b0"]))
            done.append((x, y, 0.4))
        elif k < 0.70 and free(x, y, 0.12):
            q = T(x, y, 0) @ RZ(s.r.uniform(0, TAU))
            if k < 0.5:
                slab(s, S("plates", s.r.choice(["3c6448", "3c4c6c", "6c4038"])), q, 0.46, 0.26, 0.26, (0, 0, 0.14))
                slab(s, S("plates", "24242a"), q @ T(0, 0.02, 0.29) @ RX(0.12), 0.48, 0.28, 0.03)
            else:
                for e in range(3):
                    slab(s, S("planks", "9c7c58"), q @ T(0.20 * e - 0.2, 0.1 * (e % 2), 0) @ RZ(0.3 * e), 0.18, 0.18, 0.18, (0, 0, 0.09))
            done.append((x, y, 0.3))
        elif k > 0.93 and free(x, y, 0.05):                                  # a lamp in an alley
            s.tube(S("plates", "3c3a48"), [(x, y, 0), (x, y, 1.0), (x + 0.2, y, 1.1)], 0.022, 5)
            s.turned(Glow("ffb860", 3), x + 0.2, y, 1.02, [(0, 0), (0.06, 0.03), (0.06, 0.08), (0, 0.1)], 7)
            s.lamp(x + 0.2, y, 0.95, "ff9038", 90, 0.1, 0)
            done.append((x, y, 0.8))
    for a, b in LINKS:                                                       # crossings, where a street comes to a ring
        d = (b - a).normalized()
        for p, e in ((a, 1), (b, -1)):
            for i in range(6):
                o = p + d * e * 1.15 + Vector((-d.y, d.x)) * (-0.66 + 0.265 * i)
                if wet(*o) < -1.6:
                    q = T(o.x, o.y, 0.088) @ RZ(math.atan2(d.y, d.x))
                    grid(s, S("plaster", "d8d0c0"), [[q @ Vector((a, b, 0)) for a in (-0.31, 0.31)] for b in (-0.065, 0.065)])
    for x, y, turn, k in ((24.6, 42, 0.05, 1.0), (22.2, 56, 0.2, 0.8), (3.5, 28.6, 1.2, 0.9), (-1.6, 19, 0.2, 0.8), (-9, -6.0, 1.5, 0.9), (-31, -9.6, 1.45, 1.1), (-56, -9, 0.6, 1.4), (-61, -13.5, 1.1, 1.2), (-50, -14.6, 1.7, 0.9), (26.5, 70, 0.0, 1.0)):
        boat(s, x, y, turn, k, s.r.choice(["7c3c34", "3c5c7c", "8c7850", "4c6c58"]))
    streets(s, banks)
    for x, y, z, k in ((-14, 74, 27, 1.0), (20, 78, 30, 1.2), (48, 72, 26, 0.9)):      # somebody's watching
        with s.moving("float", 0.35, x, y, z):
            s.turned(S("plates", "8c88a8"), 0, 0, 0, [(0, -0.5 * k), (1.6 * k, -0.35 * k), (4.2 * k, 0), (1.9 * k, 0.55 * k), (1.3 * k, 1.3 * k), (0, 1.7 * k)], 34)
            for j in range(12):
                a = TAU * j / 12
                s.turned(Glow("ff50a0", 3), 3.0 * k * math.cos(a), 3.0 * k * math.sin(a), -0.34 * k, [(0, -0.12), (0.22, 0), (0, 0.1)], 7)
    s.lamp(0, 60, 40, "5a6c98", 4200, 6.0, 0)
    s.lamp(-50, -30, 34, "50689c", 1800, 6.0, 0)
    s.lamp(50, -30, 34, "50609c", 1800, 6.0, 0)
