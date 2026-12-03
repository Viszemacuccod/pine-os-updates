#!/usr/bin/env python3
"""Fluid Glass wallpapers: soft blurred colour clouds on a deep (dark) or pale (light) ground,
so the see-through windows have something to show.
Usage: python tools/make-glass-wallpaper.py     (needs Pillow and numpy)
Writes distro/config/includes.chroot/usr/share/backgrounds/pine/pine-glass-{dark,light}.jpg
"""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                   "distro/config/includes.chroot/usr/share/backgrounds/pine")
W, H = 2560, 1440
# (x, y, radius, colour) of the clouds, in 0..1 of the width / height
CLOUDS = {
    "dark": ((18, 24, 38), [(.18, .25, .34, (31, 184, 154)), (.78, .18, .30, (107, 75, 255)), (.62, .78, .36, (44, 123, 229)),
                            (.12, .88, .25, (255, 95, 162)), (.92, .70, .20, (31, 184, 154))]),
    "light": ((232, 238, 250), [(.18, .25, .34, (120, 220, 200)), (.78, .18, .30, (176, 150, 255)), (.62, .78, .36, (130, 180, 255)),
                                (.12, .88, .25, (255, 170, 205)), (.92, .70, .20, (150, 235, 215))]),
}

for name, (ground, clouds) in CLOUDS.items():
    small = Image.new("RGB", (W // 8, H // 8), ground)
    draw = ImageDraw.Draw(small)
    for x, y, r, col in clouds:
        rad = int(r * small.width * (0.55 if name == "dark" else 0.8))
        col = tuple(int(g + (c - g) * (0.62 if name == "dark" else 1.0)) for g, c in zip(ground, col))
        draw.ellipse((x * small.width - rad, y * small.height - rad, x * small.width + rad, y * small.height + rad), fill=col)
    small = small.filter(ImageFilter.GaussianBlur(small.width * (0.075 if name == "dark" else 0.09)))
    img = small.resize((W, H), Image.LANCZOS)
    # a little grain, or the smooth gradients show bands
    grain = np.random.default_rng(7).normal(0, 1.6, (H, W, 1))
    arr = np.clip(np.asarray(img, dtype=np.float32) + grain, 0, 255).astype(np.uint8)
    path = os.path.join(OUT, f"pine-glass-{name}.jpg")
    Image.fromarray(arr).save(path, quality=90, optimize=True)
    print(path, os.path.getsize(path) // 1024, "KB")
