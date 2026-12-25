# Builds the city for Story Mode: six districts, one a clan, round the old town, on an island. render_city.py films it.
#
# It's built like the arenas' sets (make_sets.py: real metres, named materials), one District at a time, so each has its own
# lights and the game can put them out and bring them back.
# Materials of its own: "Front|<style>|<surface>|<tint>" a building's front (its UVs count windows and floors) and
# "Beam|<colour>" a searchlight's.
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy                                  # noqa: E402
import bmesh                                # noqa: E402
from mathutils import Matrix, Vector, noise  # noqa: E402
import set_dress                            # noqa: E402
import sways                                # noqa: E402
import set_life as sl                       # noqa: E402
from make_sets import Glow, RX, RY, RZ, S, Set, T, TAU, paint  # noqa: E402
import set_places as sp                     # noqa: E402
from make_totems import OUT                 # noqa: E402

LITE = False           # (True: without its small things, for a quick look)
MIDDLE = 91.0          # from the town's middle to a district's
RIM = 138.0            # the island's edge
ROAD = (46.5, 56.5)    # the ring road, the railway over it
ORDER = ["arsonists", "militia", "wildcard", "pirates", "underworld", "nebula"]
NEON = {"arsonists": ["ff5a14", "ff9a2a", "ff2a1a"], "militia": ["a8ff30", "e8ffb0", "ffd050"], "wildcard": ["ffb020", "ff2a8a", "30d0ff", "ff5030"],
        "pirates": ["20e8c0", "ffb050", "30b0ff"], "underworld": ["9a40ff", "ff3070", "c080ff"], "nebula": ["6a5aff", "40c8ff", "c060ff"], "town": ["ff2a8a", "20c8ff", "ffb040", "a040ff"]}
WINDOW = {"punched": (2.1, 3.1), "glass": (1.7, 3.5), "ribbon": (2.6, 3.3), "shop": (3.2, 4.2), "gothic": (2.6, 5.2)}
FLAT = RX(math.pi / 2)  # (a ring stands up by itself)
COAST = (124.5, 130.0)  # the road round the shore
CUBE = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))


class District(Set):
    def __init__(self, name, place, seed):
        super().__init__(name, seed)
        self.place, self.moves, self.smokes = place, [], []
        self.beams, self.rings, self.loose = [], [], []      # what the game draws (searchlights, lights running round), what stirs (set_life.py)
        self.nook = 9.0
        self.fine = 9.0 if LITE else 4.5   # the longest edge that keeps light of its own
        self.neon_of = NEON[name]

    # ── Quick shapes ─────────────────────────────────────────────────────────

    def cube(self, m, q, x, y, z, w, d, h, taper=1.0):
        """Standing on z, in the frame q."""
        bm = self.mesh(m)
        v = [bm.verts.new(q @ Vector((x + a * w / 2 * k, y + b * d / 2 * k, zz))) for zz, k in ((z, 1.0), (z + h, taper)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for f in CUBE:
            bm.faces.new([v[i] for i in f])

    def shell(self, q, w, d, z, h, tint, style, surface="concrete", sides=(0, 1, 2, 3)):
        """Four walls of windows. Their UVs: whole windows across, floors up, and a patch of numbers of their own."""
        m = paint("Front|%s|%s|%s" % (style, surface, tint))
        bm = self.mesh(m)
        uv = bm.loops.layers.uv.verify()
        cw, ch = WINDOW[style]
        for side in sides:
            across, out = (w, d) if side % 2 == 0 else (d, w)
            f = q @ RZ(side * math.pi / 2)
            cols, rows = max(1, round(across / cw)), max(1, int(h / ch + 0.4))
            u0, v0 = self.r.randint(0, 60) * 32, self.r.randint(0, 30) * 32
            nx, nz = max(1, round(across / self.fine)), max(1, round(h / self.fine))
            g = [[bm.verts.new(f @ Vector((-across / 2 + across * i / nx, -out / 2, z + h * j / nz))) for i in range(nx + 1)] for j in range(nz + 1)]
            for j in range(nz):
                for i in range(nx):
                    face = bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
                    for loop, (a, b) in zip(face.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                        loop[uv].uv = (u0 + 1 + cols * a / nx, v0 + 1 + rows * b / nz)

    def moving(self, x, y, z, speed, build, tilt=None, tag=""):
        """What build() makes, round (0, 0, 0), turns for ever. tag: what render_city.py knows it by."""
        keep, self.bm = self.bm, {}
        build()
        self.moves.append((T(x, y, z) @ (tilt or Matrix()), speed, self.bm, tag))
        self.bm = keep

    def beam(self, x, y, z, lean, long_, wide, tint, speed, ways=1):
        """A searchlight, going round: the game draws it. lean: from straight up; wide: at its far end; ways: how many at once."""
        self.beams.append({"at": (x, y, z), "lean": lean, "long": long_, "wide": wide, "tint": tint, "speed": speed, "ways": ways})

    def smoke(self, x, y, z, size):
        self.smokes.append((x, y, z, size))

    # ── Buildings ────────────────────────────────────────────────────────────

    def building(self, x, y, w, d, h, turn=0.0, kind=None, crown=None, sign=True, tint=None):
        r = self.r
        kind = kind or r.choice(("brick", "brick", "deco", "deco", "glass", "slab"))
        q = T(x, y, 0) @ RZ(turn)
        stone = S("concrete", r.choice(("8c8680", "9a948c", "7c7c84")))
        dark = S("plates", "4a4a50")
        self.cube(S("concrete", "86868a"), q, 0, 0, 0, w + 3.0, d + 3.0, 0.22)
        self.shell(q, w, d, 0.2, 4.2, "6a6664", "shop")
        self.cube(stone, q, 0, 0, 4.4, w + 0.7, d + 0.7, 0.45)
        if not LITE:
            for side in range(4):                                     # awnings over the shops
                if r.random() < 0.6:
                    f = q @ RZ(side * math.pi / 2)
                    out, l = (d if side % 2 == 0 else w) / 2, r.uniform(2.2, 3.4)
                    self.cube(S("carpet", r.choice(("7a2c2c", "2c4a5a", "5a5a30", "6a3a5a"))), f @ T(r.uniform(-w / 5, w / 5), -out - 0.6, 3.1) @ RX(0.35), 0, 0, 0, l, 1.3, 0.08)
        top = h
        if kind == "deco":
            tint = tint or r.choice(("a89c8c", "8c8c94", "9c8878"))
            z, k = 4.85, 1.0
            steps = [(1.0, 0.58), (0.76, 0.84), (0.52, 1.0)] if h > 26 else [(1.0, 0.72), (0.7, 1.0)]
            for k, share in steps:
                hh = h * share - z
                self.shell(q, w * k, d * k, z, hh, tint, "punched", "blocks")
                for a in (-1, 1):                                     # piers up the corners, and between
                    for b in (-1, 1):
                        self.cube(stone, q, a * w * k / 2, b * d * k / 2, z, 0.8, 0.8, hh + 0.9)
                if not LITE:
                    n = max(1, int(w * k / 4.2))
                    for side in range(4):
                        f = q @ RZ(side * math.pi / 2)
                        ac, out = ((w, d) if side % 2 == 0 else (d, w))
                        for i in range(1, n):
                            self.cube(stone, f, -ac * k / 2 + ac * k * i / n, -out * k / 2 - 0.05, z, 0.36, 0.34, hh + 0.5)
                self.cube(stone, q, 0, 0, z + hh, w * k + 0.7, d * k + 0.7, 0.4)
                self.cube(S("roofing", "8a8a90"), q, 0, 0, z + hh + 0.4, w * k, d * k, 0.06)
                z += hh + 0.4
            top = z
            self.cube(stone, q, 0, 0, z, w * 0.3, d * 0.3, 2.4, 0.7)
            self.cube(dark, q, 0, 0, z + 2.4, 0.3, 0.3, h * 0.14, 0.2)
            self.cube(Glow("ff2020", 3), q, 0, 0, z + 2.4 + h * 0.14, 0.35, 0.35, 0.35)
            w, d = w * k, d * k
        else:
            style, surf = {"brick": ("punched", "brick"), "glass": ("glass", "plates"), "slab": ("ribbon", "concrete")}[kind]
            tint = tint or {"brick": ("b8a098", "a08c88", "c0aca0"), "glass": ("7c8694", "6c7484", "847c8c"), "slab": ("a8a8a4", "8c9094", "a09a94")}[kind][r.randint(0, 2)]
            self.shell(q, w, d, 4.85, h - 4.85, tint, style, surf)
            if kind == "brick" and not LITE:
                for i in range(2, int((h - 4.85) / 3.1), 3):          # string courses
                    self.cube(stone, q, 0, 0, 4.85 + i * 3.1 - 0.12, w + 0.24, d + 0.24, 0.24)
                n = int(w / 0.9)
                for side in range(4):                                 # the cornice's teeth
                    f, (ac, out) = q @ RZ(side * math.pi / 2), ((w, d) if side % 2 == 0 else (d, w))
                    for i in range(n):
                        self.cube(stone, f, -ac / 2 + ac * (i + 0.5) / n, -out / 2 - 0.25, h - 0.75, 0.34, 0.5, 0.6)
                if r.random() < 0.5:
                    self.escape(q @ T(r.uniform(-1.5, 1.5), -d / 2, 0), int((h - 7) / 3.1))
            elif kind == "glass" and not LITE:
                for side in range(4):                                 # fins the height of it
                    f, (ac, out) = q @ RZ(side * math.pi / 2), ((w, d) if side % 2 == 0 else (d, w))
                    n = int(ac / 1.7)
                    for i in range(0, n + 1, 2):
                        self.cube(S("plates", "8c94a0"), f, -ac / 2 + ac * i / n, -out / 2 - 0.12, 4.85, 0.12, 0.34, h - 4.4)
            elif kind == "slab" and not LITE:
                for side in (0, 2):                                   # balconies
                    f = q @ RZ(side * math.pi / 2)
                    for i in range(1, int((h - 5) / 3.3)):
                        for a in (-0.27, 0.27):
                            if r.random() < 0.85:
                                self.cube(stone, f, a * w, -d / 2 - 0.55, 4.85 + 3.3 * i, w * 0.3, 1.1, 0.16)
                                self.cube(dark, f, a * w, -d / 2 - 1.08, 4.85 + 3.3 * i + 0.16, w * 0.3, 0.05, 0.85)
            cap = 0.9
            self.cube(S("roofing", "8a8a90"), q, 0, 0, h, w - 0.4, d - 0.4, 0.05)
            for a, b, ww, dd in ((0, -d / 2, w + 0.5, 0.35), (0, d / 2, w + 0.5, 0.35), (-w / 2, 0, 0.35, d + 0.5), (w / 2, 0, 0.35, d + 0.5)):
                self.cube(stone, q, a, b, h, ww, dd, cap)
            self.clutter(q, w - 1.6, d - 1.6, h)
        if crown:                                                     # neon round the top
            for a, b, ww, dd in ((0, -d / 2 - 0.3, w + 0.7, 0.16), (0, d / 2 + 0.3, w + 0.7, 0.16), (-w / 2 - 0.3, 0, 0.16, d + 0.7), (w / 2 + 0.3, 0, 0.16, d + 0.7)):
                self.cube(Glow(crown, 2.4), q, a, b, top + 0.95 if kind != "deco" else top - 0.3, ww, dd, 0.22)
        if sign and r.random() < 0.55 and h > 14:                     # a sign down the corner, writing on it
            c, side = r.choice(self.neon_of), r.randint(0, 3)
            f, (ac, out) = q @ RZ(side * math.pi / 2), ((w, d) if side % 2 == 0 else (d, w))
            hh, zz, xx = min(12.0, h * 0.42) if kind != "deco" else 6.0, 7.0, r.choice((-1, 1)) * (ac / 2 - 0.9)
            self.cube(dark, f, xx, -out / 2 - 1.0, zz, 0.34, 1.7, hh)
            word = r.choice([w_ for w_ in DOWN if len(w_) * 1.5 <= hh] or ["BAR"])
            for i, ch in enumerate(word):
                z = zz + hh - (i + 0.5) * hh / len(word)
                for a in (-1, 1):
                    set_dress.text(self, Glow(c, 2.6), ch, f @ T(xx + a * 0.20, -out / 2 - 1.0, z) @ RZ(a * math.pi / 2), min(1.75, hh / len(word)), 0.06, 1.35)
            for b in (-1.86, -0.14):
                self.cube(Glow(c, 1.5), f, xx, -out / 2 + b, zz, 0.4, 0.07, hh)
            p = f @ Vector((xx, -out / 2 - 3.2, zz + hh / 2))
            self.lamp(p.x, p.y, p.z, c, 1500, 1.5, 0)
        return top

    def escape(self, q, floors):
        m = S("plates", "4a4644")
        for f in range(max(0, floors)):
            z = 7.6 + 3.1 * f
            self.cube(m, q, 0, -0.65, z, 3.4, 1.2, 0.07)
            for h in (0.5, 0.95):
                self.cube(m, q, 0, -1.24, z + h, 3.4, 0.04, 0.05)
                for a in (-1.7, 1.7):
                    self.cube(m, q, a, -0.65, z + h, 0.04, 1.2, 0.05)
            for i in range(7):
                self.cube(m, q, -1.7 + 3.4 * i / 6, -1.24, z, 0.035, 0.035, 0.98)
            if f:
                self.cube(m, q @ T(0, -0.75, z - 1.5) @ RY((1 if f % 2 else -1) * 0.92), 0, 0, 0, 3.7, 0.5, 0.06)

    def clutter(self, q, w, d, z):
        """What ends up on a roof."""
        r = self.r
        steel, dark = S("plates", "8c8c90"), S("plates", "4a4a50")
        self.cube(S("brick", "a89890"), q, w * 0.22, d * 0.2, z, 3.0, 2.8, 2.7)
        self.cube(S("concrete", "8a8a8c"), q, w * 0.22, d * 0.2, z + 2.7, 3.3, 3.1, 0.2)
        if LITE:
            return
        for _ in range(r.randint(1, 3)):                              # air conditioning, its fan
            f = q @ T(r.uniform(-w / 2, w * 0.05), r.uniform(-d / 2, d / 2 - 1), z) @ RZ(r.choice((0, math.pi / 2)))
            self.cube(steel, f, 0, 0, 0.25, 1.7, 1.2, 1.0)
            self.cube(dark, f, 0, 0, 1.25, 1.0, 1.0, 0.08)
            self.cube(dark, f, 0, 0, 0, 1.5, 0.2, 0.25)
        f = q @ T(-w * 0.1, -d * 0.12, z)                             # a duct
        self.cube(steel, f, 0, 0, 0.3, w * 0.6, 0.55, 0.5)
        self.cube(steel, f, w * 0.3, d * 0.12, 0.3, 0.55, d * 0.26, 0.5)
        k = r.random()
        if k < 0.35:                                                  # a water tank on legs
            p = q @ Vector((-w * 0.26, d * 0.22, z))
            wood = S("planks", "8a6a54")
            for a in (-1, 1):
                for b in (-1, 1):
                    self.cube(dark, q, -w * 0.26 + a * 0.95, d * 0.22 + b * 0.95, z, 0.16, 0.16, 2.6)
            self.cube(dark, q, -w * 0.26, d * 0.22, z + 2.5, 2.5, 2.5, 0.14)
            self.turned(wood, p.x, p.y, z + 2.64, [(0, 0), (1.3, 0), (1.24, 2.6), (0, 2.6)], 16, smooth=True)
            self.turned(S("corrugated", "6a5a54"), p.x, p.y, z + 5.24, [(1.42, 0), (0, 1.1)], 16)
            for h in (0.4, 1.3, 2.2):
                self.turned(dark, p.x, p.y, z + 2.64 + h, [(1.3, 0), (1.33, 0.04), (1.3, 0.09)], 16)
        elif k < 0.6:                                                 # an aerial, red at the tip
            self.cube(dark, q, -w * 0.3, d * 0.25, z, 0.16, 0.16, 6.5, 0.4)
            for i in range(3):
                self.cube(dark, q, -w * 0.3, d * 0.25, z + 3.2 + i, 1.5 - 0.3 * i, 0.06, 0.06)
            self.cube(Glow("ff2020", 3), q, -w * 0.3, d * 0.25, z + 6.5, 0.26, 0.26, 0.26)
        elif k < 0.85:                                                # a hoarding
            c = r.choice(self.neon_of)
            f = q @ T(0, -d / 2 + 0.6, z) @ RZ(r.choice((0.0, 0.0, math.pi)))
            l = min(w, 8.0)
            for a in (-0.42, 0, 0.42):
                self.cube(dark, f, a * l, 0.3, 0, 0.16, 0.16, 5.0)
                self.cube(dark, f @ T(a * l, 0.9, 0) @ RX(0.32), 0, 0, 0, 0.1, 0.1, 3.8)
            self.cube(dark, f, 0, 0, 1.6, l + 0.3, 0.24, 3.4)
            self.cube(Glow(c, 0.7), f, 0, -0.14, 1.75, l, 0.05, 3.1)
            for i, zz in enumerate((2.1, 3.1, 4.0)):
                x0 = -l / 2 + 0.5
                while x0 < l / 2 - 0.9:
                    ll = min(r.uniform(0.5, 1.7), l / 2 - 0.4 - x0)
                    self.cube(Glow(c, 2.6), f, x0 + ll / 2, -0.2, zz, ll, 0.06, 0.5)
                    x0 += ll + 0.3
            p = f @ Vector((0, -2.6, 3.2))
            self.lamp(p.x, p.y, p.z, c, 1300, 1.5, 0)

    # ── Streets ──────────────────────────────────────────────────────────────

    def streetlamp(self, x, y, turn=0.0, h=7.0, colour="ffb46a", power=2600):
        q, m = T(x, y, 0) @ RZ(turn), S("plates", "4a4a4e")
        self.cube(m, q, 0, 0, 0, 0.42, 0.42, 0.7, 0.6)
        self.cube(m, q, 0, 0, 0, 0.17, 0.17, h, 0.7)
        self.cube(m, q, 0, -0.9, h - 0.1, 0.1, 1.9, 0.12)
        self.cube(Glow(colour, 3.5), q, 0, -1.7, h - 0.22, 0.4, 0.8, 0.12)
        p = q @ Vector((0, -1.7, h - 0.7))
        self.lamp(p.x, p.y, p.z, colour, power, 0.3, 0)

    def car(self, q, tint, lights=True):
        """About to go -x."""
        m, d = S("plates", tint), S("plates", "242426")
        self.cube(m, q, 0, 0, 0.32, 4.3, 1.8, 0.62)
        self.cube(paint("Glass|0c1016"), q, 0.25, 0, 0.94, 2.3, 1.6, 0.55, 0.82)
        self.cube(m, q, 0.25, 0, 1.44, 1.9, 1.34, 0.07)
        for a in (-1.35, 1.35):
            self.cube(d, q, a, 0, 0.0, 0.66, 1.84, 0.64)
        if lights:
            for b in (-0.6, 0.6):
                self.cube(Glow("fff0d0", 3.5), q, -2.17, b, 0.6, 0.06, 0.4, 0.18)
                self.cube(Glow("ff1a10", 3), q, 2.17, b, 0.62, 0.06, 0.42, 0.16)

    def road(self, a, b, wide):
        """A street from a to b, its lines and its lamps."""
        a, b = Vector((*a, 0)), Vector((*b, 0))
        l = (b - a).length
        q = T(a.x, a.y, 0) @ RZ(math.atan2(b.y - a.y, b.x - a.x))
        self.cube(S("asphalt", "a4a4ac"), q, l / 2, 0, 0.0, l, wide, 0.06)
        for s in (-1, 1):
            self.cube(S("concrete", "9a9a9c"), q, l / 2, s * (wide / 2 + 0.9), 0.0, l, 1.8, 0.2)
        n = int(l / 5)
        for i in range(n):
            self.cube(S("marble", "c8c0a0"), q, (i + 0.5) * l / n, 0, 0.06, 2.2, 0.16, 0.02)
        for i in range(max(1, int(l / 15))):
            for s in (-1, 1):
                p = q @ Vector((7 + i * 15 + (s > 0) * 7, s * (wide / 2 + 1.0), 0))
                if (p - a).length < l:
                    self.streetlamp(p.x, p.y, math.atan2(b.y - a.y, b.x - a.x) + (0 if s > 0 else math.pi))
        if not LITE:
            for i in range(int(l / 9)):
                if self.r.random() < 0.55:
                    s = self.r.choice((-1, 1))
                    self.car(q @ T(i * 9 + 4, s * (wide / 2 - 1.2), 0.05) @ RZ(0 if s > 0 else math.pi), self.r.choice(("7a3030", "3a4a6a", "8a8a8c", "30302f", "8a7a40", "5a6a5a")), False)

    def land(self, m, fn=None, edge=None, step=3.4):
        """The district's slice of the island, from the ring road to the shore. fn: how high it is at x, y."""
        b = bmesh.new()
        g = []
        na, nr = (12, 10) if LITE else (30, int((RIM - ROAD[1]) / step))
        for j in range(nr + 1):
            row = []
            for i in range(na + 1):
                a = math.pi / 2 - math.radians(30) + math.radians(60) * i / na
                far = min(RIM, edge / math.sin(a)) if edge else RIM
                r = ROAD[1] + (far - ROAD[1]) * j / nr
                p = Vector((r * math.cos(a), r * math.sin(a) - MIDDLE, 0))
                side = min(1.0, max(0.0, (ROAD[1] + 24 * j / nr * 3 - ROAD[1]) / 6)) * min(1.0, min(i, na - i) / (na * 0.12)) * min(1.0, max(0.0, COAST[0] - 1 - r) / 7)
                p.z = (fn(p.x, p.y) if fn else 0.0) * side
                row.append(b.verts.new(p))
            g.append(row)
        for p, r in zip(g, g[1:]):
            for i in range(na):
                b.faces.new((p[i], r[i], r[i + 1], p[i + 1]))
        rim = [v.co.copy() for v in g[-1]]
        if not edge:
            road, kerb, dash = self.mesh(S("asphalt", "a4a4ac")), self.mesh(S("concrete", "9a9a9c")), self.mesh(S("marble", "c8c0a0"))
            at = lambda a, r, z: Vector((r * math.cos(a), r * math.sin(a) - MIDDLE, z))      # noqa: E731
            n = 16 if LITE else 40
            for i in range(n):
                a, c = (math.pi / 2 - math.radians(28) + math.radians(56) * k / n for k in (i, i + 1))
                for bm, r0, r1, z, e in ((road, *COAST, 0.07, 1.0), (kerb, COAST[0] - 1.6, COAST[0], 0.2, 1.0), (kerb, COAST[1], COAST[1] + 1.6, 0.2, 1.0), (dash, sum(COAST) / 2 - 0.09, sum(COAST) / 2 + 0.09, 0.1, 0.5)):
                    c1 = a + (c - a) * e
                    bm.faces.new([bm.verts.new(p) for p in (at(a, r0, z), at(a, r1, z), at(c1, r1, z), at(c1, r0, z))])
                if not LITE and self.r.random() < 0.3:
                    p = at((a + c) / 2, COAST[self.r.randint(0, 1)] * 1.0, 0.07)
                    self.r.choice("abcde")                             # (there was a car standing here: there's traffic now, and the rest stays as it was)
        self.pour(b, m, smooth=True)
        for f in self.bm[m.name].faces:
            if f.normal.z < 0:
                f.normal_flip()
        w = self.mesh(S("blocks", "8c8c94"))                          # the sea wall
        for p, r in zip(rim, rim[1:]):
            w.faces.new([w.verts.new(c) for c in (r, p, p + Vector((0, 0, -7)), r + Vector((0, 0, -7)))])
            mid, l = (p + r) / 2, (r - p).length
            q = T(mid.x, mid.y, mid.z) @ RZ(math.atan2(r.y - p.y, r.x - p.x))
            self.cube(S("concrete", "9a9a9c"), q, 0, 0.3, -0.3, l + 0.1, 1.0, 0.9)
        for i in range(3, na - 2, 8 if LITE else 5):
            p = rim[i]
            self.streetlamp(p.x * 0.985, p.y - 1.4, math.pi, 5.0, "ffd09a", 1300)

    def spots(self, n, near, far, keep=lambda x, y: True, gap=14.5):
        """Where buildings can stand: near to far from the district's middle, off the roads."""
        out = []
        for _ in range(4000):
            if len(out) == n:
                break
            a, r = self.r.uniform(0, TAU), math.sqrt(self.r.uniform(near * near, far * far))
            x, y = r * math.cos(a), r * math.sin(a)
            wide, big = abs(math.atan2(x, y + MIDDLE)), math.hypot(x, y + MIDDLE)
            if big < ROAD[1] + 9.5 or big > COAST[0] - 7.5 or (math.radians(30) - wide) * big < 13.5:
                continue
            if keep(x, y) and all(math.dist((x, y), p) > gap for p in out):
                out.append((x, y))
        return out

    def blocks(self, spots, low, high, crowns=0.2, kinds=None):
        for x, y in spots:
            self.building(x, y, self.r.uniform(8.5, 11.5), self.r.uniform(8.5, 11.5), self.r.uniform(low, high), turn=self.r.choice((0, 0, 0.12, -0.12)),
                          kind=self.r.choice(kinds) if kinds else None, crown=self.r.choice(self.neon_of) if self.r.random() < crowns else None)

    def house(self, x, y, turn, brick):
        """Two floors and a pitched roof."""
        r = self.r
        w, dd, h = r.uniform(7, 8.6), r.uniform(6.2, 7.4), r.choice((6.4, 6.4, 9.5))
        q = T(x, y, 0) @ RZ(turn)
        self.cube(S("concrete", "86868a"), q, 0, 0, 0, w + 1.6, dd + 1.6, 0.2)
        self.shell(q, w, dd, 0.2, h, brick, "punched", "brick")
        rf = S("corrugated", r.choice(("5a4a4a", "4a5058", "6a5448")))
        bm = self.mesh(rf)
        v = [bm.verts.new(q @ Vector((a * (w / 2 + 0.4), c * (dd / 2 + 0.5), h + z))) for a in (-1, 1) for c, z in ((-1, 0.0), (0, 2.9), (1, 0.0))]
        for f in ((1, 0, 3, 4), (2, 1, 4, 5), (0, 2, 5, 3), (0, 1, 2), (4, 3, 5)):
            bm.faces.new([v[i] for i in f])
        self.cube(S("brick", brick), q, w * 0.3, 0.8, h + 0.6, 0.9, 0.9, 3.0)
        if not LITE:
            self.cube(S("concrete", "8a8a8c"), q, w * 0.3, 0.8, h + 3.6, 1.1, 1.1, 0.16)
            self.cube(S("planks", "6a4a3c"), q, -w * 0.2, -dd / 2 - 0.06, 0.2, 1.1, 0.12, 2.2)
            self.cube(S("concrete", "8c8680"), q, -w * 0.2, -dd / 2 - 0.6, 2.7, 1.9, 1.3, 0.14)
        self.cube(Glow("ffc070", 3), q, -w * 0.2, -dd / 2 - 0.3, 2.45, 0.24, 0.24, 0.2)
        p = q @ Vector((-w * 0.2, -dd / 2 - 1.2, 2.3))
        self.lamp(p.x, p.y, p.z, "ffb868", 260, 0.3, 0)

    def leafy(self, x, y, h, tint="4c6a3c", z=0.0):
        """A tree in leaf, a ball of it or three."""
        self.cube(S("planks", "6a5a4c"), T(x, y, z), 0, 0, 0, 0.36, 0.36, h * 0.5)
        for k in range(1 if LITE else 3):
            b = bmesh.new()
            bmesh.ops.create_icosphere(b, subdivisions=1 if LITE else 2, radius=1.0)
            s = h * (0.34 if k == 0 else 0.23)
            for v in b.verts:
                v.co *= s * (1 + 0.45 * noise.noise(v.co * 2.3 + Vector((x, y, k))))
            a = self.r.uniform(0, TAU)
            self.pour(b, S("carpet", tint), T(x + (k > 0) * s * 0.9 * math.cos(a), y + (k > 0) * s * 0.9 * math.sin(a), z + h * (0.68 if k == 0 else 0.52)), True)

    def pine(self, x, y, h, tint="3c5a40", z=0.0):
        self.cube(S("planks", "5a4a40"), T(x, y, z), 0, 0, 0, 0.36, 0.36, h * 0.3)
        self.turned(S("carpet", tint), x, y, z, [(h * 0.24, h * 0.2), (h * 0.1, h * 0.48), (h * 0.19, h * 0.44), (h * 0.07, h * 0.72), (h * 0.13, h * 0.68), (0, h)], 7, smooth=False)

    def fringe(self, n, near, houses=0.5, brick=("a88c80", "9c9088", "b09a8c"), tree=None, keep=lambda x, y: True, up=None):
        """The rest of the district: small houses and trees wherever there's room."""
        for x, y in self.spots(n, near, 60, keep, 11.5):
            if self.r.random() < houses:
                self.house(x, y, self.r.choice((0, math.pi / 2, math.pi, -math.pi / 2)) + self.r.uniform(-0.1, 0.1), self.r.choice(brick))
            elif tree:
                for _ in range(2 if LITE else 5):
                    a, b = x + self.r.uniform(-4.5, 4.5), y + self.r.uniform(-4.5, 4.5)
                    tree(a, b, self.r.uniform(4, 7.5), z=up(a, b) if up else 0.0)

    # ── Out ──────────────────────────────────────────────────────────────────

    def objects(self):
        out, lit = [], []
        for matrix, speed, bms, tag in [(None, 0, self.bm, "")] + self.moves:
            for name, bm in bms.items():
                kind = name.split("|")[0]
                bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
                if kind == "S" and matrix is None:
                    for _ in range(6):
                        long = [e for e in bm.edges if e.calc_length() > self.fine]
                        if not long or len(bm.verts) > 160000:
                            break
                        bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=True)
                        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
                me = bpy.data.meshes.new(self.name)
                bm.to_mesh(me)
                bm.free()
                me.materials.append(bpy.data.materials[name])
                o = bpy.data.objects.new("D_%s_%d" % (self.name, len(out)) if matrix is None else "Move_%s_%d_%d" % (self.name, round(speed * 1000), len(out)), me)
                o.matrix_world = self.place @ (matrix or Matrix())
                bpy.context.collection.objects.link(o)
                o["tag"] = tag
                out.append(o)
                if matrix is None and kind in ("S", "Front"):
                    lit.append(o)
        for m, me in self.loose:
            me.materials.append(m)
            o = bpy.data.objects.new("D_%s_%d" % (self.name, len(out)), me)
            o.matrix_world = self.place
            bpy.context.collection.objects.link(o)
            out.append(o)
        self.loose = []
        for i, (x, y, z, size) in enumerate(self.smokes):
            self.mark("Smoke_%s_%d_%d" % (self.name, round(size * 10), i), x, y, z)
        self.mark("At_" + self.name, 0, 0, 0)
        for o in bpy.data.objects:                                    # (the lamps, made where the district thinks it is)
            if o.type == "LIGHT" and not o.get("put"):
                o.matrix_world = self.place @ T(*o.location)
                o["put"] = 1
        return out, lit

    def mark(self, name, x, y, z):
        e = bpy.data.objects.new(name, None)
        e.matrix_world = self.place @ T(x, y, z)
        bpy.context.collection.objects.link(e)


def bumps(x, y, scale, seed=0.0, n=5):
    return noise.fractal(Vector((x * scale + seed, y * scale, seed)), 1.0, 2.0, n)


# In every district x runs round the city, y out of it (the front, seen from outside, is +y).

def arsonists(d):
    cx, cy, top = 0.0, 1.0, 27.0
    flows = [(1.25, 0.30), (2.3, 0.22), (-0.25, 0.2), (3.7, 0.18), (1.78, 0.045), (0.55, 0.06), (2.85, 0.05), (0.98, 0.035), (4.7, 0.09), (-0.8, 0.05)]

    def lane(a, r):
        """How deep in one of the lava's channels (0 to 1)."""
        best = 0.0
        for a0, wide in flows:
            m = a0 + 0.10 * math.sin(r * 0.33 + a0 * 5) + 0.05 * math.sin(r * 0.8 + a0)
            off = abs(math.remainder(a - m, TAU)) * r / (wide * 9.0)
            best = max(best, max(0.0, 1 - off * off))
        return best

    def high(x, y):
        dx, dy = x - cx, y - cy
        r, a = math.hypot(dx, dy), math.atan2(dy, dx)
        if r > 33:
            return 0.0
        t = max(0.0, 1 - (r - 8.0) / 25.0) if r > 8 else 1.0
        h = top * t ** 1.75
        ridge = abs(math.sin(a * 6.5 + 0.8 * math.sin(r * 0.2))) ** 0.7
        h *= 0.80 + 0.26 * ridge * (1 - 0.75 * t) + 0.16 * bumps(x, y, 0.16, 3) + 0.10 * t
        h -= 1.3 * lane(a, r) * min(1, t * 4)
        if r < 8.4:                                                   # the crater
            h = min(h, top * 0.78 + (r / 8.4) ** 5 * 5.0)
        return max(0.0, h) + 0.25 * bumps(x, y, 0.5, 9) * min(1, t * 6)
    d.land(S("soil", "7c6860"), None)
    b = bmesh.new()                                                   # the mountain
    na, nr = (48, 18) if LITE else (150, 52)
    g = []
    for j in range(nr + 1):
        r = 33.0 * (j / nr) ** 1.15
        g.append([b.verts.new((cx + r * math.cos(TAU * i / na), cy + r * math.sin(TAU * i / na), high(cx + r * math.cos(TAU * i / na), cy + r * math.sin(TAU * i / na)) - (0.4 if j == nr else 0))) for i in range(na)])
    for p, r in zip(g, g[1:]):
        for i in range(na):
            b.faces.new((p[i], r[i], r[(i + 1) % na], p[(i + 1) % na]))
    d.pour(b, S("rock", "5a4844"), smooth=True)
    for f in d.bm[S("rock", "5a4844").name].faces:
        if f.normal.z < 0:
            f.normal_flip()
    d.turned(Glow("ff6a14", 1.5, "lava"), cx, cy, top * 0.80, [(7.6, 0), (4, 0.1), (0, 0.15)], 40)
    d.lamp(cx, cy, top + 3, "ff6a20", 26000, 3, 0)
    for a0, wide in flows:
        b = bmesh.new()
        rows, n = [], 14 if LITE else 40
        for i in range(n + 1):
            r = 7.4 + (24.5 + 5 * wide) * i / n
            m = a0 + 0.10 * math.sin(r * 0.33 + a0 * 5) + 0.05 * math.sin(r * 0.8 + a0)
            half = wide * (3.2 + 2.6 * (i / n) ** 2 + 0.7 * math.sin(r * 1.1 + a0))
            if i > n * 0.9:
                half *= 1.0 - (i - n * 0.9) / (n * 0.12)
            row = []
            for k in range(7):
                o = -1 + k / 3
                aa = m + o * half / r
                x, y = cx + r * math.cos(aa), cy + r * math.sin(aa)
                row.append(b.verts.new((x, y, high(x, y) + 0.55 * (1 - o * o) + 0.12)))
            rows.append(row)
            if i % 6 == 3:
                x, y = cx + r * math.cos(m), cy + r * math.sin(m)
                d.lamp(x, y, high(x, y) + 2.4, "ff5a14", 1300 if wide > 0.1 else 420, 1.0, 0)
        for p, r in zip(rows, rows[1:]):
            for k in range(6):
                b.faces.new((p[k], r[k], r[k + 1], p[k + 1]))
        d.pour(b, Glow("ff6010", 1.5, "lava"), smooth=True)
    for i in range(14 if LITE else 46):                               # what it threw out
        a, r = d.r.uniform(0, TAU), d.r.uniform(14, 37)
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        k = d.r.uniform(0.8, 2.6)
        d.rock(S("rock", "5a4844"), x, y, high(x, y) - 0.4, k * 1.3, k, k, i, 0.45, 2, a)
    d.smoke(cx, cy, top + 1, 7.0)
    # The works on the town's side: furnaces, tanks, chimneys that burn
    st, rust = S("plates", "7a6a62"), S("corrugated", "8a6050")
    for x, y, h in ((-25, -21, 25), (-18.5, -24.5, 28), (24, -20, 23)):
        d.turned(S("brick", "a87c6c"), x, y, 0, [(2.3, 0), (2.3, 1.2), (1.9, 1.4), (1.25, h - 1), (1.6, h - 0.8), (1.6, h), (1.1, h), (1.0, h - 2)], 12 if LITE else 22)
        for z in (h * 0.35, h * 0.6, h * 0.85):
            d.turned(st, x, y, z, [(1.95 - 0.62 * z / h, 0), (2.05 - 0.62 * z / h, 0.1), (2.05 - 0.62 * z / h, 0.3), (1.95 - 0.62 * z / h, 0.4)], 16)
        d.turned(Glow("ff8020", 2.6, "lava"), x, y, h - 0.4, [(1.0, 0), (1.15, 1.2), (0.7, 3.0), (0.25, 4.3), (0, 5.0)], 12)
        d.lamp(x, y, h + 4, "ff7a28", 5000, 1.5, 0)
        d.smoke(x, y, h + 4, 2.6)
    q = T(8, -22, 0)
    d.cube(rust, q, 0, 0, 0, 19, 10, 8.0)                             # the foundry, its saw-tooth roof lit from under
    for i in range(4):
        d.cube(rust, q @ T(-7.1 + 4.75 * i, 0, 8.0) @ RY(-0.42), 0, 0, 0, 5.0, 10, 0.25)
        d.cube(Glow("ff8a30", 1.2), q, -4.95 + 4.75 * i, 0, 8.0, 0.1, 9.6, 1.9)
    for i in range(5):
        d.cube(Glow("ff9a40", 1.4), q, -7.4 + 3.7 * i, 5.03, 1.0, 2.2, 0.06, 3.6)
        d.cube(st, q, -7.4 + 3.7 * i, 5.1, 2.7, 2.3, 0.1, 0.16)
    d.lamp(8, -14.5, 3.5, "ff8a34", 2600, 1.5, 0)
    for x, y, r in ((-9.5, -24, 3.0), (-9.8, -16.8, 2.6)):            # tanks, pipes between
        d.turned(S("plates", "8a7a70"), x, y, 0, [(r, 0), (r, 5.6), (r * 0.7, 6.4), (0, 6.7)], 14 if LITE else 26)
        for z in (1.6, 3.4, 5.2):
            d.turned(st, x, y, z, [(r, 0), (r + 0.09, 0.06), (r, 0.12)], 20)
        d.cube(Glow("ff4a20", 3), T(x, y, 6.7), 0, 0, 0, 0.3, 0.3, 0.3)
    if not LITE:
        for z in (2.2, 2.9, 3.6):
            d.pipe(st, [(-18, -24.5, z), (-13, -21 - z * 0.3, z), (-6, -20.4, z), (-1.5, -21, z)], 0.24, True)
    d.blocks(d.spots(7, 33, 47, lambda x, y: y < 12 and not (-30 < x < 30 and y > -36)), 12, 22, 0.1, ("brick", "brick", "slab"))
    d.fringe(16, 34, 0.75, tree=lambda x, y, h, z: d.cube(S("planks", "3a302c"), T(x, y, z) @ RX(d.r.uniform(-0.1, 0.1)), 0, 0, 0, 0.5, 0.5, h, 0.15), keep=lambda x, y: math.hypot(x, y - 1) > 36 and not (-32 < x < 32 and y < -10))


def militia(d):
    d.land(S("concrete", "8c9084"))
    wall, green, st = S("concrete", "8c9282"), S("corrugated", "74825c"), S("plates", "5c6850")
    n = 10
    for i in range(n):                                                # the wall, eight metres of it, wire on the top
        a, b = TAU * i / n + math.pi / 2 + math.pi / n, TAU * (i + 1) / n + math.pi / 2 + math.pi / n
        if i == n - 1:
            continue
        p, r = Vector((31 * math.cos(a), 1 + 28 * math.sin(a), 0)), Vector((31 * math.cos(b), 1 + 28 * math.sin(b), 0))
        l = (r - p).length
        q = T(p.x, p.y, 0) @ RZ(math.atan2(r.y - p.y, r.x - p.x))
        d.cube(wall, q, l / 2, 0, 0, l, 1.1, 5.0)
        d.cube(wall, q, l / 2, 0, 5.0, l, 1.6, 0.35)
        if not LITE:
            for k in range(int(l / 2.6)):                             # buttresses, wire
                d.cube(wall, q, 1.3 + k * 2.6, -0.65, 0, 0.5, 0.5, 4.8)
                d.cube(st, q @ T(1.3 + k * 2.6, 0, 5.3) @ RX(0.5), 0, 0, 0, 0.07, 0.07, 1.3)
            for z, y in ((5.7, -0.2), (6.0, -0.36), (6.3, -0.52)):
                d.cube(st, q, l / 2, y, z, l, 0.04, 0.04)
        d.cube(wall, T(p.x, p.y, 0), 0, 0, 0, 4.0, 4.0, 9.0, 0.86)    # towers on the corners
        d.cube(st, T(p.x, p.y, 9), 0, 0, 0, 4.6, 4.6, 0.3)
        d.shell(T(p.x, p.y, 0), 3.6, 3.6, 9.3, 2.4, "7c8468", "ribbon", "plates")
        d.cube(green, T(p.x, p.y, 11.7), 0, 0, 0, 5.2, 5.2, 0.35, 0.8)
        out = math.atan2(p.y - 1, p.x)
        f = T(p.x, p.y, 12.05) @ RZ(out - math.pi / 2)
        d.cube(st, f, 0, 0, 0, 1.8, 0.3, 0.5)
        for k in (-0.6, 0, 0.6):
            d.cube(Glow("f4ffd0", 3.5), f @ T(k, 0.35, 0.6) @ RX(-0.5), 0, 0, 0, 0.5, 0.2, 0.45)
        d.lamp(p.x * 1.12, 1 + (p.y - 1) * 1.12, 9.5, "e8ffb0", 3400, 0.8, 0)
        d.lamp(p.x * 0.86, 1 + (p.y - 1) * 0.86, 9.5, "e8ffb0", 2200, 0.8, 0)
        if i in (2, 6, 8):                                            # searchlights, going round
            d.cube(st, T(p.x, p.y, 13.4), 0, 0, -0.6, 1.1, 1.1, 1.1)
            d.beam(p.x, p.y, 13.6, 0.85, 120, 9.0, "dcffb0", 0.22 * (1 if i % 4 else -1))
    # The gate, facing out
    for x in (-7.2, 7.2):
        d.cube(wall, T(x, 28, 0), 0, 0, 0, 3.4, 4.0, 8.5)
        d.cube(Glow("ffd050", 3), T(x, 30.1, 6.4), 0, 0, 0, 1.6, 0.1, 0.5)
    d.cube(st, T(0, 28, 6.4), 0, 0, 0, 12, 1.4, 1.6)
    for i in range(9):
        d.cube(S("plates", "c0a030" if i % 2 else "2c2c2c"), T(-4.8 + 1.2 * i, 28.75, 6.8), 0, 0, 0, 1.2, 0.06, 0.8)
    for i in range(4):                                                # barracks with round roofs
        for x in (-19.5, 19.5):
            y = -16 + i * 8.6
            if abs(y) > 15 and abs(x) > 18:
                x *= 0.86
            d.shell(T(x, y, 0), 11, 5.6, 0, 3.2, "8c9478", "ribbon", "corrugated")
            b = bmesh.new()
            k = 6 if LITE else 12
            rows = [[b.verts.new((x + e * 5.7, y + 3.0 * math.cos(math.pi * j / k), 3.1 + 2.0 * math.sin(math.pi * j / k))) for j in range(k + 1)] for e in (-1, 1)]
            for j in range(k):
                b.faces.new((rows[0][j], rows[1][j], rows[1][j + 1], rows[0][j + 1]))
            for row in rows:
                b.faces.new(row)
            d.pour(b, green, smooth=False)
            d.cube(Glow("e8ffb0", 2.6), T(x - math.copysign(5.65, x), y, 2.4), 0, 0, 0, 0.12, 0.9, 0.2)
            d.lamp(x - math.copysign(7, x), y, 2.6, "e8ffb0", 420, 0.5, 0)
    # Command: a bunker with a tower on it, the mast, the dish going round
    d.cube(wall, T(0, -3, 0), 0, 0, 0, 17, 13, 5.5, 0.9)
    d.shell(T(0, -3, 0), 9, 8, 5.5, 13, "8c9880", "ribbon")
    d.cube(wall, T(0, -3, 18.5), 0, 0, 0, 10, 9, 0.7)
    d.shell(T(0, -3, 0), 11, 10, 19.2, 3.4, "7c8870", "glass", "plates")
    d.cube(wall, T(0, -3, 22.6), 0, 0, 0, 12, 11, 0.6)
    for a, b, w, dd in ((0, -8.6, 12, 0.14), (0, 2.6, 12, 0.14), (-6.1, -3, 0.14, 11), (6.1, -3, 0.14, 11)):
        d.cube(Glow("a8ff30", 2.4), T(a, b, 22.9), 0, 0, 0, w, dd, 0.2)
    d.lamp(0, 6, 15, "b8ff50", 2600, 1.5, 0)
    d.cube(st, T(4, -5, 23.2), 0, 0, 0, 0.3, 0.3, 12, 0.3)
    b = d.mesh(S("carpet", "6c8c30"))
    pts = [[b.verts.new((4.15 + 6.0 * i / 10, -5 + 0.45 * math.sin(i * 0.9), z + 0.2 * math.sin(i * 0.7))) for i in range(11)] for z in (31.0, 34.6)]
    for i in range(10):
        b.faces.new((pts[0][i], pts[0][i + 1], pts[1][i + 1], pts[1][i]))
    d.lamp(7, -2.5, 30, "d8ff90", 900, 0.8, 0)

    def dish():
        d.cube(st, Matrix(), 0, 0, 0, 0.6, 0.6, 1.4)
        d.turned(S("plates", "9aa090"), 0, 0.4, 1.8, [(0, 0), (1.4, 0.25), (2.4, 0.9), (2.5, 0.9), (1.4, 0.15), (0, -0.1)], 20, RX(-1.2))
        d.tube(st, [(0, 0.4, 1.8), (0, 2.4, 2.5)], 0.07, 5)
    d.moving(-3, -4, 23.2, 0.7, dish)
    # The yard: tanks in a row, trucks, crates, a helicopter on its circle
    for i, x in enumerate((-10.5, -5.2, 5.2, 10.5)):
        tank(d, x, 16.5, 0.08 * (i - 1.5))
    d.turned(S("asphalt", "8a8a8a"), 0, 14, 0.02, [(5.4, 0), (5.4, 0.12), (0, 0.12)], 30)
    d.turned(S("marble", "d8c860"), 0, 14, 0.15, [(4.7, 0), (4.4, 0)], 30)
    heli(d, 0, 14, 0.15, 0.5)
    if not LITE:
        for i in range(16):
            x, y = d.r.uniform(-13, 13), d.r.uniform(-20, -12)
            d.crate(x, y, 0, 1.4, d.r.random(), "8c9878")
        for x in (-9, -4.5, 4.5, 9):
            sp._barrier(d, x, 31.5, 0)
    d.blocks(d.spots(5, 36, 50, lambda x, y: y < -5), 12, 20, 0.0, ("slab", "brick"))
    d.fringe(16, 36, 0.35, ("9c9c88", "8c9480"), d.pine, lambda x, y: (x / 33) ** 2 + ((y - 1) / 31) ** 2 > 1.25)


def tank(d, x, y, turn):
    q = T(x, y, 0) @ RZ(turn)
    g, dk = S("plates", "6c7850"), S("plates", "2c2e2a")
    for a in (-1.35, 1.35):
        d.cube(dk, q, a, 0, 0.1, 0.75, 6.2, 1.1)
        d.cube(g, q, a, 0, 1.15, 0.95, 6.4, 0.12)
    d.cube(g, q, 0, 0, 0.6, 2.1, 5.8, 0.9)
    d.cube(g, q, 0, -0.3, 1.5, 2.6, 3.2, 0.95, 0.76)
    d.cube(g, q, 0.4, -0.7, 2.45, 0.8, 0.8, 0.25)
    d.tube(g, [q @ Vector((0, 1.0, 2.0)), q @ Vector((0, 5.6, 2.3))], [0.16, 0.12], 8)
    d.tube(dk, [q @ Vector((0, 5.3, 2.28)), q @ Vector((0, 5.9, 2.32))], 0.2, 8)


def heli(d, x, y, z, turn):
    q = T(x, y, z) @ RZ(turn)
    g, dk = S("plates", "5c6848"), S("plates", "2c2e2a")
    P = lambda *p: q @ Vector(p)                                       # noqa: E731
    d.tube(g, [P(0, 2.6, 1.3), P(0, 2.0, 1.5), P(0, 0.4, 1.8), P(0, -1.6, 1.8), P(0, -3.0, 2.0), P(0, -6.6, 2.5)], [0.3, 0.85, 1.15, 1.05, 0.45, 0.2], 10)
    d.cube(g, q, 0, -6.6, 2.4, 0.14, 0.9, 1.5)
    d.cube(dk, q, 0, -0.4, 2.9, 0.4, 0.4, 0.6)
    for a in (-0.95, 0.95):
        d.tube(dk, [P(a, 2.0, 0.1), P(a, -2.2, 0.1)], 0.08, 5)
        for b in (1.0, -1.2):
            d.tube(dk, [P(a, b, 0.1), P(a * 0.6, b, 0.9)], 0.06, 4)
    d.cube(Glow("ff2020", 3), q, 0, -6.9, 3.9, 0.2, 0.2, 0.2)

    def blades():
        for k in range(4):
            d.cube(dk, RZ(math.pi / 2 * k), 2.6, 0, 0, 5.0, 0.3, 0.05)
    p = P(0, -0.4, 3.5)
    d.moving(p.x, p.y, p.z, 0.6, blades)


def wildcard(d):
    d.land(S("asphalt", "9c9490"))
    # The hotels
    for x, y, w, h, kind in ((-15, -9, 12, 38, "glass"), (15.5, -10, 12, 44, "glass"), (0, -18, 13, 52, "deco"), (-28, 3, 10, 26, "slab"), (28, 2, 10, 30, "glass")):
        top = d.building(x, y, w, w * 0.88, h, 0, kind, d.r.choice(("ffb020", "ff2a8a", "ffb020")), sign=False)
        c = d.r.choice(d.neon_of)
        for a in (-1, 1):                                             # neon up the corners
            if kind != "deco":
                d.cube(Glow(c, 2.2), T(x, y, 0), a * (w / 2 + 0.2), w * 0.44 + 0.2, 5, 0.22, 0.22, h - 5)
        if kind == "glass":                                           # and their names over the door
            d.sign_(T(x, y + w * 0.44 + 0.3, h - 5.5), 8.5, 3.0, c, 2)
        del top
    # The casino
    gold, red = S("brass", "c8b890"), S("carpet", "8a2028")
    q = T(0, 9, 0)
    d.cube(S("marble", "b0a498"), q, 0, 0, 0, 32, 17, 0.9)
    d.shell(q, 28, 14, 0.9, 7.6, "b8a088", "shop", "marble")
    d.cube(gold, q, 0, 0, 8.5, 29.4, 15.4, 0.7)
    d.cube(S("marble", "a89c90"), q, 0, 0, 9.2, 27, 13, 1.6)
    d.cube(gold, q, 0, 0, 10.8, 27.8, 13.8, 0.35)
    for i in range(3 if LITE else 9):                                 # columns along the front
        if abs(-12.8 + 3.2 * i) > 3:
            d.column(S("marble", "c0b4a8"), -12.8 + 3.2 * i, 9 + 8.0, 0.5, 7.6, 0.9)
    d.turned(gold, 0, 9, 11.1, [(7.4, 0), (7.4, 1.2), (7.7, 1.4), (7.2, 1.7)], 24 if LITE else 44)
    d.turned(S("brass", "a89470"), 0, 9, 12.8, [(6.9, 0), (6.6, 2.0), (5.4, 4.2), (3.3, 5.8), (1.1, 6.5), (0.9, 7.4), (0.9, 8.4), (0.3, 9.4), (0.08, 11.4), (0, 11.4)], 24 if LITE else 44)
    for i in range(12):
        a = TAU * i / 12
        d.tube(Glow("ffb838", 2.2), [(6.98 * math.cos(a), 9 + 6.98 * math.sin(a), 12.8), (6.7 * math.cos(a), 9 + 6.7 * math.sin(a), 14.8), (5.5 * math.cos(a), 9 + 5.5 * math.sin(a), 17.0),
                                     (3.4 * math.cos(a), 9 + 3.4 * math.sin(a), 18.6), (1.2 * math.cos(a), 9 + 1.2 * math.sin(a), 19.3)], 0.09, 5)
    for i in range(34):                                               # bulbs along the eaves
        d.cube(Glow("ffd880", 3.2), T(-14 + 28 * i / 33, 16.8, 8.7), 0, 0, 0, 0.3, 0.3, 0.3)
    d.cube(red, T(0, 20.5, 0.02), 0, 0, 0, 4.4, 9, 0.08)
    d.sign_(T(0, 17.3, 9.6), 11, 3.4, "ff2a4a", 2)
    d.lamp(0, 21, 7, "ffb040", 5200, 2, 0)
    d.lamp(-11, 20, 5, "ffb040", 2400, 1.5, 0)
    d.lamp(11, 20, 5, "ff4a7a", 2400, 1.5, 0)

    def roulette():                                                   # the wheel over the door
        for r, t, c in ((5.0, 0.24, "ffb020"), (3.4, 0.14, "ff3050"), (1.2, 0.16, "ffb020")):
            d.ring(Glow(c, 2.4), 0, 0, 0.15, r, t, FLAT, 40)
        d.turned(gold, 0, 0, -0.3, [(0, 0), (4.9, 0), (4.9, 0.25), (0, 0.25)], 40)
        for k in range(20):
            a = TAU * k / 20
            d.cube(S("plates", "a02020" if k % 2 else "181818"), RZ(a), 4.2, 0, 0.0, 1.3, 1.15, 0.12)
            d.cube(Glow("fff0c0", 3), RZ(a + TAU / 40), 5.45, 0, 0.0, 0.3, 0.3, 0.3)
        for k in range(4):
            d.cube(gold, RZ(math.pi / 2 * k), 0.9, 0, 0.1, 1.8, 0.2, 0.2)
    d.moving(0, 16.9, 19.0, 0.5, roulette, RX(-math.pi / 2), "disc")
    d.cube(S("plates", "4a4038"), T(0, 16, 12), 0, 0, 0, 1.2, 0.8, 8)

    def ferris():                                                     # the big wheel by the water
        m = S("plates", "b0a8a0")
        for y in (-1.3, 1.3):
            d.ring(m, 0, 0, y, 12.5, 0.2, FLAT, 48)
            d.ring(Glow("ff2a8a", 2.2), 0, 0, y * 1.15, 12.5, 0.13, FLAT, 48)
            d.ring(Glow("30d0ff", 2.0), 0, 0, y * 1.15, 7.0, 0.1, FLAT, 36)
        for k in range(16):
            a = TAU * k / 16
            for y in (-1.3, 1.3):
                d.tube(m, [(0, 0, y), (12.5 * math.cos(a), 12.5 * math.sin(a), y)], 0.09, 4)
            d.tube(Glow("ffc040", 1.8), [(2 * math.cos(a), 2 * math.sin(a), 1.5), (12.3 * math.cos(a), 12.3 * math.sin(a), 1.5)], 0.06, 4)
        d.tube(m, [(0, 0, -2.4), (0, 0, 2.4)], 0.7, 12)

    def cabin():                                                      # (hanging: y is down. All alike, so the wheel's come round again after one)
        red, dark = S("plates", "c02c3c"), S("plates", "3a2c30")
        d.tube(dark, [(0, 0, -0.9), (0, 0, 0.9)], 0.14, 6)
        d.cube(dark, Matrix(), 0, 0.28, -0.08, 0.16, 0.5, 0.16)
        d.cube(red, Matrix(), 0, 0.62, -1.0, 2.1, 0.22, 2.0)
        d.cube(Glow("ffe0a0", 1.5), Matrix(), 0, 1.05, -0.82, 1.74, 0.66, 1.64)
        for x in (-0.87, 0.0, 0.87):
            d.cube(red, Matrix(), x, 1.05, -0.88, 0.12, 0.7, 1.76)
        d.cube(red, Matrix(), 0, 1.78, -0.92, 1.92, 0.82, 1.84)
        d.cube(S("brass", "d0a860"), Matrix(), 0, 1.46, -0.95, 1.98, 0.12, 1.9)
    d.moving(*WHEEL[0], 0.09, ferris, WHEEL[1], "wheel")
    for k in range(16):
        d.moving(*WHEEL[0], 0, cabin, cabin_at(k, 0.0), "cabin %d" % k)
    f = T(-27, 24, 0) @ RZ(0.35)
    for a in (-6.5, 6.5):
        for b in (-2.3, 2.3):
            d.tube(S("plates", "a8a098"), [f @ Vector((a, b, 0)), f @ Vector((0, b, 15.5))], 0.32, 8)
    d.lamp(-27, 28, 13, "ff4a9a", 3600, 3, 0)
    # A pair of dice as big as houses, palms, a fountain
    for x, y, t, s in ((21, 21, 0.5, 5.2), (27, 17.5, 0.15, 4.4)):
        d.box(S("marble", "c83038" if x < 25 else "d0ccc4"), x, y, 0.2, s, s, s, t, 0.45)
        f = T(x, y, 0.2 + s / 2) @ RZ(t)
        for face, pips in ((Matrix(), ((-1, -1), (1, 1), (0, 0), (-1, 1), (1, -1))), (RZ(math.pi / 2), ((-1, -1), (1, 1), (0, 0))), (RZ(math.pi), ((0, 0),)), (RZ(-math.pi / 2), ((-1, -1), (1, 1))), (RX(math.pi / 2) @ RX(math.pi), ((-1, -1), (1, 1), (-1, 1), (1, -1), (-1, 0), (1, 0)))):
            for a, b in pips:
                p = f @ face @ Vector((a * s * 0.27, -s / 2 - 0.02, b * s * 0.27))
                d.turned(Glow("ffe8b0", 1.8), p.x, p.y, p.z, [(s * 0.085, 0), (0, 0.06)], 12, (f @ face).to_3x3().to_4x4() @ RX(math.pi / 2))
    d.lamp(24, 26, 5, "ffb040", 1800, 1.5, 0)
    for i in range(6 if LITE else 14):
        x = -17 + 34 * i / 13
        if abs(x) > 3:
            palm(d, x, 24 + 1.5 * math.cos(i), 6.5 + (i % 3), i)
    d.blocks(d.spots(6, 33, 47, lambda x, y: y < -6), 14, 24, 0.7)
    d.cube(S("tiles", "a89c94"), T(0, 23, 0), 0, 0, 0, 50, 12, 0.05)  # the forecourt, a fountain lit from under
    for x in (-13, 13):
        d.turned(S("marble", "b0a498"), x, 25, 0, [(3.4, 0), (3.4, 0.8), (3.0, 0.8), (3.0, 0.4), (0.5, 0.4), (0.4, 1.9), (1.3, 2.2), (1.2, 2.3), (0, 2.2)], 24)
        d.turned(Glow("60d8ff", 0.9), x, 25, 0.62, [(3.0, 0), (0.5, 0.0)], 24)
        d.turned(Glow("c0f0ff", 0.8), x, 25, 2.2, [(0.25, 0), (0.12, 2.0), (0.5, 2.6), (1.0, 1.9), (1.25, 0)], 14)
        d.lamp(x, 25, 3, "60d0ff", 900, 1.0, 0)
    d.fringe(12, 34, 0.3, tree=lambda x, y, h, z: palm(d, x, y, h, int(x * 7)), keep=lambda x, y: not (abs(x) < 34 and y > -20))


WHEEL = ((-27, 24, 15.5), RZ(0.35) @ RX(-math.pi / 2))


def cabin_at(k, turned):
    """Where the big wheel's cabins are once it has turned this far: they hang level all the way round."""
    a = TAU * k / 16 + turned
    return WHEEL[1] @ T(12.5 * math.cos(a), 12.5 * math.sin(a), 0)


@sways.goes("plant", 0.5)
def palm(d, x, y, h, seed):
    r = random.Random(seed)
    lean = r.uniform(-0.8, 0.8)
    top = Vector((x + lean, y + r.uniform(-0.5, 0.5), h))
    d.tube(S("planks", "7a6a58"), [(x, y, 0), (x + lean * 0.3, y, h * 0.5), top], [0.24, 0.17, 0.14], 6)
    m = d.mesh(S("carpet", "4c7038"))
    for k in range(9):
        a = TAU * k / 9 + r.random()
        o = Vector((math.cos(a), math.sin(a), 0))
        s = Vector((-o.y, o.x, 0)) * 0.42
        pts = [top, top + o * 1.2 + Vector((0, 0, 0.55)), top + o * 2.4 + Vector((0, 0, 0.1)), top + o * 3.2 + Vector((0, 0, -1.2))]
        for i, (p, q) in enumerate(zip(pts, pts[1:])):
            w0, w1 = (0.3, 1.0, 0.8, 0.05)[i], (0.3, 1.0, 0.8, 0.05)[i + 1]
            m.faces.new([m.verts.new(c) for c in (p - s * w0, p + s * w0, q + s * w1, q - s * w1)])
    d.cube(Glow("ffc060", 2.6), T(x, y - 0.6, 0.1), 0, 0, 0, 0.3, 0.3, 0.2)
    if seed % 2 == 0:
        d.lamp(x, y - 1.4, 1.6, "ffb860", 260, 0.3, 0)


def pirates(d):
    d.land(S("cobble", "94908c"), edge=MIDDLE + 2.0)
    for s in (-1, 1):
        d.cube(S("blocks", "8c8c94"), T(0, -MIDDLE, 0) @ RZ(math.pi / 2 + s * math.radians(30)), 122, 0, -7, 34, 1.4, 7.1)
    wood, post, dark = S("planks", "94806c"), S("planks", "6a5a4c"), S("planks", "4a3c34")
    for x in (-20, 0, 20):                                            # the piers
        d.cube(wood, T(x, 19, 0), 0, 0, -0.1, 5.0, 36, 0.35)
        for i in range(3 if LITE else 8):
            for a in (-2.4, 2.4):
                d.turned(post, x + a, 4 + i * 4.6, -4.5, [(0.24, 0), (0.24, 5.6), (0.16, 5.8), (0, 5.8)], 8)
        for i in range(4):
            yy = 6 + i * 9.0
            d.streetlamp(x + 2.2, yy, -math.pi / 2, 4.4, "ffb050", 560)
        if not LITE:
            for i in range(9):
                yy = d.r.uniform(3, 34)
                a = d.r.choice((-1.5, 1.5))
                if i % 3:
                    d.crate(x + a, yy, 0.25, d.r.uniform(0.8, 1.2), d.r.random())
                else:
                    d.turned(S("planks", "8a6a4c"), x + a, yy, 0.25, [(0, 0), (0.4, 0), (0.5, 0.55), (0.4, 1.1), (0, 1.1)], 12)
    for x, y, k, t in ((-10, 15, 1.05, math.pi / 2 + 0.05), (10.5, 19, 1.3, math.pi / 2 - 0.06), (32, 13, 0.85, math.pi / 2 + 0.15)):
        sp.ship(d, x, y, -1.6, t, k, not LITE)
        d.lamp(x, y - 2, 6, "40e8c8", 1500, 1.5, 0)
        d.lamp(x, y - 10 * k, 5, "ffb050", 900, 0.8, 0)
    if not LITE:
        for x, y, t in ((-3.4, 30, 0.3), (24, 33, 1.2), (-15.5, 33, 1.9), (-31, 24, 0.7)):       # rowing boats
            q = T(x, y, -1.3) @ RZ(t)
            b = d.mesh(wood)
            ring = [[b.verts.new(q @ Vector((1.9 * c * k, 0.75 * math.copysign(abs(s) ** 0.8, s) * k, z))) for c, s in [(math.cos(TAU * i / 12), math.sin(TAU * i / 12)) for i in range(12)]] for k, z in ((0.6, -0.2), (1.0, 0.45), (0.9, 0.45), (0.55, 0.0))]
            for p, r in zip(ring, ring[1:]):
                for i in range(12):
                    b.faces.new((p[i], p[(i + 1) % 12], r[(i + 1) % 12], r[i]))
            d.cube(dark, q, 0, 0, 0.25, 0.35, 1.35, 0.06)
    # The lighthouse on its rock
    lx, ly = -36.0, 16.0
    for i in range(3 if LITE else 9):
        a = TAU * i / 9
        d.rock(S("rock", "64646c"), lx + 4.0 * math.cos(a), ly + 4.0 * math.sin(a), -3.6, 6, 5, 6.2, i, 0.4, 2 if LITE else 3, a)
    white, redp = S("concrete", "d0ccc4"), S("concrete", "a03830")
    prof = lambda z: 2.7 - 1.0 * z / 20                                # noqa: E731
    for i in range(5):
        z = 1.5 + 4 * i
        d.turned(redp if i % 2 else white, lx, ly, z, [(prof(z - 1.5), 0), (prof(z + 2.5), 4)], 14 if LITE else 26)
    d.turned(S("plates", "3c3c40"), lx, ly, 21.5, [(1.7, 0), (2.7, 0.4), (2.7, 0.65), (1.4, 0.65)], 26)
    d.turned(Glow("ffe8b0", 2.6), lx, ly, 22.15, [(1.15, 0), (1.15, 2.4)], 16)
    d.turned(S("corrugated", "8a3028"), lx, ly, 24.5, [(1.7, 0), (1.6, 0.2), (0.3, 1.8), (0, 2.6)], 20)
    d.rail(S("plates", "3c3c40"), [(lx + 2.6 * math.cos(TAU * i / 10), ly + 2.6 * math.sin(TAU * i / 10), 22.1) for i in range(11)], 1.0, 9, 0.04, 2, 0.04) if not LITE else None
    d.lamp(lx, ly, 25.5, "ffe8b0", 6000, 1, 0)
    d.beam(lx, ly, 23.4, 1.57, 210, 15.0, "fff0c0", 0.45, 2)
    # Warehouses, containers, cranes over the quay
    for x, y, w, dd, h, t in ((-22, -13, 17, 12, 7.5, "8a5a4a"), (-1, -15, 18, 12, 8.5, "4c6a70"), (20, -13, 16, 12, 7, "7a7050")):
        d.cube(S("corrugated", t), T(x, y, 0), 0, 0, 0, w, dd, h)
        b = bmesh.new()
        v = [b.verts.new((x + a * (w / 2 + 0.5), y + c * (dd / 2 + 0.6) * (z == 0), h - 0.1 + z)) for a in (-1, 1) for c, z in ((-1, 0), (0, 3.0), (1, 0))]
        for f in ((0, 1, 4, 3), (1, 2, 5, 4), (0, 3, 5, 2), (0, 2, 1), (3, 4, 5)):
            b.faces.new([v[i] for i in f])
        d.pour(b, S("corrugated", "6c6c74"))
        for i in range(3):
            xx = x + (i - 1) * w * 0.31
            d.cube(Glow("ffb050", 0.9) if i % 2 else S("corrugated", "5c5c60"), T(xx, y + dd / 2 + 0.05, 0), 0, 0, 0, w * 0.22, 0.12, h * 0.55)
            d.cube(Glow("ffd090", 3), T(xx, y + dd / 2 + 0.4, h * 0.68), 0, 0, 0, 0.7, 0.4, 0.15)
        d.lamp(x, y + dd / 2 + 3, 4.6, "ffb464", 1500, 1, 0)
    if not LITE:
        for i in range(17):
            x, y = -30 + (i % 9) * 7.2, -3.6 + (i // 9) * 3.2
            for k in range(d.r.randint(1, 3)):
                d.cube(S("corrugated", d.r.choice(("8a3a2c", "2c5a6a", "7a6a30", "3a6a4a", "6a6a70"))), T(x, y, 2.6 * k) @ RZ(d.r.uniform(-0.05, 0.05)), 0, 0, 0, 6.1, 2.45, 2.55)
    for x in (-9, 28):
        crane(d, x, 0.6)
    d.blocks(d.spots(4, 24, 46, lambda x, y: y < -24), 11, 17, 0.1, ("brick", "brick", "slab"))
    d.fringe(12, 24, 0.85, ("9c8c80", "8c94a0", "a89484"), d.leafy, lambda x, y: y < -7 and (abs(x) > 34 or y < -23))


def crane(d, x, y):
    m = S("plates", "c08a30")
    for a in (-2.6, 2.6):
        for b in (-2.4, 2.4):
            d.cube(m, T(x + a, y + b, 0), 0, 0, 0, 0.5, 0.5, 13)
        d.cube(m, T(x + a, y, 6), 0, 0, 0, 0.4, 4.8, 0.4)
    for b in (-2.4, 2.4):
        d.cube(m, T(x, y + b, 12.6), 0, 0, 0, 5.8, 0.5, 0.7)
    for a in (-0.9, 0.9):
        d.cube(m, T(x + a, y + 5, 13.3), 0, 0, 0, 0.3, 28, 0.35)
        d.cube(m, T(x + a, y + 5, 15.1), 0, 0, 0, 0.2, 28, 0.2)
        if not LITE:
            for i in range(14):
                d.cube(m, T(x + a, y - 8 + 2 * i, 13.5) @ RX(0.83 if i % 2 else -0.83), 0, 0, 0, 0.12, 0.12, 2.5)
    d.cube(S("plates", "8c8c90"), T(x, y - 7, 13.6), 0, 0, 0, 2.6, 3, 2.4)
    d.cube(Glow("ffe0a0", 1.6), T(x, y + 4, 11.9), 0, 0, 0, 1.5, 1.6, 1.2)
    for a in (-0.6, 0.6):
        d.cube(S("plates", "303034"), T(x + a, y + 13, 5.4), 0, 0, 0, 0.08, 0.08, 8.2)
    d.cube(S("corrugated", "2c5a6a"), T(x, y + 13, 2.9), 0, 0, 0, 2.45, 6.1, 2.5)
    for b in (-9, 19):
        d.cube(Glow("ff3020", 3), T(x, y + b, 15.4), 0, 0, 0, 0.4, 0.4, 0.4)


def underworld(d):
    def up(x, y):
        r = math.hypot(x, (y - 1) * 1.05)
        return 9.0 * max(0.0, 1 - (r / 36) ** 2) ** 1.15 + 0.5 * bumps(x, y, 0.12, 5) * min(1, r / 14) if r < 36 else 0.0
    d.land(S("soil", "7c8478"), up)
    st, dk, roof, iron = S("blocks", "a49eb0"), S("blocks", "7c768a"), S("corrugated", "4c4858"), S("plates", "3a363e")
    z0 = 8.2
    d.cube(dk, T(0, 0, z0 - 1.6), 0, 0, 0, 25, 29, 1.8)               # the terrace
    for i in range(6):
        d.cube(dk, T(0, 14.8 + i * 0.7, z0 + 0.0 - 0.32 * (i + 1) - 1.2), 0, 0, 0, 9 + i * 0.5, 0.8, 1.4)
    z0 += 0.2
    # The cathedral: nave, aisles, buttresses, two towers, a spire over the crossing
    d.shell(T(0, -2.5, 0), 9, 21, z0, 13, "a49cb0", "gothic", "blocks")
    d.shell(T(0, -2.5, 0), 16, 19, z0, 6.4, "a098ac", "gothic", "blocks")

    def gable(x, y, w, l, z, h, m=roof):
        b = bmesh.new()
        v = [b.verts.new((x + a * w / 2, y + e * l / 2, z)) for e in (-1, 1) for a in (-1, 1)] + [b.verts.new((x, y + e * l / 2, z + h)) for e in (-1, 1)]
        for f in ((0, 2, 5, 4), (1, 3, 5, 4), (0, 1, 4), (2, 3, 5), (0, 1, 3, 2)):
            b.faces.new([v[i] for i in f])
        d.pour(b, m)
    gable(0, -2.5, 10, 21.6, z0 + 13, 6.4)
    for s in (-1, 1):                                                 # the aisles' lean-to roofs, the flying buttresses
        d.cube(roof, T(s * 6.3, -2.5, z0 + 6.9) @ RY(s * 0.42), 0, 0, 0, 4.6, 19.4, 0.25)
        for i in range(3 if LITE else 6):
            y = -10.5 + i * 3.3
            d.cube(dk, T(s * 8.8, y, z0), 0, 0, 0, 1.3, 0.9, 8.6)
            d.cube(dk, T(s * 8.8, y, z0 + 8.6), 0, 0, 0, 1.1, 0.8, 2.6, 0.05)
            d.cube(dk, T(s * 6.6, y, z0 + 8.8) @ RY(s * 0.62), 0, 0, 0, 5.4, 0.5, 0.6)
    gable(0, -3.5, 7, 17, z0 + 12.2, 5.6)
    b = d.mesh(st)
    for s in (-1, 1):                                                 # the west towers, a rose window between
        q = T(s * 6.4, 9.6, 0)
        d.shell(q, 5.6, 5.6, z0, 21, "a49cb0", "gothic", "blocks")
        for a in (-1, 1):
            for c in (-1, 1):
                d.cube(dk, q, a * 2.8, c * 2.8, z0, 1.2, 1.2, 21.5)
                d.cube(dk, q, a * 2.8, c * 2.8, z0 + 21.5, 1.1, 1.1, 4.6, 0.02)
        for z in (7, 14, 20.6):
            d.cube(dk, q, 0, 0, z0 + z, 6.5, 6.5, 0.5)
        d.cube(roof, q, 0, 0, z0 + 21.1, 5.4, 5.4, 13, 0.01)
        d.cube(iron, q, 0, 0, z0 + 33.6, 0.14, 0.14, 2.6)
        d.cube(iron, q, 0, 0, z0 + 35.1, 1.1, 0.14, 0.14)
        d.lamp(s * 6.4, 14.5, z0 + 12, "9a50ff", 1300, 1, 0)
    d.cube(st, T(0, 10, z0), 0, 0, 0, 7.6, 3.4, 15.5)
    gable(0, 10, 8.2, 3.8, z0 + 15.5, 4.6, st)
    d.turned(Glow("b050ff", 1.5, "mirror"), 0, 11.76, z0 + 11.2, [(2.5, 0), (0, 0.02)], 32, RX(-math.pi / 2))
    for r in (2.6, 1.6, 0.6):
        d.ring(dk, 0, 11.86, z0 + 11.2, r, 0.16, RX(0), 32)
    for k in range(12):
        a = TAU * k / 12
        d.tube(dk, [(0.6 * math.cos(a), 11.86, z0 + 11.2 + 0.6 * math.sin(a)), (2.6 * math.cos(a), 11.86, z0 + 11.2 + 2.6 * math.sin(a))], 0.08, 4)
    for k in range(3):
        d.arch(dk, 0, 11.7 + 0.28 * k, 2.6 + 0.8 * k, 5.2 + 0.7 * k, 0.4, 0.5, z=z0)
    d.cube(Glow("ff9a40", 1.5), T(0, 11.74, z0), 0, 0, 0, 2.4, 0.08, 4.0)
    d.lamp(0, 16, z0 + 3.4, "ffa050", 1300, 0.8, 0)
    d.lamp(0, 21, z0 + 9, "a868ff", 9000, 1.5, 0)
    d.lamp(-12, 19, z0 + 2, "ff8a50", 2600, 1.0, 0)
    d.lamp(12, 19, z0 + 2, "ff8a50", 2600, 1.0, 0)
    for s in (-1, 1):
        d.lamp(s * 16, -3, z0 + 3, "9a50ff", 4200, 1.2, 0)
    d.cube(st, T(0, -4, z0 + 15), 0, 0, 0, 4.4, 4.4, 6.5)             # the spire
    for a in (-1, 1):
        for c in (-1, 1):
            d.cube(dk, T(a * 2.1, -4 + c * 2.1, z0 + 15), 0, 0, 0, 0.9, 0.9, 10, 0.05)
    d.cube(roof, T(0, -4, z0 + 21.5), 0, 0, 0, 4.2, 4.2, 17, 0.01)
    d.cube(Glow("c080ff", 3), T(0, -4, z0 + 38.2), 0, 0, 0, 0.5, 0.5, 0.7)
    # The graves, candles on them; crypts, dead trees, railings
    clear = lambda x, y: abs(x) < 14 and -18 < y < 19.5 or abs(x) < 3 and y > 0   # noqa: E731
    for i in range(70 if LITE else 230):
        a, r = d.r.uniform(0, TAU), d.r.uniform(13, 35)
        x, y = r * math.cos(a), 1 + r * math.sin(a)
        if clear(x, y) or math.hypot(x, y + MIDDLE) > RIM - 4:
            continue
        z, k = up(x, y) - 0.15, d.r.uniform(0.9, 1.5)
        q = T(x, y, z) @ RZ(d.r.uniform(-0.25, 0.25)) @ RX(d.r.uniform(-0.12, 0.12)) @ RY(d.r.uniform(-0.1, 0.1))
        if i % 9 == 0:
            d.cube(st, q, 0, 0, 0, 0.9, 0.9, 0.5)
            d.cube(st, q, 0, 0, 0.5, 0.28, 0.28, 2.0)
            d.cube(st, q, 0, 0, 1.6, 1.2, 0.26, 0.28)
        else:
            d.cube(st, q, 0, 0, 0, 0.95 * k, 0.24, 1.05 * k)
            d.cube(st, q, 0, 0, 1.05 * k, 0.95 * k, 0.24, 0.3 * k, 0.55)
        if i % 3 == 0:
            d.cube(Glow("ffa040", 3), q, 0.2, 0.5, 0.1, 0.16, 0.16, 0.3)
            if i % 9 == 3:
                d.lamp(x, y + 1.0, z + 1.0, "ffa050", 110, 0.2, 0)
    for x, y in ((-22, 11), (22, 12), (-25, -9), (24, -10), (-13, 25), (14, 25)):
        z = up(x, y) - 0.4
        q = T(x, y, z)
        d.cube(st, q, 0, 0, 0, 5.4, 5.4, 0.8)
        d.cube(st, q, 0, 0, 0.8, 4.4, 4.4, 3.4)
        gable(x, y, 5.2, 5.2, z + 4.2, 1.9, dk)
        for a in (-1.7, 1.7):
            d.cube(st, q, a, 2.5, 0.8, 0.45, 0.45, 3.4)
        d.cube(Glow("9a40ff", 1.6), q, 0, 2.24, 0.8, 1.2, 0.06, 2.3)
        d.lamp(x, y + 4.2, z + 2.2, "9a50ff", 700, 0.6, 0)
    for i, (x, y, h) in enumerate(((-17, 18, 7), (18, 19, 8), (-30, 2, 7), (29.5, 3, 8), (-19, -15, 9), (18, -17, 8), (-28, 15, 6))):
        if not LITE:
            d.tree(S("planks", "5a5058"), x, y, h, i + 40)
        else:
            d.cube(S("planks", "5a5058"), T(x, y, up(x, y)), 0, 0, 0, 0.5, 0.5, h, 0.2)
    if not LITE:
        for i in range(60):
            a = math.pi * (-0.12 + 1.24 * i / 59)
            x, y = 34.5 * math.cos(a), 1 + 33 * math.sin(a)
            if abs(x) > 4:
                q = T(x, y, 0) @ RZ(a + math.pi / 2)
                for k in range(5):
                    d.cube(iron, q, -0.75 + 0.38 * k, 0, 0, 0.08, 0.08, 2.2)
                d.cube(iron, q, 0, 0, 1.8, 1.95, 0.08, 0.08)
                if i % 6 == 0:
                    d.cube(st, q, 0, 0, 0, 0.8, 0.8, 2.6)
    d.blocks(d.spots(5, 37, 48, lambda x, y: y < -10), 12, 22, 0.0, ("deco", "brick"))
    n = [0]

    def dead(x, y, h, z):
        n[0] += 1
        if LITE or n[0] % 2:
            d.pine(x, y, h * 1.3, "2c3c38", z)
        else:
            d.tree(S("planks", "5a5058"), x, y, h, n[0] + 80)
    d.fringe(14, 37, 0.4, ("8c8490", "7c7884"), dead)


def nebula(d):
    def up(x, y):
        r = math.hypot(x, y - 3)
        return 10.0 * min(1.0, max(0.0, 1 - (r - 13) / 17)) ** 1.4 + 0.4 * bumps(x, y, 0.1, 2) * min(1, max(0, r - 14) / 6) if r < 30 else 0.0
    d.land(S("rock", "50526a"), up)
    st, pl, br, dk = S("marble", "9c98b4"), S("plates", "7c80a0"), S("brass", "b0a090"), S("plates", "4c4e64")
    cy, z0 = 3.0, 9.6
    n = 26 if LITE else 56
    d.turned(st, 0, cy, z0, [(15.0, -1.4), (15.0, 0.4), (14.2, 0.4), (14.2, 0.9), (13.0, 0.9), (0, 0.9)], n)
    d.turned(st, 0, cy, z0 + 0.9, [(11.4, 0), (11.4, 0.8), (10.9, 1.0), (10.9, 6.2), (11.5, 6.4), (11.9, 6.8), (11.9, 7.5), (11.2, 7.7)], n)
    d.turned(Glow("6a5aff", 2.2), 0, cy, z0 + 7.75, [(11.95, 0), (11.95, 0.3)], n)
    for k in range(18):
        a = TAU * (k + 0.5) / 18
        x, y = math.cos(a), math.sin(a)
        d.column(st, 12.0 * x, cy + 12.0 * y, 0.42, 5.6, z0 + 0.9) if not LITE else None
        a = TAU * k / 18
        q = T(10.95 * math.cos(a), cy + 10.95 * math.sin(a), z0 + 2.4) @ RZ(a - math.pi / 2)
        d.cube(Glow("a8b4ff", 1.7), q, 0, 0, 0, 1.3, 0.12, 3.4)
        d.cube(br, q, 0, 0.05, -0.1, 1.6, 0.1, 0.12)
    # The dome: ribbed, a slit standing open and the telescope looking out of it
    b = bmesh.new()
    na, ne = (24, 6) if LITE else (72, 14)
    R = 10.6
    slit = 0.17
    rows = []
    for i in range(na + 1):
        a = math.pi / 2 + slit + (TAU - 2 * slit) * i / na
        rows.append([b.verts.new((R * math.cos(a) * math.cos(e), cy + R * math.sin(a) * math.cos(e), z0 + 8.6 + R * 0.92 * math.sin(e))) for e in [1.5 * j / ne for j in range(ne + 1)]])
    for p, r in zip(rows, rows[1:]):
        for j in range(ne):
            b.faces.new((p[j], r[j], r[j + 1], p[j + 1]))
    d.pour(b, S("plates", "8c88ac"), smooth=True)
    for i in range(0, na + 1, 6 if not LITE else 4):
        a = math.pi / 2 + slit + (TAU - 2 * slit) * i / na
        d.tube(br, [(1.008 * R * math.cos(a) * math.cos(e), cy + 1.008 * R * math.sin(a) * math.cos(e), z0 + 8.6 + R * 0.928 * math.sin(e)) for e in [1.5 * j / 10 for j in range(11)]], 0.13, 5)
    for e in (0.0, 0.5, 1.0, 1.42):
        c = [math.pi / 2 + slit + (TAU - 2 * slit) * i / 40 for i in range(41)]
        d.tube(br, [(1.01 * R * math.cos(a) * math.cos(e), cy + 1.01 * R * math.sin(a) * math.cos(e), z0 + 8.6 + R * 0.93 * math.sin(e)) for a in c], 0.11, 5)
    d.turned(Glow("8a78ff", 1.3, "mirror"), 0, cy, z0 + 8.5, [(9.6, 0), (0, 0.5)], 30)
    d.lamp(0, cy + 6, z0 + 13, "8a78ff", 2600, 1.5, 0)
    q = T(0, cy + 2.0, z0 + 12.0) @ RX(-0.72)
    for m, prof in ((pl, [(0, -4), (1.0, -4), (1.2, -1), (1.3, 3), (1.3, 3.4)]), (br, [(1.45, 3.2), (1.5, 3.6), (1.45, 4.0)]), (pl, [(1.45, 4), (1.6, 11), (1.85, 11.1), (1.85, 11.9), (1.5, 11.9), (1.45, 10.5)])):
        d.turned(m, 0, 0, 0, prof, 24, q)
    d.turned(Glow("90b0ff", 1.6), 0, 0, 0, [(1.45, 11.2), (0, 11.3)], 20, q)

    def rings():                                                      # rings hanging over it, turning
        for r, t in ((20.0, RX(0.95)), (23.5, RX(-0.75) @ RY(0.45))):
            d.ring(br, 0, 0, 0, r, 0.26, t @ FLAT, 64 if LITE else 110)
            d.ring(Glow("8a70ff", 2.2), 0, 0, 0, r - 0.34, 0.12, t @ FLAT, 64 if LITE else 110)
            for k in range(12):
                p = t @ Vector((r * math.cos(TAU * k / 12), r * math.sin(TAU * k / 12), 0))
                d.cube(br, T(*p) @ t @ RZ(TAU * k / 12), 0, 0, -0.45, 1.0, 0.7, 0.9)
        for r, a, k, c in ((20.0, 0.6, 1.3, "ffb060"), (23.5, 2.4, 1.7, "60c8ff"), (23.5, 4.6, 1.0, "ff60b0")):
            p = (RX(0.95) if r < 21 else RX(-0.75) @ RY(0.45)) @ Vector((r * math.cos(a), r * math.sin(a), 0))
            d.turned(Glow(c, 1.4, "mirror"), p.x, p.y, p.z, [(k * math.sin(math.pi * j / 10), -k * math.cos(math.pi * j / 10)) for j in range(11)], 18)
    d.moving(0, cy, z0 + 15, 0.12, rings)
    for r, t, tint in ((19.66, RX(0.95), "b0a0ff"), (23.16, RX(-0.75) @ RY(0.45), "80c8ff")):     # (lights run round them: the game's)
        d.rings.append({"at": T(0, cy, z0 + 15) @ t, "r": r, "tint": tint})
    for i in range(5):
        d.cube(st, T(0, cy + 15 + i * 0.8, z0 - 0.4 - 0.45 * i - 1.5), 0, 0, 0, 8, 0.9, 1.9)
    # Dishes listening, glass laboratories, crystals coming up through the rock
    for i, (x, y, k) in enumerate(((-28, -6, 1.0), (28, -5, 1.1), (-24, 22, 1.25), (25, 21, 1.15), (0, 29, 0.9))):
        z = up(x, y)
        d.cube(st, T(x, y, z - 0.5), 0, 0, 0, 5, 5, 1.2)
        d.cube(dk, T(x, y, z + 0.7), 0, 0, 0, 1.8 * k, 1.8 * k, 5.0 * k, 0.6)

        def dish(k=k):
            t = RX(0.75)
            d.turned(S("plates", "b0b0c4"), 0, 0, 1.4 * k, [(k * r, k * (0.115 * r * r)) for r in (0, 1, 2, 3, 4, 4.6)] + [(k * 4.6, k * 2.3), (k * 3, k * 0.9), (k * 1, k * -0.05), (0, k * -0.15)], 18 if LITE else 34, t)
            for a in range(3):
                p = t @ Vector((k * 4.2 * math.cos(TAU * a / 3), k * 4.2 * math.sin(TAU * a / 3), k * 2.0))
                q = t @ Vector((0, 0, k * 4.4))
                d.tube(dk, [p + Vector((0, 0, 1.4 * k)), q + Vector((0, 0, 1.4 * k))], 0.08, 4)
            q = t @ Vector((0, 0, k * 4.4))
            d.cube(Glow("60d0ff", 3), T(q.x, q.y, q.z + 1.4 * k), 0, 0, -0.3, 0.6, 0.6, 0.6)
        d.moving(x, y, z + 0.7 + 5.0 * k, 0.05 * (1 if i % 2 else -1), dish)
        d.lamp(x, y + 4, z + 3, "6a80ff", 900, 1, 0)
    for i in range(10 if LITE else 34):
        a = d.r.uniform(0, TAU)
        r = d.r.uniform(17, 31)
        x, y = r * math.cos(a), cy + r * math.sin(a)
        if abs(x) < 6 and y > 0 or math.hypot(x, y + MIDDLE) > RIM - 4:
            continue
        for k in range(3):
            h = d.r.uniform(1.0, 3.6) * (1 - 0.2 * k)
            q = T(x + k * 0.5, y + 0.4 * (k % 2), up(x, y) - 0.4) @ RZ(a + k) @ RX(d.r.uniform(-0.45, 0.45))
            d.cube(Glow(d.r.choice(("7a50ff", "40a0ff", "b060ff")), 1.1, "mirror"), q, 0, 0, 0, 0.42, 0.42, h, 0.75)
            d.cube(Glow("a090ff", 1.6), q, 0, 0, h, 0.31, 0.31, 0.5, 0.05)
        if i % 4 == 0:
            d.lamp(x, y + 1, up(x, y) + 2, "8a60ff", 420, 0.5, 0)
    d.blocks(d.spots(6, 33, 48, lambda x, y: y < -12), 18, 34, 0.6, ("glass", "glass", "deco"))

    def panels(x, y, h, z):                                           # the rest of it catches the sun
        q = T(round(x / 3.2) * 3.2, round(y / 2.8) * 2.8, z)
        d.cube(dk, q, 0, 0, 0, 0.2, 0.2, 1.3)
        d.cube(paint("Glass|1c2c5a"), q @ T(0, 0, 1.3) @ RX(0.5), 0, 0, 0, 2.9, 1.9, 0.1)
        d.cube(pl, q @ T(0, 0, 1.24) @ RX(0.5), 0, 0, 0, 3.05, 2.05, 0.08)
    d.fringe(18, 33, 0.25, ("8c8ca4", "7c84a0"), panels)


DOWN = ("BAR", "HOTEL", "ROOMS", "CARDS", "LOANS", "PAWN", "DINER", "CLUB", "GYM", "BETS", "PIZZA", "TATTOO", "KARAOKE", "NOODLES")     # (signs: down a corner, and across a roof with a line under it)
ACROSS = (("CASINO", "OPEN ALL NIGHT"), ("JACKPOT", "TABLES AND SLOTS"), ("LUCKY 7", "NOBODY LEAVES"), ("GRAND HOTEL", "ROOMS BY THE HOUR"), ("ALL IN", "CARDS TILL DAWN"), ("HIGH ROLLER", "TOP FLOOR"))


def sign_(self, q, w, h, colour, lines=2):
    """A sign on a frame, facing +y of q, writing on it."""
    f = q @ RZ(math.pi)
    self.cube(S("plates", "2c2830"), f, 0, 0, -0.2, w + 0.5, 0.35, h + 0.4)
    for a, b, ww, hh in ((0, 0, w + 0.3, 0.14), (0, h - 0.1, w + 0.3, 0.14), (-w / 2 - 0.1, 0, 0.14, h), (w / 2 + 0.1, 0, 0.14, h)):
        self.cube(Glow(colour, 2.6), f, a, -0.22, b, ww, 0.1, hh)
    big, small = self.r.choice(ACROSS)
    set_dress.text(self, Glow("fff0d0", 2.6), big, f @ T(0, -0.24, h * (0.62 if lines > 1 else 0.5)), h * (0.56 if lines > 1 else 0.8), 0.1, w - 0.8)
    if lines > 1:
        set_dress.text(self, Glow(colour, 2.6), small, f @ T(0, -0.24, h * 0.21), h * 0.24, 0.1, w - 1.0)
    p = f @ Vector((0, -4, h / 2))
    self.lamp(p.x, p.y, p.z, colour, 1500, 1.5, 0)


District.sign_ = sign_


def town(d):
    n = 48 if LITE else 96                                            # the paving, and the ring road round it
    for m, r0, r1, z, steps in ((S("asphalt", "9c9ca4"), 0, ROAD[0] - 1.8, 0.0, 12), (S("concrete", "9a9a9c"), ROAD[0] - 1.8, ROAD[0], 0.2, 1),
                                (S("asphalt", "a4a4ac"), ROAD[0], ROAD[1] - 1.8, 0.0, 3), (S("concrete", "9a9a9c"), ROAD[1] - 1.8, ROAD[1] + 0.1, 0.2, 1)):
        d.turned(m, 0, 0, z, [(r1 - (r1 - r0) * i / steps, 0) for i in range(steps + 1)], n, smooth=False)
        bm = d.mesh(m)
        bm.normal_update()
        for f in bm.faces:
            if f.normal.z < 0:
                f.normal_flip()
    mid = (ROAD[0] + ROAD[1] - 1.8) / 2
    for i in range(84):
        a = TAU * i / 84
        for r in (mid - 2.1, mid + 2.1):
            d.cube(S("marble", "c8c0a0"), RZ(a), r, 0, 0.03, 0.16, 2.0, 0.02)
    for i in range(24):
        a = TAU * (i + 0.25) / 24
        d.streetlamp((ROAD[0] - 0.9) * math.cos(a), (ROAD[0] - 0.9) * math.sin(a), a + math.pi / 2, 7.0)
    # The railway over it, the trains going round
    iron = S("plates", "5a5458")
    n = 36 if LITE else 72
    for i in range(n):
        q = RZ(TAU * i / n)
        l = TAU * mid / n
        for r in (mid - 1.6, mid + 1.6):
            d.cube(iron, q, r, 0, 8.4, 0.35, l * 1.03, 1.0)
        for r in (mid - 0.8, mid + 0.8):
            d.cube(S("plates", "a09890"), q, r, 0, 9.55, 0.12, l * 1.03, 0.16)
        if not LITE:
            for k in range(5):
                d.cube(S("planks", "5a4a40"), q @ T(0, (k - 2) * l / 5, 0), mid, 0, 9.4, 3.6, 0.32, 0.16)
        if i % 2 == 0:
            for r in (mid - 1.6, mid + 1.6):
                d.cube(iron, q, r, 0, 0, 0.45, 0.45, 8.4)
            d.cube(iron, q, mid, 0, 7.7, 3.4, 0.4, 0.7)
            if i % 6 == 0:
                p = q @ Vector((mid, 0, 6.8))
                d.cube(Glow("ffb46a", 3.2), q, mid, 0, 7.5, 0.7, 0.7, 0.16)
                d.lamp(p.x, p.y, p.z, "ffb46a", 900, 0.4, 0)

    for _ in range(26):                                               # (there was traffic standing here: the buildings after it stay as they were)
        d.r.random(), d.r.choice("abcdef")
    for i in range(6):                                                # the streets out between the districts
        a = TAU * i / 6
        d.road((ROAD[1] * math.cos(a), ROAD[1] * math.sin(a)), ((RIM - 2) * math.cos(a), (RIM - 2) * math.sin(a)), 7.6)
    # The old town: blocks on a grid, tallest in the middle
    g = 14.6
    for i in range(-3, 4):
        for j in range(-3, 4):
            x, y = i * g, j * g
            r = math.hypot(x, y)
            if r < 14 or r > ROAD[0] - 8:
                continue
            h = 40 - r * 0.5 + d.r.uniform(-7, 9)
            d.building(x + d.r.uniform(-0.4, 0.4), y + d.r.uniform(-0.4, 0.4), d.r.uniform(9.2, 10.6), d.r.uniform(9.2, 10.6), max(13, h), 0, None, d.r.choice(d.neon_of) if d.r.random() < 0.3 else None)
    if not LITE:
        for i in range(-2, 3):                                        # parked along the kerbs
            for j in range(-2, 2):
                for x, y, t in (((i + 0.0) * g, (j + 0.5) * g - 1.0, 0), ((j + 0.5) * g + 1.0, i * g, math.pi / 2)):
                    if math.hypot(x, y) < 38 and d.r.random() < 0.7:
                        d.car(T(x + d.r.uniform(-2, 2) * (t == 0), y + d.r.uniform(-2, 2) * (t != 0), 0.03) @ RZ(t + d.r.choice((0, math.pi))), d.r.choice(("7a3030", "3a4a6a", "8a8a8c", "30302f", "8a7a40")), False)
    for i in range(-2, 3):
        for j in range(-2, 3):
            if math.hypot((i + 0.5) * g, (j + 0.5) * g) < 40 and i < 2 and j < 2:
                d.streetlamp((i + 0.5) * g + 1.6, (j + 0.5) * g + 1.6, 0.8, 6.5, d.r.choice(("ffb46a", "ffb46a", "ffd8a0")), 2600)
    # The clock tower, stopped at 11:11
    st, dk, br = S("blocks", "b0a498"), S("blocks", "8c8074"), S("brass", "c0a880")
    d.turned(S("cobble", "a09c98"), 0, 0, 0.0, [(13, 0), (13, 0.2), (0, 0.2)], 40)
    d.cube(dk, Matrix(), 0, 0, 0.2, 12, 12, 1.2)
    d.shell(Matrix(), 9.4, 9.4, 1.4, 36, "b8a898", "gothic", "blocks")
    for a in (-1, 1):
        for c in (-1, 1):
            d.cube(st, Matrix(), a * 4.7, c * 4.7, 1.4, 1.9, 1.9, 38)
            d.cube(st, Matrix(), a * 4.7, c * 4.7, 39.4, 1.5, 1.5, 12, 0.9)
            d.cube(dk, Matrix(), a * 4.9, c * 4.9, 51.4, 1.7, 1.7, 5.4, 0.02)
    for z, k in ((13, 11.2), (25, 11.2), (37.4, 12.6), (50.6, 12.8)):
        d.cube(dk, Matrix(), 0, 0, z, k, k, 0.8)
    d.cube(st, Matrix(), 0, 0, 38.2, 10.2, 10.2, 12.4)
    d.cube(S("corrugated", "4c5a5c"), Matrix(), 0, 0, 51.4, 10.6, 10.6, 15, 0.12)
    d.cube(br, Matrix(), 0, 0, 66.4, 1.6, 1.6, 0.6)
    d.cube(br, Matrix(), 0, 0, 67, 0.24, 0.24, 5, 0.2)
    for i in range(4):
        q = RZ(i * math.pi / 2) @ T(0, -5.15, 44.4)
        d.turned(Glow("ffe2b0", 0.9), 0, 0, 0, [(4.2, 0), (0, 0.05)], 40, q @ RX(math.pi / 2))
        d.take_ring(br, q, 4.3, 0.3)
        d.take_ring(br, q @ T(0, -0.1, 0), 3.2, 0.07)
        for k in range(12):
            a = TAU * k / 12
            d.cube(S("plates", "2c2824"), q @ RY(a), 0, -0.16, 3.35, 0.3 if k % 3 else 0.5, 0.1, 0.7)
        for deg, l, w in ((66, 3.3, 0.3), (335.5, 2.2, 0.42)):        # the hands
            d.cube(S("plates", "201c1a"), q @ RY(math.radians(deg)), 0, -0.28, -0.5, w, 0.1, l + 0.5, 0.6)
        p = q @ Vector((0, -5, 0))
        d.lamp(p.x, p.y, p.z, "ffd8a0", 1500, 2, 0)
        for x in (-2.4, 0, 2.4):                                      # louvres of the belfry under the roof
            d.cube(Glow("ffb060", 1.2), RZ(i * math.pi / 2), x, -5.36 + 0.02 * x, 52.6, 1.2, 0.5, 2.2)
    for i in range(8):
        a = TAU * (i + 0.5) / 8
        d.streetlamp(11 * math.cos(a), 11 * math.sin(a), a - math.pi / 2, 5.0, "ffc890", 1300)
    bridge(d)


def take_ring(self, m, q, r, thick):
    """A ring round q's y."""
    self.tube(m, [q @ Vector((r * math.cos(TAU * i / 40), 0, r * math.sin(TAU * i / 40))) for i in range(41)], thick, 6)


District.take_ring = take_ring


# Who's about in each, and what they've brought: how many, how much room each needs, what (set_life.py), and how it's made. "on": the ground
# they stand on; "crowd": how many people, and what sort.
HILLY = {"tol": 0.7, "steep": 0.72}
LIFE = {
    "arsonists": {"on": ("soil", "concrete"), "crowd": ((90, "worker", {}), (60, "folk", {})), "things": (
        (5, 1.8, sl.scrap, HILLY), (26, 1.3, (sl.barrels, sl.crates, sl.tyres, sl.scrap), HILLY), (3, 3.6, sl.lorry, {}), (2, 3.6, sl.digger, {}), (4, 1.6, sl.forklift, {"kits": 3}),
        (6, 2.4, sl.campfire, dict(lamp=("ff8030", 1500, 1.4), **HILLY)), (20, 1.0, sl.snag, HILLY), (30, 1.1, sl.boulders, dict(m="S|rock|5a4844", **HILLY)), (3, 3.2, sl.container, {}))},
    "militia": {"on": ("concrete",), "crowd": ((150, "guard", {}), (30, "folk", {})), "things": (
        (12, 2.5, sl.car, {"sort": "jeep", "kits": 3}), (5, 3.8, sl.lorry, {"tint": "5c6840", "kits": 2}), (12, 2.3, sl.tent, {"c": "6c7850"}), (24, 1.3, (sl.crates, sl.barrels, sl.flags), {}), (3, 3.2, sl.container, {"tint": "6c7850"}),
        (30, 1.4, sl.fir, {"kits": 8}), (16, 1.0, (sl.bush, sl.boulders), {}))},
    "wildcard": {"on": ("asphalt", "tiles", "concrete", "marble"), "crowd": ((260, "smart", {}), (150, "folk", {})), "things": (
        (2, 7.6, sl.market, {"kits": 2, "tries": 400, "lamp": ("ffb060", 7000, 4.0)}), (3, 3.0, sl.fountain, {"kits": 2, "lamp": ("80d0ff", 2600, 1.4)}), (9, 2.5, sl.car, {"sort": "taxi", "lit": True, "kits": 2}),
        (12, 2.5, sl.car, {"kits": 12, "lit": True}), (26, 1.0, sl.palm, {}), (18, 1.6, (sl.cafe, sl.cart), {}), (40, 1.1, (sl.flowerbed, sl.bench, sl.vending, sl.lamp_post), {}))},
    "pirates": {"on": ("cobble", "planks", "concrete"), "crowd": ((200, "folk", {}), (60, "worker", {})), "things": (
        (2, 7.6, sl.market, {"kits": 2, "tries": 400, "lamp": ("ffb060", 7000, 4.0)}), (8, 3.2, sl.container, {}), (4, 1.6, sl.forklift, {"kits": 3}), (44, 1.4, (sl.crates, sl.crates, sl.barrels, sl.tyres), {}),
        (12, 1.8, (sl.stall, sl.cafe, sl.cart), {"lamp": ("ffb868", 900, 2.2)}), (6, 1.0, sl.flags, {}), (3, 3.6, sl.lorry, {}))},
    "underworld": {"on": ("soil", "cobble", "blocks", "concrete"), "crowd": ((130, "hood", HILLY), (40, "robe", HILLY)), "things": (
        (90, 1.0, sl.grave, dict(kits=10, **HILLY)), (20, 1.1, sl.snag, HILLY), (22, 0.9, sl.lantern, dict(lamp=("ffa050", 500, 1.4), **HILLY)), (44, 0.8, sl.candles, HILLY), (24, 1.1, sl.boulders, HILLY), (8, 1.0, sl.fireflies, dict(c="c080ff", **HILLY)))},
    "nebula": {"on": ("rock", "concrete", "marble"), "crowd": ((110, "coat", HILLY), (50, "folk", HILLY)), "things": (
        (8, 2.5, sl.car, dict(kits=12, **HILLY)), (3, 3.0, sl.statue, HILLY), (5, 3.0, sl.solar, HILLY), (10, 1.8, (sl.dishes, sl.mast), HILLY), (34, 1.5, (sl.tree, sl.fir), dict(kits=8, **HILLY)), (30, 1.1, (sl.bush, sl.boulders, sl.bench, sl.lantern), HILLY),
        (16, 0.9, sl.crystal, HILLY))},
    "town": {"on": ("asphalt", "cobble", "concrete"), "crowd": ((900, "folk", {}), (80, "smart", {})), "things": (
        (3, 7.6, sl.market, {"kits": 3, "tries": 900, "lamp": ("ffb060", 7000, 4.0)}), (30, 1.6, (sl.cafe, sl.stall, sl.cart, sl.newsstand), {"lamp": ("ffb868", 500, 2.3)}), (60, 2.5, sl.car, {"kits": 22}), (4, 3.6, sl.lorry, {}),
        (70, 1.2, (sl.tree, sl.tree, sl.bench, sl.flowerbed, sl.dumpster, sl.bicycles), {}), (120, 0.75, (sl.rubbish, sl.litter_bin, sl.hydrant, sl.postbox, sl.phonebox, sl.manhole), {}))},
}


def life(d):
    """Everybody and everything that's out in it tonight (set_life.py), its roofs, its hoardings."""
    r, kind = d.r, LIFE[d.name]
    g = sl.Town(d, 1.0, 11 + len(d.name))
    if d.name == "town":
        a, here = (0.0, 0.0, ROAD[1]), lambda x, y: math.hypot(x, y) < ROAD[1] - 0.6 and not ROAD[0] - 0.2 < math.hypot(x, y) < ROAD[1] - 1.9      # noqa: E731  (not on the ring: there's traffic)
    else:
        a = (0.0, 0.0, 48.0)

        def here(x, y):
            far, side = math.hypot(x, y + MIDDLE), abs(math.atan2(x, y + MIDDLE))
            return ROAD[1] + 0.8 < far < RIM - 1.6 and not COAST[0] < far < COAST[1] and (math.radians(30) - side) * far > 4.4
    on = kind["on"]
    for n, room, what, how in kind["things"]:
        how = dict(how)
        g.put(n, room, list(what) if isinstance(what, tuple) else what, a, on, (-1.0, 30.0 if "steep" in how else 3.4), here, kits=how.pop("kits", 5), **how)
    for n, sort, how in kind["crowd"]:
        g.crowd(n, a, sort, on, (-1.0, 30.0 if how else 3.4), here, 1.12, tol=how.get("tol"), steep=how.get("steep", 0.9))
    if d.name != "town":                                              # the pavement along the shore, and the harbour's edge
        for i in range(110):
            t, far = math.pi / 2 + math.radians(r.uniform(-27, 27)), r.choice((COAST[0] - 0.8, COAST[1] + 0.9, COAST[1] + 1.4, RIM - 2.4))
            p = (far * math.cos(t), far * math.sin(t) - MIDDLE, t + r.choice((0, math.pi)))
            if i % 7:
                g.put(1, 0.35, sl.person, [p], None, (-0.5, 1.2), None, None, 1.12, kits=22, sort="folk")
            else:
                g.put(1, 1.0, r.choice((sl.bench, sl.bench, sl.tree, sl.flowerbed, sl.cart, sl.litter_bin)), [(p[0], p[1], t + math.pi / 2)], None, (-0.5, 1.2))
    # The roofs
    top, high = ("roofing",), (6.0, 80.0)
    g.put(5 if d.name == "town" else 3, 4.0, [sl.terrace, sl.terrace, sl.pool, sl.helipad], a, top, high, kits=2, tries=400, lamp=("ffb868", 2600, 3.2))
    g.put(40, 1.7, [sl.stairhead, sl.ducts, sl.washing, sl.solar, sl.allotment, sl.skylight], a, top, high, kits=4, tries=40)
    g.put(90, 1.0, [sl.cooler, sl.chimneys, sl.dishes, sl.pigeons, sl.tar], a, top, high, kits=4, tries=20)
    boards = 0
    for i in range(9000):                                             # hoardings, facing out to sea: who's fighting tonight
        t, far = r.uniform(0, TAU), a[2] * math.sqrt(r.random())
        x, y = far * math.cos(t), far * math.sin(t)
        h = g.flat(x, y, 1.3, top, (8.0, 44.0)) if g.free(x, y, 1.0) else None
        if h is None:
            continue
        g.take(x, y, 4.0)
        out = math.pi if d.name != "town" else math.atan2(y, x) + math.pi / 2
        w = r.uniform(6.5, 9.0)
        tall, q = w * r.choice((0.55, 0.62, 0.72)), T(x, y, h) @ RZ(out + r.uniform(-0.25, 0.25))
        g.bag.box(sl.DARK, 0, 0.25, 1.75, w + 0.5, 0.35, tall + 0.5, q=q)
        for e in (-0.4, 0.0, 0.4):
            g.bag.rod(sl.STEEL, q @ Vector((e * w, 0.4, 0)), q @ Vector((e * w, 0.4, 2.0)), 0.13, 5)
            g.bag.rod(sl.STEEL, q @ Vector((e * w, 2.2, 0)), q @ Vector((e * w, 0.5, 1.8 + tall * 0.7)), 0.09, 4)
            g.bag.rod(sl.DARK, q @ Vector((e * w, 0.1, 1.7)), q @ Vector((e * w, -1.2, 1.5)), 0.04, 4)
            g.bag.box(sl.Glow("ffe8c0", 3.0), e * w, -1.25, 1.45, 0.7, 0.25, 0.18, q=q)
        g.poster(q @ T(0, 0.06, 2.0 + tall / 2), w, tall, 0.6)
        p = q @ Vector((0, -3.0, 2.4))
        d.lamp(p.x, p.y, p.z, r.choice(d.neon_of), 500, 0.5, 0)
        boards += 1
        if boards >= (7 if d.name == "town" else 4):
            break
    if d.name == "town":                                              # out on the water
        for i in range(30):
            t, far = TAU * i / 30 + r.uniform(-0.07, 0.07), r.uniform(RIM + 9, RIM + 26)      # (further out there are boats going by: LANES)
            if abs(math.remainder(t, TAU)) < 0.16:                    # (the bridge)
                continue
            what = r.choice((sl.rowing, sl.buoy, sl.buoy, sl.buoy))
            g.stand(g.kit(what, 4), far * math.cos(t), far * math.sin(t), -1.6, t + r.uniform(-0.5, 0.5) + r.choice((0, math.pi)), 1.5)
    print("  %s: %d things, %d hoardings" % (d.name, g.done(), boards), flush=True)


def bridge(d):
    """The way off the island: a suspension bridge, leaving between two districts."""
    q = Matrix()
    m, far = S("plates", "7a4038"), 420.0
    P = lambda x, y, z: q @ Vector((x, y, z))                          # noqa: E731
    d.cube(S("asphalt", "a4a4ac"), q, (RIM + far) / 2 - 2, 0, 3.0, far - RIM + 4, 8.5, 0.9)
    d.cube(S("asphalt", "a4a4ac"), q @ T(RIM - 8, 0, 1.4) @ RY(-0.26), 0, 0, 0, 14, 8.5, 0.8)
    towers = (RIM + 40, RIM + 170)
    for x in towers:
        for s in (-1, 1):
            d.cube(m, q, x, s * 5, -8, 2.4, 1.9, 48)
            d.cube(Glow("ff3020", 3), q, x, s * 5, 40, 0.6, 0.6, 0.6)
        for z in (12, 24, 36):
            d.cube(m, q, x, 0, z, 1.4, 9, 1.8)
        p = P(x, 0, 8)
        d.lamp(p.x, p.y, p.z, "ffb46a", 2600, 1, 0)
    for s in (-1, 1):
        n = 26 if LITE else 60
        pts = []
        for i in range(n + 1):
            x = RIM - 4 + (far - RIM) * i / n * 0.86
            if x < towers[0]:
                t = (x - RIM + 4) / 44
                z = 4 + 36 * t * t
            elif x < towers[1]:
                t = (x - towers[0]) / 130 * 2 - 1
                z = 8 + 32 * t * t
            else:
                t = 1 - (x - towers[1]) / 90
                z = 4 + 36 * max(0, t) ** 2
            pts.append(P(x, s * 5, z))
            if i % 2 == 0:
                d.cube(Glow("ffe0a8", 2.6), T(*pts[-1]), 0, 0, 0.3, 0.4, 0.4, 0.4)
                if z > 5 and not LITE:
                    d.tube(m, [P(x, s * 4.4, 3.8), pts[-1]], 0.06, 3)
        d.tube(m, pts, 0.24, 5)
    for i in range(18):
        x = RIM + 6 + i * 15
        d.cube(Glow("ffb46a", 3.2), q, x, 4.4 * (1 if i % 2 else -1), 9, 0.5, 0.5, 0.2)
        d.cube(m, q, x, 4.5 * (1 if i % 2 else -1), 3.8, 0.16, 0.16, 5.3)


def hill(a, r):
    """How high the mainland is, this far round and this far out: flat by the water, then hills with a ridge."""
    c, t = 1.6 * math.cos(a), 1.6 * math.sin(a)
    top = 44 + 60 * noise.noise(Vector((c, t, 7.7))) + 22 * noise.noise(Vector((3.1 * c, 3.1 * t, 2.2)))
    k = min(1.0, max(0.0, (r - 730) / 270))
    return 0.5 + max(18.0, top) * k * k * (3 - 2 * k)


def shore(d):
    """The mainland, far off over the water: towns along it, lamps up the roads on its hills, all of it one dark shape with lights in it."""
    n = 90 if LITE else 2300
    WINDOW["punched"] = (5.5, 7.0)                                    # (far off: only its biggest windows show)
    for i in range(n):
        a = TAU * i / n + d.r.uniform(-0.02, 0.02)
        r = d.r.uniform(655, 740) if i % 2 == 0 else 655 + 325 * d.r.random() ** 1.2
        up = hill(a, r)
        tall = 0.5 + 1.2 * max(0.0, noise.noise(Vector((3 * math.cos(a), 3 * math.sin(a), 4.2)))) * 2
        high = 2 + d.r.uniform(10, 30) * tall * (1.8 if d.r.random() < 0.15 else 1) if r < 760 else d.r.uniform(6, 11)
        wide = (14, 30) if r < 760 else (9, 17)
        d.shell(T(r * math.cos(a), r * math.sin(a), up) @ RZ(a), d.r.uniform(*wide), d.r.uniform(*wide), -5, 5 + high, "30303c", "punched")
    for i in range(12 if LITE else 150):                               # the roads: lamps along them, winding up and round
        a, r, way = d.r.uniform(0, TAU), d.r.uniform(735, 960), d.r.uniform(-0.5, 0.5)
        lamp = Glow(*d.r.choice((("ffb46a", 2.6), ("ffb46a", 2.6), ("ffd9a0", 2.6), ("9cc8ff", 2.2))))
        for j in range(d.r.randint(5, 16)):
            a, r, way = a + 13 * math.cos(way) / r, r + 13 * math.sin(way), way + d.r.uniform(-0.22, 0.22)
            if 660 < r < 985:
                d.cube(lamp, T(r * math.cos(a), r * math.sin(a), hill(a, r)), 0, 0, 4.0, 1.3, 1.3, 1.3)
    b = d.mesh(paint("Hills|0b0b11"))
    n, out = 288, (650, 700, 740, 780, 820, 860, 900, 940, 970, 1000)
    rows = [[b.verts.new((638 * math.cos(TAU * i / n), 638 * math.sin(TAU * i / n), -2.5)) for i in range(n)]]
    rows += [[b.verts.new((r * math.cos(TAU * i / n), r * math.sin(TAU * i / n), hill(TAU * i / n, r))) for i in range(n)] for r in out]
    for p, r in zip(rows, rows[1:]):
        for i in range(n):
            b.faces.new((p[i], r[i], r[(i + 1) % n], p[(i + 1) % n]))
