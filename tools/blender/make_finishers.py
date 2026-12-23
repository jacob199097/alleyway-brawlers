# Builds the models the clans' finishers use (assets/models/fin_<name>.glb):
#   blender --background --factory-startup --python tools/blender/make_finishers.py -- [name ...] [--preview <folder>]
# Then run godot/tools/sync_assets. godot/scripts/duel/finisher.gd moves them; data/finishers.json says whose is whose.
# Made with make_totems.py's helpers. A part in a group of its own (Lid, Reel_A, Finger_1...) turns about the
# point PIVOTS gives it.
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy                                                    # noqa: E402
import bmesh                                                  # noqa: E402
from mathutils import Matrix, Vector                          # noqa: E402
from make_totems import (OUT, TAU, FACE_FRONT, add, at, ball, box, gem, lathe, mat, plate, preview, ring, spike, star, tube)  # noqa: E402,F401

PIVOTS = {}
ALONG_X = Matrix.Rotation(math.pi / 2, 4, "Y")   # a lathe's axis laid along X


def put(x=0, y=0, z=0):
    return Matrix.Translation((x, y, z))


def ship():
    """A ghost galleon, broadside on: hull, gun ports, three masts of torn sails, lanterns."""
    wood = mat("Hull", (0.075, 0.035, 0.02), 0.1, 0.6)
    trim = mat("Trim", (0.75, 0.42, 0.1), 1.0, 0.3)
    sail = mat("Sail", (0.05, 0.16, 0.15), 0.0, 0.85, (0.02, 0.35, 0.3), 0.18)
    iron = mat("Iron", (0.03, 0.035, 0.04), 0.9, 0.4)
    ghost = mat("Ghost", (0.1, 1.0, 0.75), 0.0, 0.5, (0.05, 0.9, 0.6), 1.3)
    # The hull: rounded ribs along X, higher at the bow and the stern
    bm = bmesh.new()
    n, m = 40, 14
    rows = []
    for i in range(n + 1):
        t = i / n
        x = -1.5 + 3.0 * t
        w = 0.42 * math.sin(math.pi * min(1.0, 0.16 + t * 0.95)) ** 0.6 if t < 0.97 else 0.05
        deck = 0.12 + 0.34 * max(0.0, 0.3 - t) / 0.3 + 0.24 * max(0.0, t - 0.72) / 0.28
        keel = -0.62 + 0.42 * max(0.0, t - 0.7) ** 1.3 / 0.3 ** 1.3 * 0.9
        row = []
        for k in range(m + 1):
            a = math.pi * k / m
            row.append(bm.verts.new((x, -w * math.cos(a) * (0.75 + 0.25 * math.sin(a)), deck + (keel - deck) * math.sin(a) ** 0.7)))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for k in range(m):
            bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
        bm.faces.new((a[0], b[0], b[m], a[m]))
    bm.faces.new(rows[0])
    bm.faces.new(list(reversed(rows[-1])))
    add(bm, wood, smooth=True)
    for z, r in ((0.1, 0.02), (-0.14, 0.013), (-0.3, 0.013)):
        tube([(-1.42 + 2.75 * i / 24, -0.43 * math.sin(math.pi * min(1.0, 0.18 + i / 24 * 0.92)) ** 0.6 - 0.005, z + 0.2 * max(0.0, i / 24 - 0.72)) for i in range(25)], [r] * 25, trim, 6)
    # Gun ports with the guns run out
    for i in range(7):
        x = -1.05 + i * 0.3
        y = -0.43 * math.sin(math.pi * min(1.0, 0.18 + (x + 1.42) / 2.75 * 0.92)) ** 0.6
        box((0.17, 0.05, 0.14), trim, 0.01, put(x, y + 0.005, -0.02))
        box((0.12, 0.06, 0.1), iron, 0.0, put(x, y - 0.002, -0.02))
        lathe([(0, 0), (0.045, 0), (0.038, 0.17), (0.05, 0.18), (0.05, 0.21), (0.03, 0.21), (0.03, 0.1), (0, 0.1)], iron, 14, matrix=put(x, y, -0.02) @ FACE_FRONT)
    # Stern castle with lit windows; the bowsprit
    box((0.5, 0.62, 0.3), wood, 0.03, put(-1.28, 0, 0.55))
    box((0.56, 0.68, 0.04), trim, 0.01, put(-1.28, 0, 0.72))
    for x in (-1.42, -1.28, -1.14):
        box((0.08, 0.03, 0.13), ghost, 0.0, put(x, -0.31, 0.57))
    tube([(1.35, 0, 0.32), (2.0, 0, 0.66)], [0.045, 0.02], wood, 10)
    ball(0.075, ghost, put(1.97, 0, 0.56))   # (a lantern hung off the bowsprit)
    # Masts, yards and torn sails bellying forward
    rng = random.Random(4)
    for x, top, w in ((-0.75, 1.75, 0.52), (0.1, 2.15, 0.66), (0.9, 1.7, 0.5)):
        tube([(x, 0, 0.0), (x, 0, top)], [0.045, 0.02], wood, 10)
        ball(0.04, ghost, put(x, 0, top))
        for z0, z1, k in ((0.45, 1.05, 1.0), (1.12, 1.62, 0.78)):
            if z1 > top - 0.05:
                z1 = top - 0.08
            tube([(x - w * k * 0.62, -0.12, z1), (x + w * k * 0.62, -0.12, z1)], [0.018, 0.018], wood, 8)
            bm = bmesh.new()
            g = []
            for r in range(9):
                v = r / 8
                hem = [rng.uniform(0.0, 0.16) for _ in range(13)]
                g.append([bm.verts.new((x + (c / 12 - 0.5) * w * k * (1.08 + 0.12 * v), -0.12 - 0.2 * math.sin(math.pi * v * 0.9) * math.sin(math.pi * c / 12),
                                        z1 - (z1 - z0) * v + (hem[c] if r == 8 else 0.0))) for c in range(13)])
            for r in range(8):
                for c in range(12):
                    if (r, c) in ((3, 3), (3, 4), (4, 4), (5, 9)) and k == 1.0:   # (shot through)
                        continue
                    bm.faces.new((g[r][c], g[r + 1][c], g[r + 1][c + 1], g[r][c + 1]))
            o = add(bm, sail, smooth=True)
            mod = o.modifiers.new("Solid", "SOLIDIFY")
            mod.thickness = 0.012
    plate([(0, 0), (0.42, 0.06), (0.36, 0.13), (0.44, 0.24), (0, 0.22)], 0.01, mat("Flag", (0.02, 0.02, 0.025), 0, 0.9), 0, put(0.12, 0, 1.9))


def ballshot():
    ball(0.13, mat("Shot", (0.03, 0.03, 0.035), 0.9, 0.35))


def blackhole():
    """A black sphere, its bright photon ring, and an accretion disc of thin rings (Orbit_A turns)."""
    ball(0.46, mat("Void", (0.0, 0.0, 0.0), 0.0, 1.0))
    ring(0.5, 0.022, mat("Photon", (1.0, 0.85, 1.0), 0, 1, (0.95, 0.8, 1.0), 1.5), steps=96, sides=8)
    rng = random.Random(9)
    for i in range(26):
        r = 0.62 + i * 0.044
        k = 1.0 - i / 26
        col = (0.16 + 0.5 * k, 0.03 + 0.2 * k * k, 0.9)
        m = mat("Disc%d" % (i // 3), col, 0, 1, col, 0.3 + 0.75 * k)
        for _ in range(3):
            a = rng.uniform(0, TAU)
            ring(r + rng.uniform(-0.01, 0.01), 0.017, m, group="Orbit_A", steps=20, sides=4, flat=0.35, start=a, end=a + rng.uniform(1.2, 2.0), matrix=FACE_FRONT.inverted())


def lighter():
    """A brass flip lighter with the burning-bottle mark: Lid opens on its hinge, Flame stands on the wick."""
    brass = mat("Brass", (0.86, 0.46, 0.12), 1.0, 0.22)
    dark = mat("Soot", (0.06, 0.035, 0.03), 0.8, 0.45)
    red = mat("Ember", (1.0, 0.16, 0.02), 0, 0.5, (1.0, 0.12, 0.0), 1.0)
    box((0.8, 0.3, 0.92), brass, 0.06, put(0, 0, -0.46))
    box((0.82, 0.31, 0.03), dark, 0.0, put(0, 0, -0.03))
    box((0.8, 0.3, 0.42), brass, 0.06, put(0, 0, 0.21), "Lid")
    box((0.5, 0.2, 0.24), mat("Chimney", (0.5, 0.5, 0.52), 1.0, 0.3), 0.02, put(0, 0, 0.1))
    for x in (-0.14, 0.0, 0.14):
        ball(0.03, dark, put(x, -0.1, 0.12))
    lathe([(0, -0.05), (0.08, -0.05), (0.08, 0.05), (0, 0.05)], dark, 18, False, put(0.22, 0, 0.23) @ FACE_FRONT)
    gem([(0, 0.3), (0.12, 0.08), (0.15, -0.1), (0.08, -0.22), (-0.08, -0.22), (-0.15, -0.1), (-0.05, 0.02)], 0.1, red, (0, -0.08), at(0, -0.15, -0.45))
    ring(0.3, 0.02, dark, at(0, -0.15, -0.45))
    for n, (name, col, power, k) in enumerate((("FireRed", (1.0, 0.07, 0.0), 0.85, 1.0), ("FireOrange", (1.0, 0.27, 0.0), 1.0, 0.76), ("FireYellow", (1.0, 0.72, 0.15), 1.1, 0.48))):
        fire = mat(name, col, 0.0, 1.0, col, power)
        for x, h, lean, w in ((0, 0.95, 0.05, 0.2), (-0.12, 0.55, -0.1, 0.12), (0.12, 0.6, 0.12, 0.12)):
            path = [(x * 0.35 * k, 0, 0.0), (x * k, 0, h * 0.22 * k), (x * k + lean * 0.35, 0, h * 0.52 * k), (x * k + lean * 0.05, 0, h * 0.78 * k), (x * k + lean, 0, h * k)]
            tube(path, [w * 0.5 * k, w * k, w * 0.72 * k, w * 0.34 * k, 0.002], fire, 9, True, put(0, -0.04 * n, 0.2), "Flame", 0.8)


def missile():
    """Nose toward -Y (the way it flies in the game is set there)."""
    olive = mat("Olive", (0.13, 0.2, 0.05), 0.35, 0.5)
    steel = mat("Steel", (0.35, 0.37, 0.36), 1.0, 0.35)
    lime = mat("LimeGlow", (0.5, 1.0, 0.1), 0.0, 0.5, (0.42, 1.0, 0.04), 1.0)
    jet = mat("Jet", (1.0, 0.6, 0.2), 0, 1, (1.0, 0.45, 0.08), 1.4)
    lathe([(0, 1.05), (0.06, 1.0), (0.15, 0.82), (0.2, 0.6), (0.2, -0.6), (0.15, -0.72), (0.15, -0.8), (0, -0.8)], olive, 32, matrix=FACE_FRONT)
    for z, w in ((0.58, 0.035), (0.2, 0.02), (-0.55, 0.035)):
        lathe([(0.203, z - w), (0.212, z - w), (0.212, z + w), (0.203, z + w)], lime, 32, False, FACE_FRONT)
    lathe([(0, 1.06), (0.065, 0.99), (0, 0.99)], steel, 20, matrix=FACE_FRONT)
    for i in range(4):
        spin = Matrix.Rotation(TAU * i / 4 + math.pi / 4, 4, "Z")
        plate([(0.17, -0.75), (0.5, -0.85), (0.5, -0.62), (0.17, -0.3)], 0.03, steel, 0.008, FACE_FRONT @ spin)
        plate([(0.17, 0.25), (0.34, 0.2), (0.34, 0.3), (0.17, 0.48)], 0.02, steel, 0.005, FACE_FRONT @ spin)
    lathe([(0, -0.8), (0.12, -0.8), (0.14, -1.0), (0.07, -1.45), (0, -1.7)], jet, 20, matrix=FACE_FRONT, group="Flame")


def hand():
    """A giant skeleton's right hand reaching up, palm toward the viewer's right (+X); Finger_* curl at the knuckle."""
    bone = mat("OldBone", (0.62, 0.56, 0.42), 0.0, 0.55, (0.2, 0.05, 0.35), 0.12)
    soul = mat("Soul", (0.7, 0.25, 1.0), 0, 0.6, (0.6, 0.15, 1.0), 1.2)

    def long_bone(a, b, r, group):
        a, b = Vector(a), Vector(b)
        tube([a, a.lerp(b, 0.12), a.lerp(b, 0.5), a.lerp(b, 0.88), b], [r * 1.25, r * 1.1, r * 0.72, r * 1.05, r * 1.2], bone, 10, group=group)
        ball(r * 1.32, bone, Matrix.Translation(b), group)

    for x in (-0.09, 0.09):                    # the forearm, up out of the grave
        long_bone((x * 1.3, 0, -2.2), (x, 0, -0.62), 0.085, "Body")
    for i, (x, y) in enumerate(((-0.12, -0.14), (0.05, -0.17), (-0.02, 0.08), (0.12, 0.0), (-0.1, 0.02))):
        ball(0.12, bone, put(x, y, -0.5 + 0.05 * (i % 2)), facets=2)
    for i, (y, length) in enumerate(((-0.33, 0.52), (-0.11, 0.6), (0.11, 0.57), (0.33, 0.46))):
        long_bone((0, y * 0.45, -0.42), (0, y, 0.12), 0.062, "Body")
        g = "Finger_%d" % (i + 1)
        PIVOTS[g] = (0, y, 0.12)
        k1 = (0.05, y * 1.12, 0.12 + length * 0.55)
        k2 = (0.2, y * 1.16, 0.12 + length * 0.98)
        k3 = (0.4, y * 1.16, 0.12 + length * 1.22)
        long_bone((0, y, 0.12), k1, 0.056, g)
        long_bone(k1, k2, 0.048, g)
        tube([k2, ((k2[0] + k3[0]) / 2, k2[1], (k2[2] + k3[2]) / 2 + 0.03), k3], [0.05, 0.038, 0.004], bone, 8, group=g)
    PIVOTS["Finger_5"] = (0.05, -0.3, -0.35)   # the thumb
    long_bone((0.05, -0.3, -0.35), (0.32, -0.46, -0.08), 0.062, "Finger_5")
    tube([(0.32, -0.46, -0.08), (0.48, -0.47, 0.1), (0.56, -0.42, 0.28)], [0.055, 0.042, 0.004], bone, 8, group="Finger_5")
    ring(0.17, 0.02, soul, put(0, 0, -0.72) @ Matrix.Rotation(math.pi / 2, 4, "X"), sides=6)


SEVEN = [(-0.1, 0.13), (0.1, 0.13), (0.1, 0.08), (0.0, -0.13), (-0.055, -0.13), (0.035, 0.075), (-0.1, 0.075)]


def slots():
    """A one-armed bandit: gold case, three Reels of sevens, skulls and gems (eight faces; a seven faces front at
    rest), a Lever, and a mouth for the coins."""
    gold = mat("CasinoGold", (0.9, 0.56, 0.13), 1.0, 0.24)
    red = mat("Lacquer", (0.42, 0.015, 0.03), 0.3, 0.2)
    ivory = mat("Ivory", (0.85, 0.82, 0.74), 0.0, 0.45)
    hot = mat("SevenRed", (1.0, 0.05, 0.05), 0, 0.5, (1.0, 0.03, 0.03), 0.55)
    bulb = mat("Bulb", (1.0, 0.85, 0.45), 0, 0.5, (1.0, 0.72, 0.25), 1.3)
    dark = mat("Dark", (0.02, 0.015, 0.02), 0.3, 0.6)
    jewel = mat("Jewel", (0.1, 0.75, 0.45), 0.4, 0.1, (0.05, 0.7, 0.35), 0.3)
    box((1.5, 0.62, 0.5), red, 0.05, put(0, 0.08, -0.83))
    box((1.5, 0.5, 0.34), red, 0.05, put(0, 0.14, 0.62))
    for x in (-0.68, 0.68):
        box((0.14, 0.6, 1.5), red, 0.03, put(x, 0.09, -0.1))
    box((1.4, 0.1, 1.2), dark, 0.0, put(0, 0.42, 0.0))
    for z in (-0.52, 0.42):
        box((1.54, 0.08, 0.07), gold, 0.02, put(0, -0.25, z))
    for x in (-0.24, 0.24):
        box((0.05, 0.08, 0.9), gold, 0.01, put(x, -0.25, -0.05))
    # A rounded crown with bulbs, a star on top
    lathe([(0, -0.2), (0.76, -0.2), (0.76, 0.2), (0, 0.2)], gold, 64, False, put(0, 0.12, 0.62) @ FACE_FRONT @ Matrix.Scale(0.62, 4, (0, 1, 0)))
    for i in range(13):
        a = math.pi * i / 12
        ball(0.04, bulb, put(0.68 * math.cos(a), -0.1, 0.62 + 0.41 * math.sin(a)))
    gem(star(5, 0.26, 0.11), 0.2, bulb, matrix=at(0, -0.14, 0.82))
    for i in range(9):
        ball(0.03, bulb, put(-0.64 + i * 0.16, -0.27, -0.62))
    # The mouth
    box((0.9, 0.06, 0.2), dark, 0.0, put(0, -0.24, -0.86))
    box((1.0, 0.24, 0.05), gold, 0.02, put(0, -0.3, -0.99))
    # Reels
    faces, r = 8, 0.36
    for name, x in (("Reel_A", -0.46), ("Reel_B", 0.0), ("Reel_C", 0.46)):
        PIVOTS[name] = (x, 0.14, -0.05)
        half = 0.19
        w = math.tan(math.pi / faces) * r
        for f in range(faces):
            turn = put(x, 0.14, -0.05) @ Matrix.Rotation(TAU * f / faces, 4, "X")
            box((half * 2, 0.03, w * 2), ivory, 0.0, turn @ put(0, -r + 0.015, 0), name)
            face = turn @ put(0, -r - 0.012, 0)
            if f % 2 == 0:
                plate(SEVEN, 0.025, hot, 0.0, face, name)
            elif f % 4 == 1:
                gem(star(4, 0.12, 0.05), 0.05, gold, matrix=face, group=name)
            else:
                gem([(0, 0.11), (0.1, 0.03), (0.06, -0.1), (-0.06, -0.1), (-0.1, 0.03)], 0.06, jewel, matrix=face, group=name)
    PIVOTS["Lever"] = (0.8, 0.05, -0.3)
    tube([(0.8, 0.05, -0.3), (0.94, 0.0, 0.02), (0.96, -0.02, 0.35)], [0.05, 0.035, 0.03], gold, 10, group="Lever")
    ball(0.095, hot, put(0.96, -0.02, 0.42), "Lever")


def coin():
    gold = mat("CasinoGold", (0.9, 0.56, 0.13), 1.0, 0.24)
    lathe([(0, 0.02), (0.1, 0.02), (0.105, 0.028), (0.125, 0.028), (0.125, -0.028), (0.105, -0.028), (0.1, -0.02), (0, -0.02)], gold, 24, False, FACE_FRONT)
    gem(star(5, 0.075, 0.035), 0.07, gold)


MODELS = {"ship": ship, "shot": ballshot, "blackhole": blackhole, "lighter": lighter, "missile": missile, "hand": hand, "slots": slots, "coin": coin}
PIVOTS_FIXED = {"Lid": (-0.4, 0, 0.0), "Flame": None}


def finish_named(flame_at=None):
    """Join the parts into one mesh per group, each group's origin at its pivot."""
    groups = {}
    for o in list(bpy.context.scene.objects):
        if o.type == "MESH":
            groups.setdefault(o["group"], []).append(o)
    for name, objs in groups.items():
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            for m in list(o.modifiers):
                bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.context.view_layer.objects.active = objs[0]
        if len(objs) > 1:
            bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active
        o.name = name
        o.data.name = name
        del o["group"]
        p = PIVOTS.get(name) or PIVOTS_FIXED.get(name) or (flame_at if name == "Flame" else None)
        if p:
            o.data.transform(Matrix.Translation(-Vector(p)))
            o.location = p
    return sum(len(p.vertices) - 2 for o in bpy.context.scene.objects if o.type == "MESH" for p in o.data.polygons)


def build(models, prefix, flames=None):
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    shots = ""
    if "--preview" in args:
        i = args.index("--preview")
        shots = args[i + 1]
        args = args[:i] + args[i + 2:]
    os.makedirs(OUT, exist_ok=True)
    for name in args or models:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        PIVOTS.clear()
        models[name]()
        tris = finish_named((flames or {}).get(name))
        path = os.path.join(OUT, prefix + name + ".glb")
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_apply=True, export_animations=False, export_texcoords=False)
        print("MODEL %s: %d triangles, %d KB" % (name, tris, os.path.getsize(path) // 1024))
        if shots:
            preview(os.path.join(shots, prefix + name + ".png"))


if __name__ == "__main__":
    build(MODELS, "fin_", {"lighter": (0, 0, 0.2), "missile": (0, 0.8, 0)})
