# Organic shapes for the 3D models: parts melted together like clay, hollows carved out, the surface broken up, then
# brought back down to a triangle count the game likes. detail.py paints the fine detail on afterwards.
import math

import bpy
from mathutils import Matrix, Vector

import detail                               # noqa: F401


def use(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def change(o, kind, **props):
    use(o)
    m = o.modifiers.new(kind, kind)
    for k, v in props.items():
        setattr(m, k, v)
    bpy.ops.object.modifier_apply(modifier=m.name)


def join(objs):
    for o in objs[1:]:
        o.select_set(True)
    use(objs[0])
    for o in objs:
        o.select_set(True)
    if len(objs) > 1:
        bpy.ops.object.join()
    return bpy.context.view_layer.objects.active


def rough_up(o, amount, scale, seed=0):
    """Push the surface in and out with cloudy noise."""
    t = bpy.data.textures.new("Rough%d" % seed, "CLOUDS")
    t.noise_scale = scale
    t.noise_depth = 3
    empty = bpy.data.objects.new("At", None)
    empty.location = (seed * 1.7, seed * 0.9, seed * 2.3)
    bpy.context.collection.objects.link(empty)
    change(o, "DISPLACE", texture=t, strength=amount, mid_level=0.5, texture_coords="OBJECT", texture_coords_object=empty)
    bpy.data.objects.remove(empty)


def fuse(objs, voxel=0.02, smooth=4, carve=(), rough=(), faces=8000, resmooth=2):
    """The parts become one skin: melted (voxel = how fine), hollowed by the carve parts, smoothed, roughened
    [(amount, scale), ...] and brought down to about that many triangles."""
    from make_totems import own_place
    o = join(list(objs))
    change(o, "REMESH", mode="VOXEL", voxel_size=voxel)
    change(o, "SMOOTH", factor=0.5, iterations=smooth)
    for c in carve:
        use(o)
        m = o.modifiers.new("Cut", "BOOLEAN")
        m.operation, m.object, m.solver = "DIFFERENCE", c, "EXACT"
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.data.objects.remove(c)
    if carve:
        change(o, "REMESH", mode="VOXEL", voxel_size=voxel * 0.8)
        change(o, "SMOOTH", factor=0.5, iterations=resmooth)
    for i, (amount, scale) in enumerate(rough):
        rough_up(o, amount, scale, i + 1 + len(o.data.vertices) % 7)
    tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
    if tris > faces:
        change(o, "DECIMATE", ratio=faces / tris)
    use(o)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(60))
    for a in ("loc", "part"):
        if a in o.data.attributes:
            o.data.attributes.remove(o.data.attributes[a])
    own_place(o)
    return o


def both(fn):
    """fn(m) for the left side and its mirror image: all the parts it made."""
    out = []
    for m in (Matrix.Identity(4), Matrix.Scale(-1, 4, (1, 0, 0))):
        got = fn(m)
        out += got if isinstance(got, (list, tuple)) else [got]
    return out


def boulder(r, material, matrix, seed=0, group="Body", flat=0.8, faces=500):
    """A broken rock: a few overlapping chunks, sheared off and worn."""
    import random
    import bmesh
    from make_totems import add
    rng = random.Random(seed)
    bm = bmesh.new()
    for _ in range(26):   # (the hull of a scatter of points: big flat breaks, like real broken stone)
        v = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized() * r * rng.uniform(0.82, 1.08)
        v.z *= flat
        bm.verts.new(v)
    got = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=list({e for e in got["geom_interior"] + got["geom_unused"] if isinstance(e, bmesh.types.BMVert)}), context="VERTS")
    o = add(bm, material, group, matrix=matrix)
    return chip(o, r, faces, seed)


def chip(o, r, faces, seed=0):
    """A blocky shape worn like stone: rounded corners, chips, an uneven face."""
    from make_totems import own_place
    change(o, "REMESH", mode="VOXEL", voxel_size=r / 11.0)
    change(o, "SMOOTH", factor=0.5, iterations=2)
    rough_up(o, r * 0.2, r * 0.75, seed % 11 + 1)
    rough_up(o, r * 0.1, r * 0.22, seed % 7 + 3)
    tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
    if tris > faces:
        change(o, "DECIMATE", ratio=faces / tris)
    use(o)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(38))
    for a in ("loc", "part"):
        if a in o.data.attributes:
            o.data.attributes.remove(o.data.attributes[a])
    own_place(o)
    return o


def human_skull(bone, dark, gold=None, matrix=None, faces=9000, group="Body"):
    """A human skull about 1 tall, its face toward -Y, scowling."""
    from make_totems import ball, tube, box, at, put_parts
    made = put_parts()
    b = lambda r, x, y, z, s=(1, 1, 1), m=None: ball(r, bone, (m or Matrix.Identity(4)) @ Matrix.Translation((x, y, z)), group, s)
    t = lambda path, radii, m: tube(path, radii, bone, 12, matrix=m, group=group)
    parts = [b(0.4, 0, 0.06, 0.25, (0.98, 1.16, 0.95)), b(0.33, 0, -0.1, 0.24, (1.02, 0.9, 0.86)), b(0.2, 0, -0.24, -0.13, (0.92, 0.82, 0.74)),
             t([(0, -0.36, 0.17), (0, -0.425, 0.08), (0, -0.44, 0.02)], [0.055, 0.045, 0.028], Matrix.Identity(4))]

    def side(m):
        return [t([(0.03, -0.385, 0.145), (0.13, -0.40, 0.205), (0.25, -0.345, 0.235), (0.345, -0.2, 0.18), (0.36, -0.1, 0.1)], [0.05, 0.062, 0.058, 0.045, 0.03], m),
                t([(0.075, -0.385, -0.06), (0.17, -0.375, -0.055), (0.28, -0.3, -0.03), (0.355, -0.15, 0.0), (0.375, 0.05, 0.03)], [0.055, 0.062, 0.066, 0.045, 0.03], m),
                t([(0.35, -0.2, 0.17), (0.345, -0.24, 0.06), (0.3, -0.29, -0.02)], [0.035, 0.03, 0.045], m),
                t([(0.335, 0.03, -0.02), (0.325, -0.0, -0.2), (0.27, -0.12, -0.37), (0.15, -0.27, -0.43), (0.0, -0.33, -0.44)], [0.045, 0.062, 0.062, 0.06, 0.07], m),
                b(0.075, 0.07, -0.335, -0.44, (1, 0.9, 0.9), m)]
    parts += both(side)
    cuts = [box((0.5, 0.36, 0.105), bone, 0.0, Matrix.Translation((0, -0.26, -0.29)), group)]
    cuts += both(lambda m: [b(0.112, 0.165, -0.38, 0.065, (1.0, 1.5, 0.86), m @ Matrix.Translation((0.165, 0, 0.065)) @ Matrix.Rotation(0.3, 4, "Y") @ Matrix.Translation((-0.165, 0, -0.065))),
                            b(0.05, 0.028, -0.44, -0.06, (0.62, 1.6, 1.15), m), b(0.1, 0.4, -0.14, 0.13, (0.55, 1.5, 0.9), m), b(0.09, 0.27, -0.2, -0.17, (0.7, 1.5, 0.95), m)])
    fuse(parts, 0.0125, 9, cuts, [(0.02, 0.16), (0.008, 0.05)], faces)
    for s in (-1, 1):   # (the dark at the back of the sockets)
        ball(0.075, dark, Matrix.Translation((0.15 * s, -0.215, 0.065)), group, (1.0, 0.5, 0.85))
    ball(0.17, dark, Matrix.Translation((0, -0.13, -0.28)), group, (1.1, 0.9, 0.62))
    for row, z0, h in ((1, -0.2, 0.1), (-1, -0.365, 0.09)):   # teeth, set round the jaw
        for i in range(8):
            a = (i - 3.5) * 0.235
            w = 0.034 if abs(i - 3.5) < 1 else 0.03
            m = Matrix.Translation((0.215 * math.sin(a), -0.17 - 0.2 * math.cos(a) - (0.012 if row > 0 else 0), z0)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation((0.06 if i % 3 else -0.05) * row, 4, "Y")
            tube([(0, 0.01, h * 0.62 * row), (0, 0, h * 0.2 * row), (0, -0.004, -h * 0.3 * row), (0, 0, -h * 0.5 * row)], [w * 0.7, w, w * 0.98, w * 0.72],
                 gold if gold and row > 0 and i == 5 else bone, 8, matrix=m, group=group)
    return made(matrix)
