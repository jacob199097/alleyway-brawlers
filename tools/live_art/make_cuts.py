"""Veteran cards: whose figure steps out of its picture and over the frame (Street Legends, card_core.gdshaderinc's `vet_cut`), and where
each card takes its scars (from the second rank).

  python tools/live_art/make_cuts.py [card id ...] [--force] [--sheet <file.jpg>]

The picture is drawn a little bigger than its window (from a point at its foot), and whoever's in it may go on past the window's edge.
From each card's depth (assets/live/<id>.webp, make_layers.py) this finds who that is, how much bigger to draw it, and which parts may
come out: a head, a fist, a blade that's whole, never one the picture's own edge cuts off. Writes
  assets/live/<id>_c.webp        black: behind; grey: the figure, but it stays in; white: may come out over the frame
  godot/data/veteran_cards.json  id -> out: [across, down (0..1 of the picture: where it's drawn bigger from), how much bigger],
                                 scars: two places for them in its picture, clear of faces and, where there's room, of the figure
                                 (card widths from the card's middle)
A card with nothing that can come out has no "out": it keeps its picture as it is.
--sheet: how they'd all look, on one page. Needs: pip install numpy pillow scipy.
"""
import json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as nd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
CARDS, LIVE = os.path.join(ROOT, 'assets', 'cards'), os.path.join(ROOT, 'assets', 'live')
DATA = os.path.join(ROOT, 'godot', 'data', 'veteran_cards.json')
RECT = (-0.455, -0.374, 0.455, 0.07)   # card_core.gdshaderinc's art_rect: the art window, from the card's middle
W, H = 720, 496
WIDE = (RECT[2] - RECT[0])                                  # the window in card widths
HIGH = (RECT[3] - RECT[1]) * 1492 / 1054


def figure(d, face):
    """Who's in it: everything nearer than the depth where the picture parts most cleanly."""
    jump = nd.maximum_filter(d, 9) - nd.minimum_filter(d, 9)
    best, got = -1, None
    for t in np.arange(0.16, 0.66, 0.02):
        m = d > t
        lab, n = nd.label(m)
        if not n:
            continue
        size = nd.sum(m, lab, range(1, n + 1))
        keep = np.isin(lab, 1 + np.flatnonzero(size > 0.004 * m.size))
        part = keep.mean()
        if not 0.06 < part < 0.80:
            continue
        edge = keep ^ nd.binary_erosion(keep, border_value=1)
        if edge.sum() < 50:
            continue
        clean = float(np.clip(jump[edge], 0, 0.35).mean())
        score = clean * (0.6 + 0.4 * min(1, part / 0.25))
        if face and not keep[min(H - 1, int(face[1] * H)), min(W - 1, int(face[0] * W))]:
            score *= 0.35
        if score > best:
            best, got = score, keep
    return got, best


def past(m, px, py, s, y, x):
    """What's past the window when the picture's drawn s times bigger from (px, py): (the parts that are whole, those that aren't)."""
    lo_x, hi_x, lo_y, hi_y = px * (1 - 1 / s), px + (1 - px) / s, py * (1 - 1 / s), py + (1 - py) / s
    out = m & ((x < lo_x) | (x > hi_x) | (y < lo_y) | (y > hi_y))
    lab, n = nd.label(out, np.ones((3, 3)))
    if not n:
        return out, out
    h, w = m.shape
    rim = y > hi_y                             # (never over the line with the card's type, under the picture)
    e = max(1, round(3 * h / H))
    rim[:e], rim[-e:], rim[:, :e], rim[:, -e:] = True, True, True, True
    cut = np.unique(lab[rim & out])
    size = nd.sum(out, lab, range(n + 1))
    ok = ~np.isin(np.arange(n + 1), cut) & (size > 0.0005 * m.size)
    ok[0] = False
    return ok[lab], out & ~ok[lab]


def plan(m, face):
    """Where to draw it bigger from, and by how much: so that something comes out, and nobody loses their head to the frame."""
    y, x = np.mgrid[0:H, 0:W]
    y, x = ((y + 0.5) / H)[::4, ::4], ((x + 0.5) / W)[::4, ::4]
    ms = m[::4, ::4]
    cx, cy = float(x[ms].mean()), float(y[ms].mean())
    head = (np.abs(x - face[0]) < face[2] * 0.45 * H / W * 1.1) & (np.abs(y - face[1]) < face[2] * 0.72) if face else np.zeros_like(ms)
    best, got = -0.004, None
    for py in (1.0, 0.75, 0.5, 0.25, 0.0):
        for px in (0.5, cx, 0.25, 0.75, 0.0, 1.0):
            for s in np.arange(1.06, 1.23, 0.02):
                # (never up into the name: the top of the window is 0.18 card widths under the card's top, the name's letters end at 0.13)
                if py * (s - 1) * HIGH > 0.088:
                    continue
                out, lost = past(ms, px, py, s, y, x)
                gain = float(out.mean())
                if gain < 0.0016:
                    continue
                top = lost & (y < py * (1 - 1 / s))
                shut = (y < py * (1 - 1 / s)) | (x < px * (1 - 1 / s)) | (x > px + (1 - px) / s) | (y > py + (1 - py) / s)
                score = min(gain, 0.030) - 0.10 * (s - 1.06) - 0.03 * float(lost.mean()) - 0.8 * float(top.mean()) - 2.0 * float((head & shut & ~out).mean()) - (0.0015 if py < 1 else 0)
                if score > best:
                    best, got = score, (px, py, float(s))
    return got


def scars(d, m, face):
    """Two places a scar can go: the quietest of the picture (far things, little drawn there), one from each end of it, never a face."""
    y, x = np.mgrid[0:H, 0:W]
    y, x = (y + 0.5) / H, (x + 0.5) / W
    busy = d * 0.6 + (m * 0.7 if m is not None else 0) + 0.8 * np.exp(-((x - 0.5) / 0.2) ** 2 - ((y - 0.35) / 0.4) ** 2)      # (faces nobody's noted are mostly there)
    if face:
        far = np.hypot((x - face[0]) * WIDE, (y - face[1]) * HIGH) / max(0.10, face[2] * 0.75 * HIGH)
        busy = busy + 4.0 * np.clip(1.7 - far, 0, 1)
    size = 0.13                                # (about half a scar, in card widths)
    cost = nd.gaussian_filter(busy, (size * 0.55 / HIGH * H, size * 0.55 / WIDE * W), mode='nearest')
    ok = (x > 0.13) & (x < 0.87) & (y > 0.17) & (y < 0.86)
    cost = np.where(ok, cost - 0.10 * np.abs(x - 0.5), 9.0)
    a = np.unravel_index(np.argmin(cost), cost.shape)
    apart = np.hypot((x - x[a]) * WIDE, (y - y[a]) * HIGH)
    b = np.unravel_index(np.argmin(cost + 1.2 * np.clip(1 - apart / 0.42, 0, 1)), cost.shape)
    return [[round(RECT[0] + float(x[p]) * WIDE, 3), round(RECT[1] * 1492 / 1054 + float(y[p]) * HIGH, 3)] for p in (a, b)]


def main():
    args = [a for a in sys.argv[1:]]
    sheet = args.pop(args.index('--sheet') + 1) if '--sheet' in args else ''
    force = '--force' in args
    ids = [a for a in args if not a.startswith('--')]
    ids = ids or sorted(f[:-5] for f in os.listdir(LIVE) if f.startswith('card_') and f.endswith('.webp') and f[:-5].count('_') == 2)
    data = json.load(open(DATA, encoding='utf8')) if os.path.exists(DATA) else {'cards': {}}
    faces = json.load(open(os.path.join(ROOT, 'godot', 'data', 'comic.json'), encoding='utf8'))['faces']
    y, x = np.mgrid[0:H, 0:W]
    y, x = (y + 0.5) / H, (x + 0.5) / W
    shots, none = [], []
    for i in ids:
        to = os.path.join(LIVE, i + '_c.webp')
        src = os.path.join(LIVE, i + '.webp')
        if force or i not in data['cards'] or (os.path.exists(to) and os.path.getmtime(to) < os.path.getmtime(src)):
            d = np.asarray(Image.open(src).convert('L').resize((W, H), Image.BICUBIC), np.float32) / 255
            m, clean = figure(d, faces.get(i))
            how = plan(m, faces.get(i)) if m is not None and clean > 0.05 else None
            line = data['cards'][i] = {'scars': scars(d, m, faces.get(i))}
            if how is None:
                none.append(i)
                if os.path.exists(to):
                    os.remove(to)
            else:
                out, _ = past(m, *how, y, x)
                # (a little further in too: the picture slides behind its window as the card tilts)
                near = nd.binary_dilation(out, iterations=22, mask=m)
                v = np.where(near, 1.0, np.where(m, 0.45, 0.0)).astype(np.float32)
                v = nd.gaussian_filter(v, 0.8)
                Image.fromarray((v * 255).round().astype(np.uint8)).save(to, quality=82, method=6)
                line['out'] = [round(how[0], 3), round(how[1], 3), round(how[2], 3)]
        if sheet and 'out' in data['cards'][i]:
            shots.append(look(i, *data['cards'][i]['out']))
    about = ("Veteran cards (scripts/ui/veteran_look.gd). out: whose figure steps out over the frame at the third rank: [across, down (0..1 of the picture: "
             "where it's drawn bigger from), how much bigger]. scars: where its fights leave their marks (card widths from the card's middle). "
             "Made by tools/live_art/make_cuts.py, with assets/live/<id>_c.webp.")
    lines = ['  %s: %s' % (json.dumps(k), json.dumps(v)) for k, v in sorted(data['cards'].items())]
    text = '{\n "_about": %s,\n "cards": {\n%s\n }\n}' % (json.dumps(about), ',\n'.join(lines))
    open(DATA, 'w', encoding='utf8', newline='\n').write(text + '\n')
    print('%d step out; %d stay in: %s' % (sum('out' in v for v in data['cards'].values()), len(none), ' '.join(none)))
    if sheet:
        n = 9
        w, h = shots[0].size
        page = Image.new('RGB', (n * w, -(-len(shots) // n) * h), (40, 34, 52))
        for k, s in enumerate(shots):
            page.paste(s, (k % n * w, k // n * h))
        page.save(sheet, quality=88)


def look(i, px, py, s, wide=300):
    """The card's upper half with its figure out."""
    k = 3
    w, h = wide * k, round(wide * k * 0.86)
    cw = w / 1.12
    card = Image.open(os.path.join(CARDS, i + '.png')).convert('RGB')
    c = np.asarray(card, np.float32) / 255
    cut = np.asarray(Image.open(os.path.join(LIVE, i + '_c.webp')).convert('L'), np.float32) / 255
    v, u = np.mgrid[0:h, 0:w]
    u, v = (u + 0.5) / cw - 0.56, ((v + 0.5) / cw - 0.06) * 1054 / 1492 - 0.5
    at = lambda im, a, b, o=1: np.stack([nd.map_coordinates(im[..., z], (b * im.shape[0] - .5, a * im.shape[1] - .5), order=o, mode='nearest') for z in range(im.shape[2])], -1) if im.ndim == 3 else nd.map_coordinates(im, (b * im.shape[0] - .5, a * im.shape[1] - .5), order=o, mode='nearest')     # noqa: E731
    base = at(c, u + .5, v + .5) * ((abs(u) < .5) & (abs(v) < .5))[..., None] + np.array((.15, .13, .2)) * ((abs(u) >= .5) | (abs(v) >= .5))[..., None]
    q = (u - RECT[0]) / (RECT[2] - RECT[0]), (v - RECT[1]) / (RECT[3] - RECT[1])
    a, b = px + (q[0] - px) / s, py + (q[1] - py) / s
    win = (q[0] > 0) & (q[0] < 1) & (q[1] > 0) & (q[1] < 1)
    ok = (a > 0) & (a < 1) & (b > 0) & (b < 1)
    pic = at(c, RECT[0] + .5 + a * (RECT[2] - RECT[0]), RECT[1] + .5 + b * (RECT[3] - RECT[1]))
    t = np.clip((at(cut, a, b) - .62) / .2, 0, 1) * ok
    sh = np.clip((at(cut, a - .012, b - .02) - .5) / .4, 0, 1) * ok * ~win
    letters = np.clip((base.min(-1) - .5) / .25, 0, 1) * (v < -.385)
    got = np.where(win[..., None], pic, base * (1 - .6 * sh[..., None]) * (1 - (t * (1 - letters))[..., None]) + pic * (t * (1 - letters))[..., None])
    return Image.fromarray((np.clip(got, 0, 1) * 255).astype(np.uint8)).resize((wide, round(wide * .86)), Image.LANCZOS)


if __name__ == '__main__':
    main()
