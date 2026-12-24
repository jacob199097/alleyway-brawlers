"""The menus' painted backdrops, read as rooms: how far off everything in them is (room.gdshader moves them by it).

  python tools/live_art/make_rooms.py [picture ...]

For every backdrop in assets/ named in PICTURES (or given), writes assets/film/<picture>_z.png, a quarter of its size:
  red    how far off (black: nearest)
  green  the wet floor (what's reflected in it wavers)
  blue   lamps, neon and lit windows (they ebb and flow)
The rooms filmed in Blender (tools/blender/render_rooms.py) come with theirs. The depth model is make_layers.py's.
"""
import os, sys
import numpy as np
from PIL import Image, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_layers import MODEL, ROOT, arr, read_depth

PICTURES = ['menu_background', 'arena_lobby', 'arena_rooftop', 'bg_achievements', 'bg_auction_house', 'bg_card_library', 'bg_deck_builder', 'bg_shop']
SIZE = (960, 540)
FLOOR = {'bg_deck_builder': 1.0, 'arena_rooftop': 0.80}   # how far down the wet floor starts, where it isn't simply what's level (1: there's none, it's a table)


def soft(a, r):
    return arr(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)))


def ease(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def floor_of(near):
    """Where the floor is: how near it is grows evenly down the picture, so it's the plane most of the bottom agrees on."""
    h, w = near.shape
    ys, xs = np.mgrid[0:h, 0:w]
    rng, best, got = np.random.default_rng(1), 0, None
    low = np.flatnonzero((ys > h * 0.62) & (xs > w * 0.15) & (xs < w * 0.85))
    X, Y, N = xs.ravel() / w, ys.ravel() / h, near.ravel()
    for _ in range(400):
        i = rng.choice(low, 3, replace=False)
        A = np.stack([X[i], Y[i], np.ones(3)], 1)
        if abs(np.linalg.det(A)) < 1e-4:
            continue
        p = np.linalg.solve(A, N[i])
        if p[1] < 0.3:
            continue
        n = (np.abs(A.shape[0] and X[low] * p[0] + Y[low] * p[1] + p[2] - N[low]) < 0.025).sum()
        if n > best:
            best, got = n, p
    if got is None:
        return np.zeros_like(near)
    off = np.abs(X * got[0] + Y * got[1] + got[2] - N).reshape(h, w)
    return ease(off, 0.05, 0.02) * ease(ys / h, 0.50, 0.60)


def main():
    import onnxruntime as ort
    o = ort.SessionOptions()
    o.intra_op_num_threads = 4
    net = ort.InferenceSession(MODEL, o, providers=['CPUExecutionProvider'])
    for name in sys.argv[1:] or PICTURES:
        im = Image.open(os.path.join(ROOT, 'assets', name + '.jpg')).convert('RGB').resize(SIZE, Image.LANCZOS)
        near = read_depth(net, im)
        c = arr(im)
        l, most = c @ np.array([0.27, 0.67, 0.06], np.float32), c.max(-1)
        wet = floor_of(near)
        wet[:int(FLOOR.get(name, 0) * wet.shape[0])] = 0
        lit = np.maximum(ease(l, 0.55, 0.85), ease(most, 0.80, 0.97) * ease(most - c.min(-1), 0.3, 0.6)) * (1 - wet)
        # (a room is deeper than the model's even scale has it: what's far is drawn together)
        far = 1 - soft(near ** 0.85, 1.2)
        out = np.stack([far, soft(wet, 3), soft(lit, 2.5)], -1)
        Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).save(os.path.join(ROOT, 'assets', 'film', name + '_z.png'), optimize=True)
        print(name, 'floor %.0f%%, lit %.1f%%' % (wet.mean() * 100, lit.mean() * 100), flush=True)


if __name__ == '__main__':
    main()
