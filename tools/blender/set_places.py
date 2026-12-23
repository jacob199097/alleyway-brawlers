# The places of Story Mode's cutscenes, one function each, by its arena's name (data/arenas.json). make_sets.py has the
# tools they're built with and says how they're lit and written.
import contextlib
import math

from mathutils import Matrix, Vector

from make_sets import Glow, RX, RY, RZ, S, Set, T, TAU, paint
import set_table
from set_dress import dress, grid, mound, screen, watcher, wreck

SETS = {}
HALF_ = math.pi / 2


def place(fn):
    SETS[fn.__name__] = fn
    return fn


def make_set(name):
    s = Set(name, sum(map(ord, name)))
    SETS[name](s)
    dress(s, name)
    with s.for_matches():
        set_table.lay(s, name)
    return s


def escape(s, x, y, floors=3, turn=0.0, tint="4a4644"):
    """An iron fire escape up a wall that faces -Y (turn 0)."""
    m = S("plates", tint)
    q = T(x, y, 0) @ RZ(turn)
    P = lambda a, b, c: q @ Vector((a, b, c))                      # noqa: E731
    for f in range(floors):
        z = 3.1 + 2.9 * f
        for k in range(9):
            s.tube(m, [P(-1.4 + 0.35 * k, 0, z), P(-1.4 + 0.35 * k, -1.1, z)], 0.02, 4)
        for yy in (0, -1.1):
            s.tube(m, [P(-1.45, yy, z), P(1.45, yy, z)], 0.035, 5)
        for a, b in (((-1.45, 0), (-1.45, -1.1)), ((-1.45, -1.1), (1.45, -1.1)), ((1.45, -1.1), (1.45, 0))):
            for h in (0.5, 0.95):
                s.tube(m, [P(*a, z + h), P(*b, z + h)], 0.018, 5)
        for a in (-1.45, -0.7, 0, 0.7, 1.45):
            s.tube(m, [P(a, -1.1, z), P(a, -1.1, z + 0.95)], 0.018, 5)
        d = 1 if f % 2 else -1
        for yy in (-0.35, -0.85):
            s.tube(m, [P(-1.1 * d, yy, z), P(1.1 * d, yy, z + 2.9)], 0.03, 5)
        for k in range(10):
            t = (k + 0.5) / 10
            s.tube(m, [P((-1.1 + 2.2 * t) * d, -0.35, z + 2.9 * t), P((-1.1 + 2.2 * t) * d, -0.85, z + 2.9 * t)], 0.018, 4)


def window(s, x, y, z, w=1.1, h=1.7, lit=None, frame="6a6258"):
    """In a wall that faces -Y."""
    m = S("concrete", frame)
    for a, b, c, d in ((0, -h / 2 - 0.08, w + 0.36, 0.14), (0, h / 2 + 0.1, w + 0.3, 0.2)):
        s.box(m, x + a, y - 0.06, z + b - d / 2, c, 0.26, d, bevel=0.012)
    for a in (-w / 2, 0, w / 2):
        s.box(S("planks", "3a3430"), x + a, y - 0.03, z - h / 2, 0.06, 0.08, h, bevel=0)
    s.box(S("planks", "3a3430"), x, y - 0.03, z - 0.03, w, 0.08, 0.06, bevel=0)
    s.box(Glow(lit, 0.9) if lit else paint("Glass|141820"), x, y + 0.02, z - h / 2, w, 0.03, h, bevel=0)


def chimneys(s, m, pts):
    for x, y, h in pts:
        s.box(m, x, y, 0, 0.9, 0.9, h, bevel=0.03)
        s.box(S("concrete", "6a6460"), x, y, h, 1.1, 1.1, 0.14, bevel=0.03)
        for k in (-0.2, 0.2):
            s.turned(S("brick", "a06a50"), x + k, y, h + 0.14, [(0.13, 0), (0.16, 0.1), (0.12, 0.45), (0.15, 0.5), (0.1, 0.5), (0.09, 0.1)], 14)


def floodlight(s, x, y, h=5.0, colour="ffe2a8", turn=0.0, power=600, live=3.0):
    m = S("plates", "6a6a68")
    s.tube(m, [(x, y, 0), (x, y, h)], 0.07, 8)
    for k in range(3):
        a = TAU * k / 3 + 0.5
        s.tube(m, [(x + 0.7 * math.cos(a), y + 0.7 * math.sin(a), 0), (x, y, 1.3)], 0.035, 6)
    q = T(x, y, h) @ RZ(turn)
    for a in (-0.5, 0.0, 0.5):
        p = q @ Vector((a, -0.1, 0.1))
        s.box(S("plates", "3a3a3c"), p.x, p.y, p.z - 0.2, 0.44, 0.24, 0.4, turn, 0.02, tilt=0.35)
        p = q @ Vector((a, -0.27, 0.05))
        s.box(Glow(colour, 4), p.x, p.y, p.z - 0.17, 0.36, 0.02, 0.32, turn, 0, tilt=0.35)
    p = q @ Vector((0, -0.6, 0.0))
    s.lamp(p.x, p.y, p.z, colour, power, 0.3, live, 11)


# ── The city ─────────────────────────────────────────────────────────────────

@place
def alley(s):
    s.ground(S("asphalt", "a8a8b0"), -4.2, -10, 4.2, 15, 0, 0.03, 1.5)
    for x in (-1, 1):
        s.ground(S("concrete", "9a9a9c"), min(x * 3.6, x * 5.2), -10, max(x * 3.6, x * 5.2), 15, 0.13)
        s.box(S("concrete", "8a8a8c"), x * 3.62, 2.5, 0, 0.16, 25, 0.14, bevel=0.02)
    br = S("brick", "b8a49c")
    # The left side, the right side, the end of it
    s.wall(br, -5.1, -10, -5.1, 14, 13)
    s.wall(S("brick", "a09aa4"), 5.1, 14, 5.1, -10, 12)
    s.front(0.5, 24, 9, 6, 26, "5a5a6a")
    s.front(-9, 30, 9, 8, 34, "50506a")
    s.front(9.5, 28, 9, 8, 30, "5a5064")
    s.wall(S("concrete", "8c8480"), -5.1, 15, -1.2, 15, 7)
    s.fence(S("plates", "55555a"), -1.3, 5, 14.5, 2.6, 0.2)
    for y in (-3.5, 0.4, 4.3, 8.4):
        for z in (4.7, 7.8):
            for sx in (-1, 1):
                lit = {(0.4, 4.7, -1): "ffb060", (8.4, 7.8, 1): "ffc890", (4.3, 7.8, -1): "a0c8ff"}.get((y, z, sx))
                _side_window(s, sx * 4.95, y, z, sx, lit)
    escape(s, 4.9, 2.6, 3, -math.pi / 2)
    s.pipe(S("plates", "6a5a50"), [(-4.85, 2.2, 0.1), (-4.85, 2.2, 9)], 0.09)
    s.pipe(S("plates", "6a5a50"), [(4.85, -1.8, 0.1), (4.85, -1.8, 9)], 0.08)
    s.pipe(S("plates", "8a8a90"), [(-4.8, -2, 3.4), (-4.8, 6.5, 3.4), (-4.8, 6.5, 9)], 0.11)
    # Doors, a shop's shutter
    s.box(S("plates", "5a6a70"), -4.95, 5.6, 0.13, 0.12, 1.1, 2.2, bevel=0.02)
    s.box(S("corrugated", "8a8078"), 4.92, 6.2, 0.13, 0.16, 3.0, 2.8, bevel=0)
    # Neon
    _side_sign(s, "ff2a8a", -4.4, 1.6, 3.0, 0.9, 2.6, -1, "HOTEL")
    _side_sign(s, "20c8ff", 4.4, 6.2, 3.7, 2.4, 0.8, 1, ["PAWN"])
    s.lamp(0.2, -0.6, 5.2, "8c90e8", 700, 1.2, 0)
    s.lamp(-1.4, 5.0, 4.6, "c070d0", 380, 1.0, 0)
    s.neon("a040ff", [(-4.85, -3.2, 2.6), (-4.85, -1.0, 2.6)], 0.03, holder=False)
    s.neon("20c8ff", [(4.8, 0.2, 2.9), (4.8, 1.9, 2.9), (4.8, 1.9, 2.4)], 0.03, holder=False)
    s.lamp(-3.7, 1.6, 3.0, "ff2a8a", 170, 0.5, 3.2, 8)
    s.lamp(3.6, 6.0, 3.6, "20c8ff", 240, 0.5, 3.0, 9)
    s.lamp(-4.2, -2.1, 2.6, "a040ff", 90, 0.4, 2.0, 6)
    s.lamp(4.2, 1.0, 2.7, "20c8ff", 80, 0.4, 2.0, 6)
    s.lamp(1.6, 11.5, 4.2, "ffb46a", 260, 0.2, 2.0, 9)
    s.tube(S("plates", "4a4a4c"), [(3.9, 11.5, 0), (3.9, 11.5, 4.4), (3.2, 11.5, 4.8), (1.6, 11.5, 4.5)], 0.05, 7)
    s.box(Glow("ffc890", 4), 1.6, 11.5, 4.3, 0.5, 0.2, 0.08, bevel=0)
    for a in ((-5, 1, 6.0), (-5, 5, 7.0), (-5, 9, 6.4)):
        s.cable(a, (5, a[1] + 1.2, a[2] + 0.5), 0.7)
    s.prop("bin", -3.0, 3.2, 0, 1.0, 0.4)
    s.prop("bin", -3.3, 4.6, 0, 1.0, -0.3)
    s.prop("hydrant", 3.9, -0.9, 0.13, 0.85, 0.2)
    s.prop("tires", 3.0, 4.1, 0, 0.9, 0.7)
    s.crate(3.2, 7.4, 0, 0.8, 0.3)
    s.crate(3.1, 7.3, 0.8, 0.6, 0.9)
    s.crate(-3.4, 7.5, 0, 0.9, -0.2)
    s.box(S("plates", "7a7a7c"), 0.8, 1.9, -0.02, 0.9, 0.9, 0.035, 0.2, 0)
    s.rubble(S("brick", "a09088"), -3.6, 2, 3.6, 12, 26, 0.04, 0.12)


def _side_window(s, x, y, z, side, lit):
    """In the alley's side walls."""
    m = S("concrete", "847a70")
    d = -side
    for dz, w, h in ((-1.0, 1.5, 0.14), (0.92, 1.4, 0.2)):
        s.box(m, x + d * 0.03, y, z + dz, 0.26, w, h, bevel=0.012)
    s.box(Glow(lit, 0.7) if lit else paint("Glass|10141c"), x + d * 0.03, y, z - 0.86, 0.04, 1.1, 1.78, bevel=0)
    for k in (-0.55, 0, 0.55):
        s.box(S("planks", "3a3430"), x + d * 0.06, y + k, z - 0.86, 0.08, 0.06, 1.78, bevel=0)
    s.box(S("planks", "3a3430"), x + d * 0.06, y, z - 0.03, 0.08, 1.1, 0.06, bevel=0)
    if not lit and (int(y * 7) + int(z)) % 3 == 0:
        s.box(S("plates", "84888c"), x + d * 0.3, y, z - 1.0, 0.6, 0.8, 0.55, bevel=0.03)


def _side_sign(s, colour, x, y, z, w, h, side, seed):
    s.sign(colour, x, y, z + h / 2, w, h, side * math.pi / 2, words=seed)
    s.box(S("plates", "303034"), x + side * 0.35, y, z + h * 0.6, 0.7, 0.05, 0.05, bevel=0)


@place
def rooftop(s):
    s.ground(S("roofing", "a8a8b4"), -8, -9, 8, 8, 0, 0.015)
    s.wall(S("brick", "a09898"), -8, 8, 8, 8, 0.75, 0.35, cap=S("concrete", "8c8c90"))
    s.wall(S("brick", "a09898"), -8, -9, -8, 8, 0.75, 0.35, cap=S("concrete", "8c8c90"))
    s.wall(S("brick", "a09898"), 8, 8, 8, -9, 0.75, 0.35, cap=S("concrete", "8c8c90"))
    # A stair house, with its door and a lamp over it
    s.box(S("brick", "b0a098"), -5.6, 5.4, 0, 3.4, 3.2, 3.0, bevel=0.02)
    s.box(S("concrete", "8a8a8c"), -5.6, 5.4, 3.0, 3.8, 3.6, 0.2, bevel=0.03)
    s.box(S("plates", "5a4a48"), -5.0, 3.78, 0, 1.1, 0.1, 2.15, bevel=0.02)
    s.box(Glow("ffb46a", 4), -5.0, 3.68, 2.35, 0.5, 0.16, 0.12, bevel=0.0)
    s.lamp(-5.0, 3.3, 2.3, "ffb46a", 130, 0.15, 3.0, 7)
    # The hoarding over the street
    m = S("plates", "4a4a50")
    for x in (1.6, 3.6, 5.6, 7.2):
        s.tube(m, [(x, 7.6, 0), (x, 7.6, 5.4)], 0.07, 6)
        s.tube(m, [(x, 7.6, 3.4), (x, 5.8, 0)], 0.05, 6)
    s.sign("ff2a9a", 4.4, 7.3, 3.9, 6.2, 2.6, 0, words=["BRAWL", "TONIGHT"])
    s.neon("20d0ff", [(1.15, 7.1, 2.5), (7.65, 7.1, 2.5), (7.65, 7.1, 5.3), (1.15, 7.1, 5.3)], 0.035, close=True, holder=False)
    s.lamp(4.0, 5.8, 3.6, "ff2a9a", 420, 0.9, 4.0, 11)
    s.lamp(7.0, 5.6, 2.8, "20d0ff", 160, 0.5, 2.0, 8)
    s.lamp(-7.4, -2.5, 3.0, "7a50ff", 180, 0.8, 2.4, 9)
    chimneys(s, S("brick", "a89490"), [(-1.2, 7.0, 2.2), (6.9, -0.5, 1.8)])
    s.prop("watertower", -2.6, 11.5, -1.0, 2.6, 0.3)
    s.prop("aircon", 5.3, 3.0, 0, 1.0, -0.5)
    s.prop("aircon", -6.6, 0.2, 0, 1.0, 1.2)
    s.prop("dish", 6.6, 4.8, 0, 1.1, 0.5)
    s.pipe(S("plates", "9a9a9e"), [(-7.4, 2.8, 0.3), (-3.6, 2.9, 0.3), (-3.6, 7.3, 0.3)], 0.13)
    s.pipe(S("plates", "9a9a9e"), [(7.4, 1.6, 0.25), (3.4, 1.7, 0.25), (3.4, 6.6, 0.25)], 0.1)
    for x, y in ((-3.0, 6.6), (2.4, 6.3), (-6.8, -3.0)):
        s.turned(S("plates", "9a9a9e"), x, y, 0, [(0.16, 0), (0.16, 0.7), (0.3, 0.75), (0.3, 0.85), (0.02, 1.0)], 16)
    s.tube(m, [(-6.6, 6.2, 3.2), (-6.6, 6.2, 7.5)], [0.05, 0.02], 6)
    for z in (5.6, 6.2, 6.8):
        s.tube(m, [(-7.3, 6.2, z), (-5.9, 6.2, z)], 0.015, 4)
    s.box(Glow("ff2020", 4), -6.6, 6.2, 7.5, 0.1, 0.1, 0.12, bevel=0)
    for y0, y1, lo, hi, n, t in ((18, 30, -2, 9, 20, "585870"), (36, 60, 4, 24, 24, "4c4c6c"), (75, 105, 14, 44, 26, "44446a")):
        s.skyline(y0, y1, -y1 * 1.15, y1 * 1.15, lo, hi, t, n, -16)


@place
def base(s):
    s.ground(S("concrete", "9a9c92"), -11, -10, 11, 14, 0, 0.02)
    s.ground(S("soil", "98a084"), -30, 14, 30, 40, -0.02, 0.4, 0.6, 1.2)
    # A hangar, its doors open on a lit inside
    s.wall(S("corrugated", "8c987c"), -6.5, 11, 6.5, 11, 6.2, 0.2, holes=[(3.6, 0, 5.8, 4.3)])
    s.ground(S("concrete", "8a8c84"), -6, 11, 6, 19, 0.0)
    for x in (-6.4, 6.4):
        s.wall(S("corrugated", "7c886c"), x, 11, x, 19, 6.2, 0.2)
    s.wall(S("corrugated", "7c886c"), 6.4, 19, -6.4, 19, 6.2, 0.2)
    s.box(S("corrugated", "7c886c"), 0, 15, 6.2, 13.4, 8.6, 0.2, bevel=0)
    for x in (-3.2, 3.2):
        s.box(S("plates", "7a8468"), x * 1.55, 10.8, 0, 3.0, 0.16, 4.4, bevel=0.02)
    s.lamp(0, 14.5, 5.0, "dfffa0", 700, 0.4, 2.2, 12)
    for x in (-2.5, 0, 2.5):
        s.box(Glow("e8ffb0", 4), x, 15, 5.7, 1.6, 0.16, 0.08, bevel=0)
    for i in range(5):
        s.crate(-4.6 + (i % 3) * 0.95, 17.4 - (i // 3) * 0.05, (i // 3) * 0.8, 0.8, 0.1 * i, "8c9878")
    floodlight(s, -7.2, 6.8, 5.6, "ffe6a8", 0.6, 1100, 3.4)
    floodlight(s, 7.4, 6.2, 5.6, "ffe6a8", -0.6, 900, 3.0)
    s.lamp(-6, -3, 3.4, "d0ff90", 120, 0.4, 1.2, 8)
    # Concrete barriers, wire
    for x, y, a in ((-4.6, 5.4, 0.1), (4.4, 5.8, -0.15), (-8.4, 1.0, 1.4), (8.6, 0.6, 1.7)):
        _barrier(s, x, y, a)
    s.box(S("plates", "7c8468"), -9.0, 9.6, 0, 3.2, 3.0, 0.3, bevel=0.03)
    tower(s, -9.2, 9.0)
    tower(s, 10.2, 12.0)
    for x0, x1 in ((-26, -6.6), (6.6, 26)):
        s.fence(S("plates", "6c706c"), x0, x1, 13.5, 2.6, 0.45, False)
        for z in (0.8, 1.4, 2.0, 2.5):
            s.tube(S("plates", "6c706c"), [(x0, 13.5, z), (x1, 13.5, z)], 0.012, 4)
        for i in range(int((x1 - x0) / 0.4)):
            s.ring(S("plates", "7c807c"), x0 + 0.4 * i, 13.5, 2.85, 0.24, 0.012, RZ(math.pi / 2) @ RX(0.25), 14)
    s.prop("sandbags", -3.5, 3.9, 0, 1.0, 0.1)
    s.prop("sandbags", 5.7, 2.9, 0, 1.0, -0.7)
    s.prop("ammo", 3.7, 3.7, 0, 0.9, -0.3)
    s.prop("barrel", -5.4, 2.9, 0, 0.9, 0)
    s.prop("barrel", -5.9, 3.6, 0, 0.9, 1)
    s.prop("tanktrap", 7.0, 1.0, 0, 1.0, 0.6)
    s.prop("tanktrap", -7.1, -1.2, 0, 1.0, 0.2)
    s.skyline(60, 100, -100, 100, 4, 26, "4a4e5c", 26, -6)


def _barrier(s, x, y, turn):
    q = T(x, y, 0) @ RZ(turn)
    m = S("concrete", "a8a89c")
    for k in (-1.05, 1.05):
        p = q @ Vector((k, 0, 0))
        s.box(m, p.x, p.y, 0, 2.0, 0.6, 0.28, turn, 0.03)
        s.box(m, p.x, p.y, 0.28, 2.0, 0.28, 0.72, turn, 0.03)


def tower(s, x, y, h=5.6, m=None):
    m = m or S("plates", "6c7458")
    for a in (-1, 1):
        for b in (-1, 1):
            s.tube(m, [(x + a * 1.2, y + b * 1.2, 0), (x + a, y + b, h)], 0.07, 6)
        for z in (0.2, h / 2):
            s.tube(m, [(x - 1.15, y + a * 1.1, z), (x + 1.1, y + a * 1.05, z + h / 2 - 0.2)], 0.035, 5)
            s.tube(m, [(x + 1.15, y + a * 1.1, z), (x - 1.1, y + a * 1.05, z + h / 2 - 0.2)], 0.035, 5)
    s.box(S("planks", "8c8870"), x, y, h, 2.6, 2.6, 0.12, bevel=0.02)
    for a, b, w, d in ((0, -1.25, 2.6, 0.1), (0, 1.25, 2.6, 0.1), (-1.25, 0, 0.1, 2.6), (1.25, 0, 0.1, 2.6)):
        s.box(S("corrugated", "7c886c"), x + a, y + b, h + 0.1, w, d, 0.95, bevel=0)
    for a in (-1.2, 1.2):
        for b in (-1.2, 1.2):
            s.tube(m, [(x + a, y + b, h), (x + a, y + b, h + 2.3)], 0.05, 6)
    s.box(S("corrugated", "6c786c"), x, y, h + 2.3, 3.1, 3.1, 0.14, bevel=0)


@place
def junkyard(s):
    s.ground(S("soil", "b0a090"), -12, -10, 12, 16, 0, 0.12, 1.0)
    # Heaps: squashed cars stacked on either side, a crane over them
    tints = ["8a4030", "50606a", "8a7a40", "5a6a50", "7a5a4a", "4a4a54", "94907c"]
    for k, (x, y, n, a) in enumerate(((-6.6, 5.5, 4, 0.2), (-3.0, 8.6, 5, 0.0), (0.8, 9.6, 3, 0.1), (4.4, 8.4, 5, -0.1), (7.4, 4.8, 4, -0.5), (-8.2, 0.8, 3, 1.3), (8.6, 0.2, 3, 1.7), (-9.6, 9.0, 6, 0.4), (9.4, 10, 6, -0.4))):
        for i in range(n):
            wreck(s, x + s.r.uniform(-0.18, 0.18), y + s.r.uniform(-0.15, 0.15), 0.60 * i, a + s.r.uniform(-0.12, 0.12) + math.pi * s.r.randint(0, 1), tints[(k * 3 + i * 2) % 7], 0.45 if i == n - 1 else 0.85, k * 9 + i)
    m = S("plates", "b08a30")
    for a, b in ((-0.5, 0), (0.5, 0), (-0.5, 1), (0.5, 1)):
        s.tube(m, [(-1 + a, 15 + b, 0), (-1 + a, 15 + b, 10)], 0.07, 5)
        s.tube(m, [(-2 + 0, 15 + b, 10 + (a > 0) * 0.9), (9.5, 15 + b, 10 + (a > 0) * 0.5)], 0.06, 5)
    for i in range(10):
        s.tube(m, [(-1.5 + (i % 2), 15, i), (-0.5 - (i % 2), 15, i + 1)], 0.035, 4)
        s.tube(m, [(-1 + i, 15, 10 + (i % 2) * 0.8), (i, 15, 10 + ((i + 1) % 2) * 0.8)], 0.035, 4)
    s.cable((6.4, 14.6, 10), (6.4, 10.6, 5.2), 0.2, 0.03)
    s.turned(S("plates", "7a3a30"), 6.4, 10.4, 4.7, [(0, 0), (0.9, 0), (0.95, 0.1), (0.95, 0.3), (0.3, 0.5), (0.1, 0.7), (0, 0.7)], 26)
    s.fence(S("corrugated", "8a7a6c"), -14, 14, 13, 2.8, 0.9, False)
    for x in range(-13, 14, 2):
        s.box(S("corrugated", ["9a8070", "7a8088", "8a7060"][x % 3]), x + 1, 12.9, 0, 2.0, 0.08, 2.7 + 0.2 * (x % 3), bevel=0)
    floodlight(s, -5.2, 7.2, 6.0, "ffc27a", 0.5, 900, 3.2)
    s.lamp(3.4, 4.4, 1.2, "ff6a1a", 260, 0.3, 3.4, 8)
    s.lamp(-8, -3, 3.4, "6a8aff", 160, 0.6, 1.8, 8)
    s.lamp(6.8, 10, 7.6, "ff9a4a", 300, 0.4, 1.5, 10)
    s.prop("barrel", 3.4, 4.3, 0, 1.0, 0.3)
    s.prop("scrap", -3.6, 4.4, 0, 1.1, 0.4)
    s.prop("scrap", 5.4, 2.4, 0, 1.0, 2.0)
    s.prop("tires", -5.0, 2.0, 0, 1.0, 0.2)
    s.prop("tires", 2.0, 6.0, 0, 1.0, 1.2)
    s.prop("bin", -2.0, 6.0, 0, 1.0, 0.9)
    s.rubble(S("plates", "9a7a6a"), -6, 1.5, 6, 7, 60, 0.05, 0.22)
    s.skyline(50, 90, -90, 90, 4, 28, "4a4658", 26, -4)


@place
def docks(s):
    s.ground(S("planks", "a49484"), -8, -10, 8, 6.4, 0)
    s.box(S("planks", "7c6c5c"), 0, 6.3, -0.5, 16.2, 0.3, 0.55, bevel=0.03)
    for i in range(9):
        x = -8 + 2 * i
        s.turned(S("planks", "7a6a5c"), x, 6.6, -3, [(0.2, 0), (0.2, 3.9), (0.17, 4.0), (0, 4.0)], 12)
    s.ground(paint("Water|0c2a34"), -70, 6.4, 70, 90, -0.9, step=3)
    # A galleon tied up, and the far shore
    ship(s, -3.8, 14.0, -1.2, 0.06)
    ship(s, 22, 34, -1.2, -0.35, 0.9, False)
    for i, (x, y) in enumerate(((-7.4, 4.8), (7.4, 4.6), (-7.4, -1.5), (7.5, -1.2))):
        s.tube(S("planks", "6a5a4c"), [(x, y, 0), (x, y, 3.1), (x - math.copysign(0.7, x), y, 3.3)], [0.09, 0.07, 0.05], 7)
        s.box(Glow("ffb050", 3.4), x - math.copysign(0.7, x), y, 2.75, 0.16, 0.16, 0.24, bevel=0)
        s.box(S("plates", "3a3430"), x - math.copysign(0.7, x), y, 2.98, 0.24, 0.24, 0.06, bevel=0)
        s.lamp(x - math.copysign(0.7, x), y, 2.6, "ffa848", 130, 0.12, 2.6, 7)
        if i < 2:
            s.cable((x, y, 3.0), (x * 0.1, y + 0.6, 3.6), 0.4)
    s.lamp(-1, 9, 4.0, "38e0c8", 200, 0.8, 2.0, 11)
    s.container(6.0, 2.6, 0, 1.35, "6a4038", 5)
    s.prop("crate", -4.6, 3.6, 0, 1.0, 0.3)
    s.prop("crate", -5.6, 3.9, 0, 0.9, -0.2)
    s.prop("anchor", 3.4, 4.7, 0.0, 1.3, 0.4)
    s.prop("bollard", 0.0, 5.6, 0, 1.0, 0)
    s.prop("bollard", -3.2, 5.6, 0, 1.0, 0)
    s.prop("barrel", -6.4, 1.2, 0, 0.9, 0.4)
    s.crate(-6.7, 2.3, 0, 0.8, 0.2)
    s.crate(-6.6, 2.4, 0.8, 0.65, 0.6)
    for x, y in ((2.2, 5.0), (-2.0, 4.9)):
        for k in range(4):
            s.ring(S("planks", "b8a078"), x, y, 0.05 + 0.07 * k, 0.32 - 0.03 * k, 0.04, RX(math.pi / 2), 22)
    s.skyline(90, 120, -120, 120, 3, 30, "48485e", 30, -3)


def brink(x):
    """How far back the sea floor goes before it stops."""
    return 6.3 + 0.55 * math.sin(x * 0.7 + 1.0) + 0.35 * math.sin(x * 1.9) + 0.12 * math.sin(x * 5.3) + 0.03 * x * x


@place
def edge(s):
    """Where the sea floor ends, with the sea gone off it: mud and wrecks, then nothing, then stars."""
    mud, rk = S("soil", "7c8488"), S("rock", "68747c")
    import bmesh
    b = bmesh.new()
    rows = []
    for i in range(97):                                                  # the floor, to its broken lip
        x = -24 + 0.5 * i
        far, line = brink(x), []
        for j in range(47):
            t = j / 46
            y = -11 + (far + 11) * t
            h = 0.035 * math.sin(y * 7 + 1.4 * math.sin(x * 1.3) + x * 0.6) * min(1, max(0, math.hypot(x / 1.5, y) - 2.2) / 2) + 0.05 * max(0, abs(x) - 6) ** 1.35
            line.append(b.verts.new((x, y, h - (0.10 if j == 46 else 0))))
        rows.append(line)
    for p, r in zip(rows, rows[1:]):
        for j in range(46):
            b.faces.new((p[j], r[j], r[j + 1], p[j + 1]))
    s.pour(b, mud, smooth=True)
    for i in range(30):                                                  # what it's laid on, going down into the dark
        x = -21 + 1.45 * i + s.r.uniform(-0.3, 0.3)
        for k in range(2):
            w = s.r.uniform(1.6, 2.8)
            s.rock(rk, x, brink(x) - 0.75 + 0.05 * k - 0.5 * k, -2.75 - 2.3 * k + 0.25 * math.sin(i * 2.1), w, s.r.uniform(1.6, 2.4), 2.9, i + 50 * k, 0.35, 3, s.r.uniform(-0.4, 0.4), False, 0.28)
    for i in range(16):                                                  # pieces that have come away
        x, y = s.r.uniform(-15, 15), s.r.uniform(1.5, 14)
        k = s.r.uniform(0.3, 1.5)
        s.rock(rk, x, brink(x) + y, s.r.uniform(-4, 1.8), k * 1.0, k * 0.8, k * 0.7, 200 + i, 0.4, 4, i, False, 0.2)
    ship(s, -8.4, 19.5, 0.9, 0.34, 1.0)                                  # afloat on nothing, off the edge of it
    for x, y, w, d, h, n in ((-8.6, 3.6, 2.6, 2.2, 2.5, 1), (-10.4, 0.6, 3.4, 3.0, 3.2, 2), (8.9, 3.4, 2.8, 2.4, 2.9, 3), (10.8, 0.2, 3.2, 3.4, 2.4, 4), (6.9, 5.6, 1.4, 1.2, 1.1, 5), (-6.6, 5.7, 1.3, 1.1, 0.9, 6), (-13, -4, 5, 4, 4, 7), (13.4, -4, 5, 4, 4, 8)):
        s.rock(rk, x, y, -0.35, w, d, h, n, 0.4, 5, n * 1.3, False, 0.22)
    s.prop("anchor", 3.7, 5.0, 0.0, 1.5, 0.5)
    s.prop("bell", -3.7, 4.9, 0.0, 1.0, 0.25)
    s.prop("barrel", 6.2, 3.6, 0, 0.85, 0.4)
    s.lamp(-5.0, 13.0, 4.0, "30e8c8", 1500, 0.8, 0)
    s.lamp(-3.0, 8.6, 3.0, "30e8c8", 160, 0.5, 2.6, 10)
    s.lamp(4.0, 10.0, 0.6, "a070ff", 420, 1.2, 2.4, 11)
    s.lamp(5.4, 4.4, 1.9, "ffa848", 200, 0.12, 2.8, 7.5)
    s.lamp(-6.6, 2.6, 1.9, "ffa848", 170, 0.12, 2.6, 7)
    s.lamp(2.5, 11, -3.0, "7850ff", 900, 2.0, 2.4, 12)
    s.lamp(-3, -5, 6, "90b0ff", 260, 2.0, 1.8, 14)
    s.lamp(6, -4, 6, "80a8e0", 200, 2.0, 0)


def ship(s, x, y, z, turn, k=1.0, detail=True):
    """A galleon side on, her bow to the right."""
    hull, deck, dark, sail = S("planks", "6c5444"), S("planks", "9a8268"), S("planks", "3a2e28"), S("canvas", "b0a890")
    q = T(x, y, z) @ RZ(turn) @ Matrix.Scale(k, 4)
    import bmesh
    b = bmesh.new()
    n, rows = 22, []
    for i in range(n + 1):
        t = i / n
        px = -7.5 + 15 * t
        wide = 2.1 * (1 - max(0, (t - 0.55) / 0.45) ** 2.2) * (0.82 + 0.18 * min(1, t * 5))
        top = 2.6 + 2.2 * max(0, 0.3 - t) / 0.3 + 1.4 * max(0, t - 0.72) / 0.28
        line = []
        for j in range(11):
            a = -math.pi / 2 + math.pi * j / 10
            up = abs(math.sin(a)) ** 1.6
            line.append(b.verts.new((px + (0.9 * up if t > 0.9 else 0), math.copysign(min(1.0, abs(math.sin(a)) * 1.25) * wide, math.sin(a)) * (1 - 0.10 * up), -1.2 + (top + 1.2) * up)))
        rows.append(line)
    for p, r in zip(rows, rows[1:]):
        for j in range(10):
            b.faces.new((p[j], r[j], r[j + 1], p[j + 1]))
    b.faces.new(rows[0])
    s.pour(b, hull, q)
    P = lambda a, c, d: q @ Vector((a, c, d))                        # noqa: E731
    for zz, i0, i1 in ((2.1, 0.0, 1.0), (1.4, 0.0, 0.95)):            # wales along her side
        for sy in (-1, 1):
            pts = []
            for i in range(12):
                t = i0 + (i1 - i0) * i / 11
                wide = 2.1 * (1 - max(0, (t - 0.55) / 0.45) ** 2.2) * (0.82 + 0.18 * min(1, t * 5))
                pts.append(P(-7.5 + 15 * t, sy * (wide + 0.03), zz + 2.0 * max(0, 0.3 - t) + 1.4 * max(0, t - 0.72) / 0.28))
            s.tube(dark, pts, 0.08 * k, 6)
    d = q @ Vector((0, 0, 0))
    s.box(deck, P(0.4, 0, 0).x, P(0.4, 0, 0).y, z + 2.2 * k, 12 * k, 3.4 * k, 0.1, turn, 0)
    s.box(hull, P(-5.6, 0, 0).x, P(-5.6, 0, 0).y, z + 2.2 * k, 3.6 * k, 3.5 * k, 2.1 * k, turn, 0.05)
    for i in range(6):                                                 # the great cabin's windows, her gun ports
        p = P(-7.0 + 0.55 * i, -1.86, 3.0)
        s.box(Glow("ffb050", 2.2), p.x, p.y, p.z, 0.32 * k, 0.05, 0.5 * k, turn, 0)
    for i in range(6):
        p = P(-3.0 + 1.35 * i, -2.12 + 0.05 * max(0, i - 3) ** 2, 1.5)
        s.box(dark, p.x, p.y, p.z, 0.5 * k, 0.14, 0.45 * k, turn, 0)
    for i, (px, h) in enumerate(((-3.9, 8.0), (0.4, 10.5), (4.4, 8.6))):
        s.tube(dark, [P(px, 0, 0), P(px, 0, 2.2 + h)], [0.2 * k, 0.09 * k], 9)
        for zz, w in ((2.2 + h * 0.45, 3.0), (2.2 + h * 0.82, 2.1)):
            s.tube(dark, [P(px, -w, zz), P(px, w, zz)], 0.07 * k, 6)
            bb = bmesh.new()                                           # furled sails, ragged
            import random
            r = random.Random(i + int(zz * 10))
            rows = []
            for a in range(13):
                t = a / 12
                hang = h * 0.30 * (0.75 + 0.35 * r.random()) * (0.4 + 0.6 * math.sin(math.pi * (0.1 + 0.8 * t)))
                rows.append([bb.verts.new((px + 0.35 * math.sin(math.pi * u) * (0.6 + 0.4 * math.sin(math.pi * t)), -w * 0.93 + 2 * w * 0.93 * t, zz - 0.08 - hang * u)) for u in (0, 0.25, 0.5, 0.75, 1.0)])
            for a, c in zip(rows, rows[1:]):
                for u in range(4):
                    bb.faces.new((a[u], c[u], c[u + 1], a[u + 1]))
            s.pour(bb, sail, q, True)
        if detail:
            for side in (-1, 1):
                for a in range(5):
                    s.tube(dark, [P(px - 0.8 + 0.4 * a, side * 1.9, 2.5), P(px, side * 0.12, 2.2 + h * 0.8)], 0.018, 4)
                for a in range(1, 9):
                    t = a / 10
                    s.tube(dark, [P(px - 0.8 * (1 - t), side * (1.9 - 1.78 * t), 2.5 + (h * 0.8 - 0.3) * t), P(px + 0.8 * (1 - t), side * (1.9 - 1.78 * t), 2.5 + (h * 0.8 - 0.3) * t)], 0.014, 3)
        s.box(Glow("30e8c8", 2.6), P(px, 0, 0).x, P(px, 0, 0).y, z + (2.3 + h) * k, 0.22, 0.22, 0.3, turn, 0)
    s.tube(dark, [P(7.2, 0, 3.6), P(11.2, 0, 5.4)], [0.16 * k, 0.06 * k], 8)
    if detail:
        p = P(-7.0, -2.3, 4.6)
        s.lamp(p.x, p.y, p.z, "ffb050", 180, 0.2, 0)
    del d


# ── The Underworld ───────────────────────────────────────────────────────────

@place
def crypt(s):
    st, dk = S("blocks", "a09cac"), S("blocks", "7c788c")
    s.ground(S("cobble", "94909c"), -8, -10, 8, 12, 0, 0.02)
    s.wall(st, -8, 12, -1.6, 12, 8, 0.6)
    s.wall(st, 1.6, 12, 8, 12, 8, 0.6)
    s.wall(st, -1.6, 12, 1.6, 12, 3.6, 0.6, z=4.4)
    s.wall(st, -8, -10, -8, 12, 8, 0.6)
    s.wall(st, 8, 12, 8, -10, 8, 0.6)
    # The gate at the far end, purple beyond it
    s.arch(dk, 0, 11.5, 3.2, 4.8, 0.6, 1.0)
    s.box(Glow("8a30ff", 0.9, "portal"), 0, 13.2, 0, 3.4, 0.1, 5, bevel=0)
    s.fence(S("plates", "38343c"), -1.5, 1.5, 11.8, 4.2, 0.22, False)
    for y in (-3.4, 0.6, 4.6, 8.6):
        for x in (-5.0, 5.0):
            s.column(dk, x, y, 0.42, 5.2)
        for a, b in ((-5.0, 5.0),):
            s.arch(st, 0, y, 9.2, 8.0, 0.5, 0.55, z=2.6 - 2.6)
        for x in (-6.5, 6.5):
            s.arch(st, x, y, 2.4, 6.3, 0.35, 0.5)
    for y in (2.6, 6.6):                                                # coffins in the walls
        for x in (-1, 1):
            s.box(dk, x * 7.2, y, 0, 1.2, 2.4, 0.9, bevel=0.05)
            s.box(st, x * 7.15, y, 0.9, 1.36, 2.6, 0.18, bevel=0.05)
    for x, y in ((-3.4, 6.4), (3.4, 6.4), (-6.2, -0.8), (6.2, -0.8)):
        s.prop("bluebrazier", x, y, 0, 1.0, 0)
        s.lamp(x, y, 1.9, "9a50ff", 240, 0.2, 3.2, 8)
    s.prop("coffin", -3.6, 3.7, 0, 1.1, 0.5)
    s.prop("candles", 3.3, 3.6, 0, 1.0, 0)
    s.prop("candles", -2.0, 8.4, 0, 1.1, 1)
    s.prop("candles", 2.2, 8.8, 0, 1.0, 2)
    s.lamp(3.3, 3.4, 0.8, "ffa050", 50, 0.1, 1.6, 4)
    s.lamp(0, 10.4, 2.6, "a040ff", 360, 0.8, 2.2, 10)
    s.lamp(0, -5, 5.5, "ff3060", 80, 0.8, 0.0)
    for x in (-3.2, 3.2):                                               # chains from the vault
        for i in range(24):
            s.ring(S("plates", "4a464c"), x, 5.2, 7.4 - 0.15 * i, 0.055, 0.018, RZ(math.pi / 2 * (i % 2)), 10)
    s.rubble(st, -6, 1.5, 6, 10, 40, 0.05, 0.22)


@place
def graveyard(s):
    # (level along the path, which is laid on it)
    s.ground(S("soil", "8c98a0"), -30, -10, 30, 40, 0, 0.55, 0.7, 0.45, fn=lambda x, y: -mound(x, y) * (1 - min(1.0, max(0.0, (abs(x) - 1.7) / 1.5))))
    s.ground(S("cobble", "9098a0"), -1.5, -10, 1.5, 14, 0.03, 0, step=0.4)
    st = S("blocks", "949ca8")
    # The mausoleum at the end of the path
    s.box(st, 0, 16.4, 0, 7.4, 5.4, 0.5, bevel=0.06)
    s.box(st, 0, 16.0, 0.5, 6.6, 4.8, 0.3, bevel=0.05)
    s.box(st, 0, 17, 0.8, 5.6, 3.6, 3.8, bevel=0.03)
    s.box(S("blocks", "3a3c44"), 0, 15.17, 0.8, 1.5, 0.1, 2.7, bevel=0)
    s.box(Glow("ffa040", 1.2), 0, 15.12, 1.1, 1.0, 0.04, 2.0, bevel=0)
    s.arch(st, 0, 15.1, 1.6, 3.1, 0.3, 0.3, z=0.8)
    for x in (-2.5, -1.35, 1.35, 2.5):
        s.column(st, x, 14.3, 0.24, 3.8, 0.8)
    s.box(st, 0, 15.6, 4.6, 6.6, 4.4, 0.4, bevel=0.05)
    import bmesh
    b = bmesh.new()
    v = [b.verts.new(p) for p in ((-3.4, 13.4, 5.0), (3.4, 13.4, 5.0), (0, 13.4, 6.5), (-3.4, 18, 5.0), (3.4, 18, 5.0), (0, 18, 6.5))]
    for f in ((0, 1, 2), (5, 4, 3), (0, 2, 5, 3), (1, 4, 5, 2), (0, 3, 4, 1)):
        b.faces.new([v[i] for i in f])
    s.pour(b, st)
    # Railings with stone posts, a gate standing open
    for x0, x1 in ((-14, -2.4), (2.4, 14)):
        s.fence(S("plates", "3c4048"), x0, x1, 9.2, 1.5, 0.22)
    for x in (-14, -10, -6, -2.2, 2.2, 6, 10, 14):
        s.box(st, x, 9.2, 0, 0.55, 0.55, 2.0, bevel=0.03)
        s.box(st, x, 9.2, 2.0, 0.75, 0.75, 0.16, bevel=0.03)
        s.turned(st, x, 9.2, 2.16, [(0, 0), (0.14, 0.02), (0.22, 0.2), (0.14, 0.4), (0, 0.42)], 14)
    for i in range(34):
        x, y = s.r.uniform(-13, 13), s.r.uniform(2.2, 13)
        if abs(x) < 2.3:
            continue
        a, k = s.r.uniform(-0.3, 0.3), s.r.uniform(0.75, 1.2)
        lean = s.r.uniform(-0.12, 0.12)
        s.box(st, x, y, -0.1, 0.72 * k, 0.17, 0.8 * k, a, 0.03, lean=lean)
        if i % 3:
            s.turned(st, x, y, 0.68 * k, [(0, -0.085), (0.36 * k, -0.085), (0.36 * k, 0.085), (0, 0.085)], 20, RZ(a) @ RY(lean) @ RX(math.pi / 2), False)
        else:
            s.box(st, x, y, 0.65 * k, 0.16, 0.15, 0.7, a, 0.02, lean=lean)
            s.box(st, x, y, 0.98 * k, 0.5, 0.15, 0.14, a, 0.02, lean=lean)
    bark = S("rock", "8a7a70")
    for x, y, h, k in ((-6.4, 5.4, 6.0, 1), (7.2, 6.4, 7.0, 2), (-11, 11, 8, 3), (12, 12, 8, 5), (5, 15, 7, 8), (-7, 17, 8, 9)):
        s.tree(bark, x, y, h, k)
    s.prop("tombstone", -3.0, 3.0, 0, 1.0, 0.3)
    s.prop("tombstone", 3.2, 3.6, 0, 1.0, -0.2)
    s.prop("lantern", -1.9, 5.2, 0, 1.0, 0)
    s.prop("lantern", 1.9, 6.4, 0, 1.0, 0)
    s.prop("deadtree", 4.8, 2.0, 0, 1.4, 0.8)
    s.lamp(-1.9, 5.0, 1.3, "80ffc0", 130, 0.15, 2.6, 7)
    s.lamp(1.9, 6.2, 1.3, "80ffc0", 130, 0.15, 2.4, 7)
    s.lamp(-2.2, 9.0, 2.8, "ffa050", 110, 0.15, 1.6, 7)
    s.lamp(2.2, 9.0, 2.8, "ffa050", 110, 0.15, 1.6, 7)
    s.lamp(0, 14.2, 2.6, "ff9a40", 170, 0.3, 0)
    s.lamp(-7, -3, 5, "7088ff", 260, 1.0, 2.2, 11)
    s.lamp(9, 14, 9, "7088ff", 900, 1.5, 0)


@place
def clocktower(s):
    br, wd = S("brass", "b0a088"), S("planks", "8a7460")
    s.ground(S("planks", "a08870"), -8, -10, 8, 8.5, 0)
    s.wall(S("blocks", "a89c8c"), -8, -10, -8, 9, 9, 0.6)
    s.wall(S("blocks", "a89c8c"), 8, 9, 8, -10, 9, 0.6)
    # The great clock's face from behind, the night's light through it
    s.wall(S("blocks", "a89c8c"), -8, 8.8, -4.1, 8.8, 9, 0.6)
    s.wall(S("blocks", "a89c8c"), 4.1, 8.8, 8, 8.8, 9, 0.6)
    s.box(S("blocks", "a89c8c"), 0, 8.8, 0, 8.4, 0.6, 0.7, bevel=0)
    s.box(S("blocks", "a89c8c"), 0, 8.8, 8.7, 8.4, 0.6, 0.6, bevel=0)
    for a, b in ((-1, 0), (1, 0), (-1, 1), (1, 1)):
        for i in range(8):                                              # (the corners round the dial filled in)
            t = math.pi / 2 * i / 8
            x, z = 4.0 * math.cos(t), 4.0 * math.sin(t)
            w = 4.2 - x
            zz = 4.7 + (z if b else -z - 0.8)
            s.box(S("blocks", "a89c8c"), a * (4.2 - w / 2), 8.8, zz, w, 0.6, 0.82, bevel=0)
    s.turned(Glow("ffe0a0", 0.75), 0, 8.95, 4.7, [(0, 0), (4.0, 0)], 64, RX(math.pi / 2), False)
    s.ring(br, 0, 8.6, 4.7, 4.0, 0.16)
    s.ring(br, 0, 8.6, 4.7, 3.1, 0.06)
    for k in range(12):
        a = TAU * k / 12
        s.box(br, 3.55 * math.sin(a), 8.62, 4.7 + 3.55 * math.cos(a) - 0.36, 0.14 if k % 3 else 0.26, 0.08, 0.72, bevel=0, lean=0) if k % 6 == 0 else s.tube(br, [(3.2 * math.sin(a), 8.62, 4.7 + 3.2 * math.cos(a)), (3.9 * math.sin(a), 8.62, 4.7 + 3.9 * math.cos(a))], 0.07, 6)
        s.tube(br, [(0.7 * math.sin(a), 8.7, 4.7 + 0.7 * math.cos(a)), (3.1 * math.sin(a), 8.7, 4.7 + 3.1 * math.cos(a))], 0.03, 5)
    s.tube(br, [(0, 8.4, 4.7), (-1.5, 8.4, 6.1)], [0.13, 0.03], 6)           # (11:11)
    s.tube(br, [(0, 8.4, 4.7), (1.1, 8.4, 7.5)], [0.10, 0.02], 6)
    s.turned(br, 0, 8.4, 4.7, [(0, 0.3), (0.3, 0.26), (0.36, 0)], 20, RX(math.pi / 2))
    for x, y, z, r, n, a in ((-4.9, 6.6, 2.0, 1.7, 26, 0), (-6.6, 6.2, 4.3, 1.1, 18, 0.1), (5.2, 6.8, 1.6, 1.5, 22, 0), (6.5, 6.5, 4.0, 1.5, 24, 0.07), (3.9, 7.4, 5.6, 0.8, 14, 0.1), (-4.0, 7.4, 6.0, 0.9, 16, 0)):
        with s.moving("roll", (1 if a else -1) * 0.5 / r, x, y, z):
            s.gear(br, 0, 0, 0, r, 0.22, n, None, a)
        s.tube(S("plates", "6a625a"), [(x, y - 0.3, z), (x, 8.8, z)], 0.08, 8)
    for x, z, r in ((-7.55, 3.0, 1.5), (7.55, 2.8, 1.6), (-7.5, 5.5, 1.0)):
        with s.moving("roll", 0.35 / r, x, 1.6 + r, z, math.pi / 2):
            s.gear(S("brass", "9a8468"), 0, 0, 0, r, 0.2, 20)
    for y in (-3, 1.5, 6):                                              # beams, the pendulum
        s.box(wd, 0, y, 7.6, 16, 0.36, 0.4, bevel=0.03)
        for x in (-7.4, 7.4):
            s.box(wd, x, y, 0, 0.34, 0.34, 7.6, bevel=0.03)
            s.tube(wd, [(x, y, 5.6), (x * 0.76, y, 7.6)], 0.12, 4)
    s.tube(br, [(1.9, 6.6, 8), (2.7, 6.4, 1.9)], 0.05, 8)
    s.turned(br, 2.75, 6.4, 1.55, [(0, -0.12), (0.3, -0.1), (0.46, 0), (0.3, 0.1), (0, 0.12)], 30, RX(math.pi / 2))
    s.rail(br, [(-4, 7.6, 0), (4, 7.6, 0)], 1.0, 0.8, 0.03)
    s.lamp(0, 7.6, 4.7, "ffd890", 900, 2.0, 3.6, 13)
    s.lamp(-6.2, 0.6, 3.2, "ffa850", 170, 0.2, 2.6, 8)
    s.lamp(6.2, 0.6, 3.2, "ffa850", 170, 0.2, 2.2, 8)
    s.lamp(0, -6, 6, "6a78ff", 120, 1.0, 1.2, 12)
    for x in (-6.2, 6.2):
        s.tube(S("plates", "4a4038"), [(x, 0.6, 7.6), (x, 0.6, 3.6)], 0.02, 4)
        s.box(Glow("ffb860", 4), x, 0.6, 3.2, 0.18, 0.18, 0.3, bevel=0)
        s.turned(br, x, 0.6, 3.5, [(0.22, 0), (0.2, 0.05), (0.03, 0.16)], 14)
    s.prop("gears", -4.4, 3.6, 0, 1.0, 0.4)
    s.prop("clock", 4.7, 3.4, 0, 1.1, -0.4)
    s.prop("bell", 5.8, -1.6, 0, 1.0, 0)


@place
def frozen(s):
    s.ground(S("ice", "98a8b8"), -11, -10, 11, 11, 0)
    s.ground(S("snow", "b0b8c8"), -50, 8.5, 50, 60, 0.05, 1.6, 0.4, 1.5, 2.0, fn=lambda x, y: 0.06 * max(0, y - 9))
    for x in (-1, 1):
        s.ground(S("snow", "b0b8c8"), min(x * 9, x * 50), -10, max(x * 9, x * 50), 9, 0.05, 1.2, 0.4, 1.2, 4.0, fn=lambda a, y: 0.08 * max(0, abs(a) - 9))
    for i, (x, y, w, h) in enumerate(((-9, 5, 4, 2.6), (9.5, 5.5, 4.5, 3.2), (-11, -1, 5, 3.4), (11.5, -2, 4, 2.6), (-5, 10.5, 4, 1.9), (5, 11, 5, 2.4), (0, 12, 3, 1.3))):
        s.rock(S("rock", "98a4b4"), x, y, -0.3, w, w * 0.8, h, i, 0.4, 4, i)
        s.rock(S("snow", "b8c0d0"), x, y, h * 0.55, w * 0.86, w * 0.7, h * 0.42, i + 0.2, 0.25, 4, i, True)
    for i in range(26):                                                  # firs under snow
        x, y = s.r.uniform(-26, 26), s.r.uniform(12, 32)
        h = s.r.uniform(4, 8)
        s.tube(S("planks", "5a4a40"), [(x, y, 0), (x, y, h * 0.5)], 0.14, 6)
        for k in range(5):
            t = k / 5
            r = (1 - t) * h * 0.24 + 0.2
            for m, dz, rr in ((S("soil", "3c5a50"), 0.0, 1.0), (S("snow", "b0bccc"), 0.10, 0.86)):
                s.turned(m, x, y, h * (0.16 + 0.8 * t) + dz, [(r * rr, 0), (r * 0.5 * rr, h * 0.10), (0.02, h * 0.24)], 9, RY(s.r.uniform(-0.05, 0.05)), False)
    wreck = S("planks", "7a7480")                                        # a hull frozen in where it stopped
    for i in range(8):
        x = -6.6 + 0.9 * i
        s.tube(wreck, [(x, 8.6, -0.3), (x + 0.1, 7.7, 1.0), (x + 0.3, 7.6, 2.6 - 0.14 * i)], [0.12, 0.10, 0.05], 6)
    s.tube(wreck, [(-7.4, 8.5, 0.1), (0.8, 8.6, 0.05)], 0.2, 7)
    for z in (0.9, 1.5):
        s.tube(wreck, [(-6.7, 7.75, z), (-1.4, 7.72, z - 0.1)], 0.07, 5)
    s.tube(wreck, [(-3.2, 8.6, 0), (-1.0, 8.8, 7.0)], [0.2, 0.08], 8)
    s.prop("brazier", 3.6, 4.2, 0, 1.0, 0)
    s.prop("brazier", -4.4, 3.8, 0, 1.0, 0)
    s.lamp(3.6, 4.0, 1.7, "ff9040", 260, 0.2, 3.2, 8)
    s.lamp(-4.4, 3.6, 1.7, "ff9040", 230, 0.2, 2.8, 8)
    s.lamp(-10, 9, 12, "a0c8ff", 1900, 3.0, 0)
    s.lamp(5, -5, 6, "90b8ff", 260, 2.0, 2.0, 14)
    s.prop("icicles", 6.4, 4.4, 0, 1.4, -0.4)
    s.prop("icicles", -6.6, 1.2, 0, 1.2, 0.6)
    s.prop("anchor", 1.0, 6.4, 0, 1.2, 1.0)
    s.prop("crate", 5.4, 1.8, 0, 0.9, 0.4)


# ── Places to be seen in ─────────────────────────────────────────────────────

@place
def casino(s):
    gold, wall_ = S("brass", "c0b090"), S("planks", "6c3a30")
    s.ground(S("carpet", "8c1c24"), -9, -10, 9, 11, 0)
    s.wall(wall_, -9, 11, 9, 11, 6.4, 0.3)
    s.wall(wall_, -9, -10, -9, 11, 6.4, 0.3)
    s.wall(wall_, 9, 11, 9, -10, 6.4, 0.3)
    with s.moving("roof"):
        s.ground(S("tiles", "5a3030"), -9, -4, 9, 11, 6.4)
    for z, h in ((0, 0.24), (1.15, 0.08), (5.2, 0.2), (6.1, 0.3)):
        s.box(gold, 0, 10.8, z, 18, 0.12, h, bevel=0.02)
        for x in (-8.8, 8.8):
            s.box(gold, x, 0.5, z, 0.12, 21, h, bevel=0.02)
    for i in range(7):                                                   # panels, and mirrors on the end wall
        x = -7.8 + 2.6 * i
        s.box(gold, x, 10.78, 1.5, 0.08, 0.1, 3.4, bevel=0)
        if i < 6:
            s.box(paint("Glass|30282c"), x + 1.3, 10.82, 1.7, 1.9, 0.04, 3.0, bevel=0)
            s.ring(gold, x + 1.3, 10.76, 4.7, 0.16, 0.03, None, 18)
    for y in (-2, 2.6, 7.2):
        for x in (-7.2, 7.2):
            s.column(S("marble", "b8a898"), x, y, 0.36, 6.4)
    for x, y in ((-3.6, 7.6), (3.6, 7.6), (0, 2.2)):                      # chandeliers
        r = 0.85
        s.tube(gold, [(x, y, 6.4), (x, y, 5.0)], 0.03, 6)
        for rr, z in ((r, 4.7), (r * 0.6, 5.1)):
            s.ring(gold, x, y, z, rr, 0.03, RX(math.pi / 2), 36)
            for k in range(int(rr * 14)):
                a = TAU * k / int(rr * 14)
                s.tube(paint("Glass|c8b890"), [(x + rr * math.cos(a), y + rr * math.sin(a), z), (x + rr * math.cos(a), y + rr * math.sin(a), z - 0.24)], [0.022, 0.004], 4)
                if k % 2 == 0:
                    s.box(Glow("ffd890", 4), x + rr * math.cos(a), y + rr * math.sin(a), z + 0.05, 0.035, 0.035, 0.11, bevel=0)
        s.lamp(x, y, 4.3, "ffd08a", 330, 0.6, 2.8, 9)
    table(s, -3.7, 5.2, 0.3)
    table(s, 4.0, 5.4, -0.3, True)
    s.neon("ffb020", [(-2.6, 10.6, 5.65), (2.6, 10.6, 5.65)], 0.035, holder=False)
    for x in (-6.3, -5.2, 5.2, 6.3):
        s.prop("slotmachine", x, 9.9, 0, 1.0, 0)
    for y in (-0.6, 0.7, 4.4, 5.6):
        s.prop("slotmachine", 8.2, y, 0, 1.0, -math.pi / 2)
        s.prop("slotmachine", -8.2, y, 0, 1.0, math.pi / 2)
    s.lamp(-6.8, 2.6, 2.2, "ff4060", 130, 0.6, 2.2, 7)
    s.lamp(6.8, 2.6, 2.2, "ffb020", 130, 0.6, 2.2, 7)
    s.rail(gold, [(-2.0, 9.0, 0), (2.0, 9.0, 0)], 0.95, 1.0, 0.03, 1)


def table(s, x, y, turn, wheel=False):
    gold = S("brass", "c0b090")
    q = T(x, y, 0) @ RZ(turn) @ Matrix.Diagonal((1.45, 0.85, 1, 1))
    s.turned(S("planks", "5a3428"), 0, 0, 0, [(0.35, 0), (0.42, 0.05), (0.2, 0.2), (0.24, 0.6), (0.7, 0.74), (0.74, 0.8)], 30, q)
    s.turned(S("carpet", "1c5a38"), 0, 0, 0, [(0, 0.80), (0.95, 0.80)], 40, q)
    s.turned(S("planks", "4a2820"), 0, 0, 0, [(0.92, 0.72), (0.92, 0.84), (0.97, 0.90), (1.06, 0.90), (1.10, 0.84), (1.08, 0.74), (0.9, 0.72)], 40, q)
    for i in range(26):
        a, r = s.r.uniform(0, TAU), s.r.uniform(0.15, 0.8)
        p = q @ Vector((r * math.cos(a), r * math.sin(a), 0.8))
        for k in range(s.r.randint(1, 7)):
            s.turned(S("tiles", s.r.choice(["c02828", "28407a", "d8d0c0", "20202a", "2a7a48"])), p.x, p.y, p.z + 0.012 * k, [(0, 0), (0.032, 0), (0.032, 0.010), (0, 0.010)], 12, None, False)
    if wheel:
        p = q @ Vector((-0.45, 0, 0.82))
        s.turned(S("planks", "5a2c20"), p.x, p.y, p.z, [(0.45, 0), (0.46, 0.1), (0.41, 0.12), (0.3, 0.04), (0.08, 0.02)], 36)
        s.turned(gold, p.x, p.y, p.z, [(0.09, 0.02), (0.05, 0.08), (0.03, 0.2), (0, 0.22)], 16)
        for k in range(18):
            a = TAU * k / 18
            s.box(S("tiles", "b02020" if k % 2 else "181818"), p.x + 0.3 * math.cos(a), p.y + 0.3 * math.sin(a), p.z + 0.045, 0.11, 0.07, 0.012, a, 0)


@place
def pit(s):
    st = S("concrete", "b0a48c")
    s.ground(S("sand", "a4968a"), -6.4, -10, 6.4, 6.2, 0, 0.03)
    m = S("plates", "7c7870")
    # The cage's wire, the terraces behind it full of nobody, lamps over the ring
    for x0, y0, x1, y1 in ((-6.4, 6.2, 6.4, 6.2), (-6.4, -7, -6.4, 6.2), (6.4, 6.2, 6.4, -7)):
        n = int(math.hypot(x1 - x0, y1 - y0) / 0.24)
        a, b = Vector((x0, y0, 0)), Vector((x1, y1, 0))
        d = (b - a).normalized()
        for i in range(-10, n):
            for sgn in (1, -1):
                p = a + d * 0.24 * i
                pts = [(p + d * (0 if sgn > 0 else 2.4), 0.5), (p + d * (2.4 if sgn > 0 else 0), 3.0)]
                if all(-0.01 <= (q - a).dot(d) <= (b - a).length + 0.01 for q, _ in pts):
                    s.tube(m, [Vector((q.x, q.y, z)) for q, z in pts], 0.008, 3)
        for i in range(int((b - a).length / 2.1) + 1):
            p = a + d * 2.1 * i
            s.tube(m, [p, p + Vector((0, 0, 3.1))], 0.05, 7)
        for z in (0.5, 3.05):
            s.tube(m, [a + Vector((0, 0, z)), b + Vector((0, 0, z))], 0.035, 6)
        s.wall(S("planks", "7c6a58"), x0, y0, x1, y1, 0.5, 0.12)
    for k in range(6):
        s.box(st, 0, 7.6 + 1.0 * k, 0, 22, 1.0, 0.7 + 0.45 * k, bevel=0.03)
        for sx in (-1, 1):
            s.box(st, sx * (7.8 + 1.0 * k), -1, 0, 1.0, 17, 0.7 + 0.45 * k, bevel=0.03)
    for g in range(8):                                                  # the crowd, in the dark: on their feet in eights
        with s.moving("cheer", 0.7 + 0.13 * g):
            for i in range(14):
                k = s.r.randint(0, 5)
                if s.r.random() < 0.45:
                    x, y = s.r.uniform(-9, 9), 7.6 + k
                else:
                    x, y = s.r.choice((-1, 1)) * (7.8 + k), s.r.uniform(-6, 6)
                watcher(s, x, y, 0.7 + 0.45 * k)
    s.wall(S("brick", "8a7a70"), -15, 14, 15, 14, 9, 0.4)
    for x, y in ((-2.7, 2.6), (2.7, 2.6), (0, -1.6)):
        with s.moving("roof"):
            s.tube(m, [(x, y, 7.5), (x, y, 4.9)], 0.02, 5)
            s.turned(S("plates", "3c4a40"), x, y, 4.55, [(0.55, 0), (0.5, 0.06), (0.16, 0.3), (0.05, 0.36)], 28)
            s.turned(Glow("ffe0a0", 5), x, y, 4.56, [(0, 0), (0.15, 0.03), (0.2, 0.12), (0, 0.2)], 14)
        s.lamp(x, y, 4.4, "ffdc9c", 520, 0.25, 3.4, 9)
    s.lamp(0, 12, 5, "ff6030", 160, 0.8, 0)
    s.lamp(-9, 3, 5, "ff8040", 130, 0.8, 1.4, 9)
    for x in (-5.8, 5.8):
        s.prop("ringpost", x, 5.6, 0, 1.2, 0)
        s.prop("spotlight", x * 0.93, -3.0, 0, 1.0, math.copysign(0.9, -x))
    s.box(S("planks", "8a7464"), 0, 5.5, 0, 1.6, 0.5, 0.45, bevel=0.03)


@place
def koi(s):
    s.ground(paint("Water|1c4a48"), -11, 1.4, 11, 13, -0.12, step=2)
    s.ground(S("cobble", "a09c94"), -11, -10, 11, 1.4, 0.0, 0.05)
    s.ground(S("grass", "868c68"), -30, 11.5, 30, 40, 0.1, 0.6, 0.6, 1.2)
    for x in (-1, 1):
        s.ground(S("grass", "868c68"), min(x * 8.5, x * 30), -10, max(x * 8.5, x * 30), 12, 0.08, 0.5, 0.6, 0.9)
    for i in range(30):
        a = math.pi * i / 29
        x, y = 8.8 * math.cos(a) * s.r.uniform(0.95, 1.05), 2.0 + 10 * math.sin(a) * s.r.uniform(0.95, 1.05)
        k = s.r.uniform(0.6, 1.5)
        s.rock(S("rock", "a4aca4"), x, y, -0.35, k * 1.3, k, k * 0.8, i, 0.35, 3, i)
    for i in range(9):
        s.rock(S("rock", "a0a49c"), -4.4 + 1.1 * i, 1.5 + 0.15 * math.sin(i * 2), -0.3, 0.9, 0.7, 0.55, i + 50, 0.3, 3, i)
    red = S("planks", "b03020")
    n = 16                                                                  # the bridge
    for i in range(n + 1):
        t = i / n
        x, z = -4.6 + 9.2 * t, 0.15 + 1.5 * math.sin(math.pi * t)
        s.box(red, x, 8.2, z, 0.6, 1.9, 0.1, bevel=0.01, lean=-math.atan2(1.5 * math.pi * math.cos(math.pi * t), 9.2))
        if i % 2 == 0:
            for y in (7.3, 9.1):
                s.box(red, x, y, z, 0.13, 0.13, 0.95, bevel=0.015)
                s.turned(S("brass", "c0b090"), x, y, z + 0.95, [(0.08, 0), (0.09, 0.05), (0.05, 0.12), (0, 0.18)], 10)
    for y in (7.3, 9.1):
        for h in (0.45, 0.85):
            s.tube(red, [(-4.6 + 9.2 * i / 20, y, 0.15 + 1.5 * math.sin(math.pi * i / 20) + h) for i in range(21)], 0.045, 6)
    house(s, 0, 17.5)
    pink = S("carpet", "f090b0")
    for x, y, h, k in ((-7.2, 5.6, 5.2, 3), (7.6, 6.6, 5.8, 4), (-10, 12, 6, 6), (10.5, 13, 6.5, 7)):
        s.tree(S("rock", "8a6c60"), x, y, h, k, pink)
    s.prop("stonelantern", -5.0, 2.2, 0.1, 1.1, 0.2)
    s.prop("stonelantern", 5.2, 2.0, 0.1, 1.1, -0.2)
    s.prop("bamboo", -8.0, 1.0, 0.05, 1.5, 0)
    s.prop("bamboo", 8.4, 0.6, 0.05, 1.5, 1)
    s.prop("bonsai", 6.6, -0.6, 0.0, 1.2, 0)
    for x in range(-3, 4):                                                  # paper lanterns on a line
        z = 3.6 - 0.35 * (1 - (x / 3.2) ** 2)
        s.turned(Glow("ff6a30", 1.35), x * 1.9, 5.0, z - 0.5, [(0.07 + 0.175 * math.sin(math.pi * k / 24) ** 0.7 * (1.0 if k % 3 else 0.965), 0.4 * k / 24) for k in range(25)], 32)
        s.turned(S("planks", "3a2820"), x * 1.9, 5.0, z - 0.52, [(0, 0), (0.09, 0), (0.09, 0.03), (0, 0.03)], 10)
        s.lamp(x * 1.9, 4.9, z - 0.35, "ff8a50", 60, 0.2, 1.7 if x % 2 else 0, 6)
    s.cable((-7.2, 5, 4.0), (7.6, 5, 4.0), 0.42)
    s.lamp(-5.0, 2.0, 1.0, "ffd090", 70, 0.12, 1.8, 5)
    s.lamp(5.2, 1.8, 1.0, "ffd090", 70, 0.12, 1.8, 5)
    s.lamp(-6, -4, 6, "a0b8ff", 420, 1.6, 2.0, 13)
    s.lamp(5, 12, 9, "a0b8ff", 900, 2.0, 0)
    for i in range(14):
        s.turned(S("soil", "5a8a4c"), s.r.uniform(-6, 6), s.r.uniform(3, 7), -0.10, [(0, 0), (s.r.uniform(0.15, 0.32), 0.01)], 12)


def house(s, x, y):
    """A tea house across the water, its paper walls lit."""
    wd, rf = S("planks", "6c4c3c"), S("corrugated", "4c5664")
    s.box(wd, x, y, 0.1, 9, 5, 0.6, bevel=0.03)
    s.box(Glow("ffc070", 0.55), x, y + 0.3, 0.7, 7.4, 3.6, 2.5, bevel=0)
    for i in range(9):
        s.box(wd, x - 3.75 + 0.9375 * i, y - 1.55, 0.7, 0.12 if i % 2 == 0 else 0.05, 0.12, 2.5, bevel=0)
    for z in (0.7, 1.5, 2.3, 3.1):
        s.box(wd, x, y - 1.55, z, 7.6, 0.1, 0.06, bevel=0)
    for sx in (-4.2, 4.2):
        for sy in (-2.2, 2.2):
            s.box(wd, x + sx, y + sy, 0.6, 0.2, 0.2, 2.7, bevel=0.01)
    import bmesh
    for z, w, d, h in ((3.3, 11.5, 7.4, 1.7), (5.2, 6.5, 4.4, 1.5)):
        b = bmesh.new()
        rows = []
        for i in range(7):
            t = i / 6
            k = (1 - t) ** 1.0
            lift = h * t ** 0.75
            line = []
            for a, c in ((-1, -1), (-0.5, -1), (0, -1), (0.5, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0)):
                up = 0.45 * (1 - t) ** 3 * (abs(a) * abs(c)) ** 2
                line.append(b.verts.new((x + a * (w / 2 * k + 0.6 * t * w / 6), y + c * d / 2 * (k * 0.94 + 0.06), z + lift + up)))
            rows.append(line)
        for p, r in zip(rows, rows[1:]):
            for i in range(10):
                b.faces.new((p[i], p[(i + 1) % 10], r[(i + 1) % 10], r[i]))
        b.faces.new(rows[-1])
        s.pour(b, rf, None, False)
        s.box(wd, x, y, z + h - 0.06, w / 3.2, 0.3, 0.22, bevel=0.03)
    s.box(Glow("ffc070", 0.5), x, y, 4.6, 4.2, 2.6, 1.0, bevel=0)
    s.lamp(x, y - 3.2, 2.2, "ffb868", 500, 1.2, 0)


# ── Nebula, and far places ───────────────────────────────────────────────────

@place
def lab(s):
    pl, wh = S("plates", "9ca4b0"), S("tiles", "a0b0b0")
    s.ground(S("tiles", "8ca09c"), -8, -10, 8, 9.5, 0)
    s.wall(pl, -8, 9.5, 8, 9.5, 6, 0.3)
    s.wall(pl, -8, -10, -8, 9.5, 6, 0.3)
    s.wall(pl, 8, 9.5, 8, -10, 6, 0.3)
    with s.moving("roof"):
        s.ground(S("plates", "5c646c"), -8, -4, 8, 9.5, 6)
    for x in (-5.6, -3.6, 3.6, 5.6):                                         # things in tanks
        _tank(s, x, 7.9, 1 + abs(x) * 0.03)
    s.arch(pl, 0, 9.2, 2.6, 3.6, 0.35, 0.6, pointed=False)
    s.box(S("plates", "505860"), 0, 9.35, 0, 2.6, 0.12, 3.0, bevel=0)
    s.box(Glow("40ff98", 2.5), 0, 9.24, 1.5, 0.06, 0.05, 1.2, bevel=0)
    s.neon("40ffa0", [(-1.5, 8.95, 3.75), (1.5, 8.95, 3.75)], 0.035, holder=False)
    for y in (-1.6, 1.4, 4.4):                                                # consoles down the sides, screens over them
        for sx in (-1, 1):
            s.box(pl, sx * 7.2, y, 0, 1.0, 2.4, 0.95, bevel=0.03)
            s.box(S("plates", "3c444c"), sx * 7.35, y, 0.95, 0.7, 2.3, 0.12, bevel=0.02, lean=-sx * 0.0)
            for k in (-0.72, 0, 0.72):
                screen(s, T(sx * 7.74, y + k, 1.74) @ RZ(sx * -math.pi / 2), 0.66, 0.48, ["40ffa0", "50c8ff", "40ffa0", "b070ff"][s.r.randint(0, 3)])
            for k in range(9):
                s.box(Glow(s.r.choice(["ff5040", "40ffa0", "ffd050", "50c8ff"]), 3), sx * (7.0 + 0.09 * (k % 3)), y - 0.9 + 0.2 * k, 1.07, 0.04, 0.06, 0.02, bevel=0)
    for x in (-3.0, 3.0):
        for y in (-2.0, 1.6, 5.2):
            with s.moving("roof"):
                s.box(S("plates", "4a525a"), x, y, 5.75, 0.5, 2.3, 0.16, bevel=0.02)
                s.box(Glow("d8fff0", 3.2), x, y, 5.73, 0.3, 2.1, 0.03, bevel=0)
            s.lamp(x, y, 5.4, "c8ffe8", 150, 0.5, 1.6 if y < 5 else 0, 8)
    for k in range(5):
        s.pipe(S("plates", "8a94a0"), [(-7.7, -9, 3.4 + 0.3 * k), (-7.7, 9.0, 3.4 + 0.3 * k)], 0.07 + 0.02 * (k % 2))
    s.pipe(S("plates", "8a94a0"), [(7.7, -9, 4.2), (7.7, 9.0, 4.2)], 0.16)
    s.pipe(S("plates", "a08058"), [(7.7, -9, 4.7), (7.7, 9.0, 4.7)], 0.08)
    s.lamp(-4.6, 6.7, 1.9, "30ff90", 230, 0.5, 3.0, 8)
    s.lamp(4.6, 6.7, 1.9, "30ff90", 230, 0.5, 3.0, 8)
    s.lamp(-6.6, 0, 1.7, "50c8ff", 60, 0.5, 1.8, 6)
    s.box(S("plates", "7a828c"), 3.5, 4.0, 0, 1.9, 0.9, 0.9, -0.25, 0.03)
    s.prop("flasks", 3.5, 4.0, 0.9, 0.55, -0.25)
    s.prop("tank", -3.9, 4.2, 0, 1.0, 0.3)
    s.prop("toxic", 5.7, 2.9, 0, 0.9, 0.3)
    s.prop("toxic", -5.8, 2.7, 0, 0.9, 0.3)
    for y in (0.2, 1.7):
        s.box(S("plates", "d0a030"), 0, 5.2 + y * 0.4, 0.0, 5.0, 0.12, 0.02, bevel=0)
    del wh


def _tank(s, x, y, k):
    m = S("plates", "7c8690")
    s.turned(m, x, y, 0, [(0, 0), (0.78, 0), (0.78, 0.25), (0.66, 0.34), (0.66, 0.5), (0.0, 0.5)], 30)
    s.turned(m, x, y, 3.2, [(0, 0), (0.66, 0), (0.66, 0.16), (0.8, 0.25), (0.8, 0.6), (0.4, 0.9), (0, 0.9)], 30)
    s.turned(paint("Glass|30ff90"), x, y, 0.5, [(0.6, 0), (0.6, 2.7)], 30)
    grid(s, Glow("1c9a58", 0.55, "tank"), [[Vector((x + 0.53 * math.cos(a), y + 0.53 * math.sin(a), 0.5 + 2.62 * k / 6)) for a in [-0.35 + (math.pi + 0.7) * i / 20 for i in range(21)]] for k in range(7)])      # (its far side: what's in it stands out against the light)
    for a in range(6):
        t = TAU * a / 6
        s.tube(m, [(x + 0.66 * math.cos(t), y + 0.66 * math.sin(t), 0.4), (x + 0.66 * math.cos(t), y + 0.66 * math.sin(t), 3.3)], 0.03, 5)
    s.pipe(m, [(x, y, 4.0), (x, y, 5.9)], 0.13)


@place
def observatory(s):
    st, br = S("marble", "8c84a4"), S("brass", "b8a890")
    s.turned(S("marble", "7c7894"), 0, 1, 0, [(0, 0), (1, 0), (2, 0), (3, 0), (4, 0), (5, 0), (6, 0), (7, 0), (8, 0), (9.4, 0)], 48)
    for r in (3.4, 3.7, 7.9):
        s.ring(br, 0, 1, 0.0, r, 0.025, RX(math.pi / 2), 72)
    for k in range(12):
        a = TAU * k / 12
        s.tube(br, [(3.75 * math.cos(a), 1 + 3.75 * math.sin(a), 0.0), (7.85 * math.cos(a), 1 + 7.85 * math.sin(a), 0.0)], 0.02, 5)
    # The drum's wall, the dome over it split open on the stars
    n = 26
    for i in range(n):
        a = -0.35 + (math.pi + 0.7) * i / (n - 1)
        x, y = 9.2 * math.cos(a), 1 + 9.2 * math.sin(a)
        s.box(st, x, y, 0, 1.35, 0.5, 4.4, a + math.pi / 2, 0.0)
        s.box(br, x * 0.985, 1 + (y - 1) * 0.985, 4.3, 1.4, 0.7, 0.24, a + math.pi / 2, 0.02)
        if i % 3 == 0:
            s.column(st, 8.6 * math.cos(a), 1 + 8.6 * math.sin(a), 0.26, 4.3)
    import bmesh
    for side in (-1, 1):
        b = bmesh.new()
        rows = []
        for i in range(15):
            a = math.pi / 2 - side * (0.24 + (math.pi / 2 + 0.2) * i / 14)
            rows.append([b.verts.new((9.3 * math.cos(a) * math.cos(e), 1 + 9.3 * math.sin(a) * math.cos(e), 4.5 + 7.4 * math.sin(e))) for e in [1.38 * j / 9 for j in range(10)]])
        for p, q in zip(rows, rows[1:]):
            for j in range(9):
                b.faces.new((p[j], p[j + 1], q[j + 1], q[j]))
        s.pour(b, S("plates", "6c6884"), None, True)
        for i in range(0, 15, 2):
            a = math.pi / 2 - side * (0.24 + (math.pi / 2 + 0.2) * i / 14)
            s.tube(br, [(9.2 * math.cos(a) * math.cos(e), 1 + 9.2 * math.sin(a) * math.cos(e), 4.5 + 7.3 * math.sin(e)) for e in [1.38 * j / 12 for j in range(13)]], 0.06, 5)
    # The great telescope, pointing out through the gap
    s.turned(st, 0, 6.6, 0, [(0, 0), (1.5, 0), (1.5, 0.3), (1.2, 0.4), (0.7, 0.7), (0.6, 1.9), (0.8, 2.1), (0, 2.1)], 30)
    q = T(0, 6.6, 2.9) @ RX(-0.62)
    for prof in ([(0, -2.3), (0.22, -2.3), (0.26, -1.8), (0.4, -1.7), (0.42, 0.0), (0.42, 0.1)], [(0.5, 0.05), (0.52, 0.2), (0.5, 2.4)], [(0.62, 2.35), (0.64, 4.4), (0.72, 4.45), (0.72, 4.65), (0.58, 4.65), (0.56, 4.0)]):
        s.turned(br, 0, 0, 0, prof, 30, q)
    s.turned(paint("Glass|6050c0"), 0, 0, 0, [(0, 4.42), (0.58, 4.4)], 24, q)
    s.gear(br, 0.75, 6.6, 2.9, 0.9, 0.12, 26, RZ(math.pi / 2))
    s.gear(br, -0.75, 6.6, 2.9, 0.9, 0.12, 26, RZ(math.pi / 2))
    for x, y in ((-4.7, 5.0), (4.7, 5.0)):                                    # shelves of books
        a = -0.62 if x < 0 else 0.62
        s.box(S("planks", "5c4438"), x * 1.25, y + 1.1, 0, 2.6, 0.5, 3.3, a * -1.0, 0.02)
        for z in range(4):
            for i in range(17):
                p = T(x * 1.25, y + 1.1, 0) @ RZ(-a) @ Vector((-1.15 + 0.14 * i, -0.24, 0.25 + 0.76 * z))
                s.box(S("canvas", s.r.choice(["6a2c2c", "2c3c6a", "6a5a30", "2c5a44", "5a3c6a", "8a7a60", "3a3440"])), p.x, p.y, p.z, 0.11, 0.2, s.r.uniform(0.42, 0.6), -a, 0)
    for k in range(7):
        a = 0.12 + (math.pi - 0.24) * k / 6
        x, y = 7.9 * math.cos(a), 1 + 7.9 * math.sin(a)
        s.tube(br, [(x, y, 0), (x, y, 1.7)], 0.03, 6)
        s.turned(Glow("ffc070", 3), x, y, 1.7, [(0.03, 0), (0.09, 0.06), (0.09, 0.16), (0.02, 0.24)], 12)
        s.lamp(x * 0.96, y * 0.96, 1.9, "ffb868", 90, 0.12, 1.7 if k in (0, 2, 4, 6) else 0, 6)
    s.lamp(0, 6.0, 9.5, "8060ff", 1500, 1.6, 3.0, 15)
    s.lamp(-5, -5, 5, "7a60ff", 260, 1.2, 2.2, 12)
    s.prop("orrery", -3.6, 4.0, 0, 1.2, 0)
    s.prop("crystals", 4.0, 3.6, 0, 1.0, 0.5)
    s.prop("telescope", 6.4, 2.2, 0, 1.0, -0.8)


@place
def mirror(s):
    vi = S("ice", "8c60c0")
    s.turned(vi, 0, 1, 0, [(0, 0), (1, 0), (2, 0), (3, 0), (4, 0), (5, 0), (6, 0.0), (7, 0.02), (8, -0.1), (8.6, -1.4), (5, -5), (0, -8)], 36)
    # Shards of another city's glass, standing and hanging
    r = s.r
    for i in range(46):
        a = r.uniform(-0.25, math.pi + 0.25)
        far = r.uniform(8.6, 30)
        x, y, z = far * math.cos(a), 1 + far * math.sin(a), r.uniform(-3, 3 + far * 0.35)
        k = r.uniform(0.6, 1.4) * (0.5 + far / 11)
        with (s.moving("float", r.uniform(0.3, 0.8), x, y, z) if i % 2 else contextlib.nullcontext()):
            o = (0, 0, 0) if i % 2 else (x, y, z)
            _shard(s, S("ice", r.choice(["7850b0", "9068d0", "5c4090"])) if i % 3 else paint("Glass|7040d0"), *o, k * 0.5, k * 1.7, k * 0.16, r.uniform(-0.7, 0.7), r.uniform(0, TAU))
    for i, (x, y, h, t) in enumerate(((-5.2, 5.6, 4.6, 0.12), (-3.4, 7.4, 6.4, -0.06), (4.0, 7.2, 6.8, 0.08), (5.8, 5.0, 4.4, -0.14), (0.4, 9.0, 7.6, 0.02))):
        s.box(S("brass", "7c7090"), x, y, 0, 1.9, 0.22, h, -x * 0.09, 0.03, lean=t)             # the great mirrors
        q = T(x, y, 0) @ RZ(-x * 0.09) @ RY(t)
        p = q @ Vector((0, -0.13, 0.2))
        s.box(Glow("3c1c78", 0.35, "mirror"), p.x, p.y, p.z, 1.56, 0.03, h - 0.4, -x * 0.09, 0, lean=t)
        for k in range(4):
            p = q @ Vector((r.uniform(-0.6, 0.6), -0.15, r.uniform(0.6, h - 0.8)))
            s.tube(Glow("c890ff", 1.6), [p, p + Vector((r.uniform(-0.6, 0.6), 0, r.uniform(-0.7, 0.7)))], 0.006, 3)
    for i in range(9):                                                        # a skyline upside down over it all
        x = -26 + 6.5 * i
        s.front(x, r.uniform(26, 40), r.uniform(4, 7), 5, r.uniform(10, 22), "4c3c74", 0, 22 - r.uniform(0, 3), False, False)
    s.lamp(-4.4, 4.4, 2.6, "a050ff", 300, 0.6, 3.4, 9)
    s.lamp(4.6, 4.2, 2.6, "ff50d0", 220, 0.6, 2.8, 9)
    s.lamp(0, 7.4, 6, "8058ff", 600, 1.0, 2.2, 12)
    s.lamp(0, -5, 5, "6a70ff", 200, 1.0, 1.8, 12)
    s.lamp(0, 24, 14, "a040ff", 6000, 3.0, 0)
    s.prop("shards", -6.0, 2.6, 0, 1.3, 0.4)
    s.prop("shards", 6.2, 2.2, 0, 1.2, 2.0)
    s.prop("crystals", 3.0, 5.4, 0, 1.0, 0)
    s.prop("obsidian", -2.8, 5.4, 0, 1.0, 0.4)


def _shard(s, m, x, y, z, w, h, d, lean, turn):
    import bmesh
    b = bmesh.new()
    pts = [(0, h), (w * s.r.uniform(0.5, 1), h * s.r.uniform(0.0, 0.4)), (w * s.r.uniform(0.0, 0.5), -h * s.r.uniform(0.5, 1)), (-w * s.r.uniform(0.5, 1), -h * s.r.uniform(-0.2, 0.4))]
    f = [b.verts.new((px, -d / 2, pz)) for px, pz in pts]
    k = [b.verts.new((px * 0.9, d / 2, pz * 0.9)) for px, pz in pts]
    b.faces.new(f)
    b.faces.new(k[::-1])
    for i in range(4):
        b.faces.new((f[i], k[i], k[(i + 1) % 4], f[(i + 1) % 4]))
    s.pour(b, m, T(x, y, z) @ RZ(turn) @ RY(lean))


@place
def caldera(s):
    lv, rk = S("lava", "bcbcbc"), S("rock", "6c5c58")
    s.ground(lv, -9, -10, 9, 8.5, 0, 0.05)
    s.ground(Glow("ff5a10", 0.75, "lava"), -60, 8, 60, 70, -1.6, step=6)
    for x in (-1, 1):
        s.ground(Glow("ff5a10", 0.75, "lava"), min(x * 8.6, x * 40), -10, max(x * 8.6, x * 40), 9, -1.6, step=6)
    for i in range(30):                                                       # crusts adrift on it
        a = s.r.uniform(-0.2, math.pi + 0.2)
        far = s.r.uniform(11, 42)
        s.rock(lv, far * math.cos(a), far * math.sin(a), -1.9, s.r.uniform(2, 7), s.r.uniform(2, 5), 0.6, i, 0.3, 3, i)
    for i in range(20):
        a = -0.1 + (math.pi + 0.2) * i / 19
        x, y = 9.4 * math.cos(a), 1 + 8.6 * math.sin(a)
        if abs(x) < 2.2:
            continue
        k = s.r.uniform(1.2, 2.6)
        s.rock(rk, x, y, -1.6, k * 1.5, k * 1.2, k * 1.3 + 1.0, i + 7, 0.45, 4, i)
    for i, (x, y, w, h) in enumerate(((-26, 30, 26, 24), (24, 34, 30, 28), (-8, 52, 34, 20), (46, 44, 30, 34), (-50, 40, 34, 30), (12, 62, 30, 26))):
        s.rock(rk, x, y, -4, w, w * 0.7, h, i + 30, 0.5, 5, i, strata=0.08)
    for x, y, z, w in ((-15.2, 21.0, 9, 1.6), (13.2, 24.5, 11, 2.0), (-3, 40, 10, 2.2)):                 # falls of it
        s.tube(Glow("ff7a1c", 1.6, "lava"), [(x, y + 1.5, z + 1), (x, y, z), (x + 0.4, y - 1.6, z * 0.4), (x + 0.2, y - 2.2, -1.6)], [w * 0.4, w * 0.5, w * 0.6, w], 8, 10)
        s.lamp(x, y - 5, z * 0.4, "ff6a20", 2600, 1.5, 0)
    for x, y, h, t in ((-4.6, 5.6, 3.8, 0.2), (4.8, 5.9, 4.6, -0.16), (-6.6, 2.6, 2.6, 0.3), (6.8, 2.2, 3.0, -0.25), (2.0, 7.4, 2.6, 0.1)):
        s.box(S("rock", "4c4444"), x, y, -0.3, 0.7, 0.6, h, y, 0.12, lean=t)                               # basalt posts
        s.box(S("rock", "4c4444"), x + 0.5, y + 0.4, -0.3, 0.6, 0.6, h * 0.65, y + 1, 0.12, lean=t * 0.6)
    for x, y, p in ((-7.6, 4.0, 900), (7.8, 4.2, 900), (0, 9.6, 1100), (-8, -3, 500), (8, -3, 500)):
        s.lamp(x, y, -0.6, "ff6018", p, 0.8, 3.2 if y > -2 else 2.2, 11)
    s.lamp(0, 4, 7, "ff9050", 260, 1.5, 0)
    s.prop("lavarock", -4.0, 3.6, 0, 1.1, 0.4)
    s.prop("lavarock", 4.4, 3.4, 0, 1.0, 1.6)
    s.prop("obsidian", 2.9, 5.6, 0, 1.1, 0)
    s.prop("brazier", -2.6, 5.6, 0, 1.0, 0)


@place
def canyon(s):
    rk = S("rock", "d08a5c")
    s.ground(S("sand", "c8a88c"), -14, -10, 14, 60, 0, 0.18, 0.7, 0.5)
    for i in range(16):                                                       # the walls, going back
        x = -1 if i % 2 else 1
        y = -4 + 4.2 * (i // 2)
        h = s.r.uniform(9, 17) + i * 0.6
        for k in range(3):
            s.rock(rk, x * (11.4 + s.r.uniform(-0.8, 1.8) + 1.5 * k + 0.12 * y), y, -1 + k * h * 0.28, 7.5 - k * 0.6, 6.4 - k * 0.5, h * 0.44, i * 3 + k, 0.35, 5 if i < 8 and k == 0 else 4 if i < 12 else 3, 0.25 * k, strata=0.16)
    for i, (x, y, w, h) in enumerate(((-9, 74, 14, 26), (12, 84, 18, 32), (0, 110, 22, 24), (30, 100, 30, 40), (-34, 96, 34, 38))):
        s.rock(rk, x, y, -2, w, w * 0.8, h, i + 60, 0.4, 5, i, strata=0.12)
    for i in range(16):
        x, y = s.r.uniform(-8, 8), s.r.uniform(3.4, 20)
        if abs(x) > 2.4:
            k = s.r.uniform(0.3, 1.5)
            s.rock(rk, x, y, -0.15 * k, k * 1.4, k, k * 0.8, i + 90, 0.4, 3, i)
    rail = S("plates", "8a6a58")                                              # a mine's rails into the dark
    for x in (-0.6, 0.6):
        s.tube(rail, [(x + 3.8 * (1 - i / 14) ** 2 * 0 + 3.9, 2.2 + 1.2 * i, 0.12) for i in range(15)], 0.045, 5)
    for i in range(20):
        s.box(S("planks", "8a705c"), 3.9, 2.0 + 0.85 * i, 0.0, 1.9, 0.24, 0.1, s.r.uniform(-0.05, 0.05), 0.01)
    wd = S("planks", "a08468")
    for x in (2.4, 5.4):
        s.box(wd, x, 17.6, 0, 0.4, 0.4, 3.4, bevel=0.03)
    s.box(wd, 3.9, 17.6, 3.4, 4.0, 0.5, 0.4, bevel=0.03)
    s.rock(rk, 3.9, 21, -1, 9, 6, 8, 71, 0.3, 5, strata=0.10)
    s.box(S("rock", "181410"), 3.9, 17.95, 0, 2.8, 0.1, 3.4, bevel=0)
    s.tube(wd, [(-4.7, 5.0, 0), (-4.7, 5.0, 3.6)], 0.09, 7)                       # a line of poles
    for y in (5.0, 16, 28):
        s.tube(wd, [(-4.7, y, 0), (-4.7, y, 5.0)], 0.09, 7)
        s.tube(wd, [(-5.6, y, 4.6), (-3.8, y, 4.6)], 0.05, 5)
    for x in (-5.5, -3.9):
        s.cable((x, 5, 4.7), (x, 16, 4.7), 0.7)
        s.cable((x, 16, 4.7), (x, 28, 4.7), 0.7)
        with s.moving("roof"):
            s.cable((x, -8, 4.7), (x, 5, 4.7), 0.7)
    s.lamp(14, 18, 24, "ffb070", 30000, 3.0, 0)
    s.lamp(8, -6, 9, "ffb880", 2400, 2.0, 3.4, 18)
    s.lamp(-9, 8, 6, "ff8a50", 700, 1.5, 2.0, 14)
    s.lamp(3.9, 16.4, 2.6, "ffa040", 160, 0.2, 0)
    s.prop("cactus", -5.4, 2.4, 0, 1.3, 0)
    s.prop("cactus", 6.4, 5.6, 0, 1.6, 1)
    s.prop("cowskull", -3.2, 3.8, 0, 1.0, 0.5)
    s.prop("barrel", 5.6, 1.6, 0, 0.9, 0)
    s.prop("crate", 6.4, 2.4, 0, 0.9, 0.3)


# ── Places only matches go ───────────────────────────────────────────────────

@place
def grove(s):
    """A clearing among mushrooms as big as trees, at night."""
    from set_table import root, shroom
    s.ground(S("soil", "5c7068"), -12, -10, 12, 13, 0, 0.10, 1.0)
    s.ground(S("grass", "5c7c68"), -40, 11, 40, 60, 0.0, 1.2, 0.5, 1.6, 3.0)
    for x in (-1, 1):
        s.ground(S("grass", "5c7c68"), min(x * 8, x * 40), -10, max(x * 8, x * 40), 12, 0.02, 0.8, 0.5, 1.2, 2.0)
    bark = S("planks", "4a3c3c")
    for i in range(30):                                                       # the wood round it: trunks, buttressed
        a = -0.25 + (math.pi + 0.5) * i / 29
        d = s.r.uniform(9.2, 11.5) if i % 2 else s.r.uniform(12, 17)
        x, y = d * math.cos(a), 1 + d * math.sin(a)
        r, l = s.r.uniform(0.35, 0.8), s.r.uniform(-1.4, 1.4)
        s.tube(bark, [(x, y, -0.3), (x + 0.1 * l, y, 1.6), (x + 0.4 * l, y + 0.2, 5), (x + l, y, 11)], [r * 1.7, r, r * 0.8, r * 0.5], 12, 14)
        for k in range(5):
            t = TAU * k / 5 + i
            root(s, bark, [(x + r * 0.7 * math.cos(t), y + r * 0.7 * math.sin(t), 0.9), (x + r * 1.9 * math.cos(t), y + r * 1.9 * math.sin(t), 0.2), (x + r * 3.2 * math.cos(t + 0.3), y + r * 3.2 * math.sin(t + 0.3), -0.1)], r * 0.36, 4)
        if i % 3 == 0:                                                        # shelves of fungus up them
            for k in range(6):
                t = -HALF_ + s.r.uniform(-0.8, 0.8)
                p = Vector((x + 0.12 * l + r * math.cos(t), y + r * math.sin(t), 0.9 + 0.5 * k))
                s.turned(Glow(["50e8e0", "c070ff"][i % 2], 1.3), *p, [(0, 0.05), (0.22, 0.03), (0.30, 0.0), (0.2, -0.03), (0, -0.05)], 14)
    for i in range(22):                                                       # more of them, going back into the dark
        a, d = s.r.uniform(0.15, math.pi - 0.15), s.r.uniform(12, 30)
        h = s.r.uniform(3, 8)
        shroom(s, d * math.cos(a), 2 + d * math.sin(a), h, h * 0.42, *(("58f0f0", "1878c0") if i % 2 else ("e080ff", "7828c8")), i)
    s.ground(paint("Water|0c5058"), -4.6, 6.0, 4.6, 10.5, 0.03, step=1)        # a pool at the back, lit from in it
    for i in range(26):
        t = math.pi * 2 * i / 26
        s.rock(S("rock", "6c7880"), 4.4 * math.cos(t), 8.2 + 2.3 * math.sin(t), -0.1, s.r.uniform(0.5, 1.0), 0.6, 0.5, i, 0.3, 3, t)
    s.lamp(0, 8.2, 1.0, "40e0e8", 260, 1.0, 2.2, 9)
    s.lamp(0, 16, 9, "7060ff", 1600, 3.0, 0)
    s.lamp(-3, -6, 5, "60a0e0", 200, 2.0, 1.4, 12)


@place
def crossroads(s):
    """Where four crews' streets meet: every corner lit in somebody's colour."""
    s.ground(S("asphalt", "a0a0a8"), -30, -14, 30, 60, 0, 0.02, 1.5, step=0.6)
    corners = ((-1, 1, "ff3048", ["BAR"], "7c5a58"), (1, 1, "ffa030", ["PIZZA"], "84705c"), (-1, -1, "b050ff", ["TATTOO"], "6c5c7c"), (1, -1, "3090ff", ["ARCADE"], "5c6880"))
    for sx, sy, col, words, tint in corners:
        x0, y0 = 5.6, (7.2 if sy > 0 else -5.9)
        x1 = 22
        y1 = 24 if sy > 0 else -14
        cx, cy = sx * (x0 + x1) / 2, (y0 + y1) / 2
        s.box(S("concrete", "8c8c94"), cx, cy, 0, x1 - x0, abs(y1 - y0), 0.15, bevel=0.06)
        if sy > 0:                                                            # the far corners stand up; the near ones are only their kerbs and awnings
            bx, by = sx * 11.0, 13.4
            s.box(S("brick", tint), bx, by, 0.15, 8.4, 9.0, 4.0, bevel=0.03)
            s.box(paint("City|" + tint), bx, by, 4.1, 8.3, 8.9, 14, bevel=0)
            s.box(S("concrete", "7c7c84"), bx, by, 4.0, 8.8, 9.4, 0.3, bevel=0.03)
            wx = sx * 6.75
            for k in range(3):
                s.box(Glow(["ffc890", "ffb070", "ffd8a0"][k], 0.8), bx - 2.6 + 2.6 * k, by - 4.52, 0.8, 2.0, 0.04, 2.1, bevel=0)
                s.box(Glow("ffc890", 0.7), wx, by - 3.0 + 2.6 * k, 0.8, 0.04, 2.0, 2.1, bevel=0)
            for k in range(14):
                s.box(S("canvas", "a02838" if k % 2 else "d0c8b8") if sx < 0 else S("canvas", "c07828" if k % 2 else "d8ccb0"), bx - 3.9 + 0.6 * k, by - 5.0, 3.1, 0.6, 1.1, 0.05, 0, 0, tilt=0.35)
            s.sign(col, bx - sx * 0.6, by - 4.75, 4.9, 4.6, 1.3, 0, words=words)
            s.neon(col, [(wx - sx * 0.12, by - 4.2, 3.6), (wx - sx * 0.12, by + 3.6, 3.6)], 0.035, holder=False)
            s.lamp(bx - sx * 1.0, by - 6.0, 4.0, col, 620, 0.8, 3.0, 11)
        else:
            bx, by = sx * 10.6, -9.8
            s.box(S("brick", tint), bx, by, 0.15, 7.6, 6.4, 2.6, bevel=0.03)
            s.box(S("roofing", "8c8c98"), bx, by, 2.75, 7.7, 6.5, 0.12, bevel=0.03)
            for w_, d_, ox, oy in ((7.9, 0.3, 0, 3.2), (0.3, 6.6, -sx * 3.8, 0)):
                s.box(S("concrete", "7c7c88"), bx + ox, by + oy, 2.8, w_, d_, 0.45, bevel=0.03)
            for k in range(3):
                s.box(Glow(col, 0.7), sx * 6.76, by + 2.0 - 2.0 * k, 0.8, 0.04, 1.5, 1.5, bevel=0)
            s.neon(col, [(sx * 6.7, -7.0, 2.6), (sx * 6.7, -13, 2.6)], 0.04, holder=False)
            s.neon(col, [(sx * 6.9, -6.5, 2.6), (sx * 13, -6.5, 2.6)], 0.04, holder=False)
            s.lamp(sx * 6.0, -6.4, 2.4, col, 260, 0.5, 2.6, 8)
        m = S("plates", "4c4c54")                                             # the lights on each corner, hung over the road
        px, py = sx * 5.95, (7.5 if sy > 0 else -5.7)
        h = 4.4 if sy > 0 else 2.0
        s.tube(m, [(px, py, 0.1), (px, py, h)], 0.07, 8)
        q = (px - sx * (1.5 if sy > 0 else 0.0), py, h)
        if sy > 0:
            s.tube(m, [(px, py, h - 0.1), q], 0.045, 6)
        with s.moving("swing", 0.9, *q):
            s.box(S("plates", "282a30"), 0, 0, -1.0, 0.34, 0.26, 0.95, 0, 0.03)
            for k, c in enumerate(("ff3030", "ffb020", "30ff70")):
                s.turned(Glow(c, 3.4 if k == (0 if sx * sy > 0 else 2) else 0.35), 0, -0.14, -0.22 - 0.29 * k, [(0, 0), (0.11, 0)], 16, RX(math.pi / 2))
    for sx in (-1, 1):
        s.front(sx * 13, 34, 12, 10, 24 + 4 * sx, "5a5a70")
        s.front(sx * 11, 48, 10, 10, 34, "50506c")
    s.skyline(70, 95, -70, 70, 10, 40, "44446a", 18, -4)
    s.prop("hydrant", -6.2, 8.6, 0.15, 0.9, 0.2)
    s.prop("hydrant", 6.3, -6.4, 0.15, 0.9, 0.2)
    s.lamp(0, 3, 7, "7078d0", 420, 2.0, 1.6, 14)


import set_turf  # noqa: E402,F401  (the turf map's city: it needs @place)
