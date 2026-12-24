# Films the turf map (set_turf.py) from the air, the way render_arena.py films an arena: one very fine picture of the whole city with all its light,
# laid on its shapes in the game (godot/scripts/ui/turf_3d.gd), which flies in by narrowing its lens. The same seen flat is what phones get.
#   blender --background --factory-startup --python tools/blender/render_turf.py -- <folder> <size: 1> <full|look|flat>
# Files: turf.webp, turf_l.webp, turf_m.webp, turf_z.png, set_turf.glb (assets/film, assets/models); turf_city.jpg (assets) and
# turf_places.json: where the districts and streets are in it (tools/turf_places.mjs puts that in godot/data/turf_city.json).
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy                                  # noqa: E402
import numpy as np                          # noqa: E402
import develop                              # noqa: E402
import film                                 # noqa: E402
import render_arena as ra                   # noqa: E402

W, H, OVER = 7680, 3840, 1.10
FAR, TILT, MIDDLE = 122.0, 0.81, 2.5        # (turf_3d.gd's)
TABLE = {"eye": [0.0, math.sin(TILT) * FAR, MIDDLE + math.cos(TILT) * FAR], "look": [0.0, 0.0, MIDDLE], "fov": 38.0}
OVERHEAD = {"casino": "ffd0a0", "caldera": "ffa070", "frozen": "c0e0ff", "lab": "c0ffd8", "grove": "c8b8ff", "mirror": "c0a0ff", "koi": "ffe0d0", "canyon": "ffd0a0", "docks": "ffd8b0",
            "clocktower": "ffd8a0", "crypt": "d8b8ff", "graveyard": "b8ccff", "observatory": "c8d0ff", "alley": "ffc0e8"}        # (a soft light over each district: what colour)
LOOK = {"town": True, "soft": "skin", "nook": 3.0, "coarse": 3.2, "rust": 0.35, "waves": (2.3, 0.75), "shine": 0.35, "water": "0e2438", "window": (0.42, 0.62), "front": 0.42, "lit": 2.4, "glow": 1.7, "hot": 4.5, "sky": 2.2, "key": 9.0, "lamps": 0.85, "exposure": 1.15, "wet": 0.35, "rich": 1.18,
        "white": (0.96, 0.98, 1.10), "clear_to": 118.0, "thick": 0.010, "haze": (0.030, 0.022, 0.075), "pen": 105.0, "fold": 0.20, "edge": 0.18,
        "ground": {"stains": [(0.5, 0.56, None, 0.35)]}}


def town(out, k, only):
    import set_places
    t0 = time.time()
    ra.ASIDE, ra.OVER, ra.W, ra.H, ra.SHAPE = 0.0, OVER, W, H, W / H
    ra.view.__defaults__ = (OVER, W, H)
    ra.camera.__defaults__ = (OVER,)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = set_places.make_set("turf")
    print("turf: made in %.1f s" % (time.time() - t0), flush=True)
    about = json.load(open(os.path.join(ra.ROOT, "godot", "data", "stage.json"), encoding="utf8"))["places"]["turf"]
    look = dict(LOOK)
    got = ra.build(s, look, [], TABLE)
    for m in bpy.data.materials:
        if m.name.split("|")[0] in film.KINDS:
            film.make(m, look)
    ra.light(about, look)
    bpy.context.scene.world.light_settings.distance = look["nook"]            # (how far the shade in the corners reaches)
    for n, (x, y) in s.names.items():
        d = bpy.data.lights.new("over", "AREA")
        d.shape, d.size, d.color, d.energy, d.spread = "DISK", 9.0, film.lin(OVERHEAD.get(n, "fff0dc")), 2600, 1.7
        o = ra.put("over", d)
        o.location = (x - 2.0, y - 5.0, 19.0)
        o.rotation_euler = (0.25, -0.10, 0)
        o.visible_glossy = o.visible_camera = False
    v = bpy.context.view_layer
    v.use_pass_z = v.use_pass_normal = v.use_pass_emit = v.use_pass_ambient_occlusion = True
    v.lightgroups.add(name="lamps")
    for n in ("wet", "hot"):
        a = v.aovs.add()
        a.name, a.type = n, "VALUE"
    for o in bpy.data.objects:
        if o.type == "LIGHT" and o.data.type == "POINT":
            o.lightgroup = "lamps"
            o.data.energy *= look["lamps"]
            if o.data.shadow_soft_size >= 0.12:
                o.visible_glossy = o.visible_transmission = o.visible_camera = False
        elif o.type == "MESH" and any(m and m.name.startswith("Glow") for m in o.data.materials):
            o.lightgroup = "lamps"
    ra.cycles(256)
    still, w, h = got.back + got.stands, int(W * k), int(H * k)
    fine = 1.25 * H * k / 3840                                               # (how broad the brush and the pen are: finer than an arena's for its size)
    pic = lambda n: os.path.join(out, n)                                     # noqa: E731
    print("turf: built in %.1f s, %d faces, %d lamps" % (time.time() - t0, sum(len(o.data.polygons) for o in still + got.moves), sum(o.type == "LIGHT" for o in bpy.data.objects)), flush=True)
    if only == "look":
        a = ra.shoot("turf", w, h, OVER, TABLE, still + got.moves, [], 48, out)
        develop.write(pic("turf_look.webp"), ra.burnt(develop.develop(a, look, max(fine, 0.6)), a, got, TABLE, OVER), 92)
        return
    if only == "full":
        a = ra.shoot("turf", w, h, OVER, TABLE, still, got.moves, 96, out)
        q = lambda c: np.clip(c[:h // 4 * 4, :w // 4 * 4].reshape(h // 4, 4, w // 4, 4).mean((1, 3)), 0, 1)      # noqa: E731
        develop.write(pic("turf_z.png"), np.stack([np.zeros((h // 4, w // 4), np.float32), q(a["wet"]), q(a["hot"])], -1))
        lamps = develop.film_curve(np.maximum(0, develop.blur(a["Combined_lamps"], 5 * k)[::6, ::6] * np.array(look["white"], np.float32)))
        develop.write(pic("turf_l.webp"), lamps, 80)
        for n in ("Combined_lamps", "wet", "hot"):
            a.pop(n, None)
        develop.write(pic("turf.webp"), develop.develop(a, look, fine), 90)
        print("  painted, %.1f s" % (time.time() - t0), flush=True)
        if got.moves:                                                        # (what swings, turns and swims: half as fine)
            bpy.context.scene.render.film_transparent = True
            a = ra.shoot("turf", w // 2, h // 2, OVER, TABLE, got.moves, still, 48, out)
            bpy.context.scene.render.film_transparent = False
            al = a["alpha"]
            a["Combined"] = a["Combined"] / np.maximum(al, 0.05)[..., None]
            develop.write(pic("turf_m.webp"), ra.fill(develop.develop(a, {**look, "thick": 0.0}, fine / 2), np.where(al > 0.9, 1.0, 0.0), 40 * k), 86)
    if only in ("full", "flat"):
        fw, fh = int(3840 * min(1, k * 2)), int(2160 * min(1, k * 2))
        a = ra.shoot("turf", fw, fh, 1.0, TABLE, still + got.moves, [], 72, out)
        develop.write(pic("turf_city.jpg"), ra.burnt(develop.develop(a, look, 0.95 * fh / 2160), a, got, TABLE, 1.0), 90)
        ra.camera(TABLE, fw, fh, 1.0)
        at = ra.view(TABLE, 1.0, fw, fh)
        px = lambda p: [round(at(p)[0] * 1536), round(at(p)[1] * 864)]       # noqa: E731
        places = {"anchors": {n: px((x, y - 5.4, 0.4)) for n, (x, y) in s.names.items()}, "middles": {n: px((x, y, 0.0)) for n, (x, y) in s.names.items()}, "streets": []}
        ways = {}
        for way, x, y, z in s.roads:
            u, d, far = at((x, y, z))
            seen = 0 < u < 1 and 0 < d < 1 and a["Depth"][int(d * fh), int(u * fw)] > far - 0.8
            ways.setdefault(way, []).append(px((x, y, z)) if seen else None)
        for way in ways.values():                                            # (as far as each can be seen without a break)
            run = []
            for p in way + [None]:
                if p:
                    run.append(p)
                else:
                    if len(run) > 3:
                        places["streets"].append(run)
                    run = []
        json.dump(places, open(pic("turf_places.json"), "w"))
    if only == "full":
        ra.camera(TABLE, w, h, OVER)
        ra.proxy([(o, True) for o in still], got.moves, got.flames, s, pic("set_turf.glb"), 90000, (0.9, 0.04))
    print("turf: done in %.1f s" % (time.time() - t0), flush=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    town(args[0], float(args[1]), args[2])
