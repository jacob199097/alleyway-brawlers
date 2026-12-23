# Paints what cloth, leather, skin and metal look like from a hand's breadth away: small squares that repeat, laid over
# the people of Story Mode's cutscenes by godot/shaders/person3d.gdshader. Writes assets/surfaces/micro_<name>.webp
# (red, green: which way it leans; blue: how high):
#   blender --background --factory-startup --python tools/blender/make_micro.py
# The names' order is their number in make_cast.py (MICRO) and in the shader.
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy                                  # noqa: E402
import numpy as np                          # noqa: E402
from make_totems import ROOT                # noqa: E402

N = 512
OUT = os.path.join(ROOT, "assets", "surfaces")
Y, X = np.mgrid[0:N, 0:N] / N
TAU = 2 * np.pi
rng = np.random.default_rng(7)


def cloud(lo, hi, stretch=(1.0, 1.0)):
    """Noise that repeats, its lumps between 1/hi and 1/lo of the square."""
    f = np.fft.fft2(rng.standard_normal((N, N)))
    fy, fx = np.meshgrid(np.fft.fftfreq(N) * N, np.fft.fftfreq(N) * N, indexing="ij")
    r = np.hypot(fx * stretch[0], fy * stretch[1])
    keep = np.exp(-((np.log(np.maximum(r, 1e-6)) - np.log((lo * hi) ** 0.5)) / (0.5 * np.log(hi / lo) + 0.15)) ** 2)
    a = np.real(np.fft.ifft2(f * keep))
    return a / a.std()


def cells(n):
    """Distance to the nearest and the second nearest of n scattered points, round the edges too."""
    side = int(round(n ** 0.5))
    p = np.array([((i + 0.5 + rng.uniform(-0.42, 0.42)) / side, (j + 0.5 + rng.uniform(-0.42, 0.42)) / side) for i in range(side) for j in range(side)])
    a, b = np.full((N, N), 9.0), np.full((N, N), 9.0)
    for px, py in p:
        dx, dy = np.abs(X - px), np.abs(Y - py)
        d = np.hypot(np.minimum(dx, 1 - dx), np.minimum(dy, 1 - dy)) * side
        b = np.where(d < a, a, np.minimum(b, d))
        a = np.minimum(a, d)
    return a, b


def step(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def skin():
    a, b = cells(900)
    lines = step(b - a, 0.0, 0.32)
    p, _ = cells(260)
    return 0.55 * lines - 0.9 * (1 - step(p, 0.05, 0.26)) + 0.05 * cloud(40, 160)


def twill():
    u = (X * 18 + Y * 18) % 1.0
    along = (X * 18 - Y * 54) % 1.0
    ridge = np.sin(np.pi * u) ** 0.7
    return ridge * (0.72 + 0.28 * np.sin(np.pi * along)) + 0.045 * cloud(60, 220) + 0.05 * cloud(4, 14)


def knit():
    n, m = 10, 14
    x, y = X * n, Y * m
    col = x % 1.0 - 0.5
    lean = (y + np.abs(col) * 1.5) % 1.0 - 0.5
    leg = np.exp(-((np.abs(col) - 0.24) / 0.15) ** 2) * np.sqrt(np.maximum(0, 1 - (lean / 0.52) ** 2))
    strands = 0.07 * np.sin((np.abs(col) * 2.2 + lean * 0.9) * 26)
    return leg * (1 + strands) + 0.05 * cloud(50, 200)


def leather():
    a, b = cells(420)
    big, big2 = cells(40)
    return 0.8 * step(b - a, 0.02, 0.36) * (0.8 + 0.2 * np.cos(a * 2)) + 0.45 * step(big2 - big, 0.0, 0.14) + 0.05 * cloud(50, 200)


def metal():
    out = 0.12 * cloud(30, 200, (0.06, 1.0))
    for _ in range(90):          # scratches
        x0, y0, a, l = rng.random(), rng.random(), rng.normal(0.4, 0.7), rng.uniform(0.05, 0.4)
        dx, dy = (X - x0 + 0.5) % 1.0 - 0.5, (Y - y0 + 0.5) % 1.0 - 0.5
        s, d = dx * np.cos(a) + dy * np.sin(a), np.abs(-dx * np.sin(a) + dy * np.cos(a))
        out -= rng.uniform(0.3, 1.0) * np.exp(-(d * N / 0.9) ** 2) * step(l - np.abs(s), 0, 0.04)
    pits, _ = cells(300)
    return out - 0.25 * (1 - step(pits, 0.02, 0.12)) * (cloud(4, 12) > 0.3)


def velvet():
    return 0.30 * cloud(60, 250, (1.0, 0.4)) + 0.18 * cloud(8, 30, (1.0, 0.5))


def canvas():
    n = 14
    x, y = X * n, Y * n
    over = (np.floor(x) + np.floor(y)) % 2
    a, b = np.sin(np.pi * (x % 1)), np.sin(np.pi * (y % 1))
    thread = np.where(over > 0.5, a ** 0.6 * (0.55 + 0.45 * b), b ** 0.6 * (0.55 + 0.45 * a))
    return thread + 0.05 * cloud(60, 230) + 0.07 * cloud(3, 14, (1.0, 0.25))


def satin():
    return 0.16 * cloud(60, 240, (0.12, 1.0)) + 0.05 * np.sin(TAU * Y * 96)


NAMES = (skin, twill, knit, leather, metal, velvet, canvas, satin)
TILT = {"skin": 5.0, "twill": 7.0, "knit": 9.0, "leather": 7.0, "metal": 3.0, "velvet": 0.9, "canvas": 7.0, "satin": 0.6}


def main():
    for fn in NAMES:
        h = fn()
        h = (h - h.min()) / (h.max() - h.min())
        k = TILT[fn.__name__] * N / 512 * 1.6
        dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
        z = 1.0 / np.sqrt(dx * dx + dy * dy + 1)
        im = bpy.data.images.new(fn.__name__, N, N, alpha=False)
        im.colorspace_settings.name = "Non-Color"
        a = np.stack([-dx * z * 0.5 + 0.5, -dy * z * 0.5 + 0.5, h, np.ones_like(h)], -1).astype(np.float32)
        im.pixels.foreach_set(a.ravel())
        im.filepath_raw, im.file_format = os.path.join(OUT, "micro_%s.webp" % fn.__name__), "WEBP"
        bpy.context.scene.render.image_settings.quality = 95
        im.save(quality=94)
        print("MICRO", fn.__name__, os.path.getsize(im.filepath_raw) // 1024, "KB", h.mean())


main()
