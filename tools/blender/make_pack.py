# Builds the foil pack the pack opening tears open (assets/models/pack.glb):
#   blender --background --factory-startup --python tools/blender/make_pack.py
# and the foil's fine creases as a picture (assets/surfaces/small/foil_crinkle.webp: red and green lean the light, blue
# is the shade down in the folds). Then run godot/tools/sync_assets. godot/scripts/ui/pack_3d.gd shows it, with the clan's booster picture on it.
#
# The booster pictures (assets/<clan>_booster.png) are 3:4 with see-through sides, and the pack's outline is the
# picture's own: the mesh covers the whole picture, 1.5 wide and 2 tall, and only bulges where there is foil.
# Two parts, cut where the 2D pack is cut (pack_opening.gd STRIP): Strip (the top) and Body (the rest, front and
# back). The tear itself is a shader (pack_foil.gdshader), so the strip needs plenty of columns to curl.
import math
import os

import bpy
import bmesh
import numpy as np
from mathutils import Vector, noise

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(ROOT, "assets", "models", "pack.glb")
W, H = 1.5, 2.0
STRIP = 0.105              # (of the height, from the top: the same as pack_opening.gd)
EDGE = 0.145               # where the foil starts, each side (of the width)
CRIMP = 0.052              # the crimped ends (of the height)
COLS = 96


def smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def bulge(u, v):
    """How far the foil stands off the middle at u, v (0 to 1, v down): cards inside, creases toward the edges."""
    side = min(u - EDGE, 1.0 - EDGE - u) / (0.5 - EDGE)
    if side <= 0.0:
        return 0.0
    end = min(v - CRIMP, 1.0 - CRIMP - v)
    if end <= 0.0:                               # the crimp: pressed flat into fine ribs
        return 0.006 + 0.007 * math.cos(u * math.tau * 46.0)
    pillow = smooth(0.0, 0.42, side) ** 0.8 * smooth(0.0, 0.17, end) ** 0.9
    # Creases run in from the sides and the crimps, where the foil is pulled tight; flat over the cards
    rim = (1.0 - smooth(0.05, 0.55, side)) * smooth(0.0, 0.06, side) + (1.0 - smooth(0.02, 0.13, end)) * smooth(0.0, 0.02, end)
    p = Vector((u * 5.0, v * 9.0, 0.0))
    crease = noise.noise(Vector((u * 7.0, v * 34.0, 2.0))) * 0.6 + noise.noise(Vector((u * 40.0, v * 10.0, 7.0))) * 0.5
    dent = noise.noise(p) * 0.012 + noise.noise(p * 2.7) * 0.006
    return 0.012 + 0.125 * pillow + dent * pillow + 0.022 * crease * min(1.0, rim)


def sheet(name, top, bottom, rows, faces):
    """Part of the pack between two heights (0 to 1, from the top), its front and back."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UV")
    for front in faces:
        grid = []
        for r in range(rows + 1):
            v = top + (bottom - top) * r / rows
            grid.append([bm.verts.new(((u - 0.5) * W, -bulge(u, v) if front else bulge(1.0 - u, v), (0.5 - v) * H))
                         for u in (c / COLS for c in range(COLS + 1))])
        for r in range(rows):
            for c in range(COLS):
                quad = (grid[r][c], grid[r + 1][c], grid[r + 1][c + 1], grid[r][c + 1])
                f = bm.faces.new(quad if front else tuple(reversed(quad)))
                f.smooth = True
                for loop in f.loops:
                    x, z = loop.vert.co.x, loop.vert.co.z
                    loop[uv].uv = (x / W + 0.5, z / H + 0.5)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    m = bpy.data.materials.new(name + "Foil")
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return sum(len(p.vertices) - 2 for p in me.polygons)


def crinkle(path, w=1024, h=1366):
    """Every fold too fine for the mesh: creases pulled in from the seams, the cards' edges showing through, the crimps' ribs."""
    r = np.random.default_rng(7)
    v, u = np.meshgrid((np.arange(h) + 0.5) / h, (np.arange(w) + 0.5) / w, indexing="ij")

    def lumps(fx, fy):
        g = r.standard_normal((int(fy) + 3, int(fx) + 3))
        x, y = u * fx, v * fy
        i, j = x.astype(int), y.astype(int)
        a, b = x - i, y - j
        a, b = a * a * a * (a * (a * 6 - 15) + 10), b * b * b * (b * (b * 6 - 15) + 10)
        return (g[j, i] * (1 - a) + g[j, i + 1] * a) * (1 - b) + (g[j + 1, i] * (1 - a) + g[j + 1, i + 1] * a) * b
    side = np.clip(np.minimum(u - EDGE, 1 - EDGE - u) / (0.5 - EDGE), 0, 1)
    end = np.clip(np.minimum(v - CRIMP, 1 - CRIMP - v), 0, 1)
    warp = lumps(6, 8) * 0.012
    z = np.zeros((h, w))

    def fold(x0, y0, a, l, deep, wide):
        """A crease from x0, y0, dying away along a: sharp on one side, soft on the other."""
        dx, dy = (u - x0) * W + warp, (v - y0) * H + warp
        along, off = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)
        off = off + 0.02 * np.sin(along * 9 + x0 * 40)
        wd = wide * (0.35 + np.clip(along / l, 0, 1))
        k = np.clip(1 - along / l, 0, 1) ** 1.3 * (along > -0.02) * np.clip((along + 0.02) / 0.05, 0, 1)
        z[...] += deep * k * np.exp(-np.abs(off) / wd * np.where(off > 0, 1.0, 2.6))
    for _ in range(64):                          # from the seams down the sides
        left = r.random() < 0.5
        fold(EDGE if left else 1 - EDGE, r.uniform(0.06, 0.94), (0 if left else math.pi) + r.normal(0, 0.42), r.uniform(0.10, 0.42), r.choice((-1, 1)) * r.uniform(0.004, 0.013), r.uniform(0.008, 0.024))
    for _ in range(56):                          # from the crimps, where it's gathered
        up = r.random() < 0.5
        fold(r.uniform(EDGE + 0.02, 1 - EDGE - 0.02), 1 - CRIMP if up else CRIMP, (-1 if up else 1) * math.pi / 2 + r.normal(0, 0.3), r.uniform(0.10, 0.45), r.choice((-1, 1)) * r.uniform(0.004, 0.014), r.uniform(0.008, 0.022))
    for _ in range(22):                          # and a few across the middle, from being carried about
        fold(r.uniform(0.25, 0.75), r.uniform(0.15, 0.85), r.uniform(0, math.tau), r.uniform(0.08, 0.3), r.choice((-1, 1)) * r.uniform(0.002, 0.006), r.uniform(0.006, 0.016))
    z += 0.0035 * lumps(9, 13) * np.minimum(1, side * 3) + 0.0010 * lumps(36, 48) + 0.00035 * lumps(150, 200)
    box = np.maximum(np.abs(u - 0.5) * W - 0.415, np.abs(v - 0.5) * H - 0.80)      # the cards inside
    z += 0.010 * np.clip(-box / 0.022, 0, 1) ** 0.6
    ribs = np.cos(u * math.tau * 46.0)
    flat = end <= 0
    z = np.where(flat, 0.005 * np.sign(ribs) * np.abs(ribs) ** 0.5 + 0.0009 * np.sin(v * math.tau * 150), z)
    gy, gx = np.gradient(z, H / h, W / w)
    soft = z.copy()
    for _ in range(3):                           # (how far down a place is from what's round it)
        for ax in (0, 1):
            k = 17
            c = np.cumsum(np.pad(soft, [(k, k) if ax == a else (0, 0) for a in (0, 1)], mode="edge"), axis=ax)
            soft = (np.take(c, range(2 * k - 1, 2 * k - 1 + soft.shape[ax]), axis=ax) - np.take(c, range(0, soft.shape[ax]), axis=ax)) / (2 * k - 1)
    shade = np.clip(0.80 + (z - soft) * 42, 0, 1)
    n = np.stack((-gx, gy, np.ones_like(gx)), -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    out = np.ones((h, w, 4), np.float32)
    out[..., 0], out[..., 1], out[..., 2] = n[..., 0] * 0.5 + 0.5, n[..., 1] * 0.5 + 0.5, shade
    im = bpy.data.images.new("crinkle", w, h)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(out[::-1].astype(np.float32).ravel())
    im.filepath_raw, im.file_format = path, "WEBP"
    im.save(quality=92)
    print("CRINKLE: %d KB" % (os.path.getsize(path) // 1024))


bpy.ops.wm.read_factory_settings(use_empty=True)
crinkle(os.path.join(ROOT, "assets", "surfaces", "small", "foil_crinkle.webp"))
n = sheet("Strip", 0.0, STRIP, 14, (True, False)) + sheet("Body", STRIP, 1.0, 84, (True, False))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_yup=True, export_apply=True, export_animations=False)
print("PACK: %d triangles, %d KB" % (n, os.path.getsize(OUT) // 1024))
