# Films the arenas matches are played in: each set (set_places.py, set_table.py, set_rim.py) is filmed once with Cycles through the camera the game has
# (arena_3d.gd), given the comic's ink and paint (develop.py), and laid back over the same shapes in the game (film3d.gdshader). How a place is lit and what
# its floor has been through is its line in LOOKS, below. Files: assets/film/<arena>*.webp|png|jpg, assets/models/set_<arena>.glb.
#   blender --background --factory-startup --python tools/blender/render_arena.py -- <folder> <size: 1> <full|quick|look|spots|flat|sway|shapes|again|folk|folklook|moves|place> <arena>...
# <arena>@winter, <arena>@halloween: the same place at that time of the year (set_season.py): its files are <arena>_winter...
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy                                  # noqa: E402
import bmesh                                # noqa: E402
import numpy as np                          # noqa: E402
from mathutils import Matrix, Vector        # noqa: E402
import detail                               # noqa: E402
import develop                              # noqa: E402
import film                                 # noqa: E402
import make_sets                            # noqa: E402
import set_fine                             # noqa: E402
import set_season                           # noqa: E402
import sways                                # noqa: E402

ROOT = film.ROOT
EYE, AT, FOV, ASIDE = (0.0, 8.0, 8.9), (0.0, 0.0, 0.35), 42.0, 0.222      # (arena_3d.gd's: Godot's axes)
OVER = 1.10                                   # how much more than the screen shows: the camera leans


def g(v):
    return Vector((v[0], -v[2], v[1]))        # Godot's axes to Blender's


def camera(table, w, h, over=OVER):
    eye, at = g(table.get("eye", EYE)), g(table.get("look", AT))
    fov = math.radians(table.get("fov", FOV))
    aside = (eye - at).length * math.tan(fov / 2) * ASIDE
    q = (at - eye).to_track_quat("-Z", "Y")
    c = bpy.data.cameras.new("cam")
    c.sensor_fit, c.angle_y = "VERTICAL", 2 * math.atan(math.tan(fov / 2) * over)
    c.clip_start, c.clip_end = 0.05, table.get("end", 400)
    o = bpy.data.objects.new("cam", c)
    o.matrix_world = Matrix.Translation(eye - q @ Vector((1, 0, 0)) * aside) @ q.to_matrix().to_4x4()
    bpy.context.collection.objects.link(o)
    bpy.context.scene.camera = o
    bpy.context.view_layer.update()
    r = bpy.context.scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    return o


def rays(table, over=OVER, w=None, h=None):
    """Which way each point of the picture is from the camera (set_fine.py looks along them)."""
    o = camera(table, w or W, h or H, over)
    eye, turn = o.matrix_world.translation.copy(), o.matrix_world.to_3x3()
    ty = math.tan(o.data.angle_y / 2)
    tx = ty * (w or W) / (h or H)
    bpy.data.objects.remove(o)
    return lambda u, v: (eye, (turn @ Vector(((u - 0.5) * 2 * tx, (0.5 - v) * 2 * ty, -1.0))).normalized())


# ── The set, in pieces ───────────────────────────────────────────────────────

BLUE = {"bluebrazier": "60b0ff"}              # (props whose flame isn't orange)


def islands(me):
    """Which connected piece each corner of a mesh belongs to (corners at the same spot count as joined)."""
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    e = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    _, same = np.unique(np.round(co * 1000).astype(np.int64) @ np.array([1, 200003, 40000600009]), return_inverse=True)
    lab = np.arange(same.max() + 1 if n else 0)
    e = same[e]
    while True:                                                             # (hook, then jump: a few rounds whatever its shape)
        a, b = lab[e[:, 0]], lab[e[:, 1]]
        lo, hi = np.minimum(a, b), np.maximum(a, b)
        new = lab.copy()
        np.minimum.at(new, hi, lo)
        while True:
            j = new[new]
            if (j == new).all():
                break
            new = j
        if (new == lab).all():
            return co, lab[same]
        lab = new


def cut(me, keep):
    """A copy of a mesh with only these faces."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[f for f, k in zip(bm.faces, keep) if not k], context="FACES")
    out = bpy.data.meshes.new(me.name)
    bm.to_mesh(out)
    bm.free()
    for m in me.materials:
        out.materials.append(m)
    return out


class Pieces:
    def __init__(self):
        self.back, self.stands, self.moves, self.flames, self.things = [], [], [], [], []


def put(name, me, under=None):
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.parent = under
    return o


TABLE = (0.0, 1.0, 4.9, 4.3)                  # what the cards cover: its middle, how far out it goes


PLACES = [[-3.75, -2.7, 0.5, 1.15], [-3.5, 3.55, 0.7, 1.0], [4.05, 3.45, -0.7, 1.0]]


def under_cards(name, mid, size, look):
    """Which pieces lie or stand where the cards go: those are left out, but for the ground itself, grit and the place's own (look["keep"])."""
    p = name.split("|")
    if look.get("town") or p[0] not in ("S", "Glow", "Glass", "Paint", "Shatter", "Window", "Pic") or p[1] in look.get("keep", ()):
        return np.zeros(len(mid), bool)
    inside = np.hypot((mid[:, 0] - TABLE[0]) / TABLE[2], (mid[:, 1] - TABLE[1]) / TABLE[3]) < 1
    inside &= (mid[:, 2] < 2.5) & (size.max(1) < 8.6)
    if look.get("bare") and p[1] == "plaster":                              # (no scraps of what was painted on it round them either)
        inside |= (mid[:, 2] + size[:, 2] / 2 < 0.08) & (np.abs(mid[:, 0]) < 7.5)
    if look.get("litter"):                                                  # (leaves and clover lie where they fell)
        inside &= (mid[:, 2] + size[:, 2] / 2 > 0.13) | (size.max(1) > 0.28)
    if p[0] == "Glow" and len(p) < 4:                                                      # (a line of light on the floor: none of it comes in under them)
        x, y = (np.maximum(0, np.abs(mid[:, j] - TABLE[j]) - size[:, j] / 2) / TABLE[2 + j] for j in (0, 1))
        inside |= (np.hypot(x, y) < 1) & (mid[:, 2] + size[:, 2] / 2 < 0.2)
    if p[1] in ("rock", "soil", "brick", "sand", "blocks", "concrete"):
        inside &= size.max(1) > 0.13
    if look.get("buried") and p[0] == "S" and len(p) < 4 and p[1] != "snow":    # (deep snow: nothing small lies on top of it anywhere)
        top = mid[:, 2] + size[:, 2] / 2
        inside |= (top < 0.12) & (top > -0.3) & (size.max(1) < 0.45) & (np.abs(mid[:, 0]) < 12)
    return inside


def build(s, look, names, table):
    """The set as objects: what's behind everything (ground, walls), what stands before it, what moves, and where fire burns."""
    got = Pieces()
    todo = [(name, bm, None, None) for name, bm in s.bm.items() if name not in look.get("drop", ())]
    camera(table, W, H)
    at = view(table)

    def before_cards(p):
        """Does what's at p lie, stand or hover where the cards are?"""
        if look.get("town"):
            return False
        x, y, _ = at(p)
        x, y = 0.5 + (x - 0.5) * SHAPE * OVER / (16 / 9), 0.5 + (y - 0.5) * OVER      # (as the screen has it)
        return math.hypot((p.x - TABLE[0]) / TABLE[2], (p.y - TABLE[1]) / TABLE[3]) < 1 or 0.31 < x < 0.81 and 0.17 < y < 0.84
    for i, (how, speed, where, bms, only) in enumerate(s.movers):
        if how == "roof" or how in ("spin", "roll", "float") and before_cards(where.translation):
            continue
        if how == "table":
            todo += [(name, bm, None, None) for name, bm in bms.items()]
            continue
        n = "Move_%s_%d_%d" % (how, round(speed * 100), i)
        if how in ("flame", "wisp"):
            col = next((k.split("|")[1] for k in bms if k.startswith("Glow")), "ffa040")
            top = max(v.co.z for bm in bms.values() for v in bm.verts)
            n += "_%s_%d" % (col, round(top * 210))
        e = put(n, None)
        e.matrix_world = where
        if how in ("flame", "wisp"):
            got.flames.append(e)
        else:
            todo += [(name, bm, e, how) for name, bm in bms.items()]
    for name, bm, under, how in todo:
        me = bpy.data.meshes.new(name.split("|")[0])
        bm.to_mesh(me)
        if not me.polygons:
            continue
        me.materials.append(bpy.data.materials[name])
        if under:
            got.moves.append(put("Set_" + name.replace("|", "_"), me, under))
            continue
        co, lab = islands(me)
        k = lab.max() + 1
        lo, hi = np.full((k, 3), 1e9, np.float32), np.full((k, 3), -1e9, np.float32)
        np.minimum.at(lo, lab, co)
        np.maximum.at(hi, lab, co)
        size = hi - lo
        calm = under_cards(name, (lo + hi) / 2, size, look)
        first = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("loop_start", first)
        lv = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", lv)
        face = lab[lv[first]]
        big = (size.max(1) > 3.6) | (hi[:, 2] < 0.10)                       # (what lies flat belongs to the ground)
        for part, which in ((got.back, (big & ~calm)[face]), (got.stands, ~(big | calm)[face])):
            if which.any():
                part.append(put("Set_" + name.replace("|", "_"), me if which.all() else cut(me, which)))
    # The three the game can break (arena_props.gd PLACES, or the table's own "props") stand where it'll stand them
    three = [(n, p[0], -p[1], 0, p[3], p[2], None) for n, p in zip(names, table.get("props") or PLACES)]
    for i, (name, x, y, z, k, turn, only) in enumerate(s.marks + three):
        breaks = i >= len(s.marks)
        f = os.path.join(ROOT, "assets", "models", "prop_%s.glb" % name)
        if not os.path.exists(f):
            continue
        was = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=f)
        new = [o for o in bpy.data.objects if o not in was]
        e = put("Prop_%s_%d" % (name, i), None)
        e.matrix_world = Matrix.Translation((x, y, z)) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Scale(k, 4)
        for o in new:
            if o.parent is None:
                o.parent = e
        bpy.context.view_layer.update()
        for o in new:
            if o.name.startswith("Flame") and breaks:                       # (the game has its own)
                bpy.data.objects.remove(o)
            elif o.name.startswith("Flame"):                                # (fire's the game's: it burns)
                at = [o.matrix_world @ Vector(c) for c in o.bound_box]
                lo, hi = [min(c[j] for c in at) for j in range(3)], [max(c[j] for c in at) for j in range(3)]
                q = put("Move_flame_100_%d_%s_%d" % (900 + i, BLUE.get(name, "ffa040"), round((hi[2] - lo[2]) * 150)), None)
                q.matrix_world = Matrix.Translation(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]))
                got.flames.append(q)
                bpy.data.objects.remove(o)
            elif o.type == "MESH":
                (got.things if breaks else got.stands).append(o)
    bpy.context.view_layer.update()
    return got


def light(about, look):
    sc = bpy.context.scene
    w = sc.world = bpy.data.worlds.new("w")
    w.use_nodes = True
    n = film.Nodes(w.node_tree)
    n.n.clear()
    b = n.new("Background")
    n.put(b.inputs[0], film.lin(look.get("ambient", about.get("ambient", "606080"))))
    b.inputs[1].default_value = float(about.get("level", 0.5)) * look.get("sky", 0.22)
    n.t.links.new(b.outputs[0], n.new("OutputWorld").inputs[0])
    d = bpy.data.lights.new("key", "SUN")
    d.energy, d.color, d.angle = float(about.get("power", 1.0)) * look.get("key", 0.9), film.lin(about.get("key", "ffffff")), 0.12
    o = bpy.data.objects.new("key", d)
    f = g(look.get("from", about.get("from", (0.5, 0.9, 0.6))))
    o.matrix_world = Matrix.Translation(f * 10) @ f.to_track_quat("Z", "Y").to_matrix().to_4x4()
    bpy.context.collection.objects.link(o)
    if look.get("over"):                                                    # (a big soft lamp over the table: colour, how strong)
        d = bpy.data.lights.new("over", "AREA")
        d.shape, d.size, d.color, d.energy = "DISK", look.get("wide", 5.0), film.lin(look["over"][0]), look["over"][1]
        d.spread = 1.9
        o = bpy.data.objects.new("over", d)
        o.location = (0, 1.2, 9.0)
        o.visible_glossy = False
        bpy.context.collection.objects.link(o)


def cycles(samples, denoise=True):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.device = detail.gpu()
    c.samples, c.use_adaptive_sampling, c.adaptive_threshold = samples, True, 0.015
    c.use_denoising = denoise
    if denoise:
        c.denoiser = "OPTIX" if c.device == "GPU" else "OPENIMAGEDENOISE"
        c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 8, 4, 4, 6
    c.sample_clamp_indirect, c.blur_glossy = 6.0, 0.6
    c.caustics_reflective = c.caustics_refractive = False
    sc.view_settings.view_transform = "Raw"
    f = sc.render.image_settings
    f.media_type = "MULTI_LAYER_IMAGE"
    f.file_format, f.color_depth, f.exr_codec = "OPEN_EXR_MULTILAYER", "16", "ZIP"


def alive(name):
    """The kinds of life the game gives an arena's still picture (arenas.json)."""
    d = json.load(open(os.path.join(ROOT, "godot", "data", "arenas.json"), encoding="utf-8"))
    return {e.get("kind") for a in (d if isinstance(d, list) else d["arenas"]) if a.get("id") == name for e in a.get("fx", [])}


def shoot(name, w, h, over, table, seen, hidden, samples, out):
    """One picture: what the camera sees, and what's only there for its light and shadow."""
    r = bpy.context.scene.render
    if bpy.context.scene.camera:
        bpy.data.objects.remove(bpy.context.scene.camera)
    camera(table, w, h, over)
    for o in seen:
        o.visible_camera = True
    for o in hidden:
        o.visible_camera = False
    bpy.context.scene.cycles.samples = samples
    f = os.path.join(out, "%s_%d.exr" % (name, os.getpid()))      # (a room can be filmed for two things at once)
    r.filepath = f
    t = time.time()
    bpy.ops.render.render(write_still=True)
    got = develop.read(f)
    os.remove(f)
    if not r.film_transparent:
        c = bpy.context.scene.camera
        ty = math.tan(c.data.angle_y / 2)
        lamps = [(tuple(o.matrix_world.translation), tuple(v * o.data.energy for v in o.data.color)) for o in bpy.data.objects
                 if o.type == "LIGHT" and o.data.type == "POINT" and not o.hide_render]
        got["Eye"] = (np.array(c.matrix_world.translation, np.float32), np.array(c.matrix_world.to_3x3(), np.float32), ty * w / h, ty, lamps)     # (develop.air)
    print("  %s %.1f s" % (name, time.time() - t), flush=True)
    return got


# ── What the game gets ───────────────────────────────────────────────────────

SHAPE = 2.2
W, H = 3520, 1600                             # the arena's picture: as sharp as a 1440-line screen, with room at the sides


def view(table, over=OVER, w=W, h=H):
    """The world to where it is in the picture (x, y: 0..1 from the top left) and how far off."""
    o = bpy.context.scene.camera
    inv = o.matrix_world.inverted()
    ty = math.tan(o.data.angle_y / 2)
    tx = ty * w / h

    def at(p):
        q = inv @ Vector(p)
        d = -q.z
        return (0.5 + q.x / d / tx / 2, 0.5 - q.y / d / ty / 2, d)
    return at


def relief(whole, depth, table, step=8, much=0.05):
    """What the simplified shapes have lost but the film has (a tree in blossom is a thousand petals, each too small to keep: the game would show what's
    behind them): sheets where the film saw them, from how far off it is. depth: the film's. Returns how much of the picture was lost."""
    dg = bpy.context.evaluated_depsgraph_get()
    from mathutils.bvhtree import BVHTree
    b = bmesh.new()
    b.from_object(whole, dg)
    tree = BVHTree.FromBMesh(b)
    b.free()
    h, w = depth.shape[0] // step, depth.shape[1] // step
    cells = depth[:h * step, :w * step].reshape(h, step, w, step).transpose(0, 2, 1, 3).reshape(h, w, -1)
    near = np.sort(cells, -1)[:, :, step * step // 4]                          # (the front of it, not its nearest leaf)
    ray = rays(table, OVER, depth.shape[1], depth.shape[0])
    ahead = ray(0.5, 0.5)[1]
    lost, at = np.zeros((h, w), bool), {}
    for j in range(h):
        for i in range(w):
            eye, d = ray((i + 0.5) / w, (j + 0.5) / h)
            hit = tree.ray_cast(eye, d)
            k = d.dot(ahead)
            far = (hit[0] - eye).length * k if hit[0] is not None else 1e4
            lost[j, i] = near[j, i] < 60 and far - near[j, i] > much * far
            at[j, i] = (eye, d / k)
    grown = lost.copy()
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        grown |= np.roll(np.roll(lost, dy, 0), dx, 1) & (near < 60)
    n = sum(np.roll(np.roll(lost, dy, 0), dx, 1).astype(int) for dy in (-1, 0, 1) for dx in (-1, 0, 1))
    grown &= n >= 3                                                           # (not a wire, or a twig by itself)
    bm, v = bmesh.new(), {}
    for j, i in zip(*np.nonzero(grown)):
        around = near[max(0, j - 1):j + 2, max(0, i - 1):i + 2][lost[max(0, j - 1):j + 2, max(0, i - 1):i + 2]]
        eye, d = at[j, i]
        v[j, i] = (bm.verts.new(eye + d * float(np.median(around))), float(np.median(around)))
    for (j, i) in list(v):
        q = [v.get(k) for k in ((j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1))]
        if all(q) and max(x[1] for x in q) < min(x[1] for x in q) * 1.10:
            bm.faces.new([x[0] for x in q])
    bmesh.ops.delete(bm, geom=[x for x in bm.verts if not x.link_faces], context="VERTS")
    bmesh.ops.triangulate(bm, faces=bm.faces)
    if len(bm.faces):
        me = bpy.data.meshes.new("Relief")
        bm.to_mesh(me)
        me.materials.append(whole.data.materials[0])
        put("Film_relief", me)
    print("  relief: %.1f%% of the picture had no shape, %d faces for it" % (100 * lost.mean(), len(bm.faces)), flush=True)
    bm.free()
    return bpy.data.objects.get("Film_relief")


def proxy(parts, moves, flames, s, path, fine, tiny=(0.16, 0.05), depth=None, table=None):
    """The shapes the pictures are laid on: only what the camera can see, simplified, nothing on them but where they are.
    tiny: what's smaller than this, or lower, is left to the picture. depth: the film's, to find what that lost by."""
    t = time.time()
    dg = bpy.context.evaluated_depsgraph_get()
    cam = bpy.context.scene.camera.matrix_world.translation
    side = bpy.context.scene.camera.matrix_world.to_3x3() @ Vector((1, 0, 0))
    eyes = [cam, cam + side * 0.6 + Vector((0, 0, 0.35)), cam - side * 0.6 + Vector((0, 0, 0.35)), cam + side * 0.6 - Vector((0, 0, 0.35)), cam - side * 0.6 - Vector((0, 0, 0.35))]
    bm = bmesh.new()
    for o, clutter in parts:
        me = o.evaluated_get(dg).to_mesh()
        b = bmesh.new()
        b.from_mesh(me)
        b.transform(o.matrix_world)
        if clutter and len(b.verts):                                        # (what's too small to matter stays in the picture only)
            t_ = bpy.data.meshes.new("t")
            b.to_mesh(t_)
            co, lab = islands(t_)
            k = lab.max() + 1
            lo, hi = np.full((k, 3), 1e9, np.float32), np.full((k, 3), -1e9, np.float32)
            np.minimum.at(lo, lab, co)
            np.maximum.at(hi, lab, co)
            d = hi - lo
            small = (d.max(1) < tiny[0]) | (d[:, 2] < tiny[1])
            b.verts.ensure_lookup_table()
            bmesh.ops.delete(b, geom=[v for v in b.verts if small[lab[v.index]]], context="VERTS")
            bpy.data.meshes.remove(t_)
        n = len(b.faces)
        if n > 260:
            bmesh.ops.remove_doubles(b, verts=b.verts, dist=0.002)
            bmesh.ops.dissolve_limit(b, angle_limit=math.radians(4), verts=b.verts, edges=b.edges)
        t_ = bpy.data.meshes.new("t")
        bmesh.ops.triangulate(b, faces=b.faces)
        b.to_mesh(t_)
        b.free()
        bm.from_mesh(t_)
        bpy.data.meshes.remove(t_)
        o.evaluated_get(dg).to_mesh_clear()
    # Only what's seen
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromBMesh(bm)
    at = view(None)
    bm.faces.ensure_lookup_table()
    gone = []
    for f in bm.faces:
        mid = f.calc_center_median()
        pts = [mid] + [mid.lerp(v.co, 0.8) for v in f.verts]
        if f.calc_area() > 0.6:
            if all(at(v.co)[2] < 0 for v in f.verts):
                gone.append(f)
            continue
        ok = False
        for p in pts:
            x, y, d = at(p)
            if d < 0 or not (-0.06 < x < 1.06 and -0.06 < y < 1.06):
                continue
            for e in eyes:
                way = p - e
                l = way.length
                hit = tree.ray_cast(e, way / l, l - 0.012)
                if hit[0] is None or hit[2] == f.index:
                    ok = True
                    break
            if ok:
                break
        if not ok:
            gone.append(f)
    seen = len(bm.faces) - len(gone)
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    me = bpy.data.meshes.new("Film")
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    bm.to_mesh(me)
    bm.free()
    film_, moves_ = bpy.data.materials.new("Film"), bpy.data.materials.new("FilmMoves")
    me.materials.append(film_)
    whole = put("Film", me)
    if len(me.polygons) > fine:
        d = whole.modifiers.new("d", "DECIMATE")
        d.ratio = fine / len(me.polygons)
    keep = [whole]
    if depth is not None:
        more = relief(whole, depth, table)
        keep += [more] if more else []
    # What moves: where each corner stood when it was filmed goes with it
    for o in moves:
        me = o.data
        rest = o.matrix_world
        b = bmesh.new()
        b.from_mesh(me)
        bmesh.ops.triangulate(b, faces=b.faces)
        me = bpy.data.meshes.new("Moves")
        b.to_mesh(me)
        b.free()
        me.materials.append(moves_)
        uv = [me.uv_layers.new(name=n) for n in ("A", "B")]
        co = [rest @ v.co for v in me.vertices]
        for l in me.loops:
            p = co[l.vertex_index]
            uv[0].data[l.index].uv = (p.x, 1.0 - p.z)                        # (as Godot has them: x, y; the exporter turns v over)
            uv[1].data[l.index].uv = (-p.y, 0.0)
        q = put("Moves", me, o.parent)
        q.matrix_parent_inverse = o.matrix_parent_inverse
        q.matrix_local = o.matrix_local
        keep += [q, o.parent]
    keep += flames
    for i, (what, x, y, z, r) in enumerate(s.touches):
        e = put("Touch_%s_%d_%d" % (what, round(r * 100), i), None)
        e.location = (x, y, z)
        keep.append(e)
    for i, (kind, x, y, z, c, big, n) in enumerate(s.lives):                 # (lights that come and go, steam: arena_folk.gd)
        e = put("Live_%s_%s_%d_%d_%d" % (kind, c, round(big), n, i), None)
        e.location = (x, y, z)
        keep.append(e)
    for i, (x, y, z, c, live, reach, only) in enumerate(s.lamps):
        e = put("Lamp_%s_%d_%d_%d" % (c, round(live * 10), round(reach * 10), i), None)
        e.location = (x, y, z)
        keep.append(e)
    for i, (way, x, y, z) in enumerate(s.roads):                             # (a city's: its streets, its districts)
        e = put("Road_%d_%d" % (way, i), None)
        e.location = (x, y, z)
        keep.append(e)
    for name, (x, y) in s.names.items():
        e = put("District_" + name, None)
        e.location = (x, y, 0)
        keep.append(e)
    bpy.ops.object.select_all(action="DESELECT")
    for o in keep:
        o.hide_set(False)
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=True, export_animations=False,
                              export_normals=False, export_texcoords=True, export_materials="EXPORT", export_vertex_color="NONE")
    print("  shapes: %d of %d faces seen, %d KB, %.1f s" % (seen, seen + len(gone), os.path.getsize(path) // 1024, time.time() - t), flush=True)


def fill(a, solid, reach):
    """Colour spread out from where there is some (solid 0..1) over where there isn't."""
    w = solid[..., None].astype(np.float32)
    out, r = a * w, reach
    total, best = w.copy(), a * w
    for r in (2, 5, 12, 30, 80):
        if r > reach * 1.5:
            break
        n, d = develop.blur(a * w, r), develop.blur(w, r)
        take = (1 - np.clip(total, 0, 1)) * np.clip(d * 40, 0, 1)
        best += n / np.maximum(d, 1e-5) * take
        total += take
    return best / np.maximum(total, 1e-5) * np.clip(total * 1.0, 0, 1)


def faces(path, n, last=None):
    """assets/film/<name>_n.webp: which way what's in the picture faces, half as big (film3d.gdshader, room.gdshader: what lights up in the game lights it from
    its own side). last: something else to be told in its b."""
    h, w = n.shape[0] // 2, n.shape[1] // 2
    n = n / np.maximum(np.linalg.norm(n, axis=-1), 1e-3)[..., None] * 0.5 + 0.5
    if last is not None:
        n[..., 2] = last
    develop.write(path, n[:h * 2, :w * 2].reshape(h, 2, w, 2, 3).mean((1, 3)), 88)


def fires(got, table, over, w, h):
    """Where the flames are in a picture this big (develop.burn)."""
    camera(table, w, h, over)
    bpy.context.view_layer.update()
    at = view(table, over, w, h)
    ty, out = math.tan(bpy.context.scene.camera.data.angle_y / 2), []
    for i, e in enumerate(got.flames):
        n = e.name.split("_")
        x, y, d = at(e.matrix_world.translation)
        if d > 0.5:
            tall = max(0.3, float(n[5].split(".")[0]) / 100) * 1.5 * e.matrix_world.to_scale().z
            col = n[4]
            out.append((x * w, y * h, d, tall / d / ty / 2 * h, [int(col[j:j + 2], 16) / 255 for j in (0, 2, 4)], (i * 11) % 48))
    return sorted(out, key=lambda f: -f[2])


def spots(got, table, a, path):
    """Where the still picture's flames and lamps are (in the 1536 x 1024 its effects are placed by): tools/arena_spots.mjs reads it."""
    h, w = a["Depth"].shape[:2]
    out = {"flames": [], "lamps": []}
    for x, y, d, tall, c, _ in fires(got, table, 1280 / 1080, w, h):
        if 0 < x < w and 0 < y < h and a["Depth"][int(y), int(x)] > d - 0.5:
            out["flames"].append([round(x / w * 1536), round((y - tall * 0.4) / h * 1024), round(tall / h * 1024), "#%02x%02x%02x" % tuple(int(v * 255) for v in c)])
    at = view(table, 1280 / 1080, w, h)
    for o in bpy.data.objects:
        if o.type == "LIGHT" and o.data.type == "POINT" and o.data.shadow_soft_size < 0.6:
            x, y, d = at(o.matrix_world.translation)
            if d > 0.5 and 0 < x < 1 and 0 < y < 1 and a["Depth"][int(y * h), int(x * w)] > d - 1.0:
                c = [v / max(max(o.data.color), 1e-6) for v in o.data.color]
                c = [12.92 * v if v < 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055 for v in c]
                out["lamps"].append([round(x * 1536), round(y * 1024), round(o.data.energy), "#%02x%02x%02x" % tuple(int(v * 255) for v in c)])
    json.dump(out, open(path, "w"))


def burnt(p, a, got, table, over):
    sheet = develop.read_picture(os.path.join(ROOT, "assets", "live", "fx.webp"))[..., 0]
    return develop.burn(p, a["Depth"], fires(got, table, over, p.shape[1], p.shape[0]), sheet)


def sways_map(name, w, h, over, table, out):
    """assets/film/<name>_s.png: what in the picture moves by itself, how far and how (sways.py)."""
    sways.film()
    a = shoot(name + "_s", w, h, over, table, [o for o in bpy.data.objects if o.type == "MESH"], [], 1, out)
    m = sways.chart(a["Combined"], a["Depth"], 2 * a["Eye"][3])
    develop.write(os.path.join(out, name + "_s.png"), m)
    print("  sways: %.1f%% of it" % (100 * (m[..., 0] > 0.02).mean()), flush=True)


def arena(name, about, names, out, k, only):
    import set_places
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    name, _, season = name.partition("@")
    s = set_places.make_set(name)
    look = dict(LOOKS.get(name, {}))
    keep = [(p[0], -p[1], 0.55) for p in about.get("table", {}).get("props") or PLACES]
    set_fine.fine(s, name, rays(about.get("table", {})), TABLE + (), keep=keep)
    if season:
        look = set_season.look(name, season, look)
        set_season.dress(s, name, season, rays(about.get("table", {})), TABLE + (), keep)
    if look.get("apron"):                                                    # (more ground, where the picture sees past the set's edge)
        s.ground(make_sets.S(*look["apron"]), -45, -16, 45, 45, -0.25, 0.12, 1.0, 1.5)
    table = about.get("table", {})
    got = build(s, look, names, table)
    if only in ("sway", "again"):
        for o in got.moves + got.things:
            o.hide_render = True
        cycles(1, False)
        bpy.context.view_layer.use_pass_z = True
        sways_map(name + ("_" + season if season else ""), W // 4, H // 4, OVER, table, out)
    if only in ("shapes", "again"):                                                    # (the shapes again, for a film that stays as it is)
        for o in got.moves + got.things:
            o.hide_render = True
        cycles(1, False)
        bpy.context.scene.cycles.use_adaptive_sampling = False
        bpy.context.view_layer.use_pass_z = True
        name += "_" + season if season else ""
        a = shoot(name, W // 2, H // 2, OVER, table, got.back + got.stands, [], 1, out)
        camera(table, W, H)
        proxy([(o, False) for o in got.back] + [(o, True) for o in got.stands], got.moves, got.flames, s, os.path.join(out, "set_%s.glb" % name), 70000, depth=a["Depth"], table=table)
    if only in ("sway", "shapes", "again"):
        print("%s: done in %.1f s" % (name, time.time() - t0), flush=True)
        return
    look.setdefault("wet", about.get("wet", 0.0))
    if about.get("water"):
        look.setdefault("water", about["water"])
    folk = None
    if only in ("full", "flat", "look", "folk", "folklook", "place"):                    # (who's there: clips.py)
        import clips
        folk = clips.folk(name, season)
    for was, now in look.get("swap", {}).items():
        if was in bpy.data.materials:
            bpy.data.materials[was].name = now
    if season:                                                               # (no snow lies on what swims)
        for o in got.moves:
            for q in o.material_slots if o.parent.name.startswith("Move_swim") else ():
                if q.material and q.material.name.startswith("S|") and q.material.name.count("|") == 2:
                    n = q.material.name + "|clean"
                    if n not in bpy.data.materials:
                        q.material.copy().name = n
                    q.material = bpy.data.materials[n]
    for m in bpy.data.materials:
        if m.name.split("|")[0] in film.KINDS:
            film.make(m, look)
    light(about, look)
    v = bpy.context.view_layer
    bpy.context.scene.world.light_settings.distance = look.get("nook", 2.0)  # (how near something has to be to shade a corner: farther than that it only dims the lamps)
    v.use_pass_z = v.use_pass_normal = v.use_pass_emit = v.use_pass_ambient_occlusion = True
    v.lightgroups.add(name="lamps")
    for n in ("wet", "hot"):
        a = v.aovs.add()
        a.name, a.type = n, "VALUE"
    for o in bpy.data.objects:
        if o.type == "LIGHT":
            if o.data.type == "POINT":
                o.lightgroup = "lamps"
                if o.data.shadow_soft_size >= 0.16:                          # (a big soft one isn't there to be seen in a puddle, or through glass)
                    o.visible_glossy = o.visible_transmission = o.visible_camera = False
        elif o.type == "MESH" and any(m and m.name.startswith("Glow") for m in o.data.materials):
            o.lightgroup = "lamps"
    cycles(256)
    swims = [o for o in got.moves if o.parent.name.startswith("Move_swim")]
    rest = [o for o in got.moves if o not in swims] + got.things
    for o in swims:
        o.hide_render = True
    print("%s: built in %.1f s, %d faces" % (name, time.time() - t0, sum(len(o.data.polygons) for o in got.back + got.stands + got.moves)), flush=True)
    koi = "koi" in alive(name)
    when = json.load(open(os.path.join(ROOT, "godot", "data", "holidays.json"), encoding="utf-8"))[season] if season else {}
    snowed = when.get("weather") == "snow" and name not in when["inside"]
    name += "_" + season if season else ""
    w, h, pen = int(W * k), int(H * k), min(k, 1.0 + (k - 1.0) * 0.3)          # (filmed bigger than life, its lines and brush stay fine)
    pic = lambda n: os.path.join(out, n)                                    # noqa: E731
    if only in ("folk", "folklook"):                                         # (only its people, over the film it has)
        for o in got.things:
            o.hide_render = True
        a = shoot(name, w, h, OVER, table, got.back + got.stands, rest, 40 if only == "folklook" else 110, out)
        clips.arena(name, folk, got, table, a, look, out, w, h, pen, only == "folklook")
        print("%s: done in %.1f s" % (name, time.time() - t0), flush=True)
        return
    if folk:
        folk.stand_by(True)
    if only == "look":                                                      # (one picture to judge it by, moving things in it)
        a = shoot(name, w, h, OVER, table, got.back + got.stands + rest, [], 64, out)
        develop.write(pic(name + "_look.webp"), burnt(develop.develop(a, look, pen), a, got, table, OVER), 90)
        return
    if only == "spots":                                                     # (just where its flames and lamps are)
        spots(got, table, shoot(name, 480, 320, 1280 / 1080, table, got.back + got.stands, rest, 4, out), pic(name + "_spots.json"))
        return

    def flat():                                                             # (the still picture; where the game's own koi swim over it, none of the set's)
        for o in swims:
            o.hide_render = koi
        for o in got.things:                                                # (the game stands those three in front of a still one itself)
            o.hide_render = True
        a = shoot(name, 2880, 1920, 1280 / 1080, table, got.back + got.stands + got.moves, got.things, 72, out)
        p = burnt(develop.develop(a, {**look, "span": (1.5 / SHAPE * 1280 / 1080 / OVER, 1280 / 1080 / OVER)}, 1.1), a, got, table, 1280 / 1080)
        develop.write(pic(name + "_flat.jpg"), develop.calm(p, 1280 / 1080) if snowed else p, 90)
        spots(got, table, a, pic(name + "_spots.json"))
    def moving():                                                           # (what moves, and the three that break, on their own)
        for o in swims + got.things:
            o.hide_render = False
        bpy.context.scene.render.film_transparent = True
        a = shoot(name, w, h, OVER, table, got.moves + got.things, got.back + got.stands, 72, out)
        bpy.context.scene.render.film_transparent = False
        al = a["alpha"]
        a["Combined"] = a["Combined"] / np.maximum(al, 0.05)[..., None]
        p = develop.develop(a, {**look, "thick": 0.0}, pen)
        develop.write(pic(name + "_m.webp"), fill(p, np.where(al > 0.9, 1.0, 0.0), 40 * k), 84)
    if only in ("flat", "moves"):                                           # (that one again)
        (flat if only == "flat" else moving)()
        return
    for o in got.things:                                                    # (not even their shadows: once one's in pieces there's nothing there)
        o.hide_render = True
    if folk:
        folk.stand_by(False)
    a = shoot(name, w, h, OVER, table, got.back + got.stands, rest, 110, out)
    seen = a["Depth"]
    develop.write(pic(name + ".webp"), develop.develop(a, look, pen), 90)
    z = np.clip(np.log(np.clip(a["Depth"], 2.0, 60.0) / 2.0) / math.log(30.0), 0, 1)
    half = lambda c: np.clip(c[:h // 2 * 2, :w // 2 * 2].reshape(h // 2, 2, w // 2, 2).mean((1, 3)), 0, 1)     # noqa: E731
    develop.write(pic(name + "_z.png"), np.stack([z[::2, ::2], half(a["wet"]), half(a["hot"])], -1))
    faces(pic(name + "_n.webp"), a["Normal"] @ np.array(((1, 0, 0), (0, 0, -1), (0, 1, 0)), np.float32))     # (which way everything faces, in the game's axes)
    near = a["Depth"][::2, ::2]
    lamps = develop.film_curve(np.maximum(0, develop.blur(a["Combined_lamps"], 6 * k)[::4, ::4] * np.array(look.get("white", (1, 1, 1)))))
    develop.write(pic(name + "_l.webp"), lamps, 80)
    if folk and only != "place":                                            # ("place": all of it but them, for when they needn't be filmed again)
        clips.arena(name, folk, got, table, a, look, out, w, h, pen)
    if only != "quick":
        a = shoot(name, w // 2, h // 2, OVER, table, got.back, got.stands + rest, 48, out)
        # (the ground where nothing stands is the same picture's; what's under and behind things is spread in from round them)
        p = develop.read_picture(pic(name + ".webp"))[::2, ::2]
        covered = (a["Depth"] - near) / a["Depth"] > 0.02
        far = fill(p, 1.0 - np.clip(develop.blur(covered.astype(np.float32), 2.0) * 4, 0, 1), 60 * k)
        develop.write(pic(name + "_b.webp"), far, 80)
    if got.moves or got.things:
        moving()
    if only != "quick":
        if folk:
            folk.stand_by(True)
        flat()
        camera(table, w, h)
    proxy([(o, False) for o in got.back] + [(o, True) for o in got.stands], got.moves, got.flames, s, pic("set_%s.glb" % name), 70000, depth=seen, table=table)
    print("%s: done in %.1f s" % (name, time.time() - t0), flush=True)


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    out, k, only = args[0], float(args[1]), args[2]
    places = json.load(open(os.path.join(ROOT, "godot", "data", "stage.json"), encoding="utf8"))["places"]
    names = {a["id"]: a.get("props", []) for a in json.load(open(os.path.join(ROOT, "godot", "data", "arenas.json"), encoding="utf8"))}
    for name in args[3:]:
        arena(name, places.get(name.split("@")[0], {}), names.get(name.split("@")[0], []), out, k, only)


# How each place is lit and what its floor has been through (film.py reads these).
#   sky, key: how much of the place's own ambient light and key light; over: a soft lamp above the table; from: where the key's from
#   ground: tint (how far, to what colour; lift), fleck, stains [how fine, how few, colour or None (darker), how strong],
#           cracks [scale, wide, from (how few), glow, power, lit, out (more of them alight further out)], drift (what's blown in from the sides)
#   swap: a surface filmed as something else
DEEP = [(0.9, 0.56, None, 0.55), (2.6, 0.62, None, 0.5)]
LOOKS = {
    "alley": {"ground": {"tint": (0.55, "28303c"), "lift": 3.2, "stains": DEEP, "cracks": [{"scale": 0.55, "wide": 0.014}, {"scale": 1.4, "wide": 0.010, "from": 0.5}]}, "sky": 0.16, "exposure": 1.05, "rich": 1.25, "mist": ("8088b0", 0.10, 0.7)},
    "rooftop": {"ground": {"tint": (0.45, "242838"), "lift": 3.4, "stains": DEEP}, "sky": 0.2, "rich": 1.25},
    "crossroads": {"ground": {"tint": (0.45, "30303c"), "lift": 3.4, "stains": DEEP, "cracks": [{"scale": 0.5, "wide": 0.012, "from": 0.4}]}, "keep": ("asphalt", "plates"), "sky": 0.45, "key": 0.7, "over": ("c8ccf0", 420), "exposure": 1.25, "rich": 1.2, "mist": ("8078b8", 0.06, 0.6)},
    "base": {"bare": True, "apron": ("soil", "98a084"), "ground": {"tint": (0.6, "4a4846"), "lift": 2.8, "stains": [(0.9, 0.56, None, 0.4), (2.6, 0.62, None, 0.4), (1.6, 0.60, "2c2418", 0.6)], "cracks": [{"scale": 0.45, "wide": 0.016}, {"scale": 1.3, "wide": 0.010, "from": 0.48}]}, "wet": 0.8, "sky": 0.16, "key": 0.4, "over": ("fff0dc", 330), "white": (0.97, 0.98, 1.12)},
    "junkyard": {"ground": {"tint": (0.75, "4c3c30"), "lift": 2.8, "stains": DEEP + [(1.3, 0.62, "100c0a", 0.8)], "cracks": [{"scale": 0.9, "wide": 0.012, "from": 0.5}]}, "wet": 0.4, "sky": 0.9, "key": 2.2, "over": ("ffe4cc", 600), "exposure": 1.2, "rich": 1.05, "white": (0.94, 1.0, 1.12)},
    "docks": {"ground": {"stains": [(0.9, 0.56, None, 0.25), (2.6, 0.62, None, 0.35)]}, "wet": 0.85, "sky": 0.45, "key": 1.0, "over": ("b8c8e0", 380), "water": "2c7484", "waves": (1.0, 0.8), "white": (0.94, 1.0, 1.12), "mist": ("90a8c0", 0.12, 0.8)},
    "crypt": {"swap": {"S|cobble|94909c": "S|concrete|6c6474"}, "ground": {"tint": (0.6, "443c48"), "lift": 2.8, "stains": DEEP, "cracks": [{"scale": 0.42, "wide": 0.026, "glow": "ff0c28", "power": 1.3, "core": 0.0, "lit": 0.46, "out": 0.4}, {"scale": 1.1, "wide": 0.014, "from": 0.46}]}, "sky": 0.14, "key": 0.3, "over": ("d8d0d8", 480), "rest": 0.38, "white": (1.12, 1.06, 0.74), "mist": ("9080b0", 0.12, 0.6)},
    "graveyard": {"litter": True, "ground": {"tint": (0.45, "4c5040"), "lift": 1.5, "stains": [(1.7, 0.47, "3c4824", 0.85), (3.2, 0.56, "4c3820", 0.7), (0.8, 0.58, None, 0.4)]}, "sky": 0.45, "key": 0.7, "over": ("b0b8d8", 330), "rich": 1.15, "mist": ("a0c0b0", 0.34, 0.7)},
    "clocktower": {"sky": 0.25, "key": 0.5, "over": ("ffd8a0", 420), "dim": {"ffe0a0": 0.4}, "white": (0.92, 1.0, 1.22), "rich": 1.0},
    "frozen": {"ground": {"stains": [(0.7, 0.55, "1c4c78", 0.5)], "cracks": [{"scale": 0.32, "wide": 0.012, "from": 0.4, "ink": "b8e0f8"}, {"scale": 0.9, "wide": 0.006, "from": 0.5, "ink": "90c8e8"}], "drift": [{"on": "snow", "tint": "a8c0dc", "from": 1.02, "to": 1.22, "torn": 1.1, "scale": 1.1}, {"on": "snow", "tint": "98b4d4", "from": 0.94, "to": 0.98, "torn": 2.0, "scale": 4.0, "much": 0.7}]}, "sky": 0.4, "key": 0.35, "exposure": 0.8, "edge": 0.6, "white": (0.88, 0.98, 1.12), "mist": ("a8c8f0", 0.08, 0.5)},
    "casino": {"ground": {"tint": (0.75, "7a1420"), "lift": 3.2, "stains": [(0.8, 0.55, None, 0.35)], "fleck": 0.18}, "sky": 0.3, "key": 0.3, "over": ("ffdcc0", 420), "rich": 1.05},
    "pit": {"swap": {"S|sand|a4968a": "S|concrete|8c8074"}, "ground": {"tint": (0.6, "746a5c"), "lift": 2.8, "stains": DEEP + [(1.5, 0.66, "48160f", 0.75)], "cracks": [{"scale": 0.6, "wide": 0.010, "from": 0.5}]}, "sky": 0.1, "key": 0.12, "over": ("fff4e4", 300), "exposure": 0.92, "rest": 0.62, "white": (0.93, 1.0, 1.18), "mist": ("b0a088", 0.07, 1.6)},
    "koi": {"drop": ("S|cobble|a09c94", "Water|1c4a48"), "swap": {"Water|1c4a49": "Water|c4ece8"}, "clear": 0.97, "glare": 0.45, "ripples": 0.9, "sky": 0.7, "key": 1.6, "over": ("f0fcff", 1300), "keep": ("canvas",)},
    "lab": {"swap": {"S|tiles|8ca09c": "Pane|90d0c8"}, "sky": 0.3, "key": 0.5, "wet": 0.3, "over": ("c8f0f0", 230), "white": (1.18, 0.88, 1.12)},
    "observatory": {"apron": ("marble", "5c5874"), "sky": 0.35, "key": 0.4, "gather": 0.42, "stars": 2.4, "oval": (0.0, 1.3, 4.5, 4.5), "rest": 0.5, "white": (0.95, 0.98, 1.08)},
    "mirror": {"swap": {"S|ice|8c60c0": "Sky|08061c|7020d8|f070ff"}, "gather": 0.40, "most": 0.35, "gloss": 0.28, "sky": 0.3, "key": 0.4, "stars": 1.1},
    "caldera": {"glow": 0.85, "swap": {"S|lava|bcbcbc": "S|rock|5c5250"}, "ground": {"tint": (0.65, "4a4444"), "lift": 3.2, "stains": DEEP, "cracks": [{"scale": 0.40, "wide": 0.018, "glow": "ff4808", "power": 1.9, "core": 0.05, "lit": 0.42, "out": 0.4, "from": 0.36}, {"scale": 1.0, "wide": 0.009, "from": 0.5}]}, "sky": 0.25, "key": 0.35, "over": ("ffe4d8", 520), "white": (0.94, 1.0, 1.12)},
    "canyon": {"ground": {"tint": (0.5, "b07850"), "lift": 1.1, "stains": [(1.0, 0.55, None, 0.45), (2.6, 0.60, None, 0.35)], "cracks": [{"scale": 0.8, "wide": 0.012, "from": 0.46}]}, "ambient": "7488c0", "sky": 0.9, "key": 5.5, "from": (-0.35, 0.62, -0.85), "exposure": 0.70, "rich": 1.0, "white": (0.94, 1.0, 1.16)},
    "grove": {"litter": True, "soft": True, "glow": 1.5, "ground": {"stains": [(1.2, 0.50, "2c5838", 0.6), (0.8, 0.56, "3c3070", 0.5)]}, "sky": 0.5, "key": 0.7, "over": ("a8e8c8", 380), "rich": 1.15, "mist": ("5090a0", 0.12, 0.6)},
}

if __name__ == "__main__":
    main()
