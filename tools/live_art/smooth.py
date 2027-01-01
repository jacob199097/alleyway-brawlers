"""New card art, smoothed: the picture generator's speckle taken out, its ink lines kept (the first step for any new picture, before it's
placed on its card in the Forge: "New cards, step by step" in docs/CARD_PIPELINE.md).

  python tools/live_art/smooth.py <Real-ESRGAN program> <folder of pictures> <folder for the smoothed ones>

Each picture (.png, .webp, .jpg) goes through Real-ESRGAN's comic model at four times its size and back down to its own, and is saved as
<name>.webp, small enough for the Forge's storage. The program is realesrgan-ncnn-vulkan from github.com/xinntao/Real-ESRGAN (its
releases: "windows"), with its models folder beside it. Everything runs on this PC: no picture is sent anywhere.

Needs: pip install pillow. Smoothing a smoothed picture again changes it very little, so running it twice does no harm.
"""
import os, subprocess, sys, tempfile
from PIL import Image

MODEL, QUALITY = 'realesrgan-x4plus-anime', 93


def light(im):
    """How light a picture is as a whole, 0 to 255."""
    return im.convert('L').resize((1, 1), Image.BOX).getpixel((0, 0))


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    exe, src, out = [os.path.abspath(a) for a in sys.argv[1:4]]
    names = sorted(f for f in os.listdir(src) if f.lower().endswith(('.png', '.webp', '.jpg', '.jpeg')))
    if not names:
        sys.exit('No pictures in ' + src)
    stems = [os.path.splitext(f)[0] for f in names]
    if len(set(stems)) != len(stems):
        sys.exit('Two pictures there have the same name: rename one.')
    os.makedirs(out, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        raw, big = os.path.join(tmp, 'raw'), os.path.join(tmp, 'big')
        os.mkdir(raw), os.mkdir(big)
        sizes = {}
        for f, k in zip(names, stems):
            with Image.open(os.path.join(src, f)) as im:
                sizes[k] = im.size
                im.convert('RGB').save(os.path.join(raw, k + '.png'), compress_level=1)
        subprocess.run([exe, '-i', raw, '-o', big, '-n', MODEL, '-s', '4', '-f', 'png'], check=True, cwd=os.path.dirname(exe),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for k in stems:
            with Image.open(os.path.join(big, k + '.png')) as im:   # (one it couldn't make stops here)
                if im.size != (sizes[k][0] * 4, sizes[k][1] * 4):
                    sys.exit('%s came back %dx%d' % (k, *im.size))
                done = im.convert('RGB').resize(sizes[k], Image.LANCZOS)
            with Image.open(os.path.join(raw, k + '.png')) as im:   # (with the graphics card's memory full it makes solid black ones, and says nothing)
                if abs(light(im) - light(done)) > 12:
                    sys.exit('%s came back black or far from what it was: free the graphics card (a painting program still open?) and run it again' % k)
            done.save(os.path.join(out, k + '.webp'), quality=QUALITY, method=6)
    print('%d smoothed, in %s' % (len(stems), out))


main()
