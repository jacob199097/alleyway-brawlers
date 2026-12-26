# The cats who live in the menus' rooms (clips.py STAY, "cat"): one body in one skin, its fur in stripes, a head that turns, ears that twitch, lids that
# close, a paw to wash with and a tail that never quite keeps still. Filmed frame by frame as the people are (cast.py).
# Metres, sitting on the ground at 0, facing -Y; L is its own left (+X). A pose: yaw, nod, roll (its head, degrees; nod: down), ears (L, R: turned back, 0 to 1),
# lid (0 open to 1 shut), breath, paw (how far its left one is up: 0 to 1) and rub (that paw over its ear), up (off the ground), stretch, puff (its tail), sway.
# To see one: blender --background --factory-startup --python tools/blender/cast_cat.py -- <folder>
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import film

TAU = math.tau
FUR = {"ginger": ("c06c28", "f4e4cc", "6c2c0c"), "grey": ("7c7c88", "e4e4ea", "34343e"), "black": ("1e1c24", "2c2a34", "100e14"), "cream": ("c8a888", "f4ece0", "6c4c38")}
NECK, SHOULDER, ELBOW = np.array((0.0, -0.040, 0.268)), np.array((0.036, -0.050, 0.180)), np.array((0.037, -0.052, 0.096))
# How its tail lies when nothing moves it: round its side, over the edge of what it sits on, hanging down
OVER = [(0.02, 0.135, 0.030), (0.105, 0.125, 0.024), (0.160, 0.030, 0.020), (0.165, -0.075, 0.018), (0.150, -0.150, -0.010), (0.140, -0.172, -0.085), (0.135, -0.176, -0.165), (0.120, -0.180, -0.235)]


def ease(x, a, b):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def fur(name, tint, white, dark):
    """Its coat: stripes across the back, rings round the tail, an M on its forehead; white bib, muzzle and paws. It goes with it (the attribute "rest")."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    s = film.Nodes(m.node_tree)
    s.n.clear()
    at = s.new("Attribute", attribute_name="rest").outputs["Vector"]
    b = s.new("BsdfPrincipled")
    x, y, z = s.split(at)[:3]
    side = s.math("ABSOLUTE", x)
    wild = s.mul(s.sub(s.noise(at, 16.0, 3), 0.5), 0.050)
    band = lambda v, n: s.math("PINGPONG", s.add(v, wild), n / 2)                      # noqa: E731
    body = s.step(band(s.add(s.mul(z, 0.92), s.mul(y, -0.55)), 0.044), 0.0115, 0.0065)
    body = s.mul(body, s.step(side, 0.006, 0.030))                                       # (they stop short of the spine, where one runs all the way)
    spine = s.mul(s.step(side, 0.013, 0.006), s.step(y, 0.02, 0.05))
    brow = s.mul(s.step(band(x, 0.021), 0.0062, 0.0030), s.mul(s.step(z, 0.338, 0.352), s.step(y, -0.030, -0.050)))
    cheek = s.mul(s.step(band(s.add(z, s.mul(side, 0.8)), 0.022), 0.0055, 0.0028), s.mul(s.step(side, 0.034, 0.042), s.mul(s.step(z, 0.30, 0.31), s.step(z, 0.345, 0.335))))
    tail = s.step(z, 0.86, 0.90)
    ring = s.step(s.math("PINGPONG", s.add(z, s.mul(wild, 0.25)), 0.021), 0.0125, 0.0085)
    head = s.step(z, 0.283, 0.296)
    lines = s.mix(head, s.math("MAXIMUM", body, spine), s.math("MAXIMUM", brow, cheek))
    lines = s.mix(tail, lines, s.math("MAXIMUM", ring, s.step(z, 1.255, 1.27)))
    soft = s.noise(at, 130.0, 3)
    col = s.vec("SCALE", film.lin(tint), s.add(0.72, s.mul(s.noise(at, 11.0, 4), 0.56)))
    bib = s.mul(s.step(s.add(y, s.mul(side, 0.9)), -0.050, -0.068), s.mul(s.step(z, 0.270, 0.245), s.step(z, 0.070, 0.10)))
    nose = s.mul(s.step(s.add(y, s.mul(side, 0.55)), -0.088, -0.099), s.step(z, 0.339, 0.327))
    chin = s.mul(s.step(z, 0.303, 0.293), s.mul(s.step(y, -0.070, -0.085), s.step(z, 0.262, 0.272)))
    paws = s.mul(s.step(s.add(z, s.mul(wild, 0.4)), 0.040, 0.026), s.step(y, -0.035, -0.055))
    pale = s.sat(s.add(s.add(bib, nose), s.add(chin, paws)))
    col = s.mix(s.mul(lines, 0.92), col, film.lin(dark))
    col = s.mix(s.mul(pale, s.sub(1.0, tail)), col, film.lin(white))
    lock = s.noise(s.vec("MULTIPLY", at, (150.0, 150.0, 34.0)), 1.0, 3, 0.6, 0.5)
    s.put(b.inputs["Base Color"], s.vec("SCALE", col, s.step(lock, 0.25, 0.75, 0.70, 1.18)))
    s.put(b.inputs["Roughness"], 0.82)
    b.inputs["Sheen Weight"].default_value = 0.55
    b.inputs["Sheen Roughness"].default_value = 0.42
    u = s.new("Bump")
    u.inputs["Strength"].default_value, u.inputs["Distance"].default_value = 0.75, 0.0045
    s.put(u.inputs["Height"], s.add(lock, s.mul(soft, 0.5)))
    s.put(b.inputs["Normal"], u.outputs[0])
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])
    return m


def plain(name, tint, rough=0.5, metal=0.0, glow=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*film.lin(tint), 1)
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
    b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*film.lin(tint), 1), glow
    return m


def egg(bm, at, r, turn=None, n=24):
    q = Matrix.Translation(at) @ (turn or Matrix()) @ Matrix.Diagonal((*r, 1))
    bmesh.ops.create_uvsphere(bm, u_segments=n, v_segments=n * 2 // 3, radius=1.0, matrix=q)


def limb(bm, pts, rs, n=16):
    """A rounded one through these, thick as it's told at each."""
    for (a, ra), (b, rb) in zip(zip(pts, rs), zip(pts[1:], rs[1:])):
        a, b = Vector(a), Vector(b)
        k = max(2, int((b - a).length / 0.010))
        for i in range(k + 1):
            t = i / k
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=ra + (rb - ra) * t, matrix=Matrix.Translation(a.lerp(b, t)))


def one(bm, size, smooth):
    """All of it in one skin."""
    me = bpy.data.meshes.new("cat")
    bm.to_mesh(me)
    o = bpy.data.objects.new("cat", me)
    bpy.context.collection.objects.link(o)
    r = o.modifiers.new("one", "REMESH")
    r.mode, r.voxel_size = "VOXEL", size
    s = o.modifiers.new("soft", "SMOOTH")
    s.factor, s.iterations = 0.5, smooth
    bpy.context.view_layer.update()
    got = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o)
    return got


def turn(co, at, m):
    return (co - at) @ np.array(m).T + at


class Beast:
    """An animal made of parts, all in one mesh, that a pose bends (shape(): the cats below, cast_bird.py)."""
    def begin(self):
        self.co, self.fa, self.ma, self.mats, self.n, self.part = [], [], [], [], 0, {}

    def finish(self, name, aside=None):
        """All of it in one mesh; aside: parts whose own paint is found that far off (the attribute "rest")."""
        self.rest = np.concatenate(self.co)
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(c) for c in self.rest], [], self.fa)
        me.polygons.foreach_set("material_index", self.ma)
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        for m in self.mats:
            me.materials.append(m)
        paint = self.rest.copy()
        for k, v in (aside or {}).items():
            paint[self.part[k]] += v
        me.attributes.new("rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", paint.astype(np.float32).ravel())
        me.update()
        self.o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(self.o)
        self.stand({}, Matrix())

    def loose(self, name, b, m, at=(0, 0, 0)):
        me = bpy.data.meshes.new(name)
        bmesh.ops.recalc_face_normals(b, faces=b.faces)
        b.to_mesh(me)
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        self.put(name, co.reshape(-1, 3) + np.array(at), [tuple(p.vertices) for p in me.polygons], m)

    def add(self, name, me, m):
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        self.put(name, co.reshape(-1, 3), [tuple(p.vertices) for p in me.polygons], m)

    def put(self, name, co, faces, m):
        if m not in self.mats:
            self.mats.append(m)
        self.part[name] = np.s_[self.n:self.n + len(co)]
        self.co.append(co)
        self.fa += [tuple(int(i) + self.n for i in f) for f in faces]
        self.ma += [self.mats.index(m)] * len(faces)
        self.n += len(co)

    def stand(self, p, q):
        m = np.array(q)
        co = self.shape(p) @ m[:3, :3].T + m[:3, 3]
        self.o.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
        self.o.data.update()


class Cat(Beast):
    def __init__(self, coat="ginger", collar="b02430", tail=OVER, scarf=None, eyes="b8d838", hat=None):
        self.begin()
        self.tail = np.array(tail, float)
        tint, white, dark = FUR[coat]
        coat_ = fur("Fur", tint, white, dark)
        # The body, the head on it
        b = bmesh.new()
        egg(b, (0, 0.066, 0.088), (0.080, 0.092, 0.084))
        limb(b, [(0, 0.062, 0.110), (0, 0.030, 0.165), (0, -0.012, 0.215), (0, -0.034, 0.250)], [0.076, 0.069, 0.058, 0.046])
        limb(b, [(0, -0.034, 0.245), (0, -0.046, 0.300)], [0.047, 0.040])
        egg(b, (0, -0.052, 0.178), (0.044, 0.034, 0.066))
        for e in (-1, 1):
            egg(b, (e * 0.062, 0.018, 0.066), (0.036, 0.070, 0.062), Matrix.Rotation(-0.25, 4, "X"))
            egg(b, (e * 0.068, -0.052, 0.016), (0.019, 0.040, 0.015))
            egg(b, (e * 0.030, -0.040, 0.205), (0.030, 0.032, 0.042))
        limb(b, [(-0.036, -0.050, 0.185), (-0.037, -0.054, 0.100), (-0.030, -0.074, 0.022)], [0.027, 0.0195, 0.0165])
        egg(b, (-0.030, -0.090, 0.0155), (0.0195, 0.0265, 0.015))
        egg(b, (0, -0.066, 0.335), (0.0525, 0.050, 0.0435))
        for e in (-1, 1):
            egg(b, (e * 0.026, -0.086, 0.322), (0.026, 0.027, 0.024))
            egg(b, (e * 0.0105, -0.1175, 0.3185), (0.0125, 0.0110, 0.0100))
            q = Matrix.Translation((e * 0.031, -0.060, 0.366)) @ Matrix.Rotation(e * 0.30, 4, "Y") @ Matrix.Rotation(0.10, 4, "X")
            bmesh.ops.create_cone(b, segments=20, radius1=0.0245, radius2=0.0018, depth=0.056, cap_ends=True, matrix=q @ Matrix.Translation((0, 0, 0.018)) @ Matrix.Diagonal((1, 0.62, 1, 1)))
        egg(b, (0, -0.108, 0.330), (0.0110, 0.0165, 0.0105))
        egg(b, (0, -0.108, 0.3065), (0.0110, 0.0110, 0.0080))
        self.add("body", one(b, 0.0030, 7), coat_)
        # The paw it washes with
        b = bmesh.new()
        limb(b, [tuple(SHOULDER + (0, 0.006, 0.004)), tuple(ELBOW), (0.030, -0.074, 0.022)], [0.026, 0.0195, 0.0165])
        egg(b, (0.030, -0.090, 0.0155), (0.0195, 0.0265, 0.015))
        self.add("leg", one(b, 0.0030, 6), coat_)
        # The tail: made anew for every pose
        self.nu, self.nv = 46, 12
        f = [(i * self.nv + j, i * self.nv + (j + 1) % self.nv, (i + 1) * self.nv + (j + 1) % self.nv, (i + 1) * self.nv + j) for i in range(self.nu - 1) for j in range(self.nv)]
        f.append(tuple((self.nu - 1) * self.nv + j for j in range(self.nv)))
        u, v = np.repeat(np.linspace(0, 1, self.nu), self.nv), np.tile(np.arange(self.nv) / self.nv * TAU, self.nu)
        self.put("tail", np.stack([0.018 * np.cos(v), 0.018 * np.sin(v), 0.95 + 0.34 * u], -1), f, coat_)
        # Face
        for e, k in ((1, "L"), (-1, "R")):
            b = bmesh.new()
            egg(b, (0, 0, 0), (0.0122, 0.0112, 0.0112), n=20)
            self.eye = getattr(self, "eye", {})
            self.eye[k] = np.array((e * 0.0232, -0.1030, 0.3460))
            self.loose("eye" + k, b, plain("Eye", eyes, 0.08, 0.0, 0.55), self.eye[k])
            b = bmesh.new()
            egg(b, (0, -0.0090, 0), (0.0036, 0.0030, 0.0082), n=14)
            self.loose("pupil" + k, b, plain("Pupil", "050508", 0.05), self.eye[k])
            b = bmesh.new()                                                     # (its lid: half a shell, turned back out of sight till it's wanted)
            bmesh.ops.create_uvsphere(b, u_segments=20, v_segments=14, radius=0.0134)
            bmesh.ops.delete(b, geom=[f_ for f_ in b.faces if f_.calc_center_median().y > 0.0005], context="FACES")
            self.loose("lid" + k, b, plain("Lid", tint, 0.8), self.eye[k])
            b = bmesh.new()
            q = Matrix.Translation((e * 0.0312, -0.0725, 0.3745)) @ Matrix.Rotation(e * 0.30, 4, "Y") @ Matrix.Rotation(0.02, 4, "X")
            bmesh.ops.create_cone(b, segments=14, radius1=0.0150, radius2=0.0010, depth=0.038, cap_ends=True, matrix=q @ Matrix.Translation((0, 0, 0.012)) @ Matrix.Diagonal((1, 0.40, 1, 1)))
            self.loose("ear" + k, b, plain("Inner ear", "c87c78" if coat != "black" else "4c343c", 0.7))
        b = bmesh.new()
        egg(b, (0, -0.1285, 0.3265), (0.0062, 0.0048, 0.0042), n=14)
        self.loose("nose", b, plain("Nose", "d0706c" if coat != "black" else "241c24", 0.35))
        b = bmesh.new()
        for e in (-1, 1):
            for i, (y, z) in enumerate(((-0.092, 0.330), (-0.098, 0.318), (-0.094, 0.306))):
                a, c = Vector((e * 0.016, -0.1210, 0.3205 - 0.003 * i)), Vector((e * (0.084 - 0.004 * abs(i - 1)), y, z))
                q = (c - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
                bmesh.ops.create_cone(b, segments=5, radius1=0.0006, radius2=0.0003, depth=(c - a).length, matrix=Matrix.Translation((a + c) / 2) @ q)
        self.loose("whiskers", b, plain("Whiskers", "f4f0ec", 0.4))
        # What it wears: a collar with a bell, a scarf in winter
        b = bmesh.new()
        self.ring(b, 0.0455 if not scarf else 0.051, 0.0050 if not scarf else 0.0145, 1.0 if not scarf else 0.9)
        if scarf:
            limb(b, [(0.030, -0.082, 0.262), (0.042, -0.094, 0.225), (0.044, -0.090, 0.180)], [0.013, 0.012, 0.010], 8)
        self.loose("collar", b, plain("Collar", scarf or collar, 0.55 if not scarf else 0.9))
        if not scarf:
            b = bmesh.new()
            egg(b, (0, -0.0880, 0.2580), (0.0090, 0.0090, 0.0090), n=16)
            self.loose("bell", b, plain("Bell", "e8b040", 0.25, 1.0))
        if hat:                                                               # (somebody's idea of a joke, between its ears)
            q = Matrix.Translation((0.004, -0.058, 0.3745)) @ Matrix.Rotation(0.16, 4, "Y") @ Matrix.Rotation(0.10, 4, "X")
            b, w = bmesh.new(), bmesh.new()
            pts, rs = [(0, 0, 0.004), (0.002, 0.002, 0.030), (0.010, 0.006, 0.054), (0.026, 0.010, 0.066), (0.042, 0.010, 0.058)], [0.0235, 0.0185, 0.0125, 0.0080, 0.0050]
            limb(b, [tuple(q @ Vector(p)) for p in pts], rs, 10)
            for i in range(26):
                a = TAU * i / 26
                egg(w, q @ Vector((0.0245 * math.cos(a), 0.0245 * math.sin(a), 0.002)), (0.0072, 0.0072, 0.0080), n=10)
            egg(w, q @ Vector((0.050, 0.010, 0.050)), (0.0120, 0.0120, 0.0120), n=14)
            self.add("hat", one(b, 0.0022, 4), plain("Hat", hat, 0.9))
            self.loose("trim", w, plain("Trim", "f4f0ec", 0.95))
        self.finish("Cat")

    def ring(self, b, r, thick, flat, n=36, k=10):
        at, lean = Vector((0, -0.0395, 0.268)), Matrix.Rotation(-0.35, 4, "X")
        rows = []
        for i in range(n):
            a = TAU * i / n
            d = Vector((math.cos(a), math.sin(a), 0))
            rows.append([b.verts.new(at + lean @ (d * (r + thick * math.cos(TAU * j / k) * flat) + Vector((0, 0, thick * 1.5 * math.sin(TAU * j / k))))) for j in range(k)])
        for i in range(n):
            for j in range(k):
                b.faces.new((rows[i][j], rows[(i + 1) % n][j], rows[(i + 1) % n][(j + 1) % k], rows[i][(j + 1) % k]))

    def shape(self, p):
        """Its vertices, so posed."""
        g = lambda k, d=0.0: p.get(k, d)                                     # noqa: E731
        co, r = self.rest.copy(), self.rest
        body = self.part["body"]
        # Breath: its ribs, and its shoulders a little
        b = co[body]
        ribs = np.exp(-(((b[:, 2] - 0.15) / 0.075) ** 2)) * 0.030 * g("breath")
        b[:, :2] += (b[:, :2] - (0, 0.01)) * ribs[:, None]
        # The paw: up to its mouth, or over its ear
        up, rub = g("paw"), g("rub")
        if up > 0:
            leg = co[self.part["leg"]]
            low = 1 - ease(leg[:, 2], ELBOW[2] - 0.022, ELBOW[2] + 0.022)[:, None]
            a1, a2 = math.radians(-up * (90 + 30 * rub)), math.radians(-up * (96 - 14 * rub))
            lick = math.radians(8 * up * math.sin(g("lick")))
            fore = turn(leg, ELBOW, Matrix.Rotation(a2 + lick, 3, "X"))
            leg = leg * (1 - low) + fore * low
            side = Matrix.Rotation(math.radians(up * (-15 + 24 * rub)), 3, "Z") @ Matrix.Rotation(math.radians(up * 6 * rub), 3, "Y")
            co[self.part["leg"]] = turn(leg, SHOULDER, side @ Matrix.Rotation(a1, 3, "X"))
        # Ears, lids, then all of the head with them
        for e, k in ((1, "L"), (-1, "R")):
            tw = g("ear" + k)
            foot = np.array((e * 0.030, -0.060, 0.366))
            m = Matrix.Rotation(math.radians(-e * 34 * tw), 3, "Y") @ Matrix.Rotation(math.radians(30 * tw), 3, "X") @ Matrix.Rotation(math.radians(e * 26 * tw), 3, "Z")
            for part in (body, self.part["ear" + k]):
                v = co[part]
                w = (ease(r[part][:, 2], 0.366, 0.384) * (r[part][:, 0] * e > 0.004))[:, None]
                co[part] = v * (1 - w) + turn(v, foot, m) * w
            shut = 0.24 + 0.76 * g("lid") - 0.24 * g("wide")              # (half asleep at the best of times)
            lid = Matrix.Rotation(math.radians(14 * shut - 118 * (1 - shut)), 3, "X")
            co[self.part["lid" + k]] = turn(co[self.part["lid" + k]], self.eye[k], lid)
            wide = 1 + 0.9 * g("wide")                                        # (a fright: its pupils)
            pu = self.part["pupil" + k]
            co[pu] = (co[pu] - self.eye[k]) * (wide * 1.0 + 0.6 * g("wide"), 1.02, 1 + 0.06 * g("wide")) + self.eye[k]
        yaw, nod, roll = g("yaw"), g("nod"), g("roll")
        head = ease(r[:, 2] + 0.25 * (r[:, 1] + 0.04), 0.236, 0.300)
        head[self.part["leg"]] = head[self.part["tail"]] = 0.0
        for k in ("eyeL", "eyeR", "pupilL", "pupilR", "lidL", "lidR", "earL", "earR", "nose", "whiskers", "hat", "trim"):
            if k in self.part:
                head[self.part[k]] = 1.0
        for k in ("collar", "bell"):
            if k in self.part:
                head[self.part[k]] = 0.42
        # (a turn is shared out: it's a turn of so many degrees, not a mix of two places)
        co = NECK + (co - NECK) * (1 + 0.15 * head[:, None])               # (its head a little too big for it, as in any comic)
        for ax, deg in (("X", nod), ("Y", roll), ("Z", yaw)):
            if deg:
                a = np.radians(deg) * head
                d = co - NECK
                c, s = np.cos(a), np.sin(a)
                i, j = {"X": (1, 2), "Y": (2, 0), "Z": (0, 1)}[ax]
                d[:, i], d[:, j] = d[:, i] * c - d[:, j] * s, d[:, i] * s + d[:, j] * c
                co = d + NECK
        co[self.part["tail"]] = self.tail_at(p)
        if g("stretch"):
            k = 1 + g("stretch")
            co[:, 2] *= k
            co[:, :2] *= 1 / math.sqrt(k)
        co[:, 2] += g("up")
        return co

    def tail_at(self, p):
        """Its tail: a curve through where it lies, swung, thicker when it's had a fright."""
        n, pts = self.nu, self.tail
        t = np.linspace(0, len(pts) - 1.0001, n)
        i = t.astype(int)
        f = (t - i)[:, None]
        q = np.concatenate([[2 * pts[0] - pts[1]], pts, [2 * pts[-1] - pts[-2]]])
        a, b, c, d = q[i], q[i + 1], q[i + 2], q[i + 3]
        way = 0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3)
        u = np.linspace(0, 1, n)
        swing, amp, tip = p.get("swing", 0.0), p.get("sway", 0.012), p.get("tip", 0.0)
        out = ease(u, 0.42, 1.0) * u
        way[:, 0] += amp * out * np.sin(swing - 2.6 * u) * 3.2
        way[:, 1] -= amp * out * np.cos(swing * 0.5 - 2.0 * u) * 0.8
        curl = tip * ease(u, 0.70, 1.0) ** 1.5
        way[:, 1] -= 0.060 * curl
        way[:, 2] += 0.075 * curl
        lift = p.get("bush", 0.0)
        if lift:                                                              # (straight up behind it)
            r_ = np.linspace(0, 1, n)[:, None]
            high = np.array((0.02, 0.130, 0.040)) + r_ * np.array((0.02, 0.055, 0.330)) + np.sin(r_ * 3.0) * np.array((0.0, 0.05, 0.0))
            way = way * (1 - lift) + high * lift
        thick = 0.0175 * (1 - 0.30 * u) * np.minimum(1, np.sqrt(np.clip((1.0 - u) / 0.05, 0.0, 1)) * 0.9 + 0.12) * (1 + 1.15 * p.get("puff", 0.0) * np.sin(np.clip(u * 1.15, 0, 1) * math.pi) ** 0.7)
        d = np.gradient(way, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
        ref = np.array((0.3, 0.2, 1.0))
        rows, x = [], np.cross(d[0], ref)
        for k in range(n):
            x = x - d[k] * (x @ d[k])
            x /= np.linalg.norm(x) + 1e-9
            y = np.cross(d[k], x)
            v = np.arange(self.nv) / self.nv * TAU
            rows.append(way[k] + thick[k] * (np.cos(v)[:, None] * x + np.sin(v)[:, None] * y))
        return np.concatenate(rows)


# ── What it does ─────────────────────────────────────────────────────────────

def keys(f, n, pts):
    """A value from a line of (frame, value), gone through softly, round and round."""
    pts = sorted(pts)
    pts = [(pts[-1][0] - n, pts[-1][1])] + pts + [(pts[0][0] + n, pts[0][1])]
    for (a, x), (b, y) in zip(pts, pts[1:]):
        if a <= f <= b:
            return x + (y - x) * float(ease(f, a, b)) if b > a else y
    return pts[-1][1]


def blip(f, n, at, up=1, hold=0, down=2):
    """A twitch: there and gone."""
    f = (f - at) % n
    return min(1.0, f / up) if f < up else 1.0 if f < up + hold else max(0.0, 1 - (f - up - hold) / down) if f < up + hold + down else 0.0


def sitting(n=156, look=0.0):
    """Looking about, a slow blink; then its paw, and behind its ear with it; a shake of the head."""
    out = []
    for f in range(n):
        t = f / n * TAU
        w = keys(f, n, [(0, 0), (72, 0), (80, 1), (134, 1), (143, 0)])
        rub = keys(f, n, [(0, 0), (99, 0), (103, 1), (108, 0.25), (112, 1), (117, 0.25), (121, 1), (126, 0)])
        lick = keys(f, n, [(0, 0), (79, 0), (82, 1), (96, 1), (99, 0), (126, 0), (128, 1), (133, 1), (135, 0)])
        shake = keys(f, n, [(0, 0), (143, 0), (145, 1), (149, 1), (153, 0)])
        p = {"yaw": look + keys(f, n, [(0, 4), (8, 4), (13, -44), (30, -40), (35, 30), (52, 34), (58, 0), (70, 0), (80, 16), (134, 12), (143, 0)]) + 26 * shake * math.sin(f * 2.4),
             "nod": keys(f, n, [(0, 2), (13, 6), (30, -2), (37, -14), (50, -16), (58, 4), (70, 2), (80, 20), (99, 20), (103, 26), (126, 24), (134, 18), (143, 2)]) + 7 * lick * math.sin(f * 1.5),
             "roll": keys(f, n, [(0, 0), (35, 0), (42, 9), (50, 6), (58, 0), (99, 0), (103, 20), (108, 9), (112, 20), (117, 9), (121, 18), (127, 0)]) + 10 * shake * math.sin(f * 2.4 + 1),
             "earL": 0.75 * blip(f, n, 22) + 0.6 * blip(f, n, 25) + 0.9 * rub * w + 0.7 * shake, "earR": 0.7 * blip(f, n, 45) + 0.5 * blip(f, n, 10) + 0.7 * shake,
             "lid": max(blip(f, n, 7, 1, 0, 1), blip(f, n, 62, 3, 3, 4), 0.55 * lick, 0.9 * rub * w, shake, blip(f, n, 40, 1, 0, 1)),
             "breath": math.sin(5 * t), "paw": w, "rub": rub, "lick": f * 1.5,
             "swing": 8 * t, "sway": 0.010 + 0.016 * keys(f, n, [(0, 0.3), (14, 1), (40, 0.4), (62, 0.9), (84, 0.2), (130, 0.3), (146, 1)]), "tip": 0.9 * max(blip(f, n, 18, 3, 1, 5), blip(f, n, 66, 3, 2, 6), blip(f, n, 110, 3, 1, 5))}
        out.append(p)
    return out


def watching(n=96, look=0.0, up=0.0):
    """Its eyes on something that hangs in the air there (look: which way, up: how high), and wondering about it."""
    out = []
    for f in range(n):
        t = f / n * TAU
        out.append({"yaw": look + keys(f, n, [(0, 0), (20, -5), (34, 6), (60, 2), (66, -look + 6), (78, -look), (86, 0)]), "nod": -up + keys(f, n, [(0, 0), (28, 5), (60, 0), (66, up + 4), (78, up + 2), (86, 0)]),
                    "roll": keys(f, n, [(0, 0), (28, 0), (36, 15), (50, 13), (58, 0)]), "earL": 0.7 * blip(f, n, 24), "earR": 0.7 * blip(f, n, 70) + 0.5 * blip(f, n, 73),
                    "lid": max(blip(f, n, 16, 1, 0, 1), blip(f, n, 71, 3, 2, 3)), "breath": math.sin(4 * t), "swing": 5 * t, "sway": 0.012 + 0.010 * math.sin(t) ** 2, "tip": 0.9 * max(blip(f, n, 31, 3, 1, 5), blip(f, n, 80, 3, 1, 5)), "wide": 0.35})
    return out


def fright(n=30, look=0.0, up=0.0):
    """Bang: off the ground, its tail like a brush; and down again, staring, till it's sure."""
    out = []
    for f in range(n):
        air = math.sin(math.pi * min(1.0, max(0.0, (f - 1) / 6.0))) if f <= 7 else 0.0
        land = blip(f, n, 7, 1, 0, 3) if f >= 7 else 0.0
        big = float(ease(f, 0, 2) * (1 - ease(f, 15, n - 2)))
        out.append({"yaw": look * float(ease(f, 3, 9)), "nod": -up * float(ease(f, 0, 3)) - 8 * big, "earL": 0.95 * big, "earR": 0.95 * big, "wide": 0.35 + 0.65 * big, "up": 0.085 * air, "stretch": 0.13 * air + 0.04 * big - 0.10 * land,
                    "breath": 0.6 * math.sin(f * 1.1) * (1 - air), "puff": big, "bush": big, "swing": f * 0.9, "sway": 0.012, "tip": 0.0, "lid": 0.0})
    return out


ACTS = {"sitting": sitting, "watching": watching, "fright": fright}


if __name__ == "__main__":
    to = sys.argv[sys.argv.index("--") + 1]
    os.makedirs(to, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising = 48, True
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences
        pr.compute_device_type = "OPTIX"
        pr.get_devices()
        for d_ in pr.devices:
            d_.use = d_.type != "CPU"
        sc.cycles.device = "GPU"
    except Exception as e:
        print("no graphics card:", e)
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.05, 0.09, 1)
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x = sc.render.resolution_y = 620
    for at, e, c, size in (((-1.2, -1.6, 1.5), 60, "ffd8a8", 0.8), ((1.6, 0.6, 0.9), 45, "ff60c0", 0.5), ((-1.4, 1.2, 1.0), 40, "50a0ff", 0.5)):
        l_ = bpy.data.lights.new("l", "AREA")
        l_.energy, l_.color, l_.size = e, film.lin(c), size
        o_ = bpy.data.objects.new("l", l_)
        o_.location = at
        o_.rotation_euler = (Vector((0, 0, 0.2)) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o_)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.13, -0.3), scale=(0.7, 0.55, 0.6))
    bpy.context.object.data.materials.append(plain("box", "5c4c44", 0.8))
    ca = bpy.data.cameras.new("c")
    ca.lens = 62
    co_ = bpy.data.objects.new("c", ca)
    sc.collection.objects.link(co_)
    co_.location = (0.42, -1.05, 0.36)
    co_.rotation_euler = (Vector((0, -0.02, 0.17)) - co_.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = co_
    cat = Cat()
    print("cat: %d corners" % len(cat.rest))
    s_, w_, r_ = sitting(), watching(96, -36, 22), fright(30, -36, 22)
    for name, p_ in (("a", s_[4]), ("b", s_[22]), ("c", s_[42]), ("d", s_[90]), ("e", s_[104]), ("f", w_[42]), ("g", r_[4]), ("h", r_[12])):
        cat.stand(p_, Matrix.Rotation(0.12, 4, "Z"))
        sc.render.filepath = os.path.join(to, "cat_%s.png" % name)
        bpy.ops.render.render(write_still=True)
