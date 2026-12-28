# The arenas at a time of the year (godot/data/holidays.json says when): render_arena.py films "alley@winter" as it does "alley", with what's
# below put out in it once the place itself is finished, and its light and ground changed (look). Snow lies on whatever faces up (film.py's
# cover) out of doors; indoors there are only the lights, the trees and the presents. As ever nothing goes where the cards lie.
#   winter      firs with their lights on, presents, snowmen, garlands along the walls, icicles, wreaths
#   halloween   pumpkins with a candle in them, webs, bats on a string, ghosts, skulls, a cauldron
# A new time of the year: a function here with its name, its line in LOOK, and one in holidays.json. The main menu's alley has its own (ROOMS, filmed by render_rooms.py: "alley@winter").
import math

from mathutils import Matrix, Vector

import set_fine as f
from make_sets import Glow, RX, RY, RZ, T, TAU, paint
from set_dress import HALF, cloth, grid, skull
from sways import airy

INDOORS = ("casino", "clocktower", "crypt", "lab", "pit", "observatory")
NO_SNOW = INDOORS + ("caldera",)
BRIGHT = ("ff4838", "ffc040", "40d870", "4090ff", "ff70c0")
GREENS = ("1c7034", "28884a", "18602e", "34985a")
SPOOKY = ("ff8020", "b050ff", "ff8020", "70e040")
SEASONS = {}


def S(surface, tint="bcbcbc"):
    """As make_sets' own, but put out today: the snow hasn't covered it."""
    return paint("S|%s|%s|clean" % (surface, tint))


def time_of(fn):
    SEASONS[fn.__name__] = fn
    return fn


def look(name, season, was):
    """How the place is lit and what lies on it, then."""
    k = dict(was)
    g = dict(k.get("ground", {}))
    if season == "winter":
        if name not in NO_SNOW:
            k["litter"], k["buried"] = False, True                               # (the leaves and all the little things are under it)
            k["cover"] = {"on": "snow", "tint": "c2d0ea", "much": 0.92 if name != "frozen" else 0.5}
            g["drift"] = list(g.get("drift", ())) + [{"on": "snow", "tint": "c4d2ec", "from": 0.98, "to": 1.24, "torn": 1.0, "scale": 1.1},
                                                     {"on": "snow", "tint": "b4c4e2", "from": 0.35, "to": 1.6, "torn": 2.2, "scale": 0.8, "much": 0.40}]
            if name in ("graveyard", "grove"):                               # (grass and earth: white right across)
                g["drift"].insert(0, {"on": "snow", "tint": "b6c6e4", "from": -2.0, "to": -1.0, "much": 0.90})
                g["fleck"] = 0.15
            k["ground"] = g
            k["wet"] = min(k.get("wet", 0.35), 0.35)
            k["sky"] = k.get("sky", 0.22) * 1.15
            if name in ("canyon", "junkyard", "base"):                       # (a warm noon would melt it: it's evening)
                k["key"] = k.get("key", 0.9) * (0.42 if name == "canyon" else 0.7)
                k["ambient"] = "7c90c8"
                k["white"] = (0.93, 0.99, 1.12)
    elif season == "halloween":
        k["mist"] = {"grove": ("6a3cb0", 0.14, 0.7), "caldera": ("a03818", 0.10, 0.6), "koi": ("7848a8", 0.10, 0.6)}.get(name, ("6c48b0", 0.13, 0.7))
        if name not in INDOORS:
            k["sky"] = k.get("sky", 0.22) * 0.85
            k["key"] = k.get("key", 0.9) * (0.40 if name == "canyon" else 0.75)
            if name in ("canyon", "junkyard", "base", "frozen", "koi"):
                k["ambient"] = "6858a8"
    return k


def dress(s, name, season, ray, cards, keep):
    e = f.Seen(s, ray, cards, 26000, keep)
    if name == "koi":                                                        # (a pond: only pumpkins float)
        put = e.put
        e.put = lambda n, r, make, face="up", on=None, z=None, where=None, **k: put(n, r, make, face, on, z, where if face == "side" or getattr(make, "floats", False) else (
            lambda p: (abs(p.x) > 6.4 or p.y > 6.6 or p.z > 0.32) and (where is None or where(p))), **k)
    if name == "observatory":                                                # (its floor's a sky: nothing stands out in it)
        put_ = e.put
        e.put = lambda n, r, make, face="up", on=None, z=None, where=None, **k: put_(n, r, make, face, on, z, where if face == "side" else (
            lambda p: (math.hypot(p.x, p.y - 1.3) > 6.05 + r or p.z > 0.45) and (where is None or where(p))), **k)
    SEASONS[season](s, e, name)
    print("%s, %s: %d things put out" % (name, season, e.made), flush=True)


def room_look(name, season, was):
    """The same for a menu's room (render_rooms.py)."""
    k = dict(was)
    if season == "winter":
        k["cover"] = {"on": "snow", "tint": "b4c4e4", "much": 0.94}
        k["wet"], k["lamps"] = 0.45, k.get("lamps", 3.4) * 0.86
    elif season == "halloween":
        k["haze"] = (0.075, 0.034, 0.105)
        k["thick"] = k.get("thick", 0.018) * 1.35
    return k


def dress_room(s, name, season, ray):
    e = f.Seen(s, ray, None, 40000, None)
    ROOMS[(name, season)](s, e)
    print("%s, %s: %d things put out" % (name, season, e.made), flush=True)


def facing(s, q, wide=0.5):
    """The same place, turned to us."""
    return T(*q.translation) @ RZ(s.r.uniform(-wide, wide))


def swags(s, e, n, make, on=None, z=(1.3, 4.6), long=(1.6, 3.6), sag=0.28):
    """Something hung along the walls, from one place to another with nothing between them."""
    k, at = 0, e.pick("side", on, z)
    for i, a in enumerate(at[:900]):
        if k >= n:
            break
        if not e.free(a.p, 0.35):
            continue
        for b in at[i + 1:i + 260]:
            d = b.p - a.p
            if not long[0] < d.length < long[1] or a.n.dot(b.n) < 0.9 or abs(d.z) > 0.45 or abs(d.dot(a.n)) > 0.25 or not e.free(b.p, 0.35):
                continue
            p, q = a.p + a.n * 0.07, b.p + b.n * 0.07
            if any(e.tree.ray_cast(x + Vector((0, 0, h)), y - x, (y - x).length)[0] is not None for x, y in ((p, q), (q, p)) for h in (0, -sag)):
                continue
            make(s, p, q, sag * d.length / 2.6)
            for t in (0.0, 0.5, 1.0):
                e.take(p.lerp(q, t), 0.3)
            k += 1
            break
    e.made += k
    return k


# ── Winter ───────────────────────────────────────────────────────────────────

def ball(r, n=12, flat=1.0, foot=1.0):
    """A round thing's outline, to turn. foot: how far down it goes (less: it stands on something)."""
    return [(r * math.sin(math.pi * i / n), -r * flat * math.cos(math.pi * i / n) * (foot if i < n / 2 else 1.0)) for i in range(n + 1)]


def needles(s, m, a, b, long, n, spread=0.9, wide=0.10):
    """A sprig: a stalk with needles down both sides of it."""
    a, b = Vector(a), Vector(b)
    way = (b - a).normalized()
    side = way.cross(Vector((0, 0, 1)))
    side = side.normalized() if side.length > 0.05 else Vector((1, 0, 0))
    up = side.cross(way)
    mesh = s.mesh(m)
    for i in range(n):
        t = (i + 0.5) / n
        p, l = a.lerp(b, t), long * (1.0 - 0.45 * t) * s.r.uniform(0.8, 1.15)
        for k in (-1, 1):
            tip = p + (way * (1 - spread * 0.5) + side * k * spread + up * s.r.uniform(-0.35, 0.45)).normalized() * l
            w = way * l * wide
            mesh.faces.new([mesh.verts.new(v) for v in (p - w, tip, p + w)])


def bauble(s, q, at, r, tint):
    f.spun(s, S("brass", tint), q, [(0, -r), (r * 0.71, -r * 0.71), (r, 0), (r * 0.71, r * 0.71), (0, r)], at, None, 12)
    f.spun(s, S("brass", "e0c060"), q, [(r * 0.28, r * 0.92), (r * 0.28, r * 1.22), (0, r * 1.24)], at, None, 8)


@airy
def star(s, q, at, r, colour="ffe080"):
    m = s.mesh(Glow(colour, 5.0))
    p = [Vector((math.sin(TAU * i / 10) * r * (1.0 if i % 2 == 0 else 0.42), 0, math.cos(TAU * i / 10) * r * (1.0 if i % 2 == 0 else 0.42))) for i in range(10)]
    for y in (-0.25, 0.25):
        for i in range(10):
            m.faces.new([m.verts.new(q @ (Vector(at) + v)) for v in (Vector((0, y * r, 0)), p[i], p[(i + 1) % 10])])


def fir(h=2.4, snow=True, lamps=True, leaf=("2c5c3c", "34684a", "264c34")):
    """With its lights on, a star on top and something under it."""
    @airy
    def make(s, q):
        q = facing(s, q)
        tall = h * s.r.uniform(0.9, 1.12)
        f.rod(s, S("planks", "5c4030"), q, [(0, 0, 0), (0, 0, tall * 0.95)], [0.055 * h / 2.4, 0.015], 8)
        tiers = 11
        for i in range(tiers):
            t = i / (tiers - 1)
            z, reach = tall * (0.14 + 0.80 * t), tall * (0.40 * (1 - t) ** 0.85 + 0.035)
            for j in range(max(5, int(17 * (1 - t) + 4))):
                a = TAU * (j + 0.5 * (i % 2)) / max(5, int(17 * (1 - t) + 4)) + s.r.uniform(-0.12, 0.12)
                l = reach * s.r.uniform(0.85, 1.12)
                tip = Vector((math.cos(a) * l, math.sin(a) * l, z - l * 0.34))
                mid = Vector((math.cos(a) * l * 0.5, math.sin(a) * l * 0.5, z - l * 0.10))
                m = S("grass", s.r.choice(leaf))
                needles(s, m, q @ Vector((0, 0, z)), q @ mid, 0.13 * h / 2.4, 7)
                needles(s, m, q @ mid, q @ tip, 0.12 * h / 2.4, 8)
                if snow and s.r.random() < 0.55:
                    f.blob(s, S("snow", "e4eefc"), q, l * 0.34, l * 0.26, 0.05 * h / 2.4, s.r.random() * 40, 0.4, (mid.x * 1.25, mid.y * 1.25, mid.z - l * 0.03), 4, 9)
                elif s.r.random() < 0.34:
                    bauble(s, q, (tip.x * 0.92, tip.y * 0.92, tip.z - 0.06), 0.042 * h / 2.4, s.r.choice(("d02830", "e0b040", "3870d0", "d8d8e0", "c040a0")))
        turns, n = 6.5, 64
        line = []
        for i in range(n):
            t = i / (n - 1)
            r = tall * (0.40 * (1 - t) ** 0.85 + 0.035) * 0.93
            line.append((math.cos(TAU * turns * t) * r, math.sin(TAU * turns * t) * r, tall * (0.14 + 0.80 * t) - r * 0.28))
        f.rod(s, S("plaster", "182818"), q, line, 0.005, 4)
        for i, p in enumerate(line):
            f.spun(s, Glow(BRIGHT[i % 5], 5.0), q, [(0, -0.030), (0.017, -0.010), (0.012, 0.018), (0, 0.022)], p, None, 7)
        star(s, q, (0, 0, tall * 1.02), 0.13 * h / 2.4)
        if lamps:
            for z, c, w in ((0.30, "ffc070", 16), (0.62, "ff9060", 12), (1.06, "ffe090", 10)):
                p = q @ Vector((0, -tall * 0.36 * (1.1 - z) - 0.15, tall * z))
                s.lamp(p.x, p.y, p.z, c, w * h / 2.4, 0.10, 0)
        for i in range(5):
            a = -HALF + (i - 2) * 0.55
            present()(s, q @ T(math.cos(a) * tall * 0.33, math.sin(a) * tall * 0.33, 0) @ RZ(s.r.uniform(0, 3)))
    return make


def present(k=1.0):
    def make(s, q):
        w, d, h = (s.r.uniform(0.16, 0.34) * k for _ in range(3))
        wrap, tie = s.r.choice((("c02830", "f0e0a0"), ("28703c", "e03040"), ("2c58b0", "e8e8f0"), ("d8b048", "a02038"), ("8038a0", "f0d060"), ("e8e4d8", "c02830")))
        f.box(s, S("plaster", wrap), q, w, d, h, bevel=0.010)
        f.box(s, S("plaster", wrap), q, w * 1.06, d * 1.06, h * 0.24, (0, 0, h * 0.78), 0.008)
        r = S("canvas", tie)
        f.box(s, r, q, w * 1.08, 0.035 * k, h * 1.015, bevel=0)
        f.box(s, r, q, 0.035 * k, d * 1.08, h * 1.015, bevel=0)
        for i in range(6):
            a = TAU * i / 6 + 0.3
            l = 0.075 * k
            f.rod(s, r, q, [(0, 0, h * 1.02), (math.cos(a) * l, math.sin(a) * l, h * 1.02 + 0.055 * k), (math.cos(a) * l * 1.25, math.sin(a) * l * 1.25, h * 1.02 + 0.02 * k), (0, 0, h * 1.025)], 0.010 * k, 5)
    return make


def snowman(s, q):
    q = facing(s, q, 0.7) @ Matrix.Scale(s.r.uniform(0.55, 0.75), 4)
    m, coal = S("snow", "e4eefa"), S("rock", "1c1c22")
    for z, r, sd in ((0.34, 0.42, 1), (0.92, 0.31, 2), (1.36, 0.22, 3)):
        f.spun(s, m, q, ball(r, 16, 0.95, 0.94), (0, 0, z), RZ(sd), 36)
    f.rod(s, S("plaster", "e87828"), q, [(0, -0.19, 1.36), (0.01, -0.46, 1.33)], [0.040, 0.004], 8)
    for sx in (-1, 1):
        f.spun(s, coal, q, [(0, -0.026), (0.026, 0), (0, 0.026)], (sx * 0.075, -0.200, 1.43), None, 8)
        f.rod(s, S("planks", "4c3428"), q, [(sx * 0.27, 0, 1.0), (sx * 0.52, -0.08, 1.20), (sx * 0.72, -0.10, 1.42)], [0.020, 0.015, 0.008], 5)
        f.rod(s, S("planks", "4c3428"), q, [(sx * 0.60, -0.09, 1.30), (sx * 0.74, -0.12, 1.26)], [0.010, 0.005], 4)
    for i in range(5):
        a = (i - 2) * 0.30
        f.spun(s, coal, q, [(0, -0.015), (0.015, 0), (0, 0.015)], (math.sin(a) * 0.13, -0.200 + abs(a) * 0.02, 1.27 + abs(a) * 0.05), None, 7)
    for z in (0.78, 0.92, 1.06):
        f.spun(s, coal, q, [(0, -0.024), (0.024, 0), (0, 0.024)], (0, -0.305 + abs(z - 0.92) * 0.15, z), None, 8)
    c = S("canvas", s.r.choice(("b02430", "2c6c48", "2c509c")))
    for r, z in ((0.205, 1.155), (0.198, 1.205)):                            # (his scarf, twice round, its end hanging)
        f.hoop(s, c, q, r, 0.040, (0, 0, z), RX(HALF), 30)
    f.rod(s, c, q, [(0.10, -0.20, 1.17), (0.13, -0.275, 1.08), (0.145, -0.325, 0.95), (0.150, -0.330, 0.80)], [0.042, 0.046, 0.046, 0.050], 8)
    for i in range(5):
        f.rod(s, c, q, [(0.115 + 0.017 * i, -0.335, 0.805), (0.112 + 0.019 * i, -0.342, 0.745)], [0.007, 0.004], 4)
    k = S("canvas", "1c1a20")
    f.spun(s, k, q @ T(0, 0.02, 1.53) @ RX(0.08), [(0.27, 0), (0.27, 0.02), (0.165, 0.03), (0.175, 0.28), (0, 0.285)], steps=22)
    f.spun(s, S("canvas", "b02430"), q @ T(0, 0.02, 1.53) @ RX(0.08), [(0.170, 0.035), (0.174, 0.085), (0.170, 0.088)], steps=22)


def cane(k=1.0):
    """A stick of rock, stood in the ground."""
    def make(s, q):
        q = facing(s, q, 0.9) @ Matrix.Scale(k * s.r.uniform(0.85, 1.1), 4)
        pts = [Vector((0, 0, z * 0.1)) for z in range(8)] + [Vector((0.13 - 0.13 * math.cos(a), 0, 0.72 + 0.13 * math.sin(a))) for a in [math.pi * i / 9 for i in range(10)]] + [Vector((0.26, 0, 0.66))]
        n = 0
        for a, b in zip(pts, pts[1:]):
            for i in range(2):
                f.rod(s, S("plaster", "d02430" if n % 2 else "f0ece4"), q, [a.lerp(b, i / 2), a.lerp(b, (i + 1) / 2)], 0.034, 10)
                n += 1
    return make


@airy
def garland(s, a, b, sag):
    at = lambda t: a.lerp(b, t) - Vector((0, 0, sag * 4 * t * (1 - t)))      # noqa: E731
    n = max(10, int((b - a).length / 0.10))
    s.tube(S("canvas", GREENS[0]), [at(i / n) for i in range(n + 1)], 0.036, 8)
    for i in range(n):
        p, q = at(i / n), at((i + 1) / n)
        for _ in range(6):
            o = Vector((s.r.uniform(-1, 1), s.r.uniform(-1, 1), s.r.uniform(-1, 1))) * 0.040
            needles(s, S("canvas", s.r.choice(GREENS)), p + o, q + o * 1.3, 0.115, 4, 1.15, 0.17)
        if i % 2 == 1:
            f.spun(s, Glow(BRIGHT[(i // 2) % 5], 5.0), T(*(p + Vector((0, 0, -0.05)))), [(0, -0.032), (0.019, -0.012), (0.012, 0.016), (0, 0.02)], steps=7)
        if i % 5 == 2:
            bauble(s, T(*(p + Vector((0, 0, -0.12)))), (0, 0, 0), 0.040, s.r.choice(("d02830", "e0b040", "d8d8e0")))
    for t in (0.0, 1.0):
        bow(s, T(*at(t)), 1.0)
    m = at(0.5)
    s.lamp(m.x, m.y - 0.25, m.z, "ffb060", 9, 0.15, 0)


def bow(s, q, k=1.0, tint="c02430"):
    m = S("canvas", tint)
    for sx in (-1, 1):
        f.rod(s, m, q, [(0, -0.04, 0), (sx * 0.10 * k, -0.07, 0.07 * k), (sx * 0.15 * k, -0.05, 0.0), (sx * 0.10 * k, -0.07, -0.04 * k), (0, -0.04, 0)], 0.020 * k, 6)
        f.rod(s, m, q, [(0, -0.05, 0), (sx * 0.05 * k, -0.06, -0.12 * k), (sx * 0.09 * k, -0.05, -0.22 * k)], [0.018 * k, 0.020 * k, 0.012 * k], 5)
    f.blob(s, m, q @ T(0, -0.07, -0.02), 0.05 * k, 0.05 * k, 0.05 * k, n=5, k=8)


def wreath(s, q):
    r = s.r.uniform(0.20, 0.30)
    f.hoop(s, S("canvas", GREENS[0]), q, r, 0.050, (0, -0.055, 0), None, 30)
    for i in range(34):
        a, b = TAU * i / 34, TAU * (i + 1.6) / 34
        for w in (-0.055, -0.02, 0.02, 0.055):
            needles(s, S("canvas", s.r.choice(GREENS)), q @ Vector((math.cos(a) * (r + w), -0.06, math.sin(a) * (r + w))),
                    q @ Vector((math.cos(b) * (r + w), -0.115 + abs(w) * 0.6, math.sin(b) * (r + w))), 0.095, 5, 1.1, 0.17)
    for i in range(9):
        a = TAU * i / 9
        f.spun(s, Glow(BRIGHT[i % 5] if i % 2 else "ffd070", 4.5), q, [(0, -0.018), (0.017, 0), (0, 0.018)], (math.cos(a) * r, -0.13, math.sin(a) * r), None, 7)
    bow(s, q @ T(0, -0.08, -r), 1.25)


def snow_heap(s, q):
    k = s.r.uniform(0.28, 0.55)
    for i in range(3):
        a = s.r.uniform(0, TAU)
        f.blob(s, S("snow", "ccd8ee"), T(*q.translation), k * (1.0 - 0.25 * i), k * (0.85 - 0.2 * i), k * (0.42 - 0.08 * i), s.r.random() * 50, 0.18, (math.cos(a) * k * 0.6 * i, math.sin(a) * k * 0.6 * i, -0.05), 9, 22)


def snowballs(s, q):
    for x, y, z in ((-0.08, 0, 0.07), (0.08, 0.01, 0.07), (0.0, 0.13, 0.07), (0.0, 0.05, 0.19), (0.24, -0.06, 0.07)):
        f.spun(s, S("snow", "e4eefa"), q, ball(0.076, 9), (x, y, z), RX(x * 9), 18)


def sledge(s, q):
    q = q @ RZ(0.0)
    w, m = S("planks", "a06c40"), S("plates", "a83038")
    for sx in (-0.2, 0.2):
        f.rod(s, m, q, [(sx, 0.5, 0.03), (sx, -0.40, 0.03), (sx, -0.56, 0.09), (sx, -0.60, 0.21), (sx, -0.50, 0.25)], 0.014, 7)
        for y in (-0.28, 0.32):
            f.rod(s, m, q, [(sx, y, 0.03), (sx * 0.9, y, 0.20)], 0.012, 6)
    for x in (-0.18, -0.06, 0.06, 0.18):
        f.box(s, w, q, 0.105, 1.0, 0.024, (x, 0.02, 0.20), 0.005)
    f.rod(s, S("canvas", "c8b890"), q, [(-0.2, -0.55, 0.24), (-0.1, -0.85, 0.05), (0.15, -0.95, 0.03), (0.2, -0.55, 0.24)], 0.009, 5)
    for x, y in ((-0.05, 0.2), (0.06, -0.12)):
        present(1.05)(s, q @ T(x, y, 0.225) @ RZ(s.r.uniform(-0.4, 0.4)))


def stocking(s, q):
    m = S("canvas", s.r.choice(("b82430", "28683c", "a02848")))
    f.rod(s, m, q, [(0, -0.05, 0.0), (0, -0.055, -0.16), (0.01, -0.06, -0.26), (0.08, -0.07, -0.33), (0.15, -0.075, -0.33)], [0.055, 0.056, 0.060, 0.056, 0.036], 10)
    f.spun(s, S("snow", "f0f0f4"), q, [(0.058, -0.03), (0.075, -0.02), (0.075, 0.035), (0.055, 0.045)], (0, -0.05, 0.0), None, 14)
    present(0.42)(s, q @ T(0.0, -0.05, 0.04))


def nutcracker(s, q):
    """One of the guard."""
    q = facing(s, q, 0.4) @ Matrix.Scale(1.15, 4)
    red, white, black, gold, face = S("plaster", "b82430"), S("plaster", "e8e4dc"), S("plaster", "18181c"), S("brass", "e0b850"), S("plaster", "e0a888")
    f.spun(s, S("planks", "3c5c40"), q, [(0.20, 0), (0.20, 0.07), (0, 0.07)], steps=20)
    for sx in (-1, 1):
        f.spun(s, black, q, [(0.055, 0.07), (0.055, 0.30), (0.05, 0.31)], (sx * 0.065, 0, 0), None, 12)
        f.spun(s, white, q, [(0.052, 0.30), (0.056, 0.52)], (sx * 0.065, 0, 0), None, 12)
        f.rod(s, red, q, [(sx * 0.17, 0, 0.86), (sx * 0.19, -0.02, 0.66), (sx * 0.18, -0.06, 0.52)], 0.040, 8)
        f.spun(s, gold, q, [(0.06, 0.0), (0.06, 0.03), (0, 0.045)], (sx * 0.165, 0, 0.88), None, 10)
        f.spun(s, black, q, [(0, -0.012), (0.014, 0), (0, 0.012)], (sx * 0.042, -0.105, 1.045), None, 7)
    f.spun(s, red, q, [(0.125, 0.50), (0.14, 0.60), (0.145, 0.86), (0.07, 0.92)], steps=20)
    f.spun(s, black, q, [(0.143, 0.595), (0.150, 0.60), (0.150, 0.64), (0.143, 0.645)], steps=20)
    for z in (0.70, 0.76, 0.82):
        f.spun(s, gold, q, [(0, -0.013), (0.013, 0), (0, 0.013)], (0, -0.146, z), None, 7)
    f.spun(s, face, q, [(0.07, 0.90), (0.108, 0.94), (0.110, 1.08), (0.10, 1.10)], steps=20)
    f.box(s, white, q, 0.085, 0.03, 0.045, (0, -0.105, 0.955), 0.004)
    f.spun(s, S("snow", "f0f0f4"), q, [(0.0, 0.0), (0.06, 0.05), (0.075, 0.12), (0, 0.13)], (0, -0.08, 0.86), RX(math.pi), 12)
    f.spun(s, black, q, [(0.112, 1.09), (0.125, 1.10), (0.128, 1.30), (0, 1.31)], steps=20)
    f.spun(s, gold, q, [(0.129, 1.12), (0.134, 1.125), (0.134, 1.15), (0.129, 1.155)], steps=20)


def gingerbread(s, q):
    """A house of it, a lamp on inside."""
    q = facing(s, q, 0.6) @ Matrix.Scale(1.25, 4)
    b, i = S("planks", "a8683c"), S("snow", "f4f0f0")
    f.box(s, b, q, 0.46, 0.36, 0.28)
    mesh = s.mesh(b)
    for y in (-0.18, 0.18):
        mesh.faces.new([mesh.verts.new(q @ Vector(p)) for p in ((-0.23, y, 0.28), (0.23, y, 0.28), (0, y, 0.50))])
    for sx in (-1, 1):
        g = q @ T(sx * 0.135, 0, 0.395) @ RY(sx * 0.76)
        f.box(s, b, g, 0.35, 0.44, 0.025, (0, 0, -0.012))
        f.box(s, i, g, 0.30, 0.42, 0.020, (sx * -0.02, 0, 0.014), 0.008)
        for k in range(4):
            f.spun(s, S("plaster", ("d02838", "40a058", "e8b030", "4878d0")[k]), g, [(0.024, 0), (0.020, 0.022), (0, 0.026)], (sx * 0.05 * (k % 2), -0.15 + 0.10 * k, 0.032), None, 9)
        f.box(s, Glow("ffc060", 3.5), q, 0.085, 0.01, 0.09, (sx * 0.135, -0.180, 0.12), 0)
        f.rod(s, i, q, [(sx * 0.25, -0.19, 0.27), (0, -0.19, 0.51)], 0.014, 6)
    f.box(s, S("plaster", "7c3820"), q, 0.095, 0.02, 0.17, (0, -0.178, 0), 0.004)
    f.box(s, b, q, 0.07, 0.07, 0.17, (0.12, 0.05, 0.40), 0.004)
    f.blob(s, i, q @ T(0.12, 0.05, 0.57), 0.10, 0.10, 0.04, n=4, k=9)
    for k in range(7):
        f.rod(s, i, q, [(-0.23 + 0.076 * k, -0.186, 0.28), (-0.23 + 0.076 * k, -0.186, 0.28 - s.r.uniform(0.03, 0.08))], [0.010, 0.003], 5)
    p = q @ Vector((0, -0.45, 0.25))
    s.lamp(p.x, p.y, p.z, "ffb050", 7, 0.10, 0)


@time_of
def winter(s, e, name):
    out = name not in NO_SNOW
    back = lambda p: p.y > 2.4 and abs(p.x) > 3.4                            # noqa: E731 (nothing tall between us and the cards)
    any_ = lambda p: p.y > -4.6                                              # noqa: E731
    tree = {"mirror": ("a8c8f0", "c0a8f0", "90b0e8"), "lab": ("3c9c6c", "2c7c58", "48b080"), "caldera": ("3c2820", "4c3428", "2c1c18")}.get(name, ("2c5c3c", "34684a", "264c34"))
    n = e.put(2, 0.80, fir(2.5, out, True, tree), z=(-0.6, 0.6), where=back, off=1.12)
    n += e.put(3 - n, 0.52, fir(1.7, out, True, tree), z=(-0.6, 0.9), where=lambda p: p.y > 0.5, off=1.12)
    if not n:
        e.put(3, 0.34, fir(1.1, out, True, tree), "ledge", z=(0.2, 1.8), where=any_, off=1.1)
    if name == "base":
        e.put(4, 0.24, nutcracker, where=any_, off=1.10)
    elif name in ("casino", "clocktower", "observatory", "pit"):
        e.put(3, 0.24, nutcracker, where=any_, off=1.10)
    e.put(2, 0.40, gingerbread, z=(-0.6, 0.9), where=any_, off=1.12)
    e.put(3 if out else 1, 0.36, snowman if name != "caldera" else present(), z=(-0.6, 0.6), where=any_, off=1.10)
    e.put(1, 0.58, sledge, where=any_, off=1.12)
    e.put(6, 0.17, cane(1.0), z=(-0.6, 0.5), where=any_, off=1.08)
    e.put(15, 0.22, present(), z=(-0.6, 1.0), off=1.07)
    e.put(6, 0.20, present(0.9), "ledge", z=(0.25, 1.6))
    walls = ("brick", "blocks", "concrete", "plaster", "plates", "corrugated", "planks", "marble", "rock", "cobble", "brass", "tiles")
    k = swags(s, e, 8, garland, walls)
    swags(s, e, 10, lambda s_, a, b, sag: f.fairy_lights(s_, a, b, sag, max(8, int((b - a).length / 0.16)), BRIGHT, 3), walls, (0.6, 5.0), (1.2, 4.2), 0.22)
    e.put(8, 0.36, wreath, "side", walls, (0.7, 4.2))
    e.put(7, 0.24, stocking, "side", walls, (0.8, 2.6))
    if name not in INDOORS:
        f.fairy_lights(s, (-7.6, 5.6, 3.7), (0.2, 7.6, 3.9), 0.5, 34, BRIGHT, 6)
        f.fairy_lights(s, (0.2, 7.6, 3.9), (7.8, 5.6, 3.7), 0.5, 34, BRIGHT, 6)
    if out:
        e.put(40, 0.20, f.icicles(1.25), "side", None, (0.35, 5))
        e.put(16, 0.34, snow_heap, z=(-0.6, 0.6), off=1.14)
        e.put(22, 0.24, snow_heap, nook=0.12, off=1.12)
        e.put(4, 0.24, snowballs, where=any_, off=1.08)
        e.put(7, 0.34, lambda s_, q: f.footprints(s_, q, 9), off=1.04)
    print("  garlands %d, firs %d" % (k, n), flush=True)


# ── Halloween ────────────────────────────────────────────────────────────────

def pumpkin(k=1.0, face=True, lamp=True):
    """Ribbed like a real one; most with a face cut in it and a candle behind that."""
    def make(s, q):
        q = facing(s, q, 0.45) @ Matrix.Scale(k * s.r.uniform(0.8, 1.2), 4)
        tint = s.r.choice(("d86818", "e07820", "c85c18", "d88828"))
        ribs, w, h, lean = s.r.choice((9, 10, 11)), 0.24, s.r.uniform(0.17, 0.21), s.r.uniform(-0.08, 0.08)

        def skin(a, b, out=1.0):
            """a: round it, b: -1 (its foot) to 1."""
            r = max(0.0, math.cos(b * HALF)) ** 0.62
            groove = 1 - 0.13 * (1 - abs(math.sin(a * ribs / 2)) ** 0.55) * min(1, r * 1.4)
            dip = 1 - 0.20 * math.exp(-((1 - abs(b)) * 5.0) ** 2)
            return q @ Vector((math.sin(a) * w * r * groove * out, -math.cos(a) * w * r * groove * out, h + math.sin(b * HALF) * h * dip * out + lean * math.sin(a) * w))
        rows = [[skin(TAU * i / 88, -1 + 2 * j / 18) for i in range(89)] for j in range(19)]
        grid(s, S("plaster", tint), rows)
        f.rod(s, S("planks", "6c7440"), q, [(0, 0, h * 1.75), (0.01, 0, h * 2.05), (0.05, -0.02, h * 2.35)], [0.034, 0.024, 0.030], 7)
        if face:
            kind, hot, burnt = s.r.randrange(3), Glow("ffa828", 7.0), S("plaster", "7c3008")

            def cut(top, low, big=1.0):
                """Between two lines (a, b): lit, and the thickness of its skin round it."""
                n = len(top)
                ma = sum(p[0] for p in top + low) / (2 * n)
                mb = sum(p[1] for p in top + low) / (2 * n)
                for m, g, out in ((burnt, 1.16, 1.006), (hot, 0.94, 1.014)):
                    at = lambda p: skin(ma + (p[0] - ma) * g, mb + (p[1] - mb) * g, out)        # noqa: E731,B023
                    grid(s, m, [[at(p) for p in top], [at((p[0], (p[1] + r[1]) / 2)) for p, r in zip(top, low)], [at(p) for p in low]], False)
            for sx in (-1, 1):
                o = 0.42 * sx
                if kind == 0:                                               # (triangles)
                    cut([(o - 0.02 * sx, 0.46), (o, 0.47), (o + 0.02 * sx, 0.46)], [(o - 0.22, 0.14), (o, 0.12), (o + 0.22, 0.14)])
                elif kind == 1:                                             # (cross)
                    cut([(o - 0.20 * sx, 0.20), (o, 0.34), (o + 0.22 * sx, 0.50)], [(o - 0.18 * sx, 0.12), (o, 0.10), (o + 0.22 * sx, 0.18)])
                else:                                                       # (round, glad)
                    r = [(o + 0.17 * math.cos(math.pi * (1 - i / 6)), 0.27 + 0.17 * math.sin(math.pi * i / 6)) for i in range(7)]
                    cut(r, [(a, 0.54 - b - 0.10 * (i == 3)) for i, (a, b) in enumerate(r)])
            cut([(-0.02, 0.08), (0, 0.09), (0.02, 0.08)], [(-0.09, -0.06), (0, -0.04), (0.09, -0.06)])
            up = [-0.72 + 1.44 * i / 12 for i in range(13)]
            curve = lambda a: -0.20 - 0.22 * math.cos(a * 1.9) * (1 if kind != 1 else 0.45)                                # noqa: E731
            cut([(a, curve(a) + (0.11 if i % 4 != 2 else -0.02)) for i, a in enumerate(up)], [(a * 0.94, curve(a) - (0.13 if i % 4 != 0 else 0.0) * math.cos(a * 1.7)) for i, a in enumerate(up)])
            if lamp:
                p = q @ Vector((0, -0.42, 0.20))
                s.lamp(p.x, p.y, p.z, "ff8a20", 5.0 * k, 0.07, 0)
        for _ in range(2):                                                   # (what's left of its vine)
            a = s.r.uniform(0, TAU)
            f.rod(s, S("grass", "4c6830"), q, [(0, 0, h * 1.95), (math.cos(a) * 0.15, math.sin(a) * 0.15, h * 2.05), (math.cos(a) * 0.29, math.sin(a) * 0.29, h * 0.9), (math.cos(a + 0.5) * 0.40, math.sin(a + 0.5) * 0.40, 0.015)], 0.007, 5)
    make.floats = True
    return make


def patch(s, q):
    """A few together, the biggest at the back."""
    q = facing(s, q, 0.3)
    pumpkin(1.35)(s, q @ T(0, 0.14, 0))
    pumpkin(0.85)(s, q @ T(-0.40, -0.10, 0))
    pumpkin(0.72, s.r.random() < 0.5, False)(s, q @ T(0.38, -0.14, 0))
    pumpkin(0.45, False)(s, q @ T(0.08, -0.36, 0))
    f.leaf_drift(("a85820", "7c4020", "c08030"), 26, 2.6)(s, q)


patch.floats = True


@airy
def big_web(s, q):
    m = S("snow", "c8ccd8")
    k, n = s.r.uniform(0.55, 1.05), 11
    way = [(k * s.r.uniform(0.75, 1.1) * math.cos(TAU * i / n), k * s.r.uniform(0.75, 1.1) * math.sin(TAU * i / n)) for i in range(n)]
    for x, z in way:
        f.rod(s, m, q, [(0, -0.05, 0), (x, -0.02, z)], 0.0040, 4)
    for r in range(1, 8):
        r /= 8
        line = []
        for i in range(n):
            (x, z), (u, w) = way[i], way[(i + 1) % n]
            line += [(x * r, -0.05 + 0.02 * r, z * r), ((x + u) / 2 * r * 0.86, -0.05 + 0.02 * r, (z + w) / 2 * r * 0.86)]
        f.rod(s, m, q, line + line[:1], 0.0030, 3)
    spider(s, q @ T(s.r.uniform(-0.2, 0.2) * k, -0.06, s.r.uniform(-0.2, 0.2) * k) @ RX(HALF), s.r.uniform(0.6, 1.0))


def spider(s, q, k=1.0):
    q = q @ Matrix.Scale(k, 4)
    m = S("canvas", "16121c")
    f.blob(s, m, q, 0.13, 0.17, 0.10, 0, 0.0, (0, 0.10, 0.02), 6, 12)
    f.blob(s, m, q, 0.08, 0.09, 0.06, 0, 0.0, (0, -0.02, 0.025), 5, 10)
    for sx in (-1, 1):
        f.spun(s, Glow("ff3020", 3.0), q, [(0, -0.008), (0.008, 0), (0, 0.008)], (sx * 0.016, -0.062, 0.055), None, 6)
        for i in range(4):
            a = 0.9 - 0.62 * i
            f.rod(s, m, q, [(sx * 0.03, -0.01, 0.04), (sx * 0.14, -0.13 * a, 0.12), (sx * 0.23, -0.24 * a, 0.0)], [0.008, 0.007, 0.004], 5)


def spider_down(s, q):
    spider(s, q, s.r.uniform(0.8, 1.5))


@airy
def bats(s, a, b, sag):
    """Cut out of black paper, on a string."""
    at = lambda t: a.lerp(b, t) - Vector((0, 0, sag * 4 * t * (1 - t)))      # noqa: E731
    s.tube(S("plaster", "202024"), [at(i / 14) for i in range(15)], 0.006, 4)
    way = (b - a).normalized()
    n = max(4, int((b - a).length / 0.36))
    shape = [(0, 0.05), (0.03, 0.085), (0.045, 0.05), (0.10, 0.09), (0.19, 0.07), (0.155, 0.02), (0.15, -0.03), (0.10, -0.005), (0.07, -0.05), (0.03, -0.02), (0, -0.075)]
    for i in range(n):
        p = at((i + 0.5) / n) - Vector((0, 0, 0.10))
        k, tilt = s.r.uniform(0.9, 1.3), s.r.uniform(-0.3, 0.3)
        mesh = s.mesh(S("canvas", "15101c"))
        up = Vector((0, 0, 1))
        for sx in (-1, 1):
            pts = [p + way * (x * sx * k) + up * (z * k + x * sx * tilt) + way.cross(up) * (0.22 * x * k) for x, z in shape]
            for j in range(1, len(pts) - 1):
                mesh.faces.new([mesh.verts.new(v) for v in (pts[0] - up * 0.02 * k, pts[j], pts[j + 1])])


def ghost(s, q):
    """A sheet with somebody's idea of a face."""
    q = facing(s, q, 0.6)
    k = s.r.uniform(0.75, 1.05)
    rows = []
    for j in range(17):
        t = j / 16
        row = []
        for i in range(41):
            a = TAU * i / 40
            r = (0.19 * math.sqrt(max(0.0, 1 - (1 - min(1.0, t * 3.4)) ** 2)) + 0.17 * t * t) * (1 + 0.16 * t * math.sin(a * 6 + t * 2))
            row.append(q @ Vector((math.sin(a) * r * k, -math.cos(a) * r * 0.85 * k, (1.15 - 0.95 * t + 0.03 * t * math.sin(a * 6 + 1)) * k)))
        rows.append(row)
    grid(s, S("canvas", "dcdce8"), rows)
    for sx in (-1, 1):
        f.spun(s, S("canvas", "08060c"), q, [(0, -0.012), (0.030 * k, -0.004), (0.030 * k, 0.004), (0, 0.012)], (sx * 0.070 * k, -0.150 * k, 1.00 * k), Matrix.Diagonal((1, 1, 1.5, 1)) @ RX(HALF), 14)
    f.spun(s, S("canvas", "08060c"), q, [(0, -0.012), (0.034 * k, -0.004), (0.034 * k, 0.004), (0, 0.012)], (0, -0.172 * k, 0.88 * k), Matrix.Diagonal((1, 1, 1.4, 1)) @ RX(HALF), 14)
    p = q @ Vector((0, -0.3, 0.45))
    s.lamp(p.x, p.y, p.z, "a0b0ff", 6, 0.12, 0)


def cauldron(s, q):
    q = facing(s, q, 0.5) @ Matrix.Scale(1.2, 4)
    m = S("plates", "2c2c34")
    f.spun(s, m, q, [(0, 0.13), (0.20, 0.16), (0.31, 0.28), (0.33, 0.42), (0.27, 0.55), (0.255, 0.58), (0.30, 0.61), (0.30, 0.64), (0.25, 0.64), (0.235, 0.58)], steps=30)
    for i in range(3):
        a = TAU * i / 3 + 0.4
        f.rod(s, m, q, [(math.cos(a) * 0.20, math.sin(a) * 0.20, 0.20), (math.cos(a) * 0.29, math.sin(a) * 0.29, 0)], [0.035, 0.022], 7)
    f.spun(s, Glow("70f040", 3.0), q, [(0.245, 0.575), (0.12, 0.585), (0, 0.58)], steps=26)
    for _ in range(12):
        a, d, r = s.r.uniform(0, TAU), s.r.uniform(0, 0.19), s.r.uniform(0.015, 0.045)
        f.spun(s, Glow("a0ff60", 3.5), q, [(r, 0), (r * 0.75, r * 0.66), (0, r)], (math.cos(a) * d, math.sin(a) * d, 0.58), None, 9)
    for i in range(6):
        a = TAU * i / 6
        f.rod(s, S("planks", "5c4030"), q, [(math.cos(a) * 0.40, math.sin(a) * 0.40, 0.03), (math.cos(a) * 0.05, math.sin(a) * 0.05, 0.10)], 0.030, 7)
    f.spun(s, Glow("ff6010", 4.0), q, [(0.14, 0.02), (0.06, 0.09), (0, 0.10)], steps=12)
    f.rod(s, S("planks", "8c6440"), q, [(0.05, 0.02, 0.52), (0.30, 0.10, 0.98)], 0.016, 7)
    for z, c, w in ((0.95, "80ff50", 26), (0.12, "ff7020", 10)):
        p = q @ Vector((0, -0.12 if z > 0.5 else -0.5, z))
        s.lamp(p.x, p.y, p.z, c, w, 0.12, 0)


def broom(s, q):
    f.rod(s, S("planks", "7c5838"), q, [(0, -0.10, 0.35), (0.03, -0.05, 1.45)], 0.017, 7)
    for i in range(34):
        a, r = s.r.uniform(0, TAU), s.r.uniform(0.02, 0.11)
        f.rod(s, S("grass", s.r.choice(("a88848", "8c6c38", "b89850"))), q, [(0, -0.10, 0.44), (math.cos(a) * r * 0.6, -0.11 + math.sin(a) * r * 0.5, 0.24), (math.cos(a) * r, -0.13 + math.sin(a) * r * 0.6, 0.0)], 0.006, 3)
    f.hoop(s, S("canvas", "a03020"), q, 0.034, 0.010, (0, -0.10, 0.40), RX(HALF), 14)


def cat(s, q):
    q = facing(s, q, 1.0) @ Matrix.Scale(1.15, 4)
    m = S("canvas", "121016")
    f.spun(s, m, q, [(0, 0), (0.10, 0.01), (0.115, 0.08), (0.085, 0.20), (0.055, 0.30), (0, 0.33)], (0, 0.03, 0), Matrix.Diagonal((0.9, 1.15, 1, 1)), 18)
    f.spun(s, m, q, [(0, -0.068), (0.055, -0.045), (0.074, 0), (0.055, 0.048), (0, 0.064)], (0, -0.035, 0.355), None, 16)
    for sx in (-1, 1):
        f.spun(s, m, q, [(0.026, 0), (0.014, 0.036), (0, 0.062)], (sx * 0.042, -0.028, 0.400), RY(sx * 0.25), 6)
        f.spun(s, Glow("c8ff40", 4.0), q, [(0, -0.008), (0.014, 0), (0, 0.008)], (sx * 0.028, -0.100, 0.365), RX(HALF), 9)
        f.rod(s, m, q, [(sx * 0.045, -0.07, 0.19), (sx * 0.045, -0.095, 0.02), (sx * 0.045, -0.125, 0.012)], [0.030, 0.021, 0.020], 7)
    f.rod(s, m, q, [(0.05, 0.12, 0.03), (0.19, 0.14, 0.03), (0.27, 0.05, 0.05), (0.25, -0.04, 0.11)], [0.022, 0.021, 0.019, 0.012], 7)


def hand(s, q):
    """Somebody's coming up."""
    q = facing(s, q, 0.7) @ Matrix.Scale(1.3, 4)
    m = S("plaster", "c8bc98")
    for x in (-0.02, 0.02):
        f.rod(s, m, q, [(x, 0, -0.06), (x * 1.1, 0, 0.20)], [0.013, 0.015], 7)
    for i in range(5):
        a = (i - 2) * 0.30
        base, l = Vector((math.sin(a) * 0.045, 0, 0.22 + 0.01 * (2 - abs(i - 2)))), 0.10 if i not in (0, 4) else 0.075
        p = base + Vector((math.sin(a) * l, -0.01, math.cos(a) * l))
        t = p + Vector((math.sin(a) * l * 0.5, -0.055, math.cos(a) * l * 0.55))
        for u, v in ((base, p), (p, t)):
            f.rod(s, m, q, [u, u.lerp(v, 0.5), v], [0.012, 0.008, 0.012], 7)
    for i in range(12):
        a = s.r.uniform(0, TAU)
        f.blob(s, S("soil", "4c3c2c"), q, 0.07, 0.06, 0.05, i, 0.4, (math.cos(a) * 0.10, math.sin(a) * 0.10, -0.01), 4, 8)


def bones_heap(s, q):
    q = facing(s, q, 0.5)
    for x, y, z, k in ((-0.12, 0, 0, 1.05), (0.13, 0.03, 0, 1.0), (0.0, 0.16, 0, 1.0), (0.01, 0.06, 0.16, 1.05)):
        p = q @ Vector((x, y, z))
        skull(s, p.x, p.y, p.z, s.r.uniform(-0.5, 0.5), k)
    if s.r.random() < 0.7:
        f.candle_stub("ffb050")(s, q @ T(0.02, 0.06, 0.36))
        p = q @ Vector((0.02, -0.12, 0.60))
        s.lamp(p.x, p.y, p.z, "ffa040", 5, 0.06, 0)


def candles(s, q):
    f.candle_stub("ffb050")(s, q)
    p = q.translation
    s.lamp(p.x, p.y - 0.10, p.z + 0.30, "ff9a38", 3.5, 0.06, 0)


def sweets(s, q):
    """A bucket of them, tipped over."""
    pumpkin(0.75, True, False)(s, q)
    for _ in range(24):
        x, y = s.r.gauss(0.0, 0.17), s.r.gauss(-0.32, 0.12)
        c = s.r.choice(("e03040", "f0c030", "40b060", "a050d0", "f08030", "f0f0f0"))
        g = T(*q.translation) @ T(x, y, 0.02) @ RZ(s.r.uniform(0, 6))
        f.blob(s, S("plaster", c), g, 0.045, 0.032, 0.026, n=4, k=8)
        for sx in (-1, 1):
            f.spun(s, S("plaster", c), g, [(0.002, 0), (0.017, 0.022)], (sx * 0.020, 0, 0.012), RY(sx * HALF), 6)


@time_of
def halloween(s, e, name):
    any_ = lambda p: p.y > -4.6                                              # noqa: E731
    back = lambda p: p.y > 1.6                                               # noqa: E731
    e.never = ("canvas",)                                                    # (no candle or pumpkin up on an awning)
    e.put(4, 0.66, patch, z=(-0.6, 0.6), off=1.12)
    e.put(1, 0.52, cauldron, where=back, off=1.14)
    e.put(3, 0.34, ghost, z=(-0.6, 0.8), where=back, off=1.12)
    e.put(12, 0.30, pumpkin(1.0), z=(-0.6, 0.9), off=1.08)
    e.put(9, 0.24, pumpkin(0.7), "ledge", z=(0.2, 2.6))
    e.put(10, 0.17, pumpkin(0.5, False), z=(-0.6, 0.9), off=1.06)
    e.put(2, 0.34, sweets, where=any_, off=1.10)
    e.put(5, 0.28, bones_heap, z=(-0.6, 0.9), off=1.08)
    e.put(3, 0.26, cat, z=(-0.6, 1.4), off=1.10)
    e.put(16, 0.16, candles, z=(-0.6, 0.9), off=1.06)
    e.put(9, 0.14, candles, "ledge", z=(0.25, 1.8))
    if name not in ("casino", "clocktower", "lab", "observatory", "koi", "mirror", "pit", "docks", "rooftop"):
        e.put(5, 0.20, hand, off=1.08)
    e.never = ()
    e.put(9, 0.17, f.crow, "ledge", None, (0.3, 4))
    e.put(8, 0.22, spider_down, "any", None, (-0.5, 3), off=1.08)
    walls = ("brick", "blocks", "concrete", "plaster", "plates", "corrugated", "planks", "marble", "rock", "cobble", "brass", "tiles")
    e.put(15, 0.46, big_web, "side", walls, (0.5, 5.0))
    e.put(3, 0.40, broom, "side", walls, (0.02, 0.35))
    swags(s, e, 7, bats, walls, sag=0.16)
    swags(s, e, 11, lambda s_, a, b, sag: f.fairy_lights(s_, a, b, sag, max(8, int((b - a).length / 0.17)), SPOOKY, 4), walls, (0.6, 5.0), (1.2, 4.2), 0.24)
    if name not in INDOORS:
        f.fairy_lights(s, (-7.6, 5.6, 3.7), (0.2, 7.6, 3.9), 0.5, 32, SPOOKY, 7)
        f.fairy_lights(s, (0.2, 7.6, 3.9), (7.8, 5.6, 3.7), 0.5, 32, SPOOKY, 7)
        bats(s, Vector((-6.6, 4.6, 3.0)), Vector((6.6, 4.8, 3.1)), 0.35)
    e.put(26, 0.24, f.leaf_drift(("a85820", "7c4020", "c08030", "8c3018"), 18, 1.4), nook=0.05, off=1.05)


# ── The main menu's alley ────────────────────────────────────────────────────
# (render_rooms.py alley(): walls at x -4.4 and 4.4, the camera at y -8, the street at y 36; the menu's signs leave the floor
# right of the middle, the cat on its crate and the street's end in sight)

ACROSS = ((-0.6, 4.7), (3.0, 4.3), (7.0, 4.9), (11.5, 4.5), (17.0, 6.7), (23.0, 7.7))       # (the far two over the game's name, not across it)


def santa_hat(s, q, k=1.0):
    q = q @ Matrix.Scale(k, 4)
    f.rod(s, S("canvas", "c02430"), q, [(0, 0, 0), (0.012, 0.01, 0.055), (0.045, 0.02, 0.095), (0.085, 0.01, 0.085)], [0.066, 0.046, 0.024, 0.012], 14)
    f.hoop(s, S("snow", "f4f4fa"), q, 0.062, 0.018, (0, 0, 0.004), RX(HALF), 24)
    f.spun(s, S("snow", "f4f4fa"), q, ball(0.022, 8), (0.095, 0.01, 0.076), None, 14)


def alley_winter(s, e):
    f.alive(e)
    for x, y, h in ((3.15, 9.3, 3.3), (-2.75, 6.3, 2.5), (2.9, 20.5, 4.2)):
        fir(h)(s, T(x, y, 0.02))
        e.take(Vector((x, y, 0.2)), h * 0.42)
    for x, y, k in ((1.62, 5.6, 1.55), (-2.0, 12.6, 1.7), (3.05, -0.9, 1.25)):
        snowman(s, T(x, y, 0.02) @ Matrix.Scale(k, 4))
        e.take(Vector((x, y, 0.2)), 0.6)
    nutcracker(s, T(-3.35, 5.35, 0.02) @ Matrix.Scale(1.25, 4))
    nutcracker(s, T(-3.35, 7.1, 0.02) @ Matrix.Scale(1.25, 4))
    for x, y, z, k in ((-2.62, -1.08, 0.78, 0.85), (-3.62, 1.95, 1.43, 1.2), (3.62, 3.6, 1.53, 1.2), (-1.75, -2.75, 0, 1.5), (-1.40, -2.35, 0, 1.1), (-2.05, -2.30, 0, 1.2), (1.95, -3.7, 0, 1.4), (1.75, -3.25, 0, 1.0)):
        present(k)(s, T(x, y, z) @ RZ(s.r.uniform(0, 3)))
        e.take(Vector((x, y, z + 0.1)), 0.2 * k)
    sledge(s, T(-0.75, 1.6, 0.02) @ RZ(0.5))
    e.take(Vector((-0.75, 1.6, 0.2)), 0.7)
    for y, z in ACROSS:
        f.fairy_lights(s, (-4.4, y, z), (4.4, y + s.r.uniform(-0.6, 0.6), z + s.r.uniform(-0.2, 0.3)), 0.55, 40, BRIGHT, 5)
    for y, z in ACROSS[1:4:2]:
        garland(s, Vector((-4.4, y + 1.2, z + 0.3)), Vector((4.4, y + 1.4, z + 0.4)), 0.42)
        star(s, T(0.35, y + 1.15, z - 0.55), (0, 0, 0), 0.26)
    walls = ("brick", "blocks", "concrete", "plates", "corrugated", "planks")
    e.put(9, 0.34, lambda s_, q: wreath(s_, q @ Matrix.Scale(1.35, 4)), "side", walls, (0.9, 4.4))
    swags(s, e, 9, garland, walls, (1.6, 5.2), (1.2, 3.4), 0.24)
    swags(s, e, 8, lambda s_, a, b, sag: f.fairy_lights(s_, a, b, sag, max(8, int((b - a).length / 0.16)), BRIGHT, 3), walls, (1.4, 6.5), (1.2, 4.2), 0.22)
    e.put(5, 0.24, stocking, "side", walls, (0.9, 2.2))
    e.put(34, 0.16, f.icicles(1.25), "side", ("concrete",), (2.3, 9))         # (sills and ledges)
    e.put(16, 0.24, present(1.2), where=lambda p: abs(p.x) > 1.6)
    e.put(8, 0.17, cane(1.1), where=lambda p: abs(p.x) > 1.2)
    e.put(26, 0.36, snow_heap, where=lambda p: abs(p.x) > 2.2)
    e.put(14, 0.26, snow_heap, nook=0.12)
    e.put(3, 0.26, snowballs, where=lambda p: p.y < 6)
    e.put(8, 0.36, lambda s_, q: f.footprints(s_, q, 9), where=lambda p: abs(p.x) < 2.2)


def alley_halloween(s, e):
    f.alive(e)
    for x, y, k in ((1.62, 5.4, 1.5), (-2.55, 6.3, 1.4), (2.9, 9.4, 1.6), (-1.75, -2.6, 1.0), (2.0, 15.5, 1.5)):
        patch(s, T(x, y, 0.02) @ Matrix.Scale(k, 4))
        e.take(Vector((x, y, 0.2)), 0.5 * k)
    cauldron(s, T(-1.9, 3.4, 0.02) @ Matrix.Scale(1.2, 4))
    e.take(Vector((-1.9, 3.4, 0.2)), 0.6)
    pumpkin(0.9)(s, T(3.62, 3.6, 1.53))
    pumpkin(0.8)(s, T(-3.62, 1.95, 1.43))
    pumpkin(0.62)(s, T(2.25, -3.35, 0.70))
    for x, y, z, k in ((0.55, 12.0, 0.25, 1.7), (-2.3, 16.5, 0.9, 1.9), (2.6, 22.0, 0.0, 2.2)):      # (under the game's name, never over it)
        ghost(s, T(x, y, z) @ Matrix.Scale(k, 4))
    for y, z in ACROSS:
        f.fairy_lights(s, (-4.4, y, z), (4.4, y + s.r.uniform(-0.6, 0.6), z + s.r.uniform(-0.2, 0.3)), 0.55, 36, SPOOKY, 5)
        bats(s, Vector((-4.3, y + 0.9, z + 0.6)), Vector((4.3, y + 1.0, z + 0.7)), 0.40)
    walls = ("brick", "blocks", "concrete", "plates", "corrugated", "planks")
    e.put(16, 0.50, lambda s_, q: big_web(s_, q @ Matrix.Scale(1.3, 4)), "side", walls, (1.0, 6.0))
    e.put(8, 0.22, spider_down, "any", None, (1.5, 5))
    e.put(14, 0.30, pumpkin(1.1), where=lambda p: abs(p.x) > 1.4)
    e.put(8, 0.24, pumpkin(0.7), "ledge", z=(0.3, 3.0))
    e.put(4, 0.28, bones_heap, where=lambda p: abs(p.x) > 1.6)
    e.put(12, 0.16, candles, where=lambda p: abs(p.x) > 1.3)
    e.put(2, 0.40, broom, "side", walls, (0.02, 0.35))
    e.put(8, 0.17, f.crow, "ledge", None, (0.3, 5))
    e.put(20, 0.24, f.leaf_drift(("a85820", "7c4020", "c08030", "8c3018"), 18, 1.4), nook=0.05)


ROOMS = {("alley", "winter"): alley_winter, ("alley", "halloween"): alley_halloween}

__all__ = ["dress", "look", "dress_room", "room_look", "SEASONS", "ROOMS", "cloth"]
