"""What's behind the thin things in the menus' rooms: wires, washing lines, railings, bulbs, bottles. The rooms lean with the mouse (godot/shaders/slide.gdshaderinc),
near things sliding past far ones, and what a wire hid in the picture is then looked for where it isn't: it has to be painted once.

    python tools/live_art/make_under.py [picture]...         (menu_background bg_shop ...; all of them without. After render_rooms.py's pictures are in assets)
    python tools/live_art/make_under.py --in <folder> <picture>...        (a season's, where they are: builds/holiday_src menu_background_winter)
    python tools/live_art/make_under.py --bare <folder> [--in ...] <picture>...        (<picture>_bare.jpg and _bare_z.png are there: below)

Reads assets/<picture>.jpg and assets/film/<picture>_z.png. Writes assets/film/<picture>_u.webp (the picture without them, half as big) and how far off that is into
the map's own fourth channel (a tenth to one: the import mends the colours of dots clearer than that). The map as it's filmed has a margin round everything, for
its ink: round thin things it's made narrower, so a wire doesn't take a strip of the wall with it, and what's left of their ink on the wall is painted over (the
picture's fourth channel says where: a half, no; one, yes). Where a lot hangs in the open there's little left to guess from: film the room without it
(render_rooms.py "bare": <picture>_bare.jpg, _bare_z.png) and that's what's behind it (the main menu's winter alley; elsewhere the guess is as good, and keeps the bulbs' glow). A map that has been through here isn't done twice: film it again, or fetch the filmed one.
"""
import glob
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets")
THIN = 13          # (as wide as this to either side, in the map's dots: half the picture's)
INK = 3            # the ink beside a thing goes with it
FAR = 44           # how far to look for something to go on with
SAME = 0.045       # as far off as each other


def under(name, folder=None, bare=None):
    film = folder or os.path.join(ROOT, "film")
    picture = Image.open(os.path.join(folder or ROOT, name + ".jpg")).convert("RGB")
    at = os.path.join(film, name + "_z.png")
    z = np.asarray(Image.open(at))
    if z.shape[2] == 4:
        print("%-20s has been done" % name)
        return
    h, w = z.shape[:2]
    whole = np.asarray(picture.resize((w, h), Image.LANCZOS)).astype(np.float32)
    all_near = near = 1 - z[..., 0].astype(np.float32) / 255
    if bare:                                        # (the same room without what hangs in it: only its railings and the like are guessed behind)
        picture = Image.open(os.path.join(bare, name + "_bare.jpg")).convert("RGB")
        near = np.minimum(1 - np.asarray(Image.open(os.path.join(bare, name + "_bare_z.png")))[..., 0].astype(np.float32) / 255, near)
    img = np.asarray(picture.resize((w, h), Image.LANCZOS)).astype(np.float32)
    y, x = np.mgrid[-THIN:THIN + 1, -THIN:THIN + 1]
    disk = x * x + y * y <= (THIN + 0.3) ** 2
    behind = np.minimum(ndimage.grey_opening(near, footprint=disk, mode="nearest"), near)
    thin = near - behind > 0.012
    hole = ndimage.binary_dilation(thin, iterations=INK)
    ys, xs = np.nonzero(hole)
    want = behind[ys, xs]
    # Each way from every hidden dot, the first that shows and is as far off as what's behind there
    ways = [(np.cos(a), np.sin(a)) for a in np.arange(16) * np.pi / 8]
    reach = np.full((16, len(ys)), 999.0, np.float32)
    for n, (dx, dy) in enumerate(ways):
        for k in range(1, FAR + 1):
            px, py = np.rint(xs + dx * k).astype(int), np.rint(ys + dy * k).astype(int)
            ok = (reach[n] > 900) & (px >= 0) & (px < w) & (py >= 0) & (py < h)
            px, py = np.clip(px, 0, w - 1), np.clip(py, 0, h - 1)
            ok &= ~hole[py, px] & (np.abs(near[py, px] - want) < SAME)
            reach[n][ok] = k
    both = reach[:8] + reach[8:]                    # across it, from one side to the other: the shortest way over
    best = both.argmin(0)
    i = np.arange(len(ys))
    one = both[best, i] > 900                       # (only one side has any)
    alone = reach.argmin(0)
    a, b = np.where(one, alone, best), np.where(one, alone, best + 8)
    dirs = np.array(ways, np.float32)

    # Behind a bulb is its glow, as bright as at its edge (what's farther out is dark: the glow would have a hole in it)
    lamps = ndimage.binary_dilation(ndimage.binary_opening(thin & (z[..., 2] > 150), iterations=2), iterations=8) & hole
    lamp = lamps[ys, xs]

    def beyond(way):
        """What's there turned over at the edge, as far beyond it as this is short of it (or the edge itself)."""
        k = np.minimum(reach[way, i], FAR)
        for much in (2.0, 1.5, 1.0):
            px = np.clip(np.rint(xs + dirs[way, 0] * (k * much + 0.5)).astype(int), 0, w - 1)
            py = np.clip(np.rint(ys + dirs[way, 1] * (k * much + 0.5)).astype(int), 0, h - 1)
            fine = ~hole[py, px] & (np.abs(near[py, px] - want) < SAME * 1.5) & (~lamp | (much == 1.0))
            if much == 2.0:
                c, done = img[py, px].copy(), fine
            else:
                take = ~done & (fine | (much == 1.0))
                c[take] = img[py, px][take]
                done = done | fine
        return c, k

    (ca, ka), (cb, kb) = beyond(a), beyond(b)
    share = (kb / (ka + kb))[:, None]
    share = share * share * (3 - 2 * share)
    out = img.copy()
    out[ys, xs] = ca * share + cb * (1 - share)
    lost = reach.min(0) > 900                       # (nothing near it that would do: from all round it)
    if lost.any():
        gone = np.zeros_like(hole)
        gone[ys[lost], xs[lost]] = True
        idx = ndimage.distance_transform_edt(gone, return_distances=False, return_indices=True)
        out[gone] = out[idx[0][gone], idx[1][gone]]
    for _ in range(2):                              # (each dot went its own way: no specks where they part)
        calm = np.dstack([ndimage.median_filter(out[..., c], 3) for c in range(3)])
        out[hole] = calm[hole]
    # (only what's by itself, a wire or a line: railings and stairs are left as they are. And smooth, or its edge is steps)
    cross = ndimage.generate_binary_structure(2, 1)
    crowd = 0.36
    if bare:                                        # (both pictures of it: what hangs there is just where they differ, its ink too)
        seen = ndimage.uniform_filter(np.abs(whole - img).max(-1), 3) > 13
        hung = all_near - near > 0.012
        seen = ndimage.binary_closing(seen & hung, iterations=1) | ndimage.binary_erosion(hung, iterations=5)
        near = np.where(hung & ~seen, near, all_near)
        thin = near - behind > 0.012
    alone_ = thin & (ndimage.uniform_filter(thin.astype(np.float32), 21) < crowd)
    worn = ndimage.grey_erosion(near, footprint=cross)
    worn = np.where(near - ndimage.grey_dilation(worn, footprint=cross) > 0.02, near, worn)          # (it would be gone)
    for ax in (0, 1):
        worn = ndimage.correlate1d(worn, [1 / 6, 4 / 6, 1 / 6], axis=ax, mode="nearest")
    slim = np.where(alone_ & ~(hung if bare else False), np.clip(worn, behind, near), near)
    beside = ndimage.binary_dilation((near - behind > 0.004) & ~(slim - behind > 0.012) & (ndimage.uniform_filter(thin.astype(np.float32), 21) < crowd), iterations=1) & hole
    beside = ndimage.uniform_filter((beside | (lamps & (slim - behind < 0.012))).astype(np.float32), 3)
    z = np.dstack([np.rint((1 - slim) * 255).clip(0, 255).astype(np.uint8), z[..., 1:]])
    out = np.dstack([out, 128 + 127 * beside])
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(os.path.join(film, name + "_u.webp"), quality=90, method=6)
    far = np.rint((0.1 + 0.9 * (1 - behind)) * 255).clip(0, 255).astype(np.uint8)
    Image.fromarray(np.dstack([z, far])).save(at, optimize=True)
    print("%-20s %4.1f%% of it hidden, %.2f%% with nothing beside it" % (name, hole.mean() * 100, lost.sum() / hole.size * 100), flush=True)


if __name__ == "__main__":
    args, at = sys.argv[1:], {}
    while args[:1] and args[0] in ("--in", "--bare"):
        at[args[0]], args = args[1], args[2:]
    all_ = sorted(os.path.basename(p)[:-6] for p in glob.glob(os.path.join(ROOT, "film", "*_z.png")))
    for n in args or [n for n in all_ if (n.startswith("bg_") and not n.startswith("bg_pack")) or n in ("menu_background", "arena_lobby", "arena_rooftop")]:
        under(n, at.get("--in"), at.get("--bare"))
