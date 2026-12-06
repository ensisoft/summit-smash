#!/usr/bin/env python3
"""Builds the title of the game for the main menu: SUMMIT SMASH in big blocky letters made of stone blocks (textures/menu/title.png, transparent).

Every letter is a 5 x 7 pixel font and every pixel of the font is a stone block (BLOCK px, 2 px of it is the mortar between the blocks). Each block is
shaded on its own (a light top left edge, a dark bottom right edge, speckles, now and then a crack), SMASH has more cracks, some blocks are chipped and
chips of stone fly off it. The letters have a dark outline and a shadow.

usage: build_title.py <baller-dir> [preview.png]   (build() has the block size and the name of the file as arguments: the menu uses a smaller one, title_menu.png)
"""
import sys, os, random
from PIL import Image, ImageDraw

GAPPX = 2              # px of mortar between the blocks (the last px of a block at the right and the bottom)
BLOCK = 11             # px of a stone block (2 px of it are the mortar)
SCALE = 2              # stone blocks per pixel of the font, in x and y: the strokes of the letters are 2 blocks thick
GAP_X = 2              # blocks between the letters
LINE_GAP = 2           # blocks between the lines
PAD = 40

GLYPHS = {
    'S': ['.####', '#....', '#....', '.###.', '....#', '....#', '####.'],
    'U': ['#...#', '#...#', '#...#', '#...#', '#...#', '#...#', '.###.'],
    'M': ['#...#', '##.##', '#.#.#', '#.#.#', '#...#', '#...#', '#...#'],
    'I': ['#####', '..#..', '..#..', '..#..', '..#..', '..#..', '#####'],
    'T': ['#####', '..#..', '..#..', '..#..', '..#..', '..#..', '..#..'],
    'A': ['.###.', '#...#', '#...#', '#####', '#...#', '#...#', '#...#'],
    'H': ['#...#', '#...#', '#...#', '#####', '#...#', '#...#', '#...#'],
    'G': ['.####', '#....', '#....', '#.###', '#...#', '#...#', '.###.'],
    'E': ['#####', '#....', '#....', '####.', '#....', '#....', '#####'],
    'O': ['.###.', '#...#', '#...#', '#...#', '#...#', '#...#', '.###.'],
    'V': ['#...#', '#...#', '#...#', '#...#', '#...#', '.#.#.', '..#..'],
    'R': ['####.', '#...#', '#...#', '####.', '#.#..', '#..#.', '#...#'],
    'P': ['####.', '#...#', '#...#', '####.', '#....', '#....', '#....'],
    'C': ['.####', '#....', '#....', '#....', '#....', '#....', '.####'],
    'B': ['####.', '#...#', '#...#', '####.', '#...#', '#...#', '####.'],
    'K': ['#...#', '#..#.', '#.#..', '##...', '#.#..', '#..#.', '#...#'],
    'W': ['#...#', '#...#', '#...#', '#.#.#', '#.#.#', '##.##', '#...#'],
    'L': ['#....', '#....', '#....', '#....', '#....', '#....', '#####'],
    '!': ['#', '#', '#', '#', '#', '.', '#'],
    ' ': ['...', '...', '...', '...', '...', '...', '...'],
}
STONES = [(150, 146, 140), (160, 154, 146), (142, 140, 138), (166, 160, 150), (136, 134, 132)]
OUTLINE = (30, 26, 26)
MORTAR = (74, 70, 68)

STYLE = 'stone'
def set_style(style):
    """'stone': the grey stone of the first version. 'marble': warm cream marble blocks with gold mortar and gold highlights (the summit hall)."""
    global STYLE, STONES, OUTLINE, MORTAR, GAPPX
    STYLE = style
    if style == 'marble':
        STONES = [(238, 230, 210), (246, 238, 220), (230, 222, 202), (242, 234, 214), (226, 216, 196)]
        OUTLINE = (24, 20, 44)
        MORTAR = (150, 108, 44)
        GAPPX = 1

def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)

def stone_block(rng, cracks):
    """One stone block of BLOCK x BLOCK px: the mortar is the last 2 px at the right and the bottom."""
    s = BLOCK - GAPPX
    base = rng.choice(STONES)
    im = Image.new('RGBA', (BLOCK, BLOCK), MORTAR + (255,)); px = im.load()
    for y in range(s):
        for x in range(s):
            k = 1.0
            edge = 2 if BLOCK >= 10 else 1
            if y < edge or x < edge: k = 1.22                                  # the light edge, top and left
            elif y >= s - edge or x >= s - edge: k = 0.72                      # the dark edge, bottom and right
            px[x, y] = shade(base, k) + (255,)
            if STYLE == 'marble':
                if y < edge or x < edge: px[x, y] = (255, 238, 170, 255)       # the gold-white shine of the polished edge
                elif y >= s - edge or x >= s - edge: px[x, y] = shade(base, 0.80) + (255,)
    for _ in range(rng.randint(6, 12) * s * s // 256 + 2):               # speckles
        x, y = rng.randint(1, s - 2), rng.randint(1, s - 2)
        px[x, y] = shade(base, rng.choice((0.82, 1.15))) + (255,)
    if STYLE == 'marble' and rng.random() < 0.35:                        # a vein of the marble: a thin faint diagonal line
        x, y = rng.randint(1, s // 2), rng.randint(1, s - 2)
        for _ in range(rng.randint(min(3, s - 2), max(3, s - 2))):
            if 1 <= x < s - 1 and 1 <= y < s - 1: px[x, y] = (186, 170, 150, 255)
            x += 1; y += rng.choice((-1, 0, 1))
    if rng.random() < cracks:                                            # a crack: a short jagged dark line
        x, y = rng.randint(2, max(2, s - 3)), 1
        for _ in range(rng.randint(max(3, s // 3), max(4, s - 3))):
            px[x, y] = shade(base, 0.45 if STYLE == 'stone' else 0.38) + (255,)
            y = min(s - 2, y + 1); x += rng.choice((-1, 0, 1)); x = max(1, min(s - 2, x))
    if rng.random() < cracks * 0.5:                                      # a chipped corner
        chip = 3 if s >= 10 else 2
        for dy in range(chip):
            for dx in range(chip - dy):
                px[s - 1 - dx, dy] = MORTAR + (255,)
    return im

def word_pixels(word):
    """The pixels (block positions) of a word: a list of (x, y) in blocks, and the width in blocks."""
    pixels = []; x0 = 0
    for ch in word:
        for y, row in enumerate(GLYPHS[ch]):
            for x, c in enumerate(row):
                if c == '#':
                    for sy in range(SCALE):
                        for sx in range(SCALE): pixels.append((x0 + x * SCALE + sx, y * SCALE + sy))
        x0 += len(GLYPHS[ch][0]) * SCALE + GAP_X          # the glyphs are 5 wide, '!' is 1 and the space is 3
    return pixels, x0 - GAP_X

def build(d, preview=None, block=None, pad=None, name='title.png', words=None):
    global BLOCK, PAD
    if block: BLOCK = block
    if pad is not None: PAD = pad
    rng = random.Random(11)
    words = words or [('SUMMIT', 0.05), ('SMASH', 0.28)]     # two lines, with the amount of cracks of each
    infos = [(word_pixels(w), cracks) for w, cracks in words]
    width_blocks = max(w for (_, w), _ in infos)
    W = int(width_blocks * BLOCK) + PAD * 2
    n = len(infos)
    H = int((7 * SCALE * n + LINE_GAP * (n - 1)) * BLOCK) + PAD * 2     # one line or two
    shadow = Image.new('RGBA', (W, H), (0, 0, 0, 0)); body = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    silhouette = Image.new('L', (W, H), 0); sd = ImageDraw.Draw(silhouette)
    for line, ((pixels, wblocks), cracks) in enumerate(infos):
        ox = PAD + int((width_blocks - wblocks) * BLOCK / 2)           # the lines are centred
        oy = PAD + int(line * (7 * SCALE + LINE_GAP) * BLOCK)
        for (x, y) in pixels:
            block = stone_block(rng, cracks)
            body.alpha_composite(block, (ox + x * BLOCK, oy + y * BLOCK))
            sd.rectangle([ox + x * BLOCK, oy + y * BLOCK, ox + x * BLOCK + BLOCK - 1, oy + y * BLOCK + BLOCK - 1], fill=255)
    # the dark outline: the silhouette grown by 3 px (a square structuring element), and the shadow: the outline moved
    def grow(r):
        g = silhouette.copy(); gp = g.load()
        for y in range(H):
            for x in range(W):
                if sp[x, y]: continue
                if any(0 <= x + dx < W and 0 <= y + dy < H and sp[x + dx, y + dy] for dx in range(-r, r + 1) for dy in range(-r, r + 1)): gp[x, y] = 255
        return g
    sp = silhouette.load()
    rim = 2 if STYLE == 'marble' else 0                                   # marble: a gold rim of 2 px around the letters, then the dark outline
    grown = grow(3 + rim)
    gold = grow(rim) if rim else None
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0)); sh.paste((6, 8, 24, 140), (8, 9), grown)
    out.alpha_composite(sh)
    outline = Image.new('RGBA', (W, H), (0, 0, 0, 0)); outline.paste(OUTLINE + (255,), (0, 0), grown)
    out.alpha_composite(outline)
    if gold is not None:
        ring = Image.new('RGBA', (W, H), (0, 0, 0, 0)); ring.paste((226, 176, 60, 255), (0, 0), gold); out.alpha_composite(ring)
    out.alpha_composite(body)
    # the chips of stone that fly off SMASH
    px = out.load(); smash_y0 = PAD + int((7 * SCALE + LINE_GAP) * BLOCK)
    for _ in range(40 if len(infos) > 1 else 0):             # (no chips for a single word)
        cx = rng.randint(PAD - 10, W - PAD + 10); cy = rng.randint(smash_y0 - 14, smash_y0 + 7 * SCALE * BLOCK + 28)
        if sp[min(W - 1, max(0, cx)), min(H - 1, max(0, cy))]: continue
        size = rng.choice((2, 3, 3, 4, 5)); c = rng.choice(STONES)
        for dy in range(size):
            for dx in range(size):
                if 0 <= cx + dx < W and 0 <= cy + dy < H and out.getpixel((cx + dx, cy + dy))[3] == 0:
                    px[cx + dx, cy + dy] = shade(c, 1.0 if dx + dy < size else 0.7) + (255,)
    path = os.path.join(d, 'textures/menu', name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    out.save(path)
    if preview:
        bg = Image.new('RGBA', (W, H), (96, 150, 214, 255) if STYLE == 'stone' else (34, 46, 88, 255)); bg.alpha_composite(out); bg.save(preview)
    return W, H

if __name__ == '__main__':
    print(build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
