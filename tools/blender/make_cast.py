# Builds the people of Story Mode's cutscenes and writes them to assets/models/cast_<key>.glb (key: story.json's cast):
#   blender --background --factory-startup --python tools/blender/make_cast.py -- [key ...] [--preview <folder>]
# Then run godot/tools/sync_assets. godot/scripts/ui/stage_3d.gd puts them on a set and has them act.
# body.py is their anatomy, wardrobe.py what they wear, cast_looks.py who looks like what (after their card's art).
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy                                  # noqa: E402
import numpy as np                          # noqa: E402
from mathutils import Vector                # noqa: E402
import detail                               # noqa: E402
import sculpt                               # noqa: E402
import wardrobe                             # noqa: E402
from make_totems import BALL, OUT, own_place      # noqa: E402

BALL[:] = 16, 10

SIZE = 0.35                                 # the scale of the surface detail (1 is a totem's)
# What a surface is up close, told to the game in the red of each corner's colour (sixteenths): 1 to 8 are make_micro.py's
MICRO = {"skin": 1, "twill": 2, "knit": 3, "leather": 4, "metal": 5, "velvet": 6, "canvas": 7, "satin": 8, "eye": 9, "glow": 10}
OF_KIND = {"skin": "skin", "cloth": "twill", "velvet": "velvet", "leather": "leather", "metal": "metal", "paint": "metal", "rust": "metal", "eye": "eye", "tooth": "eye", "flesh": "eye", "rubber": "leather"}
BY_NAME = (("knit", ("knit", "beanie", "hoodie", "jumper", "sweater", "scarf", "sock")), ("satin", ("silk", "satin", "tie", "band", "gown", "sash", "ribbon", "lining", "goldcloth")),
           ("canvas", ("vestm", "strap", "webbing", "canvas", "apron", "sail", "lin", "pouch", "rag", "shroud", "kilt")), ("twill", ("jeans", "denim")))


def micro(m):
    """The number of a material's close-up surface."""
    spec = m["spec"].to_dict() if "spec" in m else {}
    kind = spec.get("weave")
    if not kind and spec.get("kind") in ("cloth", "velvet"):
        low = m.name.lower()
        kind = next((k for k, words in BY_NAME if any(w in low for w in words)), None)
        if spec["kind"] == "velvet" and kind in ("knit", "canvas"):
            kind = "satin"
    return MICRO.get(kind or OF_KIND.get(spec.get("kind"), ""), 0)


def upclose(o):
    """Each corner's colour: which surface it is, and how many metres of it the picture would be across (so the
    close-up one is laid on at its real size)."""
    me = o.data
    n, np_ = len(me.vertices), len(me.polygons)
    part, code = np.empty(n, np.int32), np.empty(n, np.int32)
    me.attributes["pid"].data.foreach_get("value", part)
    me.attributes["micro"].data.foreach_get("value", code)
    me.calc_loop_triangles()
    t, tl = np.empty(len(me.loop_triangles) * 3, np.int32), np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", t)
    me.loop_triangles.foreach_get("loops", tl)
    co, uv = np.empty(n * 3, np.float32), np.empty(len(me.loops) * 2, np.float32)
    me.vertices.foreach_get("co", co)
    me.uv_layers[0].uv.foreach_get("vector", uv)
    p, q = co.reshape(-1, 3)[t].reshape(-1, 3, 3), uv.reshape(-1, 2)[tl].reshape(-1, 3, 2)
    real = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
    a, b = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
    flat = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])
    who = part[t[::3]]
    m = part.max() + 1
    wide = np.sqrt(np.bincount(who, real, m) / np.maximum(np.bincount(who, flat, m), 1e-12))
    c = np.zeros((n, 4), np.float32)
    c[:, 0], c[:, 1], c[:, 3] = code / 16.0, np.clip(wide / 8.0, 0.0, 1.0)[part], 1.0
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    lay = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    lay.data.foreach_set("color", c.ravel())
    me.color_attributes.active_color = lay
    me.color_attributes.render_color_index = 0


def eyes(p, material):
    """The eyeballs, each turning with its own bone."""
    for s, o in p.eyes.items():
        o["group"] = "Body"
        o["uv"] = 5.0
        mid = p.j["eye" + s]
        r = max((v.co - mid).length for v in o.data.vertices)
        for a in list(o.data.attributes):
            if a.name in ("loc", "part"):
                o.data.attributes.remove(a)
        lay = o.data.attributes.new("loc", "FLOAT_VECTOR", "POINT")
        lay.data.foreach_set("vector", [x / r for v in o.data.vertices for x in (v.co - mid)])
        own_place(o)
        o.data.materials.clear()
        o.data.materials.append(material)
        sculpt.change(o, "DECIMATE", ratio=0.4)
        for f in o.data.polygons:
            f.use_smooth = True
        p.put(o, "eye." + s)


def build(key, look, preview=None):
    began = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    p = look()
    px = getattr(p, "px", 2048)
    if getattr(p, "thing", False):
        return machine(key, p, px, began, preview)
    if not p.is_bones and p.look.get("brows", 0.9) > 0 and not getattr(p, "browed", False):
        wardrobe.brows(p, p.hair_m, p.look.get("brows", 0.9), auto=True)
    p.finish(wardrobe.is_hidden(p))
    head = getattr(p, "head", None)
    for o in p.parts:
        o.data.attributes.new("uvk", "FLOAT", "POINT").data.foreach_set("value", [o.get("uv", 1.0)] * len(o.data.vertices))
    # No more triangles than a face up close needs: what there's too much of is thinned, all by the same share
    count = lambda o: sum(len(f.vertices) - 2 for f in o.data.polygons)       # noqa: E731
    thick = [o for o in p.parts if o is not head and "face" not in o and "strand" not in o.data.attributes and count(o) > 2500 and o.data.materials[0] is not p.skin and min(v.co.z for v in o.data.vertices) < p.at(0, 0, 1.5).z]
    total, most = sum(count(o) for o in p.parts), getattr(p, "most", 115000)
    if preview:
        for o in sorted(p.parts, key=count, reverse=True)[:8]:
            print("  part", o.name, o.data.materials[0].name if o.data.materials else "", count(o))
    if total > most and thick:
        share = max(0.3, 1.0 - (total - most) / sum(count(o) for o in thick))
        for o in thick:
            sculpt.change(o, "DECIMATE", ratio=share)
    plain = [o for o in p.parts if any("Fire" in m.name for m in o.data.materials)]     # (flames: the game draws those)
    for i, o in enumerate(p.parts):
        n = len(o.data.vertices)
        if "sew" not in o.data.attributes:            # (not sewn: far from any hem)
            o.data.attributes.new("sew", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", [1.0] * (n * 3))
        o.data.attributes.new("pid", "INT", "POINT").data.foreach_set("value", [i] * n)
        o.data.attributes.new("micro", "INT", "POINT").data.foreach_set("value", [micro(o.data.materials[0]) if o.data.materials else 0] * n)
    # One piece to bake (two would paint over each other's edges), and the head on its own again after
    for o in p.parts:
        o.data.attributes.new("face", "FLOAT", "POINT").data.foreach_set("value", [1.0 if o is head or "face" in o else 0.0] * len(o.data.vertices))
    body = sculpt.join([o for o in p.parts if o not in plain])
    detail.bake("cast_" + key, px, SIZE, 16)
    hairs(body)
    upclose(body)
    if head:
        sculpt.use(body)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.object.mode_set(mode="OBJECT")
        face = body.data.attributes["face"].data
        for f in body.data.polygons:
            f.select = face[f.vertices[0]].value > 0.5
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="FACE")
        bpy.ops.mesh.separate(type="SELECTED")
        bpy.ops.object.mode_set(mode="OBJECT")
        head = p.head = next(o for o in bpy.context.selected_objects if o is not body)
        head.name = head.data.name = "Head"
    body.name = body.data.name = "Body"
    if plain:
        flame = sculpt.join(plain)
        flame.name = flame.data.name = "Flame"
    for o in ([head] if head else []) + [body] + ([flame] if plain else []):
        for m in [m for m in o.modifiers if m.type != "ARMATURE"]:
            o.modifiers.remove(m)
        for a in ("mask", "mask2", "loc", "part", "uvk", "strand", "face", "sew", "pid", "micro", "inside"):
            if a in o.data.attributes:
                o.data.attributes.remove(o.data.attributes[a])
        detail.merge_slots(o)
        used = sorted({f.material_index for f in o.data.polygons})
        for i in reversed([i for i in range(len(o.data.materials)) if i not in used]):
            o.data.materials.pop(index=i)
    p.shapes()
    tris = {o.name: sum(len(f.vertices) - 2 for f in o.data.polygons) for o in bpy.data.objects if o.type == "MESH"}
    path = os.path.join(OUT, "cast_%s.glb" % key)
    detail.export(path, 84, people=True)
    detail.apart(path)
    print("CAST %s: %d triangles %s, %d KB, %.0f s" % (key, sum(tris.values()), tris, os.path.getsize(path) // 1024, time.time() - began))
    if preview:
        picture(p, os.path.join(preview, "cast_%s.png" % key))


def hairs(o):
    """A second set of texture places, for the game to draw each hair by: across the lock (and which one), along it."""
    if "strand" not in o.data.attributes:
        return
    me = o.data
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.attributes["strand"].data.foreach_get("vector", v)
    v = v.reshape(-1, 3)
    on = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", on)
    lay = me.uv_layers.new(name="Strand")
    uv = np.stack([v[:, 0] * 0.96 + 0.5 + np.floor(v[:, 2] * 31.0), v[:, 1]], 1)[on]
    lay.data.foreach_set("uv", uv.astype(np.float32).ravel())
    me.uv_layers.active_index = 0


def machine(key, p, px, began, preview):
    """A ship or a truck: no skeleton, and its size kept."""
    body = sculpt.join(p.parts)
    body.name = body.data.name = "Body"
    detail.bake("cast_" + key, px, 1.6, 16)
    detail.merge_slots(body)
    path = os.path.join(OUT, "cast_%s.glb" % key)
    detail.export(path, 84)
    print("CAST %s: %d triangles, %d KB, %.0f s" % (key, sum(len(f.vertices) - 2 for f in body.data.polygons), os.path.getsize(path) // 1024, time.time() - began))
    if preview:
        r = max(body.dimensions)
        p.headsize = p.tall = r / 2
        p.j = {"top": Vector((0, 0, r * 0.5))}
        p.at = lambda x, y, z: Vector((0, 0, r * 0.3))
        for c in body.data.vertices:
            c.co /= r / 2
        picture(p, os.path.join(preview, "cast_%s.png" % key))


def picture(p, path):
    """Whole, and up close, side by side."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = detail.gpu()
    sc.cycles.samples = 40
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "Standard"
    sc.world = bpy.data.worlds.new("W")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.055, 0.08, 1)
    cam = bpy.data.objects.new("C", bpy.data.cameras.new("C"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    for loc, e, c in (((-1.6, -2.4, 2.6), 90, (1, 0.93, 0.85)), ((2.4, -1.0, 1.6), 30, (0.6, 0.7, 1)), ((1.4, 2.0, 2.6), 110, (1, 0.6, 0.35)), ((-1.8, 1.8, 2.2), 70, (0.4, 0.6, 1))):
        l = bpy.data.objects.new("L", bpy.data.lights.new("L", "AREA"))
        l.data.energy, l.data.size, l.data.color, l.location = e, 0.8, c, loc
        l.rotation_euler = (Vector((0, 0, 1.2)) - l.location).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(l)
    sc.render.resolution_x, sc.render.resolution_y = 800, 1000
    h = p.j["top"].z
    eye = p.at(0, -0.1, 1.56)
    for k, (at, to, lens) in enumerate((((0.9, -4.4, h * 0.62), (0, 0, h * 0.52), 62), ((0.42, -1.15, eye.z + 0.04), (0, -0.02, eye.z - 0.05), 62))):
        cam.location = at
        cam.rotation_euler = (Vector(to) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        sc.render.filepath = path.replace(".png", "_%d.png" % k)
        bpy.ops.render.render(write_still=True)


def main():
    import cast_looks
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    preview = None
    if "--preview" in args:
        i = args.index("--preview")
        preview = args[i + 1]
        del args[i:i + 2]
    for key in args or cast_looks.LOOKS:
        build(key, cast_looks.LOOKS[key], preview)


if __name__ == "__main__":
    sys.modules["make_cast"] = sys.modules["__main__"]
    main()
