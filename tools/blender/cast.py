# People who move: somebody made from the crowd's body, dressed, with joints, who walks, spars or sees to something. render_rooms.py
# "clips" films them in a room, frame by frame, twelve a second (drawn on twos, as a cartoon's are).
# A pose is how far each joint is turned, in degrees; what's on the ground stays where it's put: the body's carried forward by the foot it stands on.
# Metres, feet on the floor, facing -Y; L is the person's own left (+X).
import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

import cast_look as look
import film
from body import BASE

FPS = 12
# Where the joints are in each of the two bodies (their left; body.py Person._fit_joints found them), and where the arm leaves the ribs
JOINTS = ({"hips": (0, 0, 0.98), "spine": (0, 0, 1.10), "neck": (0, -0.01, 1.46), "arm": (0.185, 0.0, 1.345), "elbow": (0.242, 0.005, 1.134), "hand": (0.363, -0.052, 0.92),
           "knuckle": (0.424, -0.092, 0.822), "thigh": (0.092, -0.012, 0.925), "knee": (0.126, 0.0, 0.5), "foot": (0.173, 0.044, 0.083)},
          {"hips": (0, 0, 0.954), "spine": (0, 0, 1.07), "neck": (0, -0.01, 1.422), "arm": (0.156, 0.0, 1.325), "elbow": (0.228, 0.024, 1.089), "hand": (0.335, -0.019, 0.879),
           "knuckle": (0.40, -0.053, 0.793), "thigh": (0.087, -0.012, 0.90), "knee": (0.103, 0.004, 0.486), "foot": (0.122, 0.026, 0.081)})
RIBS = ((0.178, 1.18, 0.26), (0.145, 1.18, 0.30))
TAU = math.tau
BONES = ("hips", "chest", "head", "armL", "armR", "foreL", "foreR", "thighL", "thighR", "shinL", "shinR", "footL", "footR")
B = {k: i for i, k in enumerate(BONES)}
SKIN = ("6a4a3c", "8c6852", "4c3228", "7a5644", "b08468", "a87858")
HAIR = ("100c0c", "1a120e", "38241a", "4a1a2a", "5c5458")


def ease(x, a, b):
    t = np.clip((np.asarray(x, np.float64) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def line(t, pts, round_=1.0):
    """A smooth line through (when, how much), going round and round."""
    t %= round_
    n = len(pts)
    for i in range(n - 1):
        if pts[i][0] <= t <= pts[i + 1][0]:
            p0, p1, p2, p3 = pts[i - 1] if i else (pts[-2][0] - round_, pts[-2][1]), pts[i], pts[i + 1], pts[i + 2] if i + 2 < n else (pts[1][0] + round_, pts[1][1])
            w = (t - p1[0]) / (p2[0] - p1[0])
            m1, m2 = (p2[1] - p0[1]) / (p2[0] - p0[0]) * (p2[0] - p1[0]), (p3[1] - p1[1]) / (p3[0] - p1[0]) * (p2[0] - p1[0])
            return (2 * w ** 3 - 3 * w * w + 1) * p1[1] + (w ** 3 - 2 * w * w + w) * m1 + (3 * w * w - 2 * w ** 3) * p2[1] + (w ** 3 - w * w) * m2
    return pts[-1][1]


def cloth(name, tint, rough=0.86, sheen=0.2, weave=60.0, folds=0.0, pattern=None, second="d8c8b0", metal=0.0):
    """What they wear: its pattern goes with them (the sets' own materials stay where they are in the world). folds: how creased it is; pattern: "plaid",
    "tweed", "ribs", "denim" or "hair", in the second colour."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    s = film.Nodes(m.node_tree)
    s.n.clear()
    at = s.new("Attribute", attribute_name="rest").outputs["Vector"]
    b = s.new("BsdfPrincipled")
    x, y, z = s.split(at)[:3]
    height = s.add(s.noise(at, 9.0, 4), s.mul(s.noise(at, weave, 2), 0.12))
    shade = s.add(0.70, s.mul(s.noise(at, 5.0, 5), 0.6))
    col = film.lin(tint)
    if folds:                                                                  # (creases run across a sleeve and a trouser leg, more of them where it bends)
        crease = s.noise(s.vec("MULTIPLY", at, (5.0, 5.0, 19.0)), 1.0, 3, 0.55, 0.6)
        height = s.add(height, s.mul(crease, 2.4 * folds))
        shade = s.mul(shade, s.step(crease, 0.30, 0.56, 1 - 0.30 * folds, 1.06))
        point = s.new("NewGeometry").outputs["Pointiness"]                      # (dark down in a fold, worn light along the top of it)
        shade = s.mul(shade, s.mul(s.step(point, 0.40, 0.495, 0.42, 1.0), s.step(point, 0.505, 0.60, 1.0, 1.35)))
    if pattern == "plaid":
        for v, n in ((s.add(x, s.mul(y, 0.7)), 0.078), (z, 0.088)):
            w = s.math("PINGPONG", v, n / 2)
            col = s.mix(s.add(s.step(w, n * 0.27, n * 0.31, 0.0, 0.45), s.step(w, n * 0.055, n * 0.03, 0.0, 0.5)), col, film.lin(second))
    elif pattern == "tweed":
        col = s.mix(s.step(s.noise(at, 130.0, 2), 0.50, 0.62), col, film.lin(second))
    elif pattern == "denim":
        col = s.mix(s.mul(s.step(s.noise(at, 5.0, 4), 0.40, 0.72), 0.30), col, film.lin(second))
        height = s.add(height, s.mul(s.math("PINGPONG", s.add(x, z), 0.004), 14.0))
    elif pattern == "ribs":
        height = s.add(height, s.mul(s.math("PINGPONG", s.math("ARCTAN2", y, x), 0.05), 40.0))
    elif pattern == "hair":
        lock = s.noise(s.vec("MULTIPLY", at, (46.0, 46.0, 7.0)), 1.0, 3)
        height, shade = s.mul(lock, 2.6), s.step(lock, 0.30, 0.72, 0.55, 1.9)
    s.put(b.inputs["Base Color"], s.vec("SCALE", col, shade))
    s.put(b.inputs["Roughness"], rough)
    s.put(b.inputs["Metallic"], metal)
    b.inputs["Sheen Weight"].default_value = sheen
    u = s.new("Bump")
    u.inputs["Strength"].default_value, u.inputs["Distance"].default_value = 0.5, 0.012
    s.put(u.inputs["Height"], height)
    s.put(b.inputs["Normal"], u.outputs[0])
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])
    return m


def bare_body(sex):
    """The body everybody's made on: 0 a man's, 1 a woman's."""
    with bpy.data.libraries.load(BASE, link=False) as (src, dst):
        dst.objects = [("male", "female")[sex]]
    o = dst.objects[0]
    bpy.context.collection.objects.link(o)
    for m in list(o.modifiers):
        o.modifiers.remove(m)
    me = o.data.copy()
    bpy.data.objects.remove(o)
    return me


class Actor:
    """wear: what they have on: top, legs, skin, hair, shoes (colours), hem (how low the jacket hangs, None: none; under 0.75 it's a coat, with lapels, a belt
    and buttons, else a jacket with a zip), shirt (its colour, where the coat's open), pattern (cloth's) and its second colour, hat ("hood", "cap", "beanie",
    "brim", "pumpkin", "witch", "helmet", "turban", None), cut (their hair: "bob", "bun", None: short), scarf, apron (colours), carry ("umbrella", "box",
    "gloves", "tray", None) and its colour (tint), hold: what's in their hands ({"R": "phone", "L": ...}: HELD, below), sex, tall, bare (a boxer: shorts and
    gloves). And (cast_look.py; what isn't said is picked by their number): cut also any of CUTS, beard (BEARDS, None), kicks ("trainers", "boots", "shoes"),
    glasses ("clear", "dark"), eyes; sleeve: their colour, if it isn't the jacket's; quilted: a padded jacket; phones (over the ears), pack (a rucksack),
    mitts (gloves): colours; hooded: a hood lying on the shoulders; jeans."""

    def __init__(self, seed=1, **wear):
        r = self.r = random.Random(seed)
        self.wear = w = {"top": "2c2a32", "legs": "1a1c28", "skin": r.choice(SKIN), "hair": r.choice(HAIR), "shoes": "0c0c10", "hem": 0.84, "hat": None, "carry": None, "tint": "a02830",
                         "sex": 0, "tall": 1.0, "bare": False, "shirt": "c8bca8", "pattern": None, "second": "d8c8b0", "cut": None, "scarf": None, "apron": None, "hold": {}, **wear}
        if w["bare"]:                                                          # (the boxers are men)
            w["sex"] = 0
        look.choose(w, seed, wear)
        self.co, self.we, self.fa, self.ma, self.sm, self.pa = [], [], [], [], [], []
        self.n = 0
        self.mats, self.soles = [], []
        self.j = JOINTS[w["sex"]]
        self.seed = seed
        self._body(bare_body(w["sex"]), w)
        self._wear(w)
        me = bpy.data.meshes.new("Actor")
        co = np.concatenate(self.co)
        me.from_pydata([tuple(c) for c in co], [], self.fa)
        me.polygons.foreach_set("material_index", self.ma)
        me.polygons.foreach_set("use_smooth", self.sm)
        for m in self.mats:
            me.materials.append(m)
        rest = me.attributes.new("rest", "FLOAT_VECTOR", "POINT")
        rest.data.foreach_set("vector", co.astype(np.float32).ravel())
        me.attributes.new("paint", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.concatenate(self.pa).ravel())
        me.update()
        self.o = bpy.data.objects.new("Actor", me)
        bpy.context.collection.objects.link(self.o)
        self.o.pass_index = 7
        self.rest, self.weights = np.concatenate([co, np.ones((len(co), 1))], 1), np.concatenate(self.we)
        self.weights /= self.weights.sum(1, keepdims=True)
        self.soles = np.array(self.soles)

    # ── What they're made of ─────────────────────────────────────────────────

    def _mat(self, m):
        self.mats.append(m)
        return len(self.mats) - 1

    def _add(self, co, weights, faces, mat, smooth=True, paint=None):
        """weights: a bone's name, or a row for each corner. paint: what's painted on each (cast_look.py face_paint)."""
        co = np.asarray(co, np.float64)
        if isinstance(weights, str):
            w = np.zeros((len(co), len(BONES)))
            w[:, B[weights]] = 1.0
        else:
            w = weights
        self.co.append(co)
        self.we.append(w)
        self.pa.append(np.zeros((len(co), 4), np.float32) if paint is None else paint)
        self.fa += [tuple(i + self.n for i in f) for f in faces]
        self.ma += [mat] * len(faces) if isinstance(mat, int) else mat
        self.sm += [smooth] * len(faces)
        self.n += len(co)

    def _body(self, me, w):
        b = bmesh.new()
        b.from_mesh(me)
        b.normal_update()
        b.verts.ensure_lookup_table()
        c = np.array([v.co for v in b.verts])
        nr = np.array([v.normal for v in b.verts])
        x, y, z = c.T
        side = np.where(x > 0, 1.0, -1.0)
        crown = self.crown = z.max()
        bare = c.copy()
        polys = [tuple(v.index for v in f.verts) for f in b.faces]
        lies, under, slope = RIBS[w["sex"]]
        thr = lies + np.maximum(0.0, under - z) * slope
        soft = 0.012 + 0.035 * ease(z, under, under + 0.12)                    # (clean under the arm, or it'd pull a wing up with it; soft over the shoulder)
        arm = ease((x * side - thr) / soft, -1.0, 1.0) * (z > 0.62) * ease(z, 1.46, 1.41)
        el, ha, sh, kn = (np.array(self.j[k]) for k in ("elbow", "hand", "arm", "knuckle"))
        flip = np.stack([side, np.ones_like(x), np.ones_like(x)], 1)
        q = c * flip
        way = (ha - el) / np.linalg.norm(ha - el) + (el - sh) / np.linalg.norm(el - sh)
        fore = ease((q - el) @ (way / np.linalg.norm(way)), -0.05, 0.05)
        hand = (q - el) @ ((ha - el) / np.linalg.norm(ha - el)) > np.linalg.norm(ha - el) - 0.02
        # (the fingers curled, as an empty hand's are)
        d = (kn - ha) / np.linalg.norm(kn - ha)
        past = np.where(arm > 0.5, (q - kn) @ d, -1.0)
        palm = np.array((-1.0, 0.15, 0.0)) - d * np.dot((-1.0, 0.15, 0.0), d)
        palm /= np.linalg.norm(palm)
        a = np.clip(past / 0.055, 0, 1.45)                                      # (bent round, as thick as they were; straight on from where the bend ends)
        on = past > 0
        rel = q - kn - past[:, None] * d
        deep = rel @ palm
        rest = np.maximum(0.0, past - 0.055 * 1.45)
        ca, sa = np.cos(a), np.sin(a)
        ways, in_ = d[None] * ca[:, None] + palm[None] * sa[:, None], palm[None] * ca[:, None] - d[None] * sa[:, None]
        q[on] = (kn + d[None] * (0.055 * sa)[:, None] + palm[None] * (0.055 * (1 - ca))[:, None] + ways * rest[:, None] + (rel - deep[:, None] * palm) + in_ * deep[:, None])[on]
        c = q * flip
        W_ = np.zeros((len(c), len(BONES)))
        for k, e in (("L", 1), ("R", -1)):
            on = side == e
            W_[:, B["arm" + k]] = arm * (1 - fore) * on
            W_[:, B["fore" + k]] = arm * fore * on
        left = ease(x, -0.03, 0.03)
        rest_ = 1 - arm
        leg = ease(z, 0.99, 0.80)
        shin = ease(z, 0.565, 0.435)
        foot = ease(z, 0.135, 0.065)
        for k, l in (("L", left), ("R", 1 - left)):
            W_[:, B["thigh" + k]] = rest_ * leg * (1 - shin) * l
            W_[:, B["shin" + k]] = rest_ * leg * shin * (1 - foot) * l
            W_[:, B["foot" + k]] = rest_ * leg * shin * foot * l
        head = ease(z, 1.44, 1.52)
        chest = ease(z, 1.02, 1.22) * (1 - head)
        W_[:, B["head"]] = rest_ * (1 - leg) * head
        W_[:, B["chest"]] = rest_ * (1 - leg) * chest
        W_[:, B["hips"]] = rest_ * (1 - leg) * (1 - head - chest)
        # What each part of them is of, and how thick the cloth is there
        is_arm = arm > 0.5
        hair = look.on_head(bare, w["sex"]) & ~is_arm & (w["cut"] != "bald")
        long_ = 0.72 if w["bare"] else 0.09
        quilted = w.get("quilted", False)
        belt = 1.00 if w["bare"] else 0.90
        part = np.where(((z > (1.408 if w["sex"] else 1.44)) & ~is_arm) | (is_arm & hand), 0, np.where((z > belt) | is_arm, 1, np.where(z < 0.09, 3, np.where(z < long_, 0, 2))))
        part = np.where(hair, 4, part)
        if w["bare"]:
            part = np.where(part == 1, 0, part)
        sd = self.r.random() * 60
        puff = np.zeros(len(c))
        falls = np.zeros(len(c)) if w["bare"] else look.limb_folds(bare, self.j, is_arm, side, sd % 7, quilted)
        on = part == 1
        puff[on] = (0.024 * (1 + 0.6 * look.lumps(c * 7, sd)) + np.where(~is_arm & (z < 1.02), 0.026 * np.maximum(0.0, 1 - (z - 0.9) / 0.12), 0.0) + falls)[on]
        on = part == 2
        puff[on] = ((0.030 if w["bare"] else 0.018) * (1 + 0.6 * look.lumps(c * 8, sd + 2)) + falls)[on]
        on = part == 4
        puff[on] = (0.050 + 0.012 * look.lumps(c * 20, sd) * 0.6 + 0.007 * look.lumps(c * 62, sd + 1) if w["cut"] == "afro" and not w["hat"] else 0.003 + 0.0012 * look.lumps(c * 90, sd))[on]
        if w["cut"] == "afro" and not w["hat"]:                                  # (rounder than the skull, and less of it low down)
            puff *= np.where(on, look.ease(z + look.DROP[w["sex"]], 1.53, 1.62) * 0.8 + 0.2, 1.0)
        if w.get("mitts"):
            puff[(part == 0) & is_arm] = 0.004
        c = c + nr * puff[:, None]
        gone = (z < 0.10) if not w["bare"] else (z < 0.16)                      # (a shoe goes there)
        if w["hem"] is not None and not w["bare"]:                              # (nobody sees what's under the jacket, and it'd come through)
            gone = gone | ((arm < 0.35) & (z > w["hem"] + 0.12) & (z < 1.31)) | ((arm < 0.2) & (part == 1) & (z > 1.28) & (y < -0.01) & (np.abs(x) < 0.115))
            c = c - np.stack([side, np.zeros_like(x), np.zeros_like(x)], 1) * (0.030 * (1 - arm) * (arm > 0.02) * ease(z, 1.40, 1.33))[:, None]      # (a sleeve goes into it cleanly)
        if w["carry"] == "gloves":
            gone = gone | (is_arm & hand)
        m = [self._mat(look.skin("skin", w["skin"], w["hair"], "a02838" if w["sex"] and self.seed % 3 == 0 else "8c3c3c")), self._mat(cloth("top", w["top"], folds=1.0, pattern=w["pattern"], second=w["second"])),
             self._mat(cloth("legs", w["legs"], *((0.42, 0.5) if w["bare"] else ()), folds=0.6 if w["bare"] else 1.0, **({"pattern": "denim", "second": w.get("faded", "8498b0")} if w.get("jeans") else {}))),
             self._mat(cloth("shoes", w["shoes"], 0.45, 0.0)), self._mat(cloth("hair", w["hair"], 0.6, 0.0, pattern="hair"))]
        self.m = dict(zip(("skin", "top", "legs", "shoes", "hair"), m))
        if w["hem"] is not None and w["hem"] < 0.75 and not w["bare"]:          # (nor are the legs under a coat: they'd come through it as they step)
            gone = gone | ((z > w["hem"] + 0.15) & (z < 0.92) & ~is_arm)
        skull = c[z > crown - 0.09]
        self.skull = ((skull[:, 1].min() + skull[:, 1].max()) / 2, (skull[:, 0].max() - skull[:, 0].min()) / 2, (skull[:, 1].max() - skull[:, 1].min()) / 2)
        stay = [f for f in b.faces if not all(gone[v.index] for v in f.verts)]
        parts = {**dict(enumerate(m)), 5: self._mat(cloth("sleeve", w["sleeve"], folds=1.0)) if w.get("sleeve") else m[1], 6: self._mat(cloth("mitts", w["mitts"], 0.7, 0.1)) if w.get("mitts") else m[0]}
        part = np.where((part == 1) & is_arm, 5, np.where((part == 0) & is_arm, 6, part))
        rank = {0: 0, 6: 0, 1: 1, 5: 1, 2: 2, 3: 3, 4: 4}
        self._add(c, W_, [[v.index for v in f.verts] for f in stay], [parts[max((int(part[v.index]) for v in f.verts), key=rank.get)] for f in stay],
                  paint=look.face_paint(bare, w["sex"], w["beard"], bool(w["sex"]) and self.seed % 3 == 0))
        look.eyes(self, self.r)
        kicks = "boots" if w["bare"] else w["kicks"]                            # their shoes (cast_look.py shoe)
        pale = lambda h: sum(film.lin(h)) > 0.9                                 # noqa: E731
        under_ = {"trainers": "e8e4dc", "boots": "1c1814", "shoes": "14100e"}[kicks]
        shoes = {"upper": m[3], "sole": self._mat(cloth("sole", under_, 0.6, 0.0)), "tread": self._mat(cloth("tread", "14141a", 0.9, 0.0)),
                 "cap": self._mat(cloth("cap", "e0dcd4" if kicks == "trainers" and not pale(w["shoes"]) else w["shoes"], 0.35, 0.0)), "laces": self._mat(cloth("laces", "d8d0c4" if not pale(w["shoes"]) else "2c2c34", 0.8, 0.0))}
        for k, e in (("L", 1), ("R", -1)):
            look.shoe(self, bare[(z < 0.095) & (side == e)], k, kicks, self.r, shoes)
        trim = self._mat(cloth("trim", "d8d0c4", 0.55, 0.2)) if w["bare"] else None
        for k, e in (("L", 1), ("R", -1)):
            on = (side == e) & ~is_arm
            if not w["bare"]:                                                   # (the trousers' turn-ups, and the cuffs)
                boot = kicks == "boots"
                look.tube(self, c[on], [(0.215, -0.004, 0.0), (0.190, 0.006, 0.0), (0.160, 0.003, 0.0), (0.135, 0.011, 0.002), (0.112, 0.008, 0.005), (0.090, 0.013, 0.010), (0.062 if boot else 0.050, 0.016, 0.014), (0.058 if boot else 0.046, 0.010, 0.014)],
                          m[2], "shin" + k, ruffle=0.05, seed=sd, lowest=0.125)
                self._cuff(c[(arm > 0.5) & (side == e)], k, e, m[1])
                continue
            look.tube(self, bare[on], [(0.045, 0.004, 0.012), (0.085, 0.008, 0.004), (0.120, 0.009, 0.0), (0.180, 0.009, 0.0)], m[3], "shin" + k, lowest=0.105)      # (a boot's shaft)
            self._band(c[on], 0.180, 0.215, 0.010, trim, "shin" + k)            # (its top; then the shorts' legs, a stripe down the side of each)
            leg_ = lambda a, z, out=0.0, e=e: ((0.104 * e + (0.112 + 0.026 * ease(z, 0.92, 0.60) + out) * (1 + 0.05 * float(ease(z, 0.92, 0.585)) * math.sin(a * 6)) * math.cos(a) * 0.94,    # noqa: E731
                                                -0.012 + (0.112 + 0.026 * ease(z, 0.92, 0.60) + out) * (1 + 0.05 * float(ease(z, 0.92, 0.585)) * math.sin(a * 6)) * math.sin(a), z))
            self._sheet(leg_, 0, TAU, 0.585, 0.92, 0.0, m[2], "thigh" + k, 30, 9, None)
            mid = 0 if e > 0 else math.pi
            self._sheet(leg_, mid - 0.30, mid + 0.30, 0.590, 0.90, 0.016, trim, "thigh" + k, 5, 9, None)
            self._sheet(leg_, 0, TAU, 0.583, 0.606, 0.006, trim, "thigh" + k, 30, 2, None)
        if w["bare"]:
            self._band(c[~is_arm], 0.955, 1.016, 0.004, trim, "hips", 40, 0.050)
        b.free()
        self.trunk = look.around(bare[~is_arm & (arm < 0.3) & (z > 0.68)])
        near = bare[:, 2] > 1.36
        at = np.cumsum(near) - 1
        self.head = (bare[near], [tuple(int(at[i]) for i in f) for f in polys if all(near[i] for i in f)])

    def _band(self, pts, z0, z1, out, mat, bone, n=26, in_=0.012):
        """A band round a part of them, as tight as it goes."""
        near = pts[(pts[:, 2] > z0 - 0.03) & (pts[:, 2] < z1 + 0.03)]
        mid = (near[:, :2].max(0) + near[:, :2].min(0)) / 2
        d = near[:, :2] - mid
        a, far = np.arctan2(d[:, 1], d[:, 0]), np.hypot(d[:, 0], d[:, 1])
        rad = []
        for i in range(n):
            by = np.abs((a - TAU * i / n + math.pi) % TAU - math.pi)
            rad.append(far[by < TAU / n * 1.2].max() if (by < TAU / n * 1.2).any() else np.median(far))
        rad = [(rad[i - 1] + rad[i] * 2 + rad[(i + 1) % n]) / 4 + out for i in range(n)]
        co, fa = [], []
        for z, o in ((z0, -0.012), (z0, 0.0), (z1, 0.0), (z1 + 0.004, -in_)):
            co += [(mid[0] + (rad[i] + o) * math.cos(TAU * i / n), mid[1] + (rad[i] + o) * math.sin(TAU * i / n), z) for i in range(n)]
        for j in range(3):
            fa += [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for i in range(n)]
        self._add(co, bone, fa, mat)

    def _cuff(self, pts, k, e, mat, n=18):
        """The end of a sleeve."""
        ha, el = (np.array(self.j[q]) * (e, 1, 1) for q in ("hand", "elbow"))
        d = (ha - el) / np.linalg.norm(ha - el)
        q = np.array(Vector(d).to_track_quat("Z", "Y").to_matrix())
        by = (pts - ha) @ q
        near = by[(by[:, 2] > -0.06) & (by[:, 2] < -0.015)]
        if len(near) < 6:
            return
        mid, rad = (near[:, :2].max(0) + near[:, :2].min(0)) / 2, (near[:, :2].max(0) - near[:, :2].min(0)) / 2 + 0.007
        co, fa = [], []
        for up, o in ((-0.062, -0.014), (-0.060, 0.0), (-0.004, 0.002), (-0.002, -0.014)):
            co += [ha + q @ np.array((mid[0] + (rad[0] + o) * math.cos(TAU * i / n), mid[1] + (rad[1] + o) * math.sin(TAU * i / n), up)) for i in range(n)]
        for j in range(3):
            fa += [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for i in range(n)]
        self._add(co, "fore" + k, fa, mat)

    def _sheet(self, at, a0, a1, z0, z1, out, mat, bone, na=8, nz=8, seam="seam"):
        """A piece of cloth laid on a shape, at(angle, height, how far out), sewn round its edge; a0, a1: how far round it goes, or that at each height."""
        a0, a1 = (v if callable(v) else (lambda z, v=v: v) for v in (a0, a1))
        co, fa, ma = [], [], []
        nz = max(nz, math.ceil(abs(z1 - z0) / 0.016))                             # (fine enough to go with the folds of what it's sewn on)
        na = max(na, math.ceil(max(abs(a1(z) - a0(z)) for z in (z0, (z0 + z1) / 2, z1)) / 0.085))
        zs = [z0 + (z1 - z0) * j / nz for j in range(nz + 1)]
        rows = [(zs[0] - 0.007, True)] + [(z, False) for z in zs] + [(zs[-1] + 0.007, True)] if seam else [(z, False) for z in zs]
        for z, rim in rows:
            zc = min(max(z, min(z0, z1)), max(z0, z1))
            lo, hi = a0(zc), a1(zc)
            cols = [(lo - 0.05, True)] if seam else []
            cols += [(lo + (hi - lo) * i / na, False) for i in range(na + 1)] + ([(hi + 0.05, True)] if seam else [])
            co += [at(a, z, 0.0015 if rim or r_ else out) for a, r_ in cols]
        w = na + (3 if seam else 1)
        for j in range(len(rows) - 1):
            for i in range(w - 1):
                fa.append((j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i))
                ma.append(self._seam() if seam and (i in (0, w - 2) or j in (0, len(rows) - 2)) else mat)
        self._add(co, bone(np.array(co, np.float64)) if callable(bone) else bone, fa, ma)

    def _seam(self):
        if "seam" not in self.m:
            self.m["seam"] = self._mat(cloth("seam", "050508", 0.9, 0.0))
        return self.m["seam"]

    def _spun(self, prof, n, bone, mat, at=(0, 0, 0), squash=(1, 1), weigh=None, fold=None, turn=None):
        co, fa = [], []
        for j, (rad, z) in enumerate(prof):
            for i in range(n):
                a = TAU * i / n
                f = fold(a, j / (len(prof) - 1)) if fold else 1.0
                co.append((at[0] + rad * f * math.cos(a) * squash[0], at[1] + rad * f * math.sin(a) * squash[1], at[2] + z))
        for j in range(len(prof) - 1):
            for i in range(n):
                fa.append((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i))
        if turn is not None:
            co = [tuple(turn @ Vector(c)) for c in co]
        self._add(co, weigh(np.array(co)) if weigh else bone, fa, mat)

    def _wear(self, w):
        r, crown = self.r, self.crown
        sd = r.uniform(0, 50)
        if w["hem"] is not None and not w["bare"]:
            hem = w["hem"]
            coat = hem < 0.75
            quilted = w.get("quilted", False)
            belted = coat and hem > 0.4

            def on(a, z, out=0.0):
                """Where the coat is, that far round and that high."""
                v = max(0.0, (1.44 - z) / (1.44 - hem))
                rad = 0.112 + 0.090 * min(1.0, v / 0.16) ** 0.6 + 0.004 * math.sin(v * 9) + (0.066 * v if coat else 0.020 * v)
                if belted:                                                      # (drawn in at the waist)
                    rad -= (0.030 if w["sex"] else 0.016) * math.exp(-((z - 1.02) / 0.07) ** 2)
                rad *= 0.94 if w["sex"] else 1.0
                rad = max(rad, self.trunk(a, z) * (1 - float(ease(z, 1.33, 1.42))) + 0.012)      # (the body that's in it)
                ca, sa = math.cos(a), math.sin(a)
                n1 = noise.noise(Vector((ca * 2, sa * 2 + v * 2, sd)))
                n2 = noise.noise(Vector((ca * 3.4, sa * 3.4, z * 9 + sd)))
                rad *= 1 + 0.085 * v * math.sin(a * 7 + 2.4 * n1) * (0.4 if quilted else 1.0) + 0.10 * noise.noise(Vector((ca * 1.6, sa * 1.6 + v * 2.2, sd)))
                off = abs((a - look.FRONT + math.pi) % TAU - math.pi)            # (how far round from the front: it lies flat where it's done up)
                flat = 1 - 0.85 * math.exp(-(off / 0.30) ** 2)
                bunch = math.exp(-((z - (1.03 if coat else hem + 0.115)) / 0.075) ** 2)
                crease = lambda p: abs(math.sin(math.pi * p)) - 0.64               # noqa: E731
                f = 0.0135 * bunch * crease(z / 0.040 + 0.45 * math.sin(a * 2 + sd) + 1.0 * n2)
                f += 0.0105 * math.exp(-((z - 1.23) / 0.10) ** 2) * (0.25 + 0.75 * ca * ca) * crease((z + 0.075 * off) / 0.058 + 0.8 * n1 + 0.5 * n2)
                if quilted:
                    f = 0.35 * f + 0.022 * (abs(math.sin(math.pi * (z - hem) / 0.080)) ** 0.5 - 0.55) * float(ease(z, 1.44, 1.38))
                rad += f * flat
                return ((rad + out) * math.cos(a), -0.006 + (rad + out) * 0.86 * math.sin(a), z)

            def hangs(c):
                """The shoulders to the chest; what's under the belt goes with the legs, some."""
                W_ = np.zeros((len(c), len(BONES)))
                z, low = c[:, 2], ease(c[:, 2], 0.98, 0.62) * 0.86
                up = ease(z, 0.98, 1.20)
                left = ease(c[:, 0], -0.10, 0.10)
                W_[:, B["chest"]] = up
                W_[:, B["hips"]] = (1 - up) * (1 - low)
                W_[:, B["thighL"]] = (1 - up) * low * left
                W_[:, B["thighR"]] = (1 - up) * low * (1 - left)
                return W_
            self._sheet(on, 0, TAU, hem, 1.44, 0.0, self.m["top"], hangs, 110, 26, None)
            self._sheet(on, 0, TAU, hem - 0.002, hem + 0.012, 0.004, self.m["top"], hangs, 48, 1, None)
            self._sewn(w, on, hangs, coat, belted, hem)
            look.extras(self, w, on, hangs, self.r)
        else:
            look.extras(self, w, None, None, self.r)
        look.hair(self, w, *self.head, self.m["hair"], self.seed)
        hat = w["hat"]
        hatm = lambda c: self._mat(cloth("hat", c, 0.9))                      # noqa: E731
        if hat == "hood":
            top = crown + 0.026
            F_ = -math.pi / 2

            def shell(a, z, out=0.0):                                         # (round the head, wider on the shoulders, loose at the back)
                v = max(0.0, top - z)
                rad = 0.131 * min(1.0, math.sin(min(1.0, v / 0.135) * math.pi / 2)) ** 0.62 + 0.030 * float(ease(z, 1.49, 1.40))
                rad *= 1 + 0.030 * noise.noise(Vector((math.cos(a) * 2, math.sin(a) * 2, z * 14 + sd))) + 0.016 * math.sin(z * 90 + math.sin(a) * 2)
                back = 0.014 * max(0.0, math.sin(a))
                return ((rad + out) * 0.90 * math.cos(a), 0.014 + (rad + out + back) * 1.05 * math.sin(a), z)
            gape = lambda z: 0.10 + 0.86 * float(ease(z, crown + 0.012, crown - 0.045)) * float(ease(z, 1.40, 1.46))     # noqa: E731
            self._sheet(shell, lambda z: F_ + gape(z), lambda z: F_ + TAU - gape(z), 1.39, top - 0.0005, 0.0, self.m["top"], lambda c: np.stack([np.where(np.arange(len(BONES))[None] == B["head"], ease(c[:, 2], 1.40, 1.48)[:, None], 0) + np.where(np.arange(len(BONES))[None] == B["chest"], 1 - ease(c[:, 2], 1.40, 1.48)[:, None], 0)], 0)[0], 40, 24, None)
            zs = [1.44 + (crown + 0.010 - 1.44) * i / 16 for i in range(17)]
            rim = [shell(F_ + gape(z), z, 0.002) for z in zs] + [shell(F_ - gape(z), z, 0.002) for z in reversed(zs)]
            look.wire(self, rim, 0.0085, self.m["top"], "head", False, 8)
        elif hat == "pumpkin":                                                  # (over their whole head, somebody's grin cut in it)
            m, lit = hatm(w.get("hat_tint", "c8641c")), self._mat(glowing("grin", "ffb030", 5.0))
            z0, mid = crown - 0.155, self.skull[0]
            self._spun([(0.001, -0.150), (0.090, -0.142), (0.158, -0.090), (0.184, 0.0), (0.164, 0.090), (0.100, 0.150), (0.030, 0.166), (0.001, 0.160)], 40, "head", m, (0, mid, z0), (1, 0.96),
                       fold=lambda a, v: 1 - 0.085 * abs(math.sin(a * 5)) ** 0.6)
            self._spun([(0.030, 0.150), (0.020, 0.200), (0.026, 0.230), (0.001, 0.233)], 8, "head", self._mat(cloth("stalk", "4c5c2c", 0.8)), (0.004, mid, z0))
            on = lambda x, z: (x, mid - 0.177 * math.sqrt(max(0.0, 1 - (x / 0.184) ** 2 - (z / 0.150) ** 2)) - 0.004, z0 + z)      # noqa: E731
            for pts in ([(-0.095, 0.020), (-0.030, 0.020), (-0.058, 0.070)], [(0.030, 0.020), (0.095, 0.020), (0.058, 0.070)], [(-0.016, -0.022), (0.016, -0.022), (0.0, 0.006)],
                        [(-0.105, -0.030), (-0.070, -0.050), (-0.066, -0.078)], [(-0.066, -0.050), (-0.030, -0.054), (-0.040, -0.092)], [(-0.028, -0.054), (0.010, -0.054), (-0.008, -0.096)],
                        [(0.014, -0.054), (0.050, -0.052), (0.034, -0.090)], [(0.054, -0.050), (0.105, -0.030), (0.068, -0.076)]):
                self._add([on(*q) for q in pts], "head", [(0, 1, 2)], lit, False)
        elif hat == "witch":
            m, band = hatm(w.get("hat_tint", "1c1428")), self._mat(cloth("hatband", "7c3cb0", 0.8))
            mid, wide, deep = self.skull
            sq = ((wide + 0.012) / 0.11, (deep + 0.012) / 0.11)
            self._spun([(0.112, -0.082), (0.108, -0.02), (0.084, 0.07), (0.056, 0.17), (0.030, 0.26), (0.001, 0.32)], 24, "head", m, (0, mid, crown), sq, fold=lambda a, v: 1 + 0.10 * math.sin(a * 3 + v * 9) * v)
            self._spun([(0.114, -0.076), (0.119, -0.074), (0.114, -0.034), (0.108, -0.032)], 24, "head", band, (0, mid, crown), sq)
            self._spun([(0.108, -0.074), (0.170, -0.088), (0.225, -0.076), (0.228, -0.084), (0.170, -0.096), (0.108, -0.082)], 28, "head", m, (0, mid, crown), (1, 1.02), fold=lambda a, v: 1 + 0.05 * math.sin(a * 5))
        elif hat == "helmet":                                                   # (a soldier's, a miner's: its rim, its strap)
            m, band = self._mat(cloth("helmet", w.get("hat_tint", "5c6840"), 0.45, 0.0)), self._mat(cloth("strap", "24241c", 0.8))
            mid, wide, deep = self.skull
            sq = ((wide + 0.022) / 0.11, (deep + 0.022) / 0.11)
            self._spun([(0.116, -0.100), (0.128, -0.104), (0.122, -0.070), (0.112, -0.020), (0.086, 0.026), (0.046, 0.046), (0.001, 0.051)], 26, "head", m, (0, mid, crown), sq)
            self._spun([(0.119, -0.076), (0.1235, -0.074), (0.1205, -0.052), (0.117, -0.050)], 26, "head", band, (0, mid, crown), sq)
            if w.get("lamp"):
                self._spun([(0.030, 0.0), (0.030, 0.034), (0.026, 0.036)], 14, "head", band, (0, 0, 0), weigh=None, turn=Matrix.Translation((0, mid - (deep + 0.026), crown - 0.045)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
                self._spun([(0.026, 0.036), (0.001, 0.040)], 14, "head", self._mat(glowing("headlamp", "fff0c8", 9.0)), (0, 0, 0), turn=Matrix.Translation((0, mid - (deep + 0.026), crown - 0.045)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
        elif hat == "turban":                                                   # (cloth wound round and round)
            m = hatm(w.get("hat_tint", "d8c8a0"))
            mid, wide, deep = self.skull
            sq = ((wide + 0.014) / 0.11, (deep + 0.014) / 0.11)
            self._spun([(0.108, -0.105), (0.132, -0.096), (0.142, -0.066), (0.136, -0.040), (0.144, -0.022), (0.134, 0.012), (0.104, 0.040), (0.060, 0.050), (0.001, 0.048)], 28, "head", m, (0, mid, crown), sq,
                       fold=lambda a, v: 1 + 0.035 * math.sin(a * 2 + v * 26))
        elif hat in ("cap", "beanie", "brim"):
            m, band = hatm(w.get("hat_tint", "2c2c34")), self._mat(cloth("hatband", "0c0a0e" if hat == "brim" else w.get("hat_tint", "2c2c34"), 0.8, pattern=None if hat == "brim" else "ribs"))
            mid, wide, deep = self.skull
            at, sq = (0, mid, 0), ((wide + 0.012) / 0.11, (deep + 0.012) / 0.11)
            if hat == "beanie":
                self._spun([(0.110, crown - 0.092), (0.114, crown - 0.060), (0.110, crown - 0.030), (0.088, crown + 0.010), (0.050, crown + 0.034), (0.001, crown + 0.042)], 24, "head", m, at, sq)
                self._spun([(0.106, crown - 0.100), (0.121, crown - 0.098), (0.122, crown - 0.056), (0.110, crown - 0.053)], 24, "head", band, at, sq)
            elif hat == "cap":
                self._spun([(0.111, crown - 0.080), (0.112, crown - 0.050), (0.098, crown - 0.002), (0.058, crown + 0.022), (0.001, crown + 0.030)], 24, "head", m, at, sq)
                co, fa, n = [], [], 9
                for up in (0, 1):
                    for out in (0, 1):
                        for i in range(n):
                            a = -math.pi / 2 + (i / (n - 1) - 0.5) * 2.0
                            co.append((0.110 * sq[0] * math.cos(a), mid + 0.110 * sq[1] * math.sin(a) - 0.095 * out * math.cos((i / (n - 1) - 0.5) * 2.4), crown - 0.078 + 0.007 * up - 0.020 * out - 0.014 * abs(i / (n - 1) - 0.5) * 2))
                for i in range(n - 1):
                    fa += [(i, i + 1, n + i + 1, n + i), (2 * n + i, 3 * n + i, 3 * n + i + 1, 2 * n + i + 1), (n + i, n + i + 1, 3 * n + i + 1, 3 * n + i)]
                self._add(co, "head", fa, m)
            else:                                                               # (a felt hat: its brim dipping at the front, a band, the crown pinched)
                self._spun([(0.112, crown - 0.078), (0.110, crown - 0.020), (0.100, crown + 0.034), (0.080, crown + 0.050), (0.050, crown + 0.040), (0.001, crown + 0.030)], 28, "head", m, at, sq)
                self._spun([(0.112, crown - 0.076), (0.1155, crown - 0.074), (0.1145, crown - 0.046), (0.110, crown - 0.044)], 28, "head", band, at, sq)
                co, fa, n = [], [], 32
                for rad, z in ((0.108, crown - 0.074), (0.160, crown - 0.080), (0.194, crown - 0.076), (0.196, crown - 0.083), (0.160, crown - 0.088), (0.108, crown - 0.082)):
                    for i in range(n):
                        a = TAU * i / n
                        k = max(0.0, (rad - 0.11) / 0.085)
                        co.append((rad * 0.96 * sq[0] * math.cos(a), mid + rad * 1.02 * math.sin(a), z + k * (0.016 * math.cos(a) ** 2 - 0.018 * max(0.0, -math.sin(a)))))
                for j in range(5):
                    fa += [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for i in range(n)]
                self._add(co, "head", fa, m)
        for k, what in w["hold"].items():
            HELD[what if isinstance(what, str) else what[0]](self, k, *(what[1:] if not isinstance(what, str) else ()))
        carry = w["carry"]
        if carry == "umbrella":
            m, metal = self._mat(cloth("brolly", w["tint"], 0.45, 0.0)), self._mat(cloth("stick", "8c8c96", 0.3, 0.0))
            hx, hy, hz = -0.24, -0.27, 1.24                                   # (where the hand has it)
            self._spun([(0.008, hz - 0.10), (0.008, 2.18)], 6, "chest", metal, (hx, hy, 0))
            co, fa, n = [], [], 32
            for j in range(7):
                v = j / 6
                for i in range(n):
                    a = TAU * i / n
                    scallop = 1 - 0.05 * v * (1 - abs(math.cos(a * 4)))
                    co.append((hx + 0.62 * v * scallop * math.cos(a), hy + 0.10 + 0.62 * v * scallop * math.sin(a), 2.16 - 0.30 * v ** 2 + 0.030 * v * (1 - abs(math.cos(a * 4))) + 0.05 * v * math.sin(a)))
            for j in range(6):
                for i in range(n):
                    fa.append((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i))
            self._add(co, "chest", fa, m)
        elif carry in ("box", "tray"):
            m = self._mat(cloth("box", w["tint"], 0.7, 0.0))
            bw, bd, bh, z0 = (0.40, 0.30, 0.28, 1.02) if carry == "box" else (0.42, 0.30, 0.03, 1.10)
            co = [(a * bw / 2, -0.40 + b * bd / 2, z0 + bh * up) for up in (0, 1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            self._add(co, "chest", [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], m, False)
            if carry == "tray":
                g = self._mat(cloth("bottle", "2c5a34", 0.15, 0.0))
                for x in (-0.12, 0.02, 0.13):
                    self._spun([(0.034, z0 + 0.03), (0.034, z0 + 0.19), (0.013, z0 + 0.24), (0.013, z0 + 0.31), (0.001, z0 + 0.31)], 12, "chest", g, (x, -0.40 + 0.05 * math.sin(x * 40), 0))
            else:
                t = self._mat(cloth("tape", "c8a878", 0.4, 0.0))
                co = [(a * bw / 2 * 1.01, -0.40 + b * 0.03, z0 + (bh + 0.002) * up) for up in (0, 1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                self._add(co, "chest", [(4, 5, 6, 7), (1, 2, 6, 5), (3, 0, 4, 7)], t, False)
        elif carry == "gloves":
            m, cuff = self._mat(cloth("glove", w["tint"], 0.32, 0.0)), self._mat(cloth("cuff", "d8d0c4", 0.6, 0.0))
            ha, el = np.array(self.j["hand"]), np.array(self.j["elbow"])
            d = (ha - el) / np.linalg.norm(ha - el)
            q = np.array(Vector(d).to_track_quat("Z", "Y").to_matrix())
            for k, e in (("L", 1), ("R", -1)):
                for prof, mat in (([(0.056, -0.10), (0.058, 0.00), (0.052, 0.02)], cuff), ([(0.050, 0.01), (0.078, 0.05), (0.086, 0.10), (0.078, 0.15), (0.050, 0.185), (0.001, 0.195)], m)):
                    co, fa, n = [], [], 16
                    for rad, up in prof:
                        for i in range(n):
                            a = TAU * i / n
                            p = ha + q @ np.array((rad * math.cos(a), rad * 1.12 * math.sin(a), up))
                            co.append((p[0] * e, p[1], p[2]))
                    for j in range(len(prof) - 1):
                        for i in range(n):
                            f = (j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
                            fa.append(f if e > 0 else f[::-1])
                    self._add(co, "fore" + k, fa, mat)

    def _sewn(self, w, on, hangs, coat, belted, hem):
        """The collar, the front, pockets, the belt; an apron, a scarf."""
        F = -math.pi / 2                                                        # (the front)
        dark = self._mat(cloth("lapel", w["top"], 0.7, 0.35, folds=0.4, pattern=w["pattern"], second=w["second"]))
        metal = self._mat(cloth("metal", "b8a070", 0.32, 0.0, metal=0.9))
        shirt = self._mat(cloth("shirt", w["shirt"], 0.8, 0.1, folds=0.5))
        neck = lambda a, z, out=0.0: ((0.078 + (z - 1.40) * 0.22 + out) * math.cos(a), 0.008 + (0.078 + (z - 1.40) * 0.22 + out) * 1.04 * math.sin(a), z)      # noqa: E731
        open_ = 1.20 if coat else 1.33
        gap = lambda z: 0.03 + 0.62 * max(0.0, (z - open_) / (1.44 - open_)) ** 0.8     # noqa: E731
        if not w["apron"]:
            self._sheet(on, lambda z: F - gap(z), lambda z: F + gap(z), open_, 1.44, 0.003, shirt, hangs, 8, 8, None)
        if coat and not w["apron"]:                                             # lapels, a flap down the front with its buttons
            for e in (1, -1):
                far = lambda z, e=e: F + e * (gap(z) + 0.44 * min(1.0, (z - open_) / 0.13) * (1 - 0.35 * max(0.0, (z - 1.36) / 0.08)))    # noqa: E731
                near = lambda z, e=e: F + e * gap(z)                            # noqa: E731
                self._sheet(on, *((near, far) if e > 0 else (far, near)), open_, 1.43, 0.012, dark, hangs, 5, 10)
            self._sheet(on, F - 0.02, F + 0.20, hem + 0.012, open_, 0.008, self.m["top"], hangs, 4, 20)
        elif not w["apron"]:                                                    # a zip, a chest pocket
            self._sheet(on, F - 0.030, F + 0.030, hem + 0.01, open_, 0.006, metal, hangs, 2, 14)
            self._sheet(on, F + 0.34, F + 0.70, 1.215, 1.245, 0.007, dark, hangs, 5, 2)
        for i in range(4 if coat else 0):
            z = open_ - 0.045 - i * 0.115
            for e in (1, -1):
                self._blob(on(F + 0.15 * e, z, 0.014), 0.0125, metal, hangs)
        for e in (1, -1):                                                       # pockets, the shoulders' seam at the back
            c = F + e * 0.86
            self._sheet(on, c - 0.30, c + 0.30, 0.895 if coat else hem + 0.075, 0.945 if coat else hem + 0.105, 0.010, dark, hangs, 6, 3)
        self._sheet(on, math.pi / 2 - 0.82, math.pi / 2 + 0.82, 1.285, 1.291, 0.003, self._seam(), hangs, 14, 1, None)
        if coat:                                                                # (and the vent)
            self._sheet(on, math.pi / 2 - 0.018, math.pi / 2 + 0.018, hem, 0.93, 0.004, self._seam(), hangs, 1, 10, None)
        if belted:
            belt = self._mat(cloth("belt", w.get("belt", "18120e"), 0.4, 0.0))
            self._sheet(on, 0, TAU, 1.000, 1.042, 0.012, belt, hangs, 48, 2, None)
            self._sheet(on, F - 0.02, F + 0.24, 0.992, 1.050, 0.020, metal, hangs, 3, 2)
        elif not coat:
            ribs = self._mat(cloth("ribs", w["top"], 0.9, 0.2, pattern="ribs"))
            self._sheet(on, 0, TAU, hem - 0.004, hem + 0.055, 0.006, ribs, hangs, 48, 3, None)
        if w["hat"] != "hood":                                                  # the collar, turned up a little, open at the front
            self._sheet(neck, F + 0.42, F + TAU - 0.42, 1.405, 1.478, 0.012, dark, "chest", 22, 4)
        else:                                                                   # (a hood's strings)
            for e in (1, -1):
                self._sheet(on, F + e * 0.20 - 0.025, F + e * 0.20 + 0.025, 1.19, 1.40, 0.012, shirt, hangs, 1, 8, None)
        if w["apron"]:
            m = self._mat(cloth("apron", w["apron"], 0.75, 0.1, folds=0.6))
            half = lambda z: 0.50 + 0.62 * float(ease(z, 1.12, 0.96))           # noqa: E731
            clear = lambda a, z, out=0.0: on(a, z, out + 0.034 * float(ease(z, 1.0, 0.80)))        # noqa: E731
            self._sheet(clear, lambda z: F - half(z), lambda z: F + half(z), 0.52, 1.31, 0.012, m, hangs, 16, 24)
            self._sheet(on, 0, TAU, 1.005, 1.030, 0.018, m, hangs, 48, 1, None)
            self._sheet(clear, F - 0.55, F + 0.55, 0.78, 0.785, 0.017, self._seam(), hangs, 8, 1, None)
            for e in (1, -1):                                                   # (its straps, and a bow tie)
                self._sheet(on, F + e * 0.44 - 0.05, F + e * 0.44 + 0.05, 1.30, 1.44, 0.011, m, hangs, 1, 5, None)
                self._sheet(on, *sorted((F, F + e * 0.24)), 1.385, 1.425, 0.028, self._seam(), hangs, 2, 1, None)
        if w["scarf"]:
            m = self._mat(cloth("scarf", w["scarf"], 0.95, 0.4, 90, folds=0.8, pattern="plaid", second=w["second"]))
            co, fa, n, k = [], [], 24, 10
            for i in range(n):
                a = TAU * i / n
                for j in range(k):
                    q = TAU * j / k
                    fat = 0.036 * (1 + 0.22 * math.sin(a * 5 + q))
                    co.append(((0.100 + fat * math.cos(q)) * math.cos(a), 0.004 + (0.100 + fat * math.cos(q)) * 1.02 * math.sin(a), 1.455 + 0.010 * math.sin(a) + fat * 1.15 * math.sin(q)))
            for i in range(n):
                for j in range(k):
                    fa.append((i * k + j, ((i + 1) % n) * k + j, ((i + 1) % n) * k + (j + 1) % k, i * k + (j + 1) % k))
            self._add(co, "chest", fa, m)
            self._sheet(on, F + 0.16, F + 0.62, 1.06, 1.43, 0.022, m, hangs, 4, 9)

    def _blob(self, at, rad, mat, bone):
        co = [(at[0] + rad * math.cos(TAU * i / 8) * s, at[1] - 0.004 * (s < 1), at[2] + rad * math.sin(TAU * i / 8) * s) for s in (1.0, 0.7) for i in range(8)]
        self._add(co, bone(np.array(co)), [(i, (i + 1) % 8, 8 + (i + 1) % 8, 8 + i) for i in range(8)] + [tuple(range(8, 16))], mat)

    # ── How they stand ───────────────────────────────────────────────────────

    def turned(self, p):
        """A pose: each joint's own matrix. In p, for L and R: thigh (forward), out, knee, foot (toes up), arm (forward), raise (sideways), twist, elbow;
        and hips, chest, head as (yaw to their left, lean forward, tilt to their left), drop (metres down, before their feet find the ground)."""
        R = lambda a, ax: Matrix.Rotation(math.radians(a), 4, ax)            # noqa: E731
        about = lambda j, m: Matrix.Translation(j) @ m @ Matrix.Translation(-j)       # noqa: E731
        J = lambda k, e=1: Vector((self.j[k][0] * e, self.j[k][1], self.j[k][2]))     # noqa: E731
        trunk = lambda v: R(v[0], "Z") @ R(v[1], "X") @ R(-v[2], "Y")        # noqa: E731
        out = [None] * len(BONES)
        k = self.wear["tall"]
        hips = Matrix.Diagonal((k, k, k, 1)) @ about(J("hips"), trunk(p.get("hips", (0, 0, 0))))
        chest = hips @ about(J("spine"), trunk(p.get("chest", (0, 0, 0))))
        out[B["hips"]], out[B["chest"]] = hips, chest
        out[B["head"]] = chest @ about(J("neck"), trunk(p.get("head", (0, 0, 0))))
        for s, e in (("L", 1), ("R", -1)):
            g = lambda n, d=0.0: p.get(n + s, d)                             # noqa: E731,B023
            arm = chest @ about(J("arm", e), R(-g("arm"), "X") @ R(e * (10 - g("raise")), "Y"))
            way = (J("elbow", e) - J("arm", e)).normalized()
            arm = arm @ about(J("arm", e), Matrix.Rotation(math.radians(e * g("twist")), 4, way))
            out[B["arm" + s]] = arm
            out[B["fore" + s]] = arm @ about(J("elbow", e), R(-g("elbow", 12.0), "X") @ R(e * 15, "Y"))
            thigh = hips @ about(J("thigh", e), R(-g("thigh"), "X") @ R(-e * g("out"), "Y"))
            shin = thigh @ about(J("knee", e), R(g("knee"), "X"))
            out[B["thigh" + s]], out[B["shin" + s]] = thigh, shin
            out[B["foot" + s]] = shin @ about(J("foot", e), R(-g("foot"), "X"))
        return out

    def shape(self, p):
        """Where every corner is in this pose, the lowest of them on the ground."""
        m = np.array([np.array(x) for x in self.turned(p)])
        at = np.einsum("bij,vj->vbi", m[:, :3], self.rest)
        co = np.einsum("vbi,vb->vi", at, self.weights)
        co[:, 2] -= co[self.soles, 2].min() - p.get("up", 0.0)
        return co

    def stand(self, p, q):
        """Put them there. q: where, and which way they face."""
        m = np.array(q)
        co = self.shape(p) @ m[:3, :3].T + m[:3, 3]
        self.o.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
        self.o.data.update()

    def heel(self, p, s):
        """Where that foot is in this pose (its sole's middle), forward being -Y."""
        co = self.shape(p)
        x = self.rest[self.soles, 0] * (1 if s == "L" else -1) > 0.01
        return co[self.soles[x]].mean(0)


# ── What they hold ───────────────────────────────────────────────────────────
# Each made as somebody has it who holds that forearm out level before them: x across, y on past their knuckles, z up.

def glowing(name, tint, power):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    s = film.Nodes(m.node_tree)
    s.n.clear()
    e = s.new("Emission")
    s.put(e.inputs["Color"], film.lin(tint))
    e.inputs["Strength"].default_value = power
    s.t.links.new(e.outputs[0], s.new("OutputMaterial").inputs[0])
    return m


def grip(a, k):
    """The hand's own axes, in the body as it was made."""
    e = 1 if k == "L" else -1
    ha, el, kn = (Vector((a.j[q][0] * e, a.j[q][1], a.j[q][2])) for q in ("hand", "elbow", "knuckle"))
    y = (ha - el).normalized()
    z = (Vector((0, -1, 0)) - y * Vector((0, -1, 0)).dot(y)).normalized()
    m = Matrix((y.cross(z), y, z)).transposed().to_4x4()
    return Matrix.Translation(ha.lerp(kn, 0.85)) @ m


def held(a, k, prof, mat, turn=None, n=16, squash=(1, 1)):
    a._spun(prof, n, "fore" + k, mat, squash=squash, turn=grip(a, k) @ (turn or Matrix()))


def brick(a, k, w, d, h, at, mat, turn=None):
    m = grip(a, k) @ Matrix.Translation(at) @ (turn or Matrix())
    a._add([tuple(m @ Vector((x * w / 2, y * d / 2, z * h / 2))) for z in (-1, 1) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], "fore" + k,
           [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat, False)


ALONG = Matrix.Rotation(-math.pi / 2, 4, "X")             # (a turned thing's own up, laid along the hand's way on)


def h_phone(a, k, tint="1c1c24", lit="a8d0ff"):
    t = Matrix.Rotation(math.radians(-48), 4, "X")         # (upright, when the arm's held up to film)
    brick(a, k, 0.150, 0.010, 0.080, (0, 0.03, 0.03), a._mat(cloth("phone", tint, 0.3, 0.0)), t)
    brick(a, k, 0.138, 0.002, 0.068, (0, 0.03, 0.03), a._mat(glowing("screen", lit, 3.2)), t @ Matrix.Translation((0, -0.0065, 0)))


def h_cup(a, k, tint="d8c8a8", foam="e8dcc0"):
    held(a, k, [(0.001, -0.055), (0.036, -0.055), (0.046, 0.075), (0.040, 0.075), (0.038, 0.050)], a._mat(cloth("cup", tint, 0.5, 0.0)), Matrix.Translation((0, 0.02, 0.03)))
    held(a, k, [(0.040, 0.066), (0.001, 0.070)], a._mat(cloth("foam", foam, 0.8, 0.0)), Matrix.Translation((0, 0.02, 0.03)))


def h_bottle(a, k, tint="2c5a34"):
    held(a, k, [(0.001, -0.07), (0.033, -0.07), (0.033, 0.07), (0.013, 0.12), (0.013, 0.19), (0.001, 0.19)], a._mat(cloth("bottle", tint, 0.15, 0.0)), Matrix.Translation((0, 0.02, 0.02)))


def h_stick(a, k, tint="c8a068", l=0.36):
    held(a, k, [(0.001, -0.06), (0.012, -0.06), (0.011, l - 0.05), (0.016, l - 0.02), (0.012, l), (0.001, l + 0.004)], a._mat(cloth("stick", tint, 0.5, 0.0)), ALONG, 8)


def h_wok(a, k, tint="2c2c30"):
    m = a._mat(cloth("wok", tint, 0.35, 0.0, metal=0.8))
    held(a, k, [(0.014, -0.05), (0.014, 0.18)], m, ALONG, 8)
    held(a, k, [(0.001, -0.075), (0.080, -0.062), (0.150, -0.018), (0.180, 0.022), (0.184, 0.022), (0.172, 0.010), (0.140, -0.028), (0.070, -0.052), (0.001, -0.060)], m, Matrix.Translation((0, 0.35, 0.02)), 24)
    held(a, k, [(0.128, -0.026), (0.070, -0.004), (0.001, 0.006)], a._mat(cloth("noodles", "d8b060", 0.6, 0.0, 60, folds=1.0)), Matrix.Translation((0, 0.35, 0.01)), 18)


def h_ladle(a, k, tint="a0a0a8"):
    m = a._mat(cloth("ladle", tint, 0.3, 0.0, metal=0.9))
    held(a, k, [(0.008, -0.05), (0.007, 0.34)], m, ALONG, 6)
    held(a, k, [(0.001, -0.030), (0.036, -0.016), (0.046, 0.010), (0.040, 0.010), (0.001, -0.022)], m, Matrix.Translation((0, 0.38, 0.0)), 14)


def h_hammer(a, k, tint="6c6c74", l=0.30, head=0.17):
    held(a, k, [(0.001, -0.08), (0.015, -0.08), (0.013, l), (0.001, l)], a._mat(cloth("handle", "8c6848", 0.6, 0.0)), ALONG, 8)
    brick(a, k, 0.055, 0.055, head, (0, l, 0.0), a._mat(cloth("hammer", tint, 0.35, 0.0, metal=0.8)))


def h_broom(a, k, tint="c8a050"):
    held(a, k, [(0.012, -0.75), (0.012, 0.62)], a._mat(cloth("handle", "9c7c58", 0.6, 0.0)), ALONG, 8)
    held(a, k, [(0.022, 0.58), (0.050, 0.64), (0.085, 0.90), (0.001, 0.90)], a._mat(cloth("bristles", tint, 0.9, 0.0, pattern="hair")), ALONG, 14, (1.5, 0.55))


def h_torch(a, k, lit="ffb060"):
    held(a, k, [(0.001, -0.10), (0.017, -0.10), (0.020, 0.05), (0.030, 0.09), (0.028, 0.10)], a._mat(cloth("torch", "24242c", 0.35, 0.0)), ALONG, 14)
    held(a, k, [(0.027, 0.098), (0.001, 0.102)], a._mat(glowing("beam", lit, 9.0)), ALONG, 14)


def h_lantern(a, k, lit="ffb060", tint="3c3430"):
    m = a._mat(cloth("lantern", tint, 0.5, 0.0))
    held(a, k, [(0.006, 0.02), (0.006, -0.10)], m, Matrix.Translation((0, 0.02, 0)), 6)
    held(a, k, [(0.030, -0.10), (0.075, -0.13), (0.070, -0.14)], m, Matrix.Translation((0, 0.02, 0)), 10)
    held(a, k, [(0.055, -0.14), (0.062, -0.20), (0.055, -0.27)], a._mat(glowing("flame", lit, 5.0)), Matrix.Translation((0, 0.02, 0)), 10)
    held(a, k, [(0.070, -0.27), (0.075, -0.30), (0.001, -0.30)], m, Matrix.Translation((0, 0.02, 0)), 10)


def h_fan(a, k, tint="a82838"):
    """A paper one, open."""
    m, co, fa = a._mat(cloth("fan", tint, 0.7, 0.1)), [], []
    for i in range(13):
        t = math.radians(-65 + 130 * i / 12)
        for rad in (0.05, 0.25):
            co.append((rad * math.sin(t), 0.02 + rad * math.cos(t), 0.008 * (i % 2)))
    for i in range(12):
        fa.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
    g = grip(a, k)
    a._add([tuple(g @ Vector(c)) for c in co], "fore" + k, fa, m, False)


def h_flag(a, k, tint="c03030", w=0.62, h=0.42):
    """On a stick: it fills and falls by itself (sways.py)."""
    held(a, k, [(0.010, -0.10), (0.008, 0.86)], a._mat(cloth("stick", "b89868", 0.6, 0.0)), ALONG, 6)
    co, fa, g, n = [], [], grip(a, k), 10
    for i in range(n + 1):
        for j in range(5):
            u, v = i / n, j / 4
            co.append(tuple(g @ Vector((-w * u, 0.84 - h * v - 0.05 * u * u, 0.05 * u * math.sin(u * 8 + v)))))
    for i in range(n):
        for j in range(4):
            fa.append((i * 5 + j, i * 5 + j + 1, i * 5 + j + 6, i * 5 + j + 5))
    a._add(co, "fore" + k, fa, a._mat(cloth("flag", tint, 0.9, 0.3, folds=0.4)))


def h_rod(a, k, tint="6c5038"):
    """A fishing rod."""
    held(a, k, [(0.016, -0.25), (0.012, 0.3), (0.007, 1.1), (0.003, 1.9), (0.001, 1.92)], a._mat(cloth("rod", tint, 0.5, 0.0)), ALONG @ Matrix.Rotation(0.12, 4, "X"), 8)


def h_book(a, k, tint="5c2430"):
    m, page = a._mat(cloth("book", tint, 0.6, 0.0)), a._mat(cloth("page", "d8ccb0", 0.8, 0.0))
    for e in (-1, 1):
        t = Matrix.Rotation(e * 0.35, 4, "Y") @ Matrix.Translation((e * 0.085, 0, 0))
        brick(a, k, 0.170, 0.25, 0.014, (0, 0.05, 0.02), m, t)
        brick(a, k, 0.155, 0.23, 0.020, (0, 0.05, 0.026), page, t)


def h_pick(a, k, tint="7c7c84"):
    held(a, k, [(0.001, -0.35), (0.019, -0.35), (0.016, 0.50), (0.001, 0.50)], a._mat(cloth("handle", "8c6848", 0.6, 0.0)), ALONG, 8)
    m = a._mat(cloth("pick", tint, 0.35, 0.0, metal=0.8))
    held(a, k, [(0.001, -0.34), (0.014, -0.20), (0.028, 0.0), (0.014, 0.20), (0.001, 0.30)], m, Matrix.Translation((0, 0.47, 0)), 6)


def h_cards(a, k, tint="d8d0c0", back="a82838"):
    for i in range(5):
        t = Matrix.Rotation(math.radians(-55), 4, "X") @ Matrix.Rotation(0.22 * (i - 2), 4, "Y") @ Matrix.Translation((0, 0.002 * i, 0.07))
        brick(a, k, 0.066, 0.0014, 0.10, (0, 0.03, 0.01), a._mat(cloth("card", back if i % 2 else tint, 0.5, 0.0)), t)


HELD = {f.__name__[2:]: f for f in list(globals().values()) if callable(f) and getattr(f, "__name__", "").startswith("h_")}


# ── What they do ─────────────────────────────────────────────────────────────

HIP = ((0.0, 26), (0.15, 19), (0.30, 5), (0.50, -11), (0.60, -7), (0.74, 16), (0.87, 29), (1.0, 26))
KNEE = ((0.0, 4), (0.12, 17), (0.30, 7), (0.45, 9), (0.60, 38), (0.72, 60), (0.87, 20), (1.0, 4))
FOOT = ((0.0, 4), (0.10, -4), (0.40, 9), (0.60, -20), (0.75, 1), (1.0, 4))


def stride(t, k=1.0, arms=1.0, lean=4.0, carry=None, sway=1.0):
    """A step of a walk: t goes 0 to 1 over two of them. k: how long they are."""
    p = {}
    for s, o in (("L", 0.0), ("R", 0.5)):
        a = t + o
        p["thigh" + s], p["knee" + s], p["foot" + s] = line(a, HIP) * k, line(a, KNEE) * (0.55 + 0.45 * k), line(a, FOOT)
        p["out" + s] = -4.0
        swing = math.cos(TAU * (a + 0.47))
        p["arm" + s] = 3 + 21 * k * arms * swing
        p["elbow" + s] = 13 + 12 * arms * max(0.0, swing)
    turn = math.cos(TAU * t)
    p["hips"] = (-5 * k * turn, 0, 2.2 * sway * math.sin(TAU * t + 0.5))
    p["chest"] = (10 * k * arms * turn, lean, -1.8 * sway * math.sin(TAU * t + 0.5))
    p["head"] = (-5 * k * arms * turn, -lean + 1.5 * math.cos(TAU * 2 * t), 0)
    if carry == "umbrella":
        p.update({"armR": 34, "elbowR": 96, "raiseR": -6, "twistR": 8})
    elif carry in ("box", "tray"):
        p["chest"] = (4 * k * turn, lean - 4, 0)
        for s in "LR":
            p.update({"arm" + s: 22, "elbow" + s: 82, "raise" + s: 2, "twist" + s: 14})
    elif carry == "pockets":
        for s in "LR":
            p.update({"arm" + s: -14 + 4 * math.cos(TAU * (t + (0.47 if s == "L" else 0.97))), "elbow" + s: 46, "raise" + s: 14, "twist" + s: 24})
    return p


def walk(actor, way, frames=None, beat=1.0, k=1.0, start=0.0, **how):
    """Along a line of places on the ground, foot by foot: [(pose, where)] a frame. beat: how many seconds two steps take."""
    n = max(2, int(round(FPS * beat)))
    poses = [stride((i / n + start) % 1.0, k, **how) for i in range(n)]
    heel = {s: [actor.heel(p, s) for p in poses] for s in "LR"}
    # (on the ground, a foot stays: what it slides back by in the pose is how far the body's come)
    step = []
    for i in range(n):
        j = (i + 1) % n
        low = min("LR", key=lambda s: heel[s][i][2] + heel[s][j][2])         # noqa: B023
        step.append(max(0.0, heel[low][j][1] - heel[low][i][1]))
    way = [Vector((p[0], p[1], p[2] if len(p) > 2 else 0.0)) for p in way]
    far = [0.0]
    for a, b in zip(way, way[1:]):
        far.append(far[-1] + (b - a).length)

    def place(d):
        i = min(max(0, next((k_ for k_ in range(len(far) - 1) if d < far[k_ + 1]), len(far) - 2)), len(far) - 2)
        return way[i].lerp(way[i + 1], (d - far[i]) / max(1e-6, far[i + 1] - far[i]))
    out, d, i = [], 0.0, 0
    while d < far[-1] and (frames is None or i < frames):
        to = place(min(far[-1], d + 0.35)) - place(max(0.0, d - 0.35))       # (round a corner, not on the spot)
        out.append((poses[i % n], Matrix.Translation(place(d)) @ Matrix.Rotation(math.atan2(to.x, -to.y), 4, "Z")))
        d += step[i % n]
        i += 1
    return out


GUARD = {"armL": 48, "elbowL": 118, "raiseL": -4, "twistL": 16, "armR": 34, "elbowR": 128, "raiseR": -2, "twistR": 14}


def hit(f, at, up=2, hold=1, down=4):
    """How far out a blow is at frame f: out quickly, back slower."""
    if at <= f < at + up:
        return ((f - at + 1) / up) ** 0.7
    if at + up <= f < at + up + hold:
        return 1.0
    if at + up + hold <= f < at + up + hold + down:
        return 1 - (f - at - up - hold + 1) / (down + 1)
    return 0.0


def boxer(f, n, blows, slips=(), lead="L", seed=0.0):
    """On their toes, hands up. blows: (frame, "jab"|"cross"|"hook"|"body"); slips: (frame, which way). n frames go round."""
    near = lambda at: min((f - at) % n, 60)                                  # noqa: E731
    p = dict(GUARD)
    b = f * TAU / 6 + seed
    deep = 0.5 + 0.5 * math.sin(b)
    front, back = ("L", "R") if lead == "L" else ("R", "L")
    e = 1 if lead == "L" else -1
    p.update({"thigh" + front: 25 + 9 * deep, "knee" + front: 28 + 15 * deep, "foot" + front: 3 + 6 * deep, "out" + front: 5,
              "thigh" + back: -4 + 8 * deep, "knee" + back: 32 + 13 * deep, "foot" + back: -24, "out" + back: 9})
    yaw, lean, tilt = -28 * e, 9 + 3 * deep, 0.0
    for at, what in blows:
        k = hit(near(at), 0)
        if k <= 0:
            continue
        s = front if what in ("jab", "hook") else back
        turn = {"jab": -16, "cross": 58, "hook": 40, "body": 46}[what] * (e if s == back else -e if what == "hook" else e)
        yaw += turn * k
        lean += {"jab": 5, "cross": 11, "hook": 5, "body": 22}[what] * k
        if what == "hook":
            aim = {"arm": 72, "raise": 34, "elbow": 82, "twist": 60}
        else:
            aim = {"arm": 80 if what != "body" else 52, "raise": 4, "elbow": 6, "twist": 0}
        for j, v in aim.items():
            p[j + s] = p[j + s] + (v - p[j + s]) * k
    for at, way_ in slips:
        k = hit(near(at), 0, 2, 2, 4)
        tilt += 24 * way_ * k
        lean += 12 * k
        for s in "LR":
            p["knee" + s] += 20 * k
            p["thigh" + s] += 11 * k
    p["hips"] = (yaw * 0.55, 0, 0)
    p["chest"] = (yaw * 0.45, lean, tilt)
    p["head"] = (-yaw * 0.9, 2, -tilt * 0.6)
    return p


# ── Where they stand and what they see to ────────────────────────────────────
# The arenas' people (clips.py): most of them watch, each in their own way (STANCE), and when something happens in the match they're on their feet
# (CHEER). Others have work to do (ROUNDS).

def both(**v):
    """The same for the left and the right."""
    return {k + s: x for k, x in v.items() for s in "LR"}


STANCE = {
    "stand": both(arm=2, elbow=18, **{"raise": 12}),
    "lean": {**both(arm=50, elbow=34, twist=10, **{"raise": 20}), "chest": (0, 20, 0), "head": (0, -14, 0), "thighL": 10, "thighR": -6, "kneeL": 14, "kneeR": 4},
    "fold": {"armL": 22, "elbowL": 70, "twistL": 88, "raiseL": 8, "armR": 30, "elbowR": 76, "twistR": 82, "raiseR": 8, "chest": (0, -3, 0)},
    "pockets": both(arm=-10, elbow=44, twist=22, **{"raise": 14}),
    "hips": both(arm=-24, elbow=78, twist=66, **{"raise": 40}),
    "phone": {"armR": 66, "elbowR": 72, "raiseR": 2, "twistR": 20, "armL": 40, "elbowL": 96, "raiseL": 0, "twistL": 30, "head": (0, -4, 0)},
    "cup": {"armR": 26, "elbowR": 82, "raiseR": 10, "twistR": 22, "armL": -10, "elbowL": 44, "raiseL": 14, "twistL": 22},
    "clap": {**both(arm=44, elbow=72, twist=30, **{"raise": 6})},
    "book": {**both(arm=26, elbow=84, twist=24, **{"raise": 4}), "head": (0, 24, 0)},
    "brolly": {"armR": 34, "elbowR": 96, "raiseR": -6, "twistR": 8, "armL": -10, "elbowL": 44, "raiseL": 14, "twistL": 22},      # (with carry="umbrella")
    "behind": both(arm=-28, elbow=36, twist=60, **{"raise": 10}),
    "sit": {**both(thigh=84, knee=80, out=9, arm=34, elbow=42, twist=16, **{"raise": 10}), "chest": (0, 10, 0), "head": (0, -4, 0), "up": 0.0},
    "crouch": {"thighL": 104, "kneeL": 112, "thighR": 40, "kneeR": 118, "footR": -34, "footL": 8, **both(out=8, arm=44, elbow=50, **{"raise": 8}), "chest": (0, 24, 0), "head": (0, -16, 0)},
    "guard": {"armR": 20, "elbowR": 88, "raiseR": 4, "twistR": 40, "armL": 46, "elbowL": 66, "raiseL": 0, "twistL": 46},
}
CHEER = {
    "up": both(arm=158, elbow=20, **{"raise": 26}),
    "fist": {"armR": 164, "elbowR": 28, "raiseR": 14, "armL": 40, "elbowL": 104, "raiseL": 14, "twistL": 20},
    "left": {"armL": 164, "elbowL": 28, "raiseL": 14, "armR": 40, "elbowR": 104, "raiseR": 14, "twistR": 20},
    "clap": both(arm=126, elbow=52, twist=24, **{"raise": 10}),
    "point": {"armR": 96, "elbowR": 6, "raiseR": 6, "armL": 30, "elbowL": 100, "raiseL": 20},
    "hold": {},                                                             # (keeps hold of what they have: only up on their toes)
    "drink": {"armR": 150, "elbowR": 30, "raiseR": 18, "armL": 156, "elbowL": 34, "raiseL": 24},
    "wince": both(arm=84, elbow=128, twist=20, **{"raise": 30}),            # (hands to their head)
    "bow": {"chest": (0, 46, 0), "head": (0, 10, 0)},
}


def mix(a, b, k):
    """From one pose to another."""
    out = {}
    for q in {*a, *b}:
        d = 12.0 if q.startswith("elbow") else (0, 0, 0) if q in ("hips", "chest", "head") else 0.0
        x, y = a.get(q, d), b.get(q, d)
        out[q] = tuple(i + (j - i) * k for i, j in zip(x, y)) if isinstance(d, tuple) else x + (y - x) * k
    return out


CALM, WILD = 7, 7


def reel(stance, cheer, seed=0, jump=0.13):
    """Somebody watching, CALM + WILD poses of them: back and forth through the first few they shift their weight and look about; the rest are how far up
    they've been brought by what they saw, a little at a time. The game plays them (arena_folk.gd)."""
    r = random.Random(seed)
    base, high = STANCE[stance], CHEER[cheer]
    low = stance in ("sit", "crouch")
    way, side, k = r.choice((-1, 1)), r.choice((-1, 1)), r.uniform(0.7, 1.2)
    out = []
    for i in range(CALM):
        t = 0.5 - 0.5 * math.cos(math.pi * i / (CALM - 1))                    # (0 to 1: there; the game goes back the same way)
        p = {q: v for q, v in base.items()}
        look = (2 * t - 1) * 24 * k * way
        c, h, hd = base.get("chest", (0, 0, 0)), base.get("hips", (0, 0, 0)), base.get("head", (0, 0, 0))
        p["hips"] = (h[0], h[1], h[2] + (0 if low else 5 * side * (2 * t - 1)))
        p["chest"] = (c[0] + look * 0.25, c[1] + 2.0 * math.sin(math.pi * t), c[2] - 7 * side * (2 * t - 1))
        p["head"] = (hd[0] + look, hd[1] + 5 * math.sin(math.pi * t * 2 + r.random()), hd[2] + 5 * way * math.sin(math.pi * t))
        for s, e in (("L", 1), ("R", -1)):
            on = e * side * (2 * t - 1)
            if not low:
                p["out" + s] = p.get("out" + s, 0.0) + 5 - 4 * on * 0.6
                p["knee" + s] = p.get("knee" + s, 0.0) + 7 * max(0.0, on)
                p["thigh" + s] = p.get("thigh" + s, 0.0) + 4 * max(0.0, on)
            p["arm" + s] = p.get("arm" + s, 0.0) + 5 * k * math.sin(math.pi * t + (0.6 if e > 0 else 0))
            p["elbow" + s] = p.get("elbow" + s, 12.0) + 6 * k * math.sin(math.pi * t * 2 + (1.1 if e > 0 else 0))
            if stance == "clap":
                p["twist" + s] = 30 + 13 * (i % 2)
        out.append(p)
    mid = out[CALM // 2]
    turn = r.uniform(-10, 10)
    for i in range(1, WILD + 1):
        t = i / WILD
        arms = float(ease(t, 0.0, 0.85))
        p = mix(mid, {**mid, **high}, arms)
        up = 0.0 if low or cheer == "bow" else jump * k * float(ease(t, 0.25, 1.0))
        dip = 0.0 if low or cheer == "bow" else math.sin(math.pi * min(1.0, t / 0.45)) if t < 0.45 else 0.0      # (they bend, and they're off the ground)
        for s in "LR":
            p["knee" + s] = p.get("knee" + s, 0.0) + 26 * dip + (18 * t if up else 0)
            p["thigh" + s] = p.get("thigh" + s, 0.0) + 14 * dip + (5 * t if up else 0)
            if up:
                p["foot" + s] = p.get("foot" + s, 0.0) - 30 * t
            if not low and "arm" + s in high:                               # (one after the other, or it's a dance)
                p["arm" + s] += (7 if s == "L" else -7) * math.sin(TAU * t)
        c, hd = p.get("chest", (0, 0, 0)), p.get("head", (0, 0, 0))
        if cheer != "bow":
            p["chest"] = (c[0] + turn * t, c[1] * (1 - 0.8 * arms) - 6 * t, c[2])
            p["head"] = (hd[0] * (1 - t), hd[1] * (1 - t) - 8 * t, hd[2] + 6 * way * t)
        p["up"] = p.get("up", 0.0) + up
        out.append(p)
    return out


def work(what, n, seed=0):
    """Something they see to over and over: n poses that go round."""
    r = random.Random(seed)
    o = r.uniform(0, 1)
    out = []
    for f in range(n):
        t = f / n
        a, b = TAU * t, TAU * (t + 0.5)
        if what == "cook":                                                    # (the wok's pushed away, and thrown back; the other hand stirs, or reaches)
            toss = max(0.0, math.sin(a * 3)) if t < 0.67 else 0.0
            p = {"armR": 34 + 9 * math.sin(a * 3), "elbowR": 66 - 14 * math.sin(a * 3 + 0.7), "raiseR": 12, "twistR": 16 + 6 * math.sin(a * 3),
                 "armL": 40 + 12 * math.sin(a * 2), "elbowL": 70 - 12 * math.sin(a * 2 + 1.0), "raiseL": 12 + 8 * math.sin(a * 2), "twistL": 12,
                 "chest": (6 * math.sin(a), 13 + 4 * toss, 3 * math.sin(a)), "head": (12 * math.sin(a), 12 - 22 * float(ease(math.sin(a - 1.9), 0.55, 0.95)), 0), "hips": (4 * math.sin(a), 0, 0)}
        elif what == "drum":                                                  # (on buckets, sat down)
            l, r_ = abs(math.sin(a * 4)), abs(math.sin(a * 4 + math.pi / 2))
            p = {**STANCE["sit"], "armL": 26 + 18 * l, "elbowL": 58 + 34 * l, "twistL": 10 + 12 * math.sin(a), "raiseL": 12, "armR": 26 + 18 * r_, "elbowR": 58 + 34 * r_, "twistR": 10 - 12 * math.sin(a), "raiseR": 12,
                 "chest": (8 * math.sin(a), 12 + 4 * math.sin(a * 4), 4 * math.sin(a * 2)), "head": (-8 * math.sin(a), 4 + 11 * abs(math.sin(a * 2)), 6 * math.sin(a * 2))}
        elif what == "eat":                                                   # (sat at the counter: a bite, a look about)
            k = float(ease(math.sin(a), 0.2, 0.9))
            p = {**STANCE["sit"], "armR": 40 + 14 * k, "elbowR": 62 + 66 * k, "twistR": 26, "raiseR": 10 + 14 * k, "armL": 44, "elbowL": 48, "twistL": 14, "chest": (4 * math.sin(a), 17 - 6 * k, 2 * math.sin(b)),
                 "head": (26 * float(ease(math.sin(a + 3.6), 0.3, 0.9)), 14 - 12 * k, 0)}
        elif what == "talk":                                                  # (hands going)
            p = {**STANCE["stand"], "armR": 30 + 18 * math.sin(a * 2 + o), "elbowR": 76 + 20 * math.sin(a * 3), "raiseR": 12 + 10 * math.sin(a), "twistR": 14 + 14 * math.sin(a * 2),
                 "armL": 14 + 16 * max(0.0, math.sin(b)), "elbowL": 40 + 40 * max(0.0, math.sin(b)), "raiseL": 12, "chest": (10 * math.sin(a), 4 + 2 * math.sin(a * 2), 3 * math.sin(a)), "head": (-6 * math.sin(a), 5 * math.sin(a * 3), 5 * math.sin(b)),
                 "hips": (0, 0, 3 * math.sin(a)), "outL": 5, "outR": 5, "kneeL": 5 * max(0.0, math.sin(a)), "kneeR": 5 * max(0.0, math.sin(b))}
        elif what == "nod":                                                   # (who's being talked to)
            p = {**STANCE[["fold", "pockets", "hips"][seed % 3]], "head": (8 * math.sin(a), 7 * max(0.0, math.sin(a * 3)) * (math.sin(a) > 0) + 2, 4 * math.sin(b)), "chest": (4 * math.sin(a), 1 + 2 * math.sin(b), 3 * math.sin(a)),
                 "hips": (0, 0, 4 * math.sin(b)), "outL": 6, "outR": 6}
        elif what == "hammer":                                                # (up slowly, down hard)
            k = (t * 3) % 1.0
            u = float(ease(k, 0.0, 0.62)) if k < 0.66 else 1 - (k - 0.66) / 0.16 if k < 0.82 else 0.0
            p = {"armR": 46 + 74 * u, "elbowR": 44 + 52 * u, "raiseR": 12, "twistR": 8, "armL": 44, "elbowL": 44, "raiseL": 10, "twistL": 22, "chest": (-8 * u, 24 - 12 * u, 0), "head": (0, 8 + 6 * (1 - u), 0),
                 "thighL": 20, "kneeL": 26, "thighR": -10, "kneeR": 12, "footR": -10}
        elif what == "sweep":
            k = math.sin(a * 2)
            p = {"armR": 24 + 8 * k, "elbowR": 18, "raiseR": 12, "twistR": 16 + 14 * k, "armL": 30 - 8 * k, "elbowL": 66, "raiseL": 6, "twistL": 60 + 12 * k, "chest": (16 * k, 18, 0), "hips": (6 * k, 0, 0), "head": (-8 * k, 10, 0),
                 "thighL": 10 + 5 * k, "kneeL": 12, "thighR": -8 - 5 * k, "kneeR": 9}
        elif what == "dance":
            k = math.sin(a * 2)
            p = {"armR": 60 + 40 * k, "elbowR": 90 - 20 * k, "raiseR": 26, "armL": 60 - 40 * k, "elbowL": 90 + 20 * k, "raiseL": 26, "chest": (18 * k, 4, 6 * math.sin(a * 4)), "hips": (-16 * k, 0, 8 * k), "head": (10 * k, -3, -6 * k),
                 "kneeL": 16 + 14 * k, "thighL": 12 + 9 * k, "kneeR": 16 - 14 * k, "thighR": 12 - 9 * k, "outL": 7, "outR": 7}
        elif what == "fish":
            k = float(ease(math.sin(a), 0.86, 0.99))
            p = {"armR": 30 + 26 * k, "elbowR": 62 + 20 * k, "raiseR": 6, "twistR": 16, "armL": 34 + 18 * k, "elbowL": 66, "raiseL": 2, "twistL": 34, "chest": (5 * math.sin(a), 6 - 10 * k, 2 * math.sin(b)), "head": (10 * math.sin(b), 8, 0), "outL": 6, "outR": 6}
        elif what == "chant":                                                 # (arms spread and up, and bowed again)
            k = 0.5 - 0.5 * math.cos(a)
            p = {**both(arm=30 + 96 * k, elbow=52 - 26 * k, twist=10, **{"raise": 12 + 34 * k}), "chest": (0, 20 - 28 * k, 3 * math.sin(a)), "head": (0, 20 - 40 * k, 0)}
        elif what == "read":
            p = {**STANCE["book"], "head": (12 * math.sin(a), 22 + 4 * math.sin(a * 2), 0), "chest": (3 * math.sin(a), 6 + 2 * math.sin(b), 2 * math.sin(a)), "hips": (0, 0, 4 * math.sin(a)), "outL": 5, "outR": 5}
        elif what == "deal":                                                  # (cards out to everybody, one after the other)
            k = (t * 6) % 1.0
            u = math.sin(math.pi * min(1.0, k / 0.7))
            p = {"armR": 34 + 34 * u, "elbowR": 88 - 60 * u, "raiseR": 6, "twistR": 40 - 60 * u * (t - 0.4), "armL": 30, "elbowL": 84, "raiseL": 4, "twistL": 34, "chest": (14 * (0.5 - t) * 2 * math.sin(math.pi * t), 12, 0), "head": (24 * math.sin(a), 12, 0)}
        elif what == "crank":                                                 # (a wheel, a winch, a pump)
            p = {"armR": 52 + 20 * math.sin(a * 2), "elbowR": 52 - 22 * math.cos(a * 2), "raiseR": 6, "twistR": 12, "armL": 52 + 20 * math.sin(a * 2 + math.pi), "elbowL": 52 - 22 * math.cos(a * 2 + math.pi), "raiseL": 6, "twistL": 12,
                 "chest": (8 * math.sin(a * 2), 22 + 5 * math.cos(a * 2), 0), "head": (0, 2, 0), "thighL": 18, "kneeL": 24, "thighR": -12, "kneeR": 14, "footR": -8}
        elif what == "write":                                                 # (a board, a page: what's been read off the dials)
            p = {"armL": 28, "elbowL": 88, "raiseL": 4, "twistL": 30, "armR": 36 + 3 * math.sin(a * 5), "elbowR": 84 + 5 * math.sin(a * 7), "raiseR": 4, "twistR": 34 + 7 * math.sin(a * 3), "head": (16 * float(ease(math.sin(a), 0.5, 0.9)), 18 - 24 * float(ease(math.sin(a), 0.5, 0.9)), 0),
                 "chest": (3 * math.sin(a), 6, 2 * math.sin(b)), "outL": 5, "outR": 5, "hips": (0, 0, 4 * math.sin(a))}
        elif what == "dig":
            k = (t * 2) % 1.0
            u = float(ease(k, 0.05, 0.35)) - float(ease(k, 0.55, 0.85))
            p = {"armR": 52 - 20 * u, "elbowR": 30 + 40 * u, "raiseR": 6, "twistR": 26, "armL": 40 + 24 * u, "elbowL": 34 + 34 * u, "raiseL": 4, "twistL": 10 + 26 * u, "chest": (22 * u - 8, 40 - 22 * u, 0), "head": (0, 6, 0),
                 "thighL": 34 - 10 * u, "kneeL": 40 - 14 * u, "thighR": -6, "kneeR": 18, "footR": -12}
        elif what == "wipe":                                                  # (a glass, a cup: round and round, held up to the light, round again)
            up = float(ease(math.sin(a), 0.80, 0.97))
            p = {"armL": 34 + 46 * up, "elbowL": 86 - 20 * up, "raiseL": 6, "twistL": 30 - 6 * up, "armR": 36 + 5 * math.sin(a * 6) * (1 - up) + 34 * up, "elbowR": 88 + 9 * math.cos(a * 6) * (1 - up) - 6 * up, "raiseR": 6, "twistR": 40 - 10 * up,
                 "head": (10 * math.sin(b) * (1 - up), 17 - 26 * up, 4 * up), "chest": (4 * math.sin(a), 5 - 5 * up, 2 * math.sin(b)), "hips": (0, 0, 3 * math.sin(a)), "outL": 5, "outR": 5}
        elif what == "wrench":                                                # (down by an engine: a turn, a look, a turn)
            k = math.sin(a * 4) * float(ease(math.sin(a + 0.5), -0.5, 0.1))
            p = {**STANCE["crouch"], "armR": 62 + 14 * k, "elbowR": 40 - 16 * k, "raiseR": 10, "twistR": 10 + 10 * k, "armL": 56, "elbowL": 44, "raiseL": 6, "twistL": 16, "chest": (6 * k, 26, 0), "head": (14 * float(ease(math.sin(b), 0.4, 0.9)), -2 + 6 * math.sin(a), 6)}
        elif what == "sort":                                                  # (what's in one hand goes into the boxes in front of them, one here, one there)
            k = (t * 3) % 1.0
            g, u = ((128, 16, 18), (92, 22, -10), (112, 14, 4))[int(t * 3) % 3], float(ease(k, 0.22, 0.52)) - float(ease(k, 0.68, 0.96))
            p = {"armL": 32, "elbowL": 88, "raiseL": 4, "twistL": 34, "armR": 36 + (g[0] - 36) * u, "elbowR": 92 + (g[1] - 92) * u, "raiseR": 5 + 10 * u, "twistR": 42 + (g[2] - 42) * u, "chest": (6 * u * (1 if g[2] > 0 else -1), 5 - 7 * u, 2 * math.sin(a)),
                 "head": (8 * u * (1 if g[2] > 0 else -1), 20 - 32 * u, 0), "hips": (0, 0, 3 * math.sin(a)), "footL": -10 * u if g[0] > 120 else 0, "footR": -10 * u if g[0] > 120 else 0, "outL": 5, "outR": 5}
        elif what in ("sip", "sipsit"):                                       # (at a bar, on a sofa: a drink now and then, a look round)
            k = float(ease(math.sin(a), 0.45, 0.92))
            p = {**(STANCE["sit"] if what == "sipsit" else {"outL": 6, "outR": 6, "hips": (0, 0, 4 * math.sin(b))}), "armR": 34 + 40 * k, "elbowR": 74 + 52 * k, "raiseR": 10 + 8 * k, "twistR": 24, "armL": 36 if what == "sipsit" else -10, "elbowL": 52, "raiseL": 10, "twistL": 20,
                 "chest": (5 * math.sin(a + 2), 6 - 8 * k, 2 * math.sin(b)), "head": (24 * float(ease(math.sin(a + 3.4), 0.2, 0.8)) - 8 * math.sin(a), 4 - 14 * k, 3 * math.sin(b))}
        elif what == "talksit":
            p = {**STANCE["sit"], "armR": 42 + 18 * math.sin(a * 2 + o), "elbowR": 66 + 20 * math.sin(a * 3), "raiseR": 12 + 8 * math.sin(a), "twistR": 14 + 12 * math.sin(a * 2), "armL": 34, "elbowL": 52 + 16 * max(0.0, math.sin(b)), "raiseL": 10, "twistL": 18,
                 "chest": (8 * math.sin(a), 8 + 3 * math.sin(a * 2), 3 * math.sin(a)), "head": (-8 * math.sin(a), 4 * math.sin(a * 3), 5 * math.sin(b))}
        elif what == "readsit":
            p = {**STANCE["sit"], "armR": 34, "elbowR": 78, "raiseR": 6, "twistR": 26 - 16 * float(ease(math.sin(a), 0.93, 0.995)), "armL": 34, "elbowL": 78, "raiseL": 6, "twistL": 26, "chest": (2 * math.sin(a), 2 + math.sin(b), 0), "head": (10 * math.sin(a), 22 + 3 * math.sin(a * 2), 0)}
        elif what == "wrap":                                                  # (hands, before a fight: sat down, the tape going round)
            p = {**STANCE["sit"], "armL": 38, "elbowL": 74, "raiseL": 8, "twistL": 34, "armR": 40 + 9 * math.sin(a * 4), "elbowR": 76 + 11 * math.cos(a * 4), "raiseR": 10, "twistR": 30 + 8 * math.sin(a * 4 + 1), "chest": (3 * math.sin(a), 24 + 2 * math.sin(b), 0),
                 "head": (0, 12 - 26 * float(ease(math.sin(a), 0.75, 0.97)), 0)}
        elif what == "gavel":                                                 # (who'll give more? you, sir? going once... sold)
            k = float(ease(t, 0.70, 0.78)) - float(ease(t, 0.80, 0.83)) if t < 0.84 else 0.0
            j = float(ease(t, 0.05, 0.14)) - float(ease(t, 0.52, 0.64))
            sweep = -26 + 52 * float(ease(t, 0.16, 0.48))
            p = {"armR": 44 + 62 * k, "elbowR": 62 + 24 * k, "raiseR": 10, "twistR": 14, "armL": 40 + 44 * j, "elbowL": 56 - 44 * j, "raiseL": 10 + 14 * j, "twistL": 12 - 14 * j, "chest": (sweep * 0.5 * j, 9 - 6 * j - 8 * k, 0), "head": (sweep * j, -2 + 8 * k, 4 * math.sin(a * 3)), "outL": 4, "outR": 4}
        elif what == "bid":                                                   # (sat in the rows: an arm goes up, and thinks better of it)
            k = float(ease(t, 0.30, 0.42)) - float(ease(t, 0.62, 0.76))
            p = {**STANCE["sit"], "armR": 34 + 126 * k, "elbowR": 54 - 36 * k, "raiseR": 10 + 10 * k, "chest": (4 * math.sin(a), 8 - 7 * k, 2 * math.sin(b)), "head": (12 * math.sin(a), -2 - 4 * k, 3 * math.sin(b))}
        elif what == "stamp":                                                 # (letters on a desk: one, ink, thump)
            k = (t * 3) % 1.0
            u = float(ease(k, 0.05, 0.40)) - float(ease(k, 0.46, 0.60))
            p = {"armR": 40 + 30 * u, "elbowR": 58 + 40 * u, "raiseR": 8, "twistR": 22 - 20 * u, "armL": 40 + 5 * math.sin(a * 3), "elbowL": 62 - 14 * math.sin(a * 3), "raiseL": 8, "twistL": 24 + 14 * math.sin(a * 3), "chest": (4 * math.sin(a * 3), 22 - 4 * u, 0), "head": (-6 * math.sin(a * 3), 16, 0)}
        elif what == "count":                                                 # (notes from one hand to the other)
            k = abs(math.sin(a * 6))
            p = {"armL": 34, "elbowL": 82, "raiseL": 6, "twistL": 32, "armR": 38 + 5 * k, "elbowR": 84 - 12 * k, "raiseR": 6, "twistR": 42 - 18 * k, "chest": (3 * math.sin(a), 12, 2 * math.sin(b)), "head": (6 * math.sin(a), 22 - 18 * float(ease(math.sin(b), 0.85, 0.99)), 0), "outL": 5, "outR": 5}
        elif what == "warm":                                                  # (hands to a fire, rubbed, and held out again)
            k = float(ease(math.sin(a), 0.1, 0.7))
            p = {**both(arm=52 - 8 * k, elbow=36 + 40 * k, twist=8 + 26 * k, **{"raise": 10 - 5 * k}), "chest": (4 * math.sin(a), 12, 2 * math.sin(b)), "head": (12 * math.sin(b), 12 + 3 * math.sin(a), 0), "hips": (0, 0, 4 * math.sin(a)), "outL": 6, "outR": 6}
            p["armR"] += 7 * k * math.sin(a * 6)
            p["armL"] -= 7 * k * math.sin(a * 6)
        elif what == "stoke":                                                 # (down by the hearth with a poker)
            k = max(0.0, math.sin(a * 3)) * (t < 0.67)
            p = {**STANCE["crouch"], "armR": 54 + 18 * k, "elbowR": 46 - 32 * k, "raiseR": 6, "twistR": 8, "armL": 34, "elbowL": 60, "raiseL": 10, "twistL": 24, "chest": (4 * k, 22 + 6 * k, 0), "head": (0, -8 + 4 * k, 3 * math.sin(a))}
        elif what == "box":                                                   # (a boxer keeping warm)
            p = boxer(f, n, [(round(n * k), b_) for k, b_ in ((0.06, "jab"), (0.14, "jab"), (0.24, "cross"), (0.48, "jab"), (0.56, "body"), (0.66, "hook"), (0.76, "cross"))], [(round(n * 0.36), 1), (round(n * 0.90), -1)])
        else:
            raise KeyError(what)
        out.append(p)
    return out


def crew_of(seed, colours, season="", old=False):
    """Somebody out of a crowd: what they have on, in their crew's colours. → wear"""
    r = random.Random(seed * 77 + 5)
    c = r.choice(colours)
    dark = lambda: r.choice(("1c1c24", "2c2a32", "24303c", "3c2c2c", "302838"))      # noqa: E731
    w = {"sex": int(r.random() < 0.42), "tall": r.uniform(0.95, 1.05), "legs": r.choice(("16161c", "1c2434", "2c241c", "24242c")), "shirt": r.choice(("8c857a", "2c2c34", c))}
    sort = r.choice(("hood", "jacket", "coat", "plaid", "jacket", "bomber"))
    if sort == "hood":
        w.update(top=c if r.random() < 0.6 else dark(), hat="hood" if r.random() < 0.5 else None)
    elif sort == "jacket":
        w.update(top=dark(), shirt=c)
    elif sort == "coat":
        w.update(top=dark() if r.random() < 0.6 else c, hem=0.56, scarf=c if r.random() < 0.5 else None)
    elif sort == "plaid":
        w.update(top=c, pattern="plaid", second=r.choice(("18141c", "d8c8a0")))
    else:
        w.update(top=c, pattern="tweed" if r.random() < 0.3 else None, second=dark())
    if not w.get("hat") and r.random() < 0.55:
        w.update(hat=r.choice(("beanie", "cap", "cap", "brim")), hat_tint=c if r.random() < 0.5 else dark())
    q = random.Random(seed * 53 + 11)                                          # (and what sets them apart: a padded jacket, sleeves of another colour, jeans, a rucksack...)
    if w.get("hat") == "brim" and sort != "coat" and q.random() < 0.6:
        w["hat"] = q.choice(("beanie", "cap", None))
    if sort in ("jacket", "bomber") and q.random() < 0.42:
        w["quilted"] = True
    elif sort in ("jacket", "bomber", "hood") and q.random() < 0.38:
        w["sleeve"] = q.choice(("d8d0c4", "2c2a32", c if w["top"] != c else "d8d0c4"))
    if q.random() < 0.45:
        w.update(jeans=True, legs=q.choice(("2c4468", "24365c", "3c5478", "1c2840")))
    if sort in ("hood", "plaid") and not w.get("hat"):
        w["hooded"] = sort == "hood" or q.random() < 0.4
    if q.random() < 0.13:
        w["pack"] = q.choice((c, "3c4430", "24242c", "6c4c2c"))
    if not w.get("hat") and q.random() < 0.16:
        w["phones"] = q.choice((c, "d8d4cc", "1c1c24"))
    if season == "winter":
        w["mitts"] = q.choice((c, "24242c", "4c3424", "8c8478"))
    if season == "winter":
        w.update(hem=min(w.get("hem", 0.84), 0.60), scarf=w.get("scarf") or r.choice(("a83038", "d8c8a0", "3c6a90", c)))
        if w.get("hat") not in ("hood", "beanie"):
            w.update(hat="beanie", hat_tint=c)
    elif season == "halloween" and r.random() < 0.55:
        w.update(hat=r.choice(("pumpkin", "witch")), cut=None)
        w.pop("hat_tint", None)
    return w
