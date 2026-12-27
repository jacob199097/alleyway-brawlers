# Builds the arenas matches are played in and writes them to assets/models/set_<arena>.glb:
#   blender --background --factory-startup --python tools/blender/make_sets.py -- [arena ...]
# Then run godot/tools/sync_assets. godot/scripts/ui/stage_3d.gd puts people in them.
#
# A set is a theatre's stage, metres, its open side toward -Y (where the cameras are), people standing round (0, 0).
# What it's built of is named, not textured: a material "S|<surface>|<tint>" is one of make_surfaces.py's surfaces,
# coloured; "City|<tint>" a front with rows of windows; "Water|<tint>", "Glass|<tint>" and "Glow|<colour>|<strength>"
# what they say (godot/shaders/set3d.gdshader and stage_3d.gd make them). The lamps' light is worked out here, with every
# bounce and shadow, and kept on the corners of the mesh (its colours: the light, the square root of an eighth; alpha:
# the shade in the corners). Empty nodes tell the game the rest: "Prop_<model>_<n>" (assets/models/prop_<model>.glb goes
# there), "Lamp_<colour>_<energy x10>_<range x10>_<n>" (a live lamp for the people and the props) and
# "Move_<how>_<speed x100>_<n>" (what's under it moves by itself: stage_3d.gd _move says how; "roof" is taken off when a
# match looks in from above). Matches are played in these places too (godot/scripts/duel/arena_3d.gd): set_table.py.
import contextlib
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy                                  # noqa: E402
import bmesh                                # noqa: E402
import numpy as np                          # noqa: E402
from mathutils import Matrix, Vector, noise  # noqa: E402
import detail                               # noqa: E402
import make_totems as mt                    # noqa: E402
import sways                                # noqa: E402
from make_totems import OUT, curve          # noqa: E402

TAU = math.tau
FINE = 0.42            # the longest edge a lit surface may have, near the people (further off: twice, four times)
SETS = {}
# What each surface sends back, for the bounced light
MEAN = {"brick": (.33, .23, .19), "blocks": (.27, .27, .28), "concrete": (.3, .3, .3), "asphalt": (.1, .1, .11), "cobble": (.2, .2, .2), "planks": (.26, .18, .12),
        "plates": (.25, .25, .26), "corrugated": (.27, .25, .25), "tiles": (.42, .42, .43), "marble": (.5, .5, .5), "soil": (.14, .12, .08), "sand": (.55, .44, .31),
        "snow": (.8, .85, .9), "ice": (.2, .35, .45), "rock": (.28, .27, .26), "lava": (.06, .05, .05), "brass": (.45, .3, .12), "carpet": (.45, .45, .42), "roofing": (.16, .16, .17), "canvas": (.5, .5, .47), "plaster": (.5, .49, .47), "grass": (.13, .16, .06)}


def hexed(c):
    return "%02x%02x%02x" % tuple(int(max(0, min(1, v)) * 255 + 0.5) for v in c)


def rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def lin(c):
    return tuple(v ** 2.2 for v in c)


def paint(name):
    """name: as at the top of this file. The material only has to be right for the bake: its colour, or its glow."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree.nodes
    b = next(x for x in n if x.type == "BSDF_PRINCIPLED")
    kind, *rest = name.split("|")
    if kind == "Glow":
        e = n.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = (*lin(rgb(rest[0])), 1)
        e.inputs["Strength"].default_value = float(rest[1]) * 3.0
        m.node_tree.links.new(e.outputs[0], next(x for x in n if x.type == "OUTPUT_MATERIAL").inputs[0])
        return m
    tint = rgb(rest[1] if kind == "S" else rest[-1])
    base = MEAN.get(rest[0], (0.12, 0.12, 0.13)) if kind == "S" else (0.08, 0.08, 0.09)
    b.inputs["Base Color"].default_value = (*[min(0.9, x * y * 2.0) for x, y in zip(base, lin(tint))], 1)
    b.inputs["Roughness"].default_value = 0.8
    return m


def S(surface, tint="bcbcbc"):
    """A surface as it is: tint bcbcbc (half, in linear light: the game doubles it)."""
    return paint("S|%s|%s" % (surface, tint))


def Glow(colour, strength=2.0, kind=""):
    """kind: lava, tank, portal, mirror (godot/shaders/glow3d.gdshader), or a plain light."""
    return paint("Glow|%s|%g%s" % (colour, strength, "|" + kind if kind else ""))


T = lambda x=0, y=0, z=0: Matrix.Translation((x, y, z))         # noqa: E731
RX = lambda a: Matrix.Rotation(a, 4, "X")                        # noqa: E731
RY = lambda a: Matrix.Rotation(a, 4, "Y")                        # noqa: E731
RZ = lambda a: Matrix.Rotation(a, 4, "Z")                        # noqa: E731


class Set:
    def __init__(self, name, seed=1):
        self.name, self.r, self.n = name, random.Random(seed), 0
        self.bm = {}                       # material -> bmesh
        self.lamps, self.marks = [], []
        self.nook = 1.6                    # how far the shade in the corners reaches
        self.movers = []                   # [how, how fast, where, material -> bmesh]
        self.wide = False                  # a whole city (set_turf.py), not somewhere people stand
        self.roads, self.names = [], {}    # its streets and its districts, for the game: [which way, x, y, z], name -> (x, y)
        self.touches = []                  # [what, x, y, z, how big]: what a player can poke in a match (arena_3d.gd TOUCH)
        self.lives = []                    # lights that come and go, and steam (godot/scripts/duel/arena_folk.gd): [kind, x, y, z, colour, how big (cm), a number of its own]
        self.signs = None                  # a list, if what lies and hangs about is to keep off its signs (set_fine.py): [where, half as wide, half as high]
        self.under, self.table = self.bm, ""   # (what stands there without a match's own things)

    def mesh(self, m):
        if m.name not in self.bm:
            self.bm[m.name] = bmesh.new()
        return self.bm[m.name]

    @contextlib.contextmanager
    def moving(self, how, speed=1.0, x=0.0, y=0.0, z=0.0, turn=0.0):
        """What's made inside moves together, round (x, y, z): make it as if that were the middle of the world."""
        still, self.bm = self.bm, {}
        yield
        if self.bm:
            self.movers.append((how, speed, T(x, y, z) @ RZ(turn), self.bm, self.table))
        self.bm = still

    @contextlib.contextmanager
    def for_matches(self):
        """What's laid round the board for a match (its nodes' names end in _t)."""
        self.under = self.bm
        with self.moving("table"):
            self.table = "_t"
            yield
        self.table = ""

    def touch(self, what, x, y, z=0.4, r=0.6):
        self.touches.append((what, x, y, z, r))

    def live(self, kind, x, y, z, colour, reach=60, n=0):
        """A light that does something by itself in the game: siren (two take turns: n 0 and 1), swap (one, then the other), blink, flick (a neon tube going)."""
        self.lives.append((kind, x, y, z, colour, reach, n))

    def steam(self, x, y, z, wide=0.5, tall=1.4, colour="d8dce8"):
        self.lives.append(("steam", x, y, z, colour, tall * 100, round(wide * 100)))

    # ── Shapes ───────────────────────────────────────────────────────────────

    def take(self, o, smooth=True):
        """An object made with make_totems' helpers becomes part of the set."""
        for ob in (o if isinstance(o, list) else [o]):
            bm = self.mesh(ob.data.materials[0])
            bm.from_mesh(ob.data)
            bpy.data.objects.remove(ob)

    def box(self, m, x, y, z, w, d, h, turn=0.0, bevel=0.015, tilt=0.0, lean=0.0):
        """Standing on z, its middle at x, y."""
        b = bmesh.new()
        bmesh.ops.create_cube(b, size=1.0)
        bmesh.ops.scale(b, vec=(w, d, h), verts=b.verts)
        if bevel and min(w, d, h) > bevel * 3:
            bmesh.ops.bevel(b, geom=b.edges[:], offset=bevel, segments=1, affect="EDGES", profile=0.5)
        self.pour(b, m, T(x, y, z) @ RZ(turn) @ RX(tilt) @ RY(lean) @ T(0, 0, h / 2))

    def pour(self, b, m, matrix=None, smooth=False):
        if matrix is not None:
            bmesh.ops.transform(b, matrix=matrix, verts=b.verts)
        for f in b.faces:
            f.smooth = smooth
        bmesh.ops.recalc_face_normals(b, faces=b.faces)
        me = bpy.data.meshes.new("t")
        b.to_mesh(me)
        b.free()
        self.mesh(m).from_mesh(me)
        bpy.data.meshes.remove(me)

    def turned(self, m, x, y, z, prof, steps=28, tilt=None, smooth=True):
        """A profile of (radius, height) turned round the upright."""
        self.take(mt.lathe(prof, m, steps, smooth, matrix=T(x, y, z) @ (tilt or Matrix())))

    def tube(self, m, pts, r, sides=8, n=0):
        pts = [Vector(p) for p in pts]
        if n:
            pts = curve(pts, n)
        rr = r if isinstance(r, (list, tuple)) else [r] * len(pts)
        if len(rr) != len(pts):
            rr = [rr[min(len(rr) - 1, int(i / max(1, len(pts) - 1) * (len(rr) - 1) + 0.5))] for i in range(len(pts))]
        self.take(mt.tube(pts, rr, m, sides))

    def ring(self, m, x, y, z, r, thick, tilt=None, steps=48):
        self.take(mt.ring(r, thick, m, matrix=T(x, y, z) @ (tilt or Matrix()), steps=steps, sides=8))

    def ground(self, m, x0, y0, x1, y1, z=0.0, rough=0.0, scale=1.0, step=0.35, seed=0.0, fn=None):
        """A floor. rough: how lumpy (it stays flat where people stand)."""
        b = bmesh.new()
        nx, ny = max(1, int((x1 - x0) / step)), max(1, int((y1 - y0) / step))
        g = []
        for j in range(ny + 1):
            row = []
            for i in range(nx + 1):
                x, y = x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / ny
                h = noise.fractal(Vector((x * scale * 0.4 + seed, y * scale * 0.4, seed)), 1.0, 2.0, 5) * rough if rough else 0.0
                h *= min(1.0, max(0.0, math.hypot(x / 1.5, y) - 1.6) / 2.0)
                row.append(b.verts.new((x, y, z + h + (fn(x, y) if fn else 0.0))))
            g.append(row)
        for a, c in zip(g, g[1:]):
            for i in range(nx):
                b.faces.new((a[i], a[i + 1], c[i + 1], c[i]))
        self.pour(b, m, smooth=bool(rough or fn))

    def rock(self, m, x, y, z, w, d, h, seed=0, rough=0.35, cuts=4, turn=0.0, smooth=False, strata=0.0):
        """A boulder or, tall, a cliff. strata: laid down in beds, the hard ones standing out of it. Stone breaks along planes;
        snow, moss and cloth (the same shape, softer) don't."""
        b = bmesh.new()
        stone = m.name.startswith("S|") and m.name.split("|")[1] in ("rock", "blocks", "concrete", "marble", "ice", "lava", "brick", "asphalt")
        near = stone and max(w, d, h) > 1.0 and abs(x) < 10 and -7 < y < 10
        bmesh.ops.create_icosphere(b, subdivisions=cuts + 1 if near and cuts == 4 else cuts, radius=1.0)
        r = random.Random(seed * 91.7 + 3)
        cut = [(Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 0.8))).normalized(), r.uniform(0.70, 1.12)) for _ in range(15 if stone else 0)]
        for v in b.verts:
            p = v.co.copy()
            # squarer than a ball, then broken up
            q = Vector([math.copysign(abs(c) ** 0.62, c) for c in p])
            for n, far in cut:
                over = q.dot(n) - far - 0.035 * noise.noise(q * 2.7 + n * 9)
                if over > 0:
                    q = q - n * over * 0.95
            if stone:                                        # (a ledge here and there, and the grain of the break)
                q *= 1 - 0.045 * max(0.0, noise.noise(q * 4.3 + Vector((seed, 9, 1)))) - 0.022 * abs(noise.noise(q * 11.0 + Vector((2, seed, 4))))
            k = 1.0 + rough * (0.62 if stone else 1.0) * noise.fractal(p * 1.3 + Vector((seed * 7.7, seed, 0)), 0.9, 2.1, 6) - rough * 0.35 * abs(noise.noise(p * 3.1 + Vector((seed, 0, 5))))
            if strata:
                zz = (z + q.z * h / 2) * 0.9 + 0.35 * noise.noise(Vector((q.x * 2 + seed, q.y * 2, 0)))
                bed = noise.noise(Vector((3.3, 0, math.floor(zz * 1.6) * 0.77))) + 0.5 * noise.noise(Vector((9.1, 0, math.floor(zz * 4.0) * 0.61)))
                q.x, q.y = q.x * (1 + strata * bed), q.y * (1 + strata * bed)
            v.co = Vector((q.x * w / 2 * k, q.y * d / 2 * k, q.z * h / 2 * k))
        self.pour(b, m, T(x, y, z + h * 0.42) @ RZ(turn), smooth)

    # ── Things sets have ─────────────────────────────────────────────────────

    def lamp(self, x, y, z, colour, power=60.0, size=0.12, live=2.0, reach=6.0, to=None, bake=True):
        """A light: power in watts for the bake; live: how strongly it lights the people (0: not at all)."""
        if bake:
            d = bpy.data.lights.new("l", "POINT")
            d.energy, d.color, d.shadow_soft_size = power, lin(rgb(colour)), size
            o = bpy.data.objects.new("l", d)
            o.location = (x, y, z)
            bpy.context.collection.objects.link(o)
        if live:
            self.lamps.append((x, y, z, colour, live, reach, self.table))

    def prop(self, name, x, y, z=0.0, scale=1.0, turn=0.0):
        self.marks.append((name, x, y, z, scale, turn, self.table))

    def neon(self, colour, pts, r=0.022, strength=2.6, n=0, holder=True, close=False):
        pts = list(pts) + ([pts[0]] if close else [])
        self.tube(Glow(colour, strength), pts, r, 6, n)
        if holder:
            self.tube(S("plates", "404048"), [(p[0], p[1] + 0.05, p[2]) for p in pts], r * 1.3, 5, n)

    def sign(self, colour, x, y, z, w, h, turn=0.0, back="2a2a30", bars=3, seed=0, words=None):
        """A lit box sign: a frame, a glowing face, and what it says (words: a line each, or a word down a tall one)."""
        m = T(x, y, z) @ RZ(turn)
        r = random.Random(seed)
        for mat, sx, sy, sz, ox, oy, oz in [(S("plates", back), w, 0.16, h, 0, 0, 0), (Glow(colour, 0.5), w - 0.1, 0.02, h - 0.1, 0, -0.085, 0)]:
            b = bmesh.new()
            bmesh.ops.create_cube(b, size=1.0)
            bmesh.ops.scale(b, vec=(sx, sy, sz), verts=b.verts)
            self.pour(b, mat, m @ T(ox, oy, oz))
        if words:
            import set_dress
            n = len(words)
            for i, line in enumerate(words):
                set_dress.text(self, Glow(colour, 3.2), line, m @ T(0, -0.11, h * (0.5 - (i + 0.5) / n)), h / n * 0.78, 0.02, w * 0.88)
        for i in range(0 if words else bars):
            zz = h * (0.5 - (i + 0.75) / (bars + 0.5)) if h < w * 1.6 else h * (0.5 - (i + 0.7) / (bars + 0.4))
            x0 = -w / 2 + 0.16
            while x0 < w / 2 - 0.22:
                l = r.uniform(0.08, 0.3) if h < w * 1.6 else w - 0.34
                l = min(l, w / 2 - 0.12 - x0)
                b = bmesh.new()
                bmesh.ops.create_cube(b, size=1.0)
                bmesh.ops.scale(b, vec=(l, 0.03, min(0.16, h / (bars + 1) * 0.55)), verts=b.verts)
                self.pour(b, Glow(colour, 3.0), m @ T(x0 + l / 2, -0.10, zz))
                x0 += l + 0.09

    def front(self, x, y, w, d, h, tint="6a6a74", turn=0.0, z=0.0, ledge=True, roof=True):
        """A building with its windows (the game draws them)."""
        self.box(paint("City|" + tint), x, y, z, w, d, h, turn, 0.0)
        if ledge:
            self.box(S("concrete", tint), x, y, z + h, w + 0.3, d + 0.3, 0.35, turn, 0.03)
        if roof and self.r.random() < 0.6:
            self.box(S("corrugated", tint), x + self.r.uniform(-0.2, 0.2) * w, y, z + h + 0.3, w * 0.35, d * 0.35, 1.4, turn, 0.03)

    def skyline(self, y0, y1, x0, x1, low, high, tint="5a5a68", n=26, z=-14.0):
        for i in range(n):
            x = x0 + (x1 - x0) * (i + self.r.uniform(-0.3, 0.3)) / n
            y = self.r.uniform(y0, y1)
            self.front(x, y, self.r.uniform(4, 8), self.r.uniform(4, 8), self.r.uniform(low, high) - z, tint, self.r.uniform(-0.2, 0.2), z)

    def wall(self, m, x0, y0, x1, y1, h, thick=0.3, z=0.0, holes=(), cap=None):
        """From (x0, y0) to (x1, y1), with openings (along, sill, wide, high)."""
        l = math.hypot(x1 - x0, y1 - y0)
        turn = math.atan2(y1 - y0, x1 - x0)
        q = T(x0, y0, z) @ RZ(turn)

        def bit(a, b, lo, hi):
            if b - a > 0.02 and hi - lo > 0.02:
                bm = bmesh.new()
                bmesh.ops.create_cube(bm, size=1.0)
                bmesh.ops.scale(bm, vec=(b - a, thick, hi - lo), verts=bm.verts)
                self.pour(bm, m, q @ T((a + b) / 2, 0, (lo + hi) / 2))
        at = 0.0
        for a, sill, w, hh in sorted(holes):
            bit(at, a, 0, h)
            bit(a, a + w, 0, sill)
            bit(a, a + w, sill + hh, h)
            at = a + w
        bit(at, l, 0, h)
        if cap:
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1.0)
            bmesh.ops.scale(bm, vec=(l, thick + 0.16, 0.16), verts=bm.verts)
            self.pour(bm, cap, q @ T(l / 2, 0, h + 0.08))
        return q

    def rail(self, m, pts, h=1.0, gap=0.9, r=0.025, bars=2, post=0.03):
        for a, b in zip(pts, pts[1:]):
            a, b = Vector(a), Vector(b)
            n = max(1, int((b - a).length / gap))
            for i in range(n + 1):
                p = a.lerp(b, i / n)
                self.tube(m, [p, p + Vector((0, 0, h))], post, 6)
            for k in range(bars):
                z = h * (1 - k / (bars + 0.2))
                self.tube(m, [a + Vector((0, 0, z)), b + Vector((0, 0, z))], r, 6)

    def fence(self, m, x0, x1, y, h=1.5, gap=0.16, spikes=True, turn_pts=None):
        """Iron railings with points."""
        n = int((x1 - x0) / gap)
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            hh = h + (0.12 if i % 6 == 0 else 0)
            self.tube(m, [(x, y, 0), (x, y, hh), (x, y, hh + (0.14 if spikes else 0.0))], [0.014 if i % 6 else 0.032, 0.014 if i % 6 else 0.032, 0.002], 5)
        for z in (0.25, h - 0.12):
            self.box(m, (x0 + x1) / 2, y, z, x1 - x0, 0.035, 0.035, bevel=0)

    def column(self, m, x, y, r=0.32, h=4.0, z=0.0, flutes=0):
        self.turned(m, x, y, z, [(0, 0), (r * 1.55, 0), (r * 1.55, 0.16), (r * 1.3, 0.22), (r * 1.3, 0.32), (r * 1.05, 0.4), (r, 0.55), (r * 0.92, h * 0.6), (r * 0.86, h - 0.5),
                                 (r * 1.05, h - 0.42), (r * 1.0, h - 0.34), (r * 1.4, h - 0.16), (r * 1.55, h - 0.14), (r * 1.55, h), (0, h)], 24)

    def arch(self, m, x, y, w, h, thick=0.45, deep=0.5, turn=0.0, pointed=True, z=0.0):
        """A doorway's ring of stones, from the ground to a (pointed) top."""
        b = bmesh.new()
        pts = []
        spring = h - w * (0.85 if pointed else 0.5)
        for s in (0,):
            pts.append((-w / 2, 0.0))
            pts.append((-w / 2, spring))
        n = 16
        for i in range(1, n):
            t = i / n
            if pointed:
                a = t * 2 if t < 0.5 else (1 - t) * 2
                xx = -w / 2 + w / 2 * (1 - math.cos(a * math.pi / 2)) if t < 0.5 else w / 2 - w / 2 * (1 - math.cos(a * math.pi / 2))
                pts.append((xx, spring + (h - spring) * math.sin(a * math.pi / 2) ** 0.85))
            else:
                pts.append((-w / 2 * math.cos(t * math.pi), spring + w / 2 * math.sin(t * math.pi)))
        pts += [(w / 2, spring), (w / 2, 0.0)]
        rows = []
        for i, (px, pz) in enumerate(pts):
            a, c = Vector(pts[max(0, i - 1)]), Vector(pts[min(len(pts) - 1, i + 1)])
            d = (c - a).normalized()
            o = Vector((-d.y, d.x))
            if o.dot(Vector((px, pz - spring * 0.6))) < 0:
                o = -o
            rows.append([b.verts.new((px + o.x * k * thick, yy, pz + max(0.0 if i in (0, len(pts) - 1) else -9, o.y * k * thick))) for k, yy in ((0, -deep / 2), (1, -deep / 2), (1, deep / 2), (0, deep / 2))])
        for p, q in zip(rows, rows[1:]):
            for k in range(4):
                b.faces.new((p[k], q[k], q[(k + 1) % 4], p[(k + 1) % 4]))
        self.pour(b, m, T(x, y, z) @ RZ(turn))

    def pipe(self, m, pts, r=0.07, bands=True):
        self.tube(m, pts, r, 10)
        if bands:
            for a, b in zip(pts, pts[1:]):
                a, b = Vector(a), Vector(b)
                d = (b - a)
                for i in range(1, int(d.length / 1.4) + 1):
                    p = a + d.normalized() * i * 1.4
                    if (p - a).length < d.length - 0.1:
                        self.tube(m, [p - d.normalized() * 0.04, p + d.normalized() * 0.04], r * 1.35, 10)

    def tree(self, m, x, y, h=4.5, seed=0, leaf=None):
        r, was = random.Random(seed), sways.mark(self)

        def limb(p, d, l, rad, n):
            pts = [p]
            q = p.copy()
            for i in range(4):
                d = (d + Vector((r.uniform(-0.35, 0.35), r.uniform(-0.35, 0.35), r.uniform(-0.12, 0.25)))).normalized()
                q = q + d * l / 4
                pts.append(q.copy())
            self.tube(m, pts, [rad, rad * 0.85, rad * 0.72, rad * 0.6, rad * 0.45], 7 if rad > 0.05 else 4)
            if n:
                for k in range(3):
                    limb(pts[-1 - (k == 2)], (d + Vector((r.uniform(-0.9, 0.9), r.uniform(-0.9, 0.9), r.uniform(-0.1, 0.6)))).normalized(), l * 0.72, rad * 0.5, n - 1)
            elif leaf:
                b = self.mesh(leaf)
                for _ in range(80):                    # (a cloud of blossom: petals every way)
                    c = Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 0.8)))
                    c = q + c.normalized() * r.uniform(0.15, 1.0) ** 0.5 * 0.42
                    n = (c - q + Vector((r.uniform(-0.3, 0.3), r.uniform(-0.3, 0.3), r.uniform(0, 0.4)))).normalized()
                    u = n.orthogonal().normalized() * r.uniform(0.05, 0.10)
                    u.rotate(Matrix.Rotation(r.uniform(0, TAU), 3, n))
                    w = n.cross(u) * r.uniform(0.6, 0.9)
                    f = b.faces.new([b.verts.new(c + k) for k in (u, w * 0.8 + n * 0.02, -u, -w * 0.8 + n * 0.02)])
                    f.smooth = False
        limb(Vector((x, y, -0.1)), Vector((0, 0, 1)), h * 0.42, h * 0.045, 3)
        sways.done(self, was, "plant", 0.016 * h)

    def crate(self, x, y, z=0.0, s=0.8, turn=0.0, tint="a08c70"):
        m = S("planks", tint)
        self.box(m, x, y, z, s, s, s, turn, 0.01)
        q = T(x, y, z) @ RZ(turn)
        for a in range(4):
            for u, v, w, h in ((0, 0.05, 1.03, 0.1), (0, 0.95, 1.03, 0.1), (-0.47, 0.5, 0.09, 0.82), (0.47, 0.5, 0.09, 0.82)):
                b = bmesh.new()
                bmesh.ops.create_cube(b, size=1.0)
                bmesh.ops.scale(b, vec=(w * s, 0.03, h * s), verts=b.verts)
                self.pour(b, S("planks", "806c54"), q @ RZ(a * math.pi / 2) @ T(u * s, -s / 2 - 0.012, v * s))

    def container(self, x, y, z=0.0, turn=0.0, tint="7a3a2a", l=6.0):
        m = S("corrugated", tint)
        self.box(m, x, y, z + 0.1, l, 2.4, 2.4, turn, 0.0)
        q = T(x, y, z) @ RZ(turn)
        for sx in (-l / 2, l / 2):
            for sy in (-1.2, 1.2):
                b = bmesh.new()
                bmesh.ops.create_cube(b, size=1.0)
                bmesh.ops.scale(b, vec=(0.16, 0.16, 2.6), verts=b.verts)
                self.pour(b, S("plates", tint), q @ T(sx, sy, 1.3))
        for zz in (0.08, 2.52):
            for sy in (-1.21, 1.21):
                b = bmesh.new()
                bmesh.ops.create_cube(b, size=1.0)
                bmesh.ops.scale(b, vec=(l, 0.12, 0.16), verts=b.verts)
                self.pour(b, S("plates", tint), q @ T(0, sy, zz))

    def gear(self, m, x, y, z, r, d=0.18, teeth=16, tilt=None, turn=0.0):
        pts = []
        for i in range(teeth * 4):
            a = TAU * i / (teeth * 4) + turn
            rr = r if i % 4 in (0, 1) else r * 0.86
            pts.append((math.cos(a) * rr, math.sin(a) * rr))
        b = bmesh.new()
        n = len(pts)
        outer = [[b.verts.new((px, yy, pz)) for px, pz in pts] for yy in (-d / 2, d / 2)]
        inner = [[b.verts.new((px * 0.0 + math.cos(TAU * i / n + turn) * r * 0.66, yy, math.sin(TAU * i / n + turn) * r * 0.66)) for i, (px, pz) in enumerate(pts)] for yy in (-d / 2, d / 2)]
        for i in range(n):
            j = (i + 1) % n
            for f in ((outer[0][i], outer[0][j], inner[0][j], inner[0][i]), (outer[1][j], outer[1][i], inner[1][i], inner[1][j]),
                      (outer[0][j], outer[0][i], outer[1][i], outer[1][j]), (inner[0][i], inner[0][j], inner[1][j], inner[1][i])):
                b.faces.new(f)
        q = T(x, y, z) @ (tilt or Matrix())
        self.pour(b, m, q)
        for k in range(6):
            b = bmesh.new()
            bmesh.ops.create_cube(b, size=1.0)
            bmesh.ops.scale(b, vec=(r * 0.09, d * 0.7, r * 0.62), verts=b.verts)
            self.pour(b, m, q @ RY(TAU * k / 6 + turn) @ T(0, 0, r * 0.36))
        self.turned(m, 0, 0, 0, [(0, -d * 0.8), (r * 0.16, -d * 0.8), (r * 0.16, d * 0.8), (0, d * 0.8)], 20, q @ RX(math.pi / 2))

    def rubble(self, m, x0, y0, x1, y1, n, small=0.05, big=0.22):
        for i in range(n):
            s = self.r.uniform(small, big)
            x, y = self.r.uniform(x0, x1), self.r.uniform(y0, y1)
            if abs(x) < 2.6 and -1.5 < y < 1.2 and s > 0.08:
                continue
            self.rock(m, x, y, -s * 0.15, s * 1.3, s, s * 0.8, self.r.random() * 99, 0.4, 2, self.r.random() * 6)

    @sways.airy
    def cable(self, a, b, sag=0.6, r=0.012, m=None):
        a, b = Vector(a), Vector(b)
        self.tube(m or S("plates", "202024"), [a.lerp(b, i / 12) - Vector((0, 0, sag * 4 * (i / 12) * (1 - i / 12))) for i in range(13)], r, 4)

    # ── Out ──────────────────────────────────────────────────────────────────

    def finish(self):
        objs = []
        todo = [(name, bm, None) for name, bm in self.bm.items()]
        for i, (how, speed, where, bms, only) in enumerate(self.movers):
            e = bpy.data.objects.new("Move_%s_%d_%d%s" % (how, round(speed * 100), i, only), None)
            e.matrix_world = where
            bpy.context.collection.objects.link(e)
            todo += [(name, bm, e) for name, bm in bms.items()]
        bpy.context.view_layer.update()
        for name, bm, under in todo:
            kind = name.split("|")[0]
            bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
            if kind == "S":
                for _ in range(7):
                    long = []
                    for e in bm.edges:
                        mid = (e.verts[0].co + e.verts[1].co) / 2
                        far = max(abs(mid.x) / 9, abs(mid.y) / 9, mid.z / 6)
                        if e.calc_length() > (2.2 if self.wide else FINE) * (1.0 if self.wide else 1.0 if far < 1 else 2.0 if far < 1.6 else 5.0):
                            long.append(e)
                    if not long or len(bm.verts) > 60000:
                        break
                    bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=True)
                    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
            me = bpy.data.meshes.new(name.split("|")[0])
            bm.to_mesh(me)
            bm.free()
            me.materials.append(bpy.data.materials[name])
            o = bpy.data.objects.new("Set_" + name.replace("|", "_"), me)
            bpy.context.collection.objects.link(o)
            if under:
                o.parent = under
            objs.append(o)
        bpy.context.view_layer.update()
        self.light([o for o in objs if o.data.materials[0].name.split("|")[0] in ("S", "City")])
        for o in objs:
            if "Lit" not in o.data.color_attributes:
                a = o.data.color_attributes.new("Lit", "FLOAT_COLOR", "POINT")
                a.data.foreach_set("color", [0.35, 0.35, 0.35, 1.0] * len(o.data.vertices))
        for i, (way, x, y, z) in enumerate(self.roads):
            e = bpy.data.objects.new("Road_%d_%d" % (way, i), None)
            e.location = (x, y, z)
            bpy.context.collection.objects.link(e)
        for name, (x, y) in self.names.items():
            e = bpy.data.objects.new("District_" + name, None)
            e.location = (x, y, 0)
            bpy.context.collection.objects.link(e)
        for i, (what, x, y, z, r) in enumerate(self.touches):
            e = bpy.data.objects.new("Touch_%s_%d_%d" % (what, round(r * 100), i), None)
            e.location = (x, y, z)
            bpy.context.collection.objects.link(e)
        for i, (name, x, y, z, k, turn, only) in enumerate(self.marks):
            e = bpy.data.objects.new("Prop_%s_%d%s" % (name, i, only), None)
            e.matrix_world = T(x, y, z) @ RZ(turn) @ Matrix.Scale(k, 4)
            bpy.context.collection.objects.link(e)
        for i, (x, y, z, c, live, reach, only) in enumerate(self.lamps):
            e = bpy.data.objects.new("Lamp_%s_%d_%d_%d%s" % (c, round(live * 10), round(reach * 10), i, only), None)
            e.location = (x, y, z)
            bpy.context.collection.objects.link(e)
        for o in list(bpy.data.objects):
            if o.type == "LIGHT":
                bpy.data.objects.remove(o)
        for m in bpy.data.materials:           # (only their names go to the game)
            m.node_tree.nodes.clear()
            b = m.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
            m.node_tree.links.new(b.outputs[0], m.node_tree.nodes.new("ShaderNodeOutputMaterial").inputs[0])
        path = os.path.join(OUT, "set_%s.glb" % self.name)
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_apply=True, export_animations=False, export_texcoords=False,
                                  export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_active_vertex_color_when_no_material=True, export_materials="EXPORT")
        print("SET %s: %d triangles, %d lamps, %d props, %d KB" % (self.name, sum(len(f.vertices) - 2 for o in objs for f in o.data.polygons), len(self.lamps), len(self.marks), os.path.getsize(path) // 1024))

    def light(self, objs):
        """The light that falls on every corner of the mesh, and the shade in its nooks, worked out by Cycles."""
        sc = bpy.context.scene
        sc.render.engine = "CYCLES"
        sc.cycles.device = detail.gpu()
        sc.cycles.use_denoising = False
        sc.cycles.max_bounces, sc.cycles.diffuse_bounces = 5, 4
        sc.cycles.sample_clamp_indirect = 4.0
        sc.world = bpy.data.worlds.new("w")
        sc.world.use_nodes = True
        bg = sc.world.node_tree.nodes.get("Background") or sc.world.node_tree.nodes.new("ShaderNodeBackground")
        out = next((n for n in sc.world.node_tree.nodes if n.type == "OUTPUT_WORLD"), None) or sc.world.node_tree.nodes.new("ShaderNodeOutputWorld")
        sc.world.node_tree.links.new(bg.outputs[0], out.inputs[0])
        bg.inputs[0].default_value = (0, 0, 0, 1)
        bpy.ops.object.select_all(action="DESELECT")
        # (all of it as one mesh, its corners in the same order: a set of a hundred pieces would take a hundred times as long)
        bm, mats, at = bmesh.new(), [], []
        for o in objs:
            v, f = len(bm.verts), len(bm.faces)
            bm.from_mesh(o.data)
            bm.verts.ensure_lookup_table()
            bm.faces.ensure_lookup_table()
            m = o.matrix_world
            for i in range(v, len(bm.verts)):
                bm.verts[i].co = m @ bm.verts[i].co
            for i in range(f, len(bm.faces)):
                bm.faces[i].material_index = len(mats)
            mats.append(o.data.materials[0])
            at.append(v)
            o.hide_render = True
        whole = bpy.data.objects.new("Whole", bpy.data.meshes.new("Whole"))
        bm.to_mesh(whole.data)
        bm.free()
        for m in mats:
            whole.data.materials.append(m)
        bpy.context.collection.objects.link(whole)
        for a in ("Light", "Shade"):
            whole.data.color_attributes.new(a, "FLOAT_COLOR", "POINT")
        whole.select_set(True)
        bpy.context.view_layer.objects.active = whole
        sc.render.bake.target = "VERTEX_COLORS"
        for what, name, samples in (("DIFFUSE", "Light", 384), ("AO", "Shade", 128)):
            whole.data.color_attributes.active_color = whole.data.color_attributes[name]
            sc.cycles.samples = samples
            if what == "AO":
                sc.world.light_settings.distance = self.nook
                bpy.ops.object.bake(type="AO")
            else:
                bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"})
        n = len(whole.data.vertices)
        light, shade = np.empty(n * 4, np.float32), np.empty(n * 4, np.float32)
        whole.data.color_attributes["Light"].data.foreach_get("color", light)
        whole.data.color_attributes["Shade"].data.foreach_get("color", shade)
        light, shade = light.reshape(-1, 4), shade.reshape(-1, 4)
        for o, v in zip(objs, at):
            n = len(o.data.vertices)
            a, b = light[v:v + n].copy(), shade[v:v + n]
            a = self.calm(o, a)
            a[:, :3] = np.sqrt(np.clip(a[:, :3] / 8.0, 0, 1))
            a[:, 3] = np.clip(b[:, 0], 0, 1)
            c = o.data.color_attributes.new("Lit", "FLOAT_COLOR", "POINT")
            c.data.foreach_set("color", a.ravel())
            o.data.color_attributes.active_color = c
            o.data.color_attributes.render_color_index = 0
            o.hide_render = False
        bpy.data.objects.remove(whole)

    def calm(self, o, a):
        """Speckles out: each corner a little like its neighbours."""
        n = len(o.data.vertices)
        e = np.empty(len(o.data.edges) * 2, np.int32)
        o.data.edges.foreach_get("vertices", e)
        e = e.reshape(-1, 2)
        for _ in range(2):
            s, w = np.zeros((n, 4), np.float32), np.zeros(n, np.float32)
            np.add.at(s, e[:, 0], a[e[:, 1]])
            np.add.at(s, e[:, 1], a[e[:, 0]])
            np.add.at(w, e[:, 0], 1)
            np.add.at(w, e[:, 1], 1)
            a = a * 0.6 + (s / np.maximum(1, w)[:, None]) * 0.4 * (w > 0)[:, None] + a * 0.4 * (w == 0)[:, None]
        return a


_add = mt.add


def quick_add(bm, material, group="Body", bevel=0.0, smooth=False, matrix=None, turned=False):
    """make_totems' add without its operators (each goes over the whole scene, and a set has thousands of parts)."""
    if bevel > 0.0:
        return _add(bm, material, group, bevel, smooth, matrix, turned)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = smooth
    for e in bm.edges:
        e.smooth = not (smooth and len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(40))
    if matrix is not None:
        bm.transform(matrix)
        if matrix.determinant() < 0.0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
    me = bpy.data.meshes.new(group)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    return bpy.data.objects.new(group, me)


mt.add = quick_add


def place(fn):
    SETS[fn.__name__.rstrip("_")] = fn
    return fn


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    import set_places                       # noqa: F401  (each place, by its arena's name)
    for name in args or set_places.SETS:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        s = set_places.make_set(name)
        s.finish()


if __name__ == "__main__":
    main()
