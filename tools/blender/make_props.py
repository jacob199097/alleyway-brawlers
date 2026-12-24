# Builds the props that stand round the board in each arena (assets/models/prop_<name>.glb):
#   blender --background --factory-startup --python tools/blender/make_props.py -- [name ...] [--preview <folder>]
# Then run godot/tools/sync_assets. data/arenas.json "props" says what stands where; godot/scripts/duel/arena_props.gd
# puts them there and rocks, hops and breaks them on big hits. A prop stands on z 0 at the origin, about 1 to 1.6
# tall, its front toward -Y. Flame / Wheel / Swing move in the game (Swing hangs from its pivot).
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy                                                    # noqa: E402,F401
import bmesh                                                  # noqa: E402
from mathutils import Matrix, Vector                          # noqa: E402
import sculpt                                                  # noqa: E402
from make_totems import TAU, FACE_FRONT, add, at, ball, bolt, box, fire, gem, lathe, mat, outline, plate, ring, shard, star, tube  # noqa: E402,F401
from make_finishers import PIVOTS, build, put, slots          # noqa: E402

R = random.Random(7)


def rz(a):
    return Matrix.Rotation(a, 4, "Z")


def rx(a):
    return Matrix.Rotation(a, 4, "X")


def ry(a):
    return Matrix.Rotation(a, 4, "Y")


def steel(c=(0.18, 0.19, 0.21), rough=0.42):
    return mat("Steel%d" % int(c[0] * 100), c, 0.95, rough)


def rust():
    return mat("Rust", (0.3, 0.12, 0.05), 0.6, 0.75)


def wood(c=(0.2, 0.1, 0.045)):
    return mat("Wood%d" % int(c[0] * 100), c, 0.0, 0.75)


def stone(c=(0.16, 0.16, 0.18)):
    return mat("Stone%d" % int(c[0] * 100), c, 0.0, 0.85)


def lit(name, c, power=1.0):
    return mat(name, c, 0.0, 0.6, c, power)


def gold():
    return mat("Gold", (0.85, 0.5, 0.12), 1.0, 0.28)


def rock(r, material, matrix, seed=0, group="Body", flat=0.8):
    """A chipped boulder."""
    return sculpt.boulder(r, material, matrix, seed, group, flat, 260 if r < 0.2 else 700)


def flame(z, size=1.0, colour=(1.0, 0.27, 0.0), x=0.0):
    fire(1.05 * size, 0.85 * size, colour, put(x, 0, z))
    PIVOTS["Flame"] = (x, 0, z)


def rivets(r, z, n, material, size=0.014, matrix=None, group="Body"):
    """A row of rivets round something."""
    for i in range(n):
        a = TAU * (i + 0.5) / n
        ball(size, material, (matrix or Matrix.Identity(4)) @ put(r * math.cos(a), r * math.sin(a), z), group)


def soft(o, amount=0.03, scale=0.12, seed=1):
    """Something soft: rounded off and uneven."""
    sculpt.change(o, "SUBSURF", levels=1)
    sculpt.rough_up(o, amount, scale, seed)
    return o


# ── Street ───────────────────────────────────────────────────────────────────

def lamp():
    m = steel((0.07, 0.075, 0.09))
    lathe([(0, 0), (0.2, 0), (0.17, 0.08), (0.08, 0.16), (0.05, 0.3), (0.042, 1.75), (0, 1.75)], m, 20)
    tube([(0, 0, 1.7), (0.06, 0, 1.86), (0.28, 0, 1.92), (0.46, 0, 1.86)], [0.04, 0.035, 0.03, 0.03], m, 10)
    lathe([(0, 0.1), (0.05, 0.1), (0.17, -0.04), (0.18, -0.08), (0, -0.08)], m, 20, matrix=put(0.46, 0, 1.78), group="Swing")
    ball(0.1, lit("LampGlow", (1.0, 0.72, 0.35), 1.3), put(0.46, 0, 1.69), "Swing", (1, 1, 0.7))
    PIVOTS["Swing"] = (0.46, 0, 1.87)


def hydrant():
    red = mat("HydrantRed", (0.55, 0.03, 0.025), 0.3, 0.4)
    lathe([(0, 0), (0.27, 0), (0.27, 0.06), (0.2, 0.08), (0.18, 0.55), (0.23, 0.58), (0.23, 0.64), (0.18, 0.7), (0.12, 0.82), (0.05, 0.86), (0.05, 0.93), (0, 0.93)], red, 28)
    for x in (-1, 1):
        lathe([(0, 0), (0.1, 0), (0.1, 0.1), (0.075, 0.12), (0.075, 0.15), (0, 0.15)], steel((0.4, 0.38, 0.33)), 12, matrix=put(0.15 * x, 0, 0.45) @ ry(math.pi / 2 * x))
    lathe([(0, 0), (0.12, 0), (0.12, 0.12), (0.05, 0.14), (0, 0.14)], steel((0.4, 0.38, 0.33)), 12, matrix=put(0, -0.15, 0.42) @ FACE_FRONT)


def bin_():
    m = steel((0.2, 0.22, 0.24), 0.5)
    lathe([(0, 0), (0.3, 0), (0.36, 0.85), (0.38, 0.87), (0.35, 0.89), (0, 0.8)], m, 16, False)
    for z in (0.25, 0.55):
        lathe([(0.32 + z * 0.06, z), (0.35 + z * 0.06, z + 0.02), (0.32 + z * 0.06, z + 0.04)], m, 16, False)
    lathe([(0.4, 0), (0.41, 0.03), (0.2, 0.13), (0.06, 0.16), (0, 0.16)], m, 16, False, put(0.06, 0, 0.88) @ ry(0.2), "Lid")
    PIVOTS["Lid"] = (0.35, 0, 0.88)
    ball(0.16, mat("Bag", (0.02, 0.02, 0.025), 0.1, 0.35), put(-0.42, -0.1, 0.13), scale=(1.2, 1, 0.8))
    sculpt.rough_up(bpy.context.view_layer.objects.active, 0.09, 0.09, 2)


def barrel():
    m = rust()
    rivets(0.335, 0.16, 18, m, 0.011)
    rivets(0.335, 0.8, 18, m, 0.011)
    lathe([(0, 0), (0.33, 0), (0.33, 0.28), (0.36, 0.3), (0.33, 0.32), (0.33, 0.62), (0.36, 0.64), (0.33, 0.66), (0.33, 0.95), (0.29, 0.95), (0.29, 0.8), (0, 0.8)], m, 26)
    for a in range(5):
        box((0.08, 0.04, 0.1), lit("Coal", (1.0, 0.25, 0.02), 1.1), 0.0, rz(TAU * a / 5) @ put(0, -0.325, 0.16))
    flame(0.82, 1.0)


def toxic():
    y = mat("HazardYellow", (0.75, 0.48, 0.02), 0.2, 0.5)
    goo = lit("Goo", (0.25, 1.0, 0.08), 0.9)
    lathe([(0, 0), (0.33, 0), (0.33, 0.28), (0.36, 0.3), (0.33, 0.32), (0.33, 0.62), (0.36, 0.64), (0.33, 0.66), (0.33, 0.95), (0, 0.95)], y, 26)
    for a in (-0.3, 0.0, 0.32):
        tube([(0.33 * math.sin(a), -0.34 * math.cos(a), 0.95), (0.335 * math.sin(a), -0.345 * math.cos(a), 0.6 - a * 0.4), (0.335 * math.sin(a), -0.345 * math.cos(a), 0.45 - a * 0.4)], [0.05, 0.035, 0.05], goo, 8)
    lathe([(0, 0.02), (0.5, 0.02), (0.55, 0), (0, 0)], goo, 18, matrix=put(0.18, -0.2, 0), smooth=False)
    ring(0.12, 0.025, mat("Black", (0.02, 0.02, 0.02), 0, 0.6), put(0, -0.35, 0.47))


def tires():
    m = mat("Rubber", (0.02, 0.02, 0.022), 0.0, 0.7)
    for i, (x, y) in enumerate(((0, 0), (0.05, 0.03), (-0.04, 0.02))):
        lathe([(0.2, -0.1), (0.36, -0.12), (0.42, -0.08), (0.42, 0.08), (0.36, 0.12), (0.2, 0.1), (0.22, 0), (0.2, -0.1)], m, 30, matrix=put(x, y, 0.13 + 0.25 * i) @ rz(i))
    lathe([(0.2, -0.1), (0.36, -0.12), (0.42, -0.08), (0.42, 0.08), (0.36, 0.12), (0.2, 0.1), (0.22, 0), (0.2, -0.1)], m, 30, matrix=put(0.55, -0.2, 0.4) @ rz(0.5) @ ry(1.25))


def scrap():
    """A crushed car, cubed."""
    for i in range(16):
        c = R.choice(((0.35, 0.05, 0.04), (0.05, 0.14, 0.3), (0.3, 0.3, 0.28), (0.32, 0.2, 0.04)))
        box((R.uniform(0.35, 0.9), R.uniform(0.35, 0.8), R.uniform(0.04, 0.16)), mat("Panel%d" % int(c[0] * 100 + c[2] * 10), c, 0.6, 0.45), 0.015,
            put(R.uniform(-0.1, 0.1), R.uniform(-0.08, 0.08), 0.07 + i * 0.055) @ rz(R.uniform(-0.14, 0.14)) @ rx(R.uniform(-0.09, 0.09)))
    for x in (-0.25, 0.27):
        lathe([(0, 0), (0.08, 0), (0.1, 0.03), (0, 0.05)], lit("Headlight", (1.0, 0.85, 0.5), 0.9), 14, matrix=put(x, -0.42, 0.42) @ FACE_FRONT)


# ── Rooftop and outpost ──────────────────────────────────────────────────────

def watertower():
    w = wood((0.17, 0.09, 0.05))
    m = steel((0.08, 0.08, 0.09))
    for x in (-0.3, 0.3):
        for y in (-0.3, 0.3):
            tube([(x * 1.25, y * 1.25, 0), (x, y, 0.75)], [0.03, 0.03], m, 6)
    for z in (0.3, 0.62):
        box((0.75, 0.03, 0.03), m, 0.0, put(0, -0.34, z))
    lathe([(0, 0.74), (0.45, 0.74), (0.47, 1.1), (0.45, 1.45), (0, 1.45)], w, 14, False)
    for z in (0.84, 1.1, 1.36):
        lathe([(0.465, z), (0.485, z + 0.015), (0.465, z + 0.03)], m, 14, False)
    lathe([(0.52, 1.45), (0, 1.8)], m, 14, False)
    ball(0.035, lit("RedLamp", (1.0, 0.06, 0.04), 1.4), put(0, 0, 1.83))


def dish():
    m = steel((0.45, 0.47, 0.5), 0.45)
    lathe([(0, 0), (0.25, 0), (0.25, 0.06), (0.07, 0.1), (0.05, 0.6), (0, 0.6)], steel((0.12, 0.12, 0.14)), 16)
    lathe([(0, 0), (0.25, 0.04), (0.45, 0.14), (0.6, 0.3), (0.58, 0.31), (0.43, 0.17), (0.24, 0.07), (0, 0.03)], m, 32, matrix=put(0, 0.05, 0.78) @ rx(0.95), group="Swing")
    tube([(0, 0.05, 0.78), (0, -0.4, 1.12)], [0.02, 0.012], m, 8, group="Swing")
    ball(0.05, lit("RedLamp", (1.0, 0.06, 0.04), 1.4), put(0, -0.4, 1.12), "Swing")
    PIVOTS["Swing"] = (0, 0.05, 0.66)


def aircon():
    m = steel((0.36, 0.38, 0.4), 0.55)
    box((1.0, 0.7, 0.62), m, 0.03, put(0, 0, 0.36))
    for i in range(7):
        box((0.9, 0.03, 0.03), steel((0.12, 0.12, 0.14)), 0.0, put(0, -0.355, 0.13 + i * 0.07))
    lathe([(0.3, 0.66), (0.33, 0.66), (0.33, 0.74), (0.3, 0.74), (0.3, 0.66)], m, 28)
    for i in range(4):
        box((0.27, 0.11, 0.015), steel((0.12, 0.12, 0.14)), 0.0, put(0, 0, 0.7) @ rz(TAU * i / 4) @ put(0.14, 0, 0) @ rx(0.4), "Fan")
    PIVOTS["Fan"] = (0, 0, 0.7)


def sandbags():
    m = mat("Burlap", (0.27, 0.22, 0.12), 0.0, 0.95)
    for row, n in enumerate((4, 3, 2)):
        for i in range(n):
            ball(0.21, m, put((i - (n - 1) / 2) * 0.36, R.uniform(-0.03, 0.03), 0.1 + row * 0.18) @ rz(R.uniform(-0.15, 0.15)), scale=(1.0, 0.72, 0.5))
    for i, o in enumerate([o for o in bpy.context.scene.objects if o.type == "MESH"]):
        sculpt.rough_up(o, 0.05, 0.16, i % 5 + 1)
    tube([(0.42, 0.1, 0.2), (0.5, 0.1, 1.15)], [0.018, 0.014], steel((0.12, 0.12, 0.14)), 6)
    plate([(0, 0), (0.42, 0.06), (0.34, 0.17), (0.42, 0.28), (0, 0.28)], 0.015, lit("LimeFlag", (0.3, 0.75, 0.05), 0.35), 0, put(0.5, 0.1, 0.85), "Swing")
    PIVOTS["Swing"] = (0.5, 0.1, 1.13)


def tanktrap():
    m = steel((0.14, 0.15, 0.13), 0.6)
    for turn in (put(0, 0, 0.5) @ rx(0.62) @ ry(0.78), put(0, 0, 0.5) @ rx(-0.62) @ ry(-0.78), put(0, 0, 0.5) @ rz(1.57) @ rx(0.75)):
        box((0.16, 0.03, 1.5), m, 0.006, turn)
        for y in (-0.08, 0.08):
            box((0.03, 0.16, 1.5), m, 0.006, turn @ put(y, 0, 0))


def ammo():
    m = mat("OliveBox", (0.12, 0.17, 0.05), 0.1, 0.65)
    box((0.95, 0.55, 0.4), m, 0.02, put(0, 0, 0.2))
    box((0.8, 0.5, 0.34), m, 0.02, put(0.05, 0.03, 0.58) @ rz(0.2))
    for x in (-0.36, 0.36):
        box((0.05, 0.57, 0.42), steel((0.12, 0.12, 0.14)), 0.0, put(x, 0, 0.2))
    gem(star(5, 0.13, 0.055), 0.03, lit("Lime", (0.42, 1.0, 0.04), 0.8), matrix=put(0, -0.285, 0.2))
    for i in range(3):
        lathe([(0, 0), (0.05, 0), (0.05, 0.22), (0.02, 0.32), (0, 0.33)], gold(), 12, matrix=put(-0.5 - 0.12 * i, -0.28 + 0.05 * i, 0))


# ── The pit ──────────────────────────────────────────────────────────────────

def ringpost():
    m = steel((0.12, 0.12, 0.14))
    red = mat("PadRed", (0.5, 0.02, 0.03), 0.0, 0.5)
    lathe([(0, 0), (0.24, 0), (0.2, 0.08), (0.07, 0.1), (0.07, 1.45), (0, 1.45)], m, 16)
    box((0.26, 0.26, 1.0), red, 0.05, put(0, 0, 0.85))
    for z in (0.55, 0.85, 1.15):
        for i in range(6):
            ring(0.055, 0.016, steel((0.5, 0.5, 0.52)), put(0.22 + 0.085 * i, 0, z - 0.02 * i * (6 - i) * 0.25) @ (rx(math.pi / 2) if i % 2 else Matrix.Identity(4)), sides=5, steps=12)
    ball(0.06, gold(), put(0, 0, 1.5))


def spotlight():
    m = steel((0.07, 0.07, 0.08))
    for a in range(3):
        tube([(0, 0, 0.75), (0.38 * math.cos(TAU * a / 3 + 0.5), 0.38 * math.sin(TAU * a / 3 + 0.5), 0)], [0.03, 0.022], m, 8)
    lathe([(0, -0.22), (0.17, -0.22), (0.21, 0.2), (0.24, 0.24), (0.2, 0.24), (0, 0.16)], m, 24, matrix=put(0, 0, 0.98) @ rx(math.pi / 2 - 0.25), group="Swing")
    lathe([(0, 0.21), (0.2, 0.21), (0, 0.23)], lit("SpotGlow", (1.0, 0.92, 0.75), 1.4), 24, matrix=put(0, 0, 0.98) @ rx(math.pi / 2 - 0.25), group="Swing")
    PIVOTS["Swing"] = (0, 0, 0.98)


# ── Observatory, lab, mirror ─────────────────────────────────────────────────

def telescope():
    m = gold()
    dark = mat("Midnight", (0.03, 0.03, 0.08), 0.6, 0.3)
    for a in range(3):
        tube([(0, 0, 0.7), (0.4 * math.cos(TAU * a / 3 + 0.5), 0.4 * math.sin(TAU * a / 3 + 0.5), 0)], [0.035, 0.022], dark, 8)
    t = put(0, 0, 0.9) @ ry(0.35) @ rx(-0.85)
    lathe([(0, -0.55), (0.06, -0.55), (0.06, -0.35), (0.11, -0.3), (0.11, 0.3), (0.16, 0.36), (0.16, 0.85), (0.13, 0.85), (0, 0.78)], dark, 22, matrix=t, group="Swing")
    for z in (-0.32, 0.33, 0.84):
        lathe([(0.12 if z < 0.3 else 0.16, z), (0.19, z + 0.02), (0.12 if z < 0.3 else 0.16, z + 0.045)], m, 22, matrix=t, group="Swing")
    ball(0.12, lit("Lens", (0.45, 0.35, 1.0), 1.1), t @ put(0, 0, 0.78), "Swing", (1, 1, 0.3))
    PIVOTS["Swing"] = (0, 0, 0.9)


def orrery():
    g = gold()
    lathe([(0, 0), (0.28, 0), (0.24, 0.07), (0.07, 0.12), (0.04, 0.8), (0, 0.8)], g, 20)
    ball(0.17, lit("Sun", (0.75, 0.5, 1.0), 1.1), put(0, 0, 0.95))
    for i, (r, s, c) in enumerate(((0.34, 0.06, (0.2, 0.5, 1.0)), (0.52, 0.085, (0.8, 0.3, 0.6)), (0.7, 0.07, (0.3, 0.9, 0.7)))):
        a = i * 2.2
        ring(r, 0.01, g, put(0, 0, 0.95) @ rx(math.pi / 2), group="Wheel", steps=48, sides=5)
        ball(s, mat("Planet%d" % i, c, 0.2, 0.35, c, 0.2), put(r * math.cos(a), r * math.sin(a), 0.95), "Wheel")
    PIVOTS["Wheel"] = (0, 0, 0.95)


def crystals(col=(0.45, 0.25, 1.0), name="Cry"):
    m = mat(name, tuple(c * 0.6 for c in col), 0.3, 0.12, col, 0.35)
    base = stone((0.08, 0.08, 0.12))
    rock(0.42, base, put(0, 0, 0.08), 3, flat=0.4)
    for x, y, h, w, lx, ly in ((0, 0, 1.25, 0.19, 0.05, 0), (0.25, -0.05, 0.8, 0.14, 0.4, -0.1), (-0.26, 0.02, 0.9, 0.15, -0.35, 0.0), (0.1, -0.24, 0.5, 0.11, 0.15, -0.5), (-0.14, -0.2, 0.42, 0.09, -0.35, -0.4)):
        shard(h, w * 1.9, m, put(x, y, 0.08) @ ry(lx) @ rx(-ly), foot=0.0)
    for i in range(12):
        a, q = i * 2.4, 0.16 + 0.02 * i
        shard(R.uniform(0.16, 0.34), R.uniform(0.06, 0.1), m, put(q * math.cos(a), q * math.sin(a), 0.07) @ rz(a) @ ry(R.uniform(0.2, 0.8)), foot=0.0)


def shards():
    m = mat("MirrorGlass", (0.75, 0.8, 0.9), 1.0, 0.04, (0.3, 0.5, 0.9), 0.08)
    e = lit("Rift", (0.35, 0.8, 1.0), 1.0)
    for x, y, h, w, l in ((0, 0.05, 1.45, 0.3, 0.06), (0.36, -0.06, 0.95, 0.22, 0.32), (-0.36, -0.02, 1.1, 0.24, -0.25), (0.16, -0.24, 0.5, 0.14, 0.2), (-0.2, -0.22, 0.55, 0.13, -0.35)):
        pts = [(-w * 0.5, 0), (w * 0.4, 0), (w * 0.62, h * 0.55), (w * 0.1, h), (-w * 0.55, h * 0.7)]
        plate(pts, 0.035, m, 0.008, put(x, y, 0) @ ry(l))
        q = put(x, y, 0) @ ry(l)
        rim = [q @ Vector((p[0] * 1.01, 0.0, p[1] * 1.004)) for p in pts]        # light along its edges
        tube(rim, [0.010] * len(rim), e, 6)
        rr = random.Random(int(h * 100))
        hit = Vector(((rr.random() - 0.5) * w * 0.4, 0, h * (0.35 + 0.3 * rr.random())))
        for k in range(7):                                                       # where it's cracked, both faces
            a = TAU * k / 7 + rr.uniform(-0.3, 0.3)
            for sy in (-0.019, 0.019):
                c = [hit + Vector((0, sy, 0))]
                for j in range(3):
                    a += rr.uniform(-0.35, 0.35)
                    n = c[-1] + Vector((math.cos(a), 0, math.sin(a))) * h * 0.07 * (1 + j)
                    if not (-w * 0.46 < n.x < w * 0.40 and 0.02 < n.z < h * 0.68):
                        break
                    c.append(n)
                if len(c) > 1:
                    tube([q @ p for p in c], [0.0035 * (1 - 0.25 * j) for j in range(len(c))], e, 4)
        for k in range(3):                                                       # splinters at its foot
            a, s = rr.uniform(0, TAU), rr.uniform(0.04, 0.09)
            plate([(-s, 0), (s * 0.8, -s * 0.2), (s * 0.2, s * 1.3)], 0.012, m, 0.003, put(x + 0.32 * math.cos(a), y + 0.26 * math.sin(a), 0.03) @ rx(1.35) @ rz(a))


def tank():
    m = steel((0.2, 0.22, 0.25))
    goo = lit("Goo", (0.25, 1.0, 0.08), 0.5)
    lathe([(0, 0), (0.42, 0), (0.42, 0.14), (0.36, 0.2), (0, 0.2)], m, 28)
    lathe([(0, 1.32), (0.36, 1.32), (0.42, 1.38), (0.42, 1.5), (0.2, 1.56), (0, 1.56)], m, 28)
    lathe([(0, 0.2), (0.33, 0.2), (0.33, 1.32), (0, 1.32)], mat("TankFluid", (0.1, 0.6, 0.15), 0.1, 0.08, (0.1, 0.9, 0.15), 0.35, 0.45), 28)
    tube([(0, 0, 0.45), (0.05, 0, 0.7), (-0.05, 0, 0.9), (0.04, 0, 1.1)], [0.03, 0.11, 0.13, 0.04], goo, 10)
    for x in (-0.06, 0.06):
        ball(0.03, mat("Black", (0.02, 0.02, 0.02), 0, 0.6), put(x, -0.13, 0.93))
    for a in range(4):
        tube([(0.37 * math.cos(TAU * a / 4 + 0.78), 0.37 * math.sin(TAU * a / 4 + 0.78), z) for z in (0.15, 1.4)], [0.022, 0.022], m, 8)


def flasks():
    glass = mat("FlaskBlue", (0.05, 0.4, 0.8), 0.1, 0.08, (0.03, 0.45, 1.0), 0.6)
    pink = mat("FlaskPink", (0.8, 0.1, 0.5), 0.1, 0.08, (1.0, 0.08, 0.5), 0.6)
    m = steel((0.2, 0.22, 0.25))
    box((1.0, 0.5, 0.06), m, 0.01, put(0, 0, 0.5))
    for x in (-0.44, 0.44):
        box((0.05, 0.45, 0.5), m, 0.0, put(x, 0, 0.25))
    lathe([(0, 0.53), (0.2, 0.53), (0.21, 0.58), (0.06, 0.86), (0.06, 1.0), (0.08, 1.02), (0, 1.02)], glass, 22, matrix=put(-0.22, 0, 0))
    ball(0.16, pink, put(0.22, 0.02, 0.72))
    lathe([(0, 0.8), (0.05, 0.8), (0.05, 1.08), (0.07, 1.1), (0, 1.1)], pink, 14, matrix=put(0.22, 0.02, 0))


# ── Casino ───────────────────────────────────────────────────────────────────

def chips():
    ivory = mat("ChipMark", (0.80, 0.70, 0.50), 0.0, 0.5)
    for (x, y, n, c) in ((-0.25, 0, 7, (0.55, 0.02, 0.04)), (0.2, 0.08, 10, (0.02, 0.02, 0.025)), (0.02, -0.32, 4, (0.03, 0.3, 0.12))):
        mark = gold() if c[0] < 0.025 else ivory
        for i in range(n):
            spin = put(x + R.uniform(-0.02, 0.02), y + R.uniform(-0.02, 0.02), 0.05 + 0.085 * i) @ rz(R.uniform(0, 1))
            lathe([(0, -0.04), (0.23, -0.04), (0.23, 0.04), (0, 0.04)], mat("Chip%d" % int(c[0] * 100 + c[1] * 10), c, 0.1, 0.4), 24, False, spin)
            for k in range(8):                                               # its stripes, over the edge
                box((0.062, 0.066, 0.083), mark, 0.0, spin @ rz(TAU * k / 8) @ put(0, -0.2, 0))
            if i == n - 1:
                lathe([(0.128, 0.0415), (0.148, 0.0415)], mark, 30, False, spin)
                box((0.12, 0.12, 0.003), mark, 0.0, spin @ Matrix.Diagonal((0.72, 1.0, 1.0, 1.0)) @ rz(TAU / 8) @ put(0, 0, 0.0405))


def dice():
    red = mat("DiceRed", (0.6, 0.01, 0.03), 0.1, 0.15)
    white = mat("Pip", (0.9, 0.88, 0.8), 0, 0.5)
    for m, top, front in ((put(-0.3, 0.05, 0.3) @ rz(0.3), 5, 3), (put(0.36, -0.08, 0.3) @ rz(-0.45), 6, 2), (put(0.02, 0.05, 0.86) @ rz(0.9), 1, 4)):
        box((0.56, 0.56, 0.56), red, 0.06, m)
        spots = {1: [(0, 0)], 2: [(-1, 1), (1, -1)], 3: [(-1, 1), (0, 0), (1, -1)], 4: [(-1, 1), (1, 1), (-1, -1), (1, -1)], 5: [(-1, 1), (1, 1), (-1, -1), (1, -1), (0, 0)], 6: [(-1, y) for y in (-1, 0, 1)] + [(1, y) for y in (-1, 0, 1)]}
        for n, face in ((top, Matrix.Identity(4)), (front, rx(math.pi / 2)), (top % 6 + 1, rz(-math.pi / 2) @ rx(math.pi / 2))):
            for x, y in spots[n]:
                ball(0.05, white, m @ face @ put(x * 0.15, y * 0.15, 0.275), scale=(1, 1, 0.3))


def slotmachine():
    slots()
    for o in bpy.context.scene.objects:
        o.data.transform(Matrix.Translation((0, 0, 1.08)))
    for k in list(PIVOTS):
        PIVOTS[k] = (PIVOTS[k][0], PIVOTS[k][1], PIVOTS[k][2] + 1.08)


# ── Crypt and graveyard ──────────────────────────────────────────────────────

def coffin():
    w = wood((0.13, 0.06, 0.035))
    g = gold()
    pts = [(-0.24, 0), (0.24, 0), (0.42, 1.05), (0.26, 1.5), (-0.26, 1.5), (-0.42, 1.05)]
    plate(pts, 0.42, w, 0.03, put(0, 0.1, 0) @ rx(-0.12))
    plate([(p[0] * 0.98, p[1]) for p in pts], 0.07, w, 0.02, put(0.1, -0.16, 0) @ rx(-0.12) @ rz(0.12), "Lid")
    plate([(-0.03, 0.5), (0.03, 0.5), (0.03, 0.95), (0.14, 0.95), (0.14, 1.02), (0.03, 1.02), (0.03, 1.2), (-0.03, 1.2), (-0.03, 1.02), (-0.14, 1.02), (-0.14, 0.95), (-0.03, 0.95)], 0.03, g, 0, put(0.1, -0.21, 0) @ rx(-0.12) @ rz(0.12), "Lid")
    PIVOTS["Lid"] = (-0.3, -0.16, 0)
    box((0.7, 0.02, 1.2), lit("GraveLight", (0.4, 0.05, 0.9), 0.46), 0, put(0, -0.115, 0.75) @ rx(-0.12))


def candles():
    wax = mat("Wax", (0.75, 0.66, 0.5), 0.0, 0.5, (0.8, 0.4, 0.12), 0.1)
    rock(0.45, stone((0.1, 0.1, 0.13)), put(0, 0, 0.1), 5, flat=0.35)
    for x, y, h, r in ((0, 0.05, 0.85, 0.1), (-0.25, -0.02, 0.55, 0.085), (0.24, -0.06, 0.62, 0.08), (0.06, -0.25, 0.3, 0.07), (-0.14, -0.24, 0.22, 0.06)):
        lathe([(0, 0), (r * 1.3, 0), (r, 0.08), (r, h), (r * 0.7, h - 0.03), (0, h - 0.02)], wax, 14, matrix=put(x, y, 0.12))
        tube([(x, y, 0.1 + h), (x + 0.004, y, 0.15 + h)], [0.006, 0.004], mat("Black", (0.02, 0.02, 0.02), 0, 0.6), 5)
        for k in range(5):   # wax run down the sides
            t = k * 1.9 + h * 7
            tube([(x + r * 0.95 * math.cos(t), y + r * 0.95 * math.sin(t), 0.11 + h), (x + r * 1.03 * math.cos(t), y + r * 1.03 * math.sin(t), 0.12 + h * (0.5 + 0.08 * k))], [0.016, 0.02], wax, 8)
        fire(0.26, 0.15, (1.0, 0.36, 0.03), put(x, y, 0.12 + h))
    PIVOTS["Flame"] = (0, 0, 0.5)


def pillar():
    m = stone((0.2, 0.19, 0.23))
    box((0.62, 0.62, 0.14), m, 0.02, put(0, 0, 0.07))
    pts = []
    for i in range(20):
        r = 0.23 if i % 2 else 0.2
        pts.append((r * math.cos(TAU * i / 20), r * math.sin(TAU * i / 20)))
    bm = bmesh.new()
    low = [bm.verts.new((x, y, 0.14)) for x, y in pts]
    top = [bm.verts.new((x, y, 1.25 + 0.22 * x * 3 + R.uniform(-0.05, 0.05))) for x, y in pts]
    bm.faces.new(list(reversed(low)))
    bm.faces.new(top)
    for i in range(20):
        bm.faces.new((low[i], low[(i + 1) % 20], top[(i + 1) % 20], top[i]))
    add(bm, m)
    rock(0.2, m, put(0.45, -0.22, 0.12), 8)
    rock(0.12, m, put(0.3, -0.42, 0.07), 9)


def tombstone():
    m = stone((0.2, 0.21, 0.25))
    arch = [(-0.36, 0), (0.36, 0), (0.36, 0.85)] + [(0.36 * math.cos(math.pi * i / 10), 0.85 + 0.36 * math.sin(math.pi * i / 10)) for i in range(1, 10)] + [(-0.36, 0.85)]
    plate(arch, 0.2, m, 0.025, ry(0.06) @ rx(0.05))
    plate([(-0.035, 0.45), (0.035, 0.45), (0.035, 0.75), (0.13, 0.75), (0.13, 0.82), (0.035, 0.82), (0.035, 0.98), (-0.035, 0.98), (-0.035, 0.82), (-0.13, 0.82), (-0.13, 0.75), (-0.035, 0.75)], 0.03, lit("GhostGreen", (0.35, 1.0, 0.65), 0.7), 0, ry(0.06) @ rx(0.05) @ put(0, -0.105, 0))
    rock(0.5, mat("Dirt", (0.07, 0.05, 0.035), 0, 1.0), put(0, -0.15, 0.0), 11, flat=0.25)


def deadtree():
    w = wood((0.075, 0.055, 0.05))

    def limb(p, d, r, n):
        pts, rad = [Vector(p)], [r]
        d = Vector(d).normalized()
        for i in range(4):
            d = (d + Vector((R.uniform(-0.3, 0.3), R.uniform(-0.2, 0.2), R.uniform(-0.08, 0.25)))).normalized()
            pts.append(pts[-1] + d * max(r * 1.5, 0.09))
            rad.append(r * (1 - 0.17 * (i + 1)))
        tube(pts, rad, w, 7)
        if n > 0:
            for k in range(2 if n < 3 else 3):
                limb(pts[-1 - k % 2], d + Vector((R.uniform(-1, 1), R.uniform(-0.6, 0.6), R.uniform(0.0, 0.5))), rad[-1] * 0.85, n - 1)
    limb((0, 0, 0), (0.05, 0, 1), 0.13, 3)
    for a in range(5):
        tube([(0, 0, 0.12), (0.2 * math.cos(a * 1.26), 0.2 * math.sin(a * 1.26), 0.04), (0.4 * math.cos(a * 1.26 + 0.2), 0.4 * math.sin(a * 1.26 + 0.2), 0)], [0.08, 0.045, 0.01], w, 6)


def lantern(col=(0.5, 1.0, 0.75), name="GhostLamp"):
    m = steel((0.07, 0.075, 0.09))
    tube([(0, 0, 0), (0, 0, 1.25), (0.06, 0, 1.4), (0.24, 0, 1.45), (0.36, 0, 1.38)], [0.035, 0.03, 0.028, 0.025, 0.02], m, 8)
    lathe([(0, 0), (0.18, 0), (0.12, 0.07), (0, 0.07)], m, 14)
    lathe([(0, 0.0), (0.13, 0), (0.13, 0.03), (0, 0.03)], m, 8, False, put(0.36, 0, 0.98), "Swing")
    lathe([(0, 0.24), (0.15, 0.24), (0.03, 0.34), (0, 0.38)], m, 8, False, put(0.36, 0, 0.98), "Swing")
    lathe([(0, 0.03), (0.09, 0.03), (0.09, 0.24), (0, 0.24)], lit(name, col, 1.2), 8, False, put(0.36, 0, 0.98), "Swing")
    PIVOTS["Swing"] = (0.36, 0, 1.38)


# ── Grove, koi garden, canyon ────────────────────────────────────────────────

def mushroom(h=1.1, r=0.55, col=(0.1, 0.85, 1.0), name="Cap"):
    stalk = mat("Stalk", (0.5, 0.52, 0.6), 0.0, 0.6, (0.1, 0.4, 0.5), 0.15)
    for x, y, k, lean in ((0, 0.05, 1.0, 0.06), (0.42, -0.12, 0.55, 0.25), (-0.36, -0.18, 0.42, -0.3)):
        t = put(x, y, 0) @ ry(lean) @ Matrix.Scale(k, 4)
        lathe([(0, 0), (0.15, 0), (0.09, h * 0.4), (0.1, h * 0.8), (0, h * 0.85)], stalk, 14, matrix=t)
        lathe([(0, h * 0.78), (r * 0.92, h * 0.68), (r, h * 0.72), (r * 0.86, h * 0.95), (r * 0.45, h * 1.12), (0, h * 1.17)], mat(name, tuple(c * 0.5 for c in col), 0.0, 0.4, col, 0.45), 26, matrix=t)
        for i in range(8):
            a = i * 2.4
            q = 0.25 + 0.5 * (i / 8)
            ball(0.055, lit(name + "Dot", tuple(min(1.0, c + 0.4) for c in col), 1.0), t @ put(r * q * math.cos(a), r * q * math.sin(a) - 0.02, h * (1.15 - 0.3 * q * q)), scale=(1, 1, 0.45))


def mushroom2():
    mushroom(0.75, 0.5, (1.0, 0.2, 0.75), "PinkCap")


def stump():
    w = wood((0.14, 0.085, 0.045))
    lathe([(0, 0), (0.5, 0), (0.4, 0.12), (0.35, 0.5), (0.37, 0.55), (0.31, 0.56), (0, 0.54)], w, 13, False)
    lathe([(0, 0.555), (0.3, 0.565), (0, 0.575)], mat("Rings", (0.4, 0.27, 0.14), 0, 0.8), 13, False)
    for i in range(9):
        a = i * 0.7
        ball(0.05, lit("Spore", (0.35, 1.0, 0.45), 1.0), put(0.42 * math.cos(a), -abs(0.42 * math.sin(a)), 0.1 + 0.045 * i), scale=(1.3, 1.3, 0.6))


def stonelantern():
    m = stone((0.26, 0.27, 0.27))
    lathe([(0, 0), (0.34, 0), (0.34, 0.1), (0.2, 0.16), (0.13, 0.22), (0.12, 0.62), (0.2, 0.68), (0.34, 0.74), (0.34, 0.82), (0, 0.82)], m, 6, False)
    for a in range(4):
        box((0.07, 0.07, 0.3), m, 0.0, rz(TAU * a / 4 + 0.78) @ put(0.24, 0, 0.96))
    box((0.27, 0.27, 0.27), lit("PaperGlow", (1.0, 0.62, 0.22), 1.1), 0.02, put(0, 0, 0.96))
    lathe([(0, 1.1), (0.52, 1.08), (0.55, 1.14), (0.3, 1.24), (0.1, 1.34), (0.09, 1.42), (0.05, 1.5), (0, 1.52)], m, 6, False)


def bonsai():
    pot = mat("Pot", (0.05, 0.12, 0.25), 0.1, 0.25)
    w = wood((0.13, 0.075, 0.045))
    leaf = mat("Blossom", (0.85, 0.28, 0.45), 0.0, 0.8, (0.9, 0.15, 0.35), 0.18)
    box((0.95, 0.55, 0.24), pot, 0.05, put(0, 0, 0.17))
    box((0.8, 0.42, 0.04), mat("Dirt", (0.07, 0.05, 0.035), 0, 1.0), 0.0, put(0, 0, 0.29))
    tube([(-0.1, 0, 0.28), (-0.2, 0, 0.5), (0.0, 0, 0.7), (0.15, 0, 0.88), (0.05, 0, 1.08)], [0.11, 0.085, 0.07, 0.05, 0.03], w, 9)
    tube([(0.0, 0, 0.68), (0.25, 0, 0.72), (0.45, 0, 0.82)], [0.05, 0.035, 0.02], w, 7)
    tube([(-0.16, 0, 0.55), (-0.38, 0, 0.66)], [0.045, 0.02], w, 7)
    for i, (x, z, r) in enumerate(((0.05, 1.15, 0.27), (-0.15, 1.02, 0.18), (0.27, 1.02, 0.2), (0.47, 0.88, 0.2), (0.3, 0.86, 0.14), (-0.42, 0.72, 0.18), (-0.28, 0.78, 0.13))):
        c = Vector((x, R.uniform(-0.08, 0.08), z))
        for k in range(int(r * 230)):   # a cloud of blossom, petal by petal
            q, a = 1 - 2 * (k + 0.5) / int(r * 230), k * 2.399963
            d = Vector((math.sqrt(1 - q * q) * math.cos(a), math.sqrt(1 - q * q) * math.sin(a), q * 0.62))
            gem([(0, 0.05), (0.03, 0.015), (0.022, -0.03), (-0.022, -0.03), (-0.03, 0.015)], 0.018, leaf, matrix=Matrix.Translation(c + d * r * R.uniform(0.75, 1.05)) @ d.to_track_quat("-Y", "Z").to_matrix().to_4x4() @ ry(R.uniform(0, 6)))
        ball(r * 0.78, leaf, Matrix.Translation(c), scale=(1, 1, 0.62))


def bamboo():
    g = mat("Bamboo", (0.2, 0.38, 0.08), 0.0, 0.45)
    for x, h, l in ((0, 1.6, 0.04), (0.17, 1.35, 0.1), (-0.16, 1.2, -0.09), (0.3, 0.95, 0.16)):
        prof = [(0, 0)]
        n = int(h / 0.24)
        for i in range(n):
            z = i * h / n
            prof += [(0.05, z), (0.045, z + 0.02), (0.045, z + h / n - 0.02)]
        lathe(prof + [(0.03, h), (0, h - 0.02)], g, 10, matrix=put(x, R.uniform(-0.1, 0.1), 0) @ ry(l))
        for k in range(4):
            a = R.uniform(0, TAU)
            plate([(0, 0), (0.05, 0.1), (0, 0.34), (-0.05, 0.1)], 0.004, g, 0, put(x + l * h * 0.8, 0, h * (0.62 + 0.1 * k)) @ rz(a) @ ry(1.1), "Body")


def cactus():
    g = mat("Cactus", (0.08, 0.24, 0.08), 0.0, 0.6)
    spine = mat("Spine", (0.8, 0.75, 0.55), 0.0, 0.5)

    def column(path, r):
        tube(path, [r * 0.9] + [r] * (len(path) - 2) + [r * 0.55], g, 10, False)
        ball(r * 0.62, g, Matrix.Translation(path[-1]))
        for p in path[1:-1]:
            for a in range(5):
                q = Vector(p) + Vector((r * math.cos(a * 1.25), -abs(r * math.sin(a * 1.25)), 0))
                tube([q, q + (q - Vector(p)).normalized() * 0.08], [0.008, 0.001], spine, 4)
    column([(0, 0, 0), (0, 0, 0.4), (0, 0, 0.8), (0.01, 0, 1.2), (0, 0, 1.45)], 0.17)
    column([(0.1, 0, 0.55), (0.36, 0, 0.6), (0.42, 0, 0.8), (0.42, 0, 1.08)], 0.1)
    column([(-0.1, 0, 0.75), (-0.34, 0, 0.8), (-0.38, 0, 0.98), (-0.38, 0, 1.22)], 0.09)
    gem(star(6, 0.13, 0.06), 0.1, lit("Flower", (1.0, 0.25, 0.4), 0.6), matrix=put(0, -0.05, 1.5) @ rx(-0.7))


def cowskull():
    b = mat("DryBone", (0.72, 0.64, 0.48), 0.0, 0.6)
    t = put(0, 0, 0.42) @ rx(-0.5)
    def side(m):
        q = t @ m
        return [tube([(0.02, -0.17, 0.2), (0.13, -0.17, 0.19), (0.24, -0.08, 0.2)], [0.05, 0.055, 0.045], b, matrix=q),
                tube([(0.1, -0.16, -0.06), (0.2, -0.12, 0.0), (0.27, -0.03, 0.1)], [0.04, 0.045, 0.035], b, matrix=q),
                tube([(0.05, -0.13, 0.1), (0.075, -0.17, -0.2), (0.07, -0.14, -0.5)], [0.07, 0.06, 0.045], b, matrix=q)]
    parts = [ball(0.24, b, t @ put(0, 0.02, 0.2), scale=(1.05, 0.7, 0.75)), ball(0.12, b, t @ put(0, -0.05, -0.2), scale=(0.95, 0.75, 2.4))] + sculpt.both(side)
    cuts = sculpt.both(lambda m: [ball(0.075, b, t @ m @ put(0.17, -0.17, 0.09), scale=(1.05, 1.4, 0.95)), ball(0.032, b, t @ m @ put(0.035, -0.18, -0.42), scale=(0.7, 1.5, 2.0))])
    sculpt.fuse(parts, 0.012, 3, cuts, [(0.014, 0.1), (0.006, 0.03)], 5000)
    for f in (-1, 1):
        tube([(0.18 * f, 0, 0.26), (0.36 * f, 0, 0.27), (0.54 * f, -0.01, 0.31), (0.7 * f, -0.03, 0.45), (0.76 * f, -0.05, 0.72)], [0.07, 0.066, 0.054, 0.036, 0.003], mat("HornBone", (0.2, 0.14, 0.09), 0.1, 0.4), 16, matrix=t)
    rock(0.45, mat("Sand", (0.4, 0.24, 0.11), 0, 1.0), put(0, 0.1, 0.0), 21, flat=0.35)


# ── Docks, ice, clockwork, caldera ───────────────────────────────────────────

def anchor():
    m = steel((0.1, 0.12, 0.13), 0.6)
    t = put(0, 0, 0.06) @ rx(-0.12) @ ry(0.14)
    tube([(0, 0, 0.1), (0, 0, 1.25)], [0.07, 0.055], m, 10, matrix=t)
    ring(0.12, 0.03, m, t @ put(0, 0, 1.38), steps=24)
    tube([(-0.32, 0, 1.08), (0.32, 0, 1.08)], [0.045, 0.045], m, 8, matrix=t)
    tube([(0.52 * math.sin(a / 10), 0, 0.52 - 0.5 * math.cos(a / 10)) for a in range(-12, 13, 2)], [0.02, 0.05, 0.06, 0.065, 0.07, 0.075, 0.08, 0.075, 0.07, 0.065, 0.06, 0.05, 0.02], m, 8, matrix=t)
    for f in (False, True):
        plate([(0.42, 0.18), (0.66, 0.34), (0.46, 0.5)], 0.12, m, 0.01, t if not f else t @ Matrix.Scale(-1, 4, (1, 0, 0)))
    for i in range(7):
        ring(0.075, 0.02, rust(), put(0.1 + 0.11 * i, -0.18 - 0.03 * i, 0.05 if i > 1 else 0.3 - 0.13 * i) @ (rx(math.pi / 2) if i % 2 else ry(0.6)), sides=5, steps=12)


def crate():
    w = wood((0.24, 0.13, 0.06))
    for m in (put(0, 0, 0.36), put(0.1, 0.05, 0.98) @ rz(0.35) @ Matrix.Scale(0.74, 4)):
        box((0.66, 0.66, 0.66), wood((0.15, 0.08, 0.04)), 0.0, m)
        for a in range(4):
            f = m @ rz(TAU * a / 4)
            for z in (-0.29, 0.29):
                box((0.72, 0.06, 0.14), w, 0.008, f @ put(0, -0.34, z))
            for x in (-0.29, 0.29):
                box((0.14, 0.06, 0.44), w, 0.008, f @ put(x, -0.34, 0))
            box((0.12, 0.04, 0.72), w, 0.0, f @ put(0, -0.335, 0) @ ry(0.72))


def bollard():
    m = steel((0.08, 0.1, 0.11), 0.6)
    lathe([(0, 0), (0.36, 0), (0.34, 0.08), (0.2, 0.14), (0.18, 0.55), (0.3, 0.66), (0.3, 0.76), (0.18, 0.84), (0, 0.86)], m, 24)
    rope = mat("Rope", (0.38, 0.27, 0.13), 0, 0.95)
    for i in range(4):
        lathe([(0.2, -0.04), (0.27, 0), (0.2, 0.04)], rope, 24, matrix=put(0, 0, 0.24 + 0.075 * i))
    tube([(0.2, -0.1, 0.25), (0.45, -0.25, 0.06), (0.65, -0.2, 0.03), (0.6, 0.05, 0.03), (0.4, 0.0, 0.03)], [0.035] * 5, rope, 7)


def icicles():
    crystals((0.35, 0.8, 1.0), "Ice")


def snowman():
    s = mat("Snow", (0.8, 0.86, 0.95), 0.0, 0.7)
    k = mat("Black", (0.02, 0.02, 0.02), 0, 0.6)
    for z, r in ((0.32, 0.4), (0.84, 0.29), (1.24, 0.21)):
        soft(ball(r, s, put(0, 0, z)), 0.045, 0.14, int(z * 5))
    lathe([(0, 0), (0.05, 0), (0, 0.3)], mat("Carrot", (0.9, 0.3, 0.03), 0, 0.6), 8, matrix=put(0, -0.19, 1.22) @ FACE_FRONT)
    for x in (-0.08, 0.08):
        ball(0.03, lit("CoalEye", (1.0, 0.25, 0.05), 1.2), put(x, -0.185, 1.31))
    lathe([(0, 0), (0.27, 0), (0.27, 0.03), (0.17, 0.04), (0.16, 0.28), (0, 0.28)], k, 20, matrix=put(0.02, 0, 1.4) @ ry(0.12))
    for f in (-1, 1):
        tube([(0.22 * f, 0, 0.9), (0.5 * f, -0.05, 1.05), (0.68 * f, -0.05, 1.22)], [0.025, 0.018, 0.008], wood(), 5)
    lathe([(0.2, 0), (0.25, 0.04), (0.2, 0.08)], mat("Scarf", (0.55, 0.02, 0.04), 0, 0.9), 20, matrix=put(0, 0, 1.03))


def brazier(colour=(1.0, 0.27, 0.0)):
    m = steel((0.08, 0.08, 0.09), 0.55)
    for a in range(3):
        tube([(0.12 * math.cos(TAU * a / 3 + 0.5), 0.12 * math.sin(TAU * a / 3 + 0.5), 0.55), (0.3 * math.cos(TAU * a / 3 + 0.5), 0.3 * math.sin(TAU * a / 3 + 0.5), 0)], [0.03, 0.03], m, 7)
    lathe([(0, 0.5), (0.16, 0.52), (0.36, 0.72), (0.4, 0.82), (0.36, 0.82), (0.3, 0.74), (0, 0.68)], m, 20)
    for i in range(9):   # coals
        a = i * 2.4
        sculpt.boulder(0.07, mat("CoalRock", (0.03, 0.025, 0.025), 0, 0.9, tuple(colour), 1.6, kind="stone"), put(0.03 * i * math.cos(a), 0.03 * i * math.sin(a), 0.74), i, faces=70)
    rivets(0.4, 0.8, 16, m)
    flame(0.74, 1.15, colour)


def bluebrazier():
    brazier((0.05, 0.38, 1.0))


def gear_shape(n, r, d):
    pts = []
    for i in range(n):
        a = TAU * i / n
        for da, rr in ((-0.32, r - d), (-0.2, r), (0.2, r), (0.32, r - d)):
            b = a + da * TAU / n
            pts.append((rr * math.sin(b), rr * math.cos(b)))
    return pts


def gears():
    b, c = gold(), mat("Copper", (0.6, 0.22, 0.09), 1.0, 0.35)
    box((0.9, 0.4, 0.16), steel((0.12, 0.1, 0.09)), 0.03, put(0, 0.1, 0.08))
    plate(gear_shape(14, 0.55, 0.09), 0.12, b, 0.01, put(0, 0, 0.75), "Wheel")
    lathe([(0, -0.1), (0.13, -0.1), (0.13, 0.1), (0, 0.1)], c, 16, False, put(0, 0, 0.75) @ FACE_FRONT, "Wheel")
    for i in range(5):
        lathe([(0, -0.07), (0.09, -0.07), (0.09, 0.07), (0, 0.07)], steel((0.05, 0.04, 0.04)), 12, False, put(0.29 * math.sin(TAU * i / 5), 0, 0.75 + 0.29 * math.cos(TAU * i / 5)) @ FACE_FRONT, "Wheel")
    PIVOTS["Wheel"] = (0, 0, 0.75)
    plate(gear_shape(9, 0.3, 0.07), 0.1, c, 0.01, put(0.62, 0.05, 1.18), "Fan")
    PIVOTS["Fan"] = (0.62, 0.05, 1.18)
    tube([(0.62, 0.15, 0.1), (0.62, 0.15, 1.18)], [0.04, 0.04], steel((0.12, 0.1, 0.09)), 8)


def clock():
    b = gold()
    w = wood((0.13, 0.05, 0.03))
    box((0.6, 0.4, 0.14), w, 0.02, put(0, 0, 0.07))
    box((0.44, 0.3, 0.9), w, 0.02, put(0, 0.02, 0.55))
    box((0.56, 0.38, 0.5), w, 0.03, put(0, 0, 1.2))
    gem([(-0.32, 0), (0.32, 0), (0, 0.24)], 0.36, w, (0, 0.05), put(0, 0, 1.45))
    lathe([(0, 0), (0.2, 0), (0.2, 0.02), (0, 0.02)], lit("Dial", (1.0, 0.85, 0.55), 0.6), 28, matrix=put(0, -0.19, 1.2) @ FACE_FRONT)
    ring(0.21, 0.022, b, put(0, -0.2, 1.2), steps=32)
    for a, l in ((0.5, 0.15), (-0.9, 0.1)):
        box((0.02, 0.01, l), steel((0.05, 0.04, 0.04)), 0, put(0, -0.222, 1.2) @ ry(a) @ put(0, 0, l / 2))
    box((0.3, 0.02, 0.62), mat("Black", (0.02, 0.02, 0.02), 0, 0.6), 0, put(0, -0.135, 0.57))
    tube([(0, -0.16, 0.88), (0, -0.16, 0.42)], [0.012, 0.012], b, 6, group="Swing")
    lathe([(0, -0.02), (0.08, -0.02), (0.08, 0.02), (0, 0.02)], b, 18, matrix=put(0, -0.16, 0.38) @ FACE_FRONT, group="Swing")
    PIVOTS["Swing"] = (0, -0.16, 0.88)


def bell():
    w = wood((0.13, 0.06, 0.035))
    for x in (-0.5, 0.5):
        box((0.12, 0.16, 1.35), w, 0.02, put(x, 0, 0.67))
        box((0.2, 0.6, 0.1), w, 0.02, put(x, 0, 0.05))
    box((1.25, 0.18, 0.14), w, 0.02, put(0, 0, 1.38))
    lathe([(0, 0.02), (0.06, 0.0), (0.16, -0.08), (0.2, -0.3), (0.25, -0.5), (0.35, -0.62), (0.32, -0.63), (0.2, -0.5), (0, -0.1)], gold(), 28, matrix=put(0, 0, 1.28), group="Swing")
    ball(0.07, steel((0.12, 0.1, 0.09)), put(0, 0, 0.64), "Swing")
    PIVOTS["Swing"] = (0, 0, 1.3)


def lavarock():
    m = mat("CrustRock", (0.06, 0.045, 0.045), 0.0, 0.85, (1.0, 0.16, 0.0), 1.4, kind="stone")
    hot = lit("Lava", (1.0, 0.2, 0.0), 1.2)
    rock(0.5, hot, put(0, 0, 0.32), 31, flat=0.9)
    for i in range(22):
        a, b = i * 2.4, math.acos(1 - 1.7 * (i + 0.5) / 22)
        p = Vector((math.sin(b) * math.cos(a), math.sin(b) * math.sin(a), math.cos(b) * 0.92)) * 0.43
        rock(0.19, m, put(p.x, p.y, p.z + 0.32), i + 40)
    rock(0.16, m, put(0.62, -0.2, 0.08), 71)


def obsidian():
    crystals((1.0, 0.16, 0.02), "Obsidian")


PROPS = {
    "lamp": lamp, "hydrant": hydrant, "bin": bin_, "barrel": barrel, "toxic": toxic, "tires": tires, "scrap": scrap,
    "watertower": watertower, "dish": dish, "aircon": aircon, "sandbags": sandbags, "tanktrap": tanktrap, "ammo": ammo,
    "ringpost": ringpost, "spotlight": spotlight, "telescope": telescope, "orrery": orrery, "crystals": crystals, "shards": shards,
    "tank": tank, "flasks": flasks, "chips": chips, "dice": dice, "slotmachine": slotmachine, "coffin": coffin, "candles": candles,
    "pillar": pillar, "tombstone": tombstone, "deadtree": deadtree, "lantern": lantern, "mushroom": mushroom, "mushroom2": mushroom2,
    "stump": stump, "stonelantern": stonelantern, "bonsai": bonsai, "bamboo": bamboo, "cactus": cactus, "cowskull": cowskull,
    "anchor": anchor, "crate": crate, "bollard": bollard, "icicles": icicles, "snowman": snowman, "bluebrazier": bluebrazier,
    "brazier": brazier, "gears": gears, "clock": clock, "bell": bell, "lavarock": lavarock, "obsidian": obsidian,
}

if __name__ == "__main__":
    build(PROPS, "prop_")
