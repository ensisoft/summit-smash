#!/usr/bin/env python3
"""Extends the meadow background texture down to the bottom of the screen.

The meadow layer is the front most background layer. Where the cannon balls blast away the
mountain and the ground (the map tiles), the background is exposed, so the meadow has to
continue below the horizon line (y = 576 == the ground row of the map) instead of showing
the sky. The extension is painted with the meadow colours (base green, grass blades, flowers)
and darkened a bit towards the bottom. Idempotent: it only reads rows above the horizon.

usage: extend_meadow.py <baller-dir>
"""
import sys, os, random
from PIL import Image

HORIZON = 576      # the first row below the original meadow art
BAND = (560, 576)  # the rows that are repeated, must be fully opaque
DARKEN = 0.78      # brightness at the very bottom

BASE   = (143, 199, 101)
BLADES = [(118, 173, 82), (95, 154, 66)]
LIGHT  = (166, 218, 122)
FLOWERS = [(255, 216, 74), (185, 140, 255), (255, 143, 176), (255, 255, 255)]

def main(d):
    path = os.path.join(d, 'textures', 'background', 'bg_meadow.png')
    im = Image.open(path).convert('RGBA')
    px = im.load()
    w, h = im.size
    for y in range(*BAND):
        for x in range(w):
            assert px[x, y][3] == 255, f'band row {y} is not opaque at {x}'
    rng = random.Random(576)
    # paint the extension in the colours of the meadow: base green, short vertical grass blades
    # and a few flowers. Copying the rows above would show as vertical streaks.
    field = [[BASE] * w for _ in range(h)]
    for _ in range(int(w * (h - HORIZON) * 0.045)):
        x = rng.randrange(w); y = rng.randrange(HORIZON, h)
        colour = rng.choice(BLADES)
        for dy in range(rng.randint(1, 3)):
            if y + dy < h: field[y + dy][x] = colour
    for _ in range(int(w * (h - HORIZON) * 0.012)):
        x = rng.randrange(w); y = rng.randrange(HORIZON, h)
        for dx in range(rng.randint(1, 2)):
            if x + dx < w: field[y][x + dx] = LIGHT
    for _ in range(int(w * (h - HORIZON) * 0.0022)):
        field[rng.randrange(HORIZON, h)][rng.randrange(w)] = rng.choice(FLOWERS)
    for y in range(HORIZON, h):
        t = (y - HORIZON) / float(h - 1 - HORIZON)
        f = 1.0 - (1.0 - DARKEN) * t
        for x in range(w):
            r, g, b = field[y][x]
            px[x, y] = (int(r * f), int(g * f), int(b * f), 255)
    im.save(path)

if __name__ == '__main__':
    main(sys.argv[1])
