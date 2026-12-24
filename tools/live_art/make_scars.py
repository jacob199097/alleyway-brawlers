"""The scars on veteran cards (from tier 2; card_core.gdshaderinc, `vet_scars`): eight kinds, as relief, on one sheet.

  python tools/live_art/make_scars.py [--look <file.png>]

-> assets/veteran/scars.webp, 4 x 2 cells: claw, slash, hole, shot / crack, shatter, burn, scrape (godot/data/veterans.json "scars" goes
by these names). Red and green: which way the surface faces; blue: how deep; alpha: what it covers. The same mark is a
fresh scar on a Battle-Scarred card and mended with gold on a Street Legend: the shader does either from this.
Needs: pip install numpy pillow scipy.
"""
import os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as nd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
N, OUT = 768, 384
NAMES = ['claw', 'slash', 'hole', 'shot', 'crack', 'shatter', 'burn', 'scrape']
Y, X = np.mgrid[0:N, 0:N]
X, Y = (X + .5) / N * 2 - 1, (Y + .5) / N * 2 - 1


def ease(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(seed, size, rough=.5, deep=4):
    r = np.random.default_rng(seed)
    out, k, amp = np.zeros((N, N)), size, 1.0
    for _ in range(deep):
        c = max(2, int(round(N / max(k, 1.5))))
        g = nd.zoom(r.random((c + 3, c + 3)), N / c, order=3)[:N, :N]
        out += (g - .5) * amp
        k, amp = k / 2, amp * rough
    return out


def line(points, width, seed, wobble=.012):
    """How far each pixel is from a line, in the line's own (tapering) width: 0 its middle, 1 its edge."""
    p = np.array(points, float)
    best = np.full((N, N), 1e9)
    dx, dy = noise(seed, 60) * wobble * 2, noise(seed + 1, 60) * wobble * 2
    n = len(p) - 1
    for i in range(n):
        a, b = p[i], p[i + 1]
        d = b - a
        t = np.clip(((X + dx - a[0]) * d[0] + (Y + dy - a[1]) * d[1]) / max(d @ d, 1e-9), 0, 1)
        w = width((i + t) / n)
        best = np.minimum(best, np.hypot(X + dx - a[0] - t * d[0], Y + dy - a[1] - t * d[1]) / np.maximum(w, 1e-4))
    return best


def gouge(points, w, seed, burr=1.0):
    """Metal dragged through the card: a groove, what it pushed up along its sides."""
    d = line(points, lambda s: w * np.clip(np.sin(np.pi * np.clip(s, .015, .985)) ** .55, .04, 1), seed)
    d = d * (1 + noise(seed + 5, 26, .6) * .5)
    deep = ease(d, 1.0, .25)
    rim = np.exp(-((d - 1.22) / .24) ** 2) * (0.7 + 1.1 * noise(seed + 9, 34)) * burr
    return deep, np.clip(rim, 0, 1.4)


def arc(x, y0, y1, bend, lean=0.0, n=16):
    return [(x + bend * (1 - (2 * i / n - 1) ** 2) + lean * (i / n - .5), y0 + (y1 - y0) * i / n) for i in range(n + 1)]


def many(parts):
    deep, rim = np.zeros((N, N)), np.zeros((N, N))
    for a, b in parts:
        deep, rim = np.maximum(deep, a), np.maximum(rim * (1 - a), b * (1 - deep))
    return deep, rim


def claw():
    return many([gouge(arc(x, y0, y1, .13, .30), w, 10 * k) for k, (x, y0, y1, w) in enumerate(((-.50, -.62, .66, .060), (-.14, -.86, .84, .085), (.22, -.80, .80, .078), (.56, -.52, .60, .050)))])


def slash():
    return many([gouge(arc(.0, -.93, .93, .16, .75), .085, 71), gouge(arc(.26, -.30, .42, .07, .34), .030, 75), gouge(arc(-.24, -.10, .50, .05, .30), .022, 79)])


def crackle(starts, seed, w, long, turn=.42, split=.16):
    """Cracks that wander off and fork."""
    r = np.random.default_rng(seed)
    parts, todo = [], [(x, y, a, w0, ln) for x, y, a, w0, ln in starts]
    while todo and len(parts) < 40:
        x, y, a, w0, ln = todo.pop(0)
        pts = [(x, y)]
        steps = max(3, int(ln / .11))
        for i in range(steps):
            a += r.normal(0, turn * .3)
            b = a + r.choice([-1, 1]) * r.uniform(.2, 1.0) * turn       # (it jumps from side to side, it doesn't curl)
            x, y = x + .11 * np.cos(b), y + .11 * np.sin(b)
            pts.append((x, y))
            if r.random() < split and w0 > w * .35:
                todo.append((x, y, a + r.choice([-1, 1]) * r.uniform(.5, 1.0), w0 * .6, ln * r.uniform(.3, .6)))
        d = line(pts, lambda s, w0=w0: w0 * (1 - .85 * s), seed + len(parts), .008)
        parts.append((ease(d, 1.0, .3), np.exp(-((d - 1.5) / .5) ** 2) * .55 * ease(d, 6, 1.2)))
    return many(parts)


def hole():
    r = np.hypot(X, Y)
    a = np.arctan2(Y, X)
    n = noise(31, 70)
    rag = .20 * (1 + .30 * n + .10 * np.sin(a * 7 + n * 6))
    deep = ease(r / rag, 1.02, .86)
    crater = ease(r / rag, 1.9, 1.05) * (.45 + .5 * np.abs(noise(35, 40)))
    rim = np.exp(-((r / rag - 1.28) / .22) ** 2) * (.7 + noise(37, 40))
    c, cr = crackle([(.20 * np.cos(q), .20 * np.sin(q), q, .020, ln) for q, ln in ((.2, .55), (1.1, .38), (1.95, .62), (2.9, .4), (3.7, .6), (4.6, .42), (5.5, .58))], 40, .020, .5, .45, .12)
    return np.maximum(deep, np.maximum(c * .75, crater * .42)), np.maximum(rim, cr) * (1 - deep)


def shot():
    parts = []
    for i, (x, y, k) in enumerate(((-.45, -.35, .1), (.05, -.55, .085), (.48, -.22, .105), (-.12, -.02, .12), (.30, .32, .09), (-.52, .30, .08), (-.08, .58, .1), (.62, .55, .06))):
        r = np.hypot(X - x, Y - y) / (k * (1 + .3 * noise(50 + i, 40)))
        parts.append((np.maximum(ease(r, 1.02, .8), ease(r, 1.8, 1.1) * .35), np.exp(-((r - 1.3) / .25) ** 2) * (.75 + noise(60 + i, 30))))
    return many(parts)


def crack():
    return crackle([(-1.0, -.80, .72, .062, 2.5), (-.86, -.70, .16, .034, 1.0)], 23, .055, 2.4, .62, .15)


def shatter():
    c = crackle([(.05 * np.cos(q), .05 * np.sin(q), q, .030, ln) for q, ln in ((.1, .9), (.75, .7), (1.5, .95), (2.2, .65), (2.9, .9), (3.6, .75), (4.4, .95), (5.1, .6), (5.75, .85))], 90, .03, .9, .34, .10)
    r, a = np.hypot(X, Y), np.arctan2(Y, X)
    parts = [c]
    for k, (rad, seed) in enumerate(((.24, 3), (.44, 5), (.66, 9))):     # (rings, broken between the rays)
        d = np.abs(r - rad * (1 + .05 * np.sin(a * 9 + k * 2) + .10 * noise(seed, 60))) / (.014 - .002 * k)
        on = ease(noise(seed + 1, 110), .02 + .06 * k, .10 + .06 * k)
        parts.append((ease(d, 1, .3) * on, np.exp(-((d - 1.7) / .6) ** 2) * .4 * on))
    r2 = r / (.11 * (1 + .4 * noise(12, 50)))
    parts.append((ease(r2, 1.05, .8), np.exp(-((r2 - 1.35) / .3) ** 2)))
    return many(parts)


def burn():
    """Scorched card, its edge eaten away, cracked like a coal: its depth is only the cracks (they still burn, or they're filled with gold)."""
    r = np.hypot(X * 1.05, Y * .95) + noise(21, 190, .55, 6) * .42
    char = ease(r, .92, .42)
    # Cracks: the edges between cells (each pixel's two nearest of some scattered points)
    g = np.random.default_rng(8)
    p = np.stack(np.meshgrid(np.linspace(-1, 1, 8), np.linspace(-1, 1, 8)), -1).reshape(-1, 2) + g.uniform(-.11, .11, (64, 2))
    wx, wy = X + noise(22, 60) * .10, Y + noise(23, 60) * .10
    d = np.sort(np.stack([np.hypot(wx - a, wy - b) for a, b in p]), 0)
    w = .024 * (1.2 + 1.6 * noise(27, 120)) * ease(r, .62, .30)
    crack = ease((d[1] - d[0]) / np.maximum(w, 1e-4), 1.0, .25) * ease(r, .60, .50)
    plates = ease(d[1] - d[0], .0, .16)
    return char, crack, plates * char * .5 + noise(24, 24, .7) * char * .35


def scrape():
    r = np.random.default_rng(5)
    parts = []
    for i in range(17):
        x, y, ln = r.uniform(-.55, .5), r.normal(0, .42), r.uniform(.25, .75)
        parts.append(gouge([(x - ln * .5, y + ln * .10), (x, y + r.normal(0, .015)), (x + ln * .5, y - ln * .10)], r.uniform(.010, .030), 200 + i * 11, .8))
    return many(parts)


def cell(name):
    got = globals()[name]()
    char = None
    if len(got) == 3:                              # (the burn: what it covers, its cracks, its surface)
        char, deep, h = got
        h = nd.gaussian_filter(h - deep * .5, 1.6)
        rim = 0 * deep
    else:
        deep, rim = got
        rim = np.clip(rim, 0, 1.2)
        h = nd.gaussian_filter(rim * .55 - deep, 1.6)
    gy, gx = np.gradient(h)
    k = 9.0
    nx, ny = -gx * k, gy * k                       # (green up)
    ln = np.sqrt(nx * nx + ny * ny + 1)
    edge = ease(np.maximum(np.abs(X), np.abs(Y)), 1.0, .93)          # (nothing cut off by its cell)
    cover = np.clip(np.maximum(ease(deep, .02, .25), ease(rim, .08, .5) * .95), 0, 1) * edge
    if char is not None:
        cover = char * edge
    a = np.stack([nx / ln * .5 + .5, ny / ln * .5 + .5, np.clip(deep, 0, 1), cover], -1)
    return a.reshape(OUT, N // OUT, OUT, N // OUT, 4).mean((1, 3))


def main():
    os.makedirs(os.path.join(ROOT, 'assets', 'veteran'), exist_ok=True)
    cells = [cell(n) for n in NAMES]
    sheet = np.concatenate([np.concatenate(cells[:4], 1), np.concatenate(cells[4:], 1)], 0)
    im = Image.fromarray((np.clip(sheet, 0, 1) * 255).round().astype(np.uint8), 'RGBA')
    im.save(os.path.join(ROOT, 'assets', 'veteran', 'scars.webp'), quality=92, method=6, exact=True)
    if '--look' in sys.argv:
        n = sheet[..., :2] * 2 - 1
        lit = np.clip(n[..., 0] * -.6 + n[..., 1] * .7 + .35, 0, 1.4)
        paper = np.array((.42, .22, .16))
        fresh = (paper * .5 + .5 * np.array((.8, .75, .7))) * lit[..., None] * (1 - sheet[..., 2:3]) + sheet[..., 2:3] * .03
        a = sheet[..., 3:]
        lit2 = np.clip(n[..., 0] * .6 - n[..., 1] * .7 + .45, 0, 1.5)
        gold = np.array((1, .72, .28)) * lit2[..., None]
        two = np.concatenate([paper * (1 - a) + fresh * a, paper * (1 - a) + gold * a], 0)
        Image.fromarray((np.clip(two, 0, 1) ** (1 / 1.6) * 255).astype(np.uint8)).save(sys.argv[sys.argv.index('--look') + 1])


if __name__ == '__main__':
    main()
