# Builds the city for Story Mode (assets/models/city.glb): six districts, one a clan, round the old town.
#   blender --background --factory-startup --python tools/blender/make_city.py -- [--preview <folder>]
# Then run godot/tools/sync_assets. godot/scripts/ui/city_3d.gd shows it: each district is two meshes, D_<clan> (its
# buildings) and L_<clan> (everything that glows, so the game can put a district's lights out and bring them back);
# D_town and L_town are the middle, Water the harbour. Districts stand RADIUS from the centre, at ANGLE[clan].
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy                                  # noqa: E402
import bmesh                                # noqa: E402
from mathutils import Matrix, Vector        # noqa: E402

RADIUS = 7.6
ORDER = ["arsonists", "militia", "wildcard", "pirates", "underworld", "nebula"]
GLOW = {"arsonists": (1.0, 0.27, 0.03), "militia": (0.45, 1.0, 0.08), "wildcard": (1.0, 0.68, 0.1), "pirates": (0.06, 0.9, 0.75),
        "underworld": (0.6, 0.14, 1.0), "nebula": (0.42, 0.34, 1.0), "town": (1.0, 0.24, 0.6)}
BODY = {"arsonists": (0.075, 0.045, 0.04), "militia": (0.05, 0.062, 0.045), "wildcard": (0.07, 0.05, 0.035), "pirates": (0.04, 0.06, 0.068),
        "underworld": (0.052, 0.045, 0.07), "nebula": (0.05, 0.052, 0.085), "town": (0.055, 0.052, 0.07)}


def material(name, color, rough=0.7, metal=0.1, glow=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if glow:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = glow
    return m


class District:
    """Two meshes in the making: the buildings and the lights on them."""

    def __init__(self, name, place, seed):
        self.name, self.place, self.r = name, place, random.Random(seed)
        self.body, self.lit = bmesh.new(), bmesh.new()

    def box(self, x, y, w, d, h, z=0.0, turn=0.0, lit=False, taper=1.0):
        bm = self.lit if lit else self.body
        m = self.place @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(turn, 4, "Z")
        v = [bm.verts.new(m @ Vector((sx * w / 2 * k, sy * d / 2 * k, zz))) for zz, k in ((0, 1.0), (h, taper))
             for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for f in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            bm.faces.new([v[i] for i in f])

    def turned(self, x, y, profile, steps=16, z=0.0, lit=False):
        """A profile of (radius, height) turned round the vertical."""
        bm = self.lit if lit else self.body
        m = self.place @ Matrix.Translation((x, y, z))
        rings = [[bm.verts.new(m @ Vector((r * math.cos(math.tau * i / steps), r * math.sin(math.tau * i / steps), h))) for i in range(steps)]
                 if r > 1e-4 else [bm.verts.new(m @ Vector((0, 0, h)))] for r, h in profile]
        for a, b in zip(rings, rings[1:]):
            for i in range(steps):
                j = (i + 1) % steps
                f = [a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]
                f = list(dict.fromkeys(f))
                if len(f) > 2:
                    bm.faces.new(f)

    def loop(self, x, y, z, radius, thick, tilt=0.0, turn=0.0, steps=36, lit=True):
        """A ring standing up (tilt 0) or leaning, facing out of the city."""
        bm = self.lit if lit else self.body
        m = self.place @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Rotation(tilt, 4, "X")
        rings = []
        for i in range(steps):
            a = math.tau * i / steps
            rings.append([bm.verts.new(m @ Vector(((radius + thick * math.cos(b)) * math.cos(a), thick * math.sin(b), (radius + thick * math.cos(b)) * math.sin(a))))
                          for b in (0.0, math.pi / 2, math.pi, -math.pi / 2)])
        for i in range(steps):
            p, q = rings[i], rings[(i + 1) % steps]
            for k in range(4):
                bm.faces.new((p[k], q[k], q[(k + 1) % 4], p[(k + 1) % 4]))

    def windows(self, x, y, w, d, h, turn=0.0, share=0.4, z=0.0, size=0.075, gap=0.17):
        """Rows of small lit windows on all four sides of a box."""
        for side in range(4):
            across, out = (w, d) if side % 2 == 0 else (d, w)
            m = self.place @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(turn + side * math.pi / 2, 4, "Z")
            cols, rows = int((across - 0.08) / gap), int((h - 0.16) / (gap * 1.15))
            for c in range(cols):
                for r in range(rows):
                    if self.r.random() > share:
                        continue
                    cx, cz = (c - (cols - 1) / 2) * gap, 0.16 + r * gap * 1.15
                    s = size / 2
                    v = [self.lit.verts.new(m @ Vector((cx + a * s, -out / 2 - 0.006, cz + b * s * 1.35))) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                    self.lit.faces.new(v)

    def tower(self, x, y, w, d, h, turn=0.0, share=0.4, crown=False):
        self.box(x, y, w, d, h, turn=turn)
        self.windows(x, y, w, d, h, turn, share)
        if h > 1.4 and self.r.random() < 0.7:      # a plant room or a setback on the roof
            self.box(x, y, w * 0.55, d * 0.55, 0.25, z=h, turn=turn)
        if crown:                                  # a neon line round the roof
            for sx, sy, ww, dd in ((0, -d / 2, w, 0.03), (0, d / 2, w, 0.03), (-w / 2, 0, 0.03, d), (w / 2, 0, 0.03, d)):
                c, s = math.cos(turn), math.sin(turn)
                self.box(x + sx * c - sy * s, y + sx * s + sy * c, ww + 0.03, dd + 0.03, 0.035, z=h, turn=turn, lit=True)

    def blocks(self, spots, low, high, share=0.35, crowns=0.2):
        """Ordinary city blocks at (x, y) spots."""
        for x, y in spots:
            h = self.r.uniform(low, high)
            self.tower(x + self.r.uniform(-0.1, 0.1), y + self.r.uniform(-0.1, 0.1), self.r.uniform(0.5, 0.8), self.r.uniform(0.5, 0.8), h,
                       turn=self.r.choice((0, 0, 0.12, -0.12)), share=share, crown=self.r.random() < crowns)

    def lamps(self, points, h=0.32):
        for x, y in points:
            self.box(x, y, 0.025, 0.025, h)
            self.box(x, y, 0.07, 0.07, 0.05, z=h, lit=True)

    def finish(self):
        out = []
        for bm, name, mat in ((self.body, "D_", material("Body_" + self.name, BODY[self.name])),
                              (self.lit, "L_", material("Lit_" + self.name, GLOW[self.name], 0.5, 0.0, 1.0))):
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            me = bpy.data.meshes.new(name + self.name)
            bm.to_mesh(me)
            me.materials.append(mat)
            ob = bpy.data.objects.new(name + self.name, me)
            bpy.context.collection.objects.link(ob)
            out.append(ob)
        return out


def ringed(r0, r1, n, seed, keep=lambda x, y: True):
    """Loose spots for buildings between two distances from a district's middle."""
    rng, out = random.Random(seed), []
    while len(out) < n:
        a, r = rng.uniform(0, math.tau), math.sqrt(rng.uniform(r0 * r0, r1 * r1))
        p = (r * math.cos(a), r * math.sin(a))
        if keep(*p) and all(math.dist(p, q) > 0.92 for q in out):
            out.append(p)
        rng.random()
        if rng.random() < 0.002:
            break
    return out


# In every district x runs round the city, y out of it (the front, seen from outside, is +y).

def arsonists(d):
    d.turned(0, 0.5, [(2.5, 0), (1.9, 0.5), (1.25, 1.15), (0.85, 1.7), (0.7, 1.72), (0.6, 1.45)], 14)      # the caldera
    d.turned(0, 0.5, [(0.62, 1.5), (0.0, 1.52)], 14, lit=True)
    for k, (a, n) in enumerate(((1.2, 9), (2.1, 8), (-0.2, 7))):                                            # lava running down
        for i in range(n):
            r = 0.86 + i * 0.17
            d.box(r * math.cos(a + 0.05 * math.sin(i * 1.7)), 0.5 + r * math.sin(a + 0.05 * math.sin(i * 1.7)), 0.12, 0.2, 0.06,
                  z=max(0.02, 1.66 - (r - 0.85) * 1.02), turn=a, lit=True)
    d.blocks(ringed(2.5, 3.3, 9, 11, lambda x, y: y < 1.2), 0.5, 1.2, 0.3, 0.1)
    for x, y in ((-2.0, -1.7), (-1.5, -1.95), (2.0, -1.6)):                                                 # chimneys, burning
        d.turned(x, y, [(0.2, 0), (0.13, 1.9), (0.16, 1.95), (0.16, 2.05), (0.0, 2.05)], 10)
        d.turned(x, y, [(0.12, 2.06), (0.16, 2.2), (0.08, 2.42), (0.0, 2.6)], 6, lit=True)


def militia(d):
    for i in range(8):                                                                                      # the wall
        a = math.tau * i / 8 + math.pi / 8
        x, y = 2.5 * math.cos(a), 2.5 * math.sin(a)
        d.box(x, y, 0.16, 2.0, 0.55, turn=a)
        a2 = a + math.pi / 8
        tx, ty = 2.7 * math.cos(a2), 2.7 * math.sin(a2)
        d.box(tx, ty, 0.42, 0.42, 1.15, turn=a2, taper=0.8)                                                 # watchtowers
        d.box(tx, ty, 0.52, 0.52, 0.22, z=1.15, turn=a2)
        d.box(tx + 0.2 * math.cos(a2), ty + 0.2 * math.sin(a2), 0.2, 0.3, 0.12, z=1.2, turn=a2, lit=True)   # floodlights
    for i in range(3):
        for j in (-1, 1):
            d.box(j * 0.95, -1.1 + i * 0.85, 1.1, 0.5, 0.42)                                                # barracks
            d.windows(j * 0.95, -1.1 + i * 0.85, 1.1, 0.5, 0.42, share=0.8)
    d.tower(0, 0.3, 0.6, 0.6, 1.9, share=0.5, crown=True)                                                   # command, and its flag mast
    d.box(0, 0.3, 0.05, 0.05, 1.0, z=2.1)
    d.box(0.26, 0.3, 0.5, 0.03, 0.3, z=2.75, lit=True)
    for x in (-0.5, 0.1, 0.7):                                                                              # tanks
        d.box(x, 1.75, 0.3, 0.45, 0.16)
        d.box(x, 1.72, 0.2, 0.22, 0.12, z=0.16)
        d.box(x, 2.0, 0.05, 0.4, 0.05, z=0.2)


def wildcard(d):
    for x, y, h in ((-1.2, -0.7, 3.0), (1.25, -0.8, 3.4), (0.0, -1.4, 4.1), (-2.1, 0.3, 2.0), (2.15, 0.2, 2.3)):
        d.tower(x, y, 0.8, 0.7, h, share=0.62, crown=True)
        for k in (-1, 1):
            d.box(x + k * 0.41, y + 0.36, 0.035, 0.035, h, lit=True)                                        # neon up the corners
    d.box(0, 0.75, 2.3, 1.2, 0.7)                                                                           # the casino
    d.windows(0, 0.75, 2.3, 1.2, 0.7, share=0.8)
    d.turned(0, 0.75, [(0.72, 0.7), (0.7, 0.95), (0.5, 1.25), (0.18, 1.42), (0.0, 1.46)], 18)
    d.loop(0, 1.42, 1.25, 0.62, 0.045)                                                                      # the wheel over the door
    d.loop(0, 1.42, 1.25, 0.38, 0.03)
    for i in range(8):
        a = math.tau * i / 8
        d.box(0.5 * math.cos(a), 1.42, 0.06, 0.05, 0.06, z=1.22 + 0.5 * math.sin(a), lit=True)
    for i in range(9):                                                                                      # the strip
        d.box(-1.6 + i * 0.4, 1.95, 0.12, 0.05, 0.12 + 0.1 * (i % 2), z=0.05, lit=True)
    d.blocks(ringed(2.4, 3.2, 6, 5, lambda x, y: y < 0.4), 0.8, 1.8, 0.5, 0.6)


def pirates(d):
    d.blocks(ringed(1.6, 3.3, 9, 21, lambda x, y: y < -0.8), 0.4, 1.1, 0.4, 0.1)
    for x in (-1.7, 0.0, 1.7):                                                                              # piers
        d.box(x, 1.1, 0.35, 2.8, 0.1, z=0.05)
        d.lamps([(x + 0.13, 0.2 + i * 0.75) for i in range(4)], 0.3)
    for x, y, s, t in ((-0.85, 1.35, 1.0, 0.05), (0.9, 1.7, 1.25, -0.08), (2.65, 1.0, 0.8, 0.12)):         # ships
        c, sn = math.cos(t), math.sin(t)
        for k, (yy, w, l, z, h) in enumerate(((0, 0.42, 1.3, 0.0, 0.22), (-0.5, 0.38, 0.34, 0.22, 0.2), (0.62, 0.26, 0.3, 0.16, 0.14))):
            d.box(x - yy * s * sn, y + yy * s * c, w * s, l * s, h * s, z=z * s, turn=t)
        for yy, h in ((-0.15, 1.3), (0.35, 1.05)):
            px, py = x - yy * s * sn, y + yy * s * c
            d.box(px, py, 0.035, 0.035, h * s, z=0.2 * s)
            for z, w in ((0.45, 0.62), (0.85, 0.46)):
                if z < h - 0.1:
                    d.box(px, py, w * s, 0.03, 0.3 * s, z=z * s, turn=t)                                    # sails
        d.box(x + 0.58 * s * sn, y - 0.58 * s * c, 0.09, 0.09, 0.1, z=0.48 * s, lit=True)                   # a stern lantern
    d.turned(-2.75, 1.7, [(0.6, 0), (0.45, 0.2), (0.3, 0.25), (0.19, 1.75), (0.3, 1.78), (0.3, 1.84), (0.0, 1.84)], 12)   # the lighthouse
    d.turned(-2.75, 1.7, [(0.17, 1.85), (0.17, 2.08), (0.0, 2.08)], 10, lit=True)
    d.turned(-2.75, 1.7, [(0.25, 2.09), (0.0, 2.32)], 10)
    for x in (-0.6, 2.2):                                                                                   # cranes
        d.box(x, -0.4, 0.12, 0.12, 1.5)
        d.box(x, 0.05, 0.08, 1.4, 0.08, z=1.45)
        d.box(x, 0.7, 0.07, 0.07, 0.07, z=1.36, lit=True)


def underworld(d):
    d.turned(0, 0.1, [(2.9, 0), (2.4, 0.3), (1.5, 0.62), (0.0, 0.72)], 18)                                  # the hill
    up = lambda x, y: max(0.0, 0.72 - 0.115 * (x * x + (y - 0.1) ** 2))                                     # noqa: E731
    d.box(0, -0.5, 0.75, 1.15, 0.85, z=0.6)                                                                 # the church
    d.box(0, 0.25, 0.42, 0.42, 1.35, z=0.6)
    d.box(0, 0.25, 0.46, 0.46, 1.15, z=1.95, taper=0.02)
    d.loop(0, 0.47, 1.6, 0.11, 0.022)
    d.box(0, 0.47, 0.13, 0.02, 0.26, z=0.72, lit=True)
    d.windows(0, -0.5, 0.75, 1.15, 0.85, share=0.5, z=0.6, size=0.06, gap=0.26)
    r = d.r
    for _ in range(80):                                                                                     # graves, a candle on some
        a, q = r.uniform(0, math.tau), r.uniform(0.95, 2.75)
        x, y = q * math.cos(a), 0.1 + q * math.sin(a)
        if abs(x) < 0.5 and y < 0.7:
            continue
        z = up(x, y) - 0.03
        d.box(x, y, 0.13, 0.05, r.uniform(0.16, 0.3), z=z, turn=r.uniform(-0.3, 0.3))
        if r.random() < 0.5:
            d.box(x + 0.02, y + 0.1, 0.04, 0.04, 0.07, z=z + 0.02, lit=True)
    for x, y in ((-1.75, 0.9), (1.7, 1.1), (1.9, -1.0)):                                                    # crypts
        z = up(x, y) - 0.05
        d.box(x, y, 0.55, 0.55, 0.4, z=z)
        d.box(x, y, 0.66, 0.66, 0.24, z=z + 0.4, taper=0.1)
        d.box(x, y + 0.28, 0.14, 0.02, 0.26, z=z + 0.03, lit=True)
    d.blocks(ringed(2.9, 3.4, 5, 8, lambda x, y: y < -1.0), 0.5, 1.2, 0.25, 0.0)


def nebula(d):
    d.turned(0, 0.3, [(2.3, 0), (1.9, 0.45), (1.3, 0.8), (0.0, 0.85)], 16)                                  # a rise, and on it the Observatory
    d.turned(0, 0.3, [(1.0, 0.8), (1.0, 1.35), (1.06, 1.36), (1.06, 1.44), (0.95, 1.45), (0.88, 1.8), (0.66, 2.13), (0.35, 2.33), (0.0, 2.4)], 24)
    d.turned(0, 0.3, [(1.075, 1.37), (1.075, 1.43)], 24, lit=True)
    d.box(0, 1.0, 0.2, 0.5, 0.75, z=1.5, lit=True, taper=0.7)                                               # the open slit
    d.box(0, 1.25, 0.16, 0.9, 0.16, z=2.1, turn=0.0)
    for r, tilt in ((1.75, 1.15), (2.05, 1.9)):                                                             # rings hanging over it
        d.loop(0, 0.3, 2.2, r, 0.028, tilt=tilt, steps=48)
    for i in range(12):
        a = math.tau * i / 12
        d.box(1.03 * math.cos(a), 0.3 + 1.03 * math.sin(a), 0.03, 0.12, 0.28, z=0.95, turn=a, lit=True)
    for x, y in ((-2.35, -0.6), (2.35, -0.4), (-1.9, 1.75), (2.0, 1.7)):                                    # dishes
        d.box(x, y, 0.1, 0.1, 0.8)
        d.turned(x, y, [(0.0, 0.82), (0.28, 0.9), (0.42, 1.08), (0.4, 1.08), (0.0, 0.88)], 14)
        d.box(x, y, 0.05, 0.05, 0.05, z=1.12, lit=True)
    d.blocks(ringed(2.5, 3.3, 7, 31, lambda x, y: y < -0.6), 0.9, 2.0, 0.45, 0.5)


def town(d):
    keep = lambda x, y: math.hypot(x, y) > 1.1                                                              # noqa: E731
    d.blocks(ringed(1.2, 3.9, 34, 3, keep), 0.9, 2.6, 0.42, 0.3)
    d.box(0, 0, 0.75, 0.75, 3.3, taper=0.86)                                                                # the clock tower, stopped at 11:11
    d.box(0, 0, 0.9, 0.9, 0.8, z=3.3)
    d.box(0, 0, 0.95, 0.95, 1.0, z=4.1, taper=0.04)
    for i in range(4):
        a = i * math.pi / 2
        m = lambda x, z, o=0.47: (x * math.cos(a) + o * math.sin(a), x * math.sin(a) - o * math.cos(a), z)  # noqa: E731
        x, y, z = m(0, 3.7)
        d.loop(x, y, z, 0.3, 0.02, turn=a)
        for ang, l in ((math.radians(66), 0.26), (math.radians(335.5), 0.18)):                              # the hands
            for k in range(6):
                q = l * k / 5
                x, y, z = m(q * math.sin(ang), 3.69 + q * math.cos(ang))
                d.box(x, y, 0.035, 0.035, 0.035, z=z, turn=a, lit=True)
    d.lamps([(4.35 * math.cos(math.tau * i / 30), 4.35 * math.sin(math.tau * i / 30)) for i in range(30)])
    for i in range(6):                                                                                      # streets out between the districts
        a = math.tau * (i + 0.5) / 6
        d.lamps([(r * math.cos(a + k), r * math.sin(a + k)) for r in (5.2, 6.1, 7.0, 7.9, 8.8, 9.7, 10.6) for k in (-0.03, 0.03)])


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    models = [(town, "town", Matrix.Identity(4))]
    for i, name in enumerate(ORDER):       # (a district's +y points out of the city)
        a = math.tau * i / 6
        models.append((globals()[name], name, Matrix.Rotation(-a, 4, "Z") @ Matrix.Translation((0, RADIUS, 0))))
    for k, (fn, name, place) in enumerate(models):
        d = District(name, place, 100 + k)
        fn(d)
        d.finish()
    # The ground: a round slab, with a bite out of it for the harbour (the pirates' district, a = 180 degrees: -Y)
    bm = bmesh.new()
    steps, rim = 72, []
    for i in range(steps):
        a = math.tau * i / steps
        x, y = 11.6 * math.cos(a), 11.6 * math.sin(a)
        rim.append((x, max(y, -7.75) if abs(x) < 3.9 or y > -7.75 else y))
    top = [bm.verts.new((x, y, 0.0)) for x, y in rim]
    low = [bm.verts.new((x * 0.97, y * 0.97, -0.6)) for x, y in rim]
    bm.faces.new(top)
    for i in range(steps):
        bm.faces.new((top[i], low[i], low[(i + 1) % steps], top[(i + 1) % steps]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("Ground")
    bm.to_mesh(me)
    me.materials.append(material("Ground", (0.018, 0.018, 0.026), 0.62, 0.2))
    bpy.context.collection.objects.link(bpy.data.objects.new("Ground", me))
    bpy.ops.mesh.primitive_circle_add(vertices=64, radius=400, fill_type="NGON", location=(0, 0, -0.12))
    water = bpy.context.object
    water.name = water.data.name = "Water"
    water.data.materials.append(material("Water", (0.006, 0.02, 0.03), 0.3, 0.4))
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "models", "city.glb")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=True, export_texcoords=False, export_yup=True)
    print("city.glb: %d triangles, %d KB" % (tris, os.path.getsize(out) // 1024))


if __name__ == "__main__":
    main()
