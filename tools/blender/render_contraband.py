# What Contraband is bought by (assets/contraband_<bundle>.png, the Contraband screen): the violet slabs, more of them each time, and
# something bigger to keep them in. No words or prices in the pictures: the game writes those.
#   500 a strapped stack    1200 a briefcase    2500 a crate, prised open    7000 a safe    15000 a shipping container, spilling over
# The heaps are really dropped there (Blender's physics). Lit, framed and inked as the rank emblems are (render_ranks.py).
#   blender --background --factory-startup --python tools/blender/render_contraband.py -- <folder> <full|look> [bundle]...     (none: all)
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh                                # noqa: E402
import bpy                                  # noqa: E402
from mathutils import Matrix, Vector, noise # noqa: E402
import make_totems as mt                    # noqa: E402
import render_ranks as rk                   # noqa: E402
from render_ranks import FACE_FRONT, MOVE, TAU, at, ball, box, chain, cut, curve, dark, gem, gold, lathe, light, loop, mat, mesh, nail, outline, plate, put_parts, ring, spin, steel, tube   # noqa: E402

BUNDLES = {}
VIEW = {}
L, D, T = 0.62, 0.27, 0.125                 # a slab: how long, how deep, how thick
VIOLET = "a03cff"


def bundle(n, turn=0.42, up=0.42):
    def add(fn):
        BUNDLES[n], VIEW[n] = (fn, VIOLET), (turn, up)
        return fn
    return add


# ── The slabs ────────────────────────────────────────────────────────────────

def one(fn):
    """Everything fn makes, as one mesh to put about."""
    done = put_parts()
    fn()
    objs = done()
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    me = o.data
    bpy.data.objects.remove(o)
    return me


def slabs():
    """The slab, cut four ways: a crystal bar in a frame of dark steel, a clasp round either end."""
    frame = steel("SlabFrame", (0.20, 0.17, 0.27), 0.22)
    clasp = steel("SlabClasp", (0.62, 0.58, 0.72), 0.16)
    shades = [mat("Slab%d" % i, tuple(v * 0.40 for v in c), 0.0, 0.2, c, 0.72, kind="plain") for i, c in enumerate(
        ((0.045, 0.004, 0.17), (0.13, 0.014, 0.46), (0.28, 0.035, 0.86), (0.44, 0.10, 1.0), (0.78, 0.46, 1.0)))]

    def shape(k, c=0.075):
        x, z = L / 2 - k, D / 2 - k
        c -= k * 0.4
        return [(x - c, z), (x, z - c), (x, -z + c), (x - c, -z), (-x + c, -z), (-x, -z + c), (-x, z - c), (-x + c, z)]

    def make(seed):
        def fn():
            flat = spin(-TAU / 4, "X")              # (drawn upright, laid down)
            plate(shape(0), T, frame, 0.014, flat)
            rng = random.Random(seed)
            for s in (-1, 1):
                q = flat @ (Matrix.Identity(4) if s < 0 else spin(math.pi, "Z"))
                bm = bmesh.new()
                low = [bm.verts.new((x, -T / 2 + 0.004, z)) for x, z in shape(0.030)]
                top = [bm.verts.new((x, -T / 2 - 0.030, z)) for x, z in shape(0.070)]
                for i in range(8):
                    j = (i + 1) % 8
                    bm.faces.new((low[i], low[j], top[j], top[i]))
                # its table: cracked across into long splinters
                mid = [bm.verts.new((x + rng.uniform(-0.03, 0.03), -T / 2 - 0.030 - rng.uniform(0.0, 0.012), rng.uniform(-0.03, 0.03))) for x in (-0.15, 0.0, 0.15)]
                for a, b, c in ((0, 1, 2), (1, 2, 2), (2, 3, 2), (3, 4, 1), (4, 5, 0), (5, 6, 0), (6, 7, 0), (7, 0, 1)):
                    bm.faces.new((top[a], top[b], mid[c]))
                bm.faces.new((top[4], mid[1], mid[0]))
                bm.faces.new((top[3], mid[2], mid[1]))
                bm.faces.new((top[0], mid[2], mid[1]))
                bm.faces.new((top[7], mid[1], mid[0]))
                bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
                cut(bm, shades, q, seed * 2 + (s > 0), True)
            for x in (-0.195, 0.195):
                w, h, k = D / 2 + 0.004, T / 2 + 0.030, 0.034
                loop([(x, -w + k, -h), (x, w - k, -h), (x, w, -h + k), (x, w, h - k), (x, w - k, h), (x, -w + k, h), (x, -w, h - k), (x, -w, -h + k)], 0.0125, clasp, None, 8)
        return one(fn)
    return [make(i) for i in range(4)]


def lay(me, m):
    o = bpy.data.objects.new("Slab", me)
    bpy.context.collection.objects.link(o)
    o.matrix_world = m
    return o


def drop(kinds, places, frames=110, floor=0.0, still=(), far=2.2, gone=lambda p: False):
    """Slabs let go from these places, onto what's there already; what's in the way as `still` isn't kept, nor what rolls off this far."""
    sc = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, floor))
    ground = bpy.context.object
    fixed = [o for o in sc.objects if o.type == "MESH"]
    new = [lay(kinds[i % len(kinds)], m) for i, m in enumerate(places)]
    bpy.context.view_layer.update()
    bpy.ops.rigidbody.world_add()
    w = sc.rigidbody_world
    w.substeps_per_frame, w.solver_iterations = 20, 30
    w.point_cache.frame_start, w.point_cache.frame_end = 1, frames
    if w.collection is None:
        w.collection = bpy.data.collections.new("bodies")
    for o in fixed + new:
        w.collection.objects.link(o)
        b = o.rigid_body
        b.type = "ACTIVE" if o in new else "PASSIVE"
        b.collision_shape = "CONVEX_HULL" if o in new else "MESH"
        b.friction, b.restitution = 0.75, 0.02
        b.use_margin, b.collision_margin = True, 0.002
        if o in new:
            b.mass, b.linear_damping, b.angular_damping = 1.0, 0.08, 0.25
    for f in range(1, frames + 1):
        sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    rest = [o.evaluated_get(dg).matrix_world.copy() for o in new]
    bpy.ops.rigidbody.world_remove()
    sc.frame_set(1)
    for o, m in zip(new, rest):
        o.matrix_world = m
        if m.translation.z < floor - 0.1 or m.translation.xy.length > far or gone(m.translation):
            bpy.data.objects.remove(o)
    for o in [ground] + list(still):
        bpy.data.objects.remove(o)
    return new


def any_way(rng, at_):
    return MOVE(at_) @ Matrix.Rotation(rng.uniform(0, TAU), 4, Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized())


def pour(rng, n, x, y, z, room=0.50):
    """Places for n slabs to fall from, over x (from, to) and y, from z up: none touching another as it's let go."""
    out = []
    while len(out) < n:
        i = 0
        spots = []
        while i < 60 and len(out) + len(spots) < n:
            p = Vector((rng.uniform(*x), rng.uniform(*y), z + rng.uniform(-0.04, 0.04)))
            if all((p - q).length > room for q in spots):
                spots.append(p)
            i += 1
        out += spots
        z += room * 0.95
    return [any_way(rng, p) for p in out]


def hidden(size, m):
    """In the way of what falls, and not in the picture."""
    return box(size, mat("Hidden", (0, 0, 0), kind="plain"), 0.0, m)


# ── What they come in ────────────────────────────────────────────────────────

@bundle("500", 0.40, 0.44)
def stack():
    kinds = slabs()
    rng = random.Random(3)
    paper = mat("KraftPaper", (0.42, 0.25, 0.12), 0.0, 0.85, kind="cloth")
    strap = mat("StrapWeb", (0.055, 0.050, 0.070), 0.0, 0.7, kind="leather")
    buckle = gold("Buckle")
    # torn out of its wrapping
    bm = bmesh.new()
    n = 130
    grid = {}
    for i in range(n + 1):
        for j in range(n + 1):
            x, y = (i / n - 0.5) * 1.84, (j / n - 0.5) * 1.62 + 0.10
            edge = max(abs(x) / 0.92, abs(y - 0.10) / 0.81) + 0.16 * noise.noise(Vector((x * 2.3, y * 2.3, 4.0))) + 0.06 * noise.noise(Vector((x * 9, y * 9, 1.0)))
            if edge < 0.93:
                up = max(0.0, edge - 0.55) ** 1.4 * 0.75
                grid[i, j] = bm.verts.new((x, y, 0.015 + up + 0.035 * abs(noise.noise(Vector((x * 3.6, y * 3.6, 0.0)))) + 0.02 * abs(noise.noise(Vector((x * 11, y * 11, 2.0))))))
    for i in range(n):
        for j in range(n):
            q = [grid.get(k) for k in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            if all(q):
                bm.faces.new(q)
    o = mt.add(bm, paper, "Body", 0.0, True)
    mod = o.modifiers.new("thick", "SOLIDIFY")
    mod.thickness = 0.012
    h = T + 0.075
    for level in range(4):
        for k in range(3):
            y = (k - 1) * (D + 0.018)
            z = 0.085 + h * (level + 0.5)
            m = spin(TAU / 4 * (level % 2), "Z") @ MOVE((rng.uniform(-0.012, 0.012), y * (L / (3 * D) * 0.72 + 0.28), 0))
            lay(kinds[(level * 3 + k) % 4], MOVE((0, 0.10, z)) @ m @ spin(rng.uniform(-0.03, 0.03), "Z"))
    top, w = 0.085 + h * 4, 0.42
    for a in (0.0, TAU / 4):
        q = MOVE((0, 0.10, 0)) @ spin(a, "Z")
        path = [(0, -w, 0.09), (0, -w, top - 0.03), (0, -w + 0.05, top + 0.012), (0, w - 0.05, top + 0.012), (0, w, top - 0.03), (0, w, 0.09)]
        for (x0, y0, z0), (x1, y1, z1) in zip(path, path[1:]):
            v = Vector((0, y1 - y0, z1 - z0))
            box((0.125, v.length + 0.01, 0.018), strap, 0.004, q @ MOVE((0, (y0 + y1) / 2, (z0 + z1) / 2)) @ Matrix.Rotation(math.atan2(v.z, v.y), 4, "X"))
    box((0.23, 0.17, 0.030), buckle, 0.010, MOVE((0, 0.10, top + 0.036)))
    box((0.13, 0.08, 0.036), strap, 0.006, MOVE((0, 0.10, top + 0.040)))
    for x, y, z, a, b in ((-0.66, -0.98, 0.10, 0.30, 0.0), (0.50, -1.06, 0.10, -0.42, 0.0), (0.02, -0.98, 0.25, 0.10, 0.50)):
        lay(kinds[int(abs(x) * 10) % 4], MOVE((x, y, z)) @ spin(a, "Z") @ spin(b, "Y") @ spin(0.05, "X"))


def case(w, d, h, deep, open_, hide, metal, lining, m):
    """A case with its lid up: hide over boards, metal along every edge and on its corners, padded inside."""
    done = put_parts()
    t = 0.05

    def tray(z0, high, face):
        box((w, d, t), hide, 0.012, MOVE((0, 0, z0 + (t / 2 if face > 0 else -t / 2))))
        for s in (-1, 1):
            box((t, d, high), hide, 0.012, MOVE((s * (w - t) / 2, 0, z0 + face * high / 2)))
            box((w, t, high), hide, 0.012, MOVE((0, s * (d - t) / 2, z0 + face * high / 2)))
        for z in (z0, z0 + face * high):
            loop([(-w / 2, -d / 2, z), (w / 2, -d / 2, z), (w / 2, d / 2, z), (-w / 2, d / 2, z)], 0.024, metal, None, 8)
        for x in (-1, 1):
            for y in (-1, 1):
                tube([(x * w / 2, y * d / 2, z0), (x * w / 2, y * d / 2, z0 + face * high)], [0.024, 0.024], metal, 8, False)
                box((0.17, 0.17, 0.13), metal, 0.022, MOVE((x * (w / 2 - 0.05), y * (d / 2 - 0.05), z0 + face * 0.045)))
                for k in ((0.02, 0.09), (0.09, 0.02)):
                    ball(0.014, metal, MOVE((x * (w / 2 + 0.02 - (0.08 if k[0] > 0.05 else 0)), y * (d / 2 + 0.02 - (0.08 if k[1] > 0.05 else 0)), z0 + face * 0.05)))
    tray(0.0, h, 1)
    box((w - 0.10, d - 0.10, 0.03), lining, 0.01, MOVE((0, 0, 0.07)))
    lid = put_parts()
    tray(0.0, deep, 1)
    p = (w - 0.12) / 11              # its padding, quilted, a strap across it
    for i in range(11):
        x = (i - 5) * p
        for y in (-1, 1):
            box((p * 0.97, d / 2 - 0.10, 0.10), lining, 0.038, MOVE((x, y * (d / 4 - 0.015), 0.070)))
    box((w - 0.10, 0.10, 0.022), hide, 0.006, MOVE((0, 0.05, 0.125)))
    for i in range(5):
        lathe([(0, 0.014), (0.022, 0.012), (0.026, 0.0), (0, 0)], metal, 16, matrix=MOVE(((i - 2) * p * 2.5, 0.05, 0.136)))
    lid(MOVE((0, d / 2, h)) @ Matrix.Rotation(open_, 4, "X") @ MOVE((0, -d / 2, 0)) @ MOVE((0, 0, deep)) @ Matrix.Rotation(math.pi, 4, "Y"))
    # latches, and its handle
    for s in (-1, 1):
        box((0.17, 0.035, 0.15), metal, 0.012, MOVE((s * w * 0.30, -d / 2 - 0.02, h - 0.10)))
        box((0.09, 0.03, 0.10), gold("CaseBrass"), 0.010, MOVE((s * w * 0.30, -d / 2 - 0.045, h - 0.09)))
        box((0.09, 0.05, 0.07), metal, 0.01, MOVE((s * 0.20, -d / 2 - 0.02, h * 0.52)))
    tube([(-0.20, -d / 2 - 0.05, h * 0.52), (-0.17, -d / 2 - 0.16, h * 0.44), (0.0, -d / 2 - 0.19, h * 0.41), (0.17, -d / 2 - 0.16, h * 0.44), (0.20, -d / 2 - 0.05, h * 0.52)], [0.030, 0.038, 0.044, 0.038, 0.030], hide, 12)
    done(m)


@bundle("1200", 0.44, 0.52)
def briefcase():
    kinds = slabs()
    hide = mat("CaseLeather", (0.055, 0.042, 0.066), 0.0, 0.42, kind="leather")
    lining = mat("CaseVelvet", (0.14, 0.018, 0.30), 0.0, 0.8, kind="velvet")
    w, d, h = 2.12, 1.40, 0.44
    case(w, d, h, 0.20, -1.92, hide, steel("CaseSteel", (0.52, 0.50, 0.60), 0.2), lining, Matrix.Identity(4))
    rng = random.Random(5)
    for i in range(3):
        for j in range(4):
            lay(kinds[(i + j * 3) % 4], MOVE(((i - 1) * 0.665, (j - 1.5) * 0.315, 0.185)) @ spin(rng.uniform(-0.03, 0.03), "Z"))
            if (i, j) not in ((1, 0), (0, 0)):
                lay(kinds[(i * 2 + j) % 4], MOVE(((i - 1) * 0.665 + rng.uniform(-0.02, 0.02), (j - 1.5) * 0.315, 0.385)) @ spin(rng.uniform(-0.05, 0.05), "Z"))
    places = pour(rng, 8, (-0.55, 0.55), (-0.25, 0.25), 0.85, 0.66)
    places += [MOVE((x, y, 0.14)) @ spin(a, "Z") for x, y, a in ((-0.75, -1.18, 0.30), (0.50, -1.24, -0.22), (0.98, -1.05, -0.9))]
    drop(kinds, places, 90)


def crowbar(paint_, bright, m):
    path = curve([(0, 0, -1.0), (0, 0, 0.2), (0, 0, 0.75), (0.03, 0, 0.92), (0.14, 0, 1.03), (0.27, 0, 1.0), (0.35, 0, 0.88)], 40)
    n = len(path)
    tube([tuple(p) for p in path], [0.050] * (n - 5) + [0.048, 0.046, 0.042, 0.038, 0.032], paint_, 6, matrix=m)
    for s in (-1, 1):
        rk.blade([(0.33 + 0.02 * s, 0.93), (0.37 + 0.04 * s, 0.84), (0.40 + 0.06 * s, 0.74)], [0.040, 0.034, 0.01], 0.028, bright, m)
    rk.blade([(0, -0.98), (0, -1.05), (0, -1.13)], [0.05, 0.075, 0.07], 0.024, bright, m)


@bundle("2500", 0.46, 0.44)
def crate():
    kinds = slabs()
    wood = mat("CrateWood", (0.34, 0.185, 0.080), 0.0, 0.6, kind="wood")
    pale = mat("CrateBatten", (0.46, 0.27, 0.125), 0.0, 0.6, kind="wood")
    iron = steel("NailIron", (0.40, 0.40, 0.45), 0.3)
    band = dark("CrateBand", (0.075, 0.070, 0.090), 0.35)
    straw = mat("Straw", (0.70, 0.46, 0.14), 0.0, 0.8, kind="plain")
    rng = random.Random(8)
    w, d, h, t = 1.90, 1.30, 1.06, 0.055

    def boards(m, wide, high, n):
        """A side: planks lying across, a batten down each end, nailed."""
        for i in range(n):
            b = high / n
            box((wide, t, b * 0.955), wood, 0.012, m @ MOVE((rng.uniform(-0.008, 0.008), rng.uniform(-0.006, 0.006), b * (i + 0.5))) @ spin(rng.uniform(-0.006, 0.006)))
            for s in (-1, 1):
                for k in (-0.25, 0.25):
                    ball(0.017, iron, m @ MOVE((s * (wide / 2 - 0.09), -t - 0.030, b * (i + 0.5 + k))), scale=(1, 0.5, 1))
        for s in (-1, 1):
            box((0.17, t * 0.9, high * 1.02), pale, 0.014, m @ MOVE((s * (wide / 2 - 0.09), -t * 0.93, high / 2)))
    for s, m in (("front", MOVE((0, -d / 2, 0))), ("back", MOVE((0, d / 2, 0)) @ spin(math.pi, "Z")), ("left", MOVE((-w / 2, 0, 0)) @ spin(-TAU / 4, "Z")), ("right", MOVE((w / 2, 0, 0)) @ spin(TAU / 4, "Z"))):
        boards(m, w + t if s in ("front", "back") else d - t, h, 4)
    for s in (-1, 1):                # steel corners
        for y in (-1, 1):
            box((0.20, 0.018, 0.20), band, 0.006, MOVE((s * (w / 2 - 0.07), y * (d / 2 + 0.082), 0.11)))
            box((0.20, 0.018, 0.20), band, 0.006, MOVE((s * (w / 2 - 0.07), y * (d / 2 + 0.082), h - 0.11)))
            box((0.018, 0.20, 0.20), band, 0.006, MOVE((s * (w / 2 + 0.082), y * (d / 2 - 0.07), h - 0.11)))
            box((0.018, 0.20, 0.20), band, 0.006, MOVE((s * (w / 2 + 0.082), y * (d / 2 - 0.07), 0.11)))
    # its lid, off, leaning on its side
    lid = put_parts()
    for i in range(5):
        box((0.275, t, w * 0.96), wood, 0.012, MOVE(((i - 2) * 0.285, 0, w * 0.48)) @ spin(rng.uniform(-0.01, 0.01)))
    for z in (0.30, w * 0.96 - 0.30):
        box((1.42, t * 0.9, 0.17), pale, 0.014, MOVE((0, -t * 0.95, z)))
        for i in range(5):
            nail(0.012, 0.09, iron, MOVE(((i - 2) * 0.285, 0.02, z)) @ Matrix.Rotation(-TAU / 4, 4, "X"))
    lid(MOVE((-w / 2 - 0.42, 0.10, 0.0)) @ spin(-TAU / 4 + 0.10, "Z") @ Matrix.Rotation(-0.24, 4, "X") @ MOVE((0, 0, 0)))
    crowbar(mat("BarPaint", (0.40, 0.030, 0.022), 0.4, 0.4, kind="paint"), iron, MOVE((0.62, -0.98, 0.72)) @ Matrix.Rotation(-0.42, 4, "X") @ spin(0.32) @ Matrix.Scale(0.98, 4))
    fill = hidden((w - 0.05, d - 0.05, 0.62), MOVE((0, 0, 0.35)))
    places = pour(rng, 40, (-0.60, 0.60), (-0.32, 0.32), 1.10, 0.56)
    places += [MOVE((x, y, 0.16)) @ spin(a, "Z") for x, y, a in ((-0.62, -1.10, 0.35), (-0.10, -1.28, -0.15), (1.30, -0.62, 1.1), (1.22, -0.95, -0.4))]
    drop(kinds, places, 200, 0.0, [fill], 1.75)
    # straw: sticking out over the edge, and on the ground
    bm = bmesh.new()
    for i in range(420):
        out = i % 5 == 0
        a = rng.uniform(0, TAU)
        if out:
            p = Vector((rng.uniform(-1.2, 1.35), rng.uniform(-1.35, -0.80), 0.012))
            v = Vector((math.cos(a), math.sin(a), rng.uniform(0.0, 0.12)))
        else:
            side = rng.random()
            p = Vector((rng.uniform(-0.90, 0.90), rng.choice((-0.60, -0.56, 0.58)), h - 0.10)) if side < 0.7 else Vector((rng.choice((-0.88, 0.88)), rng.uniform(-0.56, 0.56), h - 0.10))
            v = Vector((rng.uniform(-0.8, 0.8), rng.uniform(-0.9, 0.3), rng.uniform(0.25, 1.0))).normalized()
        n, r = rng.uniform(0.16, 0.38), 0.0065
        s = v.cross(Vector((0.3, 0.2, 1))).normalized() * r
        u = v.cross(s).normalized() * r
        bend = Vector((rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), -0.12 if not out else 0.0)) * n
        for a0, b0 in ((p, p + v * n * 0.5 + bend * 0.2), (p + v * n * 0.5 + bend * 0.2, p + v * n + bend)):
            q = [bm.verts.new(c + k) for c in (a0, b0) for k in (s, u, -s, -u)]
            for k in range(4):
                bm.faces.new((q[k], q[(k + 1) % 4], q[4 + (k + 1) % 4], q[4 + k]))
    mt.add(bm, straw)


@bundle("7000", 0.36, 0.34)
def safe():
    kinds = slabs()
    body = mat("SafePaint", (0.052, 0.058, 0.085), 0.6, 0.38, kind="paint")
    inner = dark("SafeInside", (0.055, 0.045, 0.080), 0.4)
    st = steel("SafeSteel", (0.52, 0.53, 0.60), 0.2)
    g = gold("SafeGold")
    glow = light("SafeLight", (0.45, 0.10, 1.0), 2.6)
    rng = random.Random(12)
    w, d, h, t = 1.95, 1.35, 2.05, 0.17
    box((w, d, t), body, 0.045, MOVE((0, 0, t / 2 + 0.10)))
    box((w, d, t), body, 0.045, MOVE((0, 0, h - t / 2 + 0.10)))
    box((w, t, h), body, 0.045, MOVE((0, d / 2 - t / 2, h / 2 + 0.10)))
    for s in (-1, 1):
        box((t, d, h), body, 0.045, MOVE((s * (w - t) / 2, 0, h / 2 + 0.10)))
        for y in (-1, 1):
            lathe([(0, 0), (0.11, 0.0), (0.13, 0.03), (0.10, 0.12), (0, 0.12)], st, 28, matrix=MOVE((s * (w / 2 - 0.18), y * (d / 2 - 0.18), 0)))
    # the frame its door shuts against, a line of gold round it, rivets
    f0, x, z0, z1 = -d / 2 - 0.012, w / 2, 0.10, h + 0.10
    for r, m_, y in ((0.030, g, f0), (0.016, st, f0 - 0.004)):
        k = 0.055 if m_ is g else 0.145
        loop([(-x + k, y, z0 + k), (x - k, y, z0 + k), (x - k, y, z1 - k), (-x + k, y, z1 - k)], r, m_, None, 8)
    for i in range(9):
        for s in (-1, 1):
            ball(0.022, st, MOVE((s * (x - 0.10), f0 - 0.005, z0 + 0.16 + i * (h - 0.32) / 8)), scale=(1, 0.6, 1))
    iw, ih = w - 2 * t, h - 2 * t
    for s in (-1, 1):
        box((0.02, d - t, ih), inner, 0.0, MOVE((s * (iw / 2 - 0.011), -0.05, h / 2 + 0.10)))
    box((iw, 0.02, ih), inner, 0.0, MOVE((0, d / 2 - t - 0.012, h / 2 + 0.10)))
    shelf = 0.10 + t + ih * 0.52
    box((iw, d - t - 0.12, 0.05), st, 0.01, MOVE((0, -0.02, shelf)))
    tube([(-iw / 2 + 0.06, -d / 2 + 0.16, z1 - t - 0.045), (iw / 2 - 0.06, -d / 2 + 0.16, z1 - t - 0.045)], [0.026, 0.026], glow, 10, False)
    tube([(-iw / 2 + 0.06, -d / 2 + 0.16, shelf - 0.055), (iw / 2 - 0.06, -d / 2 + 0.16, shelf - 0.055)], [0.020, 0.020], glow, 10, False)
    # stacked on both floors, end on
    hh = T + 0.076
    for base, rows, seed in ((shelf + 0.028, 3, 1), (0.10 + t + 0.005, 3, 2)):
        for k in range(rows):
            for i in range(5):
                if k == rows - 1 and (i + seed) % 3 == 0:
                    continue
                for y in (0.0, 0.40):
                    lay(kinds[(i + k * 2 + seed) % 4], MOVE(((i - 2) * 0.300 + rng.uniform(-0.008, 0.008), -0.26 + y + rng.uniform(-0.03, 0.03), base + hh * (k + 0.5))) @ spin(TAU / 4 + rng.uniform(-0.04, 0.04), "Z"))
    # the door, open: its inside, the works that lock it
    door = put_parts()
    dw, dh, dt = w - 0.14, h - 0.14, 0.20
    box((dw, dt, dh), body, 0.045, Matrix.Identity(4))
    box((dw - 0.30, 0.06, dh - 0.30), inner, 0.02, MOVE((0, 0.115, 0)))
    q = MOVE((0, 0.15, 0)) @ spin(math.pi, "Z")
    loop([(-dw / 2 + 0.16, -0.02, -dh / 2 + 0.16), (dw / 2 - 0.16, -0.02, -dh / 2 + 0.16), (dw / 2 - 0.16, -0.02, dh / 2 - 0.16), (-dw / 2 + 0.16, -0.02, dh / 2 - 0.16)], 0.024, g, q, 8)
    for a in range(24):
        box((0.055, 0.075, 0.075), g, 0.008, q @ spin(TAU * a / 24) @ MOVE((0, -0.045, 0.415)))
    lathe([(0, 0.10), (0.14, 0.10), (0.16, 0.07), (0.30, 0.07), (0.32, 0.05), (0.40, 0.05), (0.41, 0.0), (0, 0.0)], g, 72, matrix=q @ FACE_FRONT)
    for r in (0.23, 0.36):
        ring(r, 0.012, inner, q @ MOVE((0, -0.075, 0)), steps=60, sides=6)
    for a in range(6):
        lathe([(0, 0.13), (0.026, 0.12), (0.032, 0.09), (0.032, 0.05), (0, 0.05)], st, 6, False, q @ spin(TAU * (a + 0.5) / 6) @ MOVE((0, 0, 0.235)) @ FACE_FRONT)
    ring(0.52, 0.018, st, q @ MOVE((0, -0.02, 0)), steps=72, sides=8)
    for i, (sx, sz, n) in enumerate(((1, 0, 3), (-1, 0, 3), (0, 1, 2), (0, -1, 2))):       # its bolts, shot out past the edge
        for k in range(n):
            o = (k - (n - 1) / 2) * (0.52 if sx else 0.62)
            a, b = (Vector((sx * 0.40, 0, o * 0.35)), Vector((sx * (dw / 2 - 0.20), 0, o))) if sx else (Vector((o * 0.35, 0, sz * 0.40)), Vector((o, 0, sz * (dh / 2 - 0.20))))
            tube([tuple(a + Vector((0, -0.04, 0))), tuple(b + Vector((0, -0.04, 0)))], [0.026, 0.026], st, 10, False, q)
            e = b + Vector((sx * 0.02, -0.045, sz * 0.02))
            box((0.20 if sx else 0.15, 0.09, 0.15 if sx else 0.20), st, 0.014, q @ MOVE(e))
            z_ = Vector((sx, 0, sz)).to_track_quat("Z", "Y").to_matrix().to_4x4()
            lathe([(0, 0.0), (0.052, 0.0), (0.052, 0.21), (0.040, 0.235), (0, 0.235)], st, 24, matrix=q @ MOVE((sx * (dw / 2 - 0.04) if sx else o, 0.12, sz * (dh / 2 - 0.04) if sz else o)) @ z_)
    # and its wheel and dial, on the outside
    o_ = MOVE((0, -0.10, 0))
    lathe([(0, 0.18), (0.07, 0.17), (0.09, 0.12), (0.09, 0.0), (0, 0)], g, 32, matrix=o_ @ FACE_FRONT)
    ring(0.30, 0.036, g, o_ @ MOVE((0, -0.15, 0)), steps=60, sides=12)
    for a in range(5):
        tube([(0, -0.14, 0.05), (0, -0.15, 0.30), (0, -0.16, 0.40)], [0.028, 0.026, 0.020], g, 10, matrix=o_ @ spin(TAU * a / 5))
        ball(0.040, g, o_ @ spin(TAU * a / 5) @ MOVE((0, -0.16, 0.41)))
    for z in (-0.62, 0.62):
        lathe([(0, -0.17), (0.062, -0.17), (0.062, 0.17), (0, 0.17)], st, 28, matrix=MOVE((-dw / 2 - 0.03, 0.04, z)))
    door(MOVE((-w / 2 + 0.02, -d / 2 - 0.06, h / 2 + 0.10)) @ spin(-1.80, "Z") @ MOVE((dw / 2, -0.10, 0)))
    # what didn't fit
    places = pour(rng, 30, (-0.30, 0.78), (-d / 2 - 0.62, -d / 2 - 0.30), 0.30, 0.52)
    drop(kinds, places, 200, 0.0, (), 2.1)


@bundle("15000", 0.44, 0.38)
def container():
    kinds = slabs()
    coat = mat("ContainerPaint", (0.034, 0.034, 0.044), 0.5, 0.40, kind="paint")
    edge = gold("ContainerFrame", (0.92, 0.52, 0.14), 0.22)
    inside = dark("ContainerInside", (0.050, 0.036, 0.075), 0.5)
    st = steel("ContainerSteel", (0.50, 0.50, 0.57), 0.24)
    g = gold("LockGold")
    glow = light("ContainerLight", (0.45, 0.10, 1.0), 3.0)
    rng = random.Random(21)
    w, d, h = 2.70, 2.50, 2.35

    def ribbed(wide, high, m, n):
        """A wall of pressed steel."""
        out = []
        p = wide / n
        for i in range(n):
            x = -wide / 2 + p * i
            out += [(x, 0.0), (x + p * 0.30, 0.0), (x + p * 0.45, 0.075), (x + p * 0.80, 0.075), (x + p * 0.95, 0.0)]
        out.append((wide / 2, 0.0))
        v = [(x, -y, z) for z in (0.0, high) for x, y in out]
        k = len(out)
        o = mesh(v, [(i, i + 1, k + i + 1, k + i) for i in range(k - 1)], coat, m)
        mod = o.modifiers.new("thick", "SOLIDIFY")
        mod.thickness, mod.offset = 0.03, 1.0
        return o
    ribbed(d, h, MOVE((-w / 2, 0, 0.10)) @ spin(-TAU / 4, "Z"), 10)
    ribbed(d, h, MOVE((w / 2, 0, 0.10)) @ spin(TAU / 4, "Z"), 10)
    ribbed(w, h, MOVE((0, d / 2, 0.10)) @ spin(math.pi, "Z"), 10)
    box((w, d, 0.07), mat("ContainerFloor", (0.16, 0.085, 0.045), 0.0, 0.6, kind="wood"), 0.0, MOVE((0, 0, 0.12)))
    for x in (-1, 1):
        for y in (-1, 1):
            box((0.17, 0.17, h + 0.10), edge, 0.018, MOVE((x * w / 2, y * d / 2, h / 2 + 0.10)))
            for z in (0.10, h + 0.12):
                box((0.24, 0.24, 0.21), st, 0.022, MOVE((x * w / 2, y * d / 2, z)))
                for s in ((0, -1), (x, 0)):
                    lathe([(0.0, 0.01), (0.055, 0.01), (0.055, -0.02), (0, -0.02)], inside, 20, matrix=MOVE((x * w / 2 + s[0] * 0.122, y * d / 2 + s[1] * 0.122 * (1 if y < 0 else 0), z)) @ (FACE_FRONT if s[0] == 0 else spin(TAU / 4 * x, "Z") @ FACE_FRONT))
        for z in (0.10, h + 0.12):
            box((0.13, d, 0.14), edge, 0.014, MOVE((x * w / 2, 0, z)))
    for z in (0.10, h + 0.12):
        for y in (-1, 1):
            box((w, 0.14, 0.15), edge, 0.014, MOVE((0, y * d / 2, z)))
    tube([(-w / 2 + 0.16, -d / 2 + 0.12, h - 0.02), (w / 2 - 0.16, -d / 2 + 0.12, h - 0.02)], [0.030, 0.030], glow, 10, False)
    # its doors, thrown open
    for s in (-1, 1):
        door = put_parts()
        dw, dh = w / 2 - 0.05, h - 0.12
        ribbed(dw - 0.10, dh - 0.10, MOVE((0, 0, 0.05)), 4)
        for x in (-1, 1):
            box((0.09, 0.10, dh), edge, 0.012, MOVE((x * (dw / 2 - 0.045), -0.02, dh / 2)))
        for z in (0.05, dh - 0.05):
            box((dw, 0.10, 0.10), edge, 0.012, MOVE((0, -0.02, z)))
        for x in (-0.24, 0.24):      # the bars that lock it
            tube([(x, -0.15, -0.05), (x, -0.15, dh + 0.05)], [0.030, 0.030], st, 12, False)
            for z in (0.10, dh * 0.36, dh * 0.70, dh - 0.10):
                box((0.12, 0.08, 0.08), st, 0.010, MOVE((x, -0.135, z)))
            box((0.32, 0.03, 0.06), st, 0.008, MOVE((x + 0.12 * -s, -0.20, dh * 0.44)) @ spin(0.10 * s))
        for z in (0.30, dh * 0.5, dh - 0.30):
            box((0.20, 0.07, 0.11), st, 0.010, MOVE((s * (dw / 2 - 0.04), -0.06, z)))
        door(MOVE((s * (w / 2 - 0.01), -d / 2 - 0.09, 0.16)) @ spin(s * 1.86, "Z") @ MOVE((-s * dw / 2, 0, 0)))
    # the chain that held it shut, cut, and its padlock
    chain([(-0.55, -d / 2 - 1.42, 0.05), (-0.30, -d / 2 - 1.55, 0.05), (0.0, -d / 2 - 1.50, 0.05), (0.22, -d / 2 - 1.62, 0.05)], 0.030, st)
    lock = MOVE((0.52, -d / 2 - 1.58, 0.075)) @ spin(0.5, "Z") @ Matrix.Rotation(-TAU / 4, 4, "X")
    box((0.30, 0.13, 0.26), g, 0.035, lock)
    tube([(-0.09, 0, 0.12), (-0.09, 0, 0.25), (0.0, 0, 0.34), (0.09, 0, 0.25), (0.09, 0, 0.20)], [0.026] * 5, st, 12, matrix=lock)
    lathe([(0, 0.012), (0.035, 0.012), (0.04, 0.0), (0, 0)], inside, 20, matrix=lock @ MOVE((0, -0.066, 0.0)) @ FACE_FRONT)
    # a heap of them: a ramp under it, so it's as big as it looks
    ramp = mesh([(-w / 2 + 0.06, -d / 2 - 0.20, 0.0), (w / 2 - 0.06, -d / 2 - 0.20, 0.0), (w / 2 - 0.06, d / 2 - 0.06, 1.45), (-w / 2 + 0.06, d / 2 - 0.06, 1.45), (-w / 2 + 0.06, d / 2 - 0.06, 0.0), (w / 2 - 0.06, d / 2 - 0.06, 0.0)],
                [(0, 1, 2, 3), (3, 2, 5, 4), (0, 4, 5, 1), (0, 3, 4), (1, 5, 2)], mat("Hidden", (0, 0, 0), kind="plain"))
    drop(kinds, pour(rng, 190, (-w / 2 + 0.42, w / 2 - 0.42), (-d / 2 - 0.35, d / 2 - 0.42), 1.9, 0.52), 330, 0.0, [ramp], 2.75, lambda p: abs(p.x) > w / 2 and p.y > -d / 2 - 0.55 or abs(p.x) > w / 2 + 0.25)
    ribbed(w, d, MOVE((0, d / 2, h + 0.08)) @ Matrix.Rotation(TAU / 4, 4, "X"), 11)      # (its roof last: they fell in through there)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    os.makedirs(args[0], exist_ok=True)
    for b in args[2:] or list(BUNDLES):
        rk.shoot(b, os.path.abspath(args[0]), args[1] == "look", BUNDLES, *VIEW[b])
