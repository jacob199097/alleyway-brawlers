"""Living card art: each animated card's picture read as a relief, for card.gdshader's `live` (docs/CARD_PIPELINE.md, "Living art").

  python tools/live_art/make_layers.py [card id ...] [--part i/n] [--force]

For every card with an artFx (or the ones named) whose picture is new or changed, writes into assets/live/:
  <id>.webp       how near each part of the picture is (white: nearest), the size of the card's art window
  <id>_b.webp     what's behind the near things, carried on under their edges: seen past them as the card tilts; and, in
                  its alpha, where the painted fire is and how far it may lick (burn.py; 1: nowhere, down to .2: the most)
and, for a card whose painted flames, bolts... are swapped for moving ones ("clean" in godot/data/live_art.json):
  <id>_p.webp     the picture without them
<id>.txt has the fingerprint of the picture it was made from, so a second run only makes what changed.

Needs: pip install onnxruntime numpy pillow scipy. The depth model (Depth Anything V2 Small, Apache-2.0, 99 MB) is
downloaded once into builds/models/. Everything runs on this PC: no picture is sent anywhere.
"""
import hashlib, json, os, subprocess, sys, time, urllib.request
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as nd
import burn

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
CARDS, OUT = os.path.join(ROOT, 'assets', 'cards'), os.path.join(ROOT, 'assets', 'live')
MODEL = os.path.join(ROOT, 'builds', 'models', 'depth_anything_v2_small.onnx')
URL = 'https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx'
RECT = (-0.455, -0.374, 0.455, 0.07)   # card.gdshader's art_rect: the art window, from the card's middle
VERSION = 4                            # raise it to make every card again (worth doing with the next full build: `carried` came after most of them)


def window(path):
    im = Image.open(path).convert('RGB')
    w, h = im.size
    return im.crop((round((RECT[0] + .5) * w), round((RECT[1] + .5) * h), round((RECT[2] + .5) * w), round((RECT[3] + .5) * h)))


def gray(a, size=None, how=Image.BICUBIC):
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    return im.resize(size, how) if size else im


def arr(im):
    return np.asarray(im, np.float32) / 255


def read_depth(net, art):
    w, h = art.size
    dw = round(518 * w / h / 14) * 14
    x = (arr(art.resize((dw, 518), Image.BICUBIC)) - [.485, .456, .406]) / [.229, .224, .225]
    d = net.run(None, {net.get_inputs()[0].name: x.transpose(2, 0, 1)[None].astype(np.float32)})[0].squeeze()
    d = (d - d.min()) / max(float(d.max() - d.min()), 1e-6)
    return arr(gray(d, (w, h)))


def grow(pic, known, extra, steps):
    """Carries the known pixels on into the unknown ones, a pixel at a time."""
    pic, extra = pic.copy(), extra.copy()
    for _ in range(steps):
        if known.all():
            break
        s, e, n = np.zeros_like(pic), np.zeros_like(extra), np.zeros(known.shape, np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx or dy:
                    k = np.roll(known, (dy, dx), (0, 1))
                    s += np.roll(pic, (dy, dx), (0, 1)) * k[..., None]
                    e += np.roll(extra, (dy, dx), (0, 1)) * k
                    n += k
        g = ~known & (n > 0)
        pic[g] = s[g] / n[g][:, None]
        extra[g] = e[g] / n[g]
        known = known | g
    return pic, extra


def filled(a, known):
    """What isn't known, softly filled in from around it: from the nearest known pixels outward."""
    fill, acc = np.zeros_like(a), np.zeros(known.shape, np.float32)
    keep = known.astype(np.float32)
    for s in (4, 9, 20, 45, 90):
        q = arr(gray(keep).filter(ImageFilter.GaussianBlur(s)))
        c = np.dstack([arr(gray(a[..., k] * keep).filter(ImageFilter.GaussianBlur(s))) for k in range(3)])
        k = np.clip(q * 3, 0, 1) * (1 - acc)
        fill += c / np.maximum(q, .01)[..., None] * k[..., None]
        acc += k
    return np.clip(fill / np.maximum(acc, .01)[..., None], 0, 1)


def clean(art, depth, boxes):
    """Takes painted lights out: in each box [x0, y0, x1, y1, "hot" | "glow" | "all"] (0..1 of the art) the pixels of
    that kind, filled from around them. -> the picture, and the depth with nothing there."""
    a = arr(art)
    h, w = a.shape[:2]
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mx, mn = a.max(2), a.min(2)
    kinds = {'hot': (r > .62) & (r - b > .28) & (g > .16), 'glow': ((mx > .55) & (mx - mn > .22)) | (mn > .8), 'all': np.ones((h, w), bool)}
    m = np.zeros((h, w), bool)
    for x0, y0, x1, y1, kind in boxes:
        box = np.zeros((h, w), bool)
        box[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)] = True
        one = kinds[kind] & box
        one = arr(gray(one.astype(np.float32)).filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.MinFilter(3))) > .5
        m |= one & box
    fill = filled(a, ~m)
    soft = arr(gray(m.astype(np.float32)).filter(ImageFilter.GaussianBlur(2)))[..., None]
    out = a * (1 - soft) + fill * soft
    wide = arr(gray(m.astype(np.float32)).filter(ImageFilter.MaxFilter(5))) > .5
    _, d = grow(a, ~wide, np.where(wide, 0, depth), 120)
    return out, d


def carried(a, known):
    """What isn't known, from the nearest known pixel: dark stays dark and light stays light (an average of the two was a grey
    smear); softer the further in, so the seams between two edges' colours don't show."""
    d, (iy, ix) = nd.distance_transform_edt(~known, return_indices=True)
    f, h = a[iy, ix], a.shape[0]
    near, far = (np.dstack([nd.gaussian_filter(f[..., k], h * s) for k in range(3)]) for s in (.004, .014))
    t = np.clip(d / (h * .05), 0, 1)[..., None]
    return near * (1 - t) + far * t


def behind(a, d):
    h, w = d.shape
    lo = gray(d, (w // 4, h // 4), Image.BILINEAR).filter(ImageFilter.MinFilter(19)).filter(ImageFilter.GaussianBlur(5))
    near = d > arr(lo.resize((w, h), Image.BICUBIC)) + .13
    near = arr(gray(near.astype(np.float32)).filter(ImageFilter.MaxFilter(13))) > .5   # (its lit rim too)
    soft = arr(gray(near.astype(np.float32)).filter(ImageFilter.GaussianBlur(2)))[..., None]
    return a * (1 - soft) + (carried(a, ~near) if not near.all() else a) * soft


def rigid(d, face):
    """Whoever's in the picture as one piece, their face above all: a relief that differs across a face pulls it out of shape
    as the card tilts. face: where it is (godot/data/comic.json: across, down, how tall, 0..1 of the picture)."""
    h, w = d.shape
    # Everything a little calmer: gentle slopes level out, steps from one thing to the next stay
    q = max(1, h // 170)
    s = arr(gray(d, (w // q, h // q), Image.BOX))
    for _ in range(140):
        g = [np.diff(s, axis=k) for k in (0, 1)]
        f = [x * np.exp(-(x / .022) ** 2) * .22 for x in g]
        s = s + np.pad(f[0], ((0, 1), (0, 0))) - np.pad(f[0], ((1, 0), (0, 0))) + np.pad(f[1], ((0, 0), (0, 1))) - np.pad(f[1], ((0, 0), (1, 0)))
    calm = arr(gray(s, (w, h)))
    out = d + (calm - d) * np.clip(1.6 - np.abs(calm - d) / .06, 0, 1) * .8   # (never across an edge)
    if not face:
        return out
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.hypot((xx - face[0] * w) / (.42 * face[2] * h), (yy - face[1] * h) / (.55 * face[2] * h))
    at = float(np.median(out[r < .8])) if (r < .8).any() else 0.0
    # Their head and what's joined to it, about as near: at one depth
    like = np.clip(2 - np.abs(out - at) / .11, 0, 1)
    lab, _ = nd.label(like > .3)
    mine = np.zeros(lab.max() + 1, bool)
    n = np.bincount(lab[r < .8], minlength=lab.max() + 1)
    mine[n > .1 * max(1, (r < .8).sum())] = True
    mine[0] = False
    whole = nd.gaussian_filter((mine[lab] & (like > .3)).astype(np.float32), h * .004) * like
    far = np.clip((r - 1.0) / 2.6, 0, 1)   # (the further from the face, the more of its own shape it keeps)
    out = out + (at - out) * whole * (1 - .55 * far)
    inner = np.clip((1.25 - r) / .3, 0, 1) * np.clip(2.2 - np.abs(out - at) / .13, 0, 1)
    return out + (at - out) * inner


def main():
    args = sys.argv[1:]
    force = '--force' in args
    part = (0, 1)
    if '--part' in args:
        part = tuple(int(x) for x in args[args.index('--part') + 1].split('/'))
        del args[args.index('--part') + 1]
    names = [a for a in args if not a.startswith('--')]
    cat = json.loads(subprocess.check_output(['node', '--input-type=module', '-e',
        "import {CARD_CATALOG as c} from './shared/cards.js'; console.log(JSON.stringify(Object.values(c).filter(x=>x.artFx).map(x=>[x.id,x.art_url||x.id])))"], cwd=ROOT))
    data = os.path.join(ROOT, 'godot', 'data', 'live_art.json')
    live = json.load(open(data, encoding='utf8'))['cards'] if os.path.exists(data) else {}
    faces = json.load(open(os.path.join(ROOT, 'godot', 'data', 'comic.json'), encoding='utf8')).get('faces', {})
    os.makedirs(OUT, exist_ok=True)
    net, done = None, 0
    for i, (cid, pic) in enumerate(sorted(cat)):
        if (names and cid not in names) or i % part[1] != part[0]:
            continue
        src = os.path.join(CARDS, pic + '.png')
        if not os.path.exists(src):
            print('no picture:', cid)
            continue
        boxes = [[float(x) for x in w[1:5]] + [w[5]] for w in (i.split() for i in live.get(cid, '').split(';')) if w and w[0] == 'clean']
        face = faces.get(cid) or None
        mark = hashlib.sha256(open(src, 'rb').read() + json.dumps([VERSION, boxes, burn.spots(live.get(cid, '')), face]).encode()).hexdigest()[:16]
        note = os.path.join(OUT, cid + '.txt')
        if not force and os.path.exists(note) and open(note).read() == mark:
            continue
        if net is None:
            if not os.path.exists(MODEL):
                os.makedirs(os.path.dirname(MODEL), exist_ok=True)
                print('Downloading the depth model ...')
                urllib.request.urlretrieve(URL, MODEL + '.part')
                os.replace(MODEL + '.part', MODEL)
            import onnxruntime as ort
            o = ort.SessionOptions()
            o.intra_op_num_threads = max(2, (os.cpu_count() or 4) // (2 * part[1]))
            net = ort.InferenceSession(MODEL, o, providers=['CPUExecutionProvider'])
        art = window(src)
        d = read_depth(net, art)
        a = arr(art)
        if boxes:
            a, d = clean(art, d, boxes)
            Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, cid + '_p.webp'), quality=90, method=6)
        elif os.path.exists(os.path.join(OUT, cid + '_p.webp')):
            os.remove(os.path.join(OUT, cid + '_p.webp'))
        found = []
        fire = burn.reach(a, live.get(cid, ''), d, face, found)
        for (verb, n, *_), much in zip(burn.spots(live.get(cid, '')), found):
            if much < .02:
                print(f"{cid}: no painted fire at {verb} {' '.join('%g' % x for x in n)}")
        d = rigid(d, face)
        # (a touch wider than what it's of: a figure's ink outline goes with the figure)
        d = arr(gray(d).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(.8)))
        w, h = art.size
        gray(d).convert('RGB').save(os.path.join(OUT, cid + '.webp'), quality=88, method=6)
        back = Image.fromarray((np.clip(behind(a, d), 0, 1) * 255).astype(np.uint8)).resize((w // 2, h // 2), Image.LANCZOS)
        if fire is not None:
            back.putalpha(gray(1 - .8 * fire).resize(back.size, Image.BICUBIC))
        back.save(os.path.join(OUT, cid + '_b.webp'), quality=80, alpha_quality=80, method=6, exact=True)
        open(note, 'w').write(mark)
        done += 1
        if done % 20 == 0:
            print(done, 'done', flush=True)
    print(f'Living art layers: {done} made.')


if __name__ == '__main__':
    main()
