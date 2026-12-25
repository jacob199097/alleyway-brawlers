# What goes about on the turf map's river and over its roofs (godot/scripts/ui/turf_life.gd): boats, and a police helicopter. One file,
# assets/models/prop_turf.glb, a piece for each, at the map's size (a metre is 0.2), its front to -Z in the game and the waterline at 0.
#   blender --background --factory-startup --python tools/blender/make_turf_life.py -- [--preview <file.png>]
# They sail on the filmed city, so their light is the game's (turf_boat.gdshader), but what's worked out here comes along in each corner:
# COLOR: its paint, the shade in its nooks in it; UV: x what it is (0 painted, 1 its ink outline, 2 and 3 lamps that flash in turn), y how it
# glows by itself; UV2: x how much of its own lamps' light falls there.
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy                                  # noqa: E402
from mathutils import Matrix                # noqa: E402

from inked import model, save               # noqa: E402
from make_sets import RX, RY, RZ, T, TAU    # noqa: E402
import set_life as sl                       # noqa: E402
from set_life import Bag, DARK, GLASS, HALF, STEEL, Glow, S     # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "assets", "models", "prop_turf.glb")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


# ── The boats, life size, their front to -Y ──────────────────────────────────

def hull(b, m, l, w, deck, bow=0.9, stern=0.75, rail=None, floor="b88c60", n=14):
    """A hull this long and wide, its deck this high amidships."""
    rows = []
    for i in range(n):
        t = i / (n - 1)
        k = min(1.0, (t / 0.42 + 0.0001) ** 0.55) if t < 0.42 else 1 - (1 - stern) * ((t - 0.42) / 0.58) ** 2
        h = deck + bow * max(0.0, 1 - t / 0.5) ** 2 + 0.12 * max(0.0, t - 0.7)
        y = -l / 2 + l * t
        rows.append([(x * w / 2 * (k if i else 0.03), y + (0.0 if z > 0 else 0.10 * l * (1 - t) ** 3), z if z <= 0 else z * h) for x, z in ((-1, 1.0), (-0.96, 0.62), (-0.80, -0.25), (0, -0.45), (0.80, -0.25), (0.96, 0.62), (1, 1.0))])
    b.sheet(m, rows[::-1])
    b.add(m, rows[-1], (tuple(range(7))[::-1],))
    b.sheet(S("planks", floor), [[(r[0][0] * 0.94, r[0][1], r[0][2] - 0.22), (r[6][0] * 0.94, r[6][1], r[6][2] - 0.22)] for r in rows])
    for e in (0, 6):                                                            # the rubbing strake, and a rail where there is one
        b.line(S("planks", "c8b8a0"), [(r[e][0], r[e][1], r[e][2]) for r in rows], 0.07, 4)
        if rail:
            top = [(r[e][0] * 0.96, r[e][1], r[e][2] + rail) for r in rows[1:]]
            b.line(STEEL, top, 0.035, 3)
            for r, p in list(zip(rows[1:], top))[::2]:
                b.rod(STEEL, (r[e][0] * 0.96, r[e][1], r[e][2]), p, 0.03, 3)
    return rows


def lamps(b, w, y, z):
    b.ball(Glow("ff4030", 3), -w, y, z, 0.15, 1, 6)
    b.ball(Glow("40ff70", 3), w, y, z, 0.15, 1, 6)


def barge(b, r, load="crates"):
    m = "Paint|0.45|" + ("5c3c3c" if load == "crates" else "34485c")
    hull(b, m, 19.0, 4.4, 1.15, 0.7, 0.92, floor="6c6058")
    b.box(DARK, 0, -1.6, 0.95, 3.3, 11.0, 0.32)
    b.box(S("plates", "a09888"), 0, 6.7, 0.9, 3.0, 2.9, 1.9)
    for x, y, w, d in ((0, 5.22, 2.5, 0.04), (-1.52, 6.7, 0.04, 2.0), (1.52, 6.7, 0.04, 2.0)):
        b.box(Glow("ffd090", 1.5), x, y, 1.75, w, d, 0.7)
    b.box(S("plates", "d0c8b8"), 0, 6.7, 2.8, 3.5, 3.4, 0.14)
    b.rod(S("plates", "a83828"), (0.9, 7.5, 2.9), (0.9, 7.5, 4.5), 0.20, 8)
    b.rod(DARK, (0.9, 7.5, 4.3), (0.9, 7.5, 4.7), 0.23, 8)
    if load == "crates":
        for i in range(4):
            o = Bag()
            [sl.crates, sl.barrels][i % 3 == 1](o, r)
            b.stamp(o, T(r.uniform(-0.3, 0.3), -5.9 + 2.7 * i, 1.27) @ Matrix.Scale(1.3, 4))
    elif load == "boxes":                                                       # containers
        for i, c in enumerate(["a84030", "38708c", "c09030"]):
            b.box("Paint|0.4|" + c, 0, -5.2 + 3.55 * i, 1.27, 2.5, 3.2, 1.7)
            for j in range(7):
                for e in (-1, 1):
                    b.box("Paint|0.4|" + c, e * 1.27, -6.5 + 3.55 * i + 0.42 * j, 1.35, 0.06, 0.16, 1.5)
        b.box("Paint|0.4|4c7c50", 0, -3.4, 2.98, 2.5, 3.2, 1.6)
    else:                                                                       # sand, heaped
        for i in range(4):
            b.ball(S("sand", "c09c60"), 0, -5.8 + 2.75 * i + r.uniform(-0.3, 0.3), 1.05, 1.0, 1.0, 14, T(0, 0, 1.05) @ Matrix.Diagonal((1.62, 1.0, r.uniform(0.75, 1.15), 1)) @ T(0, 0, -1.05), 0.16, r)
    lamps(b, 2.0, -7.4, 1.75)
    b.ball(Glow("fff0d0", 3), 0, 6.0, 3.2, 0.17, 1, 6)
    for y in (-6, -2, 2, 5.5):
        for e in (-1, 1):
            b.spun(DARK, [(0.2, -0.14), (0.42, -0.14), (0.42, 0.14), (0.2, 0.14)], 10, T(e * 2.22, y, 0.45) @ RY(HALF))


def party(b, r):
    """A river boat with a band on it, lit from end to end."""
    hull(b, "Paint|0.05|b03040", 15.0, 4.4, 1.0, 0.5, 0.9, floor="b88c60")
    white = S("plaster", "f0e8d8")
    for z, l in ((0.95, 10.4), (3.1, 8.0)):
        b.box(S("planks", "b88c60"), 0, 0.8, z, 4.1, l + 0.8, 0.14)
        b.box(Glow("ffc060", 1.5), 0, 1.4, z + 0.14, 2.7, l - 2.8, 1.75)
        for i in range(int(l - 2.8)):                                           # (its windows' frames)
            b.box(white, 0, 1.4 - (l - 2.8) / 2 + 0.5 + i, z + 0.14, 2.78, 0.14, 1.8)
        b.box(white, 0, 1.4, z + 1.70, 2.9, l - 2.6, 0.16)
        for e in (-1, 1):
            for i in range(int(l)):
                b.box(white, e * 1.95, -l / 2 + 1.0 + i, z + 0.1, 0.12, 0.12, 2.1 if z < 2 else 1.0)
            b.rod(white, (e * 1.95, -l / 2 + 0.6, z + 1.05), (e * 1.95, l / 2 + 0.8, z + 1.05), 0.07, 4)
    b.box(S("canvas", "c83850"), 0, 1.4, 4.95, 3.9, 6.4, 0.10, (0.7, 0.96))
    for i in range(3):
        b.box(S("canvas", "f0e8d8"), 0, -0.8 + 2.2 * i, 4.98, 3.95, 0.8, 0.10, (0.7, 0.9))
    for e in (-1, 1):                                                           # bulbs strung to its masts
        for a, c, tint in (((e * 1.9, -6.6, 2.2), (0, -3.0, 6.0), "ffd070"), ((0, -3.0, 6.0), (0, 5.4, 6.0), "ff70b0"), ((0, 5.4, 6.0), (e * 1.9, 7.2, 2.2), "70d0ff")):
            sl.bulbs(b, a, c, 9, tint, 0.45)
    for y in (-3.0, 5.4):
        b.rod(white, (0, y, 3.0), (0, y, 6.1), 0.07, 5)
    for i in range(12):
        o = Bag()
        sl.person(o, r, "smart")
        b.stamp(o, T(r.uniform(-1.5, 1.5), r.uniform(-6.2, -4.4), 1.0) @ RZ(r.uniform(0, TAU)) @ Matrix.Scale(1.1, 4))
    lamps(b, 1.9, -5.4, 1.75)


def cruiser(b, r, tint="e8e4dc", police=False):
    """A motor yacht; or the river police's launch."""
    hull(b, "Paint|0.05|" + tint, 10.0, 3.2, 1.05, 0.55, 0.85, rail=0.7, floor="b88c60")
    w = S("plates", "f0ece4")
    b.box(w, 0, 0.9, 0.9, 2.2, 4.4, 1.1, (0.92, 0.9))
    b.box(GLASS if police else Glow("ffd090", 1.2), 0, 0.9, 1.25, 2.24, 3.6, 0.42, (0.95, 0.97))
    b.box(w, 0, 1.2, 2.0, 1.9, 2.8, 0.12)
    b.box(GLASS, 0, 0.35, 2.1, 1.5, 1.2, 0.65, (0.88, 0.55), shift=(0, 0.2))
    b.rod(STEEL, (0, 2.0, 2.1), (0, 2.2, 3.9), 0.05, 4)
    b.ball(Glow("ffffff", 3), 0, 2.2, 4.0, 0.14, 1, 6)
    b.box(STEEL, 0, 2.1, 3.2, 1.1, 0.16, 0.14)
    if police:
        for e in (-1, 1):
            b.box("Paint|0.05|2848a0", e * 1.05, -0.2, 0.62, 1.12, 6.2, 0.34)
            b.box("Flash|%d" % (2 if e < 0 else 3), e * 0.42, 1.1, 2.12, 0.62, 0.34, 0.34)
    else:
        for x, y in ((-0.6, -2.6), (0.55, -2.3)):
            b.box(S("canvas", "e8d8b8"), x, y, 1.05, 0.7, 1.7, 0.16)
        b.box(S("canvas", "3c70a0"), 0, 3.9, 1.0, 2.0, 0.7, 0.5)
    lamps(b, 1.35, -1.8, 1.75)


def fisher(b, r):
    hull(b, "Paint|0.3|2c7088", 9.5, 3.4, 1.0, 1.1, 0.85, floor="9c8468")
    b.box("Paint|0.2|e8dcc0", 0, -1.4, 0.85, 1.9, 2.1, 2.1)
    for x, y, w, d in ((0, -2.47, 1.5, 0.04), (-0.97, -1.4, 0.04, 1.4), (0.97, -1.4, 0.04, 1.4)):
        b.box(Glow("ffd090", 1.4), x, y, 2.0, w, d, 0.62)
    b.box("Paint|0.2|b84030", 0, -1.4, 2.95, 2.3, 2.6, 0.14)
    b.rod(S("planks", "a07848"), (0, 0.4, 0.9), (0, 0.4, 5.6), 0.09, 6)
    for e in (-1, 1):
        b.rod(S("planks", "a07848"), (0, 0.5, 1.7), (e * 2.0, 2.8, 4.6), 0.06, 5)
        b.line(DARK, [(0, 0.4, 5.5), (e * 2.0, 2.8, 4.6), (e * 1.2, 4.0, 1.0)], 0.025, 3)
    b.box(S("canvas", "4c8870"), 0, 2.4, 0.85, 1.9, 1.6, 0.42, (0.7, 0.7))      # the net, heaped
    for i in range(5):
        b.ball("Paint|0.2|e87830", -0.7 + 0.35 * i, 2.0 + 0.5 * (i % 2), 1.32, 0.17, 1, 6)
    for i in range(3):
        b.box(S("planks", "c09058"), -0.9 + 0.9 * i, 3.7, 0.85, 0.75, 0.6, 0.45)
    b.ball(Glow("fff0d0", 3), 0, 0.4, 5.7, 0.17, 1, 6)
    lamps(b, 1.3, -2.6, 1.75)


def tug(b, r):
    hull(b, "Paint|0.35|8c2c24", 11.0, 4.2, 1.15, 1.1, 0.92, floor="7c6c5c")
    b.box("Paint|0.2|e0d4bc", 0, 0.2, 0.95, 2.7, 4.6, 1.5)
    b.box("Paint|0.2|e0d4bc", 0, -0.9, 2.45, 2.3, 2.0, 1.6)
    for x, y, w, d in ((0, -1.92, 1.9, 0.04), (-1.17, -0.9, 0.04, 1.4), (1.17, -0.9, 0.04, 1.4)):
        b.box(Glow("ffd090", 1.4), x, y, 3.05, w, d, 0.62)
    b.box("Paint|0.2|b84030", 0, -0.9, 4.05, 2.7, 2.4, 0.14)
    b.spun(S("plates", "c83c28"), [(0.62, 2.4), (0.56, 4.7)], 12, T(0, 1.5, 0))
    b.spun(DARK, [(0.60, 4.6), (0.60, 5.1), (0.42, 5.1), (0.42, 4.7)], 12, T(0, 1.5, 0))
    b.spun(S("plaster", "f0e8d8"), [(0.61, 3.7), (0.60, 4.1)], 12, T(0, 1.5, 0))
    for e in (-1, 1):
        for y in (-3.4, -1.6, 0.4, 2.4, 4.2):
            b.spun(DARK, [(0.2, -0.16), (0.46, -0.16), (0.46, 0.16), (0.2, 0.16)], 10, T(e * 2.1, y, 0.65) @ RY(HALF))
    b.spun(DARK, [(0.25, -0.2), (0.62, -0.2), (0.62, 0.2), (0.25, 0.2)], 12, T(0, -5.4, 1.1) @ RX(HALF))
    b.rod(STEEL, (0, 3.4, 0.9), (0, 3.4, 1.7), 0.22, 8)
    b.rod(STEEL, (0, -0.4, 4.1), (0, -0.4, 5.6), 0.06, 5)
    b.ball(Glow("ffffff", 3), 0, -0.4, 5.7, 0.16, 1, 6)
    lamps(b, 1.5, -1.9, 4.0)


def rower(b, r):
    o = Bag()
    sl.rowing(o, r)
    b.stamp(o, RZ(math.pi) @ Matrix.Scale(1.25, 4))
    p = Bag()
    sl.sitter(p, r, 0.35)
    b.stamp(p, T(0, 0.3, 0.05) @ Matrix.Scale(1.2, 4))
    for e in (-1, 1):
        b.rod(S("planks", "c8a070"), (e * 0.5, 0.0, 0.75), (e * 2.4, 0.9, 0.05), 0.05, 4)
    b.rod(STEEL, (0, 1.6, 0.4), (0, 1.6, 1.7), 0.04, 4)
    b.ball(Glow("ffc060", 3), 0, 1.6, 1.75, 0.18, 1, 6)


def copter(b, r):
    m, w = "Paint|0.1|24386c", "Paint|0.1|e8e8ec"
    b.ball(m, 0, -0.2, 1.5, 1.2, 1.0, 14, T(0, -0.2, 0) @ Matrix.Diagonal((1, 1.75, 1, 1)))
    b.ball(GLASS, 0, -1.15, 1.68, 1.02, 0.95, 14)
    b.box(w, 0, 0.2, 1.2, 2.46, 2.0, 0.34, (0.98, 0.9))
    b.rod(m, (0, 1.4, 1.8), (0, 7.0, 2.4), 0.42, 9, 0.16)
    b.box(w, 0, 6.9, 2.2, 0.14, 1.0, 1.9, (1, 0.55), shift=(0, 0.4))
    b.box(m, 0, 6.2, 2.3, 2.4, 0.6, 0.10)
    b.rod(DARK, (0, 0, 2.5), (0, 0, 3.15), 0.16, 7)
    b.box(m, 0, 0.5, 2.35, 1.1, 2.2, 0.45, (0.7, 0.7))
    for e in (-1, 1):
        b.rod(STEEL, (e * 1.1, -2.0, 0.1), (e * 1.1, 1.8, 0.1), 0.09, 5)
        for y in (-0.9, 0.9):
            b.rod(STEEL, (e * 1.1, y, 0.1), (e * 0.6, y, 0.9), 0.07, 4)
    b.box("Flash|2", -0.35, 0.9, 0.32, 0.3, 0.3, 0.25)
    b.box("Flash|3", 0.35, 0.9, 0.32, 0.3, 0.3, 0.25)
    b.ball(Glow("ff4030", 3), 0, 7.4, 4.2, 0.18, 1, 6)
    b.spun(Glow("fff4d8", 4), [(0.34, -0.1), (0.30, 0.2)], 10, T(0, -2.0, 0.5) @ RX(0.5))


# ── From shapes to a model (inked.py) ────────────────────────────────────────

bpy.ops.wm.read_factory_settings(use_empty=True)
model("Boat_crates", barge, 4)
model("Boat_boxes", barge, 5, load="boxes")
model("Boat_sand", barge, 6, load="sand")
model("Boat_party", party, 7)
model("Boat_yacht", cruiser, 8)
model("Boat_red", cruiser, 9, tint="b03830")
model("Boat_police", cruiser, 10, tint="e8e8ec", police=True)
model("Boat_fisher", fisher, 11)
model("Boat_tug", tug, 12)
model("Boat_rower", rower, 13)
model("Copter", copter, 14)
save(OUT)
print("TURF LIFE: %d KB" % (os.path.getsize(OUT) // 1024), flush=True)
