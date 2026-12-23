# What the people of Story Mode's cutscenes wear (see body.py and make_cast.py): clothes fitted round the body and
# folded like cloth, hair and beards grown lock by lock, hats, masks and what they carry.
# Every function takes the Person first and leaves its parts with them (p.put).
import math

import bpy
import bmesh
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

import sculpt
from body import brow_line, bump, ramp, smooth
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


def over(p, rows, wrap, gap=0.0035, reach=0.032):
    """What's put on later lies on what's already there: a grid's points that would sink into the clothes under them are
    lifted off, and their neighbours a little with them."""
    if not p.parts:
        return rows
    tree = clothes_tree(p, extra=False)
    T = p.tall
    lift = []
    for r in rows:
        line = []
        for q in r:
            loc, n, _, d = tree.find_nearest(q, reach * T)
            up = Vector((0, 0, 0))
            if loc is not None:
                deep = (q - loc).dot(n)
                if deep < gap * T:
                    up = n * (gap * T - deep)
            line.append(up)
        lift.append(line)
    n, m = len(rows), len(rows[0])
    for _ in range(4):
        soft = []
        for i in range(n):
            line = []
            for k in range(m):
                near = [lift[max(0, i - 1)][k], lift[min(n - 1, i + 1)][k], lift[i][(k - 1) % m if wrap else max(0, k - 1)], lift[i][(k + 1) % m if wrap else min(m - 1, k + 1)]]
                a = (near[0] + near[1] + near[2] + near[3]) / 4
                line.append(a if a.length > lift[i][k].length else lift[i][k])
            soft.append(line)
        lift = soft
    return [[q + u for q, u in zip(r, l)] for r, l in zip(rows, lift)]


def sheet(p, rows, material, wrap, bind, thick=0.004, keep=0.6, loc=None, group="Body", uv=1.0, seam=None, hems="tbs", gone=None):
    """A grid of points becomes cloth: smooth, with an edge as thick as cloth, thinned where it lies flat. seam: how
    far each point is from the seams down its sides. hems: which edges are sewn (top, bottom, sides). gone: how far
    each point is inside an armhole's edge (below 0: cut away)."""
    bm = bmesh.new()
    lay = bm.verts.layers.float_vector.new("loc")
    sew = bm.verts.layers.float_vector.new("sew")
    n, m = len(rows), len(rows[0])
    down = [[0.0] * m]
    for a, b in zip(rows, rows[1:]):
        down.append([d + (q - w).length for d, w, q in zip(down[-1], a, b)])
    grid = []
    for i, r in enumerate(rows):
        line = []
        side = [0.0]
        for a, b in zip(r, r[1:]):
            side.append(side[-1] + (b - a).length)
        for k, q in enumerate(r):
            v = bm.verts.new(q)
            v[lay] = loc[i][k] if loc else (side[k], 0.0, down[i][k])
            hem = 1.0
            if "t" in hems:
                hem = min(hem, down[i][k])
            if "b" in hems:
                hem = min(hem, down[-1][k] - down[i][k])
            if "s" in hems and not wrap:
                hem = min(hem, side[k], side[-1] - side[k])
            if gone:
                hem = min(hem, max(0.0, gone[i][k]))
            v[sew] = (hem, seam[i][k] if seam else 1.0, 0.0)
            line.append(v)
        grid.append(line)
    for i, (a, b) in enumerate(zip(grid, grid[1:])):
        for k in range(len(a) if wrap else len(a) - 1):
            j = (k + 1) % len(a)
            if gone and min(gone[i][k], gone[i][j], gone[i + 1][j], gone[i + 1][k]) < -1e-6:
                continue
            bm.faces.new((a[k], a[j], b[j], b[k]))
    if gone:
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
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
    if keep < 1.0:                      # (what's seen in outline stays round)
        sculpt.change(o, "DECIMATE", ratio=min(1.0, keep + 0.22))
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
          thick=0.005, keep=0.55, torn=0.0, back_split=False, uv=1.0, cols=104, arms=None, dip=0.0, inner=False):
    """Clothes round the trunk from height top to bottom (on a person 1.7 m tall). front(z): half the width it stands
    open (None: closed). flare: how much wider a metre below the hips. hang: how straight it falls from the chest.
    belt: a height it's pulled in at. torn: how ragged the hem is. arms: armholes, leaving straps this wide (half the
    width between them) over the shoulders. dip: how far its top edge drops at the sides. inner: it
    goes under what's already on (trousers put on after a shirt)."""
    t = trunk(p)
    T = p.tall
    top, bottom = (top - p.drop * smooth(top, 1.38, 1.44)) * T, bottom * T
    hip = p.j["hips"].z - 0.03 * T
    n = max(4, int((top - bottom) / (0.0105 * T)))
    chest = [t.r(1.27 * T, TAU * k / 72) for k in range(72)]
    seat = hip + 0.04 * T                                                  # (a skirt falls from the widest of the hips)
    wide_ = [t.r(seat, TAU * k / 72) for k in range(72)]
    rows, loc = [], []
    for i in range(n + 1):
        level = z = top - (top - bottom) * i / n
        r, l = [], []
        o = front(z / T) * T if front else 0.0
        for k in range(cols + (1 if front else 0)):
            z = level
            mean = t.r(z, 0.0) + gap
            a0 = math.asin(min(0.95, o / max(mean, 0.05))) if front else 0.0
            a = a0 + (TAU - 2 * a0) * k / cols
            if dip:
                side = abs(math.sin(a))
                z -= dip * T * (side ** 6 + 0.30 * smooth(1.0 - side, 0.75, 1.0) * (math.cos(a) > 0) + 0.7 * smooth(-math.cos(a), 0.0, 0.8)) * (1.0 - smooth(i / n, 0.0, 0.25))
            q = t.r(z, a) + (gap - (0.0075 * smooth(z / T, 0.93, 1.0) if inner else 0.0)) * T
            if z < 1.27 * T:
                q = max(q, (chest[int(a / TAU * 72) % 72] + gap * T) * hang * (1.0 if z > hip else 1.0))
            if flare > 0.1 and z < seat:
                q = max(q, wide_[int(a / TAU * 72) % 72] + gap * T)
            w = 0.0
            if belt is not None:
                w = bump(abs(z - belt * T), 0.13 * T)
                pull = bump(abs(z - belt * T), 0.10 * T)
                q = q + (t.r(z, a) + gap * T * (1.25 if belt * T - bottom < 0.06 * T else 0.6) - q) * pull
            low = max(0.0, hip - z)
            q += flare * low
            # folds: creases that wander round the middle, pulls above and below a belt, flutes in the skirt
            e = ridge(hum(a * 2.1 + seed * 7, z / T * 11 + a * 1.3, seed)) * smooth(top - z, 0.0, 0.08 * T)
            f = folds * (0.6 * (e - 0.45) + 0.55 * hum(a * 3 + seed, z / T * 6, seed + 3))
            f += folds * (0.25 if belt is not None and belt * T - bottom < 0.06 * T else 1.3) * w * math.sin(a * 23 + 5 * hum(a * 4, seed))      # (gathered by a belt; a jacket's ribbed hem hardly)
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
    if not inner:
        rows = over(p, rows, front is None)
    elif p.parts:                          # (the top of a pair of trousers: under the shirt that's already on)
        tree = clothes_tree(p, extra=False)
        for r in rows:
            for k, q in enumerate(r):
                loc_, n_, _, d_ = tree.find_nearest(q, 0.035 * T)
                if loc_ is None or abs(n_.z) > 0.6:
                    continue
                gap_ = 0.0095                      # (cloth has two sides: under its inner one)
                if n_.x * q.x + n_.y * (q.y - AXIS_Y * T) < 0:
                    n_, gap_ = -n_, 0.0035
                if (q - loc_).dot(n_) > -gap_ * T:
                    r[k] = q + n_ * (-gap_ * T - (q - loc_).dot(n_))
    top -= dip * 1.35 * T
    seam = [[abs(q.y - AXIS_Y * T) if low_ < 0.35 else 1.0 for q in r] for r, low_ in ((r, max(0.0, hip - r[0].z)) for r in rows)]
    gone = None
    if arms:                               # (cut to the armhole's line: the last point inside it is moved onto it)
        gone = []
        for r in rows:
            wide = lambda q: ramp(q.z / T, [(1.17, 0.40), (1.215, 0.178), (1.26, arms + 0.030), (1.33, arms + 0.004), (1.40, arms - 0.004), (1.47, arms - 0.012)]) * T        # noqa: E731
            g = [wide(q) - abs(q.x) for q in r]
            out = [x < 0 for x in g]
            for k in range(len(r)):
                if out[k]:
                    for j in (k - 1, k + 1):
                        if 0 <= j < len(r) and not out[j]:
                            s_ = g[j] / (g[j] - g[k])
                            r[k] = r[j].lerp(r[k], s_)
                            g[k] = 0.0
                            break
            gone.append(g)
    o = sheet(p, rows, material, front is None, bind, thick * T, keep, loc, uv=uv, seam=seam, gone=gone)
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
        grid = over(p, grid, False, 0.0045)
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

def limb(p, side, joints, tree, s0, s1, gap, material, folds=0.005, cuff=0.0, seed=0.0, keep=0.55, reach=0.14, thick=0.004, sides=36, bind="skin", puff=None, inner=False, uv=1.0, cling=0.0042, cap=False):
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
            f = folds * (0.3 + 1.2 * bend + 0.6 * end) * (ridge(hum(math.cos(a) * 0.9 + seed, math.sin(a) * 0.9, s / T * 6.5 + 2.0 * math.cos(a + seed))) - 0.45)
            f += folds * 0.5 * hum(math.cos(a) * 1.6 + seed, math.sin(a) * 1.6, s / T * 3)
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
    seam = [[math.cos(TAU * k / sides) * 0.055 * T for k in range(sides)] for _ in rows]
    o = sheet(p, rows, material, True, bind, thick * T, keep, loc, uv=uv, seam=seam, hems="b" if cap or inner else "tb")
    if inner:
        o["leg"] = 1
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
        # (under the arm, between the trunk's cloth and the sleeve's: the same cloth, close to the skin)
        a = j["arm"]
        pit = lambda i, c: 0.02 < p.armshare[i] < 0.98 and math.dist((abs(c.x), c.y, c.z), a) < 0.125 * p.tall and abs(c.x) > a.x - 0.075 * p.tall and c.z < a.z + 0.05 * p.tall and ("L" in sides_ if c.x > 0 else "R" in sides_)     # noqa: E731
        copy_skin(p, pit, 0.0035, material, 1, 0.8)
        covers(p, pit)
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
        sheet(p, rows, material, True, "skin", 0.004 * T, 0.9, loc, hems="b")


def trousers(p, material, waist=1.04, end=0.86, gap=0.01, folds=0.007, seed=2.0, keep=0.6, cling=0.0017):
    """end: how far down the leg from the hip joint (0.86 is the ankle)."""
    j = p.j
    gap = gap + 0.004
    shell(p, material, waist, 0.80, gap, folds=folds * 0.6, hang=0.0, seed=seed, bind="skin", keep=keep, inner=True)
    straight = lambda t: 0.006 * smooth(t, 0.35, 0.8)                         # noqa: E731
    for s in "LR":
        limb(p, s, [j["thigh"], j["knee"], j["foot"]], p.trunk, 0.02, end, gap, material, folds, 0.0, seed + (s == "R") * 2.2, keep, reach=0.16, sides=38, inner=True, cling=cling, puff=straight)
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
    # (its edge follows the body's faces, up and down like a saw: drawn out into a line, then laid back on the body)
    lay_ = bm.verts.layers.float_vector.new("sew")
    edge = [v for v in bm.verts if v.is_boundary]
    for _ in range(14):
        to = {}
        for v in edge:
            near = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
            if len(near) == 2:
                to[v] = v.co * 0.4 + (near[0] + near[1]) * 0.3
        for v, q in to.items():
            v.co = q
    line = [v.co.copy() for v in edge]
    kd = KDTree(max(1, len(line)))
    for i, q in enumerate(line):
        kd.insert(q, i)
    kd.balance()
    for v in edge:
        loc, n, _, d = p.tree.find_nearest(v.co)
        v.co = loc + n * max((v.co - loc).dot(n), gap * 0.85 * p.tall)
    for v in bm.verts:
        v[lay_] = (min(1.0, kd.find(v.co)[2]) if line else 1.0, 1.0, 0.0)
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


def choker(p, material, z=1.4435, wide=0.017, gap=0.0035):
    """A band round the neck."""
    c = p.at(0, -0.035, z)
    rows = []
    for i in range(7):
        b = i / 6
        line = []
        for k in range(64):
            a = TAU * k / 64
            v = Vector((math.sin(a), -math.cos(a), 0))
            q = c + Vector((0, 0.012 * p.headsize * -v.y, wide * p.headsize * (b - 0.5)))
            hit = p.tree.ray_cast(q + v * 0.12, -v, 0.12)
            line.append((hit[0] if hit[0] else q + v * 0.055) + v * (gap - 0.0022 + 0.0022 * math.sin(b * math.pi)) * p.tall)
        rows.append(line)
    for _ in range(3):
        rows = [[(r[k - 1] + r[k] * 2 + r[(k + 1) % 64]) / 4 for k in range(64)] for r in rows]
    return sheet(p, [r for r in reversed(rows)], material, True, "neck", 0.002, 1.0, hems="tb")


def gloves(p, material, up=0.03, gap=0.003, sides_="LR", fingerless=False):
    hz = p.j["hand"].z + up * p.tall
    for s in sides_:
        m = 1 if s == "L" else -1
        tip = [v for v in p.f["middle"]][1].z
        copy_skin(p, lambda i, c: c.x * m > 0 and p.armshare[i] > 0.5 and c.z < hz + 0.02 and (not fingerless or c.z > tip), gap, material, 1, 0.42, thick=0.002)
        if not fingerless:
            covers(p, lambda i, c, m=m: c.x * m > 0 and p.armshare[i] > 0.5 and c.z < hz)


def boots(p, material, sole, high=0.27, gap=0.007, toe=0.0, heel=0.028, laces=None, cuff=None):
    """Boots (or, low, shoes) built on a last: a toe box, an instep, a heel cup and a shaft melted into one skin, on a
    welted sole with its own heel. Low ones go inside the trousers, high ones over them."""
    T = p.tall
    me = p.body.data
    tucked = high >= 0.30
    if tucked:                             # (the trousers end inside them)
        for o in [o for o in p.parts if "leg" in o]:
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < (high - 0.03) * T], context="VERTS")
            for v in bm.verts:
                k = 1.0 - smooth(v.co.z, (high + 0.005) * T, (high + 0.075) * T)
                if k > 0:
                    loc, n, _, _ = p.tree.find_nearest(v.co)
                    v.co = v.co.lerp(loc + n * 0.004 * T, k)
            bm.to_mesh(o.data)
            bm.free()
    worn = clothes_tree(p, extra=False) if p.parts and not tucked else None
    shaft_hi = high * T
    for s, m in (("L", 1), ("R", -1)):
        f = p.j["foot"]
        low = [v.co for i, v in enumerate(me.vertices) if v.co.x * m > 0 and v.co.z < 0.075 * T and p.armshare[i] < 0.3]
        y0, y1 = max(c.y for c in low), min(c.y for c in low)
        back = [c for c in low if c.y > y0 - 0.045 * T]
        front = [c for c in low if y1 + 0.05 * T < c.y < y1 + 0.10 * T]
        a = sum((Vector((c.x, c.y)) for c in back), Vector((0, 0))) / len(back)
        b = sum((Vector((c.x, c.y)) for c in front), Vector((0, 0))) / len(front)
        d = (b - a).normalized()
        n = Vector((-d.y, d.x)) * m                                        # (toward the outside)
        along = [(Vector((c.x, c.y)) - a).dot(d) for c in low]
        start, L = min(along) - 0.007 * T, max(along) - min(along) + (0.020 + toe) * T
        W = max(abs((Vector((c.x, c.y)) - a).dot(n)) for c in front) * 1.0 + 0.010 * T
        base = 0.022 * T

        def spot(t, side, z):
            q = a + d * (start + L * t) + n * side
            return Vector((q.x, q.y, z))
        # The foot: rings from the heel to the toe
        bm = bmesh.new()
        rings = []
        wide = [(0, 0.40), (0.05, 0.66), (0.16, 0.80), (0.34, 0.76), (0.5, 0.84), (0.68, 1.0), (0.82, 0.94), (0.92, 0.72), (0.98, 0.42), (1.0, 0.16)]
        tall = [(0, 0.062), (0.05, 0.088), (0.2, 0.104), (0.33, 0.108), (0.45, 0.092), (0.58, 0.074), (0.72, 0.062), (0.86, 0.054), (0.95, 0.042), (1.0, 0.028)]
        for i in range(25):
            t = i / 24
            t = t * t * (3 - 2 * t) * 0.35 + t * 0.65
            w, h = ramp(t, wide) * W, ramp(t, tall) * T
            lean = 0.006 * T * bump(abs(t - 0.62), 0.4)                    # (the big toe's side is the straighter)
            ring_ = []
            for k in range(20):
                g = TAU * k / 20
                x, z = math.cos(g), math.sin(g)
                x, z = math.copysign(abs(x) ** 0.72, x), math.copysign(abs(z) ** (0.55 if z < 0 else 0.92), z)
                ring_.append(bm.verts.new(spot(t, x * w * (1.0 - 0.22 * max(0.0, z)) + lean, base + h * 0.5 + z * h * 0.5)))
            rings.append(ring_)
        for r0, r1 in zip(rings, rings[1:]):
            for k in range(20):
                bm.faces.new((r0[k], r0[(k + 1) % 20], r1[(k + 1) % 20], r1[k]))
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1])
        foot = add(bm, material)
        # The shaft: round the leg as it is at each height
        path, hs = [], [0.06 * T + (shaft_hi - 0.06 * T) * i / 14 for i in range(15)]
        bm = bmesh.new()
        rings = []
        for z in hs:
            ring_ = [c.co for i, c in enumerate(me.vertices) if c.co.x * m > 0 and abs(c.co.z - z) < 0.009 * T and p.armshare[i] < 0.3 and (z > 0.10 * T or c.co.y > f.y - 0.055 * T)]
            c = sum(ring_, Vector()) / max(1, len(ring_))
            c = Vector((c.x, c.y, z))
            line = []
            for k in range(28):
                g = TAU * k / 28
                v = Vector((math.cos(g), math.sin(g), 0))
                hit = p.trunk.ray_cast(c + v * 0.12 * T, -v, 0.12 * T)
                r = (0.12 * T - hit[3] if hit[0] else 0.045 * T) + (gap + 0.004) * T
                if worn:
                    hit = worn.ray_cast(c + v * 0.16 * T, -v, 0.16 * T)
                    if hit[0]:
                        cloth_ = 0.16 * T - hit[3]
                        r = min(r, max(0.03 * T, cloth_ - 0.004 * T))
                line.append(r)
            for _ in range(3):
                line = [(line[k - 1] + 2 * line[k] + line[(k + 1) % 28]) / 4 for k in range(28)]
            slouch = 0.0035 * T * math.sin(z / T * 105 + m) * (0.35 + bump(abs(z - 0.135 * T), 0.09 * T)) * (1.0 if high > 0.15 else 0.0)
            rings.append([bm.verts.new(c + Vector((math.cos(TAU * k / 28), math.sin(TAU * k / 28), 0)) * (line[k] + slouch * (0.6 + 0.4 * math.sin(TAU * k / 28 * 2 + z * 60)))) for k in range(28)])
        for r0, r1 in zip(rings, rings[1:]):
            for k in range(28):
                bm.faces.new((r0[k], r0[(k + 1) % 28], r1[(k + 1) % 28], r1[k]))
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1])
        shaft = add(bm, material)
        o = sculpt.fuse([foot, shaft], 0.0055 * T, 9, faces=5200)
        for v in o.data.vertices:                                          # (creased across where the toes bend)
            q = Vector((v.co.x, v.co.y)) - a
            t = (q.dot(d) - start) / L
            if v.co.z > base + 0.02 * T and 0.4 < t < 0.75:
                v.co.z -= 0.0024 * T * max(0.0, math.sin(t * 95 + 1.5 * hum(q.dot(n) * 60, t * 5, m))) * bump(abs(t - 0.56), 0.17)
            v.co.z = max(v.co.z, base - 0.001)
        lay = o.data.attributes.new("sew", "FLOAT_VECTOR", "POINT")        # (stitched at its top, over the toe cap and up the heel)
        got = []
        for v in o.data.vertices:
            q = Vector((v.co.x, v.co.y)) - a
            t = (q.dot(d) - start) / L
            seam = (t - 0.79 - 6.0 * q.dot(n) ** 2 / T) * L if v.co.z < 0.09 * T and t > 0.5 else (t - 0.30) * L if t < 0.5 and v.co.z < 0.10 * T else 1.0
            got += [max(0.0, shaft_hi - v.co.z), seam, 0.0]
        lay.data.foreach_set("vector", got)
        o["uv"] = 1.15
        p.put(o, "skin")
        # The sole: the welt all round, the tread under the ball, the heel block
        def outline_(grow_, t0=0.0, t1=1.0, steps=40):
            pts = []
            for sgn in (1, -1):
                for i in range(steps + 1):
                    t = t0 + (t1 - t0) * (i if sgn > 0 else steps - i) / steps
                    e = math.sqrt(max(0.0, 1.0 - max(0.0, (t - 0.94) / 0.0601) ** 2)) if t > 0.94 else 1.0
                    pts.append((t, (ramp(t, wide) * W * 0.97 + grow_) * sgn * max(0.25, e) + 0.006 * T * bump(abs(t - 0.62), 0.4)))
            return pts
        for z0, z1, g_, t0, t1, bev in ((base - 0.0065 * T, base + 0.0045 * T, 0.0052 * T, -0.012, 1.012, 0.0014), (0.0, base - 0.0062 * T, 0.0024 * T, 0.40, 1.0, 0.0018), (0.0, base - 0.0062 * T, 0.0024 * T, -0.004, 0.25, 0.0012)):
            bm = bmesh.new()
            pts = outline_(g_, t0, t1)
            hi, lo = [bm.verts.new(spot(t, x, z1)) for t, x in pts], [bm.verts.new(spot(t, x, z0)) for t, x in pts]
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0004)
            hi = [v for v in hi if v.is_valid]
            lo = [v for v in lo if v.is_valid]
            bm.faces.new(hi)
            bm.faces.new(list(reversed(lo)))
            for k in range(min(len(hi), len(lo))):
                bm.faces.new((lo[k], lo[(k + 1) % len(lo)], hi[(k + 1) % len(hi)], hi[k]))
            p.put(add(bm, sole, bevel=bev), "foot." + s)
        tree = BVHTree.FromObject(o, bpy.context.evaluated_depsgraph_get())

        def face_(z, side):                                                # the front of the boot at a height
            q = spot(0.36, side, z)
            v = Vector((-d.x, -d.y, -0.55 if z < 0.115 * T else 0.0)).normalized()
            hit = tree.ray_cast(q - v * 0.25 * T, v, 0.5 * T)
            return hit[0] + hit[1] * 0.002 if hit[0] else q
        if laces:
            eye = mat("EyeletM", (0.35, 0.3, 0.2), 1.0, 0.35, kind="metal")
            zs = [0.088 * T + (min(shaft_hi, 0.27 * T) - 0.105 * T) * k / 6 for k in range(7)]
            for k, z in enumerate(zs):
                bone_ = "foot." + s if z < 0.11 * T else "shin." + s
                l_, r_ = face_(z, 0.021 * T), face_(z, -0.021 * T)
                for q in (l_, r_):
                    loc, nn, _, _ = tree.find_nearest(q)
                    p.put(lathe([(0.0016, 0.0016), (0.0032, 0.0018), (0.0042, 0.0)], eye, 10, matrix=Matrix.Translation(loc) @ nn.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Scale(T, 4)), bone_)
                if k < len(zs) - 1:
                    l2, r2 = face_(zs[k + 1], 0.021 * T), face_(zs[k + 1], -0.021 * T)
                    for u, w in ((l_, r2), (r_, l2)):
                        c = (u + w) / 2 + Vector((d.x, d.y, 0.2)) * 0.012 * T
                        ribbon(p, [u, c, w], 0.0046, laces, tree, bone_, lift=0.0016, thick=0.0026)
            top_ = face_(zs[-1], 0.0)
            for sgn in (1, -1):                                            # the bow
                q0 = top_ + Vector((d.x, d.y, 0)) * 0.004 * T
                x = Vector((n.x, n.y, 0)) * sgn
                p.put(tube([q0, q0 + x * 0.020 * T + Vector((d.x, d.y, 0.5)) * 0.008 * T, q0 + x * 0.030 * T - Vector((0, 0, 0.012 * T)), q0 + x * 0.014 * T - Vector((0, 0, 0.008 * T)), q0], [0.0019 * T] * 5, laces, 6), "shin." + s)
                p.put(tube([q0, q0 + x * 0.010 * T - Vector((0, 0, 0.018 * T)) + Vector((d.x, d.y, 0)) * 0.006 * T, q0 + x * 0.016 * T - Vector((0, 0, 0.042 * T)) + Vector((d.x, d.y, 0)) * 0.004 * T], [0.0019 * T] * 3, laces, 6), "shin." + s)
        if high > 0.15:                                                    # (the rolled edge at the top)
            c = sum((v.co for v in rings_top(o, shaft_hi)), Vector()) / max(1, len(rings_top(o, shaft_hi)))
            pts = []
            for k in range(25):
                g = TAU * k / 24
                v = Vector((math.cos(g), math.sin(g), 0))
                hit = tree.ray_cast(Vector((c.x, c.y, shaft_hi - 0.009 * T)) + v * 0.2 * T, -v, 0.2 * T)
                pts.append((hit[0] if hit[0] else c + v * 0.05 * T) + v * 0.0008)
            p.put(tube(pts, [0.0042 * T] * 25, material, 8), "shin." + s)
    covers(p, lambda i, c: p.armshare[i] < 0.2 and c.z < (high - 0.025) * T)


def rings_top(o, z):
    return [v for v in o.data.vertices if v.co.z > z - 0.02]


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
    loc, n, _, d = tree.find_nearest(Vector((x, y, z)))
    if d > 0.07 and abs(y) > 0.3:          # (from well in front or behind: straight in)
        hit = tree.ray_cast(Vector((x, y, z)), Vector((0, -y, 0)).normalized())
        if hit[0]:
            loc, n = hit[0], hit[1] if hit[1].y * y > 0 else -hit[1]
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
        rows, n = [], 110
        for q in range(24):
            b = TAU * q / 24
            line = []
            for i in range(n):
                a = TAU * i / n
                front = 0.5 + 0.5 * math.cos(a)
                h = (z - 0.03 * front + 0.028 * (k - (loops - 1) / 2) + 0.014 * math.sin(a * 1.0 + k * 2.4 + seed)) * T
                r = t.r(min(h, 1.5 * T), a) + (gap + thick * 0.55) * T + 0.012 * front * T
                w = thick * (0.8 + 0.35 * hum(a * 1.8, k, seed) + 0.16 * ridge(hum(a * 1.2 + b * 1.6, b * 2, seed + k)))
                w += thick * (0.13 * math.sin(b * 5 + a * 2.0 + 3.0 * hum(a * 1.4, seed + k)) + 0.07 * math.sin(b * 9 - a * 3.0 + 4.0 * hum(a * 2.2, b, seed)))     # (its folds run round with it)
                line.append(Vector((math.sin(a) * (r + math.cos(b) * w * 0.75 * T), AXIS_Y * T - math.cos(a) * (r + math.cos(b) * w * 0.75 * T), h + math.sin(b) * w * T)))
            rows.append(line)
        rows.append(rows[0])
        sheet(p, rows, material, True, bind, 0, 0.75, [[(b * 0.009, 0, TAU * i / n * 0.12) for i in range(n)] for b in range(25)], hems="")
    if tail:
        x, l = tail
        ribbon(p, [(x * T, -0.3, (z - 0.03) * T), (x * 1.15 * T, -0.35, (z - 0.03 - l * 0.5) * T), (x * 1.2 * T, -0.35, (z - 0.03 - l) * T)], 0.085 * T, material, None, "skin", 0.006, 0.006)


def cape(p, material, top=1.47, bottom=0.45, front=0.16, flare=0.32, gap=0.03, flutes=9, torn=0.0, seed=0.0, keep=0.5):
    """A cloak from the shoulders: over the arms, open at the front."""
    T = p.tall
    t = trunk(p)
    sx = p.j["arm"].x
    n, cols = int((top - bottom) / 0.016), 128
    rows, loc = [], []
    for i in range(n + 1):
        z = (top - (top - bottom) * i / n) * T
        line, l = [], []
        a0 = front * (1.0 + 0.5 * i / n)
        for k in range(cols + 1):
            a = a0 + (TAU - 2 * a0) * k / cols
            r = t.r(z, a) + gap * T
            arms = smooth(top * T - z, 0.0, 0.14 * T)
            wide = 1.0 / math.sqrt((math.sin(a) / (sx + 0.085 * T)) ** 2 + (math.cos(a) / (0.17 * T)) ** 2)     # (round both arms)
            r = max(r, r + (wide - r) * arms)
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
    return sheet(p, over(p, rows, False), material, False, "drape", 0.005 * T, keep, loc)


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
        a = math.pi + TAU * i / 36                     # (its ends meet at the back)
        z = ramp(abs(math.atan2(math.sin(a), math.cos(a))), points)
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
    if len(profile) > 4:                   # (rounder than its rings)
        sculpt.change(o, "SUBSURF", levels=1, render_levels=1)
        for f in o.data.polygons:
            f.use_smooth = True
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
        # A soft roll of cloth round the back of the neck, down over the collarbones in front, and its bag hanging behind
        rows = []
        prof = [(0.070, -0.012), (0.074, 0.018), (0.084, 0.040), (0.100, 0.050), (0.118, 0.042), (0.130, 0.018), (0.137, -0.014), (0.136, -0.050), (0.126, -0.084), (0.108, -0.108), (0.088, -0.118)]
        cols = 72
        for i in range(31):
            t = i / 30 * (len(prof) - 1)
            j = min(int(t), len(prof) - 2)
            t = smooth(t - j, 0, 1) * 0.35 + (t - j) * 0.65
            r0, z0 = prof[j][0] * (1 - t) + prof[j + 1][0] * t, prof[j][1] * (1 - t) + prof[j + 1][1] * t
            b = i / 30
            line = []
            for k in range(cols + 1):
                a = -2.55 + 5.1 * k / cols                    # (0: behind)
                back = 0.5 + 0.5 * math.cos(a)
                r = r0 * (0.86 + 0.14 * back) + 0.032 * back ** 2 * smooth(b, 0.35, 0.8)
                r += 0.0055 * math.sin(a * 7 + 3 * hum(a * 1.3, b * 3, seed)) * smooth(b, 0.1, 0.5) + 0.007 * hum(a * 2.2, b * 5, seed)
                z = 1.462 + 0.020 * back + z0 * ((0.40 + 0.60 * back) if z0 > 0 else (0.30 + 0.95 * back ** 1.5)) - 0.030 * (1 - back) * smooth(b, 0.0, 0.5)
                line.append(Vector((math.sin(a) * r * 1.02 * T, 0.012 * T + math.cos(a) * r * 0.95 * T, (z - p.drop) * p.tall)))
            rows.append(line)
        return sheet(p, over(p, rows, False), material, False, "chest", 0.006 * T, 0.8)
    rows, loc = [], []
    n = 30
    c0 = p.at(0, 0, 1.578)
    for i in range(n + 1):
        t = i / n
        y = -0.115 - deep * (1 - smooth(t, 0, 0.12)) * 0.0 + (0.125 + 0.13) * t - deep * (1 - t) ** 3
        R = 0.128 * math.sqrt(max(0.0, 1.0 - max(0.0, (t - 0.42) / 0.62) ** 2.4))
        line, l = [], []
        for k in range(73):
            a = -2.62 + 5.24 * k / 72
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
    mid = sum(rows[-1], Vector()) / len(rows[-1])          # (closed behind)
    for k, y in ((0.72, 0.010), (0.40, 0.017), (0.02, 0.020)):
        rows.append([mid + (q - mid) * k + Vector((0, y * T, 0)) for q in rows[n]])
        loc.append([(x[0] * k, 0.0, x[2] + 0.05 * (1 - k)) for x in loc[n]])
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
        w = wide * (0.45 + 0.55 * math.sin(min(1.0, t * 2.6) * math.pi / 2)) * (1.0 - max(0.0, (t - 0.45) / 0.55) ** 1.7 * 0.6)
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


def grow(p, material, roots, flow, length, wide=0.02, thick=0.004, steps=7, lift=(0.002, 0.012), fall=0.35, curl=0.0, tree=None, seed=0, bind="head", free=0.0, wild=0.25, slim=None):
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
        thin = slim(root) if slim else 1.0                                     # (the first hairs at the hairline are few and short)
        L = (length(p.unat(root)) if callable(length) else length) * rng.uniform(0.82, 1.12) * T * (0.5 + 0.5 * thin)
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
            if p.look.get("hat") and p.unat(q).z > p.look["hat"] - 0.012:          # (flat, under a hat)
                need = min(need, 0.0035 * T)
                q = q + n * min(0.0, need - out)
                out = min(out, need)
            if out < need:
                q = loc + n * need
            elif out > need and dist < 0.05 * T:
                q = q + n * (need - out) * (1.0 - free) * 0.7
            path.append(q.copy())
            norms.append((n if dist < 0.06 * T else norms[-1]).copy())
        w = wide * rng.uniform(0.7, 1.25) * T * min(1.0, L / (0.05 * T) + 0.35) * (0.3 + 0.7 * thin)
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
    n, thin = int(n * 1.7), 0.76                                               # (more locks, each finer)
    if style in ("short", "messy"):
        n, thin = int(max(n, 330) * (1.7 if style == "short" else 1.35)), 0.55
    r = roots(p, inside, n, seed) + roots(p, lambda q: 0.0 < p.scalp(p.at(q.x, q.y, q.z), recede) < 0.010, int(n * 0.4), seed + 40)
    base_slim = lambda co: max(0.0 if style in ("back", "bun", "long") else 0.45, smooth(p.scalp(co, recede), 0.0, 0.016))             # noqa: E731
    r = [g for g in r if not (abs(p.unat(g[0]).x) > 0.077 and -0.045 < p.unat(g[0]).y < 0.035 and p.unat(g[0]).z < 1.612)]     # (not on the ears)
    r.sort(key=lambda g: g[0].z)
    p.look["cap"] = max(p.look.get("cap", 0.0), 0.95)
    side = kw.pop("part", 0.0)

    def back(q, t):
        return (q.x * 1.2, 1.0, 0.55 if q.y < -0.06 else -0.15 - max(0, q.y) * 4)

    def long_(q, t):       # back over the head, then down behind it
        if q.y > 0.045 or t > 0.45:
            return (q.x * 1.5, 0.30 * (1 - t), -1.4)
        return (q.x * 1.2, 1.0, 0.55 if q.y < -0.06 else -0.25 - max(0, q.y) * 7)

    parted = lambda q: max(-1.0, min(1.0, (q.x - side) / 0.012 + 0.6 * hum(q.y * 60, q.x * 200)))       # noqa: E731

    def crown(q, t):       # out from the parting, back off the face, then down, close to the head
        s = parted(q)
        up = smooth(q.z, 1.56, 1.64)
        return (s * (0.25 + 0.9 * up) * (1.0 - smooth(t, 0.12, 0.45)) - (1.0 if q.x > 0 else -1.0) * 1.1 * smooth(abs(q.x), 0.082, 0.112), (1.0 if q.y < -0.075 else 0.35 if q.y < 0 else 0.5) * (0.35 + 0.65 * up), 0.1 * up - 1.5 * (1 - up) - 2 * t)

    def messy(q, t):
        s = parted(q)
        return (s * 0.7 + 0.5 * hum(q.x * 40, q.y * 40, seed), -0.55 * (q.y < -0.04) + (0.5 if q.y > 0 else 0.1), 0.35 - 1.3 * t)

    def swept(q, t):       # over from a parting
        s = parted(q)
        return (s * 1.0, 0.45, 0.25 - 1.2 * t)
    flows = {"back": (back, dict(length=0.13, lift=(0.002, 0.014), fall=0.25)),
             "short": (messy, dict(length=0.03, lift=(0.002, 0.009), wide=0.016, steps=4, fall=0.1, wild=0.35)),
             "messy": (messy, dict(length=0.066, lift=(0.002, 0.024), fall=0.25, wild=0.42, free=0.35, steps=6)),
             "long": (long_, dict(length=0.36, lift=(0.003, 0.022), fall=0.95, steps=11, wide=0.024)),
             "down": (crown, dict(length=0.36, lift=(0.003, 0.017), fall=1.0, steps=11, wide=0.024, wild=0.12)),
             "side": (swept, dict(length=0.12, lift=(0.002, 0.02), fall=0.3)),
             "bun": (back, dict(length=0.16, lift=(0.002, 0.008), fall=0.0, wild=0.08)),
             "curls": (crown, dict(length=0.16, lift=(0.006, 0.04), fall=0.7, curl=0.007, steps=13, wide=0.018, wild=0.5, free=0.5))}
    flow, base = flows[style]
    base.update(kw)
    base["wide"] = base.get("wide", 0.02) * thin
    flow = base.pop("flow", flow)
    return grow(p, material, r, flow, tree=tree or p.tree, seed=seed, slim=base_slim, **base)


def beard(p, material, long=0.05, n=210, seed=5, wide=0.016, chin=0.0, fall=0.7, tree=None, moustache=0.03, cheeks=0.0, lift=(0.002, 0.016), only=None, steps=5):
    """long: metres at the cheeks and jaw; chin: more at the chin."""
    def inside(q):
        x = abs(q.x)
        if q.y > -0.035 or q.z < 1.452:
            return False
        if only and not only(q):
            return False
        return q.z < 1.505 + cheeks + max(0.0, x - 0.034) * 1.25 and (x > 0.027 or q.z < 1.488) and x < 0.082
    steps = min(steps, 6)
    r = roots(p, inside, min(1050, int(n * 4.2)), seed)
    wide *= 0.40
    p.look["stubble"] = max(p.look.get("stubble", 0.0), 0.8 if only is None else 0.0)       # (skin full of roots under it)
    grow(p, material, r, lambda q, t: (q.x * 5, -0.5 + 0.5 * t, -1.0), lambda q: long * (0.55 + 0.45 * smooth(-q.y, 0.05, 0.12)) + chin * bump(math.hypot(q.x, (q.y + 0.13) * 0.8, q.z - 1.465), 0.05),
         wide, 0.003, steps, lift, fall, tree=tree, seed=seed, bind="skin", free=0.35, wild=0.2)
    if moustache:
        m = roots(p, lambda q: abs(q.x) < 0.028 and 1.5115 < q.z < 1.529 and q.y < -0.13, 150, seed + 1)
        grow(p, material, m, lambda q, t: (1.6 if q.x > 0 else -1.6, 0.12 + abs(q.x) * 8, -0.35 - 1.6 * t), moustache, 0.0052, 0.0022, 5, (0.003, 0.009), 0.3, seed=seed + 1, bind="head", free=0.2, wild=0.12)


def brows(p, material, thick=1.0, long=0.0085, auto=False):
    """Hair by hair, along the painted ones (body.brow_line): up at the nose, then lying down outward. thick: how bushy."""
    p.browed = True
    hid = is_hidden(p)
    me = p.body.data
    if auto and any(hid(v.index, v.co) for v in me.vertices if (v.co - p.at(0.03, -0.14, 1.597)).length < 0.006 * p.headsize):
        return
    import random
    rng = random.Random(9)
    thick *= 0.85 if p.sex == "female" else 1.1
    for s in (1, -1):
        r = []
        for i in range(int(170 * min(1.4, thick))):
            x = 0.0105 + 0.045 * rng.random()
            z, w = brow_line(x)
            hit = p.tree.ray_cast(p.at(x * s, -0.25, z + w * thick * rng.uniform(-0.8, 0.8)), Vector((0, 1, 0)))
            if hit[0]:
                r.append((hit[0], hit[1]))
        r.sort(key=lambda g: g[0].x * s)
        if r:
            grow(p, material, r, lambda q, t: (s * (0.35 + 0.9 * smooth(q.x * s, 0.010, 0.026)), 0.3, 1.0 - 1.25 * smooth(q.x * s, 0.010, 0.036)), long * min(1.2, 0.7 + 0.3 * thick), 0.00115, 0.0005, 3, (0.0004, 0.0014), 0.0, seed=8, bind="head", wild=0.14)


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
