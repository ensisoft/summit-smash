#!/usr/bin/env python3
"""Builds the alternative environments of the game: the current one is MEADOW (the files that are in the game now); this makes LAPLAND (a winter: snow caps,
frozen earth, icy stone, spruces, snowy meadows) and DESERT (sandstone earth, sand caps, cacti, dunes). The far mountains, the sky and the clouds stay the same
for all of them. For every environment (textures/env/<name>/):

  terrain.png      the tile sheet, the same layout as textures/tiles/terrain.png (8 x 4 tiles of 32 px, drawn as 16 x 16 art pixels at 2x): 0 1 2 earth, 3 deep earth,
                   4 5 6 stone (the foundations of the castles), 8 9 10 cap, 11 12 cap with a rounded corner, 13 14 sides, 24 25 26 boulders and 29 30 31 plants (the
                   decor along the foot of the mountain), the rest are variants. The map script picks tiles by these indices, so it works with every sheet.
  bg_hills.png     the hills layer of the background (1024 x 768, transparent above the hills)
  bg_meadow.png    the meadow layer in front of it (the ground where the castles stand)
  road_left.png, road_right.png, stairs.png    the props of the castles (160 x 72, 160 x 72, 96 x 64)

and environments_preview.png (the sheets, the backgrounds with the tints of the layers and the props side by side) in the scratch folder given as the second
argument. environments.json: the table of the environments (also written as lua/environments.lua for the game: names, files and the tints of the layers).

usage: build_environments.py <baller-dir> <preview-dir>
"""
import sys, os, json, random, math
import numpy as np
from PIL import Image, ImageDraw

T = 32           # a tile
ART = 2          # px per art pixel

def load(path): return Image.open(path).convert('RGBA')

# ---------------------------------------------------------------------------------------------------------------------------------------------------------------
# colour helpers
def lum(c): return (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) / 255.0

def ramp_image(im, stops):
    """Maps the luminance of every pixel through the stops [(l, (r, g, b)), ...] (sorted by l); alpha is kept."""
    a = np.asarray(im).astype(np.float32)
    l = (0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]) / 255.0
    xs = [s[0] for s in stops]
    out = np.empty_like(a)
    for ch in range(3):
        out[..., ch] = np.interp(l, xs, [s[1][ch] for s in stops])
    out[..., 3] = a[..., 3]
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGBA')

def replace_colours(im, mapping, tol=0):
    """Exact (or within tol) colour replacement: mapping {(r, g, b): (r, g, b)}."""
    a = np.asarray(im).copy()
    for src, dst in mapping.items():
        m = (np.abs(a[..., :3].astype(int) - np.array(src)).max(axis=-1) <= tol) & (a[..., 3] > 0)
        a[m, 0], a[m, 1], a[m, 2] = dst
    return Image.fromarray(a, 'RGBA')

def classify(a):
    """For an RGBA array: masks of the green (grass), the brown (earth) and the rest (stone, grey, white) pixels."""
    r, g, b, al = [a[..., i].astype(int) for i in range(4)]
    green = (g > r + 20) & (g > b + 20) & (al > 0)
    brown = (r > g) & (g > b) & (r - b > 28) & (al > 0)
    return green, brown, (al > 0) & ~green & ~brown

# ---------------------------------------------------------------------------------------------------------------------------------------------------------------
# the palettes: the meadow earth (dark, mid, light), the grass of the caps (darker, dark, mid, light)
MEADOW_EARTH = [(91, 58, 33), (107, 69, 39), (124, 82, 48)]
MEADOW_GRASS = [(47, 122, 43), (63, 154, 54), (92, 184, 71), (139, 212, 95)]
MEADOW_SNOW = [(212, 222, 236), (234, 241, 248), (255, 255, 255)]     # the snow of the winter tiles that the sheet has already

ENVS = {
    'lapland': dict(
        title='Lapland',
        earth=[(68, 81, 109), (77, 91, 120), (90, 106, 136)], fleck=(158, 178, 208),       # a frozen, slate blue soil
        cap=[(150, 170, 206), (176, 194, 222), (234, 241, 250), (255, 255, 255)],        # darker, dark (the shade), mid, light of the snow
        stone=[(0.20, (74, 88, 118)), (0.30, (86, 102, 134)), (0.40, (99, 115, 146)), (0.47, (114, 132, 163)), (0.60, (135, 152, 182)), (0.72, (159, 175, 200)), (0.9, (214, 228, 244))],
        patch=(206, 224, 244),
        tints=dict(hills=(0.80, 0.86, 0.95), meadow=(0.94, 0.96, 1.0))),
    'desert': dict(
        title='Desert',
        earth=[(168, 112, 66), (194, 136, 80), (216, 160, 96)], fleck=(238, 218, 172),
        cap=[(176, 138, 84), (206, 170, 108), (236, 204, 138), (250, 230, 172)],          # the sand
        stone=[(0.18, (110, 70, 48)), (0.5, (196, 150, 100)), (0.9, (240, 214, 164))],
        patch=(246, 226, 172),
        tints=dict(hills=(0.98, 0.90, 0.82), meadow=(1.0, 0.97, 0.90))),
}

# ---------------------------------------------------------------------------------------------------------------------------------------------------------------
# the tile sheet
def get_tile(sheet, i):
    r, c = divmod(i, 8); return sheet.crop((c * T, r * T, c * T + T, r * T + T))

def put_tile(sheet, i, tile):
    r, c = divmod(i, 8); sheet.paste(tile, (c * T, r * T))

def recolour_tile(tile, env):
    """A tile of the meadow sheet in the colours of the environment: the earth, the cap (grass or snow), the stone."""
    a = np.asarray(tile).copy()
    green, brown, rest = classify(a)
    out = a.copy()
    # the earth: by the three colours (the nearest of the meadow earth palette)
    for i, src in enumerate(MEADOW_EARTH):
        m = brown & (np.abs(a[..., :3].astype(int) - np.array(src)).sum(axis=-1) < 24)
        out[m, 0], out[m, 1], out[m, 2] = env['earth'][i]
    m = brown & ~np.isin(out[..., 0], [c[0] for c in env['earth']])
    out[m, 0], out[m, 1], out[m, 2] = env['earth'][1]
    # the grass: by the four greens
    for i, src in enumerate(MEADOW_GRASS):
        m = green & (np.abs(a[..., :3].astype(int) - np.array(src)).sum(axis=-1) < 40)
        out[m, 0], out[m, 1], out[m, 2] = env['cap'][i]
    m = green & (out[..., 0] == a[..., 0]) & (out[..., 1] == a[..., 1])
    out[m, 0], out[m, 1], out[m, 2] = env['cap'][2]
    # the rest: the stone and the flecks (grey) and the snow of the old winter tiles
    res = Image.fromarray(np.where(rest[..., None], a, 0).astype(np.uint8), 'RGBA')
    ramped = np.asarray(ramp_image(res, env['stone']))
    out[rest] = ramped[rest]
    # the snow of the old winter tiles (bright, bluish white): the snow of the environment (the white snow of a lapland, the pale sand of a desert)
    l = (0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]) / 255.0
    snow = rest & (l > 0.78) & (a[..., 2] >= a[..., 0])
    if snow.any():
        stops = [(0.80, env['cap'][1]), (0.92, env['cap'][2]), (1.0, env['cap'][3])]
        for ch in range(3):
            out[..., ch][snow] = np.interp(l[snow], [x[0] for x in stops], [x[1][ch] for x in stops])
    return Image.fromarray(out, 'RGBA')

def snow_to_sand(tile, env):
    """The old winter tiles (the snow) in the sand of a desert."""
    a = np.asarray(tile).copy()
    mapping = {MEADOW_SNOW[0]: env['cap'][1], MEADOW_SNOW[1]: env['cap'][2], MEADOW_SNOW[2]: env['cap'][3]}
    return replace_colours(Image.fromarray(a, 'RGBA'), mapping, tol=14)

# hand drawn plants: ascii, drawn at the bottom middle of the tile (16 x 16 art pixels)
def sprite(rows, pal, width=16):
    im = Image.new('RGBA', (T, T), (0, 0, 0, 0)); px = im.load()
    h = len(rows); w = max(len(r) for r in rows)
    x0 = (width - w) // 2; y0 = 16 - h - 1
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in pal:
                for dy in range(ART):
                    for dx in range(ART):
                        px[(x0 + x) * ART + dx, (y0 + y) * ART + dy] = pal[ch] + (255,)
    return im

SPRUCE = ['.....W.....',
          '....WGW....',
          '...WGGGW...',
          '....DGD....',
          '...WGGGGW..',
          '..WGLGDGW..',
          '....DGD....',
          '..WGGGGGGW.',
          '.WGLGDGGDGW',
          '..WDGGLGGW.',
          '.WGGDGGGDGW',
          '.....TT....',
          '.....TT....']
SPRUCE_PAL = dict(W=(246, 250, 255), G=(52, 104, 90), D=(32, 72, 66), L=(86, 142, 112), T=(74, 58, 42))
FROST_TUFT = ['..W..W...W..',
              '..O.WO.WO.W.',
              '.WO.OO.OO.O.',
              '.OO.OOWOOWO.',
              '.OOWOOOOOOO.',
              'BBOOOOOOOOBB']
FROST_PAL = dict(W=(246, 250, 255), O=(132, 112, 72), B=(176, 194, 224))
SNOW_SHRUB = ['....WWW.....',
              '..WWWWWWW...',
              '.WWWGWWWWW..',
              'WWWGGDWWWWW.',
              'WGGDRGGDGWW.',
              'GGDGGGRGDGG.',
              '.GGDGGDGGDG.',
              '..DDDDDDDD..']
SHRUB_PAL = dict(W=(244, 249, 255), G=(54, 104, 92), D=(34, 72, 68), R=(206, 60, 60))

SAGUARO = ['....LL....',
           '....GGD...',
           '.L..GGD...',
           '.GL.GGD.L.',
           '.GG.GGD.GL',
           '.GGLGGDLGG',
           '..GGGGDGGD',
           '....GGDDD.',
           '....GGD...',
           '....GGD...',
           '....GGD...',
           '....GGD...',
           '....GGD...']
SAGUARO_PAL = dict(L=(138, 196, 108), G=(88, 154, 84), D=(54, 108, 62))
DRY_TUFT = ['...Y..Y...',
            '.Y.YY.Y.Y.',
            '.YYSYYSYY..',
            'YSYSYYSYSY.',
            '.SSDSSDSS..',
            '..DDDDDDD..']
DRY_PAL = dict(Y=(214, 190, 112), S=(176, 152, 84), D=(128, 100, 62))
BARREL = ['....F.....',
          '...PFP....',
          '..GGGGG...',
          '.GLGGDGL..',
          '.GLGGDGGD.',
          '.GLGGDGGD.',
          '.GGGGDGGD.',
          '..DGGDGD..',
          '..DDDDDD..']
BARREL_PAL = dict(G=(88, 154, 84), L=(138, 196, 108), D=(54, 108, 62), F=(236, 88, 120), P=(255, 190, 210))

def build_sheet(meadow, env_name):
    env = ENVS[env_name]
    sheet = Image.new('RGBA', meadow.size, (0, 0, 0, 0))
    for i in range(32):
        tile = get_tile(meadow, i)
        if i in (24, 25, 26):               # boulders: the stone ramp, and the moss on top
            t2 = recolour_tile(tile, env)
            if env_name == 'lapland':
                a = np.asarray(tile)
                g, _, _ = classify(a)
                b = np.asarray(t2).copy(); b[g] = (246, 250, 255, 255); t2 = Image.fromarray(b, 'RGBA')
            else:
                a = np.asarray(tile); g, _, _ = classify(a)
                b = np.asarray(t2).copy(); b[g] = env['cap'][2] + (255,); t2 = Image.fromarray(b, 'RGBA')
            put_tile(sheet, i, t2)
        elif i in (29, 30, 31):
            continue
        elif i in (7, 16, 17, 18, 19, 20, 21, 22, 23, 27, 28):    # the old winter tiles
            put_tile(sheet, i, recolour_tile(tile, env))
        elif i == 15:                        # the patch on the earth (a green leaf): an ice patch or a light stone
            t2 = recolour_tile(tile, env)
            a = np.asarray(tile); g, _, _ = classify(a)
            b = np.asarray(t2).copy(); b[g] = env['patch'] + (255,); put_tile(sheet, i, Image.fromarray(b, 'RGBA'))
        else:
            put_tile(sheet, i, recolour_tile(tile, env))
    if env_name == 'lapland':
        put_tile(sheet, 29, sprite(SPRUCE, SPRUCE_PAL)); put_tile(sheet, 30, sprite(FROST_TUFT, FROST_PAL)); put_tile(sheet, 31, sprite(SNOW_SHRUB, SHRUB_PAL))
    else:
        put_tile(sheet, 29, sprite(SAGUARO, SAGUARO_PAL)); put_tile(sheet, 30, sprite(DRY_TUFT, DRY_PAL)); put_tile(sheet, 31, sprite(BARREL, BARREL_PAL))
    return sheet

# ---------------------------------------------------------------------------------------------------------------------------------------------------------------
# the background layers
def lapland_hills(hills):
    """The hills of the meadow in snow: the hill is snow with the shade of the hatch, the pines stay dark (blue green) spruces."""
    a = np.asarray(hills).copy()
    m = {(120, 169, 143): (218, 230, 244), (103, 151, 128): (198, 212, 234), (139, 187, 160): (238, 245, 253),
         (79, 129, 104): (50, 88, 90), (66, 113, 89): (36, 70, 74), (74, 58, 42): (60, 48, 40)}
    return replace_colours(Image.fromarray(a, 'RGBA'), m)

def lapland_meadow(meadow):
    """The meadow of the grass as a field of snow: the grass luminance becomes the shade of the snow, the flowers sparkle."""
    a = np.asarray(meadow).astype(np.float32)
    l = (0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]) / 255.0
    stops = [(0.30, (150, 170, 208)), (0.55, (200, 214, 236)), (0.67, (228, 238, 250)), (0.80, (250, 253, 255))]
    out = ramp_image(meadow, stops)
    o = np.asarray(out).copy()
    # the flowers and the other saturated pixels (not the green of the grass): sparkles of ice, a few of them
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    odd = (g < np.maximum(r, b) + 4) & (a[..., 3] > 0)
    o[odd] = (255, 255, 255, 255)
    dark = (l < 0.45) & (a[..., 3] > 0)                  # the dark blades of the grass: the dark twigs of the shrubs under the snow
    o[dark] = (120, 142, 184, 255)
    return Image.fromarray(o, 'RGBA')

def dunes_layers(rng_seed=5):
    """The hills layer of the desert (dunes, far to near, with a few cacti) and the meadow layer (the sand of the ground) as 1024 x 768 images."""
    rng = np.random.default_rng(rng_seed); W, H = 1024, 768
    hills = np.zeros((H, W, 4), np.uint8)
    xs = np.arange(W)
    def ridge(base, amp, freqs, phases, sharp=0.0):
        y = np.full(W, float(base))
        for f, p, k in zip(freqs, phases, (1.0, 0.55, 0.3)):
            y += amp * k * np.sin(2 * np.pi * f * xs / W + p)
        if sharp:
            y += sharp * np.abs(np.sin(2 * np.pi * freqs[0] * xs / W + phases[0])) * -amp
        return y
    far = ridge(470, 22, (1.3, 3.1, 6.2), rng.uniform(0, 6.28, 3), 0.5)
    near = ridge(520, 20, (1.8, 4.3, 8.0), rng.uniform(0, 6.28, 3), 0.4)
    def paint(ridge_y, lit, shade, bottom, ripple):
        ys = np.arange(H)[:, None]
        top = np.round(ridge_y)[None, :]
        slope = (np.roll(ridge_y, -6) - np.roll(ridge_y, 6))[None, :] / 12.0         # y grows down: a negative slope rises to the right
        t = np.clip(0.5 - slope * 0.9, 0.0, 1.0)                                       # 1 on the lit side, 0 on the lee side
        t = t * t * (3 - 2 * t)
        depth = ys - top
        mask = (depth >= 0) & (ys < bottom)
        base = np.empty((H, W, 3), np.float32)
        for ch in range(3):
            base[..., ch] = shade[ch] + (lit[ch] - shade[ch]) * t
        k = 1.0 + 0.10 * np.exp(-np.maximum(depth, 0) / 5.0) - 0.07 * np.clip(depth / 90.0, 0, 1)       # the crest is lighter, the foot is darker (haze)
        if ripple:
            k = k - 0.04 * (((ys // 3 + np.arange(W)[None, :] // 24) % 4) == 0)
        col = np.clip(base * k[..., None], 0, 255).astype(np.uint8)
        hills[mask, :3] = col[mask]
        hills[mask, 3] = 255
    paint(far, (222, 192, 146), (196, 164, 126), 576, False)
    paint(near, (236, 204, 148), (200, 162, 112), 600, True)
    # cacti on the near dunes (little dark green crosses, on top of the crests)
    im = Image.fromarray(hills, 'RGBA').copy(); px = im.load()
    for x in (60, 190, 420, 620, 810, 930):
        y = int(round(near[x])) + 2
        h = int(rng.integers(12, 20))
        for yy in range(y - h, y):
            for dx in (-1, 0, 1):
                px[x + dx, yy] = (70, 112, 70, 255) if dx else (96, 140, 84, 255)
        for (ax, ay0, ah) in ((-5, y - h // 2 - 2, 6), (5, y - h // 2 - 5, 7)):
            for xx in range(min(0, ax), max(0, ax) + 1):
                px[x + xx, ay0 + ah] = (80, 124, 76, 255)
            for yy in range(ay0, ay0 + ah):
                px[x + ax, yy] = (80, 124, 76, 255)
    # the meadow: the sand of the ground, from the ridge of the first dunes to the bottom
    meadow = np.zeros((H, W, 4), np.uint8)
    top = ridge(556, 7, (1.1, 2.7, 5.5), rng.uniform(0, 6.28, 3))
    base = np.array([226, 196, 140], np.float32)
    for x in range(W):
        t = int(round(top[x]))
        for y in range(t, H):
            d = (y - t) / float(H - t)
            n = rng.random()
            k = 1.0 - 0.10 * d + (n - 0.5) * 0.07
            ripple = 0.045 * math.sin((y * 0.55) + 0.02 * x + 4 * math.sin(x * 0.011)) * (0.5 + d)
            col = np.clip(base * (k + ripple), 0, 255)
            meadow[y, x] = (int(col[0]), int(col[1]), int(col[2]), 255)
    mim = Image.fromarray(meadow, 'RGBA').copy(); mpx = mim.load()
    for _ in range(420):                                             # pebbles, tufts of dry grass
        x = int(rng.integers(0, W - 4)); y = int(rng.integers(566, H - 2))
        if mpx[x, y][3] == 0: continue
        if rng.random() < 0.55:
            mpx[x, y] = (186, 154, 108, 255); mpx[x + 1, y] = (200, 168, 120, 255)
        else:
            for dy in range(3):
                mpx[x, y - dy] = (170, 150, 84, 255); mpx[x + 2, y - dy - 1] = (190, 168, 98, 255)
    return im, mim

# ---------------------------------------------------------------------------------------------------------------------------------------------------------------
# the props
def recolour_prop(im, env_name, kind):
    a = np.asarray(im).copy()
    if kind == 'road':
        paths = [(133, 92, 54), (123, 84, 49), (143, 100, 59), (112, 76, 44), (151, 107, 64), (98, 66, 38)]
        greens = [(82, 146, 60), (56, 112, 48), (38, 84, 38), (112, 176, 76)]
        if env_name == 'lapland':
            pm = [(222, 230, 244), (206, 216, 236), (236, 242, 252), (190, 202, 226), (246, 250, 255), (170, 184, 214)]
            gm = [(52, 104, 92), (40, 86, 76), (28, 62, 58), (240, 246, 253)]
        else:
            pm = [(222, 190, 132), (206, 172, 114), (236, 206, 148), (190, 154, 100), (244, 218, 164), (168, 134, 88)]
            gm = [(124, 136, 68), (98, 110, 54), (68, 80, 44), (170, 172, 92)]
        return replace_colours(Image.fromarray(a, 'RGBA'), dict(zip(paths + greens, pm + gm)), tol=3)
    # the stairs: the stone
    if env_name == 'lapland':
        stops = [(0.30, (86, 104, 140)), (0.52, (150, 170, 204)), (0.64, (210, 226, 246)), (0.8, (250, 253, 255))]
    else:
        stops = [(0.30, (132, 90, 58)), (0.52, (196, 150, 100)), (0.64, (226, 188, 130)), (0.8, (248, 228, 176))]
    return ramp_image(Image.fromarray(a, 'RGBA'), stops)

# ---------------------------------------------------------------------------------------------------------------------------------------------------------------
def tinted(im, tint):
    a = np.asarray(im).astype(np.float32)
    a[..., 0] *= tint[0]; a[..., 1] *= tint[1]; a[..., 2] *= tint[2]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), 'RGBA')

MEADOW_TINTS = dict(sky=(0.80, 0.84, 0.93), mountains=(0.74, 0.79, 0.90), hills=(0.76, 0.82, 0.88), meadow=(0.86, 0.90, 0.86))

def compose(d, hills, meadow, tints):
    base = Image.new('RGBA', (1024, 768), (0, 0, 0, 255))
    for name, tint in (('bg_sky', MEADOW_TINTS['sky']), ('bg_clouds', MEADOW_TINTS['sky']), ('bg_mountains', MEADOW_TINTS['mountains'])):
        base.alpha_composite(tinted(load(os.path.join(d, 'textures/background/%s.png' % name)), tint))
    base.alpha_composite(tinted(hills, tints['hills']))
    base.alpha_composite(tinted(meadow, tints['meadow']))
    return base

def mini_mountain(sheet, scale=3):
    """A slice of a mountain from the tiles: a cap row with corners, earth rows, the stone of a foundation, and the decor in front."""
    cols, rows = 14, 6
    im = Image.new('RGBA', (cols * T, rows * T), (0, 0, 0, 0))
    rng = random.Random(3)
    for c in range(cols):
        for r in range(rows):
            top = 1 + (abs(c - 6) // 2) if c != 0 else 2
            if r < top: continue
            if r == top:
                i = 11 if c == 0 else (12 if c == cols - 1 else rng.choice((8, 9, 10)))
            else:
                i = rng.choice((0, 1, 2)) if r < rows - 1 else 3
                if c == 0: i = 13
                if c == cols - 1: i = 14
            im.paste(get_tile(sheet, i), (c * T, r * T))
    for k, i in enumerate((24, 29, 30, 31, 25, 26)):
        im.alpha_composite(get_tile(sheet, i), (k * 2 * T + 8, rows * T - T - 6)) if False else None
    out = im.resize((im.width * scale // 2, im.height * scale // 2), Image.NEAREST)
    return out

def meadow_file(d, active):
    """The file of Meadow: the one in the game, or the saved original in textures/env/meadow/ (use_environment.py puts the files of another environment in place of
    the active ones, and the other environments must be made from the originals)."""
    saved = os.path.join(d, 'textures/env/meadow', os.path.basename(active))
    return saved if os.path.exists(saved) else os.path.join(d, active)

def main(d, preview_dir):
    os.makedirs(preview_dir, exist_ok=True)
    meadow_sheet = load(meadow_file(d, 'textures/tiles/terrain.png'))
    hills = load(meadow_file(d, 'textures/background/bg_hills.png'))
    meadow = load(meadow_file(d, 'textures/background/bg_meadow.png'))
    props = {n: load(meadow_file(d, 'textures/props/%s.png' % n)) for n in ('road_left', 'road_right', 'stairs')}
    results = {'meadow': dict(sheet=meadow_sheet, hills=hills, meadow=meadow, props=props, tints=dict(MEADOW_TINTS))}
    dun_hills, dun_meadow = dunes_layers()
    for name in ENVS:
        out = os.path.join(d, 'textures/env', name); os.makedirs(out, exist_ok=True)
        sheet = build_sheet(meadow_sheet, name)
        if name == 'lapland':
            h, m = lapland_hills(hills), lapland_meadow(meadow)
        else:
            h, m = dun_hills, dun_meadow
        pr = {n: recolour_prop(im, name, 'stairs' if n == 'stairs' else 'road') for n, im in props.items()}
        sheet.save(os.path.join(out, 'terrain.png')); h.save(os.path.join(out, 'bg_hills.png')); m.save(os.path.join(out, 'bg_meadow.png'))
        for n, im in pr.items(): im.save(os.path.join(out, n + '.png'))
        tints = dict(MEADOW_TINTS); tints.update(ENVS[name]['tints'])
        results[name] = dict(sheet=sheet, hills=h, meadow=m, props=pr, tints=tints)
    # the table of the environments (for the game and for the editor)
    table = {'meadow': dict(title='Meadow', dir='textures', terrain='textures/tiles/terrain.png', hills='textures/background/bg_hills.png',
                           meadow='textures/background/bg_meadow.png', road_left='textures/props/road_left.png', road_right='textures/props/road_right.png',
                           stairs='textures/props/stairs.png', tints=MEADOW_TINTS)}
    for name in ENVS:
        base = 'textures/env/%s/' % name
        table[name] = dict(title=ENVS[name]['title'], terrain=base + 'terrain.png', hills=base + 'bg_hills.png', meadow=base + 'bg_meadow.png', road_left=base + 'road_left.png',
                           road_right=base + 'road_right.png', stairs=base + 'stairs.png', tints=results[name]['tints'])
    json.dump(table, open(os.path.join(d, 'textures/env/environments.json'), 'w'), indent=1)
    # the preview: for every environment, the scene (the background with the tints), the sheet and the props
    sheets = []
    for name, r in results.items():
        scene = compose(d, r['hills'], r['meadow'], r['tints']).convert('RGB').resize((512, 384), Image.LANCZOS)
        sh = Image.new('RGBA', r['sheet'].size, (150, 120, 170, 255)); sh.alpha_composite(r['sheet'])
        sh = sh.resize((512, 256), Image.NEAREST)
        pr = Image.new('RGBA', (512, 128), (130, 170, 230, 255))
        x = 4
        for n in ('road_left', 'road_right', 'stairs'):
            im = r['props'][n]; w = im.width * 100 // im.height
            pr.alpha_composite(im.resize((w, 100), Image.NEAREST), (x, 14)); x += w + 8
        tile = Image.new('RGB', (512, 384 + 256 + 128), (30, 30, 40))
        tile.paste(scene, (0, 0)); tile.paste(sh.convert('RGB'), (0, 384)); tile.paste(pr.convert('RGB'), (0, 640))
        ImageDraw.Draw(tile).text((6, 6), name.upper(), fill=(255, 255, 0))
        sheets.append(tile)
    prev = Image.new('RGB', (512 * len(sheets), sheets[0].height))
    for i, s in enumerate(sheets): prev.paste(s, (i * 512, 0))
    prev.save(os.path.join(preview_dir, 'environments_preview.png'))
    for name, r in results.items():
        compose(d, r['hills'], r['meadow'], r['tints']).convert('RGB').save(os.path.join(preview_dir, 'env_%s_scene.png' % name))
        sh = Image.new('RGBA', r['sheet'].size, (150, 120, 170, 255)); sh.alpha_composite(r['sheet'])
        sh.resize((1024, 512), Image.NEAREST).save(os.path.join(preview_dir, 'env_%s_sheet.png' % name))
    print('ok')

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
