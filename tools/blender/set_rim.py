# What crowds round the board in the filmed arenas (render_arena.py): on top of what set_places.py, set_dress.py and
# set_table.py put there, each place's own big shapes (walls painted over, banks of rock, table rails, tanks, trees) and
# the hundred small things between them. A camera only ever sees it from the one side, so it can be as thick as it likes.
# Nothing goes where the cards lie (set_table.side says how far out they reach).
import math

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

from make_sets import Glow, RX, RY, RZ, S, T, TAU, paint
from set_dress import (HALF, angel, bags, bottle, cable, cans, cartons, cloth, figure, fish, folk, fusebox, grass, grid, leaves, pallet, paper, poster,
                       screen, shop_door, shopfront, slab, spots, tarp, text, tyres, vent, watcher, wreck, FONTS)
import set_table as st

RIM = {}


def own(fn):
    RIM[fn.__name__] = fn
    return fn


def r_(s, a, b):
    return s.r.uniform(a, b)


# ── Made more than once ──────────────────────────────────────────────────────

def outline(word, size, fat, deep):
    """Letters as a mesh, fatter by `fat`."""
    import os
    c = bpy.data.curves.new("w", "FONT")
    c.font = bpy.data.fonts.load(os.path.join(FONTS, "BarlowCondensed-Bold.ttf"), check_existing=True)
    c.body, c.size, c.align_x, c.align_y, c.resolution_u, c.offset, c.extrude = word, size, "CENTER", "CENTER", 3, fat, deep
    o = bpy.data.objects.new("w", c)
    bpy.context.collection.objects.link(o)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    wide = o.dimensions.x
    bpy.data.objects.remove(o)
    bpy.data.curves.remove(c)
    return me, wide


def tag(s, q, word, size, face, line="101014", back=None, seed=0):
    """A name sprayed up, facing q's -Y: every letter at its own slant, black round them, a cloud of colour behind, drips."""
    import random
    r = random.Random(seed)
    letters = []
    x = 0.0
    for ch in word:
        k = r.uniform(0.9, 1.25)
        me, w = outline(ch, size * k, 0.0, 0.0)
        bpy.data.meshes.remove(me)
        letters.append((ch, k, x + w / 2, r.uniform(-0.22, 0.22), r.uniform(-0.08, 0.08) * size))
        x += w * 0.94 + size * 0.02
    for fat, m, y in ((0.13, S("plaster", back) if back else None, 0.006), (0.05, S("plaster", line), 0.012), (0.0, S("plaster", face), 0.018)):
        if m is None:
            continue
        for i, (ch, k, px, a, dz) in enumerate(letters):
            me, _ = outline(ch, size * k, fat * size, 0.001)
            me.transform(q @ T(px - x / 2, -y - 0.0006 * i, dz) @ RY(a) @ RX(HALF) @ Matrix((((1, 0.18, 0, 0)), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))))
            s.mesh(m).from_mesh(me)
            bpy.data.meshes.remove(me)
    for i in range(int(len(word) * 1.5)):
        px, l = r.uniform(-x / 2, x / 2), r.uniform(0.1, 0.5) * size
        slab(s, S("plaster", r.choice([line, face])), q, 0.012, 0.002, l, (px, -0.02, -size * 0.3 - l / 2))


def splash(s, q, tint, k, seed=0, n=7):
    """Paint thrown at a wall."""
    import random
    r = random.Random(seed)
    m = S("plaster", tint)
    for i in range(n):
        a, d = r.uniform(0, TAU), k * r.uniform(0, 1) if i else 0
        rr = k * (r.uniform(0.05, 0.25) if i else 0.6)
        b = s.mesh(m)
        pts = [b.verts.new(q @ Vector((d * math.cos(a) + rr * (1 + 0.35 * noise.noise(Vector((math.cos(t) * 2 + seed, math.sin(t) * 2, i)))) * math.cos(t), -0.004, d * math.sin(a) + rr * (1 + 0.35 * noise.noise(Vector((math.cos(t) * 2, math.sin(t) * 2 + seed, i)))) * math.sin(t)))) for t in [TAU * j / 22 for j in range(22)]]
        b.faces.new(pts)


def bush(s, x, y, z, r, tints, n=220, size=0.06, flat=0.8, dense=0.55, kind="grass"):
    """A cloud of leaves or blossom."""
    ms = [s.mesh(S(kind, t)) for t in tints]
    c = Vector((x, y, z))
    for _ in range(n):
        d = Vector((s.r.gauss(0, 1), s.r.gauss(0, 1), s.r.gauss(0, 1))).normalized()
        k = 1 + 0.45 * noise.noise(d * 2.2 + c)
        p = c + Vector((d.x, d.y, d.z * flat)) * r * k * s.r.uniform(dense, 1.0)
        nn = (d + Vector((r_(s, -0.5, 0.5), r_(s, -0.5, 0.5), r_(s, 0.0, 0.7)))).normalized()
        u = nn.orthogonal().normalized() * size * r_(s, 0.6, 1.4)
        u.rotate(Matrix.Rotation(r_(s, 0, TAU), 3, nn))
        w = nn.cross(u) * r_(s, 0.45, 0.75)
        b = s.r.choice(ms)
        b.faces.new([b.verts.new(p + v) for v in (u, w * 0.8 + nn * size * 0.2, -u, -w * 0.8 + nn * size * 0.2)])


def carpet(s, tints, n, x0, y0, x1, y1, size, z=0.01, kind="grass", no=None):
    """Small leaves all over the ground, lying every way."""
    ms = [s.mesh(S(kind, t)) for t in tints]
    for _ in range(n):
        x, y = r_(s, x0, x1), r_(s, y0, y1)
        if no and no(x, y):
            continue
        # (each patch mostly the one colour)
        i = int((noise.noise(Vector((x * 0.55, y * 0.55, 4))) * 0.9 + 0.5 + s.r.gauss(0, 0.16)) * len(ms))
        b = ms[max(0, min(len(ms) - 1, i))]
        k = size * r_(s, 0.5, 1.5)
        q = T(x, y, z + r_(s, 0, 0.05)) @ RZ(r_(s, 0, TAU)) @ RX(s.r.gauss(0, 0.45)) @ RY(s.r.gauss(0, 0.3))
        b.faces.new([b.verts.new(q @ Vector(p)) for p in ((-k, 0, 0), (-k * 0.2, -k * 0.55, 0), (k, 0, 0), (-k * 0.2, k * 0.55, 0))])


def boulder(s, m, x, y, k, seed, h=0.8, z=None, strata=0.0, rough=0.3):
    s.rock(m, x, y, -0.18 * k if z is None else z, k * r_(s, 0.95, 1.25), k * r_(s, 0.8, 1.05), k * h, seed, rough, 4, r_(s, 0, 3), strata=strata)


def bank(s, m, out=0.35, size=(0.5, 1.0), step=0.5, near=True, rows=3, h=0.8, strata=0.0, far=9.0, more=None):
    """Boulders heaped along both sides (and the near edge), bigger further out. more(s, x, y, k): what sits on each."""
    n = 0
    for row in range(rows):
        k0 = size[0] + (size[1] - size[0]) * row / max(1, rows - 1)
        y = -4.6
        while y < far:
            for sx in (-1, 1):
                k = k0 * r_(s, 0.75, 1.3)
                x = st.side(y, sx) + sx * (out + row * size[1] * 0.8 + r_(s, -0.12, 0.2))
                boulder(s, m, x, y + r_(s, -0.2, 0.2), k, n * 3 + 1, h * (1 + 0.25 * row), strata=strata)
                if more:
                    more(s, x, y, k)
                n += 1
            y += step * k0 * 1.5
        if near:
            x = -6.5
            while x < 5.5:
                k = k0 * r_(s, 0.7, 1.15)
                boulder(s, m, x, -5.05 - row * size[1] * 0.62 + r_(s, -0.1, 0.1), k, n * 3 + 2, h * 0.8, strata=strata)
                if more:
                    more(s, x, -5.05 - row * size[1] * 0.62, k * 0.8)
                n += 1
                x += step * k0 * 1.5


def lantern(s, x, y, z, c, power=70, live=1.8, k=1.0, on=None):
    """A lantern standing (or, on: hung from there)."""
    m = S("plates", "3c3834")
    if on:
        s.tube(m, [on, (x, y, z + 0.44 * k)], 0.012, 5)
    s.turned(m, x, y, z, [(0, 0), (0.13 * k, 0), (0.13 * k, 0.03), (0, 0.03)], 8, None, False)
    s.turned(Glow(c, 2.6), x, y, z + 0.03, [(0.06 * k, 0), (0.09 * k, 0.1 * k), (0.06 * k, 0.24 * k)], 10)
    s.turned(m, x, y, z + 0.26 * k, [(0.15 * k, 0), (0.11 * k, 0.05), (0.03, 0.12 * k), (0, 0.13 * k)], 8, None, False)
    for j in range(4):
        a = TAU * j / 4 + 0.4
        s.tube(m, [(x + 0.11 * k * math.cos(a), y + 0.11 * k * math.sin(a), z), (x + 0.11 * k * math.cos(a), y + 0.11 * k * math.sin(a), z + 0.28 * k)], 0.009, 4)
    s.lamp(x, y, z + 0.5 * k, c, power, 0.08, live, 5)


def line_of(y0, y1, n, sx, out):
    return [(st.side(y0 + (y1 - y0) * i / max(1, n - 1), sx) + sx * out, y0 + (y1 - y0) * i / max(1, n - 1)) for i in range(n)]


def ragged(s, tint, q, w, h, seed=0, folds=3):
    cloth(s, S("canvas", tint), q, w, h, folds, 0.07, 0.75, 0.06, seed, 30, 14)


def tent(s, x, y, turn, w, d, h, tint, wood="6a5444"):
    """A lean-to: poles, a patched sheet sagging between them."""
    q = T(x, y, 0) @ RZ(turn)
    wd = S("planks", wood)
    P = lambda u, v, z: q @ Vector((u, v, z))                                # noqa: E731
    for sx in (-1, 1):
        s.tube(wd, [P(sx * w / 2, -d / 2, 0), P(sx * w / 2, -d / 2, h)], 0.045, 7)
        s.tube(wd, [P(sx * w / 2, d / 2, 0), P(sx * w / 2, d / 2, h * 1.35)], 0.045, 7)
        s.tube(wd, [P(sx * w / 2, -d / 2 - 0.1, h), P(sx * w / 2, d / 2 + 0.1, h * 1.37)], 0.035, 6)
    rows = []
    for j in range(15):
        v = j / 14
        rows.append([P((i / 18 - 0.5) * w * 1.12, (v - 0.5) * d * 1.16, h * (1 + 0.36 * v) - 0.16 * math.sin(i / 18 * math.pi) * math.sin(v * math.pi) + 0.05 * noise.noise(Vector((i * 0.4, j * 0.4, x))) + 0.05) for i in range(19)])
    grid(s, S("canvas", tint), rows)
    ragged(s, tint, q @ T(0, -d / 2 * 1.16, h + 0.05), w * 1.12, 0.32, x)


# ── The city ─────────────────────────────────────────────────────────────────

@own
def alley(s):
    L = lambda y, z, x=-4.945: T(x, y, z) @ RZ(HALF)                          # noqa: E731
    R = lambda y, z, x=4.945: T(x, y, z) @ RZ(-HALF)                          # noqa: E731
    # Both walls painted over, more than once
    for q, w, k, c, b, i in ((L(-3.6, 1.35), "BRAWL", 0.95, "20c8ff", "3c1c78", 1), (L(1.9, 1.2), "KREW", 0.8, "ff3aa8", "1c4a8c", 2), (L(4.6, 1.5), "9TH", 0.9, "ffb020", "a01c4c", 3), (R(-0.5, 1.3), "ROOK", 0.9, "ff40b0", "28308c", 4),
                             (R(3.1, 1.3), "SLUM", 0.8, "40e0c0", "6a1c7c", 5), (R(-3.4, 1.2), "OUT!", 0.85, "50a0ff", "8a1c50", 6), (L(7.6, 1.4), "RIOT", 0.9, "e050ff", "1c5c70", 7)):
        splash(s, q, b, 0.9, i, 12)
        tag(s, q, w, k, c, "0c0c14", b, i)
    for i, (y, z) in enumerate(((-1.9, 1.5), (0.1, 1.9), (0.75, 1.55), (3.2, 2.2), (5.9, 1.6), (-4.9, 1.9))):
        poster(s, L(y, z), 1.0, i + 3)
        poster(s, R(y + 0.4, z + (0.2 if y > -4 else -0.45)), 1.0, i + 20)      # (the last one clear of the sign above it)
    # Tubes of light up the walls, as in every alley worth fighting in
    for x, y, z0, z1, c, p in ((-4.98, -4.4, 0.5, 2.1, "ff40c0", 70), (-4.98, -0.6, 0.5, 2.4, "20c0ff", 90), (-4.98, 3.6, 0.5, 2.6, "3090ff", 90), (4.98, -2.0, 0.5, 2.2, "20c0ff", 90), (4.98, 1.4, 0.5, 2.4, "c040ff", 80), (4.98, 4.4, 0.6, 2.6, "ff40c0", 80)):
        sx = -1 if x < 0 else 1
        slab(s, S("plates", "38383e"), T(x + sx * 0.03, y, (z0 + z1) / 2), 0.06, 0.16, z1 - z0 + 0.24)
        s.tube(Glow(c, 2.8), [(x - sx * 0.05, y, z0), (x - sx * 0.05, y, z1)], 0.035, 8)
        s.lamp(x - sx * 0.7, y, 1.0, c, p, 0.25, 1.8, 6)
    # Pipes, ducts, cables, boxes
    for y, r, tnt in ((-2.7, 0.07, "6a5a50"), (-2.5, 0.04, "8a8a90"), (2.7, 0.05, "6a6a70"), (6.4, 0.08, "6a5a50")):
        s.pipe(S("plates", tnt), [(-4.9, y, 0.1), (-4.9, y, 8)], r)
        s.pipe(S("plates", tnt), [(4.9, y + 1.0, 0.1), (4.9, y + 1.0, 8)], r)
    for z in (2.75, 2.95):
        s.pipe(S("plates", "5c5450"), [(-4.92, -8, z), (-4.92, 12, z)], 0.05)
        s.pipe(S("plates", "5c5450"), [(4.92, -8, z + 0.3), (4.92, 12, z + 0.3)], 0.05)
    for y in (-0.2, 5.2):
        fusebox(s, L(y, 1.5), 0.9)
        fusebox(s, R(y + 2.6, 1.5), 0.9)
    vent(s, L(-2.0, 0.75), 0.7, 0.5)
    vent(s, R(2.2, 0.7), 0.8, 0.5)
    for i in range(5):
        cable(s, [(-4.9, -5 + 2.6 * i, 3.3), (-4.86, -4 + 2.6 * i, 2.9), (-4.9, -2.8 + 2.6 * i, 3.4)], 0.018)
        cable(s, [(4.9, -4 + 2.6 * i, 3.5), (4.86, -3 + 2.6 * i, 3.0), (4.9, -1.8 + 2.6 * i, 3.6)], 0.018)
    # A skip, its lid up; rubbish that never made it in
    gm = S("plates", "3c6a58")
    q = T(-4.35, 6.2, 0.13)
    for a in ((0, -0.8, 1.2, 0.05, 1.0), (0, 0.8, 1.2, 0.05, 1.0), (-0.6, 0, 0.05, 1.6, 1.15), (0.6, 0, 0.05, 1.6, 0.9)):
        slab(s, gm, q, a[2], a[3], a[4], (a[0], a[1], 0.12 + a[4] / 2))
    slab(s, gm, q @ T(-0.62, 0, 1.25) @ RY(-1.0), 0.04, 1.6, 1.0, (0, 0, 0.5))
    bags(s, [(-3.6, 5.3), (-3.5, 6.0), (-4.2, 4.6), (4.4, 2.6), (4.6, 3.1), (4.3, -1.6), (-4.5, -4.0), (3.9, 5.6)])
    cartons(s, [(-4.6, 1.5), (-4.3, 1.9), (4.6, 4.6), (4.2, 5.0), (-3.9, 5.2)])
    pallet(s, 4.72, 3.9, 0.13, 1.2)
    paper(s, spots(s, 60, -5, -6, 5, 11, lambda x, y: abs(x) < 3.4))
    cans(s, spots(s, 40, -5, -6, 5, 11, lambda x, y: abs(x) < 3.3))
    for i in range(18):
        x, y = s.r.choice((-1, 1)) * r_(s, 3.7, 4.9), r_(s, -5, 9)
        bottle(s, x, y, 0.13, s.r.choice(["2c5030", "6a3a14", "30406a"]), s.r.random() < 0.6)
    # The gully down each side, its grates
    for sx in (-1, 1):
        for y in (-1.6, 2.4, 6.2):
            slab(s, S("plates", "2c2c30"), T(sx * 3.3, y, 0.012), 0.42, 0.7, 0.02)
            for i in range(7):
                slab(s, S("plates", "6c6c70"), T(sx * 3.3, y - 0.27 + 0.09 * i, 0.03), 0.4, 0.035, 0.02)
    s.touch("steam", -3.3, 2.4, 0.05, 0.6)
    s.touch("steam", 3.3, -1.6, 0.05, 0.6)


@own
def rooftop(s):
    sg = S("plates", "5c5c68")
    # A hoarding's edge over the right-hand parapet, letters of light; ducts; tanks; aerials
    for y, z, w, c, t in ((3.0, 2.3, "BRAWL", "ff30b0", 0.95), (0.4, 1.7, "24H", "30d0ff", 0.7), (6.0, 2.7, "NOODLES", "b060ff", 0.7)):
        q = T(8.4, y, z) @ RZ(-HALF)
        slab(s, S("plates", "202028"), q, 2.6, 0.12, 1.2, (0, 0.08, 0))
        for e in (-1, 1):
            s.tube(sg, [q @ Vector((e, 0.2, -0.6)), q @ Vector((e, 0.2, -z))], 0.05, 6)
        text(s, Glow(c, 3.0), w, q, t, 0.03, 2.3, 0.02)
        s.lamp(7.4, y, z - 0.6, c, 200, 0.5, 2.4, 8)
    for x, y, w, d, h, t in ((-7.0, 3.4, 1.1, 0.9, 0.8, 0.1), (6.9, -0.6, 1.2, 1.0, 0.85, -0.1), (-6.7, -1.8, 1.0, 1.0, 0.7, 0.2), (5.2, 6.9, 1.6, 0.9, 0.9, 0.0), (-2.6, 7.3, 1.4, 0.8, 0.8, 0.05), (6.6, 1.2, 0.9, 0.9, 0.7, 0.3)):
        s.box(sg, x, y, 0.08, w, d, h, t, 0.03)                                # plant: louvres, a fan behind its guard
        q = T(x, y, 0.08) @ RZ(t)
        for i in range(int(h / 0.09)):
            slab(s, S("plates", "34343c"), q @ T(0, -d / 2 - 0.01, 0.06 + 0.09 * i) @ RX(0.5), w * 0.86, 0.05, 0.008)
        s.ring(S("plates", "303038"), x, y, h + 0.1, min(w, d) * 0.4, 0.03, RX(HALF), 26)
        for i in range(5):
            s.ring(S("plates", "8c8c94"), x, y, h + 0.12, min(w, d) * 0.08 * i + 0.03, 0.008, RX(HALF), 22)
        for i in range(6):
            slab(s, S("plates", "44444c"), q @ T(0, 0, h + 0.02) @ RZ(TAU * i / 6) @ RX(0.4), min(w, d) * 0.36, 0.12, 0.01, (min(w, d) * 0.19, 0, 0))
    m = S("corrugated", "7c7c88")
    for pts in ([(-7.4, -4.4, 0.35), (-5.6, -4.6, 0.35), (-5.4, -2.4, 0.35), (-7.6, -2.0, 0.35)], [(7.6, 4.0, 0.35), (6.4, 4.2, 0.35), (6.2, 7.6, 0.35)], [(-7.6, 1.8, 0.3), (-6.0, 1.6, 0.3), (-5.9, 3.2, 0.3)]):
        s.tube(m, pts, 0.24, 14, 26)
        for p in pts:
            s.ring(sg, *p, 0.26, 0.03, RZ(0.4), 18)
    for i in range(9):
        cable(s, [(r_(s, -7.5, -5), r_(s, -5, 7), 0.03), (r_(s, -6, -4.8), r_(s, -5, 7), 0.02), (r_(s, -7.5, -5.4), r_(s, -5, 7), 0.03)], 0.02)
        cable(s, [(r_(s, 5, 7.5), r_(s, -2, 7), 0.03), (r_(s, 5, 6), r_(s, -2, 7), 0.02), (r_(s, 5.4, 7.5), r_(s, -2, 7), 0.03)], 0.02)
    for x, y, c in ((-7.75, -1.0, "ff30b0"), (-7.75, 3.0, "30a0ff"), (7.75, 2.0, "b040ff"), (-7.75, -4.2, "30d0ff")):      # light under the coping
        s.tube(Glow(c, 2.6), [(x, y - 0.9, 0.62), (x, y + 0.9, 0.62)], 0.03, 7)
        s.lamp(x * 0.92, y, 0.6, c, 110, 0.3, 2.0, 6)
    splash(s, T(-7.62, 0.8, 0.4) @ RZ(HALF), "8c1c60", 0.35, 3)
    paper(s, spots(s, 34, -7.6, -6, 7.6, 7.6, lambda x, y: math.hypot(x / 5, (y - 1) / 5) < 1))
    s.rubble(S("rock", "7c7c8c"), -7.6, -6, 7.6, 7.6, 260, 0.02, 0.06)


@own
def crossroads(s):
    # Tram lines and years of patches; the corners' shops push out their light, their tables, their rubbish
    st_, dk = S("plates", "8c8c94"), S("asphalt", "5c5c64")
    for i in range(16):
        x, y = s.r.choice((-1, 1)) * r_(s, 4.8, 9), r_(s, -5.5, 9)
        slab(s, dk, T(x, y, 0.006) @ RZ(r_(s, -0.2, 0.2)), r_(s, 0.6, 1.8), r_(s, 0.5, 1.5), 0.008)
    for sx, col, w, c2 in ((-1, "ff3050", "BAR", "8c1c40"), (1, "ffa030", "PIZZA", "8c4c1c")):
        for y, k in ((8.2, 1.0),):
            q = T(sx * 7.6, y, 0) @ RZ(0)
            slab(s, S("brick", "8c7468"), q, 4.4, 0.4, 3.4, (0, 0.6, 1.7))
            slab(s, S("canvas", c2), q @ T(0, 0.1, 2.2) @ RX(-0.5), 4.0, 1.1, 0.04)
            for u, wide in ((-1.28, 1.5), (1.36, 1.3)):
                shopfront(s, q @ T(u, 0.4, 0.42), wide, 1.55, "bottles" if sx < 0 else "pies", 0.30)
            shop_door(s, q @ T(0.08, 0.4, 0.02), 0.84, 1.98, "6c2028" if sx < 0 else "2c5c3c")
            slab(s, S("concrete", "8c8c94"), q, 1.2, 0.5, 0.10, (0.08, 0.12, 0.05))
            text(s, Glow(col, 3.2), w, q @ T(0, 0.34, 2.85), 0.75, 0.03, 3.0, 0.02)
            s.lamp(sx * 7.0, y - 1.4, 1.8, col, 300, 0.5, 2.4, 8)
        for i in range(3):                                                   # stools and a table out in the wet
            x, y = sx * (6.6 + 0.9 * i), 5.9 + 0.5 * (i % 2)
            s.turned(st_, x, y, 0, [(0.2, 0), (0.03, 0.05), (0.03, 0.62), (0.3, 0.64), (0.3, 0.67), (0, 0.67)], 18)
            for a in (0.4, 2.4, 4.6):
                s.turned(S("plaster", "a02430"), x + 0.5 * math.cos(a), y + 0.45 * math.sin(a), 0, [(0.12, 0), (0.1, 0.4), (0.15, 0.42), (0, 0.44)], 12)
    for x, y, a in ((-8.6, 2.0, 0.1), (8.0, 1.2, -0.1), (-7.4, -1.6, 0.2)):  # cabinets, painted
        s.box(S("plates", "5c6a70"), x, y, 0, 0.8, 0.5, 1.25, a, 0.03)
        tag(s, T(x, y - 0.26, 0.7) @ RZ(a), s.r.choice(["ZED", "KO", "7X"]), 0.5, s.r.choice(["ff40a0", "40d0ff"]), "101014", None, int(x * 9))
    for x, y, c in ((-6.6, 3.6, "ff3050"), (6.6, 3.8, "ff9030"), (-6.1, -1.0, "a040ff"), (6.2, -1.0, "3090ff")):      # kerbs with light along them, clear of the ring and the bikes
        for k in range(4):
            s.box(S("concrete", "8c8c94"), x, y + 0.9 * (k - 1.5), 0, 0.3, 0.86, 0.17, 0, 0.03)
        s.tube(Glow(c, 2.6), [(x, y - 1.7, 0.2), (x, y + 1.7, 0.2)], 0.022, 6)
        s.lamp(x * 0.95, y, 0.8, c, 260, 0.3, 1.8, 5)
    for x, y in ((-5.7, 6.4), (5.9, 6.6)):                                   # traffic lights, leaning in
        s.tube(S("plates", "38383e"), [(x, y, 0), (x, y, 2.9), (x * 0.86, y, 3.2)], 0.06, 8)
        s.box(S("plates", "28282c"), x * 0.84, y, 2.5, 0.26, 0.22, 0.75, 0, 0.03)
        for j, c in enumerate(("40ff80", "402c10", "401010") if x < 0 else ("103018", "402c10", "ff3020")):
            s.turned(Glow(c, 3.0 if c in ("40ff80", "ff3020") else 0.2), x * 0.84, y - 0.13, 2.62 + 0.23 * j, [(0, 0), (0.08, 0), (0.08, 0.02)], 14, RX(HALF))
    paper(s, spots(s, 70, -9.5, -6, 8.5, 9, lambda x, y: math.hypot(x / 5.2, (y - 1) / 4.8) < 1))
    cans(s, spots(s, 40, -9.5, -6, 8.5, 9, lambda x, y: math.hypot(x / 5, (y - 1) / 4.6) < 1))
    s.rubble(S("asphalt", "7c7c84"), -9, -6, 9, 9, 300, 0.02, 0.07)


def gunship(s, q, tint="66744a", star="d8d4b8"):
    """A helicopter set down with its side door open: its nose is to q's -Y."""
    body, dark, st_, gl = S("plates", tint), S("canvas", "101410"), S("plates", "4c5444"), paint("Window|0c1620")
    P = lambda x, y, z: q @ Vector((x, y, z))                                # noqa: E731
    cuts = [(-2.75, 0.16, 0.98, 1.18), (-2.6, 0.42, 0.78, 1.42), (-2.25, 0.72, 0.62, 1.72), (-1.75, 0.92, 0.55, 2.04), (-1.2, 1.02, 0.52, 2.26), (-0.6, 1.06, 0.50, 2.36), (0.1, 1.06, 0.50, 2.40),
            (0.8, 1.04, 0.52, 2.40), (1.4, 0.92, 0.66, 2.36), (1.9, 0.68, 0.98, 2.26), (2.4, 0.42, 1.30, 2.14), (3.2, 0.30, 1.46, 2.06), (4.4, 0.22, 1.62, 2.02), (5.7, 0.14, 1.78, 2.02)]
    n, rows = 28, []
    fine_ = []
    for (a, b_) in zip(cuts, cuts[1:]):
        for j in range(4):
            fine_.append([a[i] + (b_[i] - a[i]) * j / 4 for i in range(4)])
    fine_.append(list(cuts[-1]))
    for y, w, lo, hi in fine_:
        mid, h = (lo + hi) / 2, (hi - lo) / 2
        ring = []
        for i in range(n):
            t = TAU * i / n
            c, d = math.cos(t), math.sin(t)
            ring.append(P(w * math.copysign(abs(c) ** 0.62, c), y, mid + h * math.copysign(abs(d) ** 0.62, d)))
        rows.append(ring)
    parts = {}
    for (y, *_), a, c in zip(fine_, rows, rows[1:]):
        for i in range(n):
            t = TAU * (i + 0.5) / n
            up, out_ = math.sin(t), abs(math.cos(t))
            m = body
            if -2.45 < y < -1.15 and up > 0.10 and not (abs(math.cos(t)) < 0.12):
                m = gl                                                       # the screen, a bar down its middle
            elif -1.0 <= y < -0.45 and 0.05 < up < 0.85 and out_ > 0.5:
                m = gl
            elif -0.30 < y < 1.1 and -0.75 < up < 0.80 and out_ > 0.5:
                m = dark                                                     # the open door
            parts.setdefault(m, []).append((a[i], a[(i + 1) % n], c[(i + 1) % n], c[i]))
    for m, faces in parts.items():
        b = bmesh.new()
        for fc in faces:
            b.faces.new([b.verts.new(p) for p in fc])
        bmesh.ops.remove_doubles(b, verts=b.verts, dist=0.0005)
        s.pour(b, m, None, True)
    # Its engine on top, the mast, two blades drooping; the fin and the small rotor on it
    for y0, y1, w, z0, z1 in ((-0.5, 1.5, 0.9, 2.34, 2.78), (1.3, 2.3, 0.6, 2.2, 2.6)):
        slab(s, body, q, w, y1 - y0, z1 - z0, (0, (y0 + y1) / 2, (z0 + z1) / 2))
    for sx in (-1, 1):
        s.tube(S("plates", "3c3834"), [P(sx * 0.32, 1.9, 2.5), P(sx * 0.42, 2.6, 2.62)], 0.15, 12)
        for i in range(6):
            slab(s, dark, q, 0.02, 0.04, 0.26, (sx * 0.455, -0.2 + 0.11 * i, 2.56))
    s.tube(st_, [P(0, 0.2, 2.7), P(0, 0.2, 3.35)], 0.09, 12)
    s.turned(st_, 0, 0, 0, [(0, 0), (0.24, 0), (0.24, 0.10), (0.12, 0.18), (0, 0.18)], 16, q @ T(0, 0.2, 3.22))
    for e in (-1, 1):
        grid(s, S("plates", "3a3e38"), [[q @ T(0, 0.2, 3.34) @ RZ(0.55) @ Vector((e * (0.2 + 4.0 * i / 12), v, -0.26 * (i / 12) ** 2 + 0.02 * v)) for v in (-0.17, 0.17)] for i in range(13)])
        slab(s, S("plaster", "d0a020"), q @ T(0, 0.2, 3.34) @ RZ(0.55), 0.3, 0.35, 0.012, (e * 3.95, 0, -0.235))
    b = bmesh.new()
    pts = [(5.1, 1.95), (5.9, 1.9), (6.35, 3.2), (5.95, 3.25)]
    for sx in (-0.05, 0.05):
        b.faces.new([b.verts.new(P(sx, y, z)) for y, z in (pts if sx > 0 else pts[::-1])])
    s.pour(b, body)
    slab(s, body, q, 1.7, 0.42, 0.06, (0, 4.5, 1.9))
    for k in range(2):
        slab(s, S("plates", "3a3e38"), q @ T(0.16, 6.05, 2.95) @ RX(0.5 + HALF * k), 0.02, 1.35, 0.13)
    s.turned(Glow("ff3020", 3.0), 0, 0, 0, [(0.05, 0), (0.05, 0.06), (0, 0.09)], 10, q @ T(0, 6.15, 3.26))
    for sx, c in ((-1, "ff3020"), (1, "40ff60")):
        s.turned(Glow(c, 3.0), 0, 0, 0, [(0.045, 0), (0.045, 0.05), (0, 0.08)], 10, q @ T(sx * 1.0, -1.0, 0.9) @ RY(sx * HALF))
        s.tube(st_, [P(sx * 1.15, -2.2, 0.28), P(sx * 1.15, -1.9, 0.06), P(sx * 1.15, 1.6, 0.06)], 0.05, 9)      # skids
        for y in (-1.1, 0.9):
            s.tube(st_, [P(sx * 1.15, y, 0.06), P(sx * 0.95, y, 0.35), P(sx * 0.5, y, 0.62)], 0.045, 8)
        s.tube(st_, [P(sx * 1.02, 1.05, 1.0), P(sx * 1.35, 1.0, 1.15)], 0.04, 7)                                   # a gun at the door
        s.tube(dark, [P(sx * 1.25, 1.25, 1.18), P(sx * 1.55, 0.2, 1.10)], 0.035, 8)
        slab(s, S("canvas", "8c6c48"), q, 0.10, 0.9, 0.36, (sx * 0.62, 0.45, 1.0))                                 # seats in there
    for i in range(3):                                                       # what's painted on it
        slab(s, S("plaster", star), q @ T(-0.262, 4.0, 1.83) @ RX(TAU * i / 6), 0.012, 0.44, 0.10)
    text(s, S("plaster", star), "707", q @ T(-0.36, 2.95, 1.76) @ RZ(-HALF), 0.34, 0.01)
    p = P(0, -3.6, 1.3)
    s.turned(Glow("ffe8b0", 3.2), 0, 0, 0, [(0, 0), (0.12, 0), (0.13, -0.05)], 16, q @ T(0, -2.62, 0.74) @ RX(HALF + 0.5))
    s.lamp(p.x, p.y, p.z, "ffe0a8", 170, 0.2, 0)
    p = P(0, 0.4, 1.9)
    s.lamp(p.x, p.y, p.z, "ff5038", 40, 0.15, 0)


@own
def base(s):
    gunship(s, T(7.6, 7.5, 0) @ RZ(-0.80))
    od, st_, blk = S("plates", "6c7850"), S("plates", "5c6450"), S("canvas", "141612")
    # Wire on posts down both sides, floodlights at the corners, light sticks thrown about
    for sx in (-1, 1):
        pts = line_of(-3.4, 8.2, 7, sx, 0.95)
        for i, (x, y) in enumerate(pts):
            s.tube(st_, [(x, y, 0), (x, y, 1.7), (x + sx * 0.25, y, 1.95)], 0.035, 7)
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            a, b = Vector((x0, y0, 0)), Vector((x1, y1, 0))
            for z in (0.06, 1.66):
                s.tube(st_, [a + Vector((0, 0, z)), b + Vector((0, 0, z))], 0.02, 6)
            for i in range(-9, 18):
                for g in (0, 1):                                              # (chain link)
                    p0, p1 = (i / 18, 0.06), (i / 18 + 0.5, 1.66)
                    lo, hi = max(0, -p0[0] / 0.5), min(1, (1 - p0[0]) / 0.5)
                    if hi <= lo:
                        continue
                    e = [a.lerp(b, p0[0] + 0.5 * t) + Vector((0, 0, (0.06 + 1.6 * t) if g else (1.66 - 1.6 * t))) for t in (lo, hi)]
                    s.tube(st_, e, 0.005, 3)
            m = (a + b) / 2
            for k in range(16):
                t = k / 16
                s.ring(S("plates", "9c9c90"), *(a.lerp(b, t) + Vector((sx * 0.2, 0, 1.98))), 0.17, 0.007, RZ(math.atan2(b.y - a.y, b.x - a.x) + HALF) @ RX(0.2), 12)
    for x, y, a in ((-6.2, -3.7, 0.7), (5.3, -3.2, 2.5), (-8.2, 7.4, -0.7), (8.3, 7.2, -2.4)):
        s.tube(st_, [(x, y, 0), (x, y, 2.3)], 0.06, 8)
        for k in range(3):
            t = TAU * k / 3
            s.tube(st_, [(x, y, 0.9), (x + 0.55 * math.cos(t), y + 0.55 * math.sin(t), 0)], 0.03, 6)
        q = T(x, y, 2.3) @ RZ(a)
        slab(s, blk, q, 0.1, 0.72, 0.72, (0.02, 0, 0))
        for u in (-0.17, 0.17):
            for v in (-0.17, 0.17):
                s.turned(Glow("ffd890", 3.4), 0, 0, 0, [(0, 0), (0.13, 0), (0.14, -0.03)], 18, q @ T(0.08, u, v) @ RY(HALF))
        d = Vector((math.cos(a), math.sin(a), 0)) * 0.9
        s.lamp(x + d.x, y + d.y, 1.8, "ffc878", 330, 0.15, 2.4, 9)
    for i in range(26):
        x, y = s.r.choice(line_of(-4.4, 8, 24, s.r.choice((-1, 1)), r_(s, 0.2, 2.4)))
        t = r_(s, 0, TAU)
        s.tube(Glow("80ff30", 2.6), [(x, y, 0.03), (x + 0.2 * math.cos(t), y + 0.2 * math.sin(t), 0.03)], 0.02, 6)
        if i % 3 == 0:
            s.lamp(x, y, 0.35, "80ff30", 34, 0.1, 1.2, 4)
    # A truck nosed in at the far corner, tents under netting, a radio set, men on watch
    q = T(-8.9, 6.4, 0) @ RZ(-0.7)
    slab(s, od, q, 1.9, 2.6, 0.9, (0, 0.8, 0.95))
    slab(s, od, q, 1.8, 1.2, 0.5, (0, -1.0, 0.75))
    slab(s, od, q, 1.7, 0.1, 0.55, (0, -0.42, 1.65))
    slab(s, paint("Glass|202c30"), q, 1.5, 0.05, 0.42, (0, -0.49, 1.66))
    slab(s, blk, q, 1.5, 0.06, 0.34, (0, -1.62, 0.8))
    for i in range(7):
        slab(s, od, q, 0.05, 0.05, 0.34, (-0.55 + 0.18 * i, -1.65, 0.8))
    for sx in (-1, 1):
        s.turned(Glow("ffd890", 3.2), 0, 0, 0, [(0, 0), (0.12, 0), (0.12, 0.03)], 16, q @ T(sx * 0.68, -1.62, 0.95) @ RX(HALF))
        for yy in (-1.0, 1.3):
            s.ring(blk, *(q @ Vector((sx * 0.92, yy, 0.42))), 0.32, 0.14, q.to_3x3().to_4x4() @ RZ(HALF), 24)
    s.lamp(*(q @ Vector((0, -2.6, 0.9))), "ffd890", 160, 0.2, 2.0, 7)
    for x, y, a, k in ((-8.4, 2.6, 1.3, 1.0), (8.6, 3.2, -1.4, 1.1), (8.0, -0.6, -1.5, 0.9)):
        tent(s, x, y, a, 2.4 * k, 2.0 * k, 1.3 * k, s.r.choice(["5c6840", "66704a", "545e40"]), "5c5c48")
        carpet(s, ["5c6c38", "6c7844", "4c5830"], 260, x - 1.3, y - 1.2, x + 1.3, y + 1.2, 0.09, 1.55 * k)
    mats = {"skin": S("plaster", "8c6248"), "top": S("canvas", "4c5838"), "legs": S("canvas", "4a5034"), "shoes": blk, "hair": S("plates", "4c5838")}
    for x, y, a in ((-7.6, 4.4, 0.9), (7.9, 5.2, -1.0), (-7.2, -0.6, 1.4), (6.9, 0.6, -1.5), (-3.2, 8.6, 0.1), (4.4, 8.8, -0.2)):
        figure(s, T(x, y, 0) @ RZ(a), mats.get, (0.12, 0.12), 1.15, 0.03)
        g = T(x, y, 1.12) @ RZ(a) @ T(0.02, -0.28, 0) @ RY(0.5)
        slab(s, blk, g, 0.62, 0.05, 0.09)
        slab(s, blk, g, 0.06, 0.05, 0.2, (0.02, 0, -0.12))
    for x, y, a in ((-5.0, 8.3, 0.0), (5.6, 8.2, 0.1)):
        s.box(od, x, y, 0, 1.5, 0.7, 0.8, a, 0.03)
        screen(s, T(x - 0.3, y - 0.1, 1.05) @ RZ(a), 0.6, 0.42, "80ff60", 0)
    st.sacks(s, [(x + r_(s, -0.05, 0.05), y, 0.27 * k) for k in range(3) for x, y in [(-3.8 + 0.6 * i + 0.3 * (k % 2), -5.35) for i in range(0, 13 - k)]], "5c5644")
    s.rubble(S("concrete", "9c9c90"), -9, -6, 9, 9, 260, 0.02, 0.09)
    s.touch("engine", -8.4, 5.6, 0.9, 1.2)


@own
def junkyard(s):
    # The heaps come right in on both sides, squashed flat and stacked; what's fallen off them; oil; a welder's light
    s.ground(S("soil", "b0a090"), -40, -14, 40, 40, -0.2, 0.1, 1.0, 2.0)
    tints = ["8a4030", "50606a", "8a7a40", "5a6a50", "44566c", "94907c", "7a3a30", "3c4854"]
    for i, (x, y, a, n) in enumerate(((-7.0, 2.9, 1.45, 3), (-8.8, 5.6, 1.2, 4), (7.7, 2.6, 1.75, 3), (9.4, 5.4, 1.9, 4), (-6.6, 0.2, 1.62, 2), (6.4, -0.4, 1.5, 2), (-9.6, 0.6, 1.5, 4), (-8.9, -3.4, 1.5, 3))):
        for k in range(n):
            wreck(s, x + r_(s, -0.15, 0.15), y + r_(s, -0.2, 0.2), 0.56 * k, a + r_(s, -0.1, 0.1) + math.pi * (k % 2), tints[(i * 3 + k) % 8], 0.42, i * 9 + k)
    for i in range(70):
        x, y = s.r.choice(line_of(-4.6, 8.4, 40, s.r.choice((-1, 1)), r_(s, 0.1, 1.5)))
        st.i_junk(s, x, y)
    for x, y in ((-5.3, 4.6), (5.8, 1.6), (-5.0, -2.8), (4.9, -3.0), (6.8, 5.8), (-6.4, 6.2)):
        tyres(s, x, y, s.r.randint(2, 4), 0.9)
    m = S("plates", "b08a30")                                                 # the crane's hook, in over the far corner
    s.tube(m, [(9.2, 8.2, 6.5), (6.6, 6.6, 4.2)], 0.16, 4)
    for j in range(8):
        a, b = Vector((9.2, 8.2, 6.5)).lerp(Vector((6.6, 6.6, 4.2)), j / 8), Vector((9.2, 8.2, 6.9)).lerp(Vector((6.6, 6.6, 4.3)), (j + 0.5) / 8)
        s.tube(m, [a, b, Vector((9.2, 8.2, 6.5)).lerp(Vector((6.6, 6.6, 4.2)), (j + 1) / 8)], 0.04, 5)
    for x, y, c, p in ((-6.0, -1.6, "ffb060", 210), (5.6, 3.6, "ffb870", 230), (-6.8, 5.0, "ffc890", 260), (6.0, -2.0, "ff8030", 170), (-5.4, -4.2, "a0c0ff", 140), (3.6, 8.0, "ffc890", 230), (-2.8, 8.0, "a0c0ff", 150)):
        s.lamp(x, y, 1.2, c, p, 0.12, 2.0, 7)
    for x, y in ((-6.0, -1.6), (5.6, 3.6)):                                  # work lights left on
        s.tube(S("plates", "c09020"), [(x, y, 0), (x, y, 1.1)], 0.03, 6)
        s.box(S("plates", "2c2c30"), x, y, 1.0, 0.34, 0.16, 0.26, x, 0.02)
        s.box(Glow("ffe0a0", 3.6), x * 0.985, y - 0.06, 1.03, 0.28, 0.06, 0.2, x, 0)
    s.rubble(S("plates", "9a7a6a"), -9, -6, 9, 9, 420, 0.02, 0.13)
    s.rubble(S("rock", "8c7c6c"), -9, -6, 9, 9, 420, 0.02, 0.08)
    s.touch("sparks", 5.6, 3.6, 1.1, 0.6)
    s.touch("sparks", -6.0, -1.6, 1.1, 0.6)


# ── The water, and the dead ──────────────────────────────────────────────────

@own
def docks(s):
    wd, rp = S("planks", "7c6450"), S("planks", "b89c70")
    s.ground(paint("Water|0c2a34"), -70, -40, 70, 6.4, -0.9, step=3)
    # Piles along the near side with the sea slapping under them, lanterns on every other one; sheds of sailcloth either hand
    for sx in (-1, 1):
        pts = line_of(-3.6, 5.6, 6, sx, 0.75)
        for i, (x, y) in enumerate(pts):
            s.turned(wd, x, y, -0.2, [(0.2, 0), (0.18, 1.2), (0.2, 1.3), (0.14, 1.4), (0, 1.42)], 12, RZ(i))
            for j in range(5):
                s.ring(rp, x, y, 0.72 + 0.05 * j, 0.195, 0.028, RX(HALF), 16)
            if i % 2 == 0:
                lantern(s, x - sx * 0.02, y, 1.22, "ffa040", 120, 2.2)
            else:
                lantern(s, x - sx * 0.34, y, 0.72, "ffa040", 90, 1.6, 0.8, (x, y, 1.24))
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            for z, g in ((0.95, 0.24), (0.8, 0.34)):
                s.cable((x0, y0, z), (x1, y1, z), g, 0.032, rp)
    for x, y, a, w, t in ((-7.8, -1.0, 1.35, 2.4, "a89878"), (-8.2, 4.4, 1.2, 2.6, "7c3028"), (8.4, 5.2, -1.2, 2.6, "a08c6c"), (6.8, -0.8, -1.45, 2.2, "7c3028")):
        tent(s, x, y, a, w, 1.9, 1.35, t)
    for i in range(3):                                                       # a net hung up to dry
        q = T(-6.4 + 0.02 * i, 2.0, 1.75) @ RZ(1.35)
        for k in range(-10, 24):
            for g in (0, 1):
                e = [q @ Vector(((k / 24 + (0.5 * t)) * 2.2 - 1.1, 0.08 * math.sin(k + 3 * t), -(1.3 * t if g else 1.3 - 1.3 * t) - 0.2 * math.sin(math.pi * min(1, max(0, k / 24 + 0.5 * t))))) for t in (0, 0.25, 0.5, 0.75, 1) if 0 <= k / 24 + 0.5 * t <= 1]
                if len(e) > 1 and i == 0:
                    s.tube(S("canvas", "8c8468"), e, 0.006, 3)
    for x, y in ((-6.9, 0.8), (6.6, 1.4), (-7.0, 6.2), (7.2, 3.4), (-6.0, -3.9)):      # the catch, on ice
        s.box(S("planks", "8c7458"), x, y, 0, 1.0, 0.66, 0.3, x, 0.02)
        for j in range(12):
            fish(s, T(x + r_(s, -0.36, 0.36), y + r_(s, -0.2, 0.2), 0.32 + 0.03 * (j % 3)) @ RZ(r_(s, 0, TAU)), 0.36, s.r.choice(["98a4b0", "7c94a0", "b0a898"]))
    st_ = S("planks", "5c4c40")
    for i in range(30):                                                      # boards gone, boards nailed over
        x, y = s.r.choice((-1, 1)) * r_(s, 4.6, 7.8), r_(s, -5, 6)
        s.box(st_ if i % 2 else wd, x, y, 0.0, r_(s, 0.8, 1.8), 0.17, 0.035, r_(s, -0.12, 0.12), 0.006, tilt=r_(s, -0.02, 0.02))
    s.rubble(S("rock", "7c8478"), -8, -6, 8, 6, 160, 0.02, 0.07)
    st.kelp(s, S("grass", "4c7058"), Vector((-4.7, -4.4, 0.02)), 0.9)
    st.kelp(s, S("grass", "4c7058"), Vector((5.2, 3.6, 0.02)), 1.1)


@own
def crypt(s):
    ir, red = S("plates", "3c343c"), "7a1424"
    # Iron rails in their stone sockets, red drapes behind them, a hooded one at each corner, purple fire
    for sx in (-1, 1):
        for i, (x, y) in enumerate(line_of(-3.8, 7.6, 7, sx, 0.8)):
            s.box(S("blocks", "544c5c"), x, y, 0, 0.46, 0.46, 0.8, 0.3 * i, 0.04)
            for k in range(5):
                a = TAU * k / 5
                s.turned(ir, x + 0.16 * math.cos(a), y + 0.16 * math.sin(a), 0.78, [(0.03, 0), (0.025, 0.3), (0.05, 0.34), (0, 0.56)], 6)
            if i % 2 == 0:
                st.light_brazier(s, x, y, 0.85, "b050ff", i)
                s.lamp(x - sx * 0.5, y, 1.5, "a040ff", 170, 0.15, 2.4, 7)
            else:
                st.candles(s, x, y, 5)
                s.lamp(x - sx * 0.4, y, 1.2, "ff6030", 60, 0.1, 1.6, 5)
        for i, (x, y) in enumerate(line_of(-2.4, 7.0, 4, sx, 2.6)):
            q = T(x, y, 3.1) @ RZ(HALF * -sx * -1)
            s.tube(ir, [q @ Vector((-1.2, 0, 0.03)), q @ Vector((1.2, 0, 0.03))], 0.04, 7)
            ragged(s, red if i % 2 else "5a1030", q, 2.2, 2.6, i * 3 + sx, 5)
            s.lamp(x + sx * 0.1 - sx * 0.7, y, 1.4, "ff2838", 70, 0.4, 1.6, 6)
    for x, y, a in ((-6.2, 6.6, 0.8), (6.2, 6.8, -0.8), (-6.4, -2.2, 1.2), (5.7, -1.8, -1.2)):       # the hooded
        m = S("blocks", "6c6478")
        s.box(m, x, y, 0, 0.8, 0.8, 0.5, a, 0.04)
        q = T(x, y, 0.5) @ RZ(a)
        rows = []
        for i in range(17):
            t = i / 16
            rows.append([q @ Vector(((0.14 + 0.30 * t ** 0.7) * (1 + 0.10 * t * math.sin(9 * b + 2 * math.sin(3 * b))) * math.cos(b), (0.12 + 0.24 * t ** 0.7) * math.sin(b), 1.55 * (1 - t))) for b in [TAU * j / 40 for j in range(40)]])
        grid(s, m, rows, True, True)
        s.turned(m, 0, 0, 0, [(0.17, -0.12), (0.19, 0.02), (0.15, 0.16), (0.05, 0.26), (0, 0.28)], 20, q @ T(0, 0.0, 1.62) @ RX(0.25))
        s.turned(S("canvas", "08060a"), 0, 0, 0, [(0, 0.02), (0.09, 0.0), (0.11, -0.04)], 16, q @ T(0, -0.14, 1.64) @ RX(HALF))
        for e in (-0.035, 0.035):
            s.box(Glow("ff3040", 3), *(q @ Vector((e, -0.165, 1.66))), 0.018, 0.018, 0.012, a, 0)
    for i in range(26):
        x, y = s.r.choice(line_of(-4.4, 8, 40, s.r.choice((-1, 1)), r_(s, 0.1, 1.8)))
        s.r.choice([st.i_bones, st.i_candles("ffb060"), st.i_candles("ffb060"), st.i_rock("6c6480", 0.2, 0.45)])(s, x, y)
    for sx in (-1, 1):
        for y in (-1.4, 2.6, 5.8):
            st.chain(s, (sx * 4.9, y - 1.6, 2.6), (sx * 4.9, y + 1.0, 2.3), 0.8, ir, 1.5)
    s.rubble(S("blocks", "7c7088"), -8, -6, 8, 9, 260, 0.02, 0.12)


@own
def graveyard(s):
    ir, sn = S("plates", "3c4048"), S("blocks", "8890a0")
    f = st.Floor(s, *st._of(s, "soil", "grass", "cobble"))
    # Gates across the near side; angels; oaks with nothing on them; a tomb with somebody's candles lit in it
    for x in (-1.4, 1.2):
        s.box(sn, x, -5.0, -0.05, 0.44, 0.44, 1.1, 0, 0.04)
        s.box(sn, x, -5.0, 1.05, 0.58, 0.58, 0.1, 0, 0.03)
        lantern(s, x, -5.0, 1.15, "ff9838", 120, 2.0)
    for x, y, a in ((-6.3, 1.4, 1.0), (6.2, 1.2, -1.0), (-5.9, -3.2, 0.9), (7.6, 6.4, -0.8)):
        angel(s, x, y, a, 0.95, "8890a4")
        lantern(s, x + (0.8 if x < 0 else -0.8), y - 0.6, f.z(x, y) + 0.02, "ff9838", 100, 1.8)
    for x, y, h, i in ((-8.0, 3.8, 4.6, 5), (8.6, 3.4, 4.8, 8), (-7.4, -2.0, 3.6, 12), (7.0, -2.6, 3.4, 15), (-9.4, 7.4, 5.0, 21)):
        s.tree(S("planks", "4c443e"), x, y, h, i)
        for k in range(6):
            a = TAU * k / 6 + i
            st.root(s, S("planks", "4c443e"), [(x, y, 0.35), (x + 0.5 * math.cos(a), y + 0.5 * math.sin(a), 0.12), (x + 1.2 * math.cos(a + 0.3), y + 1.2 * math.sin(a + 0.3), 0.03), (x + 1.8 * math.cos(a + 0.1), y + 1.8 * math.sin(a + 0.1), -0.1)], 0.13)
    q = T(5.6, 8.0, 0) @ RZ(-0.5)
    slab(s, sn, q, 2.6, 2.0, 2.2, (0, 0.6, 1.1))
    for e in (-1, 1):
        s.column(sn, *(q @ Vector((e * 1.0, -0.6, 0))).to_2d(), 0.14, 2.2)
        slab(s, sn, q @ T(e * 0.72, -0.1, 2.5) @ RY(e * 0.42), 1.75, 2.8, 0.16, (0, 0, 0))
    for i in range(3):
        slab(s, sn, q, 2.0 - 0.1 * i, 0.4, 0.14, (0, -0.95 - 0.35 * (2 - i), 0.07 + 0.14 * i))
    slab(s, Glow("ff9030", 1.6), q, 0.9, 0.05, 1.5, (0, -0.42, 0.95))
    for i in range(6):
        s.tube(ir, [q @ Vector((-0.4 + 0.16 * i, -0.47, 0.2)), q @ Vector((-0.4 + 0.16 * i, -0.47, 1.7))], 0.018, 5)
    s.lamp(*(q @ Vector((0, -1.8, 1.0))), "ff9030", 300, 0.3, 2.4, 8)
    for i in range(24):
        x, y = s.r.choice(line_of(-4.2, 8.4, 60, s.r.choice((-1, 1)), r_(s, 0.2, 3.4)))
        s.r.choice([st.i_stone(), st.i_stone("848c98"), st.i_candles("ffa040")])(s, x, y)
    for i in range(9):
        x, y = s.r.choice(line_of(-4.0, 8.0, 30, (-1, 1)[i % 2], r_(s, 0.2, 1.2)))
        st.candles(s, x, y, 9, "ffa040")
        s.lamp(x, y, 0.5, "ff9030", 60, 0.1, 1.4, 5)
    # Turf, clover, everything the trees have let go of
    carpet(s, ["46543c", "505c40", "3c4a3c", "5c6048", "44504a"], 15000, -10, -6, 9.5, 9, 0.055, 0.02)
    carpet(s, ["7c4424", "9a5828", "6a3c28", "543428"], 3600, -10, -6, 9.5, 9, 0.06, 0.05, "canvas", lambda x, y: s.r.random() < 1.25 - math.hypot(x / 6.5, (y - 1) / 6))
    grass(s, S("grass", "5c6c50"), [(x, y, f.z(x, y)) for x, y in spots(s, 700, -10, -6, 9.5, 9, lambda x, y: math.hypot(x / 5.2, (y - 1.2) / 4.8) < 1)], 0.24, 9, 0.16)


@own
def clocktower(s):
    br, dk, cu = S("brass", "c8a878"), S("planks", "4a3a30"), S("brass", "a87850")
    # The floor's one plate of brass, turned; a rim to it, bolted; the works crowd in at every corner
    s.turned(paint("Turned|b08a50"), 0, 1.2, 0.015, [(0, 0), (5.35, 0)], 128)
    for r, w, z in ((5.38, 0.10, 0.05), (5.62, 0.05, 0.10), (5.16, 0.03, 0.02)):
        s.ring(br, 0, 1.2, z, r, w, RX(HALF), 160)
    for k in range(48):
        a = TAU * k / 48
        s.turned(br, 5.5 * math.cos(a), 1.2 + 5.5 * math.sin(a), 0.06, [(0.05, 0), (0.045, 0.05), (0, 0.07)], 6, None, False)
    for x, y, z, r, t, v in ((-5.9, -4.3, 0.5, 1.25, 0.25, 0.35), (-7.2, -2.9, 0.9, 0.95, -0.3, -0.46), (4.9, -4.0, 0.5, 1.2, -0.25, -0.35), (6.0, -2.6, 0.9, 0.9, 0.3, 0.46), (-8.2, 6.2, 1.8, 1.9, 0.2, 0.22), (8.0, 6.6, 1.8, 1.9, -0.2, -0.22), (-6.6, 3.0, 0.4, 0.8, 0.1, 0.5), (6.9, 2.6, 0.4, 0.8, -0.1, -0.5)):
        with s.moving("spin", v, x, y, z):
            s.gear(br if r > 1 else cu, 0, 0, 0, r, 0.2, int(r * 20), RX(HALF))
        s.turned(dk, x, y, 0, [(0.4 * r, 0), (0.16, 0.1), (0.12, z)], 16)
        s.turned(br, x, y, z + 0.1, [(0.2 * r, 0), (0.14 * r, 0.1), (0, 0.14)], 20)
    for sx in (-1, 1):                                                       # columns of pipe, gauges on them, lanterns between
        for i, (x, y) in enumerate(line_of(-2.6, 7.6, 6, sx, 0.95)):
            s.pipe(cu, [(x, y, 0), (x, y, 1.2), (x + sx * 0.4, y + 0.1, 1.5), (x + sx * 1.6, y + 0.1, 1.5)], 0.09)
            s.turned(br, x, y, 0, [(0.24, 0), (0.2, 0.08), (0.12, 0.14), (0.11, 0.3)], 18)
            if i % 2 == 0:
                lantern(s, x - sx * 0.05, y, 1.36, "ffa848", 150, 2.2, 1.1)
            else:
                q = T(x - sx * 0.12, y, 0.95) @ RZ(-sx * HALF * -1 + 0.3 * sx)
                s.turned(br, 0, 0, 0, [(0, 0), (0.2, 0), (0.22, 0.05), (0.18, 0.06)], 26, q @ RX(HALF))
                s.turned(S("plaster", "d8ccb0"), 0, 0, 0, [(0, 0.055), (0.18, 0.055)], 24, q @ RX(HALF))
                slab(s, S("plaster", "a02020"), q @ T(0, -0.065, 0) @ RY(r_(s, -1.2, 1.2)), 0.015, 0.006, 0.16, (0, 0, 0.06))
        for (x0, y0), (x1, y1) in zip(line_of(-2.6, 7.6, 6, sx, 0.95), line_of(-2.6, 7.6, 6, sx, 0.95)[1:]):
            s.tube(br, [(x0, y0, 0.55), (x1, y1, 0.55)], 0.05, 9)
            s.tube(cu, [(x0, y0, 0.3), (x1, y1, 0.3)], 0.035, 8)
    q = T(8.4, 3.8, 1.9) @ RZ(-1.15)                                          # a dial the height of a man, waiting to go up
    s.turned(br, 0, 0, 0, [(0, 0.1), (1.55, 0.1), (1.6, 0), (1.45, -0.05)], 60, q @ RX(HALF))
    s.turned(S("plaster", "d8ccac"), 0, 0, 0, [(0, 0.0), (1.45, 0.0)], 60, q @ T(0, -0.02, 0) @ RX(HALF))
    for i, n in enumerate(("XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI")):
        a = TAU * i / 12
        text(s, dk, n, q @ RY(a) @ T(0, -0.05, 1.12), 0.34, 0.01)
    for a, l, w in ((0.7, 1.0, 0.09), (-1.2, 0.7, 0.13)):
        slab(s, dk, q @ T(0, -0.09, 0) @ RY(a), w, 0.02, l, (0, 0, l / 2 - 0.1))
    for x, y in ((-5.4, 7.4), (5.2, 7.6), (-7.4, 0.6), (7.4, 0.2)):          # weights hanging in their chains
        st.chain(s, (x, y, 6), (x, y, 1.9), 0, br, 1.6)
        s.turned(br, x, y, 1.1, [(0, 0), (0.28, 0.05), (0.42, 0.35), (0.36, 0.6), (0.12, 0.78), (0.06, 0.9), (0, 0.92)], 26)
    for i in range(60):
        x, y = s.r.choice(line_of(-4.4, 8.4, 60, s.r.choice((-1, 1)), r_(s, 1.0, 3.0)))
        st.i_gears(s, x, y)
    s.lamp(0, -4.6, 1.6, "ffb050", 120, 0.3, 1.6, 6)
    s.touch("gears", -5.9, -4.3, 0.7, 1.2)
    s.touch("gears", 4.9, -4.0, 0.7, 1.2)


@own
def frozen(s):
    sn, wd = S("snow", "c8d4e4"), S("planks", "6c5440")
    # Snow banked up all round, pines loaded with it, a boat frozen in, lanterns down the fence
    n = 0
    for row, (out, k0) in enumerate(((0.7, 0.8), (1.6, 1.3), (2.9, 2.0))):
        for sx in (-1, 1):
            y = -5.0
            while y < 9.4:
                k = k0 * r_(s, 0.7, 1.3)
                x = st.side(y, sx) + sx * (out + r_(s, -0.2, 0.2))
                s.rock(sn, x, y, -0.35 * k, k * 1.6, k * 1.3, k * (0.62 + 0.18 * row), n * 5 + row, 0.22, 4, r_(s, 0, 3), True)
                n += 1
                y += k0 * 0.75
        x = -7.0
        while x < 6:
            k = k0 * r_(s, 0.6, 1.0)
            s.rock(sn, x, -5.35 - 0.5 * row, -0.35 * k, k * 1.6, k * 1.2, k * 0.6, n * 5, 0.22, 4, x, True)
            n += 1
            x += k0 * 0.8
    for i in range(46):
        sx = (-1, 1)[i % 2]
        x, y = s.r.choice(line_of(-4.8, 9, 60, sx, r_(s, 1.3, 4.2)))
        st.i_pine(s, x, y)
    for i in range(60):
        x, y = s.r.choice(line_of(-4.8, 8.6, 60, s.r.choice((-1, 1)), r_(s, -0.1, 0.7)))
        s.rock(S("ice", "a8c8e0") if i % 3 == 0 else sn, x, y, -0.05, r_(s, 0.1, 0.34), r_(s, 0.1, 0.3), r_(s, 0.08, 0.2), i, 0.3, 3, i, i % 3 != 0)
    for i, (x, y) in enumerate(line_of(-3.8, 7.6, 6, -1, 0.6) + line_of(-3.8, 7.6, 6, 1, 0.6)):
        if i % 2 == 0:
            s.tube(wd, [(x, y, -0.1), (x, y, 1.0)], 0.07, 8)
            s.rock(sn, x, y, 0.95, 0.22, 0.22, 0.14, i, 0.2, 3, 0, True)
            lantern(s, x + (0.24 if x < 0 else -0.24), y, 0.42, "ff9c40", 150, 2.4, 0.95, (x, y, 0.92))
        else:
            lantern(s, x, y, 0.12, "ff9c40", 110, 2.0, 0.9)
    q = T(-5.9, -4.5, 0.1) @ RZ(0.6) @ RX(0.25)                              # the boat
    rows = [[q @ Vector(((t - 0.5) * 3.0, 0.62 * math.sin(math.pi * (0.1 + 0.8 * t)) ** 0.6 * math.sin(a), 0.5 - 0.5 * math.cos(a) ** 0.7 + 0.2 * (2 * t - 1) ** 2)) for a in [-HALF + math.pi * j / 10 for j in range(11)]] for t in [i / 14 for i in range(15)]]
    grid(s, S("planks", "7c6048"), rows)
    for e in (0, 10):
        s.tube(wd, [r[e] for r in rows], 0.035, 6)
    s.box(sn, *(q @ Vector((0, 0, 0.2))), 1.7, 0.6, 0.16, 0.6, 0.06)
    for x, y, a, t in ((-7.9, 7.0, 0.9, "8c7c68"), (8.6, 6.4, -0.9, "7c6c5c")):
        tent(s, x, y, a, 2.6, 2.0, 1.3, t)
        s.rock(sn, x, y, 1.45, 2.5, 1.9, 0.5, 3, 0.15, 4, a, True)
        s.lamp(x * 0.9, y - 1.0, 0.9, "ff9c40", 160, 0.2, 2.0, 6)


# ── Indoors ──────────────────────────────────────────────────────────────────

@own
def casino(s):
    lt, go, wood = S("canvas", "0c0b10"), S("brass", "e0b860"), S("planks", "5c3020")
    # It's a card table, the size of a dance floor: a padded rail round it, brass inside and out, a cup let into it here and there
    line = [Vector((p.x, p.y, 0)) for p in st.track(near=-4.85)]
    nrm = []
    for i, p in enumerate(line):
        d = (line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]).normalized()
        nrm.append(Vector((d.y, -d.x, 0)))                                    # (outward)
    at = lambda o, z: [p + n * o + Vector((0, 0, z)) for p, n in zip(line, nrm)][::3]       # noqa: E731
    grid(s, lt, [[p + n * (0.44 - 0.42 * math.cos(a)) + Vector((0, 0, 0.12 + 0.30 * math.sin(a) + (0.035 * abs(math.sin(i * 0.105)) ** 0.5 - 0.035))) for a in [math.pi * j / 12 for j in range(13)]] for i, (p, n) in enumerate(zip(line, nrm))])
    for o, z, r in ((-0.03, 0.10, 0.055), (0.93, 0.10, 0.06), (-0.10, 0.03, 0.03)):
        s.tube(go, at(o, z), r, 9)
    grid(s, wood, [[p + n * o + Vector((0, 0, z)) for o, z in ((0.95, 0.10), (1.5, 0.08), (1.62, 0.0), (1.62, -0.3))] for p, n in zip(line, nrm)])
    s.tube(go, at(1.62, 0.02), 0.04, 8)
    for i in range(12, len(line) - 6, 33):                                   # cups in the rail
        p = line[i] + nrm[i] * 0.45
        s.turned(go, p.x, p.y, 0.42, [(0.25, -0.03), (0.25, 0.02), (0.2, 0.03), (0.18, -0.02)], 28)
        s.turned(S("canvas", "0a0a0c"), p.x, p.y, 0.41, [(0, 0), (0.19, 0)], 24)
        if i % 2:
            s.turned(paint("Glass|c0c8d0"), p.x, p.y, 0.4, [(0, 0.02), (0.13, 0.02), (0.15, 0.36)], 18)
            s.turned(Glow("c06a18", 0.6, "tank"), p.x, p.y, 0.42, [(0, 0), (0.12, 0), (0.135, 0.16), (0, 0.16)], 18)
    for i in range(0, len(line), 3):                                         # studs
        p = line[i] + nrm[i] * 0.99
        s.turned(go, p.x, p.y, 0.1, [(0.03, 0), (0.025, 0.02), (0, 0.03)], 8)
    # What's been put down on the baize: chips in drifts, hands thrown in, somebody's watch
    for i in range(58):
        sx = s.r.choice((-1, 1))
        x, y = s.r.choice(line_of(-4.3, 8.4, 60, sx, r_(s, -0.75, -0.25))) if i % 3 else (r_(s, -4.4, 3.8), r_(s, -4.55, -4.3))
        if i % 4 == 0:
            st.i_cards(s, x, y)
        else:
            for _ in range(s.r.randint(1, 4)):
                px, py = x + r_(s, -0.3, 0.3), max(-4.62, y + r_(s, -0.3, 0.3))         # (on the baize, not in the rail)
                m, n = s.r.choice(list(st.CHIPS)), s.r.randint(1, 3)
                for j in range(n):
                    st.chip(s, px + 0.012 * math.sin(9 * px + 5 * j), py, 0.03 * j + 0.01, 0.115, 0.03, m, j + 7 * px, j == n - 1)
    # A wheel set into the far corner
    x, y = 7.3, 7.0
    s.turned(S("planks", "4c2418"), x, y, 0, [(2.0, 0), (2.05, 0.4), (1.9, 0.5), (1.7, 0.44), (1.62, 0.3)], 60)
    s.ring(go, x, y, 0.5, 1.94, 0.05, RX(HALF), 60)
    with s.moving("spin", 0.5, x, y, 0.3):
        for i in range(38):
            a0, a1 = TAU * i / 38, TAU * (i + 1) / 38
            m = S("plaster", "1c7a48" if i in (0, 19) else ("a01c28" if i % 2 else "16161a"))
            grid(s, m, [[(rr * math.cos(a), rr * math.sin(a), z) for a in (a0, (a0 + a1) / 2, a1)] for rr, z in ((1.6, 0.02), (1.22, -0.06))], False)
            slab(s, go, RZ(a0), 0.4, 0.012, 0.05, (1.4, 0, 0))
        s.turned(S("planks", "7c4028"), 0, 0, -0.06, [(1.22, 0), (0.5, 0.1), (0.2, 0.2)], 50)
        s.turned(go, 0, 0, 0.1, [(0.22, 0), (0.12, 0.1), (0.08, 0.35), (0.16, 0.42), (0, 0.5)], 24)
        for k in range(4):
            s.tube(go, [(0, 0, 0.34), (0.5 * math.cos(HALF * k), 0.5 * math.sin(HALF * k), 0.34)], 0.03, 7)
        s.turned(S("plaster", "f0f0f0"), 1.45, 0.2, 0.02, [(0, 0), (0.05, 0.05), (0, 0.1)], 12)
    s.lamp(6.2, 5.6, 2.2, "ffd080", 260, 0.3, 2.2, 7)
    s.touch("roulette", x, y, 0.4, 1.6)
    s.touch("coins", -5.2, 4.0, 0.1, 0.9)


@own
def pit(s):
    st_ = S("plates", "6c6864")
    # The crowd's right up against the wire; lamps hung at the corners, swinging
    for sx in (-1, 1):
        for row in range(3):
            for i in range(13):
                y = -4.4 + 1.05 * i + r_(s, -0.2, 0.2)
                x = max(st.side(y, 1), 5.6) + 0.6 if sx > 0 else min(st.side(y, -1), -5.6) - 0.6
                if s.r.random() < 0.9:
                    watcher(s, x + sx * (0.7 + 0.85 * row) + r_(s, -0.15, 0.15), y, 0.0 + 0.42 * row)
            slab(s, S("planks", "6a5440"), T(sx * (7.6 + 0.85 * row), 2, 0.2 + 0.42 * row - 0.42), 0.85, 16, 0.42) if row else None
    for x, y in ((-5.4, -3.6), (4.7, -3.5), (-6.2, 6.9), (6.2, 7.0)):
        s.tube(S("canvas", "18181a"), [(x, y, 7), (x, y, 2.9)], 0.02, 5)
        s.turned(S("plates", "2c2a2a"), x, y, 2.3, [(0.52, 0), (0.5, 0.05), (0.3, 0.36), (0.12, 0.5), (0.1, 0.62), (0, 0.64)], 30)
        s.turned(Glow("ffe0a0", 3.2), x, y, 2.28, [(0, 0.02), (0.2, 0.05), (0.16, 0.2)], 18)
        s.lamp(x * 0.95, y, 2.1, "ffd08c", 420, 0.12, 2.4, 9)
    ln = [(st.side(y, 1) + 0.1, y) for y in (-3.4, 0, 3.6, 7.2)]
    for sx in (-1, 1):                                                       # ropes, padded where they're tied
        pts = [(x if sx > 0 else st.side(y, -1) - 0.1, y) for x, y in ln]
        for x, y in pts:
            s.turned(st_, x, y, 0, [(0.16, 0), (0.07, 0.04), (0.06, 1.3), (0.09, 1.34), (0, 1.38)], 14)
            s.tube(S("canvas", "8c2420"), [(x, y, 0.4), (x, y, 1.2)], 0.11, 12)
        for z, c in ((0.5, "a89c84"), (0.82, "8c2420"), (1.14, "a89c84")):
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                s.cable((x0, y0, z), (x1, y1, z), 0.05, 0.035, S("canvas", c))
    for i in range(26):
        x, y = s.r.choice(line_of(-4.3, 8, 60, s.r.choice((-1, 1)), r_(s, 0.3, 1.2)))
        s.r.choice([st.i_bottles, st.i_sack("a0907c"), st.i_junk, st.i_crate("8a6a4c", 0.3, 0.5)])(s, x, y)
    paper(s, spots(s, 60, -8, -6, 8, 9, lambda x, y: math.hypot(x / 5, (y - 1) / 5) < 1))
    s.rubble(S("rock", "8c7c6c"), -8, -6, 8, 9, 380, 0.015, 0.05)


@own
def lab(s):
    ye, dk, sl, gl = S("plates", "d0a030"), S("plates", "2c3236"), S("plates", "8c989c"), Glow("38ffa0", 1.4, "tank")
    # Under the glass: the ones they stopped working on, in their tanks, lit
    for x0 in range(-4, 5):
        s.box(dk, x0 * 2.3, 2, -0.30, 0.12, 18, 0.32, 0, 0.0)
    for y0 in range(-3, 6):
        s.box(dk, 0, y0 * 2.3, -0.30, 20, 0.12, 0.32, 0, 0.0)
    for x0 in range(-4, 5):
        for y0 in range(-3, 6):
            s.turned(sl, x0 * 2.3, y0 * 2.3, 0.02, [(0.17, 0), (0.15, 0.03), (0, 0.035)], 16)
            for k in range(6):
                s.turned(dk, x0 * 2.3 + 0.1 * math.cos(TAU * k / 6), y0 * 2.3 + 0.1 * math.sin(TAU * k / 6), 0.05, [(0.02, 0), (0, 0.015)], 6)
    s.ground(S("plates", "384448"), -12, -10, 12, 14, -4.2)
    for i, (x, y) in enumerate(((0.3, 4.4), (0.2, -2.2), (-3.5, 1.2), (3.6, 1.4), (-6.4, 5.6), (6.8, 5.4), (-6.0, -2.8), (5.2, -3.0))):
        s.turned(dk, x, y, -4.2, [(0.95, 0), (0.95, 0.4), (0.8, 0.5)], 28)
        s.turned(gl, x, y, -3.7, [(0.78, 0), (0.78, 2.2)], 28)
        s.turned(dk, x, y, -1.5, [(0.8, 0), (0.95, 0.1), (0.95, 0.4), (0, 0.6)], 28)
        m = S("canvas", "0c2c20")
        figure(s, T(x, y, -3.4) @ RZ(i) @ Matrix.Scale(1.05, 4), lambda _: m, (0.25, 0.1), 1.0, 0.02, 0.9)
        s.lamp(x, y, -1.0, "38ffa0", 130, 0.6, 0)
        s.lamp(x + 1.2, y, -2.6, "38ffa0", 170, 0.4, 0)
    # Striped frame round the glass, amber lamps let into it, tanks and arms standing off it
    for sx in (-1, 1):
        pts = line_of(-4.2, 8.6, 14, sx, 0.45)
        for i, ((x0, y0), (x1, y1)) in enumerate(zip(pts, pts[1:])):
            a = math.atan2(y1 - y0, x1 - x0)
            s.box(ye if i % 2 else dk, (x0 + x1) / 2, (y0 + y1) / 2, 0, math.hypot(x1 - x0, y1 - y0), 0.3, 0.16, a, 0.02)
            if i % 3 == 1:
                s.box(Glow("ffa030", 3.0), (x0 + x1) / 2, (y0 + y1) / 2, 0.16, 0.46, 0.14, 0.06, a, 0.01)
                s.lamp((x0 + x1) / 2 - sx * 0.5, (y0 + y1) / 2, 0.5, "ffa030", 70, 0.15, 1.6, 5)
        for i, (x, y) in enumerate(line_of(-2.8, 7.4, 5, sx, 1.7 + 0.5)):
            h = 2.1 if i % 2 else 1.6
            s.turned(dk, x, y, 0, [(0.72, 0), (0.72, 0.3), (0.6, 0.38)], 26)
            s.turned(gl, x, y, 0.38, [(0.42, 0), (0.42, h)], 24)
            s.turned(paint("Glass|60ffb8"), x, y, 0.36, [(0.58, 0), (0.58, h + 0.04)], 30)
            s.turned(dk, x, y, h + 0.4, [(0.6, 0), (0.74, 0.06), (0.74, 0.3), (0.4, 0.5), (0, 0.5)], 26)
            s.ring(ye, x, y, 0.36, 0.63, 0.03, RX(HALF), 30)
            figure(s, T(x, y, 0.55) @ RZ(-sx * HALF) @ Matrix.Scale(0.85 * h / 2, 4), lambda _: S("canvas", "0a2018"), (0.1, 0.2), 1.0, 0.02, 0.9)
            s.lamp(x - sx * 1.0, y, 1.0, "38ffa0", 150, 0.4, 2.2, 6)
            for k in range(4):
                cable(s, [(x + 0.1 * k, y - 0.7, 0.2), (x - sx * 0.3 + 0.1 * k, y - 1.1, 0.04), (x - sx * (0.6 + 0.12 * k), y - 0.4, 0.03), (x - sx * 0.7, y + 0.5 + 0.2 * k, 0.03)], 0.03, s.r.choice(["1c2022", "7c5c18", "2c3034"]))
    for x, y, a in ((-6.6, 0.0, 0.0), (7.2, 3.4, math.pi)):                  # a jointed arm
        q = T(x, y, 0) @ RZ(a)
        s.turned(ye, x, y, 0, [(0.5, 0), (0.5, 0.15), (0.32, 0.25), (0.28, 0.6), (0, 0.62)], 24)
        s.tube(ye, [q @ Vector((0, 0, 0.5)), q @ Vector((-0.1, 0, 1.5))], [0.18, 0.14], 12)
        s.tube(ye, [q @ Vector((-0.1, 0, 1.5)), q @ Vector((1.0, 0.1, 1.9))], [0.14, 0.1], 12)
        s.tube(sl, [q @ Vector((1.0, 0.1, 1.9)), q @ Vector((1.35, 0.1, 1.3))], [0.08, 0.05], 10)
        for j, e in enumerate((-0.09, 0.09)):
            s.tube(sl, [q @ Vector((1.35, 0.1 + e, 1.3)), q @ Vector((1.44, 0.1 + e * 2, 1.15)), q @ Vector((1.42, 0.1 + e * 0.6, 1.0))], 0.02, 6)
        for z in (0.55, 1.5):
            s.turned(dk, 0, 0, 0, [(0, -0.2), (0.21, -0.2), (0.21, 0.2), (0, 0.2)], 18, q @ T(-0.05, 0, z) @ RX(HALF))
    s.touch("bubbles", *line_of(-2.8, 7.4, 5, -1, 2.2)[2], 1.2, 1.0)
    s.touch("bubbles", *line_of(-2.8, 7.4, 5, 1, 2.2)[2], 1.2, 1.0)


@own
def observatory(s):
    br, mb, dk = S("brass", "d8b070"), S("marble", "8c84b0"), S("planks", "4c3428")
    # The floor's the sky: glass over it, a rim of brass, lamps on the rail
    s.turned(paint("Sky|060820|5c34c0|e070ff"), 0, 1.3, 0.02, [(0, 0), (5.7, 0)], 128)
    for r, w, z in ((5.74, 0.09, 0.05), (5.98, 0.05, 0.08), (6.25, 0.03, 0.03)):
        s.ring(br, 0, 1.3, z, r, w, RX(HALF), 160)
    for k in range(72):
        a = TAU * k / 72
        slab(s, br, T(0, 1.3, 0.05) @ RZ(a), 0.3 if k % 6 == 0 else 0.14, 0.02, 0.02, (6.0, 0, 0))
    for k in range(20):
        a = TAU * k / 20 + 0.08
        x, y = 6.5 * math.cos(a), 1.3 + 6.5 * math.sin(a)
        if y < -4.6 or y > 7.6:
            continue
        s.turned(br, x, y, 0, [(0.2, 0), (0.16, 0.08), (0.06, 0.16), (0.05, 0.75), (0.1, 0.8), (0.13, 0.86), (0, 0.88)], 18)
        s.turned(Glow("ffd090", 2.8), x, y, 0.86, [(0.07, 0), (0.11, 0.08), (0.11, 0.22), (0.05, 0.32)], 14)
        s.turned(br, x, y, 1.17, [(0.09, 0), (0.04, 0.08), (0, 0.16)], 12)
        s.lamp(x * 0.92, 1.3 + (y - 1.3) * 0.92, 1.2, "ffb860", 90, 0.12, 1.8, 5)
        b = a + TAU / 20
        for z in (0.35, 0.72):
            s.tube(br, [(6.5 * math.cos(t), 1.3 + 6.5 * math.sin(t), z) for t in [a + (b - a) * j / 5 for j in range(6)]], 0.022, 6)
    # A telescope as long as a boat, in from the far corner; globes; rolled maps
    q = T(7.3, 6.6, 1.9) @ RZ(0.5) @ RY(0.28)
    s.turned(br, 0, 0, 0, [(0, -2.2), (0.2, -2.2), (0.22, -1.6), (0.3, -1.55), (0.3, 0.2), (0.38, 0.25), (0.38, 1.8), (0.46, 1.85), (0.46, 2.1), (0.36, 2.1)], 30, q @ RY(-HALF))
    for z in (-1.2, -0.4, 0.8, 1.4):
        s.ring(S("brass", "a07840"), *(q @ Vector((-z, 0, 0))), 0.36 if z > 0.2 else 0.31, 0.03, q.to_3x3().to_4x4() @ RZ(HALF), 30)
    for k in range(3):
        a = TAU * k / 3 + 0.4
        s.tube(dk, [(7.3, 6.6, 1.7), (7.3 + 0.9 * math.cos(a), 6.6 + 0.9 * math.sin(a), 0)], 0.06, 8)
    for i in range(46):
        x, y = s.r.choice(line_of(-4.6, 8.4, 60, s.r.choice((-1, 1)), r_(s, 2.0, 3.6)))
        s.r.choice([st.i_books, st.i_books, st.i_gears, st.i_candles("ffb868")])(s, x, y)
    for i in range(14):
        x, y, a = *s.r.choice(line_of(-4.4, 8.4, 60, s.r.choice((-1, 1)), r_(s, 2.0, 3.0))), r_(s, 0, 3)
        s.tube(S("plaster", "b8ac88"), [(x, y, 0.06), (x + 0.6 * math.cos(a), y + 0.6 * math.sin(a), 0.06)], 0.05, 10)
    s.touch("stars", 7.3, 6.6, 1.9, 1.4)


# ── Elsewhere ────────────────────────────────────────────────────────────────

@own
def koi(s):
    # The board stands in the pond: gravel under it, stones in the gravel, clear water over the lot
    s.ground(paint("Water|1c4a49"), -11, -10, 11, 13, -0.02, step=2)       # (render_arena.py leaves the set's own cobbles and pond out)
    s.ground(S("sand", "8c9c88"), -12, -9, 12, 12, -0.62, 0.10, 1.2)
    rk = [S("rock", t) for t in ("8c9c90", "a4a890", "7c8c8c", "94a08c", "6c7c80")]
    for i in range(1500):
        x, y, k = r_(s, -10, 9.5), r_(s, -6.2, 9.5), r_(s, 0.07, 0.30) * (1.5 if s.r.random() < 0.12 else 1)
        s.rock(s.r.choice(rk), x, y, -0.62 - k * 0.12, k * 1.3, k * 1.1, k * 0.5, i % 37, 0.2, 2, r_(s, 0, 3), True)
    mossy, dark = [S("grass", t) for t in ("6c8c40", "7c9c48", "587c3c")], S("rock", "7c8484")

    def moss(s_, x, y, k):
        if s_.r.random() < 0.75:
            s_.rock(s_.r.choice(mossy), x, y, k * 0.42, k * 0.95, k * 0.8, k * 0.3, int(x * 30), 0.3, 3, x, True)
        if s_.r.random() < 0.3:
            st.fern(s_, x + r_(s_, -0.4, 0.4), y, 0.7, "6c9c48")
    bank(s, dark, 0.55, (0.62, 1.25), 0.55, True, 3, 0.75, more=moss)
    pink = ["f090b0", "f8b8cc", "e87098", "ffd0dc"]
    for x, y, z, r in ((-6.6, 5.8, 1.7, 1.3), (-8.0, 3.6, 2.2, 1.5), (-6.2, 0.4, 1.1, 0.8), (-7.4, -2.6, 1.5, 1.2), (-5.6, -4.8, 0.7, 0.8), (7.2, 5.6, 1.8, 1.3), (8.6, 3.0, 2.2, 1.5), (6.1, 0.2, 1.0, 0.8), (5.8, -2.6, 1.3, 1.1), (4.6, -4.7, 0.7, 0.8), (3.2, 8.8, 1.4, 1.2), (-4.0, 9.0, 1.5, 1.2)):
        for k in range(4):
            a = TAU * k / 4 + x
            bush(s, x + 0.5 * r * math.cos(a), y + 0.4 * r * math.sin(a), z + 0.2 * math.sin(a * 2), r * 0.62, pink, 420, 0.062, 0.75, 0.6, "canvas")
            s.tube(S("planks", "4c3830"), [(x * 1.06, y, 0), (x + 0.2 * math.cos(a), y, z * 0.6), (x + 0.5 * r * math.cos(a), y + 0.4 * r * math.sin(a), z)], [0.09, 0.06, 0.02], 7)
    for i in range(26):
        x, y = s.r.choice(line_of(-5, 9, 60, s.r.choice((-1, 1)), r_(s, 1.2, 3.4)))
        s.r.choice([st.i_bamboo, st.i_fern("6c9c48"), st.i_bamboo])(s, x, y)
    for i in range(900):                                                     # petals on the water, most of them blown to the sides
        sx = s.r.choice((-1, 1))
        y = r_(s, -4.6, 8.8)
        x = st.side(y, sx) - sx * abs(s.r.gauss(0, 0.55)) + sx * 0.3
        b = s.mesh(S("canvas", s.r.choice(pink)))
        k, a = r_(s, 0.022, 0.05), r_(s, 0, TAU)
        b.faces.new([b.verts.new((x + k * m * math.cos(a + t), y + k * m * math.sin(a + t), 0.012 + 0.004 * s.r.random())) for t, m in ((0, 1.2), (1.4, 0.7), (3.14, 1.0), (4.9, 0.7))])
    for x, y, c in ((-5.2, 3.0, 1.0), (5.9, 3.0, 1.0), (-4.75, -2.0, 0.9), (4.9, -1.6, 0.9)):       # stone lanterns on the bank
        s.box(S("rock", "8c948c"), x, y, 0, 0.5 * c, 0.5 * c, 0.3, 0.3, 0.05)
        s.box(S("rock", "8c948c"), x, y, 0.3, 0.2 * c, 0.2 * c, 0.42 * c, 0.3, 0.03)
        s.box(S("rock", "9ca49c"), x, y, 0.3 + 0.42 * c, 0.56 * c, 0.56 * c, 0.09, 0.3, 0.03)
        s.box(Glow("ffb050", 2.4), x, y, 0.4 + 0.42 * c, 0.3 * c, 0.3 * c, 0.26 * c, 0.3, 0)
        for e in range(4):
            a = HALF * e + 0.3 + HALF / 2
            s.box(S("rock", "9ca49c"), x + 0.21 * c * math.cos(a), y + 0.21 * c * math.sin(a), 0.4 + 0.42 * c, 0.07, 0.07, 0.27 * c, 0.3, 0)
        s.turned(S("rock", "7c847c"), x, y, 0.4 + 0.68 * c, [(0.52 * c, 0), (0.44 * c, 0.05), (0.16 * c, 0.24 * c), (0.07, 0.3 * c), (0, 0.42 * c)], 4, RZ(0.3 + HALF / 2), False)
        s.lamp(x * 0.9, y, 0.8, "ffb050", 130, 0.15, 2.2, 6)
    red = S("planks", "b02c20")                                               # the near corners: a red rail, boards
    for sx, x0 in ((-1, -5.0), (1, 4.3)):
        q = T(x0 + sx * 0.6, -5.0, 0.12) @ RZ(-sx * 0.55)
        for i in range(9):
            slab(s, S("planks", "6c4838"), q, 0.26, 1.5, 0.06, (sx * (-0.3 + 0.28 * i), -0.4, 0.12))
        for i in range(3):
            s.turned(red, *(q @ Vector((sx * 1.05 * i - sx * 0.4, 0.36, 0.0))), [(0.09, 0), (0.09, 0.75), (0.12, 0.78), (0.1, 0.88), (0, 0.92)], 12)
        for z in (0.35, 0.66):
            s.tube(red, [q @ Vector((-sx * 0.5, 0.36, z)), q @ Vector((sx * 2.4, 0.36, z))], 0.045, 8)


@own
def mirror(s):
    dk, li, gd = S("blocks", "3c3050"), Glow("e0a0ff", 1.8), S("brass", "8c7090")
    # The floor's a pool of night with a sky in it; rooms broken off some other place hang round its edge, in more of it
    s.ground(paint("Sky|08061d|7020d8|f070ff"), -60, -40, 60, 70, -9.0, step=10)
    def glass(q, w, h, seed):
        import random
        r = random.Random(seed)
        pts = [(-w * 0.5, 0), (w * r.uniform(0.4, 0.55), 0), (w * r.uniform(0.5, 0.7), h * 0.5), (w * r.uniform(0.0, 0.3), h), (-w * r.uniform(0.2, 0.45), h * 0.8), (-w * 0.62, h * 0.35)]
        for yy in (-0.02, 0.02):
            b = s.mesh(paint("Sky|0c0828|6028d8|d890ff"))
            b.faces.new([b.verts.new(q @ Vector((px, yy, pz))) for px, pz in (pts if yy < 0 else pts[::-1])])
        s.tube(gd, [q @ Vector((px, 0, pz)) for px, pz in pts + pts[:1]], 0.035, 6)
        s.tube(li, [q @ Vector((px * 0.97, -0.03, pz * 0.97 + 0.02)) for px, pz in pts + pts[:1]], 0.008, 4)
    for i, (x, y, w, h, a, t) in enumerate(((-5.4, -4.3, 2.2, 1.7, 0.7, 0.75), (4.5, -4.3, 2.2, 1.7, -0.7, 0.75), (-2.6, -5.2, 1.3, 0.9, 0.15, 0.9), (1.8, -5.2, 1.4, 0.9, -0.15, 0.9), (-6.9, -1.4, 1.8, 2.2, 1.1, 0.4), (6.0, -1.2, 1.8, 2.2, -1.1, 0.4), (-7.6, 2.4, 2.0, 2.8, 1.2, 0.25), (7.6, 2.6, 2.0, 2.8, -1.2, 0.25), (-7.0, 6.2, 2.2, 3.2, 0.8, 0.15), (7.4, 6.6, 2.2, 3.2, -0.8, 0.15))):
        glass(T(x, y, 0.02) @ RZ(a) @ RX(-t), w, h, i)
        s.lamp(x * 0.85, y + 0.5, 0.7, ["c050ff", "ff50d0", "7060ff"][i % 3], 110, 0.35, 1.8, 6)
    for i, (x, y, z, k) in enumerate(((-7.8, 0.4, 0.5, 1.0), (7.4, 0.6, 0.4, 0.9), (-8.6, 4.6, 0.9, 1.2), (8.8, 4.8, 0.8, 1.2), (-6.6, -3.0, 0.2, 0.7), (5.9, -3.0, 0.2, 0.7), (-4.6, 8.4, 0.6, 1.0), (4.4, 8.6, 0.6, 1.0))):
        s.rock(S("rock", "4c3c68"), x, y, z - 1.0 * k, 1.5 * k, 1.3 * k, 1.5 * k, i * 3, 0.45, 4, i)              # a piece of a tower, its windows still lit
        s.box(dk, x, y, z, 0.62 * k, 0.62 * k, 1.5 * k, i, 0.03)
        s.box(dk, x, y, z + 1.5 * k, 0.8 * k, 0.8 * k, 0.12 * k, i, 0.02)
        s.turned(dk, x, y, z + 1.6 * k, [(0.5 * k, 0), (0.06, 1.1 * k), (0, 1.3 * k)], 4, RZ(i + HALF / 2), False)
        for j in range(4):
            q = T(x, y, z + 0.8 * k) @ RZ(i + HALF * j)
            slab(s, Glow("d080ff", 1.8), q, 0.14 * k, 0.02, 0.5 * k, (0, -0.32 * k, 0))
            s.turned(dk, *(q @ Vector((0.36 * k, -0.36 * k, 0.6 * k))), [(0.09 * k, 0), (0.09 * k, 0.6 * k), (0, 1.0 * k)], 6)
    for i in range(130):
        x, y = s.r.choice(line_of(-4.8, 9, 80, s.r.choice((-1, 1)), abs(s.r.gauss(0.5, 0.9)))) if i % 5 else (r_(s, -6, 5), r_(s, -5.6, -4.8))
        if i % 3:
            boulder(s, S("rock", "4c3c68" if i % 2 else "5c4880"), x, y, r_(s, 0.14, 0.5), i, 0.8)
        else:
            h, a = r_(s, 0.2, 0.7), r_(s, 0, TAU)
            for j in range(3):
                b = a + j * 2.1
                s.tube(S("ice", "b080ff"), [(x, y, -0.05), (x + 0.3 * h * math.cos(b), y + 0.3 * h * math.sin(b), h)], [0.09 * h ** 0.5, 0.003], 5)
    s.touch("shard", -7.6, 2.4, 1.2, 1.0)
    s.touch("shard", 7.6, 2.6, 1.2, 1.0)


@own
def caldera(s):
    rk, dk, hot = S("rock", "5c4c48"), S("rock", "3c3434"), Glow("ff6a18", 1.5, "lava")
    # Lava either hand, the crust broken along its banks; cliffs; falls coming down the far corners
    for sx in (-1, 1):
        rows = []
        for i in range(60):
            y = -7 + 0.3 * i
            x = st.side(y, sx)
            w = 0.9 + 0.35 * math.sin(y * 1.7 + sx) + 0.2 * math.sin(y * 3.9)
            c = x + sx * (1.15 + 0.35 * math.sin(y * 0.9 + sx * 2))
            rows.append([(c - w * 0.75, y, 0.045), (c, y, 0.05), (c + w * 0.75, y, 0.045)][:: 1 if sx > 0 else 1])
        grid(s, hot, rows)
        for i in range(0, 60, 1):
            for e in (0, 2):
                p = rows[i][e]
                boulder(s, dk, p[0] + r_(s, -0.12, 0.12), p[1], r_(s, 0.28, 0.62), i * 7 + e, 0.6)
        for i in range(22):                                                  # what the river's carrying
            p = rows[s.r.randrange(60)][1]
            s.rock(dk, p[0] + r_(s, -0.35, 0.35), p[1], -0.02, r_(s, 0.2, 0.5), r_(s, 0.2, 0.4), 0.12, i, 0.35, 3, i)
        for i in range(0, 60, 6):
            p = rows[i][1]
            s.lamp(p[0], p[1], 0.7, "ff6018", 120, 0.5, 1.8 if i % 12 == 0 else 0, 6)
        x, y = sx * 7.4, 8.4
        for j in range(3):
            q = [(x + sx * 0.5 * j - 0.35 * sx, y + 0.35 * j, z) for z in (3.6, 2.4, 1.0, 0.05)]
            s.tube(hot, [(p[0] + 0.1 * math.sin(p[2] * 3 + j), p[1] - 0.3 * (3.6 - p[2]) / 3.6, p[2]) for p in q], [0.16, 0.2, 0.26, 0.42], 9, 20)
        s.lamp(x, y - 1.2, 1.4, "ff6018", 420, 0.6, 2.4, 9)
    for i in range(58):
        sx = (-1, 1)[i % 2]
        y = r_(s, -5.2, 9)
        x = st.side(y, sx) + sx * (2.4 + 1.7 * s.r.random() ** 0.8)
        k = r_(s, 0.8, 1.7)
        s.rock(rk if i % 3 else dk, x, y, -0.3 * k, k, k * 0.9, k * r_(s, 0.9, 1.9), i * 5, 0.36, 4, i, strata=0.12)
    for i in range(40):
        x = r_(s, -6.5, 5.5)
        boulder(s, dk if i % 2 else rk, x, r_(s, -6.4, -5.0), r_(s, 0.4, 0.95), i * 11, 0.7, strata=0.08)
    s.rubble(dk, -9, -6, 9, 9, 500, 0.02, 0.12)
    s.lamp(0, -5.4, 0.6, "ff6018", 110, 0.5, 1.4, 5)
    s.touch("lava", -6.4, 1.4, 0.2, 1.2)
    s.touch("lava", 6.6, 1.6, 0.2, 1.2)


@own
def canyon(s):
    f = st.Floor(s, S("sand", "c8a88c"))
    rk, wd = S("rock", "c88460"), S("planks", "7c5c44")
    for i in range(54):
        sx = (-1, 1)[i % 2]
        y = r_(s, -5.4, 9)
        out = 0.9 + 3.2 * s.r.random()
        k = 0.4 + 0.42 * out * r_(s, 0.6, 1.2)
        x = st.side(y, sx) + sx * out
        s.rock(rk, x, y, f.z(x, y) - 0.25 * k, k * 1.15, k, k * r_(s, 0.6, 1.0), i * 3, 0.3, 4, i, strata=0.14)
    for x, y, a, w, t in ((-7.2, 3.6, 1.25, 2.6, "b0a080"), (-6.6, -1.6, 1.35, 2.2, "a83428"), (7.6, 3.4, -1.25, 2.6, "a83428"), (6.0, -1.8, -1.35, 2.0, "b0a080")):
        tent(s, x, y, a, w, 2.0, 1.35, t, "6c4c38")
    for i, (x, y) in enumerate(line_of(-3.9, 8.0, 7, -1, 0.35) + line_of(-3.9, 8.0, 7, 1, 0.35)):
        sx = -1 if i < 7 else 1
        z = f.z(x, y)
        s.tube(wd, [(x, y, z - 0.1), (x + 0.03, y, z + 1.0)], [0.075, 0.06], 8)
        s.tube(S("planks", "c8b088"), [(x + 0.09 * math.cos(t), y + 0.09 * math.sin(t), z + 0.55 + 0.02 * t) for t in [0.6 * j for j in range(32)]], 0.016, 5)
        if i % 7 % 2 == 0:
            lantern(s, x - sx * 0.05, y, z + 1.0, "ffa040", 120, 2.0)
        else:
            ragged(s, ["a83428", "c8902c"][i % 2], T(x + sx * 0.02, y + 0.55, z + 0.98) @ RZ(HALF), 1.1, 0.7, i, 2)
        if i % 7 < 6:
            x1, y1 = (line_of(-3.9, 8.0, 7, sx, 0.35))[i % 7 + 1]
            s.cable((x, y, z + 0.92), (x1, y1, f.z(x1, y1) + 0.92), 0.16, 0.022, S("planks", "c8b088"))
    for x, y, a in ((-5.4, 1.5, 1.35), (5.9, 1.2, -1.3), (-5.0, -4.4, 0.9)):   # wheels off something, skulls, jars
        q = T(x, y, 0.5) @ RZ(a) @ RX(0.3)
        s.ring(wd, x, y, 0.5, 0.56, 0.055, RZ(a) @ RX(0.3), 36)
        for k in range(10):
            t = TAU * k / 10
            s.tube(wd, [q @ Vector((0.08 * math.cos(t), 0, 0.08 * math.sin(t))), q @ Vector((0.54 * math.cos(t), 0, 0.54 * math.sin(t)))], 0.024, 6)
        s.turned(S("plates", "6c5c50"), 0, 0, 0, [(0, -0.12), (0.1, -0.12), (0.1, 0.12), (0, 0.12)], 14, q @ RX(HALF))
    for i in range(44):
        x, y = s.r.choice(line_of(-4.6, 8.8, 60, s.r.choice((-1, 1)), r_(s, 0.0, 2.6)))
        s.r.choice([st.i_pot, st.i_crate("b08c64", 0.35, 0.6), st.i_cask("a07850"), st.i_bones, st.i_rock("c07c50", 0.25, 0.5)])(s, x, y)
    for i in range(150):                                                     # thorn and dry scrub
        x, y = s.r.choice(line_of(-5.2, 9, 80, s.r.choice((-1, 1)), s.r.gauss(0.5, 0.7)))
        z, k = f.z(x, y), r_(s, 0.16, 0.42)
        for j in range(12):
            a, e = r_(s, 0, TAU), r_(s, 0.4, 1.3)
            d = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
            s.tube(S("planks", "8c7040"), [(x, y, z - 0.02), Vector((x, y, z)) + d * k * 0.6, Vector((x, y, z)) + d * k + Vector((0, 0, -0.05 * k))], [0.008, 0.005, 0.001], 3)
        bush(s, x, y, z + k * 0.45, k * 0.8, ["8c8440", "a0904c", "746c38"], 40, 0.035, 0.7, 0.4)
    s.rubble(rk, -9, -6, 9, 9, 520, 0.02, 0.10)


@own
def grove(s):
    f = st.Floor(s, *st._of(s, "soil", "grass"))
    wd = S("planks", "4c3c38")
    # The floor's all leaf: clover and moss in patches of green, blue and violet where the light catches it
    carpet(s, ["3c7048", "4c8048", "5c8c4c", "3c6858", "345c5c", "3c5470"], 26000, -10, -6.4, 9.5, 9.5, 0.06, 0.02)
    carpet(s, ["2c3c6c", "44407c", "5c4888"], 6500, -10, -6.4, 9.5, 9.5, 0.055, 0.045, "grass", lambda x, y: s.r.random() < 1.2 - math.hypot(x / 6.2, (y - 1) / 5.6))
    # Roots as thick as a man round the edge, one over another
    for i in range(20):
        sx = (-1, 1)[i % 2]
        y = -5.4 + 0.75 * i
        o = r_(s, 0.5, 1.6)
        p = [(st.side(y + t, sx) + sx * (o + 0.5 * math.sin(t * 1.7 + i)), y + t, 0.12 + 0.22 * abs(math.sin(t * 1.3 + i))) for t in (-1.4, -0.6, 0.2, 1.0, 1.9)]
        st.root(s, wd, p, r_(s, 0.16, 0.34))
        for k in range(12):
            q = p[s.r.randrange(5)]
            s.rock(S("grass", s.r.choice(["4c7c40", "5c8c48", "3c6c4c"])), q[0] + r_(s, -0.2, 0.2), q[1] + r_(s, -0.3, 0.3), q[2] + 0.02, 0.36, 0.3, 0.16, k + i, 0.3, 2, k, True)
    for i in range(8):
        p = [(-6.8 + 1.5 * i + t, -5.15 - 0.18 * (i % 3) + 0.14 * math.sin(t * 2 + i), 0.10 + 0.16 * abs(math.sin(t + i))) for t in (0, 0.6, 1.3, 2.0, 2.6)]
        st.root(s, wd, p, 0.24)
    for i in range(260):
        sx = s.r.choice((-1, 1))
        if i % 4:
            x, y = s.r.choice(line_of(-5, 9.2, 80, sx, abs(s.r.gauss(0.1, 1.1)) + 0.05))
        else:
            x, y = r_(s, -6.5, 5.5), r_(s, -5.7, -4.7)
        z = f.z(x, y)
        c, d = s.r.choice([("60f0f0", "1c88c8"), ("60f0f0", "1c88c8"), ("e080ff", "8030d0"), ("ff80d0", "b02c90"), ("8090ff", "3c3cd0")])
        big = s.r.random() < 0.16
        st.shroom(s, x, y, r_(s, 0.5, 1.0) if big else r_(s, 0.10, 0.4), r_(s, 0.24, 0.42) if big else r_(s, 0.05, 0.16), c, d, i, z)
        if big or i % 9 == 0:
            s.lamp(x, y, z + 0.6, c, 50 if big else 26, 0.2, 1.4 if big else 0, 4)
    for i in range(90):
        x, y = s.r.choice(line_of(-5, 9, 80, s.r.choice((-1, 1)), r_(s, 0.3, 2.8)))
        st.fern(s, x, y, r_(s, 0.6, 1.4), s.r.choice(["4c8050", "5c9454", "3c706c"]))
    for i in range(30):
        x, y = s.r.choice(line_of(-5, 9, 80, s.r.choice((-1, 1)), r_(s, 1.4, 3.2)))
        bush(s, x, y, 0.4, r_(s, 0.4, 0.8), ["3c6c44", "4c8050", "2c5c54"], 260, 0.07)
    for x, y in line_of(-3.6, 7.4, 4, -1, 0.45) + line_of(-3.6, 7.4, 4, 1, 0.45):      # lanterns somebody hung
        s.tube(wd, [(x, y, 0), (x, y, 0.9), (x * 0.95, y, 1.05)], [0.05, 0.04, 0.02], 7)
        lantern(s, x * 0.95, y, 0.55, "ffa040", 110, 2.0, 0.9, (x * 0.95, y, 1.05))
