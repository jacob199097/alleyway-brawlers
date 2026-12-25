# Short films of people going about in the filmed rooms (cast.py makes them move): render_rooms.py "clips". Each frame is filmed where it happens, in the
# room's own light, behind and before what's there; only the somebody, their shadow and what the wet ground shows of them is kept, cut out. The game
# lays that over the room's picture (living_bg.gd, room.gdshader): assets/film/<picture>_p.webp has every frame, _p.json where each one goes.
# The arenas have theirs too (ARENAS, below; render_arena.py "folk"): people who watch the match and are on their feet when something happens in it, some
# at their work, what drives by; godot/scripts/duel/arena_folk.gd shows them, each as far off as they really are.
import json
import math
import os
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

import cast
import develop
import render_arena as ra

# Who, room by room. way: where they walk, as places in the picture (across, down: 0 to 1; a third number: how high the floor is there); beat: how many
# seconds two steps take, k: how long the steps are; wait: how many seconds go by before it happens again. A "spar" goes round and round.
CLIPS = {
    "alley": [
        {"way": [(0.668, 0.622), (0.640, 0.655), (0.690, 0.705), (0.89, 0.735)], "wait": (9, 20), "seed": 3, "wear": {"top": "3c3448", "hem": 0.52, "hat": "brim", "hat_tint": "1c1820", "legs": "16161c", "shirt": "b83440"}},
        {"way": [(0.47, 0.672), (0.60, 0.69), (0.86, 0.72)], "wait": (16, 34), "seed": 11, "wear": {"top": "2c3c54", "hat": "hood", "legs": "1c1e28", "shirt": "d8d0c0"}, "how": {"carry": "pockets"}},
    ],
    "rooftop": [
        {"way": [(0.80, 0.785), (0.50, 0.785), (0.22, 0.79), (-0.04, 0.80)], "wait": (12, 26), "seed": 4, "wear": {"top": "4c2c34", "hem": 0.55, "hat": "beanie", "hat_tint": "8c3428", "scarf": "a84028", "second": "e0c060"}},
    ],
    "yard": [
        {"spar": (0.0, 3.4), "seed": 21},
    ],
    "shop": [
        {"way": [(0.50, 0.555), (0.52, 0.62), (0.60, 0.70), (0.84, 0.76)], "wait": (10, 22), "seed": 7, "wear": {"top": "3c2c44", "hem": 0.55, "carry": "umbrella", "tint": "a02838", "sex": 1, "cut": "bob", "scarf": "a02838"}},
    ],
    "social": [
        {"way": [(1.04, 0.70), (0.80, 0.675), (0.30, 0.675), (0.02, 0.69)], "wait": (12, 26), "seed": 9, "wear": {"top": "e8e0d4", "legs": "16161c", "hem": 0.86, "carry": "tray", "tint": "7c2c30", "sex": 1, "cut": "bun", "apron": "282430"}},
    ],
    "crew": [
        {"way": [(0.76, 0.605), (0.70, 0.640), (0.45, 0.645), (0.14, 0.665)], "wait": (12, 26), "seed": 14, "wear": {"top": "8c3428", "pattern": "plaid", "second": "18141c", "hat": "beanie", "hat_tint": "a86428", "carry": "box", "tint": "a07c50"}},
    ],
    "contraband": [
        {"way": [(0.13, 0.68), (0.40, 0.675), (0.87, 0.68)], "wait": (10, 24), "seed": 5, "wear": {"top": "2c2c38", "hem": 0.54, "hat": "brim", "hat_tint": "14141a", "shirt": "d8d0c0"}, "beat": 1.17, "k": 0.92},
    ],
    "profile": [
        {"shadow": (0.50, 0.70), "seed": 31},
    ],
    "auction_house": [
        {"way": [(0.20, 0.70), (0.50, 0.695), (0.90, 0.71)], "wait": (12, 26), "seed": 12, "wear": {"top": "2c2438", "legs": "14141a", "hem": 0.72, "carry": "box", "tint": "4c3420", "shirt": "e0d8cc"}},
    ],
    "clan_select": [
        {"way": [(0.07, 0.655), (0.22, 0.655), (0.78, 0.655), (0.93, 0.655)], "wait": (12, 26), "seed": 16, "wear": {"top": "1a1418", "legs": "100e14", "hem": 0.80, "carry": "tray", "tint": "c8a050", "apron": "7c2028", "shirt": "e0d8cc"}},
    ],
    "mailbox": [
        {"way": [(-0.05, 0.79), (0.24, 0.672), (0.76, 0.672), (1.05, 0.80)], "wait": (12, 24), "seed": 18, "wear": {"top": "4c5c7c", "legs": "2c3448", "shirt": "d8d4c8", "hat": "cap", "hat_tint": "2c3c5c", "carry": "box", "tint": "a8845c"}},
    ],
    "card_library": [
        {"way": [(0.24, 0.655), (0.40, 0.70), (0.62, 0.70), (0.79, 0.675)], "wait": (14, 30), "seed": 19, "wear": {"top": "6c5038", "pattern": "tweed", "second": "a88858", "legs": "24242c", "hem": 0.70, "sex": 1, "cut": "bun"}, "beat": 1.17, "k": 0.85},
    ],
}
SNOW = {"hat": "beanie", "hem": 0.56, "scarf": "a83038"}                                         # (nobody goes out in the snow in a shirt)
WIDE = 4096


def floor(ray, p):
    eye, d = ray(p[0], p[1])
    z = p[2] if len(p) > 2 else 0.0
    return eye + d * ((z - eye.z) / d.z)


def moves(c, ray, season):
    """→ [actors, a list of frames: what each of them does, does it go round]"""
    how, wear = c.get("how", {}), dict(c.get("wear", {}))
    if season == "winter" and "way" in c:
        wear.update({k: v for k, v in SNOW.items() if not wear.get("hat") or k != "hat"})
    if "way" in c:
        a = cast.Actor(c["seed"], **wear)
        carry = wear.get("carry")
        steps = cast.walk(a, [floor(ray, p) for p in c["way"]], beat=c.get("beat", 1.0), k=c.get("k", 1.0), **({"carry": carry} if carry else {}), **how)
        return [a], [[s] for s in steps], False
    n = 60
    red, blue = {"bare": True, "carry": "gloves", "legs": "a02028", "tint": "a81c24"}, {"bare": True, "carry": "gloves", "legs": "2444a0", "tint": "2048b0"}
    if "spar" in c:
        x, y = c["spar"]
        pair = [cast.Actor(c["seed"], **red), cast.Actor(c["seed"] + 5, **blue)]
        blows = ([(4, "jab"), (9, "jab"), (15, "cross"), (38, "hook"), (50, "jab")], [(22, "body"), (28, "jab"), (33, "cross"), (55, "jab")])
        slips = ([(23, -1), (34, 1), (56, 1)], [(5, 1), (16, -1), (39, -1), (51, 1)])
        out = []
        for f in range(n):
            t = f / n * cast.TAU
            turn, apart = 0.35 + 0.42 * math.sin(t), 0.66 - 0.05 * math.sin(2 * t + 1)
            at = Vector((x + 0.34 * math.sin(t + 1.0), y + 0.26 * math.sin(2 * t), 0.02))
            row = []
            for i, e in enumerate((-1, 1)):
                p = cast.boxer(f, n, blows[i], slips[i], "LR"[i], 1.9 * i)
                row.append((p, Matrix.Translation(at + Vector((math.cos(turn), math.sin(turn), 0)) * apart * e) @ Matrix.Rotation(turn + (math.pi / 2 if e < 0 else -math.pi / 2), 4, "Z")))
            out.append(row)
        return pair, out, True
    a = cast.Actor(c["seed"], **red)                                          # (by themselves, at nobody)
    at = floor(ray, c["shadow"])
    blows = [(4, "jab"), (8, "jab"), (14, "cross"), (28, "jab"), (33, "body"), (39, "hook"), (45, "cross")]
    out = []
    for f in range(n):
        t = f / n * cast.TAU
        out.append([(cast.boxer(f, n, blows, [(21, 1), (52, -1)]), Matrix.Translation(at + Vector((0.42 * math.sin(t), 0.22 * math.sin(2 * t), 0))) @ Matrix.Rotation(0.75 + 0.30 * math.sin(t + 0.6), 4, "Z"))])
    return [a], out, True


def part(a, x0, y0, x1, y1):
    return {k: (v[y0:y1, x0:x1] if isinstance(v, np.ndarray) else v) for k, v in a.items()}


def film(name, name_, season, table, objs, look, out, w, h, fine, quick=False):
    """Every clip of a room, filmed, cut out, laid out on one sheet. quick: a small picture with every eighth frame in it, to see where they go."""
    list_ = CLIPS.get(name, [])
    if not list_:
        return
    ray, r, sc = ra.rays(table, 1.0, w, h), bpy.context.scene.render, bpy.context.scene
    done = [(c, *moves(c, ray, season)) for c in list_]
    for _, who, _, _ in done:
        for a in who:
            a.o.hide_render = True
    r.use_persistent_data = True
    bpy.context.view_layer.use_pass_object_index = True
    room = ra.shoot(name_ + "_room", w, h, 1.0, table, objs, [], 32 if quick else 96, out)
    plain = develop.develop({**room, "Part": (0, 0, w, h)}, look, fine) if quick else None
    at, pad = ra.view(None, 1.0, w, h), 24 if not quick else 8
    f_ = os.path.join(out, name_ + "_clip.exr")
    r.use_border = r.use_crop_to_border = True
    r.filepath = f_
    sc.cycles.samples = 24 if quick else 64
    sheet, about = [], []
    for c, who, steps, round_ in done:
        t0, cuts = time.time(), []
        for a in who:
            a.o.hide_render = False
        for i, row in enumerate(steps):
            if quick and i % 8:
                continue
            for a, (p, q) in zip(who, row):
                a.stand(p, q)
            pts = np.array([at(o.data.vertices[j].co) for o in (a.o for a in who) for j in range(0, len(o.data.vertices), 9)])
            if (pts[:, 2] < 0.3).any():
                continue
            x0, x1, y0, y1 = pts[:, 0].min() * w, pts[:, 0].max() * w, pts[:, 1].min() * h, pts[:, 1].max() * h
            tall = y1 - y0
            x0, x1, y0, y1 = x0 - 0.22 * tall - pad, x1 + 0.22 * tall + pad, y0 - pad, y1 + 0.42 * tall + pad
            x0, y0 = (int(max(0, v) // 6 * 6) for v in (x0, y0))
            x1, y1 = int(min(w, x1)), int(min(h, y1))
            if x1 - x0 < 12 or y1 - y0 < 12:
                continue
            r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = (x0 + 0.01) / w, (x1 + 0.01) / w, 1 - (y1 - 0.01) / h, 1 - (y0 - 0.01) / h
            bpy.context.view_layer.update()
            bpy.ops.render.render(write_still=True)
            got = develop.read(f_)
            gh, gw = got["Depth"].shape
            assert (gh, gw) == (y1 - y0, x1 - x0), (gh, gw, y1 - y0, x1 - x0)
            # Developed with what's round it, and the same again without them: what's changed is theirs
            m = 60 if not quick else 24
            X0, Y0, X1, Y1 = max(0, x0 - m), max(0, y0 - m), min(w, x1 + m), min(h, y1 + m)
            was = {**part(room, X0, Y0, X1, Y1), "Part": (X0, Y0, w, h)}
            now = {k: v.copy() if isinstance(v, np.ndarray) else v for k, v in was.items()}
            inside = np.s_[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0]
            for k, v in now.items():
                if isinstance(v, np.ndarray) and k in got:
                    v[inside] = got[k]
            mine = np.zeros((Y1 - Y0, X1 - X0), np.float32)
            mine[inside] = np.abs(got[next(k for k in got if "Index" in k)] - 7) < 0.5
            if not mine.any():
                continue
            a_, b_ = develop.develop(now, look, fine), develop.develop(was, look, fine)
            edge = develop.ease(develop.blur(mine, 2.2 * fine), 0.02, 0.30)
            tall_ = 0.16 * tall                                               # (their shadow, and what the wet shows: near them, and not in specks)
            near = develop.ease(develop.blur(mine, tall_), 0.004, 0.05)
            under = np.roll(develop.blur(mine, tall_), int(0.45 * tall), 0) if Y1 - Y0 > tall else 0.0
            near = np.maximum(near, develop.ease(under, 0.02, 0.10))
            diff = np.abs(a_ - b_).max(-1)
            shade = np.minimum(develop.ease(develop.blur(diff, 1.4 * fine), 0.04, 0.12), develop.ease(develop.blur(diff, 6 * fine), 0.018, 0.05)) * near
            alpha = np.maximum(edge, shade)
            rim = np.zeros_like(alpha)                                        # (nothing cut off straight at the side of what was filmed)
            rim[inside] = 1.0
            alpha *= develop.ease(develop.blur(rim, 5 * fine), 0.5, 0.95) if x0 > 0 and x1 < w and y1 < h else rim
            ys, xs = np.nonzero(alpha > 0.03)
            if not len(ys):
                continue
            ya, yb, xa, xb = max(0, ys.min() - 2), ys.max() + 3, max(0, xs.min() - 2), xs.max() + 3
            cut = np.concatenate([a_, alpha[..., None]], -1)[ya:yb, xa:xb]
            cuts.append((X0 + xa, Y0 + ya, cut))
            if quick:
                s = np.s_[Y0 + ya:Y0 + ya + cut.shape[0], X0 + xa:X0 + xa + cut.shape[1]]
                plain[s] = plain[s] * (1 - cut[..., 3:]) + cut[..., :3] * cut[..., 3:]
        for a in who:
            a.o.hide_render = True
        print("  clip: %d of %d frames, %.1f MP, %.1f s" % (len(cuts), len(steps), sum(c_[2].shape[0] * c_[2].shape[1] for c_ in cuts) / 1e6, time.time() - t0), flush=True)
        sheet.append(cuts)
        about.append({"round": round_, "wait": list(c.get("wait", (0, 0)))})
    if os.path.exists(f_):
        os.remove(f_)
    r.use_border = r.use_crop_to_border = False
    if quick:
        develop.write(os.path.join(out, name_ + "_clips.webp"), plain, 90)
        return
    lay(sheet, about, os.path.join(out, name_ + "_p"), w, h)


def lay(sheet, about, path, w, h):
    """All of them on one sheet, no bigger than 4096 either way: shelves, the tallest first."""
    k = 1.0
    while True:
        size = lambda c: (max(2, int(c.shape[1] * k)), max(2, int(c.shape[0] * k)))      # noqa: E731,B023
        order = sorted(((i, j) for i, l in enumerate(sheet) for j in range(len(l))), key=lambda q: -sheet[q[0]][q[1]][2].shape[0])
        x = y = tall = 0
        where = {}
        for q in order:
            cw, ch = size(sheet[q[0]][q[1]][2])
            if x + cw + 2 > WIDE:
                x, y, tall = 0, y + tall + 2, 0
            where[q] = (x, y, cw, ch)
            x, tall = x + cw + 2, max(tall, ch)
        if y + tall <= WIDE:
            break
        k *= 0.94
    a = np.zeros(((y + tall + 3) // 4 * 4, WIDE, 4), np.float32)
    clips = []
    for i, l in enumerate(sheet):
        frames = []
        for j, (px, py, c) in enumerate(l):
            x, y, cw, ch = where[(i, j)]
            a[y:y + ch, x:x + cw] = c if k == 1.0 else shrink(c, cw, ch)
            frames.append([int(v) for v in (px, py, c.shape[1], c.shape[0], x, y, cw, ch)])
        clips.append({**about[i], "frames": frames})
    develop.write(path + ".webp", a, 90)
    with open(path + ".json", "w", encoding="utf8") as f:
        json.dump({"fps": cast.FPS, "of": [w, h], "sheet": [a.shape[1], a.shape[0]], "clips": clips}, f, separators=(",", ":"))
    print("  sheet: %d x %d at %.2f, %d KB" % (a.shape[1], a.shape[0], k, os.path.getsize(path + ".webp") // 1024), flush=True)


def shrink(c, w, h):
    """An average, for a little smaller."""
    a = np.linspace(0, c.shape[0], h + 1)
    b = np.linspace(0, c.shape[1], w + 1)
    s = np.pad(np.cumsum(np.cumsum(c.astype(np.float64), 0), 1), ((1, 0), (1, 0), (0, 0)))

    def at(y, x):
        i, j = np.minimum(y.astype(int), c.shape[0] - 1), np.minimum(x.astype(int), c.shape[1] - 1)
        fy, fx = (y - i)[:, None, None], (x - j)[None, :, None]
        return (s[i][:, j] * (1 - fy) + s[i + 1][:, j] * fy) * (1 - fx) + (s[i][:, j + 1] * (1 - fy) + s[i + 1][:, j + 1] * fy) * fx
    area = np.diff(a)[:, None, None] * np.diff(b)[None, :, None]
    return ((at(a[1:], b[1:]) - at(a[:-1], b[1:]) - at(a[1:], b[:-1]) + at(a[:-1], b[:-1])) / area).astype(np.float32)


# ── The arenas' people ───────────────────────────────────────────────────────
# Each a line. at: where they stand (across, away, and how high the floor is there); face: which way, in degrees (0: to us, 180: their back to us).
#   somebody watching:  stance, cheer (cast.py STANCE, CHEER), crew: their colours, or wear: what they have on; hold: what's in their hands
#   somebody at work:   work (cast.py work), n: how many frames it takes to come round, up: how high what they sit on lifts them
#   something driving:  drive: what (VEHICLES), way: from where to where, secs: how long that takes, wait: how long before the next, step: metres between frames
R_, A_, V_, B_ = ("a83038", "7c2830"), ("c88828", "a86420"), ("6c3ca8", "8c5cb8"), ("2c5ca0", "4078b0")


def row(x0, x1, y, n, colours, face=0, seed=0, z=0.0, wild=0.10, **more):
    """A line of people along a rail, no two alike."""
    import random
    r = random.Random(seed)
    out, last = [], None
    for i in range(n):
        t = i / max(1, n - 1)
        what = r.choice([w for w in (("lean", "up"), ("lean", "fist"), ("fold", "fist"), ("pockets", "up"), ("phone", "hold"), ("cup", "hold"), ("clap", "clap"), ("hips", "left"), ("stand", "up"), ("lean", "clap")) if w != last])
        last = what
        out.append({"at": (x0 + (x1 - x0) * t + r.uniform(-wild, wild), y + r.uniform(-0.8, 0.8) * wild, z), "face": face + r.uniform(-14, 14), "stance": what[0], "cheer": what[1], "seed": seed + i, "crew": colours,
                    "hold": {"phone": {"R": "phone"}, "cup": {"R": r.choice(("cup", "bottle"))}}.get(what[0], {}), **more})
    return out


ARENAS = {
    "crossroads": [
        *row(-5.30, -4.15, 6.12, 3, R_, 8, 101, 0.14), *row(-3.12, -2.45, 6.18, 2, R_, 10, 111),
        *row(2.62, 3.16, 6.18, 2, A_, -12, 121), *row(4.30, 5.62, 6.10, 3, A_, -10, 131, 0.14),
        *row(-4.72, -3.98, -4.50, 2, V_, 180, 141, 0.14), *row(-3.10, -0.92, -4.46, 4, V_, 180, 151), *row(-0.18, 1.86, -4.46, 4, B_, 180, 161),
        {"at": (-1.02, 5.50), "face": 6, "stance": "fold", "cheer": "hold", "seed": 171, "wear": {"top": "1c2440", "legs": "141828", "hat": "cap", "hat_tint": "141c34", "shirt": "3c5488", "hem": 0.80}},
        {"at": (-6.78, 7.16, 0.14), "face": 4, "work": "dance", "n": 24, "seed": 172, "wear": {"top": "a83038", "legs": "16161c", "hat": "beanie", "hat_tint": "18181e", "shirt": "24242c", "second": "18141c", "pattern": "plaid"}},
        {"at": (8.27, 5.72, 0.14), "face": -6, "work": "cook", "n": 36, "seed": 173, "wear": {"top": "e0d8cc", "legs": "24242c", "apron": "28407c", "hat": "beanie", "hat_tint": "e8e4dc", "sex": 0}, "hold": {"R": "wok", "L": "ladle"}},
        {"at": (7.42, 4.26, 0.14), "face": 174, "work": "eat", "n": 30, "up": 0.21, "seed": 174, "wear": {"top": "8c4c28", "legs": "2c2c38", "hem": 0.86, "hat": "cap", "hat_tint": "a83028"}, "hold": {"R": ("stick", "d8b070", 0.20)}},
        {"at": (9.16, 4.08, 0.14), "face": 186, "work": "eat", "n": 30, "up": 0.21, "seed": 175, "wear": {"top": "3c5c54", "legs": "1c1c24", "sex": 1, "cut": "bob"}, "hold": {"R": ("stick", "d8b070", 0.20)}, "late": 13},
        {"at": (2.78, -4.80), "face": -54, "work": "drum", "n": 24, "up": 0.0, "seed": 176, "wear": {"top": "c88828", "legs": "2c3448", "hat": "beanie", "hat_tint": "2c5ca0", "shirt": "24242c"}, "hold": {"R": "stick", "L": "stick"}},
        {"drive": "cab", "way": ((15.5, 8.72), (-16.5, 8.72)), "secs": 4.4, "wait": (5, 13)},
        {"drive": "saloon", "way": ((15.5, 8.86), (-16.5, 8.86)), "secs": 3.7, "wait": (7, 17)},
    ],
}


def cab(s):
    import set_fine
    set_fine.car(s, 0, 0, 0, "e0a020", True)


def saloon(s):
    import set_fine
    set_fine.car(s, 0, 0, 0, "28304c")


VEHICLES = {"cab": cab, "saloon": saloon}


class Vehicle:
    """What drives by, made like a set's own things (its nose to -X, at the middle of the world)."""

    def __init__(self, make):
        from make_sets import Set
        s = Set("vehicle", 5)
        was = set(bpy.data.objects)
        make(s)
        self.o = bpy.data.objects.new("Vehicle", None)
        bpy.context.collection.objects.link(self.o)
        self.parts = []
        for name, bm in s.bm.items():
            me = bpy.data.meshes.new("Vehicle")
            bm.to_mesh(me)
            me.materials.append(bpy.data.materials[name])
            o = bpy.data.objects.new("Vehicle", me)
            bpy.context.collection.objects.link(o)
            self.parts.append(o)
        self.lamps = [o for o in bpy.data.objects if o not in was and o.type == "LIGHT"]
        for o in self.parts + self.lamps:
            o.parent = self.o
        co = np.concatenate([np.array([v.co for v in o.data.vertices]) for o in self.parts])
        self.box = [Vector((x, y, z)) for x in (co[:, 0].min(), co[:, 0].max()) for y in (co[:, 1].min(), co[:, 1].max()) for z in (co[:, 2].min(), co[:, 2].max())]

    def show(self, on):
        for o in self.parts + self.lamps:
            o.hide_render = not on

    def index(self, n):
        for o in self.parts:
            o.pass_index = n

    def stand(self, p, q):
        self.o.matrix_world = q
        self.at = [q @ c for c in self.box]

    def corners(self):
        return self.at


class Body:
    """Somebody in an arena: an actor, and all they do there."""

    def __init__(self, c, season):
        wear = dict(c["wear"]) if "wear" in c else cast.crew_of(c["seed"], c["crew"], season)
        if season == "winter" and "wear" in c and not wear.get("bare"):
            wear.update({k: v for k, v in SNOW.items() if not (k == "hat" and wear.get("hat")) and not (k == "hem" and wear.get("apron"))})
        elif season == "halloween" and "wear" in c and c["seed"] % 3 == 0 and not wear.get("bare"):
            wear.update(hat="pumpkin", cut=None)
        self.a = cast.Actor(c["seed"], **{**wear, "hold": c.get("hold", {})})
        x, y, z = (*c["at"], 0.0)[:3]
        self.q = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(c.get("face", 0)), 4, "Z")
        if "work" in c:
            self.poses = cast.work(c["work"], c["n"], c["seed"])
            late = c.get("late", 0)
            self.poses = self.poses[late:] + self.poses[:late]
        else:
            self.poses = cast.reel(c["stance"], c["cheer"], c["seed"], c.get("jump", 0.13))
        for p in self.poses:
            p["up"] = p.get("up", 0.0) + c.get("up", 0.0)

    def show(self, on):
        self.a.o.hide_render = not on

    def index(self, n):
        self.a.o.pass_index = n

    def stand(self, i):
        self.a.stand(self.poses[i], self.q)

    def corners(self):
        v = self.a.o.data.vertices
        return [v[j].co for j in range(0, len(v), 7)]


class Folk:
    """Everybody in an arena."""

    def __init__(self, list_, season):
        self.list = list_
        self.who = [Vehicle(VEHICLES[c["drive"]]) if "drive" in c else Body(c, season) for c in list_]
        for i, w in enumerate(self.who):
            w.index(7 + i)
        self.stand_by(False)

    def stand_by(self, on):
        """In the picture (the still one: nothing drives through it), or out of it."""
        for c, w in zip(self.list, self.who):
            w.show(on and "drive" not in c)
            if on and "drive" not in c:
                w.stand(3)


def folk(name, season):
    list_ = ARENAS.get(name + "@" + season, ARENAS.get(name)) if season else ARENAS.get(name)
    return Folk(list_, season) if list_ else None


def region(x0, y0, x1, y1, w, h):
    r = bpy.context.scene.render
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = (x0 + 0.01) / w, (x1 + 0.01) / w, 1 - (y1 - 0.01) / h, 1 - (y0 - 0.01) / h


def render(f_, x0, y0, x1, y1, w, h):
    region(x0, y0, x1, y1, w, h)
    bpy.context.view_layer.update()
    bpy.ops.render.render(write_still=True)
    got = develop.read(f_)
    assert got["Depth"].shape == (y1 - y0, x1 - x0), (got["Depth"].shape, y1 - y0, x1 - x0)
    return got


def box_of(at, pts, w, h, pad):
    """Where they are in the picture, with room round them for their shadow."""
    p = np.array([at(v) for v in pts])
    if (p[:, 2] < 0.3).any():
        return None
    x0, x1, y0, y1 = p[:, 0].min() * w, p[:, 0].max() * w, p[:, 1].min() * h, p[:, 1].max() * h
    tall = y1 - y0
    x0, x1, y0, y1 = x0 - 0.22 * tall - pad, x1 + 0.22 * tall + pad, y0 - pad, y1 + 0.34 * tall + pad
    x0, y0, x1, y1 = int(max(0, x0) // 6 * 6), int(max(0, y0) // 6 * 6), int(min(w, x1)), int(min(h, y1))
    return (x0, y0, x1, y1, tall) if x1 - x0 >= 12 and y1 - y0 >= 12 else None


def cutout(base, plain, got, off, box, n, look, w, h, fine, shade=1.0):
    """What's theirs in a filmed piece of the picture: (where, the piece with how much of it is there). base: the place without them, as filmed; plain:
    that developed, for this box; got: the piece with them in it, which starts at off; n: their number."""
    x0, y0, x1, y1, tall = box
    m = 40
    X0, Y0, X1, Y1 = max(0, x0 - m), max(0, y0 - m), min(w, x1 + m), min(h, y1 + m)
    was = {**part(base, X0, Y0, X1, Y1), "Part": (X0, Y0, w, h)}
    if plain is None:
        plain = develop.develop(was, look, fine)
    now = {k: v.copy() if isinstance(v, np.ndarray) else v for k, v in was.items()}
    inside, from_ = np.s_[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0], np.s_[y0 - off[1]:y1 - off[1], x0 - off[0]:x1 - off[0]]
    mine = np.zeros((Y1 - Y0, X1 - X0), np.float32)
    mine[inside] = np.abs(got[next(k for k in got if "Index" in k)][from_] - n) < 0.5
    if not mine.any():
        return None, plain
    # (only what's near them: in one shot with others, those are left out)
    close = develop.blur(mine, 0.16 * tall)
    under = np.roll(close, int(0.40 * tall), 0) if Y1 - Y0 > tall else 0.0
    near = np.maximum(develop.ease(close, 0.004, 0.05), develop.ease(under, 0.02, 0.10)) * shade
    reach = np.maximum(near, mine) > 0.001
    for k, v in now.items():
        if isinstance(v, np.ndarray) and k in got:
            piece = v[inside]
            new = got[k][from_]
            piece[reach[inside]] = new[reach[inside]]
    a_ = develop.develop(now, look, fine)
    edge = develop.ease(develop.blur(mine, 2.2 * fine), 0.02, 0.30)
    diff = np.abs(a_ - plain).max(-1)
    dim = np.minimum(develop.ease(develop.blur(diff, 1.4 * fine), 0.04, 0.12), develop.ease(develop.blur(diff, 6 * fine), 0.018, 0.05)) * near
    alpha = np.maximum(edge, dim)
    rim = np.zeros_like(alpha)
    rim[inside] = 1.0
    alpha *= rim if x0 <= 0 or x1 >= w or y1 >= h or y0 <= 0 else develop.ease(develop.blur(rim, 5 * fine), 0.5, 0.95)
    ys, xs = np.nonzero(alpha > 0.03)
    if not len(ys):
        return None, plain
    ya, yb, xa, xb = max(0, ys.min() - 2), ys.max() + 3, max(0, xs.min() - 2), xs.max() + 3
    return (X0 + xa, Y0 + ya, np.concatenate([a_, alpha[..., None]], -1)[ya:yb, xa:xb]), plain


def arena(name, folk_, got, table, base, look, out, w, h, fine, quick=False):
    """Everybody filmed where they are, a few at a time (nobody in the way of anybody else), cut out, on one sheet."""
    import render_arena as ra
    r, sc, t0 = bpy.context.scene.render, bpy.context.scene, time.time()
    ra.camera(table, w, h)
    bpy.context.view_layer.update()
    at = ra.view(table, ra.OVER, w, h)
    r.use_persistent_data = True
    bpy.context.view_layer.use_pass_object_index = True
    f_ = os.path.join(out, name + "_folk.exr")
    r.filepath = f_
    r.use_border = r.use_crop_to_border = True
    sc.cycles.samples = 24 if quick else 64
    folk_.stand_by(False)
    pad, todo = 8 if quick else 20, []
    for c, w_ in zip(folk_.list, folk_.who):
        if "drive" in c:
            continue
        big = None
        for i in range(len(w_.poses)):
            w_.stand(i)
            b = box_of(at, w_.corners(), w, h, pad)
            if b:
                big = b if big is None else (min(big[0], b[0]), min(big[1], b[1]), max(big[2], b[2]), max(big[3], b[3]), max(big[4], b[4]))
        x, y, z = w_.q.translation
        if big:
            todo.append({"c": c, "w": w_, "box": big, "far": at((x, y, z + 1.1))[2], "at": (x, y, z), "cuts": [], "plain": None})
    # Shots: as many of them in each as aren't in each other's way
    shots = []
    for d in sorted(todo, key=lambda d: d["box"][0]):
        a = d["box"]
        for s in shots:
            if all(a[2] < b["box"][0] or b["box"][2] < a[0] or a[3] < b["box"][1] or b["box"][3] < a[1] for b in s) and abs(a[1] - s[0]["box"][1]) < 0.25 * h:
                s.append(d)
                break
        else:
            shots.append([d])
    look_at = [develop.develop({**base, "Part": (0, 0, w, h)}, look, fine) for _ in range(1)] * 2 if quick else None
    if quick:
        look_at = [look_at[0].copy(), look_at[0].copy()]
    for s in shots:
        n = max(len(d["w"].poses) for d in s)
        x0, y0, x1, y1 = min(d["box"][0] for d in s), min(d["box"][1] for d in s), max(d["box"][2] for d in s), max(d["box"][3] for d in s)
        for d in s:
            d["w"].show(True)
        for i in range(n) if not quick else (3, cast.CALM + cast.WILD - 2):
            on = [d for d in s if i < len(d["w"].poses)]
            for d in s:
                d["w"].show(d in on)
            for d in on:
                d["w"].stand(i)
            shot = render(f_, x0, y0, x1, y1, w, h)
            for d in on:
                cut, d["plain"] = cutout(base, d["plain"], shot, (x0, y0), d["box"], d["w"].a.o.pass_index, look, w, h, fine)
                d["cuts"].append(cut)
                if quick and cut:
                    px, py, c_ = cut
                    v = np.s_[py:py + c_.shape[0], px:px + c_.shape[1]]
                    p = look_at[0 if i == 3 else 1]
                    p[v] = p[v] * (1 - c_[..., 3:]) + c_[..., :3] * c_[..., 3:]
        for d in s:
            d["w"].show(False)
        print("  folk: %d together, %d frames, %d x %d, %.1f s" % (len(s), n, x1 - x0, y1 - y0, time.time() - t0), flush=True)
    # What drives by: filmed with nothing in front of it (the game's own shapes hide it as they should), a frame every step of the way
    rides = [(c, w_) for c, w_ in zip(folk_.list, folk_.who) if "drive" in c]
    if rides:
        y_ = min(min(p[1] for p in c["way"]) for c, _ in rides)
        hidden = []
        for o in got.back + got.stands:
            if o.hide_render:
                continue
            me = o.data
            co, lab = ra.islands(me)
            k = lab.max() + 1
            lo, hi = np.full((k, 3), 1e9, np.float32), np.full((k, 3), -1e9, np.float32)
            world = np.array(o.matrix_world)
            co = co @ world[:3, :3].T + world[:3, 3]
            np.minimum.at(lo, lab, co)
            np.maximum.at(hi, lab, co)
            front = (hi[:, 2] > 0.32) & ((lo[:, 1] + hi[:, 1]) / 2 < y_)
            if not front.any():
                continue
            first = np.empty(len(me.polygons), np.int32)
            me.polygons.foreach_get("loop_start", first)
            lv = np.empty(len(me.loops), np.int32)
            me.loops.foreach_get("vertex_index", lv)
            f = front[lab[lv[first]]]
            for keep, seen in ((f, False), (~f, True)):
                if keep.any():
                    q = ra.put("t", ra.cut(me, keep), None)
                    q.matrix_world = o.matrix_world
                    q.visible_camera = seen
                    q.lightgroup = o.lightgroup
                    hidden.append(q)
            o.hide_render = True
            hidden.append(o)
        for c, w_ in rides:
            a, b = (Vector((*p, 0.0))[:3] for p in c["way"])
            a, b = Vector(a), Vector(b)
            turn = Matrix.Rotation(math.atan2(a.y - b.y, a.x - b.x), 4, "Z")
            n = max(2, round((b - a).length / c.get("step", 1.3)))
            boxes = []
            for i in range(n + 1):
                p = a.lerp(b, i / n)
                w_.stand(None, Matrix.Translation(p) @ turn)
                bx = box_of(at, w_.corners(), w, h, pad)
                if bx:
                    boxes.append((i / n, p, bx, min(at(q)[2] for q in w_.corners() if q.z < 0.4)))
            if not boxes:
                continue
            X0, Y0, X1, Y1 = min(q[2][0] for q in boxes), min(q[2][1] for q in boxes), max(q[2][2] for q in boxes), max(q[2][3] for q in boxes)
            sc.cycles.samples = 48 if quick else 110
            w_.show(False)
            clear = render(f_, X0, Y0, X1, Y1, w, h)
            plate = {k: v.copy() if isinstance(v, np.ndarray) else v for k, v in base.items()}
            for k, v in plate.items():
                if isinstance(v, np.ndarray) and k in clear:
                    v[Y0:Y1, X0:X1] = clear[k]
            sc.cycles.samples = 24 if quick else 64
            w_.show(True)
            d = {"c": c, "w": w_, "cuts": [], "ride": [], "far": min(q[3] for q in boxes) - 0.12, "at": tuple(a), "box": (0, 0, 0, 0, 0)}
            for t, p, bx, _ in boxes if not quick else boxes[len(boxes) // 2:len(boxes) // 2 + 1]:
                w_.stand(None, Matrix.Translation(p) @ turn)
                shot = render(f_, *bx[:4], w, h)
                cut, _ = cutout(plate, None, shot, bx[:2], bx, w_.parts[0].pass_index, look, w, h, fine)
                if cut:
                    d["cuts"].append(cut)
                    d["ride"].append(t)
                    if quick:
                        px, py, c_ = cut
                        v = np.s_[py:py + c_.shape[0], px:px + c_.shape[1]]
                        look_at[1][v] = look_at[1][v] * (1 - c_[..., 3:]) + c_[..., :3] * c_[..., 3:]
            w_.show(False)
            d["from"], d["to"] = tuple(a), tuple(b)
            todo.append(d)
            print("  drive: %s, %d frames, %.1f s" % (c["drive"], len(d["cuts"]), time.time() - t0), flush=True)
        for o in hidden:
            if o.name.startswith("t"):
                bpy.data.objects.remove(o)
            else:
                o.hide_render = False
    r.use_border = r.use_crop_to_border = False
    if os.path.exists(f_):
        os.remove(f_)
    if quick:
        for i, p in enumerate(look_at):
            develop.write(os.path.join(out, "%s_folk%d.webp" % (name, i)), p, 88)
        return
    sheet, about = [], []
    g_ = lambda p: [round(p[0], 3), round(p[2], 3), round(-p[1], 3)]             # noqa: E731  (the game's axes)
    for d in sorted((d for d in todo if any(d["cuts"])), key=lambda d: -d["far"]):
        c = d["c"]
        e = {"far": round(d["far"], 3), "at": g_(d["at"])}
        if "drive" in c:
            e.update(kind="drive", secs=c["secs"], wait=list(c["wait"]), ride=[round(t, 4) for t in d["ride"]], to=g_(d["to"]))
        elif "work" in c:
            e.update(kind="round")
        else:
            e.update(kind="reel", calm=cast.CALM)
        # (a frame nobody's to be seen in is the one before it)
        last = next(q for q in d["cuts"] if q)
        d["cuts"] = [last := (q or last) for q in d["cuts"]]
        sheet.append(d["cuts"])
        about.append(e)
    lay(sheet, about, os.path.join(out, name + "_p"), w, h)
    print("  folk done in %.1f s" % (time.time() - t0), flush=True)
