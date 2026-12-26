# The pigeons who live in the menus' rooms (clips.py STAY, "bird"; crows at Halloween): one feathered skin from beak to tail, wings that fold and beat, legs that
# walk while the head keeps still and catches up. Filmed frame by frame as the people and the cats are (cast.py, cast_cat.py).
# Metres, standing on the ground at 0, facing -Y; L is its own left (+X). A pose: x, y, turn (where it's got to), lean (all of it, degrees; forward: down),
# neck, tilt (down), yaw, cock (its head to one side), thrust (its head forward), stepL, stepR (each foot: how far on, how high), open, beat (its wings), up, puff, lid.
# To see one: blender --background --factory-startup --python tools/blender/cast_bird.py -- <folder>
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
from cast_cat import Beast, blip, ease, egg, keys, limb, one, plain

TAU = math.tau
# Each kind's: its back, head, wings, the bars on them, its neck's two sheens, beak, feet, eyes
KINDS = {"pigeon": ("6c7690", "3c465c", "98a2b8", "262a38", ("2c9c74", "8c4098"), "3c3a40", "d0583c", "f08020"),
         "brown": ("8c6c5c", "6c4638", "b89880", "4c3028", ("4c8c6c", "a05870"), "4c3c38", "d0583c", "f09030"),
         "crow": ("1c1c26", "181822", "24242e", "14141a", ("20283c", "2c2038"), "24242a", "2c2a30", "ff7020")}
HIP, NECK, SKULL = np.array((0.0, 0.006, 0.080)), np.array((0.0, -0.045, 0.142)), np.array((0.0, -0.086, 0.221))


def feathers(name, back, head, wing, bar, sheen):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    s = film.Nodes(m.node_tree)
    s.n.clear()
    at = s.new("Attribute", attribute_name="rest").outputs["Vector"]
    b = s.new("BsdfPrincipled")
    x, y, z = s.split(at)[:3]
    side = s.math("ABSOLUTE", x)
    wild = s.mul(s.sub(s.noise(at, 40.0, 3), 0.5), 0.012)
    col = s.mix(s.step(s.add(z, wild), 0.176, 0.192), film.lin(back), film.lin(head))
    ring = s.mul(s.step(s.add(z, wild), 0.146, 0.158), s.step(s.add(z, wild), 0.200, 0.186))
    col = s.mix(s.mul(ring, 0.85), col, s.mix(s.step(s.add(z, s.mul(side, 0.6)), 0.176, 0.188), film.lin(sheen[1]), film.lin(sheen[0])))
    on_wing = s.step(side, 0.95, 1.0)                                        # (its wings are kept a metre off to their side: "rest")
    way = s.add(s.add(y, s.mul(z, 0.55)), wild)
    bars = s.math("MAXIMUM", s.step(s.math("ABSOLUTE", s.sub(way, 0.122)), 0.0085, 0.0055), s.step(s.math("ABSOLUTE", s.sub(way, 0.160)), 0.0095, 0.0065))
    bars = s.math("MAXIMUM", bars, s.step(way, 0.196, 0.204))
    col = s.mix(on_wing, col, s.mix(s.mul(bars, 0.92), film.lin(wing), film.lin(bar)))
    tail = s.mul(s.step(y, 0.180, 0.188), s.sub(1.0, on_wing))
    col = s.mix(tail, col, film.lin(bar))
    lie = s.noise(s.vec("MULTIPLY", at, (190.0, 46.0, 120.0)), 1.0, 3, 0.6, 0.5)
    s.put(b.inputs["Base Color"], s.vec("SCALE", col, s.step(lie, 0.25, 0.75, 0.72, 1.20)))
    s.put(b.inputs["Roughness"], s.sub(0.62, s.mul(ring, 0.30)))
    u = s.new("Bump")
    u.inputs["Strength"].default_value, u.inputs["Distance"].default_value = 0.6, 0.0035
    s.put(u.inputs["Height"], lie)
    s.put(b.inputs["Normal"], u.outputs[0])
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])
    return m


def stick(b, p, q, r0, r1):
    """A straight one, rounded off at both ends."""
    p, q = Vector(p), Vector(q)
    bmesh.ops.create_cone(b, segments=10, radius1=r0, radius2=r1, depth=(q - p).length, matrix=Matrix.Translation((p + q) / 2) @ (q - p).to_track_quat("Z", "Y").to_matrix().to_4x4())
    for at, r in ((p, r0), (q, r1)):
        egg(b, at, (r, r, r), n=10)


class Bird(Beast):
    def __init__(self, kind="pigeon"):
        self.begin()
        back, head, wing, bar, sheen, beak, feet, eyes = KINDS[kind]
        coat = feathers("Feathers", back, head, wing, bar, sheen)
        # Its body, neck and head, and the tail, in one
        b = bmesh.new()
        lean = Matrix.Rotation(-0.30, 4, "X")
        egg(b, (0, 0.012, 0.112), (0.056, 0.094, 0.054), lean)
        egg(b, (0, -0.036, 0.126), (0.049, 0.050, 0.050))
        limb(b, [tuple(NECK), (0, -0.070, 0.180), tuple(SKULL)], [0.038, 0.027, 0.0205])
        egg(b, tuple(SKULL), (0.0215, 0.0265, 0.0225))
        limb(b, [(0, 0.080, 0.092), (0, 0.130, 0.080)], [0.032, 0.020])
        for i in range(-2, 3):
            q = Matrix.Translation((0.011 * i, 0.150, 0.077 - 0.0015 * abs(i))) @ Matrix.Rotation(-0.055 * i, 4, "Z") @ Matrix.Rotation(-0.16, 4, "X")
            egg(b, (0, 0, 0), (0.0100, 0.066, 0.0060), q)
        self.add("body", one(b, 0.0022, 6), coat)
        # Wings, folded: the tips cross over the tail
        for e, k in ((1, "L"), (-1, "R")):
            b = bmesh.new()
            egg(b, (e * 0.0425, 0.022, 0.121), (0.0165, 0.080, 0.043), lean @ Matrix.Rotation(e * 0.16, 4, "Z") @ Matrix.Rotation(-e * 0.16, 4, "Y"))
            limb(b, [(e * 0.038, 0.060, 0.112), (e * 0.026, 0.120, 0.098), (e * 0.008, 0.172, 0.090)], [0.018, 0.013, 0.005])
            self.add("wing" + k, one(b, 0.0024, 5), coat)
        # Legs and toes
        for e, k in ((1, "L"), (-1, "R")):
            b = bmesh.new()
            stick(b, (e * 0.025, 0.010, 0.080), (e * 0.027, 0.012, 0.046), 0.0125, 0.0056)
            stick(b, (e * 0.027, 0.012, 0.046), (e * 0.027, 0.000, 0.007), 0.0056, 0.0046)
            for a in (-0.55, 0.0, 0.55):
                stick(b, (e * 0.027, 0.0, 0.006), (e * 0.027 + 0.032 * math.sin(a), -0.032 * math.cos(a), 0.003), 0.0044, 0.0026)
            stick(b, (e * 0.027, 0.0, 0.006), (e * 0.027, 0.018, 0.003), 0.0040, 0.0024)
            self.loose("leg" + k, b, plain("Feet", feet, 0.6))
        # Face
        for e, k in ((1, "L"), (-1, "R")):
            at = SKULL + (e * 0.0178, -0.0070, 0.0035)
            b = bmesh.new()
            egg(b, (0, 0, 0), (0.0046, 0.0064, 0.0064), n=16)
            self.loose("eye" + k, b, plain("Eye", eyes, 0.15, 0.0, 0.35), at)
            b = bmesh.new()
            egg(b, (e * 0.0030, 0, 0), (0.0026, 0.0034, 0.0034), n=12)
            self.loose("pupil" + k, b, plain("Pupil", "050508", 0.05), at)
        b = bmesh.new()
        q = Matrix.Translation((0, -0.1080, 0.2185)) @ Matrix.Rotation(math.radians(90 + 14), 4, "X")
        bmesh.ops.create_cone(b, segments=14, radius1=0.0078, radius2=0.0014, depth=0.030, cap_ends=True, matrix=q @ Matrix.Translation((0, 0, 0.012)))
        self.loose("beak", b, plain("Beak", beak, 0.4))
        if kind != "crow":
            b = bmesh.new()
            egg(b, (0, -0.1130, 0.2245), (0.0062, 0.0070, 0.0042), n=12)
            self.loose("cere", b, plain("Cere", "d8d4d0", 0.7))
        self.finish("Bird", {"wingL": (1.0, 0, 0), "wingR": (-1.0, 0, 0)})

    def shape(self, p):
        g = lambda k, d=0.0: p.get(k, d)                                     # noqa: E731
        co, r = self.rest.copy(), self.rest
        legs = np.zeros(len(r), bool)
        for e, k in ((1, "L"), (-1, "R")):
            on, lift = p.get("step" + k, (0.0, 0.0))
            v = co[self.part["leg" + k]]
            w = 1 - ease(v[:, 2], 0.010, 0.080)
            v[:, 1] -= on * w
            v[:, 2] += lift * w + g("tuck") * 0.030 * w
            v[:, 1] += g("tuck") * 0.040 * w
            legs[self.part["leg" + k]] = True
            # A wing: swung out from the shoulder, longer and broader, then beaten
            if g("open") > 0:
                o_, at = g("open"), np.array((e * 0.040, -0.036, 0.142))
                v = (co[self.part["wing" + k]] - at) * (1 - 0.35 * o_, 1 + 0.55 * o_, 1 + 0.15 * o_)
                flat = Matrix.Rotation(math.radians(e * 68 * o_), 3, "Y")                                   # (its flat side from beside it to under it)
                out = Matrix.Rotation(math.radians(-e * 78 * o_), 3, "Z")
                flap = Matrix.Rotation(math.radians(-e * (52 * g("beat") + 8) * o_), 3, "Y")
                co[self.part["wing" + k]] = v @ np.array(flap @ out @ flat).T + at
        body = ~legs
        head = np.zeros(len(r))
        n = self.part["body"]
        head[n] = ease(r[n][:, 2] - 0.35 * (r[n][:, 1] + 0.045), 0.146, 0.206)
        for k in ("eyeL", "eyeR", "pupilL", "pupilR", "beak", "cere"):
            if k in self.part:
                head[self.part[k]] = 1.0
        if g("puff"):
            v = co[n]
            v[:, 0] *= 1 + 0.20 * g("puff") * (1 - 0.6 * head[n])
            v[:, 2] += 0.012 * g("puff") * (1 - head[n])
            co[n] = v
            co[:, 2] -= 0.018 * g("puff") * head
        def bend(co, at, ax, deg, w):
            if not deg:
                return co
            a, d = np.radians(deg) * w, co - at
            c, s = np.cos(a), np.sin(a)
            i, j = {"X": (1, 2), "Y": (2, 0), "Z": (0, 1)}[ax]
            d[:, i], d[:, j] = d[:, i] * c - d[:, j] * s, d[:, i] * s + d[:, j] * c
            return d + at
        skull = ease(head, 0.45, 0.95)
        co = bend(co, SKULL, "X", g("tilt"), skull)
        co = bend(co, SKULL, "Y", g("cock"), skull)
        co = bend(co, NECK + (0, -0.020, 0), "Z", g("yaw"), head)
        co = bend(co, NECK, "X", g("neck"), head)
        co[:, 1] -= g("thrust") * head
        co = bend(co, HIP, "X", g("lean"), body.astype(float))
        co[:, 2] += g("bob") * body
        t = math.radians(g("turn"))
        c, s = math.cos(t), math.sin(t)
        x, y = co[:, 0].copy(), co[:, 1].copy()
        co[:, 0], co[:, 1] = x * c - y * s + g("x"), x * s + y * c + g("y")
        co[:, 2] += g("up")
        return co


# ── What it does ─────────────────────────────────────────────────────────────

def going(f, n, way):
    """Where it's got to by then: way, (frame, x, y, turn), round and round; and how far it's walked."""
    at = lambda f_: np.array([keys(f_ % n, n, [(q[0], q[k]) for q in way]) for k in (1, 2, 3)])                             # noqa: E731
    far = sum(float(np.linalg.norm(at(i + 1)[:2] - at(i)[:2]) + abs(at(i + 1)[2] - at(i)[2]) * 0.0011) for i in range(int(f)))
    return at(f), far


def afoot(far, step=0.052):
    """Its feet and head at so far along: the head stays where it is, then catches up."""
    q = far / step
    a, h = q * math.pi, q % 1.0
    feet = [(0.026 * math.cos(a + e), 0.017 * max(0.0, -math.sin(a + e))) for e in (0, math.pi)]
    return feet, 0.016 - 0.032 * h / 0.62 if h < 0.62 else -0.016 + 0.032 * float(ease(h, 0.62, 1.0))


def pecking(n=156, way=((0, 0, 0, 0),), pecks=(), looks=(), shoo=None):
    """About something to eat: walks round it, pecks at it, looks up; shoo: when it's had enough of the other one's elbows, or been given one."""
    out = []
    for f in range(n):
        (x, y, t), far = going(f, n, way)
        (_, _, _), then = going((f + 1) % n if f + 1 < n else f, n, way)
        moving = min(1.0, abs(then - far) / 0.012)
        feet, bob = afoot(far)
        peck = max([blip(f, n, q, 1, 0, 2) for q in pecks] or [0.0])
        low = max([keys(f, n, [(q - 5, 0), (q - 1, 0.72), (q + 3, 0.72), (q + 7, 0)]) for q in pecks] or [0.0])
        d = max(peck, low)
        look = [(0, 0)] + [(q, v) for q, v in looks]
        p = {"x": x, "y": y, "turn": t, "lean": 6 * moving + 46 * d, "neck": 80 * d, "tilt": 4 - 30 * d + 14 * peck, "yaw": keys(f, n, look) * (1 - d) if looks else 0.0,
             "cock": 14 * blip(f, n, (pecks[0] - 12) % n if pecks else 0, 1, 5, 1), "thrust": bob * moving * (1 - d) + 0.006 * peck, "stepL": feet[0], "stepR": feet[1], "bob": -0.004 * moving * abs(math.sin(far / 0.052 * math.pi))}
        if shoo is not None and 0 <= f - shoo < 8:
            q = (f - shoo) / 8
            p.update(up=0.10 * math.sin(math.pi * q), open=min(1.0, 3.2 * q, 3.2 * (1 - q)), beat=math.sin((f - shoo) * 2.5), lean=-14, tuck=math.sin(math.pi * q), neck=0.0, thrust=0.0)
        out.append(p)
    return out


def perched(n=132, look=0.0, puff=0.0):
    """Looks this way and that (never slowly), leans over to see down, sees to a wing, shakes itself out."""
    out = []
    for f in range(n):
        t = f / n * TAU
        preen = keys(f, n, [(0, 0), (58, 0), (63, 1), (88, 1), (92, 0)])
        shake = keys(f, n, [(0, 0), (94, 0), (97, 1), (104, 1), (110, 0)])
        down = keys(f, n, [(0, 0), (32, 0), (35, 1), (46, 1), (49, 0)])
        yaw = keys(f, n, [(0, 0), (10, 0), (11, -48), (18, -48), (19, -20), (24, -20), (25, 40), (32, 34), (52, 10), (58, 0), (112, 0), (113, 34), (120, 34), (121, -14), (131, 0)])
        out.append({"yaw": look + yaw * (1 - preen) * (1 - 0.7 * down) + 104 * preen + 22 * shake * math.sin(f * 2.6), "neck": 4 + 34 * down + 26 * preen, "tilt": 12 * down + 30 * preen + 9 * preen * math.sin(f * 2.2), "lean": 12 * down - 4 * preen,
                    "cock": 16 * blip(f, n, 13, 1, 4, 1) - 18 * blip(f, n, 38, 1, 5, 1) - 8 * preen, "puff": puff + 0.8 * shake + 0.25 * preen + 0.10 * math.sin(3 * t), "open": 0.16 * shake * abs(math.sin(f * 1.9)) + 0.10 * preen,
                    "beat": 0.4 * math.sin(f * 2.4), "stepL": (0.0, 0.016 * blip(f, n, 28, 1, 0, 1)), "stepR": (0.0, 0.016 * blip(f, n, 30, 1, 0, 1)), "bob": 0.002 * math.sin(4 * t)})
    return out


ACTS = {"pecking": pecking, "perched": perched}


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
    for at, e, c in (((-1.2, -1.4, 1.6), 60, (1, 0.8, 0.6)), ((1.5, 0.6, 1.0), 40, (0.5, 0.6, 1))):
        d = bpy.data.lights.new("l", "AREA")
        d.energy, d.size, d.color = e, 0.6, c
        o = bpy.data.objects.new("l", d)
        o.matrix_world = Matrix.Translation(at) @ (-Vector(at)).to_track_quat("-Z", "Y").to_matrix().to_4x4()
        bpy.context.collection.objects.link(o)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    eye = Vector((-0.62, -0.95, 0.42))
    cam.matrix_world = Matrix.Translation(eye) @ (Vector((0.13, 0, 0.12)) - eye).to_track_quat("-Z", "Y").to_matrix().to_4x4()
    cam.data.lens = 60
    bpy.context.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 760, 520
    two = [Bird("pigeon"), Bird("brown")]
    a = perched()
    b = pecking(120, ((0, 0, 0, 0), (30, 0, 0, 0), (52, 0.10, -0.12, 60), (90, 0.10, -0.12, 60), (112, 0, 0, 0)), (12, 18, 64, 71), ((26, 0), (30, 40), (38, 0)), 100)
    for i, (fa, fb) in enumerate(((0, 5), (12, 12), (40, 41), (75, 46), (100, 71), (116, 103), (30, 105), (64, 107))):
        two[0].stand(a[fa], Matrix.Translation((0, 0, 0)) @ Matrix.Rotation(-0.4, 4, "Z"))
        two[1].stand(b[fb], Matrix.Translation((0.32, 0.02, 0)) @ Matrix.Rotation(-0.7, 4, "Z"))
        sc.render.filepath = os.path.join(to, "bird_%d.png" % i)
        bpy.ops.render.render(write_still=True)
