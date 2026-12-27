# What the arenas' surfaces look like when they're filmed (render_arena.py): the named materials of make_sets.py ("S|brick|b8a49c",
# "Glow|ff2a8a|2.6", "Water|...", "Window|0a0d14": a car's glass) made into Cycles ones. A surface is make_surfaces.py's pictures laid on from three
# sides, and on top of that what a game's own shader can't afford: corners rounded and worn bright, dirt in every nook,
# rain standing in the hollows, moss, snow or sand lying on whatever faces up.
import os

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PICS = os.path.join(ROOT, "assets", "surfaces")
WETS = ("asphalt", "concrete", "roofing", "cobble", "planks", "soil", "tiles", "marble", "brick", "blocks", "plates", "corrugated")
GROUND = ("asphalt", "concrete", "roofing", "cobble", "planks", "soil", "tiles", "marble", "carpet", "sand", "ice", "lava", "rock", "brass", "snow", "canvas")
SOFT = ("snow", "ice", "sand", "soil", "rock", "lava", "grass", "asphalt", "concrete")
METAL = ("plates", "brass", "corrugated")


def lin(h):
    return tuple(((int(h[i:i + 2], 16) / 255 + 0.055) / 1.055) ** 2.4 if int(h[i:i + 2], 16) > 10 else int(h[i:i + 2], 16) / 255 / 12.92 for i in (0, 2, 4))


class Nodes:
    """A material's nodes, written as sums."""

    def __init__(self, tree):
        self.t = tree
        self.n = tree.nodes

    def new(self, kind, **kw):
        n = self.n.new("ShaderNode" + kind)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def put(self, socket, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, socket)
        elif v is not None:
            if hasattr(socket.default_value, "__len__"):
                v = tuple(v) if hasattr(v, "__len__") else (v,) * 3
                socket.default_value = (*v, 1.0)[:len(socket.default_value)] if len(v) < len(socket.default_value) else v
            else:
                socket.default_value = v

    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.new("Math", operation=op, use_clamp=clamp)
        for s, v in zip(n.inputs, (a, b, c)):
            self.put(s, v)
        return n.outputs[0]

    def mul(self, a, b): return self.math("MULTIPLY", a, b)
    def add(self, a, b): return self.math("ADD", a, b)
    def sub(self, a, b): return self.math("SUBTRACT", a, b)
    def sat(self, a): return self.math("ADD", a, 0.0, clamp=True)
    def inv(self, a): return self.math("SUBTRACT", 1.0, a)

    def vec(self, op, a, b=None, out=0):
        n = self.new("VectorMath", operation=op)
        self.put(n.inputs[0], a)
        if op == "SCALE":
            self.put(n.inputs["Scale"], b)
        elif b is not None:
            self.put(n.inputs[1], b)
        return n.outputs["Value"] if out else n.outputs["Vector"]

    def step(self, v, a, b, x=0.0, y=1.0):
        n = self.new("MapRange", interpolation_type="SMOOTHSTEP")
        for k, w in zip(("Value", "From Min", "From Max", "To Min", "To Max"), (v, a, b, x, y)):
            self.put(n.inputs[k], w)
        return n.outputs[0]

    def mix(self, f, a, b, how="MIX"):
        n = self.new("Mix", data_type="RGBA", blend_type=how)
        self.put(n.inputs[0], f)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)
        return n.outputs[2]

    def noise(self, at, scale, detail=6.0, rough=0.6, warp=0.0):
        n = self.new("TexNoise")
        self.put(n.inputs["Vector"], at)
        for k, v in (("Scale", scale), ("Detail", detail), ("Roughness", rough), ("Distortion", warp)):
            n.inputs[k].default_value = v
        return n.outputs[0]

    def cells(self, at, scale, feature="F1", rand=1.0):
        n = self.new("TexVoronoi", feature=feature)
        self.put(n.inputs["Vector"], at)
        n.inputs["Scale"].default_value = scale
        n.inputs["Randomness"].default_value = rand
        return n.outputs[0]

    def split(self, v):
        n = self.new("SeparateXYZ")
        self.put(n.inputs[0], v)
        return n.outputs

    def join(self, x, y, z):
        n = self.new("CombineXYZ")
        for s, v in zip(n.inputs, (x, y, z)):
            self.put(s, v)
        return n.outputs[0]


def tell(s, name, v):
    """What the game's told about each pixel besides its colour: "wet" (it ripples), "hot" (it glows and ebbs)."""
    a = s.new("OutputAOV", aov_name=name)
    s.put(a.inputs[1], v)


def picture(name, colour):
    f = os.path.join(PICS, name + ".webp")
    im = bpy.data.images.load(f, check_existing=True)
    space = "sRGB" if colour else "Non-Color"
    if im.colorspace_settings.name != space:                                # (said again, it's read again: seconds, over a whole city)
        im.colorspace_settings.name = space
    return im


def three_ways(s, at, n, name, size=2.0, colour=True, alpha=False):
    """A picture laid on from the three sides. -> its colour (or alpha), each way's weight and uv"""
    x, y, z = s.split(s.vec("SCALE", at, 1.0 / size))[:3]
    w = s.vec("ABSOLUTE", n)
    wx, wy, wz = (s.math("POWER", c, 8.0) for c in s.split(w)[:3])
    total = s.add(s.add(wx, wy), wz)
    ws = [s.math("DIVIDE", c, total) for c in (wx, wy, wz)]
    outs = []
    for uv in ((y, z), (x, z), (x, y)):
        t = s.new("TexImage", image=picture(name, colour), interpolation="Cubic")
        s.put(t.inputs[0], s.join(uv[0], uv[1], 0.0))
        outs.append(t)
    got = s.vec("ADD", s.vec("ADD", s.vec("SCALE", outs[0].outputs[0], ws[0]), s.vec("SCALE", outs[1].outputs[0], ws[1])), s.vec("SCALE", outs[2].outputs[0], ws[2]))
    if alpha:
        a = s.add(s.add(s.mul(outs[0].outputs[1], ws[0]), s.mul(outs[1].outputs[1], ws[1])), s.mul(outs[2].outputs[1], ws[2]))
        return got, a, ws, outs
    return got, None, ws, outs


def surface(m, kind, tint, look):
    """look: the place's own: wet (0-1), cover (what lies on it: colour, how much, which surface), dirt (its colour)"""
    s = Nodes(m.node_tree)
    s.n.clear()
    geo = s.new("NewGeometry")
    at, flat = geo.outputs["Position"], geo.outputs["Normal"]
    if kind == "planks" and look.get("boards"):              # (boards this wide laid along X: each starts somewhere else, or their joints would line up)
        w = s.new("TexWhiteNoise", noise_dimensions="1D")
        s.put(w.inputs["W"], s.math("FLOOR", s.math("DIVIDE", s.sub(s.split(at)[1], look["boards"][1]), look["boards"][0])))
        at = s.vec("ADD", at, s.join(s.mul(w.outputs[0], 2.0), 0.0, 0.0))
    soft = kind in ("grass", "canvas", "snow", "carpet")
    r = s.new("Bevel", samples=6)
    r.inputs["Radius"].default_value = 0.03 if kind in ("blocks", "rock", "concrete") else 0.014
    n = flat if soft else r.outputs[0]
    c, a, ws, _ = three_ways(s, at, n, kind + "_color", alpha=kind == "lava")
    orm = three_ways(s, at, n, kind + "_orm", colour=False)[0]
    orms = s.split(orm)
    if kind in SOFT:                                         # (laid twice, across itself: it never repeats)
        turn = s.new("VectorRotate", rotation_type="Z_AXIS")
        s.put(turn.inputs["Vector"], s.vec("ADD", at, (3.7, 1.9, 0.4)))
        turn.inputs["Angle"].default_value = 0.7
        c2 = three_ways(s, turn.outputs[0], n, kind + "_color", 3.3)[0]
        c = s.mix(s.step(s.noise(at, 0.55, 3), 0.42, 0.58), c, c2)
    # Its bumps, from each side
    nx = three_ways(s, at, n, kind + "_normal", colour=False)
    bump = None
    for i, t in enumerate(nx[3]):
        v = s.split(s.vec("SCALE", s.vec("SUBTRACT", t.outputs[0], (0.5, 0.5, 0.5)), s.mul(ws[i], 2.0)))
        way = [s.join(0.0, v[0], v[1]), s.join(v[0], 0.0, v[1]), s.join(v[0], v[1], 0.0)][i]
        bump = way if bump is None else s.vec("ADD", bump, way)
    big = s.noise(at, 2.2, 5)
    # What it's worth: tinted, lighter and darker in patches
    col = s.vec("MULTIPLY", c, [min(2.0, v * 2.0) for v in lin(tint)])
    col = s.vec("SCALE", col, s.add(0.62, s.mul(s.noise(at, 0.7, 4), 0.76)))
    rough, metal = orms[1], orms[2]
    up = s.split(n)[2]
    # Worn: where the rounded corner leaves the flat, chipped at random
    if not soft:
        edge = s.inv(s.vec("DOT_PRODUCT", r.outputs[0], flat, 1))
        wear = s.sat(s.mul(s.step(edge, 0.015, 0.16), s.step(s.noise(at, 9.0, 7, 0.7), 0.42, 0.6)))
        if kind in METAL:
            col = s.mix(s.mul(wear, 0.85), col, (0.62, 0.58, 0.54) if kind != "brass" else (0.95, 0.72, 0.38))
            rough = s.mix(wear, rough, 0.28)
        else:
            col = s.mix(s.mul(wear, 0.55), col, s.vec("ADD", s.vec("SCALE", col, 1.9), (0.05, 0.045, 0.04)))
    # Dirt: in the nooks, and run down whatever's upright
    if kind not in ("snow", "ice", "lava", "grass"):
        ao = s.new("AmbientOcclusion", samples=8)
        ao.inputs["Distance"].default_value = 0.35
        nook = s.step(ao.outputs["AO"], 0.85, 0.25)
        x, y, z = s.split(at)[:3]
        runs = s.noise(s.join(s.mul(x, 5.0), s.mul(y, 5.0), s.mul(z, 0.35)), 1.0, 4)
        side = s.step(s.math("ABSOLUTE", up), 0.6, 0.3)
        dirt = s.sat(s.add(s.mul(nook, s.add(0.35, big)), s.mul(s.mul(side, s.step(runs, 0.52, 0.75)), 0.55)))
        col = s.mix(s.mul(dirt, 0.85), col, s.vec("MULTIPLY", col, look.get("dirt", (0.16, 0.13, 0.11))))
        rough = s.add(s.mul(rough, s.inv(s.mul(dirt, 0.3))), s.mul(dirt, 0.28))
        metal = s.mul(metal, s.inv(s.mul(dirt, 0.8)))
    k = 1.0
    # What's lying on it
    cover = look.get("cover")
    if cover and kind not in ("canvas", "lava", "ice", "grass", "snow") and not (kind == cover["on"]):
        want = s.add(up, s.mul(s.sub(s.noise(at, 3.5, 8, 0.7), 0.5), 1.1))
        lies = s.mul(s.step(want, 1.0 - 0.5 * cover["much"], 1.12 - 0.5 * cover["much"]), s.step(s.split(at)[2], *cover.get("above", (-9.0, -8.0))))
        cc = three_ways(s, at, n, cover["on"] + "_color", 1.4)[0]
        cc = s.vec("SCALE", s.vec("MULTIPLY", cc, [v * 2.0 for v in lin(cover["tint"])]), s.add(0.6, s.mul(s.noise(at, 6.0, 5), 0.8)))
        col, rough, metal = s.mix(lies, col, cc), s.mix(lies, rough, 0.9), s.mul(metal, s.inv(lies))
    lit, hot_ = None, None
    if kind in GROUND:
        col, rough, lit, hot_ = ground(s, kind, at, up, col, rough, look)
    # Rain on it
    wet = look.get("wet", 0.0) if kind in WETS else 0.0
    if wet > 0.05:
        level = s.step(up, 0.75, 0.97)
        height = s.add(s.noise(at, 0.55, 5, 0.55), s.mul(s.noise(at, 5.0, 5), 0.22))
        pool = s.mul(s.mul(level, s.step(height, 0.60, 0.645)), min(1.0, wet * 1.1))
        damp = s.mul(s.add(s.mul(level, 0.5), 0.5), wet)
        col = s.vec("SCALE", col, s.sub(1.0, s.add(s.mul(damp, 0.42), s.mul(pool, 0.3))))
        rough = s.mix(pool, s.mul(rough, s.sub(1.0, s.mul(damp, 0.5))), 0.03)
        metal = s.mul(metal, s.inv(pool))
        k = s.inv(pool)
        tell(s, "wet", pool)
    if look.get("polish") and kind in ("planks", "tiles", "marble"):       # (waxed: a floor or a table that gives the lamps back, duller where it's walked on)
        lies = s.mul(s.step(up, 0.85, 0.98), look["polish"])
        rough = s.mix(lies, rough, s.add(0.10, s.mul(s.step(s.noise(at, 0.9, 6), 0.35, 0.75), 0.24)))
    if look.get("ripples"):                                  # (sunlight bent by the water over it, in a net on the bottom)
        under = s.step(s.split(at)[2], -0.10, -0.30)
        net = None
        for scale, off in ((0.85, 0.0), (1.35, 5.0)):
            q = s.vec("ADD", at, s.vec("SCALE", s.join(s.sub(s.noise(at, 1.3, 3), 0.5), s.sub(s.noise(s.vec("ADD", at, (off + 3.0, 0.0, 0.0)), 1.3, 3), 0.5), 0.0), 1.0))
            d = s.cells(s.join(s.add(s.split(q)[0], off), s.split(q)[1], 0.0), scale, "DISTANCE_TO_EDGE")
            e = s.math("POWER", s.step(d, 0.16, 0.0), 3.0)
            net = e if net is None else s.add(net, e)
        col = s.vec("SCALE", col, s.add(1.0, s.mul(s.mul(net, under), look["ripples"])))
    col, rough, high = fine_grain(s, kind, at, up, col, rough, look)
    strength = s.mul(k, {"snow": 0.7, "plaster": 0.5, "rock": 1.3, "brick": 1.3, "blocks": 1.3, "planks": 1.2, "cobble": 1.4}.get(kind, 1.0))
    way = s.vec("NORMALIZE", s.vec("ADD", n, s.vec("SCALE", bump, strength)))
    fine = s.new("Bump")
    fine.inputs["Strength"].default_value, fine.inputs["Distance"].default_value = 0.6, 0.01
    s.put(fine.inputs["Height"], s.mul(s.add(s.noise(at, 28.0, 6, 0.7), high), k))
    s.put(fine.inputs["Normal"], way)
    b = s.new("BsdfPrincipled")
    s.put(b.inputs["Base Color"], col)
    s.put(b.inputs["Roughness"], s.sat(rough))
    s.put(b.inputs["Metallic"], metal)
    s.put(b.inputs["Normal"], fine.outputs[0])
    if kind in ("snow", "ice"):
        b.inputs["Subsurface Weight"].default_value = 0.25
        b.inputs["Subsurface Radius"].default_value = (0.05, 0.09, 0.14)
        b.inputs["Subsurface Scale"].default_value = 0.6
    if kind in ("grass", "canvas"):
        b.inputs["Sheen Weight"].default_value = look.get("sheen", 0.25)   # (0: cloth under lamps keeps its colour)
    if lit is not None and kind != "lava":
        s.put(b.inputs["Emission Color"], lit)
        b.inputs["Emission Strength"].default_value = 1.0
        tell(s, "hot", hot_)
    if kind == "lava":
        hot = s.math("POWER", s.inv(a), 2.0)
        s.put(b.inputs["Emission Color"], s.mix(hot, (1.0, 0.10, 0.01), (1.0, 0.42, 0.08)))
        s.put(b.inputs["Emission Strength"], s.mul(hot, look.get("hot", 9.0)))
        tell(s, "hot", s.sat(s.mul(hot, 3.0)))
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])


def lacquer(m, rust, tint, look):
    """A car's paint: what the sun's done to it on top, scratches down to the primer, rust blistering out from under."""
    s = Nodes(m.node_tree)
    s.n.clear()
    geo = s.new("NewGeometry").outputs
    at, flat = geo["Position"], geo["Normal"]
    r = s.new("Bevel", samples=4)
    r.inputs["Radius"].default_value = 0.012
    n = r.outputs[0]
    up = s.split(n)[2]
    x, y, z = s.split(at)[:3]
    c = lin(tint)
    bleach = s.mul(s.step(up, 0.35, 0.95), s.step(s.noise(at, 0.9, 6, 0.6), 0.36, 0.66))
    col = s.mix(s.mul(bleach, 0.55 * min(1.0, rust + 0.2)), s.vec("SCALE", c, s.add(0.72, s.mul(s.noise(at, 1.1, 4), 0.5))), [v * 0.55 + 0.10 for v in c])
    skew = s.join(s.add(s.mul(x, 2.0), s.mul(y, 1.1)), s.sub(s.mul(y, 34.0), s.mul(x, 9.0)), s.mul(z, 30.0))
    scratch = s.mul(s.step(s.noise(skew, 1.0, 5, 0.6), 0.66, 0.70), s.step(s.noise(at, 1.9, 4), 0.46, 0.60))
    col = s.mix(s.mul(scratch, min(1.0, 0.3 + rust)), col, (0.34, 0.32, 0.30))
    edge = s.inv(s.vec("DOT_PRODUCT", n, flat, 1))
    ao = s.new("AmbientOcclusion", samples=6)
    ao.inputs["Distance"].default_value = 0.30
    nook = s.step(ao.outputs["AO"], 0.80, 0.25)
    h = s.add(s.add(s.noise(at, 1.8, 11, 0.74), s.mul(s.step(edge, 0.01, 0.10), 0.12)), s.mul(nook, 0.09))
    cut = 0.80 - 0.23 * rust
    eaten, halo = s.step(h, cut, cut + 0.025), s.step(h, cut - 0.07, cut + 0.01)
    if rust <= 0.0:
        eaten = halo = 0.0
    old = s.mix(s.step(s.noise(at, 17.0, 7, 0.75), 0.36, 0.64), (0.055, 0.020, 0.010), (0.34, 0.115, 0.028))
    col = s.mix(s.mul(halo, 0.55), col, s.vec("ADD", s.vec("SCALE", col, 0.40), (0.05, 0.018, 0.006)))
    col = s.mix(eaten, col, old)
    runs = s.mul(s.step(s.math("ABSOLUTE", up), 0.6, 0.3), s.step(s.noise(s.join(s.mul(x, 7.0), s.mul(y, 7.0), s.mul(z, 0.5)), 1.0, 4), 0.52, 0.72))
    col = s.mix(s.mul(runs, 0.75 * rust), col, s.vec("MULTIPLY", col, (0.42, 0.20, 0.10)))
    col = s.mix(s.mul(nook, 0.75), col, s.vec("MULTIPLY", col, look.get("dirt", (0.16, 0.13, 0.11))))
    dust = s.mul(s.step(up, 0.6, 0.98), s.step(s.noise(at, 2.7, 9, 0.7), 0.50, 0.72))
    col = s.mix(s.mul(dust, 0.40 * rust), col, look.get("dust", (0.085, 0.066, 0.050)))
    b, f = s.new("BsdfPrincipled"), s.new("Bump")
    f.inputs["Strength"].default_value, f.inputs["Distance"].default_value = 0.55, 0.018
    s.put(f.inputs["Height"], s.add(s.mul(eaten, s.noise(at, 24.0, 6, 0.75)), s.sub(s.mul(halo, 0.35), s.mul(scratch, 0.25))))
    s.put(f.inputs["Normal"], n)
    s.put(b.inputs["Base Color"], col)
    s.put(b.inputs["Roughness"], s.mix(s.sat(s.add(eaten, s.mul(dust, 0.7))), s.add(0.24, s.mul(bleach, 0.25)), 0.92))
    s.put(b.inputs["Metallic"], s.mul(s.inv(eaten), 0.15))
    s.put(b.inputs["Coat Weight"], s.mul(s.inv(s.sat(s.add(eaten, bleach))), 0.6))
    b.inputs["Coat Roughness"].default_value = 0.08
    s.put(b.inputs["Normal"], f.outputs[0])
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])


def shattered(m, tint, look):
    """Safety glass that's been hit: stars where something struck it, their cracks running out and round, crushed white in the middle of them (or
    gone altogether), and dark glass with the seats behind it in between."""
    s = Nodes(m.node_tree)
    s.n.clear()
    at = s.new("NewGeometry").outputs["Position"]
    x, y, z = s.split(at)[:3]
    flat = s.join(s.add(x, s.mul(z, 0.45)), s.add(y, s.mul(z, 0.8)), 0.0)     # (any pane, lying or standing, as if it lay flat)
    v = s.new("TexVoronoi")                                                    # (where it was struck: one place in every metre or so)
    v.voronoi_dimensions, v.feature = "2D", "F1"
    v.inputs["Scale"].default_value, v.inputs["Randomness"].default_value = 1.15, 0.9
    s.put(v.inputs["Vector"], flat)
    dx, dy = s.split(s.vec("SUBTRACT", flat, v.outputs["Position"]))[:2]
    off, own = v.outputs["Distance"], s.split(v.outputs["Color"])[0]
    far = s.mul(off, 1.0 / 1.15)
    wander = s.sub(s.noise(at, 7.0, 3), 0.5)
    turn = s.add(s.mul(s.math("ARCTAN2", dy, dx), 1.0 / 6.2832), s.mul(wander, 0.045))
    near0 = lambda a: s.math("ABSOLUTE", s.sub(s.math("FRACT", a), 0.5))                                           # noqa: E731 (0.5 on a line)
    wide = s.math("DIVIDE", 0.0040, s.math("MAXIMUM", far, 0.02))                # (as thin a line far out as near its middle)
    ray = lambda n, k: s.step(near0(s.add(s.mul(turn, float(n)), s.mul(s.sub(s.noise(at, 3.0, 2), 0.5), 0.8))), s.sub(0.5, s.mul(wide, n * k * 0.32)), 0.5)      # noqa: E731
    rays = s.math("MAXIMUM", ray(11, 1.3), s.mul(ray(23, 0.8), s.step(far, 0.36, 0.20)))
    ring_ = s.mul(s.step(near0(s.add(s.mul(s.math("POWER", far, 0.7), 11.0), s.add(s.mul(wander, 1.2), s.mul(turn, 0.6)))), 0.40, 0.49), s.step(far, 0.44, 0.12))
    ring_ = s.mul(ring_, s.step(s.noise(at, 9.0, 2), 0.40, 0.52))
    crushed = s.step(s.add(far, s.mul(wander, 0.10)), 0.13, 0.05)
    grains = s.step(s.cells(at, 70.0, "DISTANCE_TO_EDGE"), 0.10, 0.03)
    line = s.sat(s.add(s.math("MAXIMUM", s.mul(rays, 0.85), s.mul(ring_, 0.7)), s.mul(crushed, s.add(0.35, s.mul(grains, 0.65)))))
    hole = s.mul(s.step(own, 0.52, 0.54), s.step(s.add(far, s.mul(s.add(wander, s.mul(s.sub(s.math("FRACT", s.mul(turn, 11.0)), 0.5), 0.35)), 0.30)), 0.165, 0.150))
    seats = s.step(s.noise(s.join(s.mul(x, 2.4), s.mul(y, 2.4), s.mul(z, 3.2)), 1.0, 2), 0.50, 0.60)
    dust = s.step(s.noise(at, 4.0, 7, 0.7), 0.44, 0.80)
    glass_ = s.mix(s.mul(dust, 0.22), s.mix(s.mul(seats, 0.6), s.vec("SCALE", lin(tint), 0.10), (0.018, 0.015, 0.014)), (0.26, 0.26, 0.25))
    col = s.mix(line, glass_, (0.46, 0.56, 0.57))
    b = s.new("BsdfPrincipled")
    s.put(b.inputs["Base Color"], s.mix(hole, col, (0.004, 0.004, 0.005)))
    s.put(b.inputs["Roughness"], s.mix(hole, s.add(0.06, s.add(s.mul(dust, 0.2), s.mul(line, 0.4))), 0.9))
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])


def window(m, tint, look):
    """A car's glass: dark inside, the seats just to be made out, the sky across it in slanting bands."""
    s = Nodes(m.node_tree)
    s.n.clear()
    geo = s.new("NewGeometry").outputs
    at, up = geo["Position"], s.split(geo["Normal"])[2]
    x, y, z = s.split(at)[:3]
    t = s.add(s.add(s.mul(x, 0.95), s.mul(y, 0.62)), s.add(s.mul(z, 1.25), s.mul(s.noise(at, 1.2, 2), 0.10)))
    f = s.math("FRACT", s.mul(t, 0.72))
    band = lambda a, b_: s.mul(s.step(f, a, a + 0.015), s.step(f, b_, b_ - 0.015))                                  # noqa: E731
    sky = s.math("MAXIMUM", band(0.20, 0.40), s.mul(band(0.45, 0.51), 0.7))
    seats = s.step(s.noise(s.join(s.mul(x, 2.4), s.mul(y, 2.4), s.mul(z, 3.2)), 1.0, 2), 0.50, 0.58)
    dust = s.step(s.noise(at, 5.0, 7, 0.7), 0.46, 0.80)
    c = lin(tint)
    b = s.new("BsdfPrincipled")
    s.put(b.inputs["Base Color"], s.mix(s.mul(dust, 0.12), s.mix(s.mul(seats, 0.5), c, (0.020, 0.017, 0.016)), (0.30, 0.29, 0.28)))
    s.put(b.inputs["Roughness"], s.add(0.04, s.mul(dust, 0.22)))
    s.put(b.inputs["Emission Color"], (0.30, 0.42, 0.62))
    s.put(b.inputs["Emission Strength"], s.mul(s.mul(sky, s.add(0.45, s.mul(s.step(up, 0.0, 0.9), 0.55))), look.get("streaks", 0.10)))
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])


def fine_grain(s, kind, at, up, col, rough, look):
    """What a surface has when you come close: stone crazed and pitted, metal scratched and weeping rust, sand in ripples, a crust on snow.
    Not on the floor where the cards lie. -> its colour, how rough, and how high (in centimetres)"""
    x, y, z = s.split(at)[:3]
    off = s.math("MAXIMUM", s.step(away(s, at, look), 0.92, 1.10), s.step(z, 0.12, 0.30))
    if look.get("town"):
        off = 1.0
    high = 0.0
    if look.get("coarse"):                                     # (a city from the air: all of it that much bigger, or none of it would show)
        at = s.vec("SCALE", at, 1.0 / look["coarse"])
        x, y, z = s.split(at)[:3]
    if kind in ("rock", "blocks", "concrete", "plaster", "marble", "lava", "asphalt", "brick", "tiles"):
        w = s.vec("ADD", at, s.vec("SCALE", s.join(s.sub(s.noise(at, 2.4, 5), 0.5), s.sub(s.noise(s.vec("ADD", at, (5.0, 1.0, 0.0)), 2.4, 5), 0.5), s.sub(s.noise(s.vec("ADD", at, (0.0, 7.0, 2.0)), 2.4, 5), 0.5)), 0.7))
        much = {"rock": 1.0, "lava": 1.0, "concrete": 0.8, "plaster": 0.8, "blocks": 0.6}.get(kind, 0.35)
        for scale, thin, seen in ((0.9, 0.011, 0.40), (2.6, 0.016, 0.52)):
            line = s.mul(s.step(s.cells(w, scale, "DISTANCE_TO_EDGE"), thin, thin * 0.3), s.step(s.noise(at, 1.3 * scale, 5), seen, seen + 0.10))
            line = s.mul(s.mul(line, off), much)
            col = s.mix(s.mul(line, 0.88), col, s.vec("SCALE", col, 0.16))
            high = s.sub(high, s.mul(line, 1.6))
        pits = s.mul(s.mul(s.step(s.cells(s.vec("ADD", at, (3.0, 3.0, 3.0)), 9.0), 0.30, 0.14), s.step(s.noise(at, 2.1, 4), 0.50, 0.62)), s.mul(off, much))
        col = s.mix(s.mul(pits, 0.62), col, s.vec("SCALE", col, 0.34))
        high = s.sub(high, s.mul(pits, 1.2))
        if kind in ("rock", "lava"):                          # (the beds it was laid down in, and one side of a break paler than the other)
            beds = s.noise(s.join(s.mul(x, 0.35), s.mul(y, 0.35), s.mul(z, 4.2)), 1.0, 7, 0.68)
            col = s.vec("SCALE", col, s.add(0.62, s.mul(beds, 0.76)))
            high = s.add(high, s.mul(beds, 1.6))
        moss = look.get("moss")
        if moss and kind in ("rock", "blocks", "concrete", "brick"):
            f = s.mul(s.step(s.add(s.noise(at, 2.3, 9, 0.74), s.mul(up, 0.10)), 0.60, 0.66), off)
            col = s.mix(s.mul(f, 0.8), col, s.vec("SCALE", lin(moss), s.add(0.4, s.noise(at, 19.0, 5))))
            rough, high = s.mix(f, rough, 0.95), s.add(high, s.mul(f, s.noise(at, 30.0, 4)))
    elif kind in ("plates", "corrugated"):
        skew = s.join(s.add(s.mul(x, 1.6), s.mul(y, 0.8)), s.sub(s.mul(y, 40.0), s.mul(x, 12.0)), s.mul(z, 34.0))
        scratch = s.mul(s.step(s.noise(skew, 1.0, 5, 0.6), 0.64, 0.69), s.step(s.noise(at, 2.2, 4), 0.44, 0.58))
        col = s.mix(s.mul(scratch, 0.55), col, s.vec("ADD", s.vec("SCALE", col, 1.6), (0.05, 0.05, 0.05)))
        old = look.get("rust", 0.5)
        if old:
            h = s.add(s.noise(at, 2.9, 11, 0.76), s.mul(s.step(s.noise(s.join(s.mul(x, 8.0), s.mul(y, 8.0), s.mul(z, 0.7)), 1.0, 4), 0.5, 0.8), 0.10))
            f = s.step(h, 0.72 - 0.14 * old, 0.76 - 0.14 * old)
            col = s.mix(s.mul(f, 0.85), col, s.mix(s.step(s.noise(at, 20.0, 6, 0.75), 0.35, 0.65), (0.050, 0.018, 0.009), (0.27, 0.090, 0.022)))
            rough, high = s.mix(f, rough, 0.9), s.add(high, s.mul(f, s.mul(s.noise(at, 26.0, 5, 0.7), 0.6)))
    elif kind == "sand":
        q = s.vec("ADD", at, s.vec("SCALE", s.join(s.noise(at, 0.8, 4), s.noise(s.vec("ADD", at, (3.0, 0.0, 0.0)), 0.8, 4), 0.0), 1.6))
        wave = s.add(0.5, s.mul(s.math("SINE", s.mul(s.add(s.split(q)[1], s.mul(s.split(q)[0], 0.35)), 21.0)), 0.5))
        f = s.mul(s.mul(s.math("POWER", wave, 1.6), s.step(s.noise(at, 0.7, 4), 0.40, 0.58)), s.mul(off, s.step(up, 0.75, 0.95)))
        col = s.vec("SCALE", col, s.add(0.90, s.mul(f, 0.28)))
        high = s.mul(f, 2.4)
    elif kind == "snow":
        crust = s.noise(s.join(s.mul(x, 1.0), s.mul(y, 2.6), s.mul(z, 2.0)), 2.6, 8, 0.62)
        lip = s.step(crust, 0.52, 0.56)
        col = s.vec("MULTIPLY", col, s.mix(lip, (0.80, 0.88, 1.0), (1.04, 1.02, 1.0)))
        high = s.add(s.mul(lip, 2.6), s.mul(s.noise(at, 9.0, 5), 1.4))
        hole = s.step(s.cells(at, 3.4), 0.17, 0.08)
        col = s.mix(s.mul(hole, 0.35), col, s.vec("MULTIPLY", col, (0.45, 0.62, 0.86)))
        high = s.sub(high, s.mul(hole, 2.0))
    elif kind == "canvas":
        fold = s.noise(at, 3.2, 5, 0.55, 1.6)
        ridge = lambda scale, off_: s.math("POWER", s.inv(s.math("ABSOLUTE", s.sub(s.mul(s.noise(s.vec("ADD", at, (off_, 0.0, 0.0)), scale, 2, 0.5, 1.2), 2.0), 1.0))), 7.0)      # noqa: E731
        crease = s.sat(s.add(s.mul(ridge(3.4, 0.0), 0.55), s.mul(ridge(7.0, 3.0), 0.16)))
        col = s.vec("SCALE", col, s.mul(s.add(0.74, s.mul(fold, 0.52)), s.sub(1.12, s.mul(crease, 0.50))))
        f = s.step(s.noise(at, 1.7, 9, 0.72), 0.56, 0.62)
        col = s.mix(s.mul(f, 0.42), col, s.vec("SCALE", col, 0.45))
        high = s.sub(s.mul(fold, 3.0), s.mul(crease, 2.2))
    elif kind == "planks":                                    # (split along the grain, worm in it)
        worm = s.mul(s.step(s.cells(at, 21.0), 0.13, 0.08), s.step(s.noise(at, 1.6, 4), 0.54, 0.62))
        col = s.mix(s.mul(s.mul(worm, off), 0.8), col, s.vec("SCALE", col, 0.15))
        f = s.mul(s.step(s.noise(at, 0.9, 8, 0.7), 0.52, 0.66), off)
        col = s.mix(s.mul(f, 0.30), col, s.vec("SCALE", s.vec("DOT_PRODUCT", col, (0.3, 0.6, 0.1), 1), 1.5))      # (greyed)
        high = s.sub(0.0, s.mul(worm, 1.0))
    return col, rough, high


def away(s, at, look):
    """How far it is from the middle of the table, as the crow flies over an oval as wide as the board (1: its edge)."""
    x, y, _ = s.split(at)[:3]
    mx, my, rx, ry = look.get("oval", (-0.4, 1.4, 6.3, 5.7))
    return s.vec("LENGTH", s.join(s.math("DIVIDE", s.sub(x, mx), rx), s.math("DIVIDE", s.sub(y, my), ry), 0.0), None, 1)


def ground(s, kind, at, up, col, rough, look):
    """What the years have done to a floor: flecks and stains, cracks (with something burning in them, some places), and
    what's drifted in from the sides (look["drift"]: which surface, tint, from where to where, out from the middle)."""
    level = s.mul(s.step(up, 0.8, 0.95), s.step(s.split(at)[2], 0.4, 0.25))
    g = look.get("ground", {})
    fleck = s.step(s.noise(at, 5.5, 9, 0.78), 0.55, 0.60)
    light = s.step(s.noise(s.vec("ADD", at, (7.0, 3.0, 0.0)), 8.0, 9, 0.8), 0.60, 0.64)
    k = g.get("fleck", 0.45)
    col = s.vec("SCALE", col, s.sub(1.0, s.mul(s.mul(fleck, level), k)))
    col = s.vec("SCALE", col, s.add(1.0, s.mul(s.mul(light, level), k * 0.9)))
    if g.get("tint"):                                         # (all of it pulled to one colour: how much, which)
        f, c = g["tint"]
        grey = s.vec("DOT_PRODUCT", col, (0.3, 0.6, 0.1), 1)
        col = s.mix(s.mul(level, f), col, s.vec("SCALE", lin(c), s.mul(grey, g.get("lift", 4.0))))
    for scale, size, colour, much in g.get("stains", ()):
        h = s.noise(s.vec("ADD", at, (scale * 9.1, size * 17.0, 0.0)), scale, 8, 0.66)
        f = s.mul(s.mul(s.step(h, size, size + 0.05), level), much)
        col = s.mix(f, col, s.vec("MULTIPLY", s.vec("SCALE", col, 0.35), (1.0, 1.0, 1.0)) if colour is None else s.vec("SCALE", lin(colour), s.add(0.6, s.noise(at, 9.0, 5))))
    lit = hot = None
    for c in g.get("cracks", ()):
        warp = s.vec("ADD", at, s.vec("SCALE", s.join(s.sub(s.noise(at, 1.1, 5), 0.5), s.sub(s.noise(s.vec("ADD", at, (9.0, 0.0, 0.0)), 1.1, 5), 0.5), 0.0), c.get("warp", 0.9)))
        flat = s.join(s.split(warp)[0], s.split(warp)[1], 0.0)
        d = s.cells(flat, c["scale"], "DISTANCE_TO_EDGE")
        w = s.mul(s.step(s.noise(at, 0.8, 6, 0.7), c.get("from", 0.42), c.get("from", 0.42) + 0.2), c["wide"])
        w = s.add(w, s.mul(s.sub(s.noise(at, 14.0, 4), 0.5), s.mul(w, 0.9)))
        line = s.mul(s.sat(s.step(s.math("DIVIDE", d, s.add(w, 1e-4)), 1.0, 0.55)), level)
        line = s.mul(line, s.step(w, 0.0, c["wide"] * 0.12))
        near = s.mul(s.step(s.math("DIVIDE", d, s.add(s.mul(w, 4.0), 1e-4)), 1.0, 0.0), level)
        col = s.mix(s.mul(near, 0.45), col, s.vec("SCALE", lin(c["ink"]), 0.35) if c.get("ink") else s.vec("SCALE", col, 0.4))
        col = s.mix(line, col, lin(c["ink"]) if c.get("ink") else (0.004, 0.003, 0.004))
        if c.get("glow"):
            out = away(s, at, look)
            f = s.step(s.add(s.noise(at, 0.5, 4), s.mul(s.sub(out, 1.0), c.get("out", 0.5))), c.get("lit", 0.52), c.get("lit", 0.52) + 0.18)
            core = s.mul(s.mul(line, f), c.get("power", 4.0))
            halo = s.mul(s.mul(s.math("POWER", near, 2.5), f), c.get("power", 4.0) * 0.05)
            e = s.vec("ADD", s.vec("SCALE", s.mix(s.mul(line, c.get("core", 0.4)), lin(c["glow"]), (1.0, 0.75, 0.4)), core), s.vec("SCALE", lin(c["glow"]), halo))
            lit = e if lit is None else s.vec("ADD", lit, e)
            hot = s.sat(s.mul(line, f)) if hot is None else s.sat(s.add(hot, s.mul(line, f)))
    for d in g.get("drift", ()):
        if d["on"] == kind:
            continue
        out = s.add(away(s, at, look), s.mul(s.sub(s.noise(at, d.get("scale", 1.3), 9, 0.72), 0.5), d.get("torn", 0.9)))
        f = s.mul(s.step(out, d["from"], d["to"]), level)
        cc = three_ways(s, at, s.join(0.0, 0.0, 1.0), d["on"] + "_color", 1.6)[0]
        cc = s.vec("SCALE", s.vec("MULTIPLY", cc, [v * 2.0 for v in lin(d["tint"])]), s.add(0.62, s.mul(s.noise(at, 5.0, 6), 0.76)))
        f = s.mul(f, d.get("much", 1.0))
        col, rough = s.mix(f, col, cc), s.mix(f, rough, 0.9)
    if look.get("rest"):                                      # (walls and all that stands: held down, so the floor's what's lit)
        col = s.vec("SCALE", col, s.add(s.mul(level, 1.0 - look["rest"]), look["rest"]))
    return col, rough, lit, hot


def sky(m, name, look):
    """A floor that's a mirror with a sky in it: "Sky|dark|cloud|bright". The clouds keep to its edges; stars."""
    s = Nodes(m.node_tree)
    s.n.clear()
    at = s.new("NewGeometry").outputs["Position"]
    dark, cloud, bright = (lin(c) for c in name.split("|")[1:4])
    out = away(s, at, look)
    w = s.vec("ADD", at, s.vec("SCALE", s.join(s.noise(at, 0.5, 6), s.noise(s.vec("ADD", at, (5.0, 2.0, 0.0)), 0.5, 6), 0.0), 2.2))
    h = s.add(s.noise(w, 0.42, 10, 0.62), s.mul(s.math("MINIMUM", s.sub(out, 1.0), look.get("most", 0.6)), look.get("gather", 0.34)))
    c1, c2, c3 = s.step(h, 0.46, 0.70), s.math("POWER", s.step(h, 0.54, 0.82), 1.6), s.math("POWER", s.step(h, 0.64, 0.98), 2.2)
    e = s.vec("ADD", s.vec("SCALE", cloud, s.mul(c1, 0.16)), s.vec("ADD", s.vec("SCALE", cloud, s.mul(c2, 0.75)), s.vec("SCALE", bright, s.mul(c3, 1.7))))
    for scale, cut, p in ((3.2, 0.045, 2.2), (6.5, 0.055, 1.1), (1.3, 0.034, 6.0)):
        d = s.cells(s.vec("ADD", at, (scale, 0.0, 0.0)), scale)
        n = s.new("TexVoronoi", feature="F1")
        s.put(n.inputs["Vector"], s.vec("ADD", at, (scale, 0.0, 0.0)))
        n.inputs["Scale"].default_value = scale
        pick = s.step(s.split(n.outputs["Color"])[0], 0.45, 0.5)
        e = s.vec("ADD", e, s.vec("SCALE", s.mix(s.split(n.outputs["Color"])[1], bright, (1.0, 0.9, 0.8)), s.mul(s.mul(s.step(d, cut, cut * 0.3), pick), p)))
    b = s.new("BsdfPrincipled")
    s.put(b.inputs["Base Color"], s.vec("SCALE", dark, s.add(0.5, s.noise(at, 1.2, 6))))
    s.put(b.inputs["Roughness"], s.add(0.04, s.mul(s.step(s.noise(at, 3.0, 8, 0.7), 0.5, 0.7), 0.25)))
    b.inputs["Specular IOR Level"].default_value = look.get("gloss", 0.8)
    s.put(b.inputs["Emission Color"], s.vec("ADD", e, s.vec("SCALE", dark, 0.35)))
    b.inputs["Emission Strength"].default_value = look.get("stars", 1.0)
    tell(s, "wet", 0.0)
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])


def pane(m, tint, look):
    """Thick glass to walk on: grimy, scratched, whatever's lit under it showing through."""
    s = Nodes(m.node_tree)
    s.n.clear()
    at = s.new("NewGeometry").outputs["Position"]
    b = s.new("BsdfPrincipled")
    x, y, _ = s.split(at)[:3]
    grime = s.mul(s.step(s.noise(at, 0.75, 11, 0.72), 0.40, 0.86), 0.62)
    skew = s.join(s.add(s.mul(x, 1.4), s.mul(y, 0.6)), s.sub(s.mul(y, 30.0), s.mul(x, 11.0)), 0.0)
    grime = s.sat(s.add(grime, s.mul(s.mul(s.step(s.noise(skew, 1.0, 5, 0.6), 0.66, 0.70), s.step(s.noise(at, 1.7, 4), 0.46, 0.60)), 0.35)))      # (scuffed)
    s.put(b.inputs["Base Color"], s.mix(grime, [0.25 + 0.75 * v for v in lin(tint)], s.vec("SCALE", lin(tint), 0.42)))
    s.put(b.inputs["Roughness"], s.mix(grime, 0.03, 0.4))
    s.put(b.inputs["Transmission Weight"], s.sub(0.97, s.mul(grime, 0.55)))
    b.inputs["IOR"].default_value = 1.12
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])


def turned(m, tint, look):
    """Brass turned on a lathe: rings round the middle of the table, and the light running across them."""
    s = Nodes(m.node_tree)
    s.n.clear()
    at = s.new("NewGeometry").outputs["Position"]
    x, y, _ = s.split(at)[:3]
    r = s.vec("LENGTH", s.join(s.sub(x, 0.0), s.sub(y, 1.2), 0.0), None, 1)
    a = s.math("ARCTAN2", s.sub(y, 1.2), x)
    line = s.noise(s.join(s.mul(r, 26.0), s.mul(a, 0.5), 0.0), 1.0, 5, 0.75)
    old = s.step(s.noise(at, 1.1, 10, 0.72), 0.47, 0.66)
    pit = s.step(s.noise(at, 9.0, 8, 0.75), 0.58, 0.64)
    col = s.vec("SCALE", lin(tint), s.add(0.55, s.mul(line, 0.7)))
    col = s.mix(s.mul(old, 0.4), col, s.vec("MULTIPLY", col, (0.34, 0.26, 0.2)))
    col = s.mix(s.mul(pit, 0.5), col, (0.05, 0.035, 0.02))
    # (a dial cut into it: rings, and a mark for every minute round the outside, where no card lies)
    cut_ = None
    for where, wide in ((1.55, 0.010), (3.10, 0.010), (3.18, 0.006), (4.02, 0.012), (4.52, 0.012)):
        e = s.step(s.math("ABSOLUTE", s.sub(r, where)), wide, wide * 0.4)
        cut_ = e if cut_ is None else s.math("MAXIMUM", cut_, e)
    for n, wide, a0, a1 in ((60, 0.014, 4.30, 4.50), (12, 0.034, 4.08, 4.50)):
        t = s.mul(s.sub(s.math("FRACT", s.add(s.math("DIVIDE", s.mul(a, n), 6.283185), 0.5)), 0.5), 6.283185 / n)
        e = s.mul(s.step(s.mul(s.math("ABSOLUTE", t), r), wide, wide * 0.5), s.mul(s.step(r, a0, a0 + 0.01), s.step(r, a1, a1 - 0.01)))
        cut_ = s.math("MAXIMUM", cut_, e)
    col = s.mix(s.mul(cut_, 0.72), col, (0.030, 0.018, 0.010))
    b = s.new("BsdfPrincipled")
    s.put(b.inputs["Base Color"], col)
    b.inputs["Metallic"].default_value = 0.9
    s.put(b.inputs["Roughness"], s.add(0.40, s.add(s.mul(old, 0.10), s.mul(s.sub(line, 0.5), 0.2))))
    b.inputs["Anisotropic"].default_value = 0.75
    t = s.new("Tangent", direction_type="RADIAL", axis="Z")
    s.t.links.new(t.outputs[0], b.inputs["Tangent"])
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])


def molten(s, at, p):
    """Lava: plates of black crust adrift on it, red in the seams between them, yellow where it's open and running."""
    x, y, z = s.split(at)[:3]
    q = s.join(x, y, s.mul(z, 0.45))
    q = s.vec("ADD", q, s.vec("SCALE", s.join(s.sub(s.noise(q, 0.9, 5), 0.5), s.sub(s.noise(s.vec("ADD", q, (7.0, 2.0, 0.0)), 0.9, 5), 0.5), 0.0), 1.5))
    run = s.noise(q, 0.75, 6, 0.55, 0.9)
    seam = None
    for scale, wide, much in ((1.5, 0.15, 0.92), (3.9, 0.10, 0.60)):
        e = s.mul(s.math("POWER", s.step(s.cells(q, scale, "DISTANCE_TO_EDGE"), wide, 0.0), 1.5), much)
        seam = e if seam is None else s.math("MAXIMUM", seam, e)
    open_ = s.step(run, 0.50, 0.70)
    heat = s.sat(s.add(s.math("MAXIMUM", s.mul(seam, s.add(0.55, s.mul(run, 0.7))), s.mul(open_, s.add(0.62, s.mul(s.noise(q, 3.2, 6, 0.6, 1.4), 0.5)))), s.mul(s.step(run, 0.36, 0.52), 0.20)))
    c = s.mix(s.step(heat, 0.10, 0.45), (0.30, 0.012, 0.002), (1.0, 0.09, 0.006))
    c = s.mix(s.step(heat, 0.42, 0.78), c, (1.0, 0.27, 0.022))
    c = s.mix(s.step(heat, 0.76, 1.0), c, (1.0, 0.55, 0.13))
    b, f = s.new("BsdfPrincipled"), s.new("Bump")
    crust = s.noise(at, 7.0, 8, 0.72)
    s.put(b.inputs["Base Color"], s.vec("SCALE", (0.050, 0.034, 0.030), s.add(0.4, s.mul(crust, 1.4))))
    b.inputs["Roughness"].default_value = 0.62
    f.inputs["Strength"].default_value, f.inputs["Distance"].default_value = 0.9, 0.06
    s.put(f.inputs["Height"], s.sub(crust, s.mul(heat, 1.6)))
    s.put(b.inputs["Normal"], f.outputs[0])
    s.put(b.inputs["Emission Color"], c)
    s.put(b.inputs["Emission Strength"], s.mul(s.add(s.mul(heat, 0.9), s.mul(s.math("POWER", heat, 3.0), 2.6)), p))
    tell(s, "hot", s.sat(s.mul(heat, 1.3)))
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])


def looking_glass(s, at, c, p):
    """A mirror: it gives back whatever's in front of it, bent a little, gone at the edges; something moves in it that isn't in the room."""
    b, f = s.new("BsdfPrincipled"), s.new("Bump")
    fox = s.step(s.noise(at, 2.3, 10, 0.74), 0.58, 0.72)
    s.put(b.inputs["Base Color"], s.mix(s.mul(fox, 0.7), (0.80, 0.74, 0.96), (0.10, 0.07, 0.16)))
    b.inputs["Metallic"].default_value = 1.0
    s.put(b.inputs["Roughness"], s.add(0.025, s.mul(fox, 0.35)))
    crack = s.mul(s.step(s.cells(s.vec("ADD", at, s.vec("SCALE", s.join(s.noise(at, 2.0, 3), 0.0, s.noise(at, 2.6, 3)), 0.5)), 0.85, "DISTANCE_TO_EDGE"), 0.012, 0.003), s.step(s.noise(at, 0.8, 3), 0.44, 0.52))
    f.inputs["Strength"].default_value, f.inputs["Distance"].default_value = 0.25, 0.03
    s.put(f.inputs["Height"], s.sub(s.noise(at, 1.3, 3, 0.4), s.mul(crack, 2.0)))
    s.put(b.inputs["Normal"], f.outputs[0])
    h = s.noise(at, 0.9, 7, 0.60, 1.8)
    s.put(b.inputs["Emission Color"], s.mix(crack, s.mix(s.step(h, 0.5, 0.8), c, [min(1.0, v * 0.6 + 0.35) for v in c]), (0.85, 0.7, 1.0)))
    s.put(b.inputs["Emission Strength"], s.add(s.mul(s.math("POWER", h, 4.0), p * 1.5), s.mul(crack, p * 1.6)))
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])


def glow(m, colour, power, kind, look):
    s = Nodes(m.node_tree)
    s.n.clear()
    at = s.new("NewGeometry").outputs["Position"]
    c = lin(colour)
    e = s.new("Emission")
    p = power * look.get("glow", 2.2)
    if kind == "lava":
        molten(s, at, p)
        return
    elif kind == "mirror":
        looking_glass(s, at, c, p)
        return
    elif kind == "tank":                                       # (cloudy, darker at the top, strings of bubbles going up through it)
        x, y, z = s.split(at)[:3]
        h = s.noise(at, 1.5, 7, 0.62, 1.6)
        ball = s.math("MAXIMUM", s.step(s.cells(s.join(x, y, s.mul(z, 0.9)), 5.5), 0.13, 0.09), s.step(s.cells(s.join(s.add(x, 3.0), y, z), 12.0), 0.16, 0.10))
        ball = s.mul(ball, s.step(s.noise(s.join(s.mul(x, 2.0), s.mul(y, 2.0), s.mul(z, 0.25)), 1.0, 3), 0.48, 0.60))
        s.put(e.inputs[0], s.mix(s.math("MAXIMUM", s.step(h, 0.50, 0.80), ball), c, [min(1.0, v * 0.6 + 0.26) for v in c]))
        s.put(e.inputs[1], s.mul(s.add(s.add(0.10, s.mul(s.math("POWER", h, 3.0), 2.5)), s.mul(ball, 0.9)), p))
    elif kind == "paper":                                      # (a paper lantern: the flame shows through where the paper's turned to us, the edges deep in colour, the sheet's fibres and the smoke of old candles in it)
        geo = s.new("NewGeometry").outputs
        face = s.math("ABSOLUTE", s.vec("DOT_PRODUCT", geo["Normal"], geo["Incoming"], 1))
        x, y, z = s.split(at)[:3]
        pulp, soot = s.noise(s.join(s.mul(x, 2.0), s.mul(y, 2.0), s.mul(z, 9.0)), 7.0, 6, 0.70), s.noise(at, 5.0, 5, 0.6, 0.8)
        heart = s.math("POWER", s.step(face, 0.30, 1.0), 1.7)
        deep, core = [v * k for v, k in zip(c, (0.55, 0.24, 0.20))], [min(1.0, v * 0.75 + k) for v, k in zip(c, (0.30, 0.24, 0.05))]
        s.put(e.inputs[0], s.mix(s.sat(s.add(s.mul(heart, 0.9), s.mul(s.sub(pulp, 0.5), 0.5))), s.mix(s.step(face, 0.05, 0.5), deep, c), core))
        s.put(e.inputs[1], s.mul(s.mul(s.add(0.10, s.mul(heart, 0.52)), s.add(0.55, s.mul(s.mul(pulp, soot), 1.8))), p))
    elif kind == "portal":
        h = s.noise(at, 0.9, 7, 0.62, 1.6)
        s.put(e.inputs[0], s.mix(s.step(h, 0.45, 0.75), c, [min(1.0, v * 0.4 + 0.55) for v in c]))
        s.put(e.inputs[1], s.mul(s.math("POWER", h, 3.0), p * 4.0))
    else:
        s.put(e.inputs[0], c)
        e.inputs[1].default_value = p
        if look.get("soft") and power < 1.0:                   # (light in the flesh of a thing, not a sign: wet skin, blotched and pitted, deeper in colour where it turns away)
            geo, b, f = s.new("NewGeometry").outputs, s.new("BsdfPrincipled"), s.new("Bump")
            spots, pits = s.noise(geo["Position"], 2.4, 7, 0.68, 1.2), s.cells(geo["Position"], 9.0)
            face = s.math("ABSOLUTE", s.vec("DOT_PRODUCT", geo["Normal"], geo["Incoming"], 1))
            deep, pale = [v * k for v, k in zip(c, (0.34, 0.20, 0.42))], [min(1.0, v * 0.86 + 0.10) for v in c]
            skin = s.mix(s.step(spots, 0.36, 0.66), deep, c)
            skin = s.mix(s.mul(s.step(spots, 0.60, 0.80), s.step(face, 0.35, 0.95)), skin, pale)
            s.put(b.inputs["Base Color"], skin)
            s.put(b.inputs["Roughness"], s.add(0.24, s.mul(spots, 0.30)))
            f.inputs["Strength"].default_value, f.inputs["Distance"].default_value = 0.40, 0.03
            s.put(f.inputs["Height"], s.add(spots, s.mul(pits, 0.6)))
            s.put(b.inputs["Normal"], f.outputs[0])
            s.put(b.inputs["Emission Color"], skin)
            s.put(b.inputs["Emission Strength"], s.mul(s.add(0.22, s.mul(s.math("POWER", face, 1.4), 0.78)), s.mul(s.add(0.45, s.mul(s.step(pits, 0.0, 0.5), 0.55)), p * 0.95)))
            s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])
            return
        if look.get("soft") is True:
            geo = s.new("NewGeometry").outputs
            round_ = s.add(0.30, s.mul(s.step(s.split(geo["Normal"])[2], -0.3, 1.0), 0.70))
            s.put(e.inputs[1], s.mul(s.mul(round_, s.add(0.45, s.mul(s.noise(geo["Position"], 3.2, 7, 0.68), 1.1))), p))
        dim = look.get("dim", {}).get(colour, look.get("glare", 1.0))
        if dim < 1.0:                      # (how much of it shows in what shines: a whole dial in a brass floor is a blot)
            s.put(e.inputs[1], s.mul(s.sub(1.0, s.mul(s.new("LightPath").outputs["Is Glossy Ray"], 1.0 - dim)), p))
    s.t.links.new(e.outputs[0], s.new("OutputMaterial").inputs[0])


def front(m, tint, look):
    """A building's front: concrete, rows of windows, some lit."""
    s = Nodes(m.node_tree)
    s.n.clear()
    geo = s.new("NewGeometry")
    x, y, z = s.split(geo.outputs["Position"])[:3]
    n = s.vec("ABSOLUTE", geo.outputs["Normal"])
    nx, ny, nz = s.split(n)[:3]
    wide, high = look.get("window", (1.7, 2.7))
    u = s.math("DIVIDE", s.mix(s.step(nx, 0.5, 0.51), x, y), wide)
    v = s.math("DIVIDE", z, high)
    fu, fv = s.math("FRACT", u), s.math("FRACT", v)
    inside = s.mul(s.mul(s.step(fu, 0.19, 0.2), s.step(fu, 0.81, 0.8)), s.mul(s.step(fv, 0.23, 0.24), s.step(fv, 0.87, 0.86)))
    side = s.step(nz, 0.5, 0.4)
    line = lambda c, where, w_: s.step(s.math("ABSOLUTE", s.sub(c, where)), w_, w_ * 0.6)                       # noqa: E731
    bar = s.math("MAXIMUM", line(fu, 0.5, 0.020), line(fv, 0.60, 0.012))
    glass_ = s.mul(inside, side)
    pane = s.mul(glass_, s.inv(bar))
    block = s.math("FLOOR", s.math("DIVIDE", s.add(x, y), 5.3 * wide))

    def rnd(k):
        w = s.new("TexWhiteNoise", noise_dimensions="3D")
        s.put(w.inputs[0], s.join(s.math("FLOOR", u), s.math("FLOOR", v), s.add(s.mul(block, 7.0), k)))
        return w.outputs[0]
    r1, r2, r3, r4, r5 = (rnd(k) for k in (0.0, 1.0, 2.0, 3.0, 4.0))
    lit = s.mul(s.step(r1, 0.62, 0.63), pane)
    # Who's in: a blind part of the way down, curtains, the light on the ceiling, furniture, now and then somebody at the window
    drop = s.sub(0.86, s.mul(s.mul(r3, s.step(r4, 0.45, 0.46)), 0.50))
    blind = s.mul(s.step(fv, drop, s.add(drop, 0.012)), s.add(0.55, s.mul(s.step(s.math("FRACT", s.mul(v, 26.0)), 0.3, 0.6), 0.25)))
    drape = s.mul(s.step(s.math("ABSOLUTE", s.sub(fu, 0.5)), s.add(0.15, s.mul(r5, 0.13)), s.add(0.17, s.mul(r5, 0.13))), s.add(0.35, s.mul(s.math("FRACT", s.mul(u, 24.0)), 0.25)))
    room = s.mul(s.add(0.42, s.mul(s.step(fv, 0.25, 0.86), 0.75)), s.add(0.45, s.mul(s.step(s.noise(s.join(s.mul(u, 6.0), s.mul(v, 4.0), block), 1.0, 3), 0.62, 0.50), 0.55)))
    much = s.mix(s.step(fv, drop, s.add(drop, 0.012)), room, blind)
    much = s.mix(s.mul(s.step(s.math("ABSOLUTE", s.sub(fu, 0.5)), s.add(0.15, s.mul(r5, 0.13)), s.add(0.17, s.mul(r5, 0.13))), s.step(r3, 0.35, 0.36)), much, drape)
    px, py = s.math("DIVIDE", s.sub(fu, s.add(0.36, s.mul(r2, 0.28))), 0.62), s.sub(fv, 0.24)
    head = s.step(s.vec("LENGTH", s.join(px, s.mul(s.sub(py, 0.245), 1.25), 0.0), None, 1), 0.060, 0.052)
    body = s.mul(s.step(s.math("ABSOLUTE", px), s.sub(0.125, s.mul(s.step(py, 0.12, 0.20), 0.06)), s.sub(0.115, s.mul(s.step(py, 0.12, 0.20), 0.06))), s.step(py, 0.195, 0.185))
    much = s.mul(much, s.inv(s.mul(s.mul(s.math("MAXIMUM", head, body), s.step(r5, 0.80, 0.81)), 0.9)))
    lamp = s.mix(s.step(r2, 0.66, 0.67), s.mix(r4, (1.0, 0.42, 0.12), (1.0, 0.62, 0.30)), s.mix(s.step(r4, 0.62, 0.63), (0.36, 0.60, 1.0), s.mix(s.step(r3, 0.5, 0.51), (1.0, 0.10, 0.45), (0.10, 0.85, 0.80))))
    # The wall between: a sill under each, a course at every floor, dirt run down it
    at_ = geo.outputs["Position"]
    sill = s.mul(s.mul(s.step(fu, 0.15, 0.16), s.step(fu, 0.85, 0.84)), s.mul(s.step(fv, 0.17, 0.18), s.step(fv, 0.235, 0.225)))
    proud = s.mul(s.math("MAXIMUM", sill, s.step(fv, 0.055, 0.045)), side)
    runs = s.step(s.noise(s.join(s.mul(x, 2.2), s.mul(y, 2.2), s.mul(z, 0.16)), 1.0, 5), 0.48, 0.74)
    k = look.get("front", 0.12)
    col = s.vec("SCALE", lin(tint), s.mul(s.add(k, s.mul(s.noise(at_, 0.6, 6), k * 1.7)), s.sub(1.0, s.mul(runs, 0.5))))
    col = s.vec("SCALE", col, s.add(1.0, s.mul(proud, 0.9)))
    b, f = s.new("BsdfPrincipled"), s.new("Bump")
    f.inputs["Strength"].default_value, f.inputs["Distance"].default_value = 0.8, 0.10
    s.put(f.inputs["Height"], s.add(s.sub(proud, glass_), s.mul(s.noise(at_, 6.0, 5, 0.7), 0.15)))
    s.put(b.inputs["Normal"], f.outputs[0])
    s.put(b.inputs["Base Color"], s.mix(glass_, col, s.mix(bar, (0.010, 0.012, 0.020), (0.03, 0.028, 0.034))))
    s.put(b.inputs["Roughness"], s.mix(pane, 0.85, 0.1))
    s.put(b.inputs["Emission Color"], lamp)
    s.put(b.inputs["Emission Strength"], s.mul(lit, s.mul(s.mul(much, s.add(0.35, s.mul(s.mul(r2, r2), 1.1))), look.get("lit", 3.0))))
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])


def facade(m, style, kind, tint, colour, look):
    """The front of one of Story Mode's buildings (make_city.py: its UVs count windows across and floors up): somebody's in behind some of them.
    colour: its district's, which a few of its windows have. Says which window is which ("who"), so they can come on one by one."""
    s = Nodes(m.node_tree)
    s.n.clear()
    geo = s.new("NewGeometry").outputs
    at, n = geo["Position"], geo["Normal"]
    u, v, _ = s.split(s.new("UVMap").outputs[0])[:3]
    iu, iv, fu, fv = s.math("FLOOR", u), s.math("FLOOR", v), s.math("FRACT", u), s.math("FRACT", v)

    def rnd(k, x=None, y=None):
        w = s.new("TexWhiteNoise", noise_dimensions="3D")
        s.put(w.inputs[0], s.join(iu if x is None else x, iv if y is None else y, k + 0.5))
        return w.outputs[0]

    def box(a, b, c, d, e=0.012):
        return s.mul(s.mul(s.step(fu, a, a + e), s.step(fu, b, b - e)), s.mul(s.step(fv, c, c + e), s.step(fv, d, d - e)))

    def line(x, where, wide):
        return s.step(s.math("ABSOLUTE", s.sub(x, where)), wide, wide * 0.6)

    either = lambda a, b: s.math("MAXIMUM", a, b)                       # noqa: E731
    r, r2, r3 = rnd(1), rnd(2), rnd(3)
    late = rnd(4, s.math("FLOOR", s.math("DIVIDE", u, 32.0)))            # (a whole floor working late)
    proud, cold = 0.0, 0.80
    if style == "punched":
        pane, bar, share = box(0.24, 0.76, 0.24, 0.82), either(line(fu, 0.5, 0.022), line(fv, 0.55, 0.016)), 0.36
        proud = either(box(0.15, 0.85, 0.17, 0.235), box(0.17, 0.83, 0.83, 0.90))
    elif style == "glass":
        pane, bar, share, cold = box(0.03, 0.97, 0.20, 0.985), line(fv, 0.74, 0.012), s.add(0.14, s.mul(s.step(late, 0.55, 0.56), 0.62)), 0.45
    elif style == "ribbon":
        pane, bar, share, cold = box(-0.1, 1.1, 0.34, 0.80), either(line(fu, 0.0, 0.035), line(fu, 1.0, 0.035)), s.add(0.24, s.mul(s.step(late, 0.6, 0.61), 0.35)), 0.45
        proud = box(-0.1, 1.1, 0.28, 0.33)
    elif style == "shop":
        pane, bar, share = box(0.06, 0.94, 0.10, 0.72), line(fu, 0.5, 0.016), 0.80
    else:
        x = s.math("ABSOLUTE", s.sub(fu, 0.5))
        arch = s.mul(0.20, s.math("SQRT", s.sat(s.sub(1.0, s.math("POWER", s.sat(s.math("DIVIDE", s.sub(fv, 0.62), 0.28)), 1.6)))))
        pane = s.mul(s.step(s.sub(arch, x), 0.0, 0.012), s.step(fv, 0.14, 0.15))
        bar = either(s.step(x, 0.02, 0.012), line(s.math("FRACT", s.mul(fv, 5.0)), 0.5, 0.05))
        proud, share = s.mul(s.mul(s.step(s.sub(s.add(arch, 0.07), x), 0.0, 0.012), s.step(fv, 0.09, 0.10)), s.inv(pane)), 0.68
    awake = s.step(r, s.sub(1.0, share), s.sub(1.002, share))
    clan = lin(colour)
    lamp = s.mix(s.step(r3, cold, cold + 0.01), (1.0, 0.50, 0.17), (0.36, 0.62, 1.0))
    if style == "shop":
        lamp = s.mix(s.step(r3, 0.45, 0.46), (1.0, 0.58, 0.24), s.mix(s.step(r2, 0.6, 0.61), clan, (0.25, 0.7, 1.0)))
        much = s.mul(s.add(0.8, s.mul(r2, 1.0)), s.mul(s.add(0.5, s.mul(fv, 0.9)), s.add(0.62, s.mul(rnd(9, s.math("FLOOR", s.mul(u, 9.0)), s.math("FLOOR", s.mul(v, 5.5))), 0.6))))
    elif style == "gothic":
        bit = rnd(6, s.math("FLOOR", s.mul(u, 14.0)), s.math("FLOOR", s.mul(v, 26.0)))
        lamp = s.mix(s.step(bit, 0.75, 0.76), s.mix(s.step(bit, 0.4, 0.41), (0.55, 0.03, 0.8), (0.05, 0.10, 1.0)), (1.0, 0.25, 0.02))
        much = s.add(0.5, s.mul(bit, 1.2))
    else:
        lamp = s.mix(s.mul(s.step(rnd(5), 0.90, 0.91), 0.85), lamp, clan)
        blind = s.mul(s.step(rnd(7), 0.55, 0.56), s.step(fv, s.sub(0.84, s.mul(rnd(8), 0.45)), s.sub(0.85, s.mul(rnd(8), 0.45))))
        much = s.mul(s.add(0.30, s.mul(s.mul(r2, r2), 1.25)), s.mix(blind, s.add(0.55, s.mul(fv, 0.8)), 0.42))
        inside = s.step(s.noise(s.join(s.mul(u, 5.0), s.mul(v, 3.0), 0.0), 1.0, 3), 0.62, 0.52)      # (what stands in the room)
        much = s.mul(much, s.add(0.45, s.mul(inside, 0.55)))
    glow = s.mul(s.mul(awake, pane), s.mul(s.inv(s.mul(bar, 0.9)), much))
    name = 0.0
    if style == "shop":                                                 # (its name over the window)
        name = s.mul(box(0.10, 0.90, 0.79, 0.95), s.step(rnd(12), 0.35, 0.36))
        letter = s.mul(s.step(s.math("FRACT", s.mul(u, 13.0)), 0.22, 0.28), s.mul(s.step(rnd(13, s.math("FLOOR", s.mul(u, 13.0))), 0.25, 0.26), s.mul(s.step(fv, 0.825, 0.83), s.step(fv, 0.915, 0.91))))
        lamp = s.mix(name, lamp, s.mix(0.5, clan, s.new("TexWhiteNoise", noise_dimensions="3D").outputs[1]))
        glow = s.add(glow, s.mul(name, s.add(0.12, s.mul(letter, 2.2))))
    glass_ = s.mul(pane, s.inv(bar))
    c = three_ways(s, at, n, kind + "_color", 2.6)[0]
    col = s.vec("SCALE", s.vec("MULTIPLY", c, [min(2.0, x * 2.0) for x in lin(tint)]), s.add(0.66, s.mul(s.noise(at, 0.30, 6, 0.7), 0.68)))
    ao = s.new("AmbientOcclusion", samples=6)
    ao.inputs["Distance"].default_value = 2.4
    x, y, z = s.split(at)[:3]
    runs = s.step(s.noise(s.join(s.mul(x, 1.6), s.mul(y, 1.6), s.mul(z, 0.12)), 1.0, 4), 0.5, 0.74)
    col = s.mix(s.sat(s.add(s.mul(s.step(ao.outputs["AO"], 0.85, 0.3), 0.7), s.mul(runs, 0.45))), col, s.vec("MULTIPLY", col, (0.20, 0.17, 0.17)))
    col = s.mix(proud, col, s.vec("SCALE", col, 1.6))
    col = s.mix(either(glass_, name), col, (0.010, 0.013, 0.022))
    b, f = s.new("BsdfPrincipled"), s.new("Bump")
    f.inputs["Strength"].default_value, f.inputs["Distance"].default_value = 0.9, 0.22
    s.put(f.inputs["Height"], s.add(s.sub(proud, s.mul(glass_, 1.0)), s.mul(s.noise(at, 5.0, 6, 0.7), 0.18)))
    s.put(b.inputs["Base Color"], col)
    s.put(b.inputs["Roughness"], s.mix(glass_, 0.82, 0.08))
    s.put(b.inputs["Normal"], f.outputs[0])
    s.put(b.inputs["Emission Color"], lamp)
    s.put(b.inputs["Emission Strength"], s.mul(glow, look.get("lit", 3.0)))
    tell(s, "who", s.mul(either(pane, name), s.add(0.08, s.mul(r2, 0.92))))
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])


def water(m, tint, look):
    s = Nodes(m.node_tree)
    s.n.clear()
    at = s.new("NewGeometry").outputs["Position"]
    f = s.new("Bump")
    f.inputs["Strength"].default_value, f.inputs["Distance"].default_value = 0.35, 0.05
    s.put(f.inputs["Height"], s.add(s.noise(at, 1.6, 4, 0.5, 1.0), s.mul(s.noise(at, 7.0, 3), 0.25)))
    c = [min(1.0, v * 1.0) for v in lin(tint)]
    b = s.new("BsdfPrincipled")
    s.put(b.inputs["Base Color"], c)
    if look.get("waves"):                                      # (the swell, darker and lighter, a line of light along the top of each little wave, scum drifting on it)
        x, y, _ = s.split(at)[:3]
        size, much = look["waves"]
        q = s.join(s.math("DIVIDE", x, size), s.math("DIVIDE", s.mul(y, 1.9), size), 0.0)
        lines = None
        for k, wide, seen in ((1.1, 0.030, 0.85), (2.7, 0.036, 0.55)):
            h = s.noise(q, k, 3, 0.45, 1.4)
            l = s.mul(s.step(s.math("ABSOLUTE", s.sub(h, 0.52)), wide, wide * 0.2), s.step(s.noise(q, k * 0.8 + 0.5, 4), 0.44, 0.62))
            l = s.mul(l, seen)
            lines = l if lines is None else s.math("MAXIMUM", lines, l)
        swell = s.step(s.noise(q, 0.55, 5, 0.5, 0.8), 0.34, 0.68)
        s.put(b.inputs["Base Color"], s.mix(s.mul(lines, much), s.vec("SCALE", c, s.add(0.45, s.mul(swell, 1.1))), [min(1.0, v * 1.8 + 0.12) for v in c]))
        s.put(b.inputs["Emission Color"], [min(1.0, v * 1.8 + 0.12) for v in c])
        s.put(b.inputs["Emission Strength"], s.mul(lines, much * look.get("shine", 0.25)))
    b.inputs["Roughness"].default_value = 0.04
    s.put(b.inputs["IOR"], s.sub(1.33, s.mul(s.new("NewGeometry").outputs["Backfacing"], 1.33 - 1 / 1.33)))       # (whichever way its sheet was laid: from below it's a mirror past a point)
    b.inputs["Transmission Weight"].default_value = look.get("clear", 0.0)
    tell(s, "wet", 1.0)
    s.put(b.inputs["Normal"], f.outputs[0])
    out = b.outputs[0]
    if look.get("clear"):                                      # (more of a mirror the flatter it's looked at; light goes down through it, a little of its colour)
        g, x, geo = s.new("BsdfGlossy"), s.new("MixShader"), s.new("NewGeometry").outputs
        g.inputs["Roughness"].default_value = 0.05
        s.put(g.inputs["Normal"], f.outputs[0])
        facing = s.math("ABSOLUTE", s.vec("DOT_PRODUCT", geo["Normal"], geo["Incoming"], 1))
        s.put(x.inputs[0], s.add(0.03, s.mul(s.step(facing, 0.76, 0.36), 0.80)))
        s.t.links.new(out, x.inputs[1])
        s.t.links.new(g.outputs[0], x.inputs[2])
        out = x.outputs[0]
        t, x = s.new("BsdfTransparent"), s.new("MixShader")
        s.put(t.inputs[0], [v ** 0.5 for v in c])
        s.put(x.inputs[0], s.new("LightPath").outputs["Is Shadow Ray"])
        s.t.links.new(out, x.inputs[1])
        s.t.links.new(t.outputs[0], x.inputs[2])
        out = x.outputs[0]
    s.t.links.new(out, s.new("OutputMaterial").inputs[0])


def glass(m, tint, look):
    s = Nodes(m.node_tree)
    s.n.clear()
    b = s.new("BsdfPrincipled")
    s.put(b.inputs["Base Color"], [0.35 + 0.65 * v for v in lin(tint)])
    b.inputs["Roughness"].default_value, b.inputs["Transmission Weight"].default_value, b.inputs["IOR"].default_value = 0.05, 0.92, 1.3
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])


def art(name):
    """One of the game's own pictures: a card, a pack, a card back, an emblem (assets/)."""
    top = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets")
    for f in (("cards", name + ".png"), (name + ".png",), ("emblems", name + ".png")):
        if os.path.exists(os.path.join(top, *f)):
            return bpy.data.images.load(os.path.abspath(os.path.join(top, *f)), check_existing=True)
    raise FileNotFoundError(name)


def printed(m, name, lit, how, look):
    """That picture on something with a place on it for it (its uv). how: card (laminated), foil (a pack), photo (grey and brown, behind glass),
    cloth. lit: how much it shows by itself, in a room this dark."""
    s = Nodes(m.node_tree)
    s.n.clear()
    t = s.new("TexImage", image=art(name), interpolation="Cubic", extension="EXTEND")
    c, at = t.outputs[0], s.new("NewGeometry").outputs["Position"]
    if how == "photo":
        g = s.vec("DOT_PRODUCT", c, (0.30, 0.55, 0.15), 1)
        c = s.vec("SCALE", (1.0, 0.80, 0.58), s.mul(s.math("POWER", g, 1.15), 1.5))
    b = s.new("BsdfPrincipled")
    s.put(b.inputs["Base Color"], c)
    b.inputs["Roughness"].default_value = {"card": 0.46, "foil": 0.30, "photo": 0.40, "cloth": 0.9}[how]
    b.inputs["Specular IOR Level"].default_value = 0.5 if how == "foil" else 0.03       # (any more and a lamp near it washes the picture out)
    if how == "foil":
        b.inputs["Metallic"].default_value = 0.35
        n = s.new("Bump")
        n.inputs["Strength"].default_value, n.inputs["Distance"].default_value = 0.55, 0.02
        s.put(n.inputs["Height"], s.noise(at, 22.0, 4, 0.55))
        s.put(b.inputs["Normal"], n.outputs[0])
    s.put(b.inputs["Emission Color"], c)
    b.inputs["Emission Strength"].default_value = lit
    s.put(b.inputs["Alpha"], s.step(t.outputs[1], 0.35, 0.65))
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])


def felt(m, tint, look):
    """A playing mat: a close nap, brushed a little one way and the other, worn shiny where hands go."""
    s = Nodes(m.node_tree)
    s.n.clear()
    at, c = s.new("NewGeometry").outputs["Position"], lin(tint)
    nap, wear = s.noise(at, 300.0, 3, 0.7), s.step(s.noise(at, 1.7, 5, 0.6), 0.42, 0.66)
    b = s.new("BsdfPrincipled")
    s.put(b.inputs["Base Color"], s.vec("SCALE", c, s.add(s.add(0.74, s.mul(nap, 0.36)), s.mul(wear, 0.20))))
    s.put(b.inputs["Roughness"], s.sub(0.92, s.mul(wear, 0.16)))
    b.inputs["Sheen Weight"].default_value, b.inputs["Specular IOR Level"].default_value = 0.35, 0.25
    n = s.new("Bump")
    n.inputs["Strength"].default_value, n.inputs["Distance"].default_value = 0.35, 0.002
    s.put(n.inputs["Height"], s.noise(at, 170.0, 4, 0.7))
    s.put(b.inputs["Normal"], n.outputs[0])
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])


KINDS = ("S", "Glow", "City", "Front", "Water", "Glass", "Sky", "Pane", "Turned", "Pic", "Paint", "Felt", "Shatter", "Window")       # (what make() knows)


def make(m, look):
    """The material m, by its name."""
    m.use_nodes = True
    p = m.name.split("|")
    if p[0] == "S":
        surface(m, p[1], p[2], look if len(p) < 4 else {**look, "cover": None})         # ("clean": no snow lies on it)
    elif p[0] == "Glow":
        glow(m, p[1], float(p[2]), p[3] if len(p) > 3 else "", look)
    elif p[0] == "Front":
        facade(m, p[1], p[2], p[3], look.get("colour", "ff70a0"), look)
    elif p[0] == "City":
        front(m, p[1], look)
    elif p[0] == "Sky":
        sky(m, m.name, look)
    elif p[0] == "Pane":
        pane(m, p[1], look)
    elif p[0] == "Turned":
        turned(m, p[1], look)
    elif p[0] == "Water":
        water(m, look.get("water", p[1]), look)
    elif p[0] == "Glass":
        glass(m, p[1], look)
    elif p[0] == "Paint":
        lacquer(m, float(p[1]), p[2], look)
    elif p[0] == "Felt":
        felt(m, p[1], look)
    elif p[0] == "Shatter":
        shattered(m, p[1], look)
    elif p[0] == "Window":
        window(m, p[1], look)
    elif p[0] == "Pic":
        printed(m, p[1], float(p[2]), p[3], look)
