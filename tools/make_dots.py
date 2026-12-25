# The comic dots printed into the corner of the game's panels (scripts/ui/plate.gd): biggest in the bottom-right corner, gone by the far side
import sys, numpy as np
from PIL import Image
W, H, K = 720, 450, 2          # as drawn, and how much finer it's kept
PITCH = 11.0
y, x = np.mgrid[0:H * K, 0:W * K]
px, py = (W * K - x - 0.5) / K, (H * K - y - 0.5) / K    # from the bottom-right corner
a, b = (px + py) / np.sqrt(2) / PITCH, (px - py) / np.sqrt(2) / PITCH
ca, cb = np.floor(a) + 0.5, np.floor(b) + 0.5
cx, cy = (ca + cb) * PITCH / np.sqrt(2), (ca - cb) * PITCH / np.sqrt(2)      # (a dot goes by where its middle is, so each is round)
v = np.clip(1 - (cx / W + cy / H), 0, 1) ** 0.8
r = np.hypot(px - cx, py - cy)
dot = np.clip((v * PITCH * 0.52 - r) * K * 0.8 + 0.5, 0, 1) * np.clip(v * 6, 0, 1)
im = np.zeros((H * K, W * K, 2), np.uint8); im[..., 0] = 255; im[..., 1] = (dot * 255).astype(np.uint8)
Image.fromarray(im, "LA").save(sys.argv[1], optimize=True)
