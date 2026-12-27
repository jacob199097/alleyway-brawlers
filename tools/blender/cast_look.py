# How the people look (cast.py): their faces, hair, beards and shoes, the folds in what they wear, and the things they have on them (glasses, headphones, a
# rucksack). Everything's made on the body as it stands before it's posed: metres, feet on the floor, facing -Y; L is the person's own left (+X).
import math
import random

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import film

TAU = math.tau
FRONT = -math.pi / 2
DROP = (0.0, 0.0393)                                                         # (how much lower a woman's face is on her body than a man's on his)
EYE = (0.0329, -0.1222, 1.5737)
IRIS = ("3c2414", "5c3a1c", "2c4c6c", "3c5c44", "46566a", "2a1a10")

# How somebody's hair can be cut, and what a man's face can have on it (0: his, 1: hers)
CUTS = (("crop", "crop", "quiff", "swept", "buzz", "mohawk", "afro", "dreads", "mop", "bald"), ("bob", "bun", "tail", "long", "long", "afro", "mop", "dreads"))
BEARDS = ("stubble", "stubble", "short", "full", "goatee", "tash", "long")


def ease(x, a, b):
    t = np.clip((np.asarray(x, np.float64) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def hill(x, w):
    return np.exp(-(np.asarray(x) / w) ** 2)


def fold(p):
    """Cloth in folds, one after the other: round on top, a sharp crease between two of them. -0.64 to 0.36."""
    return np.abs(np.sin(np.pi * np.asarray(p))) - 0.64


def lumps(p, seed=0.0):
    """Smooth lumps at each of these places, -1 to 1."""
    p = np.atleast_2d(np.asarray(p, np.float64)) + seed * 17.31
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * (3 - 2 * f)
    out = np.zeros(len(p))
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                n = ((i[:, 0] + dx) * 73856093) ^ ((i[:, 1] + dy) * 19349663) ^ ((i[:, 2] + dz) * 83492791)
                n = ((n ^ (n >> 13)) * 1274126177) & 0x7FFFFFFF
                v = ((n ^ (n >> 15)) & 0xFFFF) / 32767.5 - 1
                out += v * np.abs(1 - dx - f[:, 0]) * np.abs(1 - dy - f[:, 1]) * np.abs(1 - dz - f[:, 2])
    return out


# ── Clothes ──────────────────────────────────────────────────────────────────

def limb_folds(c, joints, is_arm, side, seed, quilted):
    """How far the cloth of a sleeve or a trouser leg stands out in its folds: bunched where it bends and where it ends, hanging loose between."""
    q = c * np.stack([side, np.ones(len(c)), np.ones(len(c))], 1)
    sh, el, ha, kn = (np.array(joints[k]) for k in ("arm", "elbow", "hand", "knee"))
    u1, u2 = (el - sh) / np.linalg.norm(el - sh), (ha - el) / np.linalg.norm(ha - el)
    la = np.linalg.norm(el - sh)
    past = (q - el) @ u2
    on = np.where((past > 0)[:, None], el + past[:, None] * u2, sh + ((q - sh) @ u1)[:, None] * u1)
    w = q - on
    inner = -w[:, 1] / np.maximum(np.linalg.norm(w, axis=1), 1e-4)              # (1: on the side it bends to)
    round_ = np.arctan2(w[:, 0], -w[:, 1])
    d = np.where(past > 0, past, (q - sh) @ u1 - la)
    n = lumps(c * 11, seed)
    n2 = lumps(c * 5, seed + 3)
    arm = 0.011 * hill(d, 0.062) * (0.40 + 0.60 * np.clip(inner, 0, 1)) * fold(d / 0.029 + 0.40 * np.sin(round_ + seed) + 0.45 * n)
    arm += 0.009 * ease(d, 0.07, 0.17) * fold(d / 0.036 + 0.5 * np.sin(round_ * 1.0 + seed * 2) + 0.5 * n)
    arm += 0.006 * ease(d, -0.03, -0.12) * fold((q[:, 2] + 0.55 * w[:, 0]) / 0.062 + 0.8 * n2)
    if quilted:
        arm = 0.3 * arm + 0.017 * (np.abs(np.sin(np.pi * (d + la) / 0.072)) ** 0.55 - 0.5)
    z = c[:, 2]
    mid = np.stack([np.interp(z, (0.083, 0.5, 0.925), [joints[k][i] for k in ("foot", "knee", "thigh")]) for i in (0, 1)], 1)
    v = q[:, :2] - mid
    behind = v[:, 1] / np.maximum(np.linalg.norm(v, axis=1), 1e-4)
    round_ = np.arctan2(v[:, 0], -v[:, 1])
    k = z - kn[2]
    leg = 0.012 * hill(k, 0.070) * (0.45 + 0.55 * np.clip(behind, 0, 1)) * fold(k / 0.033 + 0.45 * np.sin(round_ + seed) + 0.5 * n)
    leg += 0.014 * ease(z, 0.40, 0.15) * fold(z / 0.047 + 0.5 * np.sin(round_ + seed * 3) + 0.55 * n)
    leg += 0.006 * hill(z - 0.70, 0.11) * fold(z / 0.09 + 0.9 * np.cos(round_) + 1.2 * n2)
    x, y = np.abs(c[:, 0]), c[:, 1]
    from_ = np.hypot(x, z - 0.83)                                             # (they pull from the crotch out to the hips)
    leg += 0.007 * hill(from_ - 0.07, 0.07) * (y < 0.02) * fold(np.arctan2(z - 0.83, x + 0.004) * 1.7 + 0.4 * n2)
    leg += 0.013 * ease(z, 0.52, 0.30) + 0.004                                 # (and hang straight past the calf)
    return np.where(is_arm, arm, leg)


def around(c, y0=-0.006, flat=0.86, na=48, z0=0.70, z1=1.46, nz=40):
    """How far out a trunk goes, that far round it and that high: (angle, z) -> metres."""
    x, y, z = c.T
    y = (y - y0) / flat
    a, r = np.arctan2(y, x), np.hypot(x, y)
    g = np.zeros((nz, na))
    ia, iz = ((a / TAU) % 1 * na).astype(int) % na, ((z - z0) / (z1 - z0) * nz).astype(int)
    ok = (iz >= 0) & (iz < nz)
    np.maximum.at(g, (iz[ok], ia[ok]), r[ok])
    for _ in range(3):                                                         # (nothing there: as far as beside it; then smoothed)
        g = np.where(g > 0, g, np.maximum(np.roll(g, 1, 1), np.roll(g, -1, 1)))
    for _ in range(2):
        g = np.maximum(g, (np.roll(g, 1, 1) + 2 * g + np.roll(g, -1, 1)) / 4)
        p = np.pad(g, ((1, 1), (0, 0)), mode="edge")
        g = np.maximum(g, (p[:-2] + 2 * g + p[2:]) / 4)

    def at(a, z):
        u, v = (a / TAU) % 1 * na - 0.5, min(max((z - z0) / (z1 - z0) * nz - 0.5, 0), nz - 1.001)
        i, j = math.floor(u), int(v)
        fu, fv = u - i, v - j
        return (g[j][i % na] * (1 - fu) + g[j][(i + 1) % na] * fu) * (1 - fv) + (g[j + 1][i % na] * (1 - fu) + g[j + 1][(i + 1) % na] * fu) * fv
    return at


# ── Faces ────────────────────────────────────────────────────────────────────

def face_paint(c, sex, beard, made_up):
    """What's on a face: r hair (brows, a beard's shadow), g lips, b what's dark (round the eyes, under the brow)."""
    x, y, z = np.abs(c[:, 0]), c[:, 1], c[:, 2] + DROP[sex]
    front = y < -0.085
    bz = np.interp(x, (0.010, 0.018, 0.030, 0.040, 0.048, 0.057), (1.5905, 1.5935, 1.5985, 1.6010, 1.5990, 1.5935))
    bw = np.interp(x, (0.010, 0.020, 0.036, 0.048, 0.057), (0.0036, 0.0050, 0.0044, 0.0030, 0.0012)) * (0.95 if sex else 1.35)
    brow = ease(bw * 1.25 - np.abs(z - bz), 0.0, 0.0016) * ease(x, 0.007, 0.012) * ease(x, 0.060, 0.054) * front
    mouth = 1.5045 - 6.0 * x * x
    full = np.maximum(0.0, 1.0 - (x / 0.0262) ** 2) ** 0.55
    lips = ease(np.where(z > mouth, 0.0080, 0.0105) * full - np.abs(z - mouth), -0.0004, 0.0016) * (y < -0.125) * (x < 0.0262)
    line_ = ease(np.abs(z - mouth), 0.0017, 0.0005) * (x < 0.027) * (y < -0.12)
    jaw = ease(1.535 - z - 0.35 * np.maximum(0.0, 0.05 - x), -0.004, 0.012) * ease(z, 1.425, 1.45) * ease(-y, 0.0, 0.03)
    over = ease(1.533 - z, 0, 0.006) * (x < 0.034) * (y < -0.12)
    shadow = np.maximum(np.where((x > 0.026) | (z < 1.492), jaw, 0.0), over) * (1 - lips)
    much = {None: 0.0, "stubble": 0.50, "short": 0.80, "full": 0.85, "long": 0.85, "goatee": 0.25, "tash": 0.12}[beard]
    dx, dz = x - EYE[0], z - EYE[2]
    ring = np.hypot(dx / 0.0165, (dz + 0.0010) / 0.0078)
    lid = ease(ring, 1.75, 1.10) * front * np.where(dz > -0.001, 1.0, 0.45 + 0.4 * made_up)
    socket = hill(np.hypot(dx, (dz - 0.004) * 1.5), 0.020) * front * (0.35 + 0.35 * made_up)
    nose = hill(np.hypot(x - 0.0075, (z - 1.5325) * 1.6), 0.0045) * (y < -0.135)
    dark = np.maximum.reduce([lid * 0.9, socket, line_ * 0.85, nose * 0.7])
    return np.stack([np.maximum(brow * 0.95, shadow * much), lips * (0.95 if made_up else 0.55 if sex else 0.35), dark, np.ones(len(c))], 1).astype(np.float32)


def skin(name, tint, hair, lips="8c2c34"):
    """Skin: what's painted on it (face_paint), and a little of the light that goes into it."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    s = film.Nodes(m.node_tree)
    s.n.clear()
    at = s.new("Attribute", attribute_name="rest").outputs["Vector"]
    on = s.split(s.new("Attribute", attribute_name="paint").outputs["Color"])
    b = s.new("BsdfPrincipled")
    p = s.new("NewGeometry").outputs["Pointiness"]
    shade = s.mul(s.add(0.82, s.mul(s.noise(at, 14.0, 4), 0.34)), s.step(p, 0.44, 0.50, 0.72, 1.0))
    col = s.vec("SCALE", film.lin(tint), shade)
    col = s.mix(s.mul(on[1], 0.8), col, film.lin(lips))
    col = s.mix(on[0], col, s.vec("SCALE", film.lin(hair), 0.8))
    col = s.vec("SCALE", col, s.step(on[2], 0.0, 1.0, 1.0, 0.12))
    s.put(b.inputs["Base Color"], col)
    s.put(b.inputs["Roughness"], s.step(s.noise(at, 60.0, 3), 0.3, 0.7, 0.42, 0.60))
    b.inputs["Subsurface Weight"].default_value = 0.10
    b.inputs["Subsurface Radius"].default_value = (0.012, 0.005, 0.003)
    b.inputs["Subsurface Scale"].default_value = 1.0
    u = s.new("Bump")
    u.inputs["Strength"].default_value, u.inputs["Distance"].default_value = 0.35, 0.003
    s.put(u.inputs["Height"], s.add(s.noise(at, 90.0, 3), s.mul(on[0], s.mul(s.noise(at, 700.0, 2), 1.4))))
    s.put(b.inputs["Normal"], u.outputs[0])
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])
    return m


def eyeball(name, iris, ze):
    """An eye: its white, its iris, the pupil and the light in it, all by where they are on it."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    s = film.Nodes(m.node_tree)
    s.n.clear()
    x, y, z = s.split(s.new("Attribute", attribute_name="rest").outputs["Vector"])[:3]
    off = lambda ax, az: s.math("SQRT", s.add(s.math("POWER", s.math("ABSOLUTE", s.sub(ax[0], ax[1])), 2.0), s.math("POWER", s.math("ABSOLUTE", s.sub(z, az)), 2.0)))      # noqa: E731
    far = off((s.math("ABSOLUTE", x), EYE[0]), ze - 0.0006)
    col = s.mix(s.step(far, 0.0076, 0.0066), film.lin("ccc4b8"), film.lin("14100e"))
    col = s.mix(s.step(far, 0.0066, 0.0058), col, film.lin(iris))
    col = s.mix(s.step(far, 0.0032, 0.0025), col, (0.002, 0.002, 0.002))
    b = s.new("BsdfPrincipled")
    s.put(b.inputs["Base Color"], col)
    b.inputs["Roughness"].default_value = 0.12
    lit = s.step(off((s.sub(x, 0.0025), s.mul(s.math("SIGN", x), EYE[0])), ze + 0.0026), 0.0021, 0.0014)
    s.put(b.inputs["Emission Color"], (1.0, 1.0, 1.0))
    s.put(b.inputs["Emission Strength"], s.mul(lit, 0.55))
    s.t.links.new(b.outputs[0], s.new("OutputMaterial").inputs[0])
    return m


def eyes(a, r):
    ze = EYE[2] - DROP[a.wear["sex"]]
    m = a._mat(eyeball("eye", a.wear.get("eyes") or r.choice(IRIS), ze))
    for e in (1, -1):
        n, k = 16, 10
        co = [(EYE[0] * e + 0.0119 * math.sin(math.pi * j / k) * math.cos(TAU * i / n), EYE[1] - 0.0119 * math.cos(math.pi * j / k), ze + 0.0119 * math.sin(math.pi * j / k) * math.sin(TAU * i / n)) for j in range(k + 1) for i in range(n)]
        a._add(co, "head", [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(k) for i in range(n)], m)


# ── Hair ─────────────────────────────────────────────────────────────────────

def on_head(c, sex):
    """Where hair grows, on the head (of points on it)."""
    x, y, z = np.abs(c[:, 0]), c[:, 1], c[:, 2] + DROP[sex]
    brow = 1.617 + 0.010 * ease(x, 0.030, 0.050) - 0.055 * ease(x, 0.055, 0.074)      # (the hairline: up from the temples, down before the ears)
    return ((z > brow) & (y > -0.125)) | ((z > 1.535) & (y > 0.006) & (x < 0.080)) | ((z > 1.578) & (y > -0.040))


class Hair:
    """Locks of it, each a tapering ridge that lies along the skull and falls from there."""

    def __init__(self, a, head, faces, seed):
        self.a, self.r = a, random.Random(seed)
        self.tree = BVHTree.FromPolygons([tuple(p) for p in head], faces)
        self.co, self.fa = [], []

    def roots(self, pts, apart):
        """Some of those points, no nearer to each other than that."""
        pts = [tuple(p) for p in pts]
        self.r.shuffle(pts)
        seen, out = {}, []
        for p in pts:
            k = tuple(int(math.floor(v / apart)) for v in p)
            if any((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 + (q[2] - p[2]) ** 2 < apart * apart
                   for i in (-1, 0, 1) for j in (-1, 0, 1) for l in (-1, 0, 1) for q in seen.get((k[0] + i, k[1] + j, k[2] + l), ())):
                continue
            seen.setdefault(k, []).append(p)
            out.append(Vector(p))
        return out

    def lock(self, p, way, long_, wide, lift=0.008, fall=0.0, clear=0.004, steps=5, curl=0.0, fat=0.30, out_at=None, hug=False, aim=None, stand=0.0):
        """One: from p, that way. fall: how soon it hangs straight down; clear: how far off the skull it lies; out_at(z): how far from the neck it has to
        stay lower down; hug: it never leaves the skull; aim: where it's drawn to; stand: how much of it goes straight up."""
        hit = self.tree.find_nearest(p)
        n = hit[1] if hit[0] else Vector((0, 0, 1))
        if n.dot(p - Vector((0, 0.0, 1.60))) < 0:
            n = -n
        d = Vector(way) - n * Vector(way).dot(n)
        d = ((d if d.length > 1e-4 else Vector((0, 0.4, -1))).normalized() + n * stand).normalized()
        q, co, turn = p + n * 0.002, [], self.r.uniform(0, TAU)
        for i in range(steps + 1):
            t = i / steps
            near = self.tree.find_nearest(q)
            up = n
            if near[0]:
                up = near[1] if near[1].dot(q - Vector((0, 0.0, 1.58))) > 0 else -near[1]
                off = (q - near[0]).dot(up)
                want = clear + lift * math.sin(math.pi * min(1.0, 0.18 + t * 0.95))
                if off < want or hug:
                    q = q + up * (want - off)
                if hug:
                    to = (aim - q) if aim else d
                    to = to - up * to.dot(up)
                    d = to.normalized() if to.length > 1e-4 else d
            if out_at and q.z < 1.50:
                far = out_at(q.z)
                flat = math.hypot(q.x, q.y - 0.01)
                if flat < far:
                    q.x, q.y = q.x * far / max(flat, 1e-3), 0.01 + (q.y - 0.01) * far / max(flat, 1e-3)
            side = d.cross(up)
            side = (side if side.length > 1e-3 else Vector((1, 0, 0))).normalized()
            w = wide * (0.55 + 0.45 * min(1.0, t * 4)) * (1 - t ** 2.6) ** 0.8 + 0.0006
            swing = side * curl * math.sin(turn + t * 7)
            co += [q + swing - side * w / 2, q + swing + up * w * fat, q + swing + side * w / 2]
            d = (d + Vector((0, 0, -1)) * fall * (0.3 + t) + side * self.r.uniform(-0.10, 0.10)).normalized()
            q = q + d * long_ / steps
        k = len(self.co)
        self.co += co
        for i in range(steps):
            b = k + i * 3
            self.fa += [(b, b + 1, b + 4, b + 3), (b + 1, b + 2, b + 5, b + 4)]

    def cord(self, p, way, long_, rad, fall=0.6, clear=0.006, steps=9, out_at=None, n=6):
        """A dreadlock: round, and as thick all the way down."""
        d, q, rows = Vector(way).normalized(), p.copy(), []
        for i in range(steps + 1):
            near = self.tree.find_nearest(q)
            if near[0]:
                up = near[1] if near[1].dot(q - Vector((0, 0.0, 1.58))) > 0 else -near[1]
                off = (q - near[0]).dot(up)
                if off < clear + rad:
                    q = q + up * (clear + rad - off)
            if out_at and q.z < 1.50:
                far, flat = out_at(q.z), math.hypot(q.x, q.y - 0.01)
                if flat < far:
                    q.x, q.y = q.x * far / max(flat, 1e-3), 0.01 + (q.y - 0.01) * far / max(flat, 1e-3)
            rows.append(q.copy())
            d = (d + Vector((0, 0, -1)) * fall + Vector((self.r.uniform(-1, 1), self.r.uniform(-1, 1), 0)) * 0.10).normalized()
            q = q + d * long_ / steps
        k = len(self.co)
        for i, q in enumerate(rows):
            d = (rows[min(i + 1, steps)] - rows[max(i - 1, 0)]).normalized()
            u = d.cross(Vector((0.3, 1, 0.1))).normalized()
            v = d.cross(u)
            for j in range(n):
                self.co.append(q + (u * math.cos(TAU * j / n) + v * math.sin(TAU * j / n)) * rad * (1.0 + 0.16 * math.sin(i * 2.4)) * (0.5 if i == steps else 1))
        self.fa += [(k + i * n + j, k + i * n + (j + 1) % n, k + (i + 1) * n + (j + 1) % n, k + (i + 1) * n + j) for i in range(steps) for j in range(n)]

    def done(self, mat):
        if self.co:
            self.a._add([tuple(c) for c in self.co], "head", self.fa, mat)


def hair(a, w, head, faces, mat, seed):
    """All of somebody's hair and beard. head: the bare head's points and faces (before anything's put on)."""
    r = random.Random(seed * 13 + 1)
    h = Hair(a, head, faces, seed)
    sex, cut, hat = w["sex"], w["cut"], w["hat"]
    d, crown = DROP[sex], a.crown
    grows = head[on_head(head, sex)]
    out_at = lambda z: 0.098 + 0.055 * float(ease(z, 1.50, 1.36))             # noqa: E731  (round the neck, and over the collar)
    U = r.uniform
    if hat == "hood":                                                         # (what shows at the front of a hood)
        grows, cut = grows[(grows[:, 1] < -0.070) & (np.abs(grows[:, 0]) < 0.050)], "fringe"
    elif hat in ("pumpkin", "witch"):
        grows = grows[:0] if hat == "pumpkin" else grows[(grows[:, 2] < crown - 0.095)]
    elif hat:
        grows = grows[(grows[:, 2] < crown - 0.088)]
    if cut not in ("bald", "buzz") and len(grows):
        whorl = Vector((0.012, 0.035, crown))
        if cut == "mohawk" and not hat:
            for p in h.roots(grows[(np.abs(grows[:, 0]) < 0.019)], 0.0075):
                back = min(1.0, max(0.0, (p.y + 0.10) / 0.2))
                h.lock(p, (U(-0.06, 0.06), 1.0, 0.0), (0.082 - 0.040 * back) * U(0.85, 1.1), 0.013, 0.0, 0.03, 0.003, 5, stand=2.2 - 1.0 * back)
        elif cut == "afro" and not hat:
            pass                                                               # (that's the scalp itself, puffed up: cast.py _body)
        elif cut == "dreads":
            for p in h.roots(grows, 0.0135):
                to = Vector((p.x * 1.4, p.y - 0.01, 0.0)).normalized()
                if p.y < -0.06 and p.z > crown - 0.075:                          # (off the face)
                    to = Vector((0.9 if p.x > 0 else -0.9, 0.75, 0.1))
                h.cord(p, to + Vector((0, 0.25, 0.05)), U(0.15, 0.22), 0.0062, 0.42, out_at=out_at)
        elif cut in ("bun", "tail"):
            tie = Vector((0, 0.098, crown - (0.055 if cut == "bun" else 0.075)))
            for p in h.roots(grows, 0.0092):
                to = tie - p
                h.lock(p, to, min(0.19, to.length * 1.12), 0.0135, 0.003, 0.0, 0.0045, 8, hug=True, aim=tie)
            if hat:
                tie.z = crown - 0.115
            if cut == "bun":
                for i in range(46):
                    q = Vector((U(-1, 1), U(-0.4, 1), U(-1, 1))).normalized()
                    side = q.cross(Vector((0, 1, 0.2))).normalized()
                    k = len(h.co)
                    for j in range(5):
                        t = (j / 4 - 0.5) * 1.5
                        o = (q * math.cos(t) + side * math.sin(t))
                        c_ = tie + Vector((o.x * 0.037, 0.030 + o.y * 0.035, o.z * 0.037 + 0.010))
                        ax = q.cross(side) * 0.0085 * (1 - abs(t) * 0.9)
                        h.co += [c_ - ax, c_ + o * 0.0045, c_ + ax]
                    h.fa += [f for j in range(4) for f in ((k + j * 3, k + j * 3 + 1, k + j * 3 + 4, k + j * 3 + 3), (k + j * 3 + 1, k + j * 3 + 2, k + j * 3 + 5, k + j * 3 + 4))]
            else:
                for i in range(34):
                    a_ = U(0, TAU)
                    q = tie + Vector((0.016 * math.cos(a_), 0.012, 0.016 * math.sin(a_)))
                    h.lock(q, (0.10 * math.cos(a_), 1.0, 0.05 + 0.10 * math.sin(a_)), U(0.19, 0.27), 0.017, 0.0, 0.62, 0.004, 9, 0.002, stand=4.0, out_at=lambda z: 0.120 + 0.05 * float(ease(z, 1.50, 1.36)))
                a._add([tuple(tie + Vector((0.020 * math.cos(TAU * i / 12) * k_, 0.010 + 0.010 * u, 0.020 * math.sin(TAU * i / 12) * k_))) for u, k_ in ((0, 0.9), (0, 1.1), (1, 1.1), (1, 0.9)) for i in range(12)], "head",
                       [(j * 12 + i, j * 12 + (i + 1) % 12, (j + 1) * 12 + (i + 1) % 12, (j + 1) * 12 + i) for j in range(3) for i in range(12)], a._mat(plain("tie", r.choice(("a82838", "2c6cb0", "d8a030", "1c1c24")), 0.7)))
        elif cut in ("long", "bob"):
            part_ = 0.022 if seed % 2 else -0.018
            tall = 0.26 if cut == "long" else 0.150
            for p in h.roots(grows, 0.0105):
                s = 1 if p.x > part_ else -1
                face = p.y < -0.070
                to = Vector((s * 1.0, 0.35 if not face else 0.75, -0.25)) if p.z > crown - 0.06 else Vector((s * 0.25, 0.40 if p.y < -0.03 else 0.05, -1.0))
                down = p.z - (crown - (0.33 if cut == "long" else 0.225)) + U(-0.02, 0.015)
                h.lock(p, to, max(0.05, min(tall + 0.10, down * 1.12)), U(0.015, 0.021), 0.010, 0.75, 0.0055, 9, 0.0025, out_at=out_at)
        elif cut == "fringe":
            s = 1 if seed % 2 else -1
            for p in h.roots(grows, 0.0105):
                h.lock(p, (s * 0.6, -0.35, -0.55), U(0.022, 0.034), 0.011, 0.006, 0.2, 0.003, 4)
        else:                                                                 # crop, quiff, swept, mop
            for p in h.roots(grows, 0.0080 if cut != "mop" else 0.0098):
                top = float(ease(p.z, crown - 0.075, crown - 0.040))
                from_ = p - whorl
                if hat or cut == "crop":
                    to, l, lift = Vector((from_.x, from_.y * 0.9 - 0.02, -0.03 - 0.10 * (1 - top))), 0.032 + 0.014 * top, 0.004 + 0.004 * top
                elif cut == "mop":
                    to, l, lift = Vector((from_.x * 1.0 + U(-0.03, 0.03), from_.y - 0.03 + U(-0.03, 0.03), -0.06)), U(0.050, 0.075), 0.020
                elif cut == "quiff" and p.y < 0.01 and top > 0.3:
                    f = float(ease(p.y, 0.0, -0.10))
                    to, l, lift = Vector((0.25 * (1 if seed % 2 else -1), 0.9 - 0.5 * f, 0.15 + 1.1 * f)), 0.045 + 0.022 * f, 0.016 + 0.022 * f
                elif cut == "swept":
                    to, l, lift = Vector((p.x * 2.5, 1.0, -0.05 - 0.5 * (1 - top))), 0.055, 0.010 + 0.008 * top
                else:
                    to, l, lift = Vector((p.x * 3, 0.55, -0.8)), 0.020, 0.004
                h.lock(p, to, l * U(0.85, 1.2), U(0.0085, 0.0120) * (1.25 if cut == "mop" else 1.0), lift, 0.25 if cut == "mop" else 0.05, 0.0030, 5, hug=cut in ("crop", "swept") or bool(hat))
    beard = w.get("beard")
    if beard in ("short", "full", "long", "goatee", "tash") and hat != "pumpkin":
        x, y, z = np.abs(head[:, 0]), head[:, 1], head[:, 2] + d
        chin = (z < 1.496 - 0.2 * np.maximum(0, 0.03 - x)) & (z > 1.440) & (y < -0.060) & (x < 0.075)
        cheeks = (z < 1.545 - 0.35 * np.maximum(0, 0.06 - x)) & (z > 1.45) & (y < -0.010) & (x > 0.034) & (x < 0.090)
        tash = (z > 1.514) & (z < 1.529) & (x < 0.027) & (y < -0.13)
        where = {"goatee": chin & (x < 0.026), "tash": tash & False}.get(beard, chin | cheeks)
        l = {"short": 0.018, "full": 0.034, "long": 0.085, "goatee": 0.036}.get(beard, 0.02)
        for p in h.roots(head[where], 0.0072):
            mid = float(ease(abs(p.x), 0.055, 0.0))
            h.lock(p, (p.x * 2.0, -0.35 * mid, -1.0), l * (0.65 + 0.6 * mid) * U(0.85, 1.15), 0.0095, 0.003 + 0.007 * (l > 0.03), 0.5 if l > 0.03 else 0.15, 0.003, 5 if l > 0.05 else 4)
        for p in h.roots(head[tash], 0.0062):
            s = 1 if p.x > 0 else -1
            h.lock(p, (s * 1.0, 0.10, -0.42), U(0.016, 0.022) * (1.35 if beard == "tash" else 1.0), 0.0085, 0.004, 0.1, 0.003, 4)
    h.done(mat)


# ── Shoes ────────────────────────────────────────────────────────────────────

def plain(name, tint, rough=0.5, metal=0.0, glow=0.0):
    import cast
    m = cast.cloth(name, tint, rough, 0.0, metal=metal)
    return m


def shoe(a, foot, k, kind, r, mats):
    """One, round a bare foot (its points): the sole, what's over it, the toe cap, the laces. mats: upper, sole, tread, cap, laces."""
    p = foot[:, :2]
    heel = p[p[:, 1] > p[:, 1].max() - 0.03].mean(0)
    toe = p[p[:, 1] < p[:, 1].min() + 0.03].mean(0)
    d = (toe - heel) / np.linalg.norm(toe - heel)
    s = np.array((-d[1], d[0]))
    t_, l_ = (p - heel) @ d, (p - heel) @ s
    t0, t1 = t_.min() - 0.012, t_.max() + 0.020
    L = t1 - t0
    ball = np.abs(t_ - (t0 + 0.68 * L)) < 0.03
    mid, half = (l_[ball].max() + l_[ball].min()) / 2, (l_[ball].max() - l_[ball].min()) / 2 + 0.006
    boot = kind == "boots"
    T = (0.0, 0.03, 0.09, 0.18, 0.28, 0.38, 0.48, 0.58, 0.68, 0.78, 0.86, 0.93, 0.975, 1.0)
    W = np.interp(T, (0, 0.03, 0.09, 0.2, 0.42, 0.68, 0.80, 0.90, 0.96, 1.0), (0.42, 0.58, 0.70, 0.74, 0.76, 1.0, 0.98, 0.82, 0.58, 0.28)) * half * (1.04 if boot else 1.0)
    H = np.interp(T, (0, 0.05, 0.18, 0.30, 0.42, 0.55, 0.70, 0.82, 0.93, 1.0), (0.060, 0.080, 0.096, 0.098, 0.080, 0.062, 0.048, 0.044, 0.036, 0.016)) + (0.006 if boot else 0.0)
    C = np.interp(T, (0, 0.3, 0.68, 1.0), (0.0, mid * 0.3, mid, mid * 0.8))
    zs = {"boots": 0.032, "trainers": 0.027}.get(kind, 0.018)
    at = lambda t, l, z: (*(heel + d * (t0 + t * L) + s * l), z)                # noqa: E731
    n, co, fa, ma = 13, [], [], []
    for i, t in enumerate(T):
        for j in range(n):
            u = math.pi * j / (n - 1)
            cu, su = math.cos(u), math.sin(u)
            co.append(at(t, C[i] + W[i] * math.copysign(abs(cu) ** 0.72, cu), zs - 0.004 + H[i] * su ** 0.80))
    cap = mats["cap"]
    for i in range(len(T) - 1):
        for j in range(n - 1):
            fa.append((i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j))
            ma.append(cap if T[i] >= 0.78 or (kind == "trainers" and T[i] < 0.09) else mats["upper"])
    fa += [tuple(range(n)), tuple(range((len(T) - 1) * n, len(T) * n))]
    ma += [cap if kind == "trainers" else mats["upper"], cap]
    a._add(co, "foot" + k, fa, ma)
    edge = [(T[i], C[i] + (W[i] + 0.0045)) for i in range(len(T))] + [(T[i], C[i] - (W[i] + 0.0045)) for i in reversed(range(len(T)))]
    e_ = len(edge)
    deep = lambda t: 0.010 if boot and 0.30 < t < 0.42 else 0.0                 # noqa: E731  (a boot's heel stands apart from its sole)
    rows = [(0.0, -0.002), (0.0, 0.0), (0.009, 0.001), (0.009, 0.0), (zs, 0.0), (zs + 0.002, -0.004)]
    co = [at(t + (0.004 if t > 0.5 else -0.004) * (o >= 0), l + math.copysign(o, l - C[0]), z + (deep(t) if z < 0.005 else 0.0)) for z, o in rows for t, l in edge]
    fa = [(j * e_ + i, j * e_ + (i + 1) % e_, (j + 1) * e_ + (i + 1) % e_, (j + 1) * e_ + i) for j in range(len(rows) - 1) for i in range(e_)]
    ma = [mats["tread"] if j < 2 else mats["sole"] for j in range(len(rows) - 1) for i in range(e_)]
    fa.append(tuple(range(e_)))
    ma.append(mats["tread"])
    a.soles += [a.n + i for i in range(e_ * 2)]
    a._add(co, "foot" + k, fa, ma, False)
    if kind != "shoes":                                                       # (laces, across the tongue)
        co, fa = [], []
        for t in ((0.44, 0.50, 0.56, 0.62, 0.68) if kind == "trainers" else (0.40, 0.46, 0.52, 0.58, 0.64)):
            i = np.interp(t, T, range(len(T)))
            w_, h_, c_ = (np.interp(i, range(len(T)), q) for q in (W, H, C))
            for v in (-0.010, 0.010):
                k0 = len(co)
                for q in range(7):
                    u = math.pi * (0.5 + (q / 6 - 0.5) * 0.52)
                    for dt in (-0.0042, 0.0042):
                        co.append(at(t + dt / L * 1.0 + v * (q / 6 - 0.5) * 1.6, c_ + w_ * 1.03 * math.copysign(abs(math.cos(u)) ** 0.72, math.cos(u)), zs - 0.004 + h_ * 1.02 * math.sin(u) ** 0.80 + 0.0035))
                fa += [(k0 + 2 * q, k0 + 2 * q + 1, k0 + 2 * q + 3, k0 + 2 * q + 2) for q in range(6)]
        a._add(co, "foot" + k, fa, mats["laces"])


def tube(a, pts, rows, mat, bone, n=30, ruffle=0.0, seed=0.0, lowest=0.0):
    """A sleeve of cloth round a leg. rows: (how high, how far out from the leg there, how far forward). lowest: below that it's as wide as there."""
    co = []
    for z, out, fwd in rows:
        by = max(z, lowest)
        near = pts[np.abs(pts[:, 2] - by) < 0.013]
        mid = (near[:, :2].max(0) + near[:, :2].min(0)) / 2
        q = near[:, :2] - mid
        ang, far = np.arctan2(q[:, 1], q[:, 0]), np.hypot(q[:, 0], q[:, 1])
        rad = []
        for i in range(n):
            w = np.abs((ang - TAU * i / n + math.pi) % TAU - math.pi)
            rad.append(far[w < TAU / n * 1.6].max() if (w < TAU / n * 1.6).any() else float(np.median(far)))
        rad = [(rad[i - 1] + rad[i] * 2 + rad[(i + 1) % n]) / 4 + out for i in range(n)]
        for i in range(n):
            t = TAU * i / n
            f = 1 + ruffle * math.sin(t * 3 + seed + z * 40) * math.cos(t * 2 + seed)
            co.append((mid[0] + rad[i] * f * math.cos(t), mid[1] - fwd + rad[i] * f * math.sin(t), z))
    a._add(co, bone, [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(rows) - 1) for i in range(n)], mat)


# ── What they have on them ───────────────────────────────────────────────────

def wire(a, pts, rad, mat, bone, closed=False, n=6):
    """Something bent out of wire (or a cable, a strap's edge)."""
    pts = [Vector(p) for p in pts]
    m, co = len(pts), []
    for i, p in enumerate(pts):
        d = (pts[(i + 1) % m] - pts[i - 1]) if closed else (pts[min(i + 1, m - 1)] - pts[max(i - 1, 0)])
        d.normalize()
        u = d.cross(Vector((0.13, 0.21, 1)) if abs(d.z) < 0.9 else Vector((1, 0.2, 0))).normalized()
        v = d.cross(u)
        co += [tuple(p + (u * math.cos(TAU * j / n) + v * math.sin(TAU * j / n)) * rad) for j in range(n)]
    a._add(co, bone, [(i * n + j, i * n + (j + 1) % n, ((i + 1) % m) * n + (j + 1) % n, ((i + 1) % m) * n + j) for i in range(m if closed else m - 1) for j in range(n)], mat)


def cushion(a, at, size, mat, bone, square=0.45, turn=None, n=22, k=14):
    """Something soft and square: a pack, a hood lying on the shoulders."""
    p = lambda v: math.copysign(abs(v) ** square, v)                          # noqa: E731
    co = []
    for j in range(k + 1):
        u = -math.pi / 2 + math.pi * j / k
        for i in range(n):
            t = TAU * i / n
            v = Vector((size[0] * p(math.cos(u)) * p(math.cos(t)), size[1] * p(math.cos(u)) * p(math.sin(t)), size[2] * p(math.sin(u))))
            co.append(tuple(Vector(at) + ((turn @ v) if turn else v)))
    a._add(co, bone, [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(k) for i in range(n)], mat)


def extras(a, w, on, hangs, r):
    """Glasses, headphones, a rucksack, a hood lying on the shoulders. on: where the jacket is (cast.py _wear)."""
    d, crown = DROP[w["sex"]], a.crown
    if w.get("glasses") and w["hat"] != "pumpkin":
        dark = w["glasses"] == "dark"
        m = a._mat(plain("frames", "0c0c10" if dark or r.random() < 0.6 else "a88848", 0.3))
        ze = EYE[2] - d
        for e in (1, -1):
            ring = [(e * EYE[0] + 0.0205 * math.cos(TAU * i / 18), -0.1490 + 0.55 * abs(0.0205 * math.cos(TAU * i / 18) * e + 0.004) ** 1.3 * (1 if math.cos(TAU * i / 18) > 0 else 0.4), ze - 0.001 + 0.0165 * math.sin(TAU * i / 18)) for i in range(18)]
            wire(a, ring, 0.0019, m, "head", True)
            if dark:
                k = len(ring)
                a._add([(e * EYE[0], -0.1500, ze - 0.001)] + ring, "head", [(0, 1 + i, 1 + (i + 1) % k) for i in range(k)], a._mat(plain("lens", "08080c", 0.06)))
            wire(a, [(e * (EYE[0] + 0.0200), -0.1440, ze + 0.004), (e * 0.066, -0.118, ze + 0.005), (e * 0.079, -0.060, ze + 0.004), (e * 0.084, -0.022, ze - 0.002)], 0.0018, m, "head")
        wire(a, [(-0.0130, -0.1500, ze + 0.003), (0, -0.1545, ze + 0.006), (0.0130, -0.1500, ze + 0.003)], 0.0018, m, "head")
    if w.get("phones") and not w["hat"]:
        m, soft = a._mat(plain("phones", w["phones"], 0.35)), a._mat(plain("pads", "18181c", 0.85))
        mid, wide, _ = a.skull
        ear = 1.565 - d
        x_ = wide + 0.012
        wire(a, [(math.cos(math.pi * i / 16) * x_, -0.012, ear + 0.012 + math.sin(math.pi * i / 16) * (crown + 0.018 - ear)) for i in range(17)], 0.0065, m, "head")
        for e in (1, -1):
            cushion(a, (e * (x_ - 0.002), -0.014, ear), (0.012, 0.031, 0.035), soft, "head", 0.75, n=16, k=8)
            cushion(a, (e * (x_ + 0.012), -0.014, ear), (0.009, 0.026, 0.030), m, "head", 0.75, n=16, k=8)
    if w.get("pack") and w["hem"] is not None and not w.get("carry"):
        m = a._mat(cast_cloth("pack", w["pack"], folds=0.7))
        strap = a._mat(cast_cloth("strap", "18181c", folds=0.0))
        cushion(a, (0, 0.262, 1.190), (0.150, 0.082, 0.205), m, "chest", 0.42)
        cushion(a, (0, 0.338, 1.105), (0.112, 0.034, 0.088), m, "chest", 0.42)
        for z in (1.300, 1.185):
            wire(a, [(-0.148, 0.262, z), (-0.110, 0.345, z), (0.110, 0.345, z), (0.148, 0.262, z)], 0.0042, strap, "chest")
        for e in (1, -1):
            a._sheet(on, FRONT + e * 0.62 - 0.115, FRONT + e * 0.62 + 0.115, 1.06, 1.425, 0.017, strap, hangs, 3, 10, None)
    if w.get("hooded") and not w["hat"] and w["hem"] is not None:
        m = a.m["top"]
        n, k, co = 26, 9, []
        for i in range(n + 1):                                               # (rolled back, open at the front)
            t = FRONT + 0.62 + (TAU - 1.24) * i / n
            back = 0.5 - 0.5 * math.cos((i / n) * TAU)
            for j in range(k):
                q = TAU * j / k
                fat = 0.018 + 0.030 * back
                co.append(((0.108 + fat * math.cos(q)) * math.cos(t), 0.004 + 0.032 * back + (0.108 + fat * math.cos(q)) * 1.05 * math.sin(t), 1.458 - 0.030 * back + fat * 1.25 * math.sin(q) + 0.006 * math.sin(t * 5)))
        a._add(co, "chest", [(i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j) for i in range(n) for j in range(k)], m)


def cast_cloth(name, tint, **kw):
    import cast
    return cast.cloth(name, tint, **kw)


def choose(w, seed, given):
    """What nobody said about them, by their number: the cut of their hair, a beard, their shoes, glasses. given: what was said."""
    r = random.Random(seed * 131 + 7)
    sex, hat = w["sex"], w["hat"]
    if "cut" not in given or (w["cut"] is None and hat not in ("pumpkin", "witch", "hood")):
        w["cut"] = r.choice(CUTS[sex])
        if w["cut"] == "bald" and r.random() < 0.5:
            w["cut"] = "buzz"
    if hat and w["cut"] in ("mohawk", "afro", "quiff", "swept", "mop"):
        w["cut"] = "crop" if not sex else "long"
    old = r.random()
    if "beard" not in given:
        w["beard"] = r.choice(BEARDS) if not sex and old < 0.52 and not w["bare"] else None
    if "kicks" not in given:
        w["kicks"] = "boots" if (w["hem"] or 1) < 0.75 and r.random() < 0.7 else r.choice(("trainers", "trainers", "boots", "shoes"))
        if w["kicks"] == "trainers" and "shoes" not in given:
            w["shoes"] = r.choice(("1c1c24", "a82c34", "d8d4cc", "2c4c8c", "3c3c44", "c87828"))
        elif w["kicks"] == "boots" and "shoes" not in given:
            w["shoes"] = r.choice(("1a1412", "3c2618", "0e0e12"))
    if "glasses" not in given and r.random() < 0.16 and hat != "pumpkin":
        w["glasses"] = "clear" if r.random() < 0.7 else "dark"
    return w
