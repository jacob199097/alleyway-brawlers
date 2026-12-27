# What's round the board in a match: the places in set_places.py, looked down on from over the
# table (godot/scripts/duel/arena_3d.gd). lay(set, name) gives each the ground the cards lie on (something painted, cut or
# burnt into it, round TABLE), what crowds its near side and its flanks, and what moves. Only what's flat goes where
# people stand; nothing taller than a knee between them and the cameras (y below -4), nothing tall inside 4.2 of the middle.
import math

import bmesh
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

from make_sets import Glow, RX, RY, RZ, S, T, TAU, paint
from sways import done, goes, mark
from set_dress import (HALF, bags, bones, bottle, cable, cans, cartons, cloth, coral, drum, fish, grass, grid, kelp, leaves, pallet, paper, poster, skull,
                       slab, spots, tarp, text, tyres)

TABLE = (0.0, 1.2)
LAY = {}


def own(fn):
    LAY[fn.__name__] = fn
    return fn


def lay(s, name):
    if name in LAY:
        LAY[name](s)
        import set_rim
        if name in set_rim.RIM:
            set_rim.RIM[name](s)
        if name in FRAMES:
            frame(s, **FRAMES[name])


# ── The frame ────────────────────────────────────────────────────────────────
# Round the board, as the painted arenas have it: posts with something burning on them, a rail between, and outside
# that as much as will fit of whatever the place is full of. Where something stands already there's a gap.

class Room:
    """What's taken: a grid of 20 cm squares."""

    def __init__(self, s):
        self.full = set()
        for bms, w in [(s.under, Matrix()), (s.bm, Matrix())] + [(m[3], m[2]) for m in s.movers if m[0] != "roof"]:
            for bm in bms.values():
                for v in bm.verts:
                    p = w @ v.co
                    if 0.14 < p.z < 2.0 and abs(p.x) < 10 and -8 < p.y < 12:
                        self.full.add((round(p.x * 5), round(p.y * 5)))
        for m in s.marks:
            self.take(m[1], m[2], 0.55 * m[4])

    def take(self, x, y, r):
        n = int(r * 5) + 1
        self.full |= {(round(x * 5) + i, round(y * 5) + j) for i in range(-n, n + 1) for j in range(-n, n + 1) if i * i + j * j <= (r * 5) ** 2 + 1}

    def free(self, x, y, r):
        n = int(r * 5) + 1
        return not any((round(x * 5) + i, round(y * 5) + j) in self.full for i in range(-n, n + 1) for j in range(-n, n + 1) if i * i + j * j <= (r * 5) ** 2 + 1)


def side(y, sx, rx=9.0):
    """Where the board stops, this far up the table: it leans away from us, so it's wider at the far end."""
    return max(-rx, -4.55 - 0.27 * (y + 4.1)) if sx < 0 else min(rx, 4.15 + 0.33 * (y + 4.1))


def track(rx=9.0, near=-4.75, far=9.0, corner=1.5, step=0.1):
    """The way round it: down one side, across the near end, up the other; its corners rounded."""
    pts = [(side(y, -1, rx), y) for y in (far - i * step for i in range(int((far - near - corner) / step)))]
    a, b = side(near + corner, -1, rx), side(near + corner, 1, rx)
    pts += [(a + corner - corner * math.cos(t), near + corner - corner * math.sin(t)) for t in [HALF * i / 16 for i in range(17)]]
    n = int((b - a - corner * 2) / step)
    pts += [(a + corner + i * step, near) for i in range(1, n)]
    pts += [(b - corner + corner * math.sin(t), near + corner - corner * math.cos(t)) for t in [HALF * i / 16 for i in range(17)]]
    pts += [(side(y, 1, rx), y) for y in (near + corner + i * step for i in range(1, int((far - near - corner) / step)))]
    return [Vector(p) for p in pts]


BREAKS = ((-3.75, 2.7), (-3.5, -3.55), (4.05, -3.45))      # (where the things that break stand: render_arena.py's PLACES)


def frame(s, rail, tint, lamp, colour, items=(), gap=2.05, h=0.8, n=330, power=60, post=None, touch=None, rx=9.0, small=(), plain=0.0):
    """plain: no lamp on a post this near a thing that breaks (it'd shine right into it)."""
    room = Room(s)
    line, posts, run = track(rx), [], 0.0
    for i, p in enumerate(line):
        run += (p - line[i - 1]).length if i else 0
        if i == 0 or run >= gap:
            posts.append((i, p))
            run = 0.0
    lit = 0
    here = [room.free(p.x, p.y, 0.16) for _, p in posts]
    for k, (i, p) in enumerate(posts):
        d = (line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]).normalized()
        a = math.atan2(d.y, d.x)
        if here[k]:
            POSTS[rail](s, p.x, p.y, a, h, tint, k)
            if (k % 2 == 1 or lamp == "all") and not any(math.hypot(p.x - a_, p.y - b_) < plain for a_, b_ in BREAKS):
                LIGHTS[lamp if lamp != "all" else post](s, p.x, p.y, h, colour, k)
                inn = Vector((-d.y, d.x)) * 0.55                          # (its light falls on our side)
                near = any(math.hypot(p.x + inn.x - a_, p.y + inn.y - b_) < 0.75 for a_, b_ in BREAKS)
                s.lamp(p.x + inn.x, p.y + inn.y, h + 0.45, colour, power * (0.15 if near else 1.0), 0.1, 1.8 if lit < 6 and abs(p.y - 1) > 1.5 else 0, 5)
                lit += 1
                if touch:
                    s.touch(touch, p.x, p.y, h + 0.2, 0.45)
        if k and here[k] and here[k - 1]:
            j = posts[k - 1][0]
            mid = line[(i + j) // 2]
            if room.free(mid.x, mid.y, 0.12):
                RAILS[rail](s, line[j:i + 1], h, tint, k)
    for i in range(0, len(line), 2):
        room.take(line[i].x, line[i].y, 0.22)
    if not items:
        return
    got = 0
    for _ in range(n * 9):                                                # the clutter: big things first, small ones between
        if got >= n:
            break
        f = got / n
        if s.r.random() < 0.78:
            y, sx = s.r.uniform(-6.6, 8.5), s.r.choice((-1, 1))
            x = side(y, sx, rx) + sx * (0.4 + 4.2 * s.r.random() ** 1.5)
        else:
            x, y = s.r.uniform(-6.5, 5.5), s.r.uniform(-6.6, -5.1)
        r, make = items[min(len(items) - 1, int(f * len(items) * 0.7 + s.r.random() * len(items) * 0.3))]
        if room.free(x, y, r):
            make(s, x, y)
            room.take(x, y, r * 0.9)
            got += 1


def _flat(line, z):
    return [Vector((p.x, p.y, z)) for p in line]


def _sag(line, z, sag):
    n = len(line) - 1
    return [Vector((p.x, p.y, z - sag * 4 * (i / n) * (1 - i / n))) for i, p in enumerate(line)]


def _side(line, i):
    d = (line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]).normalized()
    return Vector((-d.y, d.x))


def post_rope(s, x, y, a, h, tint, k):
    m = S("planks", tint)
    s.turned(m, x, y, -0.05, [(0.15, 0), (0.14, h * 0.6), (0.155, h + 0.12), (0.12, h + 0.2), (0, h + 0.21)], 12, RZ(k * 1.3))
    for j in range(4):
        s.ring(S("planks", "c8b088"), x, y, h * 0.72 + 0.045 * j, 0.155, 0.026, RX(HALF), 16)
    s.ring(S("plates", "6c625c"), x, y, 0.12, 0.155, 0.02, RX(HALF), 16)


def rail_rope(s, line, h, tint, k):
    for z, g, r in ((h * 0.9, 0.17, 0.034), (h * 0.45, 0.10, 0.026)):
        s.tube(S("planks", "c8b088"), _sag(line[::3] + [line[-1]], z, g), r, 7)


def post_iron(s, x, y, a, h, tint, k):
    m = S("plates", tint)
    st = S("blocks", "8c8890")
    s.box(st, x, y, -0.05, 0.42, 0.42, h * 0.62, a, 0.03)
    s.box(st, x, y, h * 0.57, 0.5, 0.5, 0.09, a, 0.02)
    s.turned(m, x, y, h * 0.66, [(0.13, 0), (0.09, 0.05), (0.05, 0.12), (0.07, 0.2), (0.04, 0.27), (0, 0.42)], 10)


def rail_iron(s, line, h, tint, k):
    m = S("plates", tint)
    for i in range(3, len(line) - 2, 2):
        p, t = line[i], h * (0.95 if i % 4 == 1 else 0.84)
        s.tube(m, [(p.x, p.y, 0.02), (p.x, p.y, t)], 0.014, 5)
        s.turned(m, p.x, p.y, t, [(0.012, 0), (0.034, 0.03), (0, 0.13)], 5)
        if i % 4 == 3:
            s.ring(m, p.x, p.y, h * 0.46, 0.05, 0.009, RZ(math.atan2((line[i + 1] - p).y, (line[i + 1] - p).x)), 10)
    for z in (0.14, h * 0.62, h * 0.74):
        s.tube(m, _flat(line[::3] + [line[-1]], z), 0.022, 6)


def post_brass(s, x, y, a, h, tint, k):
    m = S("brass", tint)
    s.box(m, x, y, 0, 0.34, 0.34, 0.12, a, 0.02)
    s.turned(m, x, y, 0.12, [(0.13, 0), (0.09, 0.05), (0.07, 0.12), (0.115, h * 0.35), (0.06, h * 0.6), (0.10, h * 0.74), (0.13, h * 0.78), (0.13, h * 0.9), (0.09, h * 0.95), (0, h)], 20)


def rail_brass(s, line, h, tint, k):
    m, dk = S("brass", tint), S("planks", "4c382c")
    for i in range(2, len(line) - 1, 3):
        p = line[i]
        s.turned(m, p.x, p.y, 0.1, [(0.045, 0), (0.026, 0.05), (0.022, h * 0.2), (0.05, h * 0.36), (0.022, h * 0.55), (0.03, h * 0.72), (0.045, h * 0.76)], 9)
    s.tube(m, _flat(line[::3] + [line[-1]], 0.08), 0.05, 7)
    s.tube(dk, _flat(line[::3] + [line[-1]], h * 0.92), 0.062, 9)
    s.tube(m, _flat(line[::3] + [line[-1]], h * 0.84), 0.025, 6)


def post_block(s, x, y, a, h, tint, k):
    m = S("plates", tint)
    s.box(S("concrete", "8c8c84"), x, y, -0.05, 0.46, 0.46, 0.24, a, 0.03)
    s.box(m, x, y, 0.18, 0.15, 0.15, h, a, 0.015)
    for j in range(4):
        s.box(S("plates", "d0a020" if j % 2 else "242420"), x, y, 0.22 + j * 0.13, 0.158, 0.158, 0.125, a, 0)
    s.box(m, x, y, h + 0.16, 0.24, 0.24, 0.05, a, 0.01)


def rail_block(s, line, h, tint, k):
    a, b = line[2], line[-3]
    mid, d = (a + b) / 2, b - a
    t, l = math.atan2(d.y, d.x), d.length
    c = S("concrete", "a0a096")
    if k % 3:                                                                # a road barrier, scuffed, its feet splayed
        q = T(mid.x, mid.y, 0) @ RZ(t)
        prof = [(-0.26, 0), (-0.26, 0.09), (-0.13, 0.24), (-0.09, h * 0.86), (0.09, h * 0.86), (0.13, 0.24), (0.26, 0.09), (0.26, 0)]
        grid(s, c, [[q @ Vector((l * (i / 8 - 0.5), y, z)) for y, z in prof] for i in range(9)])
        for e in (-0.5, 0.5):
            bm = bmesh.new()
            f = bm.faces.new([bm.verts.new((l * e, y, z)) for y, z in (prof if e > 0 else prof[::-1])])
            s.pour(bm, c, q)
        for i in range(int(l / 0.22)):
            if i % 2 == 0:
                slab(s, S("plates", "d0a020"), q, 0.2, 0.19, 0.012, (-l / 2 + 0.15 + 0.22 * i, 0, h * 0.86 + 0.004))
    else:                                                                    # or wire, coiled along the ground
        m = S("plates", "a8a8a0")
        turns = int(l / 0.13)
        pts = [Vector((mid.x, mid.y, 0.3)) + Vector((d.x / l, d.y / l, 0)) * (l * (i / (turns * 9) - 0.5)) + Vector((-d.y / l, d.x / l, 0)) * 0.27 * math.cos(TAU * i / 9) + Vector((0, 0, 0.27 * math.sin(TAU * i / 9))) for i in range(turns * 9)]
        s.tube(m, pts, 0.008, 4)
        for i in range(0, len(pts), 5):
            u = Vector((s.r.uniform(-1, 1), s.r.uniform(-1, 1), s.r.uniform(-1, 1))).normalized() * 0.035
            s.tube(m, [pts[i] - u, pts[i] + u], 0.004, 3)


def post_stone(s, x, y, a, h, tint, k):
    m = S("blocks", tint)
    s.box(m, x, y, -0.05, 0.5, 0.5, h * 0.86, a, 0.04)
    s.box(m, x, y, h * 0.8, 0.62, 0.62, 0.1, a, 0.03)
    s.box(m, x, y, h * 0.9, 0.46, 0.46, 0.1, a, 0.03)


def rail_stone(s, line, h, tint, k):
    m = S("blocks", tint)
    for i in range(3, len(line) - 3, 4):
        p, d = line[i], (line[i + 1] - line[i - 1]).normalized()
        a = math.atan2(d.y, d.x)
        for j in range(2):
            s.box(m, p.x + s.r.uniform(-0.015, 0.015), p.y, 0.24 * j - 0.03, 0.385, 0.3 + s.r.uniform(-0.03, 0.03), 0.235, a + s.r.uniform(-0.03, 0.03), 0.025)
        if s.r.random() < 0.88:
            s.box(m, p.x, p.y, 0.45, 0.42, 0.42, 0.09, a + s.r.uniform(-0.04, 0.04), 0.025)


def post_rock(s, x, y, a, h, tint, k):
    s.rock(S("rock", tint), x, y, -0.2, 0.62, 0.56, h + 0.12, k * 7 + 3, 0.28, 4, a, strata=0.05)


def rail_rock(s, line, h, tint, k):
    m = S("rock", tint)
    for i in range(2, len(line) - 1, 4):
        p, sd = line[i], _side(line, i)
        w = s.r.uniform(0.34, 0.66)
        s.rock(m, p.x + sd.x * s.r.uniform(-0.18, 0.1), p.y + sd.y * s.r.uniform(-0.18, 0.1), -0.12, w * 1.15, w, w * s.r.uniform(0.7, 1.15), k * 31 + i, 0.32, 4, s.r.uniform(0, 3))


def post_log(s, x, y, a, h, tint, k):
    m = S("planks", tint)
    s.turned(m, x, y, -0.1, [(0.30, 0), (0.20, 0.16), (0.17, h * 0.5), (0.19, h * 0.75), (0.17, h * 0.8), (0, h * 0.78)], 11, RZ(k))
    for j in range(4):
        t = TAU * j / 4 + k
        root(s, m, [(x + 0.12 * math.cos(t), y + 0.12 * math.sin(t), 0.25), (x + 0.36 * math.cos(t), y + 0.36 * math.sin(t), 0.06), (x + 0.7 * math.cos(t + 0.3), y + 0.7 * math.sin(t + 0.3), -0.03)], 0.09, 3)


def rail_log(s, line, h, tint, k):
    m = S("planks", tint)
    ph = k * 2.1
    for r, up, w in ((0.17, 0.20, 0.13), (0.085, 0.38, 0.22), (0.06, 0.12, 0.27)):
        pts = []
        for i in list(range(0, len(line) - 1, 3)) + [len(line) - 1]:
            sd = _side(line, i) * w * math.sin(i * 0.33 + ph + r * 30)
            pts.append(Vector((line[i].x + sd.x, line[i].y + sd.y, up + 0.13 * math.sin(i * 0.41 + ph * 1.7 + r * 9))))
        s.tube(m, pts, r, 9, len(pts) * 3)
    leaves(s, [(p.x + s.r.uniform(-0.3, 0.3), p.y + s.r.uniform(-0.3, 0.3)) for p in line for _ in range(3)], ["4c8058", "3c6c50", "6c9058"], 0.055, 0.26)


def post_pipe(s, x, y, a, h, tint, k):
    m = S("plates", tint)
    s.turned(m, x, y, 0, [(0.24, 0), (0.24, 0.05), (0.13, 0.07), (0.12, h * 0.8), (0.18, h * 0.82), (0.18, h * 0.93), (0, h * 0.94)], 18)
    for j in range(6):
        t = TAU * j / 6
        s.turned(S("plates", "c8c8c4"), x + 0.19 * math.cos(t), y + 0.19 * math.sin(t), 0.05, [(0.022, 0), (0.022, 0.025), (0, 0.03)], 6, None, False)
    if k % 2 == 0:                                                           # a valve
        q = T(x, y, h * 0.99)
        s.ring(S("plates", "c03020"), x, y, h + 0.02, 0.15, 0.018, RX(HALF), 20)
        for j in range(3):
            slab(s, S("plates", "c03020"), q @ RZ(TAU * j / 6), 0.29, 0.02, 0.014, (0, 0, 0.03))


def rail_pipe(s, line, h, tint, k):
    m = S("plates", tint)
    pts = line[::3] + [line[-1]]
    s.tube(m, _flat(pts, h * 0.66), 0.075, 10)
    s.tube(S("plates", "707c78"), _flat(pts, h * 0.36), 0.05, 9)
    s.tube(Glow("40ffa0", 1.8), _flat(pts, 0.06), 0.022, 6)
    for i in range(4, len(line) - 3, 6):
        p, d = line[i], (line[i + 1] - line[i - 1]).normalized()
        s.ring(m, p.x, p.y, h * 0.66, 0.085, 0.02, RZ(math.atan2(d.y, d.x) + HALF), 14)


def post_kerb(s, x, y, a, h, tint, k):
    m = S("plates", tint)
    s.turned(m, x, y, 0, [(0.17, 0), (0.15, 0.08), (0.085, 0.13), (0.075, h * 0.8), (0.12, h * 0.84), (0.12, h * 0.92), (0.06, h), (0, h * 1.01)], 14)
    s.ring(S("plaster", "d8d0c0"), x, y, h * 0.62, 0.08, 0.02, RX(HALF), 14)


def rail_kerb(s, line, h, tint, k):
    m = S("concrete", "8c8c94")
    for i in range(3, len(line) - 3, 7):
        j = min(i + 6, len(line) - 3)
        a, b = line[i], line[j]
        if (b - a).length < 0.2:
            continue
        s.box(m, (a.x + b.x) / 2, (a.y + b.y) / 2, -0.05, (b - a).length * 0.97, 0.3, 0.2, math.atan2((b - a).y, (b - a).x), 0.025)
    chain(s, (line[0].x, line[0].y, h * 0.86), (line[-1].x, line[-1].y, h * 0.86), 0.2, S("plates", "84848c"), 1.3)
    s.neon(["ff40b0", "30c8ff", "a050ff"][k % 3], [(p.x, p.y, 0.17) for p in line[2:-2:3]], 0.018, holder=False)


def post_cage(s, x, y, a, h, tint, k):
    m = S("plates", tint)
    s.tube(m, [(x, y, 0), (x, y, h + 0.3)], 0.055, 10)
    s.box(m, x, y, 0, 0.26, 0.26, 0.05, a, 0.01)
    s.tube(S("canvas", "8c2820" if k % 2 else "c8bca0"), [(x, y, h * 0.5), (x, y, h * 0.95)], 0.10, 12)


def rail_cage(s, line, h, tint, k):
    m = S("plates", tint)
    n = len(line) - 1
    for i in range(0, n, 2):                                                 # wire netting
        for sg in (-1, 1):
            p, q = line[i], line[min(n, max(0, i + 5 * sg))]
            s.tube(m, [(p.x, p.y, 0.08 if sg > 0 else 0.08), (q.x, q.y, 0.62)], 0.006, 3)
    for z, r in ((h * 0.98, 0.032), (0.64, 0.02), (0.08, 0.02)):
        s.tube(m, _flat(line[::3] + [line[-1]], z), r, 7)
    s.tube(S("canvas", "8c2820"), _flat(line[::3] + [line[-1]], h * 1.18), 0.045, 8)


POSTS = {k[5:]: v for k, v in list(globals().items()) if k.startswith("post_")}
RAILS = {k[5:]: v for k, v in list(globals().items()) if k.startswith("rail_")}


def light_lantern(s, x, y, h, c, k):
    ir = S("plates", "3c3834")
    z = h + 0.2
    s.turned(ir, x, y, z, [(0, 0), (0.13, 0), (0.13, 0.03), (0, 0.03)], 8, None, False)
    s.turned(Glow(c, 2.4), x, y, z + 0.03, [(0.07, 0), (0.095, 0.1), (0.07, 0.24)], 10)
    s.turned(ir, x, y, z + 0.26, [(0.15, 0), (0.11, 0.05), (0.03, 0.12), (0, 0.13)], 8, None, False)
    for j in range(4):
        t = TAU * j / 4 + 0.4
        s.tube(ir, [(x + 0.11 * math.cos(t), y + 0.11 * math.sin(t), z), (x + 0.11 * math.cos(t), y + 0.11 * math.sin(t), z + 0.28)], 0.009, 4)
    s.ring(ir, x, y, z + 0.44, 0.05, 0.01, None, 14)


def light_brazier(s, x, y, h, c, k):
    m = S("plates", "4c423c")
    z = h * 0.98
    s.turned(m, x, y, z, [(0.05, 0), (0.12, 0.06), (0.23, 0.17), (0.25, 0.19), (0.21, 0.19), (0.08, 0.10), (0, 0.10)], 14)
    for j in range(7):
        t = TAU * j / 7
        s.turned(m, x + 0.235 * math.cos(t), y + 0.235 * math.sin(t), z + 0.17, [(0.018, 0), (0, 0.10)], 5)
    with s.moving("flame", 1.0 + 0.13 * (k % 5), x, y, z + 0.13):
        for j in range(5):
            t = TAU * j / 5 + k
            r = 0.10 if j else 0
            s.turned(Glow(c, 2.6), r * math.cos(t), r * math.sin(t), 0, [(0, 0), (0.065, 0.05), (0.05, 0.15), (0.02, 0.27), (0, 0.36 + 0.08 * (j % 2) + (0.12 if not j else 0))], 8)


def light_crystal(s, x, y, h, c, k):
    for j in range(5):
        t = TAU * j / 5 + k
        o = Vector((x + 0.06 * math.cos(t), y + 0.06 * math.sin(t), h * 0.85))
        l = s.r.uniform(0.22, 0.42) if j else 0.6
        s.tube(Glow(c, 1.5), [o, o + Vector((0.12 * math.cos(t), 0.12 * math.sin(t), l * 0.75)), o + Vector((0.17 * math.cos(t), 0.17 * math.sin(t), l))], [0.045, 0.05, 0.002], 6)


def light_flood(s, x, y, h, c, k):
    m = S("plates", "4c5044")
    s.tube(m, [(x, y, h * 0.9), (x, y, h + 0.6)], 0.035, 8)
    a = math.atan2(1.2 - y, -x)
    for j in (-1, 1):
        q = T(x, y, h + 0.62) @ RZ(a) @ T(0.06, 0.17 * j, 0) @ RY(0.5)
        slab(s, m, q, 0.14, 0.28, 0.24)
        slab(s, Glow(c, 2.6), q, 0.01, 0.24, 0.20, (0.076, 0, 0))
        for e in (-0.06, 0.06):
            slab(s, m, q, 0.02, 0.27, 0.012, (0.085, 0, e))


def light_globe(s, x, y, h, c, k):
    z = h + 0.12
    s.turned(Glow(c, 1.9), x, y, z, [(0.05, 0), (0.12, 0.04), (0.15, 0.13), (0.12, 0.22), (0.04, 0.27)], 18)
    s.turned(S("brass", "c0a878"), x, y, z + 0.26, [(0.06, 0), (0.05, 0.03), (0.015, 0.06), (0, 0.11)], 10)
    for j in range(4):
        t = TAU * j / 4
        s.tube(S("brass", "c0a878"), [(x + 0.06 * math.cos(t), y + 0.06 * math.sin(t), z), (x + 0.16 * math.cos(t), y + 0.16 * math.sin(t), z + 0.13), (x + 0.05 * math.cos(t), y + 0.05 * math.sin(t), z + 0.27)], 0.008, 4, 9)


def light_beacon(s, x, y, h, c, k):
    s.turned(S("plates", "3c4040"), x, y, h * 0.93, [(0.11, 0), (0.11, 0.05), (0, 0.05)], 14)
    s.turned(Glow(c, 2.6), x, y, h * 0.93 + 0.05, [(0.085, 0), (0.085, 0.12), (0.05, 0.17), (0, 0.18)], 14)


LIGHTS = {k[6:]: v for k, v in list(globals().items()) if k.startswith("light_")}


# What the band outside is filled with: [how much room it takes, what makes it]
def _rnd(s, *a):
    return s.r.uniform(*a)


def i_rock(tint, a=0.35, b=0.9):
    return lambda s, x, y: s.rock(S("rock", tint), x, y, -0.14, _rnd(s, a, b) * 1.2, _rnd(s, a, b), _rnd(s, a, b) * 0.9, int(x * 90), 0.32, 4, x * 3, strata=0.06)


def i_moss(tint="7c9450", k=0.6):
    return lambda s, x, y: s.rock(S("grass", tint), x, y, -0.08, k * _rnd(s, 0.7, 1.4), k * _rnd(s, 0.7, 1.4), k * 0.45, int(x * 70), 0.3, 3, y, True)


def i_grass(tint, h=0.35, n=7):
    return lambda s, x, y: grass(s, S("grass", tint), [(x + _rnd(s, -0.16, 0.16), y + _rnd(s, -0.16, 0.16), 0) for _ in range(n)], h, 9, 0.13)


def i_crate(tint="a08468", a=0.4, b=0.75):
    def make(s, x, y):
        k, t = _rnd(s, a, b), _rnd(s, 0, 3)
        s.crate(x, y, 0, k, t, tint)
        if s.r.random() < 0.45:
            s.crate(x + 0.05, y, k, k * 0.72, t + 0.5, tint)
    return make


def i_cask(tint="8a6448"):
    def make(s, x, y):
        k = _rnd(s, 0.7, 1.0)
        s.turned(S("planks", tint), x, y, 0, [(0, 0), (0.25 * k, 0), (0.33 * k, 0.24 * k), (0.35 * k, 0.42 * k), (0.33 * k, 0.6 * k), (0.25 * k, 0.84 * k), (0.23 * k, 0.8 * k), (0, 0.8 * k)], 18)
        for z, r in ((0.10, 0.305), (0.32, 0.355), (0.56, 0.35), (0.74, 0.305)):
            s.ring(S("plates", "544c48"), x, y, z * k, r * k, 0.016, RX(HALF), 20)
    return make


def i_junk(s, x, y):
    ru = S("plates", s.r.choice(["a05c38", "7c7470", "6a7a80", "8a4a34"]))
    w = s.r.random()
    if w < 0.35:
        s.gear(ru, x, y, 0.08, _rnd(s, 0.16, 0.34), 0.07, 16, RX(HALF + _rnd(s, -0.3, 0.3)))
    elif w < 0.6:
        s.box(ru, x, y, 0, _rnd(s, 0.3, 0.7), _rnd(s, 0.2, 0.5), _rnd(s, 0.15, 0.5), x * 5, 0.03, tilt=_rnd(s, -0.2, 0.2))
    elif w < 0.8:
        s.tube(ru, [(x - 0.4, y, 0.06), (x + 0.1, y + 0.2, 0.2), (x + 0.45, y + 0.1, 0.08)], 0.06, 10)
    else:
        s.ring(S("concrete", "2c2c30"), x, y, 0.11, 0.27, 0.11, RX(HALF + _rnd(s, -0.3, 0.3)), 20)


def i_bones(s, x, y):
    bones(s, [(x + _rnd(s, -0.2, 0.2), y + _rnd(s, -0.2, 0.2)) for _ in range(5)])
    skull(s, x, y, 0.02, _rnd(s, -1, 1), _rnd(s, 1.1, 1.6))


def i_candles(colour="ffb060"):
    return lambda s, x, y: candles(s, x, y, 8, colour)


def i_shroom(s, x, y):
    for j in range(s.r.randint(2, 5)):
        c, d = s.r.choice([("60f0f0", "1c88c8"), ("e080ff", "8030d0"), ("ff80d0", "b02c90"), ("8090ff", "3c3cd0")])
        shroom(s, x + _rnd(s, -0.25, 0.25), y + _rnd(s, -0.25, 0.25), _rnd(s, 0.18, 0.7), _rnd(s, 0.10, 0.27), c, d, j)


def i_fern(tint):
    return lambda s, x, y: fern(s, x, y, _rnd(s, 0.6, 1.2), tint)


HEART = [(0, -0.62), (0.34, -0.22), (0.56, 0.10), (0.52, 0.38), (0.30, 0.50), (0.10, 0.42), (0, 0.26), (-0.10, 0.42), (-0.30, 0.50), (-0.52, 0.38), (-0.56, 0.10), (-0.34, -0.22)]
SPADE = [(0, 0.62)] + [(x, -y - 0.05) for x, y in HEART[1:6]] + [(0.05, -0.36), (0.18, -0.64), (-0.18, -0.64), (-0.05, -0.36)] + [(x, -y - 0.05) for x, y in HEART[7:]]
DIAMOND = [(0, -0.62), (0.4, 0), (0, 0.62), (-0.4, 0)]
CHIPS = {"c02828": "e8dcc0", "28407a": "e8dcc0", "d8d0c0": "a82430", "20202a": "e0b850", "2a7a48": "e8dcc0", "c09a30": "2a1c20"}       # (each, and what its marks are)


def chip(s, x, y, z, r, h, colour, turn=0.0, top=False):
    """A casino chip: stripes over its edge, a ring inside them, a suit on the one on top."""
    m, mark = S("plaster", colour), S("plaster", CHIPS[colour])
    s.turned(m, x, y, z, [(0, 0), (0.95 * r, 0), (r, 0.18 * h), (r, 0.82 * h), (0.95 * r, h), (0, h)], 30, None, False)
    for e in range(8):
        a = TAU * e / 8 + turn
        way = [(math.cos(a + d), math.sin(a + d)) for d in (-0.17, 0.0, 0.17)]
        rows = [(0.955 * r, h + 0.0012), (r + 0.0012, 0.82 * h), (r + 0.0012, 0.18 * h)]
        if top:
            rows.insert(0, (0.74 * r, h + 0.0012))
        grid(s, mark, [[(x + k * c, y + k * d, z + zz) for c, d in way] for k, zz in rows], False)
    if top:
        for r0, r1 in ((0.60, 0.66),):
            grid(s, mark, [[(x + k * r * math.cos(TAU * i / 30), y + k * r * math.sin(TAU * i / 30), z + h + 0.0012) for i in range(31)] for k in (r1, r0)], False)
        b, k = bmesh.new(), 0.62 * r
        c, d = math.cos(turn), math.sin(turn)
        suit = (HEART, SPADE, DIAMOND)[int(abs(x * 7 + y * 5)) % 3]
        f = b.faces.new([b.verts.new((x + k * (p * c - q * d), y + k * (p * d + q * c), z + h + 0.0012)) for p, q in suit])
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
        s.pour(b, mark)


def i_chips(s, x, y):
    ch = list(CHIPS)
    for i in range(s.r.randint(3, 6)):
        px, py, m = x + _rnd(s, -0.3, 0.3), y + _rnd(s, -0.3, 0.3), s.r.choice(ch)
        n = s.r.randint(1, 8)
        for j in range(n):
            chip(s, px + _rnd(s, -0.01, 0.01), py, 0.052 * j, 0.16, 0.049, m, j + 7 * px, j == n - 1)


def i_cards(s, x, y):
    for i in range(s.r.randint(3, 6)):
        q = T(x + 0.10 * i, y + _rnd(s, -0.08, 0.08), 0.02 + 0.012 * i) @ RZ(_rnd(s, -0.5, 0.5))
        back = s.r.random() < 0.4
        slab(s, S("plaster", "d8d0bc"), q, 0.36, 0.52, 0.008)
        if back:
            slab(s, S("canvas", "a02430"), q, 0.31, 0.47, 0.012)
        else:
            text(s, S("plaster", s.r.choice(["c02030", "18181c"])), s.r.choice(["A", "K", "Q", "J", "10", "7"]), q @ T(0, 0, 0.006) @ RX(-HALF), 0.26, 0.004)


def i_glass(s, x, y):
    s.turned(paint("Glass|c0c8d0"), x, y, 0, [(0, 0.02), (0.13, 0.02), (0.15, 0.34)], 16)
    s.turned(Glow("c06a18", 0.6, "tank"), x, y, 0.03, [(0, 0), (0.12, 0), (0.135, 0.15), (0, 0.15)], 16)
    for j in range(2):
        s.box(paint("Glass|c0e0f0"), x + _rnd(s, -0.05, 0.05), y, 0.13 + 0.06 * j, 0.09, 0.09, 0.09, j, 0)


def i_stone(tint="98a0ac"):
    def make(s, x, y):
        h, a = _rnd(s, 0.5, 1.0), _rnd(s, -0.3, 0.3)
        q = T(x, y, -0.05) @ RZ(a) @ RY(_rnd(s, -0.18, 0.18))
        m = S("blocks", tint)
        if s.r.random() < 0.4:
            slab(s, m, q, 0.13, 0.13, h * 1.2, (0, 0, h * 0.6))
            slab(s, m, q, 0.5, 0.13, 0.13, (0, 0, h * 0.85))
        else:
            slab(s, m, q, 0.5, 0.14, h * 0.8, (0, 0, h * 0.4))
            s.turned(m, 0, 0, 0, [(0, -0.07), (0.25, -0.07), (0.25, 0.07), (0, 0.07)], 20, q @ T(0, 0, h * 0.8) @ RX(HALF), False)
        s.rock(S("soil", "6c7068"), x, y - 0.45, -0.12, 0.6, 0.8, 0.26, int(x * 9), 0.2, 3, 0, True)
    return make


def i_books(s, x, y):
    for j in range(s.r.randint(2, 7)):
        s.box(S("canvas", s.r.choice(["6a2c2c", "2c3c6a", "6a5a30", "2c5a44", "5a3c6a"])), x + _rnd(s, -0.04, 0.04), y, 0.075 * j, 0.36, 0.27, 0.066, _rnd(s, -0.5, 0.5), 0.006)


def i_gears(s, x, y):
    for j in range(s.r.randint(2, 5)):
        s.gear(S("brass", s.r.choice(["c0a880", "a88858", "d0b888"])), x + _rnd(s, -0.22, 0.22), y + _rnd(s, -0.22, 0.22), 0.03 + 0.045 * j, _rnd(s, 0.10, 0.34), 0.04, s.r.randint(12, 22), RX(HALF + _rnd(s, -0.12, 0.12)))


def i_ice(s, x, y):
    for j in range(5):
        a, h = _rnd(s, 0, TAU), _rnd(s, 0.25, 0.95)
        o = Vector((x + 0.15 * math.cos(a), y + 0.15 * math.sin(a), -0.05))
        s.tube(S("ice", "a8d0e8"), [o, o + Vector((0.3 * h * math.cos(a), 0.3 * h * math.sin(a), h))], [0.10 * h ** 0.5, 0.003], 6)


def i_snow(s, x, y):
    s.rock(S("snow", "c8d4e0"), x, y, -0.2, _rnd(s, 0.8, 1.6), _rnd(s, 0.7, 1.2), _rnd(s, 0.4, 0.8), int(x * 50), 0.25, 4, x, True)


def i_pine(s, x, y):
    h = _rnd(s, 0.9, 1.7)
    s.tube(S("planks", "5c4a40"), [(x, y, 0), (x, y, h)], [0.05, 0.01], 6)
    for j in range(7):
        t = j / 7
        r = (1 - t) * 0.42 * h * 0.8 + 0.04
        for e in range(9):
            a = TAU * e / 9 + j
            for m, z in ((S("grass", "4c6c58"), 0), (S("snow", "d0dce8"), 0.025)):
                o = Vector((x, y, h * (0.18 + 0.8 * t) + z))
                s.tube(m, [o, o + Vector((r * math.cos(a), r * math.sin(a), -0.16 * r - 0.03))], [0.035, 0.012 if z else 0.02], 4)


def i_basalt(s, x, y):
    for j in range(5):
        a = TAU * j / 5
        h = _rnd(s, 0.2, 0.9)
        s.turned(S("rock", s.r.choice(["5c5050", "4c4444", "6c5c58"])), x + 0.24 * math.cos(a), y + 0.24 * math.sin(a), -0.1, [(0.17, 0), (0.165, h), (0.14, h + 0.03), (0, h + 0.03)], 6, RZ(0.3), False)


def i_ember(s, x, y):
    f = [(x + 0.3 * math.cos(TAU * i / 9) * _rnd(s, 0.6, 1.2), y + 0.24 * math.sin(TAU * i / 9) * _rnd(s, 0.6, 1.2)) for i in range(9)]
    bm = s.mesh(Glow("ff6a18", 1.9, "lava"))
    bm.faces.new([bm.verts.new((*p, 0.03)) for p in f])
    for p in f:
        s.rock(S("rock", "4c4040"), *p, -0.04, 0.2, 0.18, 0.18, int(p[0] * 80), 0.35, 3, p[1])


def i_shard(s, x, y):
    for j in range(s.r.randint(1, 3)):
        h = _rnd(s, 0.35, 1.1)
        q = T(x + 0.2 * j, y, -0.05) @ RZ(_rnd(s, 0, 3)) @ RY(_rnd(s, -0.4, 0.4))
        pts = [(-0.2 * h, 0), (0.22 * h, 0), (0.28 * h, 0.5 * h), (0.02 * h, h), (-0.24 * h, 0.55 * h)]
        for yy in (-0.015, 0.015):
            bm = bmesh.new()
            bm.faces.new([bm.verts.new((px, yy, pz)) for px, pz in (pts if yy < 0 else pts[::-1])])
            s.pour(bm, Glow("5c30c0", 0.6, "mirror"), q)
        s.tube(Glow("e0b0ff", 2.0), [q @ Vector((px, 0, pz)) for px, pz in pts + pts[:1]], 0.008, 4)


def i_box(s, x, y):
    m = S("plates", s.r.choice(["707c84", "5c666c", "88949c"]))
    w, d, h = _rnd(s, 0.4, 0.8), _rnd(s, 0.35, 0.6), _rnd(s, 0.35, 1.0)
    a = s.r.choice([0, HALF]) + _rnd(s, -0.1, 0.1)
    s.box(m, x, y, 0, w, d, h, a, 0.03)
    q = T(x, y, 0) @ RZ(a)
    for j in range(3):
        slab(s, S("plates", "3c4448"), q, w * 0.7, 0.012, 0.02, (0, -d / 2 - 0.004, h * (0.25 + 0.12 * j)))
    for j in range(3):
        slab(s, Glow(s.r.choice(["40ffa0", "ff5030", "ffc040"]), 2.4), q, 0.035, 0.012, 0.035, (-w * 0.3 + 0.08 * j, -d / 2 - 0.008, h * 0.78))
    s.tube(S("plaster", "20242a"), [q @ Vector((0, d / 2, 0.2)), q @ Vector((0.3, d / 2 + 0.3, 0.03)), q @ Vector((0.7, d / 2 + 0.2, 0.03))], 0.025, 6)


def i_coil(s, x, y):
    coil(s, x, y, _rnd(s, 0.2, 0.32), 4)


def i_drum(s, x, y):
    drum(s, x, y, _rnd(s, 0.7, 0.85))


def i_bags(s, x, y):
    bags(s, [(x, y), (x + 0.25, y + 0.15)])


def i_carton(s, x, y):
    cartons(s, [(x, y)])


def i_sack(tint="a08c68"):
    return lambda s, x, y: sacks(s, [(x, y), (x + 0.2, y + 0.12, 0.26)], tint)


def i_tyre(s, x, y):
    tyres(s, x, y, s.r.randint(1, 3))


def i_bottles(s, x, y):
    for _ in range(4):
        bottle(s, x + _rnd(s, -0.18, 0.18), y + _rnd(s, -0.18, 0.18), 0, s.r.choice(["3c7a4c", "8a5a28", "a8b8c0"]))


def i_pot(s, x, y):
    k = _rnd(s, 0.7, 1.2)
    s.turned(S("brick", s.r.choice(["c87850", "b06040", "d8a070"])), x, y, -0.02, [(r * k, z * k) for r, z in ((0, 0), (0.14, 0), (0.27, 0.15), (0.28, 0.28), (0.14, 0.44), (0.12, 0.5), (0.17, 0.55), (0.14, 0.55), (0.09, 0.46))], 18)


def i_bamboo(s, x, y):
    for j in range(5):
        px, py, h, l = x + _rnd(s, -0.2, 0.2), y + _rnd(s, -0.2, 0.2), _rnd(s, 0.9, 1.9), _rnd(s, -0.2, 0.2)
        s.tube(S("grass", "a0b860"), [(px, py, 0), (px + l * 0.4, py, h * 0.5), (px + l, py, h)], 0.03, 6)
        leaves(s, [(px + l + _rnd(s, -0.3, 0.3), py + _rnd(s, -0.3, 0.3)) for _ in range(8)], ["88a850", "a0b860", "708c44"], 0.13, h * 0.85)


def i_blossom(s, x, y):
    m = S("planks", "5c4840")
    for j in range(4):
        a, h = _rnd(s, 0, TAU), _rnd(s, 0.5, 1.1)
        p = Vector((x + 0.45 * math.cos(a), y + 0.45 * math.sin(a), h))
        s.tube(m, [(x, y, 0), (x + 0.15 * math.cos(a), y + 0.15 * math.sin(a), h * 0.6), p], [0.045, 0.03, 0.01], 6)
        for e in range(3):
            leaves(s, [(p.x + _rnd(s, -0.26, 0.26), p.y + _rnd(s, -0.26, 0.26)) for _ in range(9)], ["f0a0b8", "f8c8d4", "e880a8"], 0.075, p.z - 0.12 + 0.12 * e)


FRAMES = {
    "alley": dict(rx=4.55, rail="kerb", tint="5c5c68", lamp="beacon", colour="b050ff", touch="sparks", items=[(0.42, i_crate("8c7c6c")), (0.36, i_bags), (0.32, i_drum), (0.34, i_carton), (0.30, i_tyre), (0.22, i_junk), (0.16, i_bottles)]),
    "rooftop": dict(rail="kerb", tint="4c4c60", lamp="beacon", colour="40a0ff", touch="sparks", plain=0.9, items=[(0.45, i_box), (0.40, i_crate("8a8078")), (0.3, i_junk), (0.28, i_carton), (0.2, i_bottles)]),
    "base": dict(rail="block", tint="6c7458", lamp="flood", colour="ffe0a0", power=80, touch="lamp", items=[(0.45, i_crate("7c8860")), (0.40, i_crate("4c5438")), (0.36, i_sack("68604c")), (0.3, i_tyre), (0.45, i_box), (0.2, i_grass("90a060")), (0.22, i_junk)]),
    "junkyard": dict(rail="block", tint="8a6450", lamp="brazier", colour="ff8a30", touch="fire", items=[(0.3, i_junk), (0.34, i_tyre), (0.34, i_drum), (0.24, i_junk), (0.4, i_crate("9a7a60")), (0.22, i_junk), (0.2, i_grass("b0a060"))]),
    "docks": dict(rail="rope", tint="7c6454", lamp="lantern", colour="ffa848", power=80, touch="lamp", items=[(0.36, i_cask()), (0.42, i_crate("9a8064")), (0.34, i_sack("7c6444")), (0.36, i_coil), (0.3, i_cask("6c5444")), (0.16, i_bottles)]),
    "crypt": dict(rail="stone", tint="8c80a4", lamp="brazier", colour="b040ff", touch="fire", items=[(0.5, i_stone("8c80a0")), (0.36, i_bones), (0.26, i_candles("ffb060")), (0.36, i_rock("6c6480", 0.3, 0.6)), (0.24, i_candles("d070ff")), (0.3, i_bones)]),
    "graveyard": dict(rail="iron", tint="50545e", lamp="lantern", colour="ffa040", power=80, touch="lamp", items=[(0.44, i_stone()), (0.3, i_rock("7c8490", 0.3, 0.6)), (0.42, i_stone("848c98")), (0.24, i_candles()), (0.18, i_grass("6c8070", 0.45)), (0.34, i_bones), (0.16, i_grass("7c8c78", 0.35))]),
    "clocktower": dict(rail="brass", tint="c8a870", lamp="globe", colour="ffb850", touch="lamp", items=[(0.4, i_gears), (0.42, i_crate("8c7050")), (0.34, i_gears), (0.3, i_books), (0.3, i_gears), (0.24, i_gears)]),
    "observatory": dict(rail="brass", tint="d0b078", lamp="globe", colour="ffc070", touch="lamp", items=[(0.34, i_books), (0.3, i_books), (0.24, i_books), (0.34, i_gears), (0.4, i_crate("6c4c3c")), (0.28, i_books)]),
    "casino": dict(rail="brass", tint="e0b860", lamp="globe", colour="ffd080", touch="lamp", items=[(0.42, i_chips), (0.36, i_cards), (0.22, i_glass), (0.4, i_chips), (0.34, i_cards), (0.36, i_chips), (0.2, i_glass)]),
    "frozen": dict(rail="rope", tint="8a7260", lamp="lantern", colour="ffa850", power=80, touch="lamp", items=[(0.55, i_snow), (0.45, i_pine), (0.4, i_snow), (0.3, i_ice), (0.4, i_pine), (0.4, i_crate("8a7058")), (0.3, i_snow), (0.24, i_ice)]),
    "pit": dict(rail="cage", tint="6c6864", lamp="brazier", colour="ffa040", touch="fire", items=[(0.36, i_sack("a0907c")), (0.4, i_crate("8a6a4c")), (0.34, i_cask()), (0.16, i_bottles), (0.34, i_drum), (0.2, i_bottles)]),
    "koi": dict(rail="rock", tint="8c948c", lamp="lantern", colour="ffb860", touch="lamp", items=[(0.5, i_rock("8c948c")), (0.4, i_blossom), (0.36, i_bamboo), (0.4, i_moss()), (0.3, i_fern("7c9c58")), (0.2, i_grass("90a860")), (0.36, i_blossom), (0.3, i_moss("90a860", 0.4))]),
    "lab": dict(rail="pipe", tint="98a4a4", lamp="beacon", colour="40ff98", touch="steam", items=[(0.48, i_box), (0.34, i_drum), (0.42, i_box), (0.4, i_crate("6c7c80")), (0.36, i_box), (0.2, i_junk)]),
    "mirror": dict(rail="rock", tint="6c5490", lamp="crystal", colour="c060ff", touch="shard", items=[(0.45, i_rock("5c4480")), (0.4, i_shard), (0.3, i_shard), (0.34, i_rock("6c5490", 0.3, 0.6)), (0.26, i_shard)]),
    "caldera": dict(rail="rock", tint="5c4c48", lamp="brazier", colour="ff7020", power=90, touch="fire", items=[(0.42, i_basalt), (0.5, i_rock("5c4c48")), (0.36, i_ember), (0.36, i_basalt), (0.3, i_rock("4c4040", 0.3, 0.6)), (0.34, i_ember), (0.3, i_bones)]),
    "canyon": dict(rail="rope", tint="a07c5c", lamp="lantern", colour="ffa040", touch="lamp", items=[(0.5, i_rock("d08a5c")), (0.32, i_pot), (0.4, i_crate("b08c64")), (0.18, i_grass("c8a860", 0.4)), (0.36, i_rock("c07c50", 0.3, 0.6)), (0.34, i_cask("a07850")), (0.3, i_bones), (0.16, i_grass("a89858", 0.45))]),
    "grove": dict(rail="log", tint="5c4840", lamp="lantern", colour="ffa848", touch="lamp", n=420, items=[(0.36, i_shroom), (0.4, i_rock("6c7c84")), (0.32, i_fern("4c7858")), (0.34, i_moss("5c8c60")), (0.28, i_shroom), (0.26, i_fern("5c8450")), (0.22, i_shroom), (0.2, i_grass("5c8c70", 0.4))]),
}


# ── On the ground ────────────────────────────────────────────────────────────

class Floor:
    """Lies things on a floor that isn't flat."""

    def __init__(self, s, *ms):
        self.s, self.trees = s, [BVHTree.FromBMesh(s.under[m.name]) for m in ms if m.name in s.under]

    def z(self, x, y):
        best = None
        for t in self.trees:
            hit = t.ray_cast(Vector((x, y, 1.2)), Vector((0, 0, -1)), 3.0)[0]
            if hit and (best is None or hit.z > best):
                best = hit.z
        return best if best is not None else 0.0

    def clear(self, m, pts):
        """Is this paint (or light) under the cards? That's left off: nothing there may pull the eye from them."""
        k = m.name.split("|")
        if k[0] == "S" and k[1] in ("ice", "grass", "canvas"):
            return False
        return sum(math.hypot(p[0] - TABLE[0], (p[1] - TABLE[1]) * 1.1) < 4.6 for p in pts) > len(pts) * 0.4

    def band(self, m, pts, w, up=0.012, close=False, fine=0.25, worn=0.0):
        """A stripe. worn: how much of it has gone."""
        if self.clear(m, pts):
            return
        pts = [Vector((p[0], p[1])) for p in pts] + ([Vector((pts[0][0], pts[0][1]))] if close else [])
        line = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            n = max(1, int((b - a).length / fine))
            line += [a.lerp(b, i / n) for i in range(1, n + 1)]
        rows = []
        for i, p in enumerate(line):
            a, b = line[i - 1] if i else (line[-2] if close else p), line[i + 1] if i < len(line) - 1 else (line[1] if close else p)
            d = (b - a).normalized() if (b - a).length else Vector((1, 0))
            n = Vector((-d.y, d.x))
            k = w / 2 * (1.0 - worn * 0.7 * max(0, noise.noise(Vector((p.x * 2.1, p.y * 2.1, 3.0)))))
            rows.append([Vector((*(p + n * k * e), self.z(*(p + n * k * e)) + up)) for e in (-1, 1)])
        mesh = self.s.mesh(m)
        for i, (p, q) in enumerate(zip(rows, rows[1:])):
            if worn and noise.noise(Vector((*line[i] * 3.7, 8.0))) > 0.75 - worn:
                continue
            mesh.faces.new([mesh.verts.new(v) for v in (p[0], q[0], q[1], p[1])])

    def ring(self, m, r, w, at=TABLE, a0=0.0, a1=TAU, up=0.012, worn=0.0, n=0):
        n = n or max(12, int(r * (a1 - a0) / 0.16))
        self.band(m, [(at[0] + r * math.cos(a0 + (a1 - a0) * i / n), at[1] + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)], w, up, False, 9, worn)

    def shape(self, m, pts, up=0.012, at=TABLE, turn=0.0, k=1.0):
        """A flat piece with these corners (a star, a leaf: any outline), cut fine enough to follow the ground."""
        if self.clear(m, [at]):
            return
        b = bmesh.new()
        c, s_ = math.cos(turn) * k, math.sin(turn) * k
        b.faces.new([b.verts.new((at[0] + x * c - y * s_, at[1] + x * s_ + y * c, 0)) for x, y in pts])
        bmesh.ops.triangulate(b, faces=b.faces[:])
        for _ in range(4):
            long = [e for e in b.edges if e.calc_length() > 0.4]
            if not long:
                break
            bmesh.ops.subdivide_edges(b, edges=long, cuts=1)
            bmesh.ops.triangulate(b, faces=[f for f in b.faces if len(f.verts) > 3])
        for v in b.verts:
            v.co.z = self.z(v.co.x, v.co.y) + up
        for f in b.faces:
            if f.normal.z < 0:
                f.normal_flip()
        import bpy
        me = bpy.data.meshes.new("t")
        b.to_mesh(me)
        b.free()
        self.s.mesh(m).from_mesh(me)
        bpy.data.meshes.remove(me)

    def words(self, m, line, x, y, size, turn=0.0, fit=None):
        if self.clear(m, [(x, y)]):
            return
        text(self.s, m, line, T(x, y, self.z(x, y) + 0.016) @ RZ(turn) @ RX(-HALF), size, 0.004, fit)


def star(n, r0, r1, turn=HALF):
    return [((r0 if i % 2 == 0 else r1) * math.cos(turn + math.pi * i / n), (r0 if i % 2 == 0 else r1) * math.sin(turn + math.pi * i / n)) for i in range(n * 2)]


def fork(s, x, y, a, l, n=4):
    """A crack: a jagged way across the floor, with branches."""
    out, p, line = [], Vector((x, y)), [(x, y)]
    for i in range(int(l / 0.35)):
        a += s.r.uniform(-0.55, 0.55)
        p = p + Vector((math.cos(a), math.sin(a))) * 0.35
        line.append((p.x, p.y))
        if n and s.r.random() < 0.22:
            out += fork(s, p.x, p.y, a + s.r.choice((-0.9, 0.9)), l * 0.4, n - 1)
    return [line] + out


# ── Things that stand about ──────────────────────────────────────────────────

def post(s, m, x, y, h, colour, live=2.0, hang=0.45, turn=0.0, power=110):
    """A post with a lantern hung off it, swinging."""
    s.tube(m, [(x, y, 0), (x, y, h)], [0.08, 0.06], 8)
    d = Vector((math.cos(turn), math.sin(turn), 0)) * hang
    s.tube(m, [(x, y, h - 0.35), (x + d.x * 0.5, y + d.y * 0.5, h - 0.08), (x + d.x, y + d.y, h - 0.05)], 0.035, 6)
    with s.moving("swing", 1.1 + 0.1 * (x % 3), x + d.x, y + d.y, h - 0.06):
        ir = S("plates", "3c3834")
        s.tube(ir, [(0, 0, 0), (0, 0, -0.14)], 0.01, 5)
        s.turned(ir, 0, 0, -0.2, [(0.14, 0), (0.10, 0.05), (0.02, 0.09)], 8, None, False)
        s.turned(Glow(colour, 3.2), 0, 0, -0.46, [(0, 0), (0.09, 0), (0.11, 0.13), (0.09, 0.26), (0, 0.26)], 10)
        s.turned(ir, 0, 0, -0.5, [(0, 0), (0.12, 0), (0.12, 0.04), (0, 0.04)], 8, None, False)
        for k in range(4):
            a = TAU * k / 4 + 0.4
            s.tube(ir, [(0.115 * math.cos(a), 0.115 * math.sin(a), -0.48), (0.125 * math.cos(a), 0.125 * math.sin(a), -0.2)], 0.008, 4)
    s.lamp(x + d.x * 1.3, y + d.y * 1.3, h - 0.5, colour, power, 0.12, live, 7)


def flag(s, m, x, y, h, w=0.9, d=1.6, turn=0.0, seed=0, torn=0.25, pole="5a4a3c"):
    s.tube(S("planks", pole), [(x, y, 0), (x, y, h)], [0.055, 0.035], 7)
    with s.moving("sway", 1.3 + 0.17 * (seed % 5), x, y, h - 0.1, turn):
        s.tube(S("planks", pole), [(-0.06, 0, 0), (w + 0.1, 0, 0)], 0.022, 6)
        cloth(s, m, T(w / 2 + 0.05, 0, 0), w, d, 2, 0.06, torn, 0, seed, 16, 12)


def coil(s, x, y, r=0.32, n=4, tint="b8a078"):
    for k in range(n):
        s.ring(S("planks", tint), x, y, 0.05 + 0.075 * k, r - 0.02 * (k % 2), 0.042, RX(HALF), 24)


def sack(s, m, q, w=0.78, d=0.46, h=0.27, seed=0.0, tied=True):
    """A full sack lying down: flat under it, its ends pinched and creased, one of them tied (or sewn)."""
    rows, n = [], 26
    for i in range(n + 1):
        u = -1 + 2 * i / n
        e = abs(u)
        fat = max(0.0, 1 - e ** 3.2) ** 0.55
        wide = d / 2 * (0.42 + 0.58 * fat if not (tied and u > 0) else 0.16 + 0.84 * fat) * (1 + 0.10 * max(0, e - 0.93) / 0.07 * (2.2 if tied and u > 0 else 1))
        row = []
        for j in range(22):
            a = math.tau * j / 22
            crease = 1 + 0.26 * max(0.0, e - 0.40) * math.sin(a * 8 + seed + u) + 0.09 * noise.noise(Vector((u * 3.1 + seed, math.cos(a) * 1.7, math.sin(a) * 1.7)))
            z = math.sin(a)
            z = math.copysign(abs(z) ** 0.72, z) * (h * 0.52 * fat + 0.018) * crease
            z = max(z, -h * 0.30) + h * 0.30 + 0.018 * noise.noise(Vector((u * 5 + seed, a * 2, 3)))
            row.append(q @ Vector((u * w / 2, math.copysign(abs(math.cos(a)) ** 0.85, math.cos(a)) * wide * crease, z)))
        rows.append(row + row[:1])
    grid(s, m, rows)
    for e in (0, -1):
        s.mesh(m).faces.new([s.mesh(m).verts.new(p) for p in (rows[e][:-1] if e else rows[e][-2::-1])])
    if tied:
        s.tube(S("planks", "8c7850"), [p.lerp(sum(rows[-3][:-1], Vector()) / 22, -0.10) for p in rows[-3]], 0.011, 5)
    else:
        for e in (0, -1):
            s.tube(S("planks", "8c7850"), [rows[e][j] for j in range(0, 12)], 0.007, 4)


def sacks(s, pts, tint="a08c68"):
    for i, (x, y, *z) in enumerate(pts):
        a = i * 1.3 + 0.2 if len(pts) < 8 else (0.05 * math.sin(i * 5.1))    # (a wall of them's laid straight)
        sack(s, S("canvas", tint), T(x, y, z[0] if z else 0) @ RZ(a), 0.80, 0.48, 0.30, i * 3 + x, len(pts) < 8)


def links(s, m, path, thick=0.016, sides=6, steps=5, roll=0.0):
    """A chain along these points: long links, each through the next and turned a quarter from it. thick: how thick its iron is."""
    pts = [Vector(p) for p in path]
    at = [0.0]
    for p, q in zip(pts, pts[1:]):
        at.append(at[-1] + (q - p).length)

    def where(d):
        d = max(0.0, min(at[-1], d))
        for i in range(len(pts) - 1):
            if d <= at[i + 1] or i == len(pts) - 2:
                return pts[i].lerp(pts[i + 1], (d - at[i]) / max(1e-6, at[i + 1] - at[i]))

    # A link: two straight sides and two round ends. Its inside is `pitch` long, so the next one's iron lies against its end.
    pitch = thick * 6.4
    n = max(2, round(at[-1] / pitch))
    pitch = at[-1] / n
    bend = thick * 1.75                                    # (how round its ends are: half its width)
    half = max(0.0, pitch / 2 + thick - bend)              # (and half its straight sides)
    b = bmesh.new()
    old = None
    for i in range(n):
        p, q = where(pitch * i), where(pitch * (i + 1))
        x = (q - p).normalized()
        up = old if old is not None else (Vector((0, 0, 1)) if abs(x.z) < 0.9 else Vector((0, 1, 0)))
        up = (up - x * up.dot(x)).normalized()             # (carried on from link to link, so a bend never twists it)
        old = up
        a = HALF * (i % 2) + roll
        side = x.cross(up)
        y = up * math.cos(a) + side * math.sin(a)
        z = x.cross(y)
        mid = (p + q) / 2
        loop = []
        for e in (1, -1):
            for j in range(steps + 1):
                t = -HALF + math.pi * j / steps
                loop.append((e * (half + bend * math.cos(t)), e * bend * math.sin(t), e * math.cos(t), e * math.sin(t)))
        rows = []
        for u, v, cu, cv in loop:
            out = x * cu + y * cv
            rows.append([b.verts.new(mid + x * u + y * v + (out * math.cos(TAU * g / sides) + z * math.sin(TAU * g / sides)) * thick) for g in range(sides)])
        for j in range(len(rows)):
            c, d = rows[j], rows[(j + 1) % len(rows)]
            for g in range(sides):
                b.faces.new((c[g], c[(g + 1) % sides], d[(g + 1) % sides], d[g]))
    s.pour(b, m, None, True)


def chain(s, a, b, sag=0.3, m=None, k=1.0):
    """One from a to b, hanging `sag` lower in the middle (never under the floor)."""
    a, b = Vector(a), Vector(b)
    n = 24 if sag else 1
    path = []
    for i in range(n + 1):
        t = i / n
        p = a.lerp(b, t) - Vector((0, 0, sag * 4 * t * (1 - t)))
        path.append(Vector((p.x, p.y, max(p.z, 0.03 * k) if a.z >= 0 <= b.z else p.z)))
    links(s, m or S("plates", "6c6864"), path, 0.0155 * k)


def hook(s, q, k=1.0, m=None, block=None, latch=True):
    """A lifting hook hung from a chain's end (q: where the chain ends, down is -z): its block, the swivel, the hook itself with its point turned up and
    the spring latch across its mouth."""
    m, block = m or S("plates", "8c8a88"), block or S("plates", "b8862c")
    K = Matrix.Scale(k, 4)
    # The block: two round cheeks with the chain's end between them, a pin through
    for y in (-0.030, 0.030):
        s.turned(block, 0, 0, 0, [(0, -0.010), (0.066, -0.010), (0.074, -0.004), (0.074, 0.004), (0.066, 0.010), (0, 0.010)], 24, q @ K @ T(0, y, -0.055) @ RX(HALF), False)
    s.turned(m, 0, 0, 0, [(0, -0.052), (0.016, -0.052), (0.020, -0.046), (0.020, 0.046), (0.016, 0.052), (0, 0.052)], 12, q @ K @ T(0, 0, -0.035) @ RX(HALF), False)
    s.turned(m, 0, 0, 0, [(0, 0.0), (0.030, 0.0), (0.036, -0.012), (0.036, -0.030), (0.024, -0.040), (0.018, -0.075), (0, -0.075)], 16, q @ K @ T(0, 0, -0.105))
    # The hook: down from the swivel, round, and up to a point; thickest at the bottom, where it carries
    pts, rr = [], []
    for i in range(23):
        t = i / 22
        a = HALF - 0.12 - t * 4.25
        r = 0.082 + 0.010 * math.sin(t * math.pi)
        pts.append(q @ K @ Vector((r * math.cos(a), 0, -0.265 + r * math.sin(a))))
        rr.append(k * (0.017 + 0.014 * math.sin(math.pi * min(1.0, t * 1.12) ** 1.1) * (1 if t < 0.9 else 0.8)) * (1.0 if t < 0.93 else 1.0 - (t - 0.93) * 8))
    s.tube(m, [q @ K @ Vector((0, 0, -0.165)), q @ K @ Vector((0.002, 0, -0.176))] + pts, [0.018 * k, 0.018 * k] + rr, 12)
    if latch:
        s.tube(S("plates", "b0b0b4"), [q @ K @ Vector(p) for p in ((-0.008, 0, -0.186), (-0.046, 0, -0.232), (-0.073, 0, -0.284))], [0.010 * k, 0.008 * k, 0.007 * k], 6)


def hoist(s, x, y, z, top, k=1.0, turn=0.0, hand=True, tint="b8862c"):
    """A chain hoist: bolted to a beam at `top`, its housing, the lifting chain down to a hook at z, and the hand chain's loop beside it."""
    q = T(x, y, top) @ RZ(turn)
    iron, body = S("plates", "7c7a78"), S("plates", tint)
    s.turned(iron, 0, 0, 0, [(0, 0), (0.10, 0), (0.10, -0.016), (0.03, -0.022), (0.022, -0.09), (0, -0.09)], 20, q @ Matrix.Scale(k, 4), False)
    s.turned(body, 0, 0, 0, [(0, -0.105), (0.055, -0.105), (0.070, -0.094), (0.142, -0.080), (0.150, -0.066), (0.150, 0.066), (0.142, 0.080), (0.070, 0.094), (0.055, 0.105), (0, 0.105)],
        32, q @ Matrix.Scale(k, 4) @ T(0, 0, -0.215) @ RX(HALF), False)
    for y_ in (-0.112, 0.112):
        s.turned(iron, 0, 0, 0, [(0, -0.008), (0.042, -0.008), (0.046, 0), (0.042, 0.008), (0, 0.008)], 6, q @ Matrix.Scale(k, 4) @ T(0, y_, -0.215) @ RX(HALF), False)
    if hand:                                               # (the wheel it's pulled round by, and the thin loop that hangs from it)
        s.ring(iron, *(q @ Vector((0, 0.150 * k, -0.215 * k))), 0.118 * k, 0.014 * k, RZ(turn) @ RX(HALF), 28)
        s.tube(iron, [q @ Vector((-0.11 * k, 0.150 * k, -0.215 * k)), q @ Vector((0.11 * k, 0.150 * k, -0.215 * k))], 0.010 * k, 6)
        s.tube(iron, [q @ Vector((0, 0.09 * k, -0.215 * k)), q @ Vector((0, 0.158 * k, -0.215 * k))], 0.018 * k, 8)
        low = max(z - 0.05, top - 1.9) - top
        loop = [Vector((-0.120 * k, 0.150 * k, -0.215 * k)), Vector((-0.116 * k, 0.150 * k, low + 0.10 * k))]
        loop += [Vector((-0.116 * k * math.cos(math.pi * i / 8), 0.150 * k, low + 0.10 * k - 0.10 * k * math.sin(math.pi * i / 8))) for i in range(1, 8)]
        loop += [Vector((0.116 * k, 0.150 * k, low + 0.10 * k)), Vector((0.120 * k, 0.150 * k, -0.215 * k))]
        links(s, S("plates", "908c84"), [q @ p for p in loop], 0.0062 * k, 5, 4)
    links(s, iron, [q @ Vector((0, 0, -0.34 * k)), Vector((x, y, z + 0.03 * k))], 0.0145 * k)
    hook(s, T(x, y, z) @ RZ(turn), k, S("plates", "8c8a88"), body)


def bike(s, x, y, turn, tint, k=1.0, colour="ffd8a0"):
    """A motorbike on its stand."""
    q = T(x, y, 0) @ RZ(turn) @ RY(0.0) @ RX(0.14) @ Matrix.Scale(k, 4)
    dk, st, body = S("plaster", "18181c"), S("plates", "a0a0a8"), S("plates", tint)
    P = lambda a, b, c: q @ Vector((a, b, c))                       # noqa: E731
    for w in (-0.72, 0.74):
        s.ring(dk, *P(w, 0, 0.33), 0.27 * k, 0.075 * k, RZ(turn) @ RX(0.14), 30)
        s.ring(st, *P(w, 0, 0.33), 0.20 * k, 0.016 * k, RZ(turn) @ RX(0.14), 26)
        s.turned(st, 0, 0, 0, [(0, -0.06), (0.05, -0.06), (0.06, 0), (0.05, 0.06), (0, 0.06)], 12, q @ T(w, 0, 0.33) @ RX(HALF))
        for i in range(10):
            a = TAU * i / 10
            s.tube(st, [P(w, 0, 0.33), P(w + 0.2 * math.cos(a), 0, 0.33 + 0.2 * math.sin(a))], 0.005, 3)
    for sy in (-0.07, 0.07):
        s.tube(st, [P(0.74, sy, 0.33), P(0.52, sy, 0.86)], 0.022 * k, 7)
        s.tube(dk, [P(-0.72, sy, 0.33), P(-0.2, sy, 0.42), P(0.2, sy, 0.45), P(0.44, sy * 0.6, 0.78)], 0.022 * k, 7)
        s.tube(st, [P(0.05, sy * 2.2, 0.3), P(-0.4, sy * 2.4, 0.26), P(-0.95, sy * 2.4, 0.34)], [0.03 * k, 0.035 * k, 0.048 * k], 9)
    s.tube(body, [P(-0.02, 0, 0.72), P(0.16, 0, 0.78), P(0.36, 0, 0.80), P(0.46, 0, 0.76)], [0.07 * k, 0.15 * k, 0.15 * k, 0.05 * k], 14, 14)
    s.tube(dk, [P(-0.02, 0, 0.72), P(-0.3, 0, 0.70), P(-0.62, 0, 0.78)], [0.07 * k, 0.13 * k, 0.07 * k], 12, 10)
    s.tube(body, [P(-0.98, 0, 0.62), P(-0.72, 0, 0.72), P(-0.44, 0, 0.62)], [0.05 * k, 0.09 * k, 0.05 * k], 10, 8)
    for a in range(3):
        slab(s, st, q @ RY(0.3 * (a - 1)), 0.30, 0.24 - 0.02 * a, 0.05, (0.06, 0, 0.36 + 0.08 * a))
    s.tube(st, [P(0.42, -0.34, 0.98), P(0.52, -0.1, 0.92), P(0.52, 0.1, 0.92), P(0.42, 0.34, 0.98)], 0.018 * k, 7)
    s.turned(Glow(colour, 3.4), 0, 0, 0, [(0, 0.05), (0.075, 0.04), (0.08, 0)], 16, q @ T(0.62, 0, 0.8) @ RY(HALF))
    s.turned(st, 0, 0, 0, [(0.085, 0.03), (0.09, 0), (0.05, -0.1), (0, -0.12)], 16, q @ T(0.62, 0, 0.8) @ RY(HALF))


@goes("plant", 0.04, lambda a, k: a[2] > 0.5)
def shroom(s, x, y, h, r, colour, cap, seed=0, z=0.0):
    """A mushroom with light in it: a leaning stem, a skirt, a bell of a cap, gills underneath, spots on top."""
    rr = __import__("random").Random(seed + int(x * 31 + y * 17))
    a, lean = rr.uniform(0, TAU), rr.uniform(0.02, 0.16) * h
    top = Vector((x + math.cos(a) * lean, y + math.sin(a) * lean, z + h))
    st = Glow(cap, 0.75) if r > 0.5 else S("plaster", "b8b0c8")
    s.tube(st, [(x, y, z - 0.05), (x + math.cos(a) * lean * 0.2, y + math.sin(a) * lean * 0.2, z + h * 0.45), top], [r * 0.24, r * 0.13, r * 0.11], 12, 9)
    q = T(*top) @ RZ(a) @ RY(lean / h * 0.9)
    prof = [(0.0, 0.46), (0.30, 0.43), (0.62, 0.30), (0.86, 0.10), (0.97, -0.10), (1.0, -0.20), (0.96, -0.22)]
    s.turned(Glow(cap, 0.62), 0, 0, 0, [(p * r, k * r) for p, k in prof], 32, q)
    s.turned(Glow(colour, 1.5), 0, 0, 0, [(0.94 * r, -0.20 * r), (0.5 * r, -0.02 * r), (0.12 * r, 0.02 * r)], 32, q)
    if r > 0.16:
        for i in range(int(20 + 26 * r)):
            t = TAU * i / int(20 + 26 * r)
            slab(s, Glow(colour, 2.2), q @ RZ(t), 0.62 * r, 0.006 * r, 0.05 * r, (0.60 * r, 0, -0.13 * r))
        for i in range(int(7 + r * 14)):
            t, k = rr.uniform(0, TAU), rr.uniform(0.1, 0.9)
            zz = next(p[1] + (n[1] - p[1]) * (k - p[0]) / (n[0] - p[0]) for p, n in zip(prof, prof[1:]) if p[0] <= k <= n[0])
            s.turned(Glow(colour, 1.5), 0, 0, 0, [(0, 0.35), (0.7, 0.25), (1, 0)], 10, q @ T(k * r * math.cos(t), k * r * math.sin(t), zz * r) @ RZ(t) @ RY(k * 0.9) @ Matrix.Scale(rr.uniform(0.02, 0.06) * r + 0.004, 4))
    if r > 0.5:                                                              # (veins down the cap)
        for i in range(26):
            t, w = TAU * i / 26, rr.uniform(-0.05, 0.05)
            s.tube(Glow(colour, 1.1), [q @ Vector((p * r * math.cos(t + w * j), p * r * math.sin(t + w * j), (k + 0.008) * r)) for j, (p, k) in enumerate(prof[(1 if i % 2 else 2):6])], [0.004 * r, 0.009 * r, 0.008 * r, 0.004 * r], 4)
    if h > 0.6:
        s.turned(st, 0, 0, 0, [(r * 0.12, 0), (r * 0.26, -0.10 * r), (r * 0.30, -0.16 * r)], 18, q @ T(0, 0, -0.35 * r))


def root(s, m, pts, r, n=6):
    """A root or a fallen limb, knotted, along these points."""
    line = [Vector(p) for p in pts]
    s.tube(m, line, [r * (1 - 0.75 * i / (len(line) - 1)) for i in range(len(line))], 9, len(line) * n)


@goes("plant", 0.03)
def fern(s, x, y, k=1.0, tint="587848"):
    for i in range(8):
        a, l = TAU * i / 8 + s.r.uniform(-0.3, 0.3), k * s.r.uniform(0.45, 0.8)
        d, u = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        p = lambda t: Vector((x, y, 0)) + d * l * t + Vector((0, 0, l * (1.05 * t - 1.05 * t * t) + 0.02))     # noqa: E731
        b = s.mesh(S("grass", tint))
        for j in range(1, 12):
            t = j / 12
            w = l * 0.26 * math.sin(math.pi * min(1, t * 0.9 + 0.12)) + 0.01
            for sy in (-1, 1):
                b.faces.new([b.verts.new(v) for v in (p(t), p(t + 0.03) + u * sy * w * 0.5 + Vector((0, 0, 0.01)), p(t + 0.10) + u * sy * w - Vector((0, 0, w * 0.25)), p(t + 0.05))])


def carp(s, l, tint, mark, seed=0):
    """A koi from above, l metres long, its nose to -Y: a body, patches on its back, fins spread on the water."""
    m, p = S("plaster", tint), S("plaster", mark)
    prof = [(0.0, 0.0), (0.04, 0.055), (0.12, 0.095), (0.25, 0.125), (0.42, 0.125), (0.58, 0.095), (0.72, 0.06), (0.82, 0.035), (0.86, 0.03)]
    at = lambda u: next(a[1] + (b[1] - a[1]) * (u - a[0]) / (b[0] - a[0]) for a, b in zip(prof, prof[1:]) if a[0] <= u <= b[0])    # noqa: E731
    rows = [[Vector((l * r * math.cos(t), l * (u - 0.45), 0.5 * l * r * math.sin(t))) for t in [math.pi * j / 10 for j in range(11)]] for u, r in [(i / 24 * 0.86, at(i / 24 * 0.86)) for i in range(25)]]
    grid(s, m, rows, True)
    for i in range(3):                                                       # patches, wrapped over its back
        u0, side, w = 0.10 + 0.24 * i + 0.05 * ((seed + i) % 3), (-1) ** (i + seed), 0.13 + 0.03 * ((seed + i) % 2)
        g = []
        for a in range(7):
            u = min(0.84, u0 + w * a / 6)
            q = 0.9 * math.sin(math.pi * (a + 0.4) / 6.8)
            g.append([Vector((l * at(u) * 1.03 * math.sin(side * 0.25 + q * e), l * (u - 0.45), 0.5 * l * at(u) * 1.03 * math.cos(side * 0.25 + q * e) + 0.002)) for e in (-0.8, -0.4, 0, 0.4, 0.8)])
        grid(s, p, g, True)
    fin = s.mesh(S("canvas", mark if seed % 2 else tint))
    def sheet(pts):
        fin.faces.new([fin.verts.new((l * x, l * (y - 0.45), 0.012 * l)) for x, y in pts])
    for e in (-1, 1):
        sheet([(0.11 * e, 0.24), (0.25 * e, 0.30), (0.29 * e, 0.40), (0.20 * e, 0.40), (0.11 * e, 0.33)][::e])
        sheet([(0.085 * e, 0.60), (0.15 * e, 0.66), (0.14 * e, 0.72), (0.06 * e, 0.68)][::e])
        sheet([(0.0, 0.84), (0.06 * e, 0.92), (0.15 * e, 1.08), (0.08 * e, 1.10), (0.0, 0.98)][::e])
        s.turned(S("plaster", "101012"), 0, 0, 0, [(0, 0.012), (0.014, 0.006), (0.016, 0)], 8, T(l * 0.062 * e, l * (0.085 - 0.45), l * 0.028))


def rocks(s, m, pts, k=1.0, rough=0.35):
    for i, (x, y, w) in enumerate(pts):
        s.rock(m, x, y, -0.12 * w, w * k * 1.15, w * k, w * k * 0.8, i * 5 + x, rough, 4 if w > 0.5 else 3, i * 1.7)


def candles(s, x, y, n, colour="ffb060"):
    for i in range(n):
        a, d = s.r.uniform(0, TAU), s.r.uniform(0.02, 0.10 + 0.03 * n)
        px, py, h = x + d * math.cos(a), y + d * math.sin(a), s.r.uniform(0.06, 0.24)
        s.turned(S("plaster", "d8ccb0"), px, py, 0, [(0, 0), (0.045, 0), (0.032, 0.02), (0.028, h), (0, h - 0.008)], 9)
        s.turned(Glow(colour, 4), px, py, h + 0.01, [(0, 0), (0.011, 0.018), (0, 0.06)], 6)


# ── The city ─────────────────────────────────────────────────────────────────

@own
def alley(s):
    f = Floor(s, S("asphalt", "a8a8b0"), S("concrete", "9a9a9c"))
    w, red = S("plaster", "c8c4b8"), S("plaster", "b03048")
    # The ring they fight in, sprayed on the road: a fist's worth of paint and a crown
    f.ring(w, 3.15, 0.13, worn=0.35)
    f.ring(red, 2.9, 0.06, worn=0.4)
    f.shape(w, [(-1.05, -0.55), (1.05, -0.55), (1.35, 0.75), (0.62, 0.15), (0, 1.0), (-0.62, 0.15), (-1.35, 0.75)], at=(0, 1.25))
    f.shape(S("asphalt", "a8a8b0"), [(-0.86, -0.42), (0.86, -0.42), (1.02, 0.28), (0.6, -0.08), (0, 0.66), (-0.6, -0.08), (-1.02, 0.28)], 0.016, (0, 1.25))
    f.words(red, "BRAWLERS", 0, 0.28, 0.62)
    f.words(w, "NO RULES", 0, -1.25, 0.34)
    for a in (0.3, 1.9, 3.4, 4.9):
        f.ring(red, 3.45, 0.10, a0=a, a1=a + 0.55, worn=0.45)
    for x, y in ((-0.35, -3.7), (2.4, 4.6)):                                # manholes, a gully's grate each side
        s.turned(S("plates", "78787c"), x, y, 0.0, [(0, 0.022), (0.40, 0.022), (0.42, 0.03), (0.47, 0.03), (0.48, 0.0)], 36)
        for k in range(9):
            slab(s, S("plates", "505054"), T(x, y, 0.028) @ RZ(0.4), 0.66 * math.sqrt(1 - ((k - 4) / 5) ** 2), 0.03, 0.012, (0, (k - 4) * 0.075, 0))
    # Flanks: a noodle cart with its awning, bikes, rubbish, a brazier's glow down the end
    wd, st = S("planks", "9a5a40"), S("plates", "8c8c92")
    q = T(-4.65, -2.2, 0.13)
    slab(s, wd, q, 1.0, 1.9, 0.75, (0, 0, 0.62))
    slab(s, st, q, 1.1, 2.0, 0.05, (0, 0, 1.02))
    for sy in (-0.85, 0.85):
        for sx in (-0.42, 0.42):
            s.tube(st, [q @ Vector((sx, sy, 1.0)), q @ Vector((sx, sy, 2.1))], 0.02, 6)
        s.ring(S("plaster", "202024"), -4.1, -2.2 + sy * 0.7, 0.43, 0.24, 0.04, RZ(HALF), 24)
    for i in range(8):
        grid(s, S("canvas", "c02c3c" if i % 2 else "d8d0c0"), [[q @ Vector((x, -1.0 + 0.25 * (i + e), 2.12 + 0.18 * (1 - abs(x + 0.1) * 1.4) - 0.03 * math.sin(e * math.pi))) for e in (0, 0.5, 1)] for x in (-0.7, -0.3, 0.1, 0.5, 0.8)])
    for i in range(3):
        s.turned(st, -4.75, -2.7 + 0.45 * i, 1.16, [(0, 0), (0.15, 0), (0.17, 0.2), (0.15, 0.2), (0.13, 0.03)], 20)
        s.turned(Glow("ffb060", 1.2), -4.75, -2.7 + 0.45 * i, 1.30, [(0, 0), (0.14, 0)], 16)
    for i, c in enumerate(("ff4040", "ff4040", "ffb040")):
        with s.moving("swing", 1.2 + 0.2 * i, -3.95, -2.95 + 0.75 * i, 2.2):
            s.turned(Glow(c, 1.9), 0, 0, -0.42, [(0.05, 0), (0.15, 0.08), (0.17, 0.16), (0.15, 0.25), (0.05, 0.32)], 16)
    s.lamp(-3.7, -2.2, 1.9, "ff6048", 150, 0.3, 2.6, 7)
    bike(s, 4.35, -2.4, 1.9, "a82030")
    bike(s, 4.4, 0.9, 1.7, "2c58a0", 0.95, "c0e0ff")
    bags(s, [(-4.5, 0.3), (-4.8, 0.8), (-4.3, 0.95), (4.7, -4.4), (4.3, -4.9), (-4.6, -4.6)])
    cartons(s, [(-4.7, -4.0), (-4.2, -5.2), (4.7, 2.4), (4.6, 2.9, 0.0)])
    pallet(s, 4.6, -5.4, 0.13, 0.3)
    drum(s, -4.8, 2.2, 0.8)
    for y, z, w_, c, t in ((-0.66, 2.80, "OPEN LATE", "20e0c0", 0.26), (-4.4, 2.6, "GYM", "ff8a20", 0.6)):
        text(s, Glow(c, 3.0), w_, T(4.86, y, z) @ RZ(-HALF), t, 0.02, None, 0.012)
        s.lamp(4.3, y, z, c, 110, 0.4, 2.0, 6)
    with s.moving("roll", 1.6, -4.9, -0.4, 3.1, HALF):                     # an extractor fan in the wall
        for k in range(5):
            slab(s, S("plates", "a0a0a4"), RY(TAU * k / 5) @ RX(0.35), 0.16, 0.012, 0.36, (0, 0, 0.22))
    s.ring(S("plates", "707074"), -4.92, -0.4, 3.1, 0.44, 0.05, RZ(HALF), 28)
    cans(s, spots(s, 14, -4, -6, 4, 6, lambda x, y: math.hypot(x, y - 1.2) < 3.2))
    s.touch("steam", -0.35, -3.7, 0.05, 0.6)
    s.touch("steam", 2.4, 4.6, 0.05, 0.6)
    s.touch("steam", -4.7, -2.3, 1.3, 0.8)
    s.touch("sign", 4.86, -0.7, 3.2, 0.9)
    s.touch("sign", 4.86, -4.4, 2.6, 0.7)
    s.touch("engine", 4.35, -2.4, 0.6, 0.8)
    s.touch("engine", 4.4, 0.9, 0.6, 0.8)


@own
def rooftop(s):
    f = Floor(s, S("roofing", "a8a8b4"))
    y_, w = S("plaster", "d8a830"), S("plaster", "c8c8cc")
    f.ring(y_, 3.3, 0.16, worn=0.25)                                         # a helipad nobody's landed on in years
    f.ring(w, 2.95, 0.06, worn=0.3)
    for x in (-0.95, 0.95):
        f.band(w, [(x, -0.2), (x, 2.6)], 0.42, worn=0.2)
    f.band(w, [(-0.95, 1.2), (0.95, 1.2)], 0.42, worn=0.2)
    for k in range(8):
        a = TAU * k / 8 + TAU / 16
        f.shape(y_, [(-0.16, -0.22), (0.16, -0.22), (0, 0.22)], at=(3.75 * math.cos(a), 1.2 + 3.75 * math.sin(a)), turn=a + HALF)
        s.turned(Glow("ff3048" if k % 2 else "50e0ff", 3.2), 3.3 * math.cos(a + 0.39), 1.2 + 3.3 * math.sin(a + 0.39), 0.0, [(0.07, 0.0), (0.06, 0.05), (0, 0.06)], 14)
    s.lamp(-3.2, 0.2, 0.7, "50d8ff", 70, 0.3, 1.8, 6)
    s.lamp(3.2, 0.2, 0.7, "ff4060", 70, 0.3, 1.8, 6)
    st = S("plates", "9a9aa0")
    for x, y, k in ((-6.4, -1.4, 1.0), (6.7, -2.6, 1.15), (-5.4, -4.7, 0.9)):   # extractors, turning in the wind
        s.turned(st, x, y, 0, [(0.26 * k, 0), (0.26 * k, 0.5 * k)], 18)
        with s.moving("spin", 1.4 * k, x, y, 0.52 * k):
            for i in range(14):
                q = RZ(TAU * i / 14)
                grid(s, st, [[q @ Vector((r * k * math.cos(t), r * k * math.sin(t), z * k)) for t in (0, 0.28)] for r, z in ((0.24, 0), (0.36, 0.12), (0.36, 0.24), (0.22, 0.36), (0.04, 0.42))])
    # A pigeon loft, deckchairs, a garden in tubs, lights on a string
    wd = S("planks", "8c7058")
    s.box(wd, 6.3, -4.9, 0.0, 2.0, 1.2, 1.3, 0.2, 0.02)
    s.box(S("corrugated", "6c747c"), 6.3, -4.9, 1.3, 2.3, 1.5, 0.06, 0.2, 0, tilt=0.08)
    for i in range(12):
        x, y = s.r.uniform(4.6, 7.2), s.r.uniform(-5.6, -3.2)
        z = 1.42 if i < 5 else 0.0
        q = T(x, y, z) @ RZ(s.r.uniform(0, TAU))
        m = S("plaster", s.r.choice(["8a8c98", "6c6e7c", "b8b8bc"]))
        s.turned(m, 0, 0, 0, [(0, -0.13), (0.05, -0.08), (0.062, 0), (0.04, 0.08), (0, 0.11)], 9, q @ T(0, 0, 0.12) @ RX(HALF - 0.4))
        s.turned(m, 0, 0, 0, [(0, -0.03), (0.032, 0), (0, 0.035)], 8, q @ T(0, -0.10, 0.20))
    for i, (x, y) in enumerate(((-7.3, -3.0), (-7.2, 1.9), (-7.3, -5.4), (7.3, 0.9), (7.2, 2.0))):
        s.box(S("planks", "7a5c48"), x, y, 0, 0.5, 1.0, 0.36, 0, 0.02)
        grass(s, S("grass", s.r.choice(["80a060", "98a858"])), [(x + s.r.uniform(-0.18, 0.18), y + s.r.uniform(-0.42, 0.42), 0.34) for _ in range(16)], 0.5, 10, 0.12)
        leaves(s, [(x + s.r.uniform(-0.2, 0.2), y + s.r.uniform(-0.4, 0.4)) for _ in range(9)], ["d05070", "e0a040"], 0.06, 0.6)
    a = Vector((-7.8, -5.6, 2.3))
    for b in (Vector((-7.8, 0.4, 2.5)), Vector((-7.8, 5.0, 3.1))):
        s.tube(st, [(b.x, b.y, 0), (b.x, b.y, b.z)], 0.03, 6)
        s.cable(a, b, 0.35)
        for i in range(1, 12):
            t = i / 12
            p = a.lerp(b, t) - Vector((0, 0, 0.35 * 4 * t * (1 - t) + 0.05))
            s.turned(Glow(["ffc060", "ff7050", "60d8ff"][i % 3], 3), p.x, p.y, p.z - 0.05, [(0, 0), (0.035, 0.03), (0.02, 0.07)], 8)
        a = b
    s.lamp(-7.0, -2.6, 1.9, "ffb868", 130, 0.6, 2.0, 7)
    cable(s, [(-7.6, -4.4, 0.05), (-5.4, -3.6, 0.03), (-4.4, -5.0, 0.03), (-1.0, -5.3, 0.03), (3.4, -5.0, 0.03), (5.6, -3.4, 0.05)], 0.03)
    cans(s, spots(s, 9, -7, -6, 7, 6, lambda x, y: math.hypot(x, y - 1.2) < 3.6))
    s.touch("birds", 6.0, -4.6, 0.8, 1.3)
    s.touch("circuit", 0, 1.2, 0.0, 1.0)
    s.touch("steam", -6.4, -1.4, 0.7, 0.6)


@own
def base(s):
    f = Floor(s, S("concrete", "9a9c92"))
    y_, w = S("plaster", "d0a020"), S("plaster", "c8ccb8")
    f.ring(w, 3.2, 0.10, worn=0.3)                                           # the parade square's star
    f.ring(w, 2.35, 0.20, worn=0.25)
    f.shape(w, star(5, 2.0, 0.78))
    f.shape(S("concrete", "7c8468"), star(5, 1.62, 0.63), 0.016)
    f.words(w, "OUTPOST 7", 0, -2.55, 0.5)
    for sx in (-1, 1):
        for i in range(6):                                                   # hazard bars down the sides
            f.shape(y_, [(0, 0), (0.55, 0), (0.85, 0.36), (0.3, 0.36)], at=(sx * 4.1 - 0.42, -3.2 + 1.5 * i))
    od, st = S("plates", "7c8468"), S("plates", "5c6450")
    sacks(s, [(-6.6 + 0.62 * i, -4.7 + 0.1 * math.sin(i), 0.28 * r) for r in range(3) for i in range(r, 5 - r)] + [(5.0 + 0.62 * i, -4.9, 0.28 * r) for r in range(2) for i in range(r, 4 - r)], "98907c")
    # A field gun, its shells, camouflage slung over the stores, a dish that never stops looking
    q = T(6.2, -1.9, 0) @ RZ(0.9)
    for sy in (-0.7, 0.7):
        s.ring(S("plaster", "20221e"), *(q @ Vector((0, sy, 0.5))), 0.42, 0.09, q.to_3x3().to_4x4(), 28)
        s.turned(od, 0, 0, 0, [(0, -0.06), (0.32, -0.04), (0.32, 0.04), (0, 0.06)], 20, q @ T(0, sy, 0.5) @ RX(HALF))
        s.tube(od, [q @ Vector((0, sy * 0.5, 0.5)), q @ Vector((2.2, sy * 1.2, 0.1))], [0.08, 0.05], 8)
    s.tube(od, [q @ Vector((0.7, 0, 0.75)), q @ Vector((-0.3, 0, 0.95)), q @ Vector((-2.5, 0, 1.4))], [0.16, 0.13, 0.08], 14)
    s.tube(st, [q @ Vector((-2.35, 0, 1.37)), q @ Vector((-2.75, 0, 1.45))], 0.12, 14)
    slab(s, od, q @ T(-0.35, 0, 0.9) @ RY(-0.2), 0.05, 1.6, 1.0)
    for i in range(7):
        s.turned(S("brass", "b0a080"), 5.0 + 0.17 * (i % 4), -3.4 + 0.17 * (i // 4), 0, [(0, 0), (0.06, 0), (0.06, 0.34), (0.04, 0.42), (0, 0.6)], 12)
    for x, y, a in ((-6.2, -2.4, 0.2), (-6.9, -1.4, 0.1), (-6.1, -1.3, -0.2)):
        s.crate(x, y, 0, 0.75, a, "7c8860")
    s.crate(-6.3, -1.9, 0.75, 0.6, 0.5, "7c8860")
    tarp(s, S("canvas", "6c7850"), -6.7, 0.9, 1.9, 1.6, 1.0, 0.2, 3)
    s.tube(st, [(-7.4, -3.6, 0), (-7.4, -3.6, 2.2)], [0.12, 0.07], 8)
    with s.moving("spin", 0.8, -7.4, -3.6, 2.2):
        s.turned(S("plates", "a0a48c"), 0, 0, 0, [(0, 0), (0.35, 0.05), (0.62, 0.18), (0.75, 0.32)], 26, T(0.15, 0, 0.35) @ RY(HALF - 0.4))
        s.tube(st, [(0, 0, 0), (0.15, 0, 0.35), (0.6, 0, 0.62)], 0.025, 6)
        s.box(Glow("ff3020", 4), 0.62, 0, 0.6, 0.07, 0.07, 0.07, bevel=0)
    flag(s, S("canvas", "7c8c3c"), 7.4, 0.9, 3.2, 1.2, 0.9, math.pi, 2, 0.15, "6a6c60")
    post(s, st, -4.9, -5.2, 2.2, "ffe0a0", 2.2, 0.4, 0.6)
    drum(s, 7.2, -3.4, 0.85)
    drum(s, 7.0, -4.2, 0.85)
    grass(s, S("grass", "98a868"), spots(s, 90, -8, -6, 8, 6, lambda x, y: math.hypot(x, y - 1.2) < 3.8), 0.16, 7, 0.06)
    s.touch("cannon", 5.0, -2.9, 1.1, 1.0)
    s.touch("cannon", 6.2, -1.9, 0.8, 0.9)


@own
def junkyard(s):
    f = Floor(s, S("soil", "b0a090"))
    st, ru, dk = S("plates", "7c7470"), S("plates", "a05c38"), S("soil", "4c4038")
    # The ring: tractor tyres sunk to the rim, an iron plate in the middle bolted down, oil
    for k in range(26):
        a = TAU * k / 26
        x, y = 3.75 * math.cos(a), 1.2 + 3.75 * math.sin(a)
        s.ring(S("concrete", "2c2c30"), x, y, f.z(x, y) + 0.0, 0.31, 0.12, RX(HALF + s.r.uniform(-0.12, 0.12)), 20)
    n = 8
    f.shape(ru, [(1.9 * math.cos(TAU * i / n + 0.39), 1.9 * math.sin(TAU * i / n + 0.39)) for i in range(n)], 0.05)
    f.shape(st, [(1.55 * math.cos(TAU * i / n + 0.39), 1.55 * math.sin(TAU * i / n + 0.39)) for i in range(n)], 0.07)
    f.shape(ru, star(3, 0.95, 0.28), 0.085)
    for i in range(16):
        a = TAU * i / 16 + 0.2
        s.turned(S("plates", "b0a8a0"), 1.72 * math.cos(a), 1.2 + 1.72 * math.sin(a), 0.08, [(0.06, 0), (0.05, 0.03), (0, 0.04)], 6, None, False)
    for sx in (-0.8, 0.8):                                                   # where something heavy went through
        for i in range(24):
            y = -6 + 0.32 * i
            if math.hypot(sx * 3.1, y - 1.2) > 2.0:
                f.shape(dk, [(-0.24, -0.06), (0.24, 0.02), (0.24, 0.12), (-0.24, 0.05)], 0.01, (sx * 3.4 + 0.5 * math.sin(y * 0.3), y))
    tints = ["8a4030", "50606a", "8a7a40", "5a6a50"]
    from set_dress import wreck
    for i, (x, y, z, a) in enumerate(((-6.9, -2.6, 0, 1.5), (-6.8, -2.5, 0.62, 1.62), (7.0, -3.2, 0, 1.75), (6.8, -3.1, 0.62, 1.5), (-5.6, -5.6, 0, 0.35), (4.9, -5.8, 0, -0.2))):
        wreck(s, x, y, z, a, tints[i % 4], 0.55 if i in (1, 3) else 0.8, i + 70)
    tyres(s, -4.9, -0.8, 4)
    tyres(s, 5.3, 0.6, 3)
    tyres(s, -3.1, -5.2, 1)
    tyres(s, 2.6, -5.0, 2)
    for x, y, h, t in ((-5.0, 0.6, 1.6, 0.3), (5.6, -1.2, 1.9, -0.3), (5.0, -1.6, 1.3, 0.2)):                # girders stuck in the ground
        s.box(ru, x, y, -0.2, 0.22, 0.05, h, 0.4, 0, lean=t)
        s.box(ru, x, y, -0.2, 0.05, 0.22, h, 0.4, 0, lean=t)
    s.tube(st, [(-7.6, 0.8, 0), (-7.6, 0.8, 4.6), (-5.2, 0.4, 5.3)], 0.1, 8)      # a hook on a chain
    with s.moving("swing", 0.9, -5.2, 0.4, 5.3):
        chain(s, (0, 0, 0), (0, 0, -2.6), 0, st, 1.6)
        s.tube(ru, [(0, 0, -2.6), (0, 0, -2.85), (0.2, 0, -3.05), (0.05, 0, -3.3), (-0.2, 0, -3.1)], [0.05, 0.07, 0.07, 0.06, 0.02], 9, 12)
    post(s, S("plates", "6a5a4c"), 4.6, -4.7, 1.9, "ff8030", 2.6, 0.4, 2.4, 170)
    for x, y in ((-4.4, -4.4), (3.6, 5.2)):
        for i in range(5):                                                   # engine blocks, gears, springs
            a = s.r.uniform(0, TAU)
            s.gear(ru, x + 0.5 * math.cos(a), y + 0.4 * math.sin(a), 0.06 + 0.05 * i, s.r.uniform(0.12, 0.26), 0.05, 14, RX(HALF + 0.2 * i))
        s.box(st, x, y, 0, 0.6, 0.42, 0.36, 0.5, 0.04)
        for i in range(4):
            s.turned(dk, x - 0.2 + 0.13 * i, y + 0.05 * i, 0.36, [(0.045, 0), (0.045, 0.03), (0, 0.02)], 10)
    s.rubble(S("plates", "9a7a6a"), -7, -6, 7, 6, 120, 0.04, 0.16)
    grass(s, S("grass", "b0a060"), spots(s, 60, -7, -6, 7, 6, lambda x, y: math.hypot(x, y - 1.2) < 4.2), 0.3, 8, 0.1)


# ── The water, and the dead ──────────────────────────────────────────────────
    s.touch("sparks", 0, 1.2, 0.1, 1.2)
    s.touch("clang", -5.2, 0.4, 2.6, 0.7)
    s.touch("clang", -6.9, -2.6, 0.6, 1.2)
    s.touch("clang", 7.0, -3.2, 0.6, 1.2)


@own
def docks(s):
    f = Floor(s, S("planks", "a49484"))
    rope, w, br = S("planks", "c8b084"), S("plaster", "b8b4a4"), S("brass", "a08c68")
    # A compass rose burnt and painted into the boards, a rope laid round it
    for k in range(3):
        f.ring(rope, 3.35 + 0.075 * k, 0.085, up=0.02 + 0.015 * (k == 1))
    f.ring(w, 2.7, 0.07, worn=0.2)
    f.ring(w, 1.1, 0.05, worn=0.2)
    dark, teal = S("planks", "4a3a30"), S("planks", "3c7a74")
    for k in range(8):
        a, l = TAU * k / 8, (2.55 if k % 2 == 0 else 1.75)
        for sd, m in ((1, dark if k % 2 == 0 else teal), (-1, w)):
            f.shape(m, [(0, 0), (0.30 * sd, 0.42), (0, l)] if sd > 0 else [(0, 0), (0, l), (-0.30, 0.42)], 0.012, turn=a)
    for k in range(32):
        a = TAU * k / 32
        f.band(w, [(2.45 * math.cos(a), 1.2 + 2.45 * math.sin(a)), (2.66 * math.cos(a), 1.2 + 2.66 * math.sin(a))], 0.035)
    f.words(w, "N", 0, 4.18, 0.5)
    for i in range(20):
        a = TAU * i / 20
        s.turned(br, 3.0 * math.cos(a), 1.2 + 3.0 * math.sin(a), 0, [(0.05, 0), (0.04, 0.015), (0, 0.02)], 9)
    # Nets, pots, fish in boxes, casks, a rowing boat pulled up
    b = Vector((-5.6, -3.6, 0))
    q, rows = T(*b) @ RZ(1.25) @ RX(0.10), []
    hull = S("planks", "6c8088")
    for i in range(15):
        t = i / 14
        wid = 0.75 * math.sin(math.pi * (0.10 + 0.80 * t)) ** 0.6
        rows.append([q @ Vector(((t - 0.5) * 3.6, wid * math.sin(a), 0.62 - 0.62 * math.cos(a) ** 0.7 + 0.22 * (2 * t - 1) ** 2)) for a in [-HALF + math.pi * j / 10 for j in range(11)]])
    grid(s, hull, rows)
    for e in (0, 10):
        s.tube(S("planks", "8a7458"), [r[e] for r in rows], 0.04, 6)
    for t in (4, 7, 10):
        s.tube(S("planks", "9a8468"), [rows[t][1] - Vector((0, 0, 0.1)), rows[t][9] - Vector((0, 0, 0.1))], 0.07, 4)
    s.tube(S("planks", "a08c70"), [q @ Vector((-1.2, 0.2, 0.55)), q @ Vector((1.4, -0.5, 0.75))], 0.03, 6)
    for i, (x, y) in enumerate(((5.2, -1.4), (5.9, -1.0), (5.5, -1.9), (6.6, -3.0), (-5.0, -0.9))):
        s.turned(S("planks", "8a6448"), x, y, 0, [(0, 0), (0.27, 0), (0.34, 0.24), (0.36, 0.42), (0.34, 0.6), (0.27, 0.84), (0, 0.82)], 20)
        for z, r in ((0.12, 0.31), (0.68, 0.33)):
            s.ring(S("plates", "50484a"), x, y, z, r, 0.018, RX(HALF), 24)
    for x, y in ((4.9, -4.6), (5.7, -4.3), (-4.4, -5.4)):
        s.box(S("planks", "9a8468"), x, y, 0, 0.9, 0.6, 0.22, 0.2, 0.01)
        for j in range(7):
            fish(s, T(x - 0.34 + 0.11 * j, y + s.r.uniform(-0.05, 0.05), 0.24) @ RZ(0.2 + s.r.uniform(-0.3, 0.3)), 0.42, s.r.choice(["98a4b0", "7c94a0", "b0a898"]))
    net = S("canvas", "5c7468")
    for x0, y0, k in ((-6.9, 0.8, 1.0), (6.5, 0.2, 0.9)):                    # nets in a heap
        for i in range(34):
            a = s.r.uniform(0, TAU)
            p = [Vector((x0 + k * 0.8 * t * math.cos(a + 1.2 * t), y0 + k * 0.6 * t * math.sin(a + 1.2 * t), 0.42 * k * (1 - t * t) + 0.02)) for t in (0, 0.35, 0.7, 1.0)]
            s.tube(net, p, 0.014, 4, 9)
        for i in range(7):
            a = TAU * i / 7
            s.turned(S("plaster", "c04c30"), x0 + 0.6 * k * math.cos(a), y0 + 0.5 * k * math.sin(a), 0.12, [(0, -0.09), (0.07, -0.05), (0.09, 0), (0.07, 0.05), (0, 0.09)], 12)
    coil(s, -4.6, -4.5, 0.34, 5)
    coil(s, 4.6, -5.6, 0.3, 3)
    post(s, S("planks", "6a5a4c"), -7.2, -4.9, 2.4, "ffb050", 2.6, 0.5, 0.4, 150)
    post(s, S("planks", "6a5a4c"), 6.6, -5.4, 2.2, "ffb050", 2.6, 0.5, 2.4, 150)
    s.lamp(0, -5.5, 2.6, "50d0c8", 90, 0.8, 1.6, 8)
    kelp(s, S("grass", "4c7058"), Vector((3.6, -5.2, 0.02)), 0.9)
    chain(s, (7.6, -2.0, 0.3), (4.6, -3.0, 0.03), 0.2, None, 1.5)
    s.touch("splash", -5.6, -3.6, 0.4, 1.2)
    s.touch("fish", 4.9, -4.6, 0.2, 0.6)
    s.touch("fish", 5.7, -4.3, 0.2, 0.6)
    s.touch("fish", -4.4, -5.4, 0.2, 0.6)
    s.touch("compass", 0, 1.2, 0.0, 1.0)


@own
def edge(s):
    pass                                   # (nobody fights there: it's only in the story)


@own
def crypt(s):
    f = Floor(s, *[bpy_m for bpy_m in _of(s, "cobble", "blocks", "tiles", "marble")])
    bl, bn = S("rock", "3c3444"), S("plaster", "c8bca0")
    # A seal let into the floor: rings of black stone, runes with something behind them, a skull in the middle
    f.ring(bl, 3.2, 0.42, up=0.02)
    f.ring(bl, 1.35, 0.30, up=0.02)
    f.ring(Glow("a040ff", 1.5), 3.44, 0.03, up=0.03)
    f.ring(Glow("a040ff", 1.5), 2.96, 0.03, up=0.03)
    for i, r in enumerate("ᚠᚢᚦᚨᚱᚲ"):                                       # (strokes, not letters: no font has them)
        for j in range(3):
            a = TAU * (i * 3 + j) / 18
            c = (3.2 * math.cos(a), 1.2 + 3.2 * math.sin(a))
            d, u = Vector((math.cos(a), math.sin(a))), Vector((-math.sin(a), math.cos(a)))
            P = lambda x, y: (c[0] + d.x * y + u.x * x, c[1] + d.y * y + u.y * x)              # noqa: E731
            g = Glow("c070ff", 2.4)
            f.band(g, [P(0, -0.13), P(0, 0.13)], 0.028, 0.032)
            for k in range(1 + (i + j) % 3):
                f.band(g, [P(0, 0.12 - 0.09 * k), P(0.09 if (i + k) % 2 else -0.09, 0.03 - 0.09 * k)], 0.026, 0.032)
    for k in range(6):
        a = TAU * k / 6 + HALF
        f.band(bl, [(1.45 * math.cos(a), 1.2 + 1.45 * math.sin(a)), (3.0 * math.cos(a), 1.2 + 3.0 * math.sin(a))], 0.16, 0.018)
    s.lamp(0, 1.2, 0.5, "9040ff", 40, 0.8, 0)
    m = Glow("7a30d0", 0.9)
    f.shape(m, [(0.72 * math.cos(t), 0.86 * math.sin(t) + 0.2) for t in [math.pi * i / 10 - 0.5 for i in range(14)]] + [(-0.3, -0.75), (0.3, -0.75)], 0.03)
    for sx in (-0.29, 0.29):
        f.shape(bl, [(0.2 * math.cos(TAU * i / 12) + sx, 0.22 * math.sin(TAU * i / 12) + 0.28) for i in range(12)], 0.04)
    f.shape(bl, [(-0.09, -0.10), (0.09, -0.10), (0, 0.12)], 0.04)
    for i in range(4):
        f.band(bl, [(-0.21 + 0.14 * i, 0.46), (-0.21 + 0.14 * i, 0.74)], 0.03, 0.04)
    # Graves broken open, bones, candles burnt down, lamps hanging
    st = S("blocks", "8c80a0")
    for x, y, a, op in ((-5.4, -4.2, 0.5, 0.5), (5.8, -4.6, -0.4, 0.3), (6.3, 0.6, 1.5, 0.45)):
        q = T(x, y, 0) @ RZ(a)
        for sx, sy, w, d in ((-0.55, 0, 0.14, 2.2), (0.55, 0, 0.14, 2.2), (0, -1.1, 1.24, 0.14), (0, 1.1, 1.24, 0.14)):
            slab(s, st, q, w, d, 0.75, (sx, sy, 0.375))
        slab(s, S("canvas", "0a080c"), q, 1.0, 2.1, 0.02, (0, 0, 0.45))
        slab(s, st, q @ T(op, 0.2, 0.82) @ RZ(0.25), 1.36, 2.4, 0.16)
        slab(s, S("blocks", "a098b0"), q @ T(op, 0.2, 0.92) @ RZ(0.25), 0.18, 1.6, 0.05)
        slab(s, S("blocks", "a098b0"), q @ T(op, 0.2, 0.92) @ RZ(0.25), 0.8, 0.18, 0.05, (0, 0.4, 0))
        s.tube(bn, [q @ Vector((-0.3, -0.6, 0.5)), q @ Vector((-0.55, -0.7, 0.86)), q @ Vector((-0.75, -0.72, 0.66))], [0.03, 0.025, 0.03], 7)
        candles(s, x - 1.0, y - 0.6, 7, "c060ff")
        s.lamp(x - 0.4, y, 1.3, "b060ff", 70, 0.3, 1.6, 5)
    for i, (x, y) in enumerate(((-4.4, -5.3), (4.4, -5.4), (-6.8, 0.4), (2.6, -5.0), (-2.2, -5.3), (4.9, 2.4))):
        candles(s, x, y, 9)
        for j in range(4):
            skull(s, x + s.r.uniform(-0.5, 0.5), y + s.r.uniform(-0.3, 0.3), 0, s.r.uniform(-0.8, 0.8), 1.2)
    s.lamp(-4.4, -5.0, 0.8, "ffa050", 70, 0.2, 1.8, 5)
    s.lamp(4.4, -5.0, 0.8, "ffa050", 70, 0.2, 1.8, 5)
    bones(s, spots(s, 60, -7, -6, 7, 6, lambda x, y: math.hypot(x, y - 1.2) < 3.6))
    for i in range(12):                                                      # candles that don't need a table
        a = TAU * i / 12
        with s.moving("float", 0.8 + 0.05 * i, 5.3 * math.cos(a) * 1.05, 1.0 + 4.6 * math.sin(a), 1.7 + 0.5 * math.sin(i * 2.4)):
            s.turned(S("plaster", "d8ccb0"), 0, 0, 0, [(0, 0), (0.05, 0.01), (0.045, 0.24), (0, 0.23)], 10)
            s.turned(Glow("ffb868", 4), 0, 0, 0.25, [(0, 0), (0.016, 0.025), (0, 0.09)], 7)
    s.rubble(S("blocks", "8c80a0"), -7, -6, 7, 6, 80, 0.04, 0.2)
    s.touch("runes", 0, 1.2, 0.0, 1.2)
    s.touch("ghost", -5.4, -4.2, 0.6, 1.0)
    s.touch("ghost", 5.8, -4.6, 0.6, 1.0)
    s.touch("ghost", 6.3, 0.6, 0.6, 1.0)


def _of(s, *surfaces):
    """The set's own materials made of these, whatever their tint."""
    import bpy
    return [bpy.data.materials[n] for n in s.under if n.startswith("S|") and n.split("|")[1] in surfaces]


@own
def graveyard(s):
    f = Floor(s, *_of(s, "soil", "grass", "cobble"))
    st, gl = S("blocks", "a0a8b4"), Glow("60ffc0", 1.7)
    # A round of old flags, sunk and split, the light of what's under them in the joints
    for r0, r1, n in ((0.0, 0.9, 1), (1.0, 2.05, 7), (2.15, 3.35, 12)):
        for i in range(n):
            a0, a1 = TAU * i / n + 0.03 / max(r0, 0.4), TAU * (i + 1) / n - 0.03 / max(r0, 0.4)
            if n > 1 and s.r.random() < 0.08:
                continue
            k = 8 if n > 1 else 28
            pts = [(r1 * math.cos(a0 + (a1 - a0) * j / k), r1 * math.sin(a0 + (a1 - a0) * j / k)) for j in range(k + 1)]
            if n > 1:
                pts += [(r0 * math.cos(a1 - (a1 - a0) * j / k), r0 * math.sin(a1 - (a1 - a0) * j / k)) for j in range(k + 1)]
            f.shape(st if s.r.random() < 0.7 else S("blocks", "848c98"), pts, 0.05 + s.r.uniform(-0.015, 0.02))
    f.ring(gl, 0.95, 0.05, up=0.042)
    f.ring(gl, 2.10, 0.05, up=0.042)
    f.ring(S("blocks", "7c8490"), 3.55, 0.28, up=0.045)
    dk = S("rock", "50586a")
    f.shape(dk, [(-0.09, -0.62), (0.09, -0.62), (0.09, 0.12), (0.42, 0.12), (0.42, 0.30), (0.09, 0.30), (0.09, 0.64), (-0.09, 0.64), (-0.09, 0.30), (-0.42, 0.30), (-0.42, 0.12), (-0.09, 0.12)], 0.075)
    s.lamp(0, 1.2, 0.6, "50ffb8", 50, 0.8, 0)
    # Stones crowding in, one with a hand come up beside it, a fence down, crows
    for i, (x, y, h, t) in enumerate(((-5.2, -0.6, 1.0, 0.12), (-6.4, -1.7, 1.2, -0.1), (-5.0, -2.6, 0.8, 0.2), (-6.0, -4.6, 0.9, -0.15), (5.4, -0.8, 1.1, -0.14), (6.5, -2.0, 1.0, 0.1), (5.6, -2.5, 0.8, 0.2), (6.2, -4.7, 1.0, -0.2), (-7.4, -3.4, 1.3, 0.05), (7.4, 0.5, 1.4, 0.06))):
        z = f.z(x, y)
        q = T(x, y, z - 0.1) @ RZ(s.r.uniform(-0.35, 0.35) - x * 0.03) @ RY(t) @ RX(-0.08)
        m = S("blocks", s.r.choice(["9098a4", "a0a8b0", "7c8490"]))
        if i % 3 == 0:
            slab(s, m, q, 0.17, 0.15, h * 1.25, (0, 0, h * 0.62))
            slab(s, m, q, 0.66, 0.15, 0.17, (0, 0, h * 0.86))
        else:
            b = bmesh.new()
            pts = [(-0.34, 0), (0.34, 0)] + [(0.34 * math.cos(math.pi * j / 10), h - 0.34 + 0.34 * math.sin(math.pi * j / 10)) for j in range(11)]
            fr, bk = ([b.verts.new((px, yy, pz)) for px, pz in pts] for yy in (-0.08, 0.08))
            b.faces.new(fr)
            b.faces.new(bk[::-1])
            for j in range(len(pts)):
                b.faces.new((fr[j], bk[j], bk[(j + 1) % len(pts)], fr[(j + 1) % len(pts)]))
            s.pour(b, m, q)
            text(s, S("rock", "3c4450"), s.r.choice(["R.I.P.", "1987", "GONE", "HE OWED"]), q @ T(0, -0.09, h * 0.6), 0.16, 0.006, 0.52)
        s.rock(S("soil", "6c7068"), x, y - 0.75, z - 0.12, 0.85, 1.3, 0.34, i, 0.2, 3, 0, True)
        if i % 2:
            candles(s, x + 0.4, y - 0.4, 4, "80ffc8")
    gr = S("plaster", "7c9080")
    for x, y in ((-5.0, -3.5), (5.7, -3.4)):                                 # somebody on the way up
        z = f.z(x, y)
        s.tube(gr, [(x, y, z - 0.1), (x + 0.03, y, z + 0.28), (x + 0.02, y - 0.02, z + 0.4)], [0.05, 0.035, 0.05], 8)
        for k in range(5):
            a = -0.9 + 0.45 * k
            s.tube(gr, [(x + 0.02 + 0.03 * k - 0.06, y - 0.02, z + 0.4), (x + 0.02 + 0.09 * math.sin(a), y - 0.05, z + 0.5), (x + 0.02 + 0.11 * math.sin(a), y - 0.12, z + 0.53)], [0.015, 0.012, 0.007], 6)
    for x, y, a in ((-7.6, -5.2, 0.2), (4.6, -5.8, -0.1)):
        q = T(x, y, 0.1) @ RZ(a) @ RX(-0.5)
        for i in range(12):
            s.tube(S("plates", "50545c"), [q @ Vector((0.17 * i, 0, 0)), q @ Vector((0.17 * i, 0, 1.0)), q @ Vector((0.17 * i, 0, 1.15))], [0.016, 0.016, 0.003], 5)
        for z in (0.15, 0.85):
            s.tube(S("plates", "50545c"), [q @ Vector((0, 0, z)), q @ Vector((1.9, 0, z))], 0.02, 5)
    post(s, S("plates", "3c4048"), -4.7, -5.4, 2.0, "80ffc8", 2.4, 0.4, 0.6, 120)
    post(s, S("plates", "3c4048"), 7.0, -3.6, 2.2, "80ffc8", 2.2, 0.4, 2.8, 120)
    for i in range(5):
        with s.moving("wisp", 0.5 + 0.08 * i, [-5.6, 5.3, -6.9, 6.9, 0.6][i], [1.6, 2.2, -2.4, -1.2, 7.6][i], 1.3 + 0.2 * i):      # lights with nobody holding them
            s.turned(Glow("90ffd8", 2.6), 0, 0, 0, [(0, -0.05), (0.05, -0.02), (0.06, 0.02), (0.03, 0.10), (0, 0.24)], 12)
    grass(s, S("grass", "7c8c78"), [(x, y, f.z(x, y)) for x, y in spots(s, 260, -8, -6, 8, 7, lambda x, y: math.hypot(x, y - 1.2) < 3.8)], 0.3, 8, 0.12)
    leaves(s, spots(s, 150, -7, -6, 7, 6, None), ["6c4c34", "7c5c3c", "4c3c34"], 0.05, 0.09)
    s.touch("ghost", 0, 1.2, 0.0, 1.0)
    s.touch("ghost", -5.0, -3.5, 0.3, 0.6)
    s.touch("ghost", 5.7, -3.4, 0.3, 0.6)
    s.touch("birds", 6.4, -1.9, 0.9, 0.7)


@own
def clocktower(s):
    f = Floor(s, *_of(s, "planks"))
    br, dk, iv = S("brass", "c0a880"), S("planks", "4a3a30"), S("plaster", "d0c4a4")
    # A clock laid in the floor, as wide as the table, its works turning under glass at the middle
    f.ring(dk, 3.0, 0.92, up=0.012)
    f.ring(br, 3.5, 0.09, up=0.022)
    f.ring(br, 2.5, 0.07, up=0.022)
    for i in range(60):
        a = TAU * i / 60
        f.band(br, [(r * math.cos(a), 1.2 + r * math.sin(a)) for r in ((3.28 if i % 5 else 3.18), 3.44)], 0.05 if i % 5 == 0 else 0.02, 0.022)
    for i, n in enumerate(("XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI")):
        a = HALF - TAU * i / 12
        f.words(iv, n, 2.84 * math.cos(a), 1.2 + 2.84 * math.sin(a), 0.42, a - HALF)
    s.turned(S("canvas", "14100c"), 0, 1.2, 0.012, [(0, 0), (1.55, 0)], 48)
    f.ring(br, 1.6, 0.16, up=0.03)
    for x, y, r, v in ((-0.55, 1.5, 0.78, 0.5), (0.62, 1.75, 0.52, -0.75), (0.42, 0.62, 0.66, -0.59), (-0.6, 0.45, 0.4, 0.97)):
        with s.moving("spin", v, x, y, 0.045):
            s.gear(br, 0, 0, 0, r, 0.05, int(r * 26), RX(HALF))
    for a, l, w in ((HALF - 0.5, 2.2, 0.13), (HALF + 0.9, 1.5, 0.17)):
        q = T(0, 1.2, 0.10) @ RZ(a)
        slab(s, dk, q, l, w, 0.03, (l / 2 - 0.2, 0, 0))
        grid(s, dk, [[q @ Vector((l - 0.35, -w * 1.3, 0.016)), q @ Vector((l - 0.35, w * 1.3, 0.016))], [q @ Vector((l + 0.12, -0.005, 0.016)), q @ Vector((l + 0.12, 0.005, 0.016))]])
    s.turned(br, 0, 1.2, 0.08, [(0.2, 0), (0.18, 0.06), (0, 0.09)], 24)
    # Great wheels standing in the floor at either hand, turning; benches of works
    for x, y, r, v in ((-7.0, -1.6, 1.5, 0.3), (7.0, -4.2, 1.7, -0.28), (-6.9, -4.4, 1.2, -0.4)):
        with s.moving("roll", v, x, y, 0.55, HALF * 0.9 if x < 0 else -HALF * 0.9):
            s.gear(br, 0, 0, 0, r, 0.26, int(r * 15))
        s.box(dk, x, y, 0, 0.9, r * 1.4, 0.34, 0, 0.03)
    wd = S("planks", "7c6048")
    s.box(wd, 6.3, 0.5, 0.74, 1.0, 1.9, 0.08, 0, 0.02)
    for sx in (-0.4, 0.4):
        for sy in (-0.8, 0.8):
            s.box(wd, 6.3 + sx, 0.5 + sy, 0, 0.1, 0.1, 0.74, 0, 0)
    for i in range(16):
        s.gear(br, 6.3 + s.r.uniform(-0.4, 0.4), 0.5 + s.r.uniform(-0.8, 0.8), 0.84, s.r.uniform(0.05, 0.15), 0.02, 14, RX(HALF))
    for i, (x, y) in enumerate(((-4.9, -5.2), (4.7, -5.4), (-5.3, 0.4), (3.0, -5.2))):
        s.crate(x, y, 0, 0.62, i * 0.7, "8c7050")
        for j in range(7):
            s.gear(br, x + s.r.uniform(-0.6, 0.6), y + s.r.uniform(-0.5, 0.5), 0.03, s.r.uniform(0.08, 0.22), 0.03, 16, RX(HALF))
        for j in range(3):
            s.gear(br, x, y, 0.64 + 0.04 * j, 0.24 - 0.05 * j, 0.03, 16, RX(HALF))
    for x, y in ((-5.8, -3.0), (5.4, -2.6)):
        s.tube(br, [(x, y, 0), (x, y, 1.5)], 0.03, 8)
        s.turned(br, x, y, 0, [(0, 0.04), (0.18, 0.03), (0.2, 0)], 20)
        s.turned(Glow("ffb860", 2.6), x, y, 1.5, [(0.05, 0), (0.13, 0.08), (0.13, 0.2), (0.05, 0.3)], 16)
        s.lamp(x * 0.95, y, 1.7, "ffb060", 110, 0.15, 2.2, 6)
    for x in (-3.9, 3.9):                                                    # pipes let into the boards, steam gone cold
        s.pipe(S("brass", "a08868"), [(x * 1.02, -6, 0.07), (x * 1.02, -2.2, 0.07), (x * 1.24, -1.6, 0.07), (x * 1.24, 4.2, 0.07)], 0.06)
    s.touch("gears", 0, 1.2, 0.1, 1.5)
    s.touch("gears", -7.0, -1.6, 0.8, 1.4)
    s.touch("gears", 7.0, -4.2, 0.8, 1.4)


@own
def frozen(s):
    f = Floor(s, S("ice", "98a8b8"))
    wh, bl = S("snow", "c8d4e0"), Glow("58c8ff", 0.8)
    # Something was carved here: a snowflake as wide as the pond, still lit from below, and cracks running from it
    f.ring(wh, 3.4, 0.12, up=0.012, worn=0.2)
    f.ring(bl, 3.24, 0.045, up=0.012)
    for k in range(6):
        a = TAU * k / 6 + HALF
        d = lambda r, t: (r * math.cos(a) - t * math.sin(a), 1.2 + r * math.sin(a) + t * math.cos(a))    # noqa: E731
        f.band(wh, [d(0.35, 0), d(3.0, 0)], 0.13, 0.014)
        f.band(bl, [d(0.4, 0), d(2.95, 0)], 0.035, 0.022)
        for r, l in ((1.0, 0.42), (1.65, 0.66), (2.3, 0.46)):
            for sg in (-1, 1):
                f.band(wh, [d(r, 0), d(r + l * 0.6, sg * l)], 0.09, 0.014)
                f.band(bl, [d(r, 0), d(r + l * 0.55, sg * l * 0.92)], 0.025, 0.022)
    f.shape(wh, star(6, 0.52, 0.28), 0.018)
    s.lamp(0, 1.2, 0.5, "58c8ff", 40, 1.0, 0)
    for x, y, a in ((-3.4, 0.2, 3.4), (3.4, 2.0, 0.2), (2.4, -1.6, -0.9), (-2.4, -1.4, 4.0), (-2.6, 3.6, 2.4)):
        for line in fork(s, x, y, a, 3.4, 2):
            f.band(S("ice", "d8e8f4"), line, 0.035, 0.01, fine=9)
    # Drifts round the near side, ice spears, a fishing hole with its lamp, a sledge
    for i in range(26):
        x = s.r.choice((-1, 1)) * s.r.uniform(4.6, 9.0) if i < 17 else s.r.uniform(-7, 7)
        y = s.r.uniform(-5.6, 0.5) if i < 17 else s.r.uniform(-7.2, -5.6)
        k = s.r.uniform(0.9, 2.3)
        s.rock(wh, x, y, -0.22 * k, k * 1.5, k, k * 0.5, i + 90, 0.22, 4, i, True)
    sp = S("ice", "a8d0e8")
    for x, y, n in ((-6.4, -2.2, 8), (6.9, -2.4, 9), (-5.4, -5.0, 6), (5.6, -5.3, 6)):
        for i in range(n):
            a, h = s.r.uniform(0, TAU), s.r.uniform(0.5, 1.7)
            o = Vector((x + 0.5 * math.cos(a), y + 0.4 * math.sin(a), -0.1))
            s.tube(sp, [o, o + Vector((0.35 * h * math.cos(a), 0.35 * h * math.sin(a), h))], [0.17 * h ** 0.5, 0.004], 6)
        s.lamp(x, y, 0.7, "70d0ff", 60, 0.4, 1.4, 5)
    hx, hy = 5.4, 0.4
    s.turned(S("canvas", "081828"), hx, hy, 0.012, [(0, 0), (0.52, 0)], 30)
    for i in range(15):
        a = TAU * i / 15
        s.rock(wh, hx + 0.6 * math.cos(a), hy + 0.6 * math.sin(a), -0.05, 0.3, 0.26, 0.24, i, 0.25, 3, a, True)
    s.box(S("planks", "8a6c50"), hx + 0.2, hy + 1.1, 0, 0.7, 0.35, 0.42, 0.2, 0.02)
    s.tube(S("planks", "a08868"), [(hx + 0.6, hy + 0.9, 0.3), (hx - 0.1, hy + 0.1, 1.1)], [0.02, 0.008], 6)
    s.cable((hx - 0.1, hy + 0.1, 1.1), (hx, hy, 0.02), 0.0, 0.003)
    for j in range(4):
        fish(s, T(hx + 0.9 + 0.13 * j, hy + 0.2, 0.05) @ RY(HALF), 0.42, "98b0bc")
    wd = S("planks", "9a6c4c")
    q = T(-5.6, -0.4, 0.05) @ RZ(1.2)
    for sy in (-0.32, 0.32):
        s.tube(wd, [q @ Vector((-1.0, sy, 0.03)), q @ Vector((0.8, sy, 0.03)), q @ Vector((1.15, sy, 0.2)), q @ Vector((1.05, sy, 0.42))], 0.03, 7, 14)
        for x in (-0.7, 0, 0.6):
            s.tube(wd, [q @ Vector((x, sy, 0.03)), q @ Vector((x, sy, 0.3))], 0.02, 5)
    for i in range(6):
        slab(s, wd, q, 1.9, 0.10, 0.03, (-0.05, -0.3 + 0.12 * i, 0.32))
    sacks(s, [(-5.7, -0.7, 0.34), (-5.5, 0.0, 0.34)], "8a7458")
    post(s, S("planks", "6a5a50"), -4.6, -4.9, 2.0, "ffa050", 2.6, 0.4, 0.6, 170)
    post(s, S("planks", "6a5a50"), 7.6, -4.6, 2.2, "ffa050", 2.4, 0.4, 2.7, 170)
    flag(s, S("canvas", "9a2c38"), 7.4, -0.6, 2.8, 0.9, 1.3, math.pi, 3, 0.4)
    s.touch("runes", 0, 1.2, 0.0, 1.0)
    s.touch("fish", 5.4, 0.4, 0.05, 0.7)
    s.touch("snow", -6.4, -5.2, 0.3, 1.2)
    s.touch("snow", 7.4, -3.2, 0.3, 1.2)


@own
def casino(s):
    f = Floor(s, *_of(s, "carpet"))
    go, bk, iv, gr = S("brass", "d0b880"), S("carpet", "201418"), S("plaster", "d8ccb0"), S("carpet", "1c6040")
    # The whole floor's a roulette wheel: numbers round the rim, the clubs, hearts, spades and diamonds inside it
    f.ring(bk, 3.22, 0.86, up=0.008)
    n = 38
    order = [0, 28, 9, 26, 30, 11, 7, 20, 32, 17, 5, 22, 34, 15, 3, 24, 36, 13, 1, 0, 27, 10, 25, 29, 12, 8, 19, 31, 18, 6, 21, 33, 16, 4, 23, 35, 14, 2]
    for i in range(n):
        a0, a1 = HALF - TAU * i / n, HALF - TAU * (i + 1) / n
        m = gr if order[i] == 0 else S("carpet", "a81c28") if i % 2 else bk
        f.shape(m, [(r * math.cos(a), r * math.sin(a)) for r, a in ((2.84, a0), (3.2, a0), (3.62, a0), (3.62, a1), (3.2, a1), (2.84, a1))], 0.014)
        f.band(go, [(r * math.cos(a0), 1.2 + r * math.sin(a0)) for r in (2.82, 3.64)], 0.022, 0.02)
        am = (a0 + a1) / 2
        f.words(iv, str(order[i]), 3.36 * math.cos(am), 1.2 + 3.36 * math.sin(am), 0.26, am - HALF)
    f.ring(go, 3.66, 0.09, up=0.024)
    f.ring(go, 2.80, 0.07, up=0.024)
    heart = [(0, -0.62), (0.34, -0.22), (0.56, 0.10), (0.52, 0.38), (0.30, 0.50), (0.10, 0.42), (0, 0.26), (-0.10, 0.42), (-0.30, 0.50), (-0.52, 0.38), (-0.56, 0.10), (-0.34, -0.22)]
    club = [(c + 0.25 * math.cos(t), d + 0.25 * math.sin(t)) for c, d, ts in ((0.27, -0.02, (-1.8, -1.0, -0.2, 0.6, 1.4)), (0, 0.38, (0.0, 0.8, 1.57, 2.34, 3.14)), (-0.27, -0.02, (1.74, 2.54, 3.34, 4.14, 4.94))) for t in ts]
    club = [(0.16, -0.6), (0.05, -0.2)] + club + [(-0.05, -0.2), (-0.16, -0.6)]
    spade = [(-x, -y) for x, y in heart[:1]] + [(x, -y - 0.05) for x, y in heart[1:6]] + [(0.05, -0.36), (0.18, -0.64), (-0.18, -0.64), (-0.05, -0.36)] + [(x, -y - 0.05) for x, y in heart[7:]]
    dia = [(0, -0.62), (0.4, 0), (0, 0.62), (-0.4, 0)]
    red = S("plaster", "e02838")
    for i, (sh, m) in enumerate(((heart, red), (club, iv), (dia, red), (spade, iv))):
        a = HALF * i + HALF / 2
        f.shape(m, sh, 0.016, (1.72 * math.cos(a), 1.2 + 1.72 * math.sin(a)), 0, 1.0)
    # Gold everywhere: chips by the stack, a fountain of coins, cards the size of doors, ropes
    ch = list(CHIPS)
    for x, y, k in ((-5.2, -1.2, 1), (-5.8, -4.6, 1.2), (5.4, -5.0, 1.3), (6.0, -1.3, 1.1), (2.6, -5.3, 0.8), (-3.2, -5.4, 0.8), (6.8, -3.2, 1.0)):
        for i in range(7):
            a, d = TAU * i / 7, 0.38 * k * (i > 0)
            px, py, n = x + d * math.cos(a), y + d * math.sin(a), s.r.randint(2, 9)
            for j in range(n):
                chip(s, px + s.r.uniform(-0.008, 0.008), py, 0.055 * k * j, 0.18 * k, 0.052 * k, ch[(i + int(x * 3)) % 6], j + 7 * px, j == n - 1)
    for i in range(260):
        x, y = s.r.choice((s.r.gauss(-6.2, 0.7), s.r.gauss(6.4, 0.7))), s.r.gauss(-2.8, 1.2)
        s.turned(S("brass", "e0c070"), x, y, s.r.uniform(0.0, 0.03), [(0, 0), (0.055, 0), (0.06, 0.006), (0.055, 0.012), (0, 0.012)], 10, RX(s.r.uniform(-0.2, 0.2)), False)
    for i, (x, y, a, t, w, m) in enumerate(((-7.3, -2.2, 1.1, 0.25, "A", red), (-7.5, -3.3, 1.35, 0.3, "K", bk), (7.4, -4.7, -1.1, 0.28, "Q", red))):       # cards leaning on the columns
        q = T(x, y, 0.0) @ RZ(a) @ RX(-t)
        slab(s, iv, q, 0.95, 0.03, 1.4, (0, 0, 0.7))
        text(s, m, w, q @ T(-0.32, -0.02, 1.2), 0.26, 0.004)
        text(s, m, w, q @ T(0, -0.02, 0.7), 0.7, 0.004)
    for x in (-4.6, 4.6):
        for y in (-0.2, 1.9, 4.0):
            s.turned(go, x, y, 0, [(0, 0.03), (0.17, 0.03), (0.18, 0), (0.17, 0.05), (0.03, 0.09), (0.028, 0.88), (0.06, 0.92), (0.045, 0.99), (0, 1.0)], 18)
            if y < 4:
                s.cable((x, y, 0.9), (x, y + 2.1, 0.9), 0.22, 0.032, S("canvas", "8c1c28"))
    s.lamp(-5.6, -3.4, 2.0, "ffc060", 190, 0.6, 2.4, 8)
    s.lamp(5.8, -3.2, 2.0, "ffc060", 190, 0.6, 2.4, 8)
    s.lamp(0, -5.5, 3, "ff5060", 110, 0.8, 1.6, 9)
    s.touch("roulette", 0, 1.2, 0.0, 1.0)
    s.touch("coins", -6.2, -2.8, 0.1, 1.2)
    s.touch("coins", 6.4, -2.8, 0.1, 1.2)


@own
def pit(s):
    f = Floor(s, S("sand", "a4968a"))
    dk, ch, bl = S("plaster", "2c2420"), S("plaster", "b0a690"), S("plaster", "3c1814")
    # Chalk on sand: the ring, the scratch lines, a skull and what's soaked in round it
    f.ring(ch, 3.4, 0.14, worn=0.35)
    f.ring(ch, 3.12, 0.05, worn=0.4)
    for y in (0.45, 1.95):
        f.band(ch, [(-1.7, y), (1.7, y)], 0.10, worn=0.3)
    f.words(ch, "THE PIT", 0, -1.55, 0.62)
    f.words(ch, "LAST ONE UP", 0, 3.65, 0.38)
    f.shape(ch, [(0.44 * math.cos(t), 0.42 * math.sin(t) + 0.12) for t in [math.pi * i / 10 - 0.5 for i in range(14)]] + [(-0.2, -0.45), (0.2, -0.45)], 0.014)
    for sx in (-0.17, 0.17):
        f.shape(dk, [(0.11 * math.cos(TAU * i / 10) + sx, 0.12 * math.sin(TAU * i / 10) + 0.14) for i in range(10)], 0.02)
    for i in range(3):
        f.band(dk, [(-0.1 + 0.1 * i, 0.80), (-0.1 + 0.1 * i, 0.98)], 0.025, 0.02)
    for i in range(17):
        x, y = s.r.uniform(-4.6, 4.6), s.r.uniform(-4, 5)
        k = s.r.uniform(0.10, 0.45)
        ph = s.r.uniform(0, 9)
        f.shape(bl if i % 3 else dk, [((1 + 0.35 * noise.noise(Vector((math.cos(TAU * j / 14) * 1.5 + ph, math.sin(TAU * j / 14) * 1.5, 0)))) * k * math.cos(TAU * j / 14), (1 + 0.35 * noise.noise(Vector((math.cos(TAU * j / 14) * 1.5 + ph, 3, math.sin(TAU * j / 14))))) * k * 0.8 * math.sin(TAU * j / 14)) for j in range(14)], 0.008, (x, y), ph)
    for i in range(46):                                                      # feet dug in
        a, r = s.r.uniform(0, TAU), s.r.uniform(1.2, 4.2)
        x, y, t = r * math.cos(a), 1.2 + r * math.sin(a), s.r.uniform(0, TAU)
        f.shape(dk, [(-0.05, -0.13), (0.05, -0.13), (0.065, 0.05), (0.04, 0.15), (-0.04, 0.15), (-0.065, 0.05)], 0.007, (x, y), t)
    wd, st = S("planks", "8a6a4c"), S("plates", "7c7870")
    # What's been thrown over the wire, the winner's belt on its stool, chains, a rack of what's allowed
    for x, y in ((-5.4, -1.0), (5.4, -1.4)):
        for i in range(3):
            chain(s, (x * 1.13, y - 0.5 + 0.5 * i, 2.7), (x * 1.13, y - 0.4 + 0.5 * i, 0.9), 0, st, 1.4)
    s.box(wd, -5.6, 0.9, 0, 0.12, 1.8, 1.5, 0, 0.02)
    for i in range(5):
        y = 0.2 + 0.35 * i
        s.tube(wd, [(-5.48, y, 0.15), (-5.42, y, 1.25)], [0.045 if i % 2 else 0.03, 0.025], 8)
        if i % 2 == 0:
            s.turned(st, -5.42, y, 1.2, [(0, 0), (0.09, 0.03), (0.11, 0.1), (0.09, 0.17), (0, 0.2)], 14)
            for k in range(9):
                a = TAU * k / 9
                s.tube(st, [(-5.42 + 0.09 * math.cos(a), y + 0.09 * math.sin(a), 1.3), (-5.42 + 0.17 * math.cos(a), y + 0.17 * math.sin(a), 1.32)], [0.02, 0.002], 5)
    s.turned(wd, 5.4, 0.6, 0, [(0, 0.5), (0.26, 0.5), (0.26, 0.56), (0, 0.56)], 20)
    for k in range(4):
        a = TAU * k / 4
        s.tube(wd, [(5.4 + 0.26 * math.cos(a), 0.6 + 0.26 * math.sin(a), 0), (5.4 + 0.17 * math.cos(a), 0.6 + 0.17 * math.sin(a), 0.5)], 0.024, 6)
    s.turned(S("brass", "e0c070"), 5.4, 0.6, 0.57, [(0, 0.03), (0.16, 0.03), (0.2, 0.0)], 26)
    f2 = S("brass", "c0a050")
    for i in range(9):
        a = 0.35 * (i - 4)
        slab(s, f2 if i % 2 else S("canvas", "2c1c18"), T(5.4 + 0.34 * math.sin(a), 0.6 - 0.34 * math.cos(a) + 0.34 - 0.34, 0.585) @ RZ(a), 0.12, 0.14, 0.02)
    for x, y in ((-4.4, -4.6), (4.6, -5.0), (-5.6, -5.0)):
        s.turned(st, x, y, 0, [(0, 0.01), (0.15, 0), (0.2, 0.34), (0.21, 0.34), (0.16, 0.02)], 18)
        cloth(s, S("canvas", "c8bca8"), T(x, y - 0.2, 0.36), 0.3, 0.3, 2, 0.02, 0, 0, x, 8, 5)
        bottle(s, x + 0.4, y, 0, "c8d0d8")
    sacks(s, [(-5.8 + 0.7 * i, -5.9, 0.0) for i in range(4)] + [(3.4 + 0.7 * i, -5.9, 0.0) for i in range(4)] + [(-5.5 + 0.7 * i, -5.9, 0.28) for i in range(3)], "a0907c")
    leaves(s, spots(s, 200, -6, -6, 6, 6, None), ["c8b890", "a03030", "d8d0c0", "3c6a8a"], 0.034)
    paper(s, spots(s, 12, -6, -6, 6, 5.5, lambda x, y: math.hypot(x, y - 1.2) < 3.6))
    s.lamp(-5.4, -4.2, 2.2, "ff9040", 130, 0.4, 2.0, 7)
    s.lamp(5.4, -4.2, 2.2, "ff9040", 130, 0.4, 2.0, 7)
    s.touch("cheer", 0, 9.6, 1.5, 2.6)
    s.touch("cheer", -7.8, 2, 1.5, 2.0)
    s.touch("cheer", 7.8, 2, 1.5, 2.0)
    s.touch("dust", 0, 1.2, 0.0, 1.0)
    s.touch("coins", 5.4, 0.6, 0.6, 0.4)


def water_lantern(s, turn, c):
    """A candle in a box of paper on a little raft: four sheets between posts, a lattice over them, open at the top."""
    q, wood, dark = RZ(turn), S("planks", "8a6448"), S("planks", "5c3c2c")
    at = lambda x, y, z: q @ Vector((x, y, z))                               # noqa: E731
    for j in range(5):                                                       # (the raft: five laths, two battens under them)
        s.box(wood, *at(0, -0.15 + 0.075 * j, -0.03), 0.36, 0.066, 0.022, turn, 0.004)
    for x in (-0.12, 0.12):
        s.box(dark, *at(x, 0, -0.05), 0.03, 0.36, 0.022, turn, 0)
    for k in range(4):
        a = turn + math.pi / 2 * k
        f = lambda x, y, z: RZ(a) @ Vector((x, y, z))                        # noqa: E731, B023
        s.box(Glow(c, 1.5, "paper"), *f(0, 0.115, 0.0), 0.23, 0.006, 0.25, a, 0)
        s.box(dark, *f(0.118, 0.118, -0.01), 0.018, 0.018, 0.30, a, 0.003)
        for z, h in ((0.0, 0.014), (0.242, 0.016)):
            s.box(dark, *f(0, 0.119, z), 0.23, 0.014, h, a, 0)
        for x in (-0.04, 0.04):
            s.box(dark, *f(x, 0.120, 0.0), 0.006, 0.006, 0.25, a, 0)
        s.box(dark, *f(0, 0.120, 0.125), 0.23, 0.006, 0.006, a, 0)
    s.turned(S("plaster", "e8dcc0"), 0, 0, -0.01, [(0, 0), (0.034, 0), (0.032, 0.09), (0, 0.092)], 12)
    s.turned(Glow("ffe0a0", 4), 0, 0, 0.09, [(0, 0), (0.012, 0.014), (0, 0.055)], 8)


@own
def koi(s):
    f = Floor(s, S("cobble", "a09c94"))
    pass
    # The pond comes right up under the table: koi in it, going about their business between the cards, and lily pads
    for i in range(13):
        x, y, k = s.r.uniform(-3.6, 3.6), s.r.uniform(-3.2, 3.4), s.r.uniform(1.0, 1.7)
        with s.moving("swim", s.r.uniform(0.16, 0.34) * s.r.choice((-1, 1)), x, y, -0.005):
            carp(s, 0.62 * k, *[("e06028", "f0e8d8"), ("f0ece0", "d84020"), ("f0ece0", "202024"), ("e8a828", "f0d890"), ("28282c", "d86030")][i % 5], i)
    for i in range(16):
        x, y = s.r.choice((-1, 1)) * s.r.uniform(2.4, 4.6), s.r.uniform(-4.0, 1.2)
        r, a = s.r.uniform(0.14, 0.32), s.r.uniform(0, TAU)
        f.shape(S("grass", s.r.choice(["5c8c4c", "6c9c54", "4c7c50"])), [(0, 0)] + [(r * math.cos(a + 0.25 + 5.78 * j / 16), r * math.sin(a + 0.25 + 5.78 * j / 16)) for j in range(17)], 0.03, (x, y))
        if i % 4 == 0:
            for j in range(9):
                t = TAU * j / 9
                s.tube(S("plaster", "f0a0b8" if i % 8 else "f8e8f0"), [(x, y, 0.04), (x + 0.07 * math.cos(t), y + 0.07 * math.sin(t), 0.09), (x + 0.10 * math.cos(t), y + 0.10 * math.sin(t), 0.16)], [0.012, 0.03, 0.003], 5)
    # Either hand: lanterns, bamboo, a maple shedding, a little shrine, stones in moss
    wd = S("planks", "a03828")
    for x, y, k in ((-6.0, -2.6, 1.0), (6.4, -2.2, 1.0), (-4.9, -5.3, 0.7), (5.0, -5.5, 0.7)):
        for prof in ([(0, 0), (0.34, 0), (0.30, 0.12), (0.12, 0.16), (0.11, 0.62), (0.26, 0.70), (0.28, 0.78), (0, 0.78)], [(0.0, 1.12), (0.18, 1.12), (0.48, 1.10), (0.44, 1.18), (0.16, 1.32), (0.08, 1.40), (0.09, 1.48), (0, 1.55)]):
            s.turned(S("rock", "a4a8a0"), x, y, 0, [(r * k, h * k) for r, h in prof], 6, None, False)
        s.turned(Glow("ffc070", 2.0), x, y, 0.78 * k, [(0.15 * k, 0), (0.15 * k, 0.34 * k)], 6, None, False)
        s.lamp(x - math.copysign(0.4, x), y, 1.0 * k, "ffb060", 100 * k, 0.15, 2.2, 6)
    bam = S("grass", "a0b860")
    for i in range(34):
        x, y = s.r.choice((-1, 1)) * s.r.uniform(6.6, 8.2), s.r.uniform(-5.5, 1.0)
        h, l = s.r.uniform(1.6, 3.4), s.r.uniform(-0.25, 0.25)
        s.tube(bam, [(x, y, 0), (x + l * 0.4, y, h * 0.5), (x + l, y, h)], 0.045, 7)
        for j in range(1, int(h / 0.32)):
            s.ring(bam, x + l * (j * 0.32 / h), y, j * 0.32, 0.044, 0.011, RX(HALF), 9)
        leaves(s, [(x + l + s.r.uniform(-0.5, 0.5), y + s.r.uniform(-0.5, 0.5)) for _ in range(12)], ["88a850", "a0b860", "708c44"], 0.17, h * s.r.uniform(0.7, 1.0))
    s.tree(S("planks", "5c4840"), -7.2, -0.6, 3.2, 4, S("canvas", "d04838"))
    s.tree(S("planks", "5c4840"), 7.6, -4.4, 3.0, 9, S("canvas", "f0a0b8"))
    leaves(s, [(s.r.gauss(-5.6, 1.3), s.r.gauss(-1.4, 1.6)) for _ in range(150)], ["d04838", "e07838", "a83028"], 0.045, 0.03)
    leaves(s, [(s.r.gauss(5.6, 1.3), s.r.gauss(-4.0, 1.4)) for _ in range(150)], ["f0a0b8", "f8c8d4"], 0.032, 0.03)
    for x, y, k in ((-4.7, -3.9, 0.7), (-6.6, -4.6, 1.1), (4.6, -4.3, 0.6), (6.2, -5.4, 1.0), (-5.2, 0.3, 0.6), (5.2, 0.0, 0.7)):
        s.rock(S("rock", "8c948c"), x, y, -0.14 * k, k, k * 0.8, k * 0.8, x + 60, 0.3, 4, x)
        for j in range(4):
            a = TAU * j / 4 + x
            s.rock(S("grass", "7c9450"), x + 0.55 * k * math.cos(a), y + 0.45 * k * math.sin(a), -0.05, 0.5 * k, 0.45 * k, 0.24 * k, j + x, 0.25, 3, a, True)
    grass(s, S("grass", "90a860"), [(s.r.choice((-1, 1)) * s.r.uniform(4.8, 8), s.r.uniform(-6, 1)) for _ in range(120)], 0.26, 9, 0.12)
    for z, w in ((1.9, 2.3), (1.6, 1.9)):
        s.box(wd, 7.0, 0.2, z, 0.16, w, 0.13, 0, 0.02)
    for sy in (-0.7, 0.7):
        s.tube(wd, [(7.0, 0.2 + sy * 1.05, 0), (7.0, 0.2 + sy, 1.95)], 0.08, 10)
    for i in range(8):                                                       # paper lanterns out over the water
        with s.moving("float", 0.6 + 0.07 * i, s.r.uniform(-6, 6), s.r.uniform(3.4, 8.2), -0.02):
            water_lantern(s, 0.4 * i, ["ff9a48", "ff7048"][i % 2])
    s.touch("petals", -7.2, -0.6, 2.4, 1.3)
    s.touch("petals", 7.6, -4.4, 2.2, 1.3)
    s.touch("splash", 0, 0.6, 0.0, 1.2)


@own
def lab(s):
    f = Floor(s, *_of(s, "tiles"))
    st, dk, gn = S("plates", "a0a8b0"), S("plates", "3c444c"), Glow("40ffa0", 1.9)
    ye = S("plates", "d0a030")
    # A containment ring let into the tiles, the warning on it, light in its seams
    f.ring(dk, 3.3, 0.62, up=0.014)
    f.ring(st, 3.62, 0.07, up=0.03)
    f.ring(st, 2.98, 0.07, up=0.03)
    f.ring(gn, 2.86, 0.035, up=0.02)
    for i in range(24):
        a = TAU * i / 24
        if i % 6 in (0, 1, 2):
            f.shape(ye, [(3.06, -0.09), (3.06, 0.10), (3.54, 0.28), (3.54, 0.08)], 0.022, turn=a)
        elif i % 6 == 4:
            f.ring(gn, 3.3, 0.10, a0=a - 0.10, a1=a + 0.10, up=0.024)
    for k in range(3):                                                       # biohazard, near enough
        a = HALF + TAU * k / 3
        c = (0.78 * math.cos(a), 0.78 * math.sin(a))
        f.ring(dk, 0.66, 0.24, (c[0], 1.2 + c[1]), a - 2.35, a + 2.35, 0.018)
        f.band(dk, [(0.2 * math.cos(a + math.pi), 1.2 + 0.2 * math.sin(a + math.pi)), (1.25 * math.cos(a + math.pi), 1.2 + 1.25 * math.sin(a + math.pi))], 0.14, 0.018)
    f.ring(dk, 1.02, 0.12, up=0.020)
    f.words(dk, "CONTAINMENT 22", 0, -1.55, 0.36)
    # Pods either hand with somebody in them, a robot arm, drums, cables down to the ring
    for x, y, a in ((-6.4, -4.2, 0.9), (6.5, -4.3, -0.9)):
        q = T(x, y, 0) @ RZ(a)
        s.tube(dk, [q @ Vector((0, 1.1, 0.35)), q @ Vector((0, -1.1, 0.35))], [0.62, 0.62], 18)
        s.tube(st, [q @ Vector((0, 1.25, 0.42)), q @ Vector((0, 0.95, 0.42))], 0.68, 20)
        s.tube(st, [q @ Vector((0, -0.95, 0.42)), q @ Vector((0, -1.25, 0.42))], 0.68, 20)
        rows = [[q @ Vector((0.56 * math.cos(t), yy, 0.45 + 0.56 * math.sin(t))) for t in [math.pi * j / 14 for j in range(15)]] for yy in (-0.95, 0.95)]
        grid(s, paint("Glass|40ffa8"), rows)
        s.tube(Glow("209060", 0.7, "tank"), [q @ Vector((0, 0.9, 0.5)), q @ Vector((0, -0.9, 0.5))], 0.36, 14)
        s.lamp(x - math.copysign(0.7, x), y, 1.3, "40ff9c", 110, 0.4, 2.2, 6)
        for k in range(3):
            cable(s, [q @ Vector((-0.3 + 0.3 * k, 1.3, 0.3)), q @ Vector((-0.5 + 0.4 * k, 1.9, 0.04)), (x * 0.72, y + 2.2 + 0.2 * k, 0.03), (x * 0.52, y + 3.2 + 0.4 * k, 0.03)], 0.035, "2c3034")
    q = T(6.1, -0.4, 0)
    s.turned(ye, 6.1, -0.4, 0, [(0, 0), (0.5, 0), (0.5, 0.15), (0.34, 0.25), (0.3, 0.6), (0, 0.62)], 24)
    with s.moving("swing", 0.7, 6.1, -0.4, 0.62):
        s.tube(ye, [(0, 0, 0), (0.15, 0, 1.3)], [0.2, 0.15], 12)
        s.turned(dk, 0, 0, 0, [(0, -0.2), (0.22, -0.2), (0.22, 0.2), (0, 0.2)], 18, T(0.15, 0, 1.3) @ RX(HALF))
        s.tube(ye, [(0.15, 0, 1.3), (-1.1, 0, 1.75)], [0.15, 0.10], 12)
        s.turned(dk, 0, 0, 0, [(0, -0.14), (0.15, -0.14), (0.15, 0.14), (0, 0.14)], 16, T(-1.1, 0, 1.75) @ RX(HALF))
        s.tube(st, [(-1.1, 0, 1.75), (-1.45, 0, 1.2)], [0.08, 0.05], 10)
        for sy in (-0.08, 0.08):
            s.tube(st, [(-1.45, sy, 1.2), (-1.55, sy * 1.8, 1.05), (-1.52, sy * 0.6, 0.92)], 0.022, 6)
        s.box(Glow("ff4030", 4), -1.1, -0.16, 1.72, 0.05, 0.03, 0.05, bevel=0)
    del q
    for i, (x, y) in enumerate(((-5.2, -0.6), (-5.7, -0.1), (-4.8, -5.5), (4.7, -5.4), (3.9, -5.7))):
        drum(s, x, y, 0.8, i)
    for x, y, r in ((-4.7, -1.2, 0.6), (4.3, -4.7, 0.5), (-3.9, -5.0, 0.4)):    # something's got out
        f.shape(Glow("60ff50", 0.8, "tank"), [(r * (1 + 0.3 * math.sin(i * 2.1 + x)) * math.cos(TAU * i / 16), r * 0.75 * (1 + 0.3 * math.cos(i * 1.7)) * math.sin(TAU * i / 16)) for i in range(16)], 0.012, (x, y))
        s.lamp(x, y, 0.4, "60ff50", 24, 0.3, 1.0, 4)
    for y in (-3.6, -1.0, 1.8, 4.4):
        for sx in (-1, 1):
            s.box(gn, sx * 4.35, y, 0.0, 0.05, 1.2, 0.02, bevel=0)
    s.touch("goo", -4.7, -1.2, 0.1, 0.7)
    s.touch("goo", 4.3, -4.7, 0.1, 0.6)
    s.touch("bubbles", -6.4, -4.2, 0.6, 1.1)
    s.touch("bubbles", 6.5, -4.3, 0.6, 1.1)
    s.touch("circuit", 0, 1.2, 0.0, 1.2)


@own
def observatory(s):
    f = Floor(s, *_of(s, "marble"))
    br, nv, gl = S("brass", "d0b888"), S("marble", "2c2c5c"), Glow("b0a0ff", 1.6)
    # The sky, inlaid: midnight stone, the constellations in it, the planets going round over it
    f.shape(nv, [(3.36 * math.cos(TAU * i / 64), 3.36 * math.sin(TAU * i / 64)) for i in range(64)], 0.010)
    for r in (1.05, 1.75, 2.5):
        f.ring(br, r, 0.03, up=0.018)
    for i in range(150):
        a, r = s.r.uniform(0, TAU), 3.25 * math.sqrt(s.r.random())
        f.shape(gl, star(4, 1, 0.3), 0.020, (r * math.cos(a), 1.2 + r * math.sin(a)), a, s.r.choice([0.02, 0.03, 0.03, 0.055]))
    for line in ([(-2.4, 0.4), (-1.9, 1.0), (-1.3, 1.1), (-0.9, 0.6), (-1.0, -0.2), (-0.4, -0.5), (-0.5, 0.2), (-0.9, 0.6)], [(0.6, 2.4), (1.1, 1.8), (1.9, 1.9), (2.3, 1.2), (1.7, 0.7), (1.1, 1.8)], [(0.8, -2.2), (1.4, -1.5), (2.2, -1.4), (2.0, -0.6)], [(-1.8, -1.9), (-1.2, -1.4), (-0.4, -2.2), (-1.2, -1.4), (-1.6, -0.9)]):
        f.band(br, [(x, 1.2 + y) for x, y in line], 0.022, 0.018)
        for x, y in line:
            f.shape(gl, star(8, 0.10, 0.035), 0.024, (x, 1.2 + y))
    f.shape(br, star(16, 0.62, 0.36), 0.022)
    f.shape(Glow("ffd890", 1.7), [(0.32 * math.cos(TAU * i / 20), 0.32 * math.sin(TAU * i / 20)) for i in range(20)], 0.030)
    for i, (r, k, t, v) in enumerate(((1.05, 0.09, "c07858", 0.55), (1.75, 0.13, "6890d0", 0.32), (2.5, 0.2, "d0a868", 0.19))):
        with s.moving("spin", v, 0, 1.2, 0.0):
            a = 2.1 * i + 0.6
            s.turned(S("marble", t), r * math.cos(a), r * math.sin(a), 0.03, [(0, 0), (k * 0.7, k * 0.3), (k, k), (k * 0.7, k * 1.7), (0, k * 2)], 20)
            if i == 2:
                s.ring(br, r * math.cos(a), r * math.sin(a), 0.03 + k, k * 1.6, 0.012, RX(HALF - 0.3), 30)
    # Book stacks, globes, a sextant's worth of brass, star charts let fall
    for i, (x, y, n) in enumerate(((-5.6, -1.4, 9), (-6.2, -4.2, 12), (5.4, -4.9, 10), (6.4, -1.2, 11), (-4.6, -5.2, 6), (4.9, -0.4, 5), (3.4, -5.3, 4))):
        for j in range(n):
            s.box(S("canvas", s.r.choice(["6a2c2c", "2c3c6a", "6a5a30", "2c5a44", "5a3c6a", "8a7a60"])), x + s.r.uniform(-0.05, 0.05), y + s.r.uniform(-0.05, 0.05), 0.085 * j, 0.42, 0.32, 0.075, s.r.uniform(-0.5, 0.5), 0.006)
            s.box(S("plaster", "d0c8b0"), x, y - 0.004, 0.085 * j + 0.012, 0.40, 0.31, 0.05, 0, 0)
    for x, y, k, v in ((-7.0, -2.6, 1.0, 0.25), (6.9, -3.0, 1.15, -0.2)):
        s.turned(S("planks", "6a4838"), x, y, 0, [(0, 0.02), (0.4 * k, 0.02), (0.42 * k, 0), (0.3 * k, 0.1), (0.07 * k, 0.16), (0.06 * k, 0.5 * k), (0, 0.5 * k)], 20)
        s.ring(br, x, y, 0.95 * k, 0.52 * k, 0.03, None, 40)
        s.ring(br, x, y, 0.95 * k, 0.54 * k, 0.025, RX(HALF - 0.2), 40)
        with s.moving("spin", v, x, y, 0.95 * k):
            s.turned(S("marble", "4870a0"), 0, 0, 0, [(0.46 * k * math.sin(math.pi * i / 16), -0.46 * k * math.cos(math.pi * i / 16)) for i in range(17)], 30)
            for i in range(11):
                a, e = s.r.uniform(0, TAU), s.r.uniform(-0.9, 0.9)
                q = RZ(a) @ RY(HALF - e)
                s.rock(S("rock", "9a8c58"), *(q @ Vector((0, 0, 0.44 * k))) - Vector((0, 0, 0.05)), 0.24 * k, 0.22 * k, 0.2 * k, i, 0.4, 2, a)
    for x, y in ((-4.7, -3.6), (5.2, -2.4), (-5.0, 0.7)):
        candles(s, x, y, 7)
        s.lamp(x, y, 0.7, "ffb868", 46, 0.1, 1.4, 5)
    for x, y, t in ((-3.0, -5.0, 0.3), (1.4, -5.4, -0.2), (6.0, -5.7, 0.8)):
        q = T(x, y, 0.02) @ RZ(t)
        grid(s, S("plaster", "b8ac88"), [[q @ Vector((-0.6 + 0.12 * i, -0.4 + 0.2 * j, 0.09 * max(0, abs(i - 5) - 3))) for i in range(11)] for j in range(5)])
        s.ring(S("planks", "5c4838"), x, y, 0.035, 0.26, 0.006, RX(HALF), 24)
    s.lamp(-5, -5, 2.4, "8068ff", 120, 0.8, 1.8, 7)
    s.touch("stars", 0, 1.2, 0.0, 1.3)
    s.touch("stars", -7.0, -2.6, 1.0, 0.7)
    s.touch("stars", 6.9, -3.0, 1.0, 0.7)


@own
def mirror(s):
    f = Floor(s, S("ice", "8c60c0"))
    li, gl, bk = Glow("e0b0ff", 2.2), Glow("9048ff", 1.2), S("marble", "181028")
    # A mirror the size of the table, struck once in the middle: black glass in pieces, light in the breaks
    n = 13
    f.ring(li, 3.5, 0.03, up=0.03)
    f.ring(S("brass", "8c7ca8"), 3.62, 0.18, up=0.03)
    cut = sorted(TAU * (i + s.r.uniform(-0.3, 0.3)) / n for i in range(n))
    mids = [[0.0, 0.55 + s.r.uniform(-0.15, 0.2), 1.5 + s.r.uniform(-0.35, 0.35), 2.5 + s.r.uniform(-0.3, 0.3), 3.44] for _ in cut]
    wob = [[a + s.r.uniform(-0.09, 0.09) for _ in range(5)] for a in cut]
    for i in range(n):
        j = (i + 1) % n
        for k in range(4):
            q = [(mids[i][k], wob[i][k]), (mids[i][k + 1], wob[i][k + 1]), (mids[j][k + 1], wob[j][k + 1] + (TAU if j == 0 else 0)), (mids[j][k], wob[j][k] + (TAU if j == 0 else 0))]
            pts = [(r * math.cos(a), r * math.sin(a)) for r, a in q]
            if k == 3:                                                       # (round at the rim)
                a0, a1 = q[1][1], q[2][1]
                pts = pts[:2] + [(3.44 * math.cos(a0 + (a1 - a0) * e / 5), 3.44 * math.sin(a0 + (a1 - a0) * e / 5)) for e in range(1, 5)] + pts[2:]
            if k == 0:
                pts = pts[1:3] + [(0, 0)]
            c = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
            f.shape(Glow("2c1460", 0.5, "mirror") if s.r.random() < 0.55 else bk, [(c[0] + (x - c[0]) * 0.965, c[1] + (y - c[1]) * 0.965) for x, y in pts], 0.030 + s.r.uniform(0, 0.012))
    f.ring(gl, 1.7, 3.4, up=0.012)                                           # (what shows in the breaks)
    s.lamp(0, 1.2, 0.8, "a050ff", 60, 0.8, 0)
    # Broken arches and stairs going nowhere, hanging; glass standing round the near side
    st, ds = S("marble", "6c5c8c"), S("blocks", "7c6ca0")
    for i, (x, y, h, a) in enumerate(((-6.6, -1.8, 2.0, 0.5), (-5.6, -4.6, 1.5, 0.9), (6.6, -2.0, 2.2, -0.6), (5.6, -4.9, 1.5, -0.9), (-7.4, 0.8, 2.4, 0.2), (7.4, 0.6, 2.4, -0.2))):
        b = bmesh.new()
        w = h * 0.45
        pts = [(-w * 0.5, 0), (w * 0.55, 0), (w * 0.7, h * 0.4), (w * 0.25, h), (-w * 0.35, h * 0.72), (-w * 0.6, h * 0.3)]
        for yy, k in ((-0.03, 1), (0.03, 0.96)):
            b.faces.new([b.verts.new((px * k, yy, pz * k)) for px, pz in (pts if yy < 0 else pts[::-1])])
        s.pour(b, Glow("4020a0", 0.6, "mirror"), T(x, y, -0.1) @ RZ(a) @ RY(0.14 * (-1) ** i) @ RX(-0.15))
        q = T(x, y, -0.1) @ RZ(a) @ RY(0.14 * (-1) ** i) @ RX(-0.15)
        s.tube(li, [q @ Vector((px, -0.04, pz)) for px, pz in pts + pts[:1]], 0.012, 4)
        s.lamp(x * 0.9, y, 1.0, ["b060ff", "ff60d8", "6080ff"][i % 3], 80, 0.4, 1.8, 6)
    for i in range(26):
        x, y = s.r.choice((-1, 1)) * s.r.uniform(4.4, 7.4), s.r.uniform(-6, 5)
        with s.moving("float", s.r.uniform(0.4, 1.0), x, y, s.r.uniform(0.5, 2.2)):
            k = s.r.uniform(0.08, 0.26)
            s.pour(_sliver(s, k), Glow("7040e0", 0.9, "mirror") if i % 2 else S("ice", "a080e0"), RZ(s.r.uniform(0, TAU)) @ RY(s.r.uniform(-0.6, 0.6)))
    for x, y, z in ((-8.6, -4.6, -0.6), (8.4, -3.8, -0.4)):
        with s.moving("float", 0.4, x, y, z):
            for i in range(6):
                s.box(ds, 0.42 * i * (1 if x < 0 else -1), 0, 0.26 * i, 0.5, 1.4, 0.22, 0, 0.02)
            s.rock(st, 0.8 * (1 if x < 0 else -1), 0, -0.7, 2.0, 1.3, 1.0, 3, 0.4, 4)
    s.touch("shard", 0, 1.2, 0.0, 1.3)
    s.touch("shard", -6.6, -1.8, 1.0, 0.9)
    s.touch("shard", 6.6, -2.0, 1.0, 0.9)
    s.touch("shard", -5.6, -4.6, 0.8, 0.8)
    s.touch("shard", 5.6, -4.9, 0.8, 0.8)


def _sliver(s, k):
    b = bmesh.new()
    p = [(0, 0, k * 2.2), (k * 0.7, 0, 0.2 * k), (0.1 * k, 0, -k * 2), (-k * 0.6, 0, -0.1 * k)]
    a, c = b.verts.new((0, -k * 0.22, 0)), b.verts.new((0, k * 0.22, 0))
    v = [b.verts.new(q) for q in p]
    for i in range(4):
        b.faces.new((v[i], v[(i + 1) % 4], a))
        b.faces.new((v[(i + 1) % 4], v[i], c))
    return b


@own
def caldera(s):
    f = Floor(s, S("lava", "bcbcbc"))
    ob, hot, rk = S("rock", "2c2628"), Glow("ff7020", 1.7, "lava"), S("rock", "6c5c58")
    # An altar stone laid across the crust: black glass, a sun cut through to what's underneath
    n = 12
    f.shape(ob, [(3.5 * math.cos(TAU * i / n), 3.5 * math.sin(TAU * i / n)) for i in range(n)], 0.07)
    f.ring(S("rock", "4c4040"), 3.52, 0.26, up=0.085, n=n)
    f.ring(hot, 3.05, 0.07, up=0.085)
    f.ring(hot, 1.42, 0.06, up=0.085)
    for i in range(12):
        a = TAU * i / 12
        P = lambda r, t: (r * math.cos(a + t), r * math.sin(a + t))         # noqa: E731
        if i % 2:
            f.shape(hot, [P(1.6, -0.11), P(2.2, 0.03), P(2.85, 0), P(2.2, 0.10), P(1.6, 0.11)], 0.085)
        else:
            f.shape(hot, [P(1.6, -0.09), P(2.3, 0), P(1.6, 0.09)], 0.085)
    f.shape(hot, star(3, 1.0, 0.24), 0.085)
    f.shape(ob, star(3, 0.52, 0.12), 0.095)
    s.lamp(0, 1.2, 0.7, "ff6018", 60, 0.8, 0)
    # Basalt in columns, broken off at every height; spears of glass; chains down to the altar; braziers
    for cx, cy, w in ((-6.6, -1.8, 1.3), (6.9, -1.9, 1.3), (-5.8, -5.0, 1.0), (5.9, -5.2, 1.0)):
        for i in range(19):
            q, r = divmod(i, 5)
            x, y = cx + (r - 2) * 0.52 + 0.26 * (q % 2), cy + (q - 1.5) * 0.46
            h = max(0.15, w * (1.3 - 0.35 * math.hypot(r - 2, q - 1.5)) + s.r.uniform(-0.3, 0.35))
            s.turned(S("rock", s.r.choice(["5c5050", "4c4444", "6c5c58"])), x, y, -0.2, [(0.29, 0), (0.28, h + 0.17), (0.25, h + 0.2), (0, h + 0.2)], 6, RZ(0.3), False)
        s.lamp(cx * 0.88, cy, 0.4, "ff6018", 120, 0.4, 2.0, 6)
    for x, y in ((-5.0, 0.6), (5.4, 0.8), (-4.4, -4.4), (4.3, -5.5), (-3.0, -5.6), (2.4, -5.6)):
        for i in range(6):
            a, h = s.r.uniform(0, TAU), s.r.uniform(0.3, 0.95)
            s.tube(S("ice", "3c2c34"), [(x, y, -0.1), (x + 0.4 * h * math.cos(a), y + 0.4 * h * math.sin(a), h)], [0.13, 0.003], 5)
    for sx in (-1, 1):
        for y in (-0.8, 3.2):
            chain(s, (sx * 3.3, 1.2 + (y - 1.2) * 0.75, 0.12), (sx * 5.6, y, 0.9), 0.15, S("plates", "4c4444"), 2.0)
            s.turned(S("plates", "4c4444"), sx * 3.25, 1.2 + (y - 1.2) * 0.75, 0.08, [(0.2, 0), (0.18, 0.06), (0, 0.09)], 10)
    for i in range(8):                                                       # stones that ought to have sunk
        a = s.r.uniform(0, math.pi)
        with s.moving("float", s.r.uniform(0.3, 0.7), 8.5 * math.cos(a), 1 + 7.5 * math.sin(a), s.r.uniform(0.6, 2.0)):
            s.rock(rk, 0, 0, 0, 0.8, 0.7, 0.6, i, 0.45, 4)
            s.rock(S("lava", "bcbcbc"), 0, 0, -0.16, 0.6, 0.5, 0.36, i, 0.3, 3)
    bones(s, spots(s, 24, -6, -6, 6, 6, lambda x, y: math.hypot(x, y - 1.2) < 3.9))
    s.rubble(rk, -7, -6, 7, 6, 120, 0.05, 0.22)
    s.touch("lava", 0, 1.2, 0.1, 1.2)
    s.touch("lava", -5.4, -3.2, 0.1, 0.8)
    s.touch("lava", 5.2, -3.4, 0.1, 0.8)


@own
def canyon(s):
    f = Floor(s, S("sand", "c8a88c"))
    rk, dk = S("rock", "d08a5c"), S("plaster", "6c4430")
    # A sun scratched and painted on the ground by whoever was here first, stones set round it
    f.ring(dk, 1.15, 0.13, up=0.02, worn=0.2)
    f.ring(dk, 2.95, 0.10, up=0.02, worn=0.3)
    for i in range(16):
        a = TAU * i / 16
        c, d = math.cos(a), math.sin(a)
        if i % 2:
            f.band(S("plaster", "983820"), [(1.35 * c, 1.2 + 1.35 * d), (1.8 * c - 0.14 * d, 1.2 + 1.8 * d + 0.14 * c), (2.2 * c + 0.12 * d, 1.2 + 2.2 * d - 0.12 * c), (2.7 * c, 1.2 + 2.7 * d)], 0.10, 0.02)
        else:
            f.shape(dk, [(1.35, -0.18), (2.7, 0), (1.35, 0.18)], 0.02, turn=a)
    f.ring(S("plaster", "983820"), 0.62, 0.10, up=0.02)
    for sx in (-0.3, 0.3):
        f.band(dk, [(sx - 0.1, 1.38), (sx + 0.1, 1.38)], 0.08, 0.026)
    f.band(dk, [(-0.25, 0.95), (0, 0.86), (0.25, 0.95)], 0.07, 0.026)
    for i in range(30):
        a = TAU * i / 30 + 0.05
        x, y = 3.55 * math.cos(a), 1.2 + 3.55 * math.sin(a)
        s.rock(rk, x, y, f.z(x, y) - 0.08, s.r.uniform(0.28, 0.46), 0.3, 0.26, i + 10, 0.3, 3, a)
    # A camp: tents in rags, a cart's wheel, barrels, pots, a windmill still going, flags
    wd = S("planks", "a08468")
    for x, y, a, t in ((-6.6, -2.6, 0.5, "b04438"), (6.8, -3.4, -0.6, "c8a878")):
        q = T(x, y, f.z(x, y)) @ RZ(a)
        P = lambda u, v, w: q @ Vector((u, v, w))                            # noqa: E731
        for v in (-1.0, 1.0):
            s.tube(wd, [P(-0.9, v, 0), P(0.06, v, 1.7)], 0.04, 7)
            s.tube(wd, [P(0.9, v, 0), P(-0.06, v, 1.7)], 0.04, 7)
        s.tube(wd, [P(0, -1.15, 1.62), P(0, 1.15, 1.62)], 0.04, 7)
        for sg in (-1, 1):
            grid(s, S("canvas", t), [[P(sg * (0.02 + 0.94 * k / 8), -1.0 + 2.0 * j / 12, 1.64 - 1.55 * k / 8 - 0.12 * math.sin(k / 8 * math.pi) * (1 + 0.4 * math.sin(j * 1.3))) for j in range(13)] for k in range(9)])
    q = T(-4.7, -0.4, 0.55) @ RZ(0.4) @ RX(0.3)
    s.ring(wd, -4.7, -0.4, 0.55, 0.52, 0.05, RZ(0.4) @ RX(0.3), 34)
    for k in range(10):
        a = TAU * k / 10
        s.tube(wd, [q @ Vector((0.08 * math.cos(a), 0, 0.08 * math.sin(a))), q @ Vector((0.5 * math.cos(a), 0, 0.5 * math.sin(a)))], 0.022, 6)
    s.turned(S("plates", "6c5c50"), 0, 0, 0, [(0, -0.12), (0.1, -0.12), (0.1, 0.12), (0, 0.12)], 14, q @ RX(HALF))
    for x, y, h in ((-7.6, 1.0, 5.2),):
        for sx in (-0.7, 0.7):
            for sy in (-0.7, 0.7):
                s.tube(wd, [(x + sx, y + sy, 0), (x + sx * 0.2, y + sy * 0.2, h)], 0.05, 5)
        for z in (1.2, 2.6, 3.8):
            k = 1 - 0.8 * z / h
            s.box(wd, x, y - 0.7 * k, z, 1.4 * k, 0.05, 0.06, bevel=0)
            s.box(wd, x + 0.7 * k, y, z, 0.05, 1.4 * k, 0.06, bevel=0)
        with s.moving("roll", 0.9, x, y - 0.35, h, 0.4):
            for k in range(12):
                slab(s, S("plates", "b0a090"), RY(TAU * k / 12) @ RZ(0.45), 0.24, 0.02, 0.75, (0, 0, 0.72))
            s.ring(wd, 0, 0, 0, 0.72, 0.02, None, 30)
    for i, (x, y) in enumerate(((-5.2, -4.7), (-4.5, -5.1), (5.2, -1.4), (4.8, -5.2), (5.6, -5.0))):
        z = f.z(x, y)
        s.turned(S("brick", ["c87850", "b06040", "d8a070"][i % 3]), x, y, z - 0.02, [(0, 0), (0.16, 0), (0.30, 0.16), (0.31, 0.30), (0.16, 0.48), (0.13, 0.54), (0.18, 0.60), (0.15, 0.60), (0.10, 0.5)], 22)
        f.ring(S("plaster", "3c2820"), 0.01, 0.01, (x, y))
    for x, y, w in ((-7.4, -5.0, 1.6), (7.8, -1.0, 1.5), (7.2, -5.6, 1.3), (-3.8, -5.8, 0.6), (3.2, -5.7, 0.7), (-5.8, 0.9, 0.7), (6.0, 0.6, 0.8)):
        s.rock(rk, x, y, -0.2 * w, w * 1.2, w, w * 0.9, x + 9, 0.32, 5, x, strata=0.12)
    flag(s, S("canvas", "b03c30"), 4.9, -4.2, 2.2, 0.8, 1.1, 2.6, 4, 0.5)
    flag(s, S("canvas", "c89040"), -4.8, -3.9, 2.4, 0.8, 1.2, 0.5, 1, 0.5)
    post(s, wd, -5.6, -5.7, 1.9, "ffa848", 2.2, 0.4, 0.5, 140)
    skull(s, 5.0, -2.6, f.z(5.0, -2.6), 0.4, 2.0)
    grass(s, S("grass", "c8a860"), [(x, y, f.z(x, y)) for x, y in spots(s, 110, -8, -6, 8, 6, lambda x, y: math.hypot(x, y - 1.2) < 4.0)], 0.34, 9, 0.12)
    s.rubble(rk, -8, -6, 8, 6, 120, 0.04, 0.16)


# ── Places the story doesn't go ──────────────────────────────────────────────
    s.touch("dust", 0, 1.2, 0.0, 1.0)
    s.touch("dust", -6.6, -2.6, 0.8, 1.2)
    s.touch("dust", 6.8, -3.4, 0.8, 1.2)
    s.touch("birds", 5.0, -2.6, 0.4, 0.5)


@own
def grove(s):
    """Laid straight over its ground: set_places.py only has the forest round it."""
    f = Floor(s, *_of(s, "soil", "grass"))
    gl, vi, wd = Glow("50f0e0", 1.8), Glow("c070ff", 1.8), S("planks", "4c3c38")
    # A fairy ring: the small ones in a circle, a spiral worn in the moss and lit
    for i in range(54):
        a = TAU * i / 54 + s.r.uniform(-0.03, 0.03)
        r = 3.6 + s.r.uniform(-0.14, 0.2)
        x, y = r * math.cos(a), 1.2 + r * math.sin(a)
        shroom(s, x, y, s.r.uniform(0.10, 0.28), s.r.uniform(0.05, 0.13), "60f8e8" if i % 3 else "e090ff", "2090c0" if i % 3 else "9040d0", i, f.z(x, y))
    for k in range(3):
        f.band(gl if k != 1 else vi, [((0.35 + 0.105 * t) * math.cos(0.32 * t + TAU * k / 3), 1.2 + (0.35 + 0.105 * t) * math.sin(0.32 * t + TAU * k / 3)) for t in range(23)], 0.045, 0.03)
    f.ring(gl, 3.15, 0.035, up=0.03)
    f.ring(S("grass", "78a868"), 2.98, 0.16, up=0.02, worn=0.2)
    f.shape(gl, star(6, 0.30, 0.12), 0.035)
    s.lamp(0, 1.2, 0.6, "50e0e0", 50, 1.0, 0)
    # Giants at the corners, their light on everything; roots over the near edge; ferns
    big = [(-6.2, -2.6, 2.4, 1.35, 0), (6.6, -2.8, 2.6, 1.45, 1), (-6.9, 2.4, 3.4, 1.8, 1), (7.0, 3.2, 3.6, 1.9, 0), (-5.2, -5.5, 1.0, 0.75, 1), (5.4, -5.6, 1.1, 0.8, 0), (-3.6, 7.6, 3.2, 1.7, 0), (3.9, 8.4, 3.8, 2.0, 1), (0.2, 10.4, 4.6, 2.4, 0)]
    for x, y, h, r, k in big:
        c, d = (("58f0f0", "1880c8") if k == 0 else ("e080ff", "8030d0"))
        with s.moving("sway", 0.6 + 0.05 * r, x, y, 0):
            shroom(s, 0, 0, h, r, c, d, int(x * 7))
        s.lamp(x * 0.9, y - 0.3, h * 0.72, c, 150 + 130 * r, 0.5, 2.4, 8)
        s.touch("spores", x, y, h, r)
        for j in range(6):
            a = s.r.uniform(0, TAU)
            shroom(s, x + 0.7 * r * math.cos(a), y + 0.6 * r * math.sin(a), s.r.uniform(0.2, 0.6), s.r.uniform(0.1, 0.24), c, d, j)
    root(s, wd, [(-9, -4.4, 0.5), (-6.6, -4.9, 0.55), (-4.2, -5.7, 0.3), (-1.6, -5.5, 0.22), (0.6, -5.9, 0.12)], 0.42)
    root(s, wd, [(9, -3.8, 0.6), (6.8, -4.6, 0.6), (4.2, -5.4, 0.3), (2.2, -5.3, 0.2), (0.8, -5.6, 0.06)], 0.44)
    root(s, wd, [(-9, 0.8, 0.5), (-6.6, 0.2, 0.36), (-5.2, 0.9, 0.2), (-4.4, 0.6, 0.02)], 0.3)
    root(s, wd, [(9, 0.4, 0.6), (6.8, 0.3, 0.36), (5.4, 1.2, 0.2), (4.5, 1.0, 0.02)], 0.32)
    for i in range(42):
        x, y = s.r.choice((-1, 1)) * s.r.uniform(4.5, 8), s.r.uniform(-6, 6.5)
        fern(s, x, y, s.r.uniform(0.6, 1.3), s.r.choice(["487048", "507c5c", "40605c"]))
    for i in range(34):
        x, y = s.r.uniform(-7, 7), s.r.uniform(-6.4, -4.7)
        shroom(s, x, y, s.r.uniform(0.12, 0.45), s.r.uniform(0.07, 0.2), "60f8e8" if i % 2 else "e090ff", "2090c0" if i % 2 else "9040d0", i, f.z(x, y))
    for x, y, h, a in ((-4.9, 3.6, 1.7, 0.4), (5.2, 4.6, 1.9, -0.4), (-5.4, -1.2, 1.2, 0.8), (5.5, -0.9, 1.3, -0.8)):   # stones with something written on them
        s.rock(S("rock", "7c8894"), x, y, -0.2, 0.75, 0.42, h, x + 3, 0.2, 4, a)
        q = T(x, y, 0) @ RZ(a)
        for j in range(3):
            z = h * (0.30 + 0.2 * j)
            s.tube(gl, [q @ Vector((-0.1, -0.27, z)), q @ Vector((0.02, -0.29, z + 0.13)), q @ Vector((0.11, -0.27, z - 0.02))], 0.012, 4)
    grass(s, S("grass", "5c8c70"), [(x, y, f.z(x, y)) for x, y in spots(s, 420, -8, -6.4, 8, 8, lambda x, y: math.hypot(x, y - 1.2) < 3.8)], 0.26, 9, 0.12)
    leaves(s, spots(s, 420, -6, -5, 6, 7, None), ["3c6c58", "4c7c50", "5c5c84", "2c5c60"], 0.06, 0.03)
    s.touch("runes", 0, 1.2, 0.0, 1.0)
