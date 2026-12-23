# Paints the surfaces Story Mode's sets and the city are built of (brick, asphalt, planks...) and writes them to
# assets/surfaces/<name>_color.webp, _normal.webp and _orm.webp (shadow, roughness, metal):
#   blender --background --factory-startup --python tools/blender/make_surfaces.py -- [name ...] [--sheet <file.png>]
# Then run godot/tools/sync_assets. Each is a square TILE metres across that repeats without a seam. The colours are
# near neutral: a set tints them (make_sets.py). godot/shaders/set3d.gdshader lays them on whatever way a wall faces.
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy                                  # noqa: E402
import numpy as np                          # noqa: E402
import detail                               # noqa: E402
from detail import pale, tone               # noqa: E402
from make_totems import ROOT, mat           # noqa: E402

OUT = os.path.join(ROOT, "assets", "surfaces")
TILE = 2.0
SURFACES = {}


def surface(px=1024):
    def take(fn):
        SURFACES[fn.__name__] = (fn, px)
        return fn
    return take


def laid(s, across, up, gap=0.012, offset=0.5, soft=0.35, turn=False):
    """Bricks, planks or tiles: across x up of them on the tile (even numbers, so it repeats). -> gap (1 in the joints), a random number each."""
    n = s.new("ShaderNodeTexBrick", offset=offset, offset_frequency=2, squash=1.0)
    v = s.scaled(s.at, (1, 1, 1), (TILE / 2, TILE / 2, 0))
    if turn:
        r = s.new("ShaderNodeVectorRotate", rotation_type="Z_AXIS")
        s.put(r.inputs["Vector"], v)
        r.inputs["Angle"].default_value = 1.5707963
        v = r.outputs[0]
    s.put(n.inputs["Vector"], v)
    s.put(n.inputs["Color1"], (0.0, 0.0, 0.0))
    s.put(n.inputs["Color2"], (1.0, 1.0, 1.0))
    s.put(n.inputs["Mortar"], (0.5, 0.5, 0.5))
    for k, x in (("Scale", 1.0), ("Mortar Size", gap), ("Mortar Smooth", soft), ("Brick Width", TILE / across), ("Row Height", TILE / up)):
        n.inputs[k].default_value = x
    each = s.new("ShaderNodeSeparateColor")
    s.t.links.new(n.outputs["Color"], each.inputs[0])
    return n.outputs["Fac"], each.outputs[0]


def grit(s, c, wide=0.55):
    a, b, f = s.lumps(2.4, 8.0, 0.66), s.lumps(15.0, 7.0, 0.7), s.lumps(120.0, 3.0)
    col = s.mix(s.step(a, 0.3, 0.7), tone(c, 1.0 - wide * 0.6), tone(c, 1.0 + wide * 0.5))
    col = s.mix(s.mul(s.step(b, 0.5, 0.72), 0.5), col, tone(c, 0.5))
    col = s.mix(s.mul(s.step(f, 0.55, 0.72), 0.3), col, pale(c, 0.3))
    return a, b, f, col


@surface()
def brick(s, c, m, r, **kw):
    c = (0.42, 0.30, 0.25)
    gap, each = laid(s, 8, 24, 0.011)
    a, b, f, col = grit(s, c)
    col = s.mix(s.step(each, 0.0, 1.0, 0.0, 0.75), col, (0.20, 0.13, 0.12))
    col = s.mix(s.mul(s.step(each, 0.86, 0.9), 0.6), col, (0.55, 0.45, 0.38))
    chip = s.step(s.add(s.mul(gap, 0.5), s.mul(b, 0.8)), 0.72, 0.78)
    soot = s.step(s.lumps(1.3, 6.0, 0.7), 0.45, 0.7)
    col = s.mix(s.mul(soot, 0.6), col, (0.07, 0.06, 0.06))
    col = s.mix(s.step(gap, 0.2, 0.7), col, s.mix(s.step(b, 0.3, 0.7), (0.13, 0.125, 0.12), (0.30, 0.28, 0.26)))
    h = s.sub(s.add(s.mul(b, 0.22), s.add(s.mul(f, 0.08), s.mul(each, 0.22))), s.add(gap, s.mul(chip, 0.35)))
    return {"color": col, "rough": s.add(0.72, s.mul(b, 0.25)), "metal": 0.0, "normal": s.bump(h, 0.02)}


@surface()
def blocks(s, c, m, r, **kw):
    """Big old dressed stones: a crypt, a tower."""
    gap, each = laid(s, 4, 6, 0.016, soft=0.6)
    a, b, f, col = grit(s, (0.36, 0.35, 0.36))
    col = s.mix(s.mul(each, 0.45), col, (0.2, 0.2, 0.22))
    crack = s.mul(s.step(s.cells(s.scaled(s.at, (1, 1, 1), s.lumps(3.0, 4.0)), 1.6), 0.0, 0.02, 1.0, 0.0), s.step(a, 0.5, 0.6))
    moss = s.mul(s.step(s.lumps(3.0, 7.0, 0.72), 0.54, 0.68), s.step(gap, 0.0, 0.6, 0.35, 1.0))
    col = s.mix(s.sat(s.add(s.mul(gap, 0.85), crack)), col, (0.05, 0.05, 0.055))
    col = s.mix(s.mul(moss, 0.45), col, (0.11, 0.14, 0.07))
    h = s.sub(s.add(s.mul(a, 0.45), s.add(s.mul(b, 0.3), s.add(s.mul(f, 0.05), s.mul(each, 0.25)))), s.add(gap, s.mul(crack, 0.6)))
    return {"color": col, "rough": s.add(0.68, s.mul(b, 0.25)), "metal": 0.0, "normal": s.bump(h, 0.04)}


@surface()
def concrete(s, c, m, r, **kw):
    a, b, f, col = grit(s, (0.38, 0.38, 0.38), 0.4)
    crack = s.mul(s.step(s.cells(s.scaled(s.at, (1, 1, 1), s.mul(s.lumps(4.0, 5.0), 0.5)), 1.1), 0.0, 0.010, 1.0, 0.0), s.step(s.lumps(1.4, 3.0), 0.46, 0.55))
    pits = s.mul(s.step(s.cells(s.at, 34.0, "F1"), 0.10, 0.22, 1.0, 0.0), s.step(s.lumps(6.0, 3.0), 0.5, 0.62))
    stain = s.step(s.noise(s.scaled(s.at, (3.5, 0.6, 1.0)), 1.0, 7.0, 0.68), 0.5, 0.72)
    seam, _ = laid(s, 2, 2, 0.007, offset=0.0, soft=0.2)
    col = s.mix(s.mul(stain, 0.55), col, (0.13, 0.12, 0.11))
    col = s.mix(s.sat(s.add(s.add(crack, s.mul(pits, 0.7)), s.mul(seam, 0.7))), col, (0.06, 0.06, 0.06))
    h = s.sub(s.add(s.mul(a, 0.25), s.add(s.mul(b, 0.2), s.mul(f, 0.08))), s.add(s.add(crack, s.mul(pits, 0.5)), s.mul(seam, 0.8)))
    return {"color": col, "rough": s.add(0.62, s.mul(b, 0.3)), "metal": 0.0, "normal": s.bump(h, 0.014)}


@surface()
def asphalt(s, c, m, r, **kw):
    a, b, f, col = grit(s, (0.15, 0.15, 0.16), 0.5)
    chips = s.cells(s.at, 75.0, "F1")
    each = s.cell_id(s.at, 75.0)
    col = s.mix(s.mul(s.step(each, 0.6, 0.95), s.step(chips, 0.5, 0.2)), col, (0.32, 0.31, 0.3))
    crack = s.mul(s.step(s.cells(s.scaled(s.at, (1, 1, 1), s.mul(s.lumps(5.0, 6.0, 0.7), 0.6)), 1.5), 0.0, 0.016, 1.0, 0.0), s.step(s.lumps(1.2, 3.0), 0.45, 0.56))
    oil = s.step(s.lumps(1.6, 4.0, 0.6), 0.58, 0.7)
    col = s.mix(s.mul(oil, 0.6), col, (0.04, 0.04, 0.045))
    col = s.mix(crack, col, (0.025, 0.025, 0.025))
    h = s.sub(s.add(s.mul(s.inv(chips), 0.35), s.add(s.mul(a, 0.8), s.mul(b, 0.2))), s.mul(crack, 1.0))
    return {"color": col, "rough": s.sub(s.add(0.62, s.mul(b, 0.3)), s.mul(oil, 0.25)), "metal": 0.0, "normal": s.bump(h, 0.014)}


@surface()
def cobble(s, c, m, r, **kw):
    v = s.scaled(s.at, (1, 1, 1), s.mul(s.lumps(6.0, 3.0), 0.04))
    edge, each = s.cells(v, 6.0, rand=0.55), s.cell_id(v, 6.0)
    joint = s.step(edge, 0.03, 0.12, 1.0, 0.0)
    dome = s.step(edge, 0.02, 0.34)
    a, b, f, col = grit(s, (0.30, 0.29, 0.29))
    col = s.mix(s.mul(each, 0.6), col, (0.15, 0.15, 0.17))
    col = s.mix(joint, col, s.mix(s.step(b, 0.4, 0.6), (0.04, 0.035, 0.03), (0.07, 0.08, 0.04)))
    h = s.add(s.mul(dome, 1.0), s.add(s.mul(b, 0.18), s.mul(each, 0.12)))
    return {"color": col, "rough": s.add(s.mul(joint, 0.3), s.add(0.5, s.mul(b, 0.3))), "metal": 0.0, "normal": s.bump(h, 0.045)}


@surface()
def planks(s, c, m, r, **kw):
    gap, each = laid(s, 1, 10, 0.007, soft=0.25)
    k = s.new("ShaderNodeCombineXYZ")
    s.put(k.inputs[0], s.mul(each, 7.0))
    s.put(k.inputs[2], s.mul(each, 31.0))
    fibre = s.noise(s.scaled(s.at, (2.6, 70.0, 1.0), k.outputs[0]), 1.0, 5.0, 0.65)
    rings = s.wave(s.scaled(s.at, (0.7, 6.5, 1.0), k.outputs[0]), 1.0, "Y", 6.0, 3.0)
    split = s.step(s.noise(s.scaled(s.at, (0.9, 16.0, 1.0), k.outputs[0]), 1.0, 5.0, 0.6), 0.36, 0.31)
    a, b = s.lumps(2.0, 6.0, 0.7), s.lumps(14.0, 6.0, 0.7)
    col = s.mix(s.sat(s.add(s.mul(rings, 0.55), s.mul(fibre, 0.5))), (0.13, 0.085, 0.055), (0.46, 0.33, 0.22))
    col = s.mix(s.mul(each, 0.55), col, (0.13, 0.10, 0.08))
    col = s.mix(s.mul(s.step(a, 0.48, 0.7), 0.6), col, (0.07, 0.055, 0.045))
    col = s.mix(s.sat(s.add(gap, s.mul(split, 0.9))), col, (0.012, 0.01, 0.008))
    h = s.sub(s.add(s.mul(fibre, 0.3), s.add(s.mul(rings, 0.2), s.mul(each, 0.3))), s.add(s.mul(gap, 1.4), s.mul(split, 0.7)))
    return {"color": col, "rough": s.add(0.5, s.mul(b, 0.35)), "metal": 0.0, "normal": s.bump(h, 0.016)}


@surface()
def plates(s, c, m, r, **kw):
    """Steel plates, riveted along their seams."""
    gap, each = laid(s, 2, 2, 0.008, offset=0.0, soft=0.15)
    inner, _ = laid(s, 2, 2, 0.055, offset=0.0, soft=0.0)
    dots = s.step(s.cells(s.at, 1.0, "F1", 0.0), 0.0, 1.0)
    v = s.scaled(s.at, (10.0, 10.0, 0.0), (0.0, 0.0, 0.0))
    spot = s.new("ShaderNodeTexVoronoi", feature="F1")
    s.put(spot.inputs["Vector"], v)
    spot.inputs["Scale"].default_value = 1.0
    spot.inputs["Randomness"].default_value = 0.0
    rivet = s.mul(s.step(spot.outputs["Distance"], 0.10, 0.17, 1.0, 0.0), s.step(inner, 0.4, 0.6))
    a, b, f, col = grit(s, (0.33, 0.34, 0.36), 0.5)
    marks = s.scratches(0.7)
    streak = s.step(s.noise(s.scaled(s.at, (14.0, 0.9, 1.0)), 1.0, 5.0, 0.6), 0.5, 0.75)
    rusty = s.sat(s.add(s.mul(s.step(s.lumps(3.0, 8.0, 0.72), 0.52, 0.66), 0.8), s.mul(gap, 0.6)))
    col = s.mix(s.mul(marks, 0.4), col, (0.6, 0.6, 0.6))
    col = s.mix(s.mul(streak, 0.4), col, (0.1, 0.09, 0.085))
    col = s.mix(s.mul(rusty, 0.8), col, s.mix(s.step(b, 0.3, 0.7), (0.07, 0.03, 0.015), (0.26, 0.11, 0.04)))
    col = s.mix(s.step(gap, 0.3, 0.8), col, (0.015, 0.015, 0.016))
    h = s.sub(s.add(s.mul(rivet, 0.9), s.add(s.mul(a, 0.3), s.mul(s.mul(b, rusty), 0.35))), s.add(gap, s.mul(marks, 0.1)))
    dots = dots
    return {"color": col, "rough": s.add(s.add(0.34, s.mul(rusty, 0.4)), s.mul(b, 0.14)), "metal": s.sub(0.95, s.mul(rusty, 0.75)), "normal": s.bump(h, 0.012)}


@surface()
def corrugated(s, c, m, r, **kw):
    w = s.new("ShaderNodeTexWave", wave_type="BANDS", wave_profile="SIN")
    w.bands_direction = "X"
    s.put(w.inputs["Vector"], s.at)
    w.inputs["Scale"].default_value = 3.14159265 * 20 / (TILE * 20.0) * 2.0
    for k, v in (("Distortion", 0.0), ("Detail", 0.0)):
        w.inputs[k].default_value = v
    wave = w.outputs[1]
    a, b, f, col = grit(s, (0.36, 0.37, 0.39), 0.5)
    streak = s.step(s.noise(s.scaled(s.at, (16.0, 0.7, 1.0)), 1.0, 6.0, 0.66), 0.46, 0.66)
    col = s.mix(s.mul(streak, 0.8), col, s.mix(s.step(b, 0.3, 0.7), (0.08, 0.035, 0.02), (0.30, 0.13, 0.05)))
    col = s.mix(s.step(wave, 0.35, 0.0), col, (0.07, 0.06, 0.06))
    return {"color": col, "rough": s.add(0.4, s.mul(streak, 0.4)), "metal": s.sub(0.9, s.mul(streak, 0.75)), "normal": s.bump(s.add(s.mul(wave, 1.0), s.mul(b, 0.06)), 0.035)}


@surface()
def tiles(s, c, m, r, **kw):
    """Square ceramic tiles, some cracked."""
    gap, each = laid(s, 4, 4, 0.007, offset=0.0, soft=0.2)
    a, b, f, col = grit(s, (0.55, 0.56, 0.57), 0.25)
    col = s.mix(s.mul(each, 0.25), col, (0.35, 0.36, 0.38))
    crack = s.mul(s.step(s.cells(s.scaled(s.at, (1, 1, 1), s.mul(s.lumps(4.0, 3.0), 0.4)), 2.2), 0.0, 0.008, 1.0, 0.0), s.step(each, 0.62, 0.66))
    dirt = s.step(s.lumps(2.0, 7.0, 0.7), 0.46, 0.7)
    col = s.mix(s.mul(dirt, 0.5), col, (0.16, 0.15, 0.14))
    col = s.mix(s.sat(s.add(gap, crack)), col, (0.045, 0.045, 0.045))
    h = s.sub(s.add(s.mul(a, 0.12), s.mul(each, 0.18)), s.add(gap, s.mul(crack, 0.5)))
    return {"color": col, "rough": s.add(0.16, s.add(s.mul(dirt, 0.3), s.mul(gap, 0.5))), "metal": 0.0, "normal": s.bump(h, 0.010)}


@surface()
def marble(s, c, m, r, **kw):
    gap, each = laid(s, 2, 2, 0.004, offset=0.0, soft=0.2)
    v = s.scaled(s.at, (1, 1, 1), s.mul(each, 9.0))
    vein = s.step(s.op("ABSOLUTE", s.sub(s.noise(v, 1.6, 9.0, 0.62, 1.4), 0.5)), 0.0, 0.035, 1.0, 0.0)
    thin = s.step(s.op("ABSOLUTE", s.sub(s.noise(v, 4.5, 8.0, 0.66, 1.0), 0.5)), 0.0, 0.02, 1.0, 0.0)
    a = s.lumps(1.8, 6.0, 0.6)
    col = s.mix(s.step(a, 0.3, 0.7), (0.46, 0.45, 0.45), (0.68, 0.67, 0.66))
    col = s.mix(s.sat(s.add(s.mul(vein, 0.75), s.mul(thin, 0.35))), col, (0.17, 0.16, 0.17))
    col = s.mix(gap, col, (0.06, 0.055, 0.05))
    return {"color": col, "rough": s.add(0.12, s.add(s.mul(a, 0.12), s.mul(gap, 0.5))), "metal": 0.0, "normal": s.bump(s.sub(s.mul(a, 0.05), gap), 0.005)}


@surface()
def soil(s, c, m, r, **kw):
    """Earth with dead grass, leaves and stones trodden in."""
    a, b, f, col = grit(s, (0.17, 0.135, 0.10), 0.8)
    stones, each = s.cells(s.at, 9.0, "F1"), s.cell_id(s.at, 9.0)
    stone = s.mul(s.step(stones, 0.34, 0.24), s.step(each, 0.72, 0.76))
    blade = None
    for k in range(3):
        t = s.new("ShaderNodeVectorRotate", rotation_type="Z_AXIS")
        s.put(t.inputs["Vector"], s.at)
        t.inputs["Angle"].default_value = 0.4 + 1.1 * k
        n = s.step(s.noise(s.scaled(t.outputs[0], (9.0, 95.0, 1.0)), 1.0, 2.0, 0.5, 0.4), 0.60, 0.66)
        blade = n if blade is None else s.top(blade, n)
    tuft = s.mul(blade, s.step(s.lumps(2.2, 5.0), 0.44, 0.58))
    col = s.mix(s.mul(tuft, 0.85), col, s.mix(s.step(b, 0.35, 0.65), (0.13, 0.15, 0.06), (0.30, 0.27, 0.13)))
    col = s.mix(stone, col, s.mix(s.step(b, 0.3, 0.7), (0.18, 0.18, 0.18), (0.36, 0.35, 0.34)))
    h = s.add(s.add(s.mul(a, 0.8), s.mul(b, 0.5)), s.add(s.mul(tuft, 0.25), s.mul(stone, 0.45)))
    return {"color": col, "rough": s.add(0.74, s.mul(b, 0.25)), "metal": 0.0, "normal": s.bump(h, 0.045)}


@surface()
def sand(s, c, m, r, **kw):
    a, b, f, col = grit(s, (0.62, 0.50, 0.36), 0.35)
    w = s.noise(s.scaled(s.at, (1.6, 11.0, 1.0), s.mul(s.lumps(1.5, 3.0), 2.0)), 1.0, 3.0, 0.45, 0.6)
    col = s.mix(s.mul(s.step(w, 0.4, 0.6), 0.35), col, (0.42, 0.32, 0.22))
    stone = s.mul(s.step(s.cells(s.at, 22.0, "F1"), 0.28, 0.18), s.step(s.cell_id(s.at, 22.0), 0.88, 0.92))
    col = s.mix(stone, col, (0.33, 0.25, 0.2))
    h = s.add(s.add(s.mul(w, 0.8), s.mul(a, 0.4)), s.add(s.mul(f, 0.08), s.mul(stone, 0.3)))
    return {"color": col, "rough": 0.92, "metal": 0.0, "normal": s.bump(h, 0.035)}


@surface()
def snow(s, c, m, r, **kw):
    a, b, f = s.lumps(2.2, 7.0, 0.6), s.lumps(14.0, 5.0, 0.6), s.lumps(140.0, 2.0)
    col = s.mix(s.step(a, 0.3, 0.7), (0.62, 0.70, 0.82), (0.88, 0.91, 0.96))
    col = s.mix(s.mul(s.step(f, 0.6, 0.72), 0.5), col, (1.0, 1.0, 1.0))
    h = s.add(s.add(s.mul(a, 0.9), s.mul(b, 0.35)), s.mul(f, 0.08))
    return {"color": col, "rough": s.sub(0.85, s.mul(s.step(f, 0.6, 0.72), 0.45)), "metal": 0.0, "normal": s.bump(h, 0.05)}


@surface()
def ice(s, c, m, r, **kw):
    v = s.scaled(s.at, (1, 1, 1), s.mul(s.lumps(2.0, 6.0, 0.65), 0.6))
    crack = s.step(s.cells(v, 1.1), 0.0, 0.012, 1.0, 0.0)
    fine = s.mul(s.step(s.cells(s.scaled(v, (1, 1, 1), (3, 1, 0)), 3.6), 0.0, 0.016, 1.0, 0.0), s.step(s.lumps(1.5), 0.45, 0.6))
    a, b = s.lumps(1.4, 8.0, 0.66), s.lumps(9.0, 7.0, 0.7)
    frost = s.step(s.add(a, s.mul(b, 0.4)), 0.72, 0.86)
    col = s.mix(s.step(a, 0.3, 0.7), (0.05, 0.17, 0.28), (0.20, 0.42, 0.55))
    col = s.mix(s.sat(s.add(crack, s.mul(fine, 0.7))), col, (0.66, 0.82, 0.92))
    col = s.mix(s.mul(frost, 0.75), col, (0.72, 0.82, 0.92))
    h = s.sub(s.mul(frost, 0.35), s.add(s.mul(crack, 0.7), s.mul(fine, 0.35)))
    return {"color": col, "rough": s.add(0.07, s.add(s.mul(frost, 0.5), s.mul(crack, 0.3))), "metal": 0.0, "normal": s.bump(h, 0.010)}


@surface()
def rock(s, c, m, r, **kw):
    """A cliff's face."""
    v = s.scaled(s.at, (1.0, 1.0, 1.0), s.mul(s.lumps(2.5, 6.0, 0.65), 0.5))
    crack = s.mul(s.step(s.cells(v, 1.7), 0.0, 0.035, 1.0, 0.0), s.step(s.lumps(1.6), 0.4, 0.52))
    face = s.cells(v, 3.0, "F1")
    a, b, f, col = grit(s, (0.36, 0.34, 0.33), 0.6)
    col = s.mix(s.mul(s.step(face, 0.2, 0.7), 0.35), col, (0.2, 0.19, 0.19))
    col = s.mix(crack, col, (0.04, 0.038, 0.037))
    h = s.sub(s.add(s.mul(face, 0.8), s.add(s.mul(a, 0.7), s.add(s.mul(b, 0.4), s.mul(f, 0.06)))), s.mul(crack, 0.7))
    return {"color": col, "rough": s.add(0.7, s.mul(b, 0.25)), "metal": 0.0, "normal": s.bump(h, 0.06)}


@surface()
def lava(s, c, m, r, **kw):
    """Black crust, split over what's still running underneath (its glow is kept in the alpha of _color)."""
    v = s.scaled(s.at, (1.0, 1.0, 1.0), s.mul(s.lumps(3.0, 6.0, 0.65), 0.35))
    edge = s.cells(v, 1.6)
    split = s.mul(s.step(edge, 0.0, 0.055, 1.0, 0.0), s.step(s.lumps(1.3, 3.0), 0.40, 0.55))
    small = s.mul(s.step(s.cells(v, 5.0), 0.0, 0.03, 1.0, 0.0), s.step(s.lumps(2.0, 3.0), 0.52, 0.62))
    a, b, f, col = grit(s, (0.075, 0.065, 0.062), 0.7)
    hot = s.sat(s.add(split, s.mul(small, 0.6)))
    h = s.sub(s.add(s.mul(a, 0.8), s.mul(b, 0.5)), s.mul(hot, 0.9))
    return {"color": col, "rough": s.add(0.6, s.mul(b, 0.3)), "metal": 0.0, "normal": s.bump(h, 0.05), "glow": hot, "power": detail.EMAX}


@surface()
def brass(s, c, m, r, **kw):
    c = (0.62, 0.42, 0.17)
    gap, each = laid(s, 2, 2, 0.006, offset=0.0, soft=0.15)
    a, b, f, col = grit(s, c, 0.4)
    marks = s.scratches(0.8)
    turned = s.noise(s.scaled(s.at, (3.0, 130.0, 1.0)), 1.0, 3.0, 0.6)
    tarnish = s.step(s.lumps(2.2, 8.0, 0.7), 0.46, 0.7)
    col = s.mix(s.mul(tarnish, 0.65), col, (0.12, 0.07, 0.03))
    col = s.mix(s.mul(marks, 0.4), col, (0.9, 0.7, 0.4))
    col = s.mix(gap, col, (0.03, 0.02, 0.01))
    h = s.sub(s.add(s.mul(turned, 0.1), s.mul(a, 0.2)), s.add(gap, s.mul(marks, 0.1)))
    return {"color": col, "rough": s.add(0.24, s.add(s.mul(tarnish, 0.35), s.mul(turned, 0.1))), "metal": s.sub(1.0, s.mul(tarnish, 0.3)), "normal": s.bump(h, 0.008)}


@surface()
def carpet(s, c, m, r, **kw):
    """Deep pile with a woven pattern: neutral, for a set to colour."""
    fine = s.lumps(190.0, 3.0)
    a = s.lumps(2.0, 5.0, 0.6)
    ring = s.new("ShaderNodeTexVoronoi", feature="F1", distance="CHEBYCHEV")
    turn = s.new("ShaderNodeVectorRotate", rotation_type="Z_AXIS")
    s.put(turn.inputs["Vector"], s.scaled(s.at, (2.0, 2.0, 0.0), (0.5, 0.5, 0.0)))
    s.t.links.new(s.scaled(s.at, (2.0, 2.0, 0.0), (0.5, 0.5, 0.0)), ring.inputs["Vector"])
    ring.inputs["Scale"].default_value = 1.0
    ring.inputs["Randomness"].default_value = 0.0
    d = ring.outputs["Distance"]
    band = s.add(s.mul(s.step(d, 0.40, 0.42), s.step(d, 0.47, 0.45)), s.mul(s.step(d, 0.14, 0.16), s.step(d, 0.24, 0.22)))
    col = s.mix(s.step(a, 0.3, 0.7), (0.40, 0.40, 0.40), (0.62, 0.62, 0.62))
    col = s.mix(s.mul(band, 0.7), col, (0.88, 0.78, 0.55))
    col = s.mix(s.mul(s.step(fine, 0.4, 0.65), 0.45), col, (0.16, 0.16, 0.16))
    return {"color": col, "rough": 0.95, "metal": 0.0, "normal": s.bump(s.add(fine, s.mul(a, 0.5)), 0.010)}


@surface()
def roofing(s, c, m, r, **kw):
    """A flat roof: felt laid in strips, tarred seams, grit."""
    gap, each = laid(s, 1, 2, 0.03, offset=0.0, soft=0.7)
    a, b, f, col = grit(s, (0.20, 0.20, 0.215), 0.6)
    chips = s.cells(s.at, 110.0, "F1")
    col = s.mix(s.mul(s.step(s.cell_id(s.at, 110.0), 0.7, 0.95), 0.5), col, (0.36, 0.36, 0.37))
    tar = s.sat(s.add(gap, s.mul(s.step(s.lumps(2.4, 5.0, 0.65), 0.60, 0.66), 0.8)))
    col = s.mix(tar, col, (0.028, 0.028, 0.03))
    h = s.add(s.add(s.mul(s.mul(s.inv(chips), s.inv(tar)), 0.4), s.mul(tar, 0.6)), s.mul(a, 0.7))
    return {"color": col, "rough": s.sub(s.add(0.72, s.mul(b, 0.2)), s.mul(tar, 0.35)), "metal": 0.0, "normal": s.bump(h, 0.012)}


@surface()
def canvas(s, c, m, r, **kw):
    """Heavy cloth: sails, drapes, tents. Threads, creases, stains."""
    a, b = s.lumps(1.6, 7.0, 0.62), s.lumps(9.0, 6.0, 0.7)
    warp = s.noise(s.scaled(s.at, (230.0, 9.0, 1.0)), 1.0, 2.0, 0.5, 0.2)
    weft = s.noise(s.scaled(s.at, (9.0, 230.0, 1.0)), 1.0, 2.0, 0.5, 0.2)
    thread = s.add(s.mul(warp, 0.5), s.mul(weft, 0.5))
    crease = s.noise(s.scaled(s.at, (3.0, 1.4, 1.0), s.mul(a, 1.4)), 1.0, 4.0, 0.5, 0.6)
    col = s.mix(s.step(a, 0.3, 0.7), (0.42, 0.41, 0.39), (0.64, 0.63, 0.60))
    col = s.mix(s.mul(s.step(b, 0.52, 0.72), 0.45), col, (0.26, 0.24, 0.21))
    col = s.mix(s.mul(s.step(thread, 0.52, 0.40), 0.40), col, (0.20, 0.19, 0.18))
    h = s.add(s.mul(crease, 1.0), s.mul(thread, 0.16))
    return {"color": col, "rough": 0.93, "metal": 0.0, "normal": s.bump(h, 0.030)}


@surface()
def plaster(s, c, m, r, **kw):
    """Painted plaster, or worn smooth stone: hairline cracks, chips, water stains."""
    a, b, f = s.lumps(1.8, 7.0, 0.62), s.lumps(12.0, 7.0, 0.7), s.lumps(90.0, 3.0)
    v = s.scaled(s.at, (1, 1, 1), s.mul(s.lumps(3.0, 6.0, 0.7), 0.7))
    crack = s.mul(s.step(s.cells(v, 1.6), 0.0, 0.010, 1.0, 0.0), s.step(a, 0.46, 0.56))
    chip = s.step(s.add(s.mul(a, 0.6), s.mul(b, 0.5)), 0.66, 0.69)
    col = s.mix(s.step(a, 0.3, 0.7), (0.44, 0.43, 0.41), (0.60, 0.59, 0.57))
    col = s.mix(s.mul(s.step(b, 0.5, 0.7), 0.35), col, (0.30, 0.28, 0.25))
    col = s.mix(s.mul(s.step(f, 0.55, 0.72), 0.2), col, (0.78, 0.77, 0.74))
    col = s.mix(chip, col, (0.27, 0.25, 0.23))
    col = s.mix(crack, col, (0.07, 0.065, 0.06))
    h = s.sub(s.add(s.mul(b, 0.25), s.mul(f, 0.08)), s.add(s.mul(chip, 0.5), s.mul(crack, 0.8)))
    return {"color": col, "rough": s.add(0.6, s.mul(b, 0.3)), "metal": 0.0, "normal": s.bump(h, 0.012)}


@surface()
def grass(s, c, m, r, **kw):
    """Turf seen from standing height: blades every way over dark earth, moss, a few dead ones."""
    a, b = s.lumps(1.7, 6.0, 0.62), s.lumps(11.0, 6.0, 0.7)
    top_, blade = None, None
    for k in range(5):
        t = s.new("ShaderNodeVectorRotate", rotation_type="Z_AXIS")
        s.put(t.inputs["Vector"], s.scaled(s.at, (1, 1, 1), (3.1 * k, 1.7 * k, 0)))
        t.inputs["Angle"].default_value = 0.25 + 0.63 * k
        n = s.step(s.noise(s.scaled(t.outputs[0], (13.0, 130.0, 1.0)), 1.0, 2.0, 0.5, 0.5), 0.50, 0.66)
        blade = n if blade is None else s.top(blade, s.mul(n, 1.0 - 0.1 * k))
    col = s.mix(s.step(a, 0.3, 0.7), (0.13, 0.17, 0.05), (0.21, 0.27, 0.09))
    col = s.mix(s.mul(s.step(b, 0.5, 0.72), 0.55), col, (0.30, 0.28, 0.11))
    col = s.mix(s.mul(s.inv(blade), 0.85), col, (0.045, 0.05, 0.022))
    h = s.add(s.mul(blade, 0.9), s.add(s.mul(a, 0.7), s.mul(b, 0.4)))
    return {"color": col, "rough": 0.86, "metal": 0.0, "normal": s.bump(h, 0.040)}


# ── Baking ───────────────────────────────────────────────────────────────────

def pixels(im):
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(h, w, 4)


def seamless(a):
    """The square crossed with itself moved half way over: its own edges fade out before they're reached."""
    h, w = a.shape[:2]
    ease = lambda n: (lambda t: t * t * (3 - 2 * t))(np.clip((0.5 - np.abs((np.arange(n) + 0.5) / n - 0.5)) / 0.16, 0, 1))      # noqa: E731
    k = (ease(h)[:, None] * ease(w)[None, :])[..., None]
    return a * k + np.roll(a, (h // 2, w // 2), (0, 1)) * (1 - k)


def save(name, a, quality, colour):
    h, w = a.shape[:2]
    im = bpy.data.images.new("out", w, h, alpha=True)
    im.colorspace_settings.name = "sRGB" if colour else "Non-Color"
    im.pixels.foreach_set(np.clip(a, 0, 1).astype(np.float32).ravel())
    r = bpy.context.scene.render.image_settings
    r.file_format, r.quality = "WEBP", quality
    r.color_mode = "RGBA" if a[..., 3].min() < 0.99 else "RGB"
    im.file_format = "WEBP"
    im.filepath_raw = os.path.join(OUT, name + ".webp")
    im.save(quality=quality)
    bpy.data.images.remove(im)


def make(name):
    fn, px = SURFACES[name]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    detail.KINDS["tile"] = fn
    m = mat("Tile_" + name, (0.5, 0.5, 0.5), 0.0, 0.7, kind="tile")
    bpy.ops.mesh.primitive_plane_add(size=TILE)
    o = bpy.context.object
    o.data.materials.append(m)
    for k, kind, size in (("loc", "FLOAT_VECTOR", 3), ("part", "FLOAT", 1)):
        a = o.data.attributes.new(k, kind, "POINT")
        a.data.foreach_set("vector" if size == 3 else "value", [0.0] * 4 * size)
    detail.unwrap = lambda objs, px: None           # (the plane's own: corner to corner)
    if name == "lava":
        m["spec"] = {**m["spec"].to_dict(), "kind": "tile"}
    outs = {}
    keep = detail.dress
    detail.dress = lambda mm, size=1.0: outs.setdefault(mm, keep(mm, size))
    detail.bake(name, px, 1.0, 12)
    detail.dress = keep
    c, n, orm = (pixels(bpy.data.images["%s_%s" % (name, w)]) for w in ("color", "normal", "orm"))
    c, n, orm = seamless(c), seamless(n), seamless(orm)
    v = n[..., :3] * 2 - 1
    n[..., :3] = v / np.maximum(1e-4, np.linalg.norm(v, axis=2, keepdims=True)) * 0.5 + 0.5
    # (a joint is darker than its colour says: a little shadow where the surface dips)
    slope = np.clip((1.0 - n[..., 2]) * 2.2, 0, 0.6)
    orm[..., 0] = 1.0 - slope[::2, ::2]
    for a in (c, n, orm):
        a[..., 3] = 1.0
    glow = bpy.data.images.get(name + "_glow")
    if glow:
        c[..., 3] = 1.0 - seamless(pixels(glow))[..., 0].repeat(2, 0).repeat(2, 1)
    save(name + "_color", c, 88, True)
    save(name + "_normal", n, 90, False)
    save(name + "_orm", orm, 84, False)
    print("SURFACE", name, sum(os.path.getsize(os.path.join(OUT, name + e + ".webp")) for e in ("_color", "_normal", "_orm")) // 1024, "KB")
    return c


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    sheet = None
    if "--sheet" in args:
        i = args.index("--sheet")
        sheet, args = args[i + 1], args[:i] + args[i + 2:]
    os.makedirs(OUT, exist_ok=True)
    small = os.path.join(OUT, "small")     # (the city's: seen from the air, and on phones)
    os.makedirs(small, exist_ok=True)
    if "--small" in args:                  # only the small copies again
        args.remove("--small")
    else:
        for name in args or SURFACES:
            make(name)
    for name in args or SURFACES:
        for e in ("_color", "_normal", "_orm"):
            im = bpy.data.images.load(os.path.join(OUT, name + e + ".webp"))
            im.scale(256, 256)
            im.filepath_raw, im.file_format = os.path.join(small, name + e + ".webp"), "WEBP"
            im.save()
    if sheet:
        names = args or list(SURFACES)
        big = np.ones((((len(names) + 5) // 6) * 420, 6 * 420, 4), np.float32)
        for i, name in enumerate(names):
            im = bpy.data.images.load(os.path.join(OUT, name + "_color.webp"))
            im.scale(400, 400)
            a = pixels(im)
            y = big.shape[0] - 420 * (i // 6 + 1)
            big[y:y + 400, (i % 6) * 420:(i % 6) * 420 + 400] = a
        im = bpy.data.images.new("sheet", big.shape[1], big.shape[0])
        im.pixels.foreach_set(big.ravel())
        im.filepath_raw, im.file_format = sheet, "PNG"
        im.save()


if __name__ == "__main__":
    main()
