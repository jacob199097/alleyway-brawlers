# Where boats can go on the turf map's river (godot/scripts/ui/turf_life.gd sends them): down the middle of the water, clear of what's tied up in the
# film. After a change to the river or what stands in it (set_turf.py):
#   blender --background --factory-startup --python tools/blender/turf_ways.py -- <file.json>
# writes [[x, z], ...] as the game has them; it goes in godot/data/stage.json, places.turf.life.river.
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy                                  # noqa: E402
import set_life as sl                       # noqa: E402
import set_places                           # noqa: E402
from make_sets import Set                    # noqa: E402
import set_turf as st                       # noqa: E402

there = []                                   # [x, y, how wide about]
stand, boat, kits = sl.Town.stand, st.boat, sl.Town.kit
maker, SIZE = {}, {"rowing": 0.5, "cruiser": 0.9, "barge": 1.5, "party": 1.3, "buoy": 0.2}


def _kit(self, make, *a, **k):
    got = kits(self, make, *a, **k)
    maker[id(got)] = make.__name__
    return got


def _stand(self, kit, x, y, z=0.0, *a, **k):
    if abs(z + 0.75) < 0.01:
        there.append((x, y, SIZE.get(maker.get(id(kit)), 1.0)))
    return stand(self, kit, x, y, z, *a, **k)


def _boat(s, x, y, turn, k, tint):
    there.append((x, y, 1.2 * k))
    return boat(s, x, y, turn, k, tint)


def _box(self, m, x, y, z, *a, **k):
    if z == -2.2:                            # (a bridge's pier)
        there.append((x, y, 0.25))
    return box(self, m, x, y, z, *a, **k)


box = Set.box
Set.box = _box
sl.Town.stand, sl.Town.kit, st.boat = _stand, _kit, _boat
bpy.ops.wm.read_factory_settings(use_empty=True)
set_places.make_set("turf")
print("in the water:", len(there), flush=True)

line = []                                    # the river as it was drawn, a point every 0.8, from the far end to the sea
R = [(33, 125)] + st.RIVER[1:] + [(-71, -11.5)]
for a, b in zip(R, R[1:]):
    n = max(1, int(math.dist(a, b) / 0.8))
    line += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
line = [p for p in line if p[1] < 88]
offs = [i * 0.2 for i in range(-16, 17)]


def place(i, o):
    a, b = line[max(0, i - 3)], line[min(len(line) - 1, i + 3)]
    d = math.dist(a, b)
    return line[i][0] - (b[1] - a[1]) / d * o, line[i][1] + (b[0] - a[0]) / d * o


def cost(p):
    c = max(0.0, 1.6 - st.wet(*p)) * 3.0                                    # (off the banks)
    for x, y, r in there:
        c += max(0.0, r + 0.75 - math.dist(p, (x, y))) * 14.0              # (and clear of the boats)
    return c


best = [[cost(place(0, o)) for o in offs]]
back = []
for i in range(1, len(line)):
    now, frm = [], []
    for j, o in enumerate(offs):
        c = min(((best[-1][k] + 6.0 * (o - offs[k]) ** 2 / 0.16 * 0.5, k) for k in range(max(0, j - 2), min(len(offs), j + 3))))
        now.append(c[0] + cost(place(i, o)) + 0.05 * abs(o))
        frm.append(c[1])
    best.append(now)
    back.append(frm)
j = min(range(len(offs)), key=lambda q: best[-1][q])
way = []
for i in range(len(line) - 1, -1, -1):
    way.append(place(i, offs[j]))
    if i:
        j = back[i - 1][j]
way.reverse()
for _ in range(6):                            # (no corners in it)
    way = [way[0]] + [((a[0] + 2 * b[0] + c[0]) / 4, (a[1] + 2 * b[1] + c[1]) / 4) for a, b, c in zip(way, way[1:], way[2:])] + [way[-1]]
for turn in range(200):                       # (and pushed off what the smoothing brought it too near)
    for i, p in enumerate(way):
        for x, y, r in there:
            d = math.dist(p, (x, y))
            if d < r + 0.55:
                k = (r + 0.55 - d) * 0.5 / max(d, 0.01)
                p = way[i] = (p[0] + (p[0] - x) * k, p[1] + (p[1] - y) * k)
    if turn < 199:
        way = [way[0]] + [((a[0] + 6 * b[0] + c[0]) / 8, (a[1] + 6 * b[1] + c[1]) / 8) for a, b, c in zip(way, way[1:], way[2:])] + [way[-1]]
for p in way:
    for x, y, r in there:
        if math.dist(p, (x, y)) < r + 0.35:
            print("  tight at %.1f %.1f: %.2f from one %.1f big at %.1f %.1f" % (*p, math.dist(p, (x, y)), r, x, y))
print("nearest a boat: %.2f, nearest a bank: %.2f" % (min(math.dist(p, (x, y)) - r for p in way for x, y, r in there), min(st.wet(*p) for p in way)))
json.dump([[round(x, 1), round(-y, 1)] for x, y in way[::2]], open(sys.argv[sys.argv.index("--") + 1], "w"))
