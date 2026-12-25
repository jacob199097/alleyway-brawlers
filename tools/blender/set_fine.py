# The last layer of a filmed place: what you only notice when you look. fine(set, name, ray) is run on a finished set by whatever
# films it (render_arena.py, render_turf.py, render_city.py, render_rooms.py). The camera never moves, so what it sees is known:
# rays through the picture say where there's floor, wall and ledge, how much room there is and what it's made of, and each place's
# own small things (its function under "Each place", below) are put exactly there: against the walls where rubbish gathers, along
# the brickwork, on top of what's been left lying. Nothing goes where the cards lie.
# The things themselves (THINGS: a boot, a rat, a toolbox) are drawn in their own space, standing on z = 0, their front to -Y;
# what hangs on a wall has the wall behind it (+Y).
import math

import bmesh
import bpy
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

import set_cards as sc
from make_sets import Glow, RX, RY, RZ, S, T, TAU, paint
from set_dress import HALF, bottle, grid, slab, text

FINE = {}
CARDS = (0.0, 1.0, 4.9, 4.3)                  # what the cards cover (render_arena.py TABLE)


def own(fn):
    FINE[fn.__name__.rstrip("_")] = fn
    return fn


# ── What the camera sees ─────────────────────────────────────────────────────

class Hit:
    __slots__ = ("p", "n", "m", "far", "u", "v")

    def __init__(self, p, n, m, far, u, v):
        self.p, self.n, self.m, self.far, self.u, self.v = p, n, m, far, u, v


class Seen:
    def __init__(self, s, ray, cards=CARDS, rays=26000, keep=None):
        """ray(u, v): where the camera is, and which way that point of the picture is from it (u, v: 0..1 from the top left)."""
        self.s, self.r, self.cards = s, s.r, cards
        at, faces, mats, still = [], [], [], []
        for bms, where, fixed in [(s.bm, None, True)] + [(m[3], None if m[0] == "table" else m[2], m[0] == "table") for m in s.movers if m[0] not in ("roof", "flame", "wisp")]:
            for name, bm in bms.items():
                k = len(at)
                bm.verts.index_update()
                at += [v.co.copy() for v in bm.verts] if where is None else [where @ v.co for v in bm.verts]
                f = [[v.index + k for v in f.verts] for f in bm.faces]
                faces += f
                mats += [name] * len(f)
                still += [fixed] * len(f)
        self.tree, self.mats = BVHTree.FromPolygons(at, faces), mats
        self.hits = []
        for _ in range(rays):
            u, v = self.r.random(), self.r.random()
            o, d = ray(u, v)
            p, n, i, far = self.tree.ray_cast(o, d)
            if p is None or not still[i] or far > 60 or mats[i].split("|")[0] not in ("S", "Paint", "Sky", "Pane"):
                continue
            if n.dot(d) > 0:
                n = -n
            self.hits.append(Hit(p, n, mats[i], far, u, v))
        self.taken, self.made = {}, 0
        for m in s.marks:
            self.take(Vector((m[1], m[2], 0.2)), 0.5 * m[4])
        for x, y, r in keep or ():
            self.take(Vector((x, y, 0.2)), r)

    def on_cards(self, p, k=1.0):
        x, y, a, b = self.cards
        return math.hypot((p.x - x) / a, (p.y - y) / b) < k

    def take(self, p, r):
        self.taken.setdefault((int(p.x // 1), int(p.y // 1)), []).append((p.copy(), r))

    def free(self, p, r):
        x, y = int(p.x // 1), int(p.y // 1)
        return all((q - p).length > r + w for i in (-1, 0, 1) for j in (-1, 0, 1) for q, w in self.taken.get((x + i, y + j), ()))

    def room(self, h, r):
        """Is there nothing in the way of something this big standing there?"""
        near = self.tree.find_nearest(h.p + h.n * r * 1.15)
        return near[0] is None or near[3] > r * 0.86

    def held(self, h, r, face):
        """Is there wall behind all of it (floor under all of it)?"""
        a = h.n.orthogonal().normalized() if abs(h.n.z) > 0.9 else Vector((-h.n.y, h.n.x, 0)).normalized()
        b = h.n.cross(a)
        for d in (a, -a, b, -b):
            hit = self.tree.ray_cast(h.p + d * r * 0.72 + h.n * 0.2, -h.n, 0.4)
            if hit[0] is None or abs((hit[0] - h.p).dot(h.n)) > (0.035 if face == "side" else 0.07 + r * 0.15):
                return False
        return True

    def nook(self, h, reach=0.6):
        """How shut in it is (0: out in the open)."""
        o, k = h.p + h.n * 0.07, 0
        for i in range(8):
            a = TAU * i / 8
            if self.tree.ray_cast(o, Vector((math.cos(a), math.sin(a), 0.12)), reach)[0] is not None:
                k += 1
        return k / 8

    def pick(self, face="up", on=None, z=None, where=None, near=None):
        """The places of a kind, in any order. face: up, side, slope, any. on: words its material has one of. z: from, to. near: how far out from the cards."""
        out = []
        for h in self.hits:
            up = h.n.z
            if not (face == "any" or face == "up" and up > 0.93 or face == "side" and abs(up) < 0.25 or face == "slope" and 0.35 < up <= 0.93 or face == "ledge" and up > 0.93 and h.p.z > 0.25):
                continue
            if on and not any(w in h.m for w in on) or z and not z[0] <= h.p.z <= z[1] or where and not where(h.p):
                continue
            if near and self.cards and not (not self.on_cards(h.p, near[0]) and self.on_cards(h.p, near[1])):
                continue
            out.append(h)
        self.r.shuffle(out)
        return out

    def put(self, n, r, make, face="up", on=None, z=None, where=None, near=None, nook=None, off=1.06, lean=True):
        """n of them, each with this much room, wherever there is some. make(s, q), or a list of those. -> how many"""
        if face == "up" and z is None:
            z = (-0.6, 0.16)
        k, tries = 0, 0
        for h in self.pick(face, on, z, where, near):
            if k >= n or tries > n * 60:
                break
            if self.cards and self.on_cards(h.p, off) and h.p.z < 2.4:
                continue
            tries += 1
            if not self.free(h.p, r) or face != "any" and not self.held(h, r, face) or nook is not None and self.nook(h) < nook or r > 0.05 and not self.room(h, r):
                continue
            self.take(h.p, r)
            (self.r.choice(make) if isinstance(make, (list, tuple)) else make)(self.s, self.stand(h, face))
            k += 1
        self.made += k
        return k

    def stand(self, h, face):
        """Where a thing's own space goes: on the floor any way round, on a wall its back to it."""
        if face == "side":
            return T(*h.p) @ RZ(math.atan2(h.n.x, -h.n.y))
        if face in ("slope", "any"):
            return T(*h.p) @ h.n.to_track_quat("Z", "Y").to_matrix().to_4x4() @ RZ(self.r.uniform(0, TAU))
        return T(*h.p) @ RZ(self.r.uniform(0, TAU))

    def runs(self, n, m, r=0.018, on=None, long=(0.8, 3.2), up=0.4, clips=None, z=None, sag=0.0, off=0.03, bends=1):
        """Pipes and wires along the walls: up or across, each lying on the wall all the way. up: how many of them go up."""
        k = 0
        for h in self.pick("side", on, z):
            if k >= n:
                break
            if not self.cards:                                               # (a room: a real wall, not the side of a beam)
                low = self.tree.ray_cast(h.p + Vector((0, 0, -0.7)) + h.n * 0.25, -h.n, 0.42)
                if low[0] is None or abs((low[0] - h.p).dot(h.n)) > 0.05:
                    continue
            along = Vector((0, 0, 1)) if self.r.random() < up else Vector((-h.n.y, h.n.x, 0)).normalized()
            pts = [h.p + h.n * off]
            for b in range(bends):
                l, step, p = self.r.uniform(*long), 0.12, pts[-1]
                way = along if b % 2 == 0 else (Vector((0, 0, 1)) if along.z < 0.5 else Vector((-h.n.y, h.n.x, 0)).normalized())
                way = way * self.r.choice((-1, 1))
                got = 0.0
                while got < l:
                    q = p + way * (got + step)
                    hit = self.tree.ray_cast(q + h.n * 0.25, -h.n, 0.42)
                    if hit[0] is None or not self.cards and self.mats[hit[2]] != h.m or abs((hit[0] - h.p).dot(h.n)) > 0.05 or hit[1].dot(h.n) < 0.9 and hit[1].dot(h.n) > -0.9:
                        break
                    got += step
                if got < long[0] * 0.6:
                    break
                pts.append(p + way * got)
            if len(pts) < 2 or not all(self.free(p, 0.1) for p in pts):
                continue
            for p in pts:
                self.take(p, 0.08)
            line = []
            for a, b in zip(pts, pts[1:]):
                line += [a.lerp(b, i / 8) - Vector((0, 0, sag * 4 * (i / 8) * (1 - i / 8))) for i in range(8 if b is not pts[-1] else 9)]
            self.s.tube(m, line, r, 7)
            if clips:
                for a, b in zip(pts, pts[1:]):
                    for i in range(1, max(2, int((b - a).length / 0.55))):
                        p = a.lerp(b, i / max(2, int((b - a).length / 0.55)))
                        q = T(*p) @ (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
                        self.s.turned(clips, 0, 0, 0, [(0, -0.022), (r * 1.55, -0.022), (r * 1.55, 0.022), (0, 0.022)], 8, q)
            k += 1
        self.made += k
        return k

    def lamps(self, pts):
        """Light for the dark corners, so there's something to see in them: x, y, z, colour, power."""
        for x, y, z, c, p in pts:
            self.s.lamp(x, y, z, c, p, 0.5, 0)


def fine(s, name, ray, cards=CARDS, rays=26000, keep=None):
    if name not in FINE:
        return 0
    e = Seen(s, ray, cards, rays, keep)
    FINE[name](s, e)
    print("%s fine: %d places seen, %d things put there" % (name, len(e.hits), e.made), flush=True)
    return e.made


# ── Drawing in a thing's own space ───────────────────────────────────────────

def box(s, m, q, w, d, h, at=(0, 0, 0), bevel=0.008, taper=1.0):
    """Standing on at, its corners broken. taper: how wide the top is."""
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1.0)
    bmesh.ops.scale(b, vec=(w, d, h), verts=b.verts)
    if taper != 1.0:
        for v in b.verts:
            if v.co.z > 0:
                v.co.x, v.co.y = v.co.x * taper, v.co.y * taper
    if bevel and min(w, d, h) > bevel * 2.5:
        bmesh.ops.bevel(b, geom=b.edges[:], offset=bevel, segments=2, affect="EDGES", profile=0.5)
    s.pour(b, m, q @ T(at[0], at[1], at[2] + h / 2))


def spun(s, m, q, prof, at=(0, 0, 0), tilt=None, steps=16):
    s.turned(m, 0, 0, 0, prof, steps, q @ T(*at) @ (tilt or Matrix()))


def rod(s, m, q, pts, r, sides=6, n=0):
    s.tube(m, [q @ Vector(p) for p in pts], r, sides, n)


def hoop(s, m, q, r, thick, at=(0, 0, 0), tilt=None, steps=20):
    s.ring(m, 0, 0, 0, r, thick, q @ T(*at) @ (tilt or Matrix()), steps)


def blob(s, m, q, w, d, h, seed=0.0, rough=0.10, at=(0, 0, 0), n=12, k=18):
    """Something soft and round, flat underneath: a body, a lump of snow, a bun."""
    rows = []
    for j in range(n + 1):
        a = HALF * (1 - j / n) if j else HALF
        row = []
        for i in range(k):
            b = TAU * i / k
            f = 1 + rough * noise.noise(Vector((math.cos(b) * 1.5 + seed, math.sin(b) * 1.5, math.sin(a) * 2)))
            row.append(q @ Vector((at[0] + w / 2 * math.cos(a) * math.cos(b) * f, at[1] + d / 2 * math.cos(a) * math.sin(b) * f, at[2] + h * math.sin(a) * f)))
        rows.append(row + row[:1])
    grid(s, m, rows)


# ── Things ───────────────────────────────────────────────────────────────────

def pebbles(tint, kind="rock", n=6, k=1.0):
    def make(s, q):
        for _ in range(s.r.randint(max(1, n - 3), n + 2)):
            a, d, w = s.r.uniform(0, TAU), abs(s.r.gauss(0, 0.16)) * k, s.r.uniform(0.03, 0.10) * k
            p = q @ Vector((d * math.cos(a), d * math.sin(a), -w * 0.12))
            s.rock(S(kind, tint), p.x, p.y, p.z, w * 1.3, w, w * 0.8, s.r.random() * 99, 0.35, 2, s.r.random() * 6)
    return make


def weeds(tints=("5c7040", "6c8048", "4c6038"), h=0.26, flower=None, n=13):
    """Whatever comes up through a crack: blades, a few broad leaves, sometimes it flowers."""
    def make(s, q):
        k = s.r.uniform(0.7, 1.35)
        for i in range(n):
            a, e, l = s.r.uniform(0, TAU), s.r.uniform(0.25, 1.1), h * k * s.r.uniform(0.6, 1.2)
            d, side = Vector((math.cos(a) * math.sin(e), math.sin(a) * math.sin(e), math.cos(e))), Vector((-math.sin(a), math.cos(a), 0))
            w = (0.010 if i % 3 else 0.026) * k
            m = S("grass", s.r.choice(tints))
            pts = [d * l * t + Vector((0, 0, -0.35 * l * t * t * math.sin(e))) for t in (0, 0.35, 0.7, 1.0)]
            grid(s, m, [[q @ (p - side * w * f), q @ (p + Vector((0, 0, -0.004))), q @ (p + side * w * f)] for p, f in zip(pts, (0.6, 1.0, 0.8, 0.05))], False)
            if flower and i % 4 == 1:
                c = q @ pts[-1]
                for j in range(6):
                    f = T(*c) @ RZ(TAU * j / 6 + a) @ RX(0.5)
                    slab(s, S("plaster", flower), f, 0.018 * k, 0.034 * k, 0.003, (0, 0.022 * k, 0))
                spun(s, S("plaster", "d8b040"), T(*c), [(0.010 * k, 0), (0, 0.012 * k)], steps=8)
    return make


def board(tint="7c6450"):
    """A length of broken board, its nails still in it."""
    def make(s, q):
        l, w, m = s.r.uniform(0.35, 0.95), s.r.uniform(0.08, 0.15), S("planks", tint)
        g = q @ RX(s.r.uniform(-0.05, 0.05))
        b = s.mesh(m)
        ends = [[(-l / 2 + s.r.uniform(-0.05, 0.03), y) for y in (-w / 2, -w / 5, w / 6, w / 2)], [(l / 2 + s.r.uniform(-0.03, 0.09), y) for y in (-w / 2, -w / 5, w / 6, w / 2)]]
        lo, hi = ([[b.verts.new(g @ Vector((x, y, z))) for x, y in e] for e in ends] for z in (0.002, 0.030))
        for i in range(3):
            b.faces.new((hi[0][i], hi[1][i], hi[1][i + 1], hi[0][i + 1]))
        for e in (0, 1):
            for i in range(3):
                b.faces.new((lo[e][i], lo[e][i + 1], hi[e][i + 1], hi[e][i]))
        for i in (0, 3):
            b.faces.new((lo[0][i], lo[1][i], hi[1][i], hi[0][i]))
        for i in range(3):
            x = l * s.r.uniform(-0.42, 0.42)
            rod(s, S("plates", "8c7468"), g, [(x, w * 0.2, 0.02), (x + 0.012, w * 0.2, 0.085)], 0.005, 4)
    return make


def bricks(tint="8a5444"):
    def make(s, q):
        for i in range(s.r.randint(1, 4)):
            g = q @ T(s.r.uniform(-0.2, 0.2), s.r.uniform(-0.2, 0.2), 0.0) @ RZ(s.r.uniform(0, TAU)) @ RX(s.r.uniform(-0.12, 0.12))
            box(s, S("brick", tint), g, 0.23 * s.r.choice((0.6, 1, 1)), 0.11, 0.075, (0, 0, 0), 0.010)
            if i == 0:
                box(s, S("concrete", "a8a49c"), g, 0.09, 0.09, 0.012, (0.03, 0, 0.074), 0.004)
        pebbles(tint, "brick", 5, 0.5)(s, q)
    return make


def shards(tint="7ca08c"):
    """Broken glass."""
    def make(s, q):
        b = s.mesh(paint("Glass|" + tint))
        for _ in range(9):
            a, d, k = s.r.uniform(0, TAU), abs(s.r.gauss(0, 0.13)), s.r.uniform(0.02, 0.06)
            g = q @ T(d * math.cos(a), d * math.sin(a), 0.006) @ RZ(a * 3) @ RX(s.r.uniform(-0.5, 0.5))
            b.faces.new([b.verts.new(g @ Vector(p)) for p in ((-k, -k * 0.4, 0.004), (k * 0.8, -k * 0.7, 0.004), (k * 0.2, k, 0.012))])
    return make


def ironmongery(s, q):
    """Nuts, a bolt, washers, a spring."""
    m, m2 = S("plates", s.r.choice(["9c9490", "a07050", "8c8c90"])), S("plates", "6c6460")
    for i in range(3):
        g = q @ T(s.r.uniform(-0.15, 0.15), s.r.uniform(-0.15, 0.15), 0.0)
        spun(s, m, g, [(0.022, 0), (0.045, 0), (0.045, 0.026), (0.022, 0.026)], steps=6)
    g = q @ T(0.05, -0.08, 0.018) @ RZ(s.r.uniform(0, TAU)) @ RY(HALF)
    spun(s, m2, g, [(0, 0), (0.034, 0), (0.034, 0.022), (0.017, 0.022), (0.017, 0.16), (0, 0.165)], steps=6)
    spun(s, m, q, [(0.024, 0), (0.055, 0), (0.055, 0.006), (0.024, 0.006)], (-0.10, 0.09, 0), None, 16)
    if s.r.random() < 0.5:
        rod(s, m2, q, [(-0.14 + 0.012 * i, 0.035 * math.cos(i * 1.2), 0.036 + 0.035 * math.sin(i * 1.2)) for i in range(22)], 0.007, 5)


def spanner(s, q):
    m = S("plates", s.r.choice(["a8a8ac", "7c8088", "9c7c60"]))
    slab(s, m, q, 0.24, 0.030, 0.014, (0, 0, 0.010))
    for sx in (-1, 1):
        for a in (-0.55, 0.55):
            slab(s, m, q @ T(sx * 0.12, 0, 0.010) @ RZ((0 if sx > 0 else math.pi) + a), 0.062, 0.024, 0.017, (0.030, 0, 0))


def hammer(s, q):
    rod(s, S("planks", "a07850"), q, [(-0.16, 0, 0.020), (0, 0.003, 0.021), (0.15, 0, 0.024)], [0.017, 0.013, 0.012], 7)
    m = S("plates", "8c8c90")
    box(s, m, q, 0.045, 0.07, 0.045, (0.165, -0.03, 0.002), 0.006)
    slab(s, m, q @ T(0.165, 0.045, 0.028) @ RX(0.25), 0.036, 0.09, 0.016)


def toolbox(s, q):
    m = S("plates", s.r.choice(["a83028", "3060a0", "a87828"]))
    box(s, m, q, 0.52, 0.24, 0.18, bevel=0.012)
    for sy in (-1, 1):
        g = q @ T(0, sy * 0.13, 0.19) @ RX(sy * -0.9)
        box(s, m, g, 0.52, 0.14, 0.03, (0, sy * 0.07, 0), 0.006)
    slab(s, S("plates", "2c2c30"), q, 0.48, 0.20, 0.01, (0, 0, 0.176))
    rod(s, S("plates", "b0b0b4"), q, [(-0.2, 0, 0.18), (-0.2, 0, 0.30), (0.2, 0, 0.30), (0.2, 0, 0.18)], 0.012, 7)
    for i in range(6):
        g = q @ T(-0.20 + 0.075 * i, s.r.uniform(-0.05, 0.05), 0.19) @ RZ(s.r.uniform(-0.6, 0.6)) @ RY(HALF)
        spun(s, S("plaster", s.r.choice(["c03028", "d8a030", "2c5ca0"])), g, [(0, 0), (0.017, 0.004), (0.015, 0.09), (0, 0.095)], steps=8)
        spun(s, S("plates", "b0b0b4"), g, [(0.006, 0.09), (0.006, 0.19), (0, 0.195)], steps=6)
    for sx in (-1, 1):
        slab(s, S("plates", "c0c0c4"), q, 0.05, 0.012, 0.05, (sx * 0.16, -0.125, 0.15))


def bucket(tint="7c8890", full=None):
    def make(s, q):
        m = S("plates", tint)
        spun(s, m, q, [(0, 0.004), (0.105, 0.004), (0.110, 0.0), (0.145, 0.27), (0.153, 0.272), (0.150, 0.262), (0.135, 0.255), (0.108, 0.02), (0, 0.02)], steps=22)
        for z in (0.08, 0.19):
            hoop(s, m, q, 0.112 + 0.13 * z, 0.005, (0, 0, z), RX(HALF))
        a = s.r.uniform(-1.2, 1.2)
        rod(s, S("plates", "4c4c50"), q, [(0.148 * math.cos(t), 0.148 * math.sin(t) * math.cos(a), 0.255 + 0.148 * math.sin(t) * math.sin(abs(a) + 0.12)) for t in [math.pi * i / 10 for i in range(11)]], 0.006, 5)
        if full:
            spun(s, S("plaster", full) if len(full) == 6 else full, q, [(0.128, 0.20), (0, 0.206)], steps=20)
    return make


def paint_tin(s, q):
    c = s.r.choice(["d8382c", "e0a028", "2c70b8", "38a070", "d858a0", "d8d4c8"])
    m = S("plates", "a8a8ac")
    spun(s, m, q, [(0, 0), (0.088, 0), (0.092, 0.008), (0.088, 0.014), (0.088, 0.165), (0.093, 0.172), (0.086, 0.178), (0.074, 0.165), (0, 0.165)], steps=20)
    spun(s, S("plaster", c), q, [(0.0895, 0.03), (0.0895, 0.14)], steps=20)
    spun(s, S("plaster", c), q, [(0.074, 0.168), (0, 0.171)], steps=18)
    for i in range(5):
        a = TAU * i / 5 + s.r.uniform(-0.4, 0.4)
        rod(s, S("plaster", c), q, [(0.092 * math.cos(a), 0.092 * math.sin(a), 0.172), (0.094 * math.cos(a), 0.094 * math.sin(a), 0.172 - s.r.uniform(0.04, 0.13))], [0.010, 0.007], 5)
    spun(s, S("plaster", c), q, [(s.r.uniform(0.08, 0.13), 0.002), (0, 0.006)], (0.10, -0.05, 0), steps=9)
    rod(s, S("planks", "b08858"), q, [(-0.05, 0.0, 0.18), (0.11, 0.02, 0.185)], [0.013, 0.009], 6)
    slab(s, S("canvas", "2c2420"), q @ T(-0.085, -0.004, 0.176) @ RZ(0.12), 0.07, 0.036, 0.016)


def jerrycan(tint="5c6840"):
    def make(s, q):
        m = S("plates", tint)
        box(s, m, q, 0.34, 0.16, 0.40, bevel=0.035)
        for a in (0.72, -0.72):
            for sy in (-1, 1):
                slab(s, m, q @ T(0, sy * 0.081, 0.19) @ RY(a), 0.33, 0.012, 0.030)
        for x in (-0.055, 0.0, 0.055):
            rod(s, m, q, [(-0.12, x, 0.40), (-0.12, x, 0.445), (0.05, x, 0.455), (0.05, x, 0.40)], 0.010, 5)
        spun(s, S("plates", "2c2c30"), q, [(0.032, 0), (0.032, 0.045), (0.038, 0.045), (0.038, 0.06), (0, 0.062)], (0.125, 0, 0.385), RY(0.35), 12)
    return make


def boot(s, q, tint="4a3424"):
    m, sole = S("canvas", tint), S("concrete", "1c1c20")
    pts = [(-0.10, 0.050, 0.05), (-0.03, 0.046, 0.055), (0.06, 0.050, 0.045), (0.13, 0.052, 0.036), (0.175, 0.034, 0.026)]
    rows = []
    for x, w, h in pts:
        rows.append([q @ Vector((x, w * math.cos(a), 0.022 + max(0.0, math.sin(a)) * h * 1.7)) for a in [math.pi * i / 10 for i in range(11)]])
    grid(s, m, rows)
    s.tube(m, [q @ Vector(p) for p in ((-0.055, 0, 0.06), (-0.060, 0, 0.14), (-0.066, 0.004, 0.24))], [0.055, 0.052, 0.062], 12)
    hoop(s, m, q, 0.060, 0.010, (-0.066, 0.004, 0.24), RX(HALF))
    slab(s, sole, q, 0.20, 0.098, 0.022, (0.05, 0, 0.012))
    slab(s, sole, q, 0.085, 0.092, 0.036, (-0.075, 0, 0.018))
    for i in range(5):
        rod(s, S("plaster", "b8a888"), q, [(0.035 - 0.022 * i, -0.030, 0.125 + 0.022 * i), (0.040 - 0.022 * i, 0.030, 0.122 + 0.022 * i)], 0.005, 4)


def boots(s, q):
    c = s.r.choice(["4a3424", "2c2c30", "6a4a2c"])
    boot(s, q, c)
    boot(s, q @ T(0.05, 0.16, 0) @ RZ(0.35) if s.r.random() < 0.6 else q @ T(0.12, 0.20, 0.05) @ RZ(1.0) @ RX(HALF), c)


def newspaper(s, q):
    m, ink = S("plaster", "a8a290"), S("plaster", "2c2c30")
    rows = [[q @ Vector((-0.17 + 0.34 * i / 6, -0.23 + 0.46 * j / 6, 0.012 + 0.022 * max(0, noise.noise(Vector((i * 0.8, j * 0.6, q.translation.x)))))) for i in range(7)] for j in range(7)]
    grid(s, m, rows)
    slab(s, m, q, 0.33, 0.22, 0.016, (0, 0.11, 0.010))
    text(s, ink, s.r.choice(["BRAWL!", "THE NIGHT", "KNOCKOUT", "WHO RUNS IT?", "TURF WAR"]), q @ T(0, 0.17, 0.040) @ RX(-HALF), 0.062, 0.002, 0.30)
    slab(s, ink, q, 0.13, 0.11, 0.002, (-0.075, 0.055, 0.040))
    for i in range(7):
        slab(s, S("plaster", "68645c"), q, 0.13 * s.r.uniform(0.7, 1), 0.006, 0.002, (0.075, 0.10 - 0.017 * i, 0.038))
        slab(s, S("plaster", "68645c"), q, 0.29 * s.r.uniform(0.6, 1), 0.006, 0.002, (0, -0.05 - 0.022 * i, 0.034))


def pizza(s, q):
    m = S("plaster", "b89468")
    box(s, m, q, 0.40, 0.40, 0.035, bevel=0.004)
    slab(s, S("plaster", "c8a880"), q, 0.37, 0.37, 0.004, (0, 0, 0.034))
    slab(s, m, q @ T(0, 0.2, 0.035) @ RX(s.r.uniform(1.7, 2.4)), 0.40, 0.40, 0.008, (0, -0.2, 0))
    rows = []
    for i in range(13):                                                    # (a few slices left)
        a = 0.5 + 3.6 * i / 12
        rows.append([q @ Vector((0.0, 0.0, 0.046)), q @ Vector((0.15 * math.cos(a), 0.15 * math.sin(a), 0.048)), q @ Vector((0.168 * math.cos(a), 0.168 * math.sin(a), 0.058)), q @ Vector((0.18 * math.cos(a), 0.18 * math.sin(a), 0.042))])
    grid(s, S("plaster", "d89838"), rows)
    for i in range(7):
        a, d = 0.8 + 0.5 * i, 0.06 + 0.07 * (i % 2)
        spun(s, S("plaster", "a02818"), q, [(0.022, 0.0), (0, 0.004)], (d * math.cos(a), d * math.sin(a), 0.050), None, 10)


def takeaway(s, q):
    if s.r.random() < 0.5:
        sc.paper_cup(s, q @ (T(0, 0, 0.045) @ RX(HALF) if s.r.random() < 0.6 else Matrix()), 0.62, s.r.choice(["b83830", "a89478", "3c7a68"]))
    else:
        box(s, S("plaster", "d8d0c0"), q, 0.13, 0.10, 0.13, taper=1.25, bevel=0.004)
        slab(s, S("plaster", "c03028"), q, 0.09, 0.002, 0.07, (0, -0.0575, 0.07))
        for i in range(2):
            rod(s, S("planks", "c8a068"), q, [(0.02 * i, 0.02, 0.10), (0.05 + 0.03 * i, 0.05, 0.27)], 0.005, 5)


def spray(s, q):
    c = s.r.choice(["ff3a80", "30c0f0", "f0b020", "60d050", "a050f0"])
    lying = s.r.random() < 0.55
    g = q @ T(0, 0, 0.036) @ RX(HALF) if lying else q
    spun(s, S("plates", "b0b0b8"), g, [(0, 0), (0.033, 0), (0.035, 0.005), (0.035, 0.155), (0.026, 0.175), (0.014, 0.182)], steps=16)
    spun(s, S("plaster", c), g, [(0.0355, 0.02), (0.0355, 0.14)], steps=16)
    spun(s, S("plaster", c), g, [(0.012, 0.18), (0.012, 0.205), (0, 0.207)], steps=10)
    if lying:
        spun(s, S("plaster", c), q, [(s.r.uniform(0.05, 0.10), 0.001), (0, 0.004)], (0.0, -0.25, 0), None, 9)


def rag(tint="8a4a40"):
    def make(s, q):
        k, sd = s.r.uniform(0.7, 1.3), s.r.random() * 50
        rows = []
        for j in range(12):
            row = []
            for i in range(12):
                x, y = (i / 11 - 0.5) * 0.42 * k, (j / 11 - 0.5) * 0.32 * k
                z = 0.055 * k * max(0.0, 0.35 + noise.noise(Vector((x * 9, y * 9, sd))) + 0.5 * noise.noise(Vector((x * 21, y * 21, sd))))
                row.append(q @ Vector((x * (1 + 0.25 * noise.noise(Vector((y * 7, sd, 1)))), y * (1 + 0.25 * noise.noise(Vector((x * 7, sd, 2)))), 0.004 + z)))
            rows.append(row)
        grid(s, S("canvas", tint), rows)
    return make


def leaf_drift(tints, n=16, k=1.0):
    def make(s, q):
        for _ in range(n):
            a, d, w = s.r.uniform(0, TAU), abs(s.r.gauss(0, 0.16)) * k, s.r.uniform(0.018, 0.040) * k
            g = q @ T(d * math.cos(a), d * math.sin(a), 0.008 + 0.03 * s.r.random()) @ RZ(s.r.uniform(0, TAU)) @ RX(s.r.uniform(-0.6, 0.6))
            b = s.mesh(S("grass", s.r.choice(tints)))
            b.faces.new([b.verts.new(g @ Vector(p)) for p in ((-w * 1.6, 0, 0.004), (-w * 0.3, -w * 0.8, 0), (w * 1.4, 0, 0.006), (-w * 0.3, w * 0.8, 0))])
    return make


def candle_stub(colour="ffb060", wax="d8ccb0"):
    def make(s, q):
        for _ in range(s.r.randint(1, 4)):
            g, h = q @ T(s.r.uniform(-0.12, 0.12), s.r.uniform(-0.12, 0.12), 0), s.r.uniform(0.05, 0.22)
            m = S("plaster", wax)
            spun(s, m, g, [(s.r.uniform(0.06, 0.09), 0.0), (0.045, 0.008), (0.033, 0.018), (0.031, h), (0.026, h + 0.004), (0, h - 0.008)], steps=12)
            for i in range(4):
                a = s.r.uniform(0, TAU)
                rod(s, m, g, [(0.031 * math.cos(a), 0.031 * math.sin(a), h), (0.036 * math.cos(a), 0.036 * math.sin(a), h - s.r.uniform(0.02, h * 0.8))], [0.007, 0.009], 5)
            spun(s, Glow(colour, 4), g, [(0, 0), (0.010, 0.016), (0.007, 0.034), (0, 0.055)], (0, 0, h), None, 8)
    return make


def book(s, q, tint=None, shut=None):
    tint = tint or s.r.choice(["6a2430", "24405a", "3a5030", "5a4420", "3c2c50"])
    if shut or shut is None and s.r.random() < 0.5:
        for i in range(s.r.randint(1, 3)):
            g = q @ T(0, 0, 0.058 * i) @ RZ(s.r.uniform(-0.4, 0.4))
            t = tint if i == 0 else s.r.choice(["6a2430", "24405a", "3a5030", "5a4420"])
            slab(s, S("plaster", "c8bc9c"), g, 0.19, 0.265, 0.040, (0.004, 0, 0.028))
            for z in (0.004, 0.052):
                slab(s, S("canvas", t), g, 0.205, 0.28, 0.007, (0, 0, z))
            slab(s, S("canvas", t), g, 0.010, 0.28, 0.052, (-0.100, 0, 0.028))
            slab(s, S("brass", "c8a058"), g, 0.09, 0.012, 0.002, (0.01, 0.07, 0.0565))
        return
    m = S("plaster", "d0c4a4")
    slab(s, S("canvas", tint), q, 0.42, 0.29, 0.008, (0, 0, 0.005))
    for sx in (-1, 1):
        rows = [[q @ Vector((sx * 0.20 * i / 7, -0.135 + 0.27 * j, 0.012 + 0.036 * math.sin(math.pi * min(1, (i / 7) * 0.9 + 0.12)))) for i in range(8)] for j in (0, 1)]
        grid(s, m, rows)
        for j in range(9):
            l = s.r.uniform(0.09, 0.15)
            slab(s, S("plaster", "605848"), q, l, 0.005, 0.002, (sx * 0.105, 0.105 - 0.025 * j, 0.049))


def scroll(s, q):
    m = S("plaster", s.r.choice(["d0bc8c", "c8b494"]))
    spun(s, m, q, [(0, 0), (0.028, 0), (0.028, 0.32), (0, 0.32)], (-0.16, 0, 0.028), RY(HALF), 12)
    if s.r.random() < 0.6:
        rows = [[q @ Vector((-0.15 + 0.3 * i, -0.02 - 0.26 * j / 7, 0.006 + 0.012 * math.sin(j * 1.1))) for i in (0, 1)] for j in range(8)]
        grid(s, m, rows)
        for j in range(6):
            slab(s, S("plaster", "4c3c30"), q, s.r.uniform(0.12, 0.24), 0.006, 0.002, (0, -0.06 - 0.03 * j, 0.022))
    spun(s, S("canvas", "a02028"), q, [(0.030, 0), (0.030, 0.02)], (-0.01, 0, 0.028), RY(HALF), 12)


def coins_(metal="d0a050", n=9):
    def make(s, q):
        for i in range(n):
            a, d = s.r.uniform(0, TAU), abs(s.r.gauss(0, 0.10))
            spun(s, S("brass", metal), q, [(0, 0.011), (0.028, 0.011), (0.034, 0.008), (0.034, 0)], (d * math.cos(a), d * math.sin(a), 0.011 * (i % 3)), RX(s.r.uniform(-0.16, 0.16)), 16)
    return make


def key(s, q):
    m = S("brass", "c8a058")
    hoop(s, m, q, 0.032, 0.008, (-0.08, 0, 0.012), RX(HALF), 14)
    rod(s, m, q, [(-0.05, 0, 0.012), (0.09, 0, 0.012)], 0.008, 6)
    for x in (0.055, 0.082):
        slab(s, m, q, 0.012, 0.034, 0.010, (x, 0.018, 0.012))


def crate_open(tint="9c7c58", inside=None):
    """A small crate with its lid off, whatever's in it showing. inside(s, q): put on its floor, some way up."""
    def make(s, q):
        w, d, h, m = 0.52, 0.36, 0.26, S("planks", tint)
        for j in range(3):
            for a, b, c, e in ((0, -d / 2, w, 0.018), (0, d / 2, w, 0.018), (-w / 2, 0, 0.018, d), (w / 2, 0, 0.018, d)):
                slab(s, m, q, c, e, h / 3 - 0.012, (a, b, h * (j + 0.5) / 3 + 0.01))
        for sx in (-1, 1):
            for sy in (-1, 1):
                slab(s, m, q, 0.035, 0.035, h + 0.02, (sx * (w / 2 - 0.02), sy * (d / 2 - 0.02), h / 2))
        slab(s, m, q, w, d, 0.02, (0, 0, 0.03))
        slab(s, m, q @ T(0.30, 0.10, 0.10) @ RY(1.1) @ RZ(0.2), w, d, 0.020)
        for i in range(16):                                                # (straw)
            a = s.r.uniform(0, TAU)
            p = Vector((s.r.uniform(-0.2, 0.2), s.r.uniform(-0.13, 0.13), 0.19))
            rod(s, S("planks", "c8a860"), q, [p, p + Vector((0.09 * math.cos(a), 0.09 * math.sin(a), 0.03))], 0.003, 3)
        if inside:
            inside(s, q @ T(0, 0, 0.17))
    return make


def bottles_in(s, q):
    for i in range(3):
        for j in range(2):
            p = q @ Vector((-0.16 + 0.16 * i, -0.08 + 0.16 * j, -0.08))
            bottle(s, p.x, p.y, p.z, s.r.choice(["3c7a4c", "8a5a28", "a8b8c0"]), False, 1.15)


def bench_vice(s, q):
    m = S("plates", "4c6474")
    box(s, m, q, 0.16, 0.16, 0.05)
    box(s, m, q, 0.13, 0.16, 0.12, (0, 0.04, 0.05), 0.02)
    box(s, m, q, 0.14, 0.05, 0.07, (0, -0.10, 0.10), 0.01)
    rod(s, S("plates", "a8a8ac"), q, [(0, -0.12, 0.09), (0, -0.24, 0.09)], 0.014, 8)
    rod(s, S("plates", "a8a8ac"), q, [(-0.08, -0.23, 0.05), (0.08, -0.23, 0.13)], 0.008, 6)


# Out in the street

def cone(s, q):
    lying = s.r.random() < 0.3
    g = q @ T(0, 0, 0.12) @ RX(1.32) if lying else q
    o, w = S("plaster", "e0581c"), S("plaster", "d8d4cc")
    box(s, S("concrete", "242428"), g, 0.34, 0.34, 0.035, bevel=0.012)
    prof = lambda z: 0.125 - 0.20 * z                                       # noqa: E731
    for a, b, m in ((0.03, 0.17, o), (0.17, 0.27, w), (0.27, 0.36, o), (0.36, 0.43, w), (0.43, 0.52, o)):
        spun(s, m, g, [(prof(a), a), (prof(b), b)], steps=20)
    spun(s, o, g, [(prof(0.52), 0.52), (prof(0.52) - 0.008, 0.525), (0.0, 0.49)], steps=16)


def manhole(s, q):
    m = S("plates", "6c6864")
    spun(s, S("concrete", "7c7c80"), q, [(0.36, 0.0), (0.44, 0.0), (0.44, 0.012), (0.36, 0.014)], steps=30)
    spun(s, m, q, [(0.35, 0.0), (0.35, 0.016), (0, 0.018)], steps=30)
    for r in (0.10, 0.20, 0.30):
        for i in range(int(r * 60)):
            slab(s, m, q @ RZ(TAU * i / int(r * 60)), 0.05, 0.022, 0.014, (r, 0, 0.022))


def hydrant(s, q):
    m = S("plates", "b83024")
    spun(s, m, q, [(0, 0), (0.17, 0), (0.17, 0.04), (0.12, 0.05), (0.11, 0.08), (0.11, 0.48), (0.14, 0.50), (0.14, 0.54), (0.11, 0.56), (0.10, 0.62), (0.05, 0.68), (0.03, 0.69), (0.03, 0.74), (0, 0.74)], steps=22)
    for a in (0, HALF, math.pi):
        spun(s, m, q @ RZ(a), [(0.055, 0.08), (0.055, 0.16), (0.07, 0.16), (0.07, 0.19), (0.03, 0.19), (0.03, 0.215), (0, 0.215)], (0, 0, 0.38), RX(HALF), 14)
    for i in range(6):
        spun(s, S("plates", "8c8c90"), q @ RZ(TAU * i / 6), [(0.014, 0), (0.014, 0.018), (0, 0.02)], (0.145, 0, 0.04), None, 6)


def milk_crate(s, q):
    m = S("plaster", s.r.choice(["2c5ca8", "a83028", "3c8a50", "c89020"]))
    w, h = 0.34, 0.28
    for a in range(4):
        g = q @ RZ(HALF * a)
        for z in (0.015, 0.09, 0.17, h - 0.02):
            slab(s, m, g, w, 0.016, 0.026, (0, -w / 2, z))
        for i in range(6):
            slab(s, m, g, 0.014, 0.016, h, (-w / 2 + w * i / 5, -w / 2, h / 2))
    for i in range(5):
        slab(s, m, q, w, 0.016, 0.012, (0, -w / 2 + w * (i + 0.5) / 5, 0.012))
    if s.r.random() < 0.5:
        bottles_in(s, q @ T(0, 0, 0.10))


def skateboard(s, q):
    g = q @ T(0, 0, 0.085)
    m = S("plaster", s.r.choice(["d04870", "30a0b8", "d8a030"]))
    rows = [[g @ Vector((-0.40 + 0.8 * i / 14, y * (1 - 0.35 * max(0, abs(i / 7 - 1) - 0.75) / 0.25), 0.045 * max(0, abs(i / 7 - 1) - 0.72) / 0.28 + 0.006 * abs(y) * 9 + z)) for y in (-0.10, 0, 0.10)] for z in (0.0, 0.012) for i in range(15)]
    grid(s, S("concrete", "202026"), rows[15:])
    grid(s, m, rows[:15])
    for x in (-0.24, 0.24):
        rod(s, S("plates", "a0a0a4"), g, [(x, -0.085, -0.045), (x, 0.085, -0.045)], 0.010, 6)
        slab(s, S("plates", "a0a0a4"), g, 0.06, 0.06, 0.035, (x, 0, -0.022))
        for y in (-0.085, 0.085):
            spun(s, S("plaster", "d8c8a0"), g, [(0, -0.018), (0.028, -0.018), (0.030, 0), (0.028, 0.018), (0, 0.018)], (x, y, -0.050), RX(HALF), 14)


def boombox(s, q):
    m, d = S("plates", "8c8c94"), S("canvas", "141418")
    box(s, m, q, 0.56, 0.16, 0.30, bevel=0.018)
    for sx in (-1, 1):
        spun(s, d, q, [(0.105, 0.0), (0.105, 0.012), (0.085, 0.004), (0.035, -0.012), (0.03, 0.004), (0, 0.010)], (sx * 0.165, -0.082, 0.13), RX(HALF), 24)
        hoop(s, S("plates", "c0c0c4"), q, 0.107, 0.007, (sx * 0.165, -0.092, 0.13), None, 26)
    slab(s, d, q, 0.13, 0.008, 0.085, (0, -0.083, 0.10))
    slab(s, Glow("40ffc0", 1.4), q, 0.24, 0.006, 0.026, (0, -0.083, 0.265))
    for i in range(5):
        slab(s, S("plates", "c8c8cc"), q, 0.020, 0.012, 0.014, (-0.05 + 0.025 * i, -0.085, 0.175))
    rod(s, S("plates", "3c3c44"), q, [(-0.24, 0, 0.29), (-0.24, 0, 0.39), (0.24, 0, 0.39), (0.24, 0, 0.29)], 0.013, 7)
    rod(s, S("plates", "c8c8cc"), q, [(0.22, 0.05, 0.30), (0.36, 0.05, 0.58)], 0.004, 4)


def telly(s, q, colour="60a0ff"):
    """An old set, somebody's put a boot through it or it's still on."""
    m, d = S("planks", s.r.choice(["6a4a34", "4c3c34"])), S("canvas", "101014")
    box(s, m, q, 0.62, 0.42, 0.46, (0, 0, 0.05), 0.02)
    slab(s, S("plates", "9c9890"), q, 0.44, 0.02, 0.36, (-0.06, -0.215, 0.29))
    on = s.r.random() < 0.45
    if on:
        slab(s, Glow(colour, 1.3, "tank"), q, 0.38, 0.012, 0.30, (-0.06, -0.222, 0.29))
        p = q @ Vector((-0.06, -0.5, 0.35))
        s.lamp(p.x, p.y, p.z, colour, 16, 0.12, 0)
    else:
        slab(s, d, q, 0.38, 0.012, 0.30, (-0.06, -0.222, 0.29))
        for i in range(7):
            a = TAU * i / 7
            slab(s, paint("Glass|90a8a8"), q @ T(-0.06, -0.226, 0.29) @ RY(a), 0.09, 0.004, 0.035, (0.14, 0, 0))
    for z in (0.40, 0.32):
        spun(s, S("plates", "b0a890"), q, [(0.026, 0), (0.024, 0.022), (0, 0.022)], (0.235, -0.212, z), RX(HALF), 12)
    for i in range(5):
        slab(s, d, q, 0.07, 0.006, 0.008, (0.235, -0.213, 0.15 + 0.022 * i))
    for sx in (-1, 1):
        rod(s, S("plates", "c0c0c4"), q, [(0, 0.05, 0.51), (sx * 0.20, 0.05, 0.85)], 0.005, 4)
        rod(s, m, q, [(sx * 0.24, 0.1, 0.06), (sx * 0.27, 0.12, 0)], 0.016, 6)


def trolley(s, q):
    """A shopping trolley, over on its side as often as not."""
    g = q @ T(0, 0, 0.28) @ RX(HALF) @ T(0, 0, -0.35) if s.r.random() < 0.55 else q
    m = S("plates", "a8a8b0")
    at = lambda u, v, z: (-0.38 + 0.76 * u, (v - 0.5) * (0.40 + 0.12 * u), 0.42 + 0.42 * z + 0.06 * (1 - z) * u)      # noqa: E731
    for i in range(9):
        t = i / 8
        for v in (0, 1):
            rod(s, m, g, [at(t, v, 0), at(t, v, 1)], 0.006, 4)
        rod(s, m, g, [at(t, 0, 0), at(t, 1, 0)], 0.006, 4)
        if i < 6:
            for u in (0, 1):
                rod(s, m, g, [at(u, i / 5, 0), at(u, i / 5, 1)], 0.006, 4)
    for z in (0, 0.33, 0.66, 1):
        rod(s, m, g, [at(0, 0, z), at(1, 0, z), at(1, 1, z), at(0, 1, z), at(0, 0, z)], 0.007 if z < 1 else 0.012, 5)
    for v in (0.08, 0.92):
        rod(s, m, g, [at(0.95, v, 1), (0.46, (v - 0.5) * 0.5, 0.94)], 0.012, 6)
        rod(s, m, g, [at(0.9, v, 0), (0.30, (v - 0.5) * 0.5, 0.12), (-0.36, (v - 0.5) * 0.42, 0.12)], 0.013, 6)
        for x in (0.30, -0.34):
            spun(s, S("concrete", "242428"), g, [(0, -0.015), (0.055, -0.015), (0.055, 0.015), (0, 0.015)], (x, (v - 0.5) * 0.46, 0.055), RX(HALF), 14)
    rod(s, S("plaster", "c83028"), g, [(0.46, -0.24, 0.94), (0.46, 0.24, 0.94)], 0.019, 8)


def umbrella_dead(s, q):
    """An umbrella the wind's had."""
    k, m = 0.45, S("canvas", s.r.choice(["1c1c26", "7a1c30", "24405a"]))
    g = q @ T(0, 0, 0.20) @ RX(1.9) @ RZ(s.r.uniform(0, TAU))
    for i in range(8):
        a, b = TAU * i / 8, TAU * (i + 1) / 8
        up = 0.16 if i in (2, 3) else 0.0
        tip = [Vector((k * math.cos(t), k * math.sin(t), -0.12 + up)) for t in (a, b)]
        rod(s, S("plates", "a0a0a8"), g, [(0, 0, 0.0), tip[0] * 0.5 + Vector((0, 0, 0.03)), tip[0]], 0.004, 4)
        if i != 5:
            grid(s, m, [[g @ Vector((0, 0, 0.004)), g @ (tip[0] * 0.5 + Vector((0, 0, 0.034))), g @ tip[0]], [g @ Vector((0, 0, 0.004)), g @ (tip[1] * 0.5 + Vector((0, 0, 0.034))), g @ tip[1]]])
    rod(s, S("plates", "a0a0a8"), g, [(0, 0, 0.04), (0, 0, -0.52)], 0.007, 6)
    rod(s, S("planks", "7a5030"), g, [(0, 0, -0.50), (0, 0, -0.60), (0.04, 0, -0.64), (0.08, 0, -0.60)], 0.012, 7, 10)


def bike_wheel(s, q):
    g = q @ T(0, 0, 0.03) @ RX(s.r.uniform(-0.1, 0.1))
    hoop(s, S("concrete", "242428"), g, 0.31, 0.017, (0, 0, 0), RX(HALF), 34)
    hoop(s, S("plates", "a8a8b0"), g, 0.29, 0.009, (0, 0, 0), RX(HALF), 34)
    for i in range(18):
        a = TAU * i / 18
        rod(s, S("plates", "b0b0b8"), g, [(0.025 * math.cos(a + 1), 0.025 * math.sin(a + 1), 0.02 * (-1) ** i), (0.29 * math.cos(a), 0.29 * math.sin(a), 0)], 0.0028, 3)
    spun(s, S("plates", "8c8c94"), g, [(0, -0.03), (0.022, -0.03), (0.022, 0.03), (0, 0.03)], steps=10)


def ammo_box(s, q):
    m = S("plates", "566038")
    box(s, m, q, 0.32, 0.17, 0.20, bevel=0.008)
    box(s, m, q, 0.335, 0.185, 0.035, (0, 0, 0.185), 0.006)
    rod(s, S("plates", "3c4028"), q, [(-0.07, 0, 0.22), (-0.07, 0, 0.255), (0.07, 0, 0.255), (0.07, 0, 0.22)], 0.008, 5)
    text(s, S("plaster", "c8b840"), s.r.choice(["7.62 MM", "LOT 22", ".50 CAL"]), q @ T(0, -0.087, 0.11), 0.045, 0.002)
    for i in range(6):
        shell(s, q @ T(0.24 + 0.03 * s.r.uniform(-1, 1), -0.05 + 0.03 * i, 0.014) @ RZ(s.r.uniform(0, TAU)) @ RY(HALF), 0.7)


def shell(s, q, k=1.0):
    spun(s, S("brass", "c09848"), q, [(0, 0), (0.018 * k, 0), (0.018 * k, 0.095 * k), (0.012 * k, 0.11 * k), (0.012 * k, 0.12 * k)], steps=10)
    spun(s, S("brass", "a06840"), q, [(0.012 * k, 0.12 * k), (0.009 * k, 0.15 * k), (0, 0.168 * k)], steps=10)


def shells_(s, q):
    for _ in range(8):
        a, d = s.r.uniform(0, TAU), abs(s.r.gauss(0, 0.14))
        g = q @ T(d * math.cos(a), d * math.sin(a), 0.013) @ RZ(s.r.uniform(0, TAU)) @ RY(HALF)
        spun(s, S("brass", "c09848"), g, [(0, 0), (0.013, 0), (0.013, 0.07), (0.009, 0.08), (0.008, 0.072), (0, 0.07)], steps=9)


def helmet(tint="5c6840"):
    def make(s, q):
        m = S("plates", tint)
        spun(s, m, q @ RX(s.r.uniform(-0.2, 0.2)), [(0.155, 0.015), (0.165, 0.02), (0.140, 0.05), (0.130, 0.11), (0.095, 0.165), (0.045, 0.19), (0, 0.195)], steps=24)
        rod(s, S("canvas", "3c3424"), q, [(-0.14, 0, 0.03), (-0.16, -0.12, 0.01), (-0.04, -0.20, 0.008), (0.08, -0.15, 0.01), (0.14, 0, 0.03)], 0.008, 5, 12)
        hoop(s, S("canvas", "3c3c28"), q, 0.139, 0.008, (0, 0, 0.055), RX(HALF), 24)
    return make


def grenade(s, q):
    g = q @ T(0, 0, 0.034) @ RX(HALF)
    m = S("plates", "4c5834")
    spun(s, m, g, [(0, -0.05), (0.022, -0.046), (0.036, -0.02), (0.038, 0.01), (0.028, 0.038), (0.014, 0.046), (0.014, 0.060), (0, 0.062)], steps=12)
    for z in (-0.022, 0.0, 0.022):
        hoop(s, S("plates", "2c3420"), g, 0.036, 0.0035, (0, 0, z), RX(HALF), 14)
    slab(s, S("plates", "8c8c80"), g, 0.012, 0.004, 0.075, (0.020, 0.02, 0.03))
    hoop(s, S("plates", "b0b0a8"), g, 0.018, 0.0028, (-0.028, 0, 0.058), None, 12)


def radio_set(s, q):
    m = S("plates", "5c6444")
    box(s, m, q, 0.40, 0.22, 0.28, bevel=0.010)
    slab(s, S("plates", "2c3028"), q, 0.36, 0.008, 0.24, (0, -0.112, 0.14))
    for i in range(3):
        spun(s, S("plates", "a8a890"), q, [(0.026, 0), (0.022, 0.024), (0, 0.024)], (-0.11 + 0.11 * i, -0.114, 0.07), RX(HALF), 12)
    slab(s, Glow("a0ff60", 1.6), q, 0.14, 0.006, 0.06, (-0.08, -0.118, 0.19))
    spun(s, S("canvas", "181a14"), q, [(0.045, 0), (0.040, 0.004), (0, 0.004)], (0.10, -0.116, 0.19), RX(HALF), 16)
    rod(s, S("plates", "3c3c34"), q, [(0.17, 0.06, 0.28), (0.20, 0.06, 1.15)], [0.008, 0.003], 5)
    rod(s, S("concrete", "18181c"), q, [(-0.2, -0.05, 0.12), (-0.30, -0.12, 0.02), (-0.36, -0.02, 0.02), (-0.30, 0.05, 0.03)], 0.010, 6, 14)
    slab(s, S("concrete", "1c1c20"), q @ T(-0.30, 0.08, 0.035) @ RZ(0.6), 0.17, 0.045, 0.04)


# Of the sea and the snow

def crab_pot(s, q):
    m, net = S("planks", "8c7050"), S("canvas", "4c6c5c")
    w, d, h = 0.66, 0.44, 0.36
    arch = lambda x, k=1.0: [(x, -d / 2 * k, 0.01)] + [(x, -d / 2 * k * math.cos(math.pi * i / 10), 0.10 + (h - 0.10) * k * math.sin(math.pi * i / 10)) for i in range(11)] + [(x, d / 2 * k, 0.01)]   # noqa: E731
    for x in (-w / 2, 0, w / 2):
        rod(s, m, q, arch(x), 0.017, 6)
    for y, z in ((-d / 2, 0.02), (d / 2, 0.02), (-d / 2, 0.12), (d / 2, 0.12), (0, h)):
        rod(s, m, q, [(-w / 2, y, z), (w / 2, y, z)], 0.013, 5)
    for i in range(1, 12):
        rod(s, net, q, arch(-w / 2 + w * i / 12, 0.97), 0.004, 3)
    for j in range(1, 10):
        a = math.pi * j / 10
        rod(s, net, q, [(-w / 2, -d / 2 * 0.97 * math.cos(a), 0.10 + (h - 0.11) * math.sin(a)), (w / 2, -d / 2 * 0.97 * math.cos(a), 0.10 + (h - 0.11) * math.sin(a))], 0.004, 3)
    for i in range(6):
        slab(s, m, q, w, 0.035, 0.014, (0, -d / 2 + d * i / 5, 0.012))
    spun(s, S("plaster", "d85020"), q, [(0, 0), (0.06, 0.02), (0.07, 0.09), (0.05, 0.15), (0.015, 0.19), (0, 0.20)], (0.45, -0.1, 0), RX(1.2), 14)
    rod(s, S("planks", "b89868"), q, [(0.33, -0.05, 0.05), (0.42, 0.1, 0.012), (0.5, 0.0, 0.012), (0.45, -0.1, 0.05)], 0.009, 5, 14)


def crab(s, q):
    m = S("plaster", s.r.choice(["b84020", "a03818", "c86030"]))
    blob(s, m, q, 0.17, 0.12, 0.045, s.r.random() * 9, 0.12, (0, 0, 0.028), 6, 16)
    for sx in (-1, 1):
        for i in range(3):
            y = -0.035 + 0.035 * i
            rod(s, m, q, [(sx * 0.07, y, 0.045), (sx * 0.13, y * 1.6, 0.062), (sx * 0.17, y * 2.3, 0.004)], [0.009, 0.007, 0.003], 5)
        rod(s, m, q, [(sx * 0.07, -0.045, 0.045), (sx * 0.12, -0.085, 0.055), (sx * 0.095, -0.125, 0.05)], [0.011, 0.012, 0.010], 6)
        for a in (-0.35, 0.35):
            g = q @ T(sx * 0.09, -0.125, 0.052) @ RZ(a - sx * 0.3)
            spun(s, m, g, [(0, 0.045), (0.016, 0.01), (0.012, -0.01), (0, -0.015)], (0, -0.02, 0), RX(HALF), 8)
        spun(s, S("canvas", "08080a"), q, [(0.008, 0), (0, 0.010)], (sx * 0.022, -0.056, 0.066), None, 6)


def starfish(s, q):
    m = S("plaster", s.r.choice(["d87840", "c05060", "b89050"]))
    for i in range(5):
        a = TAU * i / 5
        rod(s, m, q, [(0, 0, 0.018), (0.05 * math.cos(a), 0.05 * math.sin(a), 0.017), (0.11 * math.cos(a + 0.12), 0.11 * math.sin(a + 0.12), 0.007)], [0.028, 0.022, 0.006], 7)


def buoy(s, q):
    c, w = S("plates", s.r.choice(["c83828", "d87820", "3070a0"])), S("plates", "d8d4c8")
    g = q @ T(0, 0, 0.17) @ RX(1.25)
    spun(s, c, g, [(0, -0.20), (0.06, -0.19), (0.15, -0.10), (0.18, 0.0)], steps=22)
    spun(s, w, g, [(0.18, 0.0), (0.18, 0.06)], steps=22)
    spun(s, c, g, [(0.18, 0.06), (0.15, 0.14), (0.05, 0.22), (0.02, 0.23), (0.02, 0.34), (0, 0.34)], steps=22)
    hoop(s, S("plates", "8c8c90"), g, 0.05, 0.010, (0, 0, 0.36), None, 14)


def lifebuoy(s, q):
    """Hung on a wall."""
    for i in range(8):
        m = S("canvas", "c83020" if i % 2 else "d8d0c0")
        rod(s, m, q, [(0.24 * math.cos(TAU * (i + t / 5) / 8), -0.055, 0.24 * math.sin(TAU * (i + t / 5) / 8)) for t in range(6)], 0.052, 10)
    rod(s, S("planks", "b89868"), q, [(0.31 * math.cos(TAU * i / 32), -0.06 - 0.02 * math.sin(i * 1.57 + 0.8), 0.31 * math.sin(TAU * i / 32) - 0.015 * math.cos(i * 1.57)) for i in range(33)], 0.008, 5)


def net_floats(s, q):
    """A net dropped in a heap, its floats on it."""
    m, sd = S("canvas", s.r.choice(["5c7c6c", "8c8468"])), s.r.random() * 40
    at = lambda x, y: q @ Vector((x * (1 + 0.2 * noise.noise(Vector((y * 3, sd, 0)))), y * (1 + 0.2 * noise.noise(Vector((x * 3, sd, 4)))), 0.015 + 0.20 * max(0, (0.62 - math.hypot(x, y * 1.2)) / 0.62) * (0.8 + 0.6 * noise.noise(Vector((x * 5, y * 5, sd))))))   # noqa: E731
    for i in range(-9, 10):
        for g in (0, 1):
            pts = [(t, i / 9 * 0.8 + (t if g else -t) * 0.6) for t in [-0.55 + 1.1 * j / 14 for j in range(15)]]
            pts = [at(x, y) for x, y in pts if math.hypot(x, y) < 0.58]
            if len(pts) > 2:
                s.tube(m, pts, 0.0055, 3)
    for i in range(7):
        a = TAU * i / 7 + sd
        spun(s, S("plaster", s.r.choice(["d86028", "d8a030", "c03828"])), T(*at(0.48 * math.cos(a), 0.42 * math.sin(a))), [(0, 0), (0.04, 0.015), (0.045, 0.04), (0.03, 0.07), (0, 0.08)], steps=12)


def ice_chunks(s, q):
    for i in range(s.r.randint(2, 5)):
        k = s.r.uniform(0.07, 0.24)
        p = q @ Vector((s.r.uniform(-0.22, 0.22), s.r.uniform(-0.22, 0.22), -0.02))
        s.rock(S("ice", s.r.choice(["a8d0e8", "c0e0f0"])), p.x, p.y, p.z, k * 1.3, k, k * 0.9, s.r.random() * 99, 0.30, 3, s.r.random() * 6)


def footprints(s, q, n=6):
    """Somebody walked through here."""
    m = S("snow", "94a8c8")
    for i in range(n):
        g = q @ T(0.075 * (1 if i % 2 else -1), 0.24 * (i - n / 2), 0.006) @ RZ(0.12 * (1 if i % 2 else -1)) @ Matrix.Scale(0.62, 4)
        spun(s, m, g @ Matrix.Diagonal((0.055, 0.105, 1, 1)), [(1.0, 0.0), (0, 0.001)], (0, 0.35, 0), None, 14)
        spun(s, m, g @ Matrix.Diagonal((0.045, 0.055, 1, 1)), [(1.0, 0.0), (0, 0.001)], (0, -1.5, 0), None, 12)


def icicles(k=1.0):
    """Hanging in a row from something's edge (q: on the face of it)."""
    def make(s, q):
        m = S("ice", "b8dcf0")
        for i in range(s.r.randint(5, 9)):
            l, x = s.r.uniform(0.08, 0.36) * k, s.r.uniform(-0.28, 0.28) * k
            spun(s, m, q, [(0.020 * k, 0), (0.017 * k, -l * 0.3), (0.008 * k, -l * 0.7), (0, -l)], (x, -0.025, 0), None, 7)
    return make


def skis(s, q):
    for sx in (-1, 1):
        g = q @ T(0.09 * sx, 0, 0) @ RZ(0.06 * sx)
        grid(s, S("planks", "a03028"), [[g @ Vector((x, -0.8 + 1.7 * i / 16, 0.012 + 0.16 * max(0, (i / 16 - 0.86) / 0.14) ** 1.6)) for x in (-0.042, 0.042)] for i in range(17)])
        slab(s, S("canvas", "2c2c30"), g, 0.09, 0.10, 0.05, (0, 0.0, 0.035))
        rod(s, S("plates", "a8a8ac"), g, [(sx * 0.16, -0.5, 0.012), (sx * 0.2, 0.6, 0.014)], 0.008, 5)


# Of the desert and the fire

def pickaxe(s, q):
    rod(s, S("planks", "9c7448"), q, [(-0.42, 0, 0.022), (0.35, 0.0, 0.03)], [0.022, 0.018], 7)
    rod(s, S("plates", "6c6864"), q, [(0.26, -0.28, 0.012), (0.34, -0.13, 0.04), (0.36, 0.0, 0.05), (0.34, 0.13, 0.04), (0.26, 0.28, 0.012)], [0.006, 0.022, 0.028, 0.022, 0.006], 6, 14)


def tnt(s, q):
    m = S("plaster", "b02c20")
    for x, z in ((-0.045, 0.026), (0, 0.026), (0.045, 0.026), (-0.022, 0.066), (0.022, 0.066)):
        spun(s, m, q, [(0, -0.13), (0.023, -0.13), (0.023, 0.13), (0, 0.13)], (x, 0, z), RX(HALF), 10)
    for y in (-0.06, 0.06):
        rod(s, S("canvas", "2c241c"), q, [(-0.07, y, 0.02), (-0.045, y, 0.095), (0.045, y, 0.095), (0.07, y, 0.02), (-0.07, y, 0.02)], 0.007, 4)
    rod(s, S("planks", "d8c8a0"), q, [(0, 0.13, 0.066), (0.02, 0.22, 0.10), (0.10, 0.30, 0.03), (0.22, 0.28, 0.012), (0.30, 0.36, 0.012)], 0.006, 5, 18)


def snake(s, q):
    pts = [(0.055 * i - 0.35, 0.10 * math.sin(i * 0.95), 0.022) for i in range(14)]
    rr = [0.006 + 0.020 * math.sin(math.pi * min(1, 0.06 + i / 15)) ** 0.7 for i in range(14)]
    m, m2 = S("plaster", "a88040"), S("plaster", "4c3420")
    rod(s, m, q, pts, rr, 8, 40)
    for i in range(1, 13):
        hoop(s, m2, q, rr[i] * 0.98, 0.007, pts[i], RZ(math.cos(i * 0.95)) @ RZ(HALF), 10)
    g = q @ T(0.385, pts[-1][1] + 0.03, 0.028)
    blob(s, m, g, 0.075, 0.055, 0.026, 1, 0.05, (0.02, 0, -0.01), 6, 12)
    rod(s, S("plaster", "c02830"), g, [(0.05, 0, 0.004), (0.085, 0.006, 0.004)], 0.003, 3)


def scorpion(s, q):
    m = S("plaster", "4c2c18")
    for i in range(6):
        blob(s, m, q, 0.062 - 0.005 * i, 0.040, 0.026, i, 0.05, (0, -0.05 + 0.026 * i, 0.012), 5, 10)
    rod(s, m, q, [(0, 0.09, 0.02), (0, 0.15, 0.05), (0, 0.16, 0.11), (0, 0.11, 0.145), (0, 0.08, 0.125)], [0.012, 0.011, 0.010, 0.009, 0.003], 6, 16)
    for sx in (-1, 1):
        for i in range(4):
            rod(s, m, q, [(sx * 0.02, -0.04 + 0.03 * i, 0.02), (sx * 0.065, -0.05 + 0.04 * i, 0.035), (sx * 0.095, -0.06 + 0.05 * i, 0.002)], [0.005, 0.004, 0.002], 4)
        rod(s, m, q, [(sx * 0.02, -0.06, 0.02), (sx * 0.075, -0.09, 0.025), (sx * 0.05, -0.145, 0.02)], [0.008, 0.008, 0.012], 5)
        blob(s, m, q, 0.032, 0.055, 0.020, 3, 0.05, (sx * 0.045, -0.165, 0.008), 5, 9)


def nuggets(s, q):
    for i in range(7):
        k, p = s.r.uniform(0.025, 0.07), q @ Vector((s.r.gauss(0, 0.09), s.r.gauss(0, 0.09), 0))
        s.rock(S("brass", "e0a838"), p.x, p.y, p.z, k * 1.3, k, k * 0.8, i, 0.3, 2, i)


def crystals(face="8050d0", glow="b080ff", k=1.0, power=0.0):
    def make(s, q):
        kk = k * s.r.uniform(0.7, 1.35)
        for i in range(s.r.randint(4, 8)):
            a, e, l, r = s.r.uniform(0, TAU), abs(s.r.gauss(0, 0.45)), s.r.uniform(0.10, 0.34) * kk, s.r.uniform(0.016, 0.040) * kk
            g = q @ T(0.05 * kk * math.cos(a), 0.05 * kk * math.sin(a), -0.02) @ RZ(a) @ RY(e)
            m = Glow(glow, 0.5, "mirror") if i % 3 == 0 else S("ice", face)
            s.turned(m, 0, 0, 0, [(r * 0.8, 0), (r, l * 0.45), (r * 0.92, l * 0.74), (0, l)], 6, g, False)
        if power:
            p = q @ Vector((0, 0, 0.35))
            s.lamp(p.x, p.y, p.z, glow, power, 0.1, 0)
    return make


def ember_bed(s, q):
    for i in range(12):
        k, a, d = s.r.uniform(0.03, 0.08), s.r.uniform(0, TAU), abs(s.r.gauss(0, 0.12))
        p = q @ Vector((d * math.cos(a), d * math.sin(a), 0))
        s.rock(S("rock", "3c3030") if i % 3 else Glow("ff5a18", 2.2), p.x, p.y, p.z, k * 1.3, k, k * 0.8, i, 0.3, 2, i)


# Living things

def rat(s, q, tint="4c4440"):
    m, pink = S("canvas", tint), S("plaster", "b07870")
    g = q @ Matrix.Scale(1.25, 4)
    blob(s, m, g, 0.22, 0.105, 0.105, 2, 0.06, (-0.03, 0, 0.004), 9, 18)
    blob(s, m, g, 0.12, 0.066, 0.062, 5, 0.03, (0.105, 0, 0.022), 8, 14)
    spun(s, m, g, [(0.024, 0), (0.010, 0.042), (0, 0.050)], (0.145, 0, 0.044), RY(HALF), 10)
    spun(s, pink, g, [(0.006, 0), (0, 0.007)], (0.192, 0, 0.044), RY(HALF), 6)
    for sy in (-1, 1):
        spun(s, pink, g, [(0.018, 0), (0.018, 0.004), (0, 0.004)], (0.085, sy * 0.028, 0.085), RX(sy * -0.7) @ RY(-0.4), 10)
        spun(s, S("canvas", "050506"), g, [(0.006, 0), (0, 0.006)], (0.138, sy * 0.022, 0.066), RX(sy * -1.0), 6)
        for x in (-0.09, 0.07):
            rod(s, pink, g, [(x, sy * 0.04, 0.02), (x + 0.03, sy * 0.045, 0.005)], [0.009, 0.006], 5)
    rod(s, pink, g, [(-0.13, 0, 0.03), (-0.21, 0.03, 0.010), (-0.28, -0.02, 0.008), (-0.35, 0.03, 0.008)], [0.010, 0.007, 0.005, 0.002], 5, 18)


def bird(tint="1c1c24", beak="3c3830", eye=None, k=1.0, wing=None):
    """A crow, a pigeon or a gull, standing."""
    def make(s, q):
        m, w = S("canvas", tint), S("canvas", wing or tint)
        g = q @ Matrix.Scale(k * s.r.uniform(0.9, 1.1), 4) @ T(0, 0, 0.075)
        b = g @ RX(-0.35)
        spun(s, m, b @ Matrix.Diagonal((0.80, 1.0, 1.0, 1)), [(0, -0.12), (0.030, -0.105), (0.062, -0.04), (0.066, 0.02), (0.045, 0.075), (0.026, 0.10), (0, 0.108)], (0, 0.02, 0.065), RX(HALF), 16)
        spun(s, m, g, [(0, -0.042), (0.030, -0.028), (0.036, 0.0), (0.028, 0.026), (0, 0.040)], (0, -0.105, 0.150), None, 14)
        rod(s, m, g, [(0, -0.070, 0.095), (0, -0.100, 0.135)], [0.042, 0.030], 10)
        spun(s, S("plates", beak), g, [(0.013, 0), (0.008, 0.030), (0, 0.052)], (0, -0.135, 0.146), RX(HALF + 0.12), 8)
        for sx in (-1, 1):
            wide = lambda i: math.sin(math.pi * min(1.0, 0.16 + 0.84 * i / 7)) ** 0.6                       # noqa: E731 (folded over its back, crossing at the tail)
            rows = [[b @ Vector((sx * 0.078 * wide(i) * math.sin(HALF * (0.10 + 1.02 * j / 5)), -0.060 + 0.25 * i / 7, 0.066 + 0.012 * (i / 7) + 0.074 * wide(i) * math.cos(HALF * (0.10 + 1.02 * j / 5)))) for j in range(6)] for i in range(8)]
            grid(s, w, rows)
            spun(s, Glow(eye, 2.0) if eye else S("plaster", "d89020"), g, [(0.006, 0), (0, 0.005)], (sx * 0.031, -0.118, 0.158), RY(sx * HALF), 8)
            rod(s, S("plates", "8c5c38" if not eye else beak), g, [(sx * 0.024, 0.0, 0.0), (sx * 0.026, -0.005, -0.072)], 0.005, 4)
            for a in (-0.5, 0, 0.5):
                rod(s, S("plates", "8c5c38" if not eye else beak), g, [(sx * 0.026, -0.005, -0.071), (sx * 0.026 + 0.03 * math.sin(a), -0.005 - 0.034 * math.cos(a), -0.073)], 0.004, 3)
        slab(s, S("canvas", "24242a"), b, 0.060, 0.12, 0.010, (0, 0.185, 0.062))
    return make


crow = bird("1a1a22", "24242a", "ff5030")
pigeon = bird("4c5060", "4c4848", None, 0.80, "5c6070")
gull = bird("d8d8dc", "e0a030", None, 1.2, "8c98a8")


def frog(s, q, tint="4c8c3c"):
    m = S("plaster", tint)
    blob(s, m, q, 0.13, 0.15, 0.075, 3, 0.05, (0, 0.01, 0.004), 8, 16)
    blob(s, m, q, 0.11, 0.09, 0.055, 4, 0.03, (0, -0.055, 0.022), 7, 14)
    for sx in (-1, 1):
        spun(s, m, q, [(0.020, 0), (0.018, 0.012), (0, 0.022)], (sx * 0.034, -0.055, 0.064), None, 10)
        spun(s, S("plaster", "e0c040"), q, [(0.011, 0), (0, 0.007)], (sx * 0.046, -0.070, 0.074), RY(sx * 0.9) @ RX(0.5), 8)
        spun(s, S("canvas", "060606"), q, [(0.005, 0), (0, 0.004)], (sx * 0.051, -0.076, 0.077), RY(sx * 0.9) @ RX(0.5), 6)
        rod(s, m, q, [(sx * 0.05, 0.05, 0.02), (sx * 0.10, 0.0, 0.035), (sx * 0.085, 0.07, 0.008), (sx * 0.115, 0.01, 0.006)], [0.022, 0.018, 0.012, 0.008], 7)
        rod(s, m, q, [(sx * 0.045, -0.05, 0.03), (sx * 0.065, -0.075, 0.006), (sx * 0.075, -0.10, 0.005)], [0.012, 0.009, 0.006], 6)


def snail(s, q):
    m, sh = S("plaster", "a89070"), S("plaster", s.r.choice(["8c5030", "c89048", "7060a0"]))
    rod(s, m, q, [(0.08, 0, 0.006), (0, 0, 0.014), (-0.07, 0, 0.020), (-0.10, 0, 0.042)], [0.006, 0.020, 0.018, 0.013], 8, 16)
    for sy in (-1, 1):
        rod(s, m, q, [(-0.10, sy * 0.006, 0.048), (-0.125, sy * 0.016, 0.080)], [0.004, 0.005], 5)
    for i in range(18):
        a, r = i * 0.62, 0.052 * (1 - i / 21)
        p = (0.005 + (0.050 - 0.0024 * i) * 0.62 * math.cos(a), 0.0, 0.060 + (0.050 - 0.0024 * i) * 0.62 * math.sin(a))
        if i % 1 == 0:
            spun(s, sh, q, [(0, -r * 0.42), (r * 0.40, 0), (0, r * 0.42)], p, None, 9)


def moth(colour="ffd890"):
    def make(s, q):
        g = q @ RX(0.2)
        rod(s, S("canvas", "3c3024"), g, [(0, 0.035, 0.012), (0, -0.035, 0.014)], [0.004, 0.009], 6)
        for sx in (-1, 1):
            b = s.mesh(Glow(colour, 1.4))
            b.faces.new([b.verts.new(g @ Vector(p)) for p in ((0, -0.02, 0.014), (sx * 0.075, -0.05, 0.045), (sx * 0.080, 0.0, 0.042), (0, 0.012, 0.014))])
            b.faces.new([b.verts.new(g @ Vector(p)) for p in ((0, 0.01, 0.014), (sx * 0.060, 0.012, 0.036), (sx * 0.045, 0.055, 0.030), (0, 0.03, 0.013))])
    return make


def spider_web(s, q):
    """Across a corner of a wall."""
    m = S("plaster", "b0b4c0")
    k = s.r.uniform(0.28, 0.5)
    way = [(k * s.r.uniform(0.7, 1.1) * math.cos(TAU * i / 9), k * s.r.uniform(0.7, 1.1) * math.sin(TAU * i / 9)) for i in range(9)]
    for x, z in way:
        rod(s, m, q, [(0, -0.03, 0), (x, -0.015, z)], 0.0022, 3)
    for r in (0.2, 0.4, 0.6, 0.8):
        rod(s, m, q, [(x * r * (0.95 if i % 2 else 1), -0.03 + 0.012 * r, z * r) for i, (x, z) in enumerate(way + way[:1])], 0.0018, 3)
    blob(s, S("canvas", "0c0c10"), q @ T(0.03, -0.035, 0.05) @ RX(HALF), 0.03, 0.042, 0.018, 0, 0.0, (0, 0, 0), 5, 8)


# On walls

def meter(s, q):
    """An electricity meter in its box, its wires going up."""
    m = S("plates", "6c7478")
    box(s, m, q, 0.30, 0.13, 0.42, (0, -0.065, -0.21), 0.012)
    spun(s, S("ice", "a8b8b8"), q, [(0.095, 0), (0.090, 0.03), (0.05, 0.045), (0, 0.048)], (0, -0.13, 0.06), RX(HALF), 20)
    slab(s, S("plaster", "d8d4c4"), q, 0.11, 0.006, 0.045, (0, -0.180, 0.085))
    slab(s, S("plaster", "a02820"), q, 0.14, 0.004, 0.06, (0, -0.132, -0.13))
    for x in (-0.08, 0.0, 0.08):
        rod(s, S("concrete", "202024"), q, [(x, -0.05, 0.21), (x, -0.045, 0.50 + abs(x)), (x * 0.4, -0.03, 0.8)], 0.014, 6, 10)


def wall_vent(s, q):
    m, d = S("plates", "8c8c8c"), S("canvas", "0c0c10")
    w, h = s.r.choice([(0.55, 0.38), (0.42, 0.42), (0.7, 0.32)])
    box(s, m, q, w + 0.08, 0.05, h + 0.08, (0, -0.025, -h / 2 - 0.04), 0.008)
    slab(s, d, q, w, 0.012, h, (0, -0.048, 0))
    for i in range(int(h / 0.055)):
        slab(s, m, q @ T(0, -0.056, -h / 2 + 0.03 + 0.055 * i) @ RX(0.6), w, 0.045, 0.006)
    rod(s, S("concrete", "3c3430"), q, [(-w * 0.2, -0.004, -h / 2 - 0.05), (-w * 0.22, -0.004, -h / 2 - s.r.uniform(0.3, 0.7))], [0.05, 0.008], 4)


def wall_lamp(colour="ffc070", power=26, cage=True):
    def make(s, q):
        m = S("plates", "3c4044")
        spun(s, m, q, [(0.07, 0), (0.07, 0.03), (0.03, 0.04), (0.03, 0.09), (0.055, 0.09), (0.055, 0.12)], (0, 0, 0), RX(HALF), 14)
        spun(s, Glow(colour, 3.0), q, [(0.045, 0.12), (0.055, 0.17), (0.045, 0.23), (0, 0.25)], (0, 0, 0), RX(HALF), 12)
        if cage:
            for i in range(4):
                a = TAU * i / 4 + 0.4
                rod(s, m, q, [(0.058 * math.cos(a), -0.11, 0.058 * math.sin(a)), (0.070 * math.cos(a), -0.18, 0.070 * math.sin(a)), (0.045 * math.cos(a), -0.25, 0.045 * math.sin(a)), (0, -0.27, 0)], 0.005, 4)
            hoop(s, m, q, 0.070, 0.005, (0, -0.18, 0), None, 14)
        p = q @ Vector((0, -0.34, -0.02))
        s.lamp(p.x, p.y, p.z, colour, power, 0.07, 0)
    return make


def valve(tint="b03028"):
    """A wheel on a pipe that comes out of the wall and goes back in."""
    def make(s, q):
        m, r = S("plates", "7c7470"), 0.13
        rod(s, m, q, [(-0.30, 0.02, 0), (-0.30, -0.12, 0), (0.30, -0.12, 0), (0.30, 0.02, 0)], 0.036, 9)
        for x in (-0.30, 0.30, -0.12, 0.12):
            spun(s, m, q, [(0.055, -0.018), (0.055, 0.018)], (x, -0.12 if abs(x) < 0.2 else -0.03, 0), RY(HALF) if abs(x) < 0.2 else RX(HALF), 10)
        rod(s, m, q, [(0, -0.12, 0), (0, -0.25, 0)], 0.016, 7)
        hoop(s, S("plates", tint), q, r, 0.014, (0, -0.25, 0), None, 22)
        for i in range(4):
            a = TAU * i / 4 + 0.3
            rod(s, S("plates", tint), q, [(0, -0.25, 0), (r * math.cos(a), -0.25, r * math.sin(a))], 0.009, 5)
    return make


def gauge(s, q, colour="ffd8a0"):
    r = s.r.uniform(0.08, 0.14)
    m = S("brass", "b08848")
    spun(s, m, q, [(0, 0), (r, 0), (r, 0.05), (r * 1.10, 0.05), (r * 1.10, 0.066), (r * 0.94, 0.066), (r * 0.94, 0.058)], (0, 0, 0), RX(HALF), 24)
    spun(s, S("plaster", "d8ccb0"), q, [(r * 0.94, 0.058), (0, 0.058)], (0, 0, 0), RX(HALF), 24)
    for i in range(9):
        a = -2.2 + 4.4 * i / 8
        slab(s, S("plaster", "28201c"), q @ T(0, -0.060, 0) @ RY(a), 0.006, 0.002, r * 0.18, (0, 0, r * 0.76))
    slab(s, S("plaster", "b02020"), q @ T(0, -0.063, 0) @ RY(s.r.uniform(-1.8, 1.8)), 0.010, 0.003, r * 0.75, (0, 0, r * 0.28))
    rod(s, m, q, [(0, -0.02, -r), (0, -0.02, -r - 0.16), (0.10, -0.02, -r - 0.24)], 0.013, 6, 8)


def ivy(tints=("4c7040", "5c8048", "3c5c38"), l=1.6, size=0.055, n=4, stem="4c3c30"):
    """Hanging down the wall it's on, leaf by leaf."""
    def make(s, q):
        for j in range(n):
            x, z, pts = s.r.uniform(-0.25, 0.25), 0.0, []
            long = l * s.r.uniform(0.5, 1.1)
            while -z < long:
                pts.append(Vector((x, -0.016, z)))
                x += s.r.gauss(0, 0.05)
                z -= s.r.uniform(0.07, 0.13)
            if len(pts) < 3:
                continue
            s.tube(S("planks", stem), [q @ p for p in pts], [0.010, 0.004], 4)
            for p in pts:
                for _ in range(s.r.randint(2, 4)):
                    k = size * s.r.uniform(0.6, 1.3)
                    g = q @ T(p.x + s.r.gauss(0, 0.05), -0.03 - 0.03 * s.r.random(), p.z + s.r.gauss(0, 0.04)) @ RY(s.r.uniform(-0.8, 0.8)) @ RX(s.r.uniform(-0.7, 0.1))
                    b = s.mesh(S("grass", s.r.choice(tints)))
                    b.faces.new([b.verts.new(g @ Vector(c)) for c in ((0, 0, k * 0.5), (-k * 0.62, -0.004, k * 0.25), (-k * 0.35, 0.003, -k * 0.35), (0, -0.006, -k), (k * 0.35, 0.003, -k * 0.35), (k * 0.62, -0.004, k * 0.25))])
    return make


def patch(kind="plates", tint="7c7470"):
    """A plate riveted over whatever happened there."""
    def make(s, q):
        w, h, m = s.r.uniform(0.3, 0.7), s.r.uniform(0.25, 0.6), S(kind, tint)
        g = q @ RY(s.r.uniform(-0.12, 0.12))
        box(s, m, g, w, 0.02, h, (0, -0.010, -h / 2), 0.004)
        for i in range(int(w / 0.11) + 1):
            for sz in (-1, 1):
                spun(s, m, g, [(0.014, 0), (0.010, 0.010), (0, 0.013)], (-w / 2 + 0.03 + (w - 0.06) * i / max(1, int(w / 0.11)), -0.020, sz * (h / 2 - 0.03)), RX(HALF), 8)
        for i in range(1, int(h / 0.11)):
            for sx in (-1, 1):
                spun(s, m, g, [(0.014, 0), (0.010, 0.010), (0, 0.013)], (sx * (w / 2 - 0.03), -0.020, -h / 2 + h * i / int(h / 0.11)), RX(HALF), 8)
    return make


def bare_brick(tint="8a5444"):
    """Where the wall's face has come off: bricks standing out of it and one or two gone."""
    def make(s, q):
        for j in range(-3, 4):
            for i in range(-3, 4):
                x, z = 0.235 * i + 0.117 * (j % 2), 0.082 * j
                if math.hypot(x / 0.62, z / 0.27) > 0.8 + 0.3 * s.r.random():
                    continue
                if s.r.random() < 0.1:
                    slab(s, S("canvas", "0c0a0a"), q, 0.215, 0.006, 0.068, (x, -0.003, z))
                    continue
                g = q @ T(x, 0, z) @ RY(s.r.uniform(-0.02, 0.02))
                box(s, S("brick", s.r.choice([tint, tint, "7c4c40", "9a6450"])), g, 0.218, 0.05, 0.068, (0, -0.012 - s.r.uniform(0, 0.022), -0.034), 0.006)
    return make


def flyposter(s, q, words=None, tints=("c8b48c", "d8a038", "b83830", "4c8090", "c86a90")):
    """Pasted up, one over another, the corners gone."""
    for i in range(s.r.randint(1, 3)):
        w, h = s.r.uniform(0.28, 0.42), s.r.uniform(0.40, 0.58)
        g = q @ T(s.r.uniform(-0.18, 0.18), -0.004 - 0.004 * i, s.r.uniform(-0.12, 0.12)) @ RY(s.r.uniform(-0.09, 0.09))
        t = s.r.choice(tints)
        torn = s.r.choice([None, (1, -1), (-1, -1), (1, 1)])
        rows = []
        for a in range(7):
            row = []
            for b in range(6):
                x, z = (b / 5 - 0.5) * w, (0.5 - a / 6) * h
                lift = 0.0
                if torn and (b / 5 - 0.5) * torn[0] > 0.2 and (0.5 - a / 6) * torn[1] > 0.25:
                    lift, z = 0.05, z + 0.05 * -torn[1]
                row.append(g @ Vector((x, -lift, z)))
            rows.append(row)
        grid(s, S("plaster", t), rows)
        dark = S("plaster", "28242a" if t not in ("b83830",) else "e0d0a8")
        slab(s, dark, g, w * 0.86, 0.002, h * 0.40, (0, -0.003, h * 0.06))
        spun(s, S("plaster", t), g, [(w * 0.24, 0.0), (0, 0.001)], (0, -0.0045, h * 0.07), RX(HALF), 14)
        text(s, dark, words or s.r.choice(["FIGHT", "TONIGHT", "WANTED", "LIVE", "LOST CAT", "NO EXIT", "BIG NIGHT", "ROUND 2"]), g @ T(0, -0.004, h * 0.37), 0.085, 0.002, w * 0.84)
        for k in range(3):
            slab(s, dark, g, w * s.r.uniform(0.4, 0.8), 0.002, 0.012, (0, -0.003, -h * (0.24 + 0.07 * k)))


def picture_of(how="card", lit=0.05, h=0.5, names=None):
    """One of the game's own cards, framed (or, how "photo": somebody's portrait, gone brown)."""
    def make(s, q):
        name = names(s) if names else sc.some(s)
        if how == "photo":
            sc.framed(s, q @ T(0, -0.03, 0), h, name, "4a3020", lit, "photo")
        else:
            sc.framed(s, q @ T(0, -0.03, 0), h, name, "3c2820", lit)
    return make


def shelf_fungus(tints=("c89860", "a87848")):
    def make(s, q):
        for i in range(s.r.randint(2, 5)):
            r, z = s.r.uniform(0.07, 0.19), -0.12 * i + s.r.uniform(-0.04, 0.04)
            g = q @ T(s.r.uniform(-0.12, 0.12), 0, z)
            rows = [[g @ Vector((r * k * math.cos(a), -r * k * 0.85 * math.sin(a), zz * r)) for a in [math.pi * j / 12 for j in range(13)]] for k, zz in ((0.0, 0.22), (0.6, 0.20), (0.92, 0.08), (1.0, 0.0), (0.7, -0.08), (0, -0.2))]
            grid(s, S("planks", s.r.choice(tints)), rows)
            rod(s, S("plaster", "e0c8a0"), g, [(r * 0.99 * math.cos(a), -r * 0.85 * 0.99 * math.sin(a), 0.004) for a in [math.pi * j / 12 for j in range(13)]], 0.007, 4)
    return make


def roots(tint="5c4840", l=1.2):
    """Feeling their way down over what's in front of them."""
    def make(s, q):
        for j in range(4):
            pts, p = [], Vector((s.r.uniform(-0.2, 0.2), -0.02, 0.0))
            for i in range(8):
                pts.append(q @ p)
                p = p + Vector((s.r.gauss(0, 0.07), s.r.uniform(-0.012, 0.008), -l / 8 * s.r.uniform(0.6, 1.2)))
            s.tube(S("planks", tint), pts, [0.032, 0.024, 0.014, 0.004], 6, 20)
    return make


def chain_hung(s, q, l=None):
    l = l or s.r.uniform(0.5, 1.2)
    m = S("plates", "7c7470")
    spun(s, m, q, [(0.05, 0), (0.05, 0.015), (0.02, 0.02), (0.02, 0.07)], (0, 0, 0), RX(HALF), 10)
    n = int(l / 0.075)
    for i in range(n):
        s.ring(m, 0, 0, 0, 0.040, 0.010, q @ T(0, -0.07, -0.05 - 0.066 * i) @ RZ(HALF * (i % 2)) @ Matrix.Diagonal((0.72, 1, 1, 1)), 12)
    if s.r.random() < 0.6:
        rod(s, m, q, [(0, -0.07, -0.06 - 0.066 * n), (0, -0.07, -0.13 - 0.066 * n), (0.05, -0.07, -0.19 - 0.066 * n), (0.0, -0.07, -0.245 - 0.066 * n), (-0.055, -0.07, -0.20 - 0.066 * n)], [0.015, 0.017, 0.018, 0.015, 0.005], 8, 14)


def tools_hung(s, q):
    """A board of them."""
    slab(s, S("planks", "7c6048"), q, 0.9, 0.03, 0.56, (0, -0.015, 0))
    m, w = S("plates", "a0a0a4"), S("planks", "b08048")
    for i in range(6):
        x = -0.37 + 0.15 * i
        spun(s, S("plates", "5c5450"), q, [(0.006, 0), (0.006, 0.05), (0.011, 0.05), (0, 0.055)], (x, -0.03, 0.20), RX(HALF), 6)
        g = q @ T(x, -0.05, 0)
        if i % 3 == 0:
            slab(s, m, g, 0.030, 0.012, 0.28, (0, 0, 0.03))
            for a in (-0.5, 0.5):
                slab(s, m, g @ T(0, 0, 0.17) @ RY(a), 0.022, 0.013, 0.06, (0, 0, 0.022))
        elif i % 3 == 1:
            rod(s, w, g, [(0, 0, -0.20), (0, 0, 0.10)], [0.016, 0.012], 7)
            slab(s, m, g, 0.13, 0.03, 0.045, (0, 0, 0.12))
        else:
            slab(s, w, g, 0.09, 0.022, 0.07, (0, 0, 0.15))
            b = s.mesh(m)
            b.faces.new([b.verts.new(g @ Vector(c)) for c in ((-0.045, 0, 0.12), (0.045, 0, 0.12), (0.02, 0, -0.22), (-0.02, 0, -0.22))])


def extinguisher(s, q):
    m = S("plates", "b82820")
    spun(s, m, q, [(0, -0.22), (0.062, -0.22), (0.068, -0.20), (0.068, 0.10), (0.055, 0.15), (0.022, 0.17), (0.022, 0.20), (0, 0.20)], (0, -0.09, 0), None, 18)
    slab(s, S("plaster", "d8d4c8"), q, 0.07, 0.002, 0.12, (0, -0.159, 0.0))
    slab(s, S("plates", "2c2c30"), q, 0.03, 0.12, 0.018, (0, -0.12, 0.215))
    rod(s, S("concrete", "18181c"), q, [(0.02, -0.09, 0.18), (0.10, -0.09, 0.14), (0.095, -0.09, -0.05), (0.08, -0.10, -0.14)], [0.010, 0.010, 0.010, 0.020], 7, 14)
    slab(s, S("plates", "6c6c70"), q, 0.16, 0.03, 0.02, (0, -0.02, 0.05))


def washing(s, a, b, sag=0.35, n=8, tints=("a84038", "d8d0c0", "3c6a90", "c8a040", "5c5470", "8ca090"), line="8c8478"):
    """A line of washing between two points, still wet."""
    a, b = Vector(a), Vector(b)
    at = lambda t: a.lerp(b, t) - Vector((0, 0, sag * 4 * t * (1 - t)))      # noqa: E731
    s.tube(S("plaster", line), [at(i / 16) for i in range(17)], 0.008, 4)
    along = (b - a).normalized()
    turn = math.atan2(along.y, along.x)
    for i in range(n):
        t = (i + 0.7) / (n + 0.6)
        g, m, w = T(*at(t)) @ RZ(turn), S("canvas", s.r.choice(tints)), s.r.random()
        sway = s.r.uniform(-0.2, 0.2)
        if w < 0.45:                                                       # a shirt
            rows = [[g @ Vector((x * (0.26 - 0.02 * j), sway * j / 7 * 0.3 + 0.03 * math.sin(x * 7 + i + j * 0.4), -0.075 * j)) for x in (-1, -0.6, -0.2, 0.2, 0.6, 1)] for j in range(8)]
            grid(s, m, rows)
            for sx in (-1, 1):
                grid(s, m, [[g @ Vector((sx * (0.25 + 0.05 * k + c), sway * 0.1 * k, -0.01 - 0.13 * k)) for c in (0, 0.13)] for k in range(4)])
        elif w < 0.72:                                                     # trousers
            for sx in (-1, 1):
                grid(s, m, [[g @ Vector((sx * 0.095 + x * (0.085 - 0.004 * j), sway * j / 9 * 0.35 + 0.02 * math.sin(j + x * 4), -0.095 * j)) for x in (-1, 0, 1)] for j in range(10)])
        else:                                                              # a sheet
            k = s.r.uniform(0.36, 0.55)
            grid(s, m, [[g @ Vector((x * k, sway * j / 7 * 0.4 + 0.05 * math.sin(x * 6 + i), -0.10 * j - 0.03 * math.sin(x * 3) ** 2)) for x in [-1 + c / 5 for c in range(11)]] for j in range(8)])
        for x in (-0.17, 0.17):
            slab(s, S("planks", "c8a878"), g, 0.014, 0.020, 0.055, (x, 0, 0.012))


def bunting(s, a, b, sag=0.3, n=14, tints=("c03830", "d8b040", "3870a8", "d8d0c0", "48906c")):
    a, b = Vector(a), Vector(b)
    at = lambda t: a.lerp(b, t) - Vector((0, 0, sag * 4 * t * (1 - t)))      # noqa: E731
    s.tube(S("plaster", "8c8478"), [at(i / 16) for i in range(17)], 0.006, 4)
    for i in range(n):
        p, q = at((i + 0.2) / n), at((i + 0.8) / n)
        m = s.mesh(S("canvas", tints[i % len(tints)]))
        m.faces.new([m.verts.new(c) for c in (p, q, (p + q) / 2 + Vector((0, s.r.uniform(-0.06, 0.06), -0.26)))])


def fairy_lights(s, a, b, sag=0.3, n=16, colours=("ffb860",), power=0):
    a, b = Vector(a), Vector(b)
    at = lambda t: a.lerp(b, t) - Vector((0, 0, sag * 4 * t * (1 - t)))      # noqa: E731
    s.tube(S("plaster", "202024"), [at(i / 16) for i in range(17)], 0.007, 4)
    for i in range(n):
        p = at((i + 0.5) / n)
        c = colours[i % len(colours)]
        spun(s, S("plates", "2c2c30"), T(*p), [(0.014, -0.03), (0.014, 0)], steps=8)
        spun(s, Glow(c, 3.0), T(*p), [(0, -0.085), (0.020, -0.070), (0.024, -0.050), (0.013, -0.03)], steps=10)
        if power and i % 4 == 1:
            s.lamp(p.x, p.y, p.z - 0.12, c, power, 0.08, 0)


# ── Each place ───────────────────────────────────────────────────────────────

HARD = ("asphalt", "concrete", "cobble", "tiles", "roofing", "marble", "Pane", "blocks")
LOOSE = ("soil", "sand", "grass", "snow", "rock")
WALL = ("brick", "blocks", "concrete", "plaster", "plates", "corrugated", "planks", "marble", "rock")
RUBBISH = [newspaper, pizza, takeaway, spray, shards(), rag("6c4a44"), rag("4c5c6c"), boots, umbrella_dead]


@own
def alley(s, e):
    e.lamps([(-7.4, 5.0, 3.4, "7080ff", 170), (-6.6, 0.5, 3.0, "ff70b0", 110), (7.6, 4.5, 3.2, "50b0ff", 130), (-5.4, -3.6, 1.8, "ff60a0", 60)])
    e.runs(16, S("plates", "4c4c56"), 0.045, ("brick",), (1.2, 4.0), 0.55, S("plates", "2c2c34"), bends=2)
    e.runs(22, S("plaster", "1c1c22"), 0.014, ("brick",), (1.0, 3.4), 0.35, S("plates", "6c6c74"), bends=3)
    e.put(9, 0.34, meter, "side", ("brick",), (0.7, 4.5))
    e.put(9, 0.42, wall_vent, "side", ("brick",), (0.8, 5.5))
    e.put(8, 0.34, wall_lamp("ffb468", 34), "side", ("brick",), (1.6, 5.5))
    e.put(16, 0.36, flyposter, "side", ("brick",), (0.5, 3.6))
    e.put(18, 0.50, bare_brick("8a5a50"), "side", ("brick",), (0.3, 6))
    e.put(7, 0.30, ivy(l=1.8), "side", ("brick",), (1.6, 6))
    e.put(1, 0.62, trolley, nook=0.1, off=1.12)
    e.put(3, 0.34, milk_crate, nook=0.2)
    e.put(2, 0.40, telly, nook=0.2, off=1.12)
    e.put(1, 0.38, boombox, off=1.10)
    e.put(1, 0.42, skateboard)
    e.put(4, 0.34, cone)
    e.put(2, 0.46, manhole, on=HARD)
    e.put(26, 0.24, RUBBISH, nook=0.12)
    e.put(12, 0.26, bricks(), nook=0.12)
    e.put(34, 0.13, weeds(), nook=0.12)
    e.put(4, 0.24, rat, nook=0.12)
    e.put(10, 0.16, pigeon, "ledge", z=(0.4, 4.0))
    washing(s, (-6.0, 6.2, 5.2), (5.8, 7.4, 5.4), 0.5, 15)
    washing(s, (-5.6, 8.6, 6.3), (6.2, 8.8, 6.0), 0.4, 14)
    fairy_lights(s, (-5.2, 4.8, 4.7), (5.4, 5.6, 4.9), 0.45, 26, ("ffb860", "ff70a0", "60d0ff"), 5)


@own
def rooftop(s, e):
    e.lamps([(-7.5, 3.5, 2.6, "6080ff", 120), (7.2, 5.0, 2.8, "ff60b0", 90), (-6.5, -4.0, 1.8, "40a0ff", 70), (6.8, -3.2, 2.0, "8070ff", 80)])
    e.runs(12, S("plates", "5c6068"), 0.040, WALL, (0.9, 3.0), 0.4, S("plates", "34363c"), bends=2)
    e.runs(12, S("plaster", "1c1c22"), 0.013, WALL, (0.8, 3.0), 0.3, S("plates", "6c6c74"), bends=2)
    e.put(4, 0.34, meter, "side", ("brick", "concrete", "plates"), (0.5, 3))
    e.put(7, 0.40, wall_vent, "side", ("brick", "concrete", "plates"), (0.4, 4))
    e.put(7, 0.34, flyposter, "side", ("brick", "concrete"), (0.3, 3))
    e.put(8, 0.46, bare_brick("7c5a58"), "side", ("brick",), (0.2, 5))
    e.put(5, 0.30, wall_lamp("ffb468", 26), "side", ("brick", "concrete"), (0.7, 4))
    e.put(3, 0.34, milk_crate, nook=0.12)
    e.put(1, 0.38, boombox)
    e.put(1, 0.40, telly, nook=0.12, off=1.12)
    e.put(2, 0.36, toolbox)
    e.put(4, 0.24, bucket("7c8890"))
    e.put(5, 0.22, paint_tin)
    e.put(3, 0.36, bike_wheel, nook=0.12)
    e.put(22, 0.24, RUBBISH, nook=0.12)
    e.put(26, 0.13, weeds(h=0.20), nook=0.12)
    e.put(9, 0.20, ironmongery)
    e.put(6, 0.17, pigeon, off=1.10)
    e.put(10, 0.17, pigeon, "ledge", z=(0.4, 4.0))
    washing(s, (-7.4, 6.4, 2.9), (-2.6, 8.4, 3.0), 0.25, 8)
    fairy_lights(s, (-7.8, 4.6, 3.3), (0.2, 9.0, 3.4), 0.4, 24, ("ffb860", "ff70a0", "60d0ff"), 6)
    fairy_lights(s, (0.2, 9.0, 3.4), (8.0, 5.0, 3.5), 0.4, 24, ("60d0ff", "ffb860", "ff70a0"), 6)


@own
def crossroads(s, e):
    e.lamps([(-7.6, 4.0, 2.6, "ff9050", 200), (7.8, 4.4, 2.6, "ffa060", 200), (-7.6, -1.4, 2.2, "b050ff", 170), (7.6, -1.6, 2.2, "50a0ff", 170), (-6.0, -4.6, 1.6, "ff60b0", 90), (5.8, -4.4, 1.6, "40c0ff", 90)])
    for x, y, a, t in ((-9.2, 0.2, 1.50, "d0a020"), (9.6, -1.0, 1.66, "7a2430"), (-9.8, 4.9, 1.46, "2c4a6a")):       # cars left at the kerb, one of them a cab
        car(s, x, y, a, t, t == "d0a020")
    for x, y, a in ((-6.9, 1.6, 1.2), (6.9, 2.4, -1.3)):
        kiosk(s, x, y, a)
    e.put(2, 0.42, hydrant, on=HARD, off=1.14)
    e.put(3, 0.46, manhole, on=HARD)
    e.put(1, 0.62, trolley, off=1.12)
    e.put(3, 0.40, telly, off=1.12)
    e.put(5, 0.34, milk_crate)
    e.put(1, 0.42, skateboard)
    e.put(1, 0.38, boombox)
    e.put(3, 0.36, bike_wheel)
    e.put(6, 0.34, cone)
    e.put(44, 0.22, RUBBISH)
    e.put(10, 0.24, bricks())
    e.put(24, 0.13, weeds(), nook=0.12)
    e.put(5, 0.24, rat)
    e.put(9, 0.17, pigeon, off=1.12)
    e.put(8, 0.17, pigeon, "ledge", z=(0.3, 4.0))
    e.put(10, 0.34, flyposter, "side", None, (0.4, 3.2))
    fairy_lights(s, (-9.5, 5.4, 4.4), (-1.0, 9.2, 4.6), 0.6, 26, ("ffb860", "ff5080"), 8)
    fairy_lights(s, (1.0, 9.2, 4.6), (9.5, 5.4, 4.4), 0.6, 26, ("ffb860", "ff9040"), 8)


def car(s, x, y, turn, tint, cab=False):
    """One that still runs: what was dropped on it (wreck, uncrushed), its lamps on."""
    from set_dress import wreck
    wreck(s, x, y, 0, turn, tint, 0.0, int(x * 10))
    q = T(x, y, 0) @ RZ(turn)
    for sy in (-1, 1):
        spun(s, Glow("ffe0a0", 3.0), q, [(0, 0.03), (0.075, 0.0)], (-2.12, sy * 0.58, 0.62), RY(-HALF), 14)
        slab(s, Glow("ff2818", 2.6), q, 0.03, 0.26, 0.09, (2.13, sy * 0.56, 0.66))
    p = q @ Vector((-3.0, 0, 0.7))
    s.lamp(p.x, p.y, p.z, "ffd8a0", 90, 0.2, 0)
    if cab:
        box(s, S("plaster", "e8d8a0"), q, 0.22, 0.62, 0.17, (0.1, 0, 1.42), 0.02)
        slab(s, Glow("ffc040", 2.2), q, 0.19, 0.58, 0.12, (0.1, 0, 1.51))
        text(s, S("plaster", "1c1c20"), "TAXI", q @ T(-0.012, 0, 1.51) @ RZ(-HALF), 0.13, 0.01)
        for sy in (-1, 1):
            for i in range(16):
                slab(s, S("plaster", "18181c" if i % 2 else "e8e0c8"), q, 0.10, 0.006, 0.075, (-0.75 + 0.10 * i, sy * 0.896, 0.63))


def kiosk(s, x, y, a):
    """A newsstand: papers in rows, a lamp in it."""
    q, m = T(x, y, 0) @ RZ(a), S("planks", "3c5a4c")
    box(s, m, q, 1.7, 0.8, 0.9, bevel=0.015)
    for sx in (-1, 1):
        box(s, m, q, 0.09, 0.8, 2.1, (sx * 0.82, 0, 0), 0.012)
    box(s, m, q, 1.7, 0.08, 2.1, (0, 0.37, 0), 0.012)
    rows = [[q @ Vector((x_, -0.75 + 1.25 * j / 6, 2.02 + 0.32 * j / 6 + 0.03 * math.cos(x_ * 14))) for x_ in [-1.0 + 2.0 * i / 40 for i in range(41)]] for j in range(7)]
    for i in range(0, 40, 4):
        grid(s, S("canvas", "a82c34" if (i // 4) % 2 else "d8ccb4"), [r[i:i + 5] for r in rows])
    for i in range(6):
        for j in range(3):
            c = q @ T(-0.66 + 0.265 * i, -0.33 + 0.15 * j, 0.95 + 0.10 * j) @ RX(-0.9)
            slab(s, S("plaster", s.r.choice(["d8d0b8", "c85040", "4c88a8", "d8a840", "a0608c"])), c, 0.23, 0.012, 0.30)
            who = s.r.choice(sorted(sc.FACES))                               # (somebody on the cover, the name across the top)
            sc.pic(s, c @ T(0, -0.0075, -0.028), 0.21, 0.225, who, 0.0, "card", sc.portrait(who, 0.21 / 0.225, 2.6))
            slab(s, S("plaster", s.r.choice(["e8d040", "e8e0d0", "d83c30", "40b0d0"])), c, 0.19, 0.004, 0.036, (0, -0.0075, 0.118))
    for i in range(9):
        slab(s, S("plaster", s.r.choice(["d8d0b8", "c85040", "4c88a8", "d8a840"])), q @ T(-0.68 + 0.17 * i, 0.30, 1.55), 0.15, 0.012, 0.21)
    p = q @ Vector((0, -0.2, 1.85))
    spun(s, Glow("ffd890", 3.0), T(*p), [(0, -0.05), (0.045, 0), (0, 0.05)], steps=12)
    s.lamp(p.x, p.y, p.z - 0.1, "ffc880", 34, 0.1, 0)


@own
def base(s, e):
    e.lamps([(-9.0, 3.6, 2.8, "ffd090", 260), (9.0, 2.2, 2.8, "ffd090", 240), (-7.6, -2.0, 2.0, "b0ff80", 90), (7.6, -4.2, 1.8, "ffd090", 110), (0.0, 9.6, 3.0, "ffd8a0", 200), (-10.0, 8.6, 4.0, "b0c8ff", 300), (10.0, 8.6, 4.0, "b0c8ff", 300)])
    e.put(8, 0.28, jerrycan(), nook=0.05)
    e.put(12, 0.26, ammo_box)
    e.put(8, 0.22, helmet())
    e.put(9, 0.12, grenade)
    e.put(18, 0.20, shells_)
    e.put(3, 0.36, radio_set, off=1.12)
    e.put(4, 0.40, crate_open("7c8860", lambda s_, q: [grenade(s_, q @ T(-0.16 + 0.11 * i, 0.05 * (-1) ** i, 0)) for i in range(4)]))
    e.put(3, 0.36, toolbox)
    e.put(6, 0.24, boots)
    e.put(6, 0.22, spanner)
    e.put(16, 0.22, [rag("5c6440"), rag("4c5438"), newspaper, takeaway])
    e.put(16, 0.24, board("6c6048"))
    e.put(40, 0.20, pebbles("8c8c80", "concrete", 7))
    e.put(34, 0.13, weeds(("7c8850", "6c7844", "8c8c58"), 0.24))
    e.put(8, 0.17, crow, "ledge", z=(0.3, 4.0))
    e.put(14, 0.12, ammo_box, "ledge", z=(0.3, 1.6))
    e.put(7, 0.13, helmet(), "ledge", z=(0.3, 1.8))
    e.put(10, 0.34, lambda s_, q: flyposter(s_, q, s_.r.choice(["ENLIST", "KEEP OUT", "SECTOR 7", "HOLD IT"]), ("8c8c60", "a89868", "7c8468")), "side", None, (0.3, 3))
    e.put(5, 0.46, mine_sign, off=1.14)


def mine_sign(s, q):
    rod(s, S("planks", "7c6848"), q, [(0, 0, 0), (0.02, 0, 0.72)], [0.028, 0.022], 7)
    b = s.mesh(S("plates", "a82c20"))
    g = q @ T(0.02, -0.04, 0.72) @ RY(0.12)
    b.faces.new([b.verts.new(g @ Vector(p)) for p in ((-0.27, 0, 0.16), (0.27, 0, 0.16), (0, 0, -0.30))])
    text(s, S("plaster", "d8d0b8"), "MINES", g @ T(0, -0.006, 0.09), 0.11, 0.003)
    spun(s, S("plaster", "d8d0b8"), g, [(0.045, 0), (0, 0.004)], (0, -0.004, -0.06), RX(HALF), 14)


@own
def junkyard(s, e):
    e.lamps([(-8.4, 3.4, 3.4, "ffc890", 260), (8.4, 2.6, 3.4, "ffc890", 230), (-7.8, -3.0, 2.8, "90b0ff", 130), (7.4, -4.4, 2.4, "ff9850", 110), (0.5, 8.4, 3.0, "ffd0a0", 170)])
    e.put(3, 0.62, trolley, nook=0.05, off=1.12)
    e.put(5, 0.40, telly, off=1.10)
    e.put(4, 0.36, bike_wheel)
    e.put(4, 0.36, toolbox)
    e.put(26, 0.20, ironmongery)
    e.put(12, 0.20, spanner)
    e.put(6, 0.22, hammer)
    e.put(8, 0.26, bucket("8c7468"))
    e.put(6, 0.26, jerrycan("a03828"))
    e.put(7, 0.22, paint_tin)
    e.put(26, 0.22, RUBBISH)
    e.put(18, 0.24, board("7c6450"))
    e.put(12, 0.24, bricks())
    e.put(44, 0.13, weeds(("a89c58", "8c8448", "b8a868"), 0.28))
    e.put(6, 0.24, rat)
    e.put(10, 0.18, crow, "ledge", z=(0.5, 5.0))
    e.put(16, 0.20, ironmongery, "ledge", ("Paint",), (0.4, 3))
    e.put(9, 0.24, [rag("6c4a44"), rag("4c5c6c"), board("7c6450")], "ledge", ("Paint",), (0.4, 3))
    e.put(5, 0.26, lambda s_, q: spun(s_, S("plates", "b0b0b4"), q, [(0, 0.06), (0.05, 0.055), (0.07, 0.02), (0.15, 0.04), (0.19, 0.0)], steps=20), "ledge", ("Paint",), (0.4, 3))
    e.put(1, 0.5, bathtub, off=1.15)
    e.put(6, 0.34, flyposter, "side", ("corrugated", "plates"), (0.4, 3))


def bathtub(s, q):
    m, w = S("marble", "c8c4bc"), 0.36
    rows = []
    for z, k in ((0.50, 1.10), (0.52, 1.06), (0.50, 0.98), (0.30, 0.90), (0.16, 0.72), (0.14, 0.0)):
        rows.append([q @ Vector((0.72 * k * math.copysign(abs(math.cos(a)) ** 0.6, math.cos(a)), w * k * math.copysign(abs(math.sin(a)) ** 0.8, math.sin(a)), z)) for a in [TAU * i / 32 for i in range(33)]])
    grid(s, m, rows)
    grid(s, m, [rows[0]] + [[q @ Vector((0.72 * k * math.copysign(abs(math.cos(a)) ** 0.6, math.cos(a)), w * k * math.copysign(abs(math.sin(a)) ** 0.8, math.sin(a)), z)) for a in [TAU * i / 32 for i in range(33)]] for z, k in ((0.46, 1.02), (0.25, 0.92), (0.09, 0.6))])
    for sx in (-1, 1):
        for sy in (-1, 1):
            rod(s, S("brass", "a08048"), q, [(sx * 0.45, sy * 0.2, 0.14), (sx * 0.52, sy * 0.26, 0.06), (sx * 0.50, sy * 0.27, 0.0)], [0.03, 0.02, 0.03], 7)
    weeds(("a89c58", "8c8448"), 0.5)(s, q @ T(0.2, 0, 0.16))


@own
def docks(s, e):
    e.lamps([(-8.0, 3.0, 2.4, "ffb060", 200), (8.2, 2.0, 2.4, "ffb060", 200), (-7.6, -3.0, 1.6, "ffb870", 110), (7.4, -4.0, 1.6, "ffb870", 110)])
    e.put(4, 0.50, crab_pot, on=("planks",), off=1.10)
    e.put(3, 0.52, net_floats, on=("planks",), off=1.10)
    e.put(7, 0.30, buoy, on=("planks",))
    e.put(9, 0.18, crab, on=("planks", "rock"))
    e.put(10, 0.15, starfish, on=("planks", "rock"))
    e.put(5, 0.20, gull, on=("planks",), off=1.12)
    e.put(9, 0.18, gull, "ledge", z=(0.3, 4.5))
    e.put(5, 0.26, bucket("7c8890", "98a4b0"), on=("planks",))
    e.put(4, 0.40, crate_open("9a8064", bottles_in), on=("planks",))
    e.put(4, 0.28, lambda s_, q: coil_rope(s_, q), on=("planks",))
    e.put(8, 0.22, boots, on=("planks",))
    e.put(9, 0.22, [rag("8c3830"), rag("4c6070"), rag("a89878")], on=("planks",))
    e.put(18, 0.24, board("6c5848"), on=("planks",))
    e.put(5, 0.22, hammer, on=("planks",))
    e.put(22, 0.16, coins_("c0a058", 5), on=("planks",))
    e.put(5, 0.36, lifebuoy, "side", ("planks", "corrugated"), (0.7, 3.4))
    e.put(5, 0.30, chain_hung, "side", ("planks", "corrugated"), (1.0, 3.4))
    e.put(5, 0.36, lambda s_, q: flyposter(s_, q, s_.r.choice(["WANTED", "REWARD", "FRESH EELS", "NO SWIMMING"]), ("c8b48c", "b89c70")), "side", ("planks", "corrugated"), (0.7, 3))
    e.put(7, 0.24, bucket("8c7468"), on=("planks",))
    fairy_lights(s, (-6.4, 6.0, 3.0), (0.4, 9.4, 3.2), 0.5, 18, ("ffb050",), 7)


def coil_rope(s, q):
    pts, n = [], 88
    for i in range(n):
        a, k = TAU * i / 22, i / n
        r = 0.27 - 0.03 * (i // 22) + 0.012 * math.sin(i * 1.3)
        pts.append((r * math.cos(a), r * math.sin(a), 0.026 + 0.045 * k * 3))
    rod(s, S("planks", "b89c70"), q, pts + [(0.42, 0.1, 0.02), (0.62, 0.02, 0.02)], 0.024, 7)


@own
def crypt(s, e):
    e.lamps([(-8.0, 5.0, 3.0, "b060ff", 120), (8.0, 4.5, 3.0, "b060ff", 120)])
    st = ("concrete", "blocks", "marble", "cobble")
    e.put(26, 0.17, candle_stub("ffb060"))
    e.put(20, 0.15, candle_stub("d080ff", "c0a8d0"), "ledge", st, (0.3, 3.2))
    e.put(10, 0.24, book)
    e.put(8, 0.24, scroll)
    e.put(9, 0.20, coins_())
    e.put(8, 0.15, goblet)
    e.put(5, 0.24, rat)
    e.put(8, 0.17, crow, "ledge", st, (0.5, 4))
    e.put(30, 0.18, pebbles("8c80a0", "blocks", 7))
    e.put(12, 0.36, spider_web, "side", st, (0.4, 4.5))
    e.put(10, 0.32, chain_hung, "side", st, (1.0, 4.5))
    e.put(12, 0.40, ivy(("5c4870", "4c5c50", "6c4c80"), 1.5, 0.05), "side", st, (1.2, 6))
    e.put(10, 0.34, roots("4c4048", 1.3), "side", st, (1.0, 6))
    e.put(6, 0.22, bouquet)


def goblet(s, q):
    lying = s.r.random() < 0.4
    g = q @ T(0, 0, 0.055) @ RX(HALF) if lying else q
    spun(s, S("brass", s.r.choice(["d0a050", "b8b8c0"])), g, [(0, 0), (0.05, 0), (0.05, 0.010), (0.014, 0.022), (0.011, 0.075), (0.020, 0.085), (0.046, 0.105), (0.055, 0.145), (0.050, 0.185), (0.046, 0.183), (0.048, 0.145), (0, 0.105)], steps=18)
    if lying:
        spun(s, S("plaster", "4c0c14"), q, [(0.14, 0.001), (0, 0.003)], (0, -0.28, 0), None, 9)


def bouquet(s, q):
    for i in range(9):
        a, l = s.r.uniform(-0.45, 0.45), s.r.uniform(0.22, 0.34)
        p = Vector((math.sin(a) * l, math.cos(a) * l, 0.03 + 0.03 * (i % 3)))
        rod(s, S("grass", "4c6440"), q, [(0, 0, 0.02), p], 0.005, 4)
        spun(s, S("plaster", s.r.choice(["a82040", "d8c8d0", "7c3078"])), q, [(0, -0.015), (0.022, -0.004), (0.028, 0.010), (0.016, 0.024), (0, 0.018)], p, RX(-1.1), 9)
    rod(s, S("canvas", "d8c8b0"), q, [(-0.03, 0.05, 0.03), (0.03, 0.05, 0.04)], 0.022, 7)


@own
def graveyard(s, e):
    e.lamps([(-8.2, 2.6, 2.4, "60ffb0", 110), (8.4, 1.8, 2.4, "ffb060", 130), (-7.0, -4.4, 1.6, "ffb060", 80), (6.6, -4.6, 1.8, "60ffb0", 80), (-7.6, 7.0, 3.0, "80a0ff", 130), (7.6, 7.2, 3.0, "80a0ff", 130)])
    st = ("concrete", "blocks", "marble", "rock", "cobble", "plaster")
    e.put(18, 0.17, candle_stub("ffb060"), off=1.08)
    e.put(12, 0.13, candle_stub("80ffc0", "b8d0c0"), "ledge", st, (0.3, 2.4))
    e.put(12, 0.26, bouquet)
    e.put(16, 0.18, crow, "ledge", None, (0.3, 4.5))
    e.put(7, 0.18, crow, off=1.12)
    e.put(4, 0.36, spade)
    e.put(4, 0.24, rat)
    e.put(34, 0.20, leaf_drift(["8c6030", "a07838", "6c4c2c", "7c7040"], 20))
    e.put(36, 0.13, weeds(("5c7850", "6c8860", "4c6848"), 0.32, "c8c0d8"))
    e.put(20, 0.18, pebbles("8c949c", "blocks", 6))
    e.put(14, 0.34, ivy(("4c7040", "5c8048", "3c5c38"), 0.9), "side", st, (0.5, 5))
    e.put(8, 0.30, spider_web, "side", st + ("plates",), (0.4, 3.5))
    e.put(10, 0.16, toadstools("c04030"))


def spade(s, q):
    """Stood in the ground, its earth beside it."""
    g = q @ RX(0.16)
    rod(s, S("planks", "8c6c48"), g, [(0, 0, 0.18), (0, 0, 0.95)], 0.018, 7)
    rod(s, S("planks", "8c6c48"), g, [(-0.07, 0, 0.97), (0.07, 0, 0.97)], 0.016, 6)
    slab(s, S("plates", "8c8c90"), g, 0.18, 0.012, 0.24, (0, 0, 0.10))
    blob(s, S("soil", "7c6450"), q, 0.55, 0.42, 0.18, 4, 0.35, (0.32, 0.10, -0.02))


def toadstools(cap="c04030", glow=None):
    def make(s, q):
        for i in range(s.r.randint(2, 5)):
            h, r = s.r.uniform(0.05, 0.14), s.r.uniform(0.03, 0.065)
            g = q @ T(s.r.uniform(-0.11, 0.11), s.r.uniform(-0.11, 0.11), 0)
            rod(s, S("plaster", "d8ccb4"), g, [(0, 0, 0), (0.006, 0, h)], [0.014, 0.010], 7)
            spun(s, Glow(glow, 0.8) if glow else S("plaster", cap), g, [(r * 0.8, -0.006), (r, 0.0), (r * 0.82, r * 0.42), (r * 0.4, r * 0.66), (0, r * 0.72)], (0.006, 0, h), None, 14)
            for j in range(5):
                a = TAU * j / 5 + i
                spun(s, S("plaster", "e0d8c8"), g, [(r * 0.12, 0), (0, 0.004)], (0.006 + r * 0.6 * math.cos(a), r * 0.6 * math.sin(a), h + r * 0.55), None, 6)
    return make


@own
def clocktower(s, e):
    e.lamps([(-7.4, 4.0, 3.0, "ffc070", 120), (7.4, 3.6, 3.0, "ffc070", 120), (-6.8, -3.4, 2.0, "ffb060", 80), (6.4, -4.2, 2.0, "ffb060", 80)])
    st = ("brick", "blocks", "plaster", "planks", "concrete")
    fl = ("planks", "brass", "tiles", "concrete", "marble", "blocks")
    e.runs(14, S("brass", "b08848"), 0.032, st, (0.8, 3.0), 0.5, S("brass", "7c5c30"), bends=3)
    e.runs(8, S("plates", "7c5844"), 0.050, st, (1.0, 3.2), 0.6, S("plates", "4c3c30"), bends=2)
    e.put(20, 0.26, gauge, "side", st, (0.5, 4.5))
    e.put(5, 0.42, valve(), "side", st, (0.5, 3.5))
    e.put(4, 0.56, tools_hung, "side", st, (0.7, 3.2))
    e.put(11, 0.34, dial_clock, "side", st, (0.8, 5))
    e.put(6, 0.32, chain_hung, "side", st, (1.4, 5))
    e.put(8, 0.30, wall_lamp("ffc070", 24, False), "side", st, (1.2, 4.5))
    e.put(30, 0.18, little_gears, on=fl)
    e.put(12, 0.20, ironmongery, on=fl)
    e.put(8, 0.20, spanner, on=fl)
    e.put(5, 0.22, hammer, on=fl)
    e.put(4, 0.36, toolbox, on=fl, off=1.10)
    e.put(8, 0.20, oilcan, on=fl)
    e.put(8, 0.24, [scroll, book, newspaper], on=fl)
    e.put(9, 0.22, [rag("8c3830"), rag("a89878")], on=fl)
    e.put(4, 0.42, crate_open("8c7050", lambda s_, q: [little_gears(s_, q @ T(-0.12 + 0.12 * i, 0, 0)) for i in range(3)]), on=fl, off=1.12)
    e.put(8, 0.17, pigeon, "ledge", None, (0.6, 5))
    e.put(12, 0.17, little_gears, "ledge", None, (0.3, 2.2))
    e.put(5, 0.16, dial_small, "ledge", None, (0.3, 2.2))


def little_gears(s, q):
    for i in range(s.r.randint(2, 5)):
        r, m = s.r.uniform(0.04, 0.11), S("brass", s.r.choice(["c8a058", "a07840", "b08c60"]))
        p = q @ Vector((s.r.uniform(-0.12, 0.12), s.r.uniform(-0.12, 0.12), 0.014 + 0.022 * i))
        s.gear(m, p.x, p.y, p.z, r, 0.020, max(9, int(r * 170)), RX(HALF + s.r.uniform(-0.2, 0.2)))


def dial_small(s, q):
    """An alarm clock."""
    g, m = q @ T(0, 0, 0.115), S("brass", "c8a058")
    spun(s, m, g, [(0, -0.035), (0.09, -0.035), (0.095, 0.0), (0.09, 0.035), (0.083, 0.035)], (0, 0, 0), RX(HALF), 22)
    spun(s, S("plaster", "d8ccb0"), g, [(0.083, 0.030), (0, 0.030)], (0, 0, 0), RX(HALF), 22)
    for a, l in ((0.6, 0.05), (-1.1, 0.068)):
        slab(s, S("plaster", "28201c"), g @ T(0, -0.034, 0) @ RY(a), 0.006, 0.003, l, (0, 0, l / 2))
    for sx in (-1, 1):
        spun(s, m, g, [(0.035, 0), (0.030, 0.02), (0, 0.032)], (sx * 0.05, 0, 0.085), RY(sx * 0.5), 12)
        rod(s, m, g, [(sx * 0.05, 0, -0.07), (sx * 0.075, 0, -0.115)], 0.007, 5)


def dial_clock(s, q):
    r, m = s.r.uniform(0.16, 0.34), S("brass", s.r.choice(["c8a058", "a07840"]))
    spun(s, m, q, [(0, 0), (r, 0), (r * 1.02, 0.05), (r * 1.10, 0.055), (r * 1.10, 0.075), (r * 0.95, 0.080), (r * 0.94, 0.06)], (0, 0, 0), RX(HALF), 30)
    spun(s, S("plaster", s.r.choice(["d8ccb0", "c8b890", "e0d8c8"])), q, [(r * 0.94, 0.06), (0, 0.06)], (0, 0, 0), RX(HALF), 30)
    for i in range(12):
        slab(s, S("plaster", "28201c"), q @ T(0, -0.063, 0) @ RY(TAU * i / 12), 0.018 if i % 3 == 0 else 0.009, 0.003, r * 0.16, (0, 0, r * 0.80))
    a = s.r.uniform(0, TAU)
    for w, l, b in ((0.022, 0.5, a), (0.014, 0.78, a * 12)):
        slab(s, S("plaster", "28201c"), q @ T(0, -0.068, 0) @ RY(b), w, 0.004, r * l, (0, 0, r * l * 0.42))


def oilcan(s, q):
    m = S("brass", "b07840")
    spun(s, m, q, [(0, 0), (0.075, 0), (0.078, 0.01), (0.070, 0.07), (0.030, 0.115), (0.016, 0.125)], steps=18)
    rod(s, m, q, [(0, 0, 0.12), (0.02, 0, 0.18), (0.15, 0, 0.26)], [0.015, 0.010, 0.004], 7, 12)
    rod(s, m, q, [(-0.03, 0, 0.11), (-0.10, 0, 0.12), (-0.10, 0, 0.03), (-0.072, 0, 0.02)], 0.007, 5, 12)


@own
def frozen(s, e):
    ic, sn = ("ice",), ("snow",)
    e.lamps([(-8.0, 2.0, 2.4, "ffb060", 90), (8.0, 1.0, 2.4, "ffb060", 90)])
    e.put(13, 0.34, lambda s_, q: footprints(s_, q, 9), on=sn)
    e.put(6, 0.34, lambda s_, q: footprints(s_, q, 9), "slope", sn)
    e.put(26, 0.28, ice_chunks, on=ic + sn)
    e.put(40, 0.28, lambda s_, q: blob(s_, S("snow", "c8d4e4"), q, s_.r.uniform(0.2, 0.6), s_.r.uniform(0.2, 0.5), s_.r.uniform(0.06, 0.16), s_.r.random() * 50, 0.4), "any", sn)
    e.put(46, 0.20, icicles(1.3), "side", None, (0.3, 5))
    e.put(20, 0.24, crystals("a8d0e8", "80d0ff", 1.3), "slope", sn)
    e.put(26, 0.20, dry_twigs, "slope", sn)
    e.put(5, 0.34, penguin, on=sn + ic, off=1.10)
    e.put(9, 0.26, penguin, "slope", sn, off=1.10)
    e.put(2, 0.50, skis, on=sn, off=1.10)
    e.put(3, 0.30, pickaxe, on=sn + ic)
    e.put(5, 0.22, boots, on=sn + ic)
    e.put(4, 0.24, bucket("7c8890", "98a4b0"), on=sn + ic)
    e.put(8, 0.17, crow, "ledge", None, (0.3, 4))
    e.put(20, 0.24, lambda s_, q: s_.rock(S("rock", "6c747c"), q.translation.x, q.translation.y, q.translation.z - 0.06, s_.r.uniform(0.2, 0.5), s_.r.uniform(0.2, 0.4), s_.r.uniform(0.15, 0.4), s_.r.random() * 99, 0.35, 3, s_.r.random() * 6), "slope", sn)


def dry_twigs(s, q):
    q = T(*q.translation) @ RZ(s.r.uniform(0, TAU))
    for i in range(6):
        a, l = s.r.uniform(0, TAU), s.r.uniform(0.2, 0.5)
        p = Vector((math.cos(a) * l * 0.4, math.sin(a) * l * 0.4, l))
        rod(s, S("planks", "5c4a40"), q, [(0, 0, -0.04), p * 0.5 + Vector((0.02, 0, 0)), p], [0.008, 0.005, 0.002], 4)
        rod(s, S("planks", "5c4a40"), q, [p * 0.6, p * 0.8 + Vector((0.06, 0.03, 0.02))], [0.004, 0.001], 3)
        spun(s, S("plaster", "b02828"), q, [(0, -0.012), (0.012, 0), (0, 0.012)], p, None, 7)


def penguin(s, q):
    q = T(*q.translation) @ RZ(s.r.uniform(-2.2, 2.2)) @ Matrix.Scale(s.r.uniform(0.9, 1.35), 4)
    d, w, o = S("canvas", "14161e"), S("canvas", "d8d8d4"), S("plaster", "e09030")
    spun(s, d, q, [(0, 0.0), (0.10, 0.01), (0.135, 0.09), (0.125, 0.22), (0.090, 0.33), (0.075, 0.38), (0.078, 0.42), (0.055, 0.475), (0, 0.495)], steps=20)
    spun(s, w, q @ Matrix.Diagonal((0.80, 0.94, 0.90, 1)), [(0, 0.02), (0.10, 0.02), (0.135, 0.09), (0.125, 0.22), (0.080, 0.35), (0, 0.36)], (0, -0.030, 0.02), None, 18)
    spun(s, o, q, [(0.018, 0), (0, 0.065)], (0, -0.070, 0.425), RX(HALF + 0.1), 8)
    for sx in (-1, 1):
        spun(s, S("plaster", "e8e0c8"), q, [(0.013, 0), (0, 0.006)], (sx * 0.042, -0.060, 0.440), RZ(sx * 0.6) @ RX(HALF), 8)
        spun(s, S("canvas", "050506"), q, [(0.006, 0), (0, 0.005)], (sx * 0.044, -0.066, 0.440), RZ(sx * 0.6) @ RX(HALF), 6)
        rod(s, d, q, [(sx * 0.10, 0, 0.32), (sx * 0.165, -0.01, 0.22), (sx * 0.185, -0.02, 0.12)], [0.022, 0.024, 0.008], 7)
        blob(s, o, q, 0.075, 0.13, 0.022, 0, 0.1, (sx * 0.055, -0.06, 0), 4, 10)


@own
def casino(s, e):
    e.lamps([(-7.6, 3.4, 3.0, "ffc880", 150), (7.6, 3.0, 3.0, "ffc880", 150), (-7.0, -3.4, 2.2, "ff9070", 90), (6.8, -3.8, 2.2, "ff9070", 90)])
    fl = ("carpet", "planks", "marble", "tiles")
    wl = ("planks", "plaster", "marble", "canvas", "blocks", "concrete")
    e.put(24, 0.17, chips_)
    e.put(16, 0.20, cards_)
    e.put(12, 0.16, cocktail)
    e.put(10, 0.18, coins_())
    e.put(9, 0.18, dice_)
    e.put(8, 0.17, banknotes)
    e.put(3, 0.22, heels, off=1.10)
    e.put(3, 0.34, champagne, off=1.12)
    e.put(5, 0.22, rag("a82038"), on=fl)
    e.put(6, 0.13, cocktail, "ledge", None, (0.3, 2))
    e.put(14, 0.15, chips_, "ledge", None, (0.3, 2))
    e.put(8, 0.15, banknotes, "ledge", None, (0.3, 2))
    e.put(14, 0.34, picture_of("card", 0.06, 0.52), "side", wl, (0.8, 4))
    e.put(10, 0.30, sconce, "side", wl, (1.0, 4))
    e.put(5, 0.36, picture_of("photo", 0.05, 0.6, lambda s_: s_.r.choice(sorted(sc.FACES))), "side", wl, (1.0, 4))


def chips_(s, q):
    from set_table import CHIPS, chip
    names = list(CHIPS)
    for i in range(s.r.randint(3, 8)):
        p = q @ Vector((s.r.gauss(0, 0.10), s.r.gauss(0, 0.10), 0.0))
        chip(s, p.x, p.y, p.z + 0.016 * (i % 3), 0.055, 0.015, s.r.choice(names), s.r.uniform(0, 3), True)


def cards_(s, q):
    from set_table import DIAMOND, HEART, SPADE
    for i in range(s.r.randint(2, 5)):
        g = q @ T(s.r.gauss(0, 0.10), s.r.gauss(0, 0.10), 0.004 + 0.004 * i) @ RZ(s.r.uniform(0, TAU)) @ RX(s.r.uniform(-0.04, 0.04))
        if s.r.random() < 0.3:
            slab(s, S("plaster", "d8d0c0"), g, 0.125, 0.18, 0.003)
            slab(s, S("plaster", s.r.choice(["a02030", "24407a"])), g, 0.105, 0.16, 0.003, (0, 0, 0.001))
            continue
        shape, c = s.r.choice([(HEART, "b82030"), (SPADE, "1c1c24"), (DIAMOND, "b82030")])
        slab(s, S("plaster", "e0d8c8"), g, 0.125, 0.18, 0.003)
        for x, y, k in ((0, 0, 0.055), (-0.045, 0.07, 0.016), (0.045, -0.07, 0.016)):
            b = s.mesh(S("plaster", c))
            b.faces.new([b.verts.new(g @ Vector((x + px * k, y + py * k, 0.0024))) for px, py in shape])


def cocktail(s, q):
    c = s.r.choice(["d84060", "e0a030", "50b0a0", "a060d0"])
    spun(s, paint("Glass|d8e4e8"), q, [(0, 0), (0.042, 0), (0.040, 0.006), (0.007, 0.012), (0.006, 0.095), (0.062, 0.165), (0.060, 0.166), (0, 0.098)], steps=18)
    spun(s, S("plaster", c), q, [(0.048, 0.146), (0, 0.146)], steps=16)
    rod(s, S("planks", "c8a068"), q, [(-0.05, 0, 0.17), (0.02, 0, 0.13)], 0.003, 4)
    spun(s, S("plaster", "c02030"), q, [(0, -0.012), (0.012, 0), (0, 0.012)], (-0.02, 0, 0.158), None, 8)


def dice_(s, q):
    for i in range(2):
        sc.die(s, q @ T(0.10 * i, 0.05 * i, 0.036) @ RZ(s.r.uniform(0, 3)), 1.5, s.r.choice(["d8d0c4", "b82030"]), "28242c" if i else "f0e8d8")


def banknotes(s, q):
    for i in range(s.r.randint(3, 7)):
        g = q @ T(s.r.gauss(0, 0.11), s.r.gauss(0, 0.11), 0.004 + 0.003 * i) @ RZ(s.r.uniform(0, TAU))
        grid(s, S("plaster", "8ca080"), [[g @ Vector((-0.12 + 0.24 * a / 5, y, 0.010 * abs(math.sin(a * 1.3 + i)))) for a in range(6)] for y in (-0.052, 0.052)])
        slab(s, S("plaster", "5c7458"), g, 0.075, 0.07, 0.002, (0, 0, 0.012))


def heels(s, q):
    m = S("plaster", s.r.choice(["b01830", "d8b050", "202028"]))
    for i in range(2):
        g = q @ T(0.13 * i, 0.05 * i, 0) @ RZ(0.5 * i)
        rod(s, m, g, [(0, -0.12, 0.012), (0, -0.05, 0.016), (0, 0.03, 0.055), (0, 0.10, 0.095)], [0.026, 0.034, 0.028, 0.026], 9, 18)
        rod(s, m, g, [(0, 0.11, 0.09), (0, 0.105, 0.0)], [0.014, 0.005], 6)


def champagne(s, q):
    spun(s, S("plates", "b8b8c0"), q, [(0, 0), (0.08, 0), (0.10, 0.02), (0.125, 0.19), (0.135, 0.20), (0.125, 0.205), (0.115, 0.18), (0, 0.17)], steps=22)
    for i in range(10):
        k, a, d = 0.035, s.r.uniform(0, TAU), s.r.uniform(0.02, 0.09)
        box(s, S("ice", "c8e0e8"), q @ T(d * math.cos(a), d * math.sin(a), 0.175) @ RZ(a) @ RX(a), k, k, k, bevel=0.005)
    g = q @ T(0.02, 0, 0.10) @ RY(0.35)
    spun(s, paint("Glass|2c5030"), g, [(0.042, 0), (0.042, 0.13), (0.016, 0.20)], steps=14)
    spun(s, S("brass", "d8b050"), g, [(0.017, 0.19), (0.016, 0.27), (0.020, 0.275), (0.018, 0.295), (0, 0.297)], steps=12)


def sconce(s, q):
    m = S("brass", "d8b060")
    spun(s, m, q, [(0.07, 0), (0.065, 0.02), (0.02, 0.03), (0, 0.03)], (0, 0, 0), RX(HALF), 16)
    rod(s, m, q, [(0, -0.02, 0), (0, -0.12, -0.04), (0, -0.15, 0.05)], 0.011, 7, 12)
    spun(s, Glow("ffc070", 2.0), q, [(0.045, 0.05), (0.075, 0.10), (0.085, 0.17)], (0, -0.15, 0), None, 14)
    hoop(s, m, q, 0.085, 0.006, (0, -0.15, 0.17), RX(HALF), 18)
    p = q @ Vector((0, -0.24, 0.22))
    s.lamp(p.x, p.y, p.z, "ffc070", 26, 0.08, 0)


@own
def pit(s, e):
    e.lamps([(-8.6, 3.4, 4.4, "ffb870", 260), (8.6, 3.0, 4.4, "ffb870", 260), (-6.4, -2.0, 2.4, "ff3828", 230), (6.6, -2.4, 2.4, "3070ff", 260), (-6.0, 6.6, 3.0, "3070ff", 240), (6.6, 6.8, 3.0, "ff3828", 220), (0, 10.5, 4.0, "ffc080", 200)])
    e.put(14, 0.22, [rag("a82c28"), rag("a89878"), newspaper, takeaway, boots])
    e.put(5, 0.30, bucket("7c8890", "7c98a8"), off=1.10)
    e.put(6, 0.24, gloves_, off=1.08)
    e.put(9, 0.18, coins_())
    e.put(14, 0.22, bottles_loose)
    e.put(12, 0.24, board("8a6a4c"))
    e.put(18, 0.18, pebbles("9c9084", "concrete", 6))
    e.put(5, 0.24, rat)
    e.put(18, 0.34, lambda s_, q: flyposter(s_, q, s_.r.choice(["TONIGHT", "FIGHT", "ROUND 1", "NO MERCY", "BIG NIGHT"])), "side", None, (0.3, 4))
    e.put(10, 0.17, pigeon, "ledge", None, (1.0, 5))
    e.put(18, 0.17, [banknotes, takeaway], "ledge", ("planks", "concrete", "plates"), (0.4, 3))
    for x0, y0, x1, y1, z in ((-9.0, 2.0, -5.6, 9.0, 4.2), (5.6, 9.0, 9.0, 2.0, 4.2), (-5.2, 9.6, 5.2, 9.6, 4.6)):
        bunting(s, (x0, y0, z), (x1, y1, z), 0.4, 20)


def gloves_(s, q):
    m, k = S("canvas", s.r.choice(["b02028", "2850a0"])), 1.0
    for i in range(2):
        g = q @ T(0.20 * i, 0.06 * i, 0.075) @ RZ(0.7 * i) @ Matrix.Scale(k, 4)
        ball = [(0, -0.12), (0.06, -0.112), (0.095, -0.06), (0.105, 0.0), (0.095, 0.07), (0.06, 0.115), (0, 0.13)]
        spun(s, m, g, ball, (0, -0.02, 0), RX(HALF), 20)
        spun(s, m, g, [(a * 0.42, b * 0.62) for a, b in ball], (0.085, -0.02, 0.02), RZ(0.35) @ RX(HALF), 14)
        spun(s, S("plaster", "d8d0c0"), g, [(0.066, 0), (0.070, 0.05), (0.075, 0.11), (0.062, 0.12)], (0, 0.08, 0), RX(-HALF), 18)
    rod(s, S("plaster", "d8d0c0"), q, [(0.0, 0.2, 0.07), (0.06, 0.30, 0.01), (0.16, 0.28, 0.01), (0.22, 0.24, 0.07)], 0.005, 4, 12)


def bottles_loose(s, q):
    for i in range(s.r.randint(1, 3)):
        p = q @ Vector((s.r.uniform(-0.15, 0.15), s.r.uniform(-0.15, 0.15), 0))
        bottle(s, p.x, p.y, p.z, s.r.choice(["3c7a4c", "8a5a28", "a8b8c0"]), s.r.random() < 0.6, 1.2)


@own
def koi(s, e):
    rk = ("rock", "grass", "soil", "cobble", "concrete", "blocks")
    e.put(7, 0.18, frog, "any", rk, (0.0, 1.0))
    e.put(10, 0.16, snail, "any", rk, (0.0, 1.0))
    e.put(20, 0.16, moth("ffd890"), "any", None, (0.2, 2.4))
    e.put(16, 0.16, candle_stub("ffc070"), "any", rk, (0.0, 0.8))
    e.put(34, 0.17, leaf_drift(["f0a0b8", "f8c8d4", "e880a8"], 16, 0.8), "any", rk, (0.0, 1.4))
    e.put(34, 0.13, weeds(("6c9850", "88a850", "5c8448"), 0.24, "f0e0f0"), "any", ("rock", "grass", "soil"), (0.0, 0.9))
    e.put(18, 0.16, toadstools("d86048"), "any", ("grass", "soil", "rock"), (0.0, 0.9))
    e.put(8, 0.17, bird("d8d0c8", "3c3830", None, 0.7, "8c6c5c"), "ledge", None, (0.3, 3))
    e.put(9, 0.20, pagoda, "any", ("rock", "grass", "soil"), (0.0, 0.8))


def pagoda(s, q):
    """A small stone one."""
    q, m = T(*q.translation), S("concrete", "98a098")
    box(s, m, q, 0.20, 0.20, 0.06)
    for i in range(3):
        k, z = 1 - 0.22 * i, 0.06 + 0.13 * i
        box(s, m, q, 0.12 * k, 0.12 * k, 0.09, (0, 0, z), 0.006)
        rows = [[q @ Vector((0.13 * k * w * a, 0.13 * k * w * b, z + 0.09 + h * k)) for a, b in ((-1, -1), (0, -1.0), (1, -1), (1.0, 0), (1, 1), (0, 1.0), (-1, 1), (-1.0, 0), (-1, -1))] for w, h in ((1.0, 0.012), (0.6, 0.026), (0.3, 0.06), (0.1, 0.075))]
        grid(s, m, rows, False)
    spun(s, m, q, [(0.018, 0), (0.012, 0.05), (0.02, 0.06), (0, 0.10)], (0, 0, 0.44), None, 8)


@own
def lab(s, e):
    e.lamps([(-7.8, 3.8, 3.0, "60ffc0", 110), (7.8, 3.4, 3.0, "60ffc0", 110)])
    wl = ("plates", "concrete", "tiles", "blocks", "plaster")
    e.runs(16, S("plates", "8c9c9c"), 0.040, wl, (0.8, 3.0), 0.5, S("plates", "5c6c6c"), bends=3)
    e.runs(16, S("plaster", "20262a"), 0.014, wl, (0.7, 2.6), 0.4, S("plates", "8c9c9c"), bends=3)
    e.put(14, 0.24, gauge, "side", wl, (0.4, 4))
    e.put(5, 0.40, valve("c09020"), "side", wl, (0.4, 3))
    e.put(5, 0.28, extinguisher, "side", wl, (0.5, 2.6))
    e.put(8, 0.40, wall_vent, "side", wl, (0.6, 4))
    e.put(8, 0.34, lambda s_, q: flyposter(s_, q, s_.r.choice(["BIOHAZARD", "KEEP SHUT", "NO FOOD", "WASH HANDS"]), ("d8c040", "c8d0c8")), "side", wl, (0.5, 3))
    e.put(16, 0.17, flasks_)
    e.put(12, 0.15, flasks_, "ledge", None, (0.3, 2.2))
    e.put(9, 0.22, clipboard)
    e.put(6, 0.20, gloves_rubber)
    e.put(12, 0.20, shards("a0e0d0"))
    e.put(9, 0.22, [newspaper, takeaway, rag("a8b0b0")])
    e.put(6, 0.24, lambda s_, q: rat(s_, q, "b8b4b0"))
    e.put(5, 0.34, crate_open("7c8c8c", lambda s_, q: flasks_(s_, q)))
    e.put(4, 0.36, toolbox)
    e.put(9, 0.20, spanner)
    e.put(7, 0.20, slime)


def flasks_(s, q):
    for i in range(s.r.randint(1, 3)):
        c, g = s.r.choice(["60ff90", "50c0ff", "ff60c0", "ffc040"]), q @ T(s.r.uniform(-0.1, 0.1), s.r.uniform(-0.1, 0.1), 0)
        if s.r.random() < 0.6:
            spun(s, Glow(c, 1.0), g, [(0, 0.004), (0.060, 0.004), (0.040, 0.065), (0, 0.065)], steps=16)
            spun(s, paint("Glass|c8e0e0"), g, [(0, 0), (0.066, 0), (0.068, 0.006), (0.020, 0.115), (0.018, 0.165), (0.024, 0.17)], steps=16)
        else:
            spun(s, Glow(c, 1.0), g, [(0, 0.006), (0.016, 0.006), (0.016, 0.09), (0, 0.09)], steps=10)
            spun(s, paint("Glass|c8e0e0"), g, [(0, 0), (0.020, 0.004), (0.020, 0.15), (0.024, 0.152)], steps=10)
            spun(s, S("planks", "a87850"), g, [(0.017, 0.14), (0.019, 0.17), (0, 0.17)], steps=10)


def clipboard(s, q):
    slab(s, S("planks", "8c6848"), q, 0.23, 0.32, 0.008, (0, 0, 0.006))
    slab(s, S("plaster", "d8d8d0"), q, 0.20, 0.27, 0.003, (0, -0.01, 0.012))
    slab(s, S("plates", "b0b0b4"), q, 0.09, 0.03, 0.014, (0, 0.145, 0.016))
    for i in range(9):
        slab(s, S("plaster", "405058"), q, s.r.uniform(0.07, 0.16), 0.006, 0.002, (-0.01, 0.09 - 0.024 * i, 0.0145))
    rod(s, S("plaster", "3060a8"), q, [(0.05, -0.12, 0.020), (0.13, 0.02, 0.018)], 0.006, 6)


def gloves_rubber(s, q):
    for i in range(2):
        g, m = q @ T(0.14 * i, 0.04 * i, 0) @ RZ(0.5 * i), S("canvas", "c8b030")
        blob(s, m, g, 0.10, 0.12, 0.035, i, 0.1, (0, 0, 0.004), 5, 12)
        rod(s, m, g, [(0, 0.04, 0.018), (0, 0.16, 0.016)], [0.036, 0.046], 9)
        for j in range(4):
            a = -0.5 + 0.33 * j
            rod(s, m, g, [(0.05 * math.sin(a), -0.04, 0.018), (0.12 * math.sin(a), -0.13, 0.012)], [0.014, 0.010], 6)


def slime(s, q):
    r = s.r.uniform(0.10, 0.26)
    row = [(r * (1 + 0.35 * noise.noise(Vector((math.cos(a) * 1.8, math.sin(a) * 1.8, r * 40)))), a) for a in [TAU * i / 22 for i in range(23)]]
    row[-1] = row[0]
    grid(s, Glow("50ff80", 0.7), [[q @ Vector((d * k * math.cos(a), d * k * math.sin(a), z)) for d, a in row] for k, z in ((1.0, 0.002), (0.93, 0.012), (0.5, 0.017), (0, 0.018))])


@own
def observatory(s, e):
    fl, wl = ("marble", "tiles", "concrete", "planks", "carpet"), ("marble", "blocks", "plaster", "concrete", "planks")
    e.lamps([(-7.6, 3.0, 3.0, "ffd090", 90), (7.6, 2.6, 3.0, "ffd090", 90)])
    e.put(24, 0.24, book, on=fl)
    e.put(16, 0.24, scroll, on=fl)
    e.put(7, 0.17, candle_stub("ffc070"), on=fl)
    e.put(8, 0.18, ink_quill, on=fl)
    e.put(8, 0.18, little_gears, on=fl)
    e.put(7, 0.26, spyglass, on=fl)
    e.put(9, 0.20, crystals("8070d0", "a090ff", 1.0, 5), on=fl)
    e.put(8, 0.13, candle_stub("ffc070"), "ledge", None, (0.3, 3))
    e.put(14, 0.17, [book, scroll], "ledge", None, (0.3, 2.4))
    e.put(12, 0.40, star_chart, "side", wl, (0.8, 5))
    e.put(8, 0.30, sconce, "side", wl, (1.0, 4))
    e.put(5, 0.34, dial_clock, "side", wl, (1.0, 5))
    e.put(5, 0.16, owl, "ledge", None, (0.8, 5))


def ink_quill(s, q):
    spun(s, paint("Glass|24305a"), q, [(0, 0), (0.036, 0), (0.038, 0.03), (0.020, 0.045), (0.020, 0.06), (0.026, 0.063)], steps=12)
    rows = [[q @ Vector((0.03 + 0.10 * t + w * 0.030 * math.sin(math.pi * min(1, t * 1.1 + 0.05)), 0.02 * t, 0.05 + 0.30 * t)) for w in (-1, 0, 1)] for t in [i / 8 for i in range(9)]]
    grid(s, S("plaster", "d8d4e0"), rows)


def spyglass(s, q):
    g, m = q @ T(0, 0, 0.040) @ RY(HALF), S("brass", "c8a058")
    spun(s, m, g, [(0, -0.22), (0.026, -0.22), (0.026, -0.05), (0.030, -0.05), (0.030, 0.10), (0.036, 0.10), (0.036, 0.24), (0.042, 0.245), (0.042, 0.27), (0, 0.262)], steps=16)
    spun(s, S("canvas", "4c2c24"), g, [(0.032, -0.02), (0.032, 0.08)], steps=16)


def star_chart(s, q):
    w, h = s.r.uniform(0.6, 0.9), s.r.uniform(0.45, 0.7)
    slab(s, S("plaster", "28305c"), q, w, 0.008, h, (0, -0.006, 0))
    m = S("brass", "d8b868")
    for z in (-1, 1):
        rod(s, S("planks", "5c3c28"), q, [(-w / 2 - 0.04, -0.012, z * h / 2), (w / 2 + 0.04, -0.012, z * h / 2)], 0.016, 7)
    for r in (0.16, 0.24, 0.32):
        hoop(s, m, q, r * h * 1.4, 0.003, (0, -0.012, 0), None, 36)
    pts = [(s.r.uniform(-w * 0.42, w * 0.42), s.r.uniform(-h * 0.40, h * 0.40)) for _ in range(11)]
    for i, (x, z) in enumerate(pts):
        spun(s, S("plaster", "f0e8c8"), q, [(0.010 if i % 3 else 0.018, 0), (0, 0.004)], (x, -0.011, z), RX(HALF), 6)
        if i and i % 4:
            rod(s, m, q, [(x, -0.012, z), (pts[i - 1][0], -0.012, pts[i - 1][1])], 0.0025, 3)


owl = bird("7c6450", "c89840", "ffc040", 1.15, "5c4838")


@own
def mirror(s, e):
    e.put(44, 0.20, crystals("7048c0", "c080ff", 1.1), "any", None, (-0.2, 1.8))
    e.put(20, 0.18, crystals("4c60c0", "60c0ff", 0.9), "any", None, (-0.2, 1.8))
    e.put(30, 0.18, shards("c0a0ff"), "any", None, (-0.2, 0.6))
    e.put(24, 0.18, pebbles("6c5490", "rock", 7), "any", ("rock",), (-0.2, 1.6))
    e.put(18, 0.17, moth("e0a0ff"), "any", None, (0.0, 2.4))
    e.put(9, 0.18, candle_stub("c090ff", "c0b0e0"), "any", ("rock",), (-0.2, 1.4))


@own
def caldera(s, e):
    rk = ("rock", "lava", "soil", "concrete", "blocks")
    e.lamps([(-7.6, 1.0, 2.2, "ff7030", 120), (7.6, 0.0, 2.2, "ff7030", 120), (-6.0, 7.0, 3.0, "ff9050", 120), (6.4, 7.0, 3.0, "ff9050", 120), (-9.0, -4.0, 3.0, "ff7030", 130), (9.0, -4.0, 3.0, "ff7030", 90)])
    e.put(26, 0.20, ember_bed, "any", rk, (-0.2, 1.6))
    e.put(26, 0.20, crystals("2c2428", "ff6020", 1.0), "any", rk, (-0.2, 1.8))
    e.put(46, 0.20, pebbles("5c4c48", "rock", 8), "any", rk, (-0.2, 1.6))
    e.put(7, 0.24, [pickaxe, helmet("6c5c50")])
    e.put(26, 0.14, charred, "any", rk, (-0.2, 1.4))
    e.put(5, 0.18, crow, "ledge", None, (0.4, 4))
    e.put(6, 0.30, lambda s_, q: chain_links(s_, q))


def charred(s, q):
    q = T(*q.translation) @ RZ(s.r.uniform(0, TAU))
    for i in range(4):
        a, l = s.r.uniform(0, TAU), s.r.uniform(0.15, 0.4)
        p = Vector((math.cos(a) * l * 0.45, math.sin(a) * l * 0.45, l))
        rod(s, S("planks", "2c2220"), q, [(0, 0, -0.03), p * 0.5 + Vector((0.02, 0.01, 0)), p], [0.014, 0.008, 0.002], 5)
        if i == 0:
            spun(s, Glow("ff7020", 3.0), q, [(0, -0.008), (0.008, 0), (0, 0.008)], p, None, 6)


def chain_links(s, q):
    a = 0.0
    p = Vector((-0.4, 0, 0.03))
    for i in range(12):
        s.ring(S("plates", "6c5c54"), 0, 0, 0, 0.055, 0.015, q @ T(*p) @ RZ(a) @ RX(HALF if i % 2 else 0.4) @ Matrix.Diagonal((1.25, 0.8, 1, 1)), 12)
        a += s.r.uniform(-0.5, 0.5)
        p = p + Vector((math.cos(a), math.sin(a), 0)) * 0.085


@own
def canyon(s, e):
    gr = ("sand", "soil", "rock")
    e.lamps([(-7.8, 2.0, 2.4, "ffb868", 100), (7.8, 1.6, 2.4, "ffb868", 100)])
    e.put(4, 0.24, snake, on=gr, off=1.10)
    e.put(7, 0.18, scorpion, on=gr)
    e.put(6, 0.30, pickaxe, on=gr)
    e.put(8, 0.24, tnt, on=gr)
    e.put(9, 0.18, nuggets, on=gr)
    e.put(4, 0.40, crate_open("b08c64", lambda s_, q: tnt(s_, q)), on=gr, off=1.10)
    e.put(7, 0.24, boots, on=gr)
    e.put(4, 0.28, cowboy_hat, on=gr)
    e.put(12, 0.24, board("a88458"), on=gr)
    e.put(8, 0.22, [rag("a83828"), rag("c8b088")], on=gr)
    e.put(8, 0.22, bucket("9c7c60"), on=gr)
    e.put(60, 0.18, pebbles("c07c50", "rock", 8), "any", gr, (-0.3, 1.6))
    e.put(40, 0.14, weeds(("a89858", "c0b070", "8c8448"), 0.26), on=gr)
    e.put(16, 0.22, cactus_small, "any", gr, (-0.2, 2.6), off=1.08)
    e.put(7, 0.20, bird("3c3430", "c8b088", "ffb030", 1.5, "28221e"), "ledge", None, (0.4, 5))
    e.put(9, 0.36, lambda s_, q: flyposter(s_, q, "WANTED", ("c8b48c", "b89c70")), "side", None, (0.3, 3.5))
    e.put(7, 0.30, chain_hung, "side", ("rock", "planks"), (1.0, 4))
    e.put(9, 0.20, horseshoe, on=gr)


def cactus_small(s, q):
    q, m = T(*q.translation) @ RZ(s.r.uniform(0, TAU)), S("grass", s.r.choice(["6c8c50", "5c8058", "88984c"]))
    w = s.r.random()
    if w < 0.5:                                                            # a barrel, ribbed, in flower
        r, h = s.r.uniform(0.09, 0.17), s.r.uniform(0.14, 0.28)
        grid(s, m, [[q @ Vector((r * k * (1 + 0.14 * math.cos(a * 11)) * math.cos(a), r * k * (1 + 0.14 * math.cos(a * 11)) * math.sin(a), h * z)) for a in [TAU * i / 66 for i in range(67)]] for k, z in ((0.7, -0.05), (0.95, 0.15), (1.0, 0.45), (0.88, 0.75), (0.55, 0.95), (0.0, 1.0))])
        for i in range(11):
            a = TAU * i / 11
            for z, k in ((0.3, 1.14), (0.55, 1.12), (0.8, 0.95)):
                p = Vector((r * k * math.cos(a), r * k * math.sin(a), h * z))
                rod(s, S("plaster", "e0d8b0"), q, [p, p + Vector((math.cos(a), math.sin(a), 0.4)) * 0.035], [0.003, 0.001], 3)
        spun(s, S("plaster", "e05080"), q, [(0.0, 0.0), (0.035, 0.02), (0.045, 0.045), (0.0, 0.012)], (0.02, 0, h * 0.98), None, 8)
    else:                                                                  # a prickly pear
        pads = [(Vector((0, 0, 0.0)), 0.0, 0.13)]
        for i in range(5):
            p, a, k = pads[s.r.randrange(len(pads))]
            top = p + Vector((math.sin(a) * k * 1.7, s.r.uniform(-0.03, 0.03), math.cos(a) * k * 1.7))
            pads.append((top, a + s.r.uniform(-0.9, 0.9), k * 0.8))
        for p, a, k in pads:
            g = q @ T(*p) @ RY(a) @ T(0, 0, k * 0.9) @ Matrix.Diagonal((0.72, 0.18, 1, 1))
            spun(s, m, g, [(0, -k), (k * 0.6, -k * 0.8), (k, 0), (k * 0.8, k * 0.7), (0, k)], steps=14)
            if s.r.random() < 0.6:
                spun(s, S("plaster", "d84868"), q @ T(*p) @ RY(a), [(0.012, 0), (0.020, 0.02), (0, 0.04)], (0, 0, k * 1.85), None, 7)


def cowboy_hat(s, q):
    m = S("canvas", s.r.choice(["6a4a30", "2c2420", "a88860"]))
    grid(s, m, [[q @ Vector((r * math.cos(a), r * 0.86 * math.sin(a), z + (0.075 * (abs(math.cos(a)) ** 3) if r > 0.14 else 0))) for a in [TAU * i / 32 for i in range(33)]] for r, z in ((0.215, 0.012), (0.17, 0.004), (0.110, 0.010), (0.104, 0.05), (0.092, 0.11), (0.060, 0.125), (0.0, 0.095))])
    hoop(s, S("canvas", "a03028"), q, 0.107, 0.010, (0, 0, 0.025), RX(HALF) @ Matrix.Diagonal((1, 1, 0.86, 1)), 24)


def horseshoe(s, q):
    pts = [(0.075 * math.sin(a), -0.085 * math.cos(a), 0.012) for a in [-2.45 + 4.9 * i / 18 for i in range(19)]]
    rod(s, S("plates", "8c7468"), q, pts, 0.014, 5)


@own
def grove(s, e):
    gr = ("grass", "soil", "rock", "planks")
    bk = ("planks",)
    e.lamps([(-8.0, 5.0, 3.4, "60ffd0", 90), (8.0, 5.0, 3.4, "c080ff", 90)])
    e.put(30, 0.30, shelf_fungus(), "side", bk, (0.4, 6))
    e.put(16, 0.30, shelf_fungus(("60a8c0", "8070c0")), "side", bk, (0.4, 6))
    e.put(18, 0.32, ivy(("4c8050", "3c6c4c", "5c9454"), 1.8, 0.06), "side", bk, (1.2, 7))
    e.put(5, 0.40, tiny_door, "side", bk, (0.1, 2.0))
    e.put(9, 0.18, frog, "any", gr, (0, 0.8))
    e.put(14, 0.16, snail, "any", gr, (0, 1.0))
    e.put(34, 0.15, moth("90ffd0"), "any", None, (0.1, 3.0))
    e.put(16, 0.15, moth("ffb0f0"), "any", None, (0.1, 3.0))
    e.put(34, 0.14, toadstools("c04030"), "any", gr, (0, 1.0))
    e.put(30, 0.14, toadstools("60f0f0", "60f0f0"), "any", gr, (0, 1.2))
    e.put(30, 0.14, weeds(("4c8050", "5c9454", "3c706c"), 0.32, "e0d0ff"), "any", ("grass", "soil"), (0, 0.8))
    e.put(20, 0.20, leaf_drift(["4c7c48", "7c8c48", "3c6c6c", "a08848"], 18), "any", gr, (0, 0.8))
    e.put(6, 0.17, owl, "ledge", None, (0.6, 5))
    for a, b in (((-7.6, 1.4, 2.6), (-5.6, 7.4, 3.2)), ((7.6, 1.2, 2.6), (5.8, 7.6, 3.2)), ((-5.6, 7.4, 3.2), (5.8, 7.6, 3.2))):
        fairy_lights(s, a, b, 0.5, 20, ("ffc870", "90ffd8", "f0a0ff"), 5)


def tiny_door(s, q):
    """Somebody small lives here."""
    m = S("planks", s.r.choice(["a04030", "3c7a68", "8a6a30"]))
    pts = [(-0.13, 0)] + [(-0.13 * math.cos(math.pi * i / 10), 0.24 + 0.13 * math.sin(math.pi * i / 10)) for i in range(11)] + [(0.13, 0)]
    b = s.mesh(m)
    b.faces.new([b.verts.new(q @ Vector((x, -0.035, z))) for x, z in pts])
    rod(s, S("planks", "c8a070"), q, [(x * 1.10, -0.035, z * 1.04) for x, z in pts], 0.022, 7)
    for x in (-0.045, 0.045):
        slab(s, S("planks", "3c2c24"), q, 0.006, 0.006, 0.30, (x, -0.038, 0.16))
    spun(s, S("brass", "d8b060"), q, [(0.013, 0), (0.013, 0.012), (0, 0.018)], (0.085, -0.037, 0.17), RX(HALF), 8)
    spun(s, Glow("ffc060", 2.4), q, [(0.028, 0), (0, 0.004)], (0, -0.038, 0.27), RX(HALF), 12)
    for i in range(3):
        slab(s, S("rock", "8c8c88"), q, 0.30 - 0.03 * i, 0.10, 0.045, (0, -0.10 + 0.03 * i, -0.09 + 0.045 * i))
    p = q @ Vector((0, -0.24, 0.34))
    spun(s, Glow("ffc060", 3.0), T(*p), [(0, -0.03), (0.022, 0), (0, 0.03)], steps=8)
    s.lamp(p.x, p.y, p.z, "ffc060", 14, 0.05, 0)


# ── The menus' rooms (render_rooms.py: "room_" + the room), seen standing up: along the walls and down the sides, the middle of the floor left clear ──

def aside(near=1.5, far=99.0):
    """Down the sides: this far from the middle."""
    return lambda p: near < abs(p.x) < far


def mug(tint="b04038"):
    def make(s, q):
        m = S("plaster", tint)
        spun(s, m, q, [(0.0, 0.0), (0.045, 0.0), (0.048, 0.10), (0.042, 0.10), (0.040, 0.02), (0, 0.02)], steps=18)
        hoop(s, m, q, 0.030, 0.008, (0.062, 0, 0.052), RX(HALF), 14)
        spun(s, S("plaster", "2c1810"), q, [(0.041, 0.078), (0, 0.079)], steps=16)
    return make


def books(s, q):
    """A few of them, piled up."""
    z = 0.0
    for i in range(s.r.randint(3, 7)):
        w, d, h = s.r.uniform(0.15, 0.20), s.r.uniform(0.21, 0.27), s.r.uniform(0.025, 0.055)
        g = q @ T(s.r.uniform(-0.015, 0.015), s.r.uniform(-0.015, 0.015), z) @ RZ(s.r.uniform(-0.25, 0.25))
        box(s, S("canvas", s.r.choice(["7c2c30", "2c4a6a", "3c5c44", "8c6a3c", "4c3860", "30303a"])), g, w, d, h, (0, 0, 0), 0.004)
        slab(s, S("plaster", "d8ccb0"), g, w - 0.012, d + 0.002, h - 0.012, (0.008, 0, h / 2))
        for y in (-0.07, 0.07):
            slab(s, S("brass", "d0a860"), g, 0.003, 0.012, h - 0.006, (-w / 2 - 0.001, y, h / 2))
        z += h


def potted(leaf="4c7c48", pot="a86848"):
    def make(s, q):
        spun(s, S("tiles", pot), q, [(0, 0), (0.10, 0.0), (0.135, 0.20), (0.15, 0.20), (0.15, 0.24), (0.125, 0.24), (0.12, 0.20), (0, 0.20)], steps=18)
        for i in range(15):
            a, l = TAU * i / 15 + s.r.uniform(-0.2, 0.2), s.r.uniform(0.28, 0.52)
            c, side = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
            rows = []
            for j in range(6):
                t = j / 5
                p = Vector((0, 0, 0.20)) + c * l * 0.75 * t + Vector((0, 0, l * (1.25 * t - 0.85 * t * t)))
                w = 0.045 * math.sin(math.pi * min(1, 0.12 + 0.88 * t)) + 0.002
                rows.append([q @ (p - side * w), q @ (p + Vector((0, 0, -0.012))), q @ (p + side * w)])
            grid(s, S("grass", leaf), rows)
    return make


def cable(s, pts, r=0.014, tint="16161a"):
    s.tube(S("plaster", tint), [Vector(p) for p in pts], r, 7)


@own
def room_contraband(s, e):
    e.runs(12, S("plates", "5c5c68"), 0.040, WALL, (1.0, 3.4), 0.5, S("plates", "2c2c34"), bends=2)
    e.runs(12, S("plaster", "1c1c22"), 0.013, WALL, (0.9, 3.0), 0.4, S("plates", "6c6c74"), bends=3)
    e.put(4, 0.34, meter, "side", WALL, (0.9, 3.2))
    e.put(5, 0.30, [gauge, valve()], "side", WALL, (0.9, 3.0))
    e.put(4, 0.40, wall_vent, "side", WALL, (1.6, 4.0))
    e.put(5, 0.36, flyposter, "side", WALL, (0.8, 2.6))
    e.put(4, 0.40, spider_web, "side", WALL, (2.2, 4.2))
    e.put(8, 0.17, banknotes, where=aside(1.7))
    e.put(5, 0.17, coins_(), where=aside(1.7))
    e.put(3, 0.34, crate_open("8c7050", nuggets), where=aside(2.6))
    e.put(4, 0.28, ammo_box, where=aside(2.4))
    e.put(3, 0.34, toolbox, where=aside(2.4))
    e.put(8, 0.22, [newspaper, clipboard, rag("4c4c64"), key], where=aside(1.7))
    e.put(12, 0.15, [banknotes, coins_(), key], "ledge", None, (0.3, 1.8))
    e.put(3, 0.24, rat, where=aside(2.4))


@own
def room_profile(s, e):
    e.runs(12, S("plates", "7c7c88"), 0.034, WALL, (1.0, 3.2), 0.6, S("plates", "34343c"), bends=2)
    e.runs(10, S("plaster", "1c1c22"), 0.012, WALL, (0.8, 2.8), 0.4, S("plates", "6c6c74"), bends=2)
    e.put(4, 0.28, gauge, "side", WALL, (1.0, 3.0))
    e.put(2, 0.30, extinguisher, "side", WALL, (0.6, 1.8))
    e.put(10, 0.36, flyposter, "side", WALL, (0.8, 3.0))
    e.put(7, 0.46, bare_brick("8a5a58"), "side", ("brick", "plaster", "tiles"), (0.2, 4))
    e.put(4, 0.22, gloves_, where=aside(1.6))
    e.put(5, 0.22, boots, where=aside(1.8))
    e.put(4, 0.24, bucket("7c8890", "a8c0cc"), where=aside(2.0))
    e.put(10, 0.24, [rag("c8c0b8"), rag("a83840"), rag("3c5c8c")], where=aside(1.5))
    e.put(6, 0.20, bottles_loose, where=aside(1.7))
    e.put(5, 0.24, newspaper, where=aside(1.7))
    e.put(1, 0.38, boombox, where=aside(2.2))
    e.put(3, 0.34, milk_crate, where=aside(2.4))
    e.put(8, 0.17, [mug("d8d0c8"), rag("c8c0b8"), gloves_], "ledge", None, (0.35, 2.2))


@own
def room_social(s, e):
    e.runs(8, S("brass", "a88058"), 0.026, WALL, (1.0, 3.0), 0.5, S("plates", "3c3430"), bends=2)
    e.put(12, 0.34, picture_of("card", 0.07, 0.52), "side", WALL, (1.3, 3.4))
    e.put(8, 0.36, picture_of("photo", 0.06, 0.56, lambda s_: s_.r.choice(sorted(sc.FACES))), "side", WALL, (1.3, 3.4))
    e.put(7, 0.36, flyposter, "side", WALL, (1.0, 3.0))
    e.put(5, 0.30, sconce, "side", WALL, (1.6, 2.8))
    e.put(16, 0.14, [mug("d0a040"), mug("c8c0b0"), cocktail, bottles_loose], "ledge", None, (0.6, 1.5))
    e.put(9, 0.15, [chips_, cards_, coins_(), dice_], "ledge", None, (0.6, 1.3))
    e.put(7, 0.18, cards_, where=aside(1.3))
    e.put(9, 0.20, [chips_, bottles_loose], where=aside(1.4))
    e.put(4, 0.34, milk_crate, where=aside(2.2))
    e.put(5, 0.24, [newspaper, rag("a8483c"), umbrella_dead], where=aside(2.0))
    e.put(3, 0.32, potted(), where=aside(3.2))
    e.put(2, 0.34, milk_crate, where=aside(3.0))


@own
def room_mailbox(s, e):
    e.runs(10, S("brass", "b08850"), 0.030, WALL, (1.0, 3.2), 0.5, S("plates", "3c3430"), bends=2)
    e.put(6, 0.36, picture_of("photo", 0.06, 0.55, lambda s_: s_.r.choice(sorted(sc.FACES))), "side", WALL, (1.3, 3.0))
    e.put(4, 0.34, dial_clock, "side", WALL, (1.6, 3.2), aside(3.2))
    e.put(5, 0.30, sconce, "side", WALL, (1.5, 2.8), aside(3.2))
    e.put(5, 0.36, flyposter, "side", WALL, (1.0, 2.6), aside(3.2))
    e.put(9, 0.24, newspaper, where=aside(1.9))
    e.put(7, 0.20, scroll, where=aside(1.9))
    e.put(5, 0.36, crate_open("b08c60", books), where=aside(2.6))
    e.put(6, 0.26, books, where=aside(2.2))
    e.put(5, 0.22, [clipboard, key, boots], where=aside(2.0))
    e.put(9, 0.15, [mug("3c5c8c"), books, ink_quill, scroll], "ledge", None, (0.5, 1.5))
    e.put(2, 0.34, potted("4c7048", "7c5040"), where=aside(3.0))


@own
def room_leaderboard(s, e):
    e.runs(10, S("plaster", "16161a"), 0.018, WALL, (1.0, 3.4), 0.5, S("plates", "5c5c64"), bends=3)
    e.put(8, 0.38, flyposter, "side", ("brick",), (0.8, 3.0), aside(4.2))
    e.put(26, 0.13, leaf_drift(("e0b040", "c83850", "3c80c0", "d8d0c8"), 14, 0.55), "any", None, (-0.2, 1.4))
    e.put(5, 0.30, champagne, where=aside(1.6))
    e.put(10, 0.20, [bottles_loose, takeaway], where=aside(1.2))
    e.put(5, 0.22, [chips_, banknotes, coins_()], where=aside(1.2))


@own
def room_crew(s, e):
    e.runs(12, S("plates", "6c645c"), 0.036, WALL, (1.0, 3.4), 0.5, S("plates", "34302c"), bends=2)
    e.runs(12, S("plaster", "1c1c22"), 0.013, WALL, (0.9, 3.0), 0.4, S("plates", "6c6c74"), bends=3)
    e.put(4, 0.62, tools_hung, "side", WALL, (1.0, 2.6))
    e.put(4, 0.34, meter, "side", WALL, (0.9, 3.0))
    e.put(5, 0.28, [gauge, valve()], "side", WALL, (0.9, 2.8))
    e.put(1, 0.30, extinguisher, "side", WALL, (0.6, 1.8))
    e.put(8, 0.36, flyposter, "side", WALL, (0.9, 3.2))
    e.put(5, 0.34, picture_of("card", 0.07, 0.50), "side", WALL, (1.2, 3.2))
    e.put(7, 0.46, bare_brick("8a5444"), "side", ("brick",), (0.3, 4.2))
    e.put(4, 0.36, toolbox, where=aside(1.6))
    e.put(14, 0.22, [ironmongery, spanner, hammer, oilcan], where=aside(1.3))
    e.put(7, 0.24, [paint_tin, spray, jerrycan("a83828")], where=aside(1.7))
    e.put(3, 0.38, bike_wheel, where=aside(2.0))
    e.put(1, 0.42, skateboard, where=aside(1.6))
    e.put(1, 0.38, boombox, where=aside(2.0))
    e.put(3, 0.34, milk_crate, where=aside(2.2))
    e.put(8, 0.24, [rag("8a4a40"), pizza, takeaway, newspaper], where=aside(1.6))
    e.put(10, 0.16, [mug("c8b0a0"), spray, cards_, spanner], "ledge", None, (0.35, 1.5))


@own
def room_clan_select(s, e):
    e.put(12, 0.44, picture_of("photo", 0.07, 0.78, lambda s_: s_.r.choice(sorted(sc.FACES))), "side", WALL, (1.5, 3.4), aside(3.4))
    e.put(8, 0.32, sconce, "side", WALL, (1.5, 3.0))
    e.put(5, 0.40, spider_web, "side", WALL, (2.8, 4.4))
    e.put(9, 0.20, candle_stub(), where=aside(3.0))
    e.put(10, 0.17, candle_stub(), "ledge", None, (0.6, 1.9))
    e.put(9, 0.15, [goblet, scroll, ink_quill, coins_()], "ledge", None, (0.6, 1.4))
    e.put(7, 0.26, books, where=aside(2.6))
    e.put(6, 0.22, [scroll, book], where=aside(2.4))
    e.put(4, 0.36, potted("3c6844", "a89048"), where=aside(3.0))
    e.put(3, 0.34, crate_open("7c5c44", bottles_in), where=aside(3.0))


@own
def room_pack(s, e):
    e.runs(10, S("plates", "7c7c80"), 0.034, WALL, (1.0, 3.2), 0.5, S("plates", "34343c"), bends=2)
    e.runs(10, S("plaster", "1c1c22"), 0.013, WALL, (0.9, 3.0), 0.4, S("plates", "6c6c74"), bends=3)
    e.put(3, 0.34, meter, "side", WALL, (0.9, 3.0))
    e.put(3, 0.62, tools_hung, "side", WALL, (1.0, 2.6))
    e.put(5, 0.36, flyposter, "side", WALL, (0.8, 2.8), None)
    e.put(3, 0.30, wall_lamp("fff0d0", 20), "side", WALL, (1.6, 3.6))
    e.put(1, 0.30, extinguisher, "side", WALL, (0.6, 1.8))
    e.put(7, 0.46, bare_brick("9c9088"), "side", ("brick",), (0.3, 4.2))
    e.put(5, 0.34, crate_open("a88860", books), where=aside(2.2))
    e.put(4, 0.34, [toolbox, jerrycan("5c6840")], where=aside(2.0))
    e.put(8, 0.22, [ironmongery, spanner, clipboard, newspaper], where=aside(1.6))
    e.put(4, 0.34, [coil_rope, milk_crate], where=aside(2.2))
    e.put(8, 0.16, [mug("c8c0b0"), clipboard, banknotes], "ledge", None, (0.3, 1.5), aside(0.9))


@own
def room_alley(s, e):
    e.lamps([(-5.0, 1.5, 3.4, "ff60a0", 60), (5.4, 1.0, 3.4, "60a0ff", 60)])
    e.runs(16, S("plates", "54545e"), 0.045, ("brick",), (1.2, 4.0), 0.55, S("plates", "2c2c34"), bends=2)
    e.runs(20, S("plaster", "1c1c22"), 0.014, ("brick",), (1.0, 3.4), 0.35, S("plates", "6c6c74"), bends=3)
    e.put(9, 0.34, meter, "side", ("brick",), (0.7, 4.0))
    e.put(9, 0.42, wall_vent, "side", ("brick",), (0.8, 6.5))
    e.put(9, 0.34, wall_lamp("ffb468", 26), "side", ("brick",), (2.0, 6.0))
    e.put(18, 0.36, flyposter, "side", ("brick",), (0.6, 3.0))
    e.put(18, 0.50, bare_brick("8a5a50"), "side", ("brick",), (0.3, 7))
    e.put(8, 0.30, ivy(l=1.8), "side", ("brick",), (1.8, 7))
    e.put(1, 0.62, trolley, where=aside(1.9), nook=0.1)
    e.put(4, 0.34, milk_crate, where=aside(1.7), nook=0.1)
    e.put(2, 0.40, telly, where=aside(1.9), nook=0.1)
    e.put(1, 0.38, boombox, where=aside(1.9))
    e.put(4, 0.34, cone, where=aside(1.5))
    e.put(2, 0.46, manhole, on=HARD)
    e.put(1, 0.42, hydrant, on=HARD, where=aside(2.0))
    e.put(30, 0.22, RUBBISH, where=aside(1.3))
    e.put(12, 0.24, bricks(), where=aside(1.7), nook=0.1)
    e.put(30, 0.13, weeds(), where=aside(1.6), nook=0.1)
    e.put(4, 0.24, rat, where=aside(1.2))
    e.put(9, 0.17, pigeon, "ledge", z=(0.6, 6.0))


@own
def room_rooftop(s, e):
    e.runs(10, S("plates", "5c6068"), 0.036, WALL, (0.9, 3.0), 0.4, S("plates", "34363c"), bends=2)
    e.runs(10, S("plaster", "1c1c22"), 0.013, WALL, (0.8, 3.0), 0.3, S("plates", "6c6c74"), bends=2)
    e.put(4, 0.34, meter, "side", WALL, (0.4, 3))
    e.put(5, 0.40, wall_vent, "side", WALL, (0.3, 4))
    e.put(8, 0.34, flyposter, "side", ("brick", "concrete"), (0.2, 3))
    e.put(8, 0.42, bare_brick("7c5a58"), "side", ("brick",), (0.1, 5))
    e.put(4, 0.34, milk_crate, where=aside(1.6))
    e.put(1, 0.38, boombox, where=aside(1.6))
    e.put(2, 0.36, toolbox, where=aside(1.6))
    e.put(6, 0.24, [bucket("7c8890"), paint_tin, spray], where=aside(1.3))
    e.put(4, 0.34, potted(), where=aside(1.8))
    e.put(20, 0.22, RUBBISH, where=aside(1.2))
    e.put(26, 0.13, weeds(h=0.20), where=aside(1.2), nook=0.1)
    e.put(9, 0.20, ironmongery, where=aside(1.2))
    e.put(5, 0.17, pigeon, where=aside(1.6))
    e.put(12, 0.17, pigeon, "ledge", z=(0.4, 5.0))


@own
def room_yard(s, e):
    e.runs(12, S("plates", "54545e"), 0.040, ("brick",), (1.2, 4.0), 0.55, S("plates", "2c2c34"), bends=2)
    e.runs(14, S("plaster", "1c1c22"), 0.014, ("brick",), (1.0, 3.4), 0.35, S("plates", "6c6c74"), bends=3)
    e.put(6, 0.34, meter, "side", ("brick",), (0.7, 4.0))
    e.put(6, 0.42, wall_vent, "side", ("brick",), (0.8, 5.5))
    e.put(14, 0.36, flyposter, "side", ("brick", "planks", "concrete"), (0.5, 3.2))
    e.put(12, 0.50, bare_brick("8a5a50"), "side", ("brick",), (0.3, 6))
    e.put(4, 0.30, ivy(l=1.6), "side", ("brick",), (1.8, 6))
    e.put(3, 0.22, gloves_, where=aside(1.4))
    e.put(5, 0.34, milk_crate, where=aside(1.8))
    e.put(4, 0.24, bucket("7c8890", "a8c0cc"), where=aside(1.6))
    e.put(26, 0.22, RUBBISH, where=aside(1.3))
    e.put(10, 0.20, bottles_loose, where=aside(1.3))
    e.put(10, 0.17, banknotes, where=aside(1.2))
    e.put(20, 0.13, weeds(), where=aside(1.6), nook=0.1)


@own
def room_shop(s, e):
    e.runs(12, S("plates", "54545e"), 0.040, ("brick", "plaster", "concrete"), (1.2, 4.0), 0.55, S("plates", "2c2c34"), bends=2)
    e.runs(14, S("plaster", "1c1c22"), 0.014, ("brick", "plaster", "concrete"), (1.0, 3.4), 0.35, S("plates", "6c6c74"), bends=3)
    e.put(5, 0.34, meter, "side", ("brick",), (0.7, 4.0))
    e.put(6, 0.42, wall_vent, "side", ("brick",), (0.8, 5.5))
    e.put(14, 0.36, flyposter, "side", ("brick", "planks", "plaster"), (0.5, 3.2))
    e.put(12, 0.50, bare_brick("8a5a50"), "side", ("brick",), (0.3, 6))
    e.put(5, 0.30, ivy(l=1.6), "side", ("brick",), (1.8, 6))
    e.put(6, 0.32, wall_lamp("ffb468", 22), "side", ("brick",), (2.0, 5.0))
    e.put(4, 0.34, milk_crate, where=aside(1.6))
    e.put(18, 0.22, RUBBISH, where=aside(1.2))
    e.put(2, 0.24, umbrella_dead, where=aside(1.8))
    e.put(6, 0.17, coins_(), where=aside(0.9))
    e.put(18, 0.13, weeds(), where=aside(1.6), nook=0.1)
    e.put(3, 0.24, rat, where=aside(1.4))


@own
def room_card_library(s, e):
    e.put(4, 0.30, sconce, "side", ("brick", "plaster"), (1.4, 3.2))
    e.put(9, 0.26, books, where=aside(1.8))
    e.put(4, 0.24, [book, scroll], where=aside(1.6))
    e.put(3, 0.34, potted("4c7c50", "7c4c6c"), where=aside(2.4))
    e.put(8, 0.15, [mug("6c4c9c"), candle_stub(), books, dice_], "ledge", ("planks",), (0.35, 1.3))
    e.put(3, 0.34, crate_open("8c6c50", books), where=aside(2.6))
    e.put(5, 0.18, cards_, where=aside(1.7))


@own
def room_deck_builder(s, e):
    e.put(6, 0.075, chips_, "any", ("planks",), None, lambda p: abs(p.x) > 0.55 or p.y > 0.7)
    e.put(5, 0.075, coins_(n=6), "any", ("planks",), None, lambda p: abs(p.x) > 0.6 or p.y > 0.8)
    e.put(3, 0.075, dice_, "any", ("planks",), None, lambda p: abs(p.x) > 0.5 or p.y > 0.7)


@own
def room_auction_house(s, e):
    e.runs(12, S("plates", "54545e"), 0.040, WALL, (1.2, 4.0), 0.5, S("plates", "2c2c34"), bends=2)
    e.runs(12, S("plaster", "1c1c22"), 0.014, WALL, (1.0, 3.4), 0.35, S("plates", "6c6c74"), bends=3)
    e.put(5, 0.34, meter, "side", ("brick",), (0.8, 4.0))
    e.put(10, 0.38, flyposter, "side", ("brick",), (0.8, 2.2))
    e.put(10, 0.50, bare_brick("8a5a58"), "side", ("brick",), (0.3, 6))
    e.put(6, 0.36, picture_of("card", 0.07, 0.62), "side", WALL, (1.2, 3.4))
    e.put(5, 0.36, crate_open("9c7c58", books), where=aside(2.4))
    e.put(14, 0.22, [newspaper, clipboard, takeaway, rag("5c3c6c")], where=aside(1.3))
    e.put(8, 0.17, banknotes, where=aside(1.2))
    e.put(4, 0.34, [toolbox, milk_crate, coil_rope], where=aside(2.2))
    e.put(8, 0.17, [mug("30a0a0"), clipboard, coins_()], "ledge", ("planks",), (0.35, 1.5))


@own
def room_achievements(s, e):
    e.runs(6, S("brass", "a88058"), 0.026, WALL, (1.0, 3.0), 0.6, S("plates", "3c3430"), bends=2)
    e.put(4, 0.30, sconce, "side", ("brick",), (1.6, 3.0))
    e.put(8, 0.36, picture_of("photo", 0.06, 0.52, lambda s_: s_.r.choice(sorted(sc.FACES))), "side", ("brick",), (1.2, 3.4))
    e.put(5, 0.42, bare_brick("8a5444"), "side", ("brick",), (0.3, 4))
    e.put(4, 0.24, gloves_, where=aside(1.9))
    e.put(3, 0.30, champagne, where=aside(2.0))
    e.put(6, 0.26, books, where=aside(2.0))
    e.put(4, 0.22, [boots, newspaper], where=aside(1.9))
    e.put(3, 0.34, potted("4c7c48", "b08848"), where=aside(2.4))
    e.put(8, 0.15, [mug("c8a050"), coins_(), cocktail], "ledge", None, (0.35, 1.5))
