# Short films of people going about in the filmed rooms (cast.py makes them move): render_rooms.py "clips". Each frame is filmed where it happens, in the
# room's own light, behind and before what's there; only the somebody, their shadow and what the wet ground shows of them is kept, cut out. The game
# lays that over the room's picture (living_bg.gd, room.gdshader): assets/film/<picture>_p.webp has every frame, _p.json where each one goes; _pn.webp,
# laid out the same and half as big, which way every bit of them faces, so what lights up in the game lights them from its own side.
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
import cast_bird
import cast_cat
import cast_rat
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
# And who stays there (render_rooms.py "stay": film/<picture>_q.webp): each a line as the arenas' people have (who(), below: where they stand in the room, which
# way they face, what they do), all of them going on at once. The game draws them from the farthest to the nearest, whoever walks by among them.
# STEAM: what gives off steam there: (where in the picture, across and down: 0 to 1, half as high as it goes, of the picture's height, how thick).
STEAM = {
    "alley": [(0.519, 0.775, 0.17, 0.9)], "yard": [(0.135, 0.925, 0.22, 0.9)], "deck_builder": [(0.105, 0.432, 0.085, 0.8), (0.293, 0.242, 0.055, 0.6)], "rooftop": [(0.431, 0.685, 0.10, 0.7), (0.602, 0.685, 0.09, 0.7)],
}
SNOW = {"hat": "beanie", "hem": 0.56, "scarf": "a83038"}                                         # (nobody goes out in the snow in a shirt)
WIDE = 4096
FINE = {"drive": 0.5, "walk": 0.82}                                                              # (how fine a kind of an arena's people is kept: the film's own size is 1)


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
            tall_ = 0.16 * tall                                               # (their shadow, and what the wet shows: near them, and not in specks)
            near = develop.ease(develop.blur(mine, tall_), 0.004, 0.05)
            under = np.roll(develop.blur(mine, tall_), int(0.45 * tall), 0) if Y1 - Y0 > tall else 0.0
            near = np.maximum(near, develop.ease(under, 0.02, 0.10))
            col, alpha = own(a_, b_, mine, near, fine)
            faces = facing(now["Normal"], mine, fine)
            rim = np.zeros_like(alpha)                                        # (nothing cut off straight at the side of what was filmed)
            rim[inside] = 1.0
            alpha *= develop.ease(develop.blur(rim, 5 * fine), 0.5, 0.95) if x0 > 0 and x1 < w and y1 < h else rim
            ys, xs = np.nonzero(alpha > 0.03)
            if not len(ys):
                continue
            ya, yb, xa, xb = max(0, ys.min() - 2), ys.max() + 3, max(0, xs.min() - 2), xs.max() + 3
            cut = np.concatenate([col, alpha[..., None], faces], -1)[ya:yb, xa:xb]
            cuts.append((X0 + xa, Y0 + ya, cut))
            if quick:
                s = np.s_[Y0 + ya:Y0 + ya + cut.shape[0], X0 + xa:X0 + xa + cut.shape[1]]
                plain[s] = plain[s] * (1 - cut[..., 3:4]) + cut[..., :3] * cut[..., 3:4]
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


def own(now, was, mine, near, fine):
    """What's theirs of a developed picture, and how much of each dot: themselves; round them only what they darken (their ink, their shadow: black, let
    through) or light up. Nothing of the picture behind comes along: it slides past them as we lean. was: without them, mine: where they are."""
    body = develop.ease(develop.blur(mine, 0.8 * fine), 0.35, 0.75)
    a, b = develop.lum(now), develop.lum(was)
    dark = np.clip(1 - a / np.maximum(b, 0.012), 0, 1)
    lit = np.clip((a - b * 1.05) / np.maximum(a, 0.02), 0, 1)
    wide = np.maximum(develop.ease(develop.blur(mine, 2.2 * fine), 0.02, 0.30), near)
    shade = dark * develop.ease(develop.blur(dark * b, 1.4 * fine), 0.010, 0.035) * wide
    glow = develop.ease(develop.blur(lit * a, 3.0 * fine), 0.03, 0.10) * near * develop.ease(lit, 0.10, 0.40)
    out = np.where(a > b, glow, shade)
    alpha = body + (1 - body) * out
    col = (now * body[..., None] + now * ((1 - body) * np.where(a > b, out, 0.0))[..., None]) / np.maximum(alpha, 1e-3)[..., None]
    return np.clip(col, 0, 1).astype(np.float32), alpha.astype(np.float32)


def facing(n, mine, fine):
    """Which way each dot of them faces, as the camera sees it (r: across, g: up; 0.5: neither), and b: how much of it is them. What's right round
    them faces as their edge does, so the light doesn't stop short of it."""
    turn = np.array(bpy.context.scene.camera.matrix_world.to_3x3(), np.float32)
    v = (n @ turn)[..., :2]
    v = v / np.maximum(1.0, np.linalg.norm(v, axis=-1))[..., None]
    solid = (develop.blur(mine, 1.0) > 0.97).astype(np.float32)               # (their very edge is half what's behind them)
    if not solid.any():
        solid = mine
    out, left = v * solid[..., None], 1 - solid
    for r in (1.2, 3.0, 7.0):
        w = develop.blur(solid, r * max(1.0, fine))
        near, take = develop.blur(v * solid[..., None], r * max(1.0, fine)) / np.maximum(w, 1e-4)[..., None], left * np.clip(w * 25, 0, 1)
        out, left = out + near * take[..., None], left - take
    return np.concatenate([out * 0.5 + 0.5, develop.blur(mine, 0.8)[..., None]], -1).astype(np.float32)


def write_faces(path, b):
    """The sheet of which way they face, half as big as theirs."""
    h, w = b.shape[0] // 2, b.shape[1] // 2
    develop.write(path, b.reshape(h, 2, w, 2, 3).mean((1, 3)), 90)
    return os.path.getsize(path) // 1024


def fewer(a):
    """How much of each dot is there, in 24 steps: it can't be seen, and the sheets are a third smaller (that part of a picture is kept exactly)."""
    a[..., 3] = np.round(np.clip(a[..., 3], 0, 1) * 24) / 24
    a[a[..., 3] == 0] = 0
    return a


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
    b = np.zeros((a.shape[0], WIDE, 3), np.float32) + np.array((0.5, 0.5, 0.0), np.float32)
    clips = []
    for i, l in enumerate(sheet):
        frames = []
        for j, (px, py, c) in enumerate(l):
            x, y, cw, ch = where[(i, j)]
            c = c if k == 1.0 else shrink(c, cw, ch)
            a[y:y + ch, x:x + cw], b[y:y + ch, x:x + cw] = c[..., :4], c[..., 4:]
            frames.append([int(v) for v in (px, py, l[j][2].shape[1], l[j][2].shape[0], x, y, cw, ch)])
        clips.append({**about[i], "frames": frames})
    develop.write(path + ".webp", fewer(a), 90)
    write_faces(path + "n.webp", b)
    with open(path + ".json", "w", encoding="utf8") as f:
        json.dump({"fps": cast.FPS, "of": [w, h], "sheet": [a.shape[1], a.shape[0]], "clips": clips}, f, separators=(",", ":"))
    print("  sheet: %d x %d at %.2f, %d KB" % (a.shape[1], a.shape[0], k, os.path.getsize(path + ".webp") // 1024), flush=True)


def lay_wide(sheet, about, path, w, h, fine, room=None):
    """The arenas' people: on two sheets (<path>.webp the farther half, <path>, its last letter q, the nearer), each clip at its own size (fine), and all of
    them smaller only if that doesn't fit. room: a room's, on one sheet, and what else is to be told of it."""
    def packed(clips, k):
        order = sorted(((i, j) for i in clips for j in range(len(sheet[i]))), key=lambda q: -sheet[q[0]][q[1]][2].shape[0] * fine[q[0]])
        x = y = tall = 0
        where = {}
        for i, j in order:
            c = sheet[i][j][2]
            cw, ch = max(2, int(c.shape[1] * k * fine[i])), max(2, int(c.shape[0] * k * fine[i]))
            if x + cw + 2 > WIDE:
                x, y, tall = 0, y + tall + 2, 0
            where[(i, j)] = (x, y, cw, ch)
            x, tall = x + cw + 2, max(tall, ch)
        return where, y + tall
    size = [sum(c[2].shape[0] * c[2].shape[1] for c in l) * fine[i] ** 2 for i, l in enumerate(sheet)]
    half = min(range(1, len(sheet) + 1), key=lambda m: max(sum(size[:m]), sum(size[m:]))) if sum(size) > 0.9 * WIDE * WIDE and room is None else len(sheet)
    k = 1.0
    while True:
        parts = [(part_, *packed(part_, k)) for part_ in (range(half), range(half, len(sheet))) if len(part_)]
        if all(tall <= WIDE for _, _, tall in parts):
            break
        k *= 0.95
    clips, sizes, kb = [], [], 0
    for n, (part_, where, tall) in enumerate(parts):
        a = np.zeros(((tall + 3) // 4 * 4, WIDE, 4), np.float32)
        b = np.zeros((a.shape[0], WIDE, 3), np.float32) + np.array((0.5, 0.5, 0.0), np.float32)
        for i in part_:
            frames = []
            for j, (px, py, c) in enumerate(sheet[i]):
                x, y, cw, ch = where[(i, j)]
                frames.append([int(v) for v in (px, py, c.shape[1], c.shape[0], x, y, cw, ch)])
                c = c if c.shape[:2] == (ch, cw) else shrink(c, cw, ch)
                a[y:y + ch, x:x + cw], b[y:y + ch, x:x + cw] = c[..., :4], c[..., 4:]
            clips.append({**about[i], **({"on": n} if n else {}), "frames": frames})
        file = (path if n == 0 else path[:-1] + "q") + ".webp"
        develop.write(file, fewer(a), 86)
        sizes.append([a.shape[1], a.shape[0]])
        kb += os.path.getsize(file) // 1024 + write_faces(file.replace(".webp", "n.webp"), b)
    if room is None and len(parts) == 1:
        for old in ("q.webp", "qn.webp"):
            if os.path.exists(path[:-1] + old):
                os.remove(path[:-1] + old)
    with open(path + ".json", "w", encoding="utf8") as f:
        json.dump({"fps": cast.FPS, "of": [w, h], "sheet": sizes[0], **({"sheet2": sizes[1]} if len(sizes) > 1 else {}), "clips": clips, **(room or {})}, f, separators=(",", ":"))
    print("  sheet: %s at %.2f, %d KB" % (sizes, k, kb), flush=True)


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
#   somebody passing:   way: where they walk, wait: how long before they come again, beat, k, how: cast.walk's
#   something driving:  drive: what (VEHICLES), way: from where to where, secs: how long that takes, wait: how long before the next, step: metres between frames
# (No height given: they stand on what's there. The cards are on the ground from -3.7 to 3.4 across: nobody goes there.)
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


def who(x, y, face, what, seed, hold=None, up=0.0, late=0, crew=None, below=0.55, z=None, **wear):
    """One of them. what: "fold fist" (a stance and a cheer) or "cook 36" (their work, and how many frames it takes). z: how high the floor is, if not what's found there."""
    a, b = what.split()
    c = {"at": (x, y) if z is None else (x, y, z), "below": below, "face": face, "seed": seed, "hold": hold or {}, **({"work": a, "n": int(b), "up": up, "late": late} if b.isdigit() else {"stance": a, "cheer": b, "up": up})}
    return {**c, **({"crew": crew, "own": wear} if crew else {"wear": wear})}


def passer(way, seed, wait, how=None, beat=1.0, k=1.0, hold=None, **wear):
    return {"way": way, "seed": seed, "wait": wait, "how": how or {}, "beat": beat, "k": k, "hold": hold or {}, "wear": wear}


PINK, CYAN, RUST, DOCK, CLOCK, COAT, CARD, RING = (("a82c7c", "7c2c8c"), ("2c7c90", "2c5ca0"), ("a85c28", "6c5c48"), ("2c4c6c", "8c3428"), ("a86c28", "6c4420"), ("3c6a90", "a83038", "6c5038"),
                                                   ("7c2028", "20242c", "a88438"), ("a83038", "2c4488", "b88428"))
ARMY = {"top": "5c6840", "legs": "3c4430", "hat": "helmet", "hat_tint": "5c6840", "hem": 0.80, "shirt": "2c3020"}
CULT = {"top": "44285c", "legs": "1c1424", "hat": "hood", "hem": 0.34, "shirt": "1c1424", "second": "8c3cb0"}
FIRE = {"top": "7c2818", "legs": "1c1210", "hat": "hood", "hem": 0.36, "shirt": "2c1410"}
WOOD = {"top": "3c5434", "legs": "2c2418", "hat": "hood", "hem": 0.40, "shirt": "5c4428"}
STAR = {"top": "2c3468", "legs": "14142c", "hem": 0.36, "shirt": "a88c58"}
LAB = {"top": "8c9c98", "legs": "24282c", "hem": 0.52, "shirt": "2c4c50"}
DUST = {"legs": "4c3c2c", "hat": "brim", "shirt": "a88c64"}
DARK = {"top": "4c4454", "legs": "24222c", "hem": 0.50, "shirt": "6c6470"}
SILK = {"legs": "1c1c28", "hem": 0.42, "shirt": "c0a878"}
LIT, READ = {"R": "lantern"}, {"L": "book"}
ARENAS = {
    "alley": [
        who(-5.05, 4.4, 46, "pockets up", 201, crew=PINK), who(-4.55, 3.3, 60, "phone hold", 202, {"R": "phone"}, crew=PINK), who(-4.60, 2.1, 70, "clap clap", 203, crew=PINK), who(-3.98, 0.95, 78, "fold fist", 204, crew=PINK),
        who(4.40, 4.7, -40, "stand up", 206, crew=CYAN), who(5.05, 3.6, -56, "fold left", 207, crew=CYAN), who(4.45, 2.5, -66, "hips left", 208, crew=CYAN), who(5.00, 1.3, -72, "cup hold", 209, {"R": "bottle"}, crew=CYAN),
        who(4.45, -2.5, 72, "hammer 24", 210, {"R": "hammer"}, top="3c4c6c", legs="2c3448", apron="3c2c20", hat="cap", hat_tint="8c3428"),
        passer([(-4.7, 8.6), (-4.2, 5.2), (-4.1, 1.0), (-4.2, -6.4)], 205, (14, 30), k=0.95, beat=1.08, top="3c3448", hem=0.52, hat="brim", hat_tint="1c1820", legs="16161c", shirt="b83440"),
    ],
    "rooftop": [
        who(-4.90, 3.0, 50, "fold fist", 221, top="1c1c24", legs="101014", hem=0.74, shirt="8c8478", tall=1.06), who(-4.45, 1.9, 64, "clap clap", 222, crew=PINK), who(-4.85, 0.8, 72, "pockets up", 223, crew=PINK), who(-4.45, -0.5, 80, "dance 24", 224, top="2c7c90", legs="1c1c28", sex=1, cut="bob", shirt="16161c"),
        who(4.35, 5.2, 70, "talk 48", 225, top="a86428", legs="24242c", hat="cap", hat_tint="2c2c34"), who(5.20, 5.1, -74, "nod 48", 226, top="4c3c6c", legs="16161c", hat="beanie", hat_tint="a83038"), who(4.55, 2.5, -56, "stand up", 227, crew=CYAN),
        who(5.05, 1.3, -66, "lean fist", 228, crew=CYAN), who(4.95, -0.1, -76, "cup drink", 229, {"R": "cup"}, crew=CYAN), who(4.65, -1.7, -86, "phone hold", 230, {"R": "phone"}, crew=CYAN),
    ],
    "base": [
        who(-4.85, 1.9, 60, "behind fist", 241, **ARMY), who(-4.50, 0.8, 70, "fold fist", 242, **{**ARMY, "top": "4c5034", "hat": "beanie", "hat_tint": "2c3428"}), who(-4.95, -0.5, 76, "stand up", 243, **{**ARMY, "top": "7c7450", "sex": 1}), who(-4.45, -3.0, 40, "crank 24", 244, {"R": "stick"}, **{**ARMY, "top": "2c3428", "hat": "cap", "hat_tint": "4c5438"}),
        who(4.75, 3.2, -48, "behind fist", 245, **ARMY), who(4.95, 2.0, -58, "stand up", 246, **{**ARMY, "top": "4c5034", "scarf": "8c7c50"}), who(4.55, 0.8, -68, "hips left", 247, **{**ARMY, "hat": "cap", "top": "6c7048"}), who(4.85, -0.5, -76, "clap clap", 248, **{**ARMY, "top": "343c30", "legs": "24282c", "hat": "beanie", "hat_tint": "7c2c24"}), who(4.55, -2.0, -80, "crouch fist", 249, **{**ARMY, "top": "6c6c48", "hat_tint": "4c5034"}),
        passer([(-4.4, 7.6), (-4.15, 4.6), (-4.0, 0.0), (-4.1, -6.4)], 250, (14, 28), k=1.0, **ARMY),
    ],
    "junkyard": [
        who(-4.45, 1.6, 66, "pockets up", 261, crew=RUST), who(-4.80, 0.5, 72, "fold fist", 262, crew=RUST), who(-4.40, -0.8, 80, "clap clap", 263, crew=RUST), who(4.45, 5.3, -96, "lean hold", 264, top="5c5448", legs="2c2a28", hem=0.55, hat="beanie", hat_tint="6c4430", scarf="7c3c28"),
        who(4.55, 3.0, -52, "stand up", 265, crew=RUST), who(4.80, 1.7, -62, "hips left", 266, crew=RUST), who(4.40, 0.5, -72, "cup drink", 267, {"R": "bottle"}, crew=RUST),
        who(5.05, -0.9, 82, "hammer 24", 268, {"R": "hammer"}, top="6c4430", legs="2c3448", apron="2c2420", hat="cap", hat_tint="a86428"), who(4.30, -2.6, -84, "crouch fist", 269, crew=RUST),
    ],
    "docks": [
        who(-4.60, 2.2, 60, "fold fist", 281, crew=DOCK), who(-4.45, 0.9, 70, "stand up", 282, crew=DOCK), who(-4.35, -0.5, 78, "clap clap", 283, crew=DOCK), who(-6.90, 0.3, -84, "fish 48", 284, {"R": "rod"}, top="4c5c54", legs="2c2c28", hat="cap", hat_tint="3c4c5c", hem=0.70),
        who(4.60, -0.3, -72, "hips left", 285, crew=DOCK), who(4.95, -1.9, -80, "cup drink", 286, {"R": "bottle"}, crew=DOCK), who(4.40, -3.2, -84, "crouch fist", 287, crew=DOCK),
        who(4.20, 0.9, -66, "pockets up", 288, top="2c4c6c", legs="1c2434", hat="cap", hat_tint="d0c8b8", hem=0.66, shirt="b0a898"),
        passer([(-4.05, 7.2), (-4.0, 4.0), (-3.95, 0.0), (-4.0, -6.4)], 289, (12, 26), how={"carry": "box"}, k=0.86, beat=1.17, top="7c4c2c", legs="2c3448", carry="box", tint="a07c50", hat="beanie", hat_tint="2c4c6c"),
    ],
    "crypt": [
        who(-4.45, 2.9, 52, "chant 48", 301, **CULT), who(-5.00, 3.9, 44, "behind bow", 302, **CULT), who(-4.70, -0.5, 72, "stand hold", 303, {"R": "torch"}, **CULT), who(-4.45, -1.7, 80, "chant 48", 304, late=20, **{**CULT, "top": "5c1c34"}),
        who(4.40, 3.6, -46, "behind bow", 305, **CULT), who(4.45, 2.3, -56, "chant 48", 306, late=10, **CULT), who(4.65, -0.6, -72, "read 48", 307, READ, **{**CULT, "top": "5c1c34"}), who(4.45, -1.8, -82, "stand hold", 308, {"R": "torch"}, **CULT),
        passer([(-4.3, 9.0), (-4.0, 5.4), (-3.95, 0.0), (-4.1, -6.4)], 309, (16, 34), k=0.72, beat=1.4, hold={"R": "lantern"}, **CULT),
    ],
    "graveyard": [
        who(-5.25, 4.5, 44, "behind bow", 321, **DARK), who(-5.10, 3.3, 54, "stand hold", 322, LIT, **{**DARK, "hat": "brim"}), who(-5.05, -0.7, 74, "fold wince", 323, **{**DARK, "top": "5c2c3c", "sex": 1, "cut": "bun", "scarf": "a8a09c"}),
        who(4.35, 4.0, -46, "phone wince", 324, {"R": "phone"}, **{**DARK, "hat": "beanie"}), who(4.55, 0.7, -68, "stand hold", 325, LIT, **{**DARK, "top": "3c4c5c"}), who(4.22, -1.35, -78, "pockets bow", 326, **{**DARK, "top": "54405c", "hat": "hood"}),
        who(4.55, -2.7, -60, "dig 24", 327, {"R": "pick"}, top="5c4c38", legs="2c2820", hat="cap", hat_tint="3c3428", shirt="6c6050"),
        passer([(-4.9, 9.0), (-4.3, 5.0), (-4.1, 0.0), (-4.2, -6.4)], 328, (14, 30), k=0.80, beat=1.25, hold=LIT, top="3c3438", legs="1c1a20", hem=0.42, hat="brim", hat_tint="2c2428", shirt="6c5c50"),
    ],
    "clocktower": [
        who(-6.35, 2.4, -128, "hammer 24", 341, {"R": "hammer"}, top="6c4420", legs="2c2420", apron="4c3420", hat="cap", hat_tint="4c3420"), who(-6.05, -0.6, 66, "lean fist", 342, crew=CLOCK), who(-5.55, -2.2, 56, "lean up", 343, crew=CLOCK), who(-4.70, -3.6, 44, "lean fist", 344, crew=CLOCK),
        who(5.95, 1.7, 84, "hammer 24", 345, {"R": "hammer"}, late=9, top="7c6040", legs="24242c", apron="3c2c20", sex=1, cut="bun"), who(6.10, -0.4, -66, "lean up", 346, crew=CLOCK), who(5.55, -2.1, -56, "lean fist", 347, crew=CLOCK), who(4.75, -3.6, -44, "fold left", 348, crew=CLOCK),
        who(6.35, 3.9, -46, "write 48", 349, READ, top="4c3420", legs="24201c", hem=0.62, hat="brim", hat_tint="2c2018"),
    ],
    "frozen": [
        who(-5.45, 5.3, 78, "lean hold", 361, crew=COAT), who(-4.95, 2.6, 56, "stand up", 362, crew=COAT), who(-4.70, 0.7, 70, "clap clap", 363, crew=COAT), who(-4.85, -1.3, 78, "fold fist", 364, crew=COAT),
        who(4.75, 1.5, -60, "stand up", 365, crew=COAT), who(5.05, 0.1, -68, "cup drink", 366, {"R": "cup"}, crew=COAT), who(4.95, -1.4, -76, "hips left", 367, crew=COAT),
        who(4.55, -3.0, -56, "dig 24", 368, {"R": "pick"}, top="8c3428", legs="2c3448", hem=0.60, scarf="d8c8a0", hat="beanie", hat_tint="2c4c6c"),
    ],
    "casino": [
        who(-4.75, 3.8, 48, "cup hold", 381, {"R": "cup"}, top="7c2028", legs="16161c", hem=0.40, sex=1, cut="bun", shirt="d0a890"), who(-4.85, 2.5, 58, "clap clap", 382, top="20242c", legs="14141a", hem=0.76, shirt="a89c90"), who(-4.55, 1.2, 68, "stand up", 383, crew=CARD),
        who(-4.70, -1.9, 82, "fold fist", 384, top="14141a", legs="101014", hem=0.76, shirt="8c8478", tall=1.06), who(-4.05, 8.1, 0, "deal 48", 385, {"L": "cards"}, top="7c2028", legs="14141a", shirt="a89c90"), who(4.35, 8.1, 0, "deal 48", 386, {"L": "cards"}, late=17, top="7c2028", legs="14141a", shirt="a89c90", sex=1, cut="bun"),
        who(5.10, 3.2, -50, "hips left", 387, crew=CARD), who(5.20, 1.9, -60, "cup drink", 388, {"R": "cup"}, crew=CARD), who(5.10, 0.5, -70, "stand up", 389, top="a88438", legs="16161c", hem=0.42, sex=1, cut="bob", shirt="c0a080"), who(5.05, -1.0, -78, "clap clap", 390, crew=CARD),
        passer([(5.2, 7.0), (4.2, 4.6), (4.05, 0.0), (4.0, -6.4)], 391, (12, 26), how={"carry": "tray"}, top="20242c", legs="14141a", hem=0.86, carry="tray", tint="7c2c30", apron="7c2028", shirt="a89c90"),
    ],
    "pit": [
        who(-4.95, 3.4, 52, "clap clap", 401, crew=RING), who(-4.65, 2.1, 62, "stand fist", 402, crew=RING), who(-4.85, 0.7, 72, "fold fist", 403, crew=RING), who(-4.55, -1.4, 78, "box 48", 404, bare=True, carry="gloves", legs="a02028", tint="a81c24"),
        who(4.95, 3.2, -52, "hips left", 405, crew=RING), who(4.70, 2.0, -62, "clap clap", 406, crew=RING), who(4.95, 0.6, -72, "stand up", 407, crew=RING), who(4.55, -1.4, -78, "box 48", 408, late=20, bare=True, carry="gloves", legs="2444a0", tint="2048b0"),
        who(-4.95, 5.2, 40, "cup drink", 409, {"R": "bottle"}, crew=RING), who(5.05, 5.1, -40, "fold left", 410, top="a89c90", legs="16161c", hat="cap", hat_tint="24242c", shirt="24242c"),
        # (behind the wire, the front row of the stands)
        who(-6.95, 6.3, 48, "clap up", 1401, crew=RING, z=0.0), who(-7.05, 4.6, 56, "stand fist", 1402, crew=COAT, z=0.0), who(-6.90, 2.9, 64, "stand up", 1403, crew=RUST, z=0.0), who(-7.10, 1.1, 74, "clap fist", 1404, crew=RING, z=0.0),
        who(-6.95, -0.7, 82, "fold up", 1405, crew=DOCK, z=0.0), who(6.95, 6.2, -48, "stand up", 1406, crew=DOCK, z=0.0), who(7.05, 4.5, -56, "clap clap", 1407, crew=RING, z=0.0), who(6.90, 2.7, -64, "fold fist", 1408, crew=CLOCK, z=0.0),
        who(7.10, 1.0, -74, "stand fist", 1409, crew=RING, z=0.0), who(6.95, -0.8, -82, "clap up", 1410, crew=COAT, z=0.0),
    ],
    "koi": [
        who(-4.62, 3.05, 56, "behind bow", 421, top="24303c", **SILK), who(-4.48, 5.95, 40, "stand clap", 422, {"R": "fan"}, top="8c2c3c", sex=1, cut="bun", **SILK),
        who(-5.15, 0.55, 74, "fish 48", 425, {"R": "rod"}, top="5c5038", hat="brim", hat_tint="a88c50", **SILK), who(-5.95, -2.4, 70, "behind bow", 426, top="2c3c5c", **SILK), who(5.35, 0.45, -70, "stand clap", 427, {"R": "fan"}, top="a83c5c", sex=1, cut="bun", **SILK), who(4.98, -2.90, -66, "read 48", 428, READ, top="3c4c34", **SILK), who(-4.92, -3.66, 48, "fold bow", 429, top="4c3c5c", hat="turban", hat_tint="a89c80", **SILK),
    ],
    "lab": [
        who(-5.30, 3.0, -70, "write 48", 441, READ, **LAB), who(-5.05, 1.4, 66, "fold wince", 442, **{**LAB, "sex": 1, "cut": "bun"}), who(-5.00, -2.9, 60, "crank 24", 443, top="4c5c3c", legs="2c3428", hat="helmet", hat_tint="b88c28", shirt="2c2c28"),
        who(4.70, 2.7, 64, "write 48", 444, READ, late=14, **LAB), who(4.55, 1.1, -64, "stand up", 445, **LAB), who(4.80, -0.4, -72, "phone wince", 446, {"R": "phone"}, **{**LAB, "sex": 1, "cut": "bob"}), who(4.45, -2.4, -80, "talk 48", 447, **LAB), who(4.30, -3.7, -140, "nod 48", 448, top="4c5c3c", legs="2c3428", hat="helmet", hat_tint="b88c28", shirt="2c2c28"),
        passer([(-4.8, 7.8), (-4.2, 5.0), (-4.05, 0.0), (-4.0, -6.4)], 449, (12, 26), how={"carry": "tray"}, beat=1.08, carry="tray", tint="4c5c5c", **LAB),
    ],
    "observatory": [
        who(-6.75, 4.7, 20, "write 48", 461, READ, **STAR), who(-6.70, 1.4, 64, "read 48", 462, READ, **{**STAR, "hat": "hood"}), who(-6.55, -0.6, 70, "fold bow", 463, **{**STAR, "sex": 1, "cut": "bun"}), who(-5.80, -2.9, 56, "lean up", 464, **STAR), who(-4.70, -4.6, 40, "stand clap", 465, **{**STAR, "top": "4c2c5c"}),
        who(7.00, 3.2, -44, "crank 24", 466, **{**STAR, "top": "5c4428"}), who(6.65, 1.2, -62, "hips left", 467, **{**STAR, "top": "4c2c5c"}), who(6.55, -0.7, -70, "clap clap", 468, **{**STAR, "hat": "hood"}), who(5.80, -2.9, -56, "lean up", 469, **{**STAR, "sex": 1, "cut": "bob"}),
    ],
    "mirror": [
        who(-4.50, 3.2, 50, "behind bow", 481, **CULT), who(-4.75, 1.8, 62, "chant 48", 482, **CULT), who(-4.40, 0.0, 74, "stand up", 483, **{**CULT, "top": "2c3468"}), who(-4.55, -2.2, 82, "read 48", 484, READ, **{**CULT, "top": "2c3468"}),
        who(4.45, 3.3, -50, "stand up", 485, **{**CULT, "top": "2c3468"}), who(4.65, 1.7, -62, "chant 48", 486, late=22, **CULT), who(4.35, 0.2, -74, "behind bow", 487, **CULT), who(4.55, -1.5, -82, "stand hold", 488, LIT, **CULT),
    ],
    "caldera": [
        who(-4.60, 2.8, 52, "stand hold", 501, {"R": "torch"}, **FIRE), who(-4.45, 1.4, 64, "chant 48", 502, **FIRE), who(-4.40, -1.5, 80, "stand up", 503, **{**FIRE, "top": "4c2418"}), who(-4.45, -0.1, 74, "fold fist", 504, **{**FIRE, "hat": None, "bare": False}),
        who(4.55, 2.6, -54, "stand hold", 505, {"R": "torch"}, **FIRE), who(4.75, 1.2, 60, "hammer 24", 506, {"R": "hammer"}, top="4c3428", legs="1c1814", apron="2c1c14", shirt="5c3c28"), who(4.45, -0.3, -72, "chant 48", 507, late=24, **FIRE), who(4.35, -1.6, -80, "stand up", 508, **FIRE),
        passer([(-4.3, 8.0), (-4.0, 5.2), (-3.95, 0.0), (-4.0, -6.4)], 509, (16, 34), k=0.78, beat=1.3, hold={"R": "torch"}, **FIRE),
    ],
    "canyon": [
        who(-4.60, 2.6, 58, "fold fist", 521, top="7c4428", hat_tint="8c6c44", **DUST), who(-4.40, 1.3, 68, "stand up", 522, top="a83c28", pattern="plaid", second="2c1c18", hat_tint="4c3828", **DUST), who(-4.45, -1.1, 80, "clap clap", 523, top="5c6c74", hat_tint="a88c5c", sex=1, **DUST),
        who(-4.50, -3.0, 44, "dig 24", 524, {"R": "pick"}, top="8c7048", hat_tint="6c5438", **DUST), who(4.80, 3.1, -50, "cup drink", 525, {"R": "bottle"}, top="3c4c5c", hat_tint="3c2c20", **DUST), who(4.95, 1.7, -60, "hips left", 526, top="6c3428", hem=0.52, hat_tint="2c2018", **DUST),
        who(4.55, 0.3, -70, "stand up", 527, top="a88444", hat_tint="8c6c44", **DUST), who(4.60, -1.4, -80, "crouch fist", 528, top="7c4428", hat_tint="4c3828", **DUST),
        passer([(5.4, 8.0), (4.3, 5.0), (4.0, 0.0), (4.0, -6.4)], 529, (14, 30), k=0.95, beat=1.1, top="4c3828", hem=0.46, legs="2c2420", hat="brim", hat_tint="2c2018", shirt="a88c64"),
    ],
    "grove": [
        who(-4.60, 3.9, 48, "stand hold", 541, LIT, **WOOD), who(-4.75, 2.5, 58, "chant 48", 542, **WOOD), who(-4.35, 0.5, 70, "clap clap", 543, **{**WOOD, "top": "5c4830"}), who(-4.45, -1.6, 80, "behind bow", 544, **WOOD),
        who(4.45, 3.4, -50, "chant 48", 545, late=20, **{**WOOD, "top": "2c4c54"}), who(4.70, 2.2, -58, "stand up", 546, **WOOD), who(4.55, 0.1, -70, "read 48", 547, READ, **{**WOOD, "top": "5c4830"}), who(4.40, -1.7, -80, "stand hold", 548, LIT, **WOOD),
        passer([(-4.6, 7.6), (-4.0, 4.6), (-3.95, 0.0), (-4.0, -6.4)], 549, (16, 34), k=0.82, beat=1.2, hold=LIT, **{**WOOD, "top": "6c4c2c"}),
    ],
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


# Who's in the rooms behind the menus, all the time (metres: across, away from the camera; the camera's 7.6 back unless a room says otherwise)
BLACK, NOTES = {"top": "1c1a22", "legs": "121218", "hem": 0.76, "shirt": "b8b0a8"}, {"L": ("cards", "7c9474", "5c7a58")}
NIGHT = ("24202c", "202830", "302028", "282c24", "2c2430")


def bold(x, y, face, what, seed, colours, **more):
    return who(x, y, face, what, seed, crew=colours, **more)


PILE = [(0.02, 0.135, 0.030), (0.100, 0.110, 0.022), (0.145, 0.030, -0.010), (0.160, -0.020, -0.090), (0.172, -0.070, -0.175), (0.170, -0.130, -0.205), (0.120, -0.180, -0.210), (0.060, -0.200, -0.208)]      # (down off it, and along the counter)
STAY = {
    "social": [
        who(-0.55, 5.72, 8, "wipe 36", 601, {"L": "cup"}, z=0.0, top="d8d0c4", legs="1c1a20", apron="2c1c1c", shirt="d8d0c4", hem=0.90, sex=1, cut="bun"),
        who(-3.48, 3.86, 172, "sipsit 40", 602, {"R": "cup"}, up=0.36, z=0.0, top="6a2c24", legs="1c1c28", hem=0.88),
        who(0.88, 3.60, 200, "talk 48", 603, z=0.0, top="2c4058", legs="16161c", hem=0.86, hat="cap", hat_tint="8c3428"), who(1.72, 3.58, 158, "nod 48", 604, z=0.0, top="4a4830", legs="24242c", hem=0.60, hat="beanie", hat_tint="24242c"),
        who(3.18, 3.22, 66, "sip 40", 605, {"R": "bottle"}, z=0.0, top="28504c", legs="1c1c24", sex=1, cut="bob", hem=0.80), who(4.12, 3.64, -112, "talk 48", 606, late=20, z=0.0, top="7c4c28", legs="1c2030", hem=0.84),
        who(5.00, 2.12, 4, "talksit 48", 607, z=0.0, top="8c2c3c", legs="16161c", sex=1, cut="bun"), who(-4.35, -0.10, 34, "cup hold", 608, {"R": "bottle"}, z=0.0, top="4c3050", legs="1c1c28", hem=0.82, hat="cap", hat_tint="1c1c24"),
    ],
    "crew": [
        who(4.05, 4.02, 132, "wrench 36", 621, {"R": "hammer"}, z=0.0, top="3c4c6c", legs="2c3448", hat="cap", hat_tint="a83038", apron="2c2420"),
        who(-0.45, 4.42, 14, "talk 48", 622, z=0.0, top="8c3428", legs="1c1c24", pattern="plaid", second="18141c", hem=0.86), who(0.92, 4.46, -12, "count 36", 623, NOTES, z=0.0, top="28504c", legs="16161c", hat="beanie", hat_tint="a86428", hem=0.88),
        who(-4.42, 1.95, 48, "warm 40", 624, z=0.0, top="4c4430", legs="24242c", hem=0.54, hat="hood", scarf="8c3428"), who(2.35, 3.95, -106, "sipsit 40", 625, {"R": "cup"}, up=0.02, late=12, z=0.0, top="6c3c7c", legs="1c1c28", sex=1, cut="bob"),
    ],
    "contraband": [
        who(-4.95, 2.30, -78, "write 48", 641, READ, z=0.0, **BLACK), who(4.95, 1.10, 74, "sort 48", 642, {"L": ("cards", "8c6cc0", "5c3c90")}, z=0.0, top="3c3448", legs="1c1c28", hat="beanie", hat_tint="24242c", hem=0.88),
        who(2.42, 4.70, -22, "behind hold", 643, z=0.0, tall=1.08, **BLACK), who(-2.55, 4.05, 26, "fold hold", 644, z=0.0, tall=1.05, **{**BLACK, "hat": "brim", "hat_tint": "14141a", "hem": 0.46}),
    ],
    "mailbox": [
        who(-2.35, 5.42, 178, "sort 48", 661, {"L": ("cards", "d8ccb0", "c8b890")}, z=0.0, top="4c5c7c", legs="2c3448", hat="cap", hat_tint="2c3c5c", hem=0.88), who(2.90, 5.44, 186, "sort 48", 662, {"L": ("cards", "d8ccb0", "b86048")}, late=22, z=0.0, top="4c5c7c", legs="2c3448", sex=1, cut="bun", hem=0.88),
        who(4.35, 3.35, 118, "write 48", 663, READ, z=0.0, top="5c4430", legs="24242c", hem=0.84, hat="cap", hat_tint="4c3420"), who(-3.05, -2.20, 6, "stamp 36", 664, {"R": ("hammer", "5c3428", 0.10, 0.07)}, z=0.0, top="6c5038", legs="24201c", shirt="d8d0c0", hem=0.86),
    ],
    "card_library": [
        who(-0.32, 4.90, 30, "readsit 48", 681, READ, z=0.0, up=0.06, top="6c5038", legs="24242c", pattern="tweed", second="a88858"), who(3.25, 5.42, -6, "sipsit 48", 682, {"R": "cup"}, z=0.0, up=0.02, top="2c5c5c", legs="1c1c28", sex=1, cut="bob"),
        who(-2.15, 5.30, 176, "sort 48", 683, {"L": "cards"}, z=0.0, top="7c2c3c", legs="1c1c24", hem=0.60),
    ],
    "profile": [
        who(2.62, 0.62, 88, "box 48", 701, z=0.0, bare=True, carry="gloves", legs="2444a0", tint="2048b0"), who(2.02, 3.55, -86, "wrap 36", 702, z=0.0, up=0.03, bare=True, legs="a02028"),
        who(-4.30, 1.70, -72, "sort 48", 703, z=0.0, top="8c8478", legs="2c3448", hem=0.90), who(-3.55, 5.05, 30, "talk 48", 704, z=0.0, top="2c4058", legs="1c1c24", hat="cap", hat_tint="a83038", hem=0.86), who(-2.85, 4.75, -58, "nod 48", 705, z=0.0, top="6a2c24", legs="16161c", sex=1, cut="bun", hem=0.90),
    ],
    "auction_house": [
        who(4.75, 7.14, 0, "gavel 60", 721, {"R": ("hammer", "9a5c3a", 0.22, 0.14)}, z=0.78, top="1c1a22", legs="121218", hem=0.72, shirt="d8d0c4", hat="brim", hat_tint="14141a"), who(6.35, 6.35, -30, "fold hold", 722, z=0.78, tall=1.08, **BLACK),
        who(-4.38, 4.27, 154, "bid 48", 723, z=0.0, up=0.04, top="7c2c5c", legs="16161c", sex=1, cut="bun"), who(-1.62, 4.28, 154, "bid 60", 724, late=25, z=0.0, up=0.04, top="2c4058", legs="1c1c24", hat="brim", hat_tint="1c1820"),
        who(-3.50, 5.50, 156, "talksit 48", 725, z=0.0, up=0.04, top="8c6428", legs="24242c"), who(-2.56, 5.52, 152, "sipsit 48", 726, {"R": "cup"}, z=0.0, up=0.04, top="3c5c44", legs="16161c", sex=1, cut="bob"), who(-0.70, 5.52, 154, "bid 48", 727, late=9, z=0.0, up=0.04, top="6c3428", legs="1c1c28", hat="cap", hat_tint="24242c"),
        *(bold(x, y, 152 + t, what, 730 + i, NIGHT, z=0.0) for i, (x, y, t, what) in enumerate(((-5.55, 8.55, 6, "fold fist"), (-4.55, 8.80, 0, "phone hold"), (-1.90, 8.70, 4, "pockets left"), (-0.55, 8.50, -8, "fold fist")))),
        *(bold(-6.52, y, 90 + t, what, 736 + i, NIGHT, z=3.12, below=0.0, hat=hat, hat_tint="14141a") for i, (y, t, what, hat) in enumerate(((0.25, 16, "lean fist", None), (1.30, 8, "phone hold", "brim"), (2.75, 10, "lean left", "beanie"), (3.95, 4, "fold fist", None), (5.05, 0, "lean up", "brim"), (6.75, -4, "lean fist", None), (8.05, -8, "pockets left", "hood")))),
    ],
    "clan_select": [
        who(-5.45, 6.45, 28, "behind hold", 741, z=0.0, tall=1.08, **BLACK), who(5.45, 6.45, -28, "behind hold", 742, z=0.0, tall=1.08, **{**BLACK, "sex": 1, "cut": "bun"}),
        who(-5.75, 2.75, -62, "stoke 36", 743, {"R": ("stick", "2c2c30", 0.55)}, z=0.0, top="3c2c24", legs="1c1a20", apron="1c1418", shirt="b8a890"), who(5.55, 1.95, 40, "warm 48", 744, z=0.0, top="4a1c34", legs="16161c", hem=0.42, sex=1, cut="bun", shirt="c0a878"),
    ],
    "shop": [
        who(-4.05, -0.25, 24, "count 36", 761, NOTES, z=0.0, top="3c5434", legs="24242c", hat="beanie", hat_tint="a83038", scarf="c88828", hem=0.62), who(3.05, 0.35, 118, "sort 48", 762, {"L": ("cards", "8c6cc0", "a83038")}, z=0.0, top="2c5ca0", legs="1c1c28", hat="hood", hem=0.86),
        who(-4.70, 5.60, 62, "phone hold", 763, {"R": "phone"}, z=0.12, top="4c2c34", legs="16161c", hat="beanie", hat_tint="8c3428", hem=0.56),
        *(bold(x, y, t, what, 765 + i, NIGHT, z=0.0, **wear) for i, (x, y, t, what, wear) in enumerate((
            (-2.75, 13.9, 62, "brolly hold", {"carry": "umbrella", "tint": "2a1018"}), (-1.75, 14.2, -58, "pockets fist", {"hat": "beanie", "hat_tint": "4c2028"}), (2.45, 16.2, 40, "brolly hold", {"carry": "umbrella", "tint": "10182a", "hem": 0.5}),
            (3.40, 16.7, -74, "fold hold", {"sex": 1, "cut": "bob", "hem": 0.5}), (0.75, 21.0, 12, "phone hold", {"hat": "hood"}), (3.35, 12.2, -52, "cup hold", {"hat": "cap", "hat_tint": "2c2c38"})))),
    ],
    "achievements": [
        who(-3.15, 2.72, 152, "wipe 36", 781, z=0.0, top="4c5c7c", legs="24242c", apron="6c5038", hem=0.88, hat="cap", hat_tint="4c3420"), who(3.02, 1.08, -54, "sipsit 48", 782, {"R": "cup"}, z=0.0, up=0.06, top="8c3428", legs="1c1c24"),
    ],
    "leaderboard": [                                                          # (two rows with their backs to us, close enough that their feet are out of the picture)
        *({**bold(x, y, 180 + t, what, 800 + i, NIGHT, z=z, below=0.0), "jump": 0.16} for i, (x, y, z, t, what) in enumerate((
            (-3.55, -3.25, -0.40, -10, "clap up"), (-2.62, -3.45, -0.38, -8, "stand fist"), (-1.72, -3.20, -0.44, -4, "phone hold"), (-0.80, -3.42, -0.42, -2, "fold up"), (0.12, -3.24, -0.48, 0, "stand clap"),
            (1.02, -3.44, -0.42, 2, "hips fist"), (1.92, -3.22, -0.42, 4, "clap clap"), (2.80, -3.42, -0.38, 8, "stand up"), (3.62, -3.20, -0.40, 10, "phone hold"),
            (-2.30, -4.22, -0.62, -8, "stand up"), (-1.36, -4.34, -0.66, -4, "pockets left"), (-0.44, -4.18, -0.74, -2, "clap fist"), (0.58, -4.30, -0.70, 2, "stand up"), (1.50, -4.20, -0.68, 5, "phone hold"), (2.36, -4.32, -0.60, 8, "clap up")))),
    ],
    "alley": [
        who(-3.18, 14.85, 68, "warm 40", 821, z=0.0, top="8c6428", legs="24242c", hem=0.50, hat="hood"), who(-2.55, 15.55, 8, "warm 40", 822, late=16, z=0.0, top="a88434", legs="1c1c24", hem=0.60, hat="beanie", hat_tint="24242c"),
        {"cat": [("sitting", {"look": 8})], "at": (-2.90, -1.42, 0.78), "face": 24, "big": 1.42},
        # (what's left of the pizza, in the gap between the menu's signs; and one on the crate, above all that)
        {"bird": [("pecking", {"n": 156, "way": ((0, 0, 0, 0), (62, 0, 0, 0), (84, -0.10, 0.03, 20), (128, -0.10, 0.03, 20), (150, 0, 0, 0)), "pecks": (10, 16, 22, 46, 52, 94, 100, 116), "looks": ((28, 0), (30, 38), (38, 38), (40, -30), (44, 0), (104, 0), (106, -44), (111, 0))})],
         "at": (1.53, -1.29, 0.0), "face": -24, "big": 1.30},
        {"bird": [("pecking", {"n": 132, "way": ((0, 0, 0, 0), (70, 0, 0, 0), (76, -0.13, -0.10, -26), (92, -0.13, -0.10, -26), (118, 0, 0, 0)), "pecks": (6, 24, 30, 36, 60, 122), "looks": ((10, 0), (12, -40), (18, 24), (22, 0), (42, 0), (44, 46), (54, 46), (57, 0), (78, 0), (80, 52), (90, 52), (93, 0)), "shoo": 69})],
         "at": (1.10, -1.52, 0.0), "face": 84, "big": 1.25, "own": {"kind": "brown"}},
        {"bird": [("perched", {"look": -14})], "at": (2.24, -2.92, 0.70), "face": -20, "big": 1.25},
        {"rat": [("nibbling", {"way": ((0, 0, 0, 0), (98, 0, 0, 0), (107, 0.19, 0.17, 128), (138, 0.19, 0.17, 128), (142, 0.19, 0.17, 300), (151, 0, 0, 360), (167, 0, 0, 360))})], "at": (1.22, -2.52, 0.0), "face": -14, "big": 1.35},
        who(-1.95, 14.35, -76, "talk 48", 823, z=0.0, top="3c3448", legs="16161c", hem=0.84, hat="cap", hat_tint="a83038"), who(2.62, 9.8, -66, "phone hold", 824, {"R": "phone"}, z=0.0, top="2c5c5c", legs="1c1c28", sex=1, cut="bob", hem=0.56),
    ],
    "pack": [                                                                 # (on the takings: its eyes on the pack, till that goes off; pack_opening.gd)
        {"cat": [("watching", {"look": -42, "up": 14}), ("fright", {"look": -42, "up": 14})], "at": (1.42, -2.60, 1.197), "face": -18, "big": 1.0, "own": {"tail": PILE, "coat": "cream", "collar": "2c5cb0", "eyes": "58b0d8"}},
    ],
    "rooftop": [
        who(1.25, 7.30, 188, "talk 48", 841, z=0.0, top="4c2c34", legs="1c1c28", hem=0.84), who(1.98, 7.34, 164, "nod 48", 842, z=0.0, top="8c4c28", legs="16161c", hem=0.56, sex=1, cut="bun"),
        who(5.38, 1.22, -44, "warm 40", 843, z=0.0, top="2c4058", legs="1c1c24", skin="5c3c2c", shirt="3c3430", hat="beanie", hat_tint="24304c", hem=0.86), who(3.52, 0.75, 52, "sip 40", 844, {"R": "bottle"}, z=0.0, top="4c2c6c", legs="16161c", skin="7c5444", sex=1, cut="bob", hem=0.88), who(-1.6, 7.25, 176, "phone hold", 845, {"R": "phone"}, z=0.0, top="3c5434", legs="24242c", hat="hood", hem=0.88),
    ],
    "yard": [],
}


def ringside():
    """Everybody round the bare patch in the yard: a ring of them, no two alike, their eyes on the middle."""
    import random
    r = random.Random(77)
    stances, cheers = ("fold", "pockets", "hips", "clap", "stand", "cup", "phone", "stand"), ("up", "fist", "left", "clap", "up", "fist")
    out, a = [], []
    for i in range(24):                                                       # (the far side, two deep, and round to both sides of us)
        t = math.pi * (-0.16 + 1.32 * i / 23)
        a.append((t, 4.40 + (i % 2) * 0.80 + r.uniform(-0.12, 0.12)))
    for i, (t, d) in enumerate(a):
        s, c = r.choice(stances), r.choice(cheers)
        out.append({**who(d * 1.10 * math.cos(t), 3.4 + d * math.sin(t), math.degrees(t) - 90 + r.uniform(-14, 14), "%s %s" % (s, "hold" if s in ("cup", "phone") else c), 860 + i, {"cup": {"R": r.choice(("cup", "bottle"))}, "phone": {"R": "phone"}}.get(s), crew=r.choice((RING, COAT, RUST, DOCK, CLOCK, PINK, CYAN)), z=0.0)})
    for i, (x, y, z, f, w) in enumerate(((-5.3, -0.7, 0, 90, "fold fist"), (5.05, -0.5, 0, -90, "hips up"), (7.15, -0.4, 3.07, -90, "lean fist"), (7.1, 1.9, 3.07, -90, "lean up"), (7.2, 3.3, 3.07, -90, "lean clap"), (7.15, 5.4, 3.07, -90, "lean fist"), (-7.2, 0.7, 0, 90, "stand up"), (-7.2, 4.8, 0, 90, "fold left"))):
        out.append(who(x, y, f, w, 890 + i, crew=RING if i % 2 else COAT, z=z))
    # Behind them: two at the fire, some by the cars and along the wall (never right in front of a headlamp: it burns them white), more on the rail and the wire
    for i, (x, y, z, f, w) in enumerate(((3.62, 10.35, 0, 0, "warm 40"), (4.42, 9.95, 0, -68, "warm 40"), (-0.65, 13.9, 0, 6, "fold up"), (0.55, 14.3, 0, -8, "clap fist"), (-4.55, 13.3, 0, 26, "hips clap"),
                                         (7.15, 2.65, 3.07, -90, "lean up"), (7.20, 6.35, 3.07, -90, "lean clap"), (7.10, 7.45, 3.07, -90, "lean fist"), (-7.2, 2.6, 0, 90, "fold up"), (-7.2, 7.2, 0, 90, "stand fist"))):
        out.append(who(x, y, f, w, 911 + i, late=17 * (i % 2), crew=r.choice((RING, COAT, RUST, DOCK, CLOCK)), z=z))
    return out


STAY["yard"] = ringside()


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


def ground(x, y, top=1.0):
    """How high what they'd stand on is there, looking down from top."""
    hit, at, _, _, _, _ = bpy.context.scene.ray_cast(bpy.context.evaluated_depsgraph_get(), Vector((x, y, top)), Vector((0, 0, -1)))
    return at.z if hit and at.z > -0.6 else 0.0


class Body:
    """Somebody in an arena: an actor, and all they do there."""

    def __init__(self, c, season):
        wear = dict(c["wear"]) if "wear" in c else {**cast.crew_of(c["seed"], c["crew"], season), **c.get("own", {})}      # (a crew's colours, but for what's this one's own)
        if season == "winter" and "wear" in c and not wear.get("bare"):
            wear.update({k: v for k, v in SNOW.items() if not (k == "hat" and wear.get("hat")) and not (k == "hem" and wear.get("apron"))})
        elif season == "halloween" and "wear" in c and c["seed"] % 3 == 0 and not wear.get("bare"):
            wear.update(hat="pumpkin", cut=None)
        self.a = cast.Actor(c["seed"], **{**wear, "hold": c.get("hold", {})})
        self.walks = "way" in c
        if self.walks:
            carry = wear.get("carry")
            steps = cast.walk(self.a, [(*q[:2], ground(q[0], q[1], 0.45)) for q in c["way"]], beat=c["beat"], k=c["k"], **{**({"carry": carry} if carry in ("umbrella", "box", "tray") else {}), **c["how"]})
            self.poses, self.steps = [p for p, _ in steps], [q for _, q in steps]
            self.q = self.steps[len(steps) // 2]
            return
        x, y, z = c["at"] if len(c["at"]) > 2 else (*c["at"], ground(*c["at"], c.get("below", 0.55)))
        self.q = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(c.get("face", 0)), 4, "Z")
        if "work" in c:
            self.poses = cast.work(c["work"], c["n"], c["seed"])
            late = c.get("late", 0)
            self.poses = self.poses[late:] + self.poses[:late]
        else:
            self.poses = cast.reel(c["stance"], c["cheer"], c["seed"], c.get("jump", 0.0 if c["cheer"] == "hold" and c["stance"] in ("fold", "behind") else 0.13))      # (a bodyguard doesn't leave the ground)
        for p in self.poses:
            p["up"] = p.get("up", 0.0) + c.get("up", 0.0)

    def show(self, on):
        self.a.o.hide_render = not on

    def index(self, n):
        self.a.o.pass_index = n

    def stand(self, i):
        self.a.stand(self.poses[i], self.steps[i] if self.walks else self.q)

    def corners(self):
        v = self.a.o.data.vertices
        return [v[j].co for j in range(0, len(v), 7)]


BEASTS = {"cat", "bird", "rat"}


class Tom:
    """A cat there (cast_cat.py), a bird (cast_bird.py) or a rat (cast_rat.py). cat, bird, rat: what it does (ACTS), one thing after the other; own: its coat, collar, tail, or what kind;
    at, face: as the people's; big: how much of one."""
    walks = False

    def __init__(self, c, season):
        if "bird" in c:
            self.a = cast_bird.Bird(**{**c.get("own", {}), **({"kind": "crow"} if season == "halloween" else {})})
        elif "rat" in c:
            self.a = cast_rat.Rat(**{**c.get("own", {}), **({"kind": "black"} if season == "halloween" else {})})
        else:
            self.a = cast_cat.Cat(**{**c.get("own", {}), **({"scarf": "a83038", "hat": "b82430"} if season == "winter" else {"coat": "black", "collar": "e07820", "eyes": "ffb020"} if season == "halloween" else {})})
        kind, by = next((k, m) for k, m in (("bird", cast_bird), ("rat", cast_rat), ("cat", cast_cat)) if k in c)
        acts = [by.ACTS[act](**how) for act, how in c[kind]]
        self.poses, self.acts = [p for act in acts for p in act], [len(act) for act in acts]
        self.q = Matrix.Translation(c["at"]) @ Matrix.Rotation(math.radians(c["face"]), 4, "Z") @ Matrix.Scale(c.get("big", 1.0), 4)

    show, index, corners = Body.show, Body.index, Body.corners

    def stand(self, i):
        self.a.stand(self.poses[i], self.q)


class Folk:
    """Everybody in an arena."""

    def __init__(self, list_, season):
        self.list = list_
        self.who = [Vehicle(VEHICLES[c["drive"]]) if "drive" in c else Tom(c, season) if BEASTS & c.keys() else Body(c, season) for c in list_]
        for i, w in enumerate(self.who):
            w.index(7 + i)
        self.stand_by(False)

    def stand_by(self, on):
        """In the picture (the still one: nothing drives through it), or out of it."""
        for c, w in zip(self.list, self.who):
            w.show(on and "drive" not in c)
            if on and "drive" not in c:
                w.stand(len(w.poses) // 2 if w.walks else 3)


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
    col, alpha = own(a_, plain, mine, near, fine)
    faces = facing(now["Normal"], mine, fine)
    rim = np.zeros_like(alpha)
    rim[inside] = 1.0
    alpha *= rim if x0 <= 0 or x1 >= w or y1 >= h or y0 <= 0 else develop.ease(develop.blur(rim, 5 * fine), 0.5, 0.95)
    ys, xs = np.nonzero(alpha > 0.03)
    if not len(ys):
        return None, plain
    ya, yb, xa, xb = max(0, ys.min() - 2), ys.max() + 3, max(0, xs.min() - 2), xs.max() + 3
    return (X0 + xa, Y0 + ya, np.concatenate([col, alpha[..., None], faces], -1)[ya:yb, xa:xb]), plain


def burning(fires, w, h):
    """Where its flames are in the picture, how tall and how far off; cut: how much of one's foot is behind what it burns in (a barrel's rim), of its height."""
    import render_arena as ra
    at, sc, flames = ra.view(None, 1.0, w, h), bpy.context.scene, []
    eye, ty, dg = sc.camera.matrix_world.translation, math.tan(sc.camera.data.angle_y / 2), bpy.context.evaluated_depsgraph_get()
    for x, y, z, tall, c in fires:
        u, v, d = at((x, y, z))
        one = {"at": [round(u, 5), round(v, 5)], "tall": round(tall * 0.75 / d / ty, 5), "far": round(d, 2), "tint": c}
        for i in range(12, -1, -1):                                            # (from halfway up it down to its foot)
            to = Vector((x, y, z + tall * i / 24)) - eye
            hit, p, *_ = sc.ray_cast(dg, eye, to.normalized())
            if hit and (p - eye).length < to.length - 0.04:
                one["cut"] = round((v - at((x, y, z + tall * (i + 1) / 24))[1]) / one["tall"], 3)
                break
        flames.append(one)
    return sorted(flames, key=lambda f: -f["far"])


def stay(name, name_, season, table, objs, look, out, w, h, fine, fires, quick=False):
    """Who's in a room all the time, and what burns there (what the game needs to draw it: fires: [x, y, height, tall, colour])."""
    import render_arena as ra
    steam = [list(q) for q in STEAM.get(name, [])]
    if not STAY.get(name) and not fires:
        with open(os.path.join(out, name_ + "_q.json"), "w", encoding="utf8") as f:
            json.dump({"fps": cast.FPS, "of": [w, h], "sheet": [1, 1], "clips": [], "steam": steam}, f, separators=(",", ":"))
        return
    folk_ = Folk(STAY.get(name, []), season)
    base = ra.shoot(name_ + "_room", w, h, 1.0, table, objs, [], 32 if quick else 96, out)
    flames = burning(fires, w, h)
    more = {**({"fires": flames} if flames else {}), **({"steam": steam} if steam else {})}
    arena(name_, folk_, None, table, base, look, out, w, h, fine, quick, more)


def arena(name, folk_, got, table, base, look, out, w, h, fine, quick=False, room=None):
    """Everybody filmed where they are, a few at a time (nobody in the way of anybody else), cut out, on one sheet (room: a room behind the menus, stay())."""
    import render_arena as ra
    r, sc, t0 = bpy.context.scene.render, bpy.context.scene, time.time()
    if room is None:
        ra.camera(table, w, h)
    bpy.context.view_layer.update()
    at = ra.view(table, ra.OVER, w, h) if room is None else ra.view(None, 1.0, w, h)
    r.use_persistent_data = True
    bpy.context.view_layer.use_pass_object_index = True
    f_ = os.path.join(out, name + "_folk.exr")
    r.filepath = f_
    r.use_border = r.use_crop_to_border = True
    sc.cycles.samples = 24 if quick else 64
    folk_.stand_by(False)
    pad, todo = 8 if quick else 20, []
    for c, w_ in zip(folk_.list, folk_.who):
        if "drive" in c or w_.walks:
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
    # Shots: those near each other but not in each other's way are filmed together, if that's less to film than one after the other (setting up
    # a shot takes as long as filming SETUP of the picture does)
    shots, SETUP = [], 0.024 * w * h
    much = lambda q: (max(b[2] for b in q) - min(b[0] for b in q)) * (max(b[3] for b in q) - min(b[1] for b in q))      # noqa: E731
    for d in sorted(todo, key=lambda d: d["box"][0]):
        a, best = d["box"], None
        for s in shots:
            q = [b["box"] for b in s]
            if all(a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1] for b in q):
                more = much(q + [a]) - much(q) - much([a])
                if more < SETUP and (best is None or more < best[0]):
                    best = (more, s)
        if best:
            best[1].append(d)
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
                    p[v] = p[v] * (1 - c_[..., 3:4]) + c_[..., :3] * c_[..., 3:4]
        for d in s:
            d["w"].show(False)
        print("  folk: %d together, %d frames, %d x %d, %.1f s" % (len(s), n, x1 - x0, y1 - y0, time.time() - t0), flush=True)
    # Who walks by
    for c, w_ in zip(folk_.list, folk_.who):
        if "drive" in c or not w_.walks:
            continue
        w_.show(True)
        d = {"c": c, "w": w_, "cuts": [], "at": tuple(w_.q.translation), "far": 0.0}
        fars = []
        for i in range(len(w_.poses)) if not quick else range(4, len(w_.poses), 14):
            w_.stand(i)
            bx = box_of(at, w_.corners(), w, h, pad)
            if not bx:
                continue
            shot = render(f_, *bx[:4], w, h)
            cut, _ = cutout(base, None, shot, bx[:2], bx, w_.a.o.pass_index, look, w, h, fine)
            if cut:
                d["cuts"].append(cut)
                x, y, z = w_.steps[i].translation
                fars.append(at((x, y, z + 1.1))[2])
                if quick:
                    px, py, c_ = cut
                    v = np.s_[py:py + c_.shape[0], px:px + c_.shape[1]]
                    look_at[0][v] = look_at[0][v] * (1 - c_[..., 3:4]) + c_[..., :3] * c_[..., 3:4]
        w_.show(False)
        if fars:
            d["far"], d["fars"] = sum(fars) / len(fars), fars
            todo.append(d)
        print("  walk: %d frames, %.1f s" % (len(d["cuts"]), time.time() - t0), flush=True)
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
                        look_at[1][v] = look_at[1][v] * (1 - c_[..., 3:4]) + c_[..., :3] * c_[..., 3:4]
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
        elif "way" in c:
            e.update(kind="walk", wait=list(c["wait"]), fars=[round(v, 2) for v in d["fars"]])
        elif "work" in c or BEASTS & c.keys():
            e.update(kind="round", **({"acts": d["w"].acts} if len(getattr(d["w"], "acts", ())) > 1 else {}))
        else:
            e.update(kind="reel", calm=cast.CALM)
        # (a frame nobody's to be seen in is the one before it)
        last = next(q for q in d["cuts"] if q)
        d["cuts"] = [last := (q or last) for q in d["cuts"]]
        sheet.append(d["cuts"])
        about.append(e)
    if room is None:
        lay_wide(sheet, about, os.path.join(out, name + "_p"), w, h, [FINE.get(e["kind"], 0.9) for e in about])
    else:
        lay_wide(sheet, about, os.path.join(out, name + "_q"), w, h, [0.85] * len(about), room)
    print("  folk done in %.1f s" % (time.time() - t0), flush=True)
