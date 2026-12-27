# The ranked ladder's emblems (assets/ranks/<rank>.png): what a brawler has got hold of by then, from the gutter to the top of the city.
#   rookie        a cast-iron manhole cover, levered up out of the street
#   street_tough  brass knuckles in a loop of bicycle chain, a knife behind them
#   enforcer      a welded steel mask over crossed bats, nails and barbed wire
#   underboss     a viper round a dagger with an amethyst in its hilt
#   kingpin       a gold skull with a crown and a cigar, over crossed tommy guns
#   legend        a cut diamond in a burst of gold, crowned and winged
# Built with the totems' tools, lit like a jeweller's window, painted and inked like the cards (develop.py).
#   blender --background --factory-startup --python tools/blender/render_ranks.py -- <folder> <full|look> [rank]...     (none: all)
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
import detail                               # noqa: E402
import develop                              # noqa: E402
import film                                 # noqa: E402
import make_totems as mt                    # noqa: E402
import render_veterans as rv                # noqa: E402
import render_arena as ra                   # noqa: E402
import sculpt                               # noqa: E402
from make_totems import FACE_FRONT, TAU, at, ball, bolt, box, curve, gem, lathe, mat, outline, plate, put_parts, ring, star, tube   # noqa: E402

mt.add = rv.ADD
RANKS = {}
FAR = 17.0                                  # how far off the camera stands
FIT = 0.90                                  # how much of the picture the emblem fills (its light needs room round it)
MOVE = Matrix.Translation


def rank(glow):
    def add(fn):
        RANKS[fn.__name__] = (fn, glow)
        return fn
    return add


def spin(a, axis="Y"):
    return Matrix.Rotation(a, 4, axis)


# ── What they're made of ─────────────────────────────────────────────────────

def steel(name="Steel", c=(0.50, 0.55, 0.62), r=0.24):
    return mat(name, c, 1.0, r + 0.12, kind="forged")


def gold(name="Gold", c=(1.0, 0.60, 0.17), r=0.17):
    return mat(name, c, 1.0, r + 0.14, kind="forged")


def dark(name="Dark", c=(0.05, 0.052, 0.062), r=0.34):
    return mat(name, c, 0.9, r + 0.08, kind="forged")


def light(name, c, power=1.6):
    return mat(name, c, 0.0, 0.4, c, power, kind="glow")


def stone(name, *shades):
    """A cut stone's shades, from the facets in the dark to the ones that catch the light: it's drawn with them (cut)."""
    return [mat("%s%d" % (name, i), tuple(v * 0.40 for v in c), 0.0, 0.22, c, 0.62, kind="plain") for i, c in enumerate(shades)]


LIGHT = Vector((-0.50, -0.55, 0.67))


def cut(bm, shades, matrix, seed=1, round_=False):
    """A stone's facets, each in the shade the light gives it, and now and then in another: that's what makes it sparkle.
    round_: it's seen from any side, not only from the front."""
    rng = random.Random(seed)
    turn = matrix.to_3x3()
    bm.normal_update()
    sets = [[] for _ in shades]
    seen = [f for f in sorted(bm.faces, key=lambda f: tuple(round(v, 4) for v in f.calc_center_median())) if round_ or (turn @ f.normal).y < 0.05]
    lit = {f: (turn @ f.normal).normalized().dot(LIGHT) + rng.uniform(-0.42, 0.42) for f in seen}
    for i, f in enumerate(sorted(seen, key=lambda f: lit[f])):      # (as many in the dark as in the light, but few that flash)
        sets[min(len(shades) - 1, int((i + 0.5) / len(seen) * (len(shades) - 0.45)))].append([v.co.copy() for v in f.verts])
    bm.free()
    for faces, m in zip(sets, shades):
        if faces:
            b = bmesh.new()
            for f in faces:
                b.faces.new([b.verts.new(p) for p in f])
            mt.add(b, m, "Body", 0.0, False, matrix)


def drop(shape, deep, shades, matrix, seed=1):
    """A small stone: an outline of (x, z), its facets meeting at a point toward us."""
    bm = bmesh.new()
    top = bm.verts.new((0, -deep * 0.5, sum(z for _, z in shape) / len(shape)))
    v = [bm.verts.new((x, 0, z)) for x, z in shape]
    for a, b in zip(v, v[1:] + v[:1]):
        bm.faces.new((a, b, top))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if sum((f.normal.y if f.normal.length else 0) for f in bm.faces) > 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    cut(bm, shades, matrix, seed)


# ── Parts ────────────────────────────────────────────────────────────────────

def mesh(verts, faces, material, matrix=None, smooth=False, bevel=0.0):
    bm = bmesh.new()
    v = [bm.verts.new(p) for p in verts]
    for f in faces:
        if len(set(f)) > 2:
            bm.faces.new([v[i] for i in dict.fromkeys(f)])
    return mt.add(bm, material, "Body", bevel, smooth, matrix)


def blade(line, widths, thick, material, matrix=None, fuller=None):
    """A blade along a line of (x, z): a ridge down its middle, sharp both sides. widths: (left, right) at each point."""
    pts = [Vector((x, 0, z)) for x, z in line]
    v, f = [], []
    n = len(pts)
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        s = Vector((d.z, 0, -d.x))
        a, b = widths[i] if isinstance(widths[i], tuple) else (widths[i], widths[i])
        t = thick * min(1.0, (a + b) / max(1e-3, max(sum(w) if isinstance(w, tuple) else 2 * w for w in widths)) * 1.5)
        v += [p - s * a, p + Vector((0, -t, 0)), p + s * b, p + Vector((0, t, 0))]
    for i in range(n - 1):
        for k in range(4):
            j = (k + 1) % 4
            f.append((i * 4 + k, i * 4 + j, i * 4 + 4 + j, i * 4 + 4 + k))
    f += [(0, 1, 2, 3), (n * 4 - 1, n * 4 - 2, n * 4 - 3, n * 4 - 4)]
    return mesh(v, f, material, matrix)


def feather(length, width, thick, material, shaft, matrix, bend=0.12, cuts=3, seed=0):
    """A feather of beaten metal, pointing up: ridged, its edge split here and there, a shaft down it."""
    rng = random.Random(seed)
    n = 12
    line = [(bend * length * (i / n) ** 2, length * i / n) for i in range(n + 1)]
    prof = [0.34, 0.62, 0.80, 0.92, 0.98, 1.0, 1.0, 0.97, 0.91, 0.80, 0.62, 0.36, 0.02]
    w = [(prof[i] * width * 0.5 * 0.82, prof[i] * width * 0.5) for i in range(n + 1)]
    for c in rng.sample(range(4, 11), cuts):
        side = rng.random() < 0.65
        a, b = w[c]
        w[c] = (a * (1.0 if side else 0.66), b * (0.66 if side else 1.0))
    blade(line, w, thick, material, matrix)
    tube([(x, -thick * 1.05, z) for x, z in line[:-1]], [0.030 * width ** 0.5 * (1 - 0.7 * i / n) for i in range(n)], shaft, 8, matrix=matrix)
    # the barbs, cut into it either side of the shaft
    for i in range(1, n - 1):
        for s in (-1, 1):
            x, z = line[i]
            e = prof[i + 1] * width * 0.5 * (0.9 if s > 0 else 0.74)
            q = line[min(i + 1, n)]
            tube([(x + 0.02 * s, -thick * 0.98, z), (q[0] + s * e * 0.86, -thick * 0.16, q[1] + length / n * 0.4)], [0.010, 0.004], shaft, 5, False, matrix)


def chain(path, thick, material, matrix=None, step=None):
    """Forged links along a line of points: every other one turned on its side."""
    step = step or thick * 5.2
    run, p = [], 0.0
    pts = [Vector(q) for q in path]
    total = sum((b - a).length for a, b in zip(pts, pts[1:]))
    n = max(2, round(total / step))
    def spot(d):
        for a, b in zip(pts, pts[1:]):
            l = (b - a).length
            if d <= l or b is pts[-1]:
                return a.lerp(b, min(1.0, d / max(l, 1e-6))), (b - a).normalized()
            d -= l
    for i in range(n):
        c, d = spot(total * (i + 0.5) / n)
        rot = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        L, R = step * 0.44, thick * 1.55
        shape = [(R * math.cos(a), 0, (L if math.sin(a) >= 0 else -L) + R * math.sin(a)) for a in [TAU * k / 20 for k in range(20)]]
        m = (matrix or Matrix.Identity(4)) @ MOVE(c) @ rot @ spin(TAU / 4 * (i % 2) + 0.12, "Z")
        loop(shape, thick, material, m)


def loop(points, r, material, matrix=None, sides=10):
    """A closed bar through these points."""
    pts = [Vector(p) for p in points]
    n = len(pts)
    mid = sum(pts, Vector()) / n
    nrm = sum(((a - mid).cross(b - mid) for a, b in zip(pts, pts[1:] + pts[:1])), Vector()).normalized()
    v, f = [], []
    for i, p in enumerate(pts):
        d = (pts[(i + 1) % n] - pts[i - 1]).normalized()
        s = d.cross(nrm).normalized()
        v += [p + s * r * math.cos(TAU * k / sides) + nrm * r * math.sin(TAU * k / sides) for k in range(sides)]
    for i in range(n):
        for k in range(sides):
            j, q = (k + 1) % sides, (i + 1) % n
            f.append((i * sides + k, i * sides + j, q * sides + j, q * sides + k))
    return mesh(v, f, material, matrix, True)


def brilliant(r, deep, material, matrix, sides=8, table=0.52):
    """A cut stone facing us: table, crown and girdle, and what's behind them."""
    bm = bmesh.new()
    for i in range(sides):
        a = TAU * (i + 0.5) / sides
        bm.verts.new((r * table * math.cos(a), -deep * 0.42, r * table * math.sin(a)))
        a = TAU * i / sides
        bm.verts.new((r * 0.80 * math.cos(a), -deep * 0.24, r * 0.80 * math.sin(a)))
    for i in range(sides * 2):
        a = TAU * i / (sides * 2)
        for y in (0.0, 0.05):
            bm.verts.new((r * math.cos(a), deep * y, r * math.sin(a)))
    bm.verts.new((0, deep * 0.7, 0))
    bm.verts.new((0, -deep * 0.46, 0))      # (its table is a very flat star: what's seen down through it)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    cut(bm, material, matrix, sides)


def diamond(r, shades, matrix):
    """The stone everybody draws: its table on top, its point down."""
    bm = bmesh.new()
    for n, r_, z, off in ((8, 0.56, 0.40, 0.5), (8, 0.84, 0.20, 0.0), (16, 1.0, 0.0, 0.0), (16, 0.985, -0.05, 0.0), (8, 0.56, -0.52, 0.5)):
        for i in range(n):
            a = TAU * (i + off) / n
            bm.verts.new((r * r_ * math.cos(a), r * r_ * math.sin(a), r * z))
    bm.verts.new((0, 0, -1.06 * r))
    bmesh.ops.convex_hull(bm, input=bm.verts)
    cut(bm, shades, matrix, 5)


def medal(r, face, rim, line, lit, matrix, rays=36):
    """What the thin ones hang on: a dark round shield, a burst beaten into it, a riveted rim and a tube of light inside that."""
    lathe([(0, 0.06), (r * 0.99, 0.06), (r, 0.02), (r, -0.10), (0, -0.10)], face, 96, matrix=matrix @ FACE_FRONT)
    for i in range(rays):
        a = TAU * i / rays
        w = math.pi / rays
        shape = [(r * 0.16 * math.sin(-w * 0.5), r * 0.16), (r * 0.80 * math.sin(-w), r * 0.80), (r * 0.80 * math.sin(w), r * 0.80), (r * 0.16 * math.sin(w * 0.5), r * 0.16)]
        if i % 2:
            plate(shape, 0.05, line, 0.006, matrix @ spin(a) @ MOVE((0, -0.075, 0)))
    lathe([(r * 0.87, 0.05), (r * 0.88, 0.15), (r * 0.91, 0.18), (r * 0.98, 0.18), (r * 1.02, 0.13), (r * 1.03, 0.0), (r * 1.0, -0.12), (r * 0.87, -0.05)], rim, 96, matrix=matrix @ FACE_FRONT)
    ring(r * 0.835, 0.030, lit, matrix @ MOVE((0, -0.10, 0)), steps=96, sides=8)
    for i in range(24):
        a = TAU * (i + 0.5) / 24
        ball(0.042, rim, matrix @ spin(a) @ MOVE((0, -0.19, r * 0.945)), scale=(1, 0.7, 1))


def set_stone(r, material, metal, matrix, claws=6, sides=8, deep=None):
    """A stone in its setting: a collar, claws over its edge, beads round it."""
    brilliant(r, deep or r * 1.1, material, matrix @ MOVE((0, -r * 0.22, 0)), sides)
    ring(r * 1.10, r * 0.15, metal, matrix, steps=48, sides=10)
    ring(r * 1.28, r * 0.055, metal, matrix, steps=48, sides=8)
    for i in range(claws):
        a = TAU * (i + 0.5) / claws
        c, s = math.cos(a), math.sin(a)
        tube([(r * 1.16 * c, 0.02, r * 1.16 * s), (r * 1.04 * c, -r * 0.24, r * 1.04 * s), (r * 0.86 * c, -r * 0.40, r * 0.86 * s)], [r * 0.10, r * 0.10, r * 0.055], metal, 10, matrix=matrix)


def pips(n, y, z, face, edge, lit, span=0.40):
    """The plate at its foot: a stud for each rung of the ladder."""
    w = span * n / 2 + 0.24
    m = at(0, y, z)
    shape = [(-w, 0.20), (w, 0.20), (w + 0.26, 0.0), (w, -0.24), (0.16, -0.24), (0, -0.40), (-0.16, -0.24), (-w, -0.24), (-w - 0.26, 0.0)]
    plate(shape, 0.24, face, 0.03, m)
    outline(shape, 0.045, edge, m @ at(0, -0.12, 0))
    for s in (-1, 1):       # (its folded ends)
        ball(0.062, edge, m @ at(s * (w + 0.26), -0.12, 0))
    for i in range(n):
        x = (i - (n - 1) / 2) * span
        gem(star(5, 0.205, 0.090), 0.16, edge, matrix=m @ at(x, -0.13, -0.018))
        gem(star(5, 0.135, 0.058), 0.17, lit, matrix=m @ at(x, -0.18, -0.018))


def nail(r, length, material, matrix):
    """Driven in: its shaft along +Z from the origin, its head bent a little."""
    tube([(0, 0, -0.1), (0, 0, length * 0.7), (r * 0.8, 0, length)], [r, r * 0.95, r * 0.9], material, 8, matrix=matrix)
    lathe([(0, length), (r * 2.3, length), (r * 2.4, length + r * 0.5), (r * 1.4, length + r), (0, length + r * 1.05)], material, 12, matrix=matrix @ MOVE((r * 0.8, 0, 0)))


def barbed(path, r, material, matrix, every=0.24, seed=0):
    """Two wires twisted round each other, a knot of barbs every so often."""
    rng = random.Random(seed)
    pts = curve(path, 90)
    for w in (0, 1):
        line = []
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            s = d.cross(Vector((0.3, 1, 0.2))).normalized()
            u = d.cross(s)
            a = i * 0.9 + w * math.pi
            line.append(p + (s * math.cos(a) + u * math.sin(a)) * r * 1.05)
        for k in range(0, len(line) - 1, 15):
            tube(line[k:k + 16], [r] * len(line[k:k + 16]), material, 6, matrix=matrix)
    gone, last = 0.0, 0.0
    for a, b in zip(pts, pts[1:]):
        gone += (b - a).length
        if gone - last > every:
            last = gone
            d = (b - a).normalized()
            for k in range(4):
                q = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
                q = (q - d * q.dot(d)).normalized()
                tube([b - q * r * 2, b + q * 0.17], [r * 1.05, 0.002], material, 6, False, matrix)
            for k in range(3):
                ring(r * 2.3, r * 0.8, material, matrix @ MOVE(b + d * (k - 1) * r * 1.6) @ d.to_track_quat("Y", "Z").to_matrix().to_4x4(), steps=14, sides=6)


def crown(r, tall, metal, cap, gems, matrix, points=7, squash=0.8, pearls=None):
    """A crown standing on the origin: a jewelled band, points like lilies with a stone in each, a cap inside it."""
    m0 = matrix @ Matrix.Diagonal((1, squash, 1, 1))
    lathe([(r * 0.93, 0.0), (r * 1.06, 0.0), (r * 1.10, 0.05), (r * 1.05, 0.09), (r * 1.03, 0.12), (r * 1.03, 0.36), (r * 1.06, 0.39), (r * 1.10, 0.43), (r * 1.05, 0.48), (r * 0.94, 0.48)], metal, 64, matrix=m0)
    for i in range(44):
        a = TAU * i / 44
        for z in (0.05, 0.43):
            ball(0.034, metal, m0 @ MOVE((r * 1.10 * math.sin(a), -r * 1.10 * math.cos(a), z)))
    for i in range(points * 2):
        a = TAU * i / (points * 2)
        if math.cos(a) < -0.25:
            continue
        q = m0 @ spin(a, "Z") @ MOVE((0, -r * 1.05, 0.24))
        if i % 2 == 0:
            set_stone(0.115, gems[0], metal, q, 4)
        else:
            drop([(0, 0.13), (0.075, 0), (0, -0.13), (-0.075, 0)], 0.17, gems[-1], q, i)
            outline([(0, 0.15), (0.09, 0), (0, -0.15), (-0.09, 0)], 0.017, metal, q @ at(0, 0.01, 0))
    if cap:
        ball(r * 0.80, cap, m0 @ MOVE((0, 0.05, 0.40)), scale=(1, 1, tall * 0.62 / r))
    for i in range(points):
        a = TAU * i / points
        big = 1.0 if i % 2 == 0 or points % 2 else 0.8
        h = tall * big
        q = m0 @ spin(a, "Z") @ MOVE((0, -r * 1.0, 0.44)) @ spin(0.16, "X")
        half = [(0.0, 0.0), (r * 0.44, 0.0), (r * 0.30, h * 0.20), (r * 0.17, h * 0.34), (r * 0.15, h * 0.44), (r * 0.33, h * 0.50), (r * 0.40, h * 0.62), (r * 0.31, h * 0.70), (r * 0.17, h * 0.66), (r * 0.14, h * 0.78), (0.0, h)]
        shape = half[1:] + [(-x, z) for x, z in reversed(half[1:-1])]
        plate(shape, 0.085, metal, 0.02, q)
        outline(shape, 0.020, metal, q @ at(0, -0.045, 0))
        drop([(0, 0.19 * big), (0.095, 0), (0, -0.19 * big), (-0.095, 0)], 0.24, gems[0], q @ at(0, -0.05, h * 0.52), i)
        ball(0.080 * big, pearls or metal, q @ at(0, 0, h + 0.055))
        for s in (-1, 1):
            ball(0.045, metal, q @ at(s * r * 0.41, 0, h * 0.62))


# ── The six ──────────────────────────────────────────────────────────────────

@rank("aab4c4")
def rookie():
    iron = mat("Iron", (0.235, 0.245, 0.27), 1.0, 0.42, kind="metal")
    worn = mat("IronWorn", (0.36, 0.37, 0.40), 1.0, 0.30, kind="metal")
    old = mat("IronRust", (0.24, 0.10, 0.04), 0.6, 0.7, kind="rust")
    bar = mat("CrowbarPaint", (0.33, 0.035, 0.025), 0.4, 0.42, kind="paint")
    tape = mat("TapeCloth", (0.55, 0.51, 0.42), 0.0, 0.85, kind="cloth")
    glow = light("Street", (0.62, 0.78, 1.0), 0.9)
    done = put_parts()
    R = 1.62
    F = FACE_FRONT
    lathe([(0, 0.10), (R * 0.985, 0.10), (R, 0.085), (R, -0.12), (0, -0.12)], iron, 96, matrix=F)
    lathe([(R * 0.90, 0.10), (R * 0.90, 0.19), (R * 0.985, 0.19), (R, 0.17), (R, 0.06), (R * 0.9, 0.06)], worn, 96, matrix=F)
    for r0, h in ((0.66, 0.17), (0.40, 0.17)):
        lathe([(R * r0, 0.09), (R * r0, h), (R * (r0 + 0.045), h), (R * (r0 + 0.045), 0.09)], worn, 72, matrix=F)
    # The tread: raised blocks in rings, as they're cast
    for r0, n, w, l in ((0.79, 40, 0.115, 0.23), (0.535, 26, 0.11, 0.17)):
        for i in range(n):
            a = TAU * (i + 0.5) / n
            box((w, 0.10, l), worn, 0.022, spin(a) @ MOVE((0, -0.145, R * r0)))
    for i in range(20):
        a = TAU * i / 20
        ball(0.050, worn, spin(a) @ MOVE((0, -0.19, R * 0.943)), scale=(1, 0.6, 1))
    for a in (0.62, 0.62 + math.pi):    # the holes it's lifted by
        m = spin(a) @ MOVE((0, -0.11, R * 0.79))
        plate([(0.16 * math.cos(TAU * k / 20), (0.09 if math.sin(TAU * k / 20) >= 0 else -0.09) + 0.13 * math.sin(TAU * k / 20)) for k in range(20)], 0.16, dark("Hole", (0.006, 0.006, 0.008), 0.6), 0.0, m)
        loop([(0.17 * math.cos(TAU * k / 24), -0.09, (0.09 if math.sin(TAU * k / 24) >= 0 else -0.09) + 0.14 * math.sin(TAU * k / 24)) for k in range(24)], 0.032, worn, m)
    # In the middle, what every one of them starts with: one chevron, bolted on
    paint = mat("StreetPaint", (0.80, 0.30, 0.045), 0.2, 0.5, kind="paint")
    lathe([(0, 0.13), (R * 0.40, 0.13), (R * 0.40, 0.09), (0, 0.09)], dark("Hub", (0.030, 0.032, 0.040), 0.5), 72, matrix=F)
    shape = [(0, 0.02), (0.46, 0.30), (0.46, -0.02), (0, -0.32), (-0.46, -0.02), (-0.46, 0.30)]
    plate(shape, 0.14, paint, 0.03, at(0, -0.20, 0.0))
    outline(shape, 0.030, worn, at(0, -0.27, 0.0))
    for i in range(6):
        a = TAU * (i + 0.5) / 6
        bolt(0.56 * R * 0.0 + 0.535 * math.cos(a), 0.535 * math.sin(a), -0.13, 0.055, worn)
    # A crack right through it, light coming up from below, and a corner gone
    rng = random.Random(3)
    x, z, line = R * 0.70, R * 0.72, []
    while x > 0.36:
        line.append((x, -0.115, z))
        x, z = x - rng.uniform(0.10, 0.2), z - rng.uniform(0.08, 0.26)
    tube(line, [0.034 + 0.016 * rng.random() for _ in line], glow, 6, False, Matrix.Identity(4))
    for (ax, _, az), (bx, _, bz) in zip(line, line[1:]):
        for s in (-1, 1):
            tube([(ax + 0.05 * s, -0.13, az - 0.03 * s), (bx + 0.05 * s, -0.13, bz - 0.03 * s)], [0.022, 0.026], old, 5, False)
    done(spin(-0.10, "X") @ spin(0.16, "Z"))
    # The crowbar under it, wound with tape where it's held
    m = MOVE((0, 0.34, 0.02)) @ spin(0.80)
    path = curve([(0, 0, -2.35), (0, 0, -1.2), (0, 0, 0.6), (0, 0, 1.75), (0.05, 0, 2.10), (0.27, 0, 2.34), (0.52, 0, 2.30), (0.70, 0, 2.08)], 60)
    lens = len(path)
    tube([tuple(p) for p in path], [0.118] * (lens - 6) + [0.115, 0.112, 0.105, 0.10, 0.09, 0.075], bar, 6, matrix=m)
    for s in (-1, 1):       # its claw, and its flat end
        blade([(0.62 + 0.05 * s, 2.20), (0.74 + 0.09 * s, 2.0), (0.80 + 0.12 * s, 1.80)], [0.09, 0.075, 0.02], 0.06, worn, m)
    blade([(0, -2.30), (0, -2.46), (0, -2.62)], [0.12, 0.17, 0.16], 0.055, worn, m)
    for i in range(9):
        ring(0.135 + 0.006 * (i % 2), 0.052, tape, m @ MOVE((0, 0, -2.06 + i * 0.075)) @ FACE_FRONT @ spin(0.16 * (1 if i % 2 else -1), "X"), steps=24, sides=8)
    pips(1, -0.42, -1.72, iron, worn, glow)


@rank("37e05a")
def street_tough():
    brass = mat("KnuckleBrass", (0.86, 0.50, 0.15), 1.0, 0.22, kind="forged")
    st = steel("ChainSteel", (0.36, 0.38, 0.42), 0.30)
    dk = dark("ChainDark", (0.10, 0.105, 0.12), 0.36)
    blade_ = steel("Blade", (0.70, 0.74, 0.80), 0.14)
    glow = light("Neon", (0.05, 1.0, 0.16), 2.4)
    grip = mat("GripLacquer", (0.012, 0.075, 0.03), 0.2, 0.2, kind="lacquer")
    # A bicycle chain, joined into a loop
    R, n = 1.62, 30
    for i in range(n):
        a, b = TAU * i / n, TAU * (i + 1) / n
        p, q = Vector((R * math.cos(a), 0, R * math.sin(a))), Vector((R * math.cos(b), 0, R * math.sin(b)))
        d = q - p
        l, out = d.length, 0.13 if i % 2 else 0.075
        r = 0.165 if i % 2 else 0.150
        side = []
        for k in range(9):
            t = -math.pi / 2 + math.pi * k / 8
            side.append((r * math.cos(t) + l / 2, r * math.sin(t)))
        waist = [(l * 0.12, r * 0.60), (-l * 0.12, r * 0.60)]
        shape = side + waist + [(-x, -z) for x, z in side] + [(-l * 0.12, -r * 0.60), (l * 0.12, -r * 0.60)]
        m = MOVE((p + q) / 2) @ spin(-math.atan2(d.z, d.x))
        plate(shape, 0.055, st if i % 2 else dk, 0.012, m @ MOVE((0, -out, 0)))
        plate(shape, 0.055, st if i % 2 else dk, 0.012, m @ MOVE((0, out, 0)))
        lathe([(0, 0.20), (0.055, 0.20), (0.075, 0.18), (0.075, -0.20), (0, -0.20)], st, 14, matrix=MOVE(p) @ FACE_FRONT)
        lathe([(0.10, 0.07), (0.125, 0.06), (0.125, -0.06), (0.10, -0.07)], blade_, 18, matrix=MOVE(p) @ FACE_FRONT)
    ring(R - 0.245, 0.040, glow, at(0, 0.0, 0), steps=96, sides=10)
    face, ray = dark("ShieldDark", (0.020, 0.026, 0.024), 0.5), dark("ShieldRay", (0.045, 0.080, 0.055), 0.45)
    lathe([(0, 0.0), (R - 0.10, 0.0), (R - 0.10, -0.08), (0, -0.08)], face, 96, matrix=at(0, 0.10, 0) @ FACE_FRONT)
    for i in range(15):
        a, w = TAU * i / 15, math.pi / 30
        plate([(0.10 * math.sin(-w), 0.1), ((R - 0.27) * math.sin(-w), R - 0.27), ((R - 0.27) * math.sin(w), R - 0.27), (0.10 * math.sin(w), 0.1)], 0.04, ray, 0.0, spin(a) @ at(0, 0.08, 0))
    # A switchblade behind, open
    m = MOVE((0, 0.42, 0)) @ spin(-0.86)
    blade([(0, 0.25), (0, 0.9), (0.0, 1.5), (0.03, 2.0), (0.12, 2.42)], [(0.15, 0.17), (0.15, 0.20), (0.13, 0.20), (0.07, 0.14), (0.0, 0.01)], 0.055, blade_, m)
    plate([(-0.18, -2.05), (-0.05, -2.2), (0.16, -2.12), (0.20, -1.2), (0.17, 0.2), (0.24, 0.32), (0.20, 0.42), (-0.22, 0.42), (-0.24, 0.30), (-0.17, 0.2), (-0.20, -1.1)], 0.16, grip, 0.04, m)
    for x, z in ((0, 0.05), (0, -1.75), (0, -1.3)):
        lathe([(0, 0.115), (0.05, 0.11), (0.065, 0.08), (0, 0.08)], brass, 14, matrix=m @ at(x, 0, z) @ FACE_FRONT)
    # The knuckles: one casting
    done = put_parts()
    tmp = brass
    parts = []
    xs = (-0.96, -0.32, 0.32, 0.96)
    for i, x in enumerate(xs):
        z = 0.30 + (0.10 if i in (1, 2) else 0.0)
        parts.append(ring(0.330, 0.128, tmp, at(x, 0, z), steps=48, sides=14, flat=1.35))
        parts.append(ball(0.20, tmp, at(x, 0, z + 0.40), scale=(1.15, 1.0, 0.95)))      # what lands first
    bar_ = [(-1.16, 0, -0.52), (-0.75, 0, -0.66), (-0.3, 0, -0.71), (0.3, 0, -0.71), (0.75, 0, -0.66), (1.16, 0, -0.52)]
    parts.append(tube(bar_, [0.16, 0.185, 0.195, 0.195, 0.185, 0.16], tmp, 16, flat=1.1))
    for s in (-1, 1):
        parts.append(tube([(1.18 * s, 0, 0.12), (1.30 * s, 0, -0.18), (1.17 * s, 0, -0.52)], [0.12, 0.125, 0.15], tmp, 14, flat=1.3))
        parts.append(tube([(0.42 * s, 0, 0.05), (0.33 * s, 0, -0.3), (0.40 * s, 0, -0.66)], [0.13, 0.095, 0.15], tmp, 14, flat=1.3))
    parts.append(tube([(-0.9, 0, 0.02), (0, 0, 0.06), (0.9, 0, 0.02)], [0.10, 0.12, 0.10], tmp, 12, flat=1.2))
    sculpt.fuse(parts, 0.026, 5, faces=60000)
    for i, x in enumerate(xs):      # a spike on each, a star cut into the bar
        z = 0.30 + (0.10 if i in (1, 2) else 0.0) + 0.52
        lathe([(0.115, -0.03), (0.12, 0.03), (0.085, 0.07), (0.0, 0.30)], blade_, 20, matrix=at(x, 0, z))
        ring(0.325, 0.020, dk, at(x, -0.125, z - 0.52), steps=48, sides=8)
        ring(0.462, 0.016, dk, at(x, -0.075, z - 0.52), steps=48, sides=8)
    for x in (-0.72, 0.0, 0.72):
        gem(star(5, 0.125, 0.055), 0.10, dk, matrix=at(x, -0.205, -0.67 - 0.03 * (x == 0)))
    done(MOVE((0, -0.40, 0.03)) @ spin(-0.12) @ spin(0.10, "X") @ Matrix.Scale(1.10, 4))
    pips(2, -0.55, -1.66, dk, brass, glow)


@rank("35b6ff")
def enforcer():
    st = steel("MaskSteel", (0.50, 0.56, 0.64), 0.25)
    pale = steel("Bright", (0.74, 0.79, 0.86), 0.15)
    dk = dark("MaskDark", (0.055, 0.062, 0.078), 0.36)
    wood = mat("BatWood", (0.40, 0.22, 0.095), 0.0, 0.42, kind="wood")
    tape = mat("BatTape", (0.028, 0.032, 0.045), 0.0, 0.7, kind="leather")
    wire = steel("Wire", (0.42, 0.44, 0.48), 0.3)
    glow = light("Eyes", (0.05, 0.52, 1.0), 3.2)
    # Two bats, crossed behind
    for s in (False, True):
        m = at(0, 0.62 if s else 0.34, -0.10, flip=s) @ spin(0.70)
        prof = [(0, -2.50), (0.17, -2.49), (0.205, -2.42), (0.18, -2.35), (0.105, -2.28), (0.105, -1.0), (0.135, -0.2), (0.21, 0.75), (0.285, 1.45), (0.305, 1.95), (0.285, 2.22), (0.20, 2.36), (0, 2.40)]
        lathe(prof, wood, 36, matrix=m)
        for i in range(15):
            ring(0.112, 0.034, tape, m @ MOVE((0, 0, -2.2 + i * 0.066)) @ FACE_FRONT @ spin(0.22, "X"), steps=20, sides=8)
        for i in range(17):
            a, z = i * 2.4 + s, 1.22 + 0.065 * i
            r = 0.27 + 0.02 * min(1.0, (z - 1.2) * 2)
            nail(0.026, 0.26, pale, m @ MOVE((r * 0.9 * math.cos(a), r * 0.9 * math.sin(a), z)) @ Vector((math.cos(a), math.sin(a), 0.25)).to_track_quat("Z", "Y").to_matrix().to_4x4())
        coil = [(0.325 * math.cos(k * 0.8), 0.325 * math.sin(k * 0.8), 0.72 + k * 0.052) for k in range(30)]
        barbed([Vector(p) for p in coil], 0.017, wire, m, 0.42, 3 + s)
        for z in (0.55, -0.95):
            ring(0.20 if z > 0 else 0.118, 0.034, st, m @ MOVE((0, 0, z)) @ FACE_FRONT, steps=28, sides=8)
    # The mask: beaten plate, cut and welded
    done = put_parts()
    b = lambda r, x, y, z, s=(1, 1, 1), t=None: ball(r, st, (t or Matrix.Identity(4)) @ MOVE((x, y, z)), scale=s)
    parts = [b(1.0, 0, 0.22, 0.34, (1.0, 0.92, 1.05)), b(0.86, 0, 0.0, -0.28, (0.92, 0.88, 1.12)), b(0.50, 0, -0.38, -0.86, (0.95, 0.75, 0.86)),
             tube([(0, -0.62, 1.10), (0, -0.80, 0.62), (0, -0.94, 0.30), (0, -1.00, -0.08), (0, -0.92, -0.22)], [0.09, 0.115, 0.12, 0.145, 0.10], st, 14)]
    def side(m):
        return [tube([(0.04, -0.86, 0.36), (0.34, -0.86, 0.47), (0.66, -0.66, 0.60), (0.88, -0.30, 0.66)], [0.13, 0.15, 0.145, 0.10], st, 14, matrix=m),
                tube([(0.22, -0.72, -0.16), (0.50, -0.66, -0.20), (0.78, -0.42, -0.06), (0.92, -0.05, 0.10)], [0.12, 0.17, 0.16, 0.10], st, 14, matrix=m),
                tube([(0.80, -0.18, -0.22), (0.68, -0.30, -0.72), (0.42, -0.52, -1.12), (0.0, -0.66, -1.24)], [0.14, 0.15, 0.15, 0.14], st, 14, matrix=m)]
    parts += sculpt.both(side)
    cuts = []
    def slit(m):
        q = m @ MOVE((0.42, -0.85, 0.165)) @ spin(-0.30)
        return [plate([(-0.30, -0.055), (-0.22, -0.13), (0.14, -0.115), (0.33, 0.03), (0.30, 0.115), (-0.08, 0.06)], 1.3, st, 0.0, q)]
    cuts += sculpt.both(slit)
    for x in (-0.34, -0.17, 0.0, 0.17, 0.34):       # breathing slots
        h = 0.27 - 0.22 * abs(x)
        cuts.append(plate([(0.038 * math.cos(TAU * k / 14), (h if math.sin(TAU * k / 14) >= 0 else -h) + 0.045 * math.sin(TAU * k / 14)) for k in range(14)], 1.3, st, 0.0, at(x, -0.90, -0.72 + 0.05 * abs(x))))
    sculpt.fuse(parts, 0.022, 6, cuts, [(0.012, 0.35)], 90000)
    ball(0.80, dk, MOVE((0, 0.06, -0.10)), scale=(0.98, 0.82, 1.30))
    for s in (-1, 1):
        q = MOVE((0.42 * s, -0.60, 0.165)) @ spin(-0.30 * s)
        plate([(-0.30, -0.10), (0.30, -0.10), (0.30, 0.10), (-0.30, 0.10)], 0.05, glow, 0.0, q)
    # its plates: a brow band riveted on, a crest of spikes, the seam where it was welded
    band = [Vector((0.97 * math.sin(a), 0.20 - 0.95 * math.cos(a), 0.86 - 0.05 * math.cos(a))) for a in [-1.45 + 2.9 * i / 24 for i in range(25)]]
    for i in range(24):
        p, q = band[i], band[i + 1]
        d = q - p
        m = MOVE((p + q) / 2) @ spin(math.atan2(d.y, d.x), "Z") @ spin(-0.42, "X")
        box((d.length * 1.1, 0.075, 0.26), dk, 0.014, m)
        if i % 3 == 1:
            lathe([(0, 0.10), (0.03, 0.095), (0.055, 0.06), (0.06, 0.03), (0, 0.03)], pale, 14, matrix=m @ FACE_FRONT)
    for off in (-0.145, 0.145):
        tube([tuple(p + Vector((0, -0.03 - off * 0.35, off))) for p in band], [0.030] * 25, st, 8)
    for i in range(7):
        a = -1.02 + 0.34 * i
        big = 1.0 - 0.13 * abs(i - 3)
        m = MOVE((0.86 * math.sin(a), 0.14 - 0.42 * math.cos(a), 0.98 + 0.26 * math.cos(a))) @ spin(a * 0.85) @ spin(0.18, "X")
        lathe([(0.0, -0.05), (0.17, -0.05), (0.175, 0.02), (0.12, 0.06), (0.105, 0.10), (0.0, 0.62 * big)], pale, 24, matrix=m)
        ring(0.135, 0.026, dk, m @ MOVE((0, 0, 0.05)) @ FACE_FRONT, steps=20, sides=8)
    rng = random.Random(5)
    for path in ([(0.0, -0.78, 0.98), (0.0, -0.93, 0.62), (0.0, -1.075, 0.28), (0.0, -1.15, -0.08), (0, -1.05, -0.26)],
                 [(-0.60, -0.70, 0.40), (-0.67, -0.72, 0.05), (-0.60, -0.68, -0.30), (-0.52, -0.62, -0.62)]):
        for p in curve(path, 26):          # (a bead of weld, laid by hand)
            ball(0.030 + 0.012 * rng.random(), pale, MOVE((p.x + rng.uniform(-0.008, 0.008), p.y, p.z)), scale=(1.4, 0.8, 0.8))
    for s in (-1, 1):
        for x, y, z in ((0.84, -0.42, 0.40), (0.88, -0.34, 0.10), (0.74, -0.56, -0.42), (0.52, -0.74, -0.94)):
            d = Vector((x * s, y - 0.1, z * 0.3)).normalized()
            m = MOVE((x * s, y, z)) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
            lathe([(0, 0.10), (0.035, 0.09), (0.062, 0.05), (0.066, -0.02), (0, -0.02)], pale, 14, matrix=m)
            ring(0.075, 0.016, dk, m @ FACE_FRONT, steps=18, sides=6)
    done(MOVE((0, -0.45, 0.30)) @ spin(0.05, "X") @ Matrix.Scale(1.10, 4))
    chain([(-1.72, -0.30, -0.62), (-1.35, -0.62, -1.00), (-0.7, -0.9, -1.28), (0, -1.0, -1.36), (0.7, -0.9, -1.28), (1.35, -0.62, -1.00), (1.72, -0.30, -0.62)], 0.062, st)
    pips(3, -1.05, -1.78, dk, pale, glow)


def scales(path, radii, back, belly, matrix, across=15):
    """A snake's hide: rows of ridged scales, each lying over the next, broad plates along its belly."""
    pts = [Vector(p) for p in path]
    bmb, bmf = bmesh.new(), bmesh.new()
    up = Vector((0, -1, 0))
    gone, row = 0.0, 0
    for i in range(len(pts) - 1):
        p, r = pts[i], radii[i]
        d = (pts[i + 1] - pts[max(i - 1, 0)]).normalized()
        side = d.cross(up).normalized()
        out = side.cross(d).normalized()
        up = out
        gone += (pts[i + 1] - p).length
        gap = r * 0.44
        if gone < gap:
            continue
        gone, row = 0.0, row + 1
        w = TAU / across
        for k in range(across):
            a = w * (k + 0.5 * (row % 2))
            low = math.cos(a) < -0.62
            bm = bmf if low else bmb
            c, s = math.cos(a), math.sin(a)
            n = out * c + side * s
            t = side * c - out * s
            ln, wd = r * (0.42 if low else 0.50), r * w * (0.60 if low else 0.56)
            base = p + n * r * 0.95
            v = [base - d * ln, base - d * ln * 0.1 + t * wd + n * r * 0.02, base + d * ln + n * r * 0.13, base - d * ln * 0.1 - t * wd + n * r * 0.02, base + d * ln * 0.25 + n * r * (0.10 if low else 0.19)]
            v = [bm.verts.new(q) for q in v]
            for x, y in ((0, 1), (1, 2), (2, 3), (3, 0)):
                bm.faces.new((v[x], v[y], v[4]))
    for bm, m in ((bmb, back), (bmf, belly)):
        mt.add(bm, m, "Body", 0.0, False, matrix)


def viper_head(hide, skin, glow, tooth, place):
    """A snake's head: broad at the jaw, mouth open, looking along -Y."""
    done = put_parts()
    b = lambda r, x, y, z, s: ball(r, hide, MOVE((x, y, z)), scale=s)
    head = [b(0.30, 0, 0.0, 0.02, (1.12, 1.15, 0.62)), b(0.23, 0, -0.34, 0.03, (0.95, 1.25, 0.58)), b(0.13, 0, -0.62, 0.02, (1.05, 0.9, 0.70))]
    head += sculpt.both(lambda m: [ball(0.18, hide, m @ MOVE((0.24, 0.05, -0.02)), scale=(1.0, 1.2, 0.72)), tube([(0.10, -0.58, 0.10), (0.20, -0.36, 0.17), (0.25, -0.08, 0.15)], [0.035, 0.06, 0.05], hide, 10, matrix=m)])
    sculpt.fuse(head, 0.018, 5, faces=30000)
    jaw = [ball(0.21, hide, MOVE((0, -0.02, -0.17)) @ spin(0.55, "X"), scale=(1.18, 1.2, 0.42)), ball(0.15, hide, MOVE((0, -0.30, -0.36)) @ spin(0.55, "X"), scale=(1.02, 1.5, 0.42))]
    sculpt.fuse(jaw, 0.018, 5, faces=16000)
    ball(0.17, mat("Mouth", (0.50, 0.03, 0.10), 0.0, 0.3, kind="flesh"), MOVE((0, -0.18, -0.12)), scale=(1.05, 1.5, 0.75))
    for s in (-1, 1):
        ball(0.062, glow, MOVE((0.205 * s, -0.36, 0.105)), scale=(0.7, 1.1, 0.9))
        tube([(0.115 * s, -0.56, -0.04), (0.112 * s, -0.60, -0.17), (0.10 * s, -0.55, -0.31)], [0.036, 0.026, 0.002], tooth, 10)
        ball(0.018, skin, MOVE((0.055 * s, -0.735, 0.05)))
    tube([(0, -0.40, -0.26), (0, -0.68, -0.36), (0.02, -0.86, -0.32)], [0.026, 0.020, 0.014], glow, 8)
    for s in (-1, 1):
        tube([(0.02, -0.86, -0.32), (0.02 + 0.07 * s, -1.02, -0.30)], [0.013, 0.002], glow, 6, False)
    rng = random.Random(4)
    for i in range(46):     # (the scales on its brow)
        x, y = rng.uniform(-0.27, 0.27), rng.uniform(-0.50, 0.20)
        zt = 0.02 + 0.186 * math.sqrt(max(0.05, 1 - (x / 0.34) ** 2 - max(0.0, (y + 0.1) / 0.4) ** 2 * 0.4)) - max(0, -y - 0.25) * 0.14
        gem([(0, 0.065), (0.042, 0), (0, -0.065), (-0.042, 0)], 0.045, hide, matrix=MOVE((x, y, zt)) @ spin(-TAU / 4, "X"))
    done(place)


@rank("a855ff")
def underboss():
    st = steel("DaggerSteel", (0.66, 0.69, 0.78), 0.13)
    g = gold("DaggerGold", (0.95, 0.58, 0.22), 0.2)
    dk = dark("HiltDark", (0.035, 0.022, 0.05), 0.3)
    hide = mat("Hide", (0.105, 0.052, 0.19), 0.75, 0.24, kind="forged")
    belly = mat("Belly", (0.62, 0.50, 0.40), 0.35, 0.30, kind="forged")
    skin = mat("SkinUnder", (0.045, 0.02, 0.085), 0.3, 0.4, kind="plain")
    am = stone("Amethyst", (0.040, 0.004, 0.17), (0.15, 0.016, 0.52), (0.36, 0.06, 0.95), (0.80, 0.52, 1.0))
    glow = light("Venom", (0.60, 0.10, 1.0), 2.6)
    tooth = mat("Fang", (0.86, 0.80, 0.68), 0.0, 0.25, kind="tooth")
    medal(1.62, dark("MedalDark", (0.022, 0.014, 0.036), 0.5), steel("MedalRim", (0.26, 0.22, 0.34), 0.28), dark("MedalRay", (0.070, 0.034, 0.120), 0.45), glow, at(0, 0.95, 0.02))
    # The dagger, point down
    blade([(0, 0.62), (0, 0.2), (0, -0.6), (0, -1.4), (0, -1.95), (0, -2.42)], [0.36, 0.33, 0.30, 0.27, 0.19, 0.0], 0.15, st, at(0, 0.0, 0))
    for s in (-1, 1):
        tube([(0.05 * s, -0.135, 0.5), (0.045 * s, -0.13, -0.6), (0.02 * s, -0.115, -1.45)], [0.022, 0.018, 0.006], dk, 8)
    for i in range(7):      # what's cut into it, glowing
        gem([(0, 0.11), (0.05, 0), (0, -0.11), (-0.05, 0)], 0.05, glow, matrix=at(0, -0.155, 0.36 - i * 0.24, scale=1.0 - 0.07 * i))
    # its guard: two wings of gold, curling
    for s in (-1, 1):
        p = curve([(0, 0, 0.70), (0.42 * s, 0, 0.74), (0.86 * s, 0, 0.62), (1.12 * s, 0, 0.72), (1.16 * s, 0, 0.98), (0.98 * s, 0, 1.06), (0.88 * s, 0, 0.94)], 40)
        tube([tuple(q) for q in p], [0.20 - 0.13 * i / (len(p) - 1) for i in range(len(p))], g, 14, flat=1.15)
        for i in range(4):
            x = (0.30 + 0.17 * i) * s
            ring(0.19 - 0.018 * i, 0.022, dk, at(x, 0, 0.735 - 0.035 * max(0, i - 1)) @ spin(TAU / 4, "Z"), steps=26, sides=8)
        ball(0.10, g, at(0.90 * s, 0, 0.98))
    set_stone(0.20, am, g, at(0, -0.20, 0.72), 6)
    # its grip, wound with wire, and the stone on its end
    lathe([(0.15, 0.86), (0.175, 1.1), (0.185, 1.3), (0.165, 1.52), (0.14, 1.66)], dk, 28)
    for i in range(12):
        ring(0.170 + 0.012 * math.sin(i / 11 * math.pi), 0.020, g, at(0, 0, 0.92 + i * 0.062) @ FACE_FRONT @ spin(0.20, "X"), steps=26, sides=8)
    lathe([(0.15, 1.62), (0.24, 1.66), (0.26, 1.72), (0.20, 1.78), (0.14, 1.80)], g, 32)
    set_stone(0.30, am, g, at(0, -0.02, 2.10), 8)
    # The viper: round it twice, its head up beside the hilt
    line, rad = [], []
    N = 210
    for i in range(N + 1):
        t = i / N
        if t < 0.80:
            u = t / 0.80
            a = -0.5 + u * TAU * 2.10
            R = 0.62 + 0.16 * math.sin(u * math.pi)
            line.append(Vector((R * math.sin(a) * (1.18), -R * 0.62 * math.cos(a), -1.62 + 2.02 * u)))
            rad.append(0.035 + 0.215 * min(1.0, u * 1.9) ** 0.8)
        else:
            rad.append(0.25 - 0.045 * math.sin((t - 0.80) / 0.20 * math.pi))
            line.append(None)
    k0 = next(i for i, p in enumerate(line) if p is None)
    p0 = line[k0 - 1]
    d0 = (line[k0 - 1] - line[k0 - 6]) / 5
    neck = curve([tuple(p0), tuple(p0 + d0 * 9), (1.22, -0.72, 0.98), (1.38, -0.62, 1.42), (1.12, -0.85, 1.74), (0.80, -1.22, 1.70)], N - k0 + 1)
    for i in range(k0, N + 1):
        line[i] = Vector(neck[min(i - k0 + 1, len(neck) - 1)])
    for k in range(0, N, 30):
        seg = line[k:k + 31]
        tube([tuple(p) for p in seg], [r * 0.93 for r in rad[k:k + 31]], skin, 18)
    scales(line, rad, hide, belly, Matrix.Identity(4))
    viper_head(hide, skin, glow, tooth, MOVE((0.62, -1.42, 1.66)) @ spin(-0.62, "Z") @ spin(0.30, "X") @ Matrix.Scale(1.42, 4))
    pips(4, -0.75, -1.86, dk, g, glow, 0.36)


@rank("ff3131")
def kingpin():
    g = gold("KingGold", (1.0, 0.58, 0.15), 0.17)
    old = gold("OldGold", (0.62, 0.32, 0.075), 0.30)
    dk = dark("GunSteel", (0.075, 0.080, 0.095), 0.28)
    st = steel("GunBright", (0.46, 0.48, 0.52), 0.2)
    wood = mat("StockWood", (0.30, 0.085, 0.03), 0.0, 0.3, kind="wood")
    ruby = stone("Ruby", (0.10, 0.0, 0.004), (0.36, 0.002, 0.010), (0.85, 0.012, 0.020), (1.0, 0.42, 0.34))
    dia = stone("Small", (0.02, 0.10, 0.32), (0.10, 0.36, 0.75), (0.42, 0.78, 1.0), (1.0, 1.0, 1.0))
    pearl = mat("Pearl", (0.82, 0.80, 0.76), 0.0, 0.22, kind="tooth")
    velvet = mat("CapVelvet", (0.30, 0.004, 0.018), 0.0, 0.8, kind="velvet")
    glow = light("Red", (1.0, 0.035, 0.02), 2.8)
    void = mat("Socket", (0.03, 0.004, 0.004), 0.0, 0.8, kind="plain")
    # Two tommy guns, crossed
    for s in (False, True):
        m = at(0, 0.95 if s else 0.50, -0.42, flip=s) @ spin(0.80)
        lathe([(0, 2.62), (0.09, 2.62), (0.105, 2.58), (0.105, 2.36), (0.075, 2.33), (0.075, 0.6), (0, 0.6)], dk, 24, matrix=m)
        for i in range(16):      # the barrel's fins
            lathe([(0.07, 0), (0.118, 0.008), (0.118, 0.030), (0.07, 0.038)], st if i % 4 == 0 else dk, 24, matrix=m @ MOVE((0, 0, 1.30 + i * 0.062)))
        for i in range(3):
            box((0.05, 0.24, 0.035), dk, 0.006, m @ MOVE((0, 0, 2.42 + 0.06 * i)))
        box((0.07, 0.05, 0.16), st, 0.01, m @ MOVE((-0.14, 0, 2.46)))
        box((0.30, 0.22, 1.62), dk, 0.03, m @ MOVE((0, 0, 0.42)))
        box((0.10, 0.24, 1.3), st, 0.012, m @ MOVE((-0.03, 0, 0.45)))
        box((0.05, 0.10, 0.52), old, 0.012, m @ MOVE((-0.02, -0.12, 0.62)))
        for z in (-0.25, 0.05, 0.95, 1.12):
            bolt(0.08, z, -0.12, 0.030, st, m)
        lathe([(0, 0.21), (0.50, 0.21), (0.545, 0.17), (0.545, -0.17), (0, -0.21)], dk, 64, matrix=m @ MOVE((0.44, 0, 0.62)) @ FACE_FRONT)     # the drum
        for r in (0.50, 0.36, 0.17):
            ring(r, 0.026, st, m @ MOVE((0.44, -0.21, 0.62)), steps=56, sides=8)
        for i in range(12):
            box((0.05, 0.04, 0.15), dk, 0.01, m @ MOVE((0.44, -0.225, 0.62)) @ spin(TAU * i / 12) @ MOVE((0, 0, 0.27)))
        lathe([(0, 0.07), (0.07, 0.06), (0.09, 0), (0, 0)], old, 20, matrix=m @ MOVE((0.44, -0.21, 0.62)) @ FACE_FRONT)
        plate([(0.10, 1.18), (0.46, 1.10), (0.52, 1.20), (0.46, 1.30), (0.52, 1.42), (0.46, 1.52), (0.10, 1.52)], 0.20, wood, 0.05, m)          # the grips
        plate([(0.10, -0.28), (0.20, -0.02), (0.58, -0.16), (0.66, -0.30), (0.54, -0.42), (0.20, -0.36)], 0.20, wood, 0.05, m)
        ring(0.15, 0.022, dk, m @ MOVE((0.28, 0, 0.10)), steps=24, sides=8)
        plate([(-0.12, -0.38), (0.14, -0.38), (0.26, -1.0), (0.50, -1.72), (0.44, -1.82), (0.02, -1.88), (-0.05, -1.80), (-0.02, -1.0)], 0.24, wood, 0.06, m)     # the stock
        plate([(0.52, -1.70), (0.46, -1.84), (0.0, -1.90), (0.0, -1.98), (0.50, -1.91), (0.58, -1.74)], 0.26, st, 0.02, m)
    # The skull, cast in gold
    done = put_parts()
    sculpt.human_skull(g, void, None, None, 70000)
    for s in (-1, 1):
        brilliant(0.088, 0.13, ruby, MOVE((0.158 * s, -0.315, 0.062)), 8)
        ring(0.100, 0.014, old, MOVE((0.160 * s, -0.318, 0.062)) @ spin(0.35 * s, "Z"), steps=32, sides=8)
    rng = random.Random(9)
    for path in ([(0.07, -0.40, 0.40), (0.13, -0.385, 0.33), (0.115, -0.40, 0.27), (0.18, -0.375, 0.235)], [(-0.27, -0.27, 0.34), (-0.22, -0.31, 0.27), (-0.255, -0.31, 0.20)]):
        tube([(x, y - 0.012, z) for x, y, z in path], [0.007, 0.010, 0.008, 0.003][:len(path)], old, 6, False)      # (cracks)
    # a cigar in its teeth
    c = MOVE((0.12, -0.36, -0.29)) @ spin(1.05, "X") @ spin(0.62)
    leaf = mat("CigarLeaf", (0.15, 0.055, 0.022), 0.0, 0.6, kind="leather")
    lathe([(0, 0.0), (0.040, 0.01), (0.050, 0.10), (0.050, 0.50), (0.047, 0.52), (0, 0.52)], leaf, 24, matrix=c)
    lathe([(0.053, 0.13), (0.054, 0.19), (0.050, 0.19), (0.050, 0.13)], g, 24, matrix=c)
    lathe([(0.049, 0.515), (0.047, 0.56), (0.025, 0.585), (0, 0.59)], mat("Ash", (0.42, 0.40, 0.39), 0.0, 0.9, kind="stone"), 20, matrix=c)
    lathe([(0.051, 0.497), (0.052, 0.522), (0.049, 0.524)], light("Ember", (1.0, 0.16, 0.02), 5.0), 24, matrix=c)
    done(MOVE((0, -0.50, -0.12)) @ Matrix.Scale(2.15, 4))
    crown(0.80, 0.94, g, velvet, (ruby, dia), MOVE((0, -0.40, 0.72)) @ spin(0.13, "X"), 7, 0.86, pearl)
    # a heavy chain
    chain([(-1.10, -0.30, -0.92), (-0.86, -0.85, -1.24), (-0.4, -1.12, -1.44), (0, -1.18, -1.50), (0.4, -1.12, -1.44), (0.86, -0.85, -1.24), (1.10, -0.30, -0.92)], 0.066, g)
    pips(5, -1.22, -1.86, dk, g, glow, 0.35)


@rank("ffc23a")
def legend():
    g = gold("LegendGold", (1.0, 0.64, 0.19), 0.14)
    deep = gold("DeepGold", (0.80, 0.36, 0.06), 0.24)
    white = gold("WhiteGold", (1.0, 0.86, 0.58), 0.12)
    dia = stone("Diamond", (0.006, 0.045, 0.20), (0.025, 0.16, 0.48), (0.12, 0.42, 0.85), (0.42, 0.78, 1.0), (1.0, 1.0, 1.0))
    ruby = stone("LegendRuby", (0.10, 0.0, 0.004), (0.36, 0.002, 0.010), (0.85, 0.012, 0.020), (1.0, 0.42, 0.34))
    pearl = mat("Pearl", (0.82, 0.80, 0.76), 0.0, 0.22, kind="tooth")
    dk = dark("LegendDark", (0.055, 0.022, 0.03), 0.3)
    glow = light("Sun", (1.0, 0.62, 0.12), 2.8)
    # The wings, three rows of feathers each
    rng = random.Random(2)
    for s in (False, True):
        m = at(0, 0, 0, flip=s)
        for row, (n, a0, a1, l0, l1, w, r0, y, metal) in enumerate(((9, 0.62, 2.30, 1.92, 1.00, 0.40, 0.62, 0.42, g), (8, 0.66, 2.24, 1.28, 0.74, 0.34, 0.60, 0.24, white), (7, 0.72, 2.16, 0.80, 0.52, 0.30, 0.56, 0.08, g))):
            for i in range(n):
                t = i / (n - 1)
                a = a0 + (a1 - a0) * t
                l = l0 + (l1 - l0) * t ** 1.3
                q = m @ MOVE((0.30, y + 0.014 * i, 0.18)) @ spin(a) @ MOVE((0, 0, r0)) @ spin(-0.16)
                feather(l, w * (1.0 - 0.15 * t), 0.060, metal, deep if metal is g else g, q, 0.10, 2, rng.random())
        bone_ = curve([(0.42, -0.02, 0.62), (0.78, -0.06, 1.02), (1.12, -0.06, 1.16), (1.46, 0.0, 1.10), (1.66, 0.06, 0.92)], 30)      # the arm of it
        tube([tuple(p) for p in bone_], [0.17 - 0.10 * i / 30 for i in range(31)], g, 14, matrix=m)
        for i in range(9):
            p = bone_[2 + i * 3]
            ring(0.165 - 0.0095 * i, 0.020, deep, m @ MOVE(p) @ (bone_[3 + i * 3] - p).to_track_quat("Y", "Z").to_matrix().to_4x4(), steps=22, sides=8)
    # The sun behind the stone: long rays and short, a ring of beads
    for i in range(32):
        a = TAU * i / 32
        l = (1.36, 0.98, 1.16, 0.98)[i % 4]
        blade([(0, 0.62), (0, 0.80), (0, l)], [0.085, 0.075, 0.0], 0.06, white if i % 2 else g, MOVE((0, -0.10, 0)) @ spin(a))
    lathe([(0.0, 0.0), (0.98, 0.0), (1.02, 0.05), (0.98, 0.14), (0.90, 0.16), (0.86, 0.10), (0.0, 0.10)], deep, 72, matrix=at(0, -0.10, 0) @ FACE_FRONT)
    ring(0.955, 0.060, g, at(0, -0.24, 0), steps=80, sides=12)
    for i in range(24):
        a = TAU * (i + 0.5) / 24
        (brilliant(0.066, 0.09, dia, MOVE((0.955 * math.sin(a), -0.31, 0.955 * math.cos(a)))) if i % 2 else ball(0.062, white, MOVE((0.955 * math.sin(a), -0.28, 0.955 * math.cos(a)))))
    ring(0.80, 0.030, glow, at(0, -0.23, 0), steps=80, sides=8)
    for i in range(24):      # (its dark ground, a burst beaten into it)
        a, w = TAU * i / 24, math.pi / 48
        plate([(0.05 * math.sin(-w), 0.05), (0.78 * math.sin(-w), 0.78), (0.78 * math.sin(w), 0.78), (0.05 * math.sin(w), 0.05)], 0.04, dk if i % 2 else deep, 0.0, spin(a) @ at(0, -0.215, 0))
    # The stone, bigger than its ring, held from below by four claws
    diamond(1.02, dia, at(0, -0.95, 0.20) @ spin(0.20, "X") @ spin(TAU / 32, "Z"))
    for s in (-1, 1):
        tube([(0.0, -0.95, -1.02), (0.36 * s, -1.42, -0.72), (0.66 * s, -1.66, -0.30), (0.80 * s, -1.62, -0.02)], [0.10, 0.085, 0.065, 0.028], g, 12)
        tube([(0.0, -0.95, -1.02), (0.55 * s, -0.95, -0.62), (0.98 * s, -0.95, -0.12), (1.12 * s, -0.98, 0.20)], [0.10, 0.085, 0.065, 0.028], g, 12)
    ball(0.15, g, at(0, -1.0, -1.02))
    ball(0.07, ruby[2], at(0, -1.14, -1.02))
    # laurel under it
    for s in (False, True):
        stem = curve([(0.10, 0, -1.30), (0.62, 0, -1.22), (1.06, 0, -0.92), (1.30, 0, -0.50)], 24)
        m = at(0, -0.42, 0, flip=s)
        tube([tuple(p) for p in stem], [0.045 - 0.0012 * i for i in range(25)], deep, 8, matrix=m)
        for i in range(2, 24, 2):
            p, d = stem[i], (stem[min(i + 1, 24)] - stem[i - 1])
            turn = math.atan2(d.x, d.z)
            for k in (-1, 1):
                l = 0.36 - 0.006 * i
                blade([(0, 0), (0.0, l * 0.35), (0.0, l * 0.7), (0, l)], [0.02, 0.085, 0.07, 0.0], 0.035, white if k > 0 else g, m @ MOVE(p + Vector((0, -0.02 * k, 0))) @ spin(turn + 0.62 * k))
            if i % 6 == 2:
                ball(0.050, ruby[2], m @ MOVE(p + Vector((0, -0.07, 0))))
    crown(0.62, 0.80, g, None, (ruby, dia), MOVE((0, -0.42, 0.98)) @ spin(0.14, "X"), 7, 0.86, pearl)
    pips(6, -0.80, -1.62, dk, g, glow, 0.34)


# ── The picture ──────────────────────────────────────────────────────────────

def window(glow):
    """What it's lit by: a dark room, one tall window high on the left, a cold strip on the right, its own colour from below."""
    sc = bpy.context.scene
    w = sc.world = bpy.data.worlds.new("w")
    w.use_nodes = True
    n = film.Nodes(w.node_tree)
    n.n.clear()
    d = n.split(n.new("TexCoord").outputs["Generated"])
    sky = n.step(d[2], -0.25, 0.95, 0.045, 0.34)
    pane = n.mul(n.mul(n.step(d[2], 0.34, 0.44), n.step(d[2], 0.80, 0.70)), n.step(d[0], 0.25, -0.05))
    strip = n.mul(n.step(n.math("ABSOLUTE", n.add(n.add(d[0], -0.62), n.mul(d[2], 0.25))), 0.12, 0.06), n.step(d[1], 0.2, -0.3))
    b = n.new("Background")
    n.put(b.inputs[0], n.mix(n.step(d[2], -0.6, 0.1), film.lin(glow), film.lin("eef2ff")))
    n.put(b.inputs[1], n.add(n.add(sky, n.mul(pane, 1.6)), n.mul(strip, 0.7)))
    n.t.links.new(b.outputs[0], n.new("OutputWorld").inputs[0])
    for where, colour, power, a, h in (((-8, -9, 12), "fff0d8", 2500, 3.5, 3.5), ((12, -3, 3), "9cc0ff", 1100, 1.6, 12), ((-12, -2, -5), glow, 900, 1.6, 10), ((0, -14, 1), "ffffff", 260, 7, 7)):
        l = bpy.data.lights.new("lamp", "AREA")
        l.shape, l.size, l.size_y, l.color, l.energy = "RECTANGLE", a, h, film.lin(colour), power
        o = ra.put("lamp", l)
        p = Vector(where)
        o.matrix_world = Matrix.Translation(p) @ (-p).to_track_quat("-Z", "Y").to_matrix().to_4x4()
        o.visible_camera = False


def shoot(name, out, quick, made=RANKS, turn_=0.0, up=0.09, frame=None):
    """turn_, up: where it's looked at from, round to the side and from above. frame: (x0, x1, z0, z1), what it shows (else: all of it, as big as it goes)."""
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    fn, glow = made[name]
    random.seed(7)
    mt.own_place.count = 0
    fn()
    for m in bpy.data.materials:
        if "spec" in m:
            rv.dressed(m)
    window(glow)
    ra.cycles(64 if quick else 220)
    sc = bpy.context.scene
    v = bpy.context.view_layer
    v.use_pass_z = v.use_pass_normal = v.use_pass_emit = v.use_pass_ambient_occlusion = True
    sc.render.film_transparent = True
    px = 900 if quick else 1536
    cam = bpy.data.cameras.new("cam")
    c = ra.put("cam", cam)
    eye = Vector((math.sin(turn_) * math.cos(up), -math.cos(turn_) * math.cos(up), math.sin(up))) * FAR
    turn = eye.to_track_quat("Z", "Y").to_matrix().to_4x4()
    # (a long lens, a little above it, near enough that it fills the picture)
    v.update()
    see = (Matrix.Translation(eye) @ turn).inverted()
    x0 = z0 = 9.0
    x1 = z1 = -9.0
    for o in sc.objects:
        if o.type == "MESH":
            m = see @ o.matrix_world
            for q in o.data.vertices:
                p = m @ q.co
                x, z = p.x / -p.z * FAR, p.y / -p.z * FAR
                x0, x1, z0, z1 = min(x0, x), max(x1, x), min(z0, z), max(z1, z)
    if frame:
        x0, x1, z0, z1 = frame
    wide = max(x1 - x0, z1 - z0) / (1.0 if frame else FIT)
    cam.sensor_width, cam.lens = 36.0, 36.0 * FAR / wide
    cam.shift_x, cam.shift_y = (x0 + x1) / 2 / wide, (z0 + z1) / 2 / wide
    c.matrix_world = Matrix.Translation(eye) @ turn
    sc.camera = c
    sc.render.resolution_x = sc.render.resolution_y = px
    sc.render.resolution_percentage = 100
    f = os.path.join(out, name + ".exr")
    sc.render.filepath = f
    bpy.ops.render.render(write_still=True)
    a = develop.read(f)
    os.remove(f)
    got = finish(a, px / 1024.0, glow)
    while got.shape[0] > (900 if quick else 768):
        got = rv.half(got)
    got[..., :3] = rv.plain(got)
    develop.write(os.path.join(out, name + ".png"), got, 95)
    print("%s: done in %.1f s, %d objects" % (name, time.time() - t0, len(bpy.context.scene.objects)), flush=True)


def finish(a, k, glow):
    """Painted and inked like the cards; a dark line right round it, and its light on the air. Colour times cover."""
    solid = np.clip(a["alpha"], 0, 1)
    a["Combined"] = a["Combined"][..., :3] / np.maximum(solid, 0.05)[..., None]
    a["Depth"] = np.where(solid > 0.5, a["Depth"], FAR + 4.0) * 0.45
    p = develop.develop(a, {"exposure": 1.0, "thick": 0.0, "edge": 0.0, "rich": 1.30, "ink": 1.05, "fold": 0.42, "pen": 16.0}, k)
    p = ra.fill(p, np.where(solid > 0.9, 1.0, 0.0), 10)
    ink = develop.ease(develop.blur(solid, 4.6 * k), 0.05, 0.30)
    cover = np.maximum(solid, ink * 0.97)
    rgb = (p * solid[..., None] + np.array((0.018, 0.012, 0.026), np.float32) * (1 - solid[..., None])) * cover[..., None]
    # what shines in it lights the air round it
    e = np.clip(a["Emission"], 0, 4) if "Emission" in a else np.zeros_like(p)
    halo = sum(develop.blur(develop.lum(e) * solid, r * k) * w for r, w in ((5, 0.22), (16, 0.30), (44, 0.50)))
    halo = np.clip(halo, 0, 1)[..., None] * np.array(film.lin(glow), np.float32) ** (1 / 2.2)
    rgb = rgb + halo * (1 - rgb) * 0.9
    cover = np.maximum(cover, np.clip(halo.max(-1), 0, 1))
    return np.concatenate([rgb, cover[..., None]], -1)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    os.makedirs(args[0], exist_ok=True)
    for r in args[2:] or list(RANKS):
        shoot(r, os.path.abspath(args[0]), args[1] == "look")
