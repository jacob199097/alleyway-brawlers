# What becomes of a filmed arena (render_arena.py): from what Cycles saw to a page of the comic. The light's drawn
# together into a picture's range, the lamps bloom, the paint is laid on in patches (Kuwahara) with a small brush and the grain
# of things put back over it, a little light is caught along the top of whatever stands before something, and over it goes the
# ink: a thin line along every edge a hand would follow (where the depth or the way a surface faces breaks), a heavy one
# round what stands out, and shade into the nooks. What's behind something nearer is a little darker all round it (apart), and what
# turns away from us a little darker than what faces us: so everything stands off what it's in front of.
import numpy as np


def read(path):
    import OpenImageIO as oiio
    f = oiio.ImageInput.open(path)
    out, i = {}, 0
    while f.seek_subimage(i, 0):                             # (each pass is a picture of its own in the file)
        sp = f.spec()
        a = np.nan_to_num(np.asarray(f.read_image(i, 0, 0, sp.nchannels, oiio.FLOAT), np.float32).reshape(sp.height, sp.width, sp.nchannels), nan=0.0, posinf=1e10, neginf=0.0)
        for j, n in enumerate(sp.channelnames):
            k = n.split(".")
            out.setdefault(k[-2] if len(k) > 1 else "Combined", {})[k[-1]] = a[..., j]
        i += 1
    f.close()
    if "A" in out.get("Combined", {}):
        out["alpha"] = {"V": out["Combined"]["A"]}
    # (one pixel that came out as no number at all would go black, and everything right of it and under it once it's blurred)
    return {k: (np.minimum(np.stack([v[c] for c in ("R", "G", "B")], -1), 500.0) if "R" in v else np.stack([v[c] for c in ("X", "Y", "Z")], -1) if "Y" in v else next(iter(v.values()))) for k, v in out.items()}


def blur(a, r):
    """Gaussian enough: three boxes."""
    if r < 0.4:
        return a
    n = max(1, int(round(r * 1.88)))
    n += 1 - n % 2
    for _ in range(3):
        for ax in (0, 1):
            p = [(0, 0)] * a.ndim
            p[ax] = (n // 2 + 1, n // 2)
            c = np.cumsum(np.pad(a, p, mode="edge").astype(np.float64), axis=ax)
            lo = [slice(None)] * a.ndim
            hi = [slice(None)] * a.ndim
            lo[ax], hi[ax] = slice(0, -n), slice(n, None)
            a = ((c[tuple(hi)] - c[tuple(lo)]) / n).astype(np.float32)
    return a


def lum(c):
    return c @ np.array([0.2627, 0.678, 0.0593], np.float32)


def ease(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def calm(p, tall):
    """A bright still picture (snow): the ground under the cards turned down, so they read, as arena3d.gdshader does it for the
    3D arena. p: the picture, 0 to 1; tall: how much of it there is above and below the screen, as a share of the screen."""
    h, w = p.shape[:2]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = (x + 0.5) / w, ((y + 0.5) / h - 0.5) * tall + 0.5
    b = (np.abs(x - 0.5625) / 0.335) ** 3 + (np.abs(y - 0.405) / 0.43) ** 3
    table = 1.0 - ease(b ** (1 / 3), 0.45, 1.35)
    inside = p[(b < 0.6)]
    much = 0.38 * ease(float((inside @ np.array([0.299, 0.587, 0.114], np.float32)).mean()), 0.27, 0.50)
    l = p.max(-1)
    p = p * (1.0 - much * (0.35 + 0.65 * ease(l, 0.05, 0.6)) * table)[..., None] ** np.array([1.18, 1.05, 0.72], np.float32)   # (snow in the shade is blue)
    q = (x - 0.53) ** 2 + ((y - 0.44) * 0.86) ** 2
    return p * (1.0 - much * 0.9 * ease(q * 1.9, 0.16, 0.85))[..., None]


def film_curve(c):
    """Linear light to a picture: soft in the highlights, deep in the blacks, colours kept strong when bright."""
    a, b, cc, d, e = 2.51, 0.03, 2.43, 0.59, 0.14
    y = lambda x: np.clip(x * (a * x + b) / (x * (cc * x + d) + e), 0, 1)          # noqa: E731
    l = np.max(c, -1, keepdims=True) + 1e-6
    hue = c / l * y(l)
    return (y(c) * 0.55 + hue * 0.45) ** (1 / 2.2)


def cloudy(x, y, seed=3):
    """Soft lumps, 0..1, over a plane."""
    grid = np.random.default_rng(seed).random((64, 64)).astype(np.float32)
    out, much = np.zeros_like(x), 0.0
    for size, k in ((0.32, 1.0), (0.8, 0.55), (1.9, 0.28)):
        a, b = x * size + 13.7 * k, y * size + 7.1 * k
        i, j = np.floor(a).astype(int), np.floor(b).astype(int)
        u, v = a - i, b - j
        u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
        at = lambda m, n: grid[(i + m) % 64, (j + n) % 64]                             # noqa: E731
        out += k * ((at(0, 0) * (1 - u) + at(1, 0) * u) * (1 - v) + (at(0, 1) * (1 - u) + at(1, 1) * u) * v)
        much += k
    return out / much


def air(c, z, eye, look, k, part=None):
    """What hangs in the air, worked out from where the lamps are (look["halo"]: how much of each lamp's light it catches on the way to the
    eye, brightest round the lamp) and lying low over the ground (look["mist"]: its colour, how thick, how high), lit by what's near."""
    step = 3
    at, turn, tx, ty, lamps = eye
    h, w = z.shape
    d = np.minimum(z[::step, ::step], 90.0)
    x0, y0, W, H = part or (0, 0, w, h)
    u = ((np.arange(0, w, step, dtype=np.float32) + x0) / W - 0.5) * 2 * tx
    v = (0.5 - (np.arange(0, h, step, dtype=np.float32) + y0) / H) * 2 * ty
    way = u[None, :, None] * turn[:, 0] + v[:, None, None] * turn[:, 1] - turn[:, 2]
    long_ = np.linalg.norm(way, axis=-1)
    way, l = way / long_[..., None], d * long_
    wide = lambda a: np.repeat(np.repeat(a, step, 0), step, 1)[:h, :w]                 # noqa: E731
    if look.get("halo", 1.0) > 0:
        w4, l4, got = way[::2, ::2], l[::2, ::2], 0.0
        for p, e in sorted(lamps, key=lambda q: -max(q[1]))[:360]:
            to = np.array(p, np.float32) - at
            b = w4 @ to
            off = np.sqrt(np.maximum(float(to @ to) - b * b, 0.0) + 0.09)
            got = got + ((np.arctan((l4 - b) / off) + np.arctan(b / off)) / off * np.exp(-off / 0.55))[..., None] * np.array(e, np.float32)
        if len(lamps):
            got = np.repeat(np.repeat(got, 2, 0), 2, 1)[:d.shape[0], :d.shape[1]]
            c = c + blur(wide(got), 4 * k) * 1.1e-4 * look.get("halo", 1.0)
    if look.get("mist"):
        tint, thick, high = look["mist"]
        p = at + way * l[..., None]
        deep = np.clip((high - p[..., 2]) / np.maximum(-way[..., 2], 0.12), 0, l)       # (how much of it there is on the way: a slab)
        mid = p - way * deep[..., None] * 0.5
        lumps = ease(cloudy(mid[..., 0], mid[..., 1]), 0.34, 0.70)
        mx, my, rx, ry = look.get("oval", (-0.4, 1.4, 6.3, 5.7))
        free = 1.0 if look.get("town") else ease(np.hypot((mid[..., 0] - mx) / rx, (mid[..., 1] - my) / ry), 0.88, 1.35)     # (none over the cards)
        f = 1 - np.exp(-thick * deep * (0.15 + 0.85 * lumps) * free)
        near = blur(np.minimum(c, 3.0)[::step, ::step], 26 * k / step)
        lit = near * 1.25 + np.array([((int(tint[i:i + 2], 16) / 255) ** 2.2) * 0.05 for i in (0, 2, 4)], np.float32)
        f = blur(wide(f.astype(np.float32)), 1.6 * k)[..., None]
        c = c * (1 - f) + wide(lit) * f
    return c


def kuwahara(c, r):
    """Patches of flat colour with clean edges, like paint: each pixel takes the calmest of the quarters round it."""
    best = np.zeros_like(c)
    total = np.zeros(c.shape[:2] + (1,), np.float32)
    m, q = blur(c, r * 0.55), blur(c * c, r * 0.55)
    var = np.maximum(0, (q - m * m)).sum(-1, keepdims=True)
    for k in range(8):
        a = np.pi * k / 4
        dy, dx = int(round(r * np.sin(a))), int(round(r * np.cos(a)))
        w = 1.0 / (1e-5 + np.roll(var, (dy, dx), (0, 1)) * 900) ** 3
        best += np.roll(m, (dy, dx), (0, 1)) * w
        total += w
    return best / total


def edges(z, n, fold_, px, far=300.0):
    """How much of a line there is at each pixel. px: how wide a line's reach is; fold_: how small a break in the depth counts (1: an arena's);
    far: beyond it everything's one distance."""
    out = np.zeros(z.shape, np.float32)
    zz = np.minimum(z, far)
    for dy, dx in ((0, px), (px, 0), (px, px), (px, -px)):
        a, b = (np.roll(zz, (dy, dx), (0, 1)), np.roll(zz, (-dy, -dx), (0, 1)))
        fold = np.abs(a + b - 2 * zz) / zz                 # (a break in the depth, not a slope)
        na, nb = np.roll(n, (dy, dx), (0, 1)), np.roll(n, (-dy, -dx), (0, 1))
        turn = 1 - (na * nb).sum(-1)
        e = np.maximum(ease(fold, 0.006 * fold_, 0.022 * fold_), ease(turn, 0.45, 1.1) * 0.75)
        out = np.maximum(out, e)
    return out


def read_picture(path):
    import bpy
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = "Non-Color"
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(im.size[1], im.size[0], 4)[::-1, :, :3].copy()
    bpy.data.images.remove(im)
    return a


def write(path, a, quality=92):
    import bpy
    h, w = a.shape[:2]
    im = bpy.data.images.new("out", w, h, alpha=a.shape[2] == 4)
    im.colorspace_settings.name = "Non-Color"
    if a.shape[2] == 3:
        a = np.concatenate([a, np.ones((h, w, 1), a.dtype)], -1)
    im.pixels.foreach_set(np.clip(a[::-1], 0, 1).astype(np.float32).ravel())
    im.file_format = {"jpg": "JPEG", "webp": "WEBP", "png": "PNG"}[path.rsplit(".", 1)[1]]
    im.filepath_raw = path
    im.save(quality=quality)
    bpy.data.images.remove(im)


def burn(p, depth, fires, sheet):
    """Flames painted into a still picture: the game's own fire (fire3d.gdshader), a frame of it at each place.
    fires: [x, y (of its foot, pixels), how far off, how high (pixels), colour (sRGB 0..1), which frame]."""
    h, w = p.shape[:2]
    ch, cw = sheet.shape[0] // 18, sheet.shape[1] // 16
    for x, y, d, tall, tint, f in fires:
        wide, up = tall * 0.8, tall * 0.96
        x0, x1, y0, y1 = int(x - wide / 2), int(x + wide / 2), int(y - up), int(y + tall * 0.04)
        xs, ys = np.arange(max(0, x0), min(w, x1)), np.arange(max(0, y0), min(h, y1))
        if len(xs) < 2 or len(ys) < 2:
            continue
        a = ((f // 16) + np.clip((ys - y0 + 0.5) / tall, 0.02, 0.98)) * ch - 0.5
        b = ((f % 16) + np.clip((xs - x0 + 0.5) / wide, 0.02, 0.98)) * cw - 0.5
        ia, ib = a.astype(int), b.astype(int)
        fa, fb = (a - ia)[:, None], (b - ib)[None]
        at = lambda i, j: sheet[np.minimum(i, sheet.shape[0] - 1)[:, None], np.minimum(j, sheet.shape[1] - 1)[None]]   # noqa: E731
        v = (at(ia, ib) * (1 - fb) + at(ia, ib + 1) * fb) * (1 - fa) + (at(ia + 1, ib) * (1 - fb) + at(ia + 1, ib + 1) * fb) * fa
        t = np.array(tint, np.float32)
        c = np.broadcast_to(np.array((0.03, 0.01, 0.01), np.float32), v.shape + (3,))
        for level, to in ((0.10, t * t * (0.75, 0.5, 0.6)), (0.24, t), (0.46, t * 0.45 + np.array((1.0, 0.95, 0.7)) * 0.55), (0.72, np.array((1.0, 0.98, 0.88)))):
            m = ease(v, level - 0.03, level + 0.03)[..., None]
            c = c * (1 - m) + to * m
        s = np.s_[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]
        m = (ease(v, 0.03, 0.075) * (depth[s] > d - 0.35))[..., None]
        p[s] = p[s] * (1 - m) + c * m
    return p


def apart(z, k, far=60.0):
    """How much of a shade there is behind what stands before something else (0 to 1), and how much of a light along its own near side: the
    depth itself sharpened, wide round what's big and close round what's small. (A floor that slopes away has neither.)"""
    d = np.log(np.clip(z, 0.5, far))
    step = max(1, int(2 * k))
    s = d[::step, ::step]
    dark, bright = np.zeros_like(s), np.zeros_like(s)
    for r, much in ((5, 0.55), (16, 0.75), (44, 1.0)):
        off = s - blur(s, r * k / step)                                         # (over 0: farther than what's round it)
        dark = np.maximum(dark, ease(off, 0.012, 0.16) * much)
        bright = np.maximum(bright, ease(-off, 0.012, 0.16) * much)
    # (back to its own size, and no further than the edge it's the shade of)
    wide = lambda a: blur(np.repeat(np.repeat(a, step, 0), step, 1)[:z.shape[0], :z.shape[1]], 0.6 * step)      # noqa: E731
    return wide(dark), wide(bright)


def develop(shot, look, k=1.0):
    """k: how fine the picture is (1: 1600 high)."""
    c = shot["Combined"] * look.get("exposure", 1.0) * np.array(look.get("white", (1.0, 1.0, 1.0)), np.float32)
    z, n, ao = shot["Depth"], shot["Normal"], shot.get("Ambient Occlusion", shot.get("AO"))
    if ao is not None and ao.ndim == 3:
        ao = ao[..., 0]
    # Air: what's far goes into the haze a little
    haze = np.array(look.get("haze", (0.0, 0.0, 0.0)), np.float32)
    f = (1 - np.exp(-np.maximum(0, np.minimum(z, 200) - look.get("clear_to", 9.0)) * look.get("thick", 0.02)))[..., None]
    c = c * (1 - f) + haze * f
    if "air" in look:                                                    # (night air over what's really far: how thick, from where to where)
        f = (look["air"][0] * ease(z, look["air"][1], look["air"][2]) * (z < 5000.0))[..., None]
        c = c * (1 - f) + haze * f
    if "Eye" in shot:
        c = air(c, z, shot["Eye"], look, k, shot.get("Part")).astype(np.float32)
    # The edges of the place fall away into the dark (look["edge"]: how far; span: how much of the usual picture this one shows)
    sx, sy = look.get("span", (1.0, 1.0))
    x0, y0, w, h = shot.get("Part", (0, 0, c.shape[1], c.shape[0]))          # (a piece of the picture: where it starts, and how big the whole is)
    u = (((np.arange(c.shape[1], dtype=np.float32) + x0) / max(1, w - 1) - 0.5) * sx - 0.03) / 0.52
    v = (((np.arange(c.shape[0], dtype=np.float32) + y0) / max(1, h - 1) - 0.5) * sy) / 0.60
    c = c * (1 - look.get("edge", 0.30) * ease(np.hypot(u[None], v[:, None]), 0.62, 1.25))[..., None]
    # The lamps bloom
    hot = np.maximum(0, c - 1.1)
    hot = np.minimum(hot, 12.0)
    c = c + blur(hot, 5 * k) * 0.16 + blur(hot, 22 * k) * 0.12 + blur(hot, 90 * k) * 0.10
    p = film_curve(np.maximum(0, c))
    # Paint: a small brush, and the grain of things (mortar, cracks, weave) put back over it, or up close it'd all be smears
    grain = p - blur(p, 2.2 * k)
    p = p * 0.45 + kuwahara(p, max(2, 2.6 * k)) * 0.55
    p = p + np.clip(grain, -0.10, 0.10) * look.get("grain", 0.75)
    l = lum(p)[..., None]
    wide = blur(l, 14 * k)
    p = p * np.clip(1 + (l - wide) * 1.1, 0.55, 1.7)
    l = lum(p)[..., None]
    p = np.clip(l + (p - l) * look.get("rich", 1.18), 0, 1)
    # Depth: a shade behind what stands before something, and its own near side a little up out of it
    shines = ease(blur(lum(shot["Emission"]), 2.0 * k), 0.15, 0.8) if "Emission" in shot else 0.0
    dark, bright = apart(z, k)
    deep = look.get("deep", 1.0) * (1 - shines)
    p = p * (1 - 0.46 * dark * deep)[..., None] ** np.array([1.0, 0.94, 0.82], np.float32)                       # (a cool one)
    p = np.clip(p * (1 + 0.16 * bright * deep)[..., None], 0, 1)
    # Ink (not on what's shining)
    lit = 1 - ease(blur(lum(shot["Emission"]), 1.5 * k), 0.15, 0.8) if "Emission" in shot else 1.0
    near = np.clip(look.get("pen", 11.0) / np.maximum(z, 1.0), 0.25, 1.0)
    fold_, far = look.get("fold", 1.0), look.get("far", 300.0)
    zz = np.minimum(z, far)
    # (the light caught along the top of whatever stands before something further off)
    r, top = max(2, int(round(3.0 * k))), np.zeros_like(z)
    for dy, dx, much in ((r, 0, 1.0), (r, r, 0.8), (r, -r, 0.8)):
        top = np.maximum(top, ease((np.roll(zz, (dy, dx), (0, 1)) - zz) / zz, 0.02 * fold_, 0.06 * fold_) * much)
    top = (blur(top, 0.9 * k) * near * lit * look.get("rim", 1.0))[..., None]
    p = np.clip(p + top * (p * 0.75 + 0.045), 0, 1)
    thin = blur(edges(z, n, fold_, max(1, int(round(1.1 * k))), far), 0.8 * k)
    thin = ease(thin, 0.10, 0.72) * (1 - 0.72 * ease(blur(thin, 5 * k), 0.16, 0.42))    # (where it's all edges, grass and netting, the pen lifts)
    q, thick = max(1, int(round(1.7 * k))), np.zeros_like(z)
    for dy, dx in ((0, q), (0, -q), (q, 0), (-q, 0), (q, q), (q, -q), (-q, q), (-q, -q)):
        thick = np.maximum(thick, ease((zz - np.roll(zz, (dy, dx), (0, 1))) / zz, 0.03 * fold_, 0.075 * fold_))
    thick = blur(thick, 0.8 * k)
    thick = ease(thick, 0.12, 0.70) * (1 - 0.80 * ease(blur(thick, 6 * k), 0.20, 0.50))
    e = np.maximum(thin * 0.74, thick * 0.95 * look.get("outline", 1.0)) * near * lit
    p = p * (1 - 0.92 * e[..., None] * look.get("ink", 1.0))
    if ao is not None:
        nook = (ease(blur(ao, 2.0 * k), 0.55, 0.12) * lit)[..., None]           # (what glows has no shade of its own: Blender calls that all shade)
        p = p * (1 - 0.55 * nook * look.get("ink", 1.0))
    return np.clip(p, 0, 1)
