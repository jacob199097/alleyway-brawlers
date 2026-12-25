# The koi garden's fish, seen from above: assets/icons/koi.png, six of them (two across, three down), each lying along its cell with its head to the right.
# The game bends them as they swim (godot/scripts/duel/arena_life.gd, Koi).
#   blender --background --factory-startup --python tools/blender/render_koi.py -- [another file to write]
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector, noise

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(ARGS[0]) if ARGS else os.path.join(ROOT, "assets", "icons", "koi.png")
W, H = 512, 256                                      # a fish's cell
LONG = 0.93                                          # how much of it the fish fills
lin = lambda c: np.array([(int(c[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)])      # noqa: E731
SNOW, RED, INK, GOLD, SLATE, ROSE = (lin(c) for c in ("f6f0e6", "e23c1c", "1c1a26", "f2a82c", "7c98b4", "e87048"))
# What each is painted: its ground, then its patches (colour, how big, how many of them: higher is fewer, where from and to along it), its fins
KOI = [
    {"ground": SNOW, "patches": [(RED, 3.4, 0.02, 0.04, 0.95)], "fins": SNOW},                                             # kohaku
    {"ground": SNOW, "patches": [(RED, 3.2, 0.03, 0.05, 0.9), (INK, 6.5, 0.20, 0.25, 0.95)], "fins": SNOW},                # sanke
    {"ground": INK, "patches": [(RED, 3.3, -0.02, 0.0, 0.8), (SNOW, 4.2, 0.10, 0.1, 1.0)], "fins": SNOW * 0.6 + INK * 0.4},  # showa
    {"ground": GOLD, "patches": [(lin("ffd880"), 2.2, 0.05, 0.0, 1.0)], "fins": lin("ffc860")},                            # ogon
    {"ground": SLATE, "patches": [], "fins": ROSE, "sides": ROSE},                                                         # asagi
    {"ground": SNOW, "patches": [], "fins": SNOW, "crown": RED},                                                           # tancho
]


def smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


S_ = np.linspace(0, 1, 401)
wide = np.interp(S_, [0, 0.012, 0.04, 0.09, 0.17, 0.27, 0.38, 0.52, 0.68, 0.82, 0.93, 1], [0.0, 0.024, 0.044, 0.062, 0.080, 0.092, 0.095, 0.085, 0.062, 0.039, 0.024, 0.020])
for _ in range(40):
    wide[2:-2] = (wide[1:-3] + wide[2:-2] * 2 + wide[3:-1]) / 4
half = lambda s: float(np.interp(s, S_, wide))       # noqa: E731
NOSE, ROOT_X = 0.5, -0.27                            # (it's 1 long, its tail fin the last of it)


def new(name, verts, faces, cols, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    a = me.color_attributes.new("Paint", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.array(cols, np.float32).ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def skin(name, clear):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b = t.nodes["Principled BSDF"]
    c = t.nodes.new("ShaderNodeVertexColor")
    c.layer_name = "Paint"
    t.links.new(c.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.34
    if clear:
        t.links.new(c.outputs["Alpha"], b.inputs["Alpha"])
        b.inputs["Roughness"].default_value = 0.6
    return m


def fin(at, z, from_, to, long, how, paint, mat, seed, rays=9, notch=0.0, tilt=0.0):
    """A fan from at, between these two ways (0: to its head), its rays showing, thinner to its rim."""
    verts, faces, cols = [], [], []
    A, R = 60, 16
    for i in range(A + 1):
        t = i / A
        a = from_ + (to - from_) * t
        r = long * how(t) * (1 - notch * math.exp(-((t - 0.5) / 0.17) ** 2)) * (1 + 0.025 * math.sin(t * rays * math.tau))
        for j in range(R + 1):
            k = j / R
            q = r * (0.04 + 0.96 * k)
            wave = 0.010 * k * math.sin(t * 9 + seed)
            verts.append((at[0] + q * math.cos(a), at[1] + q * math.sin(a), z + tilt * k * long + wave))
            ray = 0.5 + 0.5 * math.cos(t * rays * math.tau * 2)
            c = paint * (0.62 + 0.38 * ray) * (1.0 - 0.10 * k)
            cols.append((*c, (0.97 - 0.42 * k) * (0.72 + 0.28 * ray)))
    for i in range(A):
        for j in range(R):
            p = i * (R + 1) + j
            faces.append((p, p + 1, p + R + 2, p + R + 1))
    return new("Fin", verts, faces, cols, mat)


def koi(n, how, body, fins):
    N, K = 260, 96
    verts, faces, cols = [], [], []
    lift = Vector((n * 7.3, n * 3.1, 0))
    for i in range(N + 1):
        s = i / N
        w = half(s)
        x = NOSE + (ROOT_X - NOSE) * s
        for j in range(K):
            a = math.tau * j / K
            y, z = math.cos(a), math.sin(a)
            hump = 1.05 if z > 0 else 0.8
            verts.append((x, y * w, z * w * hump))
            c = how["ground"].copy()
            up = smooth(-0.1, 0.45, z)
            for q, (paint, many, least, lo, hi) in enumerate(how["patches"]):
                v = noise.noise(Vector((x * many * 1.25, y * w * many * 2.0, q * 5.0)) + lift) + 0.10 * noise.noise(Vector((x * 22, y * w * 22, 3.0)) + lift)
                on = smooth(least, least + 0.035, v) * smooth(lo - 0.03, lo + 0.03, s) * (1 - smooth(hi - 0.03, hi + 0.03, s)) * up
                c = c * (1 - on) + paint * on
            if how.get("crown") is not None:
                d = math.hypot((x - 0.395) * 1.0, y * w * 1.15)
                on = 1 - smooth(0.036, 0.044, d + 0.006 * noise.noise(Vector((x * 30, y * w * 30, n))))
                c = c * (1 - on * up) + how["crown"] * on * up
            if how.get("sides") is not None:
                on = smooth(0.55, 0.85, abs(y)) * smooth(0.1, 0.2, s)
                c = c * (1 - on) + how["sides"] * on
            # Its scales: a net of little arcs, on its back from behind its gills to its tail
            if s > 0.235:
                size = 0.0165
                u, v = (s * (NOSE - ROOT_X)) / size, (math.asin(max(-1, min(1, y))) * max(w, 0.02)) / size
                row = math.floor(u)
                du, dv = u - row, (v + 0.5 * (row % 2)) % 1.0 - 0.5
                rim = abs(math.hypot(du - 0.0, dv * 1.25) - 0.80)
                net = 1 - smooth(0.05, 0.20, rim)
                c = c * (1 - (0.42 if how.get("sides") is not None else 0.24) * net * smooth(0.235, 0.30, s))
            gill = abs(s - 0.215 - 0.035 * (1 - y * y))
            c = c * (1 - 0.55 * (1 - smooth(0.003, 0.007, gill)) * smooth(0.25, 0.6, abs(y)))
            c = c * (0.70 + 0.30 * smooth(-0.3, 0.75, z)) * (1.0 - 0.25 * (1 - smooth(0.0, 0.03, s)))
            cols.append((*np.clip(c, 0, 1), 1.0))
    for i in range(N):
        for j in range(K):
            faces.append((i * K + j, i * K + (j + 1) % K, (i + 1) * K + (j + 1) % K, (i + 1) * K + j))
    got = [new("Koi", verts, faces, cols, body)]
    f = how["fins"]
    for e in (-1, 1):
        x = lambda s: NOSE + (ROOT_X - NOSE) * s                                                                           # noqa: E731
        got.append(fin((x(0.25), e * half(0.25) * 0.80), -0.012, e * 1.80, e * 2.86, 0.150, lambda t: 0.80 + 0.32 * math.sin(math.pi * min(1, t * 1.1 + 0.05)), f, fins, n + e, 9))
        got.append(fin((x(0.60), e * half(0.60) * 0.75), -0.016, e * 2.05, e * 2.85, 0.078, lambda t: 0.8 + 0.3 * math.sin(math.pi * t), f, fins, n + e + 4, 6))
        ball = bpy.ops.mesh.primitive_uv_sphere_add
        ball(radius=0.0115, location=(x(0.105), e * half(0.105) * 0.86, 0.020), segments=16, ring_count=10)
        o = bpy.context.object
        a = o.data.color_attributes.new("Paint", "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", np.tile(np.array([0.008, 0.008, 0.014, 1], np.float32), len(o.data.vertices)))
        o.data.materials.append(body)
        got.append(o)
        pts = [(x(0.02), e * 0.026, -0.004), (x(-0.012), e * 0.046, -0.008), (x(-0.006), e * 0.066, -0.010)]                # (its barbels)
        cu = bpy.data.curves.new("b", "CURVE")
        cu.dimensions, cu.bevel_depth = "3D", 0.0030
        sp = cu.splines.new("NURBS")
        sp.points.add(2)
        for p, q in zip(sp.points, pts):
            p.co = (*q, 1)
        sp.use_endpoint_u, sp.order_u = True, 3
        o = bpy.data.objects.new("Barbel", cu)
        m = bpy.data.materials.new("Barbel")
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*(how["ground"] * 0.7), 1)
        cu.materials.append(m)
        bpy.context.collection.objects.link(o)
        got.append(o)
    # Its tail: forked, long; its back fin: leaning, so that it shows from above
    got.append(fin((ROOT_X + 0.012, 0), 0.004, math.pi - 0.62, math.pi + 0.62, 0.236, lambda t: 0.90 + 0.10 * abs(t - 0.5) * 2, f, fins, n + 8, 11, 0.42))
    verts, faces, cols = [], [], []
    for i in range(61):
        t = i / 60
        s = 0.36 + 0.40 * t
        tall = 0.055 * math.sin(math.pi * min(1.0, t * 0.86 + 0.14)) ** 0.8
        for j in range(5):
            k = j / 4
            verts.append((NOSE + (ROOT_X - NOSE) * s - 0.035 * k * (0.4 + t), 0.006 + tall * 0.42 * k, half(s) * 1.03 + tall * 0.8 * k))
            ray = 0.5 + 0.5 * math.cos(t * 13 * math.tau)
            c = (f if how["ground"] is not INK else INK * 1.6) * (0.55 + 0.40 * ray)
            cols.append((*c, 0.96 - 0.3 * k))
    for i in range(60):
        for j in range(4):
            faces.append((i * 5 + j, i * 5 + j + 1, i * 5 + j + 6, i * 5 + j + 5))
    got.append(new("Back", verts, faces, cols, fins))
    at = ((n % 2) * W - W / 2, H - (n // 2) * H, 0)
    for o in got:
        o.scale = (W * LONG,) * 3
        o.location = [a * W * LONG + b for a, b in zip(o.location, at)]


bpy.ops.wm.read_factory_settings(use_empty=True)
body, fins = skin("Body", False), skin("Fins", True)
for n, how in enumerate(KOI):
    koi(n, how, body, fins)
s = bpy.context.scene
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
cam.data.type, cam.data.ortho_scale = "ORTHO", 2 * W
cam.data.clip_end = 4000
cam.location = (0, 0, 1000)
s.collection.objects.link(cam)
s.camera = cam
for way, power, size in (((0.55, -0.45, 0), 2.5, 0.35), ((-0.9, 0.7, 0), 0.7, 1.2)):
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy, sun.data.angle, sun.rotation_euler = power, size, way
    s.collection.objects.link(sun)
s.world = bpy.data.worlds.new("World")
s.world.use_nodes = True
s.world.node_tree.nodes["Background"].inputs[0].default_value = (0.62, 0.74, 0.80, 1)
s.world.node_tree.nodes["Background"].inputs[1].default_value = 0.55
s.render.engine = "CYCLES"
s.cycles.samples = 128
s.cycles.use_denoising = False
s.render.film_transparent = True
s.view_settings.view_transform = "Standard"
s.render.resolution_x, s.render.resolution_y = 2 * W * 2, 3 * H * 2                    # (twice as big, for its ink)
raw = os.path.join(bpy.app.tempdir, "koi.exr")
s.render.image_settings.file_format = "OPEN_EXR"
s.render.image_settings.color_mode = "RGBA"
s.render.filepath = raw
bpy.ops.render.render(write_still=True)
im = bpy.data.images.load(raw)
w, h = im.size
px = np.empty(w * h * 4, np.float32)
im.pixels.foreach_get(px)
px = px.reshape(h, w, 4)
rgb, al = px[..., :3], px[..., 3]                                                       # (with what shows through it taken out already: premultiplied)
# The comic's ink round it
big = al.copy()
for r in range(5):
    p = np.pad(big, 1)
    big = np.maximum.reduce([p[1:-1, 1:-1], p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]]) if r % 2 == 0 else np.maximum.reduce([p[a:a + h, b:b + w] for a in range(3) for b in range(3)])
ink = np.clip((big - 0.25) * 2.0, 0, 1) * 0.92
out_a = al + ink * (1 - al)
out = rgb + np.array([0.004, 0.005, 0.010], np.float32) * (ink * (1 - al))[..., None]
half_ = lambda a: (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4    # noqa: E731
out, out_a = half_(out), half_(out_a)
out = np.clip(out / np.maximum(out_a, 1e-4)[..., None], 0, 1)
out = np.where(out <= 0.0031308, out * 12.92, 1.055 * out ** (1 / 2.4) - 0.055)
g = bpy.data.images.new("koi", w // 2, h // 2, alpha=True)
g.alpha_mode = "STRAIGHT"
g.pixels.foreach_set(np.concatenate([out, out_a[..., None]], 2).astype(np.float32).ravel())
g.file_format = "PNG"
g.filepath_raw = OUT
g.save()
print("KOI: %s, %d KB" % (OUT, os.path.getsize(OUT) // 1024), flush=True)
