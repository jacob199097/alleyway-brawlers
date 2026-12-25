"""Makes a cut-out booster pack or deck box solid again, where taking its background away took the dark parts of its art too.

  python tools/fill_cutout.py assets/underworld_booster.png assets/underworld_deckbox.png ...
  python tools/fill_cutout.py --check          every clan's pack and box: which have holes (exit 1 if any has)

Everything inside its outline becomes solid, over near-black (what was taken); the outline keeps its own edge. Then godot/tools/sync_assets.
Needs: pip install numpy pillow
"""
import glob, os, sys
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DARK = np.array((9, 6, 13), np.float32)


def hull(points):
    pts = sorted(set(map(tuple, points)))
    def half(ps):
        out = []
        for p in ps:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]
    return half(pts) + half(pts[::-1])


def ends(solid):
    """Each row's first and last solid pixel, a bite out of the edge evened out by the rows round it."""
    h, w = solid.shape
    a = np.where(solid.any(1), solid.argmax(1), w).astype(float)
    b = np.where(solid.any(1), w - 1 - solid[:, ::-1].argmax(1), -1).astype(float)
    pad = 12
    ea, eb = np.pad(a, pad, mode='edge'), np.pad(b, pad, mode='edge')
    return (np.array([np.percentile(ea[i:i + 2 * pad + 1], 30) for i in range(h)]), np.array([np.percentile(eb[i:i + 2 * pad + 1], 70) for i in range(h)]))


def inside(alpha, box):
    """What's within its outline: a box's is convex; a pack's is narrower in the middle, so row by row and column by column."""
    solid = alpha > 128
    h, w = solid.shape
    im = Image.new('L', (w, h))
    if box:
        ys, xs = np.nonzero(solid)
        ImageDraw.Draw(im).polygon(hull(zip(xs.tolist(), ys.tolist())), fill=255)
        return np.asarray(im) > 0
    x, y = np.arange(w)[None], np.arange(h)[:, None]
    l, r = ends(solid)
    t, b = ends(solid.T)
    return (x >= l[:, None] + 1) & (x <= r[:, None] - 1) & (y >= t[None] + 2) & (y <= b[None] - 2)


def look(path):
    a = np.asarray(Image.open(path).convert('RGBA')).astype(np.float32)
    ins = inside(a[..., 3], 'deckbox' in path)
    return a, ins, float((a[..., 3][ins] < 200).mean())


def main():
    args = sys.argv[1:]
    if '--check' in args:
        bad = 0
        for p in sorted(glob.glob(os.path.join(ROOT, 'assets', '*_booster.png')) + glob.glob(os.path.join(ROOT, 'assets', '*_deckbox.png'))):
            holes = look(p)[2]
            hole = holes > (0.03 if 'deckbox' in p else 0.01)  # (a box's rounded corners count a little: that's no hole)
            bad += hole
            print('%-26s %5.1f%% of it see-through%s' % (os.path.basename(p), holes * 100, '   <- fill it' if hole else ''))
        sys.exit(1 if bad else 0)
    for p in args:
        a, ins, holes = look(p)
        k = np.where(ins, 1.0, 0.0)[..., None]
        al = a[..., 3:] / 255
        rgb = np.where(k > 0, a[..., :3] * al + DARK * (1 - al), a[..., :3])
        out = np.concatenate([rgb, np.where(ins, 255, a[..., 3])[..., None]], -1)
        Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8), 'RGBA').save(p, optimize=True)
        print('%s: %.1f%% filled' % (os.path.basename(p), holes * 100))


if __name__ == '__main__':
    main()
