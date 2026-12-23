# Who looks like what in the cutscenes: each is dressed after their card's art. The keys are story.json's cast.
import math
import random

import bpy
from mathutils import Matrix, Vector

import sculpt
from body import Person, bump, ramp, smooth
from make_totems import add, at, ball, bolt, box, curve, fire, gem, lathe, mat, own_place, plate, ring, star, tube
from wardrobe import (beard, belt, boots, brimmed, brows, buttons, cape, choker, clothes_tree, collar, copy_skin, covers, edge_strip, gloves, grip, grow, hair, head_band, held,
                      hood, limb, on, own_place_again, pocket, ribbon, roots, scarf, sheet, shell, skullcap, sleeves, trousers, trunk)
from make_cast import eyes

LOOKS = {}


def who(fn):
    LOOKS[fn.__name__.rstrip("_")] = fn
    return fn


def person(key, skin=(0.55, 0.33, 0.24), eye=(0.12, 0.2, 0.28), hair_c=(0.05, 0.035, 0.025), eye_glow=None, white=None, px=2048, **kw):
    """Someone with their skin and eyes; what else there is to skin (lips, dirt, dead, freckles, shade) comes in kw."""
    extra = {k: kw.pop(k) for k in ("lips", "dirt", "dead", "freckles", "shade") if k in kw}
    p = Person(key, **kw)
    p.px = px
    p.skin = mat("Skin", skin, 0.0, 0.52, kind="skin")
    p.skin["spec"] = {**p.skin["spec"].to_dict(), "hair": list(hair_c), **{k: (list(v) if isinstance(v, tuple) else v) for k, v in extra.items()}}
    p.hair_m = mat("HairM", hair_c, 0.0, 0.46, kind="hair")
    if not p.is_bones:
        e = mat("EyeM", eye, 0.0, 0.1, eye_glow, 1.3 if eye_glow else 1.0, kind="eye")
        if white:
            e["spec"] = {**e["spec"].to_dict(), "white": list(white)}
        eyes(p, e)
    return p


def cloth(name, c, rough=0.85):
    return mat(name, c, 0.0, rough, kind="cloth")


def hide_(name, c, rough=0.5):
    return mat(name, c, 0.0, rough, kind="leather")


def steel(c=(0.3, 0.31, 0.33), rough=0.35, name="SteelM"):
    return mat(name, c, 1.0, rough, kind="metal")


def brass():
    return mat("BrassM", (0.7, 0.45, 0.14), 1.0, 0.3, kind="metal")


V = lambda a, b, c, d: (lambda z: ramp(z, [(a, b), (c, d)]))       # noqa: E731   an opening: b wide at height a, d at height c


# ── Arsonists ────────────────────────────────────────────────────────────────

@who
def cinder():
    p = person("cinder", (0.5, 0.3, 0.21), (0.16, 0.24, 0.28), (0.2, 0.16, 0.115), px=2048, heft=0.4, seed=3, dirt=0.5,
               face=dict(gaunt=0.5, jaw=0.4, brow=0.5, frown=0.6, cap=0.8, stubble=0.45, shadow=0.5, brows=0.9, scars=[((0.045, -0.13, 1.56), (0.062, -0.1, 1.515), 0.004)]))
    coat, yellow, silver = cloth("CoatTurnout", (0.075, 0.058, 0.045)), mat("HiVis", (0.75, 0.62, 0.03), 0.0, 0.55, (0.6, 0.55, 0.02), 0.12, kind="cloth"), cloth("Reflect", (0.5, 0.52, 0.5), 0.35)
    shell(p, cloth("ShirtDark", (0.05, 0.05, 0.055)), 1.47, 1.0, 0.006, folds=0.004)
    trousers(p, cloth("TurnoutPants", (0.06, 0.05, 0.042)), 1.04, 0.80, 0.015, 0.012)
    boots(p, hide_("BootBlack", (0.02, 0.018, 0.017)), mat("SoleM", (0.02, 0.02, 0.02), 0, 0.9, kind="rubber"), 0.29, 0.009)
    front = lambda z: 0.028 if z > 1.2 else 0.03 + (1.2 - z) * 0.09       # noqa: E731
    shell(p, coat, 1.475, 0.74, 0.016, front, 0.16, 0.96, 0.012, 5, seed=1.0, bind="drape", thick=0.008)
    collar(p, coat, 0.06, 0.028, 0.02, 0.04, 1.45, fold=False, thick=0.009)
    trunk_ = clothes_tree(p)
    sleeves(p, coat, 0.56, 0.012, 0.012, seed=2.0)
    tree = clothes_tree(p)
    for z in (1.13, 0.80):                                                # the stripes round it
        t = trunk(p)
        for c, w, l in ((yellow, 0.06, 0.004), (silver, 0.022, 0.006)):
            pts = [(math.sin(a) * 0.5, -math.cos(a) * 0.5, z) for a in [0.2 + (math.tau - 0.4) * i / 14 for i in range(15)]]
            ribbon(p, [_onto(trunk_, q) for q in pts], w, c, trunk_, "drape", l, 0.003, 48)
    for s in (1, -1):
        cuff_ring(p, s, 0.40, yellow, 0.05, tree)
        cuff_ring(p, s, 0.40, silver, 0.018, tree, 0.006)
    red = cloth("RedX", (0.6, 0.02, 0.015))
    for d in (1, -1):                                                     # the red X, painted on
        ribbon(p, [(-0.055 - 0.045 * d, -0.4, 1.375), (-0.1, -0.4, 1.33), (-0.145 + 0.045 * d, -0.4, 1.285)], 0.02, red, tree, "skin", 0.002, 0.002)
    gasmask(p, 1.36)
    scarf(p, cloth("NeckRag", (0.16, 0.05, 0.03)), 1, 0.024, 1.452)
    hide = hide_("StrapM", (0.09, 0.05, 0.03))
    sash(p, hide, tree, 1, 0.036)
    for i in range(5):                                                    # bottles on the bandolier
        t = i / 4
        bottle(p, (0.06 - 0.21 * t, -0.35, 1.355 - 0.27 * t), tree, i)
    gloves(p, hide_("GloveM", (0.06, 0.04, 0.03)), 0.02, 0.004, fingerless=True)
    hair(p, p.hair_m, "messy", recede=0.1)
    brows(p, p.hair_m, 1.1)
    held(p, "R", lambda m: molotov(p, m))
    return p


def sash(p, material, tree, side=1, wide=0.036, low=1.0, lift=0.004, thick=0.005):
    """A strap over one shoulder and under the other arm. side: which shoulder (1 is their left)."""
    pts = [(0.15, -0.0, 1.55), (0.12, -0.2, 1.42), (0.03, -0.3, 1.28), (-0.08, -0.3, low + 0.12), (-0.25, -0.12, low + 0.02), (-0.25, 0.1, low + 0.02),
           (-0.08, 0.3, low + 0.12), (0.03, 0.3, 1.28), (0.12, 0.2, 1.42), (0.15, -0.0, 1.55)]
    return ribbon(p, [Vector((x * side, y, z)) * p.tall for x, y, z in pts], wide, material, tree, "skin", lift, thick, 60)


def _onto(tree, q):
    """The surface seen from a point outside, looking at the middle line."""
    a = Vector(q)
    d = Vector((-a.x, -a.y, 0)).normalized()
    hit = tree.ray_cast(a, d)
    return hit[0] if hit[0] else a * 0.4


def cuff_ring(p, s, at_, material, wide, tree, lift=0.004):
    """A band round a sleeve, at_ metres down the arm."""
    a, e, h = (Vector((p.j[k].x * s, p.j[k].y, p.j[k].z)) for k in ("arm", "elbow", "hand"))
    up = (e - a).length
    k = at_ * p.tall
    c, d = (a + (e - a).normalized() * k, (e - a).normalized()) if k < up else (e + (h - e).normalized() * (k - up), (h - e).normalized())
    u = Vector((0, -1, 0))
    u = (u - d * u.dot(d)).normalized()
    w = d.cross(u)
    pts = []
    for i in range(13):
        b = math.tau * i / 12
        v = u * math.cos(b) + w * math.sin(b)
        hit = tree.ray_cast(c + v * 0.16, -v, 0.16)
        pts.append(hit[0] if hit[0] else c + v * 0.06)
    ribbon(p, pts, wide, material, tree, "forearm." + ("L" if s > 0 else "R") if k > up else "arm." + ("L" if s > 0 else "R"), lift, 0.003, 30)


def bottle(p, at_, tree, i=0):
    glass = mat("BottleGlass", (0.16, 0.09, 0.02) if i % 2 else (0.03, 0.12, 0.05), 0.0, 0.12, kind="glass")
    m = on(p, *at_, tree) @ Matrix.Translation((0, 0, 0.024)) @ Matrix.Rotation(-math.pi / 2 - 0.1, 4, "X") @ Matrix.Rotation(0.25, 4, "Y")
    p.put(lathe([(0, -0.045), (0.019, -0.045), (0.021, -0.04), (0.021, 0.015), (0.008, 0.035), (0.008, 0.055), (0.0095, 0.057), (0, 0.06)], glass, 14, matrix=m), "skin")
    p.put(ball(0.0095, cloth("RagM", (0.5, 0.42, 0.3)), m @ Matrix.Translation((0, 0, 0.066)), scale=(1, 0.8, 1.5)), "skin")


def molotov(p, m):
    m = m @ Matrix.Translation((0, 0, 0.015))
    lathe([(0, -0.11), (0.033, -0.11), (0.036, -0.1), (0.036, 0.03), (0.013, 0.085), (0.0125, 0.135), (0.016, 0.137), (0.016, 0.15), (0, 0.15)], mat("BottleGlass2", (0.05, 0.16, 0.05), 0.0, 0.1, kind="glass"), 20, matrix=m)
    lathe([(0.0368, -0.085), (0.0368, 0.0)], cloth("LabelM", (0.5, 0.4, 0.26)), 20, matrix=m)
    tube([(0, 0, 0.14), (0.004, 0, 0.165), (0.016, 0.004, 0.18)], [0.011, 0.013, 0.007], cloth("RagM", (0.5, 0.42, 0.3)), 8, matrix=m)
    fire(0.15, 0.09, matrix=m @ Matrix.Translation((0.006, 0, 0.165)))


def gasmask(p, z, y=-0.14, bind="chest", tree=None):
    """A gas mask hanging at the neck."""
    rub, dark, met = mat("MaskRubber", (0.035, 0.035, 0.03), 0, 0.6, kind="rubber"), mat("LensM", (0.02, 0.03, 0.03), 0.2, 0.08, kind="glass"), steel((0.22, 0.22, 0.2), 0.45, "MaskMetal")
    hit = (tree or clothes_tree(p)).ray_cast(Vector((0.012, -0.8, z * p.tall)), Vector((0, 1, 0)))
    m = Matrix.Translation(hit[0] + Vector((-0.012, -0.03, 0))) @ Matrix.Rotation(math.pi / 2 + 0.12, 4, "X") @ Matrix.Scale(p.tall, 4)
    before = set(bpy.data.objects)
    ball(0.068, rub, m, scale=(1.0, 1.18, 0.62))
    for s in (1, -1):
        e = m @ Matrix.Translation((0.029 * s, 0.026, 0.028)) @ Matrix.Rotation(0.35 * s, 4, "Y")
        lathe([(0.025, 0.0), (0.026, 0.012), (0.021, 0.014), (0.02, 0.008)], met, 20, matrix=e)
        lathe([(0, 0.011), (0.021, 0.008)], dark, 16, matrix=e)
    f = m @ Matrix.Translation((0, -0.035, 0.03)) @ Matrix.Rotation(0.5, 4, "X")
    lathe([(0, 0.0), (0.026, 0.0), (0.026, 0.02), (0.032, 0.021), (0.032, 0.05), (0.028, 0.053), (0, 0.052)], met, 22, matrix=f)
    for k in range(6):
        a = math.tau * k / 6
        ball(0.0035, dark, f @ Matrix.Translation((0.017 * math.cos(a), 0.017 * math.sin(a), 0.053)))
    for o in [o for o in bpy.data.objects if o not in before]:
        p.put(o, bind)


# ── Outfits several people share ─────────────────────────────────────────────

BLACK = (0.018, 0.018, 0.021)


def shoes(p, c=(0.016, 0.014, 0.013), high=0.11, rough=0.25):
    boots(p, hide_("ShoeM", c, rough), mat("SoleM", (0.015, 0.015, 0.015), 0, 0.9, kind="rubber"), high, 0.006, laces=cloth("ShoeLace", tuple(v * 0.7 for v in c)))


def suit(p, c, shirt=(0.6, 0.6, 0.58), tie=None, vest=None, trouser=None, long=0.80, wide=0.022, rough=0.62, bow=None, open_shirt=False, deep=1.13, hanky=None, kind="cloth"):
    """A tailored jacket over a shirt, with lapels, buttons, cuffs; trousers and shoes."""
    main = mat("SuitM", c, 0.0, rough, kind=kind)
    main["spec"] = {**main["spec"].to_dict(), "folds": 0.55, "dirt": 0.12}
    sh = cloth("ShirtM", shirt, 0.7)
    vneck = lambda z: ramp(z, [(1.36, 0.012), (1.47, 0.045)])          # noqa: E731
    shell(p, sh, 1.472, 1.0, 0.005, vneck if open_shirt else None, folds=0.003, hang=0.8, belt=1.04)
    collar(p, sh, 0.038, 0.014, 0.007, 0.03 if open_shirt else 0.012, 1.468, fold=True, points=0.25)
    trousers(p, mat("TrouserM", trouser or c, 0.0, rough, kind="cloth"), 1.05, 0.85, 0.008, 0.005)
    shoes(p)
    if vest:
        v = mat("VestM", vest, 0.0, 0.5, kind="velvet")
        shell(p, v, 1.47, 0.97, 0.011, lambda z: ramp(z, [(1.2, 0.0), (1.36, 0.055), (1.47, 0.062)]) if z > 1.2 else 0.0, folds=0.002, hang=0.85, arms=0.098)
        buttons(p, brass(), [1.03, 1.08, 1.13, 1.18], r=0.007)
    if tie:
        t = mat("TieM", tie, 0.0, 0.4, kind="velvet")
        tree = clothes_tree(p)
        ribbon(p, [(0, -0.3, 1.452 - p.drop), (0, -0.32, 1.32), (0.004, -0.33, 1.12 if not vest else 1.21)], 0.05, t, tree, "skin", 0.006, 0.005, 16)
        p.put(box((0.034, 0.026, 0.036), t, 0.008, on(p, 0, -0.4, (1.446 - p.drop) * p.tall, tree) @ Matrix.Translation((0, 0, 0.008)) @ Matrix.Rotation(math.pi / 2, 4, "X")), "chest")
    if bow:
        t = mat("TieM", bow, 0.0, 0.4, kind="velvet")
        m = on(p, 0, -0.4, (1.446 - p.drop) * p.tall) @ Matrix.Translation((0, 0, 0.012))
        for s in (1, -1):
            p.put(lathe([(0.006, 0.0), (0.011, 0.014), (0.021, 0.034), (0.019, 0.042), (0.0, 0.039)], t, 16, matrix=m @ Matrix.Rotation(s * math.pi / 2, 4, "Y") @ Matrix.Scale(0.6, 4, (1, 0, 0))), "chest")
        p.put(ball(0.0095, t, m), "chest")
    front = lambda z: ramp(z, [(0.75, 0.05), (deep - 0.06, 0.012), (deep, 0.006), (1.30, 0.062), (1.40, 0.055), (1.47, 0.05)])       # noqa: E731
    shell(p, main, 1.474, long, 0.0145, front, 0.06, 0.88, 0.0045, 0, belt=None, seed=2.0, bind="drape", thick=0.006)
    sleeves(p, sh, 0.562, 0.005, 0.002, start=0.45, seed=5.0)
    sleeves(p, main, 0.545, 0.0085, 0.0055, seed=4.0)
    edge_strip(p, main, 1.452, deep, front, lambda s: ramp(s, [(0, 0.03), (0.22, 0.075), (0.3, 0.06), (1, 0.004)]), 0.0145, 0.01)
    collar(p, main, 0.046, 0.018, 0.014, 0.075, 1.462, fold=True)
    tree = clothes_tree(p)
    buttons(p, mat("ButtonM", tuple(v * 0.35 for v in c), 0.3, 0.3, kind="lacquer"), [deep - 0.015, deep - 0.11], 0.022, 0.0095, tree)
    for x in (0.115, -0.115):
        pocket(p, main, x, 0.93, 0.13, 0.03, False, tree, deep=0.007, bind="drape")
    if hanky:
        h = cloth("HankyM", hanky)
        m = on(p, 0.1, -0.4, 1.31 * p.tall, tree)
        for i, x in enumerate((-0.017, 0.0, 0.015)):
            p.put(gem([(-0.012, 0), (0, 0.03 + 0.007 * (i % 2)), (0.012, 0), (0, -0.01)], 0.007, h, matrix=m @ Matrix.Translation((x, 0, 0.003)) @ Matrix.Rotation(-math.pi / 2, 4, "X")), "chest")
    return main


def longcoat(p, c, low=0.3, kind="cloth", lapel=True, stand=False, gap=0.017, flare=0.2, torn=0.0, belted=None, open_=0.05, lining=None, rough=0.75, flutes=6, name="CoatM", folds=0.008, cuffs=None, deep=1.05):
    main = mat(name, c, 0.0, rough, kind=kind)
    front = lambda z: ramp(z, [(low, open_ + 0.09), (1.0, open_ * 0.7), (deep + 0.05, open_ * 0.6), (1.32, open_ + 0.02), (1.47, 0.05)])       # noqa: E731
    shell(p, main, 1.478, low, gap, front, flare, 0.93, folds, flutes, belted, 3.0, "drape", 0.007, torn=torn, keep=0.5)
    sleeves(p, main, 0.55, gap * 0.62, folds, seed=6.0)
    if lapel:
        edge_strip(p, main if not lining else mat("LiningM", lining, 0.0, 0.5, kind="velvet"), 1.455, deep, front, lambda s: ramp(s, [(0, 0.035), (0.2, 0.09), (0.32, 0.07), (1, 0.012)]), gap, 0.013)
    if stand:
        collar(p, main, 0.105, 0.055, gap, 0.075, 1.455, thick=0.007)
    else:
        collar(p, main, 0.055, 0.024, gap, 0.075, 1.46, fold=True, thick=0.006)
    if cuffs:
        sleeves(p, cuffs, 0.552, gap * 0.8 + 0.006, 0.002, start=0.45, seed=7.0)
    if belted:
        belt(p, hide_("BeltM", (0.05, 0.03, 0.02)), belted, brass(), 0.05, gap + 0.006)
    return main


def fatigues(p, c=(0.085, 0.1, 0.05), vest=None, shirt=None, boots_=(0.03, 0.026, 0.02)):
    """Army clothes: shirt, trousers with big pockets, laced boots, a vest full of pouches."""
    main = cloth("FatiguesM", c)
    shell(p, shirt and cloth("ShirtM", shirt) or main, 1.472, 0.98, 0.008, folds=0.006, hang=0.88, belt=1.02)
    collar(p, main, 0.045, 0.016, 0.01, 0.03, 1.466, fold=True, points=0.15)
    sleeves(p, main, 0.55, 0.008, 0.008, seed=2.0)
    trousers(p, main, 1.05, 0.80, 0.014, 0.011)
    boots(p, hide_("BootM", boots_, 0.45), mat("SoleM", (0.015, 0.015, 0.015), 0, 0.9, kind="rubber"), 0.24, 0.008, laces=cloth("LaceM", (0.03, 0.03, 0.025)))
    belt(p, cloth("WebM", tuple(v * 0.6 for v in c)), 1.02, steel((0.2, 0.2, 0.18), 0.5, "BuckleM"), 0.05, 0.016)
    tree = clothes_tree(p)
    for s in (1, -1):
        for z in (0.68,):
            side_pocket(p, main, s, z, tree)
    if vest:
        v = cloth("VestM", vest)
        shell(p, v, 1.47, 1.04, 0.02, None, folds=0.002, hang=0.95, thick=0.012, arms=0.105)
        tree = clothes_tree(p)
        for x in (-0.1, -0.034, 0.034, 0.1):
            pocket(p, v, x, 1.12, 0.056, 0.12, True, tree, button=steel(name="SnapM"), deep=0.034)
        for x in (-0.085, 0.085):
            pocket(p, v, x, 1.29, 0.085, 0.07, True, tree, button=steel(name="SnapM"), deep=0.02)
            ribbon(p, [(x, -0.4, 1.39), (x * 1.25, -0.03, 1.5), (x * 1.15, 0.4, 1.38)], 0.05, v, tree, "skin", 0.004, 0.009)
    return main


def side_pocket(p, material, s, z, tree, w=0.115, h=0.13):
    hit = tree.ray_cast(Vector((s * 0.5, -0.02, z * p.tall)), Vector((-s, 0, 0)))
    if hit[0]:
        m = on(p, *hit[0], tree)
        p.put(box((w, h, 0.016), material, 0.005, m @ Matrix.Translation((0, 0, 0.004))), "thigh." + ("L" if s > 0 else "R"))
        p.put(box((w * 1.06, h * 0.38, 0.007), material, 0.003, m @ Matrix.Translation((0, h * 0.36, 0.014))), "thigh." + ("L" if s > 0 else "R"))


def robe(p, c, low=0.04, gap=0.024, flare=0.24, wide=0.05, kind="cloth", rough=0.85, torn=0.0, trim=None, belted=None, name="RobeM", flutes=9, front=None):
    """A long robe with wide sleeves."""
    main = mat(name, c, 0.0, rough, kind=kind)
    shell(p, main, 1.476, low, gap, front, flare, 0.95, 0.009, flutes, belted, 5.0, "drape", 0.007, torn=torn, keep=0.5)
    sleeves(p, main, 0.55, 0.014, 0.009, seed=3.0, puff=lambda t: wide * t * t, cling=0.0)
    if trim:
        ribbon(p, [(0, -0.4, 1.40 - p.drop), (0, -0.45, 1.2), (0, -0.5, 0.9), (0, -0.7, 0.5), (0, -0.9, low + 0.06)], 0.075, trim, None, "drape", 0.004, 0.004, 40)
    return main


def gown(p, c, top=1.33, low=0.05, flare=0.3, kind="velvet", rough=0.45, slit=0.0, gap=0.004, name="GownM", torn=0.0, flutes=11):
    main = mat(name, c, 0.0, rough, kind=kind)
    main["spec"] = {**main["spec"].to_dict(), "folds": 0.28}
    front = (lambda z: 0.0 if z > 0.85 else (0.85 - z) * slit) if slit else None
    shell(p, main, top, low, gap, front, flare, 0.0, 0.002, flutes, 1.08, 2.0, "drape", 0.004, torn=torn, keep=0.5, dip=0.05)
    return main


def chain(p, points, material, size=0.011, tree=None, bind="skin", lift=0.006, n=0):
    """Links lying along points on the clothes."""
    tree = tree or clothes_tree(p)
    path = curve([Vector(q) * p.tall for q in points], 60)
    spots = []
    for q in path:
        loc, nn, _, d = tree.find_nearest(q)
        if d > 0.06:                       # (from well outside: straight in)
            hit = tree.ray_cast(q, Vector((-q.x * 0.6, -q.y, 0)).normalized())
            if hit[0]:
                loc, nn = hit[0], hit[1] if hit[1].dot(q - hit[0]) > 0 else -hit[1]
        spots.append(loc + nn * lift)
    for _ in range(8):
        spots = [spots[0]] + [(spots[i - 1] + spots[i] * 2 + spots[i + 1]) / 4 for i in range(1, len(spots) - 1)] + [spots[-1]]
    gone, k, step = 0.0, 0, size * 1.45
    for a, e in zip(spots, spots[1:]):
        long = (e - a).length
        if long < 1e-6:
            continue
        d = (e - a) / long
        while gone + long >= (k + 1) * step:
            b = a + d * ((k + 1) * step - gone)
            q = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
            m = Matrix.Translation(b) @ q @ Matrix.Rotation(math.pi / 2 * (k % 2) + 0.7, 4, "Z") @ Matrix.Scale(1.45, 4, (0, 0, 1))
            p.put(ring(size * 0.6, size * 0.17, material, m, steps=10, sides=5), bind)
            k += 1
        gone += long


def epaulettes(p, material, fringe=None):
    tree = clothes_tree(p)
    for s in (1, -1):
        x = p.j["arm"].x * s
        hit = tree.ray_cast(Vector((x * 0.93, 0, 1.8 * p.tall)), Vector((0, 0, -1)))
        if hit[0]:
            m = Matrix.Translation(hit[0]) @ Matrix.Rotation(0.38 * s, 4, "Y")
            p.put(lathe([(0, 0.016), (0.045, 0.012), (0.056, 0.004), (0.056, -0.004), (0, -0.004)], material, 26, matrix=m @ Matrix.Scale(1.15, 4, (1, 0, 0))), "shoulder." + ("L" if s > 0 else "R"))
            for k in range(20):
                a = math.pi * (k / 19 - 0.5)
                q = m @ Vector((math.cos(a) * 0.056 * s * 1.15, math.sin(a) * 0.056, 0.0))
                p.put(tube([q, q + Vector((0.008 * s, 0, -0.022)), q + Vector((0.009 * s, 0, -0.045))], [0.0042, 0.0045, 0.0035], fringe or material, 5), "shoulder." + ("L" if s > 0 else "R"))


def badge(p, x, z, make, tree=None, bind="chest", y=-0.5):
    """make(matrix) pins something to the clothes at x, z: its face along +Z."""
    tree = tree or clothes_tree(p)
    hit = tree.ray_cast(Vector((x * p.tall, y, z * p.tall)), Vector((0, 1 if y < 0 else -1, 0)))
    m = on(p, *(hit[0] or (x, y * 0.3, z)), tree)
    before = set(bpy.data.objects)
    make(m)
    for o in [o for o in bpy.data.objects if o not in before]:
        p.put(o, bind)


FLAT = Matrix.Rotation(-math.pi / 2, 4, "X")      # plates (made facing -Y) laid facing +Z


def medal(m, c=(0.5, 0.04, 0.03)):
    box((0.02, 0.026, 0.003), cloth("RibbonM%.2f" % c[0], c), 0.0, m)
    lathe([(0, 0.004), (0.009, 0.004), (0.012, 0.002), (0.012, 0), (0, 0)], brass(), 16, matrix=m @ Matrix.Translation((0, -0.024, 0)))


def wear(p, fn, bind="head", at_=(0, -0.042, 1.625), tilt=(0, 0)):
    """fn builds in head space (metres on the base head, its middle at the origin, front -Y)."""
    m = Matrix.Translation(p.at(*at_)) @ Matrix.Rotation(tilt[0], 4, "X") @ Matrix.Rotation(tilt[1], 4, "Y") @ Matrix.Scale(p.headsize, 4)
    before = set(bpy.data.objects)
    fn(m)
    for o in [o for o in bpy.data.objects if o not in before]:
        p.put(o, bind)


def beret(p, c, badge_=None, side=1):
    m = cloth("BeretM", c)

    def lift(a, r):
        k = smooth(r, 0.3, 1.0)
        return (-0.05 * k * max(0.0, math.sin(a) * side) + 0.012 * math.cos(a * 3) * k * 0.4, 1.0 + 0.22 * k * max(0, math.sin(a) * side))
    brimmed(p, [(0, 0.068), (0.05, 0.066), (0.095, 0.055), (0.118, 0.034), (0.112, 0.012), (0.096, 0.004), (0.094, -0.012), (0.09, -0.012)], m, (0.02, 0.0), 1.645, brim=lift)
    if badge_:
        wear(p, lambda q: badge_(q @ Matrix.Translation((-0.035 * side, -0.108, 0.045)) @ Matrix.Rotation(math.pi / 2 - 0.35, 4, "X") @ Matrix.Rotation(-0.25 * side, 4, "Y")))


def peaked(p, c, band=(0.03, 0.03, 0.03), badge_=None, peak=(0.01, 0.01, 0.01), z=1.638, tilt=-0.04):
    m = cloth("CapM", c)
    brimmed(p, [(0, 0.075), (0.06, 0.078), (0.118, 0.07), (0.126, 0.058), (0.106, 0.034), (0.097, 0.03), (0.096, 0.0), (0.091, 0.0)], m, (tilt, 0), z, brim=lambda a, r: (0.018 * smooth(r, 0.5, 1) * max(0, math.cos(a)), 1.0))
    brimmed(p, [(0.0975, 0.03), (0.0985, 0.028), (0.0985, 0.002), (0.0975, 0.0)], mat("BandM", band, 0.0, 0.5, kind="velvet"), (tilt, 0), z)

    def rest(q):
        pts = []
        for i in range(13):
            a = -1.05 + 2.1 * i / 12
            pts.append((a, math.cos(a / 1.05 * math.pi / 2)))
        bm_top, n = [], len(pts)
        import bmesh as _b
        bm = _b.new()
        rows = []
        for t in (0.0, 0.5, 1.0):
            rows.append([bm.verts.new((math.sin(a) * (0.086 + 0.05 * t * k * 0.4), -math.cos(a) * 0.104 - 0.052 * t * k, 0.004 - 0.022 * t * k)) for a, k in pts])
        for u, w in zip(rows, rows[1:]):
            for i in range(n - 1):
                bm.faces.new((u[i], u[i + 1], w[i + 1], w[i]))
        o = add(bm, mat("PeakM", peak, 0.2, 0.14, kind="lacquer"), smooth=True)
        sculpt.change(o, "SOLIDIFY", thickness=0.004, offset=-1.0)
        own_place_again(o)
        o.data.transform(q)
        if badge_:
            badge_(q @ Matrix.Translation((0, -0.113, 0.034)) @ Matrix.Rotation(math.pi / 2 - 0.2, 4, "X"))
    wear(p, rest, at_=(0, -0.042, z), tilt=(tilt, 0))


def star_badge(c=None, r=0.02):
    return lambda m: plate(star(5, r, r * 0.42), 0.006, c or brass(), 0.0015, m @ FLAT)


def goggles(p, z=1.65, glass=(0.05, 0.3, 0.1), glow=None, power=0.6, frame=None, down=False, strap=(0.03, 0.022, 0.016)):
    fr, g = frame or steel((0.2, 0.18, 0.15), 0.4, "GoggleM"), mat("GogglesGlass", glass, 0.1, 0.06, glow, power, kind="glass")
    path = []                                                              # (the strap: from one lens round the back to the other)
    for i in range(27):
        a = 0.46 + (math.tau - 0.92) * i / 26
        b = min(a, math.tau - a)
        zz = ramp(b, [(0.45, z), (1.4, z - 0.004), (math.pi, z - (0.04 if not down else 0.015))])
        path.append(p.at(0, -0.045, zz) + Vector((math.sin(a), -math.cos(a), 0)) * 0.16 * p.headsize)
    ribbon(p, path, 0.022, cloth("GStrapM", strap), p.tree, "head", 0.002, 0.004, 50)
    q = p.at(0, 0, z)
    for s in (1, -1):
        x = 0.034 * s * p.headsize
        hit = p.tree.ray_cast(Vector((x, -0.5, q.z)), Vector((0, 1, 0)))
        if hit[0]:
            m = Matrix.Translation(hit[0] + Vector((0, -0.014 if down else -0.022, 0))) @ Matrix.Rotation(0.22 * s, 4, "Z") @ Matrix.Rotation(math.pi / 2 - (0.0 if down else 0.45), 4, "X") @ Matrix.Scale(p.headsize, 4)
            p.put(lathe([(0.03, -0.012), (0.033, 0.0), (0.033, 0.012), (0.029, 0.017), (0.025, 0.014), (0.025, 0.006)], fr, 26, matrix=m), "head")
            p.put(lathe([(0, 0.013), (0.015, 0.0115), (0.0255, 0.007)], g, 22, matrix=m), "head")
    wear(p, lambda m: tube([(-0.012, 0, 0), (0, -0.004, 0.003), (0.012, 0, 0)], [0.004, 0.004, 0.004], fr, 8, matrix=m), at_=(0, -0.158 if down else -0.13, z))


def shades(p, c=(0.008, 0.008, 0.01), round_=False, frame=None, clear=False):
    fr = frame or mat("FrameM", (0.012, 0.012, 0.012), 0.3, 0.25, kind="lacquer")
    g = mat("LensM", c, 0.15, 0.04, kind="glass", alpha=0.35 if clear else 1.0)
    T = p.headsize

    def fn(m):
        for s in (1, -1):
            q = m @ Matrix.Translation((0.0335 * s, 0, 0)) @ Matrix.Rotation(0.13 * s, 4, "Z")
            if round_:
                ring(0.0225, 0.0016, fr, q, steps=30, sides=6)
                lathe([(0, 0.0015), (0.0225, 0.0)], g, 24, matrix=q @ Matrix.Rotation(math.pi / 2, 4, "X"))
            else:
                plate([(-0.026, 0.014), (0.027, 0.016), (0.026, -0.006), (0.014, -0.019), (-0.013, -0.018), (-0.024, -0.006)][::s], 0.0035, g, 0.001, q)
                tube([q.inverted() @ (q @ Vector(v)) for v in [(-0.027, 0, 0.015), (0, -0.001, 0.0175), (0.029, 0, 0.0165)]], [0.0022] * 3, fr, 6, matrix=q)
            tube([(0.06 * s, 0.004, 0.012), (0.073 * s, 0.03, 0.01), (0.08 * s, 0.105, 0.006)], [0.0022] * 3, fr, 6, matrix=m)
        tube([(-0.0085, 0, 0.007), (0, -0.003, 0.0095), (0.0085, 0, 0.007)], [0.002] * 3, fr, 6, matrix=m)
    wear(p, fn, at_=(0, -0.1535, 1.574))


def cigarette(p, cigar=False):
    def fn(m):
        q = m @ Matrix.Rotation(0.25, 4, "Z") @ Matrix.Rotation(math.pi / 2 + 0.12, 4, "X")
        r, l = (0.0078, 0.085) if cigar else (0.0036, 0.06)
        lathe([(0, 0), (r, 0), (r, l), (0, l)], mat("CigarM", (0.16, 0.075, 0.035), 0, 0.8, kind="wood") if cigar else cloth("CigM", (0.75, 0.72, 0.66)), 12, matrix=q)
        lathe([(0, l), (r * 0.95, l), (r * 0.8, l + 0.006), (0, l + 0.007)], mat("EmberM", (1, 0.2, 0.02), 0, 0.6, (1.0, 0.25, 0.03), 1.4), 12, matrix=q)
    wear(p, fn, "jaw", (0.014, -0.15, 1.5045))


def horns(p, c, size=1.0, spread=0.045, back=0.05):
    m = mat("HornM", c, 0.05, 0.4, kind="bone")
    for s in (1, -1):
        o = tube([p.at(spread * s, -0.09, 1.655), p.at((spread + 0.018 * size) * s, -0.1, 1.655 + 0.028 * size), p.at((spread + 0.022 * size) * s, -0.085 + back * 0.4 * size, 1.655 + 0.058 * size), p.at((spread + 0.01 * size) * s, -0.075 + back * size, 1.655 + 0.08 * size)],
                 [0.014 * size, 0.011 * size, 0.007 * size, 0.001], m, 12)
        p.put(o, "head")


def staff(p, side, make_top, material=None, low=-1.05, high=0.75, r=0.014):
    def fn(m):
        tube([(0, 0, low), (0, 0, low * 0.5), (0, 0, 0), (0, 0, high)], [r * 0.8, r * 1.05, r, r], material or mat("StaffM", (0.07, 0.045, 0.03), 0, 0.6, kind="wood"), 12, matrix=m, smooth=True)
        make_top(m @ Matrix.Translation((0, 0, high)))
    held(p, side, fn)


def rifle(m, long=0.6, scope=False):
    """A gun held by its grip, its barrel along -Y of the fist's frame (away from the thumb side is down)."""
    met, dk, wd = steel((0.07, 0.075, 0.08), 0.42, "GunM"), mat("GunDark", (0.02, 0.02, 0.022), 0.4, 0.5, kind="metal"), mat("StockM", (0.12, 0.06, 0.03), 0, 0.5, kind="wood")
    q = m @ Matrix.Rotation(-0.25, 4, "X")
    box((0.028, 0.04, 0.10), wd, 0.008, q @ Matrix.Translation((0, 0, -0.01)))
    box((0.042, 0.30, 0.062), met, 0.006, q @ Matrix.Translation((0, -0.10, 0.07)))
    box((0.036, 0.28, 0.075), wd, 0.014, q @ Matrix.Translation((0, 0.2, 0.045)) @ Matrix.Rotation(0.12, 4, "X"))
    box((0.026, 0.05, 0.13), dk, 0.005, q @ Matrix.Translation((0, -0.13, 0.0)) @ Matrix.Rotation(-0.2, 4, "X"))
    box((0.036, 0.2, 0.045), wd, 0.01, q @ Matrix.Translation((0, -0.32, 0.068)))
    lathe([(0, 0), (0.0095, 0), (0.0095, long), (0.015, long), (0.015, long + 0.06), (0.006, long + 0.06), (0.006, long)], met, 14, matrix=q @ Matrix.Translation((0, -0.24, 0.078)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    if scope:
        lathe([(0, 0), (0.02, 0), (0.02, 0.04), (0.013, 0.07), (0.013, 0.16), (0.022, 0.2), (0.022, 0.24), (0, 0.235)], dk, 18, matrix=q @ Matrix.Translation((0, 0.02, 0.135)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
        for y in (-0.03, -0.12):
            box((0.012, 0.018, 0.03), met, 0.002, q @ Matrix.Translation((0, y, 0.112)))


# ── Arsonists ────────────────────────────────────────────────────────────────

@who
def fuse():
    p = person("fuse", (0.58, 0.36, 0.26), (0.1, 0.06, 0.03), (0.03, 0.02, 0.016), sex="female", tall=1.0, seed=4, dirt=0.35, freckles=0.5,
               face=dict(cap=0.95, brows=1.0, eyes=0.5, shadow=0.25, nose=0.2))
    main = cloth("WorkShirt", (0.045, 0.05, 0.06))
    shell(p, cloth("TankM", (0.3, 0.1, 0.05)), 1.40, 1.0, 0.004, folds=0.002, hang=0.2)
    f = lambda z: ramp(z, [(0.86, 0.05), (1.15, 0.035), (1.45, 0.06)])        # noqa: E731
    shell(p, main, 1.47, 0.86, 0.012, f, 0.05, 0.85, 0.008, seed=2.0, bind="drape")
    collar(p, main, 0.04, 0.02, 0.012, 0.065, 1.462, fold=True, points=0.2)
    sleeves(p, main, 0.40, 0.011, 0.01)
    trousers(p, cloth("JeansM", (0.035, 0.045, 0.07)), 1.03, 0.80, 0.007, 0.008)
    boots(p, hide_("BootM", (0.10, 0.045, 0.02)), mat("SoleM", (0.02, 0.018, 0.015), 0, 0.9, kind="rubber"), 0.24, 0.008, laces=cloth("LaceM", (0.4, 0.3, 0.1)))
    belt(p, hide_("BeltM", (0.09, 0.045, 0.02)), 1.0, brass(), 0.05, 0.02)
    tree = clothes_tree(p)
    for i, x in enumerate((-0.13, -0.09, 0.1, 0.14)):                      # sticks of dynamite and tools on the belt
        badge(p, x, 0.965, lambda m: (lathe([(0, -0.06), (0.011, -0.06), (0.012, 0.05), (0, 0.05)], cloth("StickM", (0.45, 0.03, 0.02)), 12, matrix=m @ Matrix.Translation((0, 0, 0.014)) @ Matrix.Rotation(-math.pi / 2, 4, "X")),
                                      tube([(0, 0.05, 0.014), (0.004, 0.075, 0.018), (0.012, 0.085, 0.022)], [0.002] * 3, cloth("FuseCord", (0.6, 0.5, 0.3)), 5, matrix=m)), tree, "hips")
    gloves(p, hide_("GloveM", (0.12, 0.07, 0.04)), 0.02, 0.004, fingerless=True)
    hair(p, p.hair_m, "bun", length=0.15)
    path = [p.at(0.0, 0.055, 1.60), p.at(0.03, 0.06, 1.52), p.at(0.09, 0.02, 1.44), p.at(0.1, -0.075, 1.38), p.at(0.095, -0.115, 1.28), p.at(0.09, -0.125, 1.2)]      # the braid, over her shoulder
    braid(p, path, 0.024)
    shades(p, (0.42, 0.22, 0.04), True, brass(), clear=True)
    return p


def braid(p, path, r=0.024, bind="skin"):
    pts = curve(path, 60)
    for s in range(3):
        a0 = math.tau * s / 3
        line, rs = [], []
        for i, q in enumerate(pts):
            t = i / 60
            d = (pts[min(60, i + 1)] - pts[max(0, i - 1)]).normalized()
            u = d.cross(Vector((0.2, 1, 0.1))).normalized()
            w = d.cross(u)
            a = a0 + t * 30
            k = r * (1.0 - 0.4 * t)
            line.append(q + (u * math.cos(a) * 0.62 + w * math.sin(a * 2) * 0.3) * k)
            rs.append(k * 0.56)
        bm_o = tube(line[::2], rs[::2], mat("BraidM", tuple(p.hair_m["spec"]["color"]), 0, 0.5, kind="cloth"), 8)
        p.put(bm_o, bind)
    p.put(ball(r * 0.7, hide_("TieM2", (0.4, 0.05, 0.02)), Matrix.Translation(pts[-1])), bind)


@who
def ashen():
    p = person("ashen", (0.44, 0.27, 0.2), (0.35, 0.12, 0.03), (0.02, 0.018, 0.018), seed=6, heft=0.2, dirt=0.6,
               face=dict(gaunt=0.9, brow=0.6, frown=0.7, stubble=0.8, cap=0.9, shadow=0.7, age=0.4, hook=0.4, scars=[((-0.05, -0.12, 1.61), (-0.03, -0.14, 1.52), 0.006), ((-0.06, -0.1, 1.57), (-0.05, -0.12, 1.5), 0.01)]))
    shell(p, cloth("ShirtM", (0.06, 0.055, 0.05)), 1.47, 0.95, 0.007, lambda z: ramp(z, [(1.3, 0.0), (1.47, 0.05)]), folds=0.006)
    trousers(p, cloth("PantsM", (0.045, 0.04, 0.038)), 1.04, 0.8, 0.012, 0.011)
    boots(p, hide_("BootM", (0.05, 0.035, 0.025)), mat("SoleM", (0.02, 0.018, 0.015), 0, 0.9, kind="rubber"), 0.28, 0.01)
    longcoat(p, (0.10, 0.06, 0.035), 0.28, torn=0.1, lining=(0.35, 0.03, 0.02), folds=0.012, belted=None)
    gasmask(p, 1.38)
    belt(p, hide_("BeltM", (0.05, 0.03, 0.02)), 1.0, brass(), 0.05, 0.02)
    hair(p, p.hair_m, "long", 300, length=0.3)
    streak = mat("HairStreak", (0.55, 0.52, 0.48), 0, 0.5, kind="hair")
    grow(p, streak, roots(p, lambda q: p.scalp(p.at(q.x, q.y, q.z)) > 0 and 0.012 < q.x < 0.04 and q.y < -0.04, 24, 4), lambda q, t: (0.6, 1.0, 0.3 - t), 0.3, 0.02, steps=11, lift=(0.018, 0.026), fall=0.95)
    beard(p, p.hair_m, 0.022, 160)

    def lantern(m):
        ir, gl = steel((0.12, 0.09, 0.07), 0.6, "IronM"), mat("LanternGlow", (1.0, 0.4, 0.05), 0, 0.4, (1.0, 0.36, 0.05), 1.4)
        q = m @ Matrix.Rotation(-math.pi / 2, 4, "X")
        ring(0.045, 0.004, ir, m, steps=24, sides=6)
        q = m @ Matrix.Translation((0, 0, -0.2))
        lathe([(0, 0.15), (0.02, 0.145), (0.055, 0.11), (0.055, 0.1), (0.045, 0.1)], ir, 24, matrix=q)
        lathe([(0.0, -0.0), (0.06, 0.0), (0.06, -0.025), (0, -0.025)], ir, 24, matrix=q)
        lathe([(0.03, 0.0), (0.042, 0.03), (0.042, 0.07), (0.03, 0.1)], gl, 20, matrix=q)
        for k in range(4):
            a = math.tau * k / 4
            tube([(0.052 * math.cos(a), 0.052 * math.sin(a), 0), (0.052 * math.cos(a), 0.052 * math.sin(a), 0.1)], [0.004] * 2, ir, 6, matrix=q)
    held(p, "L", lantern)
    return p


@who
def sister():
    p = person("sister", (0.62, 0.42, 0.34), (1.0, 0.35, 0.02), (0.32, 0.035, 0.012), (1.0, 0.32, 0.02), (0.9, 0.55, 0.3), sex="female", seed=7, freckles=0.4,
               face=dict(sharp=0.6, brows=0.9, cap=0.9, shadow=0.5, frown=0.4, lips=0.3))
    gold = brass()
    main = robe(p, (0.022, 0.016, 0.018), trim=mat("GoldCloth", (0.3, 0.16, 0.03), 0.4, 0.4, kind="velvet"), belted=1.08)
    collar(p, main, 0.06, 0.03, 0.02, 0.03, 1.455)
    shoes(p)
    cape(p, mat("CapeM", (0.12, 0.012, 0.01), 0, 0.6, kind="velvet"), 1.46, 0.2, 0.5, gap=0.045)
    belt(p, gold, 1.08, None, 0.03, 0.03)
    chain(p, [(-0.13, 0.05, 1.5), (-0.09, -0.3, 1.38), (0, -0.35, 1.27), (0.09, -0.3, 1.38), (0.13, 0.05, 1.5)], gold, 0.011)
    badge(p, 0, 1.255, lambda m: (plate([(-0.006, 0.04), (0.006, 0.04), (0.006, 0.012), (0.024, 0.012), (0.024, 0.0), (0.006, 0.0), (0.006, -0.035), (-0.006, -0.035), (-0.006, 0.0), (-0.024, 0.0), (-0.024, 0.012), (-0.006, 0.012)], 0.008, gold, 0.002, m @ Matrix.Translation((0, 0, 0.012)) @ FLAT), None))
    hair(p, p.hair_m, "down", 340, length=0.4, part=0.01)

    def halo(m):
        g = mat("HaloGlow", (1.0, 0.5, 0.08), 0.3, 0.3, (1.0, 0.42, 0.05), 1.2)
        ring(0.15, 0.006, g, m, steps=60, sides=8)
        for i in range(17):
            a = math.tau * i / 17
            gem([(0, 0.075 if i % 2 else 0.045), (0.009, 0), (0, -0.01), (-0.009, 0)], 0.012, gold if i % 2 else g, matrix=m @ Matrix.Rotation(a, 4, "Y") @ Matrix.Translation((0, 0, 0.152)))
    wear(p, halo, at_=(0, 0.06, 1.66))

    def top(m):
        for k in range(5):
            a = math.tau * k / 5
            tube([(0.01 * math.cos(a), 0.01 * math.sin(a), 0), (0.06 * math.cos(a), 0.06 * math.sin(a), 0.05), (0.055 * math.cos(a), 0.055 * math.sin(a), 0.12), (0.02 * math.cos(a), 0.02 * math.sin(a), 0.17)], [0.009, 0.008, 0.007, 0.003], gold, 8, matrix=m)
        ball(0.035, mat("CoalM", (1, 0.3, 0.03), 0, 0.5, (1.0, 0.3, 0.03), 1.4), m @ Matrix.Translation((0, 0, 0.06)))
        fire(0.3, 0.17, matrix=m @ Matrix.Translation((0, 0, 0.03)))
    staff(p, "R", top, steel((0.1, 0.07, 0.05), 0.5, "IronM"))
    return p


# ── Militia ──────────────────────────────────────────────────────────────────

LIME = (0.35, 1.0, 0.06)


def armband(p, s, c, tree, at_=0.17, wide=0.075):
    cuff_ring(p, s, at_, cloth("ArmbandM", c), wide, tree, 0.004)


@who
def graves():
    p = person("graves", (0.46, 0.27, 0.19), (0.1, 0.5, 0.04), (0.09, 0.075, 0.06), (0.3, 1.0, 0.08), px=2048, seed=11, heft=0.6, wide=1.04, tall=1.03,
               face=dict(brow=0.8, frown=0.9, jaw=0.6, age=0.8, cap=0.7, brows=1.0, shadow=0.5, nose=0.4, scars=[((0.02, -0.13, 1.615), (0.045, -0.12, 1.545), 0.006)]))
    p.skin["spec"] = {**p.skin["spec"].to_dict(), "freckles": 0.2}
    fatigues(p, (0.07, 0.085, 0.04), (0.05, 0.058, 0.032))
    longcoat(p, (0.075, 0.085, 0.05), 0.25, gap=0.034, lapel=True, stand=False, torn=0.04, flare=0.24, folds=0.013, deep=1.12)
    scarf(p, cloth("ScarfM", (0.12, 0.13, 0.07)), 2, 0.026, 1.455, (0.06, 0.24), gap=0.03)
    tree = clothes_tree(p)
    armband(p, 1, (0.16, 0.42, 0.03), tree)
    epaulettes(p, cloth("BoardM", (0.05, 0.06, 0.03)), cloth("FringeM", (0.2, 0.2, 0.1)))
    for i in range(3):
        badge(p, 0.125, 1.33 - 0.036 * i, lambda m: box((0.05, 0.02, 0.004), cloth("RibM%d" % i, ((0.5, 0.08, 0.03), (0.1, 0.35, 0.05), (0.55, 0.45, 0.08))[i]), 0.0, m), tree)
    beret(p, (0.05, 0.07, 0.025), star_badge(mat("LimeStar", (0.3, 0.8, 0.05), 0.6, 0.3, LIME, 0.5), 0.02))
    beard(p, p.hair_m, 0.03, 260, chin=0.012, cheeks=0.005)
    hair(p, p.hair_m, "short", 200)
    gloves(p, hide_("GloveM", (0.035, 0.03, 0.022)), 0.02, 0.004)
    return p


@who
def ironwall():
    p = person("ironwall", (0.42, 0.24, 0.17), (0.08, 0.12, 0.08), (0.05, 0.035, 0.022), seed=12, heft=2.4, wide=1.13, tall=1.08, belly=3, head=0.97,
               face=dict(jaw=1.0, brow=0.8, fat=0.4, nose=0.7, broken=0.7, frown=0.6, cap=0.9, ears=0.5))
    fatigues(p, (0.06, 0.075, 0.035), (0.045, 0.05, 0.028))
    steel_ = mat("PlateM", (0.1, 0.13, 0.05), 0.7, 0.45, kind="paint")
    tree = clothes_tree(p)
    for s in (1, -1):
        for k in range(3):                                                   # shoulder armour
            a = p.j["arm"]
            m = Matrix.Translation((a.x * s + s * 0.045 * k, a.y, a.z + 0.045 - 0.05 * k)) @ Matrix.Rotation(s * (0.45 + 0.28 * k), 4, "Y")
            o = lathe([(0, 0.05), (0.05, 0.045), (0.095, 0.02), (0.108, -0.012), (0.1, -0.014), (0, 0.03)], steel_, 28, matrix=m @ Matrix.Scale(0.9 - 0.06 * k, 4))
            p.put(o, "shoulder." + "LR"[s < 0] if k == 0 else "arm." + "LR"[s < 0])
    goggles(p, 1.576, (0.05, 0.45, 0.04), LIME, 0.9, down=True)
    beard(p, p.hair_m, 0.055, 280, chin=0.03)
    skullcap(p, cloth("CapKnit", (0.05, 0.055, 0.035)), lambda q: 1.625 - 0.03 * smooth(q.y, -0.08, 0.04), 0.007)
    gloves(p, hide_("GloveM", (0.03, 0.026, 0.02)), 0.02, 0.005)

    def shield(m):                                                          # a car door with a handle
        pa, tr = mat("DoorM", (0.13, 0.19, 0.05), 0.6, 0.4, kind="paint"), steel((0.25, 0.26, 0.24), 0.4, "TrimM")
        q = Matrix.Translation(m.translation + Vector((0.05, -0.05, 0.03))) @ Matrix.Rotation(1.1, 4, "Z") @ Matrix.Rotation(0.1, 4, "X")
        plate([(-0.42, -0.45), (0.38, -0.45), (0.44, -0.2), (0.44, 0.18), (0.30, 0.52), (-0.18, 0.55), (-0.42, 0.2)], 0.05, pa, 0.016, q)
        plate([(-0.34, 0.2), (0.36, 0.2), (0.26, 0.46), (-0.16, 0.48)], 0.055, mat("DoorGlass", (0.02, 0.04, 0.03), 0.1, 0.1, kind="glass"), 0.004, q)
        for x in range(-3, 4):
            tube([(x * 0.1 + 0.03, -0.035, 0.18), (x * 0.09 + 0.03, -0.035, 0.49)], [0.007] * 2, tr, 6, matrix=q)
        plate(star(5, 0.17, 0.07), 0.012, mat("LimeStar", (0.3, 0.8, 0.05), 0.4, 0.35, LIME, 0.35), 0.003, q @ Matrix.Translation((0.0, -0.032, -0.12)))
        for x, z in ((-0.38, -0.4), (0.34, -0.4), (0.4, 0.14), (-0.38, 0.14), (0.0, -0.41)):
            bolt(x, z, -0.028, 0.012, tr, q)
        box((0.09, 0.02, 0.022), tr, 0.006, q @ Matrix.Translation((0.3, -0.035, 0.08)))
    held(p, "L", shield)
    return p


@who
def kessler():
    p = person("kessler", (0.5, 0.31, 0.22), (0.2, 0.3, 0.32), (0.05, 0.04, 0.03), seed=13, heft=0.3,
               face=dict(gaunt=0.7, brow=0.6, frown=0.6, stubble=0.7, shadow=0.5, brows=0.8, age=0.3, paint=0.7), shade=(0.05, 0.075, 0.03))
    fatigues(p, (0.06, 0.07, 0.035), (0.04, 0.045, 0.025))
    leaf = [cloth("LeafA", (0.07, 0.10, 0.03)), cloth("LeafB", (0.12, 0.12, 0.05)), cloth("LeafC", (0.045, 0.055, 0.025))]
    cape(p, leaf[2], 1.46, 0.62, 0.45, 0.2, 0.03, torn=0.12)
    tree, rng = clothes_tree(p), random.Random(5)
    for i in range(210):                                                     # the ghillie: rags all over the cape
        a, z = rng.uniform(0.6, math.tau - 0.6), rng.uniform(0.68, 1.47)
        d = Vector((math.sin(a), -math.cos(a), 0))
        hit = tree.ray_cast(d * 0.9 + Vector((0, 0, z * p.tall)), -d)
        if hit[0]:
            n = hit[1] if hit[1].dot(d) > 0 else -hit[1]
            q = hit[0]
            l = rng.uniform(0.07, 0.16)
            sd = n.cross(Vector((0, 0, 1))) * rng.uniform(-0.03, 0.03)
            p.put(tube([q, q + n * 0.02 + sd * 0.5 - Vector((0, 0, l * 0.4)), q + n * 0.024 + sd - Vector((0, 0, l))], [0.005, 0.011, 0.002], rng.choice(leaf), 4, flat=0.3, smooth=False), "drape")
    head_band(p, cloth("BandM", (0.10, 0.13, 0.05)), [(0, 1.635), (math.pi, 1.615)], 0.036, 0.002, 0.004)
    held(p, "R", lambda m: rifle(m, 0.62, True))
    return p


@who
def rhodes():
    p = person("rhodes", (0.52, 0.32, 0.23), (0.12, 0.09, 0.05), (0.07, 0.04, 0.02), seed=14, heft=0.8,
               face=dict(jaw=0.5, brow=0.4, cap=0.9, stubble=0.35, nose=0.4, age=0.3))
    main = fatigues(p, (0.10, 0.105, 0.06))
    shell(p, hide_("TankerJacket", (0.10, 0.06, 0.03)), 1.474, 0.94, 0.018, lambda z: ramp(z, [(0.94, 0.025), (1.3, 0.03), (1.47, 0.07)]), 0.0, 0.9, 0.008, belt=0.97)
    collar(p, mat("FurM", (0.32, 0.24, 0.15), 0, 0.95, kind="earth"), 0.05, 0.03, 0.02, 0.07, 1.462, fold=True, thick=0.014)
    sleeves(p, hide_("TankerJacket", (0.10, 0.06, 0.03)), 0.55, 0.013, 0.009)
    beret(p, (0.02, 0.022, 0.02), star_badge(r=0.018), side=-1)
    beard(p, p.hair_m, 0.0, 1, moustache=0.045, only=lambda q: False)
    hair(p, p.hair_m, "short")
    wear(p, lambda m: [(ring(0.036, 0.006, mat("PhoneM", (0.02, 0.02, 0.02), 0.2, 0.5, kind="rubber"), m @ Matrix.Translation((0.088 * s, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Z"), steps=24, sides=8), ball(0.034, mat("PhoneM", BLACK, 0.2, 0.5, kind="rubber"), m @ Matrix.Translation((0.092 * s, 0, 0)), scale=(0.5, 1, 1))) for s in (1, -1)], at_=(0, -0.03, 1.565))
    gloves(p, hide_("GloveM", (0.07, 0.04, 0.02)), 0.02, 0.004)
    return p


@who
def brannigan():
    p = person("brannigan", (0.48, 0.26, 0.18), (0.1, 0.5, 0.05), (0.27, 0.25, 0.22), LIME, seed=15, heft=3.4, wide=1.2, tall=1.16, belly=6, head=0.94,
               face=dict(jaw=0.9, brow=1.2, fat=0.7, nose=1.0, broken=0.5, frown=1.0, cap=0.8, age=0.8, ears=0.7, scars=[((-0.05, -0.12, 1.6), (-0.04, -0.13, 1.53), 0.007)]))
    fatigues(p, (0.055, 0.07, 0.03), (0.05, 0.05, 0.03))
    longcoat(p, (0.06, 0.07, 0.035), 0.35, lapel=False, stand=True, gap=0.036, torn=0.08, folds=0.014, deep=1.1, open_=0.09)
    beard(p, p.hair_m, 0.11, 420, chin=0.07, wide=0.02, cheeks=0.01, lift=(0.004, 0.035), steps=8)
    hair(p, p.hair_m, "long", 260, length=0.2, recede=0.4)
    brass_ = brass()
    tree = clothes_tree(p)
    sash(p, hide_("StrapM", (0.05, 0.035, 0.02)), tree, 1, 0.05)
    path = curve([Vector(v) * p.tall for v in ((0.135, -0.3, 1.425), (0.115, -0.3, 1.39), (0.03, -0.4, 1.26), (-0.08, -0.4, 1.12), (-0.2, -0.25, 1.02))], 26)
    for i, q in enumerate(path[2:]):                                        # a belt of cartridges
        hit = tree.ray_cast(q, Vector((-q.x * 0.6, -q.y, 0)).normalized())
        if hit[0]:
            d = (path[min(26, i + 3)] - path[i + 1]).normalized()
            n = -hit[1] if hit[1].dot(q - hit[0]) < 0 else hit[1]
            m = Matrix.Translation(hit[0] + n * 0.018) @ n.cross(d).to_track_quat("Z", "Y").to_matrix().to_4x4()
            p.put(lathe([(0, -0.045), (0.008, -0.045), (0.008, 0.015), (0.0055, 0.024), (0.0052, 0.036), (0, 0.05)], brass_, 10, matrix=m), "skin")
    gloves(p, hide_("GloveM", (0.03, 0.026, 0.02)), 0.02, 0.005, fingerless=True)
    held(p, "R", lambda m: rifle(m @ Matrix.Scale(1.25, 4), 0.7))
    return p


@who
def kowalski():
    p = person("kowalski", (0.62, 0.40, 0.30), (0.15, 0.25, 0.35), (0.2, 0.12, 0.05), seed=16, heft=1.6, wide=1.08, tall=1.09,
               face=dict(jaw=0.9, brow=0.4, cap=0.8, nose=0.5, broken=0.6, stubble=0.25, ears=0.7, smirk=0.6))
    fatigues(p, (0.085, 0.10, 0.05), (0.06, 0.065, 0.035))
    hm = mat("HelmetM", (0.09, 0.11, 0.045), 0.3, 0.6, kind="paint")
    brimmed(p, [(0, 0.098), (0.045, 0.092), (0.085, 0.068), (0.106, 0.03), (0.112, -0.005), (0.121, -0.018), (0.119, -0.022), (0.108, -0.012), (0.1, 0.02)], hm, (0.03, 0), 1.625, squash=(0.9, 1.08),
            brim=lambda a, r: (-0.03 * smooth(r, 0.85, 1.0) * max(0.0, -math.cos(a) * 0.6 + abs(math.sin(a)) * 0.5), 1.0))
    head_band(p, cloth("NetM", (0.04, 0.045, 0.025)), [(0, 1.655), (math.pi, 1.648)], 0.02, 0.022, 0.004)
    p.put(ribbon(p, [p.at(s * x, y, z) for s, x, y, z in ((1, 0.088, -0.035, 1.61), (1, 0.08, -0.06, 1.53), (1, 0.03, -0.12, 1.455), (-1, 0.03, -0.12, 1.455), (-1, 0.08, -0.06, 1.53), (-1, 0.088, -0.035, 1.61))], 0.014, hide_("StrapM", (0.05, 0.035, 0.02)), p.tree, "skin", 0.003, 0.003) and p.parts.pop(), "skin")
    gloves(p, hide_("GloveM", (0.05, 0.04, 0.025)), 0.02, 0.004, fingerless=True)
    held(p, "R", lambda m: rifle(m @ Matrix.Scale(1.1, 4), 0.5))
    return p


# ── Wildcard ─────────────────────────────────────────────────────────────────

def cards(m, n=3):
    red, wh = mat("CardRed", (0.5, 0.02, 0.02), 0, 0.35, kind="lacquer"), mat("CardWhite", (0.72, 0.7, 0.64), 0, 0.4, kind="lacquer")
    for i in range(n):
        q = m @ Matrix.Translation((0.004 * i, 0, 0.05)) @ Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Rotation((i - (n - 1) / 2) * 0.28, 4, "Y") @ Matrix.Translation((0, 0, 0.03))
        box((0.063, 0.0012, 0.09), wh, 0.0, q)
        gem([(0, 0.018), (0.012, 0), (0, -0.018), (-0.012, 0)], 0.0022, red, matrix=q)


def cane(p, side="L"):
    def top(m):
        g = brass()
        lathe([(0.0, 0.03), (0.02, 0.022), (0.026, 0.0), (0.017, -0.02), (0.012, -0.05), (0.0125, -0.09), (0, -0.09)], g, 24, matrix=m)
    staff(p, side, top, mat("CaneM", (0.012, 0.01, 0.01), 0.2, 0.15, kind="lacquer"), -0.80, 0.09, 0.0095)


@who
def vale():
    p = person("vale", (0.6, 0.38, 0.28), (0.22, 0.3, 0.34), (0.45, 0.44, 0.43), px=2048, seed=21, heft=0.1, tall=1.03,
               face=dict(sharp=0.7, chin=0.3, brow=0.2, smirk=1.0, cap=0.85, brows=0.75, age=0.35, shadow=0.25, stubble=0.12))
    suit(p, (0.62, 0.59, 0.53), (0.32, 0.012, 0.016), None, None, open_shirt=True, hanky=(0.45, 0.02, 0.02), rough=0.55)
    g = brass()
    chain(p, [(-0.06, -0.06, 1.462), (-0.045, -0.3, 1.40), (0, -0.35, 1.335), (0.045, -0.3, 1.40), (0.06, -0.06, 1.462)], g, 0.0055, lift=0.003)
    hair(p, p.hair_m, "back", 380, length=0.15)
    cane(p, "L")
    held(p, "R", lambda m: cards(m, 4))
    for f in ("index", "ring"):
        q = p.f[f][0].lerp(p.f[f][1], 0.5)
        d = (p.f[f][1] - p.f[f][0]).normalized()
        p.put(ring(0.0105, 0.0024, g, Matrix.Translation(q) @ d.to_track_quat("Y", "Z").to_matrix().to_4x4(), steps=20, sides=6), f + "1.L")
    return p


@who
def ruby():
    p = person("ruby", (0.5, 0.29, 0.2), (0.09, 0.05, 0.025), (0.014, 0.01, 0.012), sex="female", seed=22, tall=1.03, lips=(0.45, 0.01, 0.015),
               face=dict(lips=0.9, eyes=0.6, sharp=0.4, brows=1.0, cap=0.95, shadow=0.45, smirk=0.5), shade=(0.12, 0.02, 0.03))
    red = gown(p, (0.5, 0.012, 0.02), 1.335, 0.06, 0.24, kind="velvet", rough=0.3)
    shoes(p, (0.35, 0.01, 0.015), 0.07, 0.15)
    t = mat("TieM", BLACK, 0, 0.4, kind="velvet")
    choker(p, t)
    wear(p, lambda m: [lathe([(0.004, 0), (0.009, 0.012), (0.018, 0.03), (0, 0.032)], t, 14, matrix=m @ Matrix.Rotation(s * math.pi / 2, 4, "Y")) for s in (1, -1)], "neck", (0, -0.082, 1.443))
    hair(p, p.hair_m, "bun", length=0.15)
    tail = [(p.at(0, 0.06, 1.65), Vector((0, 1, 0.3)).normalized())] * 60
    grow(p, p.hair_m, [(q + Vector((random.uniform(-0.016, 0.016), 0, random.uniform(-0.012, 0.012))), n) for q, n in tail], lambda q, t: (hum_(q), 1.0 - 1.6 * t, 0.5 - 3 * t), 0.36, 0.022, steps=11, lift=(0.0, 0.01), fall=0.9, free=1.0, wild=0.2)
    gloves(p, mat("GloveSilk", BLACK, 0, 0.3, kind="velvet"), 0.2, 0.002)
    held(p, "R", lambda m: cards(m, 3))
    return p


def hum_(q):
    return 0.4 * math.sin(q.z * 40)


@who
def hugo():
    p = person("hugo", (0.55, 0.35, 0.26), (0.1, 0.1, 0.1), (0.05, 0.04, 0.03), seed=23, heft=2.8, wide=1.15, tall=1.12, head=0.95,
               face=dict(jaw=1.1, brow=0.9, nose=0.8, broken=0.8, fat=0.4, frown=0.5, stubble=0.4, brows=0.8, ears=0.6))
    suit(p, (0.02, 0.02, 0.024), (0.03, 0.03, 0.034), open_shirt=True)
    shades(p)
    chain(p, [(-0.06, -0.06, 1.455), (-0.05, -0.3, 1.41), (0, -0.35, 1.35), (0.05, -0.3, 1.41), (0.06, -0.06, 1.455)], brass(), 0.009)
    return p


@who
def fortune():
    p = person("fortune", (0.42, 0.24, 0.16), (0.3, 0.16, 0.03), (0.03, 0.018, 0.012), sex="female", seed=24, tall=1.04, lips=(0.4, 0.015, 0.02),
               face=dict(lips=0.8, sharp=0.5, eyes=0.7, brows=1.0, cap=0.9, smirk=0.7, shadow=0.45), shade=(0.25, 0.12, 0.02))
    g = brass()
    main = mat("CroupierM", (0.38, 0.012, 0.02), 0, 0.45, kind="velvet")
    shell(p, cloth("ShirtM", (0.66, 0.64, 0.58)), 1.472, 1.0, 0.004, folds=0.002, hang=0.3, belt=1.08)
    sleeves(p, cloth("ShirtM", (0.66, 0.64, 0.58)), 0.55, 0.008, 0.007, puff=lambda t: 0.012 * math.sin(t * math.pi))
    shell(p, main, 1.35, 0.98, 0.009, lambda z: ramp(z, [(1.18, 0.0), (1.35, 0.07)]) if z > 1.18 else 0.0, folds=0.001, hang=0.2, belt=1.08)
    gown(p, (0.02, 0.012, 0.016), 1.06, 0.08, 0.28, name="SkirtM", gap=0.012)
    shoes(p, (0.3, 0.01, 0.015), 0.07, 0.15)
    buttons(p, g, [1.0, 1.05, 1.1, 1.15], r=0.008)
    belt(p, g, 1.055, None, 0.022, 0.016)
    m0 = on(p, 0, -0.13 * p.tall, 1.385 * p.tall) @ Matrix.Translation((0, 0, 0.01))
    for s in (1, -1):
        p.put(lathe([(0.005, 0.0), (0.011, 0.014), (0.022, 0.036), (0.0, 0.038)], mat("TieM", (0.5, 0.3, 0.05), 0.2, 0.4, kind="velvet"), 16, matrix=m0 @ Matrix.Rotation(s * math.pi / 2, 4, "Y")), "chest")
    gloves(p, cloth("GloveWhite", (0.75, 0.74, 0.7)), 0.02, 0.003)
    hair(p, p.hair_m, "curls", 420, length=0.24, free=0.15, wild=0.3, lift=(0.005, 0.028))
    held(p, "R", lambda m: cards(m, 5))
    return p


@who
def deuce():
    p = person("deuce", (0.56, 0.35, 0.25), (0.1, 0.07, 0.04), (0.015, 0.012, 0.012), seed=25, tall=1.02,
               face=dict(sharp=0.5, smirk=0.9, cap=0.9, brows=1.0, stubble=0.3, shadow=0.3, chin=0.2))
    sh = cloth("ShirtM", (0.03, 0.028, 0.03))
    shell(p, sh, 1.472, 1.0, 0.006, lambda z: ramp(z, [(1.33, 0.0), (1.47, 0.05)]), folds=0.004, belt=1.04)
    collar(p, sh, 0.04, 0.016, 0.008, 0.045, 1.466, fold=True, points=0.3)
    sleeves(p, sh, 0.36, 0.008, 0.007)
    v = mat("VestM", (0.4, 0.015, 0.02), 0, 0.4, kind="velvet")
    shell(p, v, 1.39, 0.98, 0.011, lambda z: ramp(z, [(1.15, 0.004), (1.39, 0.09)]), folds=0.002, belt=1.05)
    buttons(p, brass(), [1.0, 1.045, 1.09, 1.135], 0.004, 0.007)
    trousers(p, cloth("TrouserM", (0.02, 0.02, 0.024)), 1.04, 0.85, 0.008, 0.006)
    shoes(p)
    hair(p, p.hair_m, "side", 340, length=0.1, part=0.03)
    held(p, "R", lambda m: cards(m, 5))
    held(p, "L", lambda m: cards(m, 2))
    return p


@who
def velvet():
    p = person("velvet", (0.68, 0.48, 0.40), (0.14, 0.22, 0.14), (0.012, 0.01, 0.014), sex="female", seed=26, tall=1.04, lips=(0.4, 0.008, 0.02),
               face=dict(lips=1.0, sharp=0.7, eyes=0.5, brows=1.0, cap=0.95, smirk=0.4, shadow=0.6), shade=(0.08, 0.015, 0.03))
    gown(p, (0.03, 0.01, 0.016), 1.33, 0.03, 0.34, name="GownM")
    shoes(p, (0.3, 0.008, 0.015), 0.06, 0.15)
    r = mat("RedSilk", (0.42, 0.01, 0.022), 0, 0.35, kind="velvet")
    tree = clothes_tree(p)
    shell(p, r, 1.335, 1.24, 0.008, None, folds=0.003, hang=0.0)
    belt(p, r, 1.08, brass(), 0.05, 0.012)
    choker(p, mat("ChokerM", BLACK, 0, 0.4, kind="velvet"))
    gloves(p, r, 0.24, 0.002)
    hair(p, p.hair_m, "down", 360, length=0.44, part=0.02)
    return p


@who
def roberto():
    p = person("roberto", (0.52, 0.32, 0.22), (0.1, 0.06, 0.03), (0.09, 0.085, 0.085), seed=27, heft=0.7, belly=1.5,
               face=dict(jaw=0.4, nose=0.6, age=0.5, cap=0.85, brows=1.0, stubble=0.3, smirk=0.4))
    sh = cloth("ShirtM", (0.66, 0.65, 0.6))
    shell(p, sh, 1.472, 1.0, 0.007, folds=0.005, belt=1.04)
    collar(p, sh, 0.034, 0.016, 0.008, 0.02, 1.452, fold=True, points=0.25)
    sleeves(p, sh, 0.36, 0.009, 0.008)
    shell(p, mat("VestM", (0.03, 0.03, 0.036), 0, 0.5, kind="velvet"), 1.38, 0.98, 0.013, lambda z: ramp(z, [(1.2, 0.003), (1.38, 0.08)]), folds=0.002)
    t = mat("TieM", (0.4, 0.015, 0.02), 0, 0.4, kind="velvet")
    ribbon(p, [(0, -0.3, 1.452), (0, -0.32, 1.32), (0.0, -0.33, 1.19)], 0.048, t, None, "skin", 0.004, 0.005, 16)
    buttons(p, brass(), [1.02, 1.07, 1.12, 1.17], 0.0, 0.007)
    trousers(p, cloth("TrouserM", (0.025, 0.025, 0.03)), 1.04, 0.85, 0.01, 0.006)
    shoes(p)
    hair(p, p.hair_m, "back", length=0.13, recede=0.3)
    beard(p, p.hair_m, 0.0, 1, moustache=0.028, only=lambda q: False)
    return p


# ── Neutral ──────────────────────────────────────────────────────────────────

@who
def lookout():
    p = person("lookout", (0.2, 0.105, 0.065), (0.06, 0.03, 0.015), (0.014, 0.01, 0.009), sex="female", seed=31, tall=1.0,
               face=dict(lips=0.9, eyes=0.5, cap=1.0, brows=0.9, nose=0.3))
    hood_ = cloth("HoodieM", (0.12, 0.11, 0.12))
    shell(p, hood_, 1.47, 0.92, 0.014, folds=0.007, hang=0.9, belt=0.94)
    sleeves(p, hood_, 0.55, 0.013, 0.01)
    hood(p, hood_, up=False)
    puffer = mat("PufferM", (0.42, 0.13, 0.02), 0, 0.4, kind="velvet")
    shell(p, puffer, 1.45, 0.96, 0.03, lambda z: 0.05, folds=0.003, thick=0.02)
    for z in (1.02, 1.09, 1.16, 1.23, 1.30, 1.37):                          # the vest's quilting
        belt_open(p, puffer, z, 0.05, 0.038)
    trousers(p, cloth("JoggerM", (0.03, 0.03, 0.035)), 1.03, 0.82, 0.014, 0.01)
    shoes(p, (0.5, 0.5, 0.5), 0.10, 0.5)
    hair(p, p.hair_m, "bun", length=0.14)
    for k in range(9):                                                      # braids wound into a bun
        a = math.tau * k / 9
        c = p.at(0, 0.055, 1.70)
        p.put(tube([c + Vector((math.cos(a + t * 2.4) * 0.036 * math.sin(t * 2.6 + 0.4), math.sin(a + t * 2.4) * 0.032 * math.sin(t * 2.6 + 0.4), -0.03 + 0.062 * t)) for t in (0, 0.25, 0.5, 0.75, 1.0)], [0.011, 0.013, 0.013, 0.012, 0.007], mat("BraidM", (0.02, 0.014, 0.012), 0, 0.5, kind="cloth"), 8), "head")
    tree = clothes_tree(p)
    dk = mat("BinoM", (0.02, 0.02, 0.022), 0.3, 0.5, kind="rubber")
    badge(p, 0, 1.24, lambda m: [lathe([(0, 0.0), (0.024, 0.0), (0.028, 0.05), (0.02, 0.09), (0.02, 0.12), (0.024, 0.125), (0, 0.12)], dk, 18, matrix=m @ Matrix.Translation((0.031 * s, 0.05, 0.035)) @ Matrix.Rotation(math.pi / 2, 4, "X")) for s in (1, -1)], tree)
    return p


def belt_open(p, material, z, half, gap):
    """A stitched bulge round an open coat (half: how wide it stands open)."""
    t, T = trunk(p), p.tall
    rows = []
    for i in range(6):
        b = i / 5
        line = []
        for k in range(49):
            a0 = math.asin(min(0.9, half / t.r(z * T, 0)))
            a = a0 + (math.tau - 2 * a0) * k / 48
            zz = (z + 0.066 * (b - 0.5)) * T
            r = t.r(zz, a) + (gap - 0.004 + 0.013 * math.sin(b * math.pi)) * T
            line.append(Vector((math.sin(a) * r, -0.012 * T - math.cos(a) * r, zz)))
        rows.append(line)
    sheet(p, rows, material, False, "skin", 0, 0.8)


@who
def fixer():
    p = person("fixer", (0.5, 0.32, 0.24), (0.18, 0.2, 0.2), (0.6, 0.58, 0.54), seed=32, heft=0.8, belly=2,
               face=dict(age=1.0, nose=0.7, hook=0.6, brows=0.8, cap=0.7, brow=0.4, shadow=0.4))
    suit(p, (0.06, 0.055, 0.05), (0.5, 0.48, 0.44), (0.12, 0.05, 0.03))
    longcoat(p, (0.36, 0.25, 0.14), 0.35, gap=0.028, deep=1.12, belted=None)
    felt = cloth("FeltM", (0.20, 0.13, 0.075))
    fedora(p, felt, (0.03, 0.02, 0.018))
    beard(p, p.hair_m, 0.03, 260, chin=0.014)
    hair(p, p.hair_m, "short", 160)
    held(p, "R", lambda m: (box((0.075, 0.010, 0.15), mat("PhoneM", BLACK, 0.3, 0.2, kind="lacquer"), 0.004, m @ Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Translation((0, 0, 0.03))),
                            box((0.066, 0.0115, 0.135), mat("ScreenM", (0.4, 0.6, 1.0), 0, 0.3, (0.35, 0.6, 1.0), 0.8), 0.0, m @ Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Translation((0, 0.0005, 0.03)))))
    return p


def fedora(p, m, band, tilt=(0.06, 0.06), wide=0.165, z=1.64):
    def brim(a, r):
        k = smooth(r, 0.62, 1.0)
        return (k * (0.016 * abs(math.sin(a)) - 0.014 * max(0, math.cos(a)) + 0.012 * max(0, -math.cos(a))), 1.0)
    brimmed(p, [(0, 0.092), (0.02, 0.09), (0.045, 0.108), (0.068, 0.1), (0.083, 0.07), (0.097, 0.02), (0.1, 0.008), (0.13, 0.003), (wide, 0.004), (wide, 0.0), (0.12, -0.002), (0.092, 0.0)], m, tilt, z, brim=brim)
    brimmed(p, [(0.0965, 0.034), (0.0995, 0.033), (0.1025, 0.009), (0.099, 0.008)], mat("BandM", band, 0.0, 0.5, kind="velvet"), tilt, z)


@who
def shark():
    p = person("shark", (0.48, 0.29, 0.2), (0.1, 0.1, 0.09), (0.03, 0.022, 0.018), seed=33, heft=3.0, wide=1.12, tall=1.08, belly=5, head=0.97,
               face=dict(jaw=1.0, fat=0.9, nose=0.8, brow=0.8, frown=0.4, smirk=0.7, cap=0.25, stubble=0.35, brows=1.0, age=0.3))
    suit(p, (0.035, 0.04, 0.06), (0.05, 0.05, 0.055), open_shirt=True)
    beard(p, p.hair_m, 0.018, 200, only=lambda q: abs(q.x) < 0.036, moustache=0.022)
    g = brass()
    for k in range(3):
        w, z = 0.055 + 0.012 * k, 1.38 - 0.045 * k
        chain(p, [(-w - 0.01, -0.06, 1.455), (-w, -0.3, (1.44 + z) / 2), (0, -0.4, z), (w, -0.3, (1.44 + z) / 2), (w + 0.01, -0.06, 1.455)], g, 0.0085 + 0.0018 * k)
    cigarette(p, True)
    for s, m in (("L", 1), ("R", -1)):
        for f in ("index", "middle", "ring"):
            a, b = p.f[f][0], p.f[f][1]
            q = a.lerp(b, 0.55)
            d = (b - a).normalized()
            p.put(ring(0.0125, 0.0034, g, Matrix.Translation((q.x * m, q.y, q.z)) @ Vector((d.x * m, d.y, d.z)).to_track_quat("Y", "Z").to_matrix().to_4x4(), steps=18, sides=6), f + "1." + s)
    return p


@who
def cop():
    p = person("cop", (0.56, 0.36, 0.27), (0.14, 0.18, 0.2), (0.08, 0.05, 0.03), seed=34, heft=1.4, belly=4,
               face=dict(fat=0.6, nose=0.6, brow=0.4, stubble=0.45, cap=0.8, shadow=0.6, age=0.4, frown=0.3))
    navy = (0.022, 0.028, 0.05)
    suit_ = cloth("UniformM", (0.05, 0.06, 0.09))
    shell(p, suit_, 1.472, 1.0, 0.007, folds=0.005)
    collar(p, suit_, 0.04, 0.016, 0.008, 0.02, 1.466, fold=True, points=0.2)
    trousers(p, cloth("TrouserM", navy), 1.04, 0.84, 0.01, 0.007)
    shoes(p)
    lea = hide_("JacketM", (0.02, 0.022, 0.03), 0.42)
    shell(p, lea, 1.474, 0.96, 0.02, lambda z: ramp(z, [(0.96, 0.05), (1.3, 0.045), (1.47, 0.07)]), folds=0.009, belt=0.98)
    collar(p, lea, 0.055, 0.03, 0.02, 0.075, 1.462, fold=True)
    sleeves(p, lea, 0.55, 0.014, 0.01)
    belt(p, hide_("BeltM", BLACK), 1.0, steel(), 0.05, 0.024)
    tree = clothes_tree(p)
    badge(p, 0.105, 1.30, lambda m: (plate(star(7, 0.034, 0.025), 0.008, brass(), 0.002, m @ FLAT), lathe([(0, 0.009), (0.014, 0.007), (0.016, 0.003)], steel(), 20, matrix=m)), tree)
    for s in (1, -1):
        cuff_ring(p, s, 0.12, cloth("PatchM", (0.4, 0.3, 0.06)), 0.03, tree)
    peaked(p, navy, badge_=star_badge(r=0.021))
    beard(p, p.hair_m, 0.0, 1, moustache=0.034, only=lambda q: False)
    hair(p, p.hair_m, "short", 180)
    cigarette(p)
    return p


@who
def enforcer():
    p = person("enforcer", (0.47, 0.29, 0.21), (0.12, 0.12, 0.12), (0.04, 0.03, 0.025), seed=35, heft=3.2, wide=1.2, tall=1.16, head=0.93,
               face=dict(jaw=1.3, brow=1.2, nose=0.9, broken=1.0, frown=1.0, stubble=0.45, cap=0.12, ears=0.8, shadow=0.5, scars=[((0.03, -0.12, 1.63), (0.055, -0.115, 1.54), 0.006), ((-0.02, -0.14, 1.515), (-0.03, -0.14, 1.48), 0.004)]))
    shell(p, cloth("ShirtM", (0.03, 0.03, 0.034)), 1.47, 0.98, 0.005, folds=0.003, hang=0.8)
    trousers(p, cloth("TrouserM", (0.022, 0.022, 0.025)), 1.04, 0.82, 0.01, 0.009)
    boots(p, hide_("BootM", BLACK, 0.35), mat("SoleM", (0.015, 0.015, 0.015), 0, 0.9, kind="rubber"), 0.24, 0.01)
    longcoat(p, (0.018, 0.017, 0.018), 0.3, kind="leather", rough=0.4, gap=0.02, stand=False, folds=0.011, open_=0.075)
    st = steel((0.35, 0.36, 0.38), 0.3, "ChainM")
    gloves(p, hide_("GloveM", BLACK), 0.02, 0.004, fingerless=True)
    belt(p, hide_("BeltM", (0.03, 0.025, 0.02)), 1.0, st, 0.055, 0.022)
    tree = clothes_tree(p)
    for s in ("R", "L"):                                                    # chain wound round the fists
        m = 1 if s == "L" else -1
        i, l = p.f["index"][0], p.f["little"][0]
        for k in range(3):
            c0 = (i + l) / 2 + (p.f["middle"][1] - p.f["middle"][0]) * (-0.55 + 0.42 * k)
            for q in range(13):
                a = math.tau * q / 13
                u, w = (i - l).normalized(), (p.f["middle"][0] - p.j["hand"]).normalized()
                n = u.cross(w)
                v = c0 + u * math.cos(a) * 0.052 * p.tall + n * math.sin(a) * 0.024 * p.tall
                d = (-u * math.sin(a) * 0.052 + n * math.cos(a) * 0.024).normalized()
                v, d = Vector((v.x * m, v.y, v.z)), Vector((d.x * m, d.y, d.z))
                p.put(ring(0.0085, 0.0026, st, Matrix.Translation(v) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(math.pi / 2 * (q % 2), 4, "Z") @ Matrix.Scale(1.4, 4, (0, 0, 1)), steps=9, sides=5), "hand." + s)
    chain(p, [(0.17, -0.1, 1.0), (0.1, -0.4, 0.9), (0.0, -0.4, 0.95)], st, 0.012, tree, "hips")
    return p


# ── Pirates ──────────────────────────────────────────────────────────────────

def tricorn(p, c, trim=None, skull=None, tilt=(0.0, 0.0), z=1.632, name="TricornM"):
    m = hide_(name, c, 0.6)
    p.look["hat"] = z

    def brim(a, r):
        k = smooth(r, 0.58, 1.0)
        b = (a + math.pi) % (math.tau / 3) - math.pi / 3                    # (three sides turned up, a point in front)
        up = math.cos(b * 1.5) ** 2
        return (k * 0.092 * up - 0.004 * k, 1.0 - 0.36 * k * up)
    brimmed(p, [(0, 0.085), (0.05, 0.083), (0.082, 0.066), (0.095, 0.03), (0.098, 0.006), (0.13, 0.0), (0.165, 0.002), (0.19, 0.004), (0.191, 0.0), (0.16, -0.003), (0.092, -0.003)], m, tilt, z, steps=72, brim=brim)
    if trim:
        o = lathe([(0.187, 0.007), (0.194, 0.006), (0.195, -0.001), (0.187, -0.002)], trim, 72)
        q = Matrix.Translation(p.at(0, -0.042, z)) @ Matrix.Rotation(tilt[0], 4, "X") @ Matrix.Rotation(tilt[1], 4, "Y") @ Matrix.Scale(p.headsize, 4)
        for v in o.data.vertices:
            r, a = math.hypot(v.co.x, v.co.y), math.atan2(v.co.x, -v.co.y)
            dz, k = brim(a, 1.0)
            v.co = q @ Vector((v.co.x * k * 0.86, v.co.y * k * 1.06, v.co.z + dz))
        own_place_again(o)
        p.put(o, "head")
    if skull:
        wear(p, lambda q: (sculpt.human_skull(skull, mat("SocketM", BLACK, 0, 0.9, kind="rubber"), None, q @ Matrix.Translation((0, -0.135, 0.055)) @ Matrix.Scale(0.055, 4), 900)), at_=(0, -0.042, z), tilt=tilt)


def cutlass(p, side="R", glow=None, long=0.62):
    st = steel((0.5, 0.52, 0.52), 0.22, "BladeM") if not glow else mat("GhostBlade", (0.15, 0.6, 0.4), 0.4, 0.3, glow, 0.7, kind="crystal")

    def fn(m):
        g = brass()
        tube([(0, 0, -0.06), (0, 0, 0.05)], [0.013, 0.013], hide_("GripM", (0.05, 0.025, 0.015)), 10, matrix=m, smooth=False)
        ball(0.017, g, m @ Matrix.Translation((0, 0, -0.07)))
        lathe([(0.012, 0.0), (0.04, -0.004), (0.052, -0.022), (0.05, -0.026), (0.036, -0.009), (0.012, -0.005)], g, 24, matrix=m @ Matrix.Translation((0, 0, 0.058)))
        tube([(0, 0.045, 0.045), (0, 0.062, 0.0), (0, 0.04, -0.05), (0, 0.006, -0.068)], [0.006, 0.007, 0.006, 0.005], g, 8, matrix=m)
        out, back = [], []
        for i in range(15):
            t = i / 14
            y = 0.10 * t * t
            w = 0.021 + 0.012 * math.sin(t * math.pi * 0.75)
            out.append((y + w * (1 - max(0, t - 0.8) * 5), 0.06 + long * t))
            back.append((y - 0.014, 0.06 + long * t - (0.02 if i == 14 else 0)))
        gem(out + back[::-1], 0.011, st, (0.03, 0.06 + long * 0.45), m @ Matrix.Rotation(math.pi / 2, 4, "Z"))
    held(p, side, fn)


@who
def marlow():
    p = person("marlow", (0.46, 0.27, 0.18), (0.1, 0.25, 0.26), (0.3, 0.285, 0.26), px=2048, seed=41, heft=1.0, wide=1.05, tall=1.04,
               face=dict(age=0.9, brow=0.7, nose=0.6, hook=0.5, frown=0.4, cap=0.7, brows=0.9, shadow=0.45, smirk=0.4, scars=[((0.03, -0.13, 1.61), (0.05, -0.12, 1.54), 0.005)]))
    lin = cloth("LinenM", (0.32, 0.28, 0.21))
    shell(p, lin, 1.46, 0.95, 0.012, lambda z: ramp(z, [(1.08, 0.0), (1.2, 0.045), (1.46, 0.075)]), folds=0.01, belt=1.03)
    trousers(p, cloth("BreechesM", (0.055, 0.04, 0.03)), 1.05, 0.7, 0.014, 0.012)
    boots(p, hide_("BootM", (0.05, 0.03, 0.018)), mat("SoleM", (0.02, 0.018, 0.015), 0, 0.9, kind="rubber"), 0.42, 0.014)
    longcoat(p, (0.035, 0.085, 0.085), 0.22, gap=0.024, open_=0.085, lining=(0.20, 0.09, 0.03), torn=0.05, folds=0.012, flare=0.26, cuffs=hide_("CuffM", (0.13, 0.065, 0.03)))
    ribbon(p, [(math.sin(a) * 0.4, -math.cos(a) * 0.4, 1.045) for a in [math.tau * i / 12 for i in range(13)]], 0.11, cloth("SashM", (0.30, 0.025, 0.02)), trunk_tree(p, 0.02), "spine", 0.004, 0.012, 40)
    belt(p, hide_("BeltM", (0.05, 0.028, 0.015)), 1.03, brass(), 0.055, 0.034)
    tree = clothes_tree(p)
    buttons(p, brass(), [0.75, 0.83, 0.91, 0.99, 1.07, 1.15, 1.23], 0.115, 0.0125, tree)
    tricorn(p, (0.045, 0.03, 0.02), brass())
    beard(p, p.hair_m, 0.085, 380, chin=0.05, wide=0.02, cheeks=0.008, lift=(0.003, 0.028), steps=8)
    hair(p, p.hair_m, "long", 300, length=0.3)
    # The hook, where his left hand was
    j = p.j
    d = (j["hand"] - j["elbow"]).normalized()
    p.hook = True
    hx = j["hand"].x - 0.01
    covers(p, lambda i, c: c.x > 0.2 and p.armshare[i] > 0.5 and (c - j["hand"]).dot(d) > -0.045 * p.tall)
    q = Matrix.Translation(j["hand"] - d * 0.035) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    p.put(lathe([(0, -0.05), (0.036, -0.05), (0.04, -0.02), (0.038, 0.03), (0.024, 0.05), (0.014, 0.058), (0, 0.058)], brass(), 26, matrix=q), "hand.L")
    p.put(tube([(0, 0, 0.05), (0, 0, 0.09), (0.03, 0, 0.13), (0.075, 0, 0.13), (0.098, 0, 0.09), (0.085, 0, 0.055), (0.066, 0, 0.045)], [0.011, 0.011, 0.0105, 0.0095, 0.008, 0.006, 0.001], steel((0.5, 0.5, 0.48), 0.25, "HookM"), 12, matrix=q), "hand.L")
    cutlass(p, "R")
    return p


def trunk_tree(p, gap):
    """The trunk as a surface gap metres out: for a sash to be wound on."""
    from mathutils.bvhtree import BVHTree
    t = trunk(p)
    v, f = [], []
    for i in range(20):
        z = (0.95 + 0.01 * i) * p.tall
        for k in range(48):
            a = math.tau * k / 48
            r = t.r(z, a) + gap * p.tall
            v.append(Vector((math.sin(a) * r, -0.012 * p.tall - math.cos(a) * r, z)))
    for i in range(19):
        for k in range(48):
            f.append((i * 48 + k, i * 48 + (k + 1) % 48, (i + 1) * 48 + (k + 1) % 48, (i + 1) * 48 + k))
    return BVHTree.FromPolygons(v, f)


def pirate(p, coat=None, shirt=(0.4, 0.37, 0.3), vest=None, breeches=(0.05, 0.04, 0.035), sash=(0.3, 0.03, 0.02), boots_=(0.05, 0.03, 0.018), open_=0.05, **kw):
    lin = cloth("LinenM", shirt)
    shell(p, lin, 1.465, 0.95, 0.010, lambda z: ramp(z, [(1.15, 0.0), (1.25, 0.03), (1.465, open_)]), folds=0.009, belt=1.03, hang=0.8)
    collar(p, lin, 0.045, 0.02, 0.012, open_ + 0.01, 1.462, fold=True, points=0.2)
    sleeves(p, lin, 0.55, 0.012, 0.011, puff=lambda t: 0.014 * math.sin(t * math.pi))
    trousers(p, cloth("BreechesM", breeches), 1.05, 0.7, 0.012, 0.011)
    boots(p, hide_("BootM", boots_), mat("SoleM", (0.02, 0.018, 0.015), 0, 0.9, kind="rubber"), 0.40, 0.012)
    if vest:
        v = mat("VestM", vest, 0, 0.55, kind="velvet")
        shell(p, v, 1.40, 0.97, 0.018, lambda z: ramp(z, [(0.97, 0.03), (1.1, 0.02), (1.40, 0.085)]), folds=0.003)
        buttons(p, brass(), [1.03, 1.08, 1.13, 1.18, 1.23], 0.04, 0.0085)
    if coat:
        longcoat(p, coat, 0.26, gap=0.024, open_=0.075, folds=0.012, flare=0.24, **kw)
    if sash:
        ribbon(p, [(math.sin(a) * 0.4, -math.cos(a) * 0.4, 1.03) for a in [math.tau * i / 12 for i in range(13)]], 0.09, cloth("SashM", sash), trunk_tree(p, 0.022 if vest else 0.014), "spine", 0.004, 0.01, 40)
    belt(p, hide_("BeltM", (0.05, 0.028, 0.015)), 1.02, brass(), 0.045, 0.034 if vest else 0.028)


@who
def jack():
    p = person("jack", (0.54, 0.33, 0.23), (0.2, 0.3, 0.32), (0.42, 0.41, 0.4), seed=42, tall=1.03,
               face=dict(sharp=0.4, smirk=0.8, age=0.5, cap=0.85, brows=0.9, stubble=0.45, hook=0.3, shadow=0.35))
    pirate(p, None, (0.6, 0.57, 0.5), (0.025, 0.10, 0.10), open_=0.055)
    hair(p, p.hair_m, "long", 320, length=0.15)
    beard(p, p.hair_m, 0.0, 1, moustache=0.045, only=lambda q: False)
    cigarette(p)
    cutlass(p, "R")
    return p


@who
def dutchman():
    p = person("dutchman", (0.42, 0.44, 0.33), hair_c=(0.02, 0.022, 0.024), bones=True, seed=43, tall=1.13)
    p.skin = mat("BoneM", (0.36, 0.38, 0.27), 0, 0.6, kind="bone")
    ghost = (0.1, 1.0, 0.5)
    socket(p, ghost)
    pirate(p, (0.028, 0.045, 0.045), (0.16, 0.17, 0.13), None, sash=(0.05, 0.09, 0.07), torn=0.16, belted=None, lining=(0.03, 0.10, 0.08), cuffs=cloth("CuffM", (0.05, 0.10, 0.085)))
    epaulettes(p, mat("OldGold", (0.4, 0.36, 0.14), 1.0, 0.45, kind="metal"))
    tricorn(p, (0.025, 0.028, 0.028), mat("OldGold", (0.4, 0.36, 0.14), 1.0, 0.45, kind="metal"))
    hair(p, p.hair_m, "long", 260, length=0.42)
    beard(p, p.hair_m, 0.13, 150, chin=0.05, steps=9)
    ir = mat("ChainRust", (0.2, 0.12, 0.07), 0.7, 0.7, kind="rust")
    chain(p, [(0.2, -0.05, 1.5), (0.12, -0.4, 1.33), (-0.04, -0.4, 1.2), (-0.2, -0.3, 1.08)], ir, 0.017)
    chain(p, [(-0.2, -0.05, 1.5), (-0.12, -0.4, 1.33), (0.04, -0.4, 1.18), (0.2, -0.3, 1.08)], ir, 0.017)
    cutlass(p, "R", ghost, 0.72)
    held(p, "R", lambda m: fire(0.55, 0.2, (0.1, 1.0, 0.45), m @ Matrix.Translation((0, 0.04, 0.1))))
    return p


def skull_eye(p, s):
    """The middle of a bare skull's eye socket: where a ray from the front goes deepest, about that height."""
    from mathutils.bvhtree import BVHTree
    if not hasattr(p, "_skulltree"):
        o = next(o for n, o in ((o.name, o) for o in p.bone_objs) if n.startswith("bone_skull"))
        k = p.tall
        p._skulltree = BVHTree.FromPolygons([v.co * k for v in o.data.vertices], [tuple(f.vertices) for f in o.data.polygons])
        co = [v.co * k for v in o.data.vertices]
        p._skullbox = [min(c[i] for c in co) for i in range(3)] + [max(c[i] for c in co) for i in range(3)]
    if getattr(p, "_skullat", None):
        return p._skullat[s]
    x0, y0, z0, x1, y1, z1 = p._skullbox
    best, mid, w = None, Vector(), 0.0
    for i in range(24):
        for j in range(24):
            x, z = (x1 - x0) * (0.09 + 0.24 * i / 23), z0 + (z1 - z0) * (0.40 + 0.22 * j / 23)
            hit = p._skulltree.ray_cast(Vector((x * s, y0 - 0.2, z)), Vector((0, 1, 0)), 1.0)
            deep = (hit[0].y - y0) if hit[0] else 0.0
            if 0.022 * p.tall < deep < 0.075 * p.tall:
                mid += Vector((x * s, 0, z)) * deep ** 3
                w += deep ** 3
    q = mid / w if w else Vector((0.032 * s * p.tall, 0, z0 + (z1 - z0) * 0.5))
    return Vector((q.x, y0 + 0.030 * p.tall, q.z))


def seat_skull(p):
    """The bare skull a little bigger and where a face would be, so hats and collars fit it. What clothes hide goes."""
    at_ = {s: skull_eye(p, s) for s in (1, -1)}
    mid, k = (at_[1] + at_[-1]) / 2, 1.1
    up = p.at(0, 0, 1.576).z - mid.z
    fn = lambda c: mid + (c - mid) * k + Vector((0, 0, up))                       # noqa: E731
    for o in list(p.bone_objs):
        n = o.name[5:].split(".")[0]
        if n in ("clavicle", "shoulder_scapula", "arm_humerus") or n.startswith(("leg_", "foot", "metatarsal")) or (n in ("proximal", "middle", "distal") and max(v.co.z for v in o.data.vertices) < 0.1):
            p.bone_objs.remove(o)
            bpy.data.objects.remove(o)
        elif n == "skull":
            for v in o.data.vertices:
                v.co = fn(v.co * p.tall) / p.tall
        elif "cervical" in n:
            z0 = 1.44
            for v in o.data.vertices:
                v.co.z += up / p.tall * smooth(v.co.z, z0, z0 + 0.09)
    p._skullat = {s: fn(q) for s, q in at_.items()}


def socket(p, glow, r=0.010):
    """Lights in an empty skull's eyes."""
    seat_skull(p)
    g = mat("SocketGlow", tuple(v * 0.5 for v in glow), 0, 0.5, glow, 1.5)
    for s in (1, -1):
        c = skull_eye(p, s)
        p.put(ball(r * p.headsize, g, Matrix.Translation(c)), "head")


@who
def calyptra():
    p = person("calyptra", (0.34, 0.46, 0.44), (0.05, 0.8, 0.7), (0.012, 0.03, 0.035), (0.05, 0.9, 0.75), (0.1, 0.2, 0.2), sex="female", seed=44, tall=1.08, dead=0.5, lips=(0.05, 0.14, 0.15),
               face=dict(sharp=0.9, lips=0.7, eyes=0.7, brows=0.4, cap=0.95, points=1.5, shadow=0.8), shade=(0.02, 0.09, 0.1))
    scale = mat("ScaleM", (0.012, 0.085, 0.085), 0.3, 0.45, kind="velvet")
    copy_skin(p, lambda i, c: 1.12 * p.tall < c.z < 1.345 * p.tall and p.armshare[i] < 0.3 and p.unat(c).y < 0.4, 0.005, scale, 2, 0.6)
    gown(p, (0.010, 0.07, 0.075), 1.16, 0.0, 0.36, kind="velvet", rough=0.45, name="TailM", torn=0.12, flutes=7)
    fin = mat("FinM", (0.04, 0.35, 0.33), 0.1, 0.3, (0.03, 0.6, 0.5), 0.25, kind="crystal")
    for s in (1, -1):                                                        # fins at the ears and the forearms
        def fan(m, n=6, l=0.1, spread=1.5):
            import bmesh as _b
            bm = _b.new()
            root = bm.verts.new((0, 0, 0))
            tips = [bm.verts.new((math.cos(a) * l * (1 if k % 2 == 0 else 0.72), 0.006 * (k % 2), math.sin(a) * l * (1 if k % 2 == 0 else 0.72))) for k, a in enumerate([(-0.5 + i / (2 * n)) * spread + 0.35 for i in range(2 * n + 1)])]
            for a, b in zip(tips, tips[1:]):
                bm.faces.new((root, a, b))
            o = add(bm, fin, matrix=m)
            return o
        q = Matrix.Translation(p.at(0.07 * s, -0.02, 1.57)) @ Matrix.Rotation(0.9 * s, 4, "Z")
        p.put(fan(q @ Matrix.Scale(s, 4, (1, 0, 0)), 5, 0.12), "head")
        e, h = p.j["elbow"], p.j["hand"]
        c = Vector((e.x * s, e.y, e.z)).lerp(Vector((h.x * s, h.y, h.z)), 0.45) + Vector((0.02 * s, 0.03, 0))
        p.put(fan(Matrix.Translation(c) @ Matrix.Rotation(1.2 * s, 4, "Z") @ Matrix.Scale(s, 4, (1, 0, 0)), 5, 0.13), "forearm." + "LR"[s < 0])
    hair(p, p.hair_m, "down", 420, length=0.42, wide=0.03, lift=(0.003, 0.016), wild=0.05)
    g = mat("CoralGold", (0.55, 0.42, 0.18), 1.0, 0.3, kind="metal")
    wear(p, lambda m: [tube([(0.098 * math.sin(a) * 0.86, -0.1 * math.cos(a) * 1.05, 0), (0.104 * math.sin(a) * 0.86, -0.108 * math.cos(a) * 1.05, h * 0.5), (0.1 * math.sin(a), -0.115 * math.cos(a), h)], [0.006, 0.005, 0.001], g, 8, matrix=m) for a, h in ((0, 0.15), (0.3, 0.1), (-0.3, 0.1), (0.62, 0.12), (-0.62, 0.12), (0.95, 0.06), (-0.95, 0.06))]
         + [ring(0.095, 0.005, g, m @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Scale(0.93, 4, (1, 0, 0)) @ Matrix.Scale(1.1, 4, (0, 0, 1)), steps=50, sides=8), gem([(0, 0.02), (0.012, 0), (0, -0.02), (-0.012, 0)], 0.016, fin, matrix=m @ Matrix.Translation((0, -0.107, 0.01)))], at_=(0, -0.042, 1.648), tilt=(-0.12, 0))

    def tri(m):
        for x in (-0.07, 0, 0.07):
            tube([(0, 0, 0), (x * 0.9, 0, 0.03), (x, 0, 0.09), (x, 0, 0.22 + (0.05 if x == 0 else 0))], [0.012, 0.011, 0.01, 0.001], g, 10, matrix=m)
            gem([(x, 0.30 + (0.05 if x == 0 else 0)), (x + 0.02, 0.2), (x, 0.17), (x - 0.02, 0.2)], 0.016, g, (x, 0.22), m)
    staff(p, "R", tri, g, -0.95, 0.65)
    return p


@who
def blackwake():
    p = person("blackwake", (0.47, 0.28, 0.19), (0.08, 0.12, 0.12), (0.022, 0.017, 0.014), seed=45,
               face=dict(sharp=0.3, smirk=0.5, cap=0.95, brows=1.0, stubble=0.55, shadow=0.35, scars=[((-0.035, -0.13, 1.62), (-0.05, -0.12, 1.53), 0.005)]))
    pirate(p, (0.02, 0.032, 0.065), (0.42, 0.40, 0.34), None, torn=0.1)
    ban = cloth("BandanaM", (0.42, 0.02, 0.02))
    skullcap(p, ban, lambda q: 1.632 - 0.05 * smooth(q.y, -0.09, 0.05), 0.0055)
    head_band(p, ban, [(0, 1.632), (math.pi, 1.585)], 0.026, 0.004, 0.006)
    for s in (1, -1):
        p.put(tube([p.at(0.01 * s, 0.065, 1.585), p.at(0.035 * s, 0.09, 1.555), p.at(0.045 * s, 0.085, 1.49)], [0.008, 0.016, 0.003], ban, 6, flat=0.35), "head")
    hair(p, p.hair_m, "long", 200, length=0.16, recede=3.0)
    grow(p, p.hair_m, roots(p, lambda q: q.y > -0.02 and q.z < 1.585 and p.scalp(p.at(q.x, q.y, q.z)) > 0, 90, 9), lambda q, t: (q.x * 3, 0.6, -1.0), 0.17, 0.022, steps=8, lift=(0.004, 0.018), fall=0.9)
    cutlass(p, "R")
    return p


@who
def marina():
    p = person("marina", (0.4, 0.23, 0.15), (0.06, 0.25, 0.24), (0.025, 0.016, 0.012), sex="female", seed=46, freckles=0.4,
               face=dict(eyes=0.7, lips=0.5, cap=0.95, brows=0.9, sharp=0.2, smirk=0.3))
    pirate(p, None, (0.5, 0.47, 0.4), (0.09, 0.045, 0.02), sash=(0.03, 0.18, 0.17), open_=0.05)
    tree = clothes_tree(p)
    sash(p, hide_("StrapM", (0.06, 0.032, 0.016)), tree, 1, 0.03)
    sash(p, hide_("StrapM", (0.06, 0.032, 0.016)), tree, -1, 0.03)
    goggles(p, 1.665, (0.03, 0.4, 0.36), frame=brass())
    hair(p, p.hair_m, "bun", length=0.15)
    braid(p, [p.at(0.0, 0.055, 1.60), p.at(-0.03, 0.06, 1.52), p.at(-0.09, 0.02, 1.44), p.at(-0.1, -0.08, 1.38), p.at(-0.095, -0.125, 1.28), p.at(-0.09, -0.135, 1.16)], 0.026)
    held(p, "L", lambda m: (ball(0.052, mat("OrbGlow", (0.05, 0.9, 0.8), 0, 0.2, (0.05, 0.9, 0.8), 1.0, kind="crystal"), m @ Matrix.Translation((0.03, 0, 0.045))),
                            [ring(0.057, 0.003, brass(), m @ Matrix.Translation((0.03, 0, 0.045)) @ Matrix.Rotation(k * 1.05, 4, "Z"), steps=36, sides=6) for k in range(3)]))
    return p


# ── Underworld ───────────────────────────────────────────────────────────────

VIOLET = (0.55, 0.1, 1.0)


@who
def veyr():
    p = person("veyr", (0.56, 0.47, 0.5), (0.35, 0.05, 0.6), (0.62, 0.6, 0.62), (0.55, 0.1, 1.0), (0.015, 0.01, 0.018), px=2048, seed=51, tall=1.06, dead=0.6, lips=(0.2, 0.1, 0.16),
               face=dict(sharp=1.0, gaunt=0.8, chin=0.4, brow=0.5, frown=0.5, smirk=0.6, cap=0.85, brows=0.8, shadow=0.75, hook=0.3, points=0.8), shade=(0.07, 0.02, 0.1))
    suit(p, (0.03, 0.026, 0.036), (0.05, 0.03, 0.05), None, (0.13, 0.02, 0.17), rough=0.5)
    longcoat(p, (0.022, 0.019, 0.028), 0.12, gap=0.026, stand=True, lining=(0.16, 0.02, 0.26), flare=0.3, folds=0.009, deep=1.02, open_=0.07, rough=0.5)
    hair(p, p.hair_m, "back", 380, length=0.17)
    horns(p, (0.05, 0.04, 0.05), 1.0)
    silver = steel((0.5, 0.48, 0.52), 0.25, "SilverM")
    chain(p, [(-0.09, -0.4, 1.3), (0, -0.4, 1.27), (0.09, -0.4, 1.3)], silver, 0.007)

    def skull(m):
        q = Matrix.Translation(m.translation + Vector((0.02, -0.03, 0.105)))
        sculpt.human_skull(mat("SkullM", (0.42, 0.38, 0.36), 0, 0.6, kind="bone"), mat("SkullGlow", (0.4, 0.05, 0.8), 0, 0.5, VIOLET, 1.4), None, q @ Matrix.Scale(0.17, 4), 3500)
        fire(0.34, 0.24, (0.5, 0.08, 1.0), q @ Matrix.Translation((0, 0.02, -0.06)))
    held(p, "L", skull)
    return p


def skull_head(p, bird=False):
    p.skin = p.skin


@who
def omen():
    p = person("omen", (0.05, 0.045, 0.06), (0.5, 0.1, 1.0), (0.012, 0.011, 0.016), VIOLET, seed=52, tall=1.2, wide=1.05, face=dict(cap=1.0))
    covers(p, lambda i, c: p.unat(c).z > 1.44 and p.armshare[i] < 0.2)
    for s in "LR":
        p.parts.remove(p.eyes[s])
        bpy.data.objects.remove(p.eyes[s])
    fe = [mat("FeatherA", (0.022, 0.02, 0.032), 0.1, 0.4, kind="cloth"), mat("FeatherB", (0.035, 0.025, 0.055), 0.1, 0.35, kind="cloth")]
    robe(p, (0.028, 0.022, 0.038), torn=0.14, belted=1.05, wide=0.08)
    head = sculpt.fuse([ball(0.105, fe[0], Matrix.Translation(p.at(0, -0.03, 1.60)), scale=(0.86, 1.15, 1.0)), tube([p.at(0, 0.0, 1.42), p.at(0, -0.01, 1.5), p.at(0, -0.02, 1.58)], [0.09, 0.08, 0.085], fe[0], 16)], 0.009, 6, faces=2500)
    p.put(head, "head")
    bk = mat("BeakM", (0.03, 0.027, 0.03), 0.1, 0.3, kind="bone")
    p.put(tube(curve([p.at(0, -0.07, 1.60), p.at(0, -0.13, 1.603), p.at(0, -0.20, 1.598), p.at(0, -0.26, 1.578), p.at(0, -0.31, 1.54)], 16), [0.052 * (1 - (i / 16) ** 1.7) + 0.0015 for i in range(17)], bk, 16, flat=0.9), "head")
    p.put(tube(curve([p.at(0, -0.07, 1.565), p.at(0, -0.14, 1.563), p.at(0, -0.21, 1.556), p.at(0, -0.28, 1.535)], 14), [0.042 * (1 - (i / 14) ** 1.6) + 0.0015 for i in range(15)], bk, 14, flat=0.7), "jaw")
    g = mat("OmenEye", (0.45, 0.06, 0.9), 0, 0.4, VIOLET, 1.6)
    for s in (1, -1):
        for y, z, r in ((-0.118, 1.632, 0.013), (-0.082, 1.65, 0.009)):
            o = p.at(0, -0.03, 1.60)
            d = (p.at(0.085 * s, y, z) - o).normalized()
            loc = min((v.co for v in head.data.vertices), key=lambda c: ((c - o).normalized() - d).length)
            p.put(ball(r, g, Matrix.Translation(loc), scale=(0.7, 1, 0.85)), "head")
    rng, tree = random.Random(3), clothes_tree(p, False)
    for i in range(230):                                                     # feathers over the head, the neck and the shoulders
        z = rng.uniform(1.30, 1.70)
        a = rng.uniform(0.55 if z > 1.5 else 0.1, math.tau - (0.55 if z > 1.5 else 0.1))
        d = Vector((math.sin(a), -math.cos(a), 0.0))
        hit = tree.ray_cast(p.at(0, -0.02, z) + d * 0.6, -d)
        if hit[0]:
            q, n = hit[0], (hit[1] if hit[1].dot(d) > 0 else -hit[1])
            l = rng.uniform(0.05, 0.08) if z > 1.5 else rng.uniform(0.1, 0.17)
            down = (Vector((0, 0.55 if z > 1.5 else 0.1, -1.0)) + d * 0.35).normalized()
            down = (down - n * down.dot(n) * 0.8).normalized()
            side = down.cross(n).normalized()
            m = Matrix.Identity(4)
            m.col[0][:3], m.col[1][:3], m.col[2][:3], m.col[3][:3] = side, -n, down, q + n * 0.004
            p.put(gem([(0, l), (0.014, l * 0.6), (0.012, 0), (-0.012, 0), (-0.014, l * 0.6)], 0.008, rng.choice(fe), (0, l * 0.5), m @ Matrix.Rotation(0.16, 4, "X")), "head" if z > 1.5 else "chest")

    def glassy(m):
        g_, s_ = steel((0.35, 0.33, 0.4), 0.35, "HourM"), mat("SandGlow", (0.5, 0.1, 1.0), 0, 0.4, VIOLET, 1.0)
        q = m @ Matrix.Translation((0, 0, 0.02))
        for z in (-0.1, 0.1):
            lathe([(0, z - 0.008), (0.05, z - 0.008), (0.05, z + 0.008), (0, z + 0.008)], g_, 24, matrix=q)
        lathe([(0.0, -0.09), (0.036, -0.088), (0.038, -0.05), (0.006, 0.0), (0.038, 0.05), (0.036, 0.088), (0, 0.09)], mat("HourGlass", (0.3, 0.25, 0.4), 0, 0.1, (0.3, 0.05, 0.6), 0.25, kind="glass"), 20, matrix=q)
        lathe([(0.0, -0.088), (0.03, -0.088), (0.026, -0.065), (0, -0.045)], s_, 18, matrix=q)
        for k in range(3):
            a = math.tau * k / 3
            tube([(0.044 * math.cos(a), 0.044 * math.sin(a), -0.1), (0.044 * math.cos(a), 0.044 * math.sin(a), 0.1)], [0.004] * 2, g_, 6, matrix=q)
    held(p, "L", glassy)
    chain(p, [(0.17, -0.1, 1.45), (0.1, -0.4, 1.25), (-0.02, -0.4, 1.1), (-0.16, -0.3, 1.02)], steel((0.2, 0.19, 0.22), 0.45, "ChainM"), 0.015)
    return p


@who
def null():
    p = person("null", (0.02, 0.014, 0.03), (0.5, 0.1, 1.0), seed=53, tall=1.45, wide=1.25, heft=2.0, head=1.0, face=dict(cap=1.0))
    for s in "LR":
        p.parts.remove(p.eyes[s])
        bpy.data.objects.remove(p.eyes[s])
    covers(p, lambda i, c: p.unat(c).z > 1.44 and p.armshare[i] < 0.2)
    flesh, hole = mat("NullFlesh", (0.022, 0.016, 0.034), 0.1, 0.35, VIOLET, 0.35, kind="stone"), mat("NullGlow", (0.3, 0.02, 0.7), 0, 0.5, VIOLET, 1.3)
    p.skin = flesh
    c = p.at(0, -0.03, 1.56)
    T = p.tall
    body = [ball(0.2 * T, flesh, Matrix.Translation(c), scale=(1.0, 1.05, 1.15)), ball(0.27 * T, flesh, Matrix.Translation(c + Vector((0, 0.05, -0.26)) * T), scale=(1.15, 0.85, 1.0))]
    for s in (1, -1):
        body.append(tube([c + Vector((0.12 * s, 0.05, -0.1)) * T, c + Vector((0.25 * s, 0.08, -0.12)) * T, c + Vector((0.3 * s, 0.05, -0.2)) * T], [0.12 * T, 0.11 * T, 0.05 * T], flesh, 14))
    maw = [ball(0.13 * T, flesh, Matrix.Translation(c + Vector((0, -0.18, -0.02)) * T), scale=(0.95, 1.0, 1.35))]
    p.put(sculpt.fuse(body, 0.014 * T, 5, maw, [(0.05, 0.2), (0.02, 0.06)], 9000), "head")
    p.put(ball(0.1 * T, hole, Matrix.Translation(c + Vector((0, -0.06, -0.02)) * T), scale=(0.9, 0.5, 1.3)), "head")
    teeth = mat("ToothM", (0.55, 0.5, 0.5), 0, 0.35, kind="bone")
    for ring_, k0, l in ((1.0, 0.0, 0.085), (0.8, 0.5, 0.07)):
        for k in range(20):
            a = math.tau * (k + k0) / 20
            q = c + Vector((math.cos(a) * 0.118 * ring_, -0.185 + (1 - ring_) * 0.25, -0.02 + math.sin(a) * 0.165 * ring_)) * T
            to = c + Vector((math.cos(a) * 0.04, -0.2, -0.02 + math.sin(a) * 0.06)) * T
            d = (to - q).normalized()
            p.put(tube([q - d * 0.02, q + d * l * 0.5 * T, q + d * l * T + Vector((0, 0.02, 0))], [0.014 * T, 0.01 * T, 0.001], teeth, 7), "jaw" if math.sin(a) < -0.1 else "head")
    rng = random.Random(8)
    for i in range(16):                                                       # rags of darkness hanging off it
        a = rng.uniform(0, math.tau)
        q = Vector((math.sin(a) * 0.22 * T, 0.03 - math.cos(a) * 0.14 * T, rng.uniform(0.75, 1.3) * T))
        l = rng.uniform(0.25, 0.6)
        p.put(tube([q, q + Vector((math.sin(a) * 0.08, -math.cos(a) * 0.06, -l * 0.4)), q + Vector((math.sin(a) * 0.05, -math.cos(a) * 0.04, -l))], [0.045, 0.03, 0.002], flesh, 8, flat=0.35), "hips" if q.z < 1.1 * T else "spine")
    for s in (1, -1):
        for f, v in p.f.items():                                              # claws
            a, b = v[1], v[2]
            d = (b - a).normalized()
            q = Vector((b.x * s, b.y, b.z))
            dd = Vector((d.x * s, d.y, d.z))
            p.put(tube([q - dd * 0.01, q + dd * 0.05, q + dd * 0.12 + Vector((0, -0.03, 0))], [0.012, 0.01, 0.001], teeth, 7), f + "2." + "LR"[s < 0])
    shell(p, flesh, 1.30, 0.2, 0.02, None, 0.15, 0.7, 0.03, 7, bind="drape", torn=0.25)
    return p


@who
def malachar():
    p = person("malachar", (0.42, 0.30, 0.30), (0.6, 0.06, 0.02), (0.04, 0.03, 0.03), (0.9, 0.12, 0.05), (0.2, 0.05, 0.05), seed=54, heft=1.9, wide=1.2, tall=1.14, dead=0.4, dirt=0.4, head=0.96,
               face=dict(jaw=1.0, brow=1.2, gaunt=0.5, frown=1.0, broken=0.6, cap=0.15, shadow=0.7, brows=0.5, scars=[((-0.05, -0.1, 1.66), (0.03, -0.14, 1.56), 0.007), ((0.06, -0.1, 1.6), (0.02, -0.15, 1.5), 0.006), ((-0.02, -0.15, 1.53), (-0.06, -0.1, 1.48), 0.005),
                                                                                                                                  ((-0.15, -0.15, 1.38), (0.08, -0.16, 1.22), 0.012), ((0.15, -0.14, 1.36), (0.02, -0.16, 1.15), 0.01)]))
    trousers(p, cloth("RagPants", (0.05, 0.035, 0.035)), 1.02, 0.72, 0.014, 0.014)
    boots(p, hide_("BootM", BLACK), mat("SoleM", (0.02, 0.018, 0.015), 0, 0.9, kind="rubber"), 0.24, 0.01)
    shell(p, cloth("KiltM", (0.09, 0.02, 0.03)), 1.04, 0.45, 0.026, lambda z: 0.05, 0.25, 0.0, 0.008, 8, bind="drape", torn=0.14)
    st = steel((0.2, 0.18, 0.19), 0.45, "ChainM")
    belt(p, hide_("BeltM", (0.04, 0.025, 0.02)), 1.02, st, 0.08, 0.032)
    tree = clothes_tree(p)
    for s in (1, -1):
        chain(p, [(0.17 * s, 0.02, 1.47), (0.12 * s, -0.4, 1.36), (-0.04 * s, -0.4, 1.2), (-0.2 * s, -0.25, 1.06)], st, 0.017, tree)
        for k, a in enumerate((0.38, 0.42, 0.46)):
            cuff_ring(p, s, a, st, 0.022, tree, 0.004)
        q = p.j["hand"]
        for i in range(7):
            p.put(ring(0.012, 0.0035, st, Matrix.Translation((q.x * s, q.y + 0.03, q.z - 0.03 * i)) @ Matrix.Rotation(math.pi / 2 * (i % 2), 4, "Z") @ Matrix.Scale(1.45, 4, (0, 0, 1)), steps=10, sides=5), "forearm." + "LR"[s < 0])
    return p


@who
def ossian():
    p = person("ossian", (0.45, 0.36, 0.33), (0.4, 0.3, 0.1), (0.03, 0.025, 0.02), seed=55, dead=0.3, tall=1.04, face=dict(gaunt=1.0, shadow=0.9, cap=0.5))
    robe(p, (0.075, 0.06, 0.05), torn=0.14, belted=1.03, wide=0.05, gap=0.02)
    cape(p, cloth("CapeM", (0.05, 0.04, 0.036)), 1.46, 0.5, 0.4, 0.22, 0.04, torn=0.14)
    hood(p, cloth("CapeM", (0.05, 0.04, 0.036)), seed=2)
    scarf(p, cloth("WrapM", (0.2, 0.16, 0.11)), 2, 0.026, 1.45)
    bn = mat("BirdSkull", (0.5, 0.45, 0.35), 0, 0.55, kind="bone")
    wr = cloth("FaceWrap", (0.05, 0.04, 0.034))
    copy_skin(p, lambda i, c: 1.44 < p.unat(c).z and p.armshare[i] < 0.2, 0.006, wr, 3, 0.4, "head")
    covers(p, lambda i, c: p.unat(c).z > 1.45 and p.armshare[i] < 0.2)
    for s in "LR":
        p.parts.remove(p.eyes[s])
        bpy.data.objects.remove(p.eyes[s])
    c = lambda x, y, z: p.at(x, y, z)                                          # noqa: E731
    sk = [ball(0.09, bn, Matrix.Translation(c(0, -0.08, 1.605)), scale=(0.95, 0.95, 1.05)), tube([c(0, -0.12, 1.585), c(0, -0.2, 1.57), c(0, -0.28, 1.535), c(0, -0.33, 1.48)], [0.045, 0.034, 0.02, 0.004], bn, 14)]
    cut = [ball(0.026, bn, Matrix.Translation(c(0.045 * s, -0.150, 1.60)), scale=(0.9, 1.4, 1.0)) for s in (1, -1)]
    p.put(sculpt.fuse(sk, 0.006, 4, cut, [(0.008, 0.05)], 3500), "head")
    g = mat("OssEye", (0.5, 0.3, 0.05), 0, 0.5, (1.0, 0.6, 0.15), 0.9)
    for s in (1, -1):
        p.put(ball(0.009, g, Matrix.Translation(c(0.045 * s, -0.143, 1.60))), "head")

    def sack(m):
        q = Matrix.Translation(m.translation + Vector((0, 0, -0.2)))
        cl = cloth("SackM", (0.17, 0.125, 0.075))
        sculpt.fuse([ball(0.13, cl, q @ Matrix.Translation((0, 0, -0.07)), scale=(1.0, 0.85, 1.05)), tube([(0, 0, 0.02), (0, 0, 0.12), (0, 0, 0.2)], [0.08, 0.035, 0.05], cl, 14, matrix=q)], 0.012, 4, (), [(0.03, 0.08)], 1500)
        rng = random.Random(2)
        for i in range(6):
            a = rng.uniform(0, math.tau)
            b = Vector((math.cos(a) * 0.02, math.sin(a) * 0.02, 0.16))
            e = b + Vector((math.cos(a) * 0.06, math.sin(a) * 0.05, rng.uniform(0.06, 0.13)))
            tube([b, (b + e) / 2, e], [0.008, 0.006, 0.009], bn, 8, matrix=q)
            ball(0.012, bn, q @ Matrix.Translation(e), scale=(1.2, 0.9, 0.8))
    held(p, "L", sack)
    return p


@who
def mortimer():
    p = person("mortimer", (0.5, 0.46, 0.38), hair_c=(0.02, 0.02, 0.02), bones=True, seed=56, tall=1.06)
    p.skin = mat("BoneM", (0.46, 0.42, 0.33), 0, 0.55, kind="bone")
    socket(p, (0.6, 0.2, 1.0))
    suit(p, (0.022, 0.021, 0.024), (0.4, 0.39, 0.36), (0.02, 0.02, 0.022))
    longcoat(p, (0.018, 0.017, 0.02), 0.3, gap=0.024, deep=1.06, rough=0.55)
    buttons(p, steel((0.5, 0.5, 0.5), 0.3, "SilverM"), [1.1, 1.18, 1.26], 0.06, 0.012)
    scarf(p, cloth("ScarfM", (0.4, 0.02, 0.025)), 3, 0.03, 1.462, (0.05, 0.3), gap=0.014)
    gloves_bone(p)
    peaked(p, (0.018, 0.017, 0.02), badge_=lambda m: lathe([(0, 0.006), (0.014, 0.004), (0.017, 0)], steel((0.5, 0.5, 0.5), 0.3, "SilverM"), 20, matrix=m))
    return p


def gloves_bone(p):
    pass


@who
def thorne():
    p = person("thorne", (0.62, 0.52, 0.52), (0.35, 0.02, 0.05), (0.014, 0.01, 0.014), (0.8, 0.05, 0.12), sex="female", seed=57, tall=1.06, dead=0.7, lips=(0.16, 0.01, 0.03),
               face=dict(sharp=1.0, gaunt=0.7, eyes=0.5, brows=0.8, cap=0.95, shadow=0.9, lips=0.4, frown=0.3), shade=(0.06, 0.015, 0.03))
    gown(p, (0.018, 0.012, 0.018), 1.40, 0.0, 0.38, name="GownM", torn=0.1)
    sleeves(p, mat("GownM", (0.018, 0.012, 0.018), kind="velvet"), 0.56, 0.004, 0.004)
    bn = mat("RibM", (0.5, 0.44, 0.38), 0, 0.5, kind="bone")
    tree = clothes_tree(p)
    for k in range(6):                                                         # a ribcage over the bodice
        z = 1.32 - 0.042 * k
        for s in (1, -1):
            ribbon(p, [(0.012 * s, -0.4, z), (0.07 * s, -0.4, z + 0.012), (0.2 * s, -0.2, z + 0.005), (0.25 * s, 0.05, z + 0.03)], 0.014 - 0.001 * k, bn, tree, "skin", 0.003, 0.008, 14)
    ribbon(p, [(0, -0.4, 1.35), (0, -0.4, 1.22), (0, -0.4, 1.1)], 0.02, bn, tree, "skin", 0.004, 0.009, 14)
    vine, rose, leaf = mat("VineM", (0.05, 0.065, 0.03), 0, 0.7, kind="wood"), mat("RoseM", (0.35, 0.008, 0.02), 0, 0.6, kind="velvet"), mat("LeafM", (0.03, 0.07, 0.025), 0, 0.6, kind="plant")
    rng = random.Random(4)

    def bloom(at_, n, r=0.022, bind="head"):
        m = Matrix.Translation(at_) @ n.to_track_quat("Z", "Y").to_matrix().to_4x4()
        for l in range(3):
            for k in range(5):
                a = math.tau * (k + l * 0.5) / 5
                q = m @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((r * (0.2 + 0.28 * l), 0, 0.004)) @ Matrix.Rotation(0.35 + 0.42 * l, 4, "Y")
                p.put(ball(r * (0.42 + 0.12 * l), rose, q @ Matrix.Translation((0, 0, r * 0.35)), scale=(0.22, 0.8, 0.95)), bind)
        for k in range(3):
            a = math.tau * k / 3 + 0.4
            p.put(gem([(0, r * 1.9), (r * 0.5, r), (0, 0), (-r * 0.5, r)], 0.003, leaf, matrix=m @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(-math.pi / 2 + 0.25, 4, "X")), bind)
    # Half her face has gone to thorns
    for k in range(7):
        pts = []
        for i in range(7):
            t = i / 6
            q = p.at(0.03 + 0.016 * k * 0.8 + 0.01 * math.sin(t * 7 + k), -0.2, 1.66 - 0.21 * t)
            loc, n, _, _ = p.tree.find_nearest(p.tree.ray_cast(q, Vector((0, 1, 0)))[0] or q)
            pts.append(loc + n * 0.002)
        if k in (1,):
            continue
        p.put(tube(pts, [0.0035] * 7, vine, 6), "head")
        for i in (1, 3, 5):
            p.put(tube([pts[i], pts[i] + Vector((0.004, -0.012, 0.002)), pts[i] + Vector((0.006, -0.02, 0.006))], [0.003, 0.002, 0.0005], vine, 5), "head")
    hair(p, p.hair_m, "bun", length=0.16)
    for a in (-1.3, -0.75, -0.25, 0.3, 0.85, 1.35):
        c, d, r = head_pt(p, (math.sin(a), -0.55 * math.cos(a) - 0.2, 0.75))
        bloom(c, d, 0.022)
    bloom(on(p, 0.09, -0.4, 1.37, clothes_tree(p)).translation, Vector((0.2, -1, 0.2)), 0.026, "chest")
    p.put(sheet_veil(p), "head") if False else None
    return p


def head_pt(p, d):
    from wardrobe import head_r
    c, d, r = head_r(p, d, 0.012)
    return c + d * r, d, r


@who
def wisp():
    p = person("wisp", (0.55, 0.5, 0.66), (0.6, 0.3, 1.0), (0.4, 0.36, 0.5), (0.65, 0.3, 1.0), (0.5, 0.4, 0.7), seed=58, tall=0.76, wide=0.86, head=1.36, dead=0.8, lips=(0.3, 0.2, 0.4),
               face=dict(eyes=1.6, brows=0.0, cap=0.8, shadow=0.5, fat=0.6, brow=-0.6, smirk=0.0, teeth=False), shade=(0.13, 0.06, 0.22))
    shroud = mat("ShroudM", (0.3, 0.26, 0.42), 0, 0.8, (0.3, 0.1, 0.6), 0.16, kind="cloth")
    shroud["spec"] = {**shroud["spec"].to_dict(), "folds": 0.5}
    shell(p, shroud, 1.42, 0.02, 0.014, None, 0.36, 0.85, 0.008, 9, None, 2.0, "drape", 0.006, torn=0.3, keep=0.5)
    sleeves(p, shroud, 0.5, 0.012, 0.008, puff=lambda t: 0.05 * t * t, cling=0.0)
    hood(p, shroud, 0.02, seed=4)
    hair(p, p.hair_m, "down", 220, length=0.24)

    def lamp(m):
        ir, gl = steel((0.16, 0.14, 0.2), 0.5, "IronM"), mat("WispGlow", (0.6, 0.25, 1.0), 0, 0.4, (0.6, 0.22, 1.0), 1.5)
        q = m @ Matrix.Translation((0, 0, -0.17))
        ring(0.035, 0.0035, ir, m, steps=24, sides=6)
        lathe([(0, 0.13), (0.02, 0.125), (0.05, 0.095), (0.05, 0.088), (0, 0.088)], ir, 6, False, q)
        lathe([(0, 0), (0.05, 0), (0.05, -0.02), (0, -0.02)], ir, 6, False, q)
        lathe([(0, 0.0), (0.034, 0.012), (0.036, 0.05), (0.02, 0.08), (0, 0.086)], gl, 18, matrix=q)
        for k in range(6):
            a = math.tau * k / 6
            tube([(0.046 * math.cos(a), 0.046 * math.sin(a), 0), (0.046 * math.cos(a), 0.046 * math.sin(a), 0.09)], [0.003] * 2, ir, 5, matrix=q)
    held(p, "R", lamp)
    return p


# ── Nebula ───────────────────────────────────────────────────────────────────

STAR = (0.45, 0.25, 1.0)


def facemask(p, material, low=1.452, high=1.66, gap=0.008, keep=0.6, smooth_=6, bind="head"):
    """A mask made on the face, from the chin to the brow."""
    return copy_skin(p, lambda i, c: low < p.unat(c).z < high and p.unat(c).y < -0.055 and abs(p.unat(c).x) < 0.076, gap, material, smooth_, keep, bind, 0.004)


@who
def archon():
    p = person("archon", (0.3, 0.25, 0.3), (1.0, 0.45, 0.05), (0.02, 0.02, 0.03), (1.0, 0.45, 0.06), (0.05, 0.03, 0.03), px=2048, seed=61, tall=1.12, wide=1.06, heft=0.8, face=dict(brow=0.6, shadow=1.0))
    ar = mat("ArmorM", (0.10, 0.095, 0.13), 0.95, 0.35, kind="metal")
    robe(p, (0.028, 0.024, 0.042), gap=0.018, flare=0.2, wide=0.04)
    longcoat(p, (0.024, 0.021, 0.036), 0.08, gap=0.034, stand=True, lining=(0.16, 0.03, 0.34), flare=0.3, open_=0.09, folds=0.01)
    hood(p, cloth("HoodM", (0.026, 0.022, 0.04)), 0.026, seed=1)
    facemask(p, ar, 1.448, 1.665, 0.009)
    lens = mat("MaskEye", (1.0, 0.4, 0.05), 0, 0.3, (1.0, 0.42, 0.05), 1.7)
    for s in (1, -1):
        p.put(gem([(-0.02, 0.0), (0.0, 0.006), (0.021, 0.009), (0.004, -0.006)][::s], 0.012, lens, matrix=Matrix.Translation(p.at(0.033 * s, -0.1545, 1.576)) @ Matrix.Scale(s, 4, (1, 0, 0))), "head")
        for k in range(3):                                                     # breathing slits
            p.put(box((0.004, 0.006, 0.022), mat("SlitM", BLACK, 0.2, 0.7, kind="rubber"), 0.001, Matrix.Translation(p.at((0.009 + 0.0095 * k) * s, -0.166 + 0.0035 * k, 1.497))), "head")
    cry = mat("HaloCry", (0.4, 0.2, 0.95), 0.1, 0.2, STAR, 0.8, kind="crystal")
    wear(p, lambda m: ([gem([(0, 0.17 if k % 2 == 0 else 0.1), (0.02, 0.03), (0, -0.02), (-0.02, 0.03)], 0.03, cry, (0, 0.04), m @ Matrix.Rotation(a, 4, "Y") @ Matrix.Translation((0, 0, 0.19))) for k, a in enumerate([-1.5 + 3.0 * i / 8 for i in range(9)])],
                       ring(0.19, 0.007, ar, m, start=0.05, end=math.pi - 0.05, steps=50, sides=8)), at_=(0, 0.075, 1.6))
    for s in (1, -1):
        for k in range(3):
            a = p.j["arm"]
            m = Matrix.Translation((a.x * s + s * (0.02 + 0.042 * k), a.y, a.z + 0.07 - 0.05 * k)) @ Matrix.Rotation(s * (0.35 + 0.3 * k), 4, "Y")
            p.put(lathe([(0, 0.05), (0.06, 0.043), (0.105, 0.016), (0.117, -0.016), (0.108, -0.018), (0, 0.03)], ar, 30, matrix=m @ Matrix.Scale(1.0 - 0.07 * k, 4)), "shoulder." + "LR"[s < 0] if k == 0 else "arm." + "LR"[s < 0])
    tree = clothes_tree(p)
    badge(p, 0, 1.30, lambda m: (gem([(0, 0.05), (0.022, 0), (0, -0.05), (-0.022, 0)], 0.03, cry, matrix=m @ Matrix.Translation((0, 0, 0.012)) @ FLAT), ring(0.055, 0.006, ar, m @ Matrix.Translation((0, 0, 0.008)) @ FLAT, steps=40, sides=8)), tree)
    gloves(p, ar, 0.03, 0.004)

    def hammer(m):
        q = m @ Matrix.Translation((0, 0, 0.02))
        box((0.26, 0.12, 0.12), ar, 0.016, q)
        for s in (1, -1):
            box((0.03, 0.15, 0.15), ar, 0.012, q @ Matrix.Translation((0.115 * s, 0, 0)))
        gem([(0, 0.2), (0.035, 0.1), (0, 0.05), (-0.035, 0.1)], 0.06, cry, (0, 0.11), q)
        ring(0.045, 0.006, cry, q @ Matrix.Translation((0, -0.062, 0)), steps=30, sides=6)
    staff(p, "R", hammer, ar, -1.0, 0.72, 0.015)
    return p


@who
def skully():
    p = person("skully", (0.5, 0.31, 0.22), (0.12, 0.16, 0.25), (0.04, 0.03, 0.03), seed=62, face=dict(cap=0.9, brows=0.9, shadow=0.6))
    navy = cloth("MedicM", (0.045, 0.05, 0.085))
    shell(p, navy, 1.472, 0.94, 0.013, folds=0.008, belt=0.96, hang=0.9)
    collar(p, navy, 0.06, 0.012, 0.012, 0.02, 1.46)
    sleeves(p, navy, 0.55, 0.012, 0.009)
    trousers(p, cloth("PantsM", (0.03, 0.03, 0.04)), 1.03, 0.8, 0.013, 0.011)
    boots(p, hide_("BootM", BLACK), mat("SoleM", (0.02, 0.018, 0.015), 0, 0.9, kind="rubber"), 0.24, 0.01)
    tree = clothes_tree(p)
    wh, rd = cloth("PatchWhite", (0.6, 0.6, 0.6)), cloth("PatchRed", (0.5, 0.02, 0.02))
    badge(p, 0.1, 1.30, lambda m: (box((0.06, 0.06, 0.004), wh, 0.0, m), box((0.042, 0.014, 0.007), rd, 0.0, m), box((0.014, 0.042, 0.007), rd, 0.0, m)), tree)
    armband(p, 1, (0.6, 0.6, 0.6), tree)
    facemask(p, mat("SkullMask", (0.55, 0.52, 0.47), 0, 0.5, kind="bone"), 1.455, 1.64, 0.007)
    dk = mat("SocketM", BLACK, 0, 0.8, kind="rubber")
    for s in (1, -1):
        p.put(ball(0.019, dk, Matrix.Translation(p.at(0.033 * s, -0.139, 1.577)), scale=(1.05, 0.7, 0.9)), "head")
        p.put(ball(0.0045, mat("EyeSpark", STAR, 0, 0.5, STAR, 1.6), Matrix.Translation(p.at(0.033 * s, -0.153, 1.577))), "head")
    p.put(gem([(0, 0.014), (0.009, -0.007), (-0.009, -0.007)], 0.012, dk, matrix=Matrix.Translation(p.at(0, -0.166, 1.545))), "head")
    for k in range(9):
        p.put(box((0.0016, 0.006, 0.018), dk, 0.0, Matrix.Translation(p.at((k - 4) * 0.0072, -0.1625 + 0.45 * ((k - 4) * 0.0072) ** 2 * 18, 1.503))), "head")
    kn = cloth("BeanieM", (0.05, 0.045, 0.08))
    skullcap(p, kn, lambda q: 1.618 - 0.03 * smooth(q.y, -0.09, 0.05), 0.011)
    head_band(p, kn, [(0, 1.622), (math.pi, 1.59)], 0.034, 0.01, 0.006)
    st = steel((0.5, 0.5, 0.52), 0.25, "SteelM")
    path = [(-0.05, 0.0, 1.56), (-0.085, -0.3, 1.42), (-0.03, -0.35, 1.26), (0.03, -0.35, 1.22), (0.085, -0.3, 1.42), (0.05, 0.0, 1.56)]
    ribbon(p, path, 0.009, mat("TubeM", (0.02, 0.02, 0.03), 0.1, 0.4, kind="rubber"), tree, "skin", 0.004, 0.008, 40)
    badge(p, 0.0, 1.2, lambda m: lathe([(0, 0.02), (0.016, 0.018), (0.02, 0.01), (0.02, 0), (0, 0)], st, 22, matrix=m), tree)
    return p


@who
def marty():
    p = person("marty", (0.55, 0.35, 0.26), (0.1, 0.2, 0.4), (0.03, 0.022, 0.018), seed=63, heft=0.7,
               face=dict(cap=0.95, brows=0.9, jaw=0.3, broken=0.5, stubble=0.3, smirk=0.4))
    hd = cloth("HoodieM", (0.03, 0.075, 0.2))
    shell(p, hd, 1.472, 0.92, 0.014, folds=0.01, belt=0.94, hang=0.92)
    sleeves(p, hd, 0.33, 0.013, 0.01)
    hood(p, hd, up=False)
    trousers(p, cloth("JeansM", (0.03, 0.035, 0.05)), 1.03, 0.82, 0.011, 0.01)
    shoes(p, (0.4, 0.4, 0.42), 0.11, 0.5)
    ar, gl = mat("ArmorM", (0.25, 0.27, 0.32), 0.95, 0.3, kind="metal"), mat("ServoGlow", (0.2, 0.5, 1.0), 0, 0.4, (0.2, 0.5, 1.0), 1.0)
    for s in (1, -1):                                                         # machine forearms, wrapped fists
        a, b = (Vector((p.j[k].x * s, p.j[k].y, p.j[k].z)) for k in ("elbow", "hand"))
        d = (b - a).normalized()
        q = Matrix.Translation(a) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        l = (b - a).length
        p.put(lathe([(0.03, 0.0), (0.047, 0.02), (0.05, l * 0.3), (0.043, l * 0.34), (0.045, l * 0.38), (0.04, l * 0.75), (0.033, l * 0.8), (0.035, l * 0.95), (0.028, l)], ar, 28, matrix=q), "forearm." + "LR"[s < 0])
        for z in (0.32, 0.78):
            p.put(ring(0.0445 if z < 0.5 else 0.0365, 0.0035, gl, q @ Matrix.Translation((0, 0, l * z)) @ Matrix.Rotation(math.pi / 2, 4, "X"), steps=30, sides=6), "forearm." + "LR"[s < 0])
        for k in range(5):
            an = math.tau * k / 5
            p.put(tube([(0.051 * math.cos(an), 0.051 * math.sin(an), l * 0.05), (0.054 * math.cos(an), 0.054 * math.sin(an), l * 0.4), (0.043 * math.cos(an), 0.043 * math.sin(an), l * 0.74)], [0.0055, 0.0055, 0.004], ar, 7, matrix=q), "forearm." + "LR"[s < 0])
    gloves(p, cloth("WrapM", (0.45, 0.42, 0.38)), 0.02, 0.004, fingerless=True)
    copy_skin(p, lambda i, c: 1.40 < p.unat(c).z < 1.452 and p.armshare[i] < 0.2 and abs(c.x) < 0.09, 0.004, ar, 1, 0.8)
    p.put(ring(0.066, 0.004, gl, Matrix.Translation(p.at(0, -0.022, 1.437)) @ Matrix.Rotation(math.pi / 2 - 0.2, 4, "X"), steps=36, sides=6), "neck")
    hair(p, p.hair_m, "short", 330, length=0.036)
    return p


@who
def krell():
    p = person("krell", (0.62, 0.46, 0.40), (0.45, 0.1, 0.9), (0.02, 0.016, 0.02), (0.55, 0.15, 1.0), seed=64, tall=1.02,
               face=dict(gaunt=0.9, sharp=0.4, cap=0.95, brows=1.0, shadow=0.9, eyes=1.0, smirk=0.5, hook=0.3))
    suit(p, (0.05, 0.045, 0.06), (0.12, 0.10, 0.16), (0.2, 0.05, 0.3), rough=0.7)
    longcoat(p, (0.62, 0.62, 0.64), 0.4, gap=0.026, folds=0.01, flare=0.14, torn=0.02, deep=1.12, open_=0.06)
    tree = clothes_tree(p)
    for i, x in enumerate((0.09, 0.105, 0.12)):
        badge(p, x, 1.31, lambda m: lathe([(0, 0), (0.0035, 0), (0.0035, 0.05), (0, 0.055)], (steel(name="PenM"), mat("PenGlow", STAR, 0, 0.4, STAR, 0.8), steel(name="PenM"))[i], 8, matrix=m @ Matrix.Translation((0, 0, 0.004)) @ Matrix.Rotation(-math.pi / 2, 4, "X")), tree)
    copy_skin(p, lambda i, c: 1.45 < p.unat(c).z < 1.545 and p.unat(c).y < -0.05 and abs(p.unat(c).x) < 0.074, 0.007, mat("HalfMask", (0.09, 0.09, 0.12), 0.9, 0.35, kind="metal"), 5, 0.6, "jaw", 0.004)
    for s in (1, -1):
        p.put(lathe([(0, 0.014), (0.016, 0.012), (0.018, 0.0), (0, 0)], mat("FilterM", (0.05, 0.05, 0.06), 0.6, 0.5, kind="metal"), 18, matrix=Matrix.Translation(p.at(0.045 * s, -0.135, 1.492)) @ Matrix.Rotation(0.7 * s, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X")), "jaw")
    hair(p, p.hair_m, "messy", 360, length=0.085)
    gloves(p, mat("GloveRub", (0.02, 0.02, 0.028), 0.1, 0.35, kind="rubber"), 0.05, 0.002)
    held(p, "L", lambda m: (ball(0.05, mat("OrbM", (0.35, 0.08, 0.8), 0.1, 0.15, STAR, 1.1, kind="crystal"), Matrix.Translation(m.translation + Vector((0, -0.02, 0.15)))),
                            ring(0.075, 0.003, mat("PenGlow", STAR, 0, 0.4, STAR, 0.8), Matrix.Translation(m.translation + Vector((0, -0.02, 0.15))) @ Matrix.Rotation(1.1, 4, "X"), steps=40, sides=6)))
    return p


@who
def atlas():
    p = person("atlas", (0.44, 0.27, 0.2), (0.2, 0.25, 0.3), (0.62, 0.6, 0.57), seed=65, heft=2.2, wide=1.16, tall=1.12, head=0.95,
               face=dict(jaw=0.8, brow=0.9, age=0.8, frown=0.5, cap=0.05, brows=0.9, nose=0.5, shadow=0.4))
    ar = mat("ArmorM", (0.045, 0.045, 0.06), 0.9, 0.35, kind="metal")
    glow = mat("ReactorM", (0.45, 0.2, 1.0), 0, 0.3, STAR, 1.5)
    trousers(p, cloth("PantsM", (0.025, 0.025, 0.035)), 1.04, 0.8, 0.014, 0.01)
    boots(p, ar, mat("SoleM", (0.02, 0.018, 0.02), 0, 0.9, kind="rubber"), 0.36, 0.014)
    shell(p, ar, 1.46, 0.98, 0.012, folds=0.0, hang=0.8, thick=0.012)
    longcoat(p, (0.022, 0.021, 0.03), 0.22, gap=0.028, stand=True, open_=0.095, lining=(0.12, 0.04, 0.24), kind="leather", rough=0.45)
    tree = clothes_tree(p)
    badge(p, 0, 1.29, lambda m: (lathe([(0, 0.016), (0.036, 0.013), (0.04, 0.004)], glow, 30, matrix=m), lathe([(0.04, 0.004), (0.043, 0.022), (0.058, 0.02), (0.064, 0.0)], ar, 36, matrix=m),
                                 [box((0.012, 0.03, 0.016), steel(), 0.002, m @ Matrix.Rotation(math.tau * k / 6, 4, "Z") @ Matrix.Translation((0, 0.05, 0.016))) for k in range(6)]), tree)
    for s in (1, -1):
        a = p.j["arm"]
        for k in range(3):
            m = Matrix.Translation((a.x * s + s * (0.01 + 0.045 * k), a.y, a.z + 0.06 - 0.052 * k)) @ Matrix.Rotation(s * (0.35 + 0.3 * k), 4, "Y")
            p.put(lathe([(0, 0.05), (0.06, 0.043), (0.105, 0.016), (0.117, -0.016), (0.108, -0.018), (0, 0.03)], ar, 30, matrix=m @ Matrix.Scale(1.05 - 0.07 * k, 4)), "shoulder." + "LR"[s < 0] if k == 0 else "arm." + "LR"[s < 0])
        ribbon(p, [(0.03 * s, -0.4, 1.26), (0.1 * s, -0.4, 1.2), (0.13 * s, -0.4, 1.05)], 0.008, glow, tree, "skin", 0.003, 0.004, 14)
    gloves(p, ar, 0.03, 0.006)
    beard(p, p.hair_m, 0.055, 330, chin=0.03, wide=0.018, cheeks=0.004)
    return p


@who
def herald():
    p = person("herald", (0.05, 0.04, 0.08), (0.6, 0.4, 1.0), seed=66, tall=1.25, wide=1.02, face=dict(cap=1.0))
    for s in "LR":
        p.parts.remove(p.eyes[s])
        bpy.data.objects.remove(p.eyes[s])
    covers(p, lambda i, c: p.unat(c).z > 1.44 and p.armshare[i] < 0.2)
    robe(p, (0.02, 0.016, 0.035), torn=0.12, wide=0.09, gap=0.026, flare=0.3)
    cape(p, mat("CapeM", (0.045, 0.02, 0.10), 0, 0.6, (0.2, 0.08, 0.5), 0.06, kind="velvet"), 1.48, 0.06, 0.55, 0.34, 0.045, torn=0.1)
    hood(p, cloth("HoodM", (0.02, 0.016, 0.035)), 0.034, seed=3)
    p.put(ball(0.1, mat("VoidFace", (0.0, 0.0, 0.0), 0, 1.0, kind="rubber"), Matrix.Translation(p.at(0, -0.03, 1.575)), scale=(0.95, 0.9, 1.15)), "head")
    g, r2 = mat("RingGlow", (0.75, 0.55, 1.0), 0, 0.3, (0.6, 0.35, 1.0), 1.6), mat("RingDim", (0.4, 0.2, 0.9), 0, 0.4, STAR, 0.9)
    q = Matrix.Translation(p.at(0, -0.135, 1.578))
    p.put(ring(0.036, 0.0045, g, q, steps=44, sides=8), "head")
    p.put(ring(0.058, 0.0028, r2, q @ Matrix.Rotation(1.25, 4, "X") @ Matrix.Rotation(0.3, 4, "Y"), steps=50, sides=6), "head")
    rng = random.Random(6)
    for i in range(26):                                                        # stars in the dark of its hood
        a, r = rng.uniform(0, math.tau), rng.uniform(0.045, 0.09)
        p.put(ball(rng.uniform(0.0012, 0.0024), g, Matrix.Translation(p.at(math.cos(a) * r * 0.85, -0.105 + r * 0.4, 1.578 + math.sin(a) * r))), "head")
    cry = mat("HaloCry", (0.4, 0.2, 0.95), 0.1, 0.2, STAR, 0.9, kind="crystal")

    def top(m):
        q = m @ Matrix.Translation((0, 0, 0.12))
        gem(star(4, 0.17, 0.035), 0.07, cry, matrix=q)
        ring(0.12, 0.006, steel((0.2, 0.18, 0.28), 0.3, "RingM"), q, steps=50, sides=8)
        for k in range(4):
            ball(0.012, g, q @ Matrix.Rotation(math.pi / 4 + k * math.pi / 2, 4, "Y") @ Matrix.Translation((0.12, 0, 0)))
    staff(p, "R", top, steel((0.12, 0.10, 0.18), 0.35, "PoleM"), -1.1, 0.8)
    chain(p, [(-0.12, 0.0, 1.52), (-0.08, -0.4, 1.36), (0, -0.4, 1.24), (0.08, -0.4, 1.36), (0.12, 0.0, 1.52)], steel((0.3, 0.27, 0.42), 0.3, "ChainM"), 0.013)
    return p


@who
def vael():
    p = person("vael", (0.50, 0.47, 0.62), (0.3, 0.1, 0.9), (0.2, 0.18, 0.3), (0.5, 0.2, 1.0), (0.03, 0.01, 0.06), seed=67, tall=1.2, wide=0.94, dead=0.5, lips=(0.28, 0.2, 0.4), head=1.02,
               face=dict(skull=2.2, sharp=1.0, gaunt=0.9, eyes=1.0, brows=0.0, shadow=0.6, points=2.0, cap=0.0), shade=(0.10, 0.05, 0.24))
    main = robe(p, (0.03, 0.022, 0.055), trim=mat("TrimM", (0.2, 0.08, 0.42), 0.3, 0.4, (0.3, 0.1, 0.7), 0.12, kind="velvet"), wide=0.06, belted=1.06)
    collar(p, main, 0.12, 0.05, 0.02, 0.07, 1.452, thick=0.007)
    cape(p, mat("CapeM", (0.05, 0.022, 0.12), 0, 0.5, kind="velvet"), 1.46, 0.06, 0.7, 0.28, 0.045)
    sv = steel((0.45, 0.42, 0.6), 0.25, "SilverM")
    tree = clothes_tree(p)
    cry = mat("HaloCry", (0.4, 0.2, 0.95), 0.1, 0.2, STAR, 0.9, kind="crystal")
    for s in (1, -1):
        badge(p, 0.115 * s, 1.395, lambda m: (lathe([(0, 0.012), (0.026, 0.009), (0.03, 0.0)], sv, 26, matrix=m), gem([(0, 0.016), (0.009, 0), (0, -0.016), (-0.009, 0)], 0.016, cry, matrix=m @ Matrix.Translation((0, 0, 0.012)) @ FLAT)), tree)
    chain(p, [(-0.115, -0.4, 1.39), (0, -0.4, 1.31), (0.115, -0.4, 1.39)], sv, 0.009, tree)
    p.put(gem([(0, 0.016), (0.008, 0), (0, -0.016), (-0.008, 0)], 0.012, cry, matrix=Matrix.Translation(p.at(0, -0.147, 1.622))), "head")
    for s in (1, -1):
        for k in range(3):                                                     # ridges back over the skull
            pts = []
            for i in range(6):
                t = i / 5
                h, _, _ = head_pt(p, (0.28 * s + 0.16 * k * s, -0.8 + 1.5 * t, 0.55 + 0.6 * math.sin(t * math.pi)))
                pts.append(h - (h - p.at(0, -0.045, 1.595)).normalized() * 0.01)
            p.put(tube(pts, [0.003, 0.006, 0.007, 0.007, 0.006, 0.002], p.skin, 8), "head")
    return p


@who
def ds22():
    p = person("ds22", (0.05, 0.05, 0.06), (1.0, 0.2, 0.6), seed=68, tall=1.28, wide=1.18, heft=1.5, face=dict(cap=1.0))
    for s in "LR":
        p.parts.remove(p.eyes[s])
        bpy.data.objects.remove(p.eyes[s])
    wh, bl, dk = mat("ShellM", (0.45, 0.5, 0.6), 0.5, 0.35, kind="paint"), mat("ShellBlue", (0.05, 0.14, 0.4), 0.5, 0.35, kind="paint"), mat("JointM", (0.035, 0.035, 0.042), 0.9, 0.45, kind="metal")
    pk = mat("PinkGlow", (1.0, 0.15, 0.55), 0, 0.3, (1.0, 0.12, 0.5), 1.4)
    st = steel((0.5, 0.5, 0.53), 0.22, "RodM")
    p.skin = dk
    covers(p, lambda i, c: p.unat(c).z > 1.45 and p.armshare[i] < 0.2)
    T = p.tall
    J = p.j

    def shellpart(prof, a, b, m, bind, sq=(1, 1)):
        d = (b - a)
        q = Matrix.Translation(a) @ d.normalized().to_track_quat("Z", "X").to_matrix().to_4x4() @ Matrix.Diagonal((sq[0], sq[1], d.length, 1))
        p.put(lathe(prof, m, 32, matrix=q), bind)
    for s in (1, -1):
        side = "LR"[s < 0]
        f = lambda k: Vector((J[k].x * s, J[k].y, J[k].z))                      # noqa: E731
        shellpart([(0.0, -0.12), (0.075, -0.1), (0.098, 0.1), (0.095, 0.45), (0.075, 0.7), (0.06, 0.72), (0, 0.72)], f("arm"), f("elbow"), wh, "arm." + side)
        shellpart([(0.0, 0.08), (0.07, 0.1), (0.088, 0.3), (0.085, 0.75), (0.066, 0.95), (0.05, 0.96), (0, 0.96)], f("elbow"), f("hand"), bl, "forearm." + side)
        shellpart([(0.0, 0.05), (0.1, 0.08), (0.125, 0.3), (0.115, 0.7), (0.08, 0.86), (0, 0.86)], f("thigh"), f("knee"), wh, "thigh." + side)
        shellpart([(0.0, 0.06), (0.08, 0.08), (0.108, 0.3), (0.1, 0.65), (0.075, 0.95), (0, 0.95)], f("knee"), f("foot"), bl, "shin." + side)
        for k, r in (("elbow", 0.055), ("knee", 0.075)):
            p.put(lathe([(0, -r * 1.25), (r, -r * 1.2), (r, r * 1.2), (0, r * 1.25)], dk, 24, matrix=Matrix.Translation(f(k)) @ Matrix.Rotation(math.pi / 2, 4, "Y")), {"elbow": "forearm.", "knee": "shin."}[k] + side)
            p.put(ring(r * 0.7, 0.005, pk, Matrix.Translation(f(k) + Vector((s * r * 1.24, 0, 0))) @ Matrix.Rotation(math.pi / 2, 4, "Z"), steps=26, sides=6), {"elbow": "forearm.", "knee": "shin."}[k] + side)
        m = Matrix.Translation(f("arm") + Vector((0.03 * s, 0, 0.045))) @ Matrix.Rotation(0.4 * s, 4, "Y")
        p.put(sculpt.fuse([box((0.24, 0.27, 0.17), wh, 0.05, m)], 0.012, 8, faces=900), "shoulder." + side)
        p.put(box((0.12, 0.004, 0.014), pk, 0.001, m @ Matrix.Translation((0.0, -0.137, 0.0))), "shoulder." + side)
        ft = f("foot")
        p.put(sculpt.fuse([box((0.155, 0.22, 0.10), wh, 0.03, Matrix.Translation((ft.x, ft.y - 0.02, 0.062)))], 0.01, 4, faces=1200), "foot." + side)
        for dx in (-0.041, 0.041):                                            # (two toes, a heel, a sole)
            p.put(sculpt.fuse([box((0.07, 0.15, 0.066), bl, 0.02, Matrix.Translation((ft.x + dx, ft.y - 0.185, 0.043)))], 0.008, 4, faces=700), "foot." + side)
        p.put(box((0.165, 0.42, 0.018), dk, 0.006, Matrix.Translation((ft.x, ft.y - 0.075, 0.009))), "foot." + side)
        for a_, b_, lo, hi, r_, bone_ in (("arm", "elbow", 0.16, 0.66, 0.1, "arm."), ("elbow", "hand", 0.22, 0.86, 0.09, "forearm."), ("thigh", "knee", 0.16, 0.76, 0.124, "thigh."), ("knee", "foot", 0.18, 0.86, 0.108, "shin.")):
            a, b = f(a_), f(b_)                                                # pistons down the back, bands and bolts round each limb
            d = (b - a).normalized()
            back = (Vector((0, 1, 0)) - d * d.y).normalized()
            u, w = a.lerp(b, lo) + back * r_ * 0.98, a.lerp(b, hi) + back * r_ * 0.86
            for sx in (-0.022, 0.022):
                o_ = Vector((sx, 0, 0))
                p.put(tube([u + o_, u.lerp(w, 0.55) + o_], [0.011, 0.011], dk, 12), bone_ + side)
                p.put(tube([u.lerp(w, 0.5) + o_, w + o_], [0.0065, 0.0065], st, 10), bone_ + side)
            for k_ in range(3):
                c_ = a.lerp(b, 0.36 + 0.14 * k_) - back * (r_ * (1.0 - 0.04 * k_))
                p.put(box((0.05, 0.010, 0.012), dk, 0.003, Matrix.Translation(c_)), bone_ + side)
        hub = f("arm") + Vector((0.155 * s, 0, 0.03))
        for k_ in range(6):
            an = math.tau * k_ / 6
            p.put(ball(0.009, st, Matrix.Translation(hub + Vector((0.0, 0.075 * math.cos(an), 0.05 * math.sin(an))))), "shoulder." + side)
    chest = sculpt.fuse([box((0.46, 0.33, 0.32), wh, 0.05, Matrix.Translation((0, -0.01, 1.30 * T))), box((0.3, 0.16, 0.2), wh, 0.04, Matrix.Translation((0, -0.12, 1.32 * T)))], 0.014, 8, faces=2600)
    p.put(chest, "chest")
    p.put(sculpt.fuse([box((0.34, 0.27, 0.2), bl, 0.04, Matrix.Translation((0, -0.0, 0.97 * T)))], 0.014, 7, faces=1200), "hips")
    for k in range(4):
        p.put(lathe([(0.115, -0.018), (0.128, -0.01), (0.128, 0.01), (0.115, 0.018)], dk, 32, matrix=Matrix.Translation((0, -0.005, (1.07 + 0.033 * k) * T)) @ Matrix.Scale(0.85, 4, (0, 1, 0))), "spine")
    p.put(lathe([(0, 0.014), (0.045, 0.01), (0.05, 0)], pk, 30, matrix=Matrix.Translation((0, -0.222, 1.32 * T)) @ Matrix.Rotation(math.pi / 2, 4, "X")), "chest")
    p.put(ring(0.058, 0.01, dk, Matrix.Translation((0, -0.215, 1.32 * T)), steps=36, sides=8), "chest")
    for s in (1, -1):                                                          # vents, seams, bolts and hoses on the trunk
        for k in range(5):
            p.put(box((0.085, 0.012, 0.010), dk, 0.003, Matrix.Translation((0.145 * s, -0.176, (1.262 + 0.016 * k) * T)) @ Matrix.Rotation(0.4, 4, "X")), "chest")
        for z in (1.215, 1.385):
            p.put(ball(0.010, st, Matrix.Translation((0.195 * s, -0.170, z * T))), "chest")
        p.put(tube([Vector((0.10 * s, 0.10, 1.18 * T)), Vector((0.16 * s, 0.13, 1.12 * T)), Vector((0.155 * s, 0.10, 1.04 * T)), Vector((0.12 * s, 0.06, 1.0 * T))], [0.016] * 4, dk, 12), "spine")
        p.put(tube([Vector((0.09 * s, -0.10, 1.18 * T)), Vector((0.135 * s, -0.115, 1.12 * T)), Vector((0.125 * s, -0.10, 1.04 * T)), Vector((0.10 * s, -0.08, 1.0 * T))], [0.011] * 4, mat("HoseM", (0.25, 0.03, 0.05), 0.1, 0.4, kind="rubber"), 12), "spine")
        p.put(box((0.09, 0.09, 0.26), dk, 0.02, Matrix.Translation((0.11 * s, 0.20, 1.30 * T))), "chest")
        p.put(lathe([(0.032, 0), (0.036, 0.03), (0.030, 0.034), (0.022, 0.01)], st, 24, matrix=Matrix.Translation((0.11 * s, 0.20, 1.30 * T + 0.13))), "chest")
    p.put(box((0.40, 0.008, 0.007), dk, 0.002, Matrix.Translation((0, -0.176, 1.232 * T))), "chest")
    p.put(box((0.24, 0.008, 0.007), dk, 0.002, Matrix.Translation((0, -0.137, 0.985 * T))), "hips")
    c = p.at(0, -0.03, 1.575)
    for s in (1, -1):                                                          # the jaw's grille, the ears' discs
        for k in range(4):
            p.put(box((0.007, 0.008, 0.045), dk, 0.002, Matrix.Translation(c + Vector(((0.012 + 0.018 * k) * s, -0.122, -0.088)))), "head")
        p.put(lathe([(0, 0.022), (0.022, 0.020), (0.030, 0.012), (0.034, 0.0)], dk, 26, matrix=Matrix.Translation(c + Vector((0.106 * s, 0.01, 0.0))) @ Matrix.Rotation(math.pi / 2 * s, 4, "Y")), "head")
        p.put(ring(0.022, 0.003, pk, Matrix.Translation(c + Vector((0.127 * s, 0.01, 0.0))) @ Matrix.Rotation(math.pi / 2, 4, "Z"), steps=26, sides=6), "head")
    p.put(tube([c + Vector((0, y, 0.128 - 3.0 * (y - 0.0) ** 2)) for y in (-0.09, -0.05, 0.0, 0.05, 0.09)], [0.006, 0.010, 0.012, 0.010, 0.006], bl, 10), "head")
    hd = sculpt.fuse([ball(0.12, wh, Matrix.Translation(c), scale=(0.95, 1.05, 1.05)), box((0.17, 0.14, 0.1), wh, 0.02, Matrix.Translation(c + Vector((0, -0.05, -0.075))))], 0.008, 6, faces=2200)
    p.put(hd, "head")
    p.put(tube([c + Vector((x, -0.128 + 2.2 * x * x, 0.012)) for x in (-0.112, -0.10, -0.05, 0, 0.05, 0.10, 0.112)], [0.002, 0.017, 0.022, 0.023, 0.022, 0.017, 0.002], mat("VisorM", (0.02, 0.01, 0.02), 0.3, 0.08, kind="glass"), 12), "head")
    p.put(tube([c + Vector((x, -0.15 + 2.2 * x * x, 0.012)) for x in (-0.075, -0.04, 0, 0.04, 0.075)], [0.0055] * 5, pk, 8), "head")
    for s in (1, -1):
        p.put(tube([c + Vector((0.1 * s, 0.03, 0.03)), c + Vector((0.125 * s, 0.04, 0.12)), c + Vector((0.13 * s, 0.045, 0.23))], [0.014, 0.009, 0.003], bl, 8), "head")
    p.put(lathe([(0.055, 0), (0.065, 0.012), (0.055, 0.024), (0.065, 0.036), (0.055, 0.048), (0.065, 0.06), (0.05, 0.07)], dk, 32, matrix=Matrix.Translation(p.at(0, -0.02, 1.415))), "neck")
    covers(p, lambda i, cc: p.armshare[i] < 0.3)
    return p


# ── The big ones ─────────────────────────────────────────────────────────────

@who
def reefking():
    p = person("reefking", (0.3, 0.07, 0.04), (0.9, 0.6, 0.05), seed=47, tall=1.42, wide=1.35, heft=6.0, belly=8, head=1.0, face=dict(cap=0.0))
    T = p.tall
    for s in "LR":
        p.parts.remove(p.eyes[s])
        bpy.data.objects.remove(p.eyes[s])
    cr, pale_, bar = mat("CrabShell", (0.30, 0.055, 0.03), 0.1, 0.35, kind="bone"), mat("CrabBelly", (0.5, 0.33, 0.2), 0, 0.5, kind="bone"), mat("BarnacleM", (0.45, 0.43, 0.36), 0, 0.8, kind="stone")
    p.skin = cr
    covers(p, lambda i, c: True)
    J = p.j
    c = Vector((0, 0.02, 1.36 * T))
    bodyp = [ball(0.33 * T, cr, Matrix.Translation(c), scale=(1.25, 0.82, 0.72)), ball(0.23 * T, cr, Matrix.Translation(c + Vector((0, -0.02, -0.22 * T))), scale=(1.1, 0.85, 1.0))]
    rng = random.Random(3)
    for k in range(15):                                                         # spikes round the rim of the shell
        a = -0.3 + (math.pi + 0.6) * k / 14
        d = Vector((math.cos(a) * 1.2, 0.05, math.sin(a) * 0.7))
        bodyp.append(tube([c + d * 0.28 * T, c + d * 0.36 * T, c + d * 0.44 * T + Vector((0, -0.02, 0.03))], [0.05 * T, 0.032 * T, 0.006], cr, 10))
    p.put(sculpt.fuse(bodyp, 0.016 * T, 5, (), [(0.03, 0.16), (0.014, 0.05)], 9000), "chest")
    p.put(ball(0.2 * T, pale_, Matrix.Translation(c + Vector((0, -0.13 * T, -0.17 * T))), scale=(1.0, 0.6, 1.0)), "chest")
    dk = mat("MawM", (0.05, 0.01, 0.012), 0, 0.5, kind="rubber")
    p.put(ball(0.09 * T, dk, Matrix.Translation(c + Vector((0, -0.25 * T, -0.05 * T))), scale=(1.4, 0.5, 0.55)), "chest")
    for s in (1, -1):
        for k in range(4):                                                      # mouthparts
            x = (0.03 + 0.03 * k) * s * T
            p.put(tube([c + Vector((x, -0.27 * T, -0.02 * T)), c + Vector((x * 0.9, -0.31 * T, -0.07 * T)), c + Vector((x * 0.6, -0.29 * T, -0.13 * T))], [0.018 * T, 0.014 * T, 0.003], cr, 8), "jaw")
        e = c + Vector((0.09 * s, -0.24, 0.1)) * T                               # eyes on stalks
        p.put(tube([e + Vector((0, 0.05, -0.05)) * T, e, e + Vector((0.01 * s, -0.02, 0.07)) * T], [0.022 * T, 0.017 * T, 0.018 * T], cr, 10), "head")
        p.put(ball(0.031 * T, mat("CrabEye", (0.9, 0.55, 0.05), 0, 0.15, (1.0, 0.55, 0.05), 0.8, kind="glass"), Matrix.Translation(e + Vector((0.01 * s, -0.03, 0.085)) * T)), "head")
        p.put(ball(0.013 * T, dk, Matrix.Translation(e + Vector((0.01 * s, -0.056, 0.086)) * T), scale=(0.6, 0.6, 1.4)), "head")
        for k in range(3):                                                      # (a feeler each side, in joints)
            pts = curve([c + Vector(v) * T for v in ((0.05 * s, -0.27, 0.03), (0.11 * s, -0.36, 0.12), (0.2 * s, -0.36, 0.24), (0.33 * s, -0.30, 0.26))], 26)
            if k == 0:
                p.put(tube(pts, [0.011 * T * (1 - i / 27) + 0.001 for i in range(27)], cr, 8), "head")
            else:
                for i in range(1, 9):
                    p.put(ring(0.010 * T * (1 - i / 10) + 0.002, 0.003, cr, Matrix.Translation(pts[i * 2 + k - 1]) @ (pts[i * 2 + k] - pts[i * 2 + k - 1]).to_track_quat("Y", "Z").to_matrix().to_4x4(), steps=12, sides=5), "head")
        lid = p.put(ball(0.0335 * T, cr, Matrix.Translation(e + Vector((0.01 * s, -0.026, 0.0885)) * T)), "head")      # (a heavy lid over each eye)
        for v in lid.data.vertices:
            q = e + Vector((0.01 * s, -0.03, 0.085)) * T
            if v.co.z < q.z + 0.012 * T + 0.35 * (v.co.y - q.y):
                v.co = q + (v.co - q) * 0.8
        side = "LR"[s < 0]
        f = lambda k: Vector((J[k].x * s, J[k].y, J[k].z))                       # noqa: E731
        big = 1.55 if s > 0 else 1.0
        a, b, h = f("arm"), f("elbow"), f("hand")
        p.put(sculpt.fuse([tube([a, a.lerp(b, 0.5), b], [0.10 * T, 0.115 * T, 0.075 * T], cr, 14)], 0.016, 3, (), [(0.02, 0.08)], 900), "arm." + side)
        p.put(sculpt.fuse([tube([b, b.lerp(h, 0.5), h], [0.075 * T, 0.10 * T * (0.6 + 0.4 * big), 0.07 * T], cr, 14)], 0.016, 3, (), [(0.02, 0.08)], 900), "forearm." + side)
        d = (h - b).normalized()
        q = Matrix.Translation(h) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Scale(big * T, 4)
        p.put(sculpt.fuse([ball(0.1, cr, q @ Matrix.Translation((0, 0, 0.08)), scale=(1.05, 0.62, 1.25)), tube([(0.05, 0, 0.12), (0.09, 0, 0.21), (0.065, 0, 0.31), (0.01, 0, 0.35)], [0.05, 0.045, 0.028, 0.004], cr, 12, matrix=q)], 0.012, 4, (), [(0.02, 0.07)], 2200), "hand." + side)
        p.put(sculpt.fuse([tube([(-0.045, 0, 0.14), (-0.07, 0, 0.21), (-0.045, 0, 0.29), (0.0, 0, 0.33)], [0.036, 0.034, 0.02, 0.003], cr, 12, matrix=q)], 0.01, 3, (), [(0.012, 0.06)], 900), "thumb1." + side)
        for k in range(3):                                                      # legs
            hip = Vector(((0.10 + 0.04 * k) * s, 0.10 * (k - 1), 1.02)) * T
            kn = Vector(((0.28 + 0.05 * k) * s, 0.24 * (k - 1), 0.80)) * T
            ft = Vector(((0.34 + 0.05 * k) * s, 0.32 * (k - 1), 0.0)) * T
            p.put(tube([hip, (hip + kn) / 2 + Vector((0, 0, 0.05)), kn], [0.06 * T, 0.062 * T, 0.045 * T], cr, 12), "hips")
            p.put(ball(0.053 * T, cr, Matrix.Translation(kn), scale=(1.0, 1.0, 1.15)), "hips")
            for i in range(3):                                                  # (thorns down each shin)
                q_ = kn.lerp(ft, 0.12 + 0.13 * i) + Vector((0.035 * s, 0, 0)) * T
                p.put(tube([q_, q_ + Vector((0.035 * s, 0, 0.012)) * T], [0.012 * T, 0.001], cr, 8), "hips")
            p.put(tube([kn, kn.lerp(ft, 0.45) + Vector((0.05 * s, 0, 0)), ft], [0.05 * T, 0.04 * T, 0.004], cr, 12), "hips")
    for i in range(46):
        a, z = rng.uniform(-1.4, 1.4 + math.pi), rng.uniform(-0.12, 0.2)
        d = Vector((math.cos(a) * 1.25, rng.uniform(-0.8, 0.8), z)).normalized()
        q = c + Vector((d.x * 0.39, d.y * 0.25, abs(d.z) * 0.24 + 0.04)) * T
        p.put(lathe([(0.0, 0.004), (0.006, 0.006), (0.009, 0.014), (0.017, 0.0)], bar, 9, False, Matrix.Translation(q) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Scale(rng.uniform(1.0, 2.2), 4)), "chest")
    weed = mat("WeedM", (0.03, 0.10, 0.035), 0.0, 0.35, kind="leather")          # seaweed over the shell
    for i in range(30):
        a = rng.uniform(0, math.tau)
        d = Vector((math.cos(a) * 1.25, math.sin(a) * 0.8, 0.25)).normalized()
        q = c + Vector((d.x * 0.40, d.y * 0.27, rng.uniform(0.02, 0.16))) * T
        l = rng.uniform(0.10, 0.30) * T
        p.put(tube([q - d * 0.03, q + d * 0.02 + Vector((0, 0, -l * 0.3)), q + d * 0.035 + Vector((rng.uniform(-0.03, 0.03), 0, -l * 0.7)), q + d * 0.02 + Vector((rng.uniform(-0.05, 0.05), 0, -l))], [0.010, 0.013, 0.011, 0.002], weed, 6, flat=0.25), "chest")
    g = brass()
    q = Matrix.Translation(c + Vector((0, -0.03, 0.222)) * T) @ Matrix.Rotation(0.12, 4, "X") @ Matrix.Scale(T, 4)
    p.put(lathe([(0.11, 0), (0.118, 0.0), (0.12, 0.012), (0.116, 0.05), (0.112, 0.05)], g, 48, matrix=q), "chest")
    for k in range(9):
        a = math.tau * k / 9
        m = q @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0, -0.114, 0.045))
        p.put(gem([(0, 0.10), (0.03, 0.0), (0, -0.02), (-0.03, 0.0)], 0.014, g, matrix=m), "chest")
        p.put(ball(0.011, mat("JewelM", (0.03, 0.5, 0.42), 0.1, 0.1, (0.03, 0.6, 0.5), 0.5, kind="crystal"), m @ Matrix.Translation((0, -0.008, -0.022))), "chest")
    return p


class Thing:
    """Something with a voice but no body: a rocket truck, a warship. Its parts hang on one bone."""
    is_bones, px, thing = True, 2048, True

    def __init__(self):
        self.parts = []

    def put(self, o, bind=None):
        self.parts += o if isinstance(o, list) else [o]
        return o


@who
def hellstorm():
    p = Thing()
    gr, dk, st, rb = mat("TruckPaint", (0.08, 0.105, 0.04), 0.5, 0.5, kind="paint"), mat("TruckDark", (0.03, 0.03, 0.032), 0.7, 0.6, kind="metal"), steel((0.3, 0.31, 0.3), 0.4, "TrimM"), mat("TyreM", (0.018, 0.018, 0.018), 0, 0.9, kind="rubber")
    lamp, red = mat("HeadGlow", (0.8, 1.0, 0.5), 0, 0.3, (0.75, 1.0, 0.4), 1.6), mat("TipRed", (0.5, 0.03, 0.02), 0.3, 0.4, kind="paint")
    T = lambda x, y, z: Matrix.Translation((x, y, z))                             # noqa: E731
    before = set(bpy.data.objects)
    box((1.9, 5.6, 0.22), dk, 0.03, T(0, 0.4, 0.85))
    box((2.1, 1.7, 0.85), gr, 0.09, T(0, -1.75, 1.3))
    plate([(-0.85, 0), (0.85, 0), (0.75, 1.0), (-0.75, 1.0)], 2.1, gr, 0.06, T(0, -0.95, 1.65) @ Matrix.Rotation(math.pi / 2, 4, "Z"))
    for s in (1, -1):
        plate([(-0.42, 0), (0.42, 0), (0.38, 0.5), (-0.38, 0.5)], 0.06, mat("TruckGlass", (0.02, 0.03, 0.03), 0.2, 0.08, kind="glass"), 0.01, T(0.44 * s, -1.79, 1.95) @ Matrix.Rotation(0.12, 4, "X"))
        lathe([(0, 0.05), (0.13, 0.04), (0.16, 0.0)], lamp, 26, matrix=T(0.72 * s, -2.62, 1.35) @ Matrix.Rotation(math.pi / 2, 4, "X"))
        lathe([(0.15, 0.0), (0.16, 0.07), (0.19, 0.07), (0.2, -0.04)], st, 30, matrix=T(0.72 * s, -2.6, 1.35) @ Matrix.Rotation(math.pi / 2, 4, "X"))
        for y in (-1.7, 1.0, 2.2):
            m = T(1.0 * s, y, 0.52) @ Matrix.Rotation(math.pi / 2 * s, 4, "Y")
            lathe([(0.0, -0.05), (0.26, -0.05), (0.28, 0.06), (0.32, 0.12), (0.46, 0.15), (0.52, 0.1), (0.53, 0.0), (0.52, -0.1), (0.46, -0.15), (0.0, -0.15)], rb, 40, matrix=m)
            lathe([(0, 0.12), (0.07, 0.12), (0.09, 0.05), (0.25, 0.03), (0.28, 0.08), (0.3, 0.08)], gr, 30, matrix=m)
            for k in range(8):
                ball(0.018, st, m @ Matrix.Rotation(math.tau * k / 8, 4, "Z") @ T(0.16, 0, 0.05))
            for k in range(26):
                box((0.05, 0.03, 0.32), rb, 0.008, m @ Matrix.Rotation(math.tau * k / 26, 4, "Z") @ T(0.52, 0, 0) @ Matrix.Rotation(0.4 if k % 2 else -0.4, 4, "X"))
        box((0.3, 1.5, 0.08), gr, 0.03, T(1.02 * s, -1.7, 1.12))
    box((2.2, 0.14, 0.3), dk, 0.04, T(0, -2.72, 0.85))
    for k in range(7):
        box((0.06, 0.05, 0.42), st, 0.01, T((k - 3) * 0.14, -2.62, 1.36))
    m = T(0, 1.5, 1.9) @ Matrix.Rotation(-0.42, 4, "X")
    box((1.9, 2.9, 0.12), dk, 0.03, m @ T(0, 0, -0.36))
    for i in range(4):
        for j in range(2):
            q = m @ T((i - 1.5) * 0.46, 0, -0.08 + 0.44 * j) @ Matrix.Rotation(math.pi / 2, 4, "X")
            lathe([(0.16, -1.4), (0.2, -1.4), (0.2, 1.35), (0.215, 1.35), (0.215, 1.42), (0.16, 1.42), (0.16, 1.2)], gr, 26, matrix=q)
            lathe([(0, 1.62), (0.05, 1.55), (0.11, 1.36), (0.13, 1.18), (0.13, 0.9)], red, 22, matrix=q)
    for s in (1, -1):
        tube([(0.7 * s, 0.9, 0.95), (0.7 * s, 1.0, 1.5), (0.7 * s, 1.15, 1.75)], [0.07, 0.055, 0.045], st, 12)
    plate(star(5, 0.32, 0.135), 0.03, mat("LimeStar", (0.3, 0.8, 0.05), 0.3, 0.4, LIME, 0.4), 0.004, T(0, -2.61, 1.62) @ Matrix.Rotation(-0.0, 4, "X") @ Matrix.Scale(0.45, 4))
    for i in range(9):
        for s in (1, -1):
            bolt(0.98 * s, 1.0 + 0.08 * i, -2.6 if i < 4 else -2.6, 0.012, st)
    glass, oil = mat("TruckGlass", (0.02, 0.03, 0.03), 0.2, 0.08, kind="glass"), mat("CanM", (0.12, 0.13, 0.05), 0.4, 0.5, kind="paint")
    for s in (1, -1):
        tube([(0.80 * s, -1.80, 1.75), (1.16 * s, -1.98, 1.78), (1.16 * s, -1.98, 2.12)], [0.016] * 3, dk, 8)       # mirrors
        box((0.05, 0.16, 0.34), dk, 0.02, T(1.17 * s, -2.02, 2.02))
        box((0.012, 0.13, 0.30), glass, 0.004, T(1.17 * s, -2.02 + 0.09, 2.02) @ Matrix.Rotation(0.0, 4, "Z"))
        tube([(0.18 * s, -1.86, 1.96), (0.42 * s, -1.875, 2.12), (0.62 * s, -1.87, 2.24)], [0.011, 0.009, 0.007], dk, 6)       # wipers
        ring(0.075, 0.022, st, T(0.62 * s, -2.86, 0.86) @ Matrix.Rotation(math.pi / 2, 4, "X"), steps=24, sides=8)       # tow rings
        box((0.10, 0.10, 0.10), dk, 0.01, T(0.62 * s, -2.80, 0.86))
        tube([(0.93 * s, -0.70, 1.2), (0.96 * s, -0.68, 2.1), (0.96 * s, -0.66, 2.95), (0.98 * s, -0.55, 3.05)], [0.055, 0.055, 0.055, 0.05], st, 16)       # exhausts
        for k in range(9):
            box((0.13, 0.13, 0.014), dk, 0.003, T(0.96 * s, -0.67, 1.75 + 0.07 * k))
        for k in range(3):                                                                # cans on the running boards
            box((0.17, 0.30, 0.40), oil, 0.035, T(1.03 * s, -0.42 + 0.36 * k, 1.36))
            tube([(1.03 * s, -0.50 + 0.36 * k, 1.57), (1.03 * s, -0.42 + 0.36 * k, 1.61), (1.03 * s, -0.34 + 0.36 * k, 1.57)], [0.012] * 3, dk, 6)
        box((0.02, 1.15, 0.03), dk, 0.004, T(1.055 * s, -1.75, 1.52))
        for y in (-0.95, 1.6):                                                            # mudguards' flaps
            box((0.42, 0.03, 0.42), rb, 0.006, T(1.0 * s, y - 0.12, 0.62))
        for k in range(12):
            ball(0.013, st, T(1.052 * s, -2.5 + 0.13 * k, 1.62))
    for k in range(5):                                                                    # lamps on the roof
        m2 = T((k - 2) * 0.30, -1.72, 2.76) @ Matrix.Rotation(math.pi / 2, 4, "X")
        lathe([(0.085, -0.05), (0.10, 0.0), (0.10, 0.05), (0.085, 0.055)], dk, 24, matrix=m2)
        lathe([(0, 0.05), (0.085, 0.042)], lamp, 24, matrix=m2)
    box((1.55, 0.05, 0.05), dk, 0.01, T(0, -1.70, 2.65))
    lathe([(0.0, -0.32), (0.12, -0.32), (0.12, -0.28), (0.075, -0.27), (0.075, 0.27), (0.12, 0.28), (0.12, 0.32), (0, 0.32)], st, 24, matrix=T(0, -2.80, 0.98) @ Matrix.Rotation(math.pi / 2, 4, "Y"))       # the winch
    for k in range(9):
        ring(0.082, 0.010, dk, T((k - 4) * 0.055, -2.80, 0.98) @ Matrix.Rotation(math.pi / 2, 4, "Z"), steps=20, sides=6)
    for k in range(16):                                                                   # its hood's slats and hatch
        box((0.30, 0.025, 0.018), dk, 0.004, T(0.45 * (1 if k % 2 else -1), -2.35 + 0.06 * (k // 2), 1.735))
    box((0.78, 0.80, 0.03), gr, 0.012, T(0, -2.14, 1.73))
    for x, h in ((0.72, 1.35), (-0.78, 0.95)):                                            # aerials
        tube([(x, -0.95, 2.62), (x, -0.93, 2.62 + h * 0.6), (x * 1.06, -0.86, 2.62 + h)], [0.012, 0.007, 0.003], dk, 6)
    p.put([o for o in bpy.data.objects if o not in before])
    return p


@who
def ds1():
    """The warship: a wedge of armour laid plate by plate, a trench down each flank, a hangar in its belly."""
    import bmesh as _b
    p = Thing()
    hull = mat("HullPaint", (0.17, 0.18, 0.245), 0.7, 0.4, kind="paint")
    pale = mat("HullPale", (0.30, 0.31, 0.38), 0.6, 0.42, kind="paint")
    mark = mat("HullMark", (0.20, 0.09, 0.42), 0.4, 0.4, kind="paint")
    dk = mat("HullDark", (0.04, 0.04, 0.055), 0.85, 0.45, kind="metal")
    st = mat("HullSteel", (0.34, 0.35, 0.40), 0.95, 0.32, kind="metal")
    gl, en = mat("ShipGlow", (0.45, 0.3, 1.0), 0, 0.3, STAR, 1.5), mat("EngineGlow", (0.5, 0.5, 1.0), 0, 0.3, (0.45, 0.45, 1.0), 1.6)
    T = lambda x, y, z: Matrix.Translation((x, y, z))                             # noqa: E731
    R = lambda a, ax: Matrix.Rotation(a, 4, ax)                                   # noqa: E731
    before = set(bpy.data.objects)
    rng = random.Random(4)

    def solid(low, high, m, bevel=0.006):
        bm = _b.new()
        a, b = [bm.verts.new(v) for v in low], [bm.verts.new(v) for v in high]
        bm.faces.new(a[::-1])
        bm.faces.new(b)
        for i in range(len(a)):
            j = (i + 1) % len(a)
            bm.faces.new((a[i], a[j], b[j], b[i]))
        return add(bm, m, bevel=bevel)

    def ring(pts, z, k):
        cy = sum(y for _, y in pts) / len(pts)
        return [Vector((x * k, cy + (y - cy) * k, z)) for x, y in pts]

    def armour(a, b, c, d, nu, nv, tint=(hull, hull, hull, pale, dk), rise=(0.006, 0.022), skip=0.07):
        """Plates over the four-cornered face a b c d (a-b along it), some of them two or three long, no two level."""
        n = (b - a).cross(d - a)
        if n.length < 1e-6:
            n = (c - b).cross(d - b)
        n.normalize()
        at = lambda u, v: (a.lerp(b, u)).lerp(d.lerp(c, u), v)                    # noqa: E731
        for j in range(nv):
            i = 0
            while i < nu:
                w = min(rng.choice((1, 1, 2, 3)), nu - i)
                u0, u1, v0, v1 = i / nu, (i + w) / nu, j / nv, (j + 1) / nv
                i += w
                if rng.random() < skip:
                    continue
                q = [at(u0, v0), at(u1, v0), at(u1, v1), at(u0, v1)]
                mid = sum(q, Vector()) / 4
                big = min((q[1] - q[0]).length, (q[3] - q[0]).length)
                if big < 0.02:
                    continue
                k = 1.0 - min(0.4, 0.011 / big)
                q = [mid + (v - mid) * k for v in q]
                h = rng.uniform(*rise)
                m = rng.choice(tint)
                solid(q, [mid + (v - mid) * (1.0 - min(0.3, 0.008 / big)) + n * h for v in q], m, 0.003)
                for _ in range(rng.choice((0, 0, 1, 1, 2, 3))):                   # what's bolted on it
                    s, t = rng.uniform(0.18, 0.82), rng.uniform(0.2, 0.8)
                    o = (q[0].lerp(q[1], s)).lerp(q[3].lerp(q[2], s), t) + n * h
                    x = (q[1] - q[0]).normalized()
                    f = Matrix((x, n.cross(x), n)).transposed().to_4x4()
                    f.translation = o
                    kind = rng.random()
                    if kind < 0.45:
                        box((rng.uniform(0.02, 0.09), rng.uniform(0.015, 0.05), rng.uniform(0.01, 0.035)), rng.choice((dk, st, hull)), 0.002, f)
                    elif kind < 0.62:
                        for g in range(4):                                        # a vent
                            box((0.05, 0.005, 0.010), dk, 0.0, f @ T(0, -0.018 + g * 0.012, 0.004))
                    elif kind < 0.78:
                        lathe([(0.018, 0), (0.018, 0.008), (0.012, 0.012), (0, 0.012)], st, 12, matrix=f)
                    elif kind < 0.9:
                        ln = min(0.12, big * 0.7)
                        tube([(-ln / 2, 0, 0.0), (-ln / 2, 0, 0.012), (ln / 2, 0, 0.012), (ln / 2, 0, 0.0)], [0.005] * 4, st, 6, smooth=False, matrix=f)

    half = [(0, -3.2), (0.28, -2.4), (0.6, -0.4), (1.05, 1.1), (0.9, 1.9), (0.5, 2.1)]
    wedge = half + [(-x, y) for x, y in half[:0:-1]]
    wide = lambda y: ramp(y, [(q[1], q[0]) for q in half])                        # noqa: E731
    brim, deck, belly = ring(wedge, 0.05, 1.0), ring(wedge, 0.28, 0.75), ring(wedge, -0.32, 0.62)
    under = ring(wedge, -0.05, 1.0)
    solid(brim, deck, dk)
    solid(belly, under, dk)
    solid(ring(wedge, -0.052, 0.955), ring(wedge, 0.052, 0.955), dk, 0.0)
    n = len(wedge)
    for i in range(n):
        j = (i + 1) % n
        ln = (brim[j] - brim[i]).length
        nu = max(2, round(ln / 0.17))
        armour(brim[i], brim[j], deck[j], deck[i], nu, 3)
        armour(under[j], under[i], belly[i], belly[j], nu, 3, (hull, dk, dk, pale))
        way = (brim[j] - brim[i]).normalized()                                    # the trench round its edge: lights and works
        out = way.cross(Vector((0, 0, 1)))
        for k in range(int(ln / 0.055)):
            o = brim[i].lerp(brim[j], (k + 0.5) / int(ln / 0.055)) - out * 0.012
            f = Matrix((way, out, Vector((0, 0, 1)))).transposed().to_4x4()
            f.translation = Vector((o.x, o.y, 0.0))
            if rng.random() < 0.42:
                box((0.026, 0.02, 0.011), gl, 0.0, f @ T(0, 0, rng.choice((-0.022, 0.018))))
            else:
                box((rng.uniform(0.02, 0.05), rng.uniform(0.02, 0.05), rng.uniform(0.02, 0.07)), rng.choice((dk, st, hull)), 0.002, f)
        tube([under[i] + Vector((0, 0, 0.004)), under[j] + Vector((0, 0, 0.004))], [0.010, 0.010], st, 8)
        tube([brim[i] - Vector((0, 0, 0.004)), brim[j] - Vector((0, 0, 0.004))], [0.010, 0.010], st, 8)

    def floor(z, k, rows, up, tint):                                              # the flat of the deck, and of the belly
        ys = [ring(wedge, 0, k)[0].y + (ring(wedge, 0, k)[5].y - ring(wedge, 0, k)[0].y) * t / rows for t in range(rows + 1)]
        cy = sum(y for _, y in wedge) / n
        w = lambda y: wide(cy + (y - cy) / k) * k                                 # noqa: E731
        for y0, y1 in zip(ys, ys[1:]):
            for s in (1, -1):
                q = [Vector((0, y0, z)), Vector((w(y0) * s, y0, z)), Vector((w(y1) * s, y1, z)), Vector((0, y1, z))]
                if (s > 0) != up:
                    q = [q[1], q[0], q[3], q[2]]
                armour(*q, max(1, round(max(w(y0), w(y1)) / 0.15)), 1, tint)
    floor(0.28, 0.75, 20, True, (hull, hull, pale, dk))
    floor(-0.32, 0.62, 16, False, (hull, dk, dk))

    # The upper works: two terraces and the bridge
    for k, y, z, h, sh in ((0.55, 0.62, 0.285, 0.13, 0.86), (0.40, 0.95, 0.41, 0.13, 0.84)):
        a = [Vector((x * k, v * k + y, z)) for x, v in wedge]
        b = [Vector((v.x * sh, y + (v.y - y) * sh, z + h)) for v in a]
        solid(a, b, dk)
        for i in range(n):
            j = (i + 1) % n
            armour(a[i], a[j], b[j], b[i], max(2, round((a[j] - a[i]).length / 0.13)), 1 if k > 0.5 else 2, (hull, pale, hull, dk), (0.004, 0.014))
        for i in range(int(26 * k)):
            for s in (1, -1):
                v = rng.uniform(-2.2, 1.3)
                box((rng.uniform(0.03, 0.10), rng.uniform(0.05, 0.16), rng.uniform(0.02, 0.05)), rng.choice((hull, dk, st, pale)), 0.004,
                    T(s * rng.uniform(0.1, 0.85) * wide(v) * k * sh, v * k * sh + y, z + h + 0.012))
    foot = [(0.20, 0.72), (0.24, 1.30), (0.16, 1.52), (-0.16, 1.52), (-0.24, 1.30), (-0.20, 0.72)]
    a, b = [Vector((x, y, 0.53)) for x, y in foot], [Vector((x * 0.72, 1.16 + (y - 1.16) * 0.66, 0.92)) for x, y in foot]
    solid(a, b, dk)
    for i in range(6):
        armour(a[i], a[(i + 1) % 6], b[(i + 1) % 6], b[i], 3, 4, (hull, pale, hull), (0.004, 0.014), 0.04)
    solid([Vector((x * 1.35, 1.10 + (y - 1.16) * 0.62, 0.90)) for x, y in foot], [Vector((x * 1.2, 1.12 + (y - 1.16) * 0.55, 1.02)) for x, y in foot], hull, 0.01)
    box((0.50, 0.03, 0.055), dk, 0.006, T(0, 0.830, 0.958))                       # its eye: one long lit slit under a brow
    box((0.45, 0.03, 0.026), gl, 0.0, T(0, 0.822, 0.958))
    box((0.54, 0.07, 0.018), pale, 0.004, T(0, 0.825, 0.995) @ R(0.2, "X"))
    for x in (-0.15, -0.05, 0.05, 0.15):
        box((0.008, 0.02, 0.05), dk, 0.0, T(x, 0.812, 0.958))
    for x, y, h in ((-0.17, 1.2, 0.34), (0.15, 1.26, 0.46), (0.04, 1.32, 0.24), (-0.06, 1.05, 0.16)):
        tube([(x, y, 1.0), (x, y, 1.0 + h * 0.5), (x, y + 0.01, 1.0 + h)], [0.009, 0.006, 0.002], st, 8, smooth=False)
        box((0.05, 0.004, 0.004), st, 0.0, T(x, y, 1.0 + h * 0.62))
        box((0.012, 0.012, 0.012), gl, 0.0, T(x, y + 0.01, 1.0 + h))
    d = T(0.02, 1.18, 1.06) @ R(-0.9, "X")
    lathe([(0.0, 0.0), (0.05, 0.012), (0.085, 0.045), (0.09, 0.05), (0.05, 0.018), (0.0, 0.006)], pale, 28, matrix=d)
    tube([(0, 0, 0), (0, 0, 0.07)], [0.004, 0.003], st, 6, matrix=d)

    # Guns: six turrets along the deck, one long pair under the bow
    def turret(m, k, barrels=2):
        lathe([(0.115 * k, -0.02), (0.118 * k, 0.012 * k), (0.10 * k, 0.018 * k)], dk, 28, matrix=m)
        a = [Vector(v) * k for v in ((-0.07, -0.10, 0.015), (0.07, -0.10, 0.015), (0.095, 0.02, 0.015), (0.06, 0.10, 0.015), (-0.06, 0.10, 0.015), (-0.095, 0.02, 0.015))]
        b = [Vector((v.x * 0.74, v.y * 0.70, 0.085 * k)) for v in a]
        solid([m @ v for v in a], [m @ v for v in b], hull, 0.005 * k)
        box((0.05 * k, 0.07 * k, 0.014 * k), pale, 0.003, m @ T(0, 0.01 * k, 0.088 * k))
        lathe([(0.014 * k, 0), (0.014 * k, 0.02 * k), (0, 0.024 * k)], gl, 12, matrix=m @ T(0.035 * k, -0.045 * k, 0.083 * k))
        for x in ([-0.034, 0.034] if barrels == 2 else [0.0]):
            e = m @ T(x * k, -0.085 * k, 0.05 * k) @ R(math.pi / 2 - 0.07, "X")
            lathe([(0.022 * k, 0), (0.022 * k, 0.05 * k), (0.014 * k, 0.06 * k), (0.013 * k, 0.26 * k), (0.019 * k, 0.262 * k), (0.019 * k, 0.32 * k), (0.011 * k, 0.322 * k), (0.009 * k, 0.29 * k), (0, 0.29 * k)], dk, 16, matrix=e)
            for g in range(3):
                lathe([(0.013 * k, 0), (0.0175 * k, 0.002 * k), (0.0175 * k, 0.008 * k), (0.013 * k, 0.010 * k)], st, 14, matrix=e @ T(0, 0, (0.10 + g * 0.035) * k))
    for s in (1, -1):
        for y, x in ((-1.45, 0.17), (-0.75, 0.30), (0.05, 0.47), (0.85, 0.66)):
            turret(T(x * s, y, 0.30) @ R(-0.16 * s, "Z"), 0.95 + 0.12 * (y > 0))
        turret(T(0.23 * s, -0.55, -0.335) @ R(math.pi, "Y"), 1.0)
        e = T(0.09 * s, -1.70, -0.30) @ R(math.pi / 2, "X")                       # the long guns
        lathe([(0.035, -0.5), (0.045, -0.45), (0.045, 0.0), (0.028, 0.02), (0.026, 0.75), (0.036, 0.76), (0.036, 0.92), (0.020, 0.925), (0.016, 0.86), (0, 0.86)], dk, 20, matrix=e)
        for g in range(9):
            lathe([(0.026, 0), (0.034, 0.004), (0.034, 0.018), (0.026, 0.022)], st, 18, matrix=e @ T(0, 0, 0.08 + g * 0.07))
        lathe([(0.0, 0.862), (0.015, 0.861)], gl, 14, matrix=e)

    # The belly: a lit hangar between two keels, landing lamps
    box((0.30, 0.95, 0.03), dk, 0.0, T(0, 0.55, -0.335))
    box((0.24, 0.86, 0.01), gl, 0.0, T(0, 0.55, -0.352))
    for i in range(10):
        box((0.27, 0.022, 0.035), hull, 0.003, T(0, 0.14 + i * 0.091, -0.362))
    for s in (1, -1):
        a = [Vector((s * (0.17 + x), y, z)) for x, y, z in ((0, -1.1, -0.32), (0.07, -0.9, -0.32), (0.07, 1.35, -0.32), (0, 1.5, -0.32))]
        b = [Vector((v.x + s * 0.004, 0.2 + (v.y - 0.2) * 0.9, -0.43)) for v in a]
        solid(b, a, hull)
        armour(*([a[1], a[2], b[2], b[1]] if s < 0 else [a[2], a[1], b[1], b[2]]), 14, 1, (hull, pale, dk), (0.004, 0.012))
        for i in range(9):
            lathe([(0.013, 0), (0.013, 0.008), (0, 0.010)], gl, 12, matrix=T(s * 0.21, -0.78 + i * 0.24, -0.43) @ R(math.pi, "X"))
        for x in (0.30, 0.36):
            tube([(s * x, -0.3, -0.33), (s * x, 0.0, -0.355), (s * x, 0.9, -0.355), (s * (x - 0.04), 1.25, -0.33)], [0.012] * 4, st, 8)
        for i in range(5):
            box((0.10, 0.02, 0.03), dk, 0.003, T(s * 0.33, 0.0 + i * 0.22, -0.352))

    # The engines, their cowls and vanes
    for x in (-0.60, 0, 0.60):
        r = 0.20 if x else 0.26
        m = T(x, 1.98, -0.02) @ R(-math.pi / 2, "X")
        lathe([(r * 1.02, -0.22), (r * 1.18, -0.05), (r * 1.18, 0.06), (r * 1.10, 0.07), (r * 1.10, 0.11), (r * 1.16, 0.12), (r * 1.06, 0.30), (r * 0.94, 0.31), (r * 0.80, 0.12), (r * 0.80, 0.05)], dk, 40, matrix=m)
        lathe([(r * 1.105, 0.075), (r * 1.115, 0.09), (r * 1.105, 0.105)], en, 40, matrix=m)
        lathe([(0, 0.07), (r * 0.80, 0.05)], en, 30, matrix=m)
        lathe([(0, 0.20), (r * 0.10, 0.17), (r * 0.22, 0.06)], st, 24, matrix=m)
        for i in range(18):
            q = m @ R(math.tau * i / 18, "Z")
            box((0.008, r * 0.56, 0.05), st, 0.0, q @ T(0, r * 0.50, 0.12) @ R(0.35, "Y"))
            box((0.03, 0.014, 0.17), hull if i % 3 else pale, 0.003, q @ T(0, r * 1.13, 0.20) @ R(0.10, "X"))

    # Wings, and its number
    for s in (1, -1):
        a = [(0.86, 0.92), (1.72, 1.34), (1.80, 1.62), (0.84, 1.66)]
        lo, hi = [Vector((x * s, y, -0.028)) for x, y in a], [Vector((x * s, y, 0.028)) for x, y in a]
        solid(lo, hi, dk) if s > 0 else solid(hi, lo, dk)
        for z, q in ((0.028, hi), (-0.028, lo)):
            c = q if (s > 0) == (z > 0) else [q[1], q[0], q[3], q[2]]
            armour(c[0], c[1], c[2], c[3], 6, 4, (hull, hull, pale, mark), (0.003, 0.009), 0.03)
        lathe([(0, -0.20), (0.02, -0.16), (0.035, 0), (0.03, 0.22), (0, 0.26)], hull, 20, matrix=T(1.78 * s, 1.44, 0) @ R(-math.pi / 2, "X"))
        lathe([(0, 0), (0.020, 0.01), (0.012, 0.03), (0, 0.035)], gl, 16, matrix=T(1.78 * s, 1.27, 0) @ R(math.pi / 2, "X"))
        c = bpy.data.curves.new("number", "FONT")
        c.body, c.size, c.extrude, c.align_x, c.align_y = "DS-001", 0.17, 0.004, "CENTER", "CENTER"
        t = bpy.data.objects.new("number", c)
        me = bpy.data.meshes.new_from_object(t)
        bpy.data.objects.remove(t)
        bm = _b.new()
        bm.from_mesh(me)
        i, j = (2, 3) if s > 0 else (n - 3, n - 2)
        u, v = (brim[j] - brim[i]).normalized(), None
        mid = (brim[i] + brim[j] + deck[i] + deck[j]) / 4
        up = (deck[i] + deck[j] - brim[i] - brim[j]) / 2
        up = (up - u * up.dot(u)).normalized()
        nn = u.cross(up)
        if nn.z < 0:
            u, nn = -u, -nn
        f = Matrix((u, up, nn)).transposed().to_4x4()
        f.translation = mid + nn * 0.026
        add(bm, mat("HullNumber", (0.75, 0.74, 0.82), 0.1, 0.5, kind="paint"), matrix=f)
    p.put([o for o in bpy.data.objects if o not in before])
    return p
