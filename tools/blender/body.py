# The people of Story Mode's cutscenes: their bodies. A CC0 anatomy (tools/blender/base/human.blend: Blender's Human
# Base Meshes by Dan Ulrich, Paul Kotelevets and Tonatiuh de San Julian) is given a build and a face, a skeleton to
# move by, and skin. wardrobe.py dresses it, make_cast.py says who wears what.
# Metres, feet on the floor, facing -Y; .L is the person's left (+X).
import math
import os
import random

import bpy
import bmesh
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

import sculpt

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "base", "human.blend")
FEMALE_DROP = 0.038          # how much lower a woman's face sits on the base mesh

# Where the joints are on the male base (left side), from its skeleton
JOINTS = {"hips": (0, -0.0, 0.98), "spine": (0, 0.0, 1.10), "chest": (0, 0.01, 1.24), "neck": (0, -0.01, 1.46), "head": (0, -0.03, 1.535), "top": (0, -0.04, 1.69),
          "jaw": (0, -0.055, 1.525), "chin": (0, -0.14, 1.465), "shoulder": (0.03, -0.02, 1.415), "arm": (0.183, 0.0, 1.418), "elbow": (0.332, 0.011, 1.163),
          "hand": (0.414, -0.052, 0.95), "thigh": (0.092, -0.012, 0.925), "knee": (0.112, -0.022, 0.5), "foot": (0.124, 0.0, 0.083), "toe": (0.14, -0.13, 0.02)}
FINGERS = {"thumb": ((0.417, -0.091, 0.925), (0.419, -0.13, 0.905), (0.415, -0.172, 0.875)),
           "index": ((0.447, -0.111, 0.86), (0.439, -0.124, 0.827), (0.43, -0.139, 0.79)),
           "middle": ((0.447, -0.087, 0.854), (0.44, -0.099, 0.815), (0.432, -0.112, 0.773)),
           "ring": ((0.446, -0.066, 0.854), (0.441, -0.069, 0.815), (0.432, -0.077, 0.773)),
           "little": ((0.436, -0.049, 0.855), (0.428, -0.045, 0.827), (0.421, -0.047, 0.792))}


def bump(d, r):
    """1 in the middle of a brush of radius r, smoothly 0 at its edge."""
    x = max(0.0, 1.0 - d / r)
    return x * x * (3 - 2 * x)


def ramp(x, points):
    """A line through (x, y) points."""
    if x <= points[0][0]:
        return points[0][1]
    for (a, va), (b, vb) in zip(points, points[1:]):
        if x <= b:
            return va + (vb - va) * (x - a) / (b - a)
    return points[-1][1]


def smooth(x, lo, hi):
    t = max(0.0, min(1.0, (x - lo) / (hi - lo)))
    return t * t * (3 - 2 * t)


def lip_line(x):
    """The height of the line between the lips, x out from the middle (on the base mesh)."""
    return 1.5045 - 6.0 * x * x


def brow_line(x):
    """The middle of an eyebrow, and how thick it is there."""
    z = ramp(x, [(0.010, 1.5905), (0.018, 1.5935), (0.030, 1.5985), (0.040, 1.6010), (0.048, 1.5990), (0.057, 1.5935)])
    return z, ramp(x, [(0.010, 0.0030), (0.020, 0.0044), (0.036, 0.0036), (0.048, 0.0022), (0.057, 0.0008)])


def _whole(v):
    """Everything joined to a corner."""
    got, todo = {v}, [v]
    while todo:
        for e in todo.pop().link_edges:
            for w in e.verts:
                if w not in got:
                    got.add(w)
                    todo.append(w)
    return got


class Person:
    """sex: male / female. build: tall (a scale), heft (cm of flesh round the body), wide (the shoulders), belly (cm).
    face: see _face. bones: a skeleton in the clothes instead of a body."""

    def __init__(self, key, sex="male", tall=1.0, heft=0.0, wide=1.0, belly=0.0, head=1.0, face=None, bones=False, seed=1):
        self.key, self.sex, self.tall = key, sex, tall
        self.rng = random.Random(seed)
        self.drop = FEMALE_DROP if sex == "female" else 0.0
        self.parts = []          # every object, each with o["bind"]: a bone's name, or "skin" (moves as the body under it)
        self.is_bones = bones
        self.build = (heft, wide, belly, head)
        with bpy.data.libraries.load(BASE, link=False) as (src, dst):
            want = [sex, sex + "_eye_L", sex + "_eye_R"] + ([n for n in src.objects if n.startswith("bone_")] if bones else [])
            dst.objects = want
        got = {o.name.split(".")[0] if not o.name.startswith("bone_") else o.name: o for o in dst.objects}
        self.body = got[sex]
        self.eyes = {s: got[sex + "_eye_" + s] for s in "LR"}
        for o in [self.body, *self.eyes.values()]:
            bpy.context.collection.objects.link(o)
        self.j = {k: Vector(v) for k, v in JOINTS.items()}
        self.f = {k: [Vector(p) for p in v] for k, v in FINGERS.items()}
        self._fit_joints()
        self._shape(heft, wide, belly, head)
        self._face(face or {})
        self._rig()
        self._weigh()
        self.bone_objs = [o for n, o in got.items() if n.startswith("bone_")]
        for o in self.bone_objs:
            bpy.context.collection.objects.link(o)
        self._views()

    # ── Shape ────────────────────────────────────────────────────────────────

    def _fit_joints(self):
        """The joints moved to where they are inside this body: each limb's middle at that place."""
        if self.sex == "female":
            for k, q in self.j.items():
                self.j[k] = Vector((q.x * 0.95, q.y, q.z - self.drop if q.z > 1.4 else q.z * 0.973))
        co = [v.co for v in self.body.data.vertices]
        # The arm: a line through its middle from the shoulder to the fingertips
        arm = [c for c in co if c.x > 0.16 and c.z > 0.6]
        tip = max((c for c in arm if c.x > 0.3), key=lambda c: c.x - c.z).copy()
        a = self.j["arm"]
        d = (tip - a).normalized()
        line, q = [a.copy()], a.copy()
        while (q - tip).length > 0.03 and len(line) < 60:
            q = q + d * 0.02
            near = [c for c in arm if (c - q).length < 0.085 and abs((c - q).dot(d)) < 0.012]
            if len(near) > 6 and len(line) > 3:
                m = sum(near, Vector()) / len(near)
                q = q.lerp(m, 0.6)
            line.append(q.copy())
            back = line[max(0, len(line) - 6)]
            d = ((q - back).normalized() * 0.7 + (tip - q).normalized() * 0.3).normalized()
        far = [0.0]
        for u, w in zip(line, line[1:]):
            far.append(far[-1] + (w - u).length)

        def along(share):
            s = share * far[-1]
            k = next(i for i in range(1, len(far)) if far[i] >= s - 1e-6)
            return line[k - 1].lerp(line[k], (s - far[k - 1]) / max(1e-6, far[k] - far[k - 1]))
        base = {k: Vector(v) for k, v in JOINTS.items()}
        old_tip = Vector((0.43, -0.115, 0.765))
        up, low, hand = (base["elbow"] - base["arm"]).length, (base["hand"] - base["elbow"]).length, (old_tip - base["hand"]).length
        self.j["elbow"], self.j["hand"] = along(up / (up + low + hand)), along((up + low) / (up + low + hand))
        # The shoulder: in the middle of its muscle, not up on the skin (it turns there, and sleeves are hung round it)
        me = self.body.data
        skin = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
        for _ in range(3):
            top = skin.ray_cast(Vector((a.x, a.y, a.z + 0.3)), Vector((0, 0, -1)), 0.6)
            if top[0]:
                a.z = top[0].z - 0.048
            out = skin.ray_cast(Vector((a.x + 0.3, a.y, a.z)), Vector((-1, 0, 0)), 0.6)
            if out[0]:
                a.x = out[0].x - 0.052
        # The leg: its middle at the knee and the ankle
        for k, r in (("knee", 0.02), ("foot", 0.02)):
            z = self.j[k].z + (0.02 if k == "foot" else 0)
            ring = [c for c in co if 0.0 < c.x < 0.27 and abs(c.z - z) < r and (c.y > -0.1 or k == "knee")]
            m = sum(ring, Vector()) / len(ring)
            self.j[k] = Vector((m.x, m.y + (0.0 if k == "knee" else -0.005), self.j[k].z))
        toe = min((c for c in co if c.x > 0 and c.z < 0.06), key=lambda c: c.y)
        self.j["toe"] = Vector((toe.x * 0.5 + self.j["foot"].x * 0.5, toe.y + 0.06, 0.02))
        # The fingers: the skeleton's, turned and stretched to this hand, then each joint in the middle of its finger
        turn = (old_tip - base["hand"]).rotation_difference(tip - self.j["hand"])
        k = (tip - self.j["hand"]).length / hand
        self.f = {n: [self.j["hand"] + turn @ ((q - base["hand"]) * k) for q in v] for n, v in self.f.items()}
        fingers = [c for c in arm if (c - self.j["hand"]).length < 0.26]
        for n, v in self.f.items():
            for i, q in enumerate(v):
                near = [c for c in fingers if (c - q).length < 0.0125]
                if len(near) > 5:
                    v[i] = q.lerp(sum(near, Vector()) / len(near), 0.7)

    def _move(self, fn):
        """fn(point) -> new point, on the body, the eyes and the joints alike."""
        for o in [self.body]:
            for v in o.data.vertices:
                v.co = fn(v.co)
        for s, o in self.eyes.items():     # (an eye stays round: it moves with its middle)
            mid = sum((v.co for v in o.data.vertices), Vector()) / len(o.data.vertices)
            to = fn(mid)
            for v in o.data.vertices:
                v.co += to - mid
        self.j = {k: fn(p) for k, p in self.j.items()}
        self.f = {k: [fn(p) for p in v] for k, v in self.f.items()}

    def _shape(self, heft, wide, belly, head):
        me = self.body.data
        limb = self.j
        n = [v.normal.copy() for v in me.vertices]
        neck, hand = limb["neck"].z, limb["hand"].z
        if heft or belly:
            for i, v in enumerate(me.vertices):
                c = v.co
                k = 1.0 - smooth(c.z, neck - 0.01, neck + 0.055)             # (not the skull)
                k *= smooth(c.z, 0.06, 0.14)
                hx = abs(c.x) - (limb["hand"].x - 0.02)
                if hx > 0 and c.z < hand + 0.03:                             # (the hands: a third)
                    k *= 0.3
                out = Vector((n[i].x, n[i].y, n[i].z * 0.3)) * heft * 0.01 * k
                b = bump((Vector((c.x * 0.9, (c.y + 0.11) * 0.7, c.z - 1.08))).length, 0.24) * smooth(-c.y, -0.05, 0.05)
                if abs(c.x) < 0.24:
                    out += Vector((c.x * 0.6, -0.9, -0.15)) * belly * 0.01 * b
                v.co = c + out

        def fn(p):
            q = p.copy()
            up = smooth(p.z, 1.15, 1.36) * (1.0 - smooth(p.z, neck + 0.0, neck + 0.07))
            arm = smooth(abs(p.x), 0.1, 0.2)
            if p.z > 0.7:
                q.x = p.x + math.copysign(min(abs(p.x), limb["arm"].x) * (wide - 1.0), p.x) * max(up, arm * (p.z > 0.72) * smooth(abs(p.x), 0.16, 0.24))
            k = smooth(p.z, neck + 0.01, neck + 0.07)
            if k and head != 1.0:
                at = Vector((0, -0.03, neck + 0.03))
                q = q.lerp(at + (q - at) * head, k)
            return q * self.tall
        self.headsize = head * self.tall
        self._move(fn)

    def at(self, x, y, z):
        """A place on the male base's face, on this person's."""
        neck = (1.46 - self.drop)
        p = Vector((x, y, z - self.drop))
        a = Vector((0, -0.03, neck + 0.03))
        return (a + (p - a) * self.build[3]) * self.tall

    def _face(self, f):
        """What makes a face someone's: each number is roughly centimetres, or a share from 0 to 1."""
        me = self.body.data
        T = self.headsize
        face = [v for v in me.vertices if v.co.z > self.at(0, 0, 1.42).z]

        def brush(p, r, d, squash=(1, 1, 1)):
            for s in ((1, -1) if abs(p[0]) > 1e-4 else (1,)):
                c = self.at(p[0] * s, p[1], p[2])
                for v in face:
                    e = v.co - c
                    k = bump(Vector((e.x * squash[0], e.y * squash[1], e.z * squash[2])).length, r * T)
                    if k:
                        v.co += Vector((d[0] * s, d[1], d[2])) * k * T
        g = f.get
        if g("jaw"):
            brush((0.055, -0.07, 1.49), 0.05, (0.01 * g("jaw"), 0, 0))
        if g("chin"):
            brush((0, -0.14, 1.462), 0.04, (0, -0.01 * g("chin"), -0.006 * g("chin")))
        if g("gaunt"):
            brush((0.05, -0.105, 1.518), 0.036, (-0.0085 * g("gaunt"), 0.007 * g("gaunt"), 0))
            brush((0.055, -0.11, 1.556), 0.026, (0.003 * g("gaunt"), -0.004 * g("gaunt"), 0))
            brush((0.07, -0.085, 1.60), 0.03, (-0.006 * g("gaunt"), 0, 0))
            brush((0.033, -0.13, 1.575), 0.02, (0, 0.003 * g("gaunt"), 0))
        if g("fat"):
            brush((0.052, -0.1, 1.51), 0.05, (0.012 * g("fat"), -0.006 * g("fat"), -0.002))
            brush((0, -0.09, 1.45), 0.06, (0, -0.02 * g("fat"), -0.008 * g("fat")))
            brush((0.05, -0.04, 1.45), 0.06, (0.012 * g("fat"), -0.004, 0))
        if g("nose"):
            brush((0, -0.16, 1.55), 0.022, (0, -0.007 * g("nose"), -0.002 * g("nose")))
            brush((0.012, -0.145, 1.542), 0.016, (0.004 * g("nose"), 0, 0))
        if g("hook"):
            brush((0, -0.15, 1.566), 0.016, (0, -0.007 * g("hook"), 0))
            brush((0, -0.165, 1.542), 0.015, (0, 0.001, -0.005 * g("hook")))
        if g("broken"):
            brush((0.0, -0.15, 1.565), 0.018, (0.005 * g("broken"), -0.002, 0))
        if g("brow"):
            brush((0.028, -0.14, 1.597), 0.026, (0, -0.0065 * g("brow"), -0.003 * g("brow")), (0.7, 1, 1))
        if g("lips"):
            brush((0.012, -0.153, 1.498), 0.016, (0, -0.0035 * g("lips"), -0.0012 * g("lips")))
            brush((0.012, -0.153, 1.509), 0.014, (0, -0.003 * g("lips"), 0.001 * g("lips")))
        if g("ears"):
            brush((0.082, -0.03, 1.565), 0.045, (0.008 * g("ears"), 0.0, 0.006 * g("ears")))
        if g("points"):
            brush((0.088, -0.015, 1.598), 0.022, (0.006, 0.012 * g("points"), 0.028 * g("points")))
        if g("sharp"):          # high cheekbones, a narrow chin
            brush((0.058, -0.105, 1.55), 0.028, (0.004 * g("sharp"), -0.004 * g("sharp"), 0.002))
            brush((0.045, -0.1, 1.48), 0.045, (-0.009 * g("sharp"), 0, 0))
        if g("skull"):          # taller
            brush((0, -0.04, 1.68), 0.1, (0, 0.004 * g("skull"), 0.018 * g("skull")))
        if g("frown"):          # the set of the brow, and the mouth
            brush((0.016, -0.14, 1.594), 0.02, (-0.0015 * g("frown"), -0.001, -0.005 * g("frown")))
            brush((0.045, -0.13, 1.6), 0.02, (0, 0, 0.0022 * g("frown")))
            brush((0.026, -0.14, 1.502), 0.014, (0, 0, -0.0032 * g("frown")))
        if g("smirk"):
            brush((0.027, -0.14, 1.504), 0.015, (0.0015, 0.001, 0.0042 * g("smirk")))
        if g("eyes"):           # wider open
            brush((0.033, -0.13, 1.581), 0.011, (0, 0, 0.0022 * g("eyes")))
        if g("age"):            # what's left when the flesh goes: folds from the nose, bags, jowls
            a = g("age")
            for i in range(7):
                t = i / 6
                brush((0.018 + 0.017 * t, -0.142 + 0.012 * t, 1.545 - 0.045 * t), 0.0085, (-0.0005, 0.0032 * a, 0))
                brush((0.028 + 0.017 * t, -0.137 + 0.012 * t, 1.541 - 0.045 * t), 0.013, (0.0006, -0.0022 * a, -0.001))
                x = 0.02 + 0.03 * t
                brush((x, -0.135 + 0.35 * (x - 0.033) ** 2 * 60, 1.557 + 3 * (x - 0.035) ** 2), 0.0065, (0, 0.0022 * a, 0))
            brush((0.045, -0.1, 1.475), 0.028, (0.003 * a, -0.002 * a, -0.006 * a))
        self.look = f
        me.update()

    # ── Skeleton ─────────────────────────────────────────────────────────────

    def _rig(self):
        arm = bpy.data.armatures.new("Rig")
        rig = self.rig = bpy.data.objects.new("Rig", arm)
        bpy.context.collection.objects.link(rig)
        sculpt.use(rig)
        bpy.ops.object.mode_set(mode="EDIT")
        j = self.j
        eb = arm.edit_bones

        def bone(name, a, b, parent=None):
            e = eb.new(name)
            e.head, e.tail = a, b
            e.roll = 0.0
            if parent:
                e.parent = eb[parent]
        up = Vector((0, 0, 0.05))
        bone("root", Vector((0, 0, 0)), Vector((0, 0, 0.2)))
        bone("hips", j["hips"], j["spine"], "root")
        bone("spine", j["spine"], j["chest"], "hips")
        bone("chest", j["chest"], j["neck"], "spine")
        bone("neck", j["neck"], j["head"], "chest")
        bone("head", j["head"], j["top"], "neck")
        bone("jaw", j["jaw"], j["chin"], "head")
        for s, m in (("L", 1), ("R", -1)):
            f = lambda p: Vector((p.x * m, p.y, p.z))     # noqa: E731
            mid = sum((v.co for v in self.eyes[s].data.vertices), Vector()) / len(self.eyes[s].data.vertices)
            j["eye" + s] = mid
            bone("eye." + s, mid, mid + Vector((0, -0.03, 0)), "head")
            bone("shoulder." + s, f(j["shoulder"]), f(j["arm"]), "chest")
            bone("arm." + s, f(j["arm"]), f(j["elbow"]), "shoulder." + s)
            bone("forearm." + s, f(j["elbow"]), f(j["hand"]), "arm." + s)
            bone("hand." + s, f(j["hand"]), f(self.f["middle"][0]), "forearm." + s)
            for n, (a, b, c) in self.f.items():
                bone("%s1.%s" % (n, s), f(a), f(b), "hand." + s)
                bone("%s2.%s" % (n, s), f(b), f(c), "%s1.%s" % (n, s))
            bone("thigh." + s, f(j["thigh"]), f(j["knee"]), "hips")
            bone("shin." + s, f(j["knee"]), f(j["foot"]), "thigh." + s)
            bone("foot." + s, f(j["foot"]), f(j["toe"]), "shin." + s)
        bpy.ops.object.mode_set(mode="OBJECT")
        self.names = [b.name for b in arm.bones]

    def _weigh(self):
        """How much each bone moves each point: near a joint, both share it."""
        me = self.body.data
        for b in ("root", "jaw", "eye.L", "eye.R"):
            self.rig.data.bones[b].use_deform = False
        bpy.ops.object.select_all(action="DESELECT")
        self.body.select_set(True)
        self.rig.select_set(True)
        bpy.context.view_layer.objects.active = self.rig
        # (worked out ten times the size: Blender's heat weighting gives up on bones as short as a finger's)
        for o in (self.body, self.rig):
            o.data.transform(Matrix.Scale(10, 4))
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        for o in (self.body, self.rig):
            o.data.transform(Matrix.Scale(0.1, 4))
        for b in self.rig.data.bones:
            b.use_deform = True
        names = {g.index: g.name for g in self.body.vertex_groups}
        self.w = []
        for v in me.vertices:
            got = {names[g.group]: g.weight for g in v.groups if g.weight > 0.01}
            self.w.append(got or self._near(v.co))
        # (a bone it still gave nothing takes its share from the ones about it)
        used = {b for w in self.w for b in w}
        for b in [b.name for b in self.rig.data.bones if b.name not in used and b.name not in ("root", "jaw", "eye.L", "eye.R")]:
            print("no weight:", self.key, b)
        # The jaw: everything under the line of the lips, back to the hinge
        T = self.headsize
        lip = self.at(0, -0.15, 1.5045)
        hinge = self.at(0, -0.055, 1.525)
        for i, v in enumerate(me.vertices):
            c = v.co
            if c.z > hinge.z + 0.03 * T or c.z < self.at(0, 0, 1.4).z or c.y > hinge.y + 0.02 * T:
                continue
            f = (hinge.y - c.y) / (hinge.y - lip.y)          # 0 at the hinge, 1 at the lips
            line = hinge.z + (lip.z - hinge.z) * max(0.0, min(1.0, f)) - 0.004 * T * smooth(abs(c.x), 0.0, 0.022 * T) * smooth(f, 0.7, 1.0)
            soft = 0.002 + 0.022 * smooth(abs(c.x) / T, 0.016, 0.034) + 0.02 * (1 - smooth(f, 0.3, 0.7))
            k = smooth(line - c.z, -soft * T * 0.5, soft * T * 0.5) * smooth(f, 0.0, 0.35)
            k *= smooth(c.z, self.at(0, 0, 1.425).z, self.at(0, 0, 1.462).z) if c.y > self.at(0, -0.1, 1).y else smooth(c.z, self.at(0, 0, 1.435).z, self.at(0, 0, 1.455).z)
            # (the lips part in an almond: the lower one drops in its middle, hardly at the corners)
            q = self.unat(c)
            near = bump(abs(q.z - lip_line(min(abs(q.x), 0.03))), 0.024) * (q.y < -0.1)
            k *= 1.0 - 0.72 * near * smooth(abs(q.x), 0.006, 0.027)
            if k > 0.01:
                w = self.w[i]
                for b in w:
                    w[b] *= 1.0 - k
                w["jaw"] = k

    def _near(self, p):
        """The two bones nearest a point the heat never reached."""
        got = []
        for b in self.rig.data.bones:
            if b.name in ("root", "jaw", "eye.L", "eye.R"):
                continue
            a, d = b.head_local, b.tail_local - b.head_local
            t = max(0.0, min(1.0, (p - a).dot(d) / max(1e-9, d.length_squared)))
            got.append(((p - a - d * t).length, b.name))
        got = sorted(got)[:2]
        s = [1.0 / (d + 0.002) ** 4 for d, _ in got]
        return {b: k / sum(s) for k, (_, b) in zip(s, got)}

    def _views(self):
        """The body cut into the shapes clothes are fitted to: the trunk (with legs, no arms or head), and each arm."""
        me = self.body.data
        me.update()
        self.tree = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
        self.kd = KDTree(len(me.vertices))
        for i, v in enumerate(me.vertices):
            self.kd.insert(v.co, i)
        self.kd.balance()
        arms = [sum(w for b, w in ws.items() if b.split(".")[0] in ("arm", "forearm", "hand") or b[:-3] in FINGERS or b.split("1.")[0].split("2.")[0] in FINGERS) for ws in self.w]
        ax = self.j["arm"].x

        def part(keep):
            bm = bmesh.new()
            bm.from_mesh(me)
            bm.verts.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if not keep(v.index, v.co)], context="VERTS")
            bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary])
            t = BVHTree.FromBMesh(bm)
            bm.free()
            return t
        self.trunk = part(lambda i, c: not (arms[i] > 0.5 and abs(c.x) > ax - 0.01) and c.z < self.j["head"].z + 0.03)
        self.arm = {s: part(lambda i, c, m=m: arms[i] > 0.12 and c.x * m > ax * 0.7) for s, m in (("L", 1), ("R", -1))}
        self.armshare = arms

    # ── Putting it together ──────────────────────────────────────────────────

    def put(self, o, bind="skin"):
        """Take a part made in place: bind is the bone it hangs on, or "skin"."""
        for x in (o if isinstance(o, (list, tuple)) else [o]):
            x["bind"] = bind
            self.parts.append(x)
        return o

    def under(self, p):
        """The weights of the body nearest a point."""
        got, total = {}, 0.0
        for co, i, d in self.kd.find_n(p, 6):
            k = 1.0 / (d + 0.004) ** 2
            total += k
            for b, w in self.w[i].items():
                got[b] = got.get(b, 0.0) + w * k
        got = sorted(((w / total, b) for b, w in got.items()), reverse=True)[:4]
        s = sum(w for w, _ in got)
        return {b: w / s for w, b in got}

    def finish(self, hide=lambda i, c: False):
        """Skin the parts, drop the body the clothes hide (hide(index, place)), and split off the head."""
        me = self.body.data
        arms = self.armshare
        neck = self.at(0, 0, 1.435).z
        if not self.is_bones:
            self._skin_masks()
            seen = lambda q: not any(hide(v.index, v.co) for v in me.vertices if (v.co - q).length < 0.008 * self.headsize)     # noqa: E731
            if self.look.get("teeth", True) and seen(self.at(0, -0.15, 1.508)):      # (not behind a mask)
                self._teeth()
            if self.look.get("lashes", True) and seen(self.at(0.034, -0.13, 1.585)):
                self._lashes()
            bm = bmesh.new()
            bm.from_mesh(me)
            bm.verts.ensure_lookup_table()
            gone = [f for f in bm.faces if all(hide(v.index, v.co) for v in f.verts)]
            idx = bm.verts.layers.int.new("was")
            for v in bm.verts:
                v[idx] = v.index
            bmesh.ops.delete(bm, geom=gone, context="FACES")
            whole = bm
            for name, side in (("Head", True), ("Skin", False)):
                b2 = whole.copy()
                # (the neck goes on a little way up inside the head, so no crack shows where they meet)
                low = neck if side else neck + 0.012 * self.headsize
                bmesh.ops.delete(b2, geom=[f for f in b2.faces if (f.calc_center_median().z > low and abs(f.calc_center_median().x) < 0.12 * self.headsize) != side], context="FACES")
                if not side:
                    b2.normal_update()
                    for v in [v for v in b2.verts if v.co.z > neck and abs(v.co.x) < 0.12 * self.headsize]:
                        v.co -= v.normal * 0.0015 * smooth(v.co.z, neck, neck + 0.008 * self.headsize)
                if not b2.faces:
                    b2.free()
                    continue
                m2 = bpy.data.meshes.new(name)
                b2.to_mesh(m2)
                b2.free()
                o = bpy.data.objects.new(name, m2)
                bpy.context.collection.objects.link(o)
                o["group"] = "Body"
                m2.materials.clear()
                m2.materials.append(self.skin)
                for p in m2.polygons:
                    p.use_smooth = True
                if name == "Head":
                    o["uv"] = 2.4
                    self._thin(o, 0.85)
                    self.head = o
                else:
                    o["uv"] = 1.3
                    self._thin(o, 0.42)
                sculpt_place(o)
                self.put(o, "skin")
            whole.free()
        else:
            self._bones()
        for o in self.parts:
            if o is not self.rig:
                self._bind(o)
        bpy.data.objects.remove(self.body)
        if self.is_bones:
            for o in self.eyes.values():
                bpy.data.objects.remove(o)

    def _teeth(self):
        """What an open mouth shows: two rows of teeth in their gums, and a tongue."""
        from make_totems import add, ball, mat
        c = self.look.get("tooth", (0.62, 0.56, 0.44))
        tooth, gum = mat("ToothM", c, 0.0, 0.22, kind="tooth"), mat("GumM", (0.22, 0.05, 0.045), 0.0, 0.3, kind="flesh")
        T = self.headsize
        for up in (True, False):
            for row in (0, 1):                        # (the teeth, then the gum they stand in)
                bm = bmesh.new()
                for i in range(12 if row == 0 else 1):
                    if row == 0:
                        k = i - 5.5
                        w = (0.0082 if abs(k) < 1 else 0.0066) * (1.0 if up else 0.78)
                        x = math.copysign((0.0041 if abs(k) < 1 else 0.0082 + 0.0035 + (abs(k) - 1.5) * 0.0068) * (1.0 if up else 0.80), k)
                        h = (0.0098 if abs(k) < 1 else 0.0086 if abs(k) < 2 else 0.0096 if abs(k) < 3 else 0.0078) * (1.0 if up else 0.85)
                        a = math.atan(26.0 * x)
                        y = -0.1435 + 13.0 * x * x + (0.0 if up else 0.0022)
                        z0 = 1.5018 if up else 1.5000
                        pts = []
                        for zz, ww, dd in ((0.0, 0.40, 0.0009), (0.18, 0.485, 0.0021), (0.6, 0.47, 0.0026), (1.0, 0.36, 0.0022)):
                            ring = []
                            for ax, ay in ((-1, 0.25), (-0.72, -0.8), (0, -1.0), (0.72, -0.8), (1, 0.25), (0.6, 1), (-0.6, 1)):
                                q = Vector((ax * ww * w, ay * dd, 0))
                                q = Matrix.Rotation(a, 3, "Z") @ q
                                ring.append(bm.verts.new(self.at(x + q.x, y + q.y, z0 + (zz * h if up else -zz * h))))
                            pts.append(ring)
                        for r0, r1 in zip(pts, pts[1:]):
                            for j in range(7):
                                bm.faces.new((r0[j], r0[(j + 1) % 7], r1[(j + 1) % 7], r1[j]))
                        bm.faces.new(pts[0])
                    else:
                        rows = []
                        for t in range(4):
                            line = []
                            for j in range(15):
                                x = -0.031 + 0.062 * j / 14
                                y = -0.1428 + 13.0 * x * x + (0.0 if up else 0.0022) - 0.0016 * math.sin(t / 3 * math.pi)
                                z = (1.5095 + 0.0042 * t) if up else (1.4925 - 0.004 * t)
                                line.append(bm.verts.new(self.at(x * (1.0 if up else 0.84), y, z + 0.0007 * math.cos(x * 900))))
                            rows.append(line)
                        for r0, r1 in zip(rows, rows[1:]):
                            for j in range(14):
                                bm.faces.new((r0[j], r0[j + 1], r1[j + 1], r1[j]))
                # (a narrow jaw has no room for the back ones: what would come out through the cheek goes)
                out = set()
                for v in bm.verts:
                    loc, n, _, _ = self.tree.find_nearest(v.co)
                    if abs(self.unat(v.co).x) > 0.017 and (v.co - loc).dot(n) > -0.0012 * T:
                        out.add(v)
                if out and row == 0:
                    out = {w for v in out for w in _whole(v)}
                if out:
                    bmesh.ops.delete(bm, geom=list(out), context="VERTS")
                bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
                o = add(bm, gum if row else tooth, smooth=True)
                if row:                               # (a sheet: its front toward the lips)
                    if sum(f.normal.y * f.area for f in o.data.polygons) > 0:
                        o.data.flip_normals()
                o["uv"] = 0.8
                self.put(o, "head" if up else "jaw")
        o = ball(1.0, gum, None, "Body", (0.0155 * T, 0.026 * T, 0.006 * T))
        o.data.transform(Matrix.Translation(self.at(0, -0.112, 1.4945)))
        for v in o.data.vertices:                     # (its groove, its tip a little up)
            q = self.unat(v.co)
            v.co.z -= 0.0022 * T * bump(abs(q.x), 0.006) - 0.002 * T * smooth(-q.y, 0.118, 0.135)
        o["uv"] = 0.6
        self.put(o, "jaw")

    def _lashes(self):
        """Lashes, each a blade of its own, rooted where the lids meet the eye. They're part of the head: they blink."""
        from make_totems import mat
        me = self.body.data
        skin = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
        T = self.headsize
        k_ = self.look.get("lash", 1.35 if self.sex == "female" else 0.8)
        bm = bmesh.new()
        r = 0.0125 * T
        for s, m in (("L", 1), ("R", -1)):
            e = self.j["eye" + s]
            for up in (True, False):
                rim = []
                for i in range(19):
                    x = e.x + (-1.02 + 2.04 * i / 18) * r * 1.02
                    far = None
                    for j in range(60):               # (from the eye's middle up, or down, to where skin covers it)
                        z = e.z + (1 if up else -1) * j * r * 0.02
                        hit = skin.ray_cast(Vector((x, e.y - 0.06 * T, z)), Vector((0, 1, 0)), 0.2)
                        ball_y = e.y - math.sqrt(max(0.0, r * r - (x - e.x) ** 2 - (z - e.z) ** 2))
                        if hit[0] and hit[0].y < ball_y + 0.0002:
                            far = Vector((x, hit[0].y, z))
                            break
                    if far:
                        rim.append(far)
                if len(rim) < 6:
                    continue
                n = int((46 if up else 24) * min(1.3, k_))
                for i in range(n):
                    t = (i + self.rng.random() * 0.7) / n * (len(rim) - 1.001)
                    a = rim[int(t)].lerp(rim[int(t) + 1], t - int(t))
                    out = (a.x - e.x) / r                              # -1 .. 1 across the eye
                    side = out * m                                      # 1 at the outer corner
                    long = (0.0072 if up else 0.0036) * T * k_ * (0.62 + 0.38 * smooth(side, -0.8, 0.7)) * self.rng.uniform(0.75, 1.1)
                    d0 = Vector((out * 0.45 + self.rng.gauss(0, 0.10), -1.0, -0.12 if up else -0.35)).normalized()
                    d1 = Vector((out * 0.60 + self.rng.gauss(0, 0.08), -0.55, 0.9 if up else -0.75)).normalized()
                    w = Vector((1, 0, 0)) * 0.00026 * T * (1.0 if up else 0.7)
                    p0, p1, p2 = a, a + d0 * long * 0.45, a + d0 * long * 0.45 + d1 * long * 0.55
                    q = [bm.verts.new(x) for x in (p0 - w, p0 + w, p1 + w * 0.8, p1 - w * 0.8, p2)]
                    bm.faces.new((q[0], q[1], q[2], q[3]))
                    bm.faces.new((q[3], q[2], q[4]))
        me = bpy.data.meshes.new("Lashes")
        bm.to_mesh(me)
        bm.free()
        spec = self.skin["spec"].to_dict()
        c = tuple(min(0.03, v * 0.5) for v in spec.get("hair", (0.02, 0.015, 0.01))) if self.sex != "female" else (0.006, 0.005, 0.005)
        me.materials.append(mat("LashM", c, 0.0, 0.6, kind="flat"))
        o = bpy.data.objects.new("Lashes", me)
        bpy.context.collection.objects.link(o)
        o["group"] = "Body"
        o["uv"] = 0.35
        o["face"] = 1
        sculpt_place(o)
        self.put(o, "head")

    def _thin(self, o, ratio):
        g = o.vertex_groups.new(name="keep")
        for v in o.data.vertices:
            d = (v.co - self.at(0, -0.14, 1.545)).length / self.headsize
            g.add([v.index], max(0.04, 1.0 - smooth(d, 0.055, 0.1)) if o.name.startswith("Head") else 0.5, "REPLACE")
        sculpt.change(o, "DECIMATE", ratio=ratio, vertex_group="keep", invert_vertex_group=True, vertex_group_factor=1.0)
        o.vertex_groups.clear()

    def _bones(self):
        from make_totems import own_place
        mat = self.skin
        groups = {}
        for o in self.bone_objs:
            n = o.name[5:].split(".")[0]
            side = o.name.rsplit(".", 1)[-1] if o.name.rsplit(".", 1)[-1] in "LR" else ""
            mid = sum((v.co for v in o.data.vertices), Vector()) / max(1, len(o.data.vertices))
            if n == "skull":
                b = "head"
            elif n.startswith("spine"):
                b = "neck" if "cervical" in n else "chest" if "thoracic" in n else "spine"
            elif n in ("hip", "sacral", "coccygeal"):
                b = "hips"
            elif n in ("ripcage", "clavicle", "shoulder_scapula"):
                b = "chest"
            elif n == "arm_humerus":
                b = "arm." + side
            elif n in ("arm_radius", "arm_ulna"):
                b = "forearm." + side
            elif n in ("hand_center", "metacarpal"):
                b = "hand." + side
            elif n.startswith("leg_femur"):
                b = "thigh." + side
            elif n.startswith("leg_"):
                b = "shin." + side
            elif n.startswith(("foot", "metatarsal")) or mid.z < 0.05:
                b = "foot." + side
            elif n in ("proximal", "middle", "distal"):
                b = "%s%s.%s" % (o.name.split(".")[1], "1" if n == "proximal" else "2", side)
            else:
                b = "chest"
            o.data.transform(Matrix.Scale(self.tall, 4))
            o["group"] = "Body"
            groups.setdefault(b, []).append(o)
        for b, os_ in groups.items():
            o = sculpt.join(os_)
            o.name = "Bone_" + b
            o.data.materials.clear()
            o.data.materials.append(mat)
            for a in list(o.data.attributes):
                if a.name in ("bevel_weight_edge", "UVMap_seams", "uvflow_selected", "uvflow_hidden"):
                    o.data.attributes.remove(a)
            n = len(o.data.polygons)
            limit = {"head": 5000, "chest": 3500, "hips": 700, "spine": 700, "neck": 500}.get(b, 260)
            if n * 2 > limit:
                sculpt.change(o, "DECIMATE", ratio=limit / (n * 2))
            for p in o.data.polygons:
                p.use_smooth = True
            own_place(o)
            if b == "head":
                o["uv"] = 2.0
                self.head_bone = o
            self.put(o, b)
            if b == "head":      # the jaw drops on its own
                low = self.at(0, 0, 1.503).z
                g = [v.index for v in o.data.vertices if v.co.z < low + 0.022 * smooth(v.co.y, -0.12, -0.06) * self.tall and v.co.z < self.at(0, 0, 1.54).z and v.co.y < self.at(0, -0.03, 0).y]
                o["jaw"] = g

    def _bind(self, o):
        """Vertex groups for the skeleton, from what the part hangs on."""
        kind = o["bind"]
        o.vertex_groups.clear()
        groups = {}

        def give(i, b, w):
            if b not in groups:
                groups[b] = o.vertex_groups.new(name=b)
            groups[b].add([i], w, "REPLACE")
        jaw = set(o["jaw"]) if "jaw" in o else ()
        hip = self.j["hips"].z
        for v in o.data.vertices:
            if kind == "skin" or kind == "drape":
                w = self.under(v.co)
                if kind == "drape":     # (skirts and coat tails: mostly the hips', swayed a little by the legs)
                    k = 0.65 * smooth(hip - v.co.z, 0.0, 0.25)
                    legs = sum(x for b, x in w.items() if b.split(".")[0] in ("thigh", "shin", "foot"))
                    w = {b: x for b, x in w.items() if b.split(".")[0] not in ("thigh", "shin", "foot", "hand", "forearm") and not b[-3:-2].isdigit()}
                    s = sum(w.values())
                    w = {b: x / s * (1 - legs) for b, x in w.items()} if s else {}
                    side = smooth(v.co.x, -0.12, 0.12)
                    w["hips"] = w.get("hips", 0.0) + legs * (1 - k) + (1 - legs if not s else 0.0)
                    w["thigh.L"], w["thigh.R"] = legs * k * side, legs * k * (1 - side)
                for b, x in w.items():
                    if x > 0.004:
                        give(v.index, b, x)
            else:
                give(v.index, "jaw" if v.index in jaw else kind, 1.0)
        for a in list(o.modifiers):
            o.modifiers.remove(a)
        o.parent = self.rig
        m = o.modifiers.new("Armature", "ARMATURE")
        m.object = self.rig

    # ── Skin and expressions ─────────────────────────────────────────────────

    def scalp(self, p, recede=0.0):
        """How far inside the hairline a place on the head is (metres; below 0 it's bare skin)."""
        q = self.unat(p)
        h = ramp(q.y, [(-0.115, 1.652 + 0.03 * recede), (-0.085, 1.638 + 0.03 * recede), (-0.062, 1.592 + 0.02 * recede), (-0.05, 1.56), (-0.028, 1.592), (-0.012, 1.585), (0.012, 1.53), (0.05, 1.495)])
        return q.z - h

    def unat(self, p):
        neck = (1.46 - self.drop)
        a = Vector((0, -0.03, neck + 0.03))
        q = a + (Vector(p) / self.tall - a) / self.build[3]
        q.z += self.drop
        return q

    def _skin_masks(self):
        """Painted onto the skin by detail.py: mask (blush, lips, hair under the skin), mask2 (lines, shadows, scars)."""
        me = self.body.data
        f = self.look
        a = me.color_attributes.new("mask", "FLOAT_COLOR", "POINT")
        b = me.color_attributes.new("mask2", "FLOAT_COLOR", "POINT")
        # (the inside of the mouth and the nostrils: whatever something else on the face is right in front of)
        inside = me.attributes.new("inside", "FLOAT", "POINT")
        deep = [0.0] * len(me.vertices)
        for i, v in enumerate(me.vertices):
            q = self.unat(v.co)
            if abs(q.x) < 0.036 and 1.465 < q.z < 1.546 and -0.158 < q.y < -0.03:
                hit = self.tree.ray_cast(v.co + Vector((0, -0.0012, 0)) * self.headsize, Vector((0, -1, 0)), 0.2)
                if hit[0]:
                    deep[i] = smooth((v.co - hit[0]).length / self.headsize, 0.0, 0.006)
        inside.data.foreach_set("value", deep)
        scars = f.get("scars", [])
        cap = f.get("cap", 0.0)            # hair colour on the scalp, under the hair
        stub = f.get("stubble", 0.0)
        for i, v in enumerate(me.vertices):
            q = self.unat(v.co)
            x, y, z = abs(q.x), q.y, q.z
            front = smooth(-y, 0.02, 0.09)
            blush = lips = hair = age = dark = scar = 0.0
            if z > 1.40 and x < 0.11:
                nose = bump(math.dist((x, y, z), (0, -0.163, 1.545)), 0.022)
                cheek = bump(math.dist((x, y, z), (0.05, -0.12, 1.54)), 0.034)
                ear = smooth(x, 0.076, 0.086) * (z > 1.52)
                blush = max(nose, cheek * 0.8, ear * 0.9)
                lz = lip_line(x)
                full = max(0.0, 1.0 - (x / 0.0262) ** 2) ** 0.55
                bow = 0.0072 + 0.0012 * bump(abs(x - 0.0055), 0.006)        # (the upper lip's two peaks)
                lips = smooth((bow if z > lz else 0.0098) * full - abs(z - lz), -0.0004, 0.0016) * (y < -0.125) * (x < 0.0262)
                hair = cap * smooth(self.scalp(v.co, f.get("recede", 0.0)), -0.004, 0.012)
                beard = smooth(1.535 - z - 0.35 * max(0.0, 0.05 - x) , -0.004, 0.012) * smooth(z, 1.42, 1.45) * smooth(-y, 0.0, 0.03)
                lipz = smooth(1.533 - z, 0, 0.006) * (x < 0.034)
                beard = max(beard if x > 0.026 or z < 1.492 else 0.0, lipz * (y < -0.12)) * (1 - lips)
                bz, bw = brow_line(x)
                brow = smooth(bw * 1.25 - abs(z - bz), 0.0, bw * 0.9) * smooth(x, 0.008, 0.013) * (1 - smooth(x, 0.053, 0.059)) * (y < -0.085)
                hair = max(hair, stub * beard, brow * f.get("brows", 0.9) * 0.62)
                crow = bump(math.dist((x, y, z), (0.062, -0.105, 1.572)), 0.024)
                age = front * f.get("age", 0.0) * max(smooth(z, 1.6, 1.625) * (1 - smooth(z, 1.645, 1.665)) * (1 - smooth(x, 0.04, 0.06)), crow, 0.12)
                dark = max(bump(math.dist((x, y, z), (0.032, -0.128, 1.575)), 0.026) * f.get("shadow", 0.25), f.get("paint", 0.0) * bump(abs(z - 1.575) + max(0, x - 0.05), 0.02) * front)
            for (px, py, pz), (qx, qy, qz), w in scars:
                p0, p1 = Vector((px, py, pz)), Vector((qx, qy, qz))
                t = max(0.0, min(1.0, (q - p0).dot(p1 - p0) / (p1 - p0).length_squared))
                scar = max(scar, 1.0 - smooth((q - (p0 + (p1 - p0) * t)).length, w * 0.5, w * 1.3))
            if self.armshare[i] > 0.5 and v.co.z < self.j["hand"].z + 0.02:   # knuckles
                blush = max(blush, 0.45)
            a.data[i].color = (blush, lips, hair, 1.0)
            b.data[i].color = (age, dark, scar, 1.0)

    def shapes(self):
        """Expressions, as shape keys on the finished head: blink, smile, mad, brow (up), wide and oh (talking)."""
        o = getattr(self, "head", None)
        if o is None:
            return
        me = o.data
        o.shape_key_add(name="Basis", from_mix=False)
        T = self.headsize
        co = [v.co.copy() for v in me.vertices]
        keys = {k: o.shape_key_add(name=k, from_mix=False) for k in ("blink", "smile", "mad", "brow", "wide", "oh")}
        r = 0.0125 * T
        for i, c in enumerate(co):
            q = self.unat(c)
            for s in "LR":
                e = self.j["eye" + s]
                d = c - e
                if d.length < r * 2.1 and d.y < 0.002 * T:          # the lids: they turn about the eye
                    side = 1.0 - smooth(abs(d.x), r * 0.75, r * 1.5)
                    a = math.atan2(d.z, -d.y)
                    if side > 0 and -0.9 < a < 1.45:
                        if a > -0.06:
                            to = -0.2 + (a + 0.06) * (1.25 / 1.45) if a < 1.0 else a
                            to = min(a, -0.16 + max(0.0, a - 0.22) * 1.0) if a < 1.25 else a
                            k = side * (1.0 - smooth(a, 0.75, 1.35))
                        else:
                            to, k = a + 0.05, side * 0.5
                        b = a + (to - a) * k
                        l = math.hypot(d.y, d.z)
                        l = max(l, r * 0.93) if k > 0.3 else l
                        keys["blink"].data[i].co = e + Vector((d.x, -math.cos(b) * l, math.sin(b) * l))
            x, y, z = abs(q.x), q.y, q.z
            m = math.copysign(1.0, q.x)
            if y > -0.02 or z < 1.44:
                continue
            corner = bump(math.dist((x, y, z), (0.026, -0.138, 1.505)), 0.026)
            cheek = bump(math.dist((x, y, z), (0.045, -0.122, 1.54)), 0.03)
            inner = bump(math.dist((x, y * 0.6, z), (0.014, -0.086, 1.592)), 0.026)
            outer = bump(math.dist((x, y * 0.6, z), (0.042, -0.08, 1.598)), 0.026)
            mouth = bump(math.dist((x * 0.7, y * 0.5, z), (0, -0.075, 1.5045)), 0.022)
            sneer = bump(math.dist((x, y, z), (0.016, -0.145, 1.545)), 0.02)
            keys["smile"].data[i].co = c + (Vector((0.0045 * m, 0.0035, 0.0052)) * corner + Vector((0.001 * m, -0.003, 0.0045)) * cheek) * T
            keys["mad"].data[i].co = c + (Vector((-0.003 * m, -0.001, -0.0075)) * inner + Vector((0, 0, -0.001)) * outer + Vector((0, -0.0005, 0.003)) * sneer + Vector((0, 0, -0.0035)) * corner) * T
            keys["brow"].data[i].co = c + Vector((0, 0, 0.0075)) * max(inner, outer) * T
            keys["wide"].data[i].co = c + Vector((0.0055 * m, 0.0025, 0.0005)) * corner * T
            keys["oh"].data[i].co = c + (Vector((-0.0062 * m * smooth(x, 0.004, 0.018), -0.0025, 0)) * corner + Vector((0, -0.0042, 0)) * mouth) * T


def sculpt_place(o):
    from make_totems import own_place
    own_place(o)
