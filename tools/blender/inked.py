# Small models for the game drawn as the comic is, light worked out here and an ink outline round them: the turf map's boats (make_turf_life.py) and the
# arenas' animals (make_critters.py). COLOR: the paint, its nooks darker; UV, in quarters: x what it is (0 painted, 1 its ink outline, 2 and 3 lamps that
# flash in turn), y how it glows; UV2: x how much of its own lamps' light falls there, in quarters, or (part_of) which part of it that is, in 16ths.
import math
import os
import random

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from set_life import Bag

FLASH = {"Flash|2": ("ff3028", 2), "Flash|3": ("3868ff", 3)}


def paint_of(m):
    """(its colour as light, how it glows, what it is)."""
    if m in FLASH:
        c, kind = FLASH[m]
        glow = 1.0
    else:
        p = m.split("|")
        c, glow, kind = (p[1], float(p[2]), 0) if p[0] == "Glow" else (p[-1], 0.0, 0)
    return np.array([(int(c[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)]), glow, kind


def model(name, make, seed=3, big=0.2, ink=0.085, least=0.55, reach=2.6, open_=True, apart=(), **how):
    """make(bag, random, **how) fills a bag, or gives back {part's number: bag} (how: what else it's told). big: a metre of it in the game; ink: how thick
    its outline is; least: smaller things than this have none; reach: how near something has to be to shade a nook; open_: a deck laid upside down is
    seen from above; apart: parts that shade nothing."""
    b, r = Bag(), random.Random(seed)
    parted = make(b, r, **how)
    whole = []
    for part, bag in parted.items() if parted else ((None, b),):
        for (m, smooth), parts in bag.got.items():
            c, glow, kind = paint_of(m)
            for v, l, n in parts:
                at, faces = 0, []
                for k in n:
                    faces.append([int(i) for i in l[at:at + k]])
                    at += k
                whole.append((v, faces, c, glow, kind, smooth, part))
    tree_v, tree_f = [], []
    for v, faces, *_, part in whole:
        if part in apart:
            continue
        o = len(tree_v)
        tree_v += [Vector(p) for p in v]
        tree_f += [[i + o for i in f] for f in faces]
    tree = BVHTree.FromPolygons(tree_v, tree_f)
    rays = []
    for i in range(40):                                                          # (a hemisphere's worth)
        z = (i + 0.5) / 40
        a = i * 2.399963
        rays.append(Vector((math.sqrt(1 - z * z) * math.cos(a), math.sqrt(1 - z * z) * math.sin(a), z)))
    lit = [(Vector(v.mean(0)), c, glow) for v, faces, c, glow, *_ in whole if glow >= 1.0]
    verts, faces_, cols, uvs, uv2, smooths = [], [], [], [], [], []
    for v, faces, c, glow, kind, smooth, part in whole:
        pts = [Vector(p) for p in v]
        norms = [Vector((0, 0, 0)) for _ in pts]
        o = len(verts)
        verts += pts
        for f in faces:
            nrm = Vector((0, 0, 0))
            for i in range(1, len(f) - 1):
                nrm += (pts[f[i]] - pts[f[0]]).cross(pts[f[i + 1]] - pts[f[0]])
            if nrm.length < 1e-9:
                continue
            nrm.normalize()
            mid = sum((pts[i] for i in f), Vector((0, 0, 0))) / len(f)
            for i in f:
                norms[i] += nrm
            deck = open_ and len(faces) > 1 and nrm.z < -0.2 and mid.z > 0.4
            up = -nrm if deck and tree.ray_cast(mid + nrm * 0.02, nrm, 0.4)[0] is None and tree.ray_cast(mid - nrm * 0.02, -nrm, 6.0)[0] is None else nrm
            turn = up.to_track_quat("Z", "Y").to_matrix()
            faces_.append([i + o for i in f])
            smooths.append(smooth)
            for i in f:
                p = pts[i].lerp(mid, 0.12) + up * 0.0115 * reach
                if glow or kind:
                    shade, own = 1.0, 0.0
                else:
                    shade = 1 - 0.80 * sum(1.0 if tree.ray_cast(p, turn @ q, reach)[0] is not None else 0.0 for q in rays) / len(rays)
                    own = 0.0
                    for at_, lc, g in lit:
                        d = at_ - p
                        l2 = d.length_squared
                        if l2 < 36:
                            own += min(g, 2.0) * max(0.0, 0.25 + 0.75 * up.dot(d) / max(math.sqrt(l2), 0.01)) / (0.8 + l2 * 1.6)
                cols.append((*(c * shade), 1.0))
                uvs.append((float(kind), glow))
                uv2.append((min(own * 0.55, 1.5) if part is None else part / 4, 0.0))
        size = max((v.max(0) - v.min(0)))
        if not glow and size > least and sorted(v.max(0) - v.min(0))[1] > least * 0.4:   # its outline: the same shape a little bigger, seen from inside only
            o = len(verts)
            verts += [p + (n.normalized() if n.length > 1e-6 else Vector((0, 0, 1))) * ink for p, n in zip(pts, norms)]
            for f in faces:
                faces_.append([i + o for i in f])
                smooths.append(False)
                for i in f:
                    cols.append((0.004, 0.003, 0.008, 1.0))
                    uvs.append((1.0, 0.0))
                    uv2.append((0.0 if part is None else part / 4, 0.0))
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-p.x * big, -p.y * big, p.z * big) for p in verts], [], faces_)     # (turned about: -Y here is +Z there)
    me.polygons.foreach_set("use_smooth", smooths)
    ca = me.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
    ca.data.foreach_set("color", np.array(cols, np.float32).ravel())
    me.color_attributes.active_color = ca
    for n, d in (("UVMap", uvs), ("UV2", uv2)):
        a = np.array(d, np.float32) / 4.0                                        # (kept within 0 to 1)
        a[:, 1] = 1 - a[:, 1]                                                    # (glTF turns it over)
        me.uv_layers.new(name=n).data.foreach_set("uv", a.ravel())
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    mt = bpy.data.materials.get("Boat") or bpy.data.materials.new("Boat")
    me.materials.append(mt)
    print("  %s: %d faces" % (name, len(faces_)), flush=True)
    return ob


def save(out):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_yup=True, export_apply=True, export_animations=False, export_texcoords=True,
                              export_normals=True, export_materials="EXPORT", export_vertex_color="ACTIVE", export_all_vertex_colors=False)
