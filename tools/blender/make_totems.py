# Builds the 3D clan totems (the clans' emblems as sculptures) and writes them to assets/models/<clan>.glb:
#   blender --background --factory-startup --python tools/blender/make_totems.py -- [clan ...] [--preview <folder>]
# Then run godot/tools/sync_assets. The game shows them with godot/scripts/duel/totem.gd.
# Each totem fits in a sphere of about radius 1.1, standing up, its front toward -Y (+Z in Godot).
# Parts whose name starts with Flame / Orbit / Wheel are moved by the game; the rest is joined into Body.
import math
import os
import sys

import bpy
import bmesh
from mathutils import Matrix, Vector

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(ROOT, "assets", "models")
TAU = math.tau


# ── Helpers ──────────────────────────────────────────────────────────────────

def mat(name, color, metal=0.0, rough=0.5, glow=None, power=1.0, alpha=1.0):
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
    return m


def add(bm, material, group="Body", bevel=0.0, smooth=False, matrix=None):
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
    if matrix is not None:
        o.data.transform(matrix)
    return o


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
    return add(bm, material, group, smooth=smooth, matrix=matrix)


FACE_FRONT = Matrix.Rotation(math.pi / 2, 4, "X")   # a lathe's axis turned toward the viewer


def tube(path, radii, material, sides=10, smooth=True, matrix=None, group="Body", flat=1.0):
    """A tube along a path of 3D points, its radius changing along the way."""
    bm = bmesh.new()
    pts = [Vector(p) for p in path]
    rings = []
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


def ball(radius, material, matrix=None, group="Body", scale=(1, 1, 1), facets=0):
    bm = bmesh.new()
    if facets:
        bmesh.ops.create_icosphere(bm, subdivisions=facets, radius=radius)
    else:
        bmesh.ops.create_uvsphere(bm, u_segments=28 if radius > 0.08 else 10, v_segments=18 if radius > 0.08 else 6, radius=radius)
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    return add(bm, material, group, smooth=not facets, matrix=matrix)


def box(size, material, bevel=0.02, matrix=None, group="Body"):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    return add(bm, material, group, bevel, matrix=matrix)


def star(points, outer, inner, turn=0.0):
    return [((outer if i % 2 == 0 else inner) * math.sin(turn + math.pi * i / points),
             (outer if i % 2 == 0 else inner) * math.cos(turn + math.pi * i / points)) for i in range(points * 2)]


def spike(length, width, tail=0.25):
    """A blade's outline pointing up from the origin."""
    return [(0, length), (width / 2, length * 0.2), (0, -length * tail), (-width / 2, length * 0.2)]


# ── The clans ────────────────────────────────────────────────────────────────

def militia():
    lime = mat("Lime", (0.36, 0.72, 0.04), 0.55, 0.32, (0.3, 0.75, 0.02), 0.12)
    steel = mat("GunSteel", (0.05, 0.07, 0.045), 0.9, 0.42)
    hot = mat("LimeGlow", (0.5, 1.0, 0.1), 0.0, 0.5, (0.42, 1.0, 0.04), 1.0)
    lathe([(0.0, 0.05), (0.8, 0.05), (0.86, 0.02), (0.86, -0.02), (0.8, -0.05), (0.0, -0.05)], steel, 64, matrix=at(0, 0.1, 0) @ FACE_FRONT)
    ring(0.88, 0.028, hot, at(0, 0.1, 0))
    for a in range(24):
        t = TAU * a / 24
        box((0.02, 0.03, 0.09 if a % 6 else 0.16), hot if a % 6 == 0 else lime, 0.0, at(0.74 * math.sin(t), 0.04, 0.74 * math.cos(t), t))
    gem(star(5, 0.4, 0.17), 0.36, lime, matrix=at(0, -0.12, 0.02))
    ring(0.52, 0.045, lime, at(0, -0.02, 0.02), sides=4, start=0.35, end=math.pi - 0.35)
    # Wings: three feathers each side, longest on top
    for flip in (False, True):
        for i, (length, z) in enumerate(((0.72, 0.2), (0.56, 0.0), (0.4, -0.2))):
            f = [(0.0, 0.0), (length, 0.3), (length * 0.86, 0.13), (0.06, -0.13)]
            plate(f, 0.12, lime, 0.02, at(0.38, -0.06 - 0.03 * (2 - i), z, 0.0, 1.0, flip))
    # Spear points, up and down
    for turn in (0.0, math.pi):
        k = 1.0 if turn == 0.0 else 0.95
        gem([(0, 0.6), (0.15, 0.02), (0.05, 0.12), (0, 0.3), (-0.05, 0.12), (-0.15, 0.02)], 0.2, lime, (0, 0.36),
            Matrix.Rotation(turn, 4, "Y") @ at(0, -0.08, 0.5, 0, k))


def nebula():
    crystal = mat("Crystal", (0.4, 0.34, 0.85), 0.35, 0.12, (0.4, 0.25, 1.0), 0.15)
    violet = mat("Violet", (0.2, 0.07, 0.62), 0.5, 0.2, (0.3, 0.06, 1.0), 0.3)
    core = mat("StarCore", (0.6, 0.45, 1.0), 0.0, 0.4, (0.62, 0.42, 1.0), 1.1)
    ring(0.62, 0.06, crystal, sides=6, steps=48)
    ring(0.98, 0.016, core, group="Orbit_A", steps=96, sides=6)
    ring(0.86, 0.01, violet, group="Orbit_B", steps=96, sides=6)
    for i, (length, width) in enumerate(((1.1, 0.24), (0.98, 0.2), (1.1, 0.24), (0.98, 0.2))):
        turn = i * math.pi / 2
        gem(spike(length, width, 0.02), 0.2, crystal, (0, length * 0.24), Matrix.Rotation(turn, 4, "Y") @ at(0, -0.06, 0))
        gem(spike(0.42, 0.13, 0.02), 0.12, violet, (0, 0.1), Matrix.Rotation(turn + math.pi / 4, 4, "Y") @ at(0, 0, 0.1))
    ball(0.34, violet, at(0, 0.02, 0), facets=2)
    gem(star(8, 0.26, 0.09), 0.22, core, matrix=at(0, -0.33, 0))
    ball(0.075, core, at(0.98, 0, 0), "Orbit_A")
    ball(0.05, crystal, at(-0.7, 0, 0.69), "Orbit_A")
    ball(0.06, crystal, at(0.86, 0, 0), "Orbit_B", facets=1)
    for i in range(9):   # shards drifting in the outer orbit
        t = TAU * i / 9 + 0.3
        gem(spike(0.1 + 0.04 * (i % 3), 0.05), 0.05, crystal, (0, 0.02), at(0.86 * math.cos(t), 0.04 * (i % 2), 0.86 * math.sin(t), t), "Orbit_B")


def skull(bone, dark, z0=0.0, y0=0.0):
    ball(0.4, bone, at(0, y0, 0.18 + z0), scale=(1.0, 0.92, 0.94))
    for flip in (False, True):
        ball(0.17, bone, at(0.24, y0 - 0.2, -0.02 + z0, flip=flip), scale=(1.0, 0.75, 0.75))          # cheekbones
        ball(0.135, dark, at(0.165, y0 - 0.335, 0.12 + z0, 0.25, flip=flip), scale=(1.0, 0.5, 0.82))   # sockets
        plate([(0.02, 0.0), (0.33, 0.14), (0.31, 0.24), (0.02, 0.1)], 0.14, bone, 0.03, at(0, y0 - 0.36, 0.17 + z0, flip=flip))   # the scowl
    gem([(0, 0.11), (0.06, -0.03), (0, 0.0), (-0.06, -0.03)], 0.08, dark, (0, 0.03), at(0, y0 - 0.4, -0.02 + z0))
    box((0.42, 0.34, 0.24), bone, 0.06, at(0, y0 - 0.14, -0.22 + z0))
    box((0.37, 0.05, 0.15), dark, 0.01, at(0, y0 - 0.3, -0.2 + z0))
    for i in range(5):   # the grin
        for row in (0, 1):
            box((0.064, 0.06, 0.066), bone, 0.014, at(-0.146 + 0.073 * i, y0 - 0.325 + 0.012 * abs(i - 2), -0.165 - 0.072 * row + z0))


def pirates():
    brass = mat("Brass", (0.72, 0.38, 0.09), 0.95, 0.3)
    bone = mat("Bone", (0.6, 0.47, 0.28), 0.0, 0.55)
    dark = mat("Socket", (0.01, 0.012, 0.012), 0.0, 0.9)
    teal = mat("Verdigris", (0.01, 0.2, 0.16), 0.55, 0.45, (0.0, 0.4, 0.3), 0.18)
    steel = mat("Blade", (0.62, 0.68, 0.72), 1.0, 0.2)
    grip = mat("Grip", (0.05, 0.03, 0.02), 0.1, 0.7)
    glow = mat("SeaGlow", (0.1, 1.0, 0.8), 0.0, 0.5, (0.05, 1.0, 0.75), 0.9)
    lathe([(0, 0.03), (0.68, 0.03), (0.68, -0.03), (0, -0.03)], teal, 64, matrix=at(0, 0.12, 0) @ FACE_FRONT, group="Wheel")
    ring(0.72, 0.085, brass, at(0, 0.1, 0), "Wheel", sides=12)
    ring(0.625, 0.016, glow, at(0, 0.05, 0), "Wheel", sides=6)
    knob = [(0, 0.0), (0.055, 0.0), (0.05, 0.08), (0.075, 0.1), (0.075, 0.13), (0.045, 0.15), (0.065, 0.22), (0.085, 0.29), (0.07, 0.35), (0, 0.37)]
    for i in range(8):
        turn = Matrix.Rotation(TAU * i / 8, 4, "Y")
        lathe(knob, brass, 16, matrix=turn @ at(0, 0.1, 0.76), group="Wheel")
        ball(0.036, brass, Matrix.Rotation(TAU * (i + 0.5) / 8, 4, "Y") @ at(0, 0.02, 0.72), "Wheel")
    # Crossed cutlasses
    blade = [(0.0, 0.0), (0.09, 0.0), (0.14, 0.3), (0.13, 0.6), (0.06, 0.86), (-0.06, 1.06), (-0.02, 0.8), (0.02, 0.55), (0.02, 0.3)]
    for flip in (False, True):
        m = at(0.52, -0.14 if flip else -0.19, -0.46, -1.0, 1.24, flip)
        plate(blade, 0.05, steel, 0.015, m)
        tube([(0.045, 0, 0.0), (0.045, 0, -0.22)], [0.042, 0.036], grip, matrix=m)
        ball(0.055, brass, m @ at(0.045, 0, -0.24))
        ring(0.12, 0.022, brass, m @ at(0.06, 0, -0.1), steps=20, sides=8, start=-math.pi / 2, end=math.pi / 2)
        box((0.22, 0.1, 0.035), brass, 0.012, m @ at(0.05, 0, 0.0))
    before = set(bpy.context.scene.objects)
    skull(bone, dark)
    for o in set(bpy.context.scene.objects) - before:   # (smaller, so the blades show on both sides)
        o.data.transform(at(0, -0.24, 0.14, 0, 0.74))


def underworld():
    bone = mat("PaleBone", (0.42, 0.36, 0.48), 0.1, 0.42)
    shade = mat("Shade", (0.1, 0.025, 0.2), 0.7, 0.35)
    eye = mat("SoulFire", (0.6, 0.12, 1.0), 0.0, 0.5, (0.6, 0.06, 1.0), 1.5)
    # The skull: cross-sections from crown to snout, ridged down the middle
    rows = [(0.42, 0.10, 0.12, 0.1), (0.3, 0.29, 0.26, 0.2), (0.12, 0.37, 0.33, 0.24), (-0.06, 0.34, 0.36, 0.2),
            (-0.24, 0.21, 0.37, 0.14), (-0.46, 0.15, 0.37, 0.1), (-0.68, 0.1, 0.33, 0.06), (-0.92, 0.02, 0.22, 0.02)]
    bm = bmesh.new()
    loops = []
    for z, w, d, b in rows:
        half = [(0.0, -d), (w * 0.42, -d * 0.8), (w * 0.92, -d * 0.3), (w, 0.04), (w * 0.6, b)]
        pts = half + [(0.0, b * 1.1)] + [(-x, y) for x, y in reversed(half[1:])]
        loops.append([bm.verts.new((x, y, z)) for x, y in pts])
    for a, b in zip(loops, loops[1:]):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(loops[0])
    bm.faces.new(list(reversed(loops[-1])))
    add(bm, bone)
    for flip in (False, True):
        # Eyes: a slanted dark socket with soul-fire burning in it
        gem([(-0.13, -0.05), (0.02, 0.05), (0.15, 0.13), (0.1, -0.03), (0.0, -0.09)], 0.2, shade, matrix=at(0.2, -0.24, 0.02, flip=flip))
        gem([(-0.09, -0.035), (0.02, 0.028), (0.1, 0.085), (0.06, -0.02), (0.0, -0.055)], 0.26, eye, matrix=at(0.2, -0.245, 0.015, flip=flip))
        gem([(0.0, 0.0), (0.24, 0.2), (0.32, 0.36), (0.13, 0.24), (-0.05, 0.1)], 0.16, bone, (0.12, 0.18), at(0.08, -0.26, 0.05, flip=flip))   # brow
        gem([(0, 0.06), (0.04, -0.12), (0.01, -0.02), (-0.015, -0.1)], 0.08, shade, (0.01, -0.02), at(0.05, -0.38, -0.5, flip=flip))   # nostril
        gem([(0.0, 0.1), (0.2, 0.02), (0.3, -0.16), (0.14, -0.1), (0.02, -0.12)], 0.14, bone, (0.12, -0.02), at(0.28, -0.06, -0.08, flip=flip))   # cheek
        gem([(0, 0.16), (0.07, 0.0), (0.0, -0.46), (-0.05, -0.05)], 0.12, bone, (0.01, 0.0), at(0.22, -0.1, -0.44, 0.12, flip=flip))   # tusk
        # Horns: out, then sweeping up and in to a point
        path, radii = [], []
        for i in range(15):
            t = i / 14
            a = -0.9 + t * 2.75
            path.append((0.5 + 0.42 * math.cos(a) - 0.12 * t, 0.02 - 0.24 * t * t, 0.58 + 0.52 * math.sin(a)))
            radii.append(0.15 * (1 - t) ** 0.75 + 0.004)
        flipm = at(flip=flip)
        tube([(0.18, 0.02, 0.24)] + path, [0.16] + radii, bone, sides=7, smooth=False, matrix=flipm)
        for k in (2, 4, 6):   # bands round the horns, glowing
            p, q = Vector(path[k]), Vector(path[k + 1])
            tube([p, p.lerp(q, 0.3)], [radii[k] * 1.1, radii[k] * 1.08], eye if k == 4 else shade, sides=7, smooth=False, matrix=flipm)
        gem(spike(0.34, 0.12), 0.1, shade, (0, 0.06), at(0.62, 0.1, -0.36, 2.7, flip=flip))
        gem(spike(0.26, 0.09), 0.08, shade, (0, 0.05), at(0.5, 0.12, -0.66, 2.9, flip=flip))
    gem(spike(0.36, 0.13), 0.12, eye, (0, 0.06), at(0, -0.12, 0.6))


SUITS = {
    "spade": [(0, 1.0), (0.45, 0.45), (0.78, 0.08), (0.82, -0.28), (0.55, -0.5), (0.22, -0.4), (0.12, -0.3), (0.3, -0.95), (-0.3, -0.95),
              (-0.12, -0.3), (-0.22, -0.4), (-0.55, -0.5), (-0.82, -0.28), (-0.78, 0.08), (-0.45, 0.45)],
    "heart": [(0, -0.95), (0.55, -0.35), (0.85, 0.15), (0.82, 0.55), (0.52, 0.8), (0.2, 0.7), (0, 0.42), (-0.2, 0.7), (-0.52, 0.8),
              (-0.82, 0.55), (-0.85, 0.15), (-0.55, -0.35)],
    "diamond": [(0, 1.0), (0.66, 0), (0, -1.0), (-0.66, 0)],
}


def wildcard():
    gold = mat("Gold", (0.95, 0.6, 0.16), 1.0, 0.22)
    black = mat("Lacquer", (0.012, 0.01, 0.014), 0.3, 0.18)
    red = mat("CasinoRed", (0.42, 0.01, 0.015), 0.25, 0.3)
    shine = mat("GoldGlow", (1.0, 0.75, 0.3), 0.0, 0.5, (1.0, 0.55, 0.1), 0.9)
    # Four aces, fanned out behind the chip
    for i, suit in enumerate(("spade", "heart", "spade", "diamond")):
        turn = -0.62 + 0.413 * i
        m = Matrix.Rotation(turn, 4, "Y") @ at(0, 0.14 - 0.045 * i, 0.62)
        w, h, c = 0.25, 0.4, 0.05
        card = [(-w + c, -h), (w - c, -h), (w, -h + c), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c), (-w, -h + c)]
        plate([(x * 1.06, z * 1.04) for x, z in card], 0.022, gold, 0.004, m)
        plate(card, 0.032, black, 0.004, m)
        plate([(x * 0.115, z * 0.125) for x, z in SUITS[suit]], 0.045, red if suit in ("heart", "diamond") else gold, 0.004, m @ at(0, 0, 0.1))
        plate([(0, 0.07), (0.055, -0.07), (0.028, -0.07), (0.0, 0.015), (-0.028, -0.07), (-0.055, -0.07)], 0.04, gold, 0.0, m @ at(-0.165, 0, 0.3))
    # The chip
    chip = at(0, -0.16, 0.0) @ FACE_FRONT
    lathe([(0, 0.08), (0.52, 0.08), (0.56, 0.05), (0.56, -0.05), (0.52, -0.08), (0, -0.08)], black, 64, matrix=chip)
    for i in range(8):
        a0 = TAU * i / 8 - 0.16
        arc = [(0.575 * math.cos(a0 + 0.08 * k), 0.575 * math.sin(a0 + 0.08 * k)) for k in range(5)]
        arc += [(0.42 * math.cos(a0 + 0.08 * k), 0.42 * math.sin(a0 + 0.08 * k)) for k in reversed(range(5))]
        plate(arc, 0.19, gold if i % 2 == 0 else red, 0.012, at(0, -0.16, 0))
    ring(0.38, 0.022, gold, at(0, -0.245, 0), sides=8)
    ring(0.33, 0.009, shine, at(0, -0.245, 0), sides=6)
    plate([(x * 0.21, z * 0.23) for x, z in SUITS["spade"]], 0.1, gold, 0.02, at(0, -0.25, 0.01))
    # Loaded dice
    pips = {1: [(0, 0)], 2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)], 5: [(-1, -1), (-1, 1), (0, 0), (1, -1), (1, 1)], 6: [(-1, -1), (-1, 0), (-1, 1), (1, -1), (1, 0), (1, 1)]}
    for flip in (False, True):
        m = at(0.36, -0.42, -0.5, flip=flip) @ Matrix.Rotation(0.35, 4, "X") @ Matrix.Rotation(-0.6, 4, "Z")
        box((0.36, 0.36, 0.36), gold, 0.05, m)
        faces = [Matrix.Identity(4), Matrix.Rotation(math.pi / 2, 4, "Z"), Matrix.Rotation(-math.pi / 2, 4, "Z"), Matrix.Rotation(math.pi / 2, 4, "X"), Matrix.Rotation(-math.pi / 2, 4, "X"), Matrix.Rotation(math.pi, 4, "Z")]
        for f, n in zip(faces, (5, 3, 6, 2, 1, 6)):
            for px, pz in pips[n]:
                ball(0.034, black, m @ f @ at(px * 0.1, -0.178, pz * 0.1), scale=(1, 0.35, 1))
    for flip in (False, True):   # gold leaves curling up the sides
        for i in range(4):
            t = 0.35 + i * 0.36
            gem([(0, 0.32), (0.09, 0.12), (0.03, -0.04), (-0.05, 0.1)], 0.07, gold, (0.015, 0.1), at(0.66 + 0.06 * math.sin(i), -0.06, -0.42 + i * 0.17, 1.15 - t * 0.55, 1.0, flip))
    gem(star(4, 0.24, 0.06), 0.1, shine, matrix=at(0, -0.46, -0.72))


def arsonists():
    glass = mat("BottleGlass", (0.55, 0.13, 0.02), 0.2, 0.08, (0.9, 0.18, 0.0), 0.12, 0.82)
    fuel = mat("Fuel", (0.9, 0.22, 0.01), 0.0, 0.4, (1.0, 0.2, 0.0), 0.5)
    rag = mat("Rag", (0.72, 0.6, 0.42), 0.0, 0.9)
    rock = mat("BurntRock", (0.045, 0.03, 0.028), 0.1, 0.85)
    lava = mat("Lava", (1.0, 0.3, 0.02), 0.0, 0.6, (1.0, 0.17, 0.0), 1.1)
    red = mat("RedSteel", (0.55, 0.02, 0.012), 0.7, 0.35)
    steel = mat("WornSteel", (0.5, 0.47, 0.44), 1.0, 0.35)
    label = mat("Label", (1.0, 0.62, 0.12), 0.1, 0.5, (1.0, 0.4, 0.02), 0.5)
    # A broken ring of rock, lava showing in the cracks
    ring(0.84, 0.035, lava, at(0, 0.12, 0), sides=8)
    for i in range(15):
        a = TAU * i / 15
        wide = 0.17 + 0.02 * math.sin(i * 2.3)
        out = 0.98 + 0.05 * math.sin(i * 4.1)
        pts = [(math.cos(a - wide) * 0.76, math.sin(a - wide) * 0.76), (math.cos(a - wide) * out, math.sin(a - wide) * out), (math.cos(a) * (out + 0.03), math.sin(a) * (out + 0.03)),
               (math.cos(a + wide) * out, math.sin(a + wide) * out), (math.cos(a + wide) * 0.76, math.sin(a + wide) * 0.76), (math.cos(a) * 0.74, math.sin(a) * 0.74)]
        plate(pts, 0.17 + 0.05 * (i % 3), rock, 0.025, at(0, 0.13, 0))
    # Crossed crowbars
    for flip in (False, True):
        m = at(0, 0.0 if flip else -0.05, -0.08, 0.78, 1.0, flip)
        tube([(0, 0, -0.8), (0, 0, 0.62), (0.03, 0, 0.74), (0.12, 0, 0.8), (0.22, 0, 0.75), (0.27, 0, 0.62)], [0.045, 0.045, 0.045, 0.045, 0.042, 0.02], red, 6, False, m)
        tube([(0, 0, -0.98), (0, 0, -0.78)], [0.012, 0.05], steel, 6, False, m)
    # The bottle
    lathe([(0, -0.86), (0.2, -0.86), (0.235, -0.82), (0.235, -0.22), (0.2, -0.06), (0.1, 0.1), (0.085, 0.2), (0.085, 0.36), (0.11, 0.37), (0.11, 0.43), (0.085, 0.44)],
          glass, 40, matrix=at(0, -0.3, 0))
    lathe([(0, -0.82), (0.2, -0.82), (0.2, -0.24), (0.0, -0.24)], fuel, 32, matrix=at(0, -0.3, 0))
    flame = [(0, 0.27), (0.05, 0.1), (0.12, 0.02), (0.1, -0.12), (0.13, -0.05), (0.15, -0.2), (0.08, -0.3), (-0.08, -0.3), (-0.15, -0.18), (-0.1, -0.04), (-0.07, -0.1), (-0.05, 0.06)]
    plate(flame, 0.04, label, 0.008, at(0, -0.545, -0.5))
    tube([(0, 0, 0.32), (0.01, 0, 0.46), (-0.02, -0.02, 0.56), (0.04, -0.02, 0.64)], [0.075, 0.1, 0.085, 0.03], rag, 9, False, at(0, -0.3, 0))
    tube([(0.03, -0.08, 0.44), (0.13, -0.12, 0.36), (0.12, -0.13, 0.2), (0.17, -0.12, 0.06)], [0.05, 0.055, 0.05, 0.015], rag, 7, False, at(0, -0.3, 0), flat=0.4)
    # Fire: three layers of tongues, hottest inside
    for n, (name, col, power, k) in enumerate((("FireRed", (1.0, 0.07, 0.0), 0.85, 1.0), ("FireOrange", (1.0, 0.27, 0.0), 1.0, 0.76), ("FireYellow", (1.0, 0.72, 0.15), 1.1, 0.48))):
        fire = mat(name, col, 0.0, 1.0, col, power)
        for x, h, lean, w in ((0, 0.82, 0.05, 0.2), (-0.17, 0.5, -0.12, 0.13), (0.18, 0.56, 0.14, 0.13), (0.07, 0.4, 0.26, 0.09), (-0.08, 0.62, -0.2, 0.1)):
            path = [(x * 0.35 * k, 0, 0.0), (x * k, 0, h * 0.22 * k), (x * k + lean * 0.35, 0, h * 0.52 * k), (x * k + lean * 0.05, 0, h * 0.78 * k), (x * k + lean, 0, h * k)]
            tube(path, [w * 0.5 * k, w * k, w * 0.72 * k, w * 0.34 * k, 0.002], fire, 9, True, at(0, -0.3 - 0.07 * n, 0.5), "Flame", 0.8)


def neutral():
    gold = mat("StreetGold", (0.85, 0.52, 0.12), 1.0, 0.27)
    pink = mat("NeonPink", (1.0, 0.1, 0.5), 0.0, 0.4, (1.0, 0.04, 0.4), 1.1)
    cyan = mat("NeonCyan", (0.1, 0.85, 1.0), 0.0, 0.4, (0.03, 0.75, 1.0), 1.0)
    velvet = mat("Velvet", (0.09, 0.015, 0.12), 0.0, 0.8)
    # A street crown: a gold band, seven points, neon jewels
    n = 7
    lathe([(0.7, -0.55), (0.76, -0.55), (0.76, -0.2), (0.7, -0.2), (0.7, -0.55)], gold, 56)
    for z in (-0.55, -0.2):
        lathe([(0.77 + 0.035 * math.cos(TAU * i / 8), z + 0.035 * math.sin(TAU * i / 8)) for i in range(9)], gold, 56)
    lathe([(0, 0.12), (0.35, 0.08), (0.62, -0.08), (0.68, -0.3), (0.68, -0.5), (0, -0.5)], velvet, 40)
    for i in range(n):
        spin = Matrix.Rotation(TAU * i / n, 4, "Z")
        plate([(-0.3, 0), (0.3, 0), (0.09, 0.3), (0, 0.72), (-0.09, 0.3)], 0.07, gold, 0.018, spin @ at(0, -0.74, -0.22) @ Matrix.Rotation(0.14, 4, "X"))
        ball(0.075, gold, spin @ at(0, -0.845, 0.52))
        gem(spike(0.13, 0.13, 1.0), 0.13, pink if i % 2 == 0 else cyan, matrix=spin @ at(0, -0.8, -0.04), centre=(0, 0))
        gem(star(4, 0.1, 0.05), 0.09, cyan if i % 2 == 0 else pink, matrix=spin @ Matrix.Rotation(TAU / n / 2, 4, "Z") @ at(0, -0.78, -0.375))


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
            o.data.transform(Matrix.Translation((0, 0.3, -0.5)))
            o.location = (0, -0.3, 0.5)
    return sum(len(p.vertices) - 2 for o in bpy.context.scene.objects if o.type == "MESH" for p in o.data.polygons)


def preview(path):
    scene = bpy.context.scene
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    scene.collection.objects.link(cam)
    cam.location = (0.9, -4.6, 0.7)
    cam.rotation_euler = (Vector((0, 0, 0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    for loc, power, col in (((-3, -4, 4), 420, (1, 0.95, 0.9)), ((4, -2, 1), 200, (0.5, 0.7, 1)), ((0, 4, 3), 380, (1, 0.6, 0.9))):
        l = bpy.data.lights.new("L", "AREA")
        l.energy, l.color, l.size = power, col, 2.0
        o = bpy.data.objects.new("L", l)
        o.location = loc
        o.rotation_euler = (-o.location).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(o)
    scene.render.resolution_x = scene.render.resolution_y = 640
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
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_apply=True, export_animations=False, export_texcoords=False)
        print("TOTEM %s: %d triangles, %d KB" % (clan, tris, os.path.getsize(path) // 1024))
        if shots:
            preview(os.path.join(shots, clan + ".png"))


if __name__ == "__main__":   # (the other Blender scripts import the helpers above)
    main()
