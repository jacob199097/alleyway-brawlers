# The rats of the menus' alley (clips.py STAY, "rat"): a coat, bare ears, feet and tail, whiskers that never stop. One finds a crust, sits up with it in its paws,
# nibbles, hears something, and is somewhere else. Filmed frame by frame as the cats and the pigeons are (cast_cat.py, cast_bird.py).
# Metres, on the ground at 0, facing -Y; L is its own left (+X). A pose: x, y, turn, sit (0 on all fours to 1 up on its haunches), nod, yaw, sniff, gait (how far
# through a stride) and run (how much of one), hold (the crust in its paws), swing (its tail), breath.
# To see one: blender --background --factory-startup --python tools/blender/cast_rat.py -- <folder>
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
from cast_cat import Beast, blip, ease, egg, keys, limb, one, plain, turn
from cast_bird import going, stick

TAU = math.tau
KINDS = {"brown": ("6a5648", "a89080", "c88c80"), "grey": ("5c5a64", "a09ca4", "c48888"), "black": ("22202a", "3c3844", "8c5c60")}
HAUNCH, NAPE, SHOULDER = np.array((0.0, 0.050, 0.026)), np.array((0.0, -0.044, 0.050)), np.array((0.0, -0.036, 0.034))


def coat(name, back, belly):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    s = film.Nodes(m.node_tree)
    s.n.clear()
    at = s.new("Attribute", attribute_name="rest").outputs["Vector"]
    b = s.new("BsdfPrincipled")
    x, y, z = s.split(at)[:3]
    wild = s.mul(s.sub(s.noise(at, 60.0, 3), 0.5), 0.018)
    lie = s.noise(s.vec("MULTIPLY", at, (330.0, 90.0, 330.0)), 1.0, 3, 0.6, 0.5)
    col = s.mix(s.step(s.add(z, wild), 0.030, 0.016), film.lin(back), film.lin(belly))
    s.put(b.inputs["Base Color"], s.vec("SCALE", col, s.step(lie, 0.25, 0.75, 0.62, 1.25)))
    s.put(b.inputs["Roughness"], 0.8)
    b.inputs["Sheen Weight"].default_value = 0.6
    u = s.new("Bump")
    u.inputs["Strength"].default_value, u.inputs["Distance"].default_value = 0.8, 0.003
    s.put(u.inputs["Height"], lie)
    s.put(b.inputs["Normal"], u.outputs[0])
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])
    return m


class Rat(Beast):
    def __init__(self, kind="brown"):
        self.begin()
        back, belly, bare = KINDS[kind]
        fur, skin = coat("Coat", back, belly), plain("Bare", bare, 0.5)
        b = bmesh.new()
        egg(b, (0, 0.040, 0.043), (0.037, 0.050, 0.037))
        egg(b, (0, 0.000, 0.043), (0.031, 0.050, 0.031))
        limb(b, [(0, -0.030, 0.046), (0, -0.066, 0.053)], [0.027, 0.0195])
        limb(b, [(0, -0.070, 0.053), (0, -0.092, 0.049), (0, -0.112, 0.044)], [0.0195, 0.0140, 0.0072])
        for e in (-1, 1):
            egg(b, (e * 0.028, 0.046, 0.030), (0.017, 0.030, 0.026))
            egg(b, (e * 0.0085, -0.082, 0.049), (0.0110, 0.0140, 0.0115))
        self.add("body", one(b, 0.0017, 6), fur)
        for e, k in ((1, "L"), (-1, "R")):
            b = bmesh.new()
            stick(b, (e * 0.030, 0.050, 0.014), (e * 0.031, 0.044, 0.006), 0.010, 0.0065)
            stick(b, (e * 0.031, 0.054, 0.005), (e * 0.034, 0.014, 0.004), 0.0062, 0.0040)
            self.loose("foot" + k, b, skin)
            b = bmesh.new()
            stick(b, (e * 0.019, -0.034, 0.034), (e * 0.021, -0.040, 0.014), 0.0095, 0.0050)
            stick(b, (e * 0.021, -0.040, 0.014), (e * 0.020, -0.050, 0.004), 0.0048, 0.0040)
            self.loose("paw" + k, b, skin)
            b = bmesh.new()
            egg(b, (0, 0, 0), (0.0135, 0.0030, 0.0145), Matrix.Rotation(e * 0.62, 4, "Z") @ Matrix.Rotation(e * 0.42, 4, "Y") @ Matrix.Rotation(-0.25, 4, "X"), n=18)
            self.loose("ear" + k, b, skin, (e * 0.0165, -0.060, 0.0755))
            b = bmesh.new()
            egg(b, (0, 0, 0), (0.0040, 0.0044, 0.0044), n=14)
            self.loose("eye" + k, b, plain("Eye", "08060a", 0.04), (e * 0.0150, -0.0820, 0.0565))
        b = bmesh.new()
        egg(b, (0, -0.1185, 0.0445), (0.0036, 0.0030, 0.0030), n=10)
        self.loose("nose", b, plain("Nose", "d88c88", 0.4))
        b = bmesh.new()
        for e in (-1, 1):
            for i in range(3):
                stick(b, (e * 0.006, -0.110, 0.044), (e * (0.040 - 0.003 * i), -0.104 + 0.008 * i, 0.054 - 0.010 * i), 0.0005, 0.0002)
        self.loose("whiskers", b, plain("Whiskers", "e8e4e0", 0.4))
        b = bmesh.new()                                                       # (what it's found)
        egg(b, (0, 0, 0), (0.0150, 0.0085, 0.0105), Matrix.Rotation(0.4, 4, "Y"), n=12)
        self.loose("crust", b, plain("Crust", "d89a48", 0.8), (0.0, -0.070, 0.020))
        self.nu, self.nv = 40, 8
        f = [(i * self.nv + j, i * self.nv + (j + 1) % self.nv, (i + 1) * self.nv + (j + 1) % self.nv, (i + 1) * self.nv + j) for i in range(self.nu - 1) for j in range(self.nv)]
        self.put("tail", np.zeros((self.nu * self.nv, 3)), f, skin)
        self.finish("Rat")

    def shape(self, p):
        g = lambda k, d=0.0: p.get(k, d)                                     # noqa: E731
        co, r = self.rest.copy(), self.rest
        sit, run, gait = g("sit"), g("run"), g("gait") * TAU
        body = np.ones(len(r), bool)
        for k in ("footL", "footR", "tail"):
            body[self.part[k]] = False
        n = self.part["body"]
        head = np.zeros(len(r))
        head[n] = 1 - ease(r[n][:, 1], -0.066, -0.036)
        for k in ("earL", "earR", "eyeL", "eyeR", "nose", "whiskers"):
            head[self.part[k]] = 1.0
        ribs = np.exp(-(((r[n][:, 1] - 0.01) / 0.03) ** 2)) * 0.035 * g("breath")
        co[n, 0] *= 1 + ribs
        # Its paws: under it, or up at its mouth with what it's found
        for e, k in ((1, "L"), (-1, "R")):
            v = co[self.part["paw" + k]]
            v[:, 1] -= 0.020 * run * math.cos(gait + (0 if e > 0 else math.pi)) * (1 - ease(v[:, 2], 0.006, 0.034))
            v[:, 2] += 0.010 * run * max(0.0, -math.sin(gait + (0 if e > 0 else math.pi)))
            if sit > 0:
                v = turn(v, SHOULDER, Matrix.Rotation(math.radians(-(22 + 6 * math.sin(g("gnaw"))) * sit), 3, "X") @ Matrix.Scale(1 + 0.42 * sit, 3))
                v[:, 0] -= e * 0.018 * sit * ease(-v[:, 1], 0.040, 0.070)
            co[self.part["paw" + k]] = v
            v = co[self.part["foot" + k]]
            v[:, 1] -= 0.024 * run * math.cos(gait + (math.pi if e > 0 else 0))
            v[:, 2] += 0.010 * run * max(0.0, -math.sin(gait + (math.pi if e > 0 else 0)))
            co[self.part["foot" + k]] = v
        c = co[self.part["crust"]]
        mid = c.mean(0)
        co[self.part["crust"]] = (c - mid) * (1.0 if g("hold") > 0 else 0.0) + (mid if not g("hold") else np.array((0.0, -0.0790, -0.0045 + 0.0012 * math.sin(g("gnaw")))))
        def bend(co, at, ax, deg, w):
            if not np.any(deg):
                return co
            a, d = np.radians(deg) * w, co - at
            cs, sn = np.cos(a), np.sin(a)
            i, j = {"X": (1, 2), "Y": (2, 0), "Z": (0, 1)}[ax]
            d[:, i], d[:, j] = d[:, i] * cs - d[:, j] * sn, d[:, i] * sn + d[:, j] * cs
            return d + at
        co = bend(co, NAPE, "Z", g("yaw"), head)
        co = bend(co, NAPE, "X", g("nod") + 2.5 * math.sin(g("sniff")) + 44 * sit, head)
        lift = np.where(body, 1.0, 0.0)
        lift[n] = 1 - ease(r[n][:, 1], 0.046, 0.082) * 0.75
        co = bend(co, HAUNCH, "X", -58 * sit + 3 * run * math.sin(2 * gait), lift)
        co[:, 2] += (0.006 * run * abs(math.sin(gait)) + 0.004 * sit) * body
        # Its tail, along the ground behind it
        u = np.linspace(0, 1, self.nu)
        way = np.stack([0.030 * np.sin(g("swing") - 4.5 * u) * u ** 1.2 * (1 + 0.6 * run) + 0.05 * u * u, 0.082 + 0.175 * u, 0.026 * (1 - ease(u, 0.0, 0.30)) + 0.0045 + 0.010 * run * np.sin(math.pi * u)], -1)
        thick = 0.0066 * (1 - 0.86 * u)
        d = np.gradient(way, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        x = np.cross(d, (0, 0, 1.0))
        x /= np.linalg.norm(x, axis=1, keepdims=True)
        y = np.cross(x, d)
        v = np.arange(self.nv) / self.nv * TAU
        co[self.part["tail"]] = (way[:, None] + thick[:, None, None] * (np.cos(v)[None, :, None] * x[:, None] + np.sin(v)[None, :, None] * y[:, None])).reshape(-1, 3)
        t = math.radians(g("turn"))
        cs, sn = math.cos(t), math.sin(t)
        x, y = co[:, 0].copy(), co[:, 1].copy()
        co[:, 0], co[:, 1] = x * cs - y * sn + g("x"), x * sn + y * cs + g("y")
        return co


# ── What it does ─────────────────────────────────────────────────────────────

def nibbling(n=168, way=((0, 0, 0, 0),), up=(24, 88)):
    """Sniffs about, sits up with a crust from up[0] to up[1], freezes, dashes (way: (frame, x, y, turn)), sniffs there and comes back."""
    out = []
    for f in range(n):
        (x, y, t), far = going(f, n, way)
        _, then = going(f + 1, n, way) if f + 1 < n else (0, far)
        run = min(1.0, abs(then - far) / 0.030)
        a, b = up
        sit = keys(f, n, [(0, 0), (a, 0), (a + 4, 1), (b, 1), (b + 3, 0), (n - 1, 0)])
        still = keys(f, n, [(0, 0), (a + 22, 0), (a + 23, 1), (a + 33, 1), (a + 35, 0), (b - 9, 0), (b - 8, 1), (b, 1), (b + 1, 0)])                                # (it's heard something)
        out.append({"x": x, "y": y, "turn": t, "sit": sit, "hold": 1.0 if a + 1 <= f <= b else 0.0, "gnaw": f * 3.1 * (1 - still), "sniff": f * 2.3 * (1 - 0.9 * still), "gait": far / 0.085, "run": run,
                    "nod": 16 * (1 - sit) * (1 - run) * (0.5 + 0.5 * math.sin(f * 0.5)) + (8 * abs(math.sin(f * 1.55)) * (1 - still) - 8 * still) * sit,
                    "yaw": keys(f, n, [(0, 0), (6, 0), (9, 26), (15, 26), (18, -20), (a, 0), (a + 23, 0), (a + 25, 40), (a + 33, 40), (a + 35, 0), (b - 8, 0), (b - 6, -46), (b, -46), (b + 3, 0)]), "swing": f * 0.18 + 2 * run, "breath": math.sin(f * 1.25)})
    return out


ACTS = {"nibbling": nibbling}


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
        for d in pr.devices:
            d.use = d.type == "OPTIX"
        sc.cycles.device = "GPU"
    except Exception as e:
        print(e)
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.30, 0.30, 0.42, 1)
    sc.world = w
    me = bpy.data.meshes.new("g")
    me.from_pydata([(-3, -3, 0), (3, -3, 0), (3, 3, 0), (-3, 3, 0)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new("g", me)
    bpy.context.collection.objects.link(o)
    for at, e, c in (((-0.8, -1.0, 1.1), 26, (1, 0.8, 0.6)), ((1.0, 0.4, 0.7), 16, (0.5, 0.6, 1))):
        d = bpy.data.lights.new("l", "AREA")
        d.energy, d.size, d.color = e, 0.4, c
        o = bpy.data.objects.new("l", d)
        o.matrix_world = Matrix.Translation(at) @ (-Vector(at)).to_track_quat("-Z", "Y").to_matrix().to_4x4()
        bpy.context.collection.objects.link(o)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    eye = Vector((-0.42, -0.62, 0.26))
    cam.matrix_world = Matrix.Translation(eye) @ (Vector((0.0, 0.02, 0.05)) - eye).to_track_quat("-Z", "Y").to_matrix().to_4x4()
    cam.data.lens = 62
    bpy.context.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 600, 420
    a, rat = nibbling(way=((0, 0, 0, 0), (98, 0, 0, 0), (106, 0.10, 0.10, 100), (140, 0.10, 0.10, 100), (150, 0, 0, 0))), Rat()
    for i, f in enumerate((3, 12, 34, 50, 82, 102, 120, 146)):
        rat.stand(a[f], Matrix.Rotation(-0.5, 4, "Z"))
        sc.render.filepath = os.path.join(to, "rat_%d.png" % i)
        bpy.ops.render.render(write_still=True)
