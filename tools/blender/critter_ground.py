# Where small animals can go in an arena (godot/scripts/duel/arena_critters.gd): it from above, in squares: how high is it there, is it flat enough to stand
# on, and does the camera see it? After a change to an arena's set, its small things, its season or where its three props stand:
#   blender --background --factory-startup --python tools/blender/critter_ground.py -- <folder> <arena[@season]> ...
#   node tools/make_critter_ground.mjs <folder>        (into godot/data/critter_ground.json)
# Writes <folder>/<arena[_season]>.json: {"at": [x, z of the first square's corner], "many": [across, down], "big": a square's side, "rows": [a string a
# row, far to near: how high it is, a letter of UP each STEP metres, " " where there's nothing to stand on], "seen": [the same: "1" where the camera sees it]}.
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy                                  # noqa: E402
from mathutils import Vector                # noqa: E402
import render_arena as ra                   # noqa: E402
import set_fine                             # noqa: E402
import set_places                           # noqa: E402
import set_season                           # noqa: E402

BIG, X0, X1, Z0, Z1 = 0.16, -9.6, 9.6, -8.4, 6.6
ROOM = 0.06                                  # how much of it on every side
UP, STEP = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz", 0.04
ROUGH = 0.05                                 # flatter than this is flat


def ground(full, places, names, out):
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    name, _, season = full.partition("@")
    about = places.get(name, {})
    table = about.get("table", {})
    s = set_places.make_set(name)
    look = dict(ra.LOOKS.get(name, {}))
    keep = [(p[0], -p[1], 0.55) for p in table.get("props") or ra.PLACES]
    set_fine.fine(s, name, ra.rays(table), ra.TABLE + (), keep=keep)
    if season:
        look = set_season.look(name, season, look)
        set_season.dress(s, name, season, ra.rays(table), ra.TABLE + (), keep)
    ra.build(s, look, names.get(name, []), table)
    cam = ra.camera(table, 1920, 1080, 1.0)
    at, eye = ra.view(table, 1.0, 1920, 1080), cam.matrix_world.translation.copy()
    sc, dg = bpy.context.scene, bpy.context.evaluated_depsgraph_get()
    cast = lambda p, d, far: sc.ray_cast(dg, p, d, distance=far)      # noqa: E731
    up, down = Vector((0, 0, 1)), Vector((0, 0, -1))

    def high(x, y):
        hit, p, n, *_ = cast(Vector((x, y, 2.3)), down, 2.4)
        return p.z if hit and abs(n.z) > 0.75 else None
    rows, seens = [], []
    for j in range(round((Z1 - Z0) / BIG)):
        row, seen_ = "", ""
        for i in range(round((X1 - X0) / BIG)):
            x, y = X0 + (i + 0.5) * BIG, -(Z0 + (j + 0.5) * BIG)
            z = [high(x + a * ROOM, y + b * ROOM) for a, b in ((0, 0), (-1, -1), (1, -1), (-1, 1), (1, 1))]
            if None in z or max(z) - min(z) > ROUGH or not -0.06 < z[0] < STEP * len(UP):
                row, seen_ = row + " ", seen_ + " "
                continue
            p = Vector((x, y, z[0] + 0.12))
            u, v, _ = at(p)
            seen = -0.01 < u < 1.01 and -0.01 < v < 1.01
            if seen:
                d = p - eye
                seen = not cast(eye, d.normalized(), d.length - 0.05)[0]
            row += UP[max(0, round(z[0] / STEP))]
            seen_ += "1" if seen else "0"
        rows.append(row)
        seens.append(seen_)
    f = os.path.join(out, full.replace("@", "_") + ".json")
    with open(f, "w", encoding="utf8") as g:
        json.dump({"at": [X0, Z0], "many": [len(rows[0]), len(rows)], "big": BIG, "rows": rows, "seen": seens}, g)
    print("%s: %d with room, %d of them seen, %.1f s" % (full, sum(len(r) - r.count(" ") for r in rows), sum(r.count("1") for r in seens), time.time() - t0), flush=True)


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    os.makedirs(args[0], exist_ok=True)
    data = os.path.join(ra.ROOT, "godot", "data")
    places = json.load(open(os.path.join(data, "stage.json"), encoding="utf8"))["places"]
    names = {a["id"]: a.get("props", []) for a in json.load(open(os.path.join(data, "arenas.json"), encoding="utf8"))}
    for full in args[1:]:
        ground(full, places, names, args[0])


main()
