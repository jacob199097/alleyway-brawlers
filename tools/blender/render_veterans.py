# The metalwork of veteran cards: what a card's edge is forged with once it has earned it (UI.veteran_fx, card_core.gdshaderinc). Seven
# styles, one for each kind of clan (godot/data/veterans.json says which clan wears which), in three tiers: bronze, then
# steel with more to it, then gold with the clan's emblem on top. Built with the totems' tools, lit like a jeweller's window, painted and
# inked like the cards (develop.py), seen straight on.
#   blender --background --factory-startup --python tools/blender/render_veterans.py -- <folder> <full|look> [style[:tier]]... [tag]   (none: all)
# -> <style>_<tier>.webp: its colour and what it covers (its shadow on the card too); <style>_<tier>_n.webp: which way each part faces
# (red across, green up) and how much it glows (blue). They go to assets/veteran. Both show the card and a little round it:
# SPAN card widths wide and high (the same numbers as in card_core.gdshaderinc).
# tag: the plate a veteran's knockouts are counted on (ui/ko_tag.gd): tag.webp, a row for each tier, its middle made to be stretched.
import math
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy                                  # noqa: E402
import numpy as np                          # noqa: E402
from mathutils import Matrix, Vector        # noqa: E402
import detail                               # noqa: E402
import develop                              # noqa: E402
import film                                 # noqa: E402
import make_totems as mt                    # noqa: E402
ADD = mt.add                                # (the arenas' scripts put a quicker one in its place, for sets: not here)
import render_arena as ra                   # noqa: E402
import sculpt                               # noqa: E402
from make_totems import FACE_FRONT, TAU, at, ball, bolt, box, curve, gem, lathe, mat, outline, plate, put_parts, ring, shard, star, tube   # noqa: E402

mt.add = ADD
SPAN = (1.12, 1.64)                         # what the picture shows, in card widths
U = 8.0                                     # the card is this wide here (so its fittings are about as big as a totem's parts)
W, H = U / 2, U / 2 * 1492 / 1054           # half its width, half its height
TYPE = -0.147 * U                           # how high the line with the card's type is: there's room beside it
STYLES = {}
METAL = {1: ((0.60, 0.27, 0.095), 0.33), 2: ((0.56, 0.60, 0.67), 0.22), 3: ((1.0, 0.63, 0.19), 0.17)}
DARK = {1: (0.10, 0.066, 0.05), 2: (0.065, 0.07, 0.085), 3: (0.035, 0.024, 0.032)}
POWER = {1: 0.55, 2: 1.0, 3: 1.5}


def style(glow, gem_):
    """glow: what shines in it; gem_: its stones' colour (linear)."""
    def add(fn):
        STYLES[fn.__name__] = (fn, glow, gem_)
        return fn
    return add


class Kit:
    """A tier's metals, and the card's four corners and four sides."""

    def __init__(self, t, glow, stone):
        c, r = METAL[t]
        self.t = t
        self.main = mat("VetMain", c, 1.0, r, kind="forged")
        self.dull = mat("VetDull", tuple(v * 0.55 for v in c), 1.0, r + 0.16, kind="forged")
        self.dark = mat("VetDark", DARK[t], 0.9, 0.36, kind="plain")
        self.glow = mat("VetGlow", glow, 0.0, 0.4, glow, POWER[t], kind="glow")
        self.stone = mat("VetStone", stone, 0.15, 0.08, glow, 0.25 * t, kind="crystal")

    def corners(self):
        """Each corner's own space: its origin the card's corner, x and z outward. -> (matrix, top, right)"""
        for sx in (1, -1):
            for sz in (1, -1):
                yield Matrix.Translation((sx * W, 0, sz * H)) @ Matrix.Diagonal((sx, 1, sz, 1)), sz > 0, sx > 0

    def sides(self):
        """The two long sides: origin half way up the card's edge, x outward, z up."""
        for sx in (1, -1):
            yield Matrix.Translation((sx * W, 0, 0)) @ Matrix.Diagonal((sx, 1, 1, 1))

    def ends(self):
        """Top and bottom: origin in the middle of the edge, z outward."""
        for sz in (1, -1):
            yield Matrix.Translation((0, 0, sz * H)) @ Matrix.Diagonal((1, 1, sz, 1)), sz > 0

    def runs(self, inset, corner):
        """The four edges as lines from corner to corner (stopping short of each by `corner`), `inset` in from the edge: (from, to)."""
        x, z = W - inset, H - inset
        return [((-x, -H + corner), (-x, H - corner)), ((x, -H + corner), (x, H - corner)), ((-W + corner, z), (W - corner, z)), ((-W + corner, -z), (W - corner, -z))]


def along(a, b, step):
    """Places evenly along a line, about `step` apart: (x, z, the way it runs as a turn for at())"""
    n = max(1, round(math.hypot(b[0] - a[0], b[1] - a[1]) / step))
    turn = math.atan2(b[0] - a[0], b[1] - a[1])
    return [(a[0] + (b[0] - a[0]) * (i + 0.5) / n, a[1] + (b[1] - a[1]) * (i + 0.5) / n, turn) for i in range(n)], math.hypot(b[0] - a[0], b[1] - a[1]) / n


def rim(k, r=0.045, inset=0.03, material=None, y=-0.03):
    """A thin round bar right round the card."""
    x, z, c = W - inset, H - inset, 0.16
    pts = []
    for sx, sz, a0 in ((1, 1, 0.0), (-1, 1, 0.25), (-1, -1, 0.5), (1, -1, 0.75)):
        for i in range(7):
            a = TAU * (a0 + 0.25 * i / 6)
            pts.append((sx * (x - c) + c * math.cos(a), y, sz * (z - c) + c * math.sin(a)))
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        tube([p, q], [r, r], material or k.main, 10)
        ball(r, material or k.main, at(*p))


def stars(k):
    """The plate at the foot of the card that says which tier it is: a star for each."""
    m = Matrix.Translation((0, 0, -H))
    w = 0.40 + 0.32 * k.t
    face = [(-w, 0.24), (w, 0.24), (w + 0.18, 0.02), (w, -0.27), (0.12, -0.34), (-0.12, -0.34), (-w, -0.27), (-w - 0.18, 0.02)]
    plate(face, 0.16, k.dark, 0.03, m @ at(0, -0.10, 0))
    outline(face, 0.032, k.main, m @ at(0, -0.17, 0))
    for i in range(k.t):
        x = (i - (k.t - 1) / 2) * 0.57
        gem(star(5, 0.245, 0.108), 0.24, k.main, matrix=m @ at(x, -0.19, -0.035))
        ring(0.262, 0.013, k.glow, m @ at(x, -0.17, -0.035), steps=32, sides=6)


def emblem(k, fn, size, z=0.0, y=-0.32, flat=0.5, glow=0.35):
    """The clan's own totem as the crest: `size` of its real one, pressed flat; glow: how much of its light it keeps."""
    done = put_parts()
    fn()
    for o in list(bpy.context.scene.objects):
        if o.name.startswith("Flame"):
            bpy.data.objects.remove(o)
    for m in bpy.data.materials:
        if "spec" in m and not m.name.startswith("Vet"):
            m["spec"] = {**m["spec"].to_dict(), "power": m["spec"]["power"] * glow}
    done(Matrix.Translation((0, y, H + z)) @ Matrix.Diagonal((size, size * flat, size, 1)))


TAG = (5.0, 1.9)                            # what a row of tag.webp shows, in the metalwork's own units


def tag(k):
    """A dog tag riveted to the card, a skull on its end: the number goes on the dark plate beside it."""
    face = [(-1.5, 0.50), (1.86, 0.50), (2.14, 0.22), (2.14, -0.22), (1.86, -0.50), (-1.5, -0.50)]
    plate(face, 0.18, k.dark, 0.03, at(0, -0.09, 0))
    outline(face, 0.085, k.main, at(0, -0.18, 0))
    for x, z in face:
        ball(0.083, k.main, at(x, -0.18, z))
    outline([(x * (0.955 if x > 0 else 1), z * 0.70) for x, z in face], 0.022, k.dull, at(0, -0.19, 0))
    if k.t > 1:
        for z in (-1, 1):                    # (a spike off its end)
            gem([(0, 0.30), (0.10, 0.0), (0, -0.12), (-0.10, 0.0)], 0.2, k.main, matrix=at(2.12, -0.14, 0.36 * z, 1.57 - 0.6 * z))
    m = at(-1.55, -0.42, -0.06, -0.05, 1.30 if k.t < 3 else 1.22) @ Matrix.Rotation(-0.10, 4, "X")
    sculpt.human_skull(k.main, k.dark, None, m, 9000)
    for s in (-1, 1):
        ball(0.07, k.glow, m @ Matrix.Translation((0.152 * s, -0.275, 0.06)), scale=(1.0, 0.5, 0.8))
    if k.t == 3:                             # (and a crown on the last one)
        for i in range(5):
            a = (i - 2) * 0.50
            gem([(0, 0.34 - 0.05 * abs(i - 2)), (0.085, 0.0), (0, -0.05), (-0.085, 0.0)], 0.12, k.main, matrix=m @ at(0.36 * math.sin(a), -0.34 * math.cos(a), 0.56 - 0.04 * abs(i - 2), a * 0.5))
        ring(0.40, 0.045, k.main, m @ Matrix.Translation((0, 0.02, 0.50)) @ Matrix.Rotation(math.pi / 2 - 0.16, 4, "X"), steps=40, sides=8)


def tongue(length, width, bend, n=14):
    """A flame's outline from its foot, leaning over to `bend` at the tip."""
    left, right = [], []
    for i in range(n + 1):
        s = i / n
        mid = bend * s * s + 0.10 * width * math.sin(s * 7.0)
        w = width / 2 * (0.55 + 1.6 * s * (1 - s)) * (1 - s ** 2.2)
        left.append((mid - w, s * length))
        right.append((mid + w, s * length))
    return left[:-1] + [(bend, length)] + list(reversed(right[:-1]))


def flame(k, m, length, width, bend, hot=True):
    pts = tongue(length, width, bend)
    c = (bend * 0.12, length * 0.34)
    gem(pts, width * 0.62, k.main, c, m)
    if hot:
        gem([(x * 0.52 + bend * 0.05, z * 0.6 + length * 0.05) for x, z in pts], width * 0.62, k.glow, (c[0], c[1] * 0.75), m @ at(0, -width * 0.10, 0))


# ── The styles ───────────────────────────────────────────────────────────────

@style((1.0, 0.20, 0.01), (1.0, 0.22, 0.02))
def fire(k):
    """Charred iron with the fire still in its cracks, and flames forged in metal."""
    rnd = random.Random(3)
    rim(k, 0.034, 0.05, k.glow, -0.015)
    for a, b in k.runs(0.03, 0.5):
        spots, w = along(a, b, 0.78)
        for x, z, turn in spots:
            w2 = w / 2 - 0.02
            j = [rnd.uniform(-0.05, 0.05) for _ in range(8)]
            o = plate([(-0.12, -w2 + j[0]), (0.10 + j[1] * 0.6, -w2 + j[2]), (0.14 + j[3] * 0.6, 0.1 * j[4]), (0.10 + j[5] * 0.6, w2 + j[6]), (-0.12, w2 + j[7]), (-0.14, 0)], 0.14, k.dark, 0.0,
                      at(x, -0.05, z, turn, flip=False))
            sculpt.chip(o, 0.12, 260, int(x * 10 + z * 100) % 997)
            if k.t > 1:
                bolt(x, z, -0.13, 0.036, k.main)
    for m, top, _ in k.corners():
        # A bracket over the corner, and flames off it: up from the top ones, up the sides from the bottom ones
        arm = [(0.10, 0.10), (0.10, -1.0 - 0.28 * k.t), (-0.05, -1.12 - 0.28 * k.t), (-0.19, -0.9 - 0.25 * k.t), (-0.22, -0.22), (-0.9 - 0.25 * k.t, -0.19), (-1.12 - 0.28 * k.t, -0.05), (-1.0 - 0.28 * k.t, 0.10)]
        plate(arm, 0.16, k.main, 0.035, m @ at(0, -0.12, 0))
        outline(arm, 0.024, k.main, m @ at(0, -0.205, 0))
        plate([(0.02, 0.02), (0.02, -0.92 - 0.26 * k.t), (-0.05, -1.0 - 0.26 * k.t), (-0.12, -0.86 - 0.24 * k.t), (-0.145, -0.145), (-0.86 - 0.24 * k.t, -0.12), (-1.0 - 0.26 * k.t, -0.05), (-0.92 - 0.26 * k.t, 0.02)], 0.03, k.dark, 0.0, m @ at(0, -0.20, 0))
        for i in range(2 + 2 * k.t):                # (a row of small flames in it, licking away from the corner)
            s = 0.36 + 0.205 * i
            for q in (at(-0.045, -0.225, -s, math.pi), at(-s, -0.225, -0.045, -math.pi / 2)):
                gem([(x, z - 0.1) for x, z in tongue(0.21, 0.13, 0.035 * (-1) ** i)], 0.06, k.main, (0, -0.03), m @ q)
        for a, b in (((-0.045, -0.34), (-0.045, -0.86 - 0.24 * k.t)), ((-0.34, -0.045), (-0.86 - 0.24 * k.t, -0.045))):      # (an engraved groove, still hot)
            tube([(a[0], -0.20, a[1]), (b[0], -0.20, b[1])], [0.022, 0.012], k.glow, 6, matrix=m)
        up = Matrix.Identity(4) if top else Matrix.Diagonal((1, 1, -1, 1))
        n = 1 + k.t
        for i in range(n):
            s = i / max(1, n - 1)
            if top:
                flame(k, m @ at(0.03 - 1.0 * s * (0.5 + 0.2 * k.t), -0.2 + 0.02 * i, -0.02, 0.62 - 0.55 * s), (0.60 - 0.14 * s) * (0.72 + 0.12 * k.t), 0.36, 0.12 - 0.12 * s)
            else:
                flame(k, m @ at(0.0, -0.2 + 0.02 * i, 0.04 - 1.0 * s * (0.5 + 0.25 * k.t)) @ up @ at(0, 0, 0, 0.62 - 0.12 * s), (0.74 - 0.2 * s) * (0.72 + 0.12 * k.t), 0.33, -0.16)
        for x, z in ((-0.06, -0.55), (-0.55, -0.06)):
            bolt(x, z, -0.22, 0.05, k.main, m)
    if k.t > 1:
        for m in k.sides():
            for i in range(3 if k.t == 2 else 5):
                s = (i - (1 if k.t == 2 else 2))
                flame(k, m @ at(0.0, -0.16, TYPE - 0.36 + 0.40 * s, 0.55), 0.58 - 0.07 * abs(s), 0.30, -0.12)
            lathe([(0, 0.05), (0.24, 0.05), (0.27, 0.09), (0.33, 0.09), (0.36, 0.03), (0.36, -0.08), (0, -0.08)], k.main, 40, matrix=m @ at(-0.14, -0.2, TYPE) @ FACE_FRONT)
            gem([(x * 0.9, z * 1.0 - 0.2) for x, z in tongue(0.46, 0.26, 0.05)], 0.12, k.glow, (0, 0.0), m @ at(-0.14, -0.28, TYPE))
        for i in range(7 if k.t == 3 else 3):     # (a fire along the top)
            for sx in (1, -1):
                x = 0.85 + 0.44 * i
                if x < 2.7:
                    flame(k, at(sx * x, -0.12, H + 0.0, sx * 0.16), 0.56 - 0.04 * i, 0.34, sx * 0.10)
    if k.t == 2:
        lathe([(0, 0.06), (0.30, 0.06), (0.33, 0.1), (0.40, 0.1), (0.43, 0.03), (0.43, -0.08), (0, -0.08)], k.main, 48, matrix=at(0, -0.24, H + 0.02) @ FACE_FRONT)
        gem([(x, z - 0.26) for x, z in tongue(0.60, 0.36, 0.07)], 0.18, k.glow, (0, -0.06), at(0, -0.35, H + 0.02))
    if k.t == 3:
        emblem(k, mt.arsonists, 0.70, 0.16)
        flame(k, at(0, -0.62, H + 0.42), 0.46, 0.34, 0.05)


@style((0.32, 1.0, 0.03), (0.25, 0.8, 0.03))
def guns(k):
    """Armour plate, bolted down; belts of cartridges; the wings and star."""
    for a, b in k.runs(0.05, 0.75):
        spots, w = along(a, b, 1.05)
        for x, z, turn in spots:
            box((0.20, 0.12, w - 0.07), k.dark, 0.03, at(x, -0.05, z, turn))
            box((0.075, 0.05, w - 0.22), k.main, 0.015, at(x, -0.12, z, turn))
            for s in (-1, 1):
                p = at(x, 0, z, turn) @ Vector((0, 0, s * (w / 2 - 0.12)))
                bolt(p.x, p.z, -0.12, 0.038, k.main)
    for m, top, _ in k.corners():
        ln = 0.95 + 0.25 * k.t
        plate([(0.20, 0.06), (0.06, 0.20), (-ln, 0.20), (-ln - 0.16, 0.02), (-ln + 0.05, -0.17), (-0.24, -0.17), (-0.17, -0.24), (-0.17, -ln + 0.05), (0.02, -ln - 0.16), (0.20, -ln)], 0.17, k.dark, 0.035, m @ at(0, -0.10, 0))
        for j in range(k.t):       # chevrons, one over another
            d = 0.36 * j
            plate([(0.27 - 0.02 * j, 0.09 - d), (0.27 - 0.02 * j, -0.15 - d), (-0.05, -0.05 - d * 0.25), (-0.15 - d, 0.27 - 0.02 * j), (0.09 - d, 0.27 - 0.02 * j), (0.02 - d * 0.3, 0.02 - d * 0.3)], 0.10, k.main, 0.02, m @ at(0, -0.21 - 0.03 * (k.t - j), 0))
        for x, z in ((-ln + 0.1, 0.02), (0.02, -ln + 0.1), (-ln * 0.62, 0.02), (0.02, -ln * 0.62)):
            bolt(x, z, -0.19, 0.055, k.main, m)
        box((0.05, 0.04, 0.24), k.glow, 0.01, m @ at(-0.075, -0.2, -ln * 0.42))
        box((0.24, 0.04, 0.05), k.glow, 0.01, m @ at(-ln * 0.42, -0.2, -0.075))
        if k.t == 3:
            gem([(0, 0.40), (0.12, 0.06), (0.04, 0.0), (0, 0.06), (-0.04, 0.0), (-0.12, 0.06)], 0.16, k.main, (0, 0.2), m @ at(0.08, -0.28, 0.08, math.pi / 4))
    if k.t > 1:   # cartridges in their links, up both sides
        shell = [(0, -0.20), (0.062, -0.20), (0.068, -0.185), (0.068, -0.165), (0.055, -0.155), (0.055, -0.14), (0.066, -0.125), (0.066, 0.06), (0.048, 0.10), (0.046, 0.14), (0.042, 0.19), (0.028, 0.25), (0.0, 0.30)]
        lo, hi = (-3.9, -1.9) if k.t == 2 else (-3.9, 3.9)
        for m in k.sides():
            n = round((hi - lo) / 0.17)
            for i in range(n + 1):
                z = lo + (hi - lo) * i / n
                if abs(z - TYPE) < 0.55:
                    continue
                lathe(shell, k.main if i % 5 else k.dark, 14, matrix=m @ at(0.17, -0.17, z, math.pi / 2))
                box((0.11, 0.05, 0.10), k.dark, 0.01, m @ at(0.10, -0.24, z))
        for m in k.sides():     # a winged tag
            plate([(-0.42, 0.30), (0.16, 0.30), (0.30, 0.0), (0.16, -0.30), (-0.42, -0.30), (-0.62, 0.0)], 0.16, k.dark, 0.03, m @ at(0.04, -0.18, TYPE))
            for j in range(k.t):
                plate([(-0.32, 0.18 - 0.17 * j), (-0.08, 0.05 - 0.17 * j), (0.16, 0.18 - 0.17 * j), (0.16, 0.09 - 0.17 * j), (-0.08, -0.05 - 0.17 * j), (-0.32, 0.09 - 0.17 * j)], 0.08, k.main if j else k.glow, 0.01, m @ at(0.0, -0.28, TYPE))
    if k.t == 2:
        for flip in (False, True):
            for i, (ln, z) in enumerate(((1.05, 0.10), (0.85, -0.02), (0.6, -0.13))):
                plate([(0.0, 0.03), (ln * 0.55, 0.16), (ln, 0.24), (ln * 0.92, 0.13), (0.1, -0.10)], 0.07, k.main, 0.012, at(0.2, -0.14 - 0.03 * (2 - i), H + z, 0, 1, flip))
        gem(star(5, 0.42, 0.18), 0.3, k.main, matrix=at(0, -0.26, H + 0.03))
        ball(0.07, k.glow, at(0, -0.40, H + 0.03))
    if k.t == 3:
        emblem(k, mt.militia, 0.70, 0.10)
        for flip in (False, True):
            for i, (ln, z) in enumerate(((1.45, 0.16), (1.2, 0.04), (0.95, -0.07))):
                plate([(0.0, 0.03), (ln * 0.55, 0.15), (ln, 0.22), (ln * 0.94, 0.11), (0.1, -0.10)], 0.07, k.main, 0.012, at(0.42, -0.12 - 0.03 * (2 - i), H + z, 0, 1, flip))


@style((1.0, 0.03, 0.05), (0.75, 0.01, 0.03))
def cards(k):
    """A casino's gilding: beading, fans, the four suits set in the corners, chips at the sides."""
    rim(k, 0.036, 0.0, k.main, -0.05)
    rim(k, 0.022, 0.19, k.main, -0.03)
    for a, b in k.runs(0.095, 0.5):
        spots, w = along(a, b, 0.155)
        for i, (x, z, _) in enumerate(spots):
            ball(0.052 if i % 5 else 0.07, k.main if i % 5 else (k.glow if k.t > 1 else k.dull), at(x, -0.05, z))
    suits = iter(("spade", "heart", "diamond", "spade"))
    for m, top, _ in k.corners():
        suit = next(suits)
        n = 3 + 2 * k.t
        for i in range(n):      # a fan of blades
            a = math.pi / 4 + (i / (n - 1) - 0.5) * 2.5
            ln = (0.40 + 0.10 * k.t) * (1 - 0.30 * abs(i / (n - 1) - 0.5) * 2)
            gem([(0, ln), (0.085, ln * 0.72), (0.04, 0), (-0.04, 0), (-0.085, ln * 0.72)], 0.13, k.main if i % 2 == 0 else k.dull, (0, ln * 0.6), m @ at(-0.13, -0.10 - 0.015 * (i % 2), -0.13, a))
            if i % 2 == 0 and k.t > 1:
                ball(0.035, k.glow, m @ at(-0.13 + (ln + 0.0) * math.sin(a) * 0.97, -0.13, -0.13 + (ln + 0.0) * math.cos(a) * 0.97))
        lathe([(0, 0.05), (0.16, 0.05), (0.18, 0.09), (0.225, 0.09), (0.245, 0.03), (0.245, -0.10), (0, -0.10)], k.dark, 40, matrix=m @ at(-0.05, -0.18, -0.05) @ FACE_FRONT)
        ring(0.212, 0.026, k.main, m @ at(-0.05, -0.265, -0.05), steps=40, sides=8)
        s = 1 if top else -1
        gem([(x * 0.135, z * 0.145 * s) for x, z in mt.SUITS[suit]], 0.13, k.stone if suit in ("heart", "diamond") else k.main, (0, 0), m @ at(-0.05, -0.25, -0.05))
        for j in range(1, 1 + k.t):     # steps, down each side of the corner
            box((0.10, 0.08, 0.26), k.main, 0.02, m @ at(-0.10, -0.08, -0.40 - 0.32 * j))
            box((0.26, 0.08, 0.10), k.main, 0.02, m @ at(-0.40 - 0.32 * j, -0.08, -0.10))
    if k.t > 1:
        for m in k.sides():     # a chip, edge milled
            p = m @ at(-0.06, -0.14, TYPE)
            lathe([(0, 0.05), (0.27, 0.05), (0.29, 0.08), (0.42, 0.08), (0.45, 0.04), (0.45, -0.08), (0, -0.08)], k.dark, 56, matrix=p @ FACE_FRONT)
            for i in range(8):
                a0 = TAU * i / 8
                arc = [(r * math.cos(a0 + s), r * math.sin(a0 + s)) for r, o in ((0.46, 1), (0.33, -1)) for s in [q * o * 0.05 for q in range(-3, 4)]]
                plate(arc, 0.18, k.main if i % 2 else k.stone, 0.01, p)
            ring(0.29, 0.02, k.main, p @ at(0, -0.09, 0), steps=48, sides=8)
            gem([(x * 0.17, z * 0.19) for x, z in mt.SUITS["spade"]], 0.12, k.main, matrix=p @ at(0, -0.07, 0))
    if k.t == 2:
        for i in range(9):
            a = (i / 8 - 0.5) * 2.7
            ln = 0.62 * (1 - 0.35 * abs(i / 8 - 0.5) * 2)
            gem([(0, ln), (0.10, ln * 0.74), (0.045, 0), (-0.045, 0), (-0.10, ln * 0.74)], 0.13, k.main if i % 2 == 0 else k.dull, (0, ln * 0.6), at(0, -0.12, H - 0.20, a))
        gem([(x * 0.27, z * 0.27) for x, z in mt.SUITS["spade"]], 0.24, k.dark, matrix=at(0, -0.24, H + 0.0))
        outline([(x * 0.29, z * 0.29) for x, z in mt.SUITS["spade"]], 0.02, k.main, at(0, -0.24, H + 0.0))
    if k.t == 3:
        for flip in (False, True):      # laurels either side of it
            for i in range(9):
                x = 0.62 + 0.19 * i
                for s in (1, -1):
                    gem([(0, 0.30), (0.055, 0.18), (0, 0), (-0.055, 0.18)], 0.09, k.main, (0, 0.17), at(x, -0.12 - 0.01 * (s > 0), H + 0.03, 1.25 if s > 0 else 1.9, 1 - 0.05 * i, flip) @ at(0, 0, 0, -0.45 * s))
            tube([(0.5, -0.12, H + 0.02), (2.4, -0.12, H + 0.02)], [0.03, 0.012], k.dull, 8, matrix=at(flip=flip))
        emblem(k, mt.wildcard, 0.72, 0.06, glow=0.9)


@style((0.03, 1.0, 0.68), (0.03, 0.55, 0.42))
def water(k):
    """Ship's rope cast in metal, riveted plates, and what came up with the anchor."""
    for a, b in k.runs(0.055, 0.35):
        n = round(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.05)
        dx, dz = (b[0] - a[0]) / n, (b[1] - a[1]) / n
        ln = math.hypot(dx, dz)
        for s in range(3):
            path = []
            for i in range(n + 1):
                w = i * 0.36 + TAU * s / 3
                path.append((a[0] + dx * i + dz / ln * 0.058 * math.cos(w), -0.08 + 0.05 * math.sin(w), a[1] + dz * i - dx / ln * 0.058 * math.cos(w)))
            tube(path, [0.056] * len(path), k.main if s else k.dull, 7)
    for m, top, right in k.corners():
        ln = 0.75 + 0.18 * k.t
        plate([(0.10, 0.10), (-ln, 0.10), (-ln - 0.12, 0.0), (-ln, -0.18), (-0.26, -0.18), (-0.18, -0.26), (-0.18, -ln), (0.0, -ln - 0.12), (0.10, -ln)], 0.16, k.dark, 0.04, m @ at(0, -0.13, 0))
        for x, z in ((-0.03, -0.03), (-ln * 0.55, -0.03), (-0.03, -ln * 0.55), (-ln + 0.05, -0.03), (-0.03, -ln + 0.05)):
            ball(0.062, k.main, m @ at(x, -0.21, z), scale=(1, 0.7, 1))
        # Arms of the deep: out from behind the plate along an edge, and back in a curl
        for j in range(min(k.t + 1, 3) if k.t > 1 else 1):
            big = (0.30, 0.27, 0.33)[k.t - 1] * (1.0, 1.0, 0.8)[j]
            n = 60
            path = []
            for i in range(n + 1):
                q = i / n
                a = -1.0 + 8.6 * q
                r = big * (1.35 - q) ** 1.15 * 0.95
                path.append((r * math.sin(a) * 1.0, -0.03 - 0.17 * develop.ease(np.float32(q), 0.05, 0.4), r * math.cos(a)))
            path = [(-0.55 * big / 0.3, 0.06, -0.10), (-0.42 * big / 0.3, 0.02, 0.12)] + path
            thick = [0.105 * big / 0.3 * (1.0 - (i / (len(path) + 6)) ** 1.2) + 0.012 for i in range(len(path))]
            mm = m @ ((at(0.10, 0, 0.10), at(-0.62, 0, 0.13) @ Matrix.Diagonal((-0.8, 1, 0.8, 1)), at(0.13, 0, -0.62) @ Matrix.Rotation(math.pi / 2, 4, "Y") @ Matrix.Diagonal((0.8, 1, 0.8, 1)))[j])
            tube(path, thick, k.main, 14, matrix=mm)
            for i in range(8, len(path) - 6, 3):
                p, q = Vector(path[i]), Vector(path[i + 1])
                side = (q - p).normalized().cross(Vector((0, 1, 0)))
                ball(thick[i] * 0.40, k.glow if k.t > 1 else k.dark, mm @ Matrix.Translation(p + side * thick[i] * 0.55 + Vector((0, -thick[i] * 0.70, 0))), scale=(1, 0.7, 1))
    if k.t > 1:
        for m in k.sides():     # a porthole, the lamp still lit
            p = m @ at(-0.08, -0.12, TYPE)
            lathe([(0.22, 0.05), (0.25, 0.10), (0.36, 0.10), (0.41, 0.05), (0.41, -0.06), (0, -0.06), (0, 0.0), (0.22, 0.0)], k.main, 48, matrix=p @ FACE_FRONT)
            ball(0.23, k.glow, p @ at(0, 0.02, 0), scale=(1, 0.45, 1))
            for i in range(8):
                a = TAU * (i + 0.5) / 8
                bolt(0.305 * math.cos(a), 0.305 * math.sin(a), -0.10, 0.03, k.dark, p)
            box((0.03, 0.05, 0.46), k.dark, 0.01, p @ at(0, -0.13, 0))
            box((0.46, 0.05, 0.03), k.dark, 0.01, p @ at(0, -0.13, 0))
    if k.t == 2:
        m = at(0, -0.22, H - 0.02, 0, 0.62)       # an anchor
        tube([(0, 0, 0.42), (0, 0, -0.40)], [0.07, 0.085], k.main, 12, matrix=m)
        tube(curve([(-0.62, 0, 0.02), (-0.52, 0, -0.26), (-0.22, 0, -0.44), (0, 0, -0.48), (0.22, 0, -0.44), (0.52, 0, -0.26), (0.62, 0, 0.02)], 24), [0.05 + 0.045 * math.sin(math.pi * i / 24) for i in range(25)], k.main, 12, matrix=m)
        for s in (-1, 1):
            gem([(0, 0.22), (0.15, -0.06), (0, 0.0), (-0.15, -0.06)], 0.12, k.main, matrix=m @ at(0.62 * s, 0, 0.02, -0.15 * s))
        tube([(-0.34, 0, 0.30), (0.34, 0, 0.30)], [0.055, 0.055], k.dull, 10, matrix=m)
        ring(0.13, 0.035, k.main, m @ at(0, 0, 0.56), steps=32)
        for s in (-1, 1):
            for i in range(6):
                ring(0.10, 0.032, k.main if i % 2 else k.dull, at(s * (0.55 + 0.17 * i), -0.14, H + 0.03) @ Matrix.Rotation(1.3 * (i % 2), 4, "X"), steps=24, sides=8)
    if k.t == 3:
        emblem(k, mt.pirates, 0.56, 0.17)
        for s in (-1, 1):
            for i in range(11):
                ring(0.105, 0.034, k.main if i % 2 else k.dull, at(s * (0.72 + 0.172 * i), -0.14, H + 0.03) @ Matrix.Rotation(1.3 * (i % 2), 4, "X"), steps=24, sides=8)


def horn(k, m, length, r, bend, material=None, rings=True):
    """A ridged horn from its root, curving over to `bend`."""
    n = 44
    path = curve([(0, 0, -0.1 * length), (0.10 * bend, -0.02, 0.28 * length), (0.42 * bend, -0.06, 0.64 * length), (bend, -0.12, length)], n)
    tube(path, [max(0.004, r * (1 - (i / n) ** 1.4)) * (1 + (0.10 * math.sin(i * 1.15) if rings else 0) * (1 - i / n)) for i in range(n + 1)], material or k.main, 14, matrix=m)


@style((0.45, 0.04, 1.0), (0.26, 0.03, 0.62))
def grave(k):
    """A backbone for a rail, horns at the corners, stones that never saw the sun."""
    for a, b in k.runs(0.05, 0.62):
        spots, w = along(a, b, 0.30)
        tube([(a[0], -0.03, a[1]), (b[0], -0.03, b[1])], [0.05, 0.05], k.glow if k.t > 1 else k.dark, 8)
        for i, (x, z, turn) in enumerate(spots):
            p = at(x, -0.07, z, turn)
            lathe([(0, -0.12), (0.075, -0.115), (0.09, -0.08), (0.058, -0.03), (0.058, 0.03), (0.09, 0.08), (0.075, 0.115), (0, 0.12)], k.main, 14, matrix=p)
            for s in (-1, 1):
                gem([(0, 0.17), (0.035, 0.02), (0, -0.04), (-0.035, 0.02)], 0.07, k.main, matrix=p @ at(0.075 * s, -0.01, 0, 1.45 * s))
            gem([(0, 0.07), (0.03, 0), (0, -0.07), (-0.03, 0)], 0.09, k.dull, matrix=p @ at(0, -0.09, 0))
    for m, top, _ in k.corners():
        # A claw's knuckle over the corner, talons down both edges, horns outward
        ball(0.24, k.dark, m @ at(-0.02, -0.12, -0.02), scale=(1, 0.7, 1))
        for j in range(3):
            o = 0.13 * (j - 1)
            for way in (0, 1):
                q = m @ (Matrix.Identity(4) if way == 0 else Matrix(((0, 0, 1, 0), (0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 0, 1))))
                ln = (0.85 + 0.22 * k.t - 0.2 * abs(j - 1)) * (1.0 if top or way == 0 else 0.62)
                path = curve([(o * 0.5, -0.10, 0.02), (o * 0.95 - 0.02, -0.24, -0.25), (o * 0.9 - 0.02, -0.22, -0.55 * ln), (o * 0.5 - 0.03, -0.09, -ln)], 18)
                tube(path, [0.085 * (1 - (i / 18) ** 2.2) + 0.004 for i in range(19)], k.main, 10, matrix=q)
        if top:
            for j in range(k.t):
                horn(k, m @ at(-0.05 - 0.30 * j, -0.10, 0.05, 0.75 - 0.35 * j), 0.62 + 0.10 * k.t - 0.16 * j, 0.115, -0.24, k.main)
        else:
            for j in range(k.t):
                horn(k, m @ at(0.0, -0.10, -0.02 - 0.34 * j, 1.05 + 0.16 * j), 0.40 + 0.05 * k.t - 0.05 * j, 0.10, 0.12, k.main)
        gem([(0.11 * math.cos(TAU * i / 8), 0.11 * math.sin(TAU * i / 8)) for i in range(8)], 0.16, k.stone if k.t == 1 else k.glow, matrix=m @ at(-0.02, -0.29, -0.02))
        ring(0.125, 0.024, k.main, m @ at(-0.02, -0.28, -0.02), steps=30, sides=8)
    if k.t > 1:
        for m in k.sides():
            for i, (tilt, ln) in enumerate(((1.57, 0.50), (0.95, 0.42), (2.19, 0.42), (0.5, 0.30), (2.64, 0.30))):
                if i < 3 or k.t == 3:
                    shard(ln, 0.17, k.stone, m @ at(-0.10, -0.12, TYPE, tilt))
            for z in (-0.30, 0.30):
                horn(k, m @ at(-0.30, -0.12, TYPE + z, 1.57), 0.62, 0.075, 0.24 if z < 0 else -0.24, k.main)
            gem([(0.17 * math.cos(TAU * i / 6), 0.20 * math.sin(TAU * i / 6)) for i in range(6)], 0.2, k.glow, matrix=m @ at(-0.16, -0.22, TYPE))
            ring(0.21, 0.035, k.main, m @ at(-0.16, -0.2, TYPE), steps=6, sides=8)
    if k.t == 2:
        for s in (False, True):
            horn(k, at(0.18, -0.16, H - 0.02, 0.95, 1, s), 0.85, 0.13, -0.42, k.main)
            horn(k, at(0.42, -0.14, H - 0.02, 1.15, 1, s), 0.62, 0.09, -0.26, k.dull)
        gem([(0, 0.36), (0.20, 0.10), (0.15, -0.18), (0, -0.30), (-0.15, -0.18), (-0.20, 0.10)], 0.26, k.glow, matrix=at(0, -0.24, H + 0.02))
        outline([(0, 0.40), (0.23, 0.11), (0.175, -0.20), (0, -0.34), (-0.175, -0.20), (-0.23, 0.11)], 0.034, k.main, at(0, -0.24, H + 0.02))
    if k.t == 3:
        emblem(k, mt.underworld, 0.62, 0.17)
        for s in (False, True):
            for i in range(4):
                horn(k, at(0.75 + 0.36 * i, -0.12, H - 0.02, 0.75, 1, s), 0.50 - 0.06 * i, 0.085, -0.20, k.main)


@style((0.24, 0.16, 1.0), (0.16, 0.10, 0.85))
def void(k):
    """Star steel: two fine rails with light running between them, crystals, orbits."""
    rim(k, 0.030, 0.0, k.main, -0.05)
    rim(k, 0.030, 0.155, k.main, -0.05)
    rim(k, 0.026, 0.078, k.glow, -0.02)
    for a, b in k.runs(0.078, 0.7):
        spots, w = along(a, b, 0.62)
        for i, (x, z, turn) in enumerate(spots):
            gem([(0, 0.15), (0.085, 0), (0, -0.15), (-0.085, 0)], 0.13, k.main, matrix=at(x, -0.08, z, turn))
            if k.t > 1 and i % 2:
                gem(star(4, 0.20, 0.045), 0.10, k.main, matrix=at(x, -0.09, z, turn))
    for m, top, _ in k.corners():
        n = (3, 5, 7)[k.t - 1]
        for i in range(n):      # crystals out of the corner
            q = (i / (n - 1) - 0.5) * 2
            ln = (0.62 + 0.10 * k.t) * (1 - 0.42 * abs(q))
            shard(ln, 0.19 - 0.05 * abs(q), k.stone if i % 2 == 0 else k.glow, m @ at(-0.07 if top else 0.02, -0.13 - 0.02 * (i % 2), -0.07 if top else 0.02, math.pi / 4 + q * (1.1 if top else 0.85)))
        plate([(0.02, 0.02), (-0.95 - 0.15 * k.t, 0.02), (-0.62 - 0.15 * k.t, -0.15), (-0.27, -0.17), (-0.17, -0.27), (-0.15, -0.62 - 0.15 * k.t), (0.02, -0.95 - 0.15 * k.t)], 0.12, k.main, 0.025, m @ at(0, -0.13, 0))
        gem(star(4, (0.27 + 0.03 * k.t) * (1.0 if top else 0.7), 0.075), 0.17, k.main, matrix=m @ at(-0.07 if top else 0.0, -0.24, -0.07 if top else 0.0, math.pi / 4))
        ball(0.062, k.glow, m @ at(-0.07 if top else 0.0, -0.31, -0.07 if top else 0.0))
        if k.t > 1:
            ring(0.40, 0.020, k.main, m @ at(-0.07, -0.16, -0.07), steps=60, sides=8)
            ball(0.062, k.glow, m @ at(-0.07 + 0.40 * math.cos(1.9), -0.17, -0.07 + 0.40 * math.sin(1.9)))
        if k.t == 3:
            ring(0.50, 0.013, k.glow, m @ at(-0.07, -0.14, -0.07), steps=60, sides=6)
            ball(0.05, k.main, m @ at(-0.07 + 0.50 * math.cos(-0.35), -0.15, -0.07 + 0.50 * math.sin(-0.35)))
    if k.t > 1:
        for m in k.sides():
            p = m @ at(-0.10, -0.16, TYPE)
            ring(0.33, 0.034, k.main, p, steps=60)
            ring(0.25, 0.014, k.glow, p, steps=48, sides=6)
            gem(star(4, 0.52, 0.10), 0.18, k.main, matrix=p @ at(0, -0.03, 0))
            gem(star(4, 0.26, 0.07), 0.14, k.glow, matrix=p @ at(0, -0.09, 0, math.pi / 4))
    if k.t == 2:
        p = at(0, -0.2, H - 0.02)
        for i, (tilt, ln) in enumerate(((0, 0.60), (0.55, 0.52), (-0.55, 0.52), (1.1, 0.5), (-1.1, 0.5))):
            shard(ln, 0.17, k.stone if i % 2 == 0 else k.glow, p @ at(0, 0.05, 0, tilt))
        gem(star(4, 0.42, 0.09), 0.2, k.main, matrix=p @ at(0, -0.06, 0.02))
        ring(0.30, 0.028, k.main, p @ at(0, -0.02, 0.02), steps=60)
        ball(0.07, k.glow, p @ at(0, -0.17, 0.02))
    if k.t == 3:
        emblem(k, mt.nebula, 0.60, 0.17)
        for s in (False, True):
            for i in range(5):
                shard(0.46 - 0.05 * i, 0.13, k.stone if i % 2 else k.glow, at(0.62 + 0.30 * i, -0.10, H - 0.05, 0.30, 1, s))


def link(m, long, wide, r, material):
    """A chain's link, long along z."""
    pts = [(wide * math.sin(a) , 0, (long - wide) * (1 if math.cos(a) > 0 else -1) + wide * math.cos(a)) for a in (TAU * i / 24 for i in range(25))]
    tube(pts, [r] * 25, material, 8, matrix=m, smooth=False)


@style((1.0, 0.04, 0.36), (0.03, 0.55, 0.85))
def brawl(k):
    """The street's own: chain, flight-case corners, nails, wire."""
    for a, b in k.runs(0.045, 0.45):
        spots, w = along(a, b, 0.235)
        for i, (x, z, turn) in enumerate(spots):
            p = at(x, -0.09, z, turn)
            if i % 2:
                link(p @ Matrix.Rotation(1.25, 4, "Z"), 0.19, 0.095, 0.036, k.dull)
            else:
                link(p, 0.19, 0.095, 0.036, k.main)
    for m, top, _ in k.corners():
        ln = 0.72 + 0.17 * k.t
        c = [(0.17 - 0.22 + 0.22 * math.sin(a), 0.17 - 0.22 + 0.22 * math.cos(a)) for a in (math.pi / 2 * i / 8 for i in range(9))]
        case = [(-ln, 0.17)] + c + [(0.17, -ln), (0.02, -ln - 0.13), (-0.15, -ln + 0.05), (-0.19, -0.36), (-0.36, -0.19), (-ln + 0.05, -0.15), (-ln - 0.13, 0.02)]
        plate(case, 0.20, k.main, 0.05, m @ at(0, -0.13, 0))
        plate([(x * 0.82 - 0.02, z * 0.82 - 0.02) for x, z in case], 0.21, k.dark, 0.02, m @ at(0, -0.145, 0))
        for x, z in ((-ln * 0.8, 0.01), (0.01, -ln * 0.8), (-0.02, -0.02)):
            ball(0.066, k.main, m @ at(x, -0.24, z), scale=(1, 0.6, 1))
        # Studs, one more on each side with each tier
        for j in range(k.t):
            for x, z, tilt in ((-0.36 - 0.27 * j, 0.15, 0.0), (0.15, -0.36 - 0.27 * j, math.pi / 2)):
                lathe([(0.0, -0.05), (0.085, -0.05), (0.085, 0.0), (0.06, 0.03), (0.0, 0.17 + 0.03 * k.t)], k.main, 12, matrix=m @ at(x, -0.14, z, tilt))
        if k.t > 1:
            lathe([(0.0, -0.05), (0.10, -0.05), (0.10, 0.0), (0.07, 0.03), (0.0, 0.26)], k.main, 12, matrix=m @ at(0.09, -0.14, 0.09, math.pi / 4))
    if k.t > 1:
        # Barbed wire, wound along the sides
        for sx in (-1, 1):
            lo, hi = -4.3, 4.3
            n = 120
            path = [(sx * (W + 0.04 + 0.10 * math.sin(i * 0.33)), -0.20 - 0.05 * math.cos(i * 0.33), lo + (hi - lo) * i / n) for i in range(n + 1)]
            tube(path, [0.021] * (n + 1), k.main, 6)
            for i in range(6, n, 9):
                x, y, z = path[i]
                for a in (0.7, 2.4):
                    tube([(x - 0.12 * math.cos(a), y - 0.03, z - 0.12 * math.sin(a)), (x, y, z), (x + 0.12 * math.cos(a), y - 0.03, z + 0.12 * math.sin(a))], [0.004, 0.022, 0.004], k.main, 6)
        for m in k.sides():     # a padlock
            p = m @ at(-0.10, -0.20, TYPE - 0.05)
            tube(curve([(-0.16, 0, 0.10), (-0.17, 0, 0.32), (0.0, 0, 0.48), (0.17, 0, 0.32), (0.16, 0, 0.10)], 20), [0.05] * 21, k.dull, 12, matrix=p)
            plate([(-0.29, 0.14), (0.29, 0.14), (0.31, 0.10), (0.31, -0.22), (0.25, -0.32), (-0.25, -0.32), (-0.31, -0.22), (-0.31, 0.10)], 0.20, k.main, 0.04, p @ at(0, -0.02, 0))
            ring(0.14, 0.020, k.glow, p @ at(0, -0.125, -0.08), steps=36, sides=6)
            lathe([(0, 0.02), (0.055, 0.02), (0.055, -0.02), (0, -0.02)], k.dark, 20, matrix=p @ at(0, -0.125, -0.05) @ FACE_FRONT)
            box((0.05, 0.04, 0.13), k.dark, 0.005, p @ at(0, -0.125, -0.13))
    if k.t == 2:
        # Knuckledusters
        m = at(0, -0.20, H + 0.02, 0, 1.0)
        for i in range(4):
            x = -0.48 + 0.32 * i
            ring(0.15, 0.062, k.main, m @ at(x, 0, 0.06 + 0.05 * (i in (1, 2))), steps=36, sides=12, flat=1.1)
            lathe([(0.0, -0.05), (0.07, -0.05), (0.07, 0.0), (0.05, 0.03), (0.0, 0.13)], k.main, 10, matrix=m @ at(x, 0, 0.24 + 0.05 * (i in (1, 2))))
        tube(curve([(-0.56, 0, -0.06), (-0.3, 0, -0.20), (0, 0, -0.22), (0.3, 0, -0.20), (0.56, 0, -0.06)], 20), [0.075] * 21, k.main, 12, matrix=m)
    if k.t == 3:
        emblem(k, mt.neutral, 0.80, 0.34, -0.4)
        for s in (False, True):     # two bats, crossed behind the crown
            q = at(0, -0.10, H + 0.02, flip=s) @ Matrix.Rotation(1.36, 4, "Y")
            lathe([(0, -0.30), (0.06, -0.29), (0.07, -0.25), (0.045, -0.21), (0.045, 0.35), (0.075, 0.9), (0.125, 1.45), (0.14, 1.75), (0.12, 1.9), (0.0, 1.95)], k.main, 20, matrix=q @ at(0, 0, 0.35))
            for i in range(7):
                a = i * 2.4
                tube([(0.09 * math.cos(a), 0.09 * math.sin(a) - 0.03, 1.55 + 0.09 * i), (0.27 * math.cos(a), 0.16 * math.sin(a) - 0.08, 1.60 + 0.09 * i)], [0.020, 0.003], k.dull, 6, matrix=q)


# ── The picture ──────────────────────────────────────────────────────────────

def forged(s, c, m, r, **kw):
    """Metal somebody looks after: polished, darker only down in its corners, bright where it's been handled, a few scratches."""
    marks = s.scratches(0.45)
    col = s.mix(s.mul(s.step(s.lumps(3.0, 3.0), 0.35, 0.7), 0.5), c, detail.tone(c, 0.74))
    col = s.mix(s.mul(s.hollow, 0.88), col, detail.tone(c, 0.10))
    col = s.mix(s.mul(marks, 0.35), col, detail.pale(c, 0.35))
    col = s.mix(s.mul(s.edge, 0.75), col, detail.pale(c, 0.45))
    rough = s.add(s.add(r, s.mul(s.sub(s.lumps(7.0, 3.0), 0.5), 0.16)), s.mul(s.hollow, 0.3))
    return {"color": col, "rough": s.step(rough, 0.0, 1.0, 0.06, 0.95), "metal": 1.0, "normal": s.bump(s.mul(marks, -0.5), 0.002)}


detail.KINDS["forged"] = forged


def dressed(m):
    """detail.py's worn, dirty metal, set up to be photographed instead of baked."""
    if m["spec"]["kind"] not in detail.KINDS:      # (glass and flames: as they are)
        return
    detail.dress(m, 0.45)
    s = detail.Nodes(m.node_tree)
    nodes = m.node_tree.nodes
    b = nodes["Skin"]
    spec = m["spec"].to_dict()
    if spec["alpha"] < 1.0:
        s.put(b.inputs["Alpha"], spec["alpha"])
    if spec.get("glow"):
        s.put(b.inputs["Emission Color"], tuple(spec["glow"]))
        s.put(b.inputs["Emission Strength"], spec["power"] * 1.15)
    m.node_tree.links.new(b.outputs[0], nodes["Out"].inputs[0])


def studio(glow):
    """What the metal reflects: a dark room, a window over it, a strip of light either side, and a little of the clan's own colour from below."""
    sc = bpy.context.scene
    w = sc.world = bpy.data.worlds.new("w")
    w.use_nodes = True
    n = film.Nodes(w.node_tree)
    n.n.clear()
    d = n.split(n.new("TexCoord").outputs["Generated"])
    # (it faces us, -Y: what a flat piece shows is what's behind the camera)
    sky = n.step(d[2], -0.15, 0.85, 0.05, 0.75)
    window = n.mul(n.step(d[2], 0.30, 0.42), n.step(d[2], 0.72, 0.60))
    stripe = n.mul(n.step(n.math("ABSOLUTE", n.add(d[0], n.mul(d[2], 0.35))), 0.22, 0.10), n.step(d[1], 0.0, -0.5))
    lit = n.add(n.add(sky, n.mul(window, 1.5)), n.mul(stripe, 0.55))
    b = n.new("Background")
    n.put(b.inputs[0], n.mix(n.step(d[2], -0.6, 0.2), film.lin(glow), film.lin("eef2ff")))
    n.put(b.inputs[1], n.mul(lit, 0.62))
    n.t.links.new(b.outputs[0], n.new("OutputWorld").inputs[0])

    def lamp(where, colour, power, w_, h_):
        l = bpy.data.lights.new("lamp", "AREA")
        l.shape, l.size, l.size_y, l.color, l.energy = "RECTANGLE", w_, h_, film.lin(colour), power
        o = ra.put("lamp", l)
        p = Vector(where)
        o.matrix_world = Matrix.Translation(p) @ (-p).to_track_quat("-Z", "Y").to_matrix().to_4x4()
        o.visible_camera = False
    lamp((-9, -9, 13), "fff1dc", 2300, 5, 5)
    lamp((12, -6, 2), "9cc0ff", 700, 2, 12)
    lamp((-12, -5, -4), glow, 500, 2, 10)


def shoot(name, t, out, quick):
    """A style's metalwork in a tier; name "tag": that tier's row of tag.webp, given back."""
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tagged = name == "tag"
    fn, glow, stone = (tag, (1.0, 0.09, 0.03), (0.4, 0.02, 0.02)) if tagged else STYLES[name]
    wide, high = TAG if tagged else (SPAN[0] * U, SPAN[1] * U)
    random.seed(7)
    mt.own_place.count = 0
    k = Kit(t, glow, stone)
    fn(k)
    if not tagged:
        stars(k)
    for m in bpy.data.materials:
        if "spec" in m:
            dressed(m)
    # The card: only there to catch the shadow
    import bmesh
    bm = bmesh.new()
    bm.faces.new([bm.verts.new((x * W, 0.0, z * H)) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    me = bpy.data.meshes.new("card")
    bm.to_mesh(me)
    ra.put("card", me).is_shadow_catcher = True
    hexed = "%02x%02x%02x" % tuple(int(255 * min(1, c) ** (1 / 2.2)) for c in glow)
    studio(hexed)
    ra.cycles(48 if quick else 160)
    sc = bpy.context.scene
    v = bpy.context.view_layer
    v.use_pass_z = v.use_pass_normal = v.use_pass_emit = v.use_pass_ambient_occlusion = True
    sc.render.film_transparent = True
    px = 832 if quick and not tagged else 1000 if tagged else 1664      # (twice its size: brought down, its lines come out clean)
    cam = bpy.data.cameras.new("cam")
    cam.type, cam.sensor_fit, cam.ortho_scale = "ORTHO", "HORIZONTAL", wide
    c = ra.put("cam", cam)
    c.matrix_world = Matrix.Translation((0, -20, 0)) @ Vector((0, -1, 0)).to_track_quat("Z", "Y").to_matrix().to_4x4()
    sc.camera = c
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = px, round(px * high / wide), 100
    f = os.path.join(out, "%s_%d.exr" % (name, t))
    sc.render.filepath = f
    bpy.ops.render.render(write_still=True)
    a = develop.read(f)
    os.remove(f)
    got, face = finish(a, px / 1664 * SPAN[0] * U / wide * (1.5 if tagged else 1.0))     # (the tag's seen small: heavier lines)
    print("%s %d: done in %.1f s" % (name, t, time.time() - t0), flush=True)
    if tagged:
        return half(got)
    if px > 900:
        got, face = half(got), half(half(face))
    # One sheet (card_core.gdshaderinc, `vet_sheet`): the metal, and right of it how each part of it faces and glows, half as big
    h, w = got.shape[:2]
    sheet = np.zeros((h, w + w // 2, 4), np.float32)
    sheet[:, w:] = (0.5, 0.5, 0.0, 1.0)
    sheet[:, :w] = got
    sheet[:h // 2, w:, :3] = face[:h // 2, :w // 2]
    sheet[..., :3] = plain(sheet)
    develop.write(os.path.join(out, "%s_%d.webp" % (name, t)), sheet, 90)


def half(a):
    h, w = a.shape[0] // 2 * 2, a.shape[1] // 2 * 2
    a = a[:h, :w]
    return (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4


def finish(a, k):
    """The metal developed like the arenas (k: how big a line is), and how each part of it faces. Colour times cover, so it can be brought down."""
    al = np.clip(a["alpha"], 0, 1)
    solid = np.clip(develop.ease(np.linalg.norm(a["Normal"], axis=-1), 0.3, 0.9) * (a["Depth"] < 19.995), 0, 1)     # (the metal; the rest of the alpha is shadow)
    a["Combined"] = a["Combined"][..., :3] / np.maximum(al, 0.05)[..., None]
    z = np.where(solid > 0.5, a["Depth"], 20.0)
    a["Depth"] = z * 0.45                        # (its ink is drawn as if it were on an arena's table)
    p = develop.develop(a, {"exposure": 1.0, "thick": 0.0, "edge": 0.0, "rich": 1.15, "ink": 0.85, "fold": 0.55}, k * 1.05)
    p = ra.fill(p, np.where(solid > 0.9, 1.0, 0.0), 10)
    # A dark line round it all, then the shadow it throws
    ink = develop.ease(develop.blur(solid, 2.6 * k), 0.06, 0.45)
    shade = np.clip(al * (1 - solid), 0, 1) * 0.9
    cover = np.maximum(solid, np.maximum(ink * 0.92, shade))
    rgb = p * solid[..., None] + np.array((0.02, 0.014, 0.03), np.float32) * (1 - solid[..., None])
    got = np.concatenate([rgb * cover[..., None], cover[..., None]], -1)
    n = a["Normal"] / np.maximum(np.linalg.norm(a["Normal"], axis=-1, keepdims=True), 1e-4)
    glow = np.clip(develop.lum(np.clip(a["Emission"], 0, 1.5)) * 1.6, 0, 1) if "Emission" in a else np.zeros_like(solid)
    return got, np.stack([n[..., 0] * 0.5 * solid + 0.5, n[..., 2] * 0.5 * solid + 0.5, glow * solid], -1)


def plain(a):
    """Its colour without its cover."""
    return np.where(a[..., 3:] > 0.004, a[..., :3] / np.maximum(a[..., 3:], 0.004), 0)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    os.makedirs(args[0], exist_ok=True)
    want = args[2:] or list(STYLES) + ["tag"]
    if "tag" in want:
        want.remove("tag")
        rows = np.concatenate([shoot("tag", tier, os.path.abspath(args[0]), args[1] == "look") for tier in (1, 2, 3)])
        rows[..., :3] = plain(rows)
        develop.write(os.path.join(os.path.abspath(args[0]), "tag.webp"), rows, 92)
    for w in want:
        s, _, only = w.partition(":")
        for tier in ((int(only),) if only else (1, 2, 3)):
            shoot(s, tier, os.path.abspath(args[0]), args[1] == "look")
