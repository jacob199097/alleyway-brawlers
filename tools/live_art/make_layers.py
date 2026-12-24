"""Living card art: each animated card's picture read as a relief, for card.gdshader's `live` (docs/CARD_PIPELINE.md, "Living art").

  python tools/live_art/make_layers.py [card id ...] [--part i/n] [--force]

For every card with an artFx (or the ones named) whose picture is new or changed, writes into assets/live/:
  <id>.webp       how near each part of the picture is (white: nearest), the size of the card's art window
  <id>_b.webp     what's behind the near things, carried on under their edges: seen past them as the card tilts
and, for a card whose painted flames, bolts... are swapped for moving ones ("clean" in godot/data/live_art.json):
  <id>_p.webp     the picture without them
<id>.txt has the fingerprint of the picture it was made from, so a second run only makes what changed.

Needs: pip install onnxruntime numpy pillow. The depth model (Depth Anything V2 Small, Apache-2.0, 99 MB) is
downloaded once into builds/models/. Everything runs on this PC: no picture is sent anywhere.
"""
import hashlib, json, os, subprocess, sys, time, urllib.request
import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
CARDS, OUT = os.path.join(ROOT, 'assets', 'cards'), os.path.join(ROOT, 'assets', 'live')
MODEL = os.path.join(ROOT, 'builds', 'models', 'depth_anything_v2_small.onnx')
URL = 'https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx'
RECT = (-0.455, -0.374, 0.455, 0.07)   # card.gdshader's art_rect: the art window, from the card's middle
VERSION = 3                            # raise it to make every card again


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


def behind(a, d):
    h, w = d.shape
    lo = gray(d, (w // 4, h // 4), Image.BILINEAR).filter(ImageFilter.MinFilter(19)).filter(ImageFilter.GaussianBlur(5))
    near = d > arr(lo.resize((w, h), Image.BICUBIC)) + .13
    near = arr(gray(near.astype(np.float32)).filter(ImageFilter.MaxFilter(13))) > .5   # (its lit rim too)
    soft = arr(gray(near.astype(np.float32)).filter(ImageFilter.GaussianBlur(2)))[..., None]
    return a * (1 - soft) + filled(a, ~near) * soft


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
        mark = hashlib.sha256(open(src, 'rb').read() + json.dumps([VERSION, boxes]).encode()).hexdigest()[:16]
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
        # (a touch wider than what it's of: a figure's ink outline goes with the figure)
        d = arr(gray(d).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(.8)))
        w, h = art.size
        gray(d).convert('RGB').save(os.path.join(OUT, cid + '.webp'), quality=88, method=6)
        Image.fromarray((np.clip(behind(a, d), 0, 1) * 255).astype(np.uint8)).resize((w // 2, h // 2), Image.LANCZOS).save(
            os.path.join(OUT, cid + '_b.webp'), quality=80, method=6)
        open(note, 'w').write(mark)
        done += 1
        if done % 20 == 0:
            print(done, 'done', flush=True)
    print(f'Living art layers: {done} made.')


if __name__ == '__main__':
    main()
