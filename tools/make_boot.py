"""The first things a player sees, before the game itself is running (Pillow, NumPy, SciPy):

    godot/boot_splash.png        the picture the window opens with (application/boot_splash in project.godot): the menu's alley and the
                                 title, placed as screens/boot.gd places them, so the one melts into the other
    godot/icon_fg.png, _bg, _mono  the phone's layered icon (export_presets.cfg, launcher_icons/adaptive_*): the fist and its card in front,
                                 the wall behind, and the plain shape for phones that colour every icon alike. Out of godot/icon.png.

    python tools/make_boot.py [splash] [icon]

Run it again after the alley is filmed again, or the title or the icon change; then a full build (patches can't change either)."""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GODOT = os.path.join(ROOT, "godot")
ASSETS = os.path.join(ROOT, "assets")


def splash():
    # As high as the window whatever its shape ("keep height"), and 21:9 wide, so no phone or wide screen sees its ends.
    # 4096 across: the most every phone's graphics chip takes.
    w, h = 4096, 1755
    s = h / 1080.0
    alley = Image.open(os.path.join(ASSETS, "menu_background.jpg")).convert("RGB")
    k = w / alley.width
    alley = alley.resize((w, round(alley.height * k)), Image.LANCZOS)
    top = (alley.height - h) // 2
    middle = Image.open(os.path.join(ASSETS, "menu_background.jpg")).convert("RGB").resize((round(1920 * s), h), Image.LANCZOS)
    im = alley.crop((0, top, w, top + h)).filter(ImageFilter.GaussianBlur(18))   # (past the 16:9 middle: the same alley, soft)
    x0 = (w - middle.width) // 2
    edge = Image.new("L", middle.size, 255)
    ramp = np.clip(np.minimum(np.arange(middle.width), np.arange(middle.width)[::-1]) / (90 * s), 0, 1)
    edge = Image.fromarray((np.tile(ramp, (h, 1)) * 255).astype(np.uint8))
    im.paste(middle, (x0, 0), edge)
    im = Image.blend(im, Image.new("RGB", im.size, (0, 0, 0)), 0.4)   # (the boot screen's own dimming)
    logo = Image.open(os.path.join(ASSETS, "title_alleyway.png")).convert("RGBA")
    f = min(1000 / logo.width, 545 / logo.height) * s
    logo = logo.resize((round(logo.width * f), round(logo.height * f)), Image.LANCZOS)
    im.paste(logo, (x0 + round(960 * s) - logo.width // 2, round((120 + 272.5) * s) - logo.height // 2), logo)
    im.save(os.path.join(GODOT, "boot_splash.png"), optimize=True)
    print("boot_splash.png", im.size, os.path.getsize(os.path.join(GODOT, "boot_splash.png")) // 1024, "KB")


# What stands in front in godot/icon.png (1024 across): the card, its splinters, the torn wraps
CARD = [(128, 176), (650, 40), (740, 250), (880, 560), (912, 716), (880, 750), (370, 948), (335, 905), (250, 620), (190, 400)]
FIST = [(330, 260), (560, 200), (720, 270), (830, 420), (815, 620), (640, 650), (740, 880), (640, 860), (340, 790), (290, 560)]
BITS = [[(94, 482), (160, 405), (262, 402), (215, 498)], [(872, 180), (858, 268), (835, 322), (752, 300), (790, 230)],
        [(186, 756), (208, 650), (270, 592), (335, 606), (300, 700)], [(640, 846), (690, 956), (632, 930)]]


def icon():
    src = Image.open(os.path.join(GODOT, "icon.png")).convert("RGBA")
    flat = Image.new("RGB", src.size, (4, 4, 12))
    flat.paste(src, (0, 0), src)
    mask = Image.new("L", src.size, 0)
    d = ImageDraw.Draw(mask)
    for p in [CARD, FIST] + BITS:
        d.polygon(p, fill=255)
    solid = np.array(mask) > 0
    # In front: that, and its glow, dying away softly into the wall (the wall behind is the same one, so no edge shows)
    far = ndimage.distance_transform_edt(~solid)
    alpha = np.clip(1.0 - (far - 12.0) / 26.0, 0, 1)
    alpha = alpha * alpha * (3 - 2 * alpha)
    fg = np.dstack([np.array(flat), (alpha * 255).astype(np.uint8)])

    # Behind: the wall alone. What the fist and card hid is filled with the bricks beside it (a phone may slide the two layers a little)
    a = np.array(flat).astype(np.float32)
    hidden = far < 44
    wall = a.copy()
    # (each hidden row takes the wall from the left strip and the right one, mirrored in towards the middle)
    left, right = 24, 1000
    for y in range(1024):
        row = np.where(hidden[y])[0]
        if not len(row):
            continue
        l, r = max(row[0], left + 40), min(row[-1], right - 40)
        lw, rw = l - left, right - r
        for x in range(row[0], row[-1] + 1):
            i, j = (x - l) % (2 * lw), (r - x) % (2 * rw)
            pl = a[y, l - 1 - (i if i < lw else 2 * lw - 1 - i)]
            pr = a[y, r + 1 + (j if j < rw else 2 * rw - 1 - j) if r + 1 + (j if j < rw else 2 * rw - 1 - j) < 1024 else 1000]
            t = np.clip((x - row[0]) / max(1, row[-1] - row[0]), 0, 1)
            wall[y, x] = pl * (1 - t) + pr * t
    soft = ndimage.gaussian_filter(wall, (2, 2, 0))
    wall = np.where(hidden[..., None], soft * 0.8, wall)
    inner = 58   # (inside the picture's own round frame)
    wall = wall[inner:1024 - inner, inner:1024 - inner]

    # The canvas is 432, of which a phone shows the middle 288 or so, cut round, square or in between: the card's corners touch that
    size, k = 432, 0.285
    n = round(1024 * k)
    front = Image.fromarray(fg, "RGBA")
    pre = np.array(front).astype(np.float32)
    pre[..., :3] *= pre[..., 3:] / 255
    pre = Image.fromarray(pre.astype(np.uint8), "RGBA").resize((n, n), Image.LANCZOS)
    q = np.array(pre).astype(np.float32)
    q[..., :3] = np.where(q[..., 3:] > 0, q[..., :3] * 255 / np.maximum(q[..., 3:], 1), 0).clip(0, 255)
    front = Image.fromarray(q.astype(np.uint8), "RGBA")
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    at = (round(216 - 515 * k), round(216 - 495 * k))
    out.paste(front, at)
    out.save(os.path.join(GODOT, "icon_fg.png"), optimize=True)

    m = round(wall.shape[0] * k)
    small = np.array(Image.fromarray(wall.clip(0, 255).astype(np.uint8)).resize((m, m), Image.LANCZOS))
    x, y = at[0] + round(inner * k), at[1] + round(inner * k)
    pad = ((y, size - m - y), (x, size - m - x), (0, 0))
    big = np.pad(small, pad, mode="symmetric")
    Image.fromarray(big).save(os.path.join(GODOT, "icon_bg.png"), optimize=True)

    # One colour: the card and the fist by their light and dark (phones use only how solid it is)
    light = a.max(axis=2) / 255
    hand = Image.new("L", src.size, 0)
    ImageDraw.Draw(hand).polygon([(300, 420), (420, 285), (570, 205), (725, 290), (825, 430), (800, 590), (650, 640), (500, 675), (330, 590)], fill=255)
    hand = np.array(hand) > 0
    shape = np.where(solid, np.clip((ndimage.gaussian_filter(light, 2.2) - 0.30) / 0.22, 0, 1), 0)
    shape = np.where(hand, np.clip((ndimage.gaussian_filter(light, 2.2) - 0.24) / 0.2, 0, 1), shape * 0.75)
    mono = np.zeros((1024, 1024, 4), np.uint8)
    mono[..., :3] = 255
    mono[..., 3] = (shape * 255).astype(np.uint8)
    out = Image.new("RGBA", (size, size), (255, 255, 255, 0))
    out.paste(Image.fromarray(mono, "RGBA").resize((n, n), Image.LANCZOS), at)
    out.save(os.path.join(GODOT, "icon_mono.png"), optimize=True)
    print("icon_fg.png, icon_bg.png, icon_mono.png")


if __name__ == "__main__":
    what = sys.argv[1:] or ["splash", "icon"]
    if "splash" in what:
        splash()
    if "icon" in what:
        icon()
