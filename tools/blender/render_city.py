# Films Story Mode's city (make_city.py): from out over the water, and from over each clan's own district. The game fades from one to the
# next and puts each district's lights out by itself (godot/scripts/ui/city_view.gd, shaders/city.gdshader).
#   blender --background --factory-startup --python tools/blender/render_city.py -- <folder> <size: 1> <full|look|movers|moverslook|ways> [view ...]
# A view's files (assets/city): city_<view>.webp with every light on, _d.webp with none, _w.webp whose light it is, _z.png how far off
# things are, what's water and which window is which; and story_city.json (godot/data): the districts, and where they are
# in each, where the camera stands (for everything that goes about: city_traffic.py; movers: those, filmed by themselves; ways: only where they go) and
# the chimneys (for the smoke). _s.png is what stirs in it (sways.py), _p.webp the big wheel going round, frame by frame.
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
import develop                              # noqa: E402
import clips                                # noqa: E402
import film                                 # noqa: E402
import city_traffic                         # noqa: E402
import make_city as mc                      # noqa: E402
import sways                                # noqa: E402
import render_arena as ra                   # noqa: E402

W, H = 4608, 2160                            # (wider than a screen: the game slides it across)
SEA = -1.6
RIM = mc.RIM
MOON = Vector((-0.1256, 0.9902, 0.0490)).normalized()   # (low over the far shore in the view of the whole city, clear of the title)
TURN = 0.22                                  # a district's seen from a little to one side
LOOK = {"town": True, "coarse": 7.0, "rust": 0.35, "glow": 1.1, "lit": 1.5, "hot": 4.0, "sky": 1.0, "exposure": 1.45, "wet": 0.55, "rich": 1.16, "white": (0.97, 0.98, 1.08), "clear_to": 170.0, "thick": 0.0011,
        "haze": (0.066, 0.038, 0.125), "air": (0.42, 420.0, 1100.0), "pen": 150.0, "far": 2500.0, "fold": 0.22, "edge": 0.16, "ground": {"stains": [(0.12, 0.56, None, 0.35)]}}

city_traffic.LOOK = LOOK
TURNS = 24                                   # the big wheel's frames, from one cabin to the next


def sky(stars=1.0):
    """The night over the harbour: the town's glow along the horizon, cloud lit from under it, stars, the moon."""
    w = bpy.context.scene.world = bpy.data.worlds.new("w")
    w.use_nodes = True
    s = film.Nodes(w.node_tree)
    s.n.clear()
    d = s.new("TexCoord").outputs["Generated"]
    x, y, z = s.split(d)[:3]
    low = s.math("POWER", s.sat(s.inv(s.math("ABSOLUTE", z))), 7.0)
    c = s.mix(low, (0.0035, 0.0045, 0.018), (0.105, 0.050, 0.170))
    flat = s.join(s.math("DIVIDE", x, s.add(s.math("ABSOLUTE", z), 0.12)), s.math("DIVIDE", y, s.add(s.math("ABSOLUTE", z), 0.12)), 0.0)
    puff = s.mul(s.step(s.noise(flat, 0.55, 9, 0.62, 0.4), 0.48, 0.74), s.step(z, 0.0, 0.07))
    c = s.mix(s.mul(puff, 0.85), c, s.vec("ADD", s.vec("SCALE", (0.16, 0.075, 0.20), s.math("POWER", s.sat(s.inv(z)), 3.0)), (0.012, 0.012, 0.034)))
    seen = s.new("LightPath").outputs["Is Camera Ray"]
    c = s.vec("SCALE", c, s.add(1.0, s.mul(seen, -0.60)))                # (the sky itself is darker than what it gives the town)
    dot = s.step(s.cells(d, 70.0), 0.085, 0.03)
    who = s.new("TexWhiteNoise", noise_dimensions="3D")
    s.put(who.inputs[0], s.vec("FLOOR", s.vec("SCALE", d, 60.0)))
    c = s.vec("ADD", c, s.vec("SCALE", (0.75, 0.85, 1.0), s.mul(s.mul(dot, s.mul(who.outputs[0], stars)), s.mul(s.inv(puff), s.step(z, 0.02, 0.2)))))
    off = s.math("ARCCOSINE", s.math("MINIMUM", s.vec("DOT_PRODUCT", s.vec("NORMALIZE", d), MOON, 1), 0.999999))
    face = s.mul(s.step(off, 0.0335, 0.0325), s.add(0.42, s.mul(s.step(s.noise(d, 46.0, 7, 0.62), 0.38, 0.62), 0.62)))
    c = s.mix(s.step(off, 0.0335, 0.0325), c, (0.0, 0.0, 0.0))
    c = s.vec("ADD", c, s.vec("SCALE", (0.92, 0.95, 1.0), s.mul(face, s.mix(seen, (1.1,) * 3, (0.95,) * 3))))
    c = s.vec("ADD", c, s.vec("SCALE", (0.42, 0.34, 1.0), s.mul(s.math("POWER", s.step(off, 0.46, 0.0), 3.0), 0.16)))
    b = s.new("Background")
    s.put(b.inputs[0], c)
    b.inputs[1].default_value = 1.0
    s.t.links.new(b.outputs[0], s.new("OutputWorld").inputs[0])


def sea(m, tint=(0.006, 0.018, 0.028)):
    m.use_nodes = True
    s = film.Nodes(m.node_tree)
    s.n.clear()
    at = s.new("NewGeometry").outputs["Position"]
    b, f = s.new("BsdfPrincipled"), s.new("Bump")
    f.inputs["Strength"].default_value, f.inputs["Distance"].default_value = 0.55, 0.5
    x, y, _ = s.split(at)[:3]
    s.put(f.inputs["Height"], s.add(s.noise(s.join(x, s.mul(y, 1.7), 0.0), 0.10, 7, 0.62, 0.8), s.mul(s.noise(at, 0.5, 5, 0.6), 0.35)))
    q, lines = s.join(s.mul(x, 0.10), s.mul(y, 0.10), 0.0), None         # (a line of light along the top of the waves, foam where they come ashore)
    for k, wide, seen in ((1.0, 0.026, 0.7), (2.6, 0.034, 0.45)):
        l = s.mul(s.step(s.math("ABSOLUTE", s.sub(s.noise(q, k, 3, 0.45, 1.4), 0.52)), wide, wide * 0.2), s.step(s.noise(q, k * 0.6 + 0.3, 4), 0.46, 0.62))
        lines = s.mul(l, seen) if lines is None else s.math("MAXIMUM", lines, s.mul(l, seen))
    out = s.math("SQRT", s.add(s.mul(x, x), s.mul(y, y)))
    foam = s.mul(s.step(s.add(out, s.mul(s.noise(at, 0.22, 5, 0.6), 9.0)), RIM + 9.0, RIM + 3.5), s.mul(s.step(out, RIM - 2.0, RIM + 0.5), s.step(s.noise(at, 0.7, 6, 0.7), 0.42, 0.58)))
    lines = s.math("MAXIMUM", s.mul(lines, s.step(out, 420.0, 180.0)), s.mul(foam, 0.9))
    s.put(b.inputs["Base Color"], s.mix(lines, tint, (0.10, 0.17, 0.22)))
    b.inputs["Roughness"].default_value, b.inputs["IOR"].default_value = 0.06, 1.33
    s.put(b.inputs["Normal"], f.outputs[0])
    film.tell(s, "wet", 1.0)
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])


def hills(m):
    """The mainland's ground: plain and dark (anything with a sheen catches the moon this far off)."""
    m.use_nodes = True
    s = film.Nodes(m.node_tree)
    s.n.clear()
    b = s.new("BsdfDiffuse")
    s.put(b.inputs["Color"], s.mix(s.noise(s.new("NewGeometry").outputs["Position"], 0.03, 5, 0.6), (0.004, 0.005, 0.010), (0.013, 0.014, 0.024)))
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])


def build():
    """Everything, each district's with its own lights. -> its objects, the districts' middles, where smoke rises, what the game draws of it"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    places = [(mc.town, "town", Matrix.Identity(4))] + [(getattr(mc, n), n, mc.RZ(-mc.TAU * i / 6) @ mc.T(0, mc.MIDDLE, 0)) for i, n in enumerate(mc.ORDER)]
    every, mids, had, smokes, live = [], {}, set(), [], {"beams": [], "rings": []}
    for k, (fn, name, place) in enumerate(places):
        d = mc.District(name, place, 100 + k)
        d.fine = 9999.0
        fn(d)
        mc.life(d)
        objs = d.objects()[0]
        for o in objs:
            m = o.data.materials[0]
            if m.name.startswith("Front"):                          # (a few of its windows have the district's colour)
                own = bpy.data.materials.get(m.name + "|" + name) or m.copy()
                own.name = m.name + "|" + name
                o.data.materials[0] = own
            o.lightgroup = name
        for o in bpy.data.objects:
            if o.type == "LIGHT" and o.name not in had:
                had.add(o.name)
                o.lightgroup = name
        every += objs
        mids[name] = place.translation.copy()
        smokes += [(place @ Vector((x, y, z)), size, name) for x, y, z, size in d.smokes]
        for b in d.beams:
            live["beams"].append({**b, "at": [round(c, 2) for c in place @ Vector(b["at"])], "clan": name})
        for b in d.rings:
            q = place @ b["at"]
            live["rings"].append({"at": [round(c, 2) for c in q.translation], "x": [round(c, 3) for c in q.col[0][:3]], "y": [round(c, 3) for c in q.col[1][:3]], "r": b["r"], "tint": b["tint"], "clan": name})
        for o in objs:
            if o.get("tag") == "disc":
                q = o.matrix_world @ mc.T(0, 0, 0.15)
                live["disc"] = {"at": [round(c, 2) for c in q.translation], "x": [round(c, 4) for c in q.col[0][:3]], "y": [round(c, 4) for c in q.col[1][:3]], "r": 5.72, "clan": name}
            elif o.get("tag", "").startswith(("wheel", "cabin")):
                o["home"] = [c for row in place for c in row]
            elif name == "pirates" and o.data.materials[0].name == "S|canvas|b0a890":         # (the ships' sails fill)
                n = len(o.data.vertices)
                o.data.attributes.new("sway", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.tile(np.array([0.24, 2.0, 0.3], np.float32), n))
    far = mc.District("town", Matrix.Identity(4), 9)
    far.name, far.fine = "far", 9999.0
    mc.shore(far)
    every += far.objects()[0]
    me = bpy.data.meshes.new("Sea")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=2600.0)
    bm.to_mesh(me)
    me.materials.append(bpy.data.materials.new("Sea"))
    o = ra.put("Sea", me)
    o.location.z = SEA
    every.append(o)
    return every, mids, smokes, live


def dress(lit):
    """Every material by its name; lit: with the power on."""
    look = dict(LOOK) if lit else {**LOOK, "glow": 0.0, "lit": 0.0}
    for m in bpy.data.materials:
        p = m.name.split("|")
        if p[0] in ("S", "Glow", "Water", "Glass", "Paint", "Shatter", "Window"):
            film.make(m, look)
        elif p[0] == "Pic":
            film.printed(m, p[1], float(p[2]) if lit else 0.0, p[3], look)
        elif p[0] == "Front":
            film.make(m, {**look, "colour": mc.NEON.get(p[4] if len(p) > 4 else "town", mc.NEON["town"])[0]})
        elif p[0] == "Sea":
            sea(m)
        elif p[0] == "Hills":
            hills(m)
    for o in bpy.data.objects:
        if o.type == "LIGHT" and o.data.type == "POINT":
            o.hide_render = not lit


def wheel(turned):
    """The big wheel, turned this far."""
    for o in bpy.data.objects:
        tag = o.get("tag", "")
        if tag.startswith(("wheel", "cabin")):
            home = Matrix([o["home"][i:i + 4] for i in (0, 4, 8, 12)]) @ mc.T(*mc.WHEEL[0])
            o.matrix_world = home @ (mc.WHEEL[1] @ mc.RZ(turned) if tag == "wheel" else mc.cabin_at(int(tag.split()[1]), turned))


def turning(name, table, base, out, k, quick):
    """The big wheel's corner of a view, filmed as it goes round from one cabin to the next: city_<view>_p.webp. -> what the game needs to show it, or nothing."""
    w, h = int(W * k), int(H * k)
    r, at = bpy.context.scene.render, ra.view(table, 1.0, w, h)
    home = next(Matrix([o["home"][i:i + 4] for i in (0, 4, 8, 12)]) for o in bpy.data.objects if o.get("tag") == "wheel") @ mc.T(*mc.WHEEL[0]) @ mc.WHEEL[1]
    rim = [home @ Vector((q * math.cos(math.tau * i / 48), q * math.sin(math.tau * i / 48), z)) for i in range(48) for q, z in ((13.9, -1.4), (13.9, 1.4), (12.5, 0.0))]
    p = [at(v) for v in rim]
    if min(q[2] for q in p) < 20:
        return None
    seen = [0 < u < 1 and 0 < v < 1 and base["Depth"][int(v * h), int(u * w)] > d - 4.0 for u, v, d in p]
    x0, x1 = max(0, int(min(q[0] for q in p) * w) - 12), min(w, int(max(q[0] for q in p) * w) + 12)
    y0, y1 = max(0, int(min(q[1] for q in p) * h) - 12), min(h, int(max(q[1] for q in p) * h) + 12)
    print("  wheel: %d%% of it seen, %d x %d" % (100 * sum(seen) / len(seen), x1 - x0, y1 - y0), flush=True)
    if sum(seen) < 0.12 * len(seen) or x1 - x0 < 30 * k or y1 - y0 < 40 * k:
        return None
    n = 4 if quick else TURNS
    small = min(1.0, math.sqrt(10.5e6 / (n * (x1 - x0) * (y1 - y0))))
    cw, ch = int((x1 - x0) * small), int((y1 - y0) * small)
    cols = max(1, min(n, 4096 // cw))
    a = np.zeros((((n + cols - 1) // cols * ch + 3) // 4 * 4, (cols * cw + 3) // 4 * 4, 3), np.float32)
    m, fine = 90, 0.95 * H * k / 2160
    X0, Y0, X1, Y1 = max(0, x0 - m), max(0, y0 - m), min(w, x1 + m), min(h, y1 + m)
    was = {q: v[Y0:Y1, X0:X1] if isinstance(v, np.ndarray) and v.shape[:2] == (h, w) else v for q, v in base.items()}
    f_ = os.path.join(out, "wheel_%s.exr" % name)
    r.use_border = r.use_crop_to_border = r.use_persistent_data = True
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = (x0 + 0.01) / w, (x1 + 0.01) / w, 1 - (y1 - 0.01) / h, 1 - (y0 - 0.01) / h
    r.filepath = f_
    for i in range(n):
        wheel(math.tau / 16 * i / n)
        bpy.context.view_layer.update()
        bpy.ops.render.render(write_still=True)
        got = develop.read(f_)
        assert got["Depth"].shape == (y1 - y0, x1 - x0), got["Depth"].shape
        now = {q: v.copy() if isinstance(v, np.ndarray) else v for q, v in was.items()}
        for q, v in now.items():
            if isinstance(v, np.ndarray) and q in got:
                v[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0] = got[q]
        now["Part"] = (X0, Y0, w, h)
        c = paint(now, fine)[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0]
        y, x = i // cols * ch, i % cols * cw
        a[y:y + ch, x:x + cw] = clips.shrink(c, cw, ch) if small < 1.0 else c
    wheel(0.0)
    os.remove(f_)
    r.use_border = r.use_crop_to_border = False
    develop.write(os.path.join(out, "city_%s_p.webp" % name), a, 88)
    print("  wheel: %d frames of %d x %d, %d KB" % (n, cw, ch, os.path.getsize(os.path.join(out, "city_%s_p.webp" % name)) // 1024), flush=True)
    return {"box": [round(x0 / w, 5), round(y0 / h, 5), round(x1 / w, 5), round(y1 / h, 5)], "cells": [cols, n], "cell": [round(cw / a.shape[1], 6), round(ch / a.shape[0], 6)],
            "sheet": [a.shape[1], a.shape[0]]}


def views(mids):
    """Where the camera stands for each: Godot's axes, as render_arena.py's tables have them."""
    g = lambda p: (p[0], p[2], -p[1])                                    # noqa: E731
    out = {}
    a = math.radians(-62)                                               # (between two districts, the bridge going off to one side)
    out["far"] = {"eye": g((math.cos(a) * 262, math.sin(a) * 262, 92)), "look": g((0, 0, 19)), "fov": 42.0, "end": 3000}
    for n, m in mids.items():
        if n == "town":
            continue
        way = Vector((m.x, m.y, 0)).normalized()
        off = Matrix.Rotation(TURN, 4, "Z") @ way
        out[n] = {"eye": g(off * 196 + Vector((0, 0, 50))), "look": g(way * 74 + Vector((0, 0, 19))), "fov": 40.0, "end": 3000}
    return out


def paint(a, fine):
    """The picture as the comic has it. (Nothing stands near the sky, so there are no nooks in it to darken.)"""
    for n in ("Ambient Occlusion", "AO"):
        if n in a:
            nook = a[n] = np.array(a[n])
            nook[a["Depth"] > 5000.0] = 1.0
    return develop.develop(a, LOOK, fine)


def panes(who, k):
    """Which window is which, each one's number reaching a little over its frame, so the light round a dark window goes out with it."""
    who = np.where(who > 0.07, who, 0.0)
    near = [np.roll(who, s, x) for s, x in ((1, 0), (-1, 0), (1, 1), (-1, 1))]
    got = np.where(np.max(np.abs(np.stack(near) - who), 0) < 0.004, who, 0.0)       # (not the edges: half a window, half what's by it)
    for _ in range(max(2, int(round(7 * k)))):
        step = np.maximum.reduce([np.roll(got, s, x) for s, x in ((1, 0), (-1, 0), (1, 1), (-1, 1))])
        got = np.where(got > 0, got, step)
    return got


def shoot(name, table, every, groups, smokes, live, out, k, only):
    """The view with the power on, and what the game needs to know about it."""
    w, h = int(W * k), int(H * k)
    fine = 0.95 * H * k / 2160
    pic = lambda n: os.path.join(out, "city_%s%s" % (name, n))           # noqa: E731
    a = ra.shoot(name, w, h, 1.0, table, every, [], 40 if only == "look" else 110, out)
    if only == "look":
        develop.write(pic("_look.webp"), paint(a, max(fine, 0.6)), 92)
    else:
        develop.write(pic(".webp"), paint(a, fine), 90)
    at, small = ra.view(table, 1.0, w, h), max(1, int(8 * k))
    spots = {n: [round(c, 4) for c in at((p.x, p.y, 30.0))[:2]] for n, p in groups.items() if n != "town"}
    share = [develop.lum(develop.blur(a["Combined_" + n], 7 * k))[::small, ::small] for n in groups]
    total = np.maximum(sum(share), 1e-5)
    six = [np.clip(v / total, 0, 1) for n, v in zip(groups, share) if n != "town"]
    who = np.stack(six[:3], -1), np.stack(six[3:6], -1)
    near = lambda d: round(1 - float(np.clip(math.log(max(d, 60.0) / 60.0) / math.log(15.0), 0, 1)), 3)                       # noqa: E731  (as the marks have it)
    seen = lambda p, slack: (lambda u, v, d: 0.0 < u < 1.0 and 0.0 < v < 1.0 and d > 0 and a["Depth"][int(v * h), int(u * w)] > d - slack)(*at(p))      # noqa: E731
    eye = bpy.context.scene.camera.matrix_world
    cam = {"eye": [round(c, 3) for c in eye.translation], "x": [round(c, 5) for c in eye.col[0][:3]], "y": [round(c, 5) for c in eye.col[1][:3]], "tan": round(math.tan(math.radians(table["fov"]) / 2), 5)}
    disc = live["disc"]                                                  # (the roulette over the door: the game turns it where all of it can be seen)
    edge = [Vector(disc["at"]) + (Vector(disc["x"]) * math.cos(t) + Vector(disc["y"]) * math.sin(t)) * disc["r"] * q for t in (math.tau * i / 40 for i in range(40)) for q in (0.35, 0.7, 0.97)]
    whole = (Vector(disc["at"]) - eye.translation).dot(Vector(disc["x"]).cross(Vector(disc["y"]))) < 0 and all(seen(p, 1.5) for p in edge)
    puffs = [[round(at(p)[0], 4), round(at(p)[1], 4), near(at(p)[2]), round(size * h / at(p)[2] / math.tan(math.radians(table["fov"]) / 2) / 2 / h, 5), n]
             for p, size, n in smokes if seen(p + Vector((0, 0, 1.0)), 6.0)]
    far = np.clip(np.log(np.clip(a["Depth"], 60.0, 900.0) / 60.0) / math.log(15.0), 0, 1)
    marks = np.stack([far, np.clip(a["wet"], 0, 1), np.clip(panes(a["who"], k), 0, 1)], -1)
    if only != "look":
        develop.write(pic("_w.webp"), np.concatenate(who, 0), 92)
        small = marks[1::3, 1::3].copy()
        edge = np.pad(small[..., 0], 1, mode="edge")                     # (near things a pixel wider: their ink goes with them when the view slides)
        small[..., 0] = np.minimum.reduce([edge[y:y + small.shape[0], x:x + small.shape[1]] for y in range(3) for x in range(3)])
        develop.write(pic("_z.png"), small)
    got = {"spots": spots, "cam": cam, "disc": whole, "smoke": puffs}
    turn = turning(name, table, a, out, k, only == "look")
    if turn:
        got["wheel"] = turn
    return got


def dark(name, table, every, out, k, only):
    """The same view with the power off, half the size."""
    a = ra.shoot(name + "_dark", int(W * k) // 2, int(H * k) // 2, 1.0, table, every, [], 40 if only == "look" else 80, out)
    develop.write(os.path.join(out, "city_%s%s" % (name, "_d_look.webp" if only == "look" else "_d.webp")), paint(a, max(0.95 * H * k / 4320, 0.45)), 86)


def stage(mids=()):
    """The night, the moon, and what's asked of the camera."""
    sky()
    d = bpy.data.lights.new("moon", "SUN")
    d.energy, d.color, d.angle = 1.7, (0.42, 0.56, 1.0), 0.02
    o = ra.put("moon", d)
    o.matrix_world = Vector((0.55, 0.62, 0.52)).to_track_quat("Z", "Y").to_matrix().to_4x4()
    v = bpy.context.view_layer
    v.use_pass_z = v.use_pass_normal = v.use_pass_emit = v.use_pass_ambient_occlusion = True
    for n in mids:
        v.lightgroups.add(name=n)
    for n in ("wet", "hot", "who"):
        a = v.aovs.add()
        a.name, a.type = n, "VALUE"
    ra.cycles(256)


def main(out, k, only, names):
    t0 = time.time()
    ra.ASIDE, ra.OVER, ra.W, ra.H, ra.SHAPE = 0.0, 1.0, W, H, W / H
    f = os.path.join(out, "story_city.json")
    if only == "ways":                                                    # (where they all go, and nothing filmed)
        seen = json.load(open(f))
        seen["ways"], seen["gulls"] = city_traffic.ways(), city_traffic.gulls()
        json.dump(seen, open(f, "w"), separators=(",", ":"))
        return
    if only.startswith("movers"):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        stage()
        got = city_traffic.movers(out, only == "moverslook", lambda: dress(True))
        seen = json.load(open(f)) if os.path.exists(f) else {}
        seen["movers"] = got
        json.dump(seen, open(f, "w"), separators=(",", ":"))
        return
    every, mids, smokes, live = build()
    print("city: built in %.1f s, %d faces" % (time.time() - t0, sum(len(o.data.polygons) for o in every)), flush=True)
    stage(mids)
    for o in bpy.data.objects:
        if o.type == "LIGHT" and o.data.type == "POINT":
            o.visible_glossy = o.visible_camera = o.data.shadow_soft_size < 0.12
    ra.camera(views(mids)["far"], W, H, 1.0)
    seen = {"districts": [n for n in mids if n != "town"], "views": {}}
    if os.path.exists(f):
        seen = json.load(open(f))
    seen.update({**live, "ways": city_traffic.ways(), "gulls": city_traffic.gulls()})
    wanted = {n: table for n, table in views(mids).items() if not names or n in names}
    for lit in (True, False):                                             # (all of them lit, then all of them dark: the materials take far longer to make than a view to film)
        t = time.time()
        dress(lit)
        print("power %s: %.1f s" % ("on" if lit else "off", time.time() - t), flush=True)
        for n, table in wanted.items():
            t = time.time()
            if lit:
                seen["views"][n] = shoot(n, table, every, mids, smokes, live, out, k, only)
                json.dump(seen, open(f, "w"), separators=(",", ":"))
            else:
                dark(n, table, every, out, k, only)
            print("%s: done in %.1f s" % (n, time.time() - t), flush=True)
    sways.film()                                                          # (last: it takes the paint off everything)
    for n, table in wanted.items():
        a = ra.shoot(n + "_s", int(W * k) // 3, int(H * k) // 3, 1.0, table, every, [], 1, out)
        develop.write(os.path.join(out, "city_%s_s.png" % n), sways.chart(a["Combined"], a["Depth"], 2 * a["Eye"][3], 3))


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    main(args[0], float(args[1]), args[2], args[3:])
