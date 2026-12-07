#!/usr/bin/env python3
"""Builds the leader HUDs: the icons of the three leaders (a bald eagle in a star-spangled top hat for Uncle Slam, a bear in an
ushanka for Tsar Medved, a panda for Chairman Panda, a moose in a flag beanie for Marshal Sisu of Finland) and the two HUD entities 'Player HUD' and 'CPU HUD' (a panel with the icon,
the name of the leader and a small caption). They are at the top of the scene, aligned with the castles: the player on the left
and the CPU on the right, mirrored (the icon is at the outer edge). The player HUD is bigger: under the leader it has a row with
the money, the gunpowder and the cannon balls of the player, each with an icon and a number, and a row with the tax rate (the player
gets money from the tax at the start of every turn). The old 'Game HUD' is gone.

  textures/ui/leader_icons.png  the leader icons, 20x20 art px (drawn at 3x = 60 units): a row of 4 frames for every leader (rows: eagle,
                                bear, panda; frames: neutral, blink, two special moves)
  textures/ui/stat_icons.png    4 icons of 16x16 art px in a row (drawn at 2x = 32 units): 0 gunpowder keg, 1 coin, 2 cannon ball,
                                3 tax (a % badge)
  textures/ui/leader_hud.png    the panel of the CPU, 100x24 art px at 3x = 300x72 units
  textures/ui/player_hud.png    the panel of the player, 100x60 art px = 300x180 units

The icon is a sprite MATERIAL animation made of sprite cycles: one material ('Leader Icons', type Sprite) with three texture maps for every
leader, 'Idle' (the neutral frame, loops), 'Blink' and 'Special' (CYCLES: a few frames as rects of the leader_icons.png and the FPS of
the map, they play once). The HUD entities have an icon node for every leader and an idle animation track (TRACKS) that runs the cycles
with 'RunSpriteCycle' triggers: the engine plays the cycle and goes back to the idle map. game.lua only shows the icon node of the leader
(SetActiveTextureMap) and sets the name when the game begins, from the castles that the player and the CPU have. The nodes of the scene are 'PlayerHud' and 'CpuHud'. The numbers of the player HUD (nodes Powder, Money and Balls) are set by game.lua
every time they change.

usage: build_leader_huds.py <baller-dir> <out-json>
"""
import sys, os, json, math
from PIL import Image

SCALE = 3
ICON = 20
LEADER_MAPS = ['Eagle', 'Bear', 'Panda', 'Moose', 'Cat']   # the texture maps of the leader icon material, in the rows of the sheet
PW, PH = 100, 24                         # the panel, art px
HUD_Y = 44.0                             # scene y of the centre of the CPU panel. The player panel hangs from the same top edge
PH_STATS = 20                            # the height of the stats row of the player panel, art px
PH_TAX = 12                              # the height of the tax row
PH_UNREST = 12                           # the height of the unrest row (the meter of the mood of the people)
PH_REP = 12                              # the height of the reputation row
PH_NOTICE = 12                           # the height of the notice row: the line of text for the news of the economy, the last row
PH_PLAYER = PH + PH_STATS + PH_TAX + PH_UNREST + PH_REP + PH_NOTICE   # the height of the player panel, art px: the leader row (24), the stats row, the tax row, the unrest row, the reputation row and the notice row
UNREST_SEGMENTS = 10                     # the segments of the unrest meter. The tile of a segment is 6 x 8 art px (5 x 8 filled, 1 px gap)
SEG_W, SEG_H = 5, 8
SEGMENT_TILES = [(34, 44, 76), (72, 190, 96), (240, 196, 60), (226, 70, 58), (236, 236, 236)]   # empty, calm (green), restless (yellow), angry (red), a neutral filled segment (light grey): the meters of the unrest and the
                                  # reputation use it with a colour from green through yellow to red (game.lua sets the base colour of every segment)
STAT = 16                                # the stat icons, art px

OUT = (38, 26, 22, 255)
def rgba(c): return tuple(c) + (255,)

class Art:
    def __init__(self):
        self.im = Image.new('RGBA', (ICON, ICON), (0, 0, 0, 0)); self.px = self.im.load()
        self.oy = 0                                     # the vertical offset of what is drawn: the head moves, the body doesn't
    def put(self, x, y, c):
        y += self.oy
        if 0 <= x < ICON and 0 <= y < ICON: self.px[x, y] = rgba(c)
    def rect(self, x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1): self.put(x, y, c)
    def ellipse(self, cx, cy, rx, ry, c, shade=None):
        for y in range(-2, ICON + 2):
            for x in range(ICON):
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0:
                    self.put(x, y, shade if shade and (x - cx) / rx + (y - cy) / ry > 0.9 else c)
    def outline(self):
        src = self.im.copy(); sp = src.load()
        for y in range(ICON):
            for x in range(ICON):
                if sp[x, y][3] == 0 and any(0 <= x + dx < ICON and 0 <= y + dy < ICON and sp[x + dx, y + dy][3] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    self.px[x, y] = OUT

# The frames of the icons, 4 for every leader: 0 neutral, 1 blink, 2 and 3 the special moves of the leader (the eagle yaks with
# its beak, the bear wiggles its ear flaps, the panda munches bamboo). The icon is a sprite material animation: see CYCLES.
FRAMES = 4
def frame_spec(frame):
    """(blink, special) of a frame: special is 0, 1 or 2."""
    return {0: (False, 0), 1: (True, 0), 2: (False, 1), 3: (False, 2)}[frame]

# The animation of an icon is made of sprite cycles, a texture map in the leader icon material for each: 'Idle' is the active map that
# loops, 'Blink' and 'Special' are played once by the idle animation track of the HUD (RunSpriteCycle triggers) and then the material
# goes back to the idle map. name: (the frames, the FPS of the map, looping)
CYCLES = {
    'Idle':    ([0], 1.0, True),
    'Blink':   ([1, 1], 10.0, False),
    'Special': ([2, 3, 2, 3, 2], 9.0, False),
}
# The idle animation track of a HUD: the length of the loop in seconds and the times when the cycles are run. The player and the CPU
# have different loops so that the leaders don't blink together.
TRACKS = {
    'PLAYER': (9.6,  [(2.2, 'Blink'), (5.0, 'Blink'), (5.3, 'Blink'), (7.2, 'Blink'), (8.4, 'Special')]),
    'CPU':    (11.4, [(3.1, 'Blink'), (6.6, 'Blink'), (9.0, 'Special'), (10.3, 'Blink')]),
}

def eagle(frame=0):
    blink, special = frame_spec(frame)
    a = Art()
    a.ellipse(10, 19, 8, 5, (112, 72, 42), (84, 52, 30))                  # the body
    a.ellipse(10, 11, 6.2, 6.0, (246, 246, 250), (214, 218, 232))          # the white head
    a.rect(4, 5, 15, 5, (28, 46, 130))                                     # the hat: brim, stripes, band
    for x in range(6, 14):
        for y in range(1, 4): a.put(x, y, (206, 36, 52) if x % 2 == 0 else (250, 250, 250))
    a.rect(6, 4, 13, 4, (28, 46, 130)); a.put(7, 4, (250, 250, 250)); a.put(10, 4, (250, 250, 250)); a.put(12, 4, (250, 250, 250))
    for x, y in ((5, 8), (6, 8), (7, 9), (14, 8), (13, 8), (12, 9)): a.put(x, y, (24, 20, 20))   # the angry brows
    if not blink:
        for x, y in ((6, 10), (7, 10), (12, 10), (13, 10)): a.put(x, y, (24, 20, 20))            # the eyes
    yellow, shade = (250, 200, 50), (214, 156, 24)
    a.rect(8, 11, 11, 11, yellow); a.rect(7, 12, 12, 12, yellow)             # the hooked beak: the upper part
    for g in range(special):                                                 # the mouth, open for the special moves
        a.rect(8, 13 + g, 11, 13 + g, (120, 34, 34))
    y = 13 + special
    a.rect(8, y, 11, y, yellow); a.rect(8, y + 1, 11, y + 1, shade); a.rect(9, y + 2, 10, y + 2, shade)   # the lower part
    a.outline()
    return a.im

def bear(frame=0):
    blink, special = frame_spec(frame)
    a = Art()
    a.ellipse(10, 19, 8, 5, (122, 80, 48), (92, 58, 34))                  # the body
    fur = (150, 100, 62)
    a.ellipse(10, 11, 7.0, 6.6, fur, (120, 76, 46))                        # the head
    a.rect(3, 4, 16, 6, (96, 96, 106)); a.rect(5, 2, 14, 3, (108, 108, 118))   # the ushanka: the fur
    left_up = 2 if special == 1 else 0                                       # the ear flaps, one of them is up in the special moves
    right_up = 2 if special == 2 else 0
    a.rect(3, 7 - left_up, 4, 11 - left_up, (80, 80, 90)); a.rect(15, 7 - right_up, 16, 11 - right_up, (80, 80, 90))
    a.rect(9, 3, 10, 5, (208, 32, 40)); a.put(9, 3, (250, 210, 60))            # the red star plate
    a.ellipse(10, 14, 3.6, 2.6, (206, 164, 122))                            # the muzzle
    a.rect(9, 13, 10, 13, (24, 20, 20))                                     # the nose
    for x, y in ((6, 8), (7, 8), (13, 8), (12, 8)): a.put(x, y, (40, 30, 28))   # the brows
    if not blink:
        for x, y in ((7, 10), (12, 10)): a.put(x, y, (24, 20, 20))           # the eyes
    a.outline()
    return a.im

def panda(frame=0):
    blink, special = frame_spec(frame)
    a = Art()
    a.ellipse(10, 19, 8, 5, (36, 36, 42), (22, 22, 28))                    # the black shoulders
    a.ellipse(4.5, 5, 2.8, 2.8, (30, 30, 36)); a.ellipse(15.5, 5, 2.8, 2.8, (30, 30, 36))   # the ears
    a.ellipse(10, 11, 7.0, 6.6, (248, 248, 250), (216, 218, 226))          # the white head
    a.ellipse(6.5, 10.5, 2.3, 2.8, (30, 30, 36)); a.ellipse(13.5, 10.5, 2.3, 2.8, (30, 30, 36))   # the eye patches
    if not blink:
        a.put(6, 10, (250, 250, 250)); a.put(13, 10, (250, 250, 250))       # the eyes
    a.rect(9, 13, 10, 13, (24, 22, 24))                                      # the nose
    if special == 0:
        a.put(9, 15, (60, 50, 50)); a.put(10, 15, (60, 50, 50))            # the mouth
    else:                                                                    # munching bamboo: the mouth is open in one frame
        a.rect(9, 15, 10, 15 + (1 if special == 1 else 0), (60, 30, 36))
        tip = 11 + (1 if special == 2 else 0)
        for k in range(7):                                                   # the bamboo stick with joints
            x, y = 10 + k, 15 - (k * (15 - tip)) // 6
            a.put(x, y, (96, 168, 76) if k % 3 else (58, 110, 48)); a.put(x, y + 1, (74, 134, 60))
    a.outline()
    return a.im

def moose(frame=0):
    """Marshal Sisu, the moose of Finland: palmate antlers, a long muzzle and a beanie in the colours of the Finnish flag."""
    blink, special = frame_spec(frame)
    a = Art()
    fur, fur_d, muzzle = (112, 80, 52), (84, 58, 38), (160, 122, 90)
    antler, antler_d = (218, 190, 134), (170, 140, 92)
    a.ellipse(10, 20, 8, 4, fur_d, (64, 44, 30))                          # the shoulders
    for mirror in (False, True):                                          # the palmate antlers behind the head
        def px(x): return 19 - x if mirror else x
        for y, (x0, x1) in enumerate([(0, 3), (0, 4), (1, 5), (1, 5), (2, 6), (3, 6), (4, 6)], start=1):
            for x in range(x0, x1 + 1):
                a.put(px(x), y, antler if (x + y) % 3 else antler_d)
        for x, y in ((0, 0), (2, 0), (4, 1)): a.put(px(x), y, antler_d)    # the tines
    ear_dn = 2 if special == 1 else 0                                       # the ears, one of them flaps down in the special moves (up they would
    ear_dn_r = 2 if special == 2 else 0                                     # sink into the antlers and look like a missing frame)
    a.ellipse(3.5, 10 + ear_dn, 2.4, 1.5, fur); a.ellipse(16.5, 10 + ear_dn_r, 2.4, 1.5, fur)
    a.ellipse(10, 11.5, 5.2, 6.2, fur, fur_d)                              # the head
    a.ellipse(10, 16, 4.0, 3.4, muzzle)                                    # the long muzzle
    a.put(8, 16, (40, 28, 24)); a.put(11, 16, (40, 28, 24))                # the nostrils
    a.rect(9, 19, 10, 19, fur_d)                                           # the dewlap under the chin
    if not blink:
        for x in (7, 12): a.put(x, 11, (24, 20, 20)); a.put(x, 12, (24, 20, 20))     # the eyes: two pixels tall
    else:
        for x in (6, 7, 12, 13): a.put(x, 12, (40, 28, 24))                           # blink: the lids shut, a dark line as wide as the eye is tall
    for x, y in ((6, 9), (7, 9), (12, 9), (13, 9)): a.put(x, y, fur_d)     # the brows
    a.ellipse(10, 6.5, 5.4, 3.6, (246, 246, 240), (220, 222, 226))         # the beanie: white with the blue cross
    a.rect(5, 6, 15, 7, (0, 53, 128)); a.rect(9, 3, 10, 9, (0, 53, 128))
    a.ellipse(10, 2.5, 1.4, 1.2, (0, 53, 128))                             # the pompom
    a.outline()
    return a.im

def cat(frame=0):
    """Shah Saffron, the Persian cat of Iran: a fluffy cream head with a flat face, big eyes and a small gold crown with a red gem. The special moves flick an ear and meow."""
    blink, special = frame_spec(frame)
    a = Art()
    fur, fur_d, fur_l = (242, 228, 202), (206, 184, 150), (252, 246, 232)
    gold, gold_d, gem = (244, 192, 48), (200, 140, 24), (214, 36, 52)
    saffron = (232, 124, 26)
    a.ellipse(10, 20, 9, 4.5, fur_d, (170, 146, 112))                       # the fluffy shoulders
    a.ellipse(10, 17.5, 7.6, 3.6, fur, fur_d)                               # the ruff around the neck
    flick_l = 1 if special == 1 else 0                                      # the ears, one of them flicks in the special moves
    flick_r = 1 if special == 2 else 0
    for mirror, flick in ((False, flick_l), (True, flick_r)):               # the pointed ears with a pink inside
        def px(x): return 19 - x if mirror else x
        for y, (x0, x1) in enumerate([(3, 4), (3, 5), (3, 6), (3, 6), (4, 7)], start=3 + flick):
            for x in range(x0, x1 + 1): a.put(px(x), y, fur if x > x0 else fur_d)
        a.put(px(4), 5 + flick, (236, 150, 160)); a.put(px(4), 6 + flick, (236, 150, 160))
    a.ellipse(10, 11.5, 7.2, 6.4, fur, fur_d)                              # the broad head
    a.ellipse(4.0, 14.5, 2.4, 2.0, fur_l); a.ellipse(16.0, 14.5, 2.4, 2.0, fur_l)   # the fluffy cheeks
    red, red_d, red_l = (206, 34, 46), (148, 20, 36), (236, 70, 72)
    a.rect(6, 1, 13, 1, red_l)                                              # the fez: a flat top...
    a.rect(5, 2, 14, 5, red)                                                # ...a red cone cap, a bit wider at the top
    a.rect(13, 2, 14, 5, red_d); a.rect(5, 2, 5, 5, red_d)
    a.rect(6, 5, 13, 5, red_d)
    a.rect(6, 6, 13, 6, saffron)                                            # a saffron coloured band under it
    a.put(14, 1, gold); a.put(15, 2, gold); a.put(15, 3, gold); a.put(15, 4, gold); a.rect(15, 5, 16, 8, gold)    # the gold tassel hangs from the top
    eye, pupil = (74, 158, 214), (20, 28, 44)
    for x0 in (5, 11):                                                      # the big round eyes
        if not blink:
            a.rect(x0, 8, x0 + 3, 11, eye); a.rect(x0 + 1, 9, x0 + 2, 11, pupil); a.put(x0 + 1, 9, (250, 250, 250))
        else:
            a.rect(x0, 10, x0 + 3, 10, (60, 44, 34))                        # blink: a dark line
    for x, y in ((5, 7), (6, 7), (13, 7), (14, 7)): a.put(x, y, fur_d)      # the brows (a little stern)
    a.rect(9, 13, 10, 13, (232, 120, 134))                                 # the small flat nose
    if special == 0:
        a.put(8, 14, (110, 70, 70)); a.put(9, 15, (110, 70, 70)); a.put(10, 15, (110, 70, 70)); a.put(11, 14, (110, 70, 70))   # the smug smile
    else:                                                                   # the meow: the mouth is open
        a.rect(9, 14, 10, 15, (120, 34, 44)); a.put(9, 16 if special == 2 else 15, (236, 150, 160))
    a.outline()
    return a.im

def keg():
    a = Art()
    # barrel body, wider in the middle, two metal hoops, the powder on top with a spark
    for y in range(3, 13):
        half = 4 if y in (3, 12) else 5
        a.rect(7 - half, y, 6 + half, y, (150, 96, 52))
    a.rect(2, 4, 11, 4, (170, 172, 182)); a.rect(2, 10, 11, 10, (170, 172, 182))
    a.rect(2, 7, 3, 8, (118, 74, 40)); a.rect(10, 7, 11, 8, (96, 60, 32))
    a.rect(3, 2, 10, 3, (52, 52, 58)); a.rect(5, 1, 8, 1, (52, 52, 58))
    a.put(9, 0, (255, 160, 40)); a.put(10, 0, (255, 230, 90)); a.put(8, 1, (255, 120, 30))
    a.outline()
    return a.im

COIN_S = ['.XXX.', 'X....', 'XXXX.', '....X', '.XXX.']   # a tiny $ sign (with the bars drawn separately)
def coin():
    a = Art()
    a.ellipse(6.5, 6.5, 6.0, 6.0, (255, 208, 64), (214, 150, 26))
    a.ellipse(6.5, 6.5, 4.2, 4.2, (240, 178, 40))
    for y, row in enumerate(['.XXXX', 'X....', '.XXX.', '....X', 'XXXX.']):     # the $ sign
        for x, ch in enumerate(row):
            if ch == 'X': a.put(4 + x, 4 + y, (150, 96, 12))
    a.rect(6, 3, 6, 9, (150, 96, 12))
    a.put(3, 3, (255, 244, 170)); a.put(4, 2, (255, 244, 170))
    a.outline()
    return a.im

def ball():
    a = Art()
    a.ellipse(6.5, 6.8, 6.0, 6.0, (60, 62, 72), (30, 30, 38))
    a.rect(3, 3, 5, 4, (128, 132, 150)); a.put(3, 5, (110, 114, 130)); a.put(6, 3, (110, 114, 130))
    a.outline()
    return a.im

def tax():
    """A small chunky gold % sign with a dark outline, on a transparent background, in the middle of the 16x16 tile."""
    a = Art()
    gold, shade = (255, 214, 64), (214, 158, 30)
    ox, oy = 3, 3                                                      # the sign is 10x10, centred in the tile
    ring = ['XXX', 'X.X', 'XXX']
    for rx, ry in ((0, 0), (7, 7)):                                    # the two rings
        for y, row in enumerate(ring):
            for x, ch in enumerate(row):
                if ch == 'X': a.put(ox + rx + x, oy + ry + y, gold)
    for k in range(10):                                                # the slash, two pixels thick
        a.put(ox + 9 - k, oy + k, gold); a.put(ox + 8 - k, oy + k, shade)
    a.outline()
    return a.im

def make_stat_icons(path):
    sheet = Image.new('RGBA', (STAT * 4, STAT), (0, 0, 0, 0))
    for i, im in enumerate((keg(), coin(), ball(), tax())): sheet.paste(im.crop((0, 0, STAT, STAT)), (i * STAT, 0))
    sheet.save(path)

def make_unrest_tiles(path):
    """The segments of the unrest meter: tile 0 is an empty segment (dark), 1 green, 2 yellow, 3 red. Each is 5 x 8 with a lighter top
    row and a darker bottom row, a 1 px gap on the right."""
    sheet = Image.new('RGBA', (SEG_W * len(SEGMENT_TILES), SEG_H), (0, 0, 0, 0)); px = sheet.load()
    for i, c in enumerate(SEGMENT_TILES):
        for y in range(SEG_H):
            for x in range(SEG_W - 1):
                k = 1.0
                if i > 0: k = 1.25 if y < 2 else (0.7 if y >= SEG_H - 2 else 1.0)
                px[i * SEG_W + x, y] = tuple(min(255, int(v * k)) for v in c) + (255,)
    sheet.save(path)

def make_icons(path):
    """The sheet: a row of FRAMES frames for every leader."""
    sheet = Image.new('RGBA', (ICON * FRAMES, ICON * len(LEADER_MAPS)), (0, 0, 0, 0))
    for row, draw in enumerate((eagle, bear, panda, moose, cat)):
        for f in range(FRAMES): sheet.paste(draw(f), (f * ICON, row * ICON))
    sheet.save(path)

def make_panel(path, ph=PH, dividers=(), alpha=236, bottom_line=True):
    im = Image.new('RGBA', (PW, ph), (0, 0, 0, 0)); px = im.load()
    fill = (14, 20, 44, alpha)
    for y in range(ph):
        for x in range(PW): px[x, y] = fill
    for x, y in ((0, 0), (PW - 1, 0), (0, ph - 1), (PW - 1, ph - 1)): px[x, y] = (0, 0, 0, 0)
    if bottom_line:
        for x in range(2, PW - 2): px[x, ph - 1] = (255, 214, 64, 255)       # a thin gold line at the bottom
    for y in dividers:                                                 # and dark lines between the rows
        for x in range(3, PW - 3): px[x, y] = (80, 96, 146, 255)
    im.save(path)

def text_node(cid, name, pos, size, font, font_size, align, colour, text, raster=False):
    return {
        'class': cid, 'flags': {'LockedInEditor': False, 'VisibleInEditor': True}, 'name': name,
        'position': {'x': pos[0], 'y': pos[1]}, 'rotation': 0.0, 'scale': {'x': 1.0, 'y': 1.0},
        'size': {'x': float(size[0]), 'y': float(size[1])}, 'tag': '',
        'text_item': {
            'coordinate_space': 'Scene',
            'flags': {'BlinkText': False, 'DepthTest': False, 'EnableFog': False, 'EnableLight': False,
                      'PP_EnableBloom': False, 'StaticContent': False, 'UnderlineText': False, 'VisibleInGame': True},
            'font_name': 'app://fonts/' + font, 'font_size': font_size,
            'horizontal_align': align, 'layer': 3, 'line_height': 1.25 if raster else 1.0,
            # raster: the text is drawn into a buffer of the size of the box (no stretching of the text to the box)
            'raster_height': int(size[1]) if raster else 0, 'raster_width': int(size[0]) if raster else 0,
            'render_rotation': {'x': 0.0, 'y': 0.0, 'z': 0.0}, 'render_translation': {'x': 0.0, 'y': 0.0, 'z': 0.0},
            'text': text, 'text_color': colour, 'vertical_align': 'Center'}}

def main(d, out):
    os.makedirs(os.path.join(d, 'textures/ui'), exist_ok=True)
    make_icons(os.path.join(d, 'textures/ui/leader_icons.png'))
    make_panel(os.path.join(d, 'textures/ui/leader_hud.png'), alpha=214, bottom_line=False)   # like the player panel
    make_panel(os.path.join(d, 'textures/ui/player_hud.png'), PH_PLAYER, (PH, PH + PH_STATS, PH + PH_STATS + PH_TAX, PH + PH_STATS + PH_TAX + PH_UNREST, PH + PH_STATS + PH_TAX + PH_UNREST + PH_REP),
               alpha=214, bottom_line=False)   # the player panel is a little transparent like the cannon panel and has no gold line at the bottom
    make_stat_icons(os.path.join(d, 'textures/ui/stat_icons.png'))
    make_unrest_tiles(os.path.join(d, 'textures/ui/unrest_tiles.png'))
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    cannon = [e for e in content['entities'] if e['resource_name'] == 'Left Cannon'][0]
    hud = [e for e in content['entities'] if e['resource_name'] in ('Game HUD', 'Powder HUD', 'Player HUD', 'CPU HUD')][0]
    flat_mat = [m for m in content['materials'] if m['resource_name'] == 'Cannon Base'][0]
    tile_mat = [m for m in content['materials'] if m['id'] == 'SSTerrainTiles'][0]
    scene = cp([s for s in content['scenes'] if s['resource_name'] == 'Game Scene'][0])

    def material(base, mid, title, fname):
        m = cp(base)
        m.update({'id': mid, 'resource_id': mid, 'name': title, 'resource_name': title})
        t = m['texture_maps'][0]; t['id'] = mid + 'Map'; m['active_texture_map'] = t['id']
        t['textures'][0].update({'id': mid + 'Tex', 'name': fname[:-4], 'file': 'ws://textures/ui/' + fname})
        return m
    panel_mat = material(flat_mat, 'SSLeaderHudMat', 'Leader HUD Panel', 'leader_hud.png')
    player_mat = material(flat_mat, 'SSPlayerHudMat', 'Player HUD Panel', 'player_hud.png')
    # the leader icons: a sprite material with three texture maps (sprite cycles) for every leader. The maps use the same texture,
    # every frame is a region (rect) of it. The frames are not blended, the pixels stay crisp.
    icon_mat = cp(flat_mat)
    icon_mat.update({'id': 'SSLeaderIconsMat', 'resource_id': 'SSLeaderIconsMat', 'name': 'Leader Icons', 'resource_name': 'Leader Icons', 'type': 'Sprite'})
    icon_mat['flags']['BlendFrames'] = False
    icon_mat['uniforms'] = [{'name': 'kBaseColor', 'value': {'a': 1.0, 'b': 1.0, 'g': 1.0, 'r': 1.0}}]
    tex_tpl = cp(flat_mat['texture_maps'][0]['textures'][0])
    maps = []
    for row, leader in enumerate(LEADER_MAPS):
        for cycle, (frames, fps, looping) in CYCLES.items():
            textures = []
            for i, frame in enumerate(frames):
                t = cp(tex_tpl)
                t.update({'id': 'SSLdrTex' + leader + cycle + str(i), 'name': 'leader_icons', 'file': 'ws://textures/ui/leader_icons.png',
                          'rect': {'x': frame / float(FRAMES), 'y': row / float(len(LEADER_MAPS)), 'w': 1.0 / FRAMES, 'h': 1.0 / len(LEADER_MAPS)}})
                textures.append(t)
            maps.append({'fps': fps, 'id': 'SSLdrMap' + leader + cycle, 'looping': looping, 'name': leader + cycle, 'rect_name0': '', 'rect_name1': '',
                         'sampler_name0': '', 'sampler_name1': '', 'textures': textures, 'type': 'Sprite'})
    icon_mat['texture_maps'] = maps
    icon_mat['active_texture_map'] = 'SSLdrMap' + LEADER_MAPS[0] + 'Idle'
    stat_mat = material(tile_mat, 'SSStatIconsMat', 'Stat Icons', 'stat_icons.png')
    for u in stat_mat['uniforms']:
        if u['name'] == 'kTileSize': u['value'] = {'x': float(STAT), 'y': float(STAT)}

    unrest_mat = material(tile_mat, 'SSUnrestTilesMat', 'Unrest Tiles', 'unrest_tiles.png')
    for u in unrest_mat['uniforms']:
        if u['name'] == 'kTileSize': u['value'] = {'x': float(SEG_W), 'y': float(SEG_H)}

    gold  = {'a': 1.0, 'b': 0.25, 'g': 0.84, 'r': 1.0}
    light = {'a': 1.0, 'b': 0.92, 'g': 0.84, 'r': 0.80}
    def sprite(cid, name, pos, size, mat_id, layer):
        n = cp([n for n in cannon['nodes'] if n['name'] == 'base'][0])
        n.update({'class': cid, 'name': name, 'position': {'x': pos[0], 'y': pos[1]}, 'size': {'x': float(size[0]), 'y': float(size[1])}})
        n['drawable_item']['material'] = mat_id; n['drawable_item']['layer'] = layer
        return n
    entities = []
    white = {'a': 1.0, 'b': 0.84, 'g': 0.93, 'r': 0.97}      # cream
    top = 8.0                                                    # the top edge of the panels in the scene
    # mirrored: the player has the icon on the left, the CPU on the right. text x is the centre of the text node
    for eid, title, caption, side, node_name in (('SSPlayerHud', 'Player HUD', 'PLAYER', -1, 'PlayerHud'), ('SSCpuHud', 'CPU HUD', 'CPU', 1, 'CpuHud')):
        ent = cp(hud)
        tag = caption[:3]
        root = ent['nodes'][0]; root['class'] = 'LdrRoot' + tag + '01'
        ph = PH_PLAYER if side < 0 else PH                       # the height of the panel, art px
        panel_h = ph * SCALE
        row_y = -panel_h / 2.0 + PH * SCALE / 2.0                 # the centre of the leader row (the top 24 px)
        # the icon is at the outer edge, the text is between the icon and the other edge
        icon_x = (PW / 2.0 - 3 - ICON / 2.0) * SCALE * (1 if side > 0 else -1)
        bg = sprite('LdrBg' + tag + '001', 'Background', (0.0, 0.0), (PW * SCALE, panel_h), 'SSPlayerHudMat' if side < 0 else 'SSLeaderHudMat', 0)
        # an icon node for every leader, they are all in the same place and the game script shows the one of the leader. The
        # active texture map of a node is the idle cycle of its leader.
        icons = []
        for k, leader in enumerate(LEADER_MAPS):
            icon = sprite('LdrIc' + tag + str(k) + '001', 'Icon' + leader, (icon_x, row_y), (ICON * SCALE, ICON * SCALE), 'SSLeaderIconsMat', 1)
            icon['drawable_item']['material_params'] = [{'name': 'active_texture_map', 'value': 'SSLdrMap' + leader + 'Idle'}]
            if k > 0:
                icon['drawable_item']['flags']['VisibleInGame'] = False
            icons.append(icon)
        text_w = (PW - ICON - 10) * SCALE
        gap = 3 * SCALE
        text_x = icon_x + (ICON * SCALE / 2.0 + gap + text_w / 2.0) * (1 if side < 0 else -1)
        align = 'Left' if side < 0 else 'Right'
        # the name of the leader is in the pixel font of the news banner (16 = 2x its native size). The box is as wide as the space
        # between the icon and the edge of the panel, the text is aligned to the edge
        name_w = (PW * SCALE) - ICON * SCALE - 9.0 - gap - 9.0
        name_x = icon_x + (ICON * SCALE / 2.0 + gap + name_w / 2.0) * (1 if side < 0 else -1)
        name = text_node('LdrName' + tag + '01', 'Name', (name_x, row_y - 8.0), (name_w, 26.0), 'AtariFontFullVersion.ttf', 16, align, gold, 'LEADER', True)
        sub = text_node('LdrSub' + tag + '001', 'Caption', (text_x, row_y + 16.0), (text_w, 20.0), 'orbitron-medium.otf', 12, align, light, caption)
        nodes = [root, bg] + icons + [name, sub]
        if side < 0:
            # the stats row of the player: the money, the gunpowder and the cannon balls, an icon and a number in each third
            stats_y = -panel_h / 2.0 + (PH + PH_STATS / 2.0) * SCALE
            for i, (node, tile, initial) in enumerate((('Money', 1, '500'), ('Powder', 0, '100'), ('Balls', 2, '25'))):
                cx = (i - 1) * PW * SCALE / 3.0
                si = sprite('LdrSIc' + str(i) + 'P0001', node + 'Icon', (cx - 30.0, stats_y), (STAT * 2, STAT * 2), 'SSStatIconsMat', 1)
                si['drawable_item']['material_params'] = [{'name': 'kTileIndex', 'value': float(tile)}]
                tn = text_node('LdrSTx' + str(i) + 'P0001', node, (cx + 18.0, stats_y), (56.0, 30.0), 'orbitron-medium.otf', 20, 'Left', white, initial)
                nodes += [si, tn]
            # the tax row: the caption and the tax rate, right aligned (no icon)
            tax_y = -panel_h / 2.0 + (PH + PH_STATS + PH_TAX / 2.0) * SCALE
            tc = text_node('LdrTaxCap0001', 'TaxCaption', (-PW * SCALE / 2.0 + 9.0 + 60.0, tax_y), (120.0, 24.0), 'orbitron-medium.otf', 12, 'Left', light, 'TAX RATE')
            # the tax rate has a meter like the unrest and the reputation: the percentage before the segments (TaxPct) and the ten segments (Tax0 .. Tax9)
            tax_seg0 = PW * SCALE / 2.0 - 9.0 - UNREST_SEGMENTS * SEG_W * SCALE + SEG_W * SCALE / 2.0
            tax_pct_x = PW * SCALE / 2.0 - 9.0 - UNREST_SEGMENTS * SEG_W * SCALE - 8.0 - 26.0
            tv = text_node('LdrTaxVal0001', 'TaxPct', (tax_pct_x, tax_y), (52.0, 24.0), 'orbitron-black.otf', 12, 'Right', light, '20%')
            nodes += [tc, tv]
            for i in range(UNREST_SEGMENTS):
                sg = sprite('LdrTaxSg' + str(i) + '0001', 'Tax' + str(i), (tax_seg0 + i * SEG_W * SCALE, tax_y), (SEG_W * SCALE, SEG_H * SCALE), 'SSUnrestTilesMat', 1)
                sg['drawable_item']['material_params'] = [{'name': 'kTileIndex', 'value': 0.0}]
                nodes.append(sg)
            # the unrest row: the caption and the meter, a row of segments. The game script sets the tile of each segment (empty,
            # green, yellow or red) with SetUniform('kTileIndex', n)
            un_y = -panel_h / 2.0 + (PH + PH_STATS + PH_TAX + PH_UNREST / 2.0) * SCALE
            uc = text_node('LdrUnrCap0001', 'UnrestCaption', (-PW * SCALE / 2.0 + 9.0 + 60.0, un_y), (120.0, 24.0), 'orbitron-medium.otf', 12, 'Left', light, 'UNREST')
            nodes.append(uc)
            # the percentage of the meter, right aligned just before the segments (game.lua sets the text and the colour)
            pct_x = PW * SCALE / 2.0 - 9.0 - UNREST_SEGMENTS * SEG_W * SCALE - 8.0 - 26.0     # 8 units before the left edge of the segments
            nodes.append(text_node('LdrUnrPct0001', 'UnrestPct', (pct_x, un_y), (52.0, 24.0), 'orbitron-black.otf', 12, 'Right', light, '0%'))
            seg_x0 = PW * SCALE / 2.0 - 9.0 - UNREST_SEGMENTS * SEG_W * SCALE + SEG_W * SCALE / 2.0
            for i in range(UNREST_SEGMENTS):
                sg = sprite('LdrUnrSg' + str(i) + '0001', 'Unrest' + str(i), (seg_x0 + i * SEG_W * SCALE, un_y), (SEG_W * SCALE, SEG_H * SCALE), 'SSUnrestTilesMat', 1)
                sg['drawable_item']['material_params'] = [{'name': 'kTileIndex', 'value': 0.0}]
                nodes.append(sg)
            # the reputation row: the same, blue segments (tile 4)
            rp_y = -panel_h / 2.0 + (PH + PH_STATS + PH_TAX + PH_UNREST + PH_REP / 2.0) * SCALE
            rc = text_node('LdrRepCap0001', 'ReputationCaption', (-PW * SCALE / 2.0 + 9.0 + 60.0, rp_y), (120.0, 24.0), 'orbitron-medium.otf', 12, 'Left', light, 'REPUTATION')
            nodes.append(rc)
            nodes.append(text_node('LdrRepPct0001', 'ReputationPct', (pct_x, rp_y), (52.0, 24.0), 'orbitron-black.otf', 12, 'Right', light, '0%'))
            for i in range(UNREST_SEGMENTS):
                sg = sprite('LdrRepSg' + str(i) + '0001', 'Reputation' + str(i), (seg_x0 + i * SEG_W * SCALE, rp_y), (SEG_W * SCALE, SEG_H * SCALE), 'SSUnrestTilesMat', 1)
                sg['drawable_item']['material_params'] = [{'name': 'kTileIndex', 'value': 0.0}]
                nodes.append(sg)
            # the last row: a line of text (12 pt, at most about 34 characters) for the news of the economy: the income, strikes, revolts, purchases (the income, strikes, revolts), empty most of the time
            ntc_y = -panel_h / 2.0 + (PH + PH_STATS + PH_TAX + PH_UNREST + PH_REP + PH_NOTICE / 2.0) * SCALE
            notice = text_node('LdrNotice0001', 'Notice', (0.0, ntc_y), (PW * SCALE - 12.0, 24.0), 'orbitron-black.otf', 12, 'Center', gold, '')
            nodes.append(notice)
        # the idle animation: it runs the blink and the special cycle of the icon node of every leader at the times of TRACKS
        length, events = TRACKS[caption]
        triggers = []
        for (when, cycle) in events:
            for k, leader in enumerate(LEADER_MAPS):
                triggers.append({'trigger-flags': {'Enabled': True}, 'trigger-id': 'LdrTrg' + tag + str(len(triggers)).zfill(3),
                                 'trigger-name': leader + cycle, 'trigger-target-node-id': icons[k]['class'],
                                 'trigger-time': when / length, 'trigger-timeline-id': 'LdrTl' + tag + str(k),
                                 'trigger-type': 'RunSpriteCycle',
                                 'trigger-parameters': [{'trigger-param-name': 'sprite-cycle-id', 'trigger-param-value': 'SSLdrMap' + leader + cycle},
                                                        {'trigger-param-name': 'sprite-cycle-delay', 'trigger-param-value': 0.0}]})
        track = {'id': 'LdrIdle' + tag, 'name': 'Idle', 'duration': length, 'delay': 0.0, 'looping': True, 'triggers': triggers, 'animators': []}
        ent['tracks'] = [track]
        ent['idle_track'] = track['id']
        ent.update({'id': eid, 'resource_id': eid, 'name': title, 'resource_name': title, 'nodes': nodes})
        ent['render_tree'] = {'children': [{'children': [{'node': {'id': n['class']}} for n in nodes[1:]], 'node': {'id': root['class']}}], 'node': None}
        entities.append(ent)
        # the scene node: aligned with the castle, the left edge of the player HUD with the left edge of the foundation of the
        # left castle (16) and the right edge of the CPU HUD with the right edge of the right castle foundation (1008). The
        # panels hang from the same top edge.
        x = 16.0 + PW * SCALE / 2.0 if side < 0 else 1008.0 - PW * SCALE / 2.0
        scene['nodes'] = [n for n in scene['nodes'] if n['name'] != node_name]
        scene['render_tree']['children'] = [c for c in scene['render_tree']['children'] if c['node']['id'] != 'LdrNode' + tag + '01']
        tpl = cp([n for n in scene['nodes'] if n['entity'] in ('SSGameHud', 'SSPowderHud', 'SSCannonPanel')][0])
        tpl.update({'entity': eid, 'id': 'LdrNode' + tag + '01', 'name': node_name, 'render_layer': 2, 'position': {'x': x, 'y': top + panel_h / 2.0}})
        scene['nodes'].append(tpl)
        scene['render_tree']['children'].append({'node': {'id': tpl['id']}})
    # the old gunpowder HUD is not used any more: its numbers are in the player HUD
    old = {n['id'] for n in scene['nodes'] if n['entity'] in ('SSGameHud', 'SSPowderHud')}
    scene['nodes'] = [n for n in scene['nodes'] if n['id'] not in old]
    scene['render_tree']['children'] = [c for c in scene['render_tree']['children'] if c['node']['id'] not in old]
    json.dump({'materials': [panel_mat, player_mat, icon_mat, stat_mat, unrest_mat], 'entities': entities, 'scenes': [scene]}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
