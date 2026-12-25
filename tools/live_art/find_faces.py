"""Where the face is in each card's picture, into godot/data/comic.json's `faces` (across, down, how tall: parts of the picture),
for the cards that have none: a story's comic pages, a Legendary's entrance and Play of the Match frame them by it.

  python tools/live_art/find_faces.py [card id ...] [--all] [--dry]

Finds characters' and leaders' (--all: every card's), prints them, and draws them all in builds/faces.jpg: look at it, and put a wrong one right
by hand (a beast's or a robot's it often misses; a ship has none, and is framed whole). One already there is never changed.

Needs: pip install onnxruntime numpy pillow. The models (deepghs/anime_face_detection and anime_head_detection, 45 MB each) are downloaded
once into builds/models/. Everything runs on this PC: no picture is sent anywhere.
"""
import json, os, re, sys, urllib.request
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
COMIC = os.path.join(ROOT, 'godot', 'data', 'comic.json')
URL = 'https://huggingface.co/deepghs/%s/resolve/main/%s/model.onnx'
MODELS = {'face': ('anime_face_detection', 'face_detect_v1.4_s', 0.25), 'head': ('anime_head_detection', 'head_detect_v2.0_s', 0.3)}
WINDOW = (0.062, 0.127, 0.938, 0.559)   # clan_entrance.gd CARD_ART: the picture in the card


def model(kind):
    import onnxruntime as ort
    path = os.path.join(ROOT, 'builds', 'models', '%s_detect.onnx' % kind)
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        urllib.request.urlretrieve(URL % MODELS[kind][:2], path + '.part')
        os.replace(path + '.part', path)
    return ort.InferenceSession(path, providers=['CPUExecutionProvider'])


def boxes(ses, im, least):
    s = min(960 / im.width, 960 / im.height)
    w, h = int(np.ceil(im.width * s / 32) * 32), int(np.ceil(im.height * s / 32) * 32)
    a = np.asarray(im.resize((w, h), Image.LANCZOS), np.float32).transpose(2, 0, 1)[None] / 255
    out = ses.run(None, {ses.get_inputs()[0].name: a})[0][0].T
    return [(x / w, y / h, bw / w, bh / h, sure) for x, y, bw, bh, sure in out[out[:, 4] > least].tolist()]


def best(im, ses):
    faces = boxes(ses['face'], im, MODELS['face'][2])
    found = [(s * h ** .7 * (1 - abs(x - .5) * .5), x, y, h) for x, y, w, h, s in faces]
    for x, y, w, h, s in boxes(ses['head'], im, MODELS['head'][2]):   # (a head, where its face is hidden)
        if not any(abs(x - f[0]) < w / 2 and abs(y - f[1]) < h / 2 for f in faces):
            found.append((s * .8 * (h * .72) ** .7 * (1 - abs(x - .5) * .5), x, y + h * .05, h * .72))
    return [round(v, 2) for v in max(found)[1:]] if found else None


def main():
    named = [a for a in sys.argv[1:] if not a.startswith('--')]
    cards = json.load(open(os.path.join(ROOT, 'godot', 'data', 'cards.json'), encoding='utf8'))
    cards = cards.get('cards', cards) if isinstance(cards, dict) else cards
    cards = list(cards.values()) if isinstance(cards, dict) else cards
    text = open(COMIC, encoding='utf8', newline='').read()
    known = json.loads(text)['faces']
    todo = [c for c in cards if c['id'] not in known and (c['id'] in named if named else '--all' in sys.argv or c.get('cardType') in ('gang_member', 'leader'))]
    if not todo:
        return print('every one has its face')
    ses, new, seen = {k: model(k) for k in MODELS}, {}, []
    for c in todo:
        path = os.path.join(ROOT, 'assets', 'cards', c['id'] + '.png')
        if not os.path.exists(path):
            print(c['id'], 'has no picture'); continue
        im = Image.open(path).convert('RGB')
        im = im.crop([round(v * (im.width, im.height)[i % 2]) for i, v in enumerate(WINDOW)])
        f = best(im, ses)
        print(c['id'], c['name'], f or 'none found: look, and add it by hand if it has one')
        if f:
            new[c['id']] = f
        im = im.resize((300, 300 * im.height // im.width))
        d = ImageDraw.Draw(im)
        d.text((4, 4), c['id'], fill='white', stroke_width=2, stroke_fill='black')
        if f:
            t = f[2] * im.height
            d.rectangle((f[0] * 300 - t * .42, f[1] * im.height - t / 2, f[0] * 300 + t * .42, f[1] * im.height + t / 2), outline=(0, 255, 0), width=2)
        seen.append(im)
    if seen:
        tall = max(i.height for i in seen)
        sheet = Image.new('RGB', (1800, tall * ((len(seen) + 5) // 6)))
        for n, im in enumerate(seen):
            sheet.paste(im, (n % 6 * 300, n // 6 * tall))
        sheet.save(os.path.join(ROOT, 'builds', 'faces.jpg'), quality=88)
    if new and '--dry' not in sys.argv:
        nl = '\r\n' if '\r\n' in text else '\n'
        end = re.search(r'\s*\}', text[text.index('"faces"'):]).start() + text.index('"faces"')
        text = text[:end] + ''.join(',%s        "%s": %s' % (nl, k, json.dumps(v)) for k, v in new.items()) + text[end:]
        json.loads(text)
        open(COMIC, 'w', encoding='utf8', newline='').write(text)
    print(len(new), 'found of', len(todo), '- look at builds/faces.jpg')


if __name__ == '__main__':
    main()
