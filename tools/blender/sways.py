# What moves by itself in a filmed place: people breathe and shift their weight, cloth fills and falls, leaves stir, lamps swing on their cords. The
# makers of those things (set_dress.py cloth, figure; set_rim.py bush; render_rooms.py crowd...) say so here as they make them: every corner gets how far
# it goes (metres), which kind it is and its own beat. render_arena.py / render_rooms.py "sway" film that as a map (assets/film/<place>_s.png: how far,
# which kind, whose beat), and the game moves the picture by it (sway.gdshaderinc). Nothing in the picture itself changes.
import functools
import math

import bpy
import numpy as np

KINDS = {"person": 1, "cloth": 2, "plant": 3, "hang": 4}
MOST = 0.010              # the map's brightest: this much of the picture's height (sway.gdshaderinc's too)
SEEN_THROUGH = ("Glass", "Pane", "Beam", "Shine")


def mark(s):
    return s.bm, {k: len(b.verts) for k, b in s.bm.items()}


def done(s, was, kind, much, beat=None):
    """Everything made since the mark moves as one. much: how far, metres: people's heads, cloth's hems, leaves' tops, what hangs' lowest."""
    if s.bm is not was[0]:
        return
    new = []
    for k, b in s.bm.items():
        n = was[1].get(k, 0)
        if len(b.verts) > n:
            lay = b.verts.layers.float_vector.get("sway") or b.verts.layers.float_vector.new("sway")
            b.verts.ensure_lookup_table()
            new += [(b.verts[i], lay) for i in range(n, len(b.verts)) if b.verts[i][lay][1] < 0.5]
    if not new:
        return
    co = np.array([v.co for v, _ in new], np.float32)
    lo, hi = co.min(0), co.max(0)
    up = (co[:, 2] - lo[2]) / max(hi[2] - lo[2], 1e-3)
    at = 1.0 - up if kind in ("cloth", "hang") else up
    far = much * at ** {"person": 1.4, "cloth": 0.8, "plant": 1.2, "hang": 1.0}[kind]
    if beat is None:
        beat = math.modf(abs(float(lo[0]) * 3.17 + float(lo[1]) * 1.93 + float(hi[2]) * 0.71))[0]
    for (v, lay), f in zip(new, far):
        v[lay] = (float(f), KINDS[kind], beat)


def goes(kind, much, only=None):
    """The maker of something that moves (its first argument the set). only(args, kwargs): does it, this time?"""
    def of(f):
        @functools.wraps(f)
        def made(s, *a, **k):
            was = mark(s)
            out = f(s, *a, **k)
            if only is None or only(a, k):
                done(s, was, kind, much)
            return out
        return made
    return of


def airy(f):
    """The maker of something hung in the open with more air in it than thing (its first argument the set): a string of lights, a garland, washing,
    a fir. A room is filmed once more without them ("bare", render_rooms.py), for what's behind them."""
    @functools.wraps(f)
    def made(s, *a, **k):
        was = mark(s)
        out = f(s, *a, **k)
        if s.bm is was[0]:
            for key, b in s.bm.items():
                n = was[1].get(key, 0)
                if len(b.verts) > n:
                    lay = b.verts.layers.int.get("airy") or b.verts.layers.int.new("airy")
                    b.verts.ensure_lookup_table()
                    for i in range(n, len(b.verts)):
                        b.verts[i][lay] = 1
        return out
    return made


def bared(bms):
    """All of those taken away."""
    import bmesh
    for b in bms:
        lay = b.verts.layers.int.get("airy")
        if lay:
            bmesh.ops.delete(b, geom=[v for v in b.verts if v[lay]], context="VERTS")


def stain(m):
    """A set's material as the map has it: how far each corner goes, and nothing else."""
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    out = t.nodes.new("ShaderNodeOutputMaterial")
    if m.name.split("|")[0] in SEEN_THROUGH:
        t.links.new(t.nodes.new("ShaderNodeBsdfTransparent").outputs[0], out.inputs[0])
        return
    a, e = t.nodes.new("ShaderNodeAttribute"), t.nodes.new("ShaderNodeEmission")
    a.attribute_name = "sway"
    t.links.new(a.outputs["Vector"], e.inputs[0])
    t.links.new(e.outputs[0], out.inputs[0])


def film(samples=1):
    """The camera set to take the map: no light, no blur, one look at each point."""
    sc = bpy.context.scene
    for m in bpy.data.materials:
        stain(m)
    for o in bpy.data.objects:
        if o.type == "LIGHT":
            o.hide_render = True
    w = sc.world or bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    for n in w.node_tree.nodes:
        if n.type == "BACKGROUND":
            n.inputs[1].default_value = 0.0
    sc.cycles.use_denoising = sc.cycles.use_adaptive_sampling = False
    sc.cycles.pixel_filter_type = "BOX"
    sc.cycles.filter_width = 0.01
    sc.cycles.max_bounces = 0
    sc.cycles.transparent_max_bounces = 12


def chart(shot, depth, tall, reach=7):
    """The map, from its film (rgb: metres, kind, beat) and how far off everything is. tall: what the picture's height is at 1 m, metres."""
    far = np.clip(shot[..., 0] / np.maximum(depth, 0.3) / tall / MOST, 0, 1)
    kind, beat = np.round(shot[..., 1]), np.mod(shot[..., 2], 1.0)
    far = np.where(kind > 0.5, far, 0.0)
    far, kind, beat, depth = (np.pad(a, reach + 1, "edge") for a in (far, kind, beat, depth))      # (so nothing goes round from one side to the other)
    # (what's right beside something that moves goes along a little, less and less: it isn't torn off it)
    for _ in range(reach):
        best, k, b, d = far * 1.0, kind * 1.0, beat * 1.0, depth * 1.0
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            r = lambda a: np.roll(np.roll(a, dy, 0), dx, 1)                   # noqa: E731
            f = r(far) * (0.80 if dx and dy else 0.86)
            take = (f > best + 1e-4) & (r(depth) < depth + 0.25)              # (never what stands in front of it)
            best, k, b, d = np.where(take, f, best), np.where(take, r(kind), k), np.where(take, r(beat), b), np.where(take, r(depth), d)
        far, kind, beat, depth = best, k, b, d
    n = reach + 1
    return np.stack([far, kind / 5.0, beat], -1)[n:-n, n:-n]
