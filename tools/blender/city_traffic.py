# What goes about in Story Mode's city by itself: cars, the train, boats, people out for a walk, a helicopter, an airship, gulls. None of it is in the
# city's pictures (render_city.py): each is filmed by itself, from all round (movers(): assets/city/city_movers.webp), and the game
# (godot/scripts/ui/city_view.gd) sends it along these ways, turned as it goes, behind whatever stands before it.
# The ways (ways()) are in godot/data/story_city.json, in metres, Blender's axes: the city's middle is 0, 0.
import json
import math
import os
import random

import bpy
import numpy as np
from mathutils import Matrix, Vector

import develop
import make_city as mc
import set_life as sl
from make_sets import Glow, RX, RY, RZ, S, T, TAU

MID = (mc.ROAD[0] + mc.ROAD[1] - 1.8) / 2           # the ring road's middle (the railway's over it)
SHORE = sum(mc.COAST) / 2
SEA = -1.6
P = lambda deg, r, z=0.0: (r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg)), z)      # noqa: E731


def arc(r, a, b, z=0.0, step=3.0):
    n = max(2, int(abs(b - a) / step))
    return [P(a + (b - a) * i / n, r, z) for i in range(n + 1)]


def street(deg, r0, r1, off, z=0.0):
    """Along one of the streets out to the shore, off to its right by so much (going from r0 to r1)."""
    u = Vector(P(deg, 1.0)) * (1 if r1 > r0 else -1)
    side = Vector((u.y, -u.x, 0)) * off
    return [tuple(Vector(P(deg, r)) + side + Vector((0, 0, z))) for r in (r0 + (r1 - r0) * i / 12 for i in range(13))]


def smooth(pts, round_, times=2):
    """The corners off."""
    p = [Vector(q) for q in pts]
    for _ in range(times):
        n, out = len(p), []
        for i in range(n if round_ else n - 1):
            a, b = p[i], p[(i + 1) % n]
            out += [a.lerp(b, 0.25), a.lerp(b, 0.75)]
        p = out if round_ else [p[0]] + out + [p[-1]]
    return p


def even(p, round_, step):
    """The same way in even steps, to a tenth of a metre."""
    q = p + [p[0]] if round_ else p
    far = np.concatenate([[0], np.cumsum([(b - a).length for a, b in zip(q, q[1:])])])
    n = max(2, int(round(far[-1] / step)))
    at = np.linspace(0, far[-1], n + 1)[:-1 if round_ else None]
    got = np.stack([np.interp(at, far, [v[k] for v in q]) for k in range(3)], -1)
    return [[round(float(c), 1) for c in v] for v in got]


def ways():
    """Everything that goes somewhere: what (KINDS), its way (round and round, or there and back / gone and come again), how many on it at once, how fast (m/s)."""
    out = []

    def way(what, pts, n, speed, step=5.0, round_=True, **more):
        out.append({"what": what, "way": even(smooth(pts, round_), round_, step), "round": round_, "n": n, "speed": speed, **more})
    cars = ["saloon", "saloon2", "hatch", "taxi", "saloon", "van", "hatch", "saloon2", "taxi", "lorry", "saloon", "bus", "hatch", "police"]
    # Up a street from the ring road, all along the shore (the harbour has no road), and back in down another; and the other way
    way(cars, street(-60, 58, 124, 1.0) + arc(SHORE + 1.3, -56, 236) + street(240, 124, 58, 1.0) + arc(MID + 1.9, 246, 294), 24, 8.5, lamps=1)
    way(cars[5:] + cars[:5], street(240, 58, 121, 1.0) + arc(SHORE - 1.3, 236, -56) + street(-60, 121, 58, 1.0) + arc(MID - 2.0, 294, 246), 22, 8.0, lamps=1)
    way(cars[3:] + cars[:3], arc(MID + 1.9, 0, 357), 7, 8.5, lamps=1)
    way(cars[8:] + cars[:8], arc(MID - 2.0, 357, 0), 6, 8.0, lamps=1)
    out.append({"what": "train", "r": MID, "z": 9.9, "n": 5, "long": 9.2, "tall": 2.6, "wide": 2.7, "speed": 11.0})
    # People, on the pavements by the shore, on the piers and in the squares of the old town
    folk = ["walker%d" % i for i in range(WALKERS)]
    for r, n in ((mc.COAST[0] - 1.1, 26), (mc.COAST[1] + 2.4, 30), (mc.RIM - 4.3, 26), (mc.RIM - 3.4, 24)):
        way(folk, arc(r, -57, 237, 0.2), n, 1.25, 6.0, False, both=1)
    for x in (-20, 0, 20):                                            # (the piers: the harbour's at 270 degrees)
        q = RZ(-math.pi)
        way(folk, [tuple(q @ Vector((x + e, mc.MIDDLE + y, 0.25))) for e, y in ((-0.6, 0), (-0.6, 12), (0.5, 24), (0.4, 35))], 5, 1.1, 4.0, False, both=1)
    for deg in range(0, 360, 60):                                     # (beside the streets out to the shore)
        way(folk, street(deg, 60, 122, 4.8, 0.2), 6, 1.25, 6.0, False, both=1)
        way(folk, street(deg, 122, 60, 4.8, 0.2), 6, 1.2, 6.0, False, both=1)
    # Boats: in from the far shore, past the city, and out again
    way(["cruiser", "cruiser2"], [P(*q, SEA) for q in ((198, 700), (206, 420), (222, 240), (240, 186), (262, 176), (285, 176), (308, 184), (328, 206), (339, 300), (344, 460), (346, 700))], 5, 7.5, 8.0, False)
    way(["barge", "cruiser2", "barge"], [P(*q, SEA) for q in ((186, 700), (180, 420), (166, 250), (145, 192), (118, 182), (90, 180), (60, 184), (36, 204), (24, 290), (18, 440), (15, 700))], 5, 4.6, 8.0, False)
    way(["party", "cruiser"], [P(*q, SEA) for q in ((12, 720), (22, 460), (45, 340), (90, 300), (140, 290), (180, 300), (215, 320), (250, 330), (290, 330), (320, 350), (342, 470), (349, 720))], 7, 6.0, 10.0, False)
    # Overhead: a helicopter going round looking for somebody, and an airship
    way(["heli"], [P(*q) for q in ((30, 96, 52), (60, 60, 66), (120, 88, 58), (170, 104, 50), (215, 80, 60), (262, 116, 46), (300, 98, 56), (340, 66, 70))], 1, 15.0, 6.0, light="e8f4ff")
    way(["blimp"], [P(*q) for q in ((0, 150, 74), (60, 190, 80), (120, 170, 74), (180, 205, 82), (240, 165, 72), (300, 60, 84))], 1, 3.6, 10.0)
    return out


def gulls():
    """Flocks: round where, how wide, how many."""
    at = lambda d, x, y, z: tuple(RZ(-TAU * mc.ORDER.index(d) / 6) @ T(0, mc.MIDDLE, 0) @ Vector((x, y, z)))       # noqa: E731
    return [{"at": [round(c, 1) for c in at("pirates", x, y, z)], "r": r, "n": n} for x, y, z, r, n in ((-6, 26, 17, 17, 9), (-34, 20, 27, 12, 6), (22, 44, 10, 20, 7))] + \
           [{"at": [round(c, 1) for c in P(*q)], "r": r, "n": n} for q, r, n in (((330, 158, 14), 18, 7), ((205, 160, 15), 20, 7), ((90, 158, 14), 18, 6), ((150, 156, 16), 16, 5), ((30, 160, 15), 18, 6))]


# ── What it all looks like ───────────────────────────────────────────────────
# Each: how it's made (its nose to -Y), how sharp (pixels a metre), from how many sides, from how high up (degrees), how many steps (people)

WALKERS = 8
STEPS = 6


def wake(b, half, back, long_):
    foam = "Glow|7fa4bc|0.3"
    for e in (-1, 1):
        b.sheet(foam, [[(e * (half * 0.75 + (half * 0.75 + 0.28 * t * long_) * t - w * (1 - t)), back + t * long_, 0.05) for w in (0.55, 0.0)] for t in (0, 0.2, 0.45, 0.7, 1.0)])
    b.sheet(foam, [[(e * half * 0.5 * (1 - t), back + t * long_ * 0.5, 0.05) for e in (-1, 1)] for t in (0, 0.4, 1.0)])


def boat(make, half, back, long_):
    def of(b, r):
        make(b, r)
        wake(b, half, back, long_)
    return of


def car(sort, tint=None):
    return lambda b, r: sl.car(b, r, sort, True, tint)


def walker(i, step):
    sort = ("folk", "smart", "folk", "warm", "folk", "worker", "robe", "smart")[i % 8]
    return lambda b, r: sl.person(b, r, sort, 0.27 * math.sin(TAU * step / STEPS))


def blimp(b, r):
    """An airship with its lights on: its nose to -Y."""
    skin, stripe = "S|canvas|c8c4d0", "S|canvas|b03048"
    prof = [(0, -15.0), (1.3, -14.4), (2.6, -12.6), (3.7, -9.6), (4.3, -5.4), (4.4, -1.0), (4.1, 3.6), (3.3, 8.2), (2.1, 12.0), (0.9, 14.6), (0, 15.2)]
    lie = T(0, 0, 0) @ RX(-math.pi / 2)
    b.spun(skin, prof, 28, lie)
    for i in range(0, 28, 4):
        a = TAU * i / 28
        b.line(stripe, [tuple(lie @ Vector((1.012 * q * math.cos(a), 1.012 * q * math.sin(a), z))) for q, z in prof[1:-1]], 0.16, 4)
    for a in (0, math.pi / 2, math.pi, -math.pi / 2):
        b.box(stripe, 0, 12.6, 0.7, 0.22, 4.4, 3.6, (1.0, 0.55), RY(a))
    b.box("S|plates|5a5864", 0, -1.0, -6.0, 1.9, 6.4, 1.5, (1.05, 1.04))
    b.box("Glow|ffd890|1.8", 0, -1.0, -5.45, 1.98, 5.8, 0.55)
    for e in (-1, 1):
        b.box("Glow|ffb84a|1.7", e * 4.44, -2.0, -1.2, 0.12, 9.0, 2.2)
        for y in (-5.2, -3.6, -2.0, -0.4, 1.2):                         # (lozenges on its lit boards: no words)
            b.box("S|canvas|40202c", e * 4.52, y, -0.6, 0.06, 0.9, 1.0)
        b.spun("S|plates|3c3a44", [(0.45, -0.9), (0.5, 0.4), (0.2, 0.9)], 9, T(e * 2.0, 1.6, -5.2) @ RX(math.pi / 2))
    b.ball("Glow|ff3020|4", 0, 0, -6.4, 0.25, 1, 6)
    b.ball("Glow|ff3020|4", 0, 15.4, 0, 0.25, 1, 6)


def carriage(b, r):
    """One of the train's, straight: its side and its roof are wrapped round the bend by the game."""
    b.box("S|plates|8c949c", 0, 0, 0, 2.7, 9.2, 0.9)
    b.box("Glow|ffe6b0|1.5", 0, 0, 0.9, 2.62, 8.9, 1.1)
    for e in (-1, 1):
        for j in range(8):
            b.box("S|plates|7c848c", e * 1.31, -4.35 + j * 1.243, 0.9, 0.1, 0.34, 1.1)
        for y in (-2.3, 2.3):
            b.box("S|plates|a03040", e * 1.36, y, 0.1, 0.06, 1.1, 1.95)
            b.box("Glow|fff0c8|1.2", e * 1.40, y, 1.1, 0.06, 0.7, 0.75)
    b.box("S|plates|8c949c", 0, 0, 2.0, 2.7, 9.2, 0.6, (0.94, 1.0))
    b.box("S|plates|a03040", 0, 0, 0.45, 2.76, 9.2, 0.22)
    for y in (-2.6, 0.4, 3.0):
        b.box("S|plates|5c646c", 0, y, 2.6, 1.3, 1.5, 0.22)


def helicopter(b, r):
    """Its nose to -Y, its lamp under it; without its blades: the game turns them, over (0, 0, ROTOR)."""
    skin, trim = "Paint|0.05|34506c", "Paint|0.05|e0a030"
    lie = T(0, 0, 1.55) @ RX(-math.pi / 2)
    b.spun(skin, [(0, -2.9), (0.55, -2.75), (1.0, -2.2), (1.25, -1.2), (1.3, 0.0), (1.15, 1.1), (0.75, 1.9), (0.34, 2.5), (0.26, 4.2), (0.16, 6.4), (0, 6.5)], 18, lie, squash=(1.0, 1.08))
    b.spun("Glass|0c1016", [(0, -2.98), (0.58, -2.80), (1.03, -2.22), (1.27, -1.35), (1.28, -1.0)], 18, T(0, 0, 1.72) @ RX(-math.pi / 2), squash=(0.97, 1.0))
    for e in (-1, 1):
        b.box("Glow|ffe0a8|1.1", e * 1.24, 0.15, 1.45, 0.12, 0.9, 0.62)
        b.box(trim, e * 1.22, 0.6, 1.12, 0.12, 2.6, 0.14)
        b.rod(sl.DARK, (e * 1.15, -2.0, 0.08), (e * 1.15, 1.7, 0.08), 0.08, 6)
        for y in (-1.1, 0.9):
            b.rod(sl.DARK, (e * 1.15, y, 0.1), (e * 0.7, y, 0.7), 0.06, 5)
    b.box(skin, 0, 0.1, 2.75, 0.9, 1.9, 0.5, (0.7, 0.75))
    b.rod(sl.STEEL, (0, 0, 3.1), (0, 0, ROTOR), 0.11, 6)
    b.box(trim, 0, 6.1, 1.6, 0.14, 0.9, 1.7, (1.0, 0.6), shift=(0, 0.35))
    b.box(skin, 0, 5.4, 1.55, 2.0, 0.55, 0.1)
    b.ball("Glow|ff2020|5", 0, 6.7, 3.35, 0.16, 1, 6)
    b.ball("Glow|f4faff|6", 0, -1.7, 0.42, 0.22, 1, 8)


ROTOR = 3.55


KINDS = {
    "saloon": (car("saloon", "8c3038"), 26, 24, (13, 26)), "saloon2": (car("saloon", "3c5484"), 26, 24, (13, 26)), "hatch": (car("hatch", "b4b4bc"), 26, 24, (13, 26)),
    "taxi": (car("taxi"), 26, 24, (13, 26)), "police": (car("police"), 26, 24, (13, 26)), "van": (car("van", "3c6c58"), 26, 24, (13, 26)), "lorry": (sl.lorry, 20, 24, (13, 26)), "bus": (sl.bus, 20, 24, (13, 26)),
    "cruiser": (boat(sl.cruiser, 1.5, 3.6, 9.0), 12, 24, (15,)), "cruiser2": (boat(lambda b, r: sl.cruiser(b, random.Random(9)), 1.5, 3.6, 9.0), 12, 24, (15,)),
    "barge": (boat(sl.barge, 2.0, 8.2, 8.0), 11, 24, (15,)), "party": (boat(sl.party, 1.9, 5.8, 9.0), 12, 24, (15,)),
    "heli": (helicopter, 20, 24, (4,)), "blimp": (blimp, 10, 24, (0,)),
}
SCALE = {"cruiser": 1.35, "cruiser2": 1.35, "barge": 1.15, "party": 1.25}          # (big enough to see)


def movers(out, quick, dress):
    """Everything in KINDS, and the walkers, from all round, on one sheet: city_movers.webp and what's where on it. dress: paints it all."""
    sc, r = bpy.context.scene, bpy.context.scene.render
    c = bpy.data.cameras.new("turn")
    c.type, c.sensor_fit, c.clip_end = "ORTHO", "VERTICAL", 1000
    eye = bpy.data.objects.new("turn", c)
    bpy.context.collection.objects.link(eye)
    sc.camera = eye
    r.film_transparent = True
    r.use_border = False
    sc.cycles.samples = 24 if quick else 64
    look = {**LOOK, "edge": 0.0, "haze": (0, 0, 0), "thick": 0.0}
    f_, sheet, kinds = os.path.join(out, "mover.exr"), [], {}

    def made(make, name):
        d, b = mc.District("town", Matrix.Identity(4), 1), sl.Bag()
        make(b, random.Random(sum(ord(ch) for ch in name)))
        b.pour(d)
        return d.objects()[0]

    def show(objs, on):
        for o in objs:
            o.hide_render = not on

    def shots(asked, high, ppm, k=1.0):
        """All of them ([(objects, turned)]) side by side in one picture, far enough apart to leave each other's light alone. -> for each the piece, and where the
        ground under its middle is in it"""
        up = math.radians(high)
        back = Vector((0, -math.cos(up), math.sin(up)))
        look_ = (-back).to_track_quat("-Z", "Y").to_matrix().to_4x4()
        flat, copies, at = look_.inverted(), [], []
        x = y = tall = wide = 0.0
        for objs, turn in asked:
            m = RZ(turn) @ Matrix.Scale(k, 4)
            v = np.array([tuple(flat @ (m @ Vector(p))) for o in objs for p in o.bound_box])
            lo, hi = v[:, :2].min(0) - 6 / ppm, v[:, :2].max(0) + 6 / ppm
            size = hi - lo
            if x > 0 and (x + size[0]) * ppm > 4000:
                x, y, tall = 0.0, y + tall, 0.0
            at.append((x, y, *size, lo, hi))
            for o in objs:
                q = o.copy()
                q.hide_render = False
                q.matrix_world = look_ @ T(x - lo[0], y - lo[1], 0) @ flat @ m
                bpy.context.collection.objects.link(q)
                copies.append(q)
            x, tall = x + size[0] * 1.3, max(tall, size[1] * 1.3)
            wide = max(wide, x)
        high_ = y + tall
        w, h = int(math.ceil(wide * ppm)), int(math.ceil(high_ * ppm))
        eye.matrix_world = Matrix.Translation(back * 200) @ look_ @ T(w / ppm / 2, h / ppm / 2, 0)
        c.ortho_scale = h / ppm if w <= h else w / ppm
        c.sensor_fit = "VERTICAL" if w <= h else "HORIZONTAL"
        r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath = w, h, 100, f_
        bpy.ops.render.render(write_still=True)
        whole, out_ = develop.read(f_), []
        for q in copies:
            bpy.data.objects.remove(q)
        for x, y, sx, sy, lo, hi in at:
            x0, y1 = int(round(x * ppm)), h - int(round(y * ppm))
            x1, y0 = min(w, x0 + int(math.ceil(sx * ppm))), max(0, y1 - int(math.ceil(sy * ppm)))
            a = {n: v[y0:y1, x0:x1].copy() if isinstance(v, np.ndarray) else v for n, v in whole.items() if n != "Eye"}
            mine = (a["alpha"] > 0.5).astype(np.float32)
            a["Depth"] = np.where(mine > 0.5, a["Depth"], 400.0)
            a["Part"] = (2304 - (x1 - x0) // 2, 1080 - (y1 - y0) // 2, 4608, 2160)
            p = develop.develop(a, look, 0.95)
            edge = develop.ease(develop.blur(a["alpha"], 0.9), 0.10, 0.55)
            out_.append((np.concatenate([p, edge[..., None]], -1).astype(np.float32), (-lo[0] * ppm, hi[1] * ppm)))
        return out_

    def keep(name, ppm, highs, sides, steps, frames):
        kinds[name] = {"ppm": round(ppm, 3), "high": list(highs), "sides": sides, "steps": steps, "first": len(sheet)}
        sheet.extend(frames)

    things = {name: made(q[0], name) for name, q in KINDS.items()}
    folk = [[made(walker(i, s), "walker%d" % i) for s in range(STEPS)] for i in range(2 if quick else WALKERS)]
    train = made(carriage, "carriage")
    lamp = bpy.data.lights.new("street", "SUN")                           # (the street's own light, on the side that's seen)
    lamp.energy, lamp.color, lamp.angle = 1.5, (1.0, 0.66, 0.38), 0.6
    o = bpy.data.objects.new("street", lamp)
    o.matrix_world = Vector((-0.5, -0.75, 0.62)).to_track_quat("Z", "Y").to_matrix().to_4x4()
    bpy.context.collection.objects.link(o)
    dress()
    for q in [*things.values(), train, *(p for w in folk for p in w)]:
        show(q, False)
    for name, (_, ppm, sides, highs) in KINDS.items():
        n = 8 if quick else sides
        keep(name, ppm, highs, n, 1, [p for h in highs for p in shots([(things[name], TAU * i / n) for i in range(n)], h, ppm, SCALE.get(name, 1.0))])
        print("  %s" % name, flush=True)
    for i, poses in enumerate(folk):
        keep("walker%d" % i, 30, (18,), 8, STEPS, shots([(q, TAU * side / 8) for side in range(8) for q in poses], 18, 30, 1.15))
    for name, turn, high in (("side", math.pi / 2, 0), ("roof", math.pi / 2, 90)):
        a = shots([(train, turn)], high, 28)[0][0]
        keep("carriage_" + name, 28, (high,), 1, 1, [(a[6:-6, 6:-6], (0, 0))])
    os.remove(f_)
    # On the sheet: shelves, the tallest first
    wide, x, y, tall, where, room = 4096, 4, 4, 0, {}, 8                 # (room between them: the game shows them far smaller)
    for i in sorted(range(len(sheet)), key=lambda j: -sheet[j][0].shape[0]):
        h, w = sheet[i][0].shape[:2]
        if x + w + 4 > wide:
            x, y, tall = 4, y + tall + room, 0
        where[i] = (x, y)
        x, tall = x + w + room, max(tall, h)
    a = np.zeros(((y + tall + 8) // 4 * 4, wide, 4), np.float32)
    frames = []
    for i, (c_, foot) in enumerate(sheet):
        x, y = where[i]
        a[y:y + c_.shape[0], x:x + c_.shape[1]] = c_
        frames.append([x, y, c_.shape[1], c_.shape[0], round(foot[0], 1), round(foot[1], 1)])
    develop.write(os.path.join(out, "city_movers.webp"), a, 92)
    print("  movers: %d pictures, %d x %d, %d KB" % (len(sheet), a.shape[1], a.shape[0], os.path.getsize(os.path.join(out, "city_movers.webp")) // 1024), flush=True)
    r.film_transparent = False
    return {"sheet": [a.shape[1], a.shape[0]], "kinds": kinds, "frames": frames}


LOOK = {}                       # (render_city.py's)


if __name__ == "__main__":
    print(json.dumps([{**w, "way": len(w.get("way", []))} for w in ways()], indent=1))
