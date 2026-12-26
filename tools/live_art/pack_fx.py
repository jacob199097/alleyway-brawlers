"""Puts what tools/blender/make_live_fx.py made onto the two sheets living card art plays from (card_live.gdshader):

  assets/live/fx.webp     48 frames of each effect, 16 across and 3 down, 128 x 160 each. Red: how hot or thick it is
                          (the shader inks it in bands, in any colours), green: how lit. From the top: fire, smoke,
                          burst, splash, bolt, sparks
  assets/live/props.webp  16 frames (across) of each tumbling thing (down), in colour, as PROPS in make_live_fx.py
"""
import glob, math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SRC, OUT = os.path.join(ROOT, 'builds', 'live_fx'), os.path.join(ROOT, 'assets', 'live')
W, H, N = 128, 160, 48


def size(a, w=W, h=H):
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((w, h), Image.BICUBIC))


def loop(a, start, blend):
    """N frames from start whose end runs into its beginning."""
    out = a[start:start + N].copy()
    for i in range(blend):
        k = (i + 1) / (blend + 1)
        out[N - blend + i] = out[N - blend + i] * (1 - k) + a[start - blend + i] * k
    return out


def fire():
    a = np.load(os.path.join(SRC, 'fire.npy'))
    a = a[:, :, :int(a.shape[2] * (1 - .17 / 2))]
    heat = np.clip(a[:, 0] / (np.percentile(a[24:, 0].max((1, 2)), 50) * .78), 0, 1)
    h, w = heat.shape[1:]
    y, x = np.linspace(0, 1, h)[:, None], np.linspace(-1, 1, w)[None]
    # (its round source narrowed to a wick)
    heat = heat * np.clip((.16 + .9 * np.clip((1 - y) * 5, 0, 1) - abs(x) * 1.6) * 4, 0, 1) * np.clip((1 - y) * 22, 0, 1)
    f = loop(heat, 24, 12)
    return [np.dstack([size(i), size(i)]) for i in f]


def smoke():
    a = np.load(os.path.join(SRC, 'smoke.npy'))[:, 1]
    a = a[:, :int(a.shape[1] * (1 - .15 / 2))]
    a = np.clip(a / np.percentile(a[50:].max((1, 2)), 50), 0, 1) ** .6
    h, w = a.shape[1:]
    y = np.linspace(0, 1, h)[:, None]
    a = a * np.clip((1 - y) * 14, 0, 1) * np.clip(y * 5, 0, 1)
    out = []
    for i in loop(a, 60, 14):
        t = size(i)
        b = np.asarray(Image.fromarray((np.clip(t, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.6)), np.float32) / 255
        gy, gx = np.gradient(b)
        out.append(np.dstack([t, np.clip(.5 + gy * 6 + gx * 4, 0, 1)]))   # (lit from the upper left)
    return out


def burst():
    a = np.load(os.path.join(SRC, 'burst.npy'))
    hot, th = a[:, 0] / (a[:, 0].max() * .55), a[:, 1] / (a[:, 1].max() * .6)
    return [np.dstack([size(np.clip(np.maximum(h, s * .30), 0, 1)), size(np.clip(h, 0, 1))]) for h, s in zip(hot, th)]


def splash():
    """Water thrown up, once through: a fine spray, streaks of it going up and round drops coming down."""
    rnd, K, out = random.Random(11), 3, []
    ps = []
    for _ in range(330):
        lean = rnd.gauss(0, .42)
        up = rnd.uniform(2.6, 8.2) * max(.35, 1 - abs(lean) * .55)
        ps.append((rnd.uniform(0, 7), lean * 3.6 + rnd.gauss(0, .3), up, .45 + 1.9 * rnd.random() ** 3.2))
    for f in range(N):
        im = Image.new('L', (W * K, H * K))
        d = ImageDraw.Draw(im)
        for born, vx, vy, r in ps:
            t = f * .95 - born
            if t < 0:
                continue
            at = lambda u: ((W / 2 + vx * u) * K, (H + 1 - vy * u + .16 * u * u) * K)
            x, y = at(t)
            x2, y2 = at(max(0, t - .5 - 1.1 * max(0, 1 - t / 16)))
            if y > H * K + 6:
                continue
            rr = r * K * (1 - .35 * t / N)
            tone = int(255 * (.62 + .38 * min(1, r / 1.6)) * max(0, min(1, (N - 1 - f) / 9)))
            d.line((x, y, x2, y2), fill=tone, width=max(1, round(rr * 1.5)))
            d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=tone)
        a = np.asarray(im.resize((W, H), Image.LANCZOS), np.float32) / 255
        mist = np.asarray(im.filter(ImageFilter.GaussianBlur(5 * K)).resize((W, H), Image.LANCZOS), np.float32) / 255
        out.append(np.dstack([np.clip(a + mist * .55, 0, 1), np.clip(a * 1.1, 0, 1)]))
    return out


def bolt():
    """12 bolts, 4 frames each: the strike, its branches, and what's left of it."""
    rnd, out = random.Random(7), []

    def path(x0, y0, x1, y1, rough):
        p = [(x0, y0), (x1, y1)]
        while len(p) < 34:
            q = [p[0]]
            for a, b in zip(p, p[1:]):
                q += [((a[0] + b[0]) / 2 + (rnd.random() - .5) * rough, (a[1] + b[1]) / 2 + (rnd.random() - .5) * rough * .5), b]
            p, rough = q, rough * .52
        return p
    K = 3
    for _ in range(12):
        main = path(W / 2 + rnd.uniform(-8, 8), -4, W / 2 + rnd.uniform(-5, 5), H - 3, 62)
        arms = []
        for i in rnd.sample(range(5, len(main) - 8), 4):
            x, y = main[i]
            s = rnd.choice((-1, 1))
            arms.append(path(x, y, x + s * rnd.uniform(18, 46), min(H, y + rnd.uniform(20, 58)), 22))
        for w, keep, amt in ((3.4, 1, 1), (2.6, 1, 1), (1.6, .7, .75), (.9, .35, .45)):
            im = Image.new('L', (W * K, H * K))
            d = ImageDraw.Draw(im)
            for j, p in enumerate([main] + arms):
                n = max(2, int(len(p) * (1 if j == 0 else keep)))
                for i, (a, b) in enumerate(zip(p[:n], p[1:n])):
                    ww = w * K * (1 if j == 0 else .55 * (1 - i / n) + .1)
                    d.line((a[0] * K, a[1] * K, b[0] * K, b[1] * K), fill=255, width=max(1, round(ww)))
            core = np.asarray(im.resize((W, H), Image.LANCZOS), np.float32) / 255
            halo = np.asarray(im.filter(ImageFilter.GaussianBlur(7 * K)).resize((W, H), Image.LANCZOS), np.float32) / 255
            edge = np.linspace(-1, 1, W)[None]
            halo = halo * np.clip((1 - abs(edge)) * 5, 0, 1)
            out.append(np.dstack([np.clip(core * amt + halo * .5 * amt, 0, 1), np.clip(core * amt, 0, 1)]))
    return out


def sparks():
    """A shower of sparks from the foot of the frame, thrown up and falling back: streaks that loop."""
    rnd, K, out = random.Random(3), 3, []
    ps = [(rnd.random() * N, rnd.uniform(14, 30), rnd.gauss(0, 2.3), rnd.uniform(3.2, 8.5), rnd.uniform(.7, 1.5)) for _ in range(150)]
    for f in range(N):
        im = Image.new('L', (W * K, H * K))
        d = ImageDraw.Draw(im)
        for born, life, vx, vy, w in ps:
            t = (f - born) % N
            if t > life:
                continue
            at = lambda u: (W / 2 + vx * u, H - 4 - vy * u + .19 * u * u)
            a, b = at(t), at(max(0, t - 1.5))
            d.line((a[0] * K, a[1] * K, b[0] * K, b[1] * K), fill=int(255 * (1 - t / life) ** .5), width=max(1, round(w * K * (1 - .5 * t / life))))
        c = np.asarray(im.resize((W, H), Image.LANCZOS), np.float32) / 255
        g = np.asarray(im.filter(ImageFilter.GaussianBlur(3 * K)).resize((W, H), Image.LANCZOS), np.float32) / 255
        out.append(np.dstack([np.clip(c + g * .5, 0, 1), c]))
    return out


sheet = np.zeros((H * 3 * 6, W * 16, 3), np.uint8)
for e, make in enumerate((fire, smoke, burst, splash, bolt, sparks)):
    for i, f in enumerate(make()):
        y, x = (e * 3 + i // 16) * H, i % 16 * W
        sheet[y:y + H, x:x + W, :2] = (np.clip(f, 0, 1) * 255).astype(np.uint8)
# (what reaches the top or the sides thins out before it gets there: no straight edges)
yy, xx = np.arange(H)[:, None], np.arange(W)[None]
rim = np.clip(yy / 26, 0, 1) * np.clip(np.minimum(xx, W - 1 - xx) / 9, 0, 1)
for y in range(0, sheet.shape[0], H):
    if y // H // 3 == 4:   # (a bolt comes from the top)
        continue
    for x in range(0, sheet.shape[1], W):
        cell = sheet[y:y + H, x:x + W, 0]
        cell[:] = np.where(cell < 14, 0, cell * rim)
        light = sheet[y:y + H, x:x + W, 1]   # (light only where there's something: the two channels share their colour detail)
        light[:] = light * np.clip(cell / 24.0, 0, 1)
# (each frame's rim empty, so one never bleeds into the next)
for x in range(0, sheet.shape[1], W):
    sheet[:, x] = sheet[:, x + W - 1] = 0
for y in range(0, sheet.shape[0], H):
    sheet[y] = 0
os.makedirs(OUT, exist_ok=True)
Image.fromarray(sheet).save(os.path.join(OUT, 'fx.webp'), quality=88, method=6)
files = sorted(glob.glob(os.path.join(SRC, 'props', '*.png')))
rows = 1 + max(int(os.path.basename(f)[:2]) for f in files)
props = Image.new('RGBA', (16 * W, rows * W))
for f in files:
    r, c = (int(x) for x in os.path.basename(f)[:-4].split('_'))
    im = Image.open(f).convert('RGBA')
    if r == 11:   # (glass: seen through but for its edges and shine)
        a = np.asarray(im).astype(np.float32)
        a[..., 3] *= 1 - .5 * np.clip(1 - np.abs(a[..., :3].mean(-1) - 165) / 45, 0, 1)
        im = Image.fromarray(a.astype(np.uint8))
    props.paste(im, (c * W, r * W))
props.save(os.path.join(OUT, 'props.webp'), quality=88, method=6)
print('fx', sheet.shape, os.path.getsize(os.path.join(OUT, 'fx.webp')) // 1024, 'KB; props', props.size, os.path.getsize(os.path.join(OUT, 'props.webp')) // 1024, 'KB')
