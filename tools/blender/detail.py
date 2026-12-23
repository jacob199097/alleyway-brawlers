# The surface detail on every 3D model (used by make_totems.py, make_finishers.py, make_props.py, make_city.py).
#
# The scripts build shapes and give each part a plain material: mat(name, colour, metal, rough, glow...). Before a
# model is written, dress() turns each of those into a layered one for its kind of surface (scratched metal with worn
# edges, chipped paint, wood grain, cracked stone, pitted bone, woven cloth, veined crystal...), and bake() paints the
# lot into one set of textures with Cycles: colour, normals (rounded edges, scratches, dents), shadow + roughness +
# metal, and glow. The game then needs one material a model.
#
# KIND: which surface a material is. Guessed from its name; mat(..., kind="stone") says so outright.
# Materials whose names start with Fire (the game's own fire shader) or Void (a black hole) aren't baked.
import math
import os

import bpy
import numpy as np

EMAX = 1.6            # the brightest glow the glow map can hold
PLAIN = ("Fire", "Void")

GUESS = [
    ("rust", ("rust",)),
    ("wood", ("wood", "hull", "grip", "rings")),
    ("lacquer", ("lacquer", "chip", "dice", "pip", "pot", "casinored")),
    ("stone", ("stone", "burntrock", "rock", "crypt", "planet", "moon")),
    ("bone", ("bone", "ivory", "spine")),
    ("velvet", ("velvet",)),
    ("cloth", ("sail", "rag", "burlap", "rope", "flag", "scarf", "padred")),
    ("crystal", ("crystal", "violet", "cry", "ice", "obsidian", "jewel", "shade")),
    ("glass", ("glass", "tankfluid", "flask", "lens")),
    ("earth", ("dirt", "sand", "snow", "wax")),
    ("rubber", ("rubber", "bag", "black", "socket", "dark")),
    ("plant", ("cactus", "bamboo", "blossom", "cap", "pinkcap", "carrot", "stalk")),
    ("paint", ("red", "olive", "hazard", "panel", "lime", "paint")),
]


def kind_of(name, metal, power, glow):
    low = name.lower()
    if low.startswith(tuple(p.lower() for p in PLAIN)):
        return "plain"
    if glow and power >= 0.45 and metal < 0.2 and not any(w in low for w in ("glass", "flask", "tankfluid")):
        return "glow"
    for kind, words in GUESS:
        if any(w in low for w in words):
            if kind == "stone" and metal > 0.5:
                continue
            return kind
    return "metal" if metal >= 0.45 else "lacquer" if metal > 0 else "stone"


# ── A small language for building node trees ─────────────────────────────────

class Nodes:
    def __init__(self, tree):
        self.t = tree

    def new(self, kind, **props):
        n = self.t.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def put(self, socket, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, socket)
        elif isinstance(v, (tuple, list)) and len(v) == 3 and len(getattr(socket, "default_value", v)) == 4:
            socket.default_value = (*v, 1.0)
        else:
            socket.default_value = v

    def op(self, what, a, b=0.0, clamp=False):
        n = self.new("ShaderNodeMath", operation=what, use_clamp=clamp)
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return n.outputs[0]

    def mul(self, a, b): return self.op("MULTIPLY", a, b)
    def add(self, a, b): return self.op("ADD", a, b)
    def sub(self, a, b): return self.op("SUBTRACT", a, b)
    def top(self, a, b): return self.op("MAXIMUM", a, b)
    def low(self, a, b): return self.op("MINIMUM", a, b)
    def inv(self, a): return self.op("SUBTRACT", 1.0, a)
    def sat(self, a): return self.op("ADD", a, 0.0, True)

    def step(self, x, lo, hi, a=0.0, b=1.0):
        """x from lo to hi becomes a to b, smoothly, and stays there outside."""
        n = self.new("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        for i, v in enumerate((x, lo, hi, a, b)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def mix(self, f, a, b, how="MIX"):
        n = self.new("ShaderNodeMix", data_type="RGBA", blend_type=how, clamp_factor=True)
        self.put(n.inputs[0], f)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)
        return n.outputs[2]

    def lerp(self, f, a, b):
        return self.add(a, self.mul(self.sub(b, a), f))

    def scaled(self, vec, by, shift=None):
        n = self.new("ShaderNodeVectorMath", operation="MULTIPLY_ADD")
        self.put(n.inputs[0], vec)
        n.inputs[1].default_value = by
        if shift is not None:
            self.put(n.inputs[2], shift)
        return n.outputs[0]

    def noise(self, vec, scale, detail=4.0, rough=0.55, bend=0.0):
        n = self.new("ShaderNodeTexNoise")
        self.put(n.inputs["Vector"], vec)
        for k, v in (("Scale", scale), ("Detail", detail), ("Roughness", rough), ("Distortion", bend)):
            n.inputs[k].default_value = v
        return n.outputs[0]

    def cells(self, vec, scale, feature="DISTANCE_TO_EDGE", rand=1.0):
        n = self.new("ShaderNodeTexVoronoi", feature=feature)
        self.put(n.inputs["Vector"], vec)
        n.inputs["Scale"].default_value = scale
        n.inputs["Randomness"].default_value = rand
        return n.outputs["Color" if feature == "F1C" else "Distance"]

    def cell_id(self, vec, scale):
        n = self.new("ShaderNodeTexVoronoi", feature="F1")
        self.put(n.inputs["Vector"], vec)
        n.inputs["Scale"].default_value = scale
        s = self.new("ShaderNodeSeparateColor")
        self.t.links.new(n.outputs["Color"], s.inputs[0])
        return s.outputs[0]

    def wave(self, vec, scale, axis="X", bend=0.0, detail=2.0, rings=False):
        n = self.new("ShaderNodeTexWave", wave_type="RINGS" if rings else "BANDS")
        if rings:
            n.rings_direction = axis
        else:
            n.bands_direction = axis
        self.put(n.inputs["Vector"], vec)
        for k, v in (("Scale", scale), ("Distortion", bend), ("Detail", detail)):
            n.inputs[k].default_value = v
        return n.outputs[1]


class Surface(Nodes):
    """What every surface is made from: where it is, its edges, its corners, its own random number."""

    def __init__(self, tree, size):
        super().__init__(tree)
        self.size = size
        co = self.new("ShaderNodeTexCoord").outputs["Object"]
        self.at = co                                                  # where it is on the model
        a = self.new("ShaderNodeAttribute", attribute_name="loc")
        self.own = a.outputs["Vector"]                                # where it is on its own part, the long way along Z
        r = self.new("ShaderNodeAttribute", attribute_name="part")
        self.part = r.outputs["Fac"]                                  # a random number for the part
        soft = self.new("ShaderNodeBevel", samples=12)
        soft.inputs["Radius"].default_value = 0.011 * size
        self.round = soft.outputs[0]
        hollow = self.new("ShaderNodeAmbientOcclusion", samples=16)
        hollow.inputs["Distance"].default_value = 0.13 * size
        self.hollow = self.step(hollow.outputs["AO"], 0.25, 0.85, 1.0, 0.0)    # 1 in corners and cracks
        edge = self.new("ShaderNodeAmbientOcclusion", samples=16, inside=True, only_local=True)
        edge.inputs["Distance"].default_value = 0.016 * size
        self.edge = self.step(edge.outputs["AO"], 0.55, 0.92, 1.0, 0.0)        # 1 on sharp outside edges
        shade = self.new("ShaderNodeAmbientOcclusion", samples=24)
        shade.inputs["Distance"].default_value = 0.4 * size
        self.shade = self.step(shade.outputs["AO"], 0.0, 0.9, 0.12, 1.0)       # the shadow map

    def lumps(self, scale, detail=4.0, rough=0.55, bend=0.0):
        return self.noise(self.at, scale / self.size, detail, rough, bend)

    def bump(self, height, depth, normal=None):
        n = self.new("ShaderNodeBump")
        n.inputs["Strength"].default_value = 1.0
        n.inputs["Distance"].default_value = depth * self.size
        self.put(n.inputs["Height"], height)
        self.put(n.inputs["Normal"], normal if normal is not None else self.round)
        return n.outputs[0]

    def scratches(self, amount=0.5):
        """Fine lines every way: three stretched noises, only their crests kept."""
        out = None
        s = 1.0 / self.size
        for k, (stretch, lo) in enumerate((((3.0, 90.0, 40.0), 0.69), ((70.0, 4.0, 60.0), 0.70), ((38.0, 80.0, 3.0), 0.69))):
            turned = self.new("ShaderNodeVectorRotate", rotation_type="EULER_XYZ")
            self.put(turned.inputs["Vector"], self.at)
            turned.inputs["Rotation"].default_value = (0.5 + k, 0.9 * k, 0.35 + 0.7 * k)
            n = self.noise(self.scaled(turned.outputs[0], tuple(v * s for v in stretch)), 1.0, 2.0, 0.5)
            line = self.step(n, lo - 0.05 * amount, lo + 0.04)
            out = line if out is None else self.top(out, line)
        return self.mul(out, self.step(self.lumps(3.0, 2.0), 0.35, 0.65))


# ── The surfaces ─────────────────────────────────────────────────────────────
# Each returns colour, roughness, metal, normal and glow (a colour, times how strong).

def tone(c, k):
    return tuple(max(0.0, min(1.0, v * k)) for v in c)


def pale(c, k):
    return tuple(v + (1.0 - v) * k for v in c)


def metal(s, c, m, r, **kw):
    big, mid, fine = s.lumps(2.6, 5.0, 0.6, 0.4), s.lumps(14.0, 5.0, 0.65), s.lumps(95.0, 3.0)
    marks = s.scratches(0.6)
    worn = s.sat(s.mul(s.edge, s.step(mid, 0.32, 0.6)))
    brassy = c[0] > c[2] * 1.8 and m > 0.7
    # (polished things are kept clean: the smoother the metal, the less dirt lies on its open faces)
    dirty = max(0.06, min(0.55, (r - 0.14) * 1.7))
    grime = s.sat(s.add(s.mul(s.hollow, 0.95), s.mul(s.step(s.lumps(5.0, 7.0, 0.68), 0.52, 0.72), dirty)))
    col = s.mix(s.step(big, 0.3, 0.7), tone(c, 0.72), tone(pale(c, 0.06), 1.12))
    col = s.mix(s.mul(s.step(mid, 0.45, 0.7), 0.4), col, tone(c, 0.5))
    col = s.mix(s.mul(grime, 0.85), col, tone(c, 0.13) if not brassy else (c[0] * 0.13, c[1] * 0.12, c[2] * 0.12 + 0.004))
    if brassy:   # a little verdigris, down in the corners
        col = s.mix(s.mul(s.mul(s.step(s.hollow, 0.45, 0.95), s.step(s.lumps(9.0, 4.0), 0.5, 0.62)), 0.6), col, (0.035, 0.16, 0.115))
    col = s.mix(s.mul(marks, 0.55), col, pale(c, 0.35))
    col = s.mix(s.mul(worn, 0.9), col, pale(c, 0.42 if brassy else 0.5))
    rough = s.add(r + 0.02, s.mul(s.sub(big, 0.5), 0.3))
    rough = s.add(rough, s.add(s.mul(grime, 0.38), s.mul(s.sub(fine, 0.5), 0.12)))
    rough = s.sub(rough, s.add(s.mul(worn, 0.16), s.mul(marks, 0.06)))
    dents = s.bump(s.step(s.lumps(4.5, 3.0, 0.5), 0.3, 0.7), 0.012)
    n = s.bump(s.add(s.mul(marks, -0.6), s.mul(fine, 0.25)), 0.0022, dents)
    return {"color": col, "rough": s.step(rough, 0.0, 1.0, 0.08, 0.95), "metal": s.sub(m, s.mul(grime, 0.35)), "normal": n}


def paint(s, c, m, r, **kw):
    """Paint on steel: chipped back to bare metal at the edges, rusty round the chips, streaked with grime."""
    mid = s.lumps(11.0, 7.0, 0.7)
    wear = s.add(s.mul(s.edge, 0.55), s.sub(mid, 0.42))
    chip = s.step(wear, 0.215, 0.24)
    rim = s.sub(s.step(wear, 0.165, 0.205), chip)
    marks = s.scratches(0.8)
    streak = s.noise(s.scaled(s.at, (24.0 / s.size, 24.0 / s.size, 1.6 / s.size)), 1.0, 4.0, 0.6)
    grime = s.sat(s.add(s.mul(s.hollow, 0.9), s.mul(s.step(streak, 0.5, 0.75), 0.45)))
    col = s.mix(s.step(s.lumps(2.2, 5.0), 0.3, 0.7), tone(c, 0.68), tone(pale(c, 0.05), 1.15))
    col = s.mix(s.mul(marks, 0.5), col, pale(tone(c, 1.1), 0.3))
    col = s.mix(s.mul(grime, 0.8), col, tone(c, 0.12))
    col = s.mix(rim, col, (0.12, 0.045, 0.018))
    bare = s.mix(s.step(s.lumps(20.0, 4.0), 0.4, 0.65), (0.3, 0.3, 0.31), (0.14, 0.085, 0.06))
    col = s.mix(chip, col, bare)
    rough = s.lerp(chip, s.add(s.add(r, s.mul(grime, 0.35)), s.mul(s.sub(mid, 0.5), 0.35)), s.add(0.3, s.mul(s.lumps(30.0), 0.35)))
    n = s.bump(s.add(s.sub(s.inv(chip), s.mul(marks, 0.4)), s.mul(s.lumps(80.0, 2.0), 0.1)), 0.0045, s.bump(s.lumps(4.0, 3.0), 0.01))
    return {"color": col, "rough": s.step(rough, 0.0, 1.0, 0.1, 0.95), "metal": s.lerp(chip, m * 0.6, 0.95), "normal": n}


def rust(s, c, m, r, **kw):
    a, b = s.lumps(5.0, 8.0, 0.7, 0.6), s.lumps(32.0, 6.0, 0.7)
    clean = s.mul(s.step(a, 0.55, 0.66), s.inv(s.hollow))
    col = s.mix(s.step(b, 0.3, 0.7), (0.085, 0.028, 0.012), (0.36, 0.13, 0.035))
    col = s.mix(s.step(a, 0.36, 0.5), (0.045, 0.02, 0.014), col)
    col = s.mix(clean, col, (0.17, 0.155, 0.15))
    col = s.mix(s.mul(s.edge, 0.6), col, (0.42, 0.34, 0.28))
    col = s.mix(s.mul(s.hollow, 0.8), col, (0.018, 0.01, 0.007))
    n = s.bump(s.add(s.mul(b, 0.7), s.mul(s.lumps(110.0, 2.0), 0.3)), 0.007, s.bump(a, 0.012))
    return {"color": col, "rough": s.lerp(clean, 0.88, 0.42), "metal": s.lerp(clean, 0.2, 0.95), "normal": n}


def wood(s, c, m, r, **kw):
    """Boards: grain along the part's long way, darker rings and knots, splits, worn pale edges."""
    k = 1.0 / s.size
    seed = s.new("ShaderNodeCombineXYZ")
    s.put(seed.inputs[0], s.mul(s.part, 37.0))
    s.put(seed.inputs[1], s.mul(s.part, 11.0))
    along = s.scaled(s.own, (9.0 * k, 9.0 * k, 1.1 * k), seed.outputs[0])
    bend = s.noise(along, 0.8, 3.0)
    rings = s.wave(along, 1.15, "X", 7.0, 3.0)
    fibre = s.noise(s.scaled(s.own, (95.0 * k, 95.0 * k, 3.5 * k), seed.outputs[0]), 1.0, 4.0, 0.65)
    split = s.step(s.noise(s.scaled(s.own, (20.0 * k, 20.0 * k, 0.75 * k), seed.outputs[0]), 1.0, 5.0, 0.6), 0.36, 0.31)
    col = s.mix(s.sat(s.add(s.mul(rings, 0.7), s.mul(fibre, 0.45))), tone(c, 0.42), tone(pale(c, 0.05), 1.75))
    col = s.mix(s.step(bend, 0.35, 0.7), col, tone(c, 0.7))
    col = s.mix(s.mul(s.sub(s.part, 0.5), 0.5), col, tone(c, 0.35))
    col = s.mix(s.mul(s.edge, 0.55), col, pale(tone(c, 2.0), 0.12))
    col = s.mix(s.sat(s.add(s.mul(s.hollow, 0.8), split)), col, tone(c, 0.1))
    h = s.sub(s.add(s.mul(fibre, 0.6), s.mul(rings, 0.4)), s.mul(split, 1.8))
    return {"color": col, "rough": s.add(r - 0.1, s.mul(fibre, 0.25)), "metal": m, "normal": s.bump(h, 0.0065)}


def stone(s, c, m, r, **kw):
    warp = s.new("ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    noise = s.new("ShaderNodeTexNoise")
    s.put(noise.inputs["Vector"], s.at)
    noise.inputs["Scale"].default_value = 4.0 / s.size
    noise.inputs["Detail"].default_value = 5.0
    s.t.links.new(noise.outputs["Color"], warp.inputs[0])
    warp.inputs[1].default_value = (0.22 * s.size,) * 3
    s.t.links.new(s.at, warp.inputs[2])
    crack = s.step(s.cells(warp.outputs[0], 2.6 / s.size), 0.0, 0.032, 1.0, 0.0)
    crack = s.mul(crack, s.step(s.lumps(2.4, 2.0), 0.42, 0.55))
    a, b, f = s.lumps(3.5, 8.0, 0.65), s.lumps(17.0, 7.0, 0.72), s.lumps(90.0, 3.0)
    col = s.mix(s.step(a, 0.3, 0.7), tone(c, 0.55), tone(pale(c, 0.05), 1.5))
    col = s.mix(s.mul(s.step(b, 0.48, 0.7), 0.6), col, tone(c, 0.4))
    col = s.mix(s.mul(s.step(f, 0.55, 0.7), 0.35), col, pale(c, 0.25))
    col = s.mix(s.mul(s.edge, 0.65), col, pale(tone(c, 1.5), 0.16))
    col = s.mix(s.sat(s.add(s.mul(s.hollow, 0.75), crack)), col, tone(c, 0.12))
    out = {"color": col, "rough": s.add(r - 0.12, s.mul(b, 0.2)), "metal": m}
    if kw.get("glow"):   # lava down in the cracks
        out["glow"] = kw["glow"]
        out["power"] = s.mul(crack, kw["power"])
    h = s.sub(s.add(s.mul(a, 0.75), s.add(s.mul(b, 0.42), s.mul(f, 0.08))), s.mul(crack, 0.5))
    out["normal"] = s.bump(h, 0.04)
    return out


def bone(s, c, m, r, **kw):
    a, b = s.lumps(3.0, 6.0, 0.6), s.lumps(24.0, 6.0, 0.7)
    pits = s.step(s.cells(s.at, 46.0 / s.size, "F1"), 0.12, 0.3, 1.0, 0.0)
    pits = s.mul(pits, s.step(s.lumps(5.0, 3.0), 0.46, 0.62))
    bent = s.scaled(s.at, (1.0, 1.0, 0.55))
    crack = s.step(s.cells(bent, 3.4 / s.size), 0.0, 0.014, 1.0, 0.0)
    crack = s.mul(crack, s.step(s.lumps(2.6, 4.0), 0.5, 0.58))
    old = s.step(s.lumps(1.7, 6.0, 0.62, 0.8), 0.45, 0.68)   # (stained by age in patches)
    col = s.mix(s.step(a, 0.3, 0.7), tone(c, 0.68), tone(pale(c, 0.1), 1.25))
    col = s.mix(s.mul(old, 0.55), col, (c[0] * 0.58, c[1] * 0.44, c[2] * 0.32))
    col = s.mix(s.mul(s.step(b, 0.42, 0.68), 0.5), col, (c[0] * 0.5, c[1] * 0.4, c[2] * 0.32))
    col = s.mix(s.mul(s.edge, 0.5), col, pale(c, 0.4))
    col = s.mix(s.mul(s.step(s.hollow, 0.0, 0.85), 0.92), col, (c[0] * 0.13, c[1] * 0.075, c[2] * 0.06))
    col = s.mix(s.sat(s.add(s.mul(pits, 0.65), s.mul(crack, 0.9))), col, (c[0] * 0.14, c[1] * 0.085, c[2] * 0.06))
    h = s.sub(s.add(s.mul(a, 0.7), s.mul(b, 0.3)), s.add(s.mul(pits, 0.35), s.mul(crack, 0.5)))
    return {"color": col, "rough": s.add(r - 0.08, s.mul(b, 0.22)), "metal": m, "normal": s.bump(h, 0.016)}


def sewn(s, stitch=0.011):
    """Where a garment is hemmed and seamed ("sew", wardrobe.py's sheet: metres to its nearest edge, and to the seams
    down its sides). -> the folded hem (0 to 1), the groove along it and along the seams, and the thread."""
    a = s.new("ShaderNodeAttribute", attribute_name="sew")
    sep = s.new("ShaderNodeSeparateXYZ")
    s.t.links.new(a.outputs["Vector"], sep.inputs[0])
    hem, seam, _ = sep.outputs
    own = s.new("ShaderNodeSeparateXYZ")
    s.t.links.new(s.own, own.inputs[0])
    seam = s.op("ABSOLUTE", seam)
    fold = s.step(hem, stitch + 0.0035, stitch + 0.0015)
    line = lambda x, at_, w: s.step(s.op("ABSOLUTE", s.sub(x, at_)), w, w * 0.35)       # noqa: E731
    groove = s.top(line(hem, stitch + 0.003, 0.0016), line(seam, 0.0, 0.0016))
    dash = s.step(s.op("SINE", s.mul(s.add(own.outputs[0], own.outputs[2]), 1250.0)), -0.55, -0.1)
    thread = s.mul(s.top(line(hem, stitch, 0.0010), line(seam, 0.0048, 0.0010)), dash)
    return fold, groove, thread, hem


def worn_cloth(s, c, m, r, **kw):
    """What people wear: creased where it's bent and hung, hemmed and seamed, rubbed pale on its ridges, dirty at its ends.
    (Its weave is laid on in the game, from make_micro.py.)"""
    spec = kw.get("spec") or {}
    warp = s.new("ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    n = s.new("ShaderNodeTexNoise")
    s.put(n.inputs["Vector"], s.scaled(s.own, (6.0, 6.0, 6.0)))
    n.inputs["Detail"].default_value = 2.0
    s.t.links.new(n.outputs["Color"], warp.inputs[0])
    warp.inputs[1].default_value = (0.06, 0.06, 0.06)
    s.t.links.new(s.own, warp.inputs[2])
    w = warp.outputs[0]
    turn = s.new("ShaderNodeVectorRotate", rotation_type="Y_AXIS")
    s.put(turn.inputs["Vector"], w)
    turn.inputs["Angle"].default_value = 0.65
    big = s.noise(s.scaled(w, (16.0, 9.0, 5.0)), 1.0, 2.0, 0.5)                  # long folds, the way it hangs
    slant = s.noise(s.scaled(turn.outputs[0], (7.0, 9.0, 24.0)), 1.0, 2.0, 0.5)     # pulls across it
    small = s.noise(s.scaled(w, (46.0, 30.0, 34.0)), 1.0, 3.0, 0.55)
    ridge = lambda x, wide: s.step(s.op("ABSOLUTE", s.sub(x, 0.5)), wide, 0.0)     # noqa: E731
    c1, c2 = s.mul(ridge(big, 0.075), s.step(slant, 0.40, 0.58)), s.mul(ridge(slant, 0.06), s.step(big, 0.42, 0.60))
    crease = s.top(c1, c2)
    fold, groove, thread, hem = sewn(s)
    dirt = s.mul(s.step(s.lumps(3.0, 7.0, 0.7), 0.44, 0.70), spec.get("dirt", 0.32))
    end = s.mul(s.step(hem, 0.10, 0.0), s.step(s.lumps(7.0, 6.0, 0.7), 0.38, 0.62))
    col = s.mix(s.step(s.lumps(1.4, 4.0), 0.3, 0.7), tone(c, 0.80), tone(pale(c, 0.015), 1.16))
    col = s.mix(s.mul(s.step(big, 0.36, 0.66), 0.35), tone(c, 0.72), col)
    col = s.mix(dirt, col, tone(c, 0.42))
    col = s.mix(s.mul(end, spec.get("dirt", 0.32)), col, (c[0] * 0.45 + 0.012, c[1] * 0.42 + 0.009, c[2] * 0.40 + 0.006))
    col = s.mix(s.mul(crease, 0.42), col, tone(c, 0.40))
    rub = s.mul(s.add(s.mul(s.edge, 0.7), s.mul(fold, 0.5)), s.step(small, 0.42, 0.62))
    col = s.mix(s.mul(s.sat(rub), 0.42), col, pale(tone(c, 1.45), 0.07))
    col = s.mix(s.mul(groove, 0.75), col, tone(c, 0.24))
    col = s.mix(s.mul(thread, 0.8), col, tuple(spec.get("thread") or pale(tone(c, 1.5), 0.10)))
    col = s.mix(s.mul(s.hollow, 0.55), col, tone(c, 0.22))
    h = s.add(s.add(s.mul(big, 0.75), s.mul(slant, 0.55)), s.sub(s.mul(small, 0.07), s.mul(crease, 0.36)))
    base = s.bump(h, 0.024 * spec.get("folds", 1.0))
    sew = s.add(s.mul(fold, 0.55), s.sub(s.mul(thread, 0.45), groove))
    return {"color": col, "rough": s.add(min(0.95, r), s.mul(crease, 0.05)), "metal": m if m else 0.0, "normal": s.bump(sew, 0.0055, base)}


def cloth(s, c, m, r, **kw):
    if s.size < 0.5:
        return worn_cloth(s, c, m, r, **kw)
    k = 1.0 / s.size
    fine = 34.0 * k * (2.4 if s.size < 0.5 else 1.0)     # (a person's clothes: finer cloth than a flag's)
    warp, weft = s.wave(s.own, fine, "X", 0.6), s.wave(s.own, fine, "Z", 0.6)
    weave = s.top(warp, weft)
    folds = s.noise(s.scaled(s.own, (5.0 * k, 5.0 * k, 1.6 * k)), 1.0, 3.0, 0.5, 0.8)
    dirt = s.lumps(4.0, 7.0, 0.7)
    col = s.mix(weave, tone(c, 0.62 if s.size < 0.5 else 0.5), tone(pale(c, 0.05), 1.25))
    col = s.mix(s.mul(s.step(dirt, 0.45, 0.7), 0.6), col, tone(c, 0.4))
    col = s.mix(s.mul(s.edge, 0.35 if s.size > 0.5 else 0.2), col, pale(c, 0.3 if s.size > 0.5 else 0.12))
    col = s.mix(s.mul(s.hollow, 0.8), col, tone(c, 0.16))
    n = s.bump(weave, 0.003 if s.size > 0.5 else 0.0012, s.bump(folds, 0.05))
    return {"color": col, "rough": min(1.0, r + 0.05), "metal": 0.0, "normal": n}


def velvet(s, c, m, r, **kw):
    if s.size < 0.5:        # (fine cloth: a gown, a waistcoat, a tie: deeper in its folds, a sheen on them)
        got = worn_cloth(s, c, m, r, **{**kw, "spec": {"dirt": 0.10, "folds": 0.5, **(kw.get("spec") or {})}})
        nap = s.step(s.noise(s.scaled(s.own, (5.0, 5.0, 2.2)), 1.0, 3.0, 0.55, 0.6), 0.34, 0.68)
        got["color"] = s.mix(s.mul(nap, 0.30), got["color"], tone(c, 1.5))
        if kw.get("glow"):
            got["glow"], got["power"] = kw["glow"], s.mul(s.add(0.4, nap), kw["power"])
        return got
    a, f = s.lumps(5.0, 6.0, 0.65), s.lumps(150.0, 2.0)
    crush = s.step(s.lumps(9.0, 4.0, 0.6, 1.5), 0.42, 0.66)
    col = s.mix(s.step(a, 0.3, 0.7), tone(c, 0.55), tone(c, 1.35))
    col = s.mix(s.mul(crush, 0.45), col, pale(tone(c, 2.0), 0.08))
    col = s.mix(s.mul(s.hollow, 0.8), col, tone(c, 0.12))
    return {"color": col, "rough": s.sub(0.92, s.mul(crush, 0.22)), "metal": 0.0, "normal": s.bump(s.add(s.mul(crush, 0.5), s.mul(f, 0.25)), 0.007)}


def crystal(s, c, m, r, **kw):
    """Cut stone: bright edges, veins and cloudy patches inside, a glow that gathers at the tips and edges."""
    glow = kw.get("glow") or c
    power = kw.get("power") or 0.12
    cloud = s.lumps(3.2, 7.0, 0.65, 1.2)
    vein = s.step(s.cells(s.scaled(s.at, (1.0, 1.0, 0.6)), 4.2 / s.size), 0.0, 0.03, 1.0, 0.0)
    vein = s.mul(vein, s.step(s.lumps(3.0, 3.0), 0.4, 0.6))
    facet = s.cell_id(s.at, 7.0 / s.size)
    col = s.mix(s.step(cloud, 0.3, 0.7), tone(c, 0.35), tone(pale(c, 0.15), 1.5))
    col = s.mix(s.mul(facet, 0.3), col, tone(c, 0.3))
    col = s.mix(s.mul(s.edge, 0.85), col, pale(c, 0.6))
    col = s.mix(s.mul(s.hollow, 0.6), col, tone(c, 0.12))
    lit = s.add(s.mul(s.step(cloud, 0.42, 0.75), 0.9), s.add(s.mul(vein, 2.2), s.mul(s.edge, 1.4)))
    n = s.bump(s.sub(s.mul(facet, 0.5), s.mul(vein, 0.35)), 0.006)
    return {"color": col, "rough": s.add(r, s.mul(s.step(cloud, 0.45, 0.7), 0.22)), "metal": m, "normal": n, "glow": glow, "power": s.mul(lit, power)}


def glass(s, c, m, r, **kw):
    smudge = s.step(s.lumps(5.0, 7.0, 0.7), 0.48, 0.7)
    bubble = s.step(s.cells(s.at, 26.0 / s.size, "F1"), 0.1, 0.2, 1.0, 0.0)
    drip = s.noise(s.scaled(s.at, (14.0 / s.size, 14.0 / s.size, 1.2 / s.size)), 1.0, 3.0)
    col = s.mix(s.step(s.lumps(2.0, 4.0), 0.3, 0.7), tone(c, 0.55), pale(tone(c, 1.3), 0.08))
    col = s.mix(s.mul(s.edge, 0.7), col, pale(c, 0.5))
    col = s.mix(s.mul(s.step(drip, 0.55, 0.72), 0.45), col, tone(c, 0.35))
    out = {"color": col, "rough": s.add(r, s.mul(smudge, 0.24)), "metal": m, "normal": s.bump(s.add(s.mul(drip, 0.8), s.mul(bubble, 0.3)), 0.008)}
    if kw.get("glow"):
        out["glow"], out["power"] = kw["glow"], s.mul(s.add(0.55, s.add(s.mul(s.lumps(3.0, 5.0), 0.7), s.edge)), kw["power"])
    return out


def earth(s, c, m, r, **kw):
    a, b, f = s.lumps(4.0, 8.0, 0.7), s.lumps(22.0, 6.0, 0.7), s.lumps(110.0, 2.0)
    col = s.mix(s.step(a, 0.3, 0.7), tone(c, 0.62), tone(pale(c, 0.05), 1.25))
    col = s.mix(s.mul(s.step(f, 0.52, 0.7), 0.45), col, pale(c, 0.25))
    col = s.mix(s.mul(s.hollow, 0.7), col, tone(c, 0.28))
    out = {"color": col, "rough": s.add(r - 0.1, s.mul(b, 0.15)), "metal": m, "normal": s.bump(s.add(s.mul(a, 0.6), s.add(s.mul(b, 0.35), s.mul(f, 0.08))), 0.03)}
    if kw.get("glow"):
        out["glow"], out["power"] = kw["glow"], kw["power"]
    return out


def rubber(s, c, m, r, **kw):
    a, f = s.lumps(8.0, 6.0, 0.7), s.lumps(80.0, 3.0)
    col = s.mix(s.step(a, 0.4, 0.7), tone(c, 0.7), pale(tone(c, 1.6), 0.035))
    col = s.mix(s.mul(s.edge, 0.5), col, pale(c, 0.12))
    return {"color": col, "rough": s.add(r - 0.1, s.mul(a, 0.3)), "metal": m, "normal": s.bump(s.add(s.mul(a, 0.7), s.mul(f, 0.3)), 0.008)}


def plant(s, c, m, r, **kw):
    k = 1.0 / s.size
    ribs = s.noise(s.scaled(s.own, (38.0 * k, 38.0 * k, 2.2 * k)), 1.0, 4.0, 0.6)
    a, spots = s.lumps(4.0, 6.0, 0.65), s.step(s.cells(s.at, 17.0 * k, "F1"), 0.16, 0.3, 1.0, 0.0)
    col = s.mix(s.step(a, 0.3, 0.7), tone(c, 0.5), tone(pale(c, 0.08), 1.45))
    col = s.mix(s.mul(ribs, 0.5), col, tone(c, 0.6))
    col = s.mix(s.mul(spots, 0.35), col, pale(c, 0.35))
    col = s.mix(s.mul(s.edge, 0.5), col, pale(c, 0.35))
    col = s.mix(s.mul(s.hollow, 0.75), col, tone(c, 0.18))
    out = {"color": col, "rough": s.add(r - 0.08, s.mul(ribs, 0.2)), "metal": m, "normal": s.bump(s.add(s.mul(ribs, 0.6), s.mul(a, 0.4)), 0.012)}
    if kw.get("glow"):
        out["glow"], out["power"] = kw["glow"], s.mul(s.add(0.3, s.add(s.mul(ribs, 0.8), s.mul(spots, 1.2))), kw["power"])
    return out


def lacquer(s, c, m, r, **kw):
    """Polished: deep colour under a clear coat, hairline scratches, fingerprints, edges rubbed through."""
    marks, a = s.scratches(0.5), s.lumps(3.0, 5.0)
    rub = s.mul(s.edge, s.step(s.lumps(10.0, 5.0), 0.38, 0.6))
    col = s.mix(s.step(a, 0.3, 0.7), tone(c, 0.75), tone(pale(c, 0.02), 1.25))
    col = s.mix(s.mul(marks, 0.35), col, pale(c, 0.22))
    col = s.mix(s.mul(rub, 0.6), col, pale(c, 0.3))
    col = s.mix(s.mul(s.hollow, 0.7), col, tone(c, 0.2))
    rough = s.add(r, s.add(s.mul(s.step(s.lumps(6.0, 6.0, 0.7), 0.48, 0.7), 0.2), s.mul(s.hollow, 0.3)))
    out = {"color": col, "rough": rough, "metal": m, "normal": s.bump(s.add(s.mul(marks, -0.6), s.mul(s.lumps(60.0, 2.0), 0.2)), 0.002)}
    if kw.get("glow"):
        out["glow"], out["power"] = kw["glow"], kw["power"]
    return out


def glowing(s, c, m, r, **kw):
    """A light: hottest in its middle, deeper at the rims, never quite even."""
    glow, power = kw["glow"], kw["power"]
    flow = s.lumps(6.0, 5.0, 0.6, 1.0)
    white = pale(tuple(min(1.0, v * 1.1 + 0.06) for v in glow), 0.18)
    heart = s.mul(s.inv(s.edge), s.step(flow, 0.35, 0.68))
    return {"color": tone(c, 0.22), "rough": 0.5, "metal": 0.0, "normal": s.bump(flow, 0.004),
            "glow": s.mix(s.mul(heart, 0.6), glow, white), "power": s.mul(s.add(0.5, s.mul(heart, 0.6)), power)}


def _mask(s, name):
    n = s.new("ShaderNodeAttribute", attribute_name=name)
    c = s.new("ShaderNodeSeparateColor")
    s.t.links.new(n.outputs["Color"], c.inputs[0])
    return c.outputs


def skin_(s, c, m, r, **kw):
    """Someone's skin (body.py paints the masks): blood under it, pores, freckles, lines, shadows round the eyes,
    lips, scars, and hair showing through where it's shaved or grows."""
    spec = kw["spec"]
    hair_c = tuple(spec.get("hair") or tone(c, 0.12))
    dead = spec.get("dead", 0.0)
    blush, lips, hairy = _mask(s, "mask")[:3]
    age, dark, scar = _mask(s, "mask2")[:3]
    k = 1.0 / s.size
    big, mid = s.lumps(3.5, 5.0, 0.6), s.lumps(16.0, 5.0, 0.65)
    pores = s.step(s.cells(s.at, 260.0 * k, "F1"), 0.05, 0.45, 1.0, 0.0)
    fine = s.lumps(330.0, 2.0)
    mouth = s.new("ShaderNodeAttribute", attribute_name="inside").outputs["Fac"]     # (inside the mouth, up the nose)
    s.shade = s.mul(s.shade, s.step(mouth, 0.0, 0.8, 1.0, 0.03))
    red = (min(1.0, c[0] * 1.12 + 0.03), c[1] * 0.56, c[2] * 0.5) if dead < 0.5 else (c[0] * 0.62, c[1] * 0.6, c[2] * 0.82)
    col = s.mix(s.step(big, 0.3, 0.7), tone(c, 0.84), tone(pale(c, 0.03), 1.1))
    col = s.mix(s.mul(s.step(mid, 0.42, 0.72), 0.26), col, red)
    olive = (c[0] * 0.90, c[1] * 0.98, c[2] * 0.92)
    col = s.mix(s.mul(s.step(s.lumps(7.0, 3.0), 0.45, 0.68), 0.35), col, olive)
    col = s.mix(s.mul(blush, 0.5), col, red)
    if dead:
        vein = s.step(s.cells(s.scaled(s.at, (1.0, 1.0, 0.6)), 9.0 * k), 0.0, 0.03, 1.0, 0.0)
        col = s.mix(s.mul(s.mul(vein, s.step(s.lumps(6.0, 3.0), 0.45, 0.6)), 0.55 * dead), col, (0.05, 0.03, 0.11))
    freckle = s.mul(s.step(s.cells(s.at, 75.0 * k, "F1"), 0.12, 0.26, 1.0, 0.0), s.step(mid, 0.5, 0.62))
    col = s.mix(s.mul(freckle, spec.get("freckles", 0.12)), col, (c[0] * 0.45, c[1] * 0.3, c[2] * 0.22))
    lip = tuple(spec["lips"]) if spec.get("lips") else (c[0] * 0.78, c[1] * 0.42, c[2] * 0.4)
    creased = s.noise(s.scaled(s.at, (420.0, 60.0, 60.0)), 1.0, 2.0)               # (the fine lines down the lips)
    col = s.mix(s.mul(lips, 0.86 if spec.get("lips") else 0.7), col, s.mix(s.step(creased, 0.35, 0.65), tone(lip, 0.68), tone(lip, 1.15)))
    sep = s.new("ShaderNodeSeparateXYZ")
    s.t.links.new(s.at, sep.inputs[0])
    lines = s.wave(s.scaled(s.at, (0.5, 0.5, 1.0)), 24.0, "Z", 5.0, 2.0)          # lines across the brow and round the eyes
    lines = s.mul(s.mul(s.step(lines, 0.22, 0.0), age), s.step(s.lumps(9.0, 2.0), 0.36, 0.56))
    folds = s.step(s.cells(s.scaled(s.at, (1.0, 1.0, 0.55)), 42.0 * k), 0.0, 0.05, 1.0, 0.0)
    lines = s.top(lines, s.mul(s.mul(folds, 0.7), age))
    col = s.mix(s.mul(lines, 0.5), col, tone(red, 0.4))
    col = s.mix(s.mul(s.hollow, 0.36), col, tone(red, 0.28))
    col = s.mix(dark, col, tuple(spec.get("shade") or (c[0] * 0.28, c[1] * 0.16, c[2] * 0.2)))
    burn = s.step(s.lumps(24.0, 5.0, 0.7), 0.35, 0.65)
    col = s.mix(s.mul(scar, 0.85), col, s.mix(burn, tone(red, 0.62), pale(c, 0.3)))
    strands = s.step(s.noise(s.scaled(s.at, (270.0 * k, 270.0 * k, 110.0 * k)), 1.0, 2.0, 0.5), 0.38, 0.58)
    col = s.mix(s.sat(s.mul(hairy, s.add(0.62, s.mul(strands, 0.6)))), col, hair_c)
    if spec.get("dirt"):
        col = s.mix(s.mul(s.step(s.lumps(5.0, 7.0, 0.7), 0.5, 0.66), spec["dirt"]), col, (0.05, 0.035, 0.028))
    rough = s.add(r, s.sub(s.mul(s.sub(mid, 0.5), 0.2), s.mul(blush, 0.1)))
    rough = s.sub(rough, s.mul(lips, 0.17 if spec.get("lips") else 0.10))
    rough = s.add(rough, s.mul(hairy, 0.30))
    col = s.mix(mouth, col, (0.045, 0.012, 0.012))
    h = s.sub(s.mul(fine, 0.2), s.add(s.mul(pores, 0.45), s.mul(lines, 1.5)))
    h = s.add(h, s.add(s.mul(s.mul(burn, scar), 1.6), s.mul(s.mul(strands, hairy), 0.35)))
    h = s.sub(h, s.mul(s.mul(s.step(creased, 0.6, 0.35), lips), 0.55))
    return {"color": col, "rough": s.step(rough, 0.0, 1.0, 0.12, 0.95), "metal": 0.0, "normal": s.bump(h, 0.0024, s.bump(s.lumps(18.0, 2.0), 0.0014))}


def tooth(s, c, m, r, **kw):
    old = s.step(s.lumps(20.0, 4.0), 0.42, 0.68)
    col = s.mix(s.mul(old, 0.5), c, (c[0] * 0.72, c[1] * 0.58, c[2] * 0.36))
    s.shade = s.mul(s.shade, 0.62)
    return {"color": s.mix(s.mul(s.hollow, 0.55), col, (0.10, 0.03, 0.02)), "rough": r, "metal": 0.0, "normal": s.bump(s.lumps(60.0, 2.0), 0.0008)}


def flesh(s, c, m, r, **kw):
    """Gums and a tongue."""
    f = s.lumps(70.0, 3.0)
    s.shade = s.mul(s.shade, 0.4)
    return {"color": s.mix(s.step(f, 0.35, 0.65), tone(c, 0.7), tone(c, 1.2)), "rough": r, "metal": 0.0, "normal": s.bump(f, 0.003)}


def flat(s, c, m, r, **kw):
    s.shade = s.add(0.75, 0.0)
    return {"color": c, "rough": r, "metal": m, "normal": s.round}


def hair_(s, c, m, r, **kw):
    """Strands along each lock, darker at the root, lighter where the light catches."""
    k = 1.0 / s.size
    strand = s.noise(s.scaled(s.own, (330.0 * k, 330.0 * k, 5.0 * k)), 1.0, 3.0, 0.6)
    fat = s.noise(s.scaled(s.own, (110.0 * k, 110.0 * k, 2.0 * k)), 1.0, 2.0)
    light = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]              # (black hair has black hairs in it, not grey ones)
    streak = tuple(kw["spec"].get("streak") or pale(tone(c, 1.7), min(0.05, light * 0.35)))
    col = s.mix(s.step(strand, 0.32, 0.68), tone(c, 0.4), tone(pale(c, min(0.03, light * 0.2)), 1.45))
    col = s.mix(s.mul(s.step(fat, 0.5, 0.7), 0.5), col, streak)
    col = s.mix(s.mul(s.step(s.part, 0.4, 0.9), 0.35), col, tone(c, 0.6))
    col = s.mix(s.mul(s.hollow, 0.7), col, tone(c, 0.2))
    a = s.new("ShaderNodeAttribute", attribute_name="strand")          # (across the lock, along it, which lock)
    sep = s.new("ShaderNodeSeparateXYZ")
    s.t.links.new(a.outputs["Vector"], sep.inputs[0])
    x, t, which = sep.outputs
    col = s.mix(s.step(t, 0.35, 0.0, 0.0, 0.55), col, tone(c, 0.35))
    place = s.new("ShaderNodeCombineXYZ")
    s.put(place.inputs[0], s.add(s.mul(x, 13.0), s.mul(which, 97.0)))
    s.put(place.inputs[1], s.mul(t, 1.3))
    s.put(place.inputs[2], which)
    hairs = s.noise(place.outputs[0], 1.0, 2.0, 0.7)
    side = s.mul(s.op("ABSOLUTE", x), 2.0)                             # 0 down the middle, 1 at its sides
    gone = s.add(s.mul(s.step(side, 0.45, 1.0), 0.3), s.mul(s.step(t, 0.35, 1.0), 0.32))
    see = s.step(s.sub(s.sub(hairs, 0.37), gone), -0.03, 0.05)
    return {"color": col, "rough": s.add(r, s.mul(s.sub(strand, 0.5), 0.3)), "metal": 0.0, "normal": s.bump(s.add(strand, s.mul(fat, 0.6)), 0.007), "alpha": see}


def leather(s, c, m, r, **kw):
    grain = s.cells(s.at, 120.0 / s.size)
    crease = s.step(s.cells(s.scaled(s.at, (1.0, 1.0, 1.5)), 13.0 / s.size), 0.0, 0.05, 1.0, 0.0)
    crease = s.mul(crease, s.step(s.lumps(8.0, 4.0), 0.42, 0.6))
    a, b = s.lumps(4.0, 6.0, 0.65), s.lumps(20.0, 6.0, 0.7)
    worn = s.sat(s.add(s.mul(s.edge, s.step(b, 0.3, 0.55)), s.mul(s.step(a, 0.56, 0.74), 0.4)))
    col = s.mix(s.step(a, 0.3, 0.7), tone(c, 0.6), tone(pale(c, 0.02), 1.25))
    col = s.mix(s.mul(worn, 0.42), col, pale(tone(c, 2.0), 0.06))
    col = s.mix(s.mul(crease, 0.6), col, tone(c, 0.3))
    col = s.mix(s.mul(s.hollow, 0.8), col, tone(c, 0.15))
    rough = s.add(s.sub(r, s.mul(worn, 0.05)), s.add(s.mul(s.sub(b, 0.5), 0.3), s.mul(crease, 0.15)))
    if s.size < 0.5:        # (someone's coat or boots: folded where it bends, stitched along its edges; the grain is laid on in the game)
        fold, groove, thread, _ = sewn(s, 0.008)
        col = s.mix(s.mul(groove, 0.7), col, tone(c, 0.2))
        col = s.mix(s.mul(thread, 0.7), col, pale(tone(c, 1.8), 0.12))
        slant = s.noise(s.scaled(s.own, (13.0, 13.0, 30.0)), 1.0, 2.0, 0.5, 1.2)
        deep = s.mul(s.step(s.op("ABSOLUTE", s.sub(slant, 0.5)), 0.05, 0.0), s.step(a, 0.42, 0.6))
        col = s.mix(s.mul(deep, 0.35), col, tone(c, 0.3))
        base = s.bump(s.sub(s.add(s.mul(slant, 0.8), s.mul(a, 0.5)), s.mul(deep, 0.4)), 0.030)
        n = s.bump(s.add(s.sub(s.mul(fold, 0.5), groove), s.sub(s.mul(thread, 0.4), s.mul(crease, 0.35))), 0.0050, base)
        return {"color": col, "rough": s.step(rough, 0.0, 1.0, 0.1, 0.95), "metal": 0.0, "normal": n}
    n = s.bump(s.sub(s.mul(s.step(grain, 0.0, 0.2), 0.35), s.mul(crease, 0.9)), 0.004, s.bump(s.lumps(7.0, 3.0), 0.012))
    return {"color": col, "rough": s.step(rough, 0.0, 1.0, 0.1, 0.95), "metal": 0.0, "normal": n}


def eye(s, c, m, r, **kw):
    """An eyeball ("loc" is its own place, 1 at its surface, looking along -Y): the white, its veins, iris and pupil."""
    spec = kw["spec"]
    sep = s.new("ShaderNodeSeparateXYZ")
    s.t.links.new(s.own, sep.inputs[0])
    x, y, z = sep.outputs
    out = s.op("SQRT", s.add(s.mul(x, x), s.mul(z, z)))
    fore = s.step(y, 0.1, -0.1)
    ang = s.op("ARCTAN2", z, x)
    ray = s.new("ShaderNodeCombineXYZ")
    s.put(ray.inputs[0], s.mul(ang, 9.0))
    s.put(ray.inputs[1], s.mul(out, 1.5))
    rays = s.noise(ray.outputs[0], 1.0, 4.0, 0.6)
    edge_ = 0.5
    iris = s.mul(s.step(out, edge_ + 0.02, edge_ - 0.03), fore)
    pupil = s.mul(s.step(out, 0.235, 0.20), fore)
    ring = s.mul(s.step(out, 0.38, 0.5), iris)
    white = tuple(spec.get("white") or (0.58, 0.53, 0.49))
    vein = s.step(s.cells(s.own, 3.5), 0.0, 0.035, 1.0, 0.0)
    col = s.mix(s.mul(vein, s.step(out, 0.55, 1.0, 0.0, 0.5)), white, (white[0] * 0.8, white[1] * 0.3, white[2] * 0.26))
    col = s.mix(s.step(z, 0.25, 0.75, 0.0, 0.6), col, tone(white, 0.35))
    col = s.mix(iris, col, s.mix(s.step(rays, 0.3, 0.7), tone(c, 0.55), pale(tone(c, 1.6), 0.08)))
    col = s.mix(s.mul(ring, 0.8), col, tone(c, 0.12))
    col = s.mix(pupil, col, (0.004, 0.004, 0.005))
    got = {"color": col, "rough": 0.06, "metal": 0.0, "normal": s.bump(rays, 0.0002)}
    if kw.get("glow"):
        got["glow"] = kw["glow"]
        got["power"] = s.mul(s.add(s.mul(iris, s.add(0.5, rays)), s.mul(s.step(out, 1.0, 0.4), 0.25)), kw["power"])
    return got


KINDS = {"tooth": tooth, "flesh": flesh, "flat": flat, "skin": skin_, "hair": hair_, "leather": leather, "eye": eye, "metal": metal, "paint": paint, "rust": rust, "wood": wood, "stone": stone, "bone": bone, "cloth": cloth, "velvet": velvet, "crystal": crystal,
         "glass": glass, "earth": earth, "rubber": rubber, "plant": plant, "lacquer": lacquer, "glow": glowing}


# ── Dressing and baking ──────────────────────────────────────────────────────

def dress(material, size=1.0):
    """The plain material becomes the detailed one. Its outputs are kept, for bake() to paint one at a time."""
    spec = material["spec"].to_dict()
    spec.setdefault("glow", None)
    tree = material.node_tree
    tree.nodes.clear()
    s = Surface(tree, size)
    c = tuple(spec["color"])
    got = KINDS[spec["kind"]](s, c, spec["metal"], spec["rough"], glow=tuple(spec["glow"]) if spec["glow"] else None, power=spec["power"],
                             **({"spec": spec} if spec["kind"] in ("skin", "hair", "eye", "cloth", "velvet") else {}))
    b = s.new("ShaderNodeBsdfPrincipled")
    b.name = "Skin"
    s.put(b.inputs["Base Color"], got["color"])
    s.put(b.inputs["Roughness"], got["rough"])
    s.put(b.inputs["Metallic"], got["metal"])
    s.put(b.inputs["Normal"], got["normal"])
    flat = s.new("ShaderNodeEmission")
    flat.name = "Flat"
    orm = s.new("ShaderNodeCombineColor")
    for i, v in enumerate((s.shade, got["rough"], got["metal"])):
        s.put(orm.inputs[i], v)
    if got.get("glow") is not None:
        lit = s.new("ShaderNodeVectorMath", operation="SCALE")
        s.put(lit.inputs[0], got["glow"] if isinstance(got["glow"], bpy.types.NodeSocket) else tuple(got["glow"]))
        s.put(lit.inputs["Scale"], s.mul(got["power"], 1.0 / EMAX))
        glow = lit.outputs[0]
    else:
        glow = (0.0, 0.0, 0.0)
    s.new("ShaderNodeOutputMaterial").name = "Out"
    s.new("ShaderNodeTexImage").name = "Target"
    tree.nodes.active = tree.nodes["Target"]
    return {"color": got["color"], "orm": orm.outputs[0], "glow": glow, "alpha": got.get("alpha", (1.0, 1.0, 1.0))}


def gpu():
    p = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
        try:
            p.compute_device_type = kind
        except TypeError:
            continue
        p.get_devices()
        found = [d for d in p.devices if d.type == kind]
        if found:
            for d in p.devices:
                d.use = d.type == kind
            return "GPU"
    return "CPU"


def unwrap(objs, px):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        while o.data.uv_layers:
            o.data.uv_layers.remove(o.data.uv_layers[0])
        o.data.uv_layers.new(name="UVMap")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=0.0, area_weight=0.6)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    if any("uvk" in o.data.attributes for o in objs):   # (how much more of the texture a part gets, a face above all)
        bpy.ops.object.mode_set(mode="OBJECT")
        for o in objs:
            if "uvk" in o.data.attributes:
                me = o.data
                uv, n = me.uv_layers[0].uv, len(me.loops)
                got, at, k = np.empty(n * 2, np.float32), np.empty(n, np.int32), np.empty(len(me.vertices), np.float32)
                uv.foreach_get("vector", got)
                me.loops.foreach_get("vertex_index", at)
                me.attributes["uvk"].data.foreach_get("value", k)
                uv.foreach_set("vector", (got.reshape(-1, 2) * k[at][:, None]).ravel())
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=4.0 / px, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")


def bake(name, px=1024, size=1.0, samples=24):
    """Every part of the model on one set of textures; its materials become one (and one see-through, if it has glass)."""
    scene = bpy.context.scene
    mats = [m for m in bpy.data.materials if m.users and "spec" in m and m["spec"]["kind"] != "plain"]
    objs = [o for o in scene.objects if o.type == "MESH" and any(m in mats for m in o.data.materials)]
    if not objs:
        return
    unwrap(objs, px)
    outs = {m: dress(m, size) for m in mats}
    alpha = {m: "Hair" if m["spec"]["kind"] == "hair" else m["spec"]["alpha"] for m in mats}
    scene.render.engine = "CYCLES"
    scene.cycles.device = gpu()
    scene.cycles.use_denoising = False
    scene.render.bake.margin = max(4, px // 128)
    scene.render.bake.use_clear = False
    for m in bpy.data.materials:   # (parts that aren't baked still need somewhere for the bake to go)
        if m not in mats and m.users:
            m.use_nodes = True
            t = m.node_tree.nodes.new("ShaderNodeTexImage")
            t.name = "Target"
            m.node_tree.nodes.active = t
    spare = bpy.data.images.new("Spare", 8, 8)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    maps = {}
    for what in ("color", "orm", "glow", "normal", "alpha"):
        if what == "alpha" and "Hair" not in alpha.values():
            continue
        if what == "glow" and not any(isinstance(o["glow"], bpy.types.NodeSocket) for o in outs.values()):
            continue
        side = px // 2 if what in ("orm", "glow") else px
        im = bpy.data.images.new("%s_%s" % (name, what), side, side, alpha=what == "color" and "Hair" in alpha.values())
        im.colorspace_settings.name = "sRGB" if what in ("color", "glow") else "Non-Color"   # (alpha too)
        im.generated_color = (0.5, 0.5, 1.0, 1.0) if what == "normal" else (0.0, 0.0, 0.0, 1.0) if what != "alpha" else (1.0, 1.0, 1.0, 1.0)
        maps[what] = im
        for m in bpy.data.materials:
            if not m.users or not m.node_tree or "Target" not in m.node_tree.nodes:
                continue
            n = m.node_tree.nodes
            n["Target"].image = im if m in outs else spare
            if m in outs:
                s = Nodes(m.node_tree)
                if what == "normal":
                    s.put(n["Out"].inputs["Surface"], n["Skin"].outputs[0])
                else:
                    for l in list(n["Flat"].inputs["Color"].links):
                        m.node_tree.links.remove(l)
                    s.put(n["Flat"].inputs["Color"], outs[m][what])
                    s.put(n["Out"].inputs["Surface"], n["Flat"].outputs[0])
        scene.cycles.samples = samples if what != "normal" else samples * 2
        bpy.ops.object.bake(type="NORMAL" if what == "normal" else "EMIT")
        im.pack()
    if "alpha" in maps:       # (how see-through each hair is goes in with its colour)
        a, c = (np.empty(px * px * 4, np.float32) for _ in range(2))
        maps["alpha"].pixels.foreach_get(a)
        maps["color"].pixels.foreach_get(c)
        c[3::4] = a[0::4]
        maps["color"].pixels.foreach_set(c)
        maps["color"].update()
        maps["color"].pack()
    done = {}
    for see in set(alpha.values()):
        done[see] = skin(name + ("_Hair" if see == "Hair" else "" if see >= 1.0 else "_Glass"), maps, see)
    for o in objs:
        for slot in o.material_slots:
            if slot.material in alpha:
                slot.material = done[alpha[slot.material]]
        for a in ("loc", "part"):
            if a in o.data.attributes:
                o.data.attributes.remove(o.data.attributes[a])
        merge_slots(o)
    for m in bpy.data.materials:
        if m.node_tree and "Target" in m.node_tree.nodes and m not in outs:
            m.node_tree.nodes.remove(m.node_tree.nodes["Target"])


def merge_slots(o):
    """One slot a material (the game draws a mesh once for each)."""
    names = [m for m in o.data.materials]
    keep = list(dict.fromkeys(names))
    index = [keep.index(names[p.material_index]) for p in o.data.polygons]
    o.data.materials.clear()
    for m in keep:
        o.data.materials.append(m)
    o.data.polygons.foreach_set("material_index", index)


def skin(name, maps, alpha):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    s = Nodes(m.node_tree)
    s.t.nodes.clear()
    b = s.new("ShaderNodeBsdfPrincipled")
    out = s.new("ShaderNodeOutputMaterial")
    s.put(out.inputs["Surface"], b.outputs[0])

    def tex(what):
        n = s.new("ShaderNodeTexImage")
        n.image = maps[what]
        if what == "color" and alpha == "Hair":
            s.put(b.inputs["Alpha"], n.outputs[1])
            m.surface_render_method = "DITHERED"
        return n.outputs[0]

    s.put(b.inputs["Base Color"], tex("color"))
    parts = s.new("ShaderNodeSeparateColor")
    s.put(parts.inputs[0], tex("orm"))
    s.put(b.inputs["Roughness"], parts.outputs[1])
    s.put(b.inputs["Metallic"], parts.outputs[2])
    g = bpy.data.node_groups.get("glTF Material Output")   # (where the glTF exporter looks for the shadow map)
    if g is None:
        g = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
        g.nodes.new("NodeGroupInput")
    held = s.new("ShaderNodeGroup")
    held.node_tree = g
    s.put(held.inputs["Occlusion"], parts.outputs[0])
    n = s.new("ShaderNodeNormalMap")
    s.put(n.inputs["Color"], tex("normal"))
    s.put(b.inputs["Normal"], n.outputs[0])
    if "glow" in maps:
        s.put(b.inputs["Emission Color"], tex("glow"))
        b.inputs["Emission Strength"].default_value = EMAX
    if alpha != "Hair" and alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    return m


def apart(path):
    """Take the pictures out of a .glb and put them beside it (skins/<their name>.webp): the game keeps a loose WebP as
    it is, but packs one that's inside a model for the graphics card, several times the size."""
    import json
    import struct
    b = open(path, "rb").read()
    n = struct.unpack_from("<I", b, 12)[0]
    j = json.loads(b[20:20 + n])
    data = b[28 + n:]
    out = os.path.join(os.path.dirname(path), "skins")
    os.makedirs(out, exist_ok=True)
    views, keep = j["bufferViews"], bytearray()
    gone = {}
    for im in j.get("images", []):
        if "bufferView" not in im:
            continue
        v = views[im["bufferView"]]
        at = v.get("byteOffset", 0)
        with open(os.path.join(out, im["name"] + ".webp"), "wb") as f:
            f.write(data[at:at + v["byteLength"]])
        gone[im.pop("bufferView")] = True
        im["uri"] = "skins/" + im["name"] + ".webp"
    if not gone:
        return
    index, left = {}, []
    for i, v in enumerate(views):
        if i in gone:
            continue
        at = v.get("byteOffset", 0)
        while len(keep) % 4:
            keep.append(0)
        index[i] = len(left)
        left.append({**v, "byteOffset": len(keep)})
        keep += data[at:at + v["byteLength"]]
    while len(keep) % 4:
        keep.append(0)
    for a in j["accessors"]:
        if "bufferView" in a:
            a["bufferView"] = index[a["bufferView"]]
        for part in ("indices", "values"):
            if part in a.get("sparse", {}):
                a["sparse"][part]["bufferView"] = index[a["sparse"][part]["bufferView"]]
    j["bufferViews"], j["buffers"] = left, [{"byteLength": len(keep)}]
    t = json.dumps(j, separators=(",", ":")).encode()
    t += b" " * (-len(t) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sIIII", b"glTF", 2, 28 + len(t) + len(keep), len(t), 0x4E4F534A) + t + struct.pack("<II", len(keep), 0x004E4942) + keep)


def export(path, quality=86, people=False):
    """people: with their skeleton and expressions."""
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_apply=not people, export_animations=False,
                              export_morph=people, export_vertex_color="ACTIVE" if people else "NONE", export_morph_normal=people, export_skins=people,
                              export_texcoords=True, export_tangents=False, export_image_format="WEBP", export_image_quality=quality)
