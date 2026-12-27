# What a card game leaves lying about, made with the game's own pictures (assets/cards, *_booster.png, card_back_*.png, emblems): cards, framed ones,
# packs, boxes of packs, binders, deck boxes, glass cabinets; and the furniture of the rooms they're in (render_rooms.py). film.py prints the pictures
# ("Pic|name|lit|how"). Everything's about three times life size next to a room, or nobody would see it.
# q: where a thing is and how it's turned; a flat thing faces q's -Y, up is +Z. FLAT lays it down, its top away from who's looking.
import fnmatch
import json
import math
import os

import bpy
from mathutils import Matrix, Vector, noise

from make_sets import Glow, RX, RY, RZ, S, T, TAU, paint
from set_dress import HALF, cloth, grid, slab
from sways import goes

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "assets")
FLAT = RX(-HALF)
WIDE = 0.7064                                 # (a card's width, its height being 1)
SCENE = (0.075, 0.525, 0.925, 0.895)          # (where a card's picture is on it: left, bottom, right, top)
TITLE = (0.153, 0.209, 0.861, 0.797, 2.21)     # (where the words are on title_alleyway.png, and how much wider than high)


def named(folder, what):
    """The game's pictures by their file names: no list of clans or cards to keep up."""
    return sorted(os.path.splitext(f)[0] for f in os.listdir(os.path.join(ASSETS, folder)) if fnmatch.fnmatch(f, what + ".png"))


CARDS, PACKS, BACKS, MARKS = named("cards", "card_*"), named(".", "*_booster"), named(".", "card_back_*"), named("emblems", "*")


with open(os.path.join(os.path.dirname(ASSETS), "godot", "data", "comic.json"), encoding="utf-8") as f:
    FACES = {k: v or (0.5, 0.42, 0.34) for k, v in json.load(f)["faces"].items() if k in CARDS}    # (whose face is where on a card: Story Mode's list; none: its middle)


def portrait(name, shape, near=2.9):
    """The piece of a card's picture round somebody's face, this many times as wide as it's high."""
    x, y, h = FACES[name]
    l, b, r, t = SCENE
    v = min(t - b, max(0.15, near * h * (t - b)))
    u = shape * v * 1492 / 1054
    if u > r - l:
        u, v = r - l, (r - l) / shape * 1054 / 1492
    x0 = min(r - u, max(l, l + x * (r - l) - u / 2))
    y0 = min(t - v, max(b, t - y * (t - b) - v * 0.62))
    return x0, y0, x0 + u, y0 + v


def some(s):
    """Any card (a room has ninety to pick from: more would fill the graphics card)."""
    if not hasattr(s, "pool"):
        s.pool = s.r.sample(CARDS, min(90, len(CARDS)))
    return s.r.choice(s.pool)


def print_of(name, lit=0.05, how="card"):
    key = "Pic|%s|%.3g|%s" % (name, lit, how)
    return bpy.data.materials.get(key) or bpy.data.materials.new(key)


def sheet(s, m, rows, crop=(0.0, 0.0, 1.0, 1.0)):
    """A sheet of points with a picture on it: rows from the bottom up, each from its left."""
    b = s.mesh(m)
    uv = b.loops.layers.uv.verify()
    g = [[b.verts.new(p) for p in r] for r in rows]
    nv, nu = len(rows) - 1, len(rows[0]) - 1
    for j in range(nv):
        for i in range(nu):
            f = b.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
            f.smooth = nv > 1
            for l, (a, c) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                l[uv].uv = (crop[0] + (crop[2] - crop[0]) * a / nu, crop[1] + (crop[3] - crop[1]) * c / nv)


def pic(s, q, w, h, name, lit=0.05, how="card", crop=(0.0, 0.0, 1.0, 1.0)):
    sheet(s, print_of(name, lit, how), [[q @ Vector((x * w / 2, 0, z * h / 2)) for x in (-1, 1)] for z in (-1, 1)], crop)


def on_cloth(s, q, name, size, down, w, h, folds=2, deep=0.07, seed=0.0, lit=0.05):
    """An emblem on something hung with set_dress's cloth (the same w, h, folds, deep and seed): it takes its folds. down: how far down its middle is."""
    def at(x, d):
        u, v = x / w + 0.5, d / h
        f = math.sin(u * folds * TAU + 1.6 * noise.noise(Vector((u * 3, v * 1.2, seed)))) * deep * (0.35 + 0.65 * v)
        return q @ Vector((x, -f - deep * 0.8 * noise.noise(Vector((u * 2.3, v * 2.0, seed + 4))) - 0.012, -d))
    sheet(s, print_of(name, lit, "cloth"), [[at(size * (i / 14 - 0.5), down - size * (j / 14 - 0.5)) for i in range(15)] for j in range(15)])


def card(s, q, h=0.30, name=None, lit=0.05):
    slab(s, S("plaster", "a8a4a0"), q, h * WIDE * 0.95, 0.0032, h * 0.965, (0, 0.0024, 0))
    pic(s, q, h * WIDE, h, name or some(s), lit)


def framed(s, q, h, name=None, wood="3c2820", lit=0.05, how="card", w=None, crop=None, bar=0.035, mat=0.025, kind="planks"):
    """On a wall (q's its middle): a card, or with w and crop a piece of a picture."""
    w = w or h * WIDE
    a, b, m = w / 2 + mat, h / 2 + mat, S(kind, wood)
    slab(s, S("canvas", "141218" if how == "card" else "9c9080"), q, 2 * a, 0.02, 2 * b, (0, -0.012, 0))
    for x, z, u, v in ((0, b, 2 * a + 2 * bar, bar), (0, -b, 2 * a + 2 * bar, bar), (a, 0, bar, 2 * b), (-a, 0, bar, 2 * b)):
        slab(s, m, q, u + 0.004, 0.05, v + 0.004, (x + math.copysign(bar / 2, x) * (x != 0), -0.025, z + math.copysign(bar / 2, z) * (z != 0)))
    pic(s, q @ T(0, -0.0235, 0), w, h, name or some(s), lit, how, crop or (0.0, 0.0, 1.0, 1.0))


def pack(s, q, name=None, h=0.46, fat=0.17, lit=0.06):
    """A booster: foil, fat in the middle, pressed flat along both ends. q: its middle."""
    name = name or s.r.choice(PACKS)
    w, nu, nv, k = h * 0.578, 8, 12, s.r.uniform(-1, 1)
    front, back = [], []
    for j in range(nv + 1):
        v = 2 * j / nv - 1
        f, b = [], []
        for i in range(nu + 1):
            u = 2 * i / nu - 1
            fat_ = math.sqrt(max(0.0, (1 - abs(u) ** 3) * (1 - abs(v) ** 5))) * (1 + 0.10 * math.sin(3.1 * u + 4.3 * v + 7 * k)) * fat * h / 2
            f.append(q @ Vector((u * w / 2, -fat_, v * h / 2)))
            b.append(q @ Vector((-u * w * 0.47, fat_ * 0.7 + 0.001, v * h * 0.485)))
        front.append(f)
        back.append(b)
    sheet(s, print_of(name, lit, "foil"), front, (0.121, 0.004, 0.881, 0.996))
    grid(s, S("plates", "4c4a58"), back)


def packs_in(s, q, name=None, n=6, cols=2, h=0.42, lid=True, tint="2c2832", lit=0.06):
    """A shop's box of them: they stand in it one behind another, its lid up behind them. q: the middle of its bottom. name: whose packs
    (None: anybody's; "mixed": a row of one clan's, a row of another's, and the game's own name on the box)."""
    mixed, name = name == "mixed", s.r.choice(PACKS) if name in (None, "mixed") else name
    rows = [PACKS[(k * 2 + 1) % len(PACKS)] if mixed else name for k in range(cols)]
    step, pw = h * 0.155, h * 0.60
    w, d, c = pw * cols + 0.05, step * n + 0.05, S("plaster", tint)
    slab(s, c, q, w, d, 0.012, (0, 0, 0.006))
    slab(s, c, q, w, 0.012, h * 0.40, (0, -d / 2, h * 0.20))
    slab(s, c, q, w, 0.012, h * 0.62, (0, d / 2, h * 0.31))
    for sx in (-1, 1):
        slab(s, c, q, 0.012, d, h * 0.46, (sx * w / 2, 0, h * 0.23))
    if mixed:
        slab(s, S("plaster", "1a1622"), q, w * 0.96, 0.004, h * 0.35, (0, -d / 2 - 0.007, h * 0.20))
        pic(s, q @ T(0, -d / 2 - 0.010, h * 0.20), h * 0.30 * TITLE[4], h * 0.30, "title_alleyway", lit, "card", TITLE[:4])
        for sx, whose in ((-1, rows[0]), (1, rows[-1])):
            pic(s, q @ T(sx * (w / 2 - h * 0.21), -d / 2 - 0.010, h * 0.20), h * 0.30, h * 0.30, whose.replace("_booster", ""), lit)
    else:
        pic(s, q @ T(0, -d / 2 - 0.008, h * 0.20), w * 0.97, h * 0.36, name, lit, "card", (0.18, 0.115, 0.83, 0.30))
    for k in range(cols):
        for i in range(n):
            if i or s.r.random() < 0.8:                                      # (some have gone)
                pack(s, q @ T(pw * (k - (cols - 1) / 2) + s.r.uniform(-0.006, 0.006), -d / 2 + 0.03 + step * (i + 0.4), h * 0.51 + s.r.uniform(-0.012, 0.012)) @ RX(-0.14) @ RY(s.r.uniform(-0.035, 0.035)), rows[k], h, 0.15, lit)
    if lid:
        l_ = q @ T(0, d / 2 + 0.01, h * 0.60) @ RX(-0.20)
        slab(s, c, l_, w, 0.012, h * 0.95, (0, 0, h * 0.475))
        pic(s, l_ @ T(0, -0.009, h * 0.475), w * 0.95, h * 0.88, name, lit * 1.5, "card", (0.17, 0.33, 0.84, 0.99) if cols > 1 else (0.2, 0.3, 0.8, 0.99))


def pile(s, q, n=20, h=0.30, top=None, mess=0.05, face=True):
    """Cards in a stack, squared up by somebody in a hurry; lying at q."""
    for i in range(n):
        e = q @ T(0, 0, 0.005 * h / 0.3 * (i + 0.5)) @ RZ(s.r.uniform(-mess, mess)) @ T(s.r.uniform(-0.008, 0.008), s.r.uniform(-0.008, 0.008), 0)
        slab(s, S("plaster", s.r.choice(["c0bab0", "a8a29c", "b4aea8"])), e, h * WIDE * 0.96, h * 0.97, 0.0036 * h / 0.3)
    pic(s, q @ T(0, 0, 0.005 * h / 0.3 * n + 0.003) @ RZ(s.r.uniform(-mess, mess)) @ FLAT, h * WIDE, h, top or (some(s) if face else s.r.choice(BACKS)), 0.05)


def fan(s, q, n=5, h=0.30, spread=0.20, names=None):
    """A hand of cards put down, face up."""
    for i in range(n):
        a = (i - (n - 1) / 2) * -spread
        card(s, q @ RZ(a) @ T(0, h * 0.62, 0.004 + 0.0045 * i) @ FLAT, h, names[i] if names else None)


def deck_box(s, q, name=None, h=0.36, tint="24222a", lid=True):
    """q: the middle of its bottom."""
    w, d = h * 0.78, h * 0.42
    slab(s, S("canvas", tint), q, w, d, h, (0, 0, h / 2))
    if lid:
        slab(s, S("canvas", tint), q, w + 0.012, d + 0.012, h * 0.30, (0, 0, h * 0.86))
    if name in PACKS:
        pic(s, q @ T(0, -d / 2 - 0.007, h * 0.40), w * 0.90, h * 0.62, name, 0.06, "card", (0.18, 0.36, 0.83, 0.79))
    else:
        pic(s, q @ T(0, -d / 2 - 0.007, h * 0.40), w * 0.90, h * 0.56, name or some(s), 0.06, "card", (0.16, 0.525, 0.84, 0.895))
    slab(s, S("brass", "b89860"), q, 0.035, 0.012, 0.05, (0, -d / 2 - 0.010, h * 0.70))


def long_box(s, q, l=0.9, tint="b0a48c"):
    """A white cardboard box of them, on edge, dividers between. q: the middle of its bottom, its length along X."""
    c, w, h = S("plaster", tint), 0.30, 0.24
    slab(s, c, q, l, w, 0.01, (0, 0, 0.005))
    for sy in (-1, 1):
        slab(s, c, q, l, 0.012, h, (0, sy * w / 2, h / 2))
    for sx in (-1, 1):
        slab(s, c, q, 0.012, w, h * 1.05, (sx * l / 2, 0, h * 0.52))
    x = -l / 2 + 0.03
    while x < l / 2 - 0.03:
        k = s.r.random()
        slab(s, S("plaster", "d8d0c0" if k < 0.12 else s.r.choice(["2c2830", "8c8680", "3c3444", "6c6660"])), q @ T(x, 0, 0) @ RY(s.r.uniform(-0.10, 0.04)), 0.006, w * 0.88, 0.32 if k < 0.12 else 0.29 + s.r.uniform(-0.006, 0.006), (0, 0, 0.16))
        x += s.r.uniform(0.010, 0.016)


def binder(s, q, k=1.0, tint="2a2430", lit=0.06):
    """Open, nine cards to a page in their pockets. q: lying, its spine along Y through the middle."""
    q = q @ Matrix.Scale(k, 4)
    h, pw, ph = 0.285, 0.72, 0.98
    for sx in (-1, 1):
        slab(s, S("canvas", tint), q @ RY(-sx * 0.03), pw + 0.10, ph + 0.10, 0.018, (sx * (pw / 2 + 0.07), 0, 0.009))
        page = lambda u, sx=sx: 0.034 + 0.050 * math.sin(min(1.0, (abs(u) - 0.03) / 0.50) * math.pi) + 0.012      # noqa: E731  (the leaves swell up from the rings, then lie down)
        rows = [[q @ Vector((sx * (0.04 + pw * i / 14), ph * (j / 6 - 0.5), page(0.04 + pw * i / 14))) for i in range(15)] for j in range(7)]
        grid(s, S("plaster", "18161c"), [r if sx > 0 else r[::-1] for r in rows])
        for i in range(3):
            for j in range(3):
                u, v = 0.04 + 0.020 + (i + 0.5) * 0.232, (j - 1) * 0.318
                a = (page(u + 0.09) - page(u - 0.09)) / 0.18
                e = q @ T(sx * u, v, page(u) + 0.007) @ RY(-sx * math.atan(a)) @ FLAT
                pic(s, e, h * WIDE, h, some(s), lit)
    slab(s, S("canvas", tint), q, 0.12, ph + 0.10, 0.02, (0, 0, 0.010))
    for y in (-0.30, 0.0, 0.30):
        s.tube(S("plates", "c0c0c8"), [q @ Vector((0.055 * math.cos(a), y, 0.035 + 0.055 * math.sin(a))) for a in [math.pi * i / 8 for i in range(9)]], 0.006 * k, 6)


def binders(s, q, w, h=0.40, tints=("5a2430", "24405a", "3a3050", "5a4a24", "2c4a3c", "2c2a34", "6a3a24")):
    """A row of them on a shelf, spines out."""
    x = -w / 2
    while x < w / 2 - 0.05:
        t, hh = s.r.uniform(0.075, 0.12), h * s.r.uniform(0.88, 1.0)
        if x + t > w / 2:
            break
        if s.r.random() < 0.08:                                              # one's out: the next leans
            x += 0.10
            continue
        e = q @ T(x + t / 2, 0, 0) @ RY(s.r.uniform(-0.02, 0.03))
        slab(s, S("canvas", s.r.choice(tints)), e, t * 0.94, 0.28, hh, (0, 0, hh / 2))
        slab(s, S("plaster", s.r.choice(["d0c4a8", "c8b070", "a8a8b0"])), e, t * 0.60, 0.004, hh * 0.24, (0, -0.142, hh * 0.68))
        s.turned(S("plates", "b8b8c0"), 0, 0, 0, [(0.012, 0.004), (0.022, 0.003), (0.022, 0)], 10, e @ T(0, -0.141, hh * 0.18) @ RX(HALF))
        x += t


def easel(s, q, h=0.42, name=None, lit=0.10):
    """A card on a little brass stand. q: where its foot is."""
    b = S("brass", "c8a868")
    e = q @ T(0, 0, 0.03) @ RX(-0.20)
    for sx in (-1, 1):
        s.tube(b, [e @ Vector((sx * h * 0.22, -0.045, 0.03)), e @ Vector((sx * h * 0.22, -0.045, 0.0)), e @ Vector((sx * h * 0.22, 0.012, 0.0)), e @ Vector((sx * h * 0.10, 0.014, h * 0.62))], 0.007, 6)
        s.tube(b, [e @ Vector((sx * h * 0.10, 0.014, h * 0.62)), q @ Vector((sx * h * 0.16, h * 0.42, 0.0))], 0.007, 6)
    card(s, e @ T(0, -0.012, h / 2 + 0.006), h, name, lit)


def cabinet(s, q, w, d, h, shelves, colour, foot=0.5, what=None, metal="34323c", power=26):
    """A glass case (no panes in it: at this size nobody could tell, and they'd only cloud it) on a base, light along its edges, a card on every stand. q: the middle of its foot, its front to -Y. what(e, w, room over it): what's on a shelf."""
    m, g = S("plates", metal), paint("Glass|c8d8e8")
    slab(s, m, q, w + 0.08, d + 0.08, foot, (0, 0, foot / 2))
    slab(s, S("plates", "4c4a56"), q, w - 0.10, 0.02, foot - 0.16, (0, -d / 2 - 0.045, foot / 2))
    for sx in (-1, 1):
        for sy in (-1, 1):
            slab(s, m, q, 0.045, 0.045, h - foot, (sx * w / 2, sy * d / 2, (h + foot) / 2))
        s.tube(Glow(colour, 2.4), [q @ Vector((sx * (w / 2 - 0.035), -d / 2 + 0.035, foot + 0.04)), q @ Vector((sx * (w / 2 - 0.035), -d / 2 + 0.035, h - 0.04))], 0.011, 6)
    slab(s, S("canvas", "15121c"), q, w, 0.012, h - foot, (0, d / 2, (h + foot) / 2))
    slab(s, m, q, w + 0.10, d + 0.10, 0.09, (0, 0, h + 0.045))
    s.tube(Glow(colour, 2.4), [q @ Vector((-w / 2 + 0.04, -d / 2 + 0.05, h - 0.02)), q @ Vector((w / 2 - 0.04, -d / 2 + 0.05, h - 0.02))], 0.012, 6)
    step = (h - foot) / shelves
    for j in range(shelves):
        z = foot + step * j
        if j:
            slab(s, g, q, w - 0.03, d - 0.05, 0.014, (0, 0, z))
            s.tube(Glow(colour, 1.6), [q @ Vector((-w / 2 + 0.04, -d / 2 + 0.03, z)), q @ Vector((w / 2 - 0.04, -d / 2 + 0.03, z))], 0.007, 5)
        if what:
            what(q @ T(0, 0, z + 0.008), w - 0.16, step)
        else:
            c = min(0.46, step * 0.76)
            n = max(1, int((w - 0.10) / (c * WIDE * 1.18)))
            for i in range(n):
                easel(s, q @ T((i - (n - 1) / 2) * (w - 0.10) / n, 0.02, z + 0.008), c, None, 0.12)
        p = q @ Vector((0, -d * 0.30, z + step * 0.86))
        s.lamp(p.x, p.y, p.z, colour, power * 0.55 / shelves, 0.12, 0)
        p = q @ Vector((0, -d * 0.36, z + step * 0.55))
        s.lamp(p.x, p.y, p.z, "ffe8d8", power * 0.55 / shelves, 0.12, 0)


# ── Furniture ────────────────────────────────────────────────────────────────

def pillow(s, m, q, w, d, h, soft=0.42, n=32, r=12):
    """Something stuffed: a box gone round at its edges. q: its middle."""
    f = lambda v: math.copysign(abs(v) ** soft, v)                           # noqa: E731
    rows = []
    for j in range(r + 1):
        b = -HALF + math.pi * j / r
        rows.append([q @ Vector((w / 2 * f(math.cos(b)) * f(math.cos(TAU * i / n)), d / 2 * f(math.cos(b)) * f(math.sin(TAU * i / n)), h / 2 * f(math.sin(b)))) for i in range(n)])
    grid(s, m, rows, True, True)


def studs(s, a, b, n, face, metal="c8a868"):
    """Brass nails along a seam; face: which way they point."""
    a, b = Vector(a), Vector(b)
    q = Vector(face).to_track_quat("Z", "Y").to_matrix().to_4x4()
    for i in range(n):
        s.turned(S("brass", metal), 0, 0, 0, [(0, 0.012), (0.010, 0.008), (0.014, 0.0)], 8, Matrix.Translation(a.lerp(b, i / max(1, n - 1))) @ q)


def sofa(s, q, w=2.4, tint="3c2430", cushions=("6a2c40", "2c4a5a")):
    """q: the middle of its foot, facing -Y."""
    m = S("canvas", tint)
    pillow(s, m, q @ T(0, 0.02, 0.26), w, 0.95, 0.30, 0.25)
    n = max(1, round(w / 0.85))
    for i in range(n):
        x = (i - (n - 1) / 2) * (w - 0.44) / n
        pillow(s, m, q @ T(x, -0.06, 0.48), (w - 0.46) / n, 0.82, 0.24, 0.40)
        pillow(s, m, q @ T(x, 0.36, 0.80) @ RX(-0.16), (w - 0.46) / n, 0.28, 0.62, 0.42)
    pillow(s, m, q @ T(0, 0.50, 0.58), w - 0.1, 0.22, 0.86, 0.30)
    for sx in (-1, 1):
        pillow(s, m, q @ T(sx * (w / 2 - 0.10), 0.0, 0.44), 0.26, 0.98, 0.50, 0.40)
        for sy in (-0.36, 0.40):
            s.turned(S("planks", "3a241a"), 0, 0, 0, [(0.028, 0), (0.045, 0.13)], 10, q @ T(sx * (w / 2 - 0.14), sy, 0))
    for i, c in enumerate(cushions):
        pillow(s, S("canvas", c), q @ T((-1 if i % 2 else 1) * w * 0.27, 0.10, 0.76) @ RZ(0.3 * (i % 2) - 0.1) @ RX(-0.35) @ RY(0.3 - 0.5 * (i % 2)), 0.42, 0.17, 0.42, 0.55)


def armchair(s, q, tint="4a2018"):
    """Leather, winged, buttoned. q: the middle of its foot, facing -Y."""
    m, wood = S("canvas", tint), S("planks", "3a2018")
    pillow(s, m, q @ T(0, 0.0, 0.34), 1.00, 0.96, 0.36, 0.22)
    pillow(s, m, q @ T(0, -0.06, 0.56), 0.70, 0.84, 0.24, 0.42)
    back = q @ T(0, 0.42, 0.98) @ RX(-0.15)
    pillow(s, m, back, 0.94, 0.26, 1.16, 0.30)
    for i in range(4):
        for j in range(4):
            s.turned(S("brass", "b89048"), 0, 0, 0, [(0, 0.012), (0.012, 0.006), (0.016, 0)], 8, back @ T(-0.27 + 0.18 * i + 0.09 * (j % 2) - 0.045, -0.128, -0.12 + 0.17 * j) @ RX(HALF))
    for sx in (-1, 1):
        pillow(s, m, q @ T(sx * 0.46, -0.04, 0.58), 0.22, 0.94, 0.46, 0.45)
        s.turned(m, 0, 0, 0, [(0, -0.47), (0.11, -0.47), (0.13, -0.43), (0.12, 0.40), (0, 0.42)], 20, q @ T(sx * 0.47, -0.02, 0.80) @ RX(HALF))
        s.turned(S("brass", "b89048"), 0, 0, 0, [(0, 0.012), (0.026, 0.008), (0.032, 0.0)], 14, q @ T(sx * 0.47, -0.445 - 0.055, 0.80) @ RX(HALF))
        pillow(s, m, q @ T(sx * 0.46, 0.24, 1.14) @ RX(-0.15) @ RZ(sx * 0.30), 0.13, 0.42, 0.76, 0.45)
        studs(s, q @ Vector((sx * 0.565, -0.40, 0.36)), q @ Vector((sx * 0.565, -0.40, 0.72)), 7, q.to_3x3() @ Vector((0, -1, 0)))
        for sy in (-0.38, 0.40):
            s.turned(wood, 0, 0, 0, [(0.022, 0), (0.030, 0.06), (0.05, 0.17)], 12, q @ T(sx * 0.40, sy, 0))


def rug(s, x, y, w, d, turn=0.0, tints=("5a2430", "c8a868", "24304a")):
    """Worn, bordered, fringed at both ends."""
    q = T(x, y, 0.004) @ RZ(turn)
    for i, (k, c) in enumerate(((0.0, tints[0]), (0.13, tints[1]), (0.18, tints[2]), (0.46, tints[1]), (0.50, tints[0]))):
        slab(s, S("carpet", c), q, w - 2 * k, d - 2 * k, 0.012, (0, 0, 0.006 + 0.0022 * i))
    for i in range(3):
        for a in (0.0, 0.785):
            slab(s, S("carpet", tints[1 if a else 2]), q @ T((i - 1) * (w - 1.3) / 3, 0, 0.0195 + (0.002 if a else 0)) @ RZ(a + 0.785), 0.42, 0.42, 0.003)
        s.turned(S("carpet", tints[0]), 0, 0, 0, [(0, 0.004), (0.17, 0.003), (0.17, 0)], 28, q @ T((i - 1) * (w - 1.3) / 3, 0, 0.0225))
    for sx in (-1, 1):
        for i in range(int(d / 0.035)):
            y_ = -d / 2 + 0.02 + 0.035 * i
            s.tube(S("canvas", "c8b89c"), [q @ Vector((sx * w / 2, y_, 0.010)), q @ Vector((sx * (w / 2 + s.r.uniform(0.07, 0.11)), y_ + s.r.uniform(-0.02, 0.02), 0.005))], 0.005, 3)


def medal(s, q, metal="d8b060", ribbon="8a1c28", k=1.0, l=0.34):
    """On its ribbon, off a nail at q."""
    q = q @ Matrix.Scale(k, 4)
    for sx in (-1, 1):
        e = q @ T(sx * 0.035, -0.012 - 0.003 * sx, -l / 2) @ RY(sx * 0.16)
        slab(s, S("canvas", ribbon), e, 0.062, 0.004, l)
        slab(s, S("canvas", "d8d0c0"), e, 0.016, 0.005, l)
    c = q @ T(0, -0.02, -l - 0.075) @ RX(HALF)
    s.turned(S("brass", metal), 0, 0, 0, [(0, 0.012), (0.056, 0.012), (0.062, 0.020), (0.080, 0.020), (0.086, 0.012), (0.086, 0.0)], 28, c)
    for i in range(5):                                                       # a star on it
        slab(s, S("brass", metal), c @ RZ(TAU * i / 5 + 0.314) @ T(0.022, 0, 0.014), 0.044, 0.018, 0.010)
    s.ring(S("brass", metal), 0, 0, 0, 0.016, 0.005, q @ T(0, -0.02, -l + 0.018), 14)


def belt(s, q, k=1.0, name=None, leather="1c1618", metal="d8b050", round_=0.0):
    """A champion's: gold plates on leather. q: its middle plate, on a wall. round_: how far its ends come round."""
    q = q @ Matrix.Scale(k, 4)
    g, at = S("brass", metal), lambda u: Vector((u - round_ * u ** 3 * 0.2, -0.02 - round_ * u * u * 0.35, -0.10 * u * u))      # noqa: E731
    rows = [[q @ (at(u) + Vector((0, 0.012, z))) for u in [-0.95 + 1.9 * i / 30 for i in range(31)]] for z in (-0.105, 0.105)]
    grid(s, S("canvas", leather), rows)
    for z in (-0.092, 0.092):                                                # stitching
        s.tube(S("canvas", "8c7448"), [q @ (at(-0.93 + 1.86 * i / 30) + Vector((0, 0.004, z))) for i in range(31)], 0.0035 * k, 4)
    for u, r in ((0.0, 0.235), (-0.43, 0.125), (0.43, 0.125), (-0.72, 0.090), (0.72, 0.090)):
        e = q @ Matrix.Translation(at(u)) @ RZ(math.atan(round_ * u * 0.7)) @ RY(math.atan(0.2 * u)) @ RX(HALF)
        s.turned(g, 0, 0, 0, [(0, 0.022), (r * 0.70, 0.022), (r * 0.74, 0.034), (r * 0.84, 0.034), (r * 0.88, 0.020), (r, 0.014), (r * 1.02, 0.0)], 36, e)
        for i in range(12 if u else 20):
            a = TAU * i / (12 if u else 20)
            s.turned(g, 0, 0, 0, [(0, 0.030), (r * 0.045, 0.024), (r * 0.06, 0.012)], 8, e @ T(r * 0.94 * math.cos(a), r * 0.94 * math.sin(a), 0.006))
        if not u:
            if name:
                pic(s, e @ T(0, 0, 0.030) @ FLAT, r * 1.36, r * 1.36, name, 0.10)
            for i in range(9):                                               # rays off the top of it
                a = math.pi * (0.14 + 0.72 * i / 8)
                slab(s, g, e @ RZ(a) @ T(r * 1.12, 0, 0.010), r * 0.34, r * 0.10, 0.014)
        else:
            s.turned(S("tiles", "a01c30" if abs(u) < 0.5 else "1c4a90"), 0, 0, 0, [(0, 0.050), (r * 0.30, 0.044), (r * 0.40, 0.022)], 8, e, False)


def stanchion(s, x, y, h=1.0):
    """The brass post a rope hangs from. -> where the rope hooks on"""
    b = S("brass", "d0a850")
    s.turned(b, x, y, 0, [(0, 0.055), (0.03, 0.05), (0.13, 0.03), (0.155, 0.02), (0.16, 0.0)], 28)
    s.turned(b, x, y, 0.04, [(0.026, 0), (0.026, h - 0.16), (0.040, h - 0.15), (0.040, h - 0.10), (0.026, h - 0.09)], 18)
    s.turned(b, x, y, h, [(0, 0.05), (0.036, 0.034), (0.050, 0), (0.036, -0.036), (0.02, -0.05)], 18)
    return Vector((x, y, h - 0.10))


def rope(s, a, b, sag=0.24, r=0.032, tint="7a1420"):
    """Velvet, between two posts."""
    a, b = Vector(a), Vector(b)
    s.tube(S("canvas", tint), [a.lerp(b, i / 16) - Vector((0, 0, sag * 4 * (i / 16) * (1 - i / 16))) for i in range(17)], r, 10)
    for p, k in ((a, 1), (b, -1)):
        d = (b - a).normalized() * k
        s.tube(S("brass", "d0a850"), [p, p + d * 0.07 - Vector((0, 0, 0.03))], r * 1.25, 10)


def drapes(s, q, w, h, tint="6a1420", part=0.0, seed=0, folds=9):
    """Velvet curtains off a rail; part: how far they've been drawn apart, each to its side."""
    m = S("canvas", tint)
    half = w / 2 * (1 - part)
    for sx in (-1, 1):
        cloth(s, m, q @ T(sx * (w / 2 - half / 2), 0, 0), half * 1.01, h, folds * half / w * 2, 0.10, 0.0, 0.0, seed + sx, int(60 * half) + 20, 10)
    s.tube(S("brass", "c8a868"), [q @ Vector((-w / 2 - 0.2, 0, 0.05)), q @ Vector((w / 2 + 0.2, 0, 0.05))], 0.035, 10)
    rows = []                                                                # the pelmet over them, swagged
    n = max(2, round(w / 1.1))
    for j in range(5):
        rows.append([q @ Vector((-w / 2 + w * i / (n * 10), -0.16 - 0.04 * math.sin(j * 1.4) - 0.03 * abs(math.sin(math.pi * i / 10)), 0.10 - (0.14 + 0.26 * abs(math.sin(math.pi * i / 10))) * j / 4 * 1.15)) for i in range(n * 10 + 1)])
    grid(s, m, rows)
    s.tube(S("brass", "c8a868"), rows[-1], 0.012, 5)


def ladder(s, q, h=3.4, w=0.46, lean=0.22, tint="6a4028"):
    """Against shelves, its feet out from them. q: the wall's foot, facing -Y."""
    p = q @ T(0, -h * math.sin(lean) - 0.12, 0) @ RX(-lean)
    for sx in (-1, 1):
        slab(s, S("planks", tint), p, 0.055, 0.085, h, (sx * w / 2, 0, h / 2))
        s.turned(S("canvas", "141418"), 0, 0, 0, [(0, -0.02), (0.05, -0.02), (0.05, 0.02), (0, 0.02)], 14, p @ T(sx * w / 2, 0, 0.03) @ RY(HALF))
    for i in range(int(h / 0.30)):
        slab(s, S("planks", tint), p, w, 0.10, 0.028, (0, 0, 0.26 + 0.30 * i))


@goes("plant", 0.03)
def pot_plant(s, x, y, z=0.0, k=1.0, tint="3c6a40", n=26):
    """Broad leaves out of a glazed pot."""
    s.turned(S("tiles", "2c4a54"), x, y, z, [(a * k, b * k) for a, b in ((0, 0), (0.15, 0.0), (0.21, 0.20), (0.23, 0.36), (0.25, 0.37), (0.25, 0.40), (0.21, 0.40), (0.20, 0.33), (0, 0.33))], 28)
    m = S("canvas", tint)
    for i in range(n):
        a, l, up = TAU * i / n * 2.4 + s.r.uniform(-0.3, 0.3), s.r.uniform(0.55, 1.05) * k, s.r.uniform(0.55, 1.25)
        d, side = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        rows = []
        for j in range(9):
            t = j / 8
            c = Vector((x, y, z + 0.33 * k)) + d * (l * 0.75 * t) + Vector((0, 0, l * (up * t - 0.95 * t * t)))
            w = 0.085 * k * math.sin(math.pi * min(1.0, 0.10 + t * 0.92)) ** 0.8
            rows.append([c - side * w + Vector((0, 0, 0.02 * k)), c, c + side * w + Vector((0, 0, 0.02 * k))])
        grid(s, m, rows)


def umbrella(s, x, y, z, k=1.0, tint="16141c"):
    """Up. z: where whoever's under it has their hand."""
    m, rows = S("canvas", tint), []
    for j in range(6):
        t = j / 5
        rows.append([Vector((x + k * 0.62 * t * (1 - 0.06 * (i % 2)) * math.cos(TAU * i / 16), y + k * 0.62 * t * (1 - 0.06 * (i % 2)) * math.sin(TAU * i / 16), z + k * (1.05 - 0.27 * t * t))) for i in range(16)])
    grid(s, m, rows[1:], True, True)
    s.turned(m, x, y, z + k * 1.037, [(0, 0.016), (0.125 * k, 0.0)], 16)
    s.tube(S("plates", "50505a"), [(x, y, z), (x, y, z + k * 1.12)], 0.010 * k, 5)


def mug(s, q, tint="b8b0a0", k=1.0, drink="2a160c", mark=None):
    """mark: a badge on the side to q's -Y."""
    q = q @ Matrix.Scale(k, 4)
    s.turned(S("tiles", tint), 0, 0, 0, [(0, 0), (0.118, 0.0), (0.130, 0.012), (0.134, 0.29), (0.130, 0.30), (0.122, 0.295), (0.120, 0.25)], 32, q)
    s.turned(S("tiles", drink), 0, 0, 0, [(0, 0.245), (0.121, 0.245)], 28, q)
    s.turned(S("tiles", "2c3440"), 0, 0, 0, [(0.1355, 0.262), (0.1362, 0.264), (0.1362, 0.276), (0.1350, 0.278)], 32, q)
    if mark:                                                                 # (laid round it)
        sheet(s, print_of(mark, 0.04, "cloth"), [[q @ Vector((0.1365 * math.sin(0.72 * i / 5), -0.1365 * math.cos(0.72 * i / 5), 0.145 + 0.095 * z)) for i in range(-5, 6)] for z in (-1, 0, 1)])
    s.tube(S("tiles", tint), [q @ Vector(p) for p in ((0.13, 0, 0.25), (0.205, 0, 0.245), (0.225, 0, 0.16), (0.20, 0, 0.075), (0.13, 0, 0.055))], 0.018 * k, 9, 16)


def paper_cup(s, q, k=1.0, tint="a89478", lid="1c1a20"):
    q = q @ Matrix.Scale(k, 4)
    s.turned(S("plaster", tint), 0, 0, 0, [(0, 0), (0.095, 0), (0.125, 0.36)], 32, q)
    s.turned(S("canvas", "5a4030"), 0, 0, 0, [(0.106, 0.10), (0.110, 0.10), (0.123, 0.26), (0.119, 0.26)], 32, q)
    s.turned(S("tiles", lid), 0, 0, 0, [(0.130, 0.35), (0.135, 0.355), (0.133, 0.385), (0.118, 0.395), (0.112, 0.43), (0.104, 0.435), (0.098, 0.42), (0, 0.42)], 32, q)


def knife(s, q, k=1.0):
    """Stuck in something at q, its handle up."""
    q = q @ Matrix.Scale(k, 4)
    b = s.mesh(S("plates", "c8c8d0"))
    prof = [(0.0, -0.03), (0.045, 0.10), (0.050, 0.40), (-0.030, 0.40), (-0.030, 0.06)]
    v = [[b.verts.new(q @ Vector((x, y, z))) for x, z in prof] for y in (-0.006, 0.006)]
    b.faces.new(v[0])
    b.faces.new(v[1][::-1])
    for i in range(5):
        b.faces.new((v[0][i], v[1][i], v[1][(i + 1) % 5], v[0][(i + 1) % 5]))
    slab(s, S("plates", "6c6c74"), q, 0.17, 0.05, 0.030, (0.008, 0, 0.415))
    for i in range(7):                                                       # the grip, wound
        s.turned(S("canvas", "1a1618"), 0, 0, 0, [(0.026, 0), (0.033, 0.012), (0.033, 0.030), (0.026, 0.042)], 14, q @ T(0.008, 0, 0.43 + 0.042 * i) @ Matrix.Diagonal((1.15, 0.8, 1, 1)))
    s.turned(S("plates", "8c8c94"), 0, 0, 0, [(0.028, 0), (0.038, 0.012), (0.036, 0.035), (0, 0.045)], 16, q @ T(0.008, 0, 0.724))


def die(s, q, k=1.0, tint="d8d0c4", pip="28242c"):
    """Lying at q."""
    a = 0.075 * k
    pillow(s, S("tiles", tint), q @ T(0, 0, a / 2), a, a, a, 0.24, 24, 10)
    spots_ = {3: ((-1, -1), (0, 0), (1, 1)), 5: ((-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)), 2: ((-1, 1), (1, -1))}
    for e, n in ((T(0, 0, a), 5), (T(0, -a / 2, a / 2) @ RX(HALF), 3), (T(a / 2, 0, a / 2) @ RY(HALF), 2)):
        for u, v in spots_[n]:
            s.turned(S("plaster", pip), 0, 0, 0, [(0, 0.0012), (a * 0.09, 0.0008)], 10, q @ e @ T(u * a * 0.25, v * a * 0.25, 0))


def round_box(w, h, r, n=6):
    """The outline of a box with round corners, for a neon tube."""
    return [(sx * (w / 2 - r) + r * math.cos(a), sz * (h / 2 - r) + r * math.sin(a)) for (sx, sz), a0 in zip(((1, 1), (-1, 1), (-1, -1), (1, -1)), (0, HALF, math.pi, 3 * HALF)) for a in [a0 + HALF * i / n for i in range(n + 1)]]


def neon_cards(s, q, k=1.0, colours=("28e0d8", "b040ff", "ff3a9a"), power=70, back="1c1a24"):
    """Three cards fanned, in tubes, on a wall."""
    for i, c in enumerate(colours):
        e = q @ T((i - 1) * 0.42 * k, -0.06 - 0.035 * i, 0.05 * k * (1 - abs(i - 1))) @ RY((i - 1) * 0.30)
        for w, h, r, st in ((0.74, 1.06, 0.10, 3.0), (0.56, 0.42, 0.04, 1.6)):
            s.neon(c, [e @ Vector((x * k, 0, (z + (0.18 if h < 1 else 0)) * k)) for x, z in round_box(w, h, r)], (0.020 if h > 1 else 0.010) * k ** 0.5, st, close=True, holder=False)
        if h:
            slab(s, S("plates", back), e, 0.80 * k, 0.012, 1.12 * k, (0, 0.022, 0))
        p = e @ Vector((0, -0.55, 0))
        s.lamp(p.x, p.y, p.z, c, power / len(colours), 0.3, 0)
