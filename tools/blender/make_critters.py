# The arenas' animals (godot/scripts/duel/arena_critters.gd; which live where: godot/data/critters.json): rats, cats, birds, penguins, crabs... one file,
# assets/models/prop_critters.glb, a piece for each, life size in the game (or a bit over: they have to be seen), its front to -Z, its feet at 0.
#   blender --background --factory-startup --python tools/blender/make_critters.py -- [--preview <file.png>]
# Made as the turf map's boats are (inked.py). They move in critter3d.gdshader, by their parts (PART); what each turns about is an empty beside it,
# P_<name>_<part>.
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy                                  # noqa: E402
from mathutils import Matrix, Vector        # noqa: E402

from inked import model, save               # noqa: E402
from make_sets import RX, RY, RZ, T, TAU    # noqa: E402
from set_life import Bag, Glow, HALF        # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "assets", "models", "prop_critters.glb")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
BODY, HEAD, WING_L, WING_R, FOLDED, LEG_FL, LEG_FR, LEG_BL, LEG_BR, TAIL, KEY, FLIP_L, FLIP_R = range(13)
paint = lambda c: "Paint|0.2|" + c          # noqa: E731
D = lambda x, y, z: Matrix.Diagonal((x, y, z, 1))      # noqa: E731
INKY = paint("14121a")
pivots = {}


class Parts(dict):
    def __missing__(self, k):
        self[k] = Bag()
        return self[k]


def egg(b, m, at, size, n=10, turn=0.0):
    """A ball stretched to this size (half as wide, long and tall as it is), its nose up by turn."""
    b.ball(m, 0, 0, 0, 1.0, 1.0, n, T(*at) @ RX(turn) @ D(*size))


def slab(b, m, pts, thick, q):
    """A flat shape (x, y), this thick."""
    n = len(pts)
    v = [q @ Vector((x, y, z)) for z in (-thick / 2, thick / 2) for x, y in pts]
    b.add(m, v, [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)])


def eyes(b, at, apart, r, m=INKY, glint=True):
    for e in (-1, 1):
        b.ball(m, e * apart, at[0], at[1], r, 1, 6)
        if glint:
            b.ball(Glow("ffffff", 1.2), e * apart * 1.08, at[0] - r * 0.55, at[1] + r * 0.5, r * 0.38, 1, 4)


# ── Birds ────────────────────────────────────────────────────────────────────

def bird(b, r, name="", body="7c7e8c", breast=None, head=None, neck=None, wing="6c6e7c", tip="34343e", bars=None, beak="38343c", feet="c86058", k=1.0, long=1.0, bill=1.0, fluff=1.0):
    p = Parts()
    m, h = paint(body), paint(head or body)
    egg(p[BODY], m, (0, 0, 0.165), (0.078 * fluff, 0.135, 0.082 * fluff), 12, 0.25)
    if breast:
        egg(p[BODY], paint(breast), (0, -0.052, 0.155), (0.068 * fluff, 0.092, 0.074 * fluff), 10, 0.5)
    slab(p[TAIL], paint(tip), [(-0.028, 0), (0.028, 0), (0.048, 0.15 * long), (-0.048, 0.15 * long)], 0.014, T(0, 0.10, 0.145) @ RX(-0.10))
    p[HEAD].rod(paint(neck or head or body), (0, -0.085, 0.20), (0, -0.115, 0.275), 0.047 * fluff, 9, 0.036)
    p[HEAD].ball(h, 0, -0.122, 0.292, 0.047, 1, 10)
    p[HEAD].rod(paint(beak), (0, -0.155, 0.290), (0, -0.155 - 0.052 * bill, 0.280 - 0.010 * bill), 0.0155 * (0.7 + 0.3 * bill), 6, 0.003)
    eyes(p[HEAD], (-0.142, 0.303), 0.036, 0.0095)
    for e, part in ((-1, LEG_FL), (1, LEG_FR)):
        p[part].rod(paint(feet), (e * 0.035, 0.01, 0.10), (e * 0.035, 0.005, 0.006), 0.0075, 5)
        for a in (-0.55, 0.0, 0.55, math.pi):
            p[part].rod(paint(feet), (e * 0.035, 0.005, 0.007), (e * 0.035 + 0.036 * math.sin(a), 0.005 - 0.036 * math.cos(a), 0.005), 0.0055, 4)
    for e in (-1, 1):                                                       # folded, along its sides; and open, for when it flies
        q = T(e * 0.062 * fluff, 0.025, 0.178) @ RZ(e * 0.10) @ RY(e * 0.32) @ RX(-0.16)
        p[FOLDED].ball(paint(wing), 0, 0, 0, 1, 1, 10, q @ D(0.026, 0.128, 0.058))
        p[FOLDED].ball(paint(tip), 0, 0, 0, 1, 1, 8, q @ T(0, 0.105, -0.008) @ D(0.018, 0.078, 0.028))
        for i in range(2 if bars else 0):
            p[FOLDED].box(paint(bars), 0, 0.02 + 0.05 * i, -0.05, 0.056, 0.016, 0.09, q=q)
        part = WING_L if e < 0 else WING_R
        arm = [(0, -0.075), (0.15, -0.105), (0.17, 0.055), (0, 0.085)]
        hand = [(0.15, -0.105), (0.27, -0.075), (0.375 * long, 0.03), (0.30, 0.045), (0.235, 0.05), (0.17, 0.055)]
        for shape, c in ((arm, wing), (hand, tip if not bars else wing)):
            slab(p[part], paint(c), [(e * x, y) for x, y in shape][::int(e)], 0.012, T(e * 0.05, 0.0, 0.205))
        if bars:
            slab(p[part], paint(tip), [(e * x, y) for x, y in ((0.30, -0.045), (0.375, 0.03), (0.24, 0.05))][::int(e)], 0.015, T(e * 0.05, 0.0, 0.205))
    pivots[name] = {HEAD: (0, -0.06, 0.20), WING_L: (-0.05, 0, 0.205), WING_R: (0.05, 0, 0.205), FOLDED: (0, 0.02, 0.18), LEG_FL: (-0.035, 0.01, 0.10), LEG_FR: (0.035, 0.01, 0.10), TAIL: (0, 0.10, 0.145)}
    return p


def penguin(b, r, name=""):
    p = Parts()
    black, white, orange = paint("1c2230"), paint("f0f0ec"), paint("f0902c")
    p[BODY].spun(black, [(0.05, 0.03), (0.115, 0.07), (0.135, 0.17), (0.118, 0.29), (0.075, 0.37), (0.02, 0.41)], 14)
    p[BODY].ball(white, 0, 0, 0, 1, 1, 12, T(0, -0.050, 0.195) @ D(0.110, 0.103, 0.158))
    p[BODY].rod(black, (0, 0.10, 0.07), (0, 0.17, 0.035), 0.03, 6, 0.008)
    p[HEAD].ball(black, 0, -0.012, 0.418, 0.075, 1, 12)
    for e in (-1, 1):
        p[HEAD].ball(paint("f8d060"), e * 0.048, -0.030, 0.405, 0.034, 1.1, 8)
    p[HEAD].rod(orange, (0, -0.075, 0.415), (0, -0.142, 0.402), 0.020, 7, 0.004)
    eyes(p[HEAD], (-0.064, 0.440), 0.036, 0.0115)
    for e, part, leg in ((-1, FLIP_L, LEG_FL), (1, FLIP_R, LEG_FR)):
        p[part].ball(black, 0, 0, 0, 1, 1, 8, T(e * 0.138, 0.005, 0.235) @ RY(e * -0.30) @ D(0.014, 0.043, 0.112))
        p[leg].ball(orange, 0, 0, 0, 1, 1, 8, T(e * 0.052, -0.035, 0.015) @ D(0.036, 0.060, 0.016))
    pivots[name] = {HEAD: (0, 0, 0.36), FLIP_L: (-0.115, 0, 0.32), FLIP_R: (0.115, 0, 0.32), LEG_FL: (-0.05, 0, 0.07), LEG_FR: (0.05, 0, 0.07)}
    return p


# ── On four legs ─────────────────────────────────────────────────────────────

def four(p, m, x, y0, y1, high, r, foot=None, bent=0.0):
    """Its legs: how far apart, where the front and the back ones are, how high up they start, how thick. → what they turn about."""
    out = {}
    for part, e, y in ((LEG_FL, -1, y0), (LEG_FR, 1, y0), (LEG_BL, -1, y1), (LEG_BR, 1, y1)):
        knee = (e * x, y + bent * (1 if y > 0 else -0.4), high * 0.45)
        p[part].rod(m, (e * x * 0.9, y, high), knee, r * 1.25, 7, r)
        p[part].rod(foot or m, knee, (e * x, y, 0.012), r, 6, r * 0.75)
        p[part].ball(foot or m, e * x, y - r * 0.9, r * 0.6, r * 1.15, 0.62, 7)
        out[part] = (e * x * 0.9, y, high)
    return out


def tail(b, m, pts, r0, r1, n=6):
    for i, (a, c) in enumerate(zip(pts, pts[1:])):
        k = lambda j: r0 + (r1 - r0) * j / (len(pts) - 1)      # noqa: E731
        b.rod(m, a, c, k(i), n, k(i + 1))
        b.ball(m, *c, k(i + 1) * 1.01, 1, n)


def rat(b, r, name="", fur="54484a", skin="c08078", eye=INKY, key=None):
    p = Parts()
    m, s = paint(fur), paint(skin)
    egg(p[BODY], m, (0, 0.035, 0.068), (0.052, 0.110, 0.056), 12, -0.06)
    egg(p[BODY], m, (0, -0.055, 0.066), (0.041, 0.070, 0.044), 10)
    p[HEAD].rod(m, (0, -0.095, 0.074), (0, -0.190, 0.050), 0.036, 9, 0.010)
    p[HEAD].ball(m, 0, -0.100, 0.075, 0.0375, 1, 9)
    p[HEAD].ball(s, 0, -0.192, 0.051, 0.0105, 1, 6)
    for e in (-1, 1):
        p[HEAD].ball(s, 0, 0, 0, 1, 1, 8, T(e * 0.031, -0.090, 0.108) @ RZ(e * 0.5) @ D(0.021, 0.008, 0.023))
        for a in (-0.25, 0.1):
            p[HEAD].rod(paint("d8ccc8"), (e * 0.010, -0.175, 0.052), (e * 0.055, -0.180 + a * 0.05, 0.052 + a * 0.10), 0.0016, 3)
    eyes(p[HEAD], (-0.128, 0.086), 0.0225, 0.0085, eye, eye is INKY)
    at = four(p, s if not key else m, 0.036, -0.060, 0.085, 0.045, 0.0095)
    tail(p[TAIL], s, [(0, 0.135, 0.052), (0, 0.19, 0.030), (0, 0.25, 0.020), (0, 0.31, 0.018), (0, 0.37, 0.022)], 0.0115, 0.004)
    at.update({HEAD: (0, -0.085, 0.072), TAIL: (0, 0.13, 0.052)})
    if key:                                                                 # (clockwork: plates, rivets, and it's wound up from above)
        k = paint(key)
        for y in (-0.02, 0.055, 0.115):
            p[BODY].spun(k, [(0.0545, -0.004), (0.0585, 0.0), (0.0545, 0.004)], 14, T(0, y, 0.068) @ RX(HALF) @ D(0.92 if y < 0.1 else 0.72, 1.02 if y < 0.1 else 0.8, 1))
        p[KEY].rod(k, (0, 0.045, 0.115), (0, 0.045, 0.165), 0.007, 6)
        for e in (-1, 1):
            p[KEY].spun(k, [(0.013, -0.005), (0.026, -0.005), (0.026, 0.005), (0.013, 0.005)], 12, T(e * 0.026, 0.045, 0.178) @ RX(HALF))
        at[KEY] = (0, 0.045, 0.12)
    pivots[name] = at
    return p


def cat(b, r, name="", fur="d07c34", belly="f0e0cc", stripes="8c4818", eye=None, fox=False):
    p = Parts()
    m, w = paint(fur), paint(belly)
    egg(p[BODY], m, (0, 0.10, 0.245), (0.078, 0.145, 0.086), 12)
    egg(p[BODY], m, (0, -0.075, 0.255), (0.072, 0.115, 0.084), 12, 0.12)
    egg(p[BODY], w, (0, -0.045, 0.215), (0.050, 0.130, 0.058), 10)
    for i in range(5 if stripes else 0):
        y = -0.10 + 0.072 * i
        p[BODY].spun(paint(stripes), [(0.074, -0.0115), (0.0775, -0.006), (0.0775, 0.006), (0.074, 0.0115)], 14, T(0, y, 0.2505) @ RX(HALF) @ D(1.0, 1.10, 1))
    p[HEAD].rod(m, (0, -0.145, 0.285), (0, -0.195, 0.330), 0.058, 9, 0.05)
    p[HEAD].ball(m, 0, 0, 0, 1, 1, 12, T(0, -0.225, 0.352) @ D(0.070, 0.066, 0.060))
    if fox:
        p[HEAD].rod(m, (0, -0.265, 0.345), (0, -0.375, 0.322), 0.036, 8, 0.010)
        p[HEAD].rod(w, (0, -0.262, 0.330), (0, -0.362, 0.312), 0.030, 8, 0.008)
        p[HEAD].ball(INKY, 0, -0.378, 0.324, 0.012, 1, 6)
    else:
        p[HEAD].ball(w, 0, 0, 0, 1, 1, 9, T(0, -0.275, 0.333) @ D(0.034, 0.024, 0.022))
        p[HEAD].ball(paint("d88890"), 0, -0.298, 0.343, 0.0085, 1, 6)
        for e in (-1, 1):
            for a in (-0.012, 0.006):
                p[HEAD].rod(paint("f0ece8"), (e * 0.028, -0.285, 0.332), (e * 0.105, -0.272, 0.332 + a * 2.5), 0.0022, 3)
    for e in (-1, 1):                                                       # ears
        p[HEAD].rod(m, (e * 0.040, -0.215, 0.388), (e * 0.052, -0.213, 0.452 if not fox else 0.470), 0.030, 6, 0.003)
        p[HEAD].rod(paint("d8908c" if not fox else "302428"), (e * 0.040, -0.227, 0.390), (e * 0.051, -0.224, 0.436), 0.018, 5, 0.002)
    eyes(p[HEAD], (-0.279 if not fox else -0.272, 0.364), 0.030, 0.0135, eye or INKY, eye is None)
    at = four(p, m, 0.050, -0.125, 0.185, 0.215, 0.0205, w if not fox else paint("3c3034"), 0.022)
    if fox:                                                                  # (one long brush: in pieces, each has its own ink)
        egg(p[TAIL], m, (0, 0.390, 0.262), (0.056, 0.165, 0.052), 12, -0.10)
        p[TAIL].rod(w, (0, 0.500, 0.250), (0, 0.590, 0.238), 0.036, 9, 0.004)
        p[TAIL].rod(m, (0, 0.215, 0.285), (0, 0.300, 0.272), 0.026, 8, 0.040)
    else:
        tail(p[TAIL], m, [(0, 0.235, 0.285), (0, 0.30, 0.300), (0, 0.355, 0.340), (0, 0.385, 0.400), (0, 0.385, 0.465), (0, 0.360, 0.520)], 0.021, 0.013, 7)
        p[TAIL].ball(w if stripes else m, 0, 0.357, 0.528, 0.017, 1.2, 7)
    at.update({HEAD: (0, -0.165, 0.300), TAIL: (0, 0.235, 0.28)})
    pivots[name] = at
    return p


def hare(b, r, name="", fur="a88c6c", belly="ece0d0"):
    p = Parts()
    m, w = paint(fur), paint(belly)
    egg(p[BODY], m, (0, 0.055, 0.125), (0.082, 0.125, 0.098), 12, 0.18)
    egg(p[BODY], m, (0, -0.060, 0.125), (0.060, 0.080, 0.072), 10)
    p[HEAD].ball(m, 0, 0, 0, 1, 1, 12, T(0, -0.140, 0.208) @ D(0.050, 0.064, 0.052))
    p[HEAD].ball(w, 0, 0, 0, 1, 1, 8, T(0, -0.185, 0.190) @ D(0.030, 0.028, 0.024))
    p[HEAD].ball(paint("d88890"), 0, -0.213, 0.198, 0.008, 1, 5)
    eyes(p[HEAD], (-0.165, 0.222), 0.0405, 0.0125)
    for e in (-1, 1):
        q = T(e * 0.024, -0.105, 0.325) @ RY(e * 0.16) @ RX(-0.22)
        p[HEAD].ball(m, 0, 0, 0, 1, 1, 8, q @ D(0.0205, 0.0125, 0.092))
        p[HEAD].ball(paint("d8a098"), 0, 0, 0, 1, 1, 7, q @ T(0, -0.007, 0) @ D(0.013, 0.009, 0.074))
        p[LEG_BL if e < 0 else LEG_BR].ball(m, 0, 0, 0, 1, 1, 9, T(e * 0.066, 0.085, 0.080) @ D(0.030, 0.066, 0.068))
        p[LEG_BL if e < 0 else LEG_BR].ball(w, 0, 0, 0, 1, 1, 7, T(e * 0.066, 0.030, 0.014) @ D(0.021, 0.070, 0.015))
        p[LEG_FL if e < 0 else LEG_FR].rod(m, (e * 0.034, -0.085, 0.10), (e * 0.034, -0.100, 0.012), 0.018, 7, 0.014)
    p[TAIL].ball(w, 0, 0.175, 0.125, 0.036, 1, 8)
    pivots[name] = {HEAD: (0, -0.10, 0.18), TAIL: (0, 0.16, 0.12), LEG_FL: (-0.034, -0.085, 0.10), LEG_FR: (0.034, -0.085, 0.10), LEG_BL: (-0.066, 0.12, 0.10), LEG_BR: (0.066, 0.12, 0.10)}
    return p


def lizard(b, r, name="", skin="8c7c48", belly="d8c890", spots="4c4424", hot=None):
    p = Parts()
    m = paint(skin)
    dots = Glow(hot, 1.6) if hot else paint(spots)
    egg(p[BODY], m, (0, 0.0, 0.050), (0.044, 0.120, 0.034), 12)
    egg(p[BODY], paint(belly), (0, -0.01, 0.040), (0.036, 0.105, 0.026), 8)
    for i in range(6):
        p[BODY].ball(dots, (0.018 if i % 2 else -0.018), -0.085 + 0.034 * i, 0.0765 - 0.0012 * (i - 2.5) ** 2, 0.0125, 0.5, 6)
    p[HEAD].ball(m, 0, 0, 0, 1, 1, 10, T(0, -0.150, 0.060) @ D(0.036, 0.052, 0.026))
    eyes(p[HEAD], (-0.165, 0.078), 0.025, 0.0095, Glow(hot, 2.0) if hot else INKY, not hot)
    at = {HEAD: (0, -0.11, 0.055), TAIL: (0, 0.10, 0.050)}
    for part, e, y in ((LEG_FL, -1, -0.075), (LEG_FR, 1, -0.075), (LEG_BL, -1, 0.080), (LEG_BR, 1, 0.080)):
        p[part].rod(m, (e * 0.032, y, 0.048), (e * 0.088, y - 0.018, 0.050), 0.0130, 6, 0.010)
        p[part].rod(m, (e * 0.088, y - 0.018, 0.050), (e * 0.100, y - 0.040, 0.006), 0.010, 6, 0.007)
        for a in (-0.7, 0, 0.7):
            p[part].rod(m, (e * 0.100, y - 0.040, 0.006), (e * 0.100 + 0.028 * math.sin(a + e * 0.3), y - 0.040 - 0.028 * math.cos(a), 0.004), 0.004, 4)
        at[part] = (e * 0.032, y, 0.048)
    tail(p[TAIL], m, [(0, 0.100, 0.050), (0, 0.17, 0.036), (0, 0.24, 0.024), (0, 0.31, 0.016), (0, 0.39, 0.012)], 0.027, 0.004, 8)
    for i in range(3 if hot else 0):
        p[TAIL].ball(dots, 0, 0.15 + 0.055 * i, 0.062 - 0.013 * i, 0.010 - 0.001 * i, 0.6, 5)
    pivots[name] = at
    return p


def frog(b, r, name="", skin="58a040", belly="e0e0a0", spots="2c6028"):
    p = Parts()
    m = paint(skin)
    egg(p[BODY], m, (0, 0.010, 0.066), (0.066, 0.092, 0.046), 12, 0.35)
    egg(p[BODY], paint(belly), (0, -0.030, 0.052), (0.054, 0.062, 0.036), 9, 0.3)
    for x, y, z in ((0.024, 0.02, 0.104), (-0.028, 0.045, 0.094), (0.0, 0.072, 0.078)):
        p[BODY].ball(paint(spots), x, y, z, 0.014, 0.45, 6)
    p[HEAD].ball(m, 0, 0, 0, 1, 1, 11, T(0, -0.070, 0.092) @ D(0.056, 0.046, 0.034))
    for e in (-1, 1):
        p[HEAD].ball(m, e * 0.034, -0.066, 0.124, 0.0205, 1, 8)
        p[HEAD].ball(Glow("f0d040", 0.6), e * 0.040, -0.076, 0.128, 0.0145, 1, 7)
        p[HEAD].ball(INKY, e * 0.045, -0.084, 0.129, 0.0085, 1, 6)
        leg = LEG_BL if e < 0 else LEG_BR
        p[leg].rod(m, (e * 0.050, 0.075, 0.050), (e * 0.094, 0.000, 0.052), 0.022, 7, 0.016)
        p[leg].rod(m, (e * 0.094, 0.000, 0.052), (e * 0.088, 0.075, 0.012), 0.014, 6, 0.010)
        p[leg].ball(m, 0, 0, 0, 1, 1, 7, T(e * 0.092, 0.045, 0.008) @ D(0.020, 0.044, 0.008))
        p[LEG_FL if e < 0 else LEG_FR].rod(m, (e * 0.044, -0.050, 0.060), (e * 0.060, -0.078, 0.008), 0.012, 6, 0.009)
    pivots[name] = {HEAD: (0, -0.04, 0.08), LEG_BL: (-0.05, 0.075, 0.05), LEG_BR: (0.05, 0.075, 0.05), LEG_FL: (-0.044, -0.05, 0.06), LEG_FR: (0.044, -0.05, 0.06)}
    return p


def crab(b, r, name="", shell="b03820", belly="f0b080"):
    p = Parts()
    m = paint(shell)
    egg(p[BODY], m, (0, 0, 0.066), (0.104, 0.074, 0.036), 14)
    egg(p[BODY], paint(belly), (0, -0.004, 0.052), (0.092, 0.064, 0.026), 10)
    for x, y in ((-0.05, 0.01), (0.05, 0.01), (0, 0.035), (0, -0.02)):
        p[BODY].ball(paint("a03018"), x, y, 0.096 - abs(x) * 0.12, 0.012, 0.5, 6)
    for e in (-1, 1):
        p[BODY].rod(m, (e * 0.030, -0.062, 0.076), (e * 0.034, -0.078, 0.112), 0.006, 5)
        p[BODY].ball(INKY, e * 0.034, -0.079, 0.118, 0.0125, 1, 7)
        p[HEAD].rod(m, (e * 0.082, -0.045, 0.066), (e * 0.122, -0.105, 0.074), 0.013, 6, 0.016)      # its claws: they go up together
        p[HEAD].ball(m, 0, 0, 0, 1, 1, 9, T(e * 0.108, -0.142, 0.080) @ RZ(e * 0.35) @ D(0.027, 0.046, 0.022))
        for a in (-0.014, 0.014):
            p[HEAD].rod(m, (e * 0.100 + a, -0.172, 0.080), (e * 0.086 + a * 0.7, -0.222, 0.082), 0.011, 6, 0.003)
        for i, y in enumerate((-0.025, 0.012, 0.045)):
            part = ((LEG_FL, LEG_BL, LEG_FL) if e < 0 else (LEG_FR, LEG_BR, LEG_FR))[i]
            p[part].rod(m, (e * 0.085, y, 0.062), (e * 0.150, y * 1.5, 0.088), 0.0105, 6, 0.009)
            p[part].rod(m, (e * 0.150, y * 1.5, 0.088), (e * 0.192, y * 2.0, 0.004), 0.009, 6, 0.0025)
    pivots[name] = {HEAD: (0, -0.045, 0.066), LEG_FL: (-0.085, 0, 0.062), LEG_FR: (0.085, 0, 0.062), LEG_BL: (-0.085, 0, 0.062), LEG_BR: (0.085, 0, 0.062)}
    return p


# ── What only flies ──────────────────────────────────────────────────────────

def bat(b, r, name=""):
    p = Parts()
    m, w = paint("3c3048"), paint("5c4468")
    egg(p[BODY], m, (0, 0, 0), (0.040, 0.072, 0.040), 9)
    p[BODY].ball(m, 0, -0.080, 0.018, 0.034, 1, 9)
    eyes(p[BODY], (-0.106, 0.026), 0.014, 0.007, Glow("ff5030", 2.0), False)
    for e in (-1, 1):
        p[BODY].rod(m, (e * 0.018, -0.074, 0.042), (e * 0.030, -0.070, 0.092), 0.017, 5, 0.002)
        pts = [(0, -0.045), (0.12, -0.105), (0.215, -0.090), (0.355, 0.030), (0.285, 0.018), (0.235, 0.070), (0.165, 0.030), (0.105, 0.085), (0.05, 0.040), (0, 0.060)]
        part = WING_L if e < 0 else WING_R
        slab(p[part], w, [(e * x, y) for x, y in pts][::int(e)], 0.010, T(e * 0.02, 0, 0.012))
        for q in ((0.215, -0.090), (0.355, 0.030), (0.235, 0.070), (0.105, 0.085)):
            p[part].rod(m, (e * 0.13, -0.10, 0.014), (e * (q[0] + 0.02), q[1], 0.014), 0.0065, 4, 0.003)
    pivots[name] = {WING_L: (-0.02, 0, 0.012), WING_R: (0.02, 0, 0.012)}
    return p


def butterfly(b, r, name="", wing="f08c28", edge="281c20", spot="fff0c0", glow=0.0, moth=False):
    p = Parts()
    m = (lambda c: Glow(c, glow)) if glow else paint
    egg(p[BODY], paint("241c24" if not moth else "8c7860"), (0, 0, 0), (0.0085, 0.044, 0.0085), 7)
    for e in (-1, 1):
        p[BODY].line(paint("241c24"), [(e * 0.003, -0.040, 0.004), (e * 0.018, -0.070, 0.016), (e * 0.026, -0.088, 0.018)], 0.0018, 3)
        part = WING_L if e < 0 else WING_R
        fore = [(0, -0.018), (0.050, -0.076), (0.105, -0.092), (0.122, -0.060), (0.094, -0.004), (0.040, 0.012), (0, 0.006)] if not moth else [(0, -0.020), (0.060, -0.050), (0.118, -0.026), (0.108, 0.022), (0.05, 0.030), (0, 0.010)]
        hind = [(0, 0.004), (0.050, 0.008), (0.088, 0.030), (0.080, 0.070), (0.046, 0.088), (0.016, 0.050)]
        for shape in (fore, hind):
            slab(p[part], m(edge) if not glow else m(wing), [(e * x, y) for x, y in shape][::int(e)], 0.0040, Matrix())
            c = Vector((sum(x for x, _ in shape) / len(shape), sum(y for _, y in shape) / len(shape)))
            slab(p[part], m(wing) if not glow else m(spot), [(e * (c.x + (x - c.x) * 0.74), c.y + (y - c.y) * 0.74) for x, y in shape][::int(e)], 0.0056, Matrix())
        p[part].ball(m(spot), e * 0.083, -0.052 if not moth else 0.0, 0, 0.0105, 0.4, 6)
    pivots[name] = {WING_L: (0, 0, 0), WING_R: (0, 0, 0)}
    return p


bpy.ops.wm.read_factory_settings(use_empty=True)
SMALL = {"ink": 0.0085, "least": 0.026, "reach": 0.20, "open_": False, "apart": (WING_L, WING_R)}
ALL = [
    ("Pigeon", bird, 1.45, {"neck": "4c8070", "bars": "3c3c48"}),
    ("Dove", bird, 1.45, {"body": "c8c4c0", "neck": "a89cac", "wing": "a8a4a8", "tip": "68646c", "bars": "7c7880"}),
    ("Crow", bird, 1.75, {"body": "262a38", "wing": "303648", "tip": "1c2030", "beak": "1c1a20", "feet": "2c2a30", "bill": 1.5, "long": 1.1}),
    ("Gull", bird, 1.85, {"body": "f0f0ee", "wing": "a0a8b4", "tip": "2c3038", "beak": "f0b030", "feet": "f0a048", "bill": 1.5, "long": 1.3}),
    ("Robin", bird, 1.05, {"body": "b48c68", "breast": "f06828", "wing": "947254", "tip": "6c5644", "feet": "5c4438", "bill": 0.6, "long": 0.85, "fluff": 1.25}),
    ("Penguin", penguin, 1.15, {}),
    ("Rat", rat, 1.35, {}),
    ("LabRat", rat, 1.35, {"fur": "e0e4dc", "skin": "e8a8a8", "eye": Glow("60ff50", 2.4)}),
    ("Mouse", rat, 1.35, {"fur": "a87838", "skin": "e0b050", "eye": Glow("80f0ff", 2.2), "key": "e0b050"}),
    ("Cat", cat, 1.15, {}),
    ("BlackCat", cat, 1.15, {"fur": "2c2834", "belly": "2c2834", "stripes": None, "eye": Glow("d8f040", 1.8)}),
    ("Fox", cat, 1.25, {"fur": "f0f2f6", "belly": "ffffff", "stripes": None, "fox": True}),
    ("Hare", hare, 1.2, {}),
    ("SnowHare", hare, 1.2, {"fur": "e8ecf4", "belly": "ffffff"}),
    ("Lizard", lizard, 1.35, {}),
    ("Salamander", lizard, 1.5, {"skin": "2c2428", "belly": "5c2c1c", "hot": "ff7020"}),
    ("Frog", frog, 1.35, {}),
    ("Crab", crab, 1.25, {}),
    ("Bat", bat, 1.35, {}),
    ("Butterfly", butterfly, 1.35, {}),
    ("BlueWing", butterfly, 1.35, {"wing": "38a0f0", "spot": "c0f0ff"}),
    ("GlassWing", butterfly, 1.45, {"wing": "f050d8", "spot": "b8a0ff", "glow": 1.3}),
    ("Moth", butterfly, 1.1, {"wing": "d8c8a0", "edge": "9c8458", "spot": "6c5438", "moth": True}),
]
for i, (name, make, big, how) in enumerate(ALL):
    o = model(name, lambda b, r, _make=make, **q: _make(b, r, name, **q), 3 + i, big=big, **{**SMALL, "ink": SMALL["ink"] * (0.6 if make is butterfly else 1.0)}, **how)
    for part, (x, y, z) in pivots[name].items():
        e = bpy.data.objects.new("P_%s_%d" % (name, part), None)
        e.location = (-x * big, -y * big, z * big)                              # (as inked.model turns them)
        bpy.context.collection.objects.link(e)
save(OUT)
print("CRITTERS: %d of them, %d KB" % (len(ALL), os.path.getsize(OUT) // 1024), flush=True)
if "--preview" in ARGS:
    import bmesh
    for i, (name, *_) in enumerate(ALL):
        o = bpy.data.objects[name]
        o.location = ((i % 6) * 0.9 - 2.25, -(i // 6) * 0.95 + 1.4, 0)
        o.rotation_euler = (0, 0, 2.5)
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        t = m.node_tree
        c = t.nodes.new("ShaderNodeVertexColor")
        c.layer_name = "Color"
        e = t.nodes["Principled BSDF"]
        t.links.new(c.outputs[0], e.inputs["Base Color"])
        o.data.materials[0] = m
        kill = [f.index for f in o.data.polygons if abs(o.data.uv_layers["UVMap"].data[f.loop_start].uv[0] - 0.25) < 0.01]      # (no ink)
        b = bmesh.new()
        b.from_mesh(o.data)
        b.faces.ensure_lookup_table()
        bmesh.ops.delete(b, geom=[b.faces[k] for k in kill], context="FACES")
        b.to_mesh(o.data)
    s = bpy.context.scene
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    s.collection.objects.link(cam)
    cam.location = (0, -5.2, 5.2)
    cam.rotation_euler = (0.80, 0, 0)
    cam.data.lens = 42
    s.camera = cam
    sun = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN"))
    sun.data.energy = 3.5
    sun.rotation_euler = (0.6, 0.4, 0)
    s.collection.objects.link(sun)
    s.world = s.world or bpy.data.worlds.new("w")
    s.world.color = (0.35, 0.35, 0.40)
    s.render.engine = "BLENDER_WORKBENCH"
    s.display.shading.light = "STUDIO"
    s.display.shading.color_type = "VERTEX"
    s.display.shading.show_cavity = True
    s.render.resolution_x, s.render.resolution_y = 2000, 1300
    s.render.filepath = ARGS[ARGS.index("--preview") + 1]
    bpy.ops.render.render(write_still=True)
