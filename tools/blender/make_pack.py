# Builds the foil pack the pack opening tears open (assets/models/pack.glb):
#   blender --background --factory-startup --python tools/blender/make_pack.py
# Then run godot/tools/sync_assets. godot/scripts/ui/pack_3d.gd shows it, with the clan's booster picture on it.
#
# The booster pictures (assets/<clan>_booster.png) are 3:4 with see-through sides, and the pack's outline is the
# picture's own: the mesh covers the whole picture, 1.5 wide and 2 tall, and only bulges where there is foil.
# Two parts, cut where the 2D pack is cut (pack_opening.gd STRIP): Strip (the top) and Body (the rest, front and
# back). The tear itself is a shader (pack_foil.gdshader), so the strip needs plenty of columns to curl.
import math
import os

import bpy
import bmesh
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


bpy.ops.wm.read_factory_settings(use_empty=True)
n = sheet("Strip", 0.0, STRIP, 14, (True, False)) + sheet("Body", STRIP, 1.0, 84, (True, False))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_yup=True, export_apply=True, export_animations=False)
print("PACK: %d triangles, %d KB" % (n, os.path.getsize(OUT) // 1024))
