# What the people of Story Mode's cutscenes wear (see body.py and make_cast.py): clothes fitted round the body and
# folded like cloth, hair and beards grown lock by lock, hats, masks and what they carry.
# Every function takes the Person first and leaves its parts with them (p.put).
import math

import bpy
import bmesh
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

import sculpt
from body import bump, ramp, smooth
from make_totems import add, ball, box, curve, lathe, mat, own_place, plate, tube  # noqa: F401

TAU = math.tau


def hum(*v):
    return noise.noise(Vector(v + (0.0,) * (3 - len(v))))


def ridge(x):
    return 1.0 - min(1.0, abs(x) * 2.6)


def covers(p, fn):
    if not hasattr(p, "hidden"):
        p.hidden = []
    p.hidden.append(fn)


def is_hidden(p):
    return lambda i, c: any(f(i, c) for f in getattr(p, "hidden", []))


def sheet(p, rows, material, wrap, bind, thick=0.004, keep=0.6, loc=None, group="Body", uv=1.0):
    """A grid of points becomes cloth: smooth, with an edge as thick as cloth, thinned where it lies flat."""
    bm = bmesh.new()
    lay = bm.verts.layers.float_vector.new("loc")
    grid = []
    for i, r in enumerate(rows):
        line = []
        for k, q in enumerate(r):
            v = bm.verts.new(q)
            v[lay] = loc[i][k] if loc else (0.0, 0.0, 0.0)
            line.append(v)
        grid.append(line)
    for a, b in zip(grid, grid[1:]):
        for k in range(len(a) if wrap else len(a) - 1):
            j = (k + 1) % len(a)
            bm.faces.new((a[k], a[j], b[j], b[k]))
    me = bpy.data.meshes.new(group)
    bm.normal_update()
    # (the right side out: most faces away from the person's middle line, or the limb's)
    mid = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
    s = sum((f.calc_center_median() - Vector((mid.x, mid.y, f.calc_center_median().z))).dot(f.normal) * f.calc_area() for f in bm.faces)
    if s < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    o = bpy.data.objects.new(group, me)
    bpy.context.collection.objects.link(o)
    o["group"] = group
    if uv != 1.0:
        o["uv"] = uv
    if thick:
        sculpt.change(o, "SOLIDIFY", thickness=thick, offset=-1.0, use_rim_only=True, use_even_offset=False)
    if keep < 1.0:
        sculpt.change(o, "DECIMATE", ratio=keep)
    sculpt.use(o)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(70))
    own_place(o)
    return p.put(o, bind)


# ── Round the trunk ──────────────────────────────────────────────────────────

AXIS_Y = -0.012


def outline(p, z, n=72, clamp=None):
    """How far out the body reaches at height z, all the way round (0 is the front)."""
    c = Vector((0, AXIS_Y * p.tall, z))
    out = []
    for k in range(n):
        a = TAU * k / n
        d = Vector((math.sin(a), -math.cos(a), 0))
        hit = p.trunk.ray_cast(c + d * 0.9, -d, 0.895)
        r = 0.9 - hit[3] if hit[0] else 0.0
        if clamp:
            r = min(r, clamp / max(abs(math.sin(a)), 1e-3))
        out.append(r)
    for _ in range(3):      # (cloth bridges the hollows)
        out = [max(out[k], (out[k - 1] + out[(k + 1) % n]) / 2, (out[k - 3] + out[(k + 3) % n]) / 2 * 0.995) for k in range(n)]
    return [(out[k - 1] + 2 * out[k] + out[(k + 1) % n]) / 4 for k in range(n)]


class Trunk:
    """The body's outline from the neck to the floor, measured once, then layered with clothes."""

    def __init__(self, p):
        self.p, self.n = p, 72
        self.top, self.dz = p.j["neck"].z + 0.075 * p.tall, 0.012 * p.tall
        ax = p.j["arm"].x + 0.018 * p.tall
        self.rows = [outline(p, self.top - i * self.dz, self.n, ax) for i in range(int((self.top - 0.02) / self.dz))]

    def r(self, z, a):
        i = max(0.0, min(len(self.rows) - 1.001, (self.top - z) / self.dz))
        k = (a / TAU % 1.0) * self.n
        i0, k0 = int(i), int(k) % self.n
        fi, fk = i - i0, k - int(k)
        g = lambda ii, kk: self.rows[ii][kk % self.n]      # noqa: E731
        return (g(i0, k0) * (1 - fk) + g(i0, k0 + 1) * fk) * (1 - fi) + (g(i0 + 1, k0) * (1 - fk) + g(i0 + 1, k0 + 1) * fk) * fi


def trunk(p):
    if not hasattr(p, "_trunk"):
        p._trunk = Trunk(p)
    return p._trunk


def shell(p, material, top, bottom, gap=0.008, front=None, flare=0.0, hang=0.9, folds=0.006, flutes=0, belt=None, seed=0.0, bind="skin",
          thick=0.005, keep=0.55, torn=0.0, back_split=False, uv=1.0, cols=84):
    """Clothes round the trunk from height top to bottom (on a person 1.7 m tall). front(z): half the width it stands
    open (None: closed). flare: how much wider a metre below the hips. hang: how straight it falls from the chest.
    belt: a height it's pulled in at. torn: how ragged the hem is."""
    t = trunk(p)
    T = p.tall
    top, bottom = (top - p.drop * smooth(top, 1.38, 1.44)) * T, bottom * T
    hip = p.j["hips"].z - 0.03 * T
    n = max(4, int((top - bottom) / (0.0125 * T)))
    chest = [t.r(1.27 * T, TAU * k / 72) for k in range(72)]
    rows, loc = [], []
    for i in range(n + 1):
        z = top - (top - bottom) * i / n
        r, l = [], []
        o = front(z / T) * T if front else 0.0
        for k in range(cols + (1 if front else 0)):
            mean = t.r(z, 0.0) + gap
            a0 = math.asin(min(0.95, o / max(mean, 0.05))) if front else 0.0
            a = a0 + (TAU - 2 * a0) * k / cols
            q = t.r(z, a) + gap * T
            if z < 1.27 * T:
                q = max(q, (chest[int(a / TAU * 72) % 72] + gap * T) * hang * (1.0 if z > hip else 1.0))
            w = 0.0
            if belt is not None:
                w = bump(abs(z - belt * T), 0.13 * T)
                pull = bump(abs(z - belt * T), 0.10 * T)
                q = q + (t.r(z, a) + gap * T * 0.6 - q) * pull
            low = max(0.0, hip - z)
            q += flare * low
            # folds: creases that wander round the middle, pulls above and below a belt, flutes in the skirt
            e = ridge(hum(a * 2.1 + seed * 7, z / T * 11 + a * 1.3, seed)) * smooth(top - z, 0.0, 0.08 * T)
            f = folds * (0.6 * (e - 0.45) + 0.55 * hum(a * 3 + seed, z / T * 6, seed + 3))
            f += folds * 1.3 * w * math.sin(a * 23 + 5 * hum(a * 4, seed))
            if flutes:
                f += 0.05 * low * math.sin(a * flutes + 2.2 * hum(a * 1.7, z * 2.0, seed + 9)) + 0.03 * low * math.sin(a * flutes * 2.3 + 1.0)
            q += f * T
            zz = z
            if torn and i > n - 9:
                k2 = (i - (n - 9)) / 9
                zz = z + torn * T * k2 * max(0.0, hum(a * 5, seed + 4) + 0.5 * hum(a * 17, seed) + 0.1)
            r.append(Vector((math.sin(a) * q, AXIS_Y * T - math.cos(a) * q, zz)))
            l.append((a * 0.16, 0.0, z))
        rows.append(r)
        loc.append(l)
    o = sheet(p, rows, material, front is None, bind, thick * T, keep, loc, uv=uv)
    if front is None:
        covers(p, lambda i, c: p.armshare[i] < 0.5 and bottom + 0.015 * T < c.z < top - 0.012 * T and abs(c.x) < p.j["arm"].x + 0.02 * T)
    else:                                  # (what an open one hides: all but a strip down the front)
        covers(p, lambda i, c: p.armshare[i] < 0.5 and bottom + 0.015 * T < c.z < top - 0.012 * T and abs(c.x) < p.j["arm"].x + 0.02 * T
               and abs(math.atan2(c.x, -(c.y - AXIS_Y * T))) > math.asin(min(0.9, front(c.z / T) * T / 0.1)) + 0.4)
    return o


def edge_strip(p, material, z0, z1, front, wide, gap, out=0.012, rows=26, bind="skin", point=0.0):
    """Lapels (or a trim) lying back over a coat from its front edges: wide(share down) metres across."""
    t = trunk(p)
    T = p.tall
    for m in (1, -1):
        grid = []
        for i in range(rows + 1):
            s = i / rows
            z = (z0 + (z1 - z0) * s) * T
            line = []
            for k in range(7):
                u = k / 6
                x = front(z / T) * T + wide(s) * T * u
                a = math.asin(min(0.98, x / (t.r(z, 0.0) + gap * T + 0.02)))
                q = t.r(z, a) + (gap + 0.008 + out * math.sin(min(1.0, u * 1.25) * math.pi) ** 0.6 * 0.8) * T
                line.append(Vector((m * math.sin(a) * q, AXIS_Y * T - math.cos(a) * q, z + point * T * u * s)))
            grid.append(line)
        o = sheet(p, grid, material, False, bind, 0.004 * T, 1.0)
        fix_front(o)


def fix_front(o):
    """Turn a flat piece's faces toward the front."""
    me = o.data
    if sum(f.normal.y * f.area for f in me.polygons) > 0:
        me.flip_normals()


def collar(p, material, high=0.05, lean=0.02, gap=0.012, open_=0.035, base=1.462, fold=False, points=0.0, thick=0.005):
    """A band standing round the neck from its base, leaning out; fold: turned down again like a shirt's or coat's."""
    t = trunk(p)
    T = p.tall
    base -= p.drop
    n = 48
    prof = [(0.0, 0.0), (0.35, 0.3), (0.7, 0.75), (1.0, 1.0)]
    if fold:
        prof = [(0.0, 0.0), (0.5, 0.25), (0.85, 0.5), (1.0, 0.9), (0.93, 1.35), (0.62, 1.75), (0.25, 2.2), (0.02, 2.6)]
    rows = []
    for h, o in prof:
        line = []
        for k in range(n + 1):
            a0 = open_ / 0.08 * (1.0 + (0.5 * o if fold else 0.35 * h))
            a = a0 + (TAU - 2 * a0) * k / n
            back = 0.5 - 0.5 * math.cos(a)                # 0 at the front, 1 behind
            z = (base - 0.034 * (1 - back) + 0.012 * back) * T
            r = t.r(z + 0.012 * T, a) + gap * T
            edge = points * 0.12 * max(0.0, 1.0 - min(a - a0, TAU - a0 - a) / 0.5) * o
            zz = z + h * high * T * (0.8 + 0.2 * back) - edge * T
            q = r + o * lean * T + edge * 0.4 * T
            line.append(Vector((math.sin(a) * q, AXIS_Y * T - math.cos(a) * q, zz)))
        rows.append(line)
    return sheet(p, rows, material, False, "skin", thick * T, 1.0)


# ── Limbs ────────────────────────────────────────────────────────────────────

def limb(p, side, joints, tree, s0, s1, gap, material, folds=0.005, cuff=0.0, seed=0.0, keep=0.55, reach=0.14, thick=0.004, sides=28, bind="skin", puff=None, inner=False, uv=1.0, cling=0.0042, cap=False):
    """A sleeve or a trouser leg: round the line through the joints, from s0 to s1 metres along it."""
    T = p.tall
    m = 1 if side == "L" else -1
    pts = [Vector((q.x * m, q.y, q.z)) for q in joints]
    lens = [0.0]
    for a, b in zip(pts, pts[1:]):
        lens.append(lens[-1] + (b - a).length)

    def spot(s):
        k = 0
        while k < len(pts) - 2 and s > lens[k + 1]:
            k += 1
        return pts[k] + (pts[k + 1] - pts[k]) * ((s - lens[k]) / (lens[k + 1] - lens[k]))
    bends = lens[1:-1]
    s0, s1 = s0 * T, s1 * T
    n = max(3, int((s1 - s0) / (0.0115 * T)))
    rows, loc, prev = [], [], None
    for i in range(n + 1):
        s = s0 + (s1 - s0) * i / n
        c = (spot(s - 0.03) + spot(s) + spot(s + 0.03)) / 3
        d = (spot(s + 0.05) - spot(s - 0.05)).normalized()
        u = Vector((0, -1, 0))
        u = (u - d * u.dot(d)).normalized()
        w = d.cross(u)
        rs = []
        for k in range(sides):
            a = TAU * k / sides
            v = u * math.cos(a) + w * math.sin(a)
            far = reach * T
            if inner and v.x * m < 0:     # (a thigh: not into the other one)
                far = min(far, (abs(c.x) - 0.002) / max(-v.x * m, 1e-3))
            hit = tree.ray_cast(c + v * far, -v, far)
            rs.append(far - hit[3] if hit[0] else -1.0)
        good = [r for r in rs if r > 0] or [0.05]
        fill = sum(good) / len(good)
        rs = [min(r, fill * 1.3) if r > 0 else fill for r in rs]
        rs = [(rs[k - 1] + rs[k] * 2 + rs[(k + 1) % sides]) / 4 for k in range(sides)]
        if prev:                          # (it hangs from what's above: it can't cling to a wrist or an ankle)
            rs = [max(r, q - cling * T) for r, q in zip(rs, prev)]
        if cap:                           # (the shoulder: no wider than the arm under it)
            k = 1.0 - smooth(s, 0.03 * T, 0.13 * T)
            rs = [r + (min(r, 0.062 * T) - r) * k for r in rs]
        prev = rs
        bend = max([bump(abs(s - b), 0.11 * T) for b in bends] + [0.0])
        end = bump(abs(s1 - s), 0.09 * T)
        line, l = [], []
        for k in range(sides):
            a = TAU * k / sides
            g = gap * (1.0 if not cap else 0.45 + 0.55 * smooth(s, 0.0, 0.13 * T)) + (puff(i / n) if puff else 0.0)
            f = folds * (0.4 + 1.5 * bend + 0.8 * end) * (ridge(hum(math.cos(a) * 1.1 + seed, math.sin(a) * 1.1, s / T * 17 + 2.6 * math.cos(a + seed))) - 0.45)
            f += folds * 0.6 * hum(math.cos(a) * 2 + seed, math.sin(a) * 2, s / T * 9)
            q = rs[k] + (g + f) * T
            if cap and i < 4:             # (a sleeve's head, closing over the shoulder)
                q *= (0.05, 0.66, 0.89, 0.98)[i]
            if cuff and s1 - s < cuff * T:
                q = rs[k] + (g + 0.006) * T
            at_ = c + (u * math.cos(a) + w * math.sin(a)) * q
            if cap and s < 0.12 * T:      # (a sleeve lies on the shoulder, it doesn't stand up off it)
                d2 = at_ - pts[0]
                far = d2.length + 0.05 * T
                hit = p.tree.ray_cast(pts[0] + d2.normalized() * far, -d2.normalized(), far)
                if hit[0]:
                    at_ = pts[0] + d2.normalized() * min(d2.length, far - hit[3] + gap * T)
            line.append(at_)
            l.append((a * 0.05, 0.0, s))
        rows.append(line)
        loc.append(l)
    sheet(p, rows, material, True, bind, thick * T, keep, loc, uv=uv)
    return spot


def sleeves(p, material, end=0.545, gap=0.007, folds=0.006, start=-0.012, sides_="LR", seed=1.0, cuff=0.0, puff=None, keep=0.65, cling=0.0055):
    j = p.j
    lens = (j["elbow"] - j["arm"]).length
    for s in sides_:
        limb(p, s, [j["arm"], j["elbow"], j["hand"]], p.arm[s], start, end, gap, material, folds, cuff, seed + (s == "R") * 3.3, keep, puff=puff, cap=True, cling=cling)
        m = 1 if s == "L" else -1
        a, e, h = (Vector((j[k].x * m, j[k].y, j[k].z)) for k in ("arm", "elbow", "hand"))

        def hide(i, c, a=a, e=e, h=h, m=m, stop=(end - 0.02) * p.tall, go=(start + 0.05) * p.tall):
            if p.armshare[i] < 0.3 or c.x * m < 0:
                return False
            u, w = (e - a).normalized(), (h - e).normalized()
            up, low = (c - a).dot(u), lens + (c - e).dot(w)
            s_ = up if up < lens - 0.02 else max(low, lens - 0.02)
            return go < s_ < stop
        covers(p, hide)
    if start < 0.1:
        shoulders(p, material, gap, sides_)


def shoulders(p, material, gap, sides_="LR"):
    """The cloth over each shoulder, where a sleeve meets the rest: one smooth piece laid over both, with a hem."""
    T = p.tall
    tree = clothes_tree(p)
    for s in sides_:
        m = 1 if s == "L" else -1
        a = p.j["arm"]
        a = Vector((a.x * m, a.y, a.z))
        axis = Vector((0.72 * m, 0.0, 0.69)).normalized()
        u = Vector((0, -1, 0))
        w = axis.cross(u)
        rings, around = 20, 44
        skin, r = [], []
        for i in range(rings + 1):
            sk, line = [], []
            for k in range(around):
                az = TAU * k / around
                out = u * math.cos(az) + w * math.sin(az)
                # (further down the arm than up the neck)
                ph = (0.02 + 0.98 * i / rings) * (1.52 + 0.46 * out.dot(Vector((m, 0, -1)).normalized()))
                d = axis * math.cos(ph) + out * math.sin(ph)
                far = 0.19 * T
                hit = p.tree.ray_cast(a + d * far, -d, far)
                b = far - hit[3] if hit[0] else 0.06 * T
                hit = tree.ray_cast(a + d * far, -d, far)
                q = far - hit[3] if hit[0] else b
                sk.append((d, min(b, 0.105 * T)))
                line.append(min(max(q, b), b + 0.03 * T, 0.13 * T))
            skin.append(sk)
            r.append(line)
        cloth_ = [list(x) for x in r]
        for _ in range(3):
            r = [[(r[max(0, i - 1)][k] + r[min(rings, i + 1)][k] + r[i][k - 1] + r[i][(k + 1) % around] + r[i][k] * 2) / 6 for k in range(around)] for i in range(rings + 1)]
        rows, loc = [], []
        for i in range(rings + 1):
            row, l = [], []
            for k in range(around):
                d, b = skin[i][k]
                edge = smooth(i / rings, 0.72, 1.0)
                q = max(r[i][k], cloth_[i][k], b + gap * T) + (0.0035 + 0.003 * hum(d.x * 9 + m, d.y * 9, d.z * 9)) * T
                q = q * (1 - edge) + (cloth_[i][k] + 0.002 * T) * edge
                row.append(a + d * q)
                l.append((d.x * 0.1, d.y * 0.1, d.z * 0.1 + 0.3 * m))
            rows.append(row)
            loc.append(l)
        sheet(p, rows, material, True, "skin", 0.004 * T, 0.8, loc)


def trousers(p, material, waist=1.04, end=0.86, gap=0.01, folds=0.007, seed=2.0, keep=0.5, cling=0.0035):
    """end: how far down the leg from the hip joint (0.86 is the ankle)."""
    j = p.j
    shell(p, material, waist, 0.80, gap, folds=folds * 0.6, hang=0.0, seed=seed, bind="skin", keep=keep)
    for s in "LR":
        limb(p, s, [j["thigh"], j["knee"], j["foot"]], p.trunk, 0.02, end, gap, material, folds, 0.0, seed + (s == "R") * 2.2, keep, reach=0.16, sides=30, inner=True, cling=cling)
    stop = j["thigh"].z - end * p.tall + 0.03
    covers(p, lambda i, c: p.armshare[i] < 0.2 and stop < c.z < (waist - 0.03) * p.tall)


def copy_skin(p, pred, gap, material, smooth_=2, keep=0.5, bind="skin", thick=0.0, puff=None):
    """Something close-fitting: a copy of the body's surface where pred(index, place), gap metres out from it."""
    bm = bmesh.new()
    bm.from_mesh(p.body.data)
    bm.verts.ensure_lookup_table()
    bm.normal_update()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not all(pred(v.index, v.co) for v in f.verts)], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    for v in bm.verts:
        v.co += v.normal * (gap + (puff(v.co) if puff else 0.0)) * p.tall
    for _ in range(smooth_):
        bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for lay in list(bm.verts.layers.float_color):
        bm.verts.layers.float_color.remove(lay)
    me = bpy.data.meshes.new("Body")
    bm.to_mesh(me)
    bm.free()
    me.materials.clear()
    me.materials.append(material)
    for f in me.polygons:
        f.use_smooth = True
        f.material_index = 0
    o = bpy.data.objects.new("Body", me)
    bpy.context.collection.objects.link(o)
    o["group"] = "Body"
    if thick:
        sculpt.change(o, "SOLIDIFY", thickness=thick * p.tall, offset=1.0, use_rim_only=True)
    if keep < 1.0:
        sculpt.change(o, "DECIMATE", ratio=keep)
    own_place(o)
    return p.put(o, bind)


def gloves(p, material, up=0.03, gap=0.003, sides_="LR", fingerless=False):
    hz = p.j["hand"].z + up * p.tall
    for s in sides_:
        m = 1 if s == "L" else -1
        tip = [v for v in p.f["middle"]][1].z
        copy_skin(p, lambda i, c: c.x * m > 0 and p.armshare[i] > 0.5 and c.z < hz + 0.02 and (not fingerless or c.z > tip), gap, material, 1, 0.42, thick=0.002)
        if not fingerless:
            covers(p, lambda i, c, m=m: c.x * m > 0 and p.armshare[i] > 0.5 and c.z < hz)


def boots(p, material, sole, high=0.27, gap=0.007, toe=0.0, heel=0.028, laces=None, cuff=None):
    T = p.tall
    for s, m in (("L", 1), ("R", -1)):
        f = p.j["foot"]
        o = copy_skin(p, lambda i, c: c.x * m > 0 and c.z < high * T and p.armshare[i] < 0.3, gap, material, 1, 1.0, bind="skin")
        p.parts.remove(o)
        bmc = bmesh.new()
        bmc.from_mesh(o.data)
        bmesh.ops.holes_fill(bmc, edges=[e for e in bmc.edges if e.is_boundary])
        bmc.to_mesh(o.data)
        bmc.free()
        o = sculpt.fuse([o], 0.0085 * T, 14, faces=1500)
        for v in o.data.vertices:         # (off the floor by the sole; the toes one box)
            k = 1.0 - smooth(v.co.z, 0.02, 0.11 * T)
            v.co.z = max(v.co.z, 0.012 * T) + 0.012 * T * k
            if v.co.z < 0.07 * T and v.co.y < f.y - 0.07 * T:
                v.co.x += (v.co.x - m * 0.142 * T) * 0.06
                v.co.y -= toe * T * smooth(f.y - 0.07 * T - v.co.y, 0, 0.1)
        o["bind"] = "skin"
        p.parts.append(o)
        pts = [Vector((v.co.x, v.co.y)) for v in o.data.vertices if v.co.z < 0.055 * T]
        c = sum(pts, Vector((0, 0))) / len(pts)
        ring = []
        for k in range(28):
            a = TAU * k / 28
            d = Vector((math.cos(a), math.sin(a)))
            ring.append(c + d * (max((q - c).dot(d) for q in pts) * 0.985 + 0.004))
        for z0, z1, keep_ in ((0.0, 0.022 * T, lambda q: True),):
            bm = bmesh.new()
            top = [bm.verts.new((q.x, q.y, z1 + 0.004)) for q in ring]
            low = [bm.verts.new((q.x, q.y, z0 + (0.012 * T if abs(q.y - f.y + 0.045 * T) < 0.028 * T else 0.0))) for q in ring]
            bm.faces.new(top)
            bm.faces.new(list(reversed(low)))
            for k in range(28):
                bm.faces.new((low[k], low[(k + 1) % 28], top[(k + 1) % 28], top[k]))
            p.put(add(bm, sole, bevel=0.003), "foot." + s)
        if laces:
            tree = BVHTree.FromObject(o, bpy.context.evaluated_depsgraph_get())
            for k in range(6):
                z = (0.075 + 0.033 * k) * T
                y = f.y - (0.085 - 0.012 * k) * T
                ribbon(p, [(m * (0.13 - 0.026) * T, y, z), (m * 0.13 * T, y - 0.05, z + 0.012), (m * (0.13 + 0.026) * T, y, z)], 0.0045, laces, tree, "foot." + s if k < 2 else "shin." + s, lift=0.002, thick=0.003)
        covers(p, lambda i, c: p.armshare[i] < 0.2 and c.z < (high - 0.025) * T)


# ── Straps and small things ──────────────────────────────────────────────────

def clothes_tree(p, extra=True):
    """Everything put on so far as one surface, for straps, badges and hair to lie on."""
    verts, faces = [], []
    for o in p.parts + ([p.body] if extra else []):
        n = len(verts)
        verts += [v.co.copy() for v in o.data.vertices]
        faces += [tuple(n + i for i in f.vertices) for f in o.data.polygons]
    return BVHTree.FromPolygons(verts, faces)


def ribbon(p, points, wide, material, tree=None, bind="skin", lift=0.003, thick=0.004, steps=0, keep=1.0):
    """A strap lying along points on the surface under them. Points a little outside: each is dropped onto it."""
    tree = tree or clothes_tree(p)
    path = curve(points, steps or max(6, (len(points) - 1) * 7))
    prof = ((-0.5, 0.0), (-0.47, 1.0), (0.47, 1.0), (0.5, 0.0))
    got = []
    for q in path:
        loc, n, _, d = tree.find_nearest(q)
        if d > 0.06:                   # (from well outside: straight in, not to whatever sticks out nearest)
            hit = tree.ray_cast(q, Vector((-q.x * 0.6, -q.y, 0)).normalized())
            if hit[0]:
                loc, n, d = hit[0], hit[1], 0.0
                n = n if n.dot(q - loc) > 0 else -n
        n = (q - loc).normalized() if d > 0.004 and (q - loc).dot(n) > 0 else n
        got.append((loc, n))
    for _ in range(6):                 # (pulled tight: no kinks)
        for i in range(1, len(got) - 1):
            q = (got[i - 1][0] + got[i][0] * 2 + got[i + 1][0]) / 4
            loc, n, _, d = tree.find_nearest(q)
            if (q - loc).dot(n) < 0.0:
                q = loc
            got[i] = (q, (got[i - 1][1] + got[i][1] * 2 + got[i + 1][1]).normalized())
    ns = [sum((got[max(0, min(len(got) - 1, i + k))][1] for k in (-2, -1, 0, 1, 2)), Vector()).normalized() for i in range(len(got))]
    rows, loc = [], []
    gone = 0.0
    for i, (q, _) in enumerate(got):
        d = (got[min(i + 1, len(got) - 1)][0] - got[max(0, i - 1)][0]).normalized()
        side = d.cross(ns[i]).normalized()
        gone += (q - got[i - 1][0]).length if i else 0
        rows.append([q + side * wide * a + ns[i] * (lift + thick * b) for a, b in prof])
        loc.append([(a * wide, 0.0, gone) for a, b in prof])
    bm = bmesh.new()
    lay = bm.verts.layers.float_vector.new("loc")
    grid = []
    for r, l in zip(rows, loc):
        line = [bm.verts.new(q) for q in r]
        for v, x in zip(line, l):
            v[lay] = x
        grid.append(line)
    for a, b in zip(grid, grid[1:]):
        for k in range(3):
            bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
    n = Vector()
    bm.normal_update()
    s = sum(f.normal.dot(ns[min(len(ns) - 1, i // 3)]) for i, f in enumerate(bm.faces) if i % 3 == 1)
    if s < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    me = bpy.data.meshes.new("Body")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    o = bpy.data.objects.new("Body", me)
    bpy.context.collection.objects.link(o)
    o["group"] = "Body"
    sculpt.use(o)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(50))
    own_place(o)
    return p.put(o, bind)


def on(p, x, y, z, tree=None, turn=0.0):
    """The frame of a spot on the clothes, for something stuck there: Z out, Y up. The point: near it, outside."""
    tree = tree or clothes_tree(p)
    loc, n, _, _ = tree.find_nearest(Vector((x, y, z)))
    u = (Vector((0, 0, 1)) - n * n.z).normalized()
    m = Matrix.Identity(4)
    m.col[0][:3], m.col[1][:3], m.col[2][:3], m.col[3][:3] = u.cross(n), u, n, loc
    return m @ Matrix.Rotation(turn, 4, "Z")


def belt(p, material, z, buckle=None, wide=0.045, gap=0.014, bind="skin", tilt=0.0):
    T = p.tall
    t = trunk(p)
    rows = []
    for h, o in ((-0.5, 0.0), (-0.45, 0.005), (0.45, 0.005), (0.5, 0.0)):
        line = []
        for k in range(56):
            a = TAU * k / 56
            zz = z * T + h * wide + tilt * math.sin(a)
            r = t.r(zz, a) + (gap + o) * T
            line.append(Vector((math.sin(a) * r, AXIS_Y * T - math.cos(a) * r, zz)))
        rows.append(line)
    sheet(p, rows, material, True, bind, 0, 1.0, [[(TAU * k / 56 * 0.15, 0, h) for k in range(56)] for h in range(4)])
    if buckle:
        r = t.r(z * T, 0.0) + (gap + 0.007) * T
        m = Matrix.Translation((0, AXIS_Y * T - r, z * T))
        p.put(box((wide * 1.35, 0.008, wide * 1.25), buckle, 0.004, m), "spine")
        p.put(box((wide * 0.8, 0.01, wide * 0.7), material, 0.002, m @ Matrix.Translation((0, -0.0015, 0))), "spine")


def buttons(p, material, zs, x=0.0, r=0.009, tree=None):
    tree = tree or clothes_tree(p)
    for z in zs:
        m = on(p, x * p.tall, -0.5, z * p.tall, tree)
        if x:
            hit = tree.ray_cast(Vector((x * p.tall, -0.6, z * p.tall)), Vector((0, 1, 0)))
            m = on(p, *hit[0], tree)
        else:
            hit = tree.ray_cast(Vector((0.0, -0.6, z * p.tall)), Vector((0, 1, 0)))
            m = on(p, *hit[0], tree)
        p.put(lathe([(0, 0.006), (r * 0.55, 0.0055), (r * 0.8, 0.0075), (r, 0.0055), (r, 0.0), (0, 0.0)], material, 10, matrix=m), "skin")


def pocket(p, material, x, z, w=0.1, h=0.11, flap=True, tree=None, y=-0.6, button=None, bind="skin", deep=0.016):
    tree = tree or clothes_tree(p)
    T = p.tall
    hit = tree.ray_cast(Vector((x * T, y, z * T)), Vector((0, 1 if y < 0 else -1, 0)))
    if not hit[0]:
        return
    m = on(p, *hit[0], tree)
    p.put(box((w * T, h * T, deep), material, 0.005, m @ Matrix.Translation((0, 0, deep * 0.4))), bind)
    if flap:
        p.put(box((w * 1.08 * T, h * 0.4 * T, 0.007), material, 0.003, m @ Matrix.Translation((0, h * 0.36 * T, deep * 0.9)) @ Matrix.Rotation(0.1, 4, "X")), bind)
        if button:
            p.put(lathe([(0, 0.004), (0.006, 0.003), (0.007, 0.0), (0, 0)], button, 10, matrix=m @ Matrix.Translation((0, h * 0.24 * T, deep * 0.9 + 0.005))), bind)


def scarf(p, material, loops=2, thick=0.03, z=1.455, tail=None, gap=0.018, seed=0.0, bind="skin"):
    """Cloth wound round the neck: soft rolls, and an end hanging down (tail: x, length)."""
    T = p.tall
    t = trunk(p)
    for k in range(loops):
        rows, n = [], 44
        for q in range(11):
            b = TAU * q / 11
            line = []
            for i in range(n):
                a = TAU * i / n
                front = 0.5 + 0.5 * math.cos(a)
                h = (z - 0.03 * front + 0.028 * (k - (loops - 1) / 2) + 0.014 * math.sin(a * 1.0 + k * 2.4 + seed)) * T
                r = t.r(min(h, 1.5 * T), a) + (gap + thick * 0.55) * T + 0.012 * front * T
                w = thick * (0.8 + 0.35 * hum(a * 1.8, k, seed) + 0.16 * ridge(hum(a * 1.2 + b * 1.6, b * 2, seed + k)))
                line.append(Vector((math.sin(a) * (r + math.cos(b) * w * 0.75 * T), AXIS_Y * T - math.cos(a) * (r + math.cos(b) * w * 0.75 * T), h + math.sin(b) * w * T)))
            rows.append(line)
        rows.append(rows[0])
        sheet(p, rows, material, True, bind, 0, 0.75, [[(b * 0.02, 0, TAU * i / n * 0.12) for i in range(n)] for b in range(12)])
    if tail:
        x, l = tail
        ribbon(p, [(x * T, -0.3, (z - 0.03) * T), (x * 1.15 * T, -0.35, (z - 0.03 - l * 0.5) * T), (x * 1.2 * T, -0.35, (z - 0.03 - l) * T)], 0.085 * T, material, None, "skin", 0.006, 0.006)


def cape(p, material, top=1.47, bottom=0.45, front=0.16, flare=0.32, gap=0.03, flutes=9, torn=0.0, seed=0.0, keep=0.5):
    """A cloak from the shoulders: over the arms, open at the front."""
    T = p.tall
    t = trunk(p)
    sx = p.j["arm"].x
    n, cols = int((top - bottom) / 0.02), 96
    rows, loc = [], []
    for i in range(n + 1):
        z = (top - (top - bottom) * i / n) * T
        line, l = [], []
        a0 = front * (1.0 + 0.5 * i / n)
        for k in range(cols + 1):
            a = a0 + (TAU - 2 * a0) * k / cols
            r = t.r(z, a) + gap * T
            over = smooth(top * T - z, 0.0, 0.14 * T)
            wide = 1.0 / math.sqrt((math.sin(a) / (sx + 0.085 * T)) ** 2 + (math.cos(a) / (0.17 * T)) ** 2)     # (round both arms)
            r = max(r, r + (wide - r) * over)
            low = max(0.0, 1.3 * T - z)
            r += flare * low * (0.55 + 0.45 * abs(math.sin(a))) * 0.45
            r += low * 0.07 * math.sin(a * flutes + 2.0 * hum(a * 1.5, z, seed)) + low * 0.03 * math.sin(a * flutes * 2.2 + seed)
            zz = z
            if torn and i > n - 7:
                zz += torn * T * (i - n + 7) / 7 * max(0.0, hum(a * 5, seed) + 0.5 * hum(a * 16, seed) + 0.12)
            line.append(Vector((math.sin(a) * r, AXIS_Y * T - math.cos(a) * r, zz)))
            l.append((a * 0.2, 0, z))
        rows.append(line)
        loc.append(l)
    return sheet(p, rows, material, False, "drape", 0.005 * T, keep, loc)


# ── Heads ────────────────────────────────────────────────────────────────────

def head_r(p, d, off=0.0):
    """How far the head reaches from its middle in direction d (in face coordinates)."""
    c = p.at(0, -0.045, 1.595)
    d = Vector(d).normalized()
    hit = p.tree.ray_cast(c + d * 0.4, -d, 0.4)
    return c, d, (0.4 - hit[3] if hit[0] else 0.1) + off


def head_band(p, material, points, wide, lift=0.003, thick=0.005, bind="head"):
    """A strap all the way round the head through heights: points [(angle from the front, height)]."""
    path = []
    for i in range(37):
        a = TAU * i / 36
        z = ramp(min(a, TAU - a), points)
        c = p.at(0, -0.045, z)
        d = Vector((math.sin(a), -math.cos(a), 0))
        path.append(c + d * 0.16 * p.headsize)
    return ribbon(p, path, wide, material, p.tree, bind, lift, thick, steps=60)


def skullcap(p, material, line, gap=0.006, puff=None, keep=0.55, thick=0.003, bind="head"):
    """Close to the skull wherever it's above line(y) in face coordinates."""
    lo = p.at(0, 0, 1.44).z
    return copy_skin(p, lambda i, c: c.z > lo and p.unat(c).z > line(p.unat(c)), gap, material, 3, keep, bind, thick, puff)


def brimmed(p, profile, material, tilt=(0.0, 0.0), z=1.625, squash=(0.86, 1.06), steps=48, brim=None, bind="head"):
    """A hat turned from a profile (radius, height) round the head at height z. brim(angle, radius share) lifts it."""
    m = Matrix.Translation(p.at(0, -0.042, z)) @ Matrix.Rotation(tilt[0], 4, "X") @ Matrix.Rotation(tilt[1], 4, "Y") @ Matrix.Scale(p.headsize, 4)
    o = lathe(profile, material, steps)
    top = max(r for r, _ in profile)
    for v in o.data.vertices:
        c = v.co
        r = math.hypot(c.x, c.y)
        a = math.atan2(c.x, -c.y)
        if brim:
            dz, k = brim(a, r / top)
            c.z += dz
            c.x *= k
            c.y *= k
        c.x *= squash[0]
        c.y *= squash[1]
        v.co = m @ c
    own_place_again(o)
    return p.put(o, bind)


def own_place_again(o):
    for a in ("loc", "part"):
        if a in o.data.attributes:
            o.data.attributes.remove(o.data.attributes[a])
    own_place(o)


def hood(p, material, gap=0.024, up=True, seed=0.0, deep=0.035, material_in=None):
    """A hood over the head (or lying on the shoulders behind, up=False)."""
    T = p.headsize
    if not up:
        rows = []
        for i in range(9):
            b = i / 8
            line = []
            for k in range(29):
                a = -2.0 + 4.0 * k / 28
                x = math.sin(a) * (0.12 + 0.02 * math.sin(b * math.pi))
                y = 0.035 + math.cos(a) * (0.07 + 0.075 * math.sin(b * math.pi * 0.9)) + 0.008 * hum(a * 3, b * 4, seed)
                z = 1.475 + 0.055 * math.sin(b * math.pi) - 0.10 * b * max(0, math.cos(a)) - 0.03 * (1 - math.cos(a)) + 0.02 * b
                line.append(Vector((x * T, y * T, (z - p.drop) * p.tall)))
            rows.append(line)
        return sheet(p, rows, material, False, "chest", 0.006 * T, 0.8)
    rows, loc = [], []
    n = 22
    c0 = p.at(0, 0, 1.578)
    for i in range(n + 1):
        t = i / n
        y = -0.115 - deep * (1 - smooth(t, 0, 0.12)) * 0.0 + (0.125 + 0.13) * t - deep * (1 - t) ** 3
        R = 0.128 * math.sqrt(max(0.0, 1.0 - max(0.0, (t - 0.42) / 0.62) ** 2.4))
        line, l = [], []
        for k in range(45):
            a = -2.62 + 5.24 * k / 44
            ax = abs(a)
            r = R + gap * (0.6 + 0.4 * math.cos(a)) + 0.012 * ridge(hum(a * 1.6, t * 5, seed)) * (0.3 + t) + (0.02 * math.exp(-(a / 0.35) ** 2) * (0.4 + t))
            x, z = math.sin(a) * r * 0.86, math.cos(a) * r * 1.02
            low = smooth(ax, 1.7, 2.62)
            z -= 0.055 * low
            x *= 1.0 + 0.25 * low
            yy = y + 0.05 * low * (0.55 - t) - 0.012 * math.cos(a) * (1 - t)
            line.append(c0 + Vector((x, yy, z)) * T)
            l.append((a * 0.13, 0.0, y))
        rows.append(line)
        loc.append(l)
    return sheet(p, rows, material, False, "head", 0.007 * T, 0.7, loc)


# ── Hair ─────────────────────────────────────────────────────────────────────

def lock(bm, lay, strand, path, normals, wide, thick, seed, which):
    """One lock: a curved ribbon, its hairs painted (and cut out) by detail.py."""
    prof = ((-0.5, 0.0), (-0.17, 1.0), (0.17, 1.0), (0.5, 0.0))
    grid, gone = [], 0.0
    n = len(path)
    for i, q in enumerate(path):
        t = i / (n - 1)
        d = (path[min(i + 1, n - 1)] - path[max(0, i - 1)]).normalized()
        side = d.cross(normals[i]).normalized()
        up = side.cross(d)
        w = wide * (0.7 + 0.3 * math.sin(min(1.0, t * 2.2) * math.pi / 2)) * (1.0 - max(0.0, (t - 0.45) / 0.55) ** 1.7 * 0.6)
        h = thick * (1.0 - 0.75 * t)
        gone += (q - path[i - 1]).length if i else 0.0
        line = []
        for a, b in prof:
            v = bm.verts.new(q + side * a * w + up * b * h)
            v[lay] = (a * w + seed, b * h, gone)
            v[strand] = (a, t, which)
            line.append(v)
        grid.append(line)
    for a, b in zip(grid, grid[1:]):
        for k in range(3):
            bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))


def grow(p, material, roots, flow, length, wide=0.02, thick=0.004, steps=7, lift=(0.002, 0.012), fall=0.35, curl=0.0, tree=None, seed=0, bind="head", free=0.0, wild=0.25):
    """Hair from each root: flow(face place, share along it) says which way it wants to go; it lies on the head
    (lift: how far off, from the lowest lock to the top one), then falls. free: how readily it leaves the surface."""
    import random
    rng = random.Random(seed)
    tree = tree or p.tree
    T = p.headsize
    made = 0
    bm = bmesh.new()
    lay = bm.verts.layers.float_vector.new("loc")
    strand = bm.verts.layers.float_vector.new("strand")
    for k, (root, n0) in enumerate(roots):
        L = (length(p.unat(root)) if callable(length) else length) * rng.uniform(0.82, 1.12) * T
        if L < 0.004:
            continue
        off = rng.uniform(*lift) * T
        q = root + n0 * 0.001
        path, norms = [q.copy()], [n0.copy()]
        d = Vector(flow(p.unat(q), 0.0)).normalized()
        turn = Vector((rng.gauss(0, wild), rng.gauss(0, wild), rng.gauss(0, wild)))
        ph, st = rng.uniform(0, TAU), L / steps
        for i in range(1, steps + 1):
            t = i / steps
            want = (Vector(flow(p.unat(q), t)).normalized() + turn).normalized()
            d = (d * 0.55 + want * 0.6 + Vector((0, 0, -fall * t))).normalized()
            q = q + d * st
            if curl:
                s = d.cross(Vector((0.3, 1, 0.2))).normalized()
                q += (s * math.cos(ph + t * TAU * L / T * 11) + d.cross(s) * math.sin(ph + t * TAU * L / T * 11)) * curl * T
            loc, n, _, dist = tree.find_nearest(q)
            out = (q - loc).dot(n)
            need = off * min(1.0, 0.35 + t * 1.6)
            if out < need:
                q = loc + n * need
            elif out > need and dist < 0.05 * T:
                q = q + n * (need - out) * (1.0 - free) * 0.7
            path.append(q.copy())
            norms.append((n if dist < 0.06 * T else norms[-1]).copy())
        w = wide * rng.uniform(0.7, 1.25) * T * min(1.0, L / (0.05 * T) + 0.35)
        lock(bm, lay, strand, path, norms, w, thick * T, k * 0.137, rng.random())
        made += 1
    if not made:
        bm.free()
        return None
    me = bpy.data.meshes.new("Hair")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    o = bpy.data.objects.new("Hair", me)
    bpy.context.collection.objects.link(o)
    o["group"] = "Body"
    for f in me.polygons:
        f.use_smooth = True
    own_place(o)
    return p.put(o, bind)


def roots(p, pred, n, seed=0):
    """n places on the body's surface where pred(face coordinates), spread evenly."""
    import random
    rng = random.Random(seed)
    me = p.body.data
    lo = p.at(0, 0, 1.42).z
    pool = [v for v in me.vertices if v.co.z > lo and pred(p.unat(v.co))]
    if not pool:
        return []
    got, tries = [], 0
    area = len(pool) * 0.0032 ** 2 * p.headsize ** 2
    gap = math.sqrt(area / n) * 0.8
    while len(got) < n and tries < n * 30:
        tries += 1
        v = rng.choice(pool)
        if all((v.co - g[0]).length > gap for g in got[-400:]):
            got.append((v.co.copy(), v.normal.copy()))
        if tries % (n * 6) == 0:
            gap *= 0.75
    return got


def hair(p, material, style, n=330, seed=3, recede=0.0, tree=None, **kw):
    """A head of hair. style: back, messy, short, long, down, bun, curls, side."""
    inside = lambda q: p.scalp(p.at(q.x, q.y, q.z + 0.0), recede) > 0.0        # noqa: E731
    r = roots(p, inside, n, seed)
    r.sort(key=lambda g: g[0].z)
    side = kw.pop("part", 0.0)

    def back(q, t):
        return (q.x * 1.2, 1.0, 0.55 if q.y < -0.06 else -0.15 - max(0, q.y) * 4)

    def crown(q, t):       # out from the parting, back off the face, then down
        s = 1.0 if q.x > side else -1.0
        up = smooth(q.z, 1.56, 1.64)
        return (s * (0.25 + 0.9 * up), (1.0 if q.y < -0.075 else 0.35 if q.y < 0 else 0.5) * (0.35 + 0.65 * up), 0.1 * up - 1.5 * (1 - up) - 2 * t)

    def messy(q, t):
        s = 1.0 if q.x > side else -1.0
        return (s * 0.7 + 0.5 * hum(q.x * 40, q.y * 40, seed), -0.55 * (q.y < -0.04) + (0.5 if q.y > 0 else 0.1), 0.35 - 1.3 * t)

    def swept(q, t):       # over from a parting
        s = 1.0 if q.x > side else -1.0
        return (s * 1.0, 0.45, 0.25 - 1.2 * t)
    flows = {"back": (back, dict(length=0.13, lift=(0.002, 0.014), fall=0.25)),
             "short": (messy, dict(length=0.03, lift=(0.002, 0.009), wide=0.016, steps=4, fall=0.1, wild=0.35)),
             "messy": (messy, dict(length=0.066, lift=(0.002, 0.024), fall=0.25, wild=0.42, free=0.35, steps=6)),
             "long": (back, dict(length=0.36, lift=(0.003, 0.022), fall=0.95, steps=11, wide=0.024)),
             "down": (crown, dict(length=0.36, lift=(0.003, 0.024), fall=1.0, steps=11, wide=0.024, wild=0.12)),
             "side": (swept, dict(length=0.12, lift=(0.002, 0.02), fall=0.3)),
             "bun": (back, dict(length=0.16, lift=(0.002, 0.008), fall=0.0, wild=0.08)),
             "curls": (crown, dict(length=0.16, lift=(0.006, 0.04), fall=0.7, curl=0.007, steps=13, wide=0.018, wild=0.5, free=0.5))}
    flow, base = flows[style]
    base.update(kw)
    flow = base.pop("flow", flow)
    return grow(p, material, r, flow, tree=tree or p.tree, seed=seed, **base)


def beard(p, material, long=0.05, n=210, seed=5, wide=0.016, chin=0.0, fall=0.7, tree=None, moustache=0.03, cheeks=0.0, lift=(0.002, 0.016), only=None, steps=7):
    """long: metres at the cheeks and jaw; chin: more at the chin."""
    def inside(q):
        x = abs(q.x)
        if q.y > -0.035 or q.z < 1.452:
            return False
        if only and not only(q):
            return False
        return q.z < 1.505 + cheeks + max(0.0, x - 0.034) * 1.25 and (x > 0.027 or q.z < 1.488) and x < 0.082
    r = roots(p, inside, n, seed)
    grow(p, material, r, lambda q, t: (q.x * 5, -0.5 + 0.5 * t, -1.0), lambda q: long * (0.55 + 0.45 * smooth(-q.y, 0.05, 0.12)) + chin * bump(math.hypot(q.x, (q.y + 0.13) * 0.8, q.z - 1.465), 0.05),
         wide, 0.003, steps, lift, fall, tree=tree, seed=seed, bind="skin", free=0.35, wild=0.2)
    if moustache:
        m = roots(p, lambda q: abs(q.x) < 0.028 and 1.5115 < q.z < 1.529 and q.y < -0.13, 34, seed + 1)
        grow(p, material, m, lambda q, t: (1.6 if q.x > 0 else -1.6, 0.12 + abs(q.x) * 8, -0.35 - 1.6 * t), moustache, 0.011, 0.0032, 6, (0.003, 0.009), 0.3, seed=seed + 1, bind="head", free=0.2, wild=0.12)


def brows(p, material, thick=1.0, long=0.0095, angry=0.0):
    """Bushy ones (the skin already has painted ones)."""
    for s in (1, -1):
        r = roots(p, lambda q: 0.011 < q.x * s < 0.052 and q.y < -0.1 and abs(q.z - (1.5945 + 0.1 * (q.x * s - 0.02) - 13 * max(0, q.x * s - 0.038) ** 1.5 * 0.9)) < 0.0035 * thick + 0.001, int(22 * thick), 7)
        grow(p, material, r, lambda q, t: (s * 1.0, 0.35, 0.25 - 0.5 * t), long, 0.0065, 0.0012, 3, (0.0004, 0.0012), 0.0, seed=8, bind="head", wild=0.1)


# ── What's in their hands ────────────────────────────────────────────────────

def grip(p, side="R", out=0.0):
    """The frame of a closed fist: Z up along what it holds (toward the thumb), X out from the palm."""
    m = 1 if side == "L" else -1
    f = lambda q: Vector((q.x * m, q.y, q.z))        # noqa: E731
    i, l, h = f(p.f["index"][0]), f(p.f["little"][0]), f(p.j["hand"])
    mid = (i + l) / 2
    z = (i - l).normalized()
    along = (mid - h).normalized()
    n = z.cross(along).normalized()
    inward = Vector((-m, 0, 0))
    if n.dot(inward) < 0:
        n = -n
    z = (z - n * z.dot(n)).normalized()
    c = mid + (f(p.f["middle"][1]) - mid) * 0.2 + n * (0.027 + out) * p.tall
    x = n
    y = z.cross(x)
    o = Matrix.Identity(4)
    o.col[0][:3], o.col[1][:3], o.col[2][:3], o.col[3][:3] = x, y, z, c
    return o


def held(p, side, make):
    """make(matrix) builds something whose handle runs along Z through the origin; it goes in that hand."""
    m = grip(p, side)
    before = set(bpy.data.objects)
    make(m)
    for o in [o for o in bpy.data.objects if o not in before]:
        p.put(o, "hand." + side)
