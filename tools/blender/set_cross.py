# The free-for-all's crossroads: a street fight at the meeting of four crews' streets, on a wet night. The traffic's been stopped by a patrol car across the
# road, there are barriers round the ring with the crews' colours tied to them, a sound system on one corner and a noodle stall on another, and the avenue
# behind it all still runs. Who's there is clips.py's ("crossroads" in ARENAS): the crowd, the cook, the drummer, what drives by.
# What a match shows of it: a strip along the top (y 5.4 to 10), the corner behind the stall, a band below the boards (y -3 to -5), and slits between them.
import math
import random

import bmesh
from mathutils import Matrix, Vector, noise

import set_fine
import set_places
import set_table
from make_sets import Glow, RX, RY, RZ, S, T, TAU, paint
from set_dress import HALF, bags, cable, cartons, cloth, grid, shop_door, shopfront, slab, text
from set_fine import box, hoop, rod, spun
from set_rim import tag

RED, AMBER, VIOLET, BLUE = "ff3048", "ffa030", "b050ff", "3090ff"      # a corner each: far left, far right, near left, near right
UP = 0.14                                                             # how high the pavement stands
ROAD = 3.4                                                            # half the road that goes up and down
FAR, NEAR, BACK = 5.55, -3.45, 7.75                                   # where the far pavement begins, the near one, and the avenue behind


def paved(x, y):
    """How far on to the pavement this is (under 0: it's road)."""
    a = abs(x)
    r = 0.9                                                           # (the corners are round)

    def corner(px, py):
        """Inside a corner at the origin whose pavement is x > 0 and y > 0."""
        if px >= r or py >= r:
            return min(px, py)
        return r - math.hypot(r - px, r - py)
    if y > 1:
        far = corner(a - ROAD, y - FAR)
        if x > 0:                                                     # (wider on the right: the stall stands there)
            far = max(far, corner(a - 6.2, y - 3.7))
        return min(far, BACK - y)
    return corner(a - ROAD, NEAR - y)


def pavement(s, x0, y0, x1, y1, col):
    """Flagstones as far as the kerb, each lying a little its own way; the kerb's stones, a line of light along them."""
    w, d = 0.86, 0.58
    j = 0
    y = y0
    while y < y1:
        x = x0 + (0.43 if j % 2 else 0.0)
        while x < x1:
            cs = [(x + a * (w - 0.018), y + b * (d - 0.018)) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
            depth = [paved(*c) for c in cs]
            if min(depth) > 0.24:
                n = s.r.random()
                m = S("concrete", ["9a98a0", "8c8a92", "a4a0a4"][int(n * 3)])
                h = UP + s.r.uniform(-0.006, 0.006)
                b = bmesh.new()
                bmesh.ops.create_cube(b, size=1.0)
                bmesh.ops.scale(b, vec=(w - 0.018, d - 0.018, 0.10), verts=b.verts)
                bmesh.ops.bevel(b, geom=b.edges[:], offset=0.010, segments=1, affect="EDGES", profile=0.5)
                s.pour(b, m, T(x + w / 2, y + d / 2, h - 0.05) @ RX(s.r.uniform(-0.007, 0.007)) @ RY(s.r.uniform(-0.007, 0.007)))
            elif max(depth) > 0.05:                                   # (cut to the kerb)
                b = bmesh.new()
                pts = []
                k = 7
                g = [[(x + (w - 0.018) * i / k, y + (d - 0.018) * q / k) for i in range(k + 1)] for q in range(k + 1)]
                vs = {}
                for q in range(k):
                    for i in range(k):
                        c = (g[q][i], g[q][i + 1], g[q + 1][i + 1], g[q + 1][i])
                        if min(paved(*p) for p in c) > 0.16:
                            f = []
                            for p in c:
                                if p not in vs:
                                    vs[p] = b.verts.new((*p, UP))
                                f.append(vs[p])
                            b.faces.new(f)
                            pts += c
                if pts:
                    s.pour(b, S("concrete", "8c8a92"))
                else:
                    b.free()
            x += w
        y += d
        j += 1


def kerb(s, line, col=None, tint="b0aeb4"):
    """Kerbstones along a line (the road on its right hand), and a tube of light laid in them."""
    pts = [Vector((*p, 0)) for p in line]
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        n = max(1, round((b - a).length / 0.10))
        out += [a.lerp(b, i / n) for i in range(1, n + 1)]
    i = 0
    while i < len(out) - 2:
        j = min(len(out) - 1, i + 9)
        a, b = out[i], out[j]
        while j > i + 2 and (out[(i + j) // 2] - (a + b) / 2).length > 0.018:
            j -= 1
            b = out[j]
        d = (b - a).normalized()
        n = Vector((-d.y, d.x, 0))
        mid = (a + b) / 2 + n * 0.10
        s.box(S("concrete", tint if (i // 9) % 5 else "c8b050"), mid.x, mid.y, -0.06, (b - a).length - 0.012, 0.22, UP + 0.075, math.atan2(d.y, d.x), 0.018)
        i = j
    if col:
        s.tube(Glow(col, 3.0), [(p.x, p.y, 0.055) for p in out], 0.018, 6)
        for k in range(12, len(out), 26):
            p = out[k]
            s.lamp(p.x, p.y, 0.16, col, 26, 0.16, 0)


def round_(cx, cy, r, a0, a1, n=10):
    return [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cy + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


# ── The barriers ─────────────────────────────────────────────────────────────

def concrete_barrier(s, x, y, turn, tint, word=None, seed=0):
    """A road block: wide at the foot, somebody's mark on it."""
    q, l = T(x, y, 0) @ RZ(turn), 1.86
    prof = [(-0.29, 0.0), (-0.29, 0.07), (-0.165, 0.26), (-0.095, 0.80), (-0.075, 0.82), (0.075, 0.82), (0.095, 0.80), (0.165, 0.26), (0.29, 0.07), (0.29, 0.0)]
    m = S("concrete", tint)
    rows = []
    for i in range(13):
        u = -l / 2 + l * i / 12
        k = 0.985 if i in (0, 12) else 1.0
        rows.append([q @ Vector((u, a * k, b + 0.006 * noise.noise(Vector((u * 3 + seed, a * 6, b * 5))))) for a, b in prof])
    grid(s, m, rows, False)
    for e in (0, 12):
        b = s.mesh(m)
        b.faces.new([b.verts.new(p) for p in rows[e]])
    for i in range(3):                                                # (the slots a fork goes in)
        slab(s, paint("Paint|0.0|0a0a0c"), q, 0.26, 0.60, 0.075, ((i - 1) * 0.62, 0, 0.030))
    stripe = S("plaster", "d8c040")
    for i in range(6):                                                # (hazard stripes, worn)
        u = -0.78 + 0.31 * i
        rows = [[q @ Vector((u + 0.10 * a + 0.12 * b, -0.172 + 0.070 * b - 0.004, 0.28 + 0.50 * b)) for a in (0, 1)] for b in (0.02, 0.5, 0.98)]
        grid(s, stripe if (i + seed) % 5 else S("plaster", "8c7c38"), rows, False)
    if word:
        tag(s, q @ T(0, -0.150, 0.50) @ RX(-0.13), word, 0.40, *(("ff60a8", "f0e8e0"), ("60e0ff", "101014"), ("ffc040", "101014"), ("a0ff70", "101014"))[seed % 4], None, seed)


def steel_barrier(s, x, y, turn, col=None, banner=None, seed=0):
    """A crowd barrier: a frame, its bars, its feet; a crew's colours tied to it."""
    q, m, w = T(x, y, 0) @ RZ(turn), S("plates", "b4b6bc"), 2.06
    rod(s, m, q, [(-w / 2, 0, 0.16), (-w / 2, 0, 0.98), (-w / 2 + 0.07, 0, 1.06), (w / 2 - 0.07, 0, 1.06), (w / 2, 0, 0.98), (w / 2, 0, 0.16)], 0.024, 8)
    rod(s, m, q, [(-w / 2, 0, 0.20), (w / 2, 0, 0.20)], 0.018, 6)
    for i in range(1, 14):
        rod(s, m, q, [(-w / 2 + w * i / 14, 0, 0.20), (-w / 2 + w * i / 14, 0, 1.05)], 0.010, 5)
    for e in (-1, 1):
        rod(s, m, q, [(e * (w / 2 - 0.12), -0.30, 0.012), (e * (w / 2 - 0.12), -0.24, 0.05), (e * (w / 2 - 0.12), 0, 0.19), (e * (w / 2 - 0.12), 0.24, 0.05), (e * (w / 2 - 0.12), 0.30, 0.012)], 0.018, 6)
    if banner:
        cloth(s, S("canvas", banner), q @ T(0, -0.045, 0.99), w * 0.84, 0.66, 4, 0.025, 0.25, 0.02, seed + 0.5, 34, 12)
        for e in (-1, 1):
            hoop(s, S("canvas", "d8d0c0"), q, 0.032, 0.008, (e * w * 0.40, 0, 1.05), RY(HALF), 10)
    if col:                                                           # (a rope of light wound along the top)
        s.tube(Glow(col, 3.2), [q @ Vector((-w / 2 + w * i / 40, 0.035 * math.cos(i * 0.9), 1.062 + 0.035 * math.sin(i * 0.9))) for i in range(41)], 0.013, 5)
        p = q @ Vector((0, -0.14, 1.0))
        s.lamp(p.x, p.y, p.z, col, 46, 0.18, 0)


# ── The stall ────────────────────────────────────────────────────────────────

def paper_lantern(s, x, y, z, c="ff4030", k=1.0, word=None):
    """On its cord, over the counter: it swings (a mover: its middle is where it hangs from)."""
    with s.moving("swing", 0.8 + 0.1 * (int(abs(x) * 7) % 4), x, y, z):
        s.tube(S("plates", "28242c"), [(0, 0, 0), (0, 0, -0.10 * k)], 0.006, 4)
        s.turned(Glow(c, 1.7), 0, 0, -0.44 * k, [(r * k, h * k) for r, h in ((0.05, 0.0), (0.105, 0.03), (0.138, 0.10), (0.145, 0.17), (0.138, 0.24), (0.105, 0.31), (0.05, 0.34))], 18)
        for h in (0.0, 0.32):
            s.turned(S("plates", "28242c"), 0, 0, (-0.445 + h) * k, [(0, 0), (0.062 * k, 0), (0.062 * k, 0.035 * k), (0, 0.035 * k)], 14)
        for j in range(5):
            s.ring(S("plaster", "7c1c18"), 0, 0, (-0.39 + 0.058 * j) * k, (0.128 + 0.017 * math.sin(math.pi * j / 4)) * k, 0.004 * k, None, 18)
    s.lamp(x, y - 0.10, z - 0.40 * k, c, 24, 0.14, 0)


def stall(s, x, y, turn=0.0):
    """Noodles, all night: a counter with stools at it, the burner, the pots, bowls and bottles, a roof of canvas on poles. The cook's behind it, the wok in their hand."""
    q = T(x, y, UP) @ RZ(turn)
    wood, dark, st_, tin = S("planks", "8c5438"), S("planks", "4c342c"), S("plates", "a8acb0"), S("plates", "7c8084")
    w = 2.9
    # the counter: a lit paper front between its posts, a steel top
    box(s, dark, q, w, 0.62, 0.10, (0, 0, 0), 0.012)
    box(s, wood, q, w, 0.56, 0.80, (0, 0, 0.10), 0.012)
    box(s, st_, q, w + 0.12, 0.74, 0.045, (0, 0, 0.90), 0.012)
    for i in range(4):
        u = -w / 2 + w * (i + 0.5) / 4
        slab(s, Glow("ffb060", 0.55), q, w / 4 - 0.12, 0.012, 0.54, (u, -0.292, 0.50))
        for a in (-1, 0, 1):
            slab(s, dark, q, 0.022, 0.018, 0.56, (u + a * (w / 8 - 0.06), -0.300, 0.50))
        for b in (0.36, 0.64):
            slab(s, dark, q, w / 4 - 0.10, 0.018, 0.020, (u, -0.300, b))
    text(s, S("plaster", "7c1c18"), "NOODLES", q @ T(0, -0.306, 0.50), 0.36, 0.010, w * 0.74)
    # poles and roof: over the cook's head, not in front of it
    for a in (-1, 1):
        rod(s, wood, q, [(a * (w / 2 + 0.06), -0.10, 0), (a * (w / 2 + 0.06), -0.10, 2.52)], 0.042, 8)
        rod(s, wood, q, [(a * (w / 2 + 0.06), 1.75, 0), (a * (w / 2 + 0.06), 1.75, 2.72)], 0.042, 8)
        rod(s, wood, q, [(a * (w / 2 + 0.06), -0.50, 2.50), (a * (w / 2 + 0.06), 1.90, 2.74)], 0.034, 8)
    n = 12
    for i in range(n):
        u0, u1 = (-w / 2 - 0.22 + (w + 0.44) * (i + e) / n for e in (0, 1))
        m = S("canvas", "b03028" if i % 2 else "e0d4bc")
        grid(s, m, [[q @ Vector((u, v, 2.52 + 0.10 * (v + 0.5) - 0.05 * math.sin((v + 0.5) / 2.4 * math.pi) + 0.012 * math.sin(u * 9))) for u in (u0, (u0 + u1) / 2, u1)] for v in [-0.55 + 2.45 * j / 10 for j in range(11)]])
        mid = (u0 + u1) / 2                                           # (its scalloped edge)
        grid(s, m, [[q @ Vector((u0 + (u1 - u0) * a / 6, -0.555, 2.52 - (0.06 + 0.13 * math.sqrt(max(0.0, 1 - (a / 3 - 1) ** 2))) * b)) for a in range(7)] for b in (0, 0.5, 1)])
    # at the back: a curtain in strips, a shelf of bottles and bowls, the menu in hanging strips
    for i in range(5):
        cloth(s, S("canvas", "28407c" if i % 2 else "304c90"), q @ T(-w / 2 + w * (i + 0.5) / 5, 1.70, 2.45), w / 5 - 0.03, 1.55, 2, 0.05, 0.0, 0.0, i * 1.7, 12, 10)
    box(s, wood, q, w - 0.1, 0.40, 0.86, (0, 1.40, 0), 0.012)
    box(s, wood, q, w - 0.3, 0.24, 0.04, (0, 1.50, 1.42), 0.008)
    for i in range(12):
        c = s.r.choice(["a82c24", "2c6c48", "c89838", "e0d4b8", "3c4c7c", "7c3018"])
        a, h = -w / 2 + 0.28 + 0.21 * i, s.r.uniform(0.16, 0.26)
        spun(s, S("plaster", c), q, [(0, 0), (0.042, 0), (0.044, h * 0.62), (0.018, h * 0.84), (0.018, h), (0, h)], (a, 1.50, 1.46), None, 12)
    for i in range(5):                                                # (bowls, stacked)
        for j in range(3 + i % 3):
            spun(s, S("plaster", "e0dcd4" if i % 2 else "b84030"), q, [(0.035, 0), (0.085, 0.045), (0.092, 0.060), (0.082, 0.056), (0.030, 0.012), (0, 0.012)], (-1.1 + 0.26 * i, 1.32, 0.86 + 0.034 * j), None, 18)
    for i in range(6):
        p = q @ T(-w / 2 + 0.36 + 0.44 * i, -0.40, 2.36) @ RX(0.03)
        slab(s, S("plaster", "e8dcb8"), p, 0.13, 0.008, 0.30)
        for j in range(3):
            slab(s, S("plaster", "7c1c18"), p, 0.052, 0.004, 0.052, (0.012 * (j % 2), -0.006, 0.09 - 0.085 * j))
    # on the counter: the burner, two tall pots, bowls ready, sticks in a jar, sauces, the cat
    bx = -0.40
    box(s, tin, q, 0.44, 0.44, 0.10, (bx, 0.06, 0.945), 0.012)
    for r_ in (0.15, 0.10):
        hoop(s, S("plates", "38383c"), q, r_, 0.016, (bx, 0.06, 1.055), None, 24)
    for i in range(4):
        a = TAU * i / 4 + 0.4
        rod(s, S("plates", "38383c"), q, [(bx + 0.10 * math.cos(a), 0.06 + 0.10 * math.sin(a), 1.05), (bx + 0.17 * math.cos(a), 0.06 + 0.17 * math.sin(a), 1.10)], 0.012, 5)
    p = q @ Vector((bx, 0.06, 1.05))
    with s.moving("flame", 1.4, p.x, p.y, p.z):
        s.turned(Glow("ff8a30", 2.6), 0, 0, 0, [(0, 0), (0.09, 0.02), (0.06, 0.07), (0, 0.13)], 10)
    s.lamp(p.x, p.y, p.z + 0.10, "ff8a40", 60, 0.08, 1.4, 4)
    for i, (a, r_, h) in enumerate(((0.62, 0.19, 0.40), (1.08, 0.16, 0.32))):
        spun(s, st_, q, [(0, 0), (r_, 0), (r_, h), (r_ + 0.014, h + 0.010), (r_ - 0.012, h + 0.010), (r_ - 0.016, h - 0.05)], (a, 0.10, 0.945), None, 28)
        spun(s, S("plaster", "c88c48"), q, [(r_ - 0.014, h - 0.05), (0, h - 0.045)], (a, 0.10, 0.945), None, 24)
        for e in (-1, 1):
            hoop(s, tin, q, 0.045, 0.009, (a + e * (r_ + 0.012), 0.10, 0.945 + h * 0.74), RX(HALF), 12)
        v = q @ Vector((a, 0.10, 0.945 + h))
        s.touch("steam", v.x, v.y, v.z, 0.4)
    for i in range(3):
        a = -1.22 + 0.26 * i if i < 2 else 0.24
        spun(s, S("plaster", ["b84030", "e0dcd4", "b84030"][i]), q, [(0.035, 0), (0.090, 0.050), (0.098, 0.068), (0.088, 0.062), (0.0, 0.052)], (a, -0.12, 0.945), None, 20)
        spun(s, S("plaster", "d8b060"), q, [(0.084, 0.060), (0, 0.072)], (a, -0.12, 0.945), None, 16)
        for j in range(5):
            slab(s, S("plaster", ["5c9038", "d8d0b0", "c84030"][j % 3]), q @ T(a + 0.04 * math.cos(j * 2.2), -0.12 + 0.04 * math.sin(j * 2.2), 1.022) @ RZ(j), 0.038, 0.020, 0.012)
    spun(s, S("plaster", "4c6c8c"), q, [(0, 0), (0.045, 0), (0.040, 0.13), (0.034, 0.13), (0.034, 0.02)], (-0.84, 0.18, 0.945), None, 16)
    for i in range(9):
        a = i * 0.7
        rod(s, S("planks", "c89c68"), q, [(-0.84 + 0.012 * math.cos(a), 0.18 + 0.012 * math.sin(a), 0.97), (-0.84 + 0.04 * math.cos(a), 0.18 + 0.04 * math.sin(a), 1.17)], 0.0045, 4)
    for i, c in enumerate(("7c1c14", "3c2418", "c8a030")):
        spun(s, S("plaster", c), q, [(0, 0), (0.030, 0), (0.030, 0.10), (0.012, 0.14), (0.010, 0.17), (0, 0.172)], (-1.0 - 0.075 * i, 0.20, 0.945), None, 12)
    cat = q @ T(1.34, 0.02, 0.945)                                    # (one paw up, for luck)
    gold = S("brass", "e0b850")
    set_fine.blob(s, gold, cat, 0.15, 0.13, 0.17, 1.0, 0.02)
    set_fine.blob(s, gold, cat, 0.12, 0.11, 0.095, 2.0, 0.02, (0, -0.01, 0.135))
    for e in (-1, 1):
        spun(s, gold, cat, [(0.022, 0), (0, 0.045)], (e * 0.036, -0.01, 0.215), None, 6)
        slab(s, S("plaster", "181418"), cat, 0.012, 0.004, 0.010, (e * 0.022, -0.064, 0.185))
    rod(s, gold, cat, [(0.055, -0.02, 0.10), (0.085, -0.03, 0.17), (0.075, -0.045, 0.235)], 0.020, 7)
    slab(s, S("plaster", "a02420"), cat, 0.09, 0.085, 0.014, (0, -0.012, 0.135))
    # stools, two of them taken (clips.py)
    for i in range(3):
        a = (-0.88 + 0.88 * i)
        spun(s, st_, q, [(0.17, 0), (0.16, 0.025), (0.035, 0.04), (0.030, 0.55), (0.10, 0.575)], (a, -0.80, 0), None, 20)
        hoop(s, st_, q, 0.15, 0.011, (a, -0.80, 0.21), None, 20)
        for k in range(3):
            t = TAU * k / 3
            rod(s, st_, q, [(a + 0.03 * math.cos(t), -0.80 + 0.03 * math.sin(t), 0.21), (a + 0.15 * math.cos(t), -0.80 + 0.15 * math.sin(t), 0.21)], 0.008, 4)
        spun(s, S("canvas", "a83028"), q, [(0.17, 0.575), (0.185, 0.60), (0.175, 0.635), (0, 0.645)], (a, -0.80, 0), None, 22)
    for a in (-1.18, -0.40, 0.40, 1.18):
        p = q @ Vector((a, -0.50, 2.46))
        paper_lantern(s, p.x, p.y, p.z, "ff5038", 0.92)
    for a in (-0.7, 0.7):                                             # (a strip light over the counter, and the glow of it all on the wet flags)
        p = q @ Vector((a, 0.35, 2.30))
        s.lamp(p.x, p.y, p.z, "ffc890", 95, 0.12, 0)
    slab(s, Glow("ffe0b0", 2.4), q, w * 0.72, 0.04, 0.03, (0, 0.40, 2.46))
    p = q @ Vector((0, -1.7, 1.5))
    s.lamp(p.x, p.y, p.z, "ff9050", 70, 0.4, 2.2, 6)
    # what gets left round the back of a stall
    for i in range(3):
        set_fine.milk_crate(s, q @ T(w / 2 + 0.42, 0.5 + 0.40 * (i % 2), 0.30 * (i // 2)) @ RZ(0.1 * i))
    spun(s, S("plates", "3c6c98"), q, [(0, 0), (0.14, 0), (0.15, 0.03), (0.15, 0.42), (0.11, 0.50), (0.04, 0.52), (0.04, 0.58), (0, 0.58)], (-w / 2 - 0.34, 0.42, 0), None, 20)
    cable(s, [q @ Vector(v) for v in ((-w / 2 - 0.34, 0.42, 0.56), (-w / 2 - 0.2, 0.2, 0.7), (-w / 2, 0.1, 0.55), (bx, 0.1, 0.96))], 0.014, "8c2c20", 16)


# ── The sound system ─────────────────────────────────────────────────────────

def speaker(s, q, w=0.92, h=1.50, col=RED):
    m, cone, rim = S("plates", "2c2c34"), S("canvas", "3a3a42"), S("plates", "a4a6b0")
    box(s, m, q, w, 0.62, h, bevel=0.02)
    slab(s, S("canvas", "18181e"), q, w - 0.08, 0.012, h - 0.08, (0, -0.314, h / 2))
    for z, r_ in ((h * 0.28, 0.33), (h * 0.70, 0.24)):
        t = q @ T(0, -0.322, z) @ RX(HALF)
        s.turned(rim, 0, 0, 0, [(r_ + 0.03, 0.0), (r_ + 0.03, 0.016), (r_, 0.022), (r_ - 0.012, 0.010)], 32, t)
        s.turned(cone, 0, 0, 0, [(r_ - 0.012, 0.010), (r_ * 0.9, 0.022), (r_ * 0.78, 0.006), (r_ * 0.36, -0.07)], 32, t)
        s.turned(S("plates", "5c5e68"), 0, 0, 0, [(r_ * 0.37, -0.066), (r_ * 0.26, -0.035), (0, -0.024)], 24, t)
        for i in range(8):
            a = TAU * i / 8
            s.turned(rim, 0, 0, 0, [(0.012, 0), (0.012, 0.022), (0, 0.024)], 6, t @ T((r_ + 0.015) * math.cos(a), (r_ + 0.015) * math.sin(a), 0))
        s.ring(Glow(col, 2.2), 0, 0, 0, r_ + 0.045, 0.008, t @ T(0, 0, 0.012), 40)
    for e in (-1, 1):
        slab(s, rim, q, 0.03, 0.64, 0.03, (e * w / 2, 0, h - 0.02))
        rod(s, rim, q, [(e * (w / 2 + 0.01), -0.12, h * 0.6), (e * (w / 2 + 0.05), -0.08, h * 0.6), (e * (w / 2 + 0.05), 0.08, h * 0.6), (e * (w / 2 + 0.01), 0.12, h * 0.6)], 0.012, 5)


def decks(s, q, col=RED):
    """The table between them: two turntables, a mixer with its lights up, a screen; what plays goes up and down on its front."""
    m = S("plates", "34343c")
    box(s, m, q, 1.70, 0.62, 0.86, bevel=0.015)
    r = random.Random(4)
    cols = ("40ff80", "40ff80", "40ff80", "c0ff40", "ffd040", "ff8030", "ff3030")
    for i in range(15):                                               # (how loud it is, note by note)
        top = 2 + int(5 * abs(math.sin(i * 1.7 + 0.6)) + r.random())
        for j in range(7):
            slab(s, Glow(cols[j], 2.6 if j < top else 0.10), q, 0.078, 0.010, 0.060, (-0.74 + 0.1057 * i, -0.314, 0.20 + 0.082 * j))
    for e in (-1, 1):
        slab(s, S("plates", "50525c"), q, 0.50, 0.42, 0.05, (e * 0.54, 0, 0.885))
        spun(s, S("plaster", "121216"), q, [(0, 0), (0.165, 0), (0.165, 0.012), (0.06, 0.013), (0.055, 0.015), (0, 0.015)], (e * 0.54 - 0.04, 0, 0.912), None, 32)
        spun(s, S("plaster", "d84838" if e < 0 else "e0b030"), q, [(0, 0.016), (0.055, 0.016)], (e * 0.54 - 0.04, 0, 0.912), None, 20)
        rod(s, S("plates", "c0c4cc"), q, [(e * 0.54 + 0.19, 0.14, 0.95), (e * 0.54 + 0.17, -0.02, 0.95), (e * 0.54 + 0.08, -0.09, 0.935)], 0.007, 5)
    slab(s, S("plates", "24242a"), q, 0.40, 0.42, 0.07, (0, 0, 0.895))
    for i in range(4):
        for j in range(3):
            spun(s, S("plates", "a8acb4"), q, [(0.013, 0), (0.011, 0.022), (0, 0.022)], (-0.13 + 0.085 * i, 0.12 - 0.07 * j, 0.93), None, 8)
        slab(s, Glow(cols[i * 2 % 7], 2.4), q, 0.04, 0.014, 0.006, (-0.13 + 0.085 * i, -0.13, 0.934))
    t = q @ T(-0.98, 0.10, 0.86) @ RZ(0.35)
    slab(s, S("plates", "70727c"), t, 0.34, 0.24, 0.016, (0, 0, 0.01))
    slab(s, S("plates", "70727c"), t @ T(0, 0.12, 0.02) @ RX(-0.25), 0.34, 0.012, 0.22, (0, 0, 0.11))
    p = q @ Vector((0, 0.30, 1.35))
    s.lamp(p.x, p.y, p.z, "80a0ff", 26, 0.2, 0)


# ── Everything else that stands there ────────────────────────────────────────

def patrol(s, x, y, turn):
    """Across the road, its lights going (the game turns them: Live_siren)."""
    set_fine.car(s, x, y, turn, "d4d6dc")
    q = T(x, y, 0) @ RZ(turn)
    navy = paint("Paint|0.05|182448")
    for e in (-1, 1):
        for u in range(26):                                           # (a dark band along the doors, following them)
            a = -1.08 + 0.084 * u
            slab(s, navy, q, 0.0845, 0.012, 0.20, (a, e * 0.893, 0.55))
        text(s, S("plaster", "e8e8f0"), "CITY PATROL", q @ T(-0.02, e * 0.902, 0.55) @ RZ(0 if e < 0 else math.pi), 0.15, 0.004, 1.5)
        spun(s, S("brass", "e0c060"), q, [(0, 0.004), (0.085, 0.004), (0.085, 0)], (0.98, e * 0.900, 0.70), RX(HALF * e), 6)
    z = 1.405
    slab(s, S("plates", "202228"), q, 0.26, 1.16, 0.035, (0.10, 0, z + 0.015))
    for e, c in ((-1, "ff2030"), (1, "3060ff")):
        for i in range(3):
            box(s, Glow(c, 0.8), q, 0.20, 0.155, 0.105, (0.10, e * (0.16 + 0.175 * i), z + 0.03), 0.02)
        p = q @ Vector((0.10, e * 0.34, z + 0.10))
        s.live("siren", p.x, p.y, p.z, c, 100, 0 if e < 0 else 1)
    slab(s, S("plaster", "d8d8dc"), q, 0.16, 0.10, 0.08, (0.10, 0, z + 0.07))
    rod(s, S("plates", "202228"), q, [(1.5, 0.3, 0.95), (1.62, 0.3, 1.9)], 0.006, 4)


def walk_light(s, x, y, turn, col, z0=UP):
    """The little figure that says wait, or walk: which, the game changes (Live_swap)."""
    q, m = T(x, y, z0) @ RZ(turn), S("plates", "3a3c44")
    spun(s, m, q, [(0.13, 0), (0.12, 0.10), (0.050, 0.16), (0.045, 1.25), (0, 1.25)], steps=16)
    box(s, m, q, 0.30, 0.22, 0.60, (0, 0, 1.12), 0.02)
    slab(s, S("plaster", "0c0c10"), q, 0.25, 0.012, 0.54, (0, -0.112, 1.42))
    for z, c, k in ((1.55, "4c1410", "ff3020"), (1.29, "103c26", "30ff80")):
        g = Glow(c, 0.05)
        spun(s, g, q, [(0, 0.004), (0.026, 0.004), (0.026, 0)], (0, -0.119, z + 0.075), RX(HALF), 12)
        slab(s, g, q, 0.060, 0.004, 0.075, (0, -0.121, z + 0.010))
        for e in (-1, 1):
            slab(s, g, q @ T(e * 0.018, -0.121, z - 0.055) @ RY(e * (0.10 if z > 1.4 else 0.32)), 0.020, 0.004, 0.075)
        p = q @ Vector((0, -0.16, z))
        s.live("swap", p.x, p.y, p.z, k, 26, 0 if z > 1.4 else 1)
    box(s, S("plates", "c89030"), q, 0.11, 0.09, 0.17, (0.0, -0.06, 0.82), 0.012)
    spun(s, Glow(col, 2.0), q, [(0, 0.006), (0.022, 0.006), (0.022, 0)], (0.0, -0.107, 0.90), RX(HALF), 12)


def buckets(s, x, y, turn):
    """A drummer's kit: upturned buckets, a pan, a hat for the coins (who plays it: clips.py)."""
    q = T(x, y, 0) @ RZ(turn)
    tub = lambda c, a, b, r_, h: (spun(s, S("plaster", c), q, [(r_ * 1.18, 0), (r_ * 1.16, 0.03), (r_, h - 0.01), (r_ - 0.012, h), (0, h - 0.004)], (a, b, 0), None, 26),     # noqa: E731
                                  hoop(s, S("plaster", c), q, r_ * 1.15, 0.012, (a, b, h * 0.22), None, 26))
    tub("e8e4dc", -0.26, -0.52, 0.17, 0.40)
    tub("e07028", 0.14, -0.58, 0.17, 0.40)
    tub("3c70b0", 0.50, -0.40, 0.16, 0.36)
    tub("e8e4dc", -0.62, -0.30, 0.15, 0.30)
    spun(s, S("plates", "8c8e94"), q, [(0, 0), (0.12, 0), (0.15, 0.06), (0.156, 0.06)], (0.16, -0.98, 0.0), None, 22)
    set_fine.milk_crate(s, q)
    p = q @ T(-0.55, -0.95, 0) @ RZ(0.6)
    spun(s, S("canvas", "2c2430"), p, [(0.20, 0.0), (0.20, 0.012), (0.12, 0.018), (0.115, 0.12), (0.10, 0.12), (0.10, 0.03), (0, 0.03)], steps=20)
    for i in range(12):
        a = i * 2.4
        spun(s, S("brass", "e0c060"), p, [(0, 0.006), (0.013, 0.006), (0.013, 0)], (0.07 * math.cos(a), 0.07 * math.sin(a) * 0.8, 0.032 + 0.004 * (i % 3)), None, 8)


@set_places.place
def crossroads(s):
    """Where four crews' streets meet: every corner lit in somebody's colour."""
    s.ground(S("asphalt", "a0a0a8"), -30, -14, 30, 46, 0, 0.014, 1.5, step=0.5)
    pavement(s, 3.2, 3.4, 14.0, 7.9, AMBER)
    pavement(s, -14.0, 5.2, -3.2, 7.9, RED)
    pavement(s, 3.2, -9.0, 14.0, -3.3, BLUE)
    pavement(s, -14.0, -9.0, -3.2, -3.3, VIOLET)
    r = 0.9
    kerb(s, [(ROAD, BACK - 0.05)] + round_(ROAD + r, FAR + r, r, math.pi, 1.5 * math.pi) + [(6.2, FAR)], AMBER)
    kerb(s, [(6.2, FAR), (6.2, 3.7 + r)] + round_(6.2 + r, 3.7 + r, r, math.pi, 1.5 * math.pi) + [(14.0, 3.7)], AMBER)
    kerb(s, [(-14.0, FAR)] + round_(-ROAD - r, FAR + r, r, -HALF, 0) + [(-ROAD, BACK - 0.05)], RED)
    kerb(s, [(14.0, NEAR)] + round_(ROAD + r, NEAR - r, r, HALF, math.pi) + [(ROAD, -9.0)], BLUE)
    kerb(s, [(-ROAD, -9.0)] + round_(-ROAD - r, NEAR - r, r, 0, HALF) + [(-14.0, NEAR)], VIOLET)
    for a, b in ((-14.0, -ROAD), (ROAD, 14.0)):
        kerb(s, [(b, BACK), (a, BACK)])
    # the ring's edge: road blocks along the top with the patrol car between them, barriers along the bottom
    for i, (x, word) in enumerate(((-6.35, None), (-4.45, "KINGS"), (-2.55, "7X"), (2.65, "KO"), (4.55, "ZED"))):
        concrete_barrier(s, x, 5.42 if abs(x) > 3.4 else 5.60, (0.03, -0.02, 0.05, -0.06, 0.02)[i], ("a8a6ac", "b0aaa0", "a0a2aa")[i % 3], word, i)
        s.tube(Glow((RED, RED, "ff50a0", "ffd050", AMBER)[i], 3.2), [(x - 0.88, 5.50, 0.845), (x + 0.88, 5.50, 0.845)], 0.020, 6)
        s.lamp(x, 5.25, 0.86, (RED, RED, "ff50a0", "ffc050", AMBER)[i], 60, 0.2, 2.0, 5)
    for i, x in enumerate((-6.4, -4.25, -2.1, 0.05, 2.2, 4.35, 6.5)):
        steel_barrier(s, x, -3.98, 0.015 * math.sin(i * 2.3), (VIOLET, VIOLET, None, "ff50a0", None, BLUE, BLUE)[i], (None, "6c30a0", "a83860", None, "2c5898", None, "2c5898")[i], i)
    patrol(s, 0.05, 6.62, 0.07)
    # the corners
    stall(s, 8.35, 5.0, -0.10)
    for e in (-1, 1):
        speaker(s, T(-6.75 + e * 1.42, 6.75 + 0.05 * e, UP) @ RZ(-0.10 * e + 0.08), 0.92, 1.42)
    decks(s, T(-6.75, 6.62, UP) @ RZ(0.08))
    cable(s, [(-8.0, 7.2, UP + 0.02), (-7.4, 7.4, UP + 0.02), (-6.8, 7.1, UP + 0.02), (-6.6, 6.95, 0.5)], 0.016, "18181c", 20)
    cable(s, [(-5.3, 7.1, UP + 0.02), (-4.4, 7.4, UP + 0.02), (-3.5, 7.7, 0.06), (-3.0, 8.0, 0.03)], 0.016, "c86020", 24)
    walk_light(s, 3.72, 5.98, -0.25, AMBER)
    walk_light(s, -3.72, 5.98, 0.25, RED)
    walk_light(s, -5.45, -4.50, 0.10, VIOLET)
    walk_light(s, 4.95, -4.50, -0.10, BLUE)
    buckets(s, 2.78, -4.80, -0.95)
    s.touch("clang", 2.78, -4.8, 0.4, 0.6)
    s.touch("engine", 0.05, 6.62, 0.7, 1.1)
    s.touch("cheer", -4.6, 6.2, 0.9, 1.3)
    s.touch("cheer", 3.6, 6.2, 0.9, 1.3)
    s.touch("cheer", -1.6, -4.6, 0.9, 2.0)
    s.touch("sign", 8.35, 4.72, 0.6, 0.8)
    s.touch("steam", 2.55, -3.05, 0.05, 0.6)
    # the avenue behind: lanes, a kerb, and the shops across it, whose signs lie in the wet
    w = S("plaster", "8c8c92")
    for i in range(14):
        slab(s, w, T(-16 + 2.4 * i, 9.75, 0.012), 1.3, 0.12, 0.006)
    for x0, x1 in ((-15, -ROAD - 0.2), (ROAD + 0.2, 15)):
        slab(s, w, T((x0 + x1) / 2, 8.05, 0.012), x1 - x0, 0.10, 0.006)
    s.box(S("concrete", "8c8c94"), 0, 14.0, 0, 44, 4.4, 0.15, bevel=0.04)
    words = (["BAR"], ["ARCADE"], ["CLUB"], ["PIZZA"], ["TATTOO"], ["HOTEL"])
    for i, (x, c, tint) in enumerate(((-15.0, RED, "7c5a58"), (-9.0, "ff40a0", "6c5c7c"), (-3.0, BLUE, "5c6880"), (3.0, AMBER, "84705c"), (9.0, VIOLET, "6c5c7c"), (15.0, "40e0c0", "5c7470"))):
        s.box(S("brick", tint), x, 17.2, 0.15, 5.9, 3.4, 4.2, bevel=0.03)
        s.box(paint("City|" + tint), x, 17.4, 4.35, 5.8, 3.2, 12 + 3 * (i % 3), bevel=0)
        shopfront(s, T(x - 1.35, 15.5, 0.45), 2.0, 2.0, ("bottles", "games", "goods", "pies", "goods", "bottles")[i], colour="ffd0a0", power=26)
        shop_door(s, T(x + 0.45, 15.5, 0.15), 0.9, 2.1, ("6c2028", "3c2c5c", "2c3c5c", "2c5c3c", "4c2c4c", "2c4c4c")[i])
        s.sign(c, x, 15.25, 3.6, 4.4, 1.2, 0, words=words[i])
        s.neon(c, [(x - 2.8, 15.40, 2.72), (x + 2.8, 15.40, 2.72)], 0.05, holder=False)
        s.lamp(x, 13.6, 3.2, c, 560, 0.8, 0)
        s.lamp(x, 11.6, 2.2, c, 180, 1.0, 1.6, 8)
    for e, c in ((-1, "ff40a0"), (1, "40d0ff")):                       # (down each side street, where nobody looks: light, mostly)
        s.front(e * 17, 4, 5, 10, 14, "5a5a70")
        s.front(e * 17, -9, 5, 12, 14, "50506c")
        s.lamp(e * 11.5, 0.5, 4.0, c, 700, 1.2, 2.0, 10)
    s.skyline(40, 70, -60, 60, 8, 30, "44446a", 14, -4)
    # over the ring
    s.lamp(0, 2.6, 7, "8890e0", 520, 2.0, 1.6, 14)
    s.lamp(-5.2, 3.6, 4.2, RED, 210, 0.7, 2.4, 9)
    s.lamp(5.0, 3.4, 4.2, AMBER, 210, 0.7, 2.4, 9)
    s.lamp(-4.6, -2.6, 3.4, VIOLET, 200, 0.7, 2.4, 9)
    s.lamp(4.6, -2.8, 3.4, BLUE, 200, 0.7, 2.4, 9)
    s.lamp(-2.6, 5.0, 3.0, "ffd0c0", 120, 0.5, 0)                      # (on the crowd's faces)
    s.lamp(2.9, 5.0, 3.0, "ffe0b8", 120, 0.5, 0)
    s.lamp(-1.6, -3.2, 2.6, "d0b8ff", 90, 0.5, 0)


@set_table.own
def crossroads(s):                                                    # noqa: F811
    """On the road: the manhole everything meets at, the crossings, a skid; nothing loud under the cards."""
    f = set_table.Floor(s, *set_table._of(s, "asphalt"))
    w, dk = S("plaster", "6e6e76"), S("asphalt", "5c5c64")
    c = (0.0, 0.8)
    for r_, z in ((0.62, 0.012), (0.80, 0.004)):
        s.turned(paint("S|plates|808088|clean"), *c, 0, [(0, z + 0.012), (r_ - 0.03, z + 0.012), (r_, z)], 40)
    for k in range(4):
        f.ring(paint("S|plates|505058|clean"), 0.14 + 0.13 * k, 0.05, c, up=0.034)
    for k in range(8):
        a = TAU * k / 8
        f.band(paint("S|plates|505058|clean"), [(c[0] + 0.1 * math.cos(a), c[1] + 0.1 * math.sin(a)), (c[0] + 0.58 * math.cos(a), c[1] + 0.58 * math.sin(a))], 0.035, 0.034)
    for i in range(8):
        for x in (-5.45, 5.45):
            f.band(w, [(x - 0.55, -2.55 + 0.85 * i), (x + 0.55, -2.55 + 0.85 * i)], 0.42, worn=0.35)
    for x0, x1 in ((-14, -6.4), (6.4, 14)):                            # (down the middle of the side streets)
        for y in (0.72, 0.92):
            f.band(S("plaster", "c8a040"), [(x0, y), (x1, y)], 0.09, worn=0.3)
    for y, x0, x1 in ((NEAR + 0.26, -14, -ROAD - 0.9), (NEAR + 0.26, ROAD + 0.9, 14), (NEAR + 0.42, -14, -ROAD - 0.9), (NEAR + 0.42, ROAD + 0.9, 14)):
        f.band(S("plaster", "c8a040"), [(x0, y), (x1, y)], 0.07, worn=0.35)
    for i in range(18):                                               # (years of patches)
        x, y = s.r.uniform(-9, 9), s.r.uniform(-3.2, 9.5)
        if math.hypot(x / 4.9, (y - 1) / 4.3) > 1.05 and paved(x, y) < -0.5:
            slab(s, dk, T(x, y, 0.006) @ RZ(s.r.uniform(-0.2, 0.2)), s.r.uniform(0.5, 1.5), s.r.uniform(0.4, 1.2), 0.008)
    for d in (0, 0.75):
        f.band(S("plaster", "0c0c10"), [(3.9 * math.cos(0.09 * i + 3.5) + 1.6, (3.0 + d) * math.sin(0.09 * i + 3.5) + 2.4) for i in range(20)], 0.17, 0.010, worn=0.35)
    for x in (-2.4, 2.55):                                            # the drains the steam comes out of
        q = T(x, -3.05, 0.0)
        s.turned(S("plates", "707078"), 0, 0, 0, [(0, 0.014), (0.27, 0.014), (0.30, 0.004)], 30, q)
        for i in range(7):
            slab(s, paint("Paint|0.0|08080a"), q, 0.40 * math.sqrt(1 - ((i - 3) / 4.2) ** 2), 0.030, 0.004, (0, 0.066 * (i - 3), 0.016))
    s.steam(2.55, -3.05, 0.04, 0.55, 1.7, "c8b8e8")
    s.steam(-2.4, -3.05, 0.04, 0.45, 1.3, "d8b8e0")
    q = T(8.35, 5.0, UP) @ RZ(-0.10)
    for x, h in ((0.62, 1.34), (1.08, 1.26)):
        p = q @ Vector((x, 0.10, h))
        s.steam(p.x, p.y, p.z, 0.34, 1.1, "ffd8b0")


@set_fine.own
def crossroads(s, e):                                                 # noqa: F811
    e.lamps([(-7.6, 3.0, 2.6, "ff7050", 150), (7.8, 2.4, 2.6, "ffa060", 150), (-7.6, -1.4, 2.2, VIOLET, 150), (7.6, -1.6, 2.2, "50a0ff", 150), (-6.0, -4.9, 1.8, "ff60b0", 80), (5.8, -4.9, 1.8, "40c0ff", 80)])
    set_fine.car(s, -9.6, 1.9, 0.08, "d0a020", True)                  # a cab stuck at the end of the street, somebody's saloon at the other
    set_fine.car(s, 9.9, -0.9, math.pi - 0.06, "7a2430")
    set_fine.kiosk(s, -10.3, 4.95, 0.45)
    for x, y, a, t in ((5.7, -4.75, 0.35, "2450a0"), (6.5, -4.85, 0.30, "8a1c24"), (-5.7, -4.85, -0.35, "5a2c8c")):
        set_table.bike(s, x, y, HALF + a, t, 0.95, "ffe0b0")
    for x, y in ((-5.55, 4.9), (-6.9, 4.8), (5.75, 4.65), (5.6, 3.3), (-1.32, 5.55), (1.45, 5.5)):
        set_fine.cone(s, T(x, y, 0) @ RZ(x))
    bags(s, [(-4.6, 7.35), (-4.2, 7.25), (10.2, 6.9)])
    cartons(s, [(5.3, 7.2), (5.85, 7.35)])
    e.put(1, 0.42, set_fine.hydrant, on=set_fine.HARD, off=1.14)
    e.put(1, 0.42, set_fine.skateboard, off=1.05)
    e.put(1, 0.38, set_fine.boombox)
    e.put(2, 0.34, set_fine.milk_crate, nook=0.25)
    e.put(12, 0.22, set_fine.RUBBISH, nook=0.12)
    e.put(8, 0.20, [set_fine.takeaway, set_fine.spray, set_fine.newspaper], off=1.12)
    e.put(20, 0.12, set_fine.weeds(h=0.16), nook=0.12)
    e.put(3, 0.24, set_fine.rat, nook=0.12)
    e.put(8, 0.17, set_fine.pigeon, off=1.12)
    e.put(4, 0.17, set_fine.pigeon, "ledge", ("canvas",), (2.0, 3.0))
