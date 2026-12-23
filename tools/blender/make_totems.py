# Builds the 3D clan totems (the clans' emblems as sculptures) and writes them to assets/models/<clan>.glb:
#   blender --background --factory-startup --python tools/blender/make_totems.py -- [clan ...] [--preview <folder>]
# Then run godot/tools/sync_assets. The game shows them with godot/scripts/duel/totem.gd.
# Each totem fits in a sphere of about radius 1.1, standing up, its front toward -Y (+Z in Godot).
# Parts whose name starts with Flame / Orbit / Wheel are moved by the game; the rest is joined into Body.
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy                                  # noqa: E402
import bmesh                                # noqa: E402
from mathutils import Matrix, Vector        # noqa: E402
import detail                               # noqa: E402
import sculpt                               # noqa: E402

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(ROOT, "assets", "models")
TAU = math.tau


# ── Helpers ──────────────────────────────────────────────────────────────────

def mat(name, color, metal=0.0, rough=0.5, glow=None, power=1.0, alpha=1.0, kind=None):
    """A plain material; detail.py turns it into a finely detailed one of its kind (guessed from its name)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if glow:
        b.inputs["Emission Color"].default_value = (*glow, 1.0)
        b.inputs["Emission Strength"].default_value = power
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    spec = {"kind": kind or detail.kind_of(name, metal, power, glow), "color": list(color), "metal": metal, "rough": rough, "power": power, "alpha": alpha}
    if glow:
        spec["glow"] = list(glow)
    m["spec"] = spec
    return m


def own_place(o, turned=False):
    """Where each point is on its own part, the part's long way along Z (for grain and weave), and a random number
    for the part. Kept with the mesh until detail.py has painted it."""
    me = o.data
    n = len(me.vertices)
    if "loc" not in me.attributes:
        co = [v.co.copy() for v in me.vertices]
        if not turned and n:
            size = [max(c[i] for c in co) - min(c[i] for c in co) for i in range(3)]
            z = size.index(max(size))
            co = [Vector((c[(z + 1) % 3], c[(z + 2) % 3], c[z])) for c in co]
        elif n:   # (something turned: a tall one's grain runs up it, a wide one's round it)
            wide = max(Vector((c.x, c.y)).length for c in co)
            if wide * 1.2 > max(c.z for c in co) - min(c.z for c in co):
                co = [Vector((Vector((c.x, c.y)).length, c.z, math.atan2(c.y, c.x) * wide)) for c in co]
        a = me.attributes.new("loc", "FLOAT_VECTOR", "POINT")
        a.data.foreach_set("vector", [x for c in co for x in c])
    a = me.attributes.new("part", "FLOAT", "POINT")
    own_place.count += 1
    a.data.foreach_set("value", [own_place.count * 0.6180339 % 1.0] * n)


own_place.count = 0


def add(bm, material, group="Body", bevel=0.0, smooth=False, matrix=None, turned=False):
    """A bmesh becomes an object: bevelled, smooth or faceted, placed by matrix."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(group)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    o = bpy.data.objects.new(group, me)
    bpy.context.collection.objects.link(o)
    o["group"] = group
    if bevel > 0.0:
        mod = o.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(35)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    if bevel > 0.0:
        bpy.ops.object.modifier_apply(modifier="Bevel")
    if smooth:
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    own_place(o, turned)
    if matrix is not None:
        o.data.transform(matrix)
        if matrix.determinant() < 0.0:   # (mirrored: turned right side out again)
            o.data.flip_normals()
    return o


def curve(points, n):
    """n + 1 points along a smooth line through these."""
    p = [Vector(v) for v in points]
    p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]
    out = []
    for i in range(n + 1):
        t = i / n * (len(p) - 3)
        k = min(int(t), len(p) - 4)
        t -= k
        a, b, c, d = p[k:k + 4]
        out.append(((b * 2) + (c - a) * t + (a * 2 - b * 5 + c * 4 - d) * t * t + (b * 3 - a - c * 3 + d) * t ** 3) / 2)
    return out


def at(x=0, y=0, z=0, turn=0.0, scale=1.0, flip=False):
    """Place a part: turn is clockwise seen from the front, flip mirrors it left to right."""
    m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(turn, 4, "Y") @ Matrix.Scale(scale, 4)
    return Matrix.Scale(-1, 4, (1, 0, 0)) @ m if flip else m


def plate(points, depth, material, bevel=0.02, matrix=None, group="Body"):
    """A flat shape (x, z points) with thickness."""
    bm = bmesh.new()
    front = [bm.verts.new((x, -depth / 2, z)) for x, z in points]
    back = [bm.verts.new((x, depth / 2, z)) for x, z in points]
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    n = len(points)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front[i], back[i], back[j], front[j]))
    return add(bm, material, group, bevel, matrix=matrix)


def gem(points, depth, material, centre=(0, 0), matrix=None, group="Body"):
    """A cut-stone shape: the outline rises to a point over its centre, front and back."""
    bm = bmesh.new()
    rim = [bm.verts.new((x, 0, z)) for x, z in points]
    f = bm.verts.new((centre[0], -depth / 2, centre[1]))
    b = bm.verts.new((centre[0], depth / 2, centre[1]))
    for i in range(len(rim)):
        j = (i + 1) % len(rim)
        bm.faces.new((rim[i], rim[j], f))
        bm.faces.new((rim[j], rim[i], b))
    return add(bm, material, group, matrix=matrix)


def lathe(profile, material, steps=40, smooth=True, matrix=None, group="Body"):
    """A profile of (radius, height) turned about the Z axis."""
    if smooth:
        steps = max(steps, 24)
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r < 1e-4:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(TAU * i / steps), r * math.sin(TAU * i / steps), z)) for i in range(steps)])
    for a, b in zip(rings, rings[1:]):
        for i in range(steps):
            j = (i + 1) % steps
            if len(a) == 1 and len(b) == 1:
                continue
            if len(a) == 1:
                bm.faces.new((a[0], b[j], b[i]))
            elif len(b) == 1:
                bm.faces.new((a[i], a[j], b[0]))
            else:
                bm.faces.new((a[i], a[j], b[j], b[i]))
    return add(bm, material, group, smooth=smooth, matrix=matrix, turned=True)


FACE_FRONT = Matrix.Rotation(math.pi / 2, 4, "X")   # a lathe's axis turned toward the viewer


def tube(path, radii, material, sides=10, smooth=True, matrix=None, group="Body", flat=1.0):
    """A tube along a path of 3D points, its radius changing along the way."""
    if smooth and len(path) > 3:   # (bends drawn as curves, not corners)
        n = (len(path) - 1) * 3
        spots = curve([(i, r, 0) for i, r in enumerate(radii)], n)
        path, radii = curve(path, n), [max(0.001, p.y) for p in spots]
    bm = bmesh.new()
    loc = bm.verts.layers.float_vector.new("loc")   # (round it and along it, so grain and weave follow the bends)
    pts = [Vector(p) for p in path]
    rings = []
    gone = 0.0
    up = Vector((0, 1, 0))
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        side = d.cross(up)
        if side.length < 1e-3:
            side = d.cross(Vector((1, 0, 0)))
        side.normalize()
        up2 = side.cross(d).normalized()
        r = max(radii[i], 1e-3)
        rings.append([bm.verts.new(p + side * r * math.cos(TAU * k / sides) + up2 * r * flat * math.sin(TAU * k / sides)) for k in range(sides)])
        gone += (p - pts[i - 1]).length if i else 0.0
        for k, v in enumerate(rings[-1]):
            v[loc] = (r * math.cos(TAU * k / sides), r * math.sin(TAU * k / sides), gone)
    for a, b in zip(rings, rings[1:]):
        for k in range(sides):
            j = (k + 1) % sides
            bm.faces.new((a[k], a[j], b[j], b[k]))
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))
    return add(bm, material, group, smooth=smooth, matrix=matrix)


def ring(radius, thick, material, matrix=None, group="Body", steps=72, sides=10, flat=1.0, start=0.0, end=TAU):
    """A ring (or an arc of one) facing the viewer."""
    whole = abs(end - start - TAU) < 1e-4
    bm = bmesh.new()
    rings = []
    count = steps if whole else steps + 1
    for i in range(count):
        a = start + (end - start) * i / steps
        c = Vector((math.cos(a), 0, math.sin(a)))
        rings.append([bm.verts.new(c * (radius + thick * math.cos(TAU * k / sides)) + Vector((0, thick * flat * math.sin(TAU * k / sides), 0)))
                      for k in range(sides)])
    for i in range(count if whole else count - 1):
        a, b = rings[i], rings[(i + 1) % count]
        for k in range(sides):
            j = (k + 1) % sides
            bm.faces.new((a[k], a[j], b[j], b[k]))
    if not whole:
        bm.faces.new(rings[0])
        bm.faces.new(list(reversed(rings[-1])))
    return add(bm, material, group, smooth=sides > 6, matrix=matrix)


BALL = [10, 6]             # a small ball's segments (make_cast.py wants them rounder)


def ball(radius, material, matrix=None, group="Body", scale=(1, 1, 1), facets=0):
    bm = bmesh.new()
    if facets:
        bmesh.ops.create_icosphere(bm, subdivisions=facets, radius=radius)
    else:
        bmesh.ops.create_uvsphere(bm, u_segments=28 if radius > 0.03 * (1 if BALL[0] > 10 else 2.7) else BALL[0], v_segments=18 if radius > 0.03 * (1 if BALL[0] > 10 else 2.7) else BALL[1], radius=radius)
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    return add(bm, material, group, smooth=not facets, matrix=matrix)


def box(size, material, bevel=0.02, matrix=None, group="Body"):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    return add(bm, material, group, bevel, matrix=matrix)


def fire(height, width, colour=(1.0, 0.27, 0.0), matrix=None, group="Flame", name="Fire"):
    """A flame standing on the origin: three crossed sheets the game draws burning (flame3d.gdshader)."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    fire.count += 1
    for k in range(3):
        a = math.pi * k / 3
        c, s = math.cos(a) * width / 2, math.sin(a) * width / 2
        v = [bm.verts.new(p) for p in ((-c, -s, 0), (c, s, 0), (c, s, height), (-c, -s, height))]
        for loop, (x, y) in zip(bm.faces.new(v).loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            loop[uv].uv = (fire.count % 7 + 0.05 + 0.9 * x, y)   # (the whole part is which flame it is: each its own flicker)
    me = bpy.data.meshes.new(group)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat(name, colour, 0.0, 1.0, colour, 1.0))
    o = bpy.data.objects.new(group, me)
    bpy.context.collection.objects.link(o)
    o["group"] = group
    if matrix is not None:
        me.transform(matrix)
    return o


fire.count = 0


def star(points, outer, inner, turn=0.0):
    return [((outer if i % 2 == 0 else inner) * math.sin(turn + math.pi * i / points),
             (outer if i % 2 == 0 else inner) * math.cos(turn + math.pi * i / points)) for i in range(points * 2)]


def spike(length, width, tail=0.25):
    """A blade's outline pointing up from the origin."""
    return [(0, length), (width / 2, length * 0.2), (0, -length * tail), (-width / 2, length * 0.2)]


# ── The clans ────────────────────────────────────────────────────────────────

def bolt(x, z, y, r, material, matrix=None, group="Body"):
    """A hexagon bolt head on a washer, facing the viewer."""
    m = (matrix or Matrix.Identity(4)) @ at(x, y, z) @ FACE_FRONT
    lathe([(0, 0.35 * r), (1.45 * r, 0.35 * r), (1.55 * r, 0.1 * r), (1.55 * r, -0.2 * r), (0, -0.2 * r)], material, 16, matrix=m, group=group)
    lathe([(0, 1.15 * r), (0.8 * r, 1.15 * r), (r, 0.95 * r), (r, 0.2 * r), (0, 0.2 * r)], material, 6, False, m, group)


def militia():
    lime = mat("LimePaint", (0.27, 0.6, 0.03), 0.6, 0.34, kind="paint")
    steel = mat("GunSteel", (0.085, 0.1, 0.075), 0.95, 0.36)
    bright = mat("WornSteel", (0.42, 0.45, 0.4), 1.0, 0.3)
    hot = mat("LimeGlow", (0.5, 1.0, 0.1), 0.0, 0.5, (0.42, 1.0, 0.04), 1.1)
    # The shield: stepped armour plate with a machined rim, bolted down
    lathe([(0.0, 0.03), (0.5, 0.03), (0.53, 0.055), (0.7, 0.055), (0.72, 0.03), (0.78, 0.03), (0.8, 0.075), (0.87, 0.085), (0.92, 0.06), (0.93, 0.0), (0.92, -0.05), (0.0, -0.05)],
          steel, 96, matrix=at(0, 0.1, 0) @ FACE_FRONT)
    ring(0.755, 0.014, hot, at(0, 0.062, 0), sides=8, steps=96)
    ring(0.905, 0.02, bright, at(0, 0.03, 0), sides=10, steps=96)
    for a in range(12):   # armour segments round the plate, with gaps between
        t = TAU * a / 12 + TAU / 24
        arc = [(r * math.sin(t + s), r * math.cos(t + s)) for r, order in ((0.695, 1), (0.545, -1)) for s in [k * order * 0.055 for k in range(-4, 5)]]
        plate(arc, 0.05, lime if a % 3 == 1 else steel, 0.008, at(0, 0.035, 0))
        bolt(0.62 * math.sin(t), 0.62 * math.cos(t), 0.012, 0.018, bright)
    for a in range(48):
        t = TAU * a / 48
        if a % 4 == 0:
            box((0.018, 0.03, 0.07), hot, 0.004, at(0.835 * math.sin(t), 0.012, 0.835 * math.cos(t), t))
        else:
            box((0.01, 0.03, 0.035), bright, 0.0, at(0.835 * math.sin(t), 0.016, 0.835 * math.cos(t), t))
    # The star: a steel one behind, the painted one on it, its facets framed
    plate(star(5, 0.5, 0.215), 0.07, steel, 0.015, at(0, -0.02, 0.02))
    ring(0.505, 0.018, bright, at(0, -0.005, 0.02), sides=8)
    gem(star(5, 0.43, 0.175), 0.4, lime, matrix=at(0, -0.06, 0.02))
    for i in range(5):
        t = TAU * i / 5
        tube([(0.42 * math.sin(t), -0.075, 0.02 + 0.42 * math.cos(t)), (0, -0.268, 0.02)], [0.008, 0.012], bright, 6)
    ball(0.05, bright, at(0, -0.262, 0.02), scale=(1, 0.6, 1))
    ball(0.028, hot, at(0, -0.292, 0.02), scale=(1, 0.6, 1))
    # Wings: feathers of armour, each a blade with a spine, layered over one another
    for flip in (False, True):
        for i, (length, z) in enumerate(((0.80, 0.22), (0.70, 0.09), (0.59, -0.04), (0.47, -0.17), (0.34, -0.29))):
            m = at(0.4 - 0.012 * i, -0.055 - 0.028 * (4 - i), z, 0.0, 1.0, flip)
            f = [(0.0, 0.03), (length * 0.55, 0.245), (length, 0.36), (length * 0.93, 0.25), (length * 0.7, 0.145), (0.06, -0.085)]
            plate(f, 0.045, lime, 0.012, m)
            plate([(0.02, 0.035), (length * 0.55, 0.25), (length * 1.0, 0.365), (length * 0.5, 0.265), (0.0, 0.055)], 0.062, bright, 0.006, m)
            tube([(0.04, -0.028, -0.02), (length * 0.6, -0.03, 0.185), (length * 0.9, -0.026, 0.29)], [0.011, 0.009, 0.004], steel, 6, matrix=m)
            for k in range(3):
                q = 0.2 + 0.2 * k
                tube([(length * q, -0.024, 0.26 * q), (length * q + 0.045, -0.024, 0.26 * q - 0.055)], [0.005, 0.003], steel, 5, matrix=m)
            bolt(0.045, -0.012, -0.03, 0.017, bright, m)
        box((0.09, 0.12, 0.62), steel, 0.025, at(0.42, -0.06, -0.03, -0.06, flip=flip))
        for z in (0.2, -0.03, -0.26):
            bolt(0.42, z, -0.128, 0.02, bright, at(flip=flip))
    # Spear points, up and down, on steel sockets
    for turn in (0.0, math.pi):
        k = 1.0 if turn == 0.0 else 0.95
        m = Matrix.Rotation(turn, 4, "Y") @ at(0, -0.08, 0.5, 0, k)
        gem([(0, 0.6), (0.15, 0.02), (0.05, 0.12), (0, 0.3), (-0.05, 0.12), (-0.15, 0.02)], 0.2, lime, (0, 0.36), m)
        gem([(0, 0.66), (0.19, -0.03), (0.05, 0.1), (0, 0.24), (-0.05, 0.1), (-0.19, -0.03)], 0.1, bright, (0, 0.36), m @ at(0, 0.03, 0))
        box((0.12, 0.13, 0.14), steel, 0.025, m @ at(0, 0.03, 0.1))
        bolt(0, 0.1, -0.04, 0.022, bright, m)


def shard(length, width, material, matrix, group="Body", sides=6, foot=0.08):
    """A six-sided crystal: a waist, shoulders cut unevenly, a point off its middle."""
    bm = bmesh.new()
    shard.count += 1
    k = shard.count
    rows = []
    for z, r in ((-foot * length, 0.35), (length * 0.12, 0.92), (length * 0.55, 1.0), (length * 0.74, 0.78)):
        rows.append([bm.verts.new((width / 2 * r * math.cos(TAU * i / sides) * (1 + 0.1 * math.sin(i * 2.1 + k)), width / 2 * r * math.sin(TAU * i / sides) * (1 + 0.1 * math.cos(i * 1.7 + k)),
                                   z + (length * 0.09 * math.sin(i * 2.6 + k) if z > length * 0.3 else 0))) for i in range(sides)])
    tip = bm.verts.new((width * 0.07 * math.sin(k), width * 0.07 * math.cos(k), length))
    for a, b in zip(rows, rows[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new((a[i], a[j], b[j], b[i]))
    for i in range(sides):
        bm.faces.new((rows[-1][i], rows[-1][(i + 1) % sides], tip))
    bm.faces.new(list(reversed(rows[0])))
    return add(bm, material, group, 0.006, matrix=matrix)


shard.count = 0


def nebula():
    crystal = mat("Crystal", (0.17, 0.13, 0.85), 0.2, 0.08, (0.3, 0.22, 1.0), 0.42)
    violet = mat("Violet", (0.26, 0.03, 0.75), 0.2, 0.1, (0.5, 0.08, 1.0), 0.6)
    core = mat("StarCore", (0.6, 0.45, 1.0), 0.0, 0.4, (0.62, 0.42, 1.0), 1.4)
    metal = mat("StarSteel", (0.42, 0.4, 0.62), 1.0, 0.24)
    dark = mat("NightSteel", (0.06, 0.05, 0.13), 0.95, 0.32)
    # The astrolabe ring: two bright rims, a dark band between them carrying glowing runes
    lathe([(0.565, 0.035), (0.675, 0.035), (0.675, -0.035), (0.565, -0.035), (0.565, 0.035)], dark, 96, matrix=FACE_FRONT)
    for r in (0.555, 0.685):
        ring(r, 0.024, metal, steps=96, sides=10)
    marks = [[(0, 0.03), (0.02, 0), (0, -0.03), (-0.02, 0)], [(-0.006, 0.032), (0.006, 0.032), (0.006, -0.032), (-0.006, -0.032)], star(4, 0.03, 0.009), [(-0.02, 0.03), (0.02, 0.03), (0.0, -0.03)]]
    for i in range(24):
        t = TAU * i / 24
        if i % 6:
            plate(marks[i % 4], 0.018, core, 0, Matrix.Rotation(t, 4, "Y") @ at(0, -0.036, 0.62))
    for i in range(8):
        t = TAU * (i + 0.5) / 8
        ball(0.026, metal, at(0.62 * math.sin(t), -0.04, 0.62 * math.cos(t)))
    # Four great crystals held in claws, four small ones between
    for i, (length, width) in enumerate(((0.78, 0.2), (0.66, 0.17), (0.78, 0.2), (0.66, 0.17))):
        spin = Matrix.Rotation(i * math.pi / 2, 4, "Y")
        shard(length, width, crystal, spin @ at(0, -0.04, 0.36))
        shard(length * 0.45, width * 0.5, violet, spin @ at(0.09, -0.02, 0.6, 0.35))
        shard(length * 0.38, width * 0.45, violet, spin @ at(-0.09, 0.0, 0.6, -0.4))
        lathe([(0.085, -0.03), (0.115, -0.03), (0.125, 0.0), (0.115, 0.03), (0.085, 0.03), (0.085, -0.03)], metal, 24, matrix=spin @ at(0, -0.04, 0.6))
        for k in range(4):   # claws
            c, s = math.cos(TAU * k / 4 + 0.785), math.sin(TAU * k / 4 + 0.785)
            tube([(0.115 * c, 0.115 * s, 0), (0.125 * c, 0.125 * s, 0.07), (0.09 * c, 0.09 * s, 0.15)], [0.016, 0.013, 0.003], metal, 6, matrix=spin @ at(0, -0.04, 0.6))
        tube([(0, 0, 0.3), (0, 0, 0.56)], [0.03, 0.04], metal, 10, matrix=spin)
    # The heart: a cluster of crystals grown out of a star
    ball(0.2, core, facets=3)
    n = 34
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        a, r = i * 2.399963, math.sqrt(1 - z * z)
        d = Vector((r * math.cos(a), r * math.sin(a), z))
        shard(0.26 + 0.1 * math.sin(i * 3.7), 0.13 + 0.03 * math.cos(i * 2.3), violet if i % 3 else crystal, Matrix.Translation(d * 0.12) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4())
    gem(star(8, 0.24, 0.05), 0.16, core, matrix=at(0, -0.36, 0))
    # Orbits: worlds on rails
    ring(0.98, 0.013, metal, group="Orbit_A", steps=128, sides=8)
    ring(0.86, 0.009, violet, group="Orbit_B", steps=128, sides=6)
    ball(0.085, mat("Planet", (0.35, 0.28, 0.75), 0.0, 0.6, kind="stone"), at(0.98, 0, 0), "Orbit_A")
    ring(0.13, 0.012, core, at(0.98, 0, 0) @ Matrix.Rotation(1.1, 4, "X"), "Orbit_A", 40, 6, 0.3)
    ball(0.055, core, at(-0.7, 0, 0.69), "Orbit_A")
    ball(0.065, mat("Moon", (0.3, 0.3, 0.4), 0.0, 0.8, kind="stone"), at(0.86, 0, 0), "Orbit_B")
    for i in range(11):
        t = TAU * i / 11 + 0.3
        shard(0.12 + 0.04 * (i % 3), 0.05, crystal, at(0.86 * math.cos(t), 0.04 * (i % 2), 0.86 * math.sin(t), t), "Orbit_B")


def put_parts():
    """Everything made from now on can be moved together: done = put_parts(); ...; done(matrix)."""
    before = set(bpy.context.scene.objects)

    def done(matrix=None):
        new = [o for o in bpy.context.scene.objects if o not in before and o.type == "MESH"]
        for o in new:
            if matrix is not None:
                o.data.transform(matrix)
        return new
    return done


def pirates():
    brass = mat("Brass", (0.74, 0.4, 0.1), 1.0, 0.26)
    bone = mat("Bone", (0.5, 0.37, 0.21), 0.0, 0.5)
    dark = mat("Socket", (0.012, 0.012, 0.012), 0.0, 0.9)
    teal = mat("Verdigris", (0.02, 0.2, 0.165), 0.75, 0.4, kind="metal")
    steel = mat("Blade", (0.55, 0.6, 0.64), 1.0, 0.2)
    timber = mat("WheelWood", (0.16, 0.06, 0.025), 0.0, 0.5)
    leather = mat("GripWood", (0.05, 0.022, 0.015), 0.0, 0.6)
    glow = mat("SeaGlow", (0.1, 1.0, 0.8), 0.0, 0.5, (0.05, 1.0, 0.75), 1.0)
    gold = mat("ToothGold", (1.0, 0.62, 0.16), 1.0, 0.18)
    # A compass plate behind it all: engraved rings, a rose of eight points
    lathe([(0, 0.045), (0.27, 0.045), (0.29, 0.03), (0.42, 0.03), (0.44, 0.05), (0.47, 0.05), (0.49, 0.03), (0.63, 0.03), (0.66, 0.05), (0.66, -0.03), (0, -0.03)], teal, 96, matrix=at(0, 0.14, 0) @ FACE_FRONT, group="Wheel")
    for i in range(4):
        spin = Matrix.Rotation(TAU * i / 4, 4, "Y")
        gem([(0, 0.6), (0.075, 0.09), (0, 0.0), (-0.075, 0.09)], 0.07, brass, (0, 0.1), spin @ at(0, 0.1, 0.0), "Wheel")
        gem([(0, 0.47), (0.055, 0.08), (0, 0.0), (-0.055, 0.08)], 0.05, brass, (0, 0.09), spin @ Matrix.Rotation(math.pi / 4, 4, "Y") @ at(0, 0.11, 0.0), "Wheel")
    for i in range(36):
        t = TAU * i / 36
        box((0.008, 0.02, 0.05 if i % 3 == 0 else 0.028), brass, 0.0, at(0.56 * math.sin(t), 0.105, 0.56 * math.cos(t), t), "Wheel")
    ring(0.632, 0.013, glow, at(0, 0.08, 0), "Wheel", sides=8, steps=96)
    # The wheel: turned wood between brass bands, eight spokes, bolted plates where they meet
    lathe([(0.67, 0.055), (0.7, 0.075), (0.775, 0.075), (0.805, 0.055), (0.805, -0.055), (0.775, -0.075), (0.7, -0.075), (0.67, -0.055), (0.67, 0.055)], timber, 96, matrix=at(0, 0.08, 0) @ FACE_FRONT, group="Wheel")
    for r, w in ((0.668, 0.022), (0.808, 0.022), (0.738, 0.012)):
        ring(r, w, brass, at(0, 0.08 - (0.075 if r == 0.738 else 0.03), 0), "Wheel", 96, 10)
    knob = [(0, 0.0), (0.052, 0.0), (0.046, 0.06), (0.04, 0.09), (0.058, 0.13), (0.075, 0.2), (0.078, 0.25), (0.064, 0.31), (0.035, 0.34), (0, 0.345)]
    knob = [(0, 0.0)] + [(max(0.0, p.x), p.y) for p in curve([(r, z, 0) for r, z in knob[1:]], 36)]
    for i in range(8):
        turn = Matrix.Rotation(TAU * i / 8, 4, "Y")
        lathe(knob, timber, 28, matrix=turn @ at(0, 0.08, 0.82), group="Wheel")
        for z, r in ((0.825, 0.066), (0.9, 0.054)):
            lathe([(r * 0.8, -0.018), (r, -0.018), (r * 1.12, 0.0), (r, 0.018), (r * 0.8, 0.018)], brass, 24, matrix=turn @ at(0, 0.08, z), group="Wheel")
        ball(0.028, brass, turn @ at(0, 0.08, 1.165), "Wheel", (1, 1, 0.8))
        arc = [(r * math.sin(s), r * math.cos(s)) for r, order in ((0.795, 1), (0.68, -1)) for s in [k * order * 0.032 for k in range(-3, 4)]]
        plate(arc, 0.03, brass, 0.007, turn @ at(0, -0.005, 0), "Wheel")
        for x in (-0.05, 0.05):
            ball(0.014, brass, turn @ at(x, -0.022, 0.737), "Wheel", (1, 0.7, 1))
    # Crossed cutlasses: hollow-ground blades, wire-bound grips, cupped guards
    blade = [(0.0, 0.0), (0.09, 0.0), (0.125, 0.18), (0.142, 0.38), (0.136, 0.58), (0.1, 0.76), (0.03, 0.93), (-0.07, 1.08), (-0.045, 0.94), (-0.02, 0.8), (0.012, 0.62), (0.022, 0.42), (0.018, 0.2)]
    for flip in (False, True):
        m = at(0.52, -0.14 if flip else -0.2, -0.46, -1.0, 1.24, flip)
        plate(blade, 0.034, steel, 0.012, m)
        tube([(0.045 + 0.02 * math.sin(k / 9 * 3.0), 0, 0.06 + 0.075 * k) for k in range(9)], [0.012] * 8 + [0.002], steel, 6, matrix=m, flat=1.75)   # (the rib along it)
        tube([(0.045, 0, 0.0), (0.04, 0, -0.06), (0.045, 0, -0.13), (0.055, 0, -0.22)], [0.036, 0.044, 0.042, 0.034], leather, 16, matrix=m)
        for k in range(9):
            ring(0.041, 0.0055, brass, m @ at(0.045, 0, -0.02 - 0.021 * k) @ Matrix.Rotation(math.pi / 2 + 0.2, 4, "X"), steps=20, sides=5)
        lathe([(0, -0.05), (0.03, -0.045), (0.052, -0.02), (0.052, 0.01), (0.036, 0.04), (0, 0.045)], brass, 20, matrix=m @ at(0.058, 0, -0.25))
        lathe([(0, 0.018), (0.1, 0.012), (0.135, -0.012), (0.14, -0.04), (0.128, -0.03), (0.09, -0.004), (0, 0.0)], brass, 32, matrix=m @ at(0.05, 0, 0.0))
        for y, r in ((0.0, 0.017), (-0.05, 0.011), (0.05, 0.011)):
            tube([(0.18, y, -0.02), (0.225, y * 0.9, -0.09), (0.2, y * 0.6, -0.19), (0.1, y * 0.2, -0.255)], [r] * 4, brass, 8, matrix=m)
    sculpt.human_skull(bone, dark, gold, at(0, -0.2, 0.09, 0, 0.88))


def underworld():
    bone = mat("PaleBone", (0.36, 0.29, 0.36), 0.05, 0.42)
    horn = mat("HornBone", (0.16, 0.11, 0.19), 0.1, 0.36)
    shade = mat("NightSteel", (0.09, 0.05, 0.15), 0.95, 0.3)
    void = mat("Socket", (0.012, 0.008, 0.02), 0.0, 0.8)
    amethyst = mat("Amethyst", (0.3, 0.06, 0.6), 0.2, 0.1, (0.55, 0.08, 1.0), 0.45, kind="crystal")
    eye = mat("SoulFire", (0.6, 0.12, 1.0), 0.0, 0.5, (0.6, 0.06, 1.0), 1.6)

    # The skull, melted together from its bones and hollowed out
    def b(r, p, s=(1, 1, 1), m=Matrix.Identity(4), turn=0.0):
        return ball(r, bone, m @ at(p[0], p[1], p[2], turn), scale=s)

    def side(m):
        t = lambda path, radii: tube(path, radii, bone, 12, matrix=m)
        return [t([(0.02, -0.33, 0.12), (0.13, -0.34, 0.14), (0.27, -0.26, 0.21), (0.36, -0.12, 0.27)], [0.055, 0.07, 0.07, 0.05]),       # brow
                t([(0.12, -0.33, -0.2), (0.24, -0.27, -0.12), (0.34, -0.17, -0.02), (0.39, -0.02, 0.08)], [0.05, 0.062, 0.055, 0.04]),      # cheekbone
                t([(0.36, -0.14, 0.24), (0.4, -0.14, 0.12), (0.37, -0.13, 0.0)], [0.045, 0.036, 0.04]),                                    # behind the eye
                t([(0.02, -0.3, 0.08), (0.055, -0.38, -0.25), (0.075, -0.41, -0.55), (0.09, -0.36, -0.8)], [0.05, 0.05, 0.046, 0.05]),     # nasal bones
                t([(0.2, -0.16, -0.08), (0.19, -0.2, -0.4), (0.15, -0.24, -0.7), (0.1, -0.27, -0.88)], [0.075, 0.065, 0.06, 0.05]),        # upper jaw
                t([(0.12, 0.02, 0.3), (0.3, 0.02, 0.33), (0.42, 0.02, 0.33)], [0.17, 0.15, 0.13])]                                         # horn root
    parts = [b(0.34, (0, -0.02, 0.22), (1.05, 0.92, 0.85)), b(0.22, (0, -0.13, -0.05), (1.05, 0.95, 1.0)), b(0.17, (0, -0.2, -0.4), (0.95, 0.9, 1.9)), b(0.13, (0, -0.27, -0.8), (1.0, 0.8, 0.8))]
    parts += sculpt.both(side)
    cuts = sculpt.both(lambda m: [b(0.112, (0.225, -0.3, 0.035), (1.15, 1.3, 0.78), m, -0.5), b(0.055, (0.05, -0.42, -0.72), (0.62, 1.6, 2.3), m, 0.08),
                                  b(0.05, (0.2, -0.3, -0.35), (0.7, 1.2, 2.6), m, 0.1), b(0.1, (0.42, -0.08, -0.22), (0.8, 1.3, 1.6), m)])
    sculpt.fuse(parts, 0.0135, 3, cuts, [(0.028, 0.2), (0.011, 0.055)], 11000)
    ball(0.1, void, at(0, -0.27, -0.7), scale=(0.9, 0.9, 2.0))
    # A sutured crack down the brow, a jewel set in it
    lathe([(0.0, 0.03), (0.085, 0.03), (0.1, 0.0), (0.085, -0.03), (0, -0.03)], shade, 8, False, at(0, -0.33, 0.3) @ FACE_FRONT @ Matrix.Rotation(math.pi / 8, 4, "Z"))
    gem([(0, 0.075), (0.053, 0.053), (0.075, 0), (0.053, -0.053), (0, -0.075), (-0.053, -0.053), (-0.075, 0), (-0.053, 0.053)], 0.13, amethyst, matrix=at(0, -0.36, 0.3))
    for flip in (False, True):
        ball(0.062, eye, at(0.225, -0.225, 0.03, flip=flip), scale=(1.3, 0.8, 0.8))
        fire(0.6, 0.36, (0.55, 0.05, 1.0), at(0.185, -0.3, -0.05, 0.16, flip=flip))   # soul fire, licking up out of the socket
        for i in range(5):    # teeth down the jaw
            z = -0.5 - 0.085 * i
            tube([(0.165 - 0.018 * i, -0.235, z + 0.04), (0.175 - 0.018 * i, -0.265, z - 0.03), (0.165 - 0.018 * i, -0.265, z - 0.075 - 0.01 * (i == 4))], [0.03, 0.028, 0.008], bone, 8, matrix=at(flip=flip))
        tube([(0.2, -0.2, -0.36), (0.27, -0.27, -0.52), (0.27, -0.3, -0.72), (0.22, -0.3, -0.9)], [0.05, 0.046, 0.032, 0.003], bone, 14, matrix=at(flip=flip))   # tusk
        # Horns: ridged and twisting, out and up to a point, bound in steel with a jewel in each band
        n = 96
        path = curve([(0.27, 0.02, 0.33), (0.5, 0.03, 0.3), (0.75, 0.03, 0.36), (0.9, 0.01, 0.55), (0.93, -0.03, 0.78), (0.82, -0.1, 0.98), (0.62, -0.19, 1.09), (0.4, -0.27, 1.08)], n)
        thick = lambda k: 0.152 * (1 - (k / n) ** 1.5) ** 0.85 + 0.003
        radii = [thick(k) * (1.0 + 0.075 * (1 - k / n) * (abs(math.sin(k * 0.62)) ** 0.5 - 0.6) * 2.0) for k in range(n + 1)]
        fm = at(flip=flip)
        o = tube(path, radii, horn, 18, matrix=fm)
        sculpt.rough_up(o, 0.02, 0.09, 5)
        for k in (17, 42, 62):
            p, q = Vector(path[k]), Vector(path[k + 1])
            turn = Matrix.Translation(p) @ (q - p).to_track_quat("Z", "Y").to_matrix().to_4x4()
            r = thick(k) * 1.07
            lathe([(r * 0.9, -0.045), (r, -0.045), (r + 0.014, -0.035), (r + 0.004, -0.024), (r + 0.004, 0.024), (r + 0.014, 0.035), (r, 0.045), (r * 0.9, 0.045)], shade, 28, matrix=fm @ turn)
            for s in range(8):
                gem([(0, 0.02), (0.013, 0), (0, -0.02), (-0.013, 0)], 0.026, eye, matrix=fm @ turn @ Matrix.Rotation(TAU * s / 8, 4, "Z") @ put(0, -r - 0.002, 0))
        for x, y, z, ln, w, tilt in ((0.6, 0.1, -0.3, 0.36, 0.12, 2.75), (0.5, 0.12, -0.6, 0.27, 0.09, 2.95), (0.72, 0.12, -0.08, 0.24, 0.085, 2.5)):
            shard(ln, w, amethyst, at(x, y, z, tilt, flip=flip))
    shard(0.36, 0.14, amethyst, at(0, -0.1, 0.66), foot=0.3)


def put(x=0, y=0, z=0):
    return Matrix.Translation((x, y, z))


SUITS = {
    "spade": [(0, 1.0), (0.2, 0.72), (0.45, 0.45), (0.68, 0.24), (0.8, 0.0), (0.82, -0.2), (0.72, -0.4), (0.55, -0.5), (0.36, -0.48), (0.22, -0.4), (0.1, -0.3), (0.13, -0.6), (0.3, -0.95), (-0.3, -0.95),
              (-0.13, -0.6), (-0.1, -0.3), (-0.22, -0.4), (-0.36, -0.48), (-0.55, -0.5), (-0.72, -0.4), (-0.82, -0.2), (-0.8, 0.0), (-0.68, 0.24), (-0.45, 0.45), (-0.2, 0.72)],
    "heart": [(0, -0.95), (0.28, -0.62), (0.55, -0.35), (0.76, -0.06), (0.87, 0.24), (0.84, 0.54), (0.68, 0.76), (0.46, 0.83), (0.24, 0.76), (0.08, 0.6), (0, 0.42), (-0.08, 0.6), (-0.24, 0.76), (-0.46, 0.83),
              (-0.68, 0.76), (-0.84, 0.54), (-0.87, 0.24), (-0.76, -0.06), (-0.55, -0.35), (-0.28, -0.62)],
    "diamond": [(0, 1.0), (0.28, 0.45), (0.66, 0), (0.28, -0.45), (0, -1.0), (-0.28, -0.45), (-0.66, 0), (-0.28, 0.45)],
}


def outline(points, r, material, matrix, group="Body"):
    """A bead of metal round a shape's edge."""
    for i, p in enumerate(points):
        q = points[(i + 1) % len(points)]
        tube([(p[0], 0, p[1]), (q[0], 0, q[1])], [r, r], material, 6, matrix=matrix, group=group)


def wildcard():
    gold = mat("Gold", (1.0, 0.64, 0.2), 1.0, 0.2)
    dull = mat("OldGold", (0.62, 0.36, 0.09), 1.0, 0.36)
    black = mat("Lacquer", (0.014, 0.011, 0.016), 0.25, 0.14)
    red = mat("CasinoRed", (0.5, 0.008, 0.02), 0.2, 0.2)
    shine = mat("GoldGlow", (1.0, 0.75, 0.3), 0.0, 0.5, (1.0, 0.55, 0.1), 1.0)
    ruby = mat("RubyCrystal", (0.6, 0.01, 0.04), 0.1, 0.08, (1.0, 0.02, 0.06), 0.35)
    # Four aces, fanned out behind the chip: lacquered, gilt-edged, framed inside
    for i, suit in enumerate(("spade", "heart", "spade", "diamond")):
        turn = -0.62 + 0.413 * i
        m = Matrix.Rotation(turn, 4, "Y") @ at(0, 0.14 - 0.05 * i, 0.62)
        w, h, c = 0.25, 0.4, 0.05
        card = [(-w + c, -h), (w - c, -h), (w - 0.015, -h + 0.015), (w, -h + c), (w, h - c), (w - 0.015, h - 0.015), (w - c, h), (-w + c, h), (-w + 0.015, h - 0.015), (-w, h - c), (-w, -h + c), (-w + 0.015, -h + 0.015)]
        plate(card, 0.026, black, 0.004, m)
        outline(card, 0.0125, gold, m)
        outline([(x * 0.86, z * 0.91) for x, z in card], 0.0045, dull, m @ at(0, -0.013, 0))
        pip = red if suit in ("heart", "diamond") else gold
        gem([(x * 0.125, z * 0.135) for x, z in SUITS[suit]], 0.07, pip, (0, 0.0), m @ at(0, -0.008, 0.1))
        outline([(x * 0.14, z * 0.15) for x, z in SUITS[suit]], 0.004, gold, m @ at(0, -0.014, 0.1))
        for x, z, k in ((-0.165, 0.3, 1), (0.165, -0.3, -1)):
            tube([(-0.036 * k, 0, -0.05 * k), (0, 0, 0.055 * k), (0.036 * k, 0, -0.05 * k)], [0.009, 0.011, 0.009], pip, 6, matrix=m @ at(x, -0.014, z))
            tube([(-0.022 * k, 0, -0.012 * k), (0.022 * k, 0, -0.012 * k)], [0.007, 0.007], pip, 6, matrix=m @ at(x, -0.014, z))
            gem([(a * 0.028, b * 0.03) for a, b in SUITS[suit]], 0.02, pip, matrix=m @ at(x, -0.012, z - 0.095 * k))
    # The chip: stepped, its edge milled and inlaid, a wreath of beads round the spade
    chip = at(0, -0.16, 0.0) @ FACE_FRONT
    lathe([(0, 0.06), (0.36, 0.06), (0.38, 0.085), (0.42, 0.085), (0.44, 0.07), (0.53, 0.07), (0.565, 0.045), (0.565, -0.05), (0.53, -0.08), (0, -0.08)], black, 128, matrix=chip)
    for i in range(8):
        a0 = TAU * i / 8 - 0.16
        arc = [(0.582 * math.cos(a0 + 0.04 * k), 0.582 * math.sin(a0 + 0.04 * k)) for k in range(9)]
        arc += [(0.445 * math.cos(a0 + 0.04 * k), 0.445 * math.sin(a0 + 0.04 * k)) for k in reversed(range(9))]
        plate(arc, 0.17, dull if i % 2 == 0 else red, 0.01, at(0, -0.16, 0))
        a = a0 + 0.16
        gem([(x * 0.045, z * 0.05) for x, z in SUITS[("spade", "heart", "spade", "diamond")[i % 4]]], 0.03, gold, matrix=at(0.512 * math.cos(a), -0.25, 0.512 * math.sin(a), math.pi / 2 - a))
    for i in range(64):
        a = TAU * i / 64
        ball(0.0135, gold, at(0.402 * math.cos(a), -0.248, 0.402 * math.sin(a)))
    for r, w, k in ((0.44, 0.011, gold), (0.36, 0.014, gold), (0.33, 0.007, shine), (0.566, 0.014, gold)):
        ring(r, w, k, at(0, -0.235 if r < 0.5 else -0.2, 0), sides=8, steps=96)
    for i in range(24):   # an engraved sunburst behind the spade
        t = TAU * i / 24
        gem([(0, 0.31), (0.012, 0.2), (0, 0.1), (-0.012, 0.2)], 0.016, dull, (0, 0.2), at(0, -0.222, 0, t))
    gem([(x * 0.205, z * 0.225) for x, z in SUITS["spade"]], 0.17, gold, (0, -0.02), at(0, -0.225, 0.015))
    outline([(x * 0.225, z * 0.245) for x, z in SUITS["spade"]], 0.008, shine, at(0, -0.228, 0.015))
    # Loaded dice: gold, drilled pips lined with black
    pips = {1: [(0, 0)], 2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)], 5: [(-1, -1), (-1, 1), (0, 0), (1, -1), (1, 1)], 6: [(-1, -1), (-1, 0), (-1, 1), (1, -1), (1, 0), (1, 1)]}
    for flip in (False, True):
        m = at(0.36, -0.42, -0.5, flip=flip) @ Matrix.Rotation(0.35, 4, "X") @ Matrix.Rotation(-0.6, 4, "Z")
        o = box((0.36, 0.36, 0.36), gold, 0.0, m)
        sculpt.change(o, "BEVEL", width=0.055, segments=5)
        sculpt.use(o)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
        faces = [Matrix.Identity(4), Matrix.Rotation(math.pi / 2, 4, "Z"), Matrix.Rotation(-math.pi / 2, 4, "Z"), Matrix.Rotation(math.pi / 2, 4, "X"), Matrix.Rotation(-math.pi / 2, 4, "X"), Matrix.Rotation(math.pi, 4, "Z")]
        for f, n in zip(faces, (5, 3, 6, 2, 1, 6)):
            for px, pz in pips[n]:
                p = m @ f @ at(px * 0.1, -0.179, pz * 0.1) @ FACE_FRONT
                lathe([(0, 0.002), (0.03, 0.004), (0.034, 0.0), (0, -0.004)], black, 16, matrix=p)
                lathe([(0.03, 0.002), (0.034, 0.007), (0.039, 0.002)], dull, 16, matrix=p)
    for flip in (False, True):   # laurels curling up the sides: a stem, paired leaves, berries
        stem = [(0.5 + 0.23 * math.sin(0.3 + 0.36 * i), -0.03, -0.56 + 0.15 * i) for i in range(8)]
        tube(stem, [0.02 - 0.002 * i for i in range(8)], dull, 8, matrix=at(flip=flip))
        for i in range(8):
            x, _, z = stem[i]
            for s, lean in ((1, 0.75), (-1, -0.45)):
                k = 1.0 - 0.055 * i
                m = at(x, -0.05 - 0.012 * (s > 0), z, lean + 0.15 - 0.07 * i, k, flip)
                gem([(0, 0.27), (0.045, 0.2), (0.062, 0.12), (0.045, 0.04), (0, 0), (-0.045, 0.04), (-0.062, 0.12), (-0.045, 0.2)], 0.05, gold, (0, 0.12), m)
                tube([(0, -0.02, 0.0), (0, -0.029, 0.12), (0, -0.006, 0.25)], [0.006, 0.005, 0.001], dull, 5, matrix=m)
            if i % 2:
                ball(0.022, ruby, at(x + 0.03, -0.09, z + 0.03, flip=flip))
    gem([(0, 0.13), (0.09, 0.05), (0.075, -0.06), (0, -0.14), (-0.075, -0.06), (-0.09, 0.05)], 0.14, ruby, matrix=at(0, -0.4, -0.7))
    outline([(0, 0.145), (0.102, 0.057), (0.085, -0.068), (0, -0.157), (-0.085, -0.068), (-0.102, 0.057)], 0.016, gold, at(0, -0.4, -0.7))
    gem(star(4, 0.3, 0.05), 0.06, shine, matrix=at(0, -0.36, -0.7))


def arsonists():
    glass = mat("BottleGlass", (0.42, 0.1, 0.015), 0.1, 0.05, (0.9, 0.18, 0.0), 0.14, 0.72)
    fuel = mat("Fuel", (0.8, 0.2, 0.01), 0.0, 0.25, (1.0, 0.22, 0.0), 0.55)
    rag = mat("Rag", (0.42, 0.31, 0.19), 0.0, 0.9)
    rock = mat("BurntRock", (0.075, 0.055, 0.05), 0.05, 0.85, (1.0, 0.16, 0.0), 1.5, kind="stone")
    lava = mat("Lava", (1.0, 0.3, 0.02), 0.0, 0.6, (1.0, 0.17, 0.0), 1.3)
    red = mat("RedPaint", (0.55, 0.015, 0.01), 0.6, 0.36, kind="paint")
    steel = mat("WornSteel", (0.42, 0.4, 0.38), 1.0, 0.34)
    badge = mat("BadgeBrass", (0.85, 0.5, 0.14), 1.0, 0.26)
    # A broken ring of rock, lava in the cracks and in the gaps
    ring(0.86, 0.045, lava, at(0, 0.13, 0), sides=8)
    for i in range(13):
        a = TAU * i / 13 + 0.12
        wide = 0.205 + 0.02 * math.sin(i * 2.3)
        out = 1.0 + 0.05 * math.sin(i * 4.1)
        pts = [(r * math.cos(a + s * wide), r * math.sin(a + s * wide)) for r, order in ((0.74, 1), (out, -1)) for s in (-1 * order, -0.35 * order, 0.35 * order, 1 * order)]
        o = plate(pts, 0.2 + 0.05 * (i % 3), rock, 0.0, at(0, 0.13 - 0.015 * (i % 2), 0))
        sculpt.chip(o, 0.17, 900, i)
    for i in range(9):   # chips floating off it
        a = TAU * i / 9 + 0.5
        sculpt.boulder(0.035 + 0.012 * (i % 3), rock, at(1.09 * math.cos(a), 0.05, 1.09 * math.sin(a)), i, faces=70)
    # Crossed crowbars: hexagonal bar, a split claw, a chisel end
    for flip in (False, True):
        m = at(0, 0.0 if flip else -0.06, -0.08, 0.78, 1.0, flip)
        hook = curve([(0, 0, 0.58), (0.02, 0, 0.69), (0.07, 0, 0.765), (0.145, 0, 0.785), (0.215, 0, 0.755), (0.255, 0, 0.69)], 18)
        tube([(0, 0, -0.8), (0, 0, 0.0)] + hook, [0.045] * 15 + [0.045 - 0.0012 * k for k in range(6)], red, 6, False, m)
        for y in (-0.024, 0.024):
            tube([(0.25, y * 0.6, 0.7), (0.275, y, 0.63), (0.28, y * 1.25, 0.55)], [0.034, 0.024, 0.004], steel, 8, True, m, flat=0.7)
        plate([(-0.045, -0.78), (0.045, -0.78), (0.062, -0.98), (0.055, -1.0), (-0.055, -1.0), (-0.062, -0.98)], 0.05, steel, 0.018, m)
        for z in (-0.5, 0.36):
            lathe([(0.04, -0.03), (0.056, -0.03), (0.06, 0), (0.056, 0.03), (0.04, 0.03)], steel, 6, False, m @ at(0, 0, z))
    # The bottle: a heavy foot, a ribbed shoulder, a lipped mouth bound with wire
    lathe([(0, -0.83), (0.12, -0.84), (0.2, -0.865), (0.23, -0.845), (0.238, -0.8), (0.236, -0.74), (0.243, -0.73), (0.243, -0.71), (0.236, -0.7), (0.236, -0.3), (0.243, -0.29), (0.243, -0.27), (0.236, -0.26), (0.228, -0.2),
           (0.205, -0.1), (0.165, -0.01), (0.12, 0.07), (0.095, 0.14), (0.087, 0.22), (0.085, 0.35), (0.108, 0.36), (0.116, 0.385), (0.112, 0.42), (0.095, 0.44), (0.08, 0.44)], glass, 56, matrix=at(0, -0.3, 0))
    lathe([(0, -0.81), (0.2, -0.81), (0.215, -0.78), (0.215, -0.27), (0.2, -0.255), (0.0, -0.25)], fuel, 40, matrix=at(0, -0.3, 0))
    for z in (0.17, 0.195, 0.22, 0.245):
        ring(0.095, 0.009, steel, at(0, -0.3, z) @ Matrix.Rotation(math.pi / 2 + 0.06, 4, "X"), steps=32, sides=6)
    # Its mark: a riveted brass badge, a flame raised on it
    lathe([(0, 0.012), (0.135, 0.012), (0.142, 0.026), (0.162, 0.026), (0.17, 0.01), (0.17, -0.02), (0, -0.02)], badge, 48, matrix=at(0, -0.545, -0.49) @ FACE_FRONT)
    mark = [(0, 0.14), (0.035, 0.07), (0.066, 0.03), (0.052, -0.02), (0.078, 0.0), (0.09, -0.05), (0.062, -0.105), (0.0, -0.12), (-0.062, -0.105), (-0.09, -0.045), (-0.058, 0.02), (-0.042, -0.02), (-0.03, 0.05)]
    gem(mark, 0.05, lava, (0, -0.05), at(0, -0.56, -0.49))
    for i in range(8):
        ball(0.011, badge, at(0.152 * math.cos(TAU * i / 8), -0.575, -0.49 + 0.152 * math.sin(TAU * i / 8)))
    # The rag, stuffed in and hanging out
    def twist(path, radii, folds, flat=1.0):
        o = tube(path, radii, rag, 28, True, at(0, -0.3, 0), flat=flat)
        sculpt.change(o, "SUBSURF", levels=1)
        for v in o.data.vertices:   # (gathered into folds running along it)
            pass
        sculpt.rough_up(o, folds, 0.07, 2)
        sculpt.rough_up(o, folds * 0.5, 0.03, 4)
    twist([(0, 0, 0.3), (0, 0, 0.42), (0.01, 0, 0.5), (-0.02, -0.02, 0.58), (0.03, -0.02, 0.66), (0.05, -0.02, 0.7)], [0.07, 0.078, 0.105, 0.095, 0.06, 0.015], 0.06)
    twist([(0.02, -0.05, 0.47), (0.1, -0.1, 0.43), (0.15, -0.125, 0.33), (0.14, -0.13, 0.2), (0.17, -0.125, 0.08), (0.19, -0.12, 0.0)], [0.05, 0.062, 0.062, 0.058, 0.05, 0.02], 0.045, 0.42)
    fire(0.98, 0.95, matrix=at(0, -0.3, 0.4))


def neutral():
    gold = mat("StreetGold", (0.92, 0.56, 0.15), 1.0, 0.22)
    dull = mat("OldGold", (0.5, 0.27, 0.07), 1.0, 0.4)
    pink = mat("NeonPink", (1.0, 0.1, 0.5), 0.0, 0.4, (1.0, 0.04, 0.4), 1.2)
    cyan = mat("NeonCyan", (0.1, 0.85, 1.0), 0.0, 0.4, (0.03, 0.75, 1.0), 1.1)
    rose = mat("RoseCrystal", (0.75, 0.04, 0.32), 0.1, 0.08, (1.0, 0.05, 0.45), 0.5)
    aqua = mat("AquaCrystal", (0.04, 0.5, 0.65), 0.1, 0.08, (0.05, 0.75, 1.0), 0.5)
    velvet = mat("Velvet", (0.13, 0.02, 0.17), 0.0, 0.8, kind="velvet")
    n = 7
    # The band: engraved, between twisted ropes of gold, beaded
    lathe([(0.7, -0.55), (0.745, -0.55), (0.755, -0.53), (0.745, -0.5), (0.745, -0.25), (0.755, -0.22), (0.745, -0.2), (0.7, -0.2), (0.7, -0.55)], dull, 112)
    for z, w in ((-0.555, 0.036), (-0.195, 0.03)):
        lathe([(0.76 + w * math.cos(TAU * i / 10), z + w * math.sin(TAU * i / 10)) for i in range(11)], gold, 112)
    for z in (-0.5, -0.25):
        for i in range(70):
            a = TAU * i / 70
            ball(0.0165, gold, put(0.762 * math.cos(a), 0.762 * math.sin(a), z))
    lathe([(0, -0.5), (0.7, -0.5), (0.7, -0.2), (0.68, -0.2), (0, -0.45)], dull, 56)
    # The cap: velvet gathered to a button
    bm = bmesh.new()
    rows = []
    for r in range(13):
        q = r / 12
        rows.append([bm.verts.new(((0.69 * q) * (1 + 0.05 * q * math.cos(7 * a)) * math.cos(a), (0.69 * q) * (1 + 0.05 * q * math.cos(7 * a)) * math.sin(a),
                                   -0.3 + 0.46 * math.sqrt(max(0.0, 1 - q ** 2.4)) * (1 - 0.13 * q * (1 - abs(math.cos(3.5 * a))) - 0.1 * math.exp(-q * 14)))) for a in (TAU * k / 84 for k in range(84))] if r else [bm.verts.new((0, 0, 0.12))])
    for a, b in zip(rows, rows[1:]):
        for k in range(84):
            j = (k + 1) % 84
            bm.faces.new((a[0], b[k], b[j]) if len(a) == 1 else (a[k], b[k], b[j], a[j]))
    add(bm, velvet, smooth=True)
    ball(0.06, gold, put(0, 0, 0.14), scale=(1, 1, 0.6))
    for i in range(7):   # cords down the folds
        a = TAU * (i + 0.5) / 7
        tube([(0.69 * q * math.cos(a), 0.69 * q * math.sin(a), -0.285 + 0.46 * math.sqrt(1 - q ** 2.4) * (1 - 0.13 * q)) for q in (0.08, 0.25, 0.45, 0.65, 0.8, 0.92, 0.99)], [0.013] * 7, gold, 8)
    for i in range(n):
        spin = Matrix.Rotation(TAU * i / n, 4, "Z")
        m = spin @ at(0, -0.745, -0.22) @ Matrix.Rotation(0.14, 4, "X")
        # A point: a pierced fleur of gold over a dark plate, edged with wire
        shape = [(-0.29, 0), (0.29, 0), (0.2, 0.08), (0.13, 0.19), (0.085, 0.33), (0.045, 0.52), (0, 0.72), (-0.045, 0.52), (-0.085, 0.33), (-0.13, 0.19), (-0.2, 0.08)]
        plate(shape, 0.035, dull, 0.008, m)
        outline(shape, 0.0165, gold, m @ at(0, -0.012, 0))
        for s in (-1, 1):   # scrolls
            tube([(s * 0.19 * math.cos(k * 0.5) * (1 - k * 0.075) * 0.55 + s * 0.09, -0.024, 0.075 + 0.16 * math.sin(k * 0.5) * (1 - k * 0.075) * 0.5) for k in range(11)], [0.0115 - 0.0007 * k for k in range(11)], gold, 6, matrix=m)
        gem([(0, 0.62), (0.022, 0.46), (0, 0.32), (-0.022, 0.46)], 0.05, gold, matrix=m @ at(0, -0.01, 0))
        lathe([(0, -0.075), (0.03, -0.075), (0.045, -0.055), (0.03, -0.045), (0.062, -0.02), (0.075, 0.02), (0.05, 0.06), (0.018, 0.08), (0, 0.095)], gold, 24, matrix=spin @ at(0, -0.845, 0.52))
        # Jewels in claw settings: a tall one on each point, a round one between, neon tubes behind
        jewel, tubing = (rose, pink) if i % 2 == 0 else (aqua, cyan)
        cut = [(0, 0.12), (0.05, 0.07), (0.062, 0), (0.05, -0.07), (0, -0.12), (-0.05, -0.07), (-0.062, 0), (-0.05, 0.07)]
        g = spin @ at(0, -0.795, -0.03) @ Matrix.Rotation(0.14, 4, "X")
        gem(cut, 0.12, jewel, matrix=g)
        outline([(x * 1.18, z * 1.12) for x, z in cut], 0.0125, gold, g)
        outline([(x * 1.62, z * 1.4) for x, z in cut], 0.007, tubing, g)
        for x, z in ((0.052, 0.08), (-0.052, 0.08), (0.052, -0.08), (-0.052, -0.08)):
            ball(0.016, gold, g @ at(x, -0.03, z))
        g = spin @ Matrix.Rotation(TAU / n / 2, 4, "Z") @ at(0, -0.765, -0.375)
        round_ = [(0.066 * math.cos(TAU * k / 10), 0.066 * math.sin(TAU * k / 10)) for k in range(10)]
        gem(round_, 0.11, aqua if i % 2 == 0 else rose, matrix=g)
        ring(0.075, 0.0135, gold, g, steps=30, sides=8)
        for s in (-1, 1):   # engraved leaves either side
            gem([(0, 0), (0.05, 0.026), (0.15, 0), (0.05, -0.026)], 0.03, gold, (0.05, 0), g @ at(0.095 * s, 0.008, 0) @ Matrix.Scale(s, 4, (1, 0, 0)))


CLANS = {"militia": militia, "nebula": nebula, "pirates": pirates, "underworld": underworld, "wildcard": wildcard, "arsonists": arsonists, "neutral": neutral}


def finish():
    """Join the parts into one mesh per group."""
    groups = {}
    for o in list(bpy.context.scene.objects):
        if o.type == "MESH":
            groups.setdefault(o["group"], []).append(o)
    for name, objs in groups.items():
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        if len(objs) > 1:
            bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active
        o.name = name
        del o["group"]
        if name == "Flame":   # it flickers from its foot
            low = min(v.co.z for v in o.data.vertices)
            foot = Vector((0, sum(v.co.y for v in o.data.vertices) / len(o.data.vertices), low))
            o.data.transform(Matrix.Translation(-foot))
            o.location = foot
    return sum(len(p.vertices) - 2 for o in bpy.context.scene.objects if o.type == "MESH" for p in o.data.polygons)


def preview(path):
    scene = bpy.context.scene
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    scene.collection.objects.link(cam)
    cam.location = (0.6, -4.2, 0.4)
    cam.data.lens = 58
    cam.rotation_euler = (Vector((0, 0, 0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    for loc, power, col in (((-3, -4, 4), 420, (1, 0.95, 0.9)), ((4, -2, 1), 200, (0.5, 0.7, 1)), ((0, 4, 3), 380, (1, 0.6, 0.9))):
        l = bpy.data.lights.new("L", "AREA")
        l.energy, l.color, l.size = power, col, 2.0
        o = bpy.data.objects.new("L", l)
        o.location = loc
        o.rotation_euler = (-o.location).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(o)
    scene.world = scene.world or bpy.data.worlds.new("World")
    scene.world.use_nodes = True
    bg = next((n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs[0].default_value = (0.09, 0.09, 0.12, 1)
    for o in scene.objects:   # (the game draws the fire)
        o.hide_render = o.hide_render or o.name.startswith("Flame")
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 48
    scene.render.resolution_x = scene.render.resolution_y = 900
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    shots = ""
    if "--preview" in args:
        i = args.index("--preview")
        shots = args[i + 1]
        args = args[:i] + args[i + 2:]
    os.makedirs(OUT, exist_ok=True)
    for clan in args or CLANS:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        CLANS[clan]()
        tris = finish()
        path = os.path.join(OUT, clan + ".glb")
        detail.bake(clan.capitalize(), 2048, 1.0)
        detail.export(path)
        print("TOTEM %s: %d triangles, %d KB" % (clan, tris, os.path.getsize(path) // 1024))
        if shots:
            preview(os.path.join(shots, clan + ".png"))


if __name__ == "__main__":   # (the other Blender scripts import the helpers above)
    main()
