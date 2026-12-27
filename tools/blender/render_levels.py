# The players' level emblems, 1 to 50: one object for each title (ui.gd TITLES), and more of it with every level.
#    1 Street Prospect    a street sign, then what's leant against it: a crowbar, a pipe, a chain
#    5 Alley Runner       a chrome hubcap with wings, a feather more each side every level
#   10 Corner Hustler     a poker chip and a hand of aces, a card more every level
#   15 Turf Brawler       an iron ring of spikes over hot stone, more spikes, then chains
#   20 Made Enforcer      a red shield over crossed bats, its laurels growing
#   25 Shot Caller        a revolver's cylinder under a fedora, a round more in it every level
#   30 District Fixer     the keys to the city: its towers go up and their windows light
#   35 Crew Chief         steel wings and sapphires, a row of feathers after another
#   40 Underboss          emeralds, a crown, a fan of daggers
#   45 Syndicate Kingpin  a gold serpent round a ruby shield
#   50 King of the Streets  the city itself for a crown
# Made with the rank emblems' parts, light and ink (render_ranks.py). The number is always the same size: they're seen as small as 20 pixels.
#   blender --background --factory-startup --python tools/blender/render_levels.py -- <folder> <full|look> [level]...     (none: all fifty)
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh                                # noqa: E402
import bpy                                  # noqa: E402
from mathutils import Matrix, Vector        # noqa: E402
import make_totems as mt                    # noqa: E402
import render_ranks as rr                   # noqa: E402
from make_totems import FACE_FRONT, TAU, at, ball, bolt, box, curve, gem, lathe, mat, outline, plate, put_parts, ring, star, tube   # noqa: E402
from render_ranks import MOVE, barbed, blade, brilliant, chain, crown, dark, diamond, feather, gold, light, nail, set_stone, spin, steel, stone  # noqa: E402

FONT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "godot", "fonts", "Bangers-Regular.ttf"))
FRAME = (-2.34, 2.34, -2.18, 2.50)          # what a title's pictures show (x, then z): the same for all its levels, so the number never changes size
FRAMES = {1: (-2.34, 2.34, -2.27, 2.41), 10: (-2.44, 2.44, -2.33, 2.55), 25: (-2.34, 2.34, -2.09, 2.59), 30: (-2.34, 2.34, -1.80, 2.88),
          35: (-2.53, 2.53, -2.17, 2.89), 40: (-2.42, 2.42, -2.24, 2.60), 45: (-2.34, 2.34, -2.38, 2.30), 50: (-2.45, 2.45, -2.30, 2.60)}   # (by a title's first level: those that reach further one way)
TIERS = []                                  # (first level, last, its colour, how it's made)


def tier(first, last, glow):
    def add(fn):
        TIERS.append((first, last, glow, fn))
        return fn
    return add


# ── Parts ────────────────────────────────────────────────────────────────────

def words(text, offset, deep, bevel, material, matrix, tall):
    """Letters cut out of a plate, facing us, `tall` high, centred on the origin."""
    def made(off, ex, bev):
        c = bpy.data.curves.new("words", "FONT")
        c.body, c.font, c.align_x, c.resolution_u = text, bpy.data.fonts.load(FONT, check_existing=True), "CENTER", 10
        c.offset, c.extrude, c.bevel_depth, c.bevel_resolution, c.space_character = off, ex, bev, 2, 0.98
        o = bpy.data.objects.new("words", c)
        bpy.context.collection.objects.link(o)
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bm = bmesh.new()
        bm.from_mesh(me)
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(me)
        return bm
    plain = made(0.0, 0.0, 0.0)
    xs, ys = [v.co.x for v in plain.verts], [v.co.y for v in plain.verts]
    k = tall / (max(ys) - min(ys))
    mid = Vector(((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, 0))
    plain.free()
    bm = made(offset / k, deep / k, bevel / k)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    mt.add(bm, material, "Body", 0.0, True, matrix @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Scale(k, 4) @ MOVE(-mid))


def number(n, metal, y=-0.75, z=0.0, tall=1.42, tint=(1.0, 0.93, 0.76)):
    """The level: cream, in a rim of the tier's metal, on black."""
    words(str(n), 0.150, 0.10, 0.02, mat("NumberInk", (0.012, 0.009, 0.016), 0.0, 0.5, kind="plain"), at(0, y + 0.16, z - 0.02), tall)
    words(str(n), 0.062, 0.10, 0.035, metal, at(0, y + 0.03, z), tall)
    words(str(n), -0.004, 0.10, 0.030, mat("NumberFace", tint, 0.0, 0.35, tint, 0.42, kind="plain"), at(0, y - 0.10, z), tall)


def studs(k, of, metal, lit, off, r=1.0, z=0.0, y=-0.30, size=0.105, spread=0.27):
    """How far into the title: a stud for each of its levels along the foot of the plate, lit up to this one."""
    for i in range(of):
        a = math.pi + (i - (of - 1) / 2) * -spread
        m = MOVE((r * math.sin(a), y, z + r * math.cos(a)))
        lathe([(0, 0.02), (size * 1.35, 0.02), (size * 1.42, 0.0), (size * 1.42, -0.12), (0, -0.12)], metal, 28, matrix=m @ FACE_FRONT)
        ball(size, lit if i <= k else off, m @ MOVE((0, -0.02, 0)), scale=(1, 0.65, 1))


def disc(r, face, rim, y, thick=0.10, wide=0.10):
    """A plate for the number: dark, a rounded rim round it."""
    lathe([(0, thick), (r, thick), (r, -0.12), (0, -0.12)], face, 96, matrix=at(0, y, 0) @ FACE_FRONT)
    ring(r, wide, rim, at(0, y - thick * 0.6, 0), steps=96, sides=14)


def heater(w, h, n=12):
    """A shield's outline: flat shoulders with a point between, sides curving to a point."""
    right = [(0, h), (w * 0.34, h * 0.86), (w * 0.72, h * 0.86), (w, h * 0.98)]
    right += [(w * (1 - 0.10 * t) * math.cos(t ** 1.7 * math.pi / 2) if t < 1 else 0.0, h * 0.90 - (h * 2.0) * t) for t in ((i + 1) / n for i in range(n))]
    return right + [(-x, z) for x, z in reversed(right[1:-1])]


def shield(shape, face, rim, inner, y, thick=0.18, wide=0.095):
    plate(shape, thick, face, 0.03, at(0, y, 0))
    outline(shape, wide, rim, at(0, y - thick * 0.5, 0))
    small = [(x * 0.86, z * 0.86) for x, z in shape]
    plate(small, 0.05, inner, 0.02, at(0, y - thick * 0.62, 0))
    outline(small, wide * 0.32, rim, at(0, y - thick * 0.68, 0))


def bat(wood, tape, metal, nails, wire, s, y, seed):
    m = at(0, y, -0.05, flip=s) @ spin(0.76)
    lathe([(0, -2.50), (0.17, -2.49), (0.205, -2.42), (0.18, -2.35), (0.105, -2.28), (0.105, -1.0), (0.135, -0.2), (0.21, 0.75), (0.285, 1.45), (0.305, 1.95), (0.285, 2.22), (0.20, 2.36), (0, 2.40)], wood, 36, matrix=m)
    for i in range(15):
        ring(0.112, 0.034, tape, m @ MOVE((0, 0, -2.2 + i * 0.066)) @ FACE_FRONT @ spin(0.22, "X"), steps=20, sides=8)
    for i in range(nails):
        a, z = i * 2.4 + s, 1.26 + 1.0 * i / max(1, nails)
        nail(0.028, 0.27, metal, m @ MOVE((0.26 * math.cos(a), 0.26 * math.sin(a), z)) @ Vector((math.cos(a), math.sin(a), 0.25)).to_track_quat("Z", "Y").to_matrix().to_4x4())
    if wire:
        barbed([Vector((0.325 * math.cos(q * 0.8), 0.325 * math.sin(q * 0.8), 0.95 + q * 0.040)) for q in range(30)], 0.017, metal, m, 0.42, seed)


def laurel(leaves, metal, other, stem, y, reach=1.0, berries=None):
    """Two branches from the foot up either side, this many pairs of leaves on them so far."""
    for s in (False, True):
        path = curve([(0.10, 0, -1.92), (0.86, 0, -1.76), (1.52, 0, -1.22), (1.86, 0, -0.42), (1.86, 0, 0.46), (1.62, 0, 1.12)], 44)
        n = max(6, int(44 * min(1.0, leaves / 12 * reach)))
        m = at(0, y, 0, flip=s)
        tube([tuple(p) for p in path[:n + 1]], [0.055 - 0.0008 * i for i in range(n + 1)], stem, 8, matrix=m)
        for i in range(leaves):
            j = min(n - 1, 2 + round(i * (n - 3) / max(1, leaves - 1)))
            p, d = path[j], path[min(j + 1, 44)] - path[j - 1]
            turn = math.atan2(d.x, d.z)
            for q in (-1, 1):
                l = 0.52 - 0.010 * i
                blade([(0, 0), (0.0, l * 0.35), (0.0, l * 0.7), (0, l)], [0.02, 0.125, 0.10, 0.0], 0.05, metal if q > 0 else other, m @ MOVE(p + Vector((0, -0.03 * q, 0))) @ spin(turn + 0.62 * q))
            if berries and i % 2:
                ball(0.065, berries, m @ MOVE(p + Vector((0, -0.10, 0))))


def wing(s, rows, y, root=(0.35, 0.10)):
    """One wing. rows: (how many feathers, first angle, last, first length, last, width, how far out, how far forward, metal, shaft), back to front."""
    rng = random.Random(6)
    m = at(0, y, 0, flip=s)
    for n, a0, a1, l0, l1, w, r0, up, metal, shaft in rows:
        for i in range(n):
            t = i / max(1, n - 1)
            q = m @ MOVE((root[0], up + 0.014 * i, root[1])) @ spin(a0 + (a1 - a0) * t) @ MOVE((0, 0, r0)) @ spin(-0.16)
            feather(l0 + (l1 - l0) * t ** 1.3, w * (1.0 - 0.15 * t), 0.060, metal, shaft, q, 0.10, 2, rng.random())


def swept(s, y, arm, rows, metal, band):
    """A wing on its arm: up from beside the plate and out, its feathers fanned along it from the tip (nearly upright) to the root.
    rows, back to front: (how many, angle at the tip, at the root, length at the tip, in the middle, at the root, width, how far forward, metal, shaft)."""
    rng = random.Random(6)
    m = at(0, y, 0, flip=s)
    line = curve(arm, 40)
    for n, a0, a1, l0, lm, l1, w, up, metal_, shaft in rows:
        for i in range(n):
            t = i / max(1, n - 1)
            p = line[40 - round(38 * t)]
            l = l0 * (1 - t) * (1 - 2 * t) + 4 * lm * t * (1 - t) + l1 * t * (2 * t - 1)
            feather(l, w * (1.0 - 0.12 * t), 0.060, metal_, shaft, m @ MOVE(p + Vector((0, -up + 0.016 * i, 0))) @ spin(a0 + (a1 - a0) * t), 0.10, 2, rng.random())
    tube([tuple(p + Vector((0, -rows[-1][7] - 0.06, 0))) for p in line], [0.155 - 0.075 * i / 40 for i in range(41)], metal, 14, matrix=m)
    for i in range(8):
        p, q = line[3 + i * 4], line[5 + i * 4]
        ring(0.158 - 0.0085 * i, 0.022, band, m @ MOVE(p + Vector((0, -rows[-1][7] - 0.06, 0))) @ (q - p).to_track_quat("Y", "Z").to_matrix().to_4x4(), steps=22, sides=8)


def suit(kind, r):
    """A card's sign, as an outline of (x, z)."""
    if kind == "diamond":
        return [(0, r), (r * 0.72, 0), (0, -r), (-r * 0.72, 0)]
    heart = [(0.0, -1.0), (0.42, -0.52), (0.82, -0.08), (0.98, 0.30), (0.90, 0.66), (0.62, 0.86), (0.30, 0.80), (0.08, 0.58), (0.0, 0.40)]
    if kind == "heart":
        half = heart
    elif kind == "spade":
        half = [(x, -z * 0.92 + 0.10) for x, z in heart[:-1]] + [(0.10, -0.34), (0.16, -0.70), (0.42, -1.0), (0.0, -1.0)]
        return [(x * r, z * r) for x, z in half] + [(-x * r, z * r) for x, z in reversed(half[1:-1])]
    else:       # club
        half = [(0.0, 1.0), (0.30, 0.90), (0.44, 0.62), (0.36, 0.32), (0.58, 0.32), (0.88, 0.18), (0.98, -0.12), (0.84, -0.44), (0.52, -0.52), (0.22, -0.36), (0.14, -0.24), (0.18, -0.70), (0.42, -1.0), (0.0, -1.0)]
        return [(x * r, z * r) for x, z in half] + [(-x * r, z * r) for x, z in reversed(half[1:-1])]
    return [(x * r, z * r) for x, z in half] + [(-x * r, z * r) for x, z in reversed(half[1:-1])]


def round_box(w, h, r, n=6):
    out = []
    for cx, cz, a0 in ((w - r, h - r, 0), (w - r, r - h, 1), (r - w, r - h, 2), (r - w, h - r, 3)):
        out += [(cx + r * math.sin(math.pi / 2 * (a0 + i / n)), cz + r * math.cos(math.pi / 2 * (a0 + i / n))) for i in range(n + 1)]
    return out


def bullet(brass, copper, r, length, matrix):
    """A round, standing up."""
    lathe([(0, 0), (r * 1.04, 0), (r * 1.04, r * 0.16), (r * 0.88, r * 0.24), (r * 0.88, r * 0.42), (r, r * 0.52), (r, length * 0.60), (r * 0.94, length * 0.63)], brass, 28, matrix=matrix)
    lathe([(r * 0.93, length * 0.60), (r * 0.92, length * 0.70), (r * 0.74, length * 0.84), (r * 0.42, length * 0.95), (0, length)], copper, 28, matrix=matrix)


# ── The titles ───────────────────────────────────────────────────────────────

@tier(1, 4, "9fd0e8")
def prospect(n, k):
    st = steel("SignSteel", (0.44, 0.47, 0.51), 0.34)
    post = mat("PostRust", (0.30, 0.14, 0.065), 0.7, 0.55, kind="rust")
    face = mat("SignPaint", (0.045, 0.052, 0.062), 0.3, 0.5, kind="paint")
    white = mat("SignWhite", (0.78, 0.78, 0.74), 0.2, 0.5, kind="paint")
    hazard = mat("HazardPaint", (0.92, 0.52, 0.02), 0.2, 0.45, kind="paint")
    lit, off = light("Street", (0.30, 0.72, 1.0), 1.5), dark("StudOff", (0.03, 0.035, 0.04), 0.4)
    corner = lambda r: [(r * math.sin(TAU * (i + 0.5) / 8), r * math.cos(TAU * (i + 0.5) / 8)) for i in range(8)]
    box((0.34, 0.12, 4.5), post, 0.02, at(0, 0.42, -0.02))
    for z in (-2.05, -1.86, 2.06, 2.25):
        lathe([(0, 0.07), (0.075, 0.07), (0.075, 0), (0, 0)], off, 18, matrix=at(0, 0.36, z) @ FACE_FRONT)
    plate(corner(1.80), 0.12, st, 0.03, at(0, 0.10, 0))
    plate(corner(1.72), 0.06, white, 0.01, at(0, 0.02, 0))
    plate(corner(1.58), 0.06, face, 0.01, at(0, -0.02, 0))
    # hazard stripes over the top and the foot of it
    for s in (-1, 1):
        for i in range(7):
            x = -0.78 + 0.26 * i
            plate([(x - 0.13, s * 1.05), (x, s * 1.05), (x + 0.11, s * 1.30), (x - 0.02, s * 1.30)], 0.03, hazard, 0.0, at(0, -0.06, 0))
    for i in range(8):
        if i in (0, 3, 4, 7):
            a = TAU * (i + 0.5) / 8
            bolt(1.46 * math.sin(a), 1.46 * math.cos(a), -0.06, 0.085, st)
    rng = random.Random(2)
    for x, z in ((-1.28, 0.42), (1.32, -0.36), (1.16, 0.62), (-1.22, -0.56)):     # shot at
        lathe([(0.0, -0.02), (0.05, -0.02), (0.085, 0.05), (0.13, 0.03), (0.16, 0.0)], st, 16, matrix=at(x, -0.05, z) @ FACE_FRONT)
        for j in range(5):
            a = rng.uniform(0, TAU)
            tube([(x + 0.13 * math.cos(a), -0.055, z + 0.13 * math.sin(a)), (x + 0.27 * math.cos(a), -0.055, z + 0.27 * math.sin(a))], [0.014, 0.002], st, 5, False)
    if k >= 1:      # a crowbar
        bar = mat("CrowbarPaint", (0.62, 0.05, 0.03), 0.4, 0.4, kind="paint")
        m = MOVE((0, 0.60, 0.0)) @ spin(0.78)
        path = curve([(0, 0, -2.45), (0, 0, -1.2), (0, 0, 0.6), (0, 0, 1.85), (0.05, 0, 2.15), (0.27, 0, 2.38), (0.52, 0, 2.34), (0.70, 0, 2.12)], 60)
        tube([tuple(p) for p in path], [0.150] * (len(path) - 6) + [0.147, 0.142, 0.135, 0.125, 0.11, 0.09], bar, 6, matrix=m)
        blade([(0, -2.38), (0, -2.52), (0, -2.66)], [0.15, 0.20, 0.19], 0.07, st, m)
    if k >= 2:      # a length of pipe, its elbow still on
        m = MOVE((0, 0.86, 0.0)) @ spin(-0.78)
        lathe([(0, -2.5), (0.17, -2.5), (0.17, 2.0), (0, 2.0)], st, 28, matrix=m)
        for z in (-2.36, 1.92):
            lathe([(0.0, -0.17), (0.23, -0.17), (0.25, -0.12), (0.25, 0.12), (0.23, 0.17), (0, 0.17)], st, 28, matrix=m @ MOVE((0, 0, z)))
        tube([(0, 0, 1.95), (0, 0, 2.18), (-0.10, 0, 2.36), (-0.36, 0, 2.42)], [0.19, 0.20, 0.20, 0.19], st, 18, matrix=m)
        for i in range(6):
            ring(0.178, 0.018, st, m @ MOVE((0, 0, 1.45 + 0.06 * i)) @ FACE_FRONT, steps=28, sides=6)
    if k >= 3:      # a chain hung over it, padlocked
        chain([(-1.66, -0.10, 0.62), (-1.50, -0.34, -0.26), (-0.94, -0.46, -1.04), (0, -0.50, -1.38), (0.94, -0.46, -1.04), (1.50, -0.34, -0.26), (1.66, -0.10, 0.62)], 0.075, st)
        g = gold("LockBrass", (0.88, 0.56, 0.18), 0.22)
        tube(curve([(-0.17, 0, 0.02), (-0.18, 0, 0.26), (0.0, 0, 0.42), (0.18, 0, 0.26), (0.17, 0, 0.02)], 20), [0.055] * 21, st, 12, matrix=at(0, -0.60, -1.60))
        plate(round_box(0.33, 0.27, 0.08), 0.24, g, 0.04, at(0, -0.62, -1.78))
        lathe([(0, 0.02), (0.06, 0.02), (0.06, -0.02), (0, -0.02)], off, 20, matrix=at(0, -0.75, -1.74) @ FACE_FRONT)
        box((0.055, 0.04, 0.14), off, 0.005, at(0, -0.75, -1.83))
    studs(k, 4, st, lit, off, 1.06, 0.0, -0.22, 0.10, 0.30)
    number(n, st, -0.62, 0.14, 1.46)


@tier(5, 9, "25e0cf")
def runner(n, k):
    ch = steel("Chrome", (0.80, 0.85, 0.90), 0.10)
    dk = dark("HubDark", (0.022, 0.030, 0.038), 0.4)
    tyre = mat("TyreRubber", (0.020, 0.021, 0.024), 0.0, 0.65, kind="leather")
    pale = steel("WingSteel", (0.72, 0.84, 0.88), 0.18)
    teal = steel("WingTeal", (0.10, 0.46, 0.46), 0.24)
    lit, off = light("Neon", (0.03, 1.0, 0.82), 2.2), dark("StudOff", (0.02, 0.05, 0.05), 0.4)
    # Its wings, a feather more each side every level
    big = 0.80 + 0.032 * k
    for s in (False, True):
        swept(s, 0.34, [(0.86, 0, -0.62), (1.12, 0, 0.10), (1.34, 0, 0.76), (1.50, 0, 1.14)],
              [(4 + k, 0.24, 2.05, 1.20 * big, 1.22 * big, 0.92 * big, 0.46, 0.0, teal, pale),
               (4 + k, 0.34, 1.95, 0.74 * big, 0.78 * big, 0.62 * big, 0.38, 0.16, pale, teal)], pale, teal)
    done = put_parts()
    # The tyre: its tread, its wall
    lathe([(1.30, 0.20), (1.52, 0.24), (1.66, 0.16), (1.70, 0.0), (1.66, -0.16), (1.52, -0.22), (1.30, -0.2)], tyre, 96, matrix=FACE_FRONT)
    for i in range(44):
        a = TAU * i / 44
        box((0.13, 0.36, 0.10), tyre, 0.015, spin(a) @ MOVE((0, 0, 1.685)) @ spin(0.35 if i % 2 else -0.35, "Z"))
    # The hubcap: dished, its spokes cut through
    lathe([(1.02, 0.18), (1.12, 0.22), (1.30, 0.24), (1.42, 0.26), (1.46, 0.20), (1.44, 0.06), (1.02, 0.02)], ch, 96, matrix=at(0, -0.10, 0) @ FACE_FRONT)
    for i in range(20):
        m = spin(TAU * i / 20)
        plate([(-0.055, 1.06), (0.055, 1.06), (0.095, 1.34), (-0.095, 1.34)], 0.05, dk, 0.0, m @ at(0, -0.335, 0))
        outline([(-0.055, 1.06), (0.055, 1.06), (0.095, 1.34), (-0.095, 1.34)], 0.016, ch, m @ at(0, -0.355, 0))
    ring(1.02, 0.050, lit, at(0, -0.34, 0), steps=96, sides=10)
    disc(0.98, dk, ch, -0.26, 0.06, 0.03)
    studs(k, 5, ch, lit, off, 1.21, 0.0, -0.44, 0.105, 0.26)
    done(at(0, -0.06, -0.12, scale=0.90))
    number(n, ch, -0.62, -0.10, 1.42)


@tier(10, 14, "ff3bd4")
def hustler(n, k):
    g = gold("ChipGold", (1.0, 0.62, 0.20), 0.18)
    clay = mat("ChipClay", (0.030, 0.014, 0.038), 0.0, 0.35, kind="lacquer")
    pink = mat("ChipPink", (0.78, 0.035, 0.46), 0.0, 0.32, kind="lacquer")
    cream = mat("ChipCream", (0.86, 0.80, 0.70), 0.0, 0.35, kind="lacquer")
    paper = mat("CardPaper", (0.86, 0.83, 0.76), 0.0, 0.5, kind="plain")
    red, black = mat("SuitRed", (0.72, 0.012, 0.03), 0.0, 0.4, kind="plain"), mat("SuitBlack", (0.014, 0.012, 0.018), 0.0, 0.4, kind="plain")
    lit, off = light("Neon", (1.0, 0.09, 0.72), 2.4), dark("StudOff", (0.05, 0.012, 0.04), 0.4)
    down = -0.34
    # The hand: an ace, then another, then the joker's own
    kinds = ["spade", "heart", "club", "diamond", "star"][:k + 1]
    order = {1: [0], 2: [1, 0], 3: [1, 0, 2], 4: [1, 0, 2, 3], 5: [1, 0, 4, 2, 3]}[k + 1]
    for i, q in enumerate(order):
        kind = kinds[q]
        ink = red if kind in ("heart", "diamond") else g if kind == "star" else black
        a = (i - k / 2) * (0.40 - 0.03 * k)
        m = MOVE((0, 0.60 - 0.09 * i, -1.55)) @ spin(a) @ MOVE((0, 0, 2.60 - 0.02 * k)) @ Matrix.Scale(1.0 - 0.02 * k, 4)
        shape = round_box(0.70, 1.04, 0.12)
        plate(shape, 0.045, clay if kind == "star" else paper, 0.008, m)
        outline(shape, 0.022, g if kind == "star" else black, m)
        mark = star(5, 0.36, 0.155) if kind == "star" else suit(kind, 0.34)
        plate(mark, 0.03, ink, 0.0, m @ at(0.0, -0.035, 0.24))
        small = star(5, 0.13, 0.055) if kind == "star" else suit(kind, 0.12)
        plate(small, 0.03, ink, 0.0, m @ at(-0.50, -0.035, 0.80))
        plate(small, 0.03, ink, 0.0, m @ at(0.50, -0.035, 0.80))
    # The chip
    R = 1.72
    c = at(0, 0, down)
    lathe([(0, 0.20), (R * 0.97, 0.20), (R, 0.16), (R, -0.16), (0, -0.2)], clay, 120, matrix=c @ FACE_FRONT)
    for i in range(8):
        a = TAU * i / 8
        w = 0.20
        for r0, r1, m_ in ((1.40, R * 1.012, pink if i % 2 else cream),):
            shape = [(r * math.sin(b), r * math.cos(b)) for r, bs in ((r1, (-w, -w / 3, w / 3, w)), (r0, (w, w / 3, -w / 3, -w))) for b in bs]
            plate(shape, 0.42, m_, 0.012, c @ spin(a))
        q = c @ spin(a + TAU / 16) @ at(0, -0.21, 1.53)      # a suit between
        plate(suit(("spade", "heart", "club", "diamond")[i % 4], 0.105), 0.03, cream, 0.0, q @ spin(0))
    ring(1.36, 0.040, g, c @ at(0, -0.20, 0), steps=96, sides=10)
    ring(1.26, 0.028, lit, c @ at(0, -0.21, 0), steps=96, sides=8)
    disc_ = lathe([(0, 0.24), (1.18, 0.24), (1.18, 0.1), (0, 0.1)], clay, 96, matrix=c @ FACE_FRONT)
    for i in range(48):      # (engine turned)
        a = TAU * i / 48
        tube([(1.02 * math.sin(a), -0.245, 1.02 * math.cos(a)), (1.16 * math.sin(a + 0.10), -0.245, 1.16 * math.cos(a + 0.10))], [0.012, 0.012], g, 5, False, c)
    studs(k, 5, g, lit, off, 1.53, down, -0.24, 0.10, 0.20)
    number(n, g, -0.56, down + 0.02, 1.42)


@tier(15, 19, "ff7a1a")
def brawler(n, k):
    iron = mat("RingIron", (0.20, 0.20, 0.215), 1.0, 0.40, kind="metal")
    st = steel("SpikeSteel", (0.60, 0.61, 0.63), 0.20)
    rock = mat("HotStone", (0.050, 0.036, 0.032), 0.0, 0.8, kind="stone")
    lit, off = light("Lava", (1.0, 0.24, 0.02), 3.0), dark("StudOff", (0.05, 0.022, 0.012), 0.4)
    R = 1.44
    done = put_parts()
    lathe([(0, 0.02), (R, 0.02), (R, -0.1), (0, -0.1)], rock, 72, matrix=FACE_FRONT)
    # Cracks in it, hot underneath, further open every level
    rng = random.Random(8)
    for i in range(9 + 2 * k):
        a = TAU * (i * 0.618)
        r, line = rng.uniform(0.96, 1.06), []
        while r < R - 0.02:
            line.append((r * math.sin(a), -0.03, r * math.cos(a)))
            r += rng.uniform(0.07, 0.12)
            a += rng.uniform(-0.11, 0.11)
        if len(line) > 1:
            tube(line, [(0.020 + 0.009 * k) * (0.7 + 0.6 * rng.random()) for _ in line], lit, 6, False)
    ring(0.985, 0.045, lit, at(0, -0.05, 0), steps=96, sides=8)
    disc(0.95, dark("BrawlDark", (0.020, 0.016, 0.017), 0.5), iron, -0.06, 0.08, 0.05)
    # The ring: cast iron, spiked all round, more of them every level
    ring(1.52, 0.20, iron, at(0, 0.0, 0), steps=96, sides=16, flat=1.15)
    many = 8 + 2 * k
    for i in range(many):
        a = TAU * i / many
        m = spin(a) @ MOVE((0, 0.0, 1.66))
        lathe([(0, -0.04), (0.205, -0.04), (0.215, 0.03), (0.165, 0.08), (0.150, 0.13), (0.0, 0.58 if i % 2 == 0 or k < 2 else 0.46)], st, 26, matrix=m)
        ring(0.185, 0.030, iron, m @ MOVE((0, 0, 0.06)) @ FACE_FRONT, steps=24, sides=8)
    for i in range(24):      # rivets
        a = TAU * (i + 0.5) / 24
        if abs(math.remainder(a - math.pi, TAU)) > 0.75:
            ball(0.050, st, spin(a) @ MOVE((0, -0.215, 1.52)), scale=(1, 0.7, 1))
    if k >= 1:      # chains wound over it
        for s in (-1, 1)[:1 if k == 1 else 2]:
            chain([(-1.86 * s, 0.05, 1.10), (-1.52 * s, -0.30, 0.90), (-1.30 * s, -0.34, 0.20), (-1.40 * s, -0.34, -0.55), (-1.18 * s, -0.36, -1.05), (-0.95 * s, -0.10, -1.72)], 0.078, st)
    if k >= 3:      # a hot collar round the spikes' feet
        for i in range(many):
            a = TAU * (i + 0.5) / many
            box((0.24, 0.10, 0.05), lit, 0.01, spin(a) @ MOVE((0, 0.0, 1.735)))
    studs(k, 5, st, lit, off, 1.50, 0.0, -0.28, 0.10, 0.205)
    done(at(0, 0, 0.12))
    number(n, st, -0.56, 0.12, 1.42)


@tier(20, 24, "ff3131")
def enforcer(n, k):
    st = steel("ShieldSteel", (0.66, 0.69, 0.74), 0.16)
    red = mat("ShieldRed", (0.42, 0.010, 0.014), 0.2, 0.28, kind="lacquer")
    deep = mat("ShieldDeep", (0.085, 0.006, 0.010), 0.2, 0.4, kind="lacquer")
    wood = mat("BatWood", (0.46, 0.25, 0.105), 0.0, 0.42, kind="wood")
    tape = mat("BatTape", (0.045, 0.012, 0.014), 0.0, 0.7, kind="leather")
    g, old = gold("LaurelGold", (1.0, 0.62, 0.20), 0.18), gold("LaurelOld", (0.72, 0.38, 0.09), 0.28)
    lit, off = light("Red", (1.0, 0.05, 0.03), 2.6), dark("StudOff", (0.05, 0.008, 0.01), 0.4)
    for s in (False, True):
        bat(wood, tape, st, 5 + 3 * k, k >= 3, s, 0.86 if s else 0.56, 3 + s)
    laurel(4 + 2 * k, g, old, old, 0.12, 1.05, lit if k >= 4 else None)
    shape = heater(1.42, 1.50)
    plate([(x * 1.07, z * 1.07) for x, z in shape], 0.10, dark("ShieldBack", (0.03, 0.03, 0.036), 0.4), 0.02, at(0, 0.02, 0))
    shield(shape, red, st, deep, -0.12, 0.20, 0.105)
    outline([(x * 0.92, z * 0.92) for x, z in shape], 0.026, lit, at(0, -0.235, 0))
    for i in range(0, len(shape)):
        x, z = shape[i]
        if i in (1, 2, 3, 5, 7, 9, 11, 17, 19, 21, 23, 25, 26, 27) and abs(x) > 0.3:
            ball(0.060, st, at(x * 1.0, -0.33, z * 1.0), scale=(1, 0.7, 1))
    if k >= 2:      # a crest: a star over it, in a bar of steel
        plate([(-0.62, 0.10), (0.62, 0.10), (0.78, -0.06), (0.52, -0.16), (-0.52, -0.16), (-0.78, -0.06)], 0.16, st, 0.03, at(0, -0.24, 1.52))
        gem(star(5, 0.40, 0.17), 0.30, g, matrix=at(0, -0.36, 1.56))
    studs(k, 5, st, lit, off, 1.06, 0.0, -0.36, 0.088, 0.225)
    number(n, st, -0.58, 0.17, 1.38)


@tier(25, 29, "a855ff")
def caller(n, k):
    gun = dark("GunBlue", (0.060, 0.062, 0.085), 0.24)
    st = steel("GunBright", (0.56, 0.57, 0.66), 0.18)
    brass, copper = gold("RoundBrass", (1.0, 0.64, 0.22), 0.16), gold("RoundCopper", (0.92, 0.36, 0.16), 0.2)
    felt = mat("HatFelt", (0.034, 0.026, 0.048), 0.0, 0.85, kind="cloth")
    band = mat("HatBand", (0.26, 0.035, 0.52), 0.0, 0.4, kind="lacquer")
    hole = mat("Chamber", (0.004, 0.004, 0.006), 0.0, 0.8, kind="plain")
    lit = light("Violet", (0.60, 0.12, 1.0), 2.6)
    down = -0.22
    c = at(0, 0, down, scale=0.97)
    # Rounds standing out from behind it, like a sun
    rays = 14
    for i in range(rays):
        a = TAU * (i + 0.5) / rays
        if math.cos(a) < 0.55:
            bullet(brass, copper, 0.150, 0.86, c @ MOVE((0, 0.34, 0)) @ spin(a) @ MOVE((0, 0, 1.40 if abs(math.sin(a)) > 0.8 else 1.30 if abs(math.sin(a)) > 0.5 else 1.14)))
    ring(1.50, 0.075, st, c @ at(0, 0.30, 0), steps=96, sides=10)
    # The cylinder, seen from the hammer's end: six chambers, flutes between them
    shape = []
    for i in range(6 * 24):
        a = TAU * i / 144
        f = abs(math.remainder(a, TAU / 6)) / (TAU / 12)      # 0 at a flute, 1 at a chamber
        shape.append(((1.66 - 0.17 * max(0.0, 1 - (f / 0.42) ** 2) ** 0.5 if f < 0.42 else 1.66) * 1.0, a))
    outline_ = [(r * math.sin(a), r * math.cos(a)) for r, a in shape]
    plate(outline_, 0.46, gun, 0.04, c)
    outline([(x * 0.985, z * 0.985) for x, z in outline_], 0.034, st, c @ at(0, -0.235, 0))
    for i in range(6):
        a = TAU * (i + 0.5) / 6
        m = c @ spin(a) @ at(0, -0.24, 1.33)
        lathe([(0, 0.004), (0.272, 0.004), (0.272, -0.02), (0, -0.02)], hole, 36, matrix=m @ FACE_FRONT)
        ring(0.278, 0.030, st, m, steps=40, sides=10)
        # (loaded from the top round to the foot, both sides)
        turn = [0, 5, 1, 4, 2, 3].index(i)
        if turn < k + 2:
            lathe([(0, 0.05), (0.095, 0.05), (0.105, 0.035), (0.11, 0.06), (0.225, 0.06), (0.245, 0.04), (0.245, 0.0), (0, 0.0)], brass, 36, matrix=m @ FACE_FRONT)
            lathe([(0, 0.062), (0.07, 0.058), (0.085, 0.045)], copper, 24, matrix=m @ FACE_FRONT)
            ring(0.17, 0.010, copper, m @ at(0, -0.062, 0), steps=32, sides=6)
    ring(0.985, 0.036, lit, c @ at(0, -0.30, 0), steps=96, sides=8)
    lathe([(0, 0.36), (0.95, 0.36), (0.97, 0.34), (0.97, 0.2), (0, 0.2)], dark("CallDark", (0.018, 0.012, 0.028), 0.4), 80, matrix=c @ FACE_FRONT)
    # The hat over it: a wide brim turned down in front, the crown pinched
    hat = MOVE((0, -0.42, 1.42)) @ spin(-0.10) @ spin(-0.30, "X")
    bm = bmesh.new()
    rings = []
    for r, z in ((0.60, 0.02), (0.80, -0.01), (1.02, -0.02), (1.22, 0.03), (1.30, 0.10), (1.30, 0.13), (1.21, 0.075), (1.02, 0.03), (0.80, 0.045), (0.60, 0.08)):
        rings.append([bm.verts.new((r * 1.02 * math.cos(TAU * j / 72), r * 0.80 * math.sin(TAU * j / 72), z - 0.16 * max(0.0, -math.sin(TAU * j / 72)) ** 2 * (r - 0.6) + 0.20 * math.cos(TAU * j / 72) ** 2 * (r - 0.6))) for j in range(72)])
    for a, b in zip(rings, rings[1:]):
        for j in range(72):
            bm.faces.new((a[j], a[(j + 1) % 72], b[(j + 1) % 72], b[j]))
    mt.add(bm, felt, "Body", 0.0, True, hat)
    bm = bmesh.new()
    rings = []
    for r, z, dent in ((0.66, 0.0, 0), (0.655, 0.16, 0), (0.62, 0.42, 0.05), (0.56, 0.64, 0.16), (0.44, 0.76, 0.24), (0.24, 0.70, 0.20), (0.02, 0.60, 0.0)):
        row = []
        for j in range(72):
            a = TAU * j / 72
            front = max(0.0, -math.sin(a)) ** 2
            pinch = 1.0 - dent * (math.exp(-((abs(math.cos(a)) - 0.62) / 0.22) ** 2) * front)
            row.append(bm.verts.new((r * 1.02 * pinch * math.cos(a), r * 0.82 * pinch * math.sin(a), z + 0.10 * front * (z / 0.7))))
        rings.append(row)
    for a, b in zip(rings, rings[1:]):
        for j in range(72):
            bm.faces.new((a[j], a[(j + 1) % 72], b[(j + 1) % 72], b[j]))
    bm.faces.new(rings[-1])
    mt.add(bm, felt, "Body", 0.0, True, hat)
    lathe([(0.662, 0.05), (0.682, 0.06), (0.676, 0.20), (0.654, 0.21)], band, 72, matrix=hat @ Matrix.Diagonal((1.02, 0.82, 1, 1)))
    lathe([(0.684, 0.055), (0.692, 0.065), (0.684, 0.075)], lit, 72, matrix=hat @ Matrix.Diagonal((1.02, 0.82, 1, 1)))
    if k >= 2:      # a feather in it
        feather(1.0, 0.26, 0.03, band, st, hat @ MOVE((0.56, -0.24, 0.10)) @ spin(0.55), 0.16, 3, 2)
    if k >= 4:      # and an ace
        q = hat @ MOVE((-0.44, -0.56, 0.30)) @ spin(-0.35) @ spin(-0.25, "Z")
        plate(round_box(0.19, 0.27, 0.04), 0.02, mat("CardPaper", (0.86, 0.83, 0.76), 0.0, 0.5, kind="plain"), 0.004, q)
        plate(suit("spade", 0.12), 0.02, hole, 0.0, q @ at(0, -0.015, 0))
    number(n, st, -0.62, down, 1.34)


@tier(30, 34, "6d6bff")
def fixer(n, k):
    g, old = gold("KeyGold", (1.0, 0.62, 0.20), 0.17), gold("KeyOld", (0.70, 0.36, 0.09), 0.28)
    st = steel("FixSteel", (0.56, 0.60, 0.76), 0.18)
    wall = mat("TowerWall", (0.040, 0.036, 0.095), 0.4, 0.4, kind="metal")
    face = mat("FixFace", (0.016, 0.014, 0.044), 0.2, 0.34, kind="lacquer")
    am = stone("Topaz", (0.010, 0.010, 0.17), (0.04, 0.06, 0.52), (0.14, 0.22, 0.95), (0.66, 0.74, 1.0))
    lit, off = light("Window", (0.26, 0.28, 1.0), 2.0), dark("StudOff", (0.02, 0.018, 0.05), 0.4)
    warm, cool = light("Lamp", (1.0, 0.66, 0.24), 2.4), light("Sky", (0.16, 0.55, 1.0), 2.0)
    rng = random.Random(12)
    # The city behind it: a tower more either side every level, and more windows lit
    towers = [(0.0, 0.62, 2.36), (0.52, 0.46, 1.98), (-0.52, 0.46, 2.10), (0.98, 0.46, 1.66), (-0.98, 0.46, 1.52), (1.40, 0.42, 1.30), (-1.40, 0.42, 1.40), (1.78, 0.38, 0.90), (-1.78, 0.38, 0.98)]
    for i, (x, w, top) in enumerate(towers[:3 + 2 * min(k, 3)]):
        top = top - 0.42 + 0.075 * k
        y = 0.46 + 0.10 * (i % 3)
        box((w, 0.44, top + 1.3), wall, 0.015, at(x, y, (top - 1.3) / 2))
        for s in (-1, 1):
            box((0.035, 0.46, top + 1.3), st, 0.006, at(x + s * w / 2, y, (top - 1.3) / 2))
        kind = i % 4
        if kind == 0:       # a spire
            lathe([(0, 0.52), (0.02, 0.30), (0.05, 0.26), (0.07, 0.10), (0.16, 0.06), (0.17, 0)], st, 16, matrix=at(x, y, top))
            ball(0.04, warm, at(x, y, top + 0.50))
        elif kind == 1:     # a step and a tank
            box((w * 0.62, 0.32, 0.18), wall, 0.01, at(x, y, top + 0.09))
            lathe([(0, 0.24), (0.10, 0.17), (0.10, 0), (0, 0)], st, 18, matrix=at(x, y, top + 0.18))
        elif kind == 2:
            box((w * 1.10, 0.48, 0.07), st, 0.01, at(x, y, top + 0.03))
        else:
            plate([(-w / 2, 0), (w / 2, 0), (w / 2, 0.24)], 0.42, wall, 0.01, at(x, y, top))
        cols, z = max(2, round(w / 0.16)), top - 0.14
        while z > -0.4:
            for c in range(cols):
                if rng.random() < 0.42 + 0.11 * k:
                    box((w / cols * 0.52, 0.03, 0.105), (warm, lit, cool)[rng.choice((0, 0, 1, 1, 2))], 0.0, at(x + (c + 0.5 - cols / 2) * w / cols, y - 0.225, z))
            z -= 0.185
    # The keys to it, crossed
    for s in (False, True):
        m = at(0, 0.24 if s else 0.02, -0.46, flip=s) @ spin(-1.02)
        lathe([(0, -2.26), (0.105, -2.26), (0.105, 1.62), (0, 1.62)], g, 20, matrix=m)
        for z in (-2.16, 1.10, 1.32, 1.50):
            ring(0.125, 0.045, old, m @ MOVE((0, 0, z)) @ FACE_FRONT, steps=24, sides=8)
        for a in (0, 1, 2):         # its bow: three rings
            b = TAU * a / 3
            ring(0.20, 0.070, g, m @ MOVE((0.25 * math.sin(b), 0, 1.92 + 0.25 * math.cos(b))), steps=36, sides=10)
        set_stone(0.105, am, old, m @ at(0, -0.09, 1.92), 4)
        plate([(0.06, -2.20), (0.52, -2.20), (0.52, -2.02), (0.36, -2.02), (0.36, -1.90), (0.52, -1.90), (0.52, -1.66), (0.34, -1.66), (0.34, -1.78), (0.22, -1.78), (0.22, -1.62), (0.06, -1.62)], 0.13, g, 0.02, m)
    # The plate
    shape = heater(1.36, 1.24)
    shield(shape, wall, g, face, -0.22, 0.22, 0.095)
    outline([(x * 0.925, z * 0.925) for x, z in shape], 0.024, lit, at(0, -0.345, 0))
    for s in (-1, 1):
        set_stone(0.15, am, g, at(1.36 * s, -0.36, 1.20), 6)
    if k >= 2:
        set_stone(0.17, am, g, at(0, -0.40, 1.26), 6)
    if k >= 4:
        for s in (-1, 1):
            set_stone(0.12, am, g, at(1.36 * s, -0.36, 0.12), 6)
    studs(k, 5, g, lit, off, 0.92, 0.0, -0.44, 0.080, 0.255)
    number(n, g, -0.66, 0.14, 1.34)


@tier(35, 39, "2f8bff")
def chief(n, k):
    st = steel("ChiefSteel", (0.62, 0.70, 0.82), 0.15)
    blue = steel("ChiefBlue", (0.10, 0.22, 0.50), 0.22)
    pale = steel("ChiefPale", (0.86, 0.91, 0.98), 0.10)
    dk = dark("ChiefDark", (0.014, 0.020, 0.042), 0.35)
    grip = mat("GripLeather", (0.030, 0.034, 0.055), 0.0, 0.6, kind="leather")
    sap = stone("Sapphire", (0.003, 0.018, 0.17), (0.012, 0.09, 0.55), (0.06, 0.32, 1.0), (0.62, 0.86, 1.0))
    lit, off = light("Blue", (0.05, 0.42, 1.0), 2.8), dark("StudOff", (0.012, 0.022, 0.05), 0.4)
    # Two machetes behind it, points up
    for s in (False, True):
        m = at(0, 0.92 if s else 0.72, -0.35, flip=s) @ spin(0.58)
        blade([(0, 0.2), (0, 1.0), (0.02, 1.8), (0.05, 2.3), (0.22, 2.72)], [(0.16, 0.20), (0.17, 0.24), (0.17, 0.30), (0.15, 0.27), (0.0, 0.01)], 0.05, pale, m)
        plate([(-0.15, 0.2), (0.17, 0.2), (0.15, -1.5), (0.24, -1.72), (-0.10, -1.78), (-0.16, -1.4)], 0.15, grip, 0.04, m)
        for z in (-0.4, -0.8, -1.2):
            lathe([(0, 0.105), (0.05, 0.10), (0.06, 0.07), (0, 0.07)], pale, 14, matrix=m @ at(0, 0, z) @ FACE_FRONT)
    # The wings, swept up: longer, and a row in front of a row
    big = 0.84 + 0.030 * k
    rows = [(7 + k // 2, 0.12, 2.20, 1.10 * big, 1.32 * big, 1.02 * big, 0.44, 0.0, blue, st)]
    if k >= 1:
        rows.append((6 + k // 2, 0.24, 2.10, 0.74 * big, 0.90 * big, 0.72 * big, 0.38, 0.13, st, blue))
    if k >= 3:
        rows.append((6, 0.34, 2.00, 0.46 * big, 0.54 * big, 0.44 * big, 0.31, 0.26, pale, blue))
    for s in (False, True):
        swept(s, 0.34, [(0.80, 0, -0.72), (1.12, 0, 0.0), (1.38, 0, 0.72), (1.60, 0, 1.22)], rows, pale, blue)
    shape = heater(1.32, 1.42)
    shield(shape, blue, st, dk, -0.16, 0.22, 0.105)
    outline([(x * 0.925, z * 0.925) for x, z in shape], 0.026, lit, at(0, -0.29, 0))
    # Its stones: one over it, then one each side, then two more
    set_stone(0.24, sap, pale, at(0, -0.36, 1.40), 8)
    for s in (-1, 1):
        if k >= 2:
            set_stone(0.16, sap, pale, at(1.32 * s, -0.32, 1.28), 6)
        if k >= 4:
            set_stone(0.13, sap, pale, at(1.26 * s, -0.32, 0.10), 6)
    blade([(0, 1.60), (0, 1.78), (0, 2.02), (0, 2.44)], [0.06, 0.13, 0.10, 0.0], 0.09, pale, at(0, -0.22, 0))
    for s in (-1, 1):
        blade([(0, 0.0), (0, 0.2), (0, 0.62)], [0.09, 0.09, 0.0], 0.07, pale, at(0.20 * s, -0.20, 1.60) @ spin(0.62 * s))
    studs(k, 5, st, lit, off, 1.04, 0.0, -0.40, 0.084, 0.225)
    number(n, st, -0.62, 0.19, 1.36)


@tier(40, 44, "2ee87a")
def underboss(n, k):
    g, old = gold("BossGold", (1.0, 0.62, 0.18), 0.15), gold("BossOld", (0.66, 0.33, 0.07), 0.28)
    st = steel("BossSteel", (0.72, 0.78, 0.78), 0.13)
    dk = dark("BossDark", (0.012, 0.034, 0.024), 0.34)
    em = stone("Emerald", (0.0, 0.040, 0.016), (0.004, 0.19, 0.065), (0.03, 0.62, 0.22), (0.56, 1.0, 0.66))
    velvet = mat("CapVelvet", (0.006, 0.12, 0.045), 0.0, 0.8, kind="velvet")
    lit, off = light("Green", (0.04, 1.0, 0.32), 2.4), dark("StudOff", (0.010, 0.04, 0.02), 0.4)
    # Daggers behind it, a pair more every level
    spots = [0.98, 1.62, 1.30, 0.70, 1.94][:k + 1]
    for i, a in enumerate(spots):
        for s in (False, True):
            m = at(0, 0.50 + 0.10 * i, -0.10, flip=s) @ spin(a) @ MOVE((0, 0, 0.12))
            blade([(0, 0.8), (0, 1.2), (0, 1.8), (0, 2.30)], [0.15, 0.17, 0.12, 0.0], 0.07, st, m)
            tube([(0, -0.075, 1.0), (0, -0.07, 1.5), (0, -0.04, 1.95)], [0.016, 0.014, 0.004], old, 6, matrix=m)
    laurel(9, g, old, old, 0.20, 1.2, None)
    # The plate: a gold frame cut like the stones in it
    cut_ = lambda w, h, c: [(w - c, h), (w, h - c), (w, c - h), (w - c, -h), (c - w, -h), (-w, c - h), (-w, h - c), (c - w, h)]
    plate(cut_(1.46, 1.38, 0.52), 0.24, g, 0.05, at(0, -0.06, -0.02))
    outline(cut_(1.46, 1.38, 0.52), 0.060, old, at(0, -0.17, -0.02))
    inner = cut_(1.20, 1.12, 0.42)
    plate(inner, 0.08, dk, 0.02, at(0, -0.20, -0.02))
    outline(inner, 0.036, lit, at(0, -0.235, -0.02))
    # Emeralds set round it, more of them every level
    rim = cut_(1.33, 1.25, 0.47)
    spots = []
    for i in range(8):
        a, b = Vector((*rim[i], 0)), Vector((*rim[(i + 1) % 8], 0))
        steps = 3 if (b - a).length > 1 else 2
        spots += [a.lerp(b, (j + 0.5) / steps) for j in range(steps)]
    show = 8 + 3 * k
    for i, p in enumerate(sorted(spots, key=lambda p: -p.y)):
        m = at(p.x, -0.20, p.y - 0.02)
        if p.y < -1.2 and abs(p.x) < 0.75:      # (where its dots are)
            continue
        if i < show:
            set_stone(0.105, em, g, m, 4, 8)
        else:
            ball(0.062, old, m, scale=(1, 0.7, 1))
    crown(0.70, 0.60 + 0.025 * k, g, velvet, (em, em), MOVE((0, -0.42, 1.08)) @ spin(0.13, "X"), 5 if k < 2 else 7, 0.82, mat("Pearl", (0.82, 0.80, 0.76), 0.0, 0.22, kind="tooth"))
    for i in range(5):
        m = at((i - 2) * 0.25, -0.24, -1.26)
        lathe([(0, 0.02), (0.115, 0.02), (0.12, 0.0), (0.12, -0.10), (0, -0.10)], old, 28, matrix=m @ FACE_FRONT)
        ball(0.082, lit if i <= k else off, m @ MOVE((0, -0.02, 0)), scale=(1, 0.65, 1))
    number(n, g, -0.62, -0.02, 1.38)


@tier(45, 49, "ff2a55")
def kingpin(n, k):
    g, old = gold("PinGold", (1.0, 0.58, 0.15), 0.16), gold("PinOld", (0.60, 0.27, 0.06), 0.28)
    dk = dark("PinDark", (0.040, 0.006, 0.014), 0.34)
    ruby = stone("Ruby", (0.10, 0.0, 0.010), (0.36, 0.002, 0.030), (0.90, 0.012, 0.060), (1.0, 0.46, 0.46))
    belly = gold("PinBelly", (1.0, 0.80, 0.50), 0.2)
    skin = mat("SkinUnder", (0.24, 0.09, 0.02), 0.6, 0.4, kind="plain")
    tooth = mat("Fang", (0.92, 0.88, 0.78), 0.0, 0.25, kind="tooth")
    red = mat("PinRed", (0.34, 0.004, 0.030), 0.2, 0.28, kind="lacquer")
    lit, off = light("Ruby Light", (1.0, 0.03, 0.12), 2.8), dark("StudOff", (0.05, 0.006, 0.012), 0.4)
    # Spines of flame-cut gold behind it, more every level
    many = 9 + 2 * k
    for i in range(many):
        a = -2.05 + 4.10 * i / (many - 1)
        l = (2.14 if i % 2 == 0 else 1.78) - 0.16 * abs(a) / 2
        blade([(0, 1.1), (0.03, 1.45), (-0.02, 1.8), (0.05, l + 0.10)], [0.15, 0.16, 0.10, 0.0], 0.06, g if i % 2 == 0 else red, MOVE((0, 0.62 + 0.02 * (i % 2), 0)) @ spin(a))
    shape = heater(1.34, 1.42)
    shield(shape, red, g, dk, -0.06, 0.22, 0.10)
    outline([(x * 0.925, z * 0.925) for x, z in shape], 0.026, lit, at(0, -0.19, 0))
    # The serpent: up from the foot, round the shield, over the top of it
    pts = [(0.35, -0.30, -2.02), (-0.28, -0.46, -1.92), (-0.98, -0.28, -1.62), (-1.52, 0.12, -1.12), (-1.40, 0.42, -0.60), (-1.10, 0.34, -0.20), (-1.42, -0.20, 0.10), (-1.76, -0.20, 0.52), (-1.66, 0.26, 1.02),
           (-1.10, 0.40, 1.40), (-0.40, 0.26, 1.70), (0.36, 0.10, 1.86), (1.06, 0.06, 1.70), (1.60, -0.10, 1.32), (1.56, -0.44, 0.90), (1.34, -0.74, 0.80)]
    if k >= 2:      # (longer: its tail comes round the other side too)
        pts = [(1.98, 0.10, 0.10), (1.78, -0.10, -0.42), (1.38, -0.30, -1.02), (0.92, -0.36, -1.58)] + pts
    N = 190 + 40 * (k >= 2)
    line = curve(pts, N)
    rad = [0.045 + (0.215 + 0.008 * k) * min(1.0, i / N * 2.2) ** 0.8 - 0.05 * max(0.0, i / N - 0.86) / 0.14 for i in range(N + 1)]
    for q in range(0, N, 30):
        seg = line[q:q + 31]
        if len(seg) > 1:
            tube([tuple(p) for p in seg], [r * 0.93 for r in rad[q:q + 31]], skin, 18)
    rr.scales(line, rad, g, belly, Matrix.Identity(4))
    rr.viper_head(g, skin, lit, tooth, MOVE((1.30, -0.92, 0.86)) @ spin(0.34, "Z") @ spin(0.30, "X") @ Matrix.Scale(1.24, 4))
    # Rubies along its back, one more every level
    for i in range(2 + k):
        p = line[int(N * (0.52 + 0.066 * i))]
        set_stone(0.135, ruby, old, MOVE((p.x, p.y - 0.26, p.z)), 4)
    set_stone(0.19, ruby, g, at(0, -0.44, -1.40), 8)
    studs(k, 5, g, lit, off, 1.04, 0.0, -0.34, 0.080, 0.215)
    number(n, g, -0.66, 0.17, 1.32)


@tier(50, 50, "ffc23a")
def king(n, k):
    g, deep = gold("CityGold", (1.0, 0.64, 0.19), 0.14), gold("CityDeep", (0.72, 0.33, 0.06), 0.26)
    white = gold("WhiteGold", (1.0, 0.86, 0.58), 0.12)
    dia = stone("Diamond", (0.006, 0.045, 0.20), (0.025, 0.16, 0.48), (0.12, 0.42, 0.85), (0.42, 0.78, 1.0), (1.0, 1.0, 1.0))
    ruby = stone("KingRuby", (0.10, 0.0, 0.004), (0.36, 0.002, 0.010), (0.85, 0.012, 0.020), (1.0, 0.42, 0.34))
    dk = dark("KingDark", (0.040, 0.018, 0.040), 0.3)
    lit = light("Sun", (1.0, 0.62, 0.12), 2.8)
    warm, blue = light("Lamp", (1.0, 0.72, 0.30), 2.6), light("CityBlue", (0.20, 0.62, 1.0), 2.4)
    # Wings, three rows
    for s in (False, True):
        swept(s, 0.36, [(0.86, 0, -0.86), (1.20, 0, -0.16), (1.42, 0, 0.56), (1.58, 0, 1.06)],
              [(9, 0.06, 2.25, 1.06, 1.06, 0.96, 0.42, 0.0, g, deep), (8, 0.22, 2.15, 0.76, 0.86, 0.72, 0.36, 0.13, white, g), (7, 0.34, 2.05, 0.46, 0.52, 0.44, 0.30, 0.26, g, deep)], g, deep)
    # rays behind
    for i in range(28):
        a = TAU * i / 28
        blade([(0, 0.9), (0, 1.3), (0, (2.02, 1.52, 1.74, 1.52)[i % 4])], [0.10, 0.085, 0.0], 0.06, white if i % 2 else g, MOVE((0, 0.24, -0.12)) @ spin(a))
    # The crown over it is the city: towers for its points, lit
    rng = random.Random(21)
    band = 1.10
    m0 = MOVE((0, -0.10, 0.94)) @ spin(0.10, "X")
    lathe([(0.98, 0.0), (1.10, 0.0), (1.14, 0.05), (1.09, 0.09), (1.07, 0.12), (1.07, 0.30), (1.10, 0.33), (1.14, 0.37), (1.09, 0.42), (0.98, 0.42)], g, 72, matrix=m0 @ Matrix.Diagonal((1, 0.62, 1, 1)))
    for i in range(9):
        a = -1.25 + 2.5 * i / 8
        q = m0 @ Matrix.Diagonal((1, 0.62, 1, 1)) @ spin(a, "Z") @ MOVE((0, -1.09, 0.21))
        set_stone(0.105 if i % 2 else 0.135, dia if i % 2 else ruby, white, MOVE(q.translation) @ spin(a * 0.8, "Z"), 4)
    for x, w, h in ((0.0, 0.40, 0.84), (0.36, 0.30, 0.56), (-0.36, 0.30, 0.62), (0.68, 0.28, 0.72), (-0.68, 0.28, 0.66), (0.96, 0.22, 0.42), (-0.96, 0.22, 0.48)):
        y = -0.60 * math.sqrt(max(0.0, 1 - (x / 1.12) ** 2)) + 0.10
        m = m0 @ MOVE((x, y, 0.38))
        box((w, 0.24, h), dk, 0.012, m @ MOVE((0, 0, h / 2)))
        for s in (-1, 1):
            box((0.035, 0.26, h + 0.02), g, 0.006, m @ MOVE((s * w / 2, 0, h / 2)))
        box((w + 0.06, 0.28, 0.06), g, 0.01, m @ MOVE((0, 0, h)))
        lathe([(0, 0.34), (0.018, 0.16), (0.05, 0.10), (0.11, 0.0)], white, 14, matrix=m @ MOVE((0, 0, h + 0.02)) @ Matrix.Scale(1.0 if w > 0.35 else 0.62, 4))
        cols, z = max(2, round(w / 0.12)), h - 0.12
        while z > 0.05:
            for c in range(cols):
                if rng.random() < 0.80:
                    box((w / cols * 0.50, 0.03, 0.075), blue if rng.random() < 0.25 else warm, 0.0, m @ MOVE(((c + 0.5 - cols / 2) * w / cols * 0.9, -0.125, z)))
            z -= 0.125
    # The plate: a sun disc, a shield of dark enamel, diamonds round it
    c = at(0, 0, -0.32)
    lathe([(0, 0.0), (1.34, 0.0), (1.40, 0.05), (1.36, 0.16), (1.24, 0.18), (1.18, 0.10), (0, 0.10)], deep, 96, matrix=c @ at(0, -0.10, 0) @ FACE_FRONT)
    ring(1.29, 0.070, g, c @ at(0, -0.26, 0), steps=96, sides=12)
    for i in range(28):
        a = TAU * (i + 0.5) / 28
        q = c @ MOVE((1.29 * math.sin(a), -0.34, 1.29 * math.cos(a)))
        (brilliant(0.080, 0.10, dia, q) if i % 2 else ball(0.070, white, q))
    ring(1.13, 0.032, lit, c @ at(0, -0.24, 0), steps=96, sides=8)
    for i in range(24):
        a, w = TAU * i / 24, math.pi / 24
        plate([(0.05 * math.sin(-w), 0.05), (1.10 * math.sin(-w), 1.10), (1.10 * math.sin(w), 1.10), (0.05 * math.sin(w), 0.05)], 0.04, dk if i % 2 else dark("KingRay", (0.085, 0.034, 0.055), 0.3), 0.0, c @ spin(a) @ at(0, -0.215, 0))
    # laurel, and the stone at the foot of it
    laurel(5, white, g, deep, -0.10, 1.25, ruby[2])
    diamond(0.42, dia, at(0, -0.72, -1.58) @ spin(0.20, "X") @ spin(TAU / 32, "Z"))
    for s in (-1, 1):
        tube([(0.0, -0.62, -2.04), (0.24 * s, -0.86, -1.87), (0.42 * s, -0.96, -1.63), (0.37 * s, -0.92, -1.46)], [0.070, 0.058, 0.045, 0.02], g, 12)
    number(n, g, -0.66, -0.26, 1.46, (1.0, 0.96, 0.84))


def made():
    out = {}
    for first, last, glow, fn in TIERS:
        for n in range(first, last + 1):
            out["level_%02d" % n] = ((lambda fn=fn, n=n, k=n - first: fn(n, k)), glow)
    return out


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    os.makedirs(args[0], exist_ok=True)
    all_ = made()
    for name in ["level_%02d" % int(a) for a in args[2:]] or list(all_):
        rr.shoot(name, os.path.abspath(args[0]), args[1] == "look", all_, frame=FRAMES.get(next(t[0] for t in TIERS if t[0] <= int(name[-2:]) <= t[1]), FRAME))
