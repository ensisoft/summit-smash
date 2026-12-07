#!/usr/bin/env python3
"""Generates the landmark castles of Summit Smash:
  White House, St. Basil's Cathedral, Temple of Heaven, Turku Castle, Persepolis.

Each castle is painted as one 192x144 'art pixel' picture (1 art pixel == 1 scene unit,
12 x 9 tiles of 16 units), then upscaled 2x (32px tiles in the sheet), sliced into tiles and
de-duplicated into a tilesheet. Also writes the Material and Entity import JSON files.

Damage: the tile sheet has one block of tiles per damage level: level 0 (intact), 1 (cracked and scorched), 2 (crumbling,
chipped edges and cracks). Every block has the same number of tiles, STRIDE (the unique tile count rounded up to whole rows of
COLS), so the tile index of damage level L of the tile with index I is I + L * STRIDE. Level 3 is destroyed, the tile is hidden.
The tag of a tile node: '<index>;<stride>;<mask level 0>;<mask level 1>;<mask level 2>;<r>,<g>,<b>' (the collision masks and
the average colour of the tile, the hit effects use it for the colour of the dust and debris).

usage: gen_landmark_castles.py <baller-dir> <out-dir-for-json> [castle key...]
With the keys (WhiteHouse, StBasils, TempleHeaven, Turku, Persepolis) only those castles are generated. The nodes of an existing castle
entity of the project ('Castle', or else the White House) are the template of the entities.
"""
import sys, os, json, math, random, zlib
from PIL import Image

W, H, T = 192, 144, 16
COLS = 16  # tiles per row in the generated sheets

def rgb(r, g, b): return (r, g, b, 255)
def shade(c, f): return (max(0, min(255, int(c[0]*f))), max(0, min(255, int(c[1]*f))), max(0, min(255, int(c[2]*f))), 255)

class Canvas:
    def __init__(self):
        self.im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        self.px = self.im.load()
    def set(self, x, y, c):
        if 0 <= x < W and 0 <= y < H: self.px[x, y] = c
    def rect(self, x0, y0, x1, y1, c):  # [x0,x1) [y0,y1)
        for y in range(y0, y1):
            for x in range(x0, x1): self.set(x, y, c)
    def hline(self, x0, x1, y, c): self.rect(x0, y, x1, y+1, c)
    def vline(self, x, y0, y1, c): self.rect(x, y0, x+1, y1, c)
    def get(self, x, y): return self.px[x, y] if 0 <= x < W and 0 <= y < H else (0, 0, 0, 0)

def hrand(*a):  # deterministic small hash -> 0..1, periodic when fed periodic args
    return (hash(a) & 0xffff) / 65535.0
def stable_hash(*a):
    h = 2166136261
    for v in a: h = ((h ^ (int(v) & 0xffffffff)) * 16777619) & 0xffffffff
    return (h >> 8 & 0xffff) / 65535.0

# All three castles have the same king slot: 32 wide, 36 tall, arched top.
SLOT_W, SLOT_H = 32, 36

def alcove(cv, x0, x1, top, floor, round_top, inner, frame, floor_c, voussoirs=None):
    """The empty spot for the king: a dark interior behind the front of the building.
    round_top makes an arched opening. The king entity is drawn in front of the castle."""
    cx = (x0 + x1) / 2.0
    r = (x1 - x0) / 2.0
    for y in range(top, floor):
        for x in range(x0, x1):
            if round_top and y < top + r:
                dy = (top + r) - y - 0.5
                if (x + 0.5 - cx) ** 2 + dy ** 2 > r * r: continue
            t = (y - top) / max(1, floor - top)
            c = shade(inner, 1.25 - 0.55 * t)                 # lighter at the top, darker at the floor
            if (x - x0) % 8 == 0: c = shade(c, 0.88)          # faint wall panel seams
            cv.set(x, y, c)
    # frame (outline of the opening)
    for y in range(top, floor):
        for x in range(x0 - 2, x1 + 2):
            inside = cv.get(x, y)
    if round_top and voussoirs:
        stone, joint = voussoirs      # a stone arch: ring of wedge shaped blocks with a keystone
        joint = shade(stone, 0.68)
        outline = shade(stone, 0.60)
        T = 3                          # ring thickness
        for y in range(int(top - T - 1), floor):
            for x in range(x0 - T - 1, x1 + T + 1):
                px, py = x + 0.5 - cx, y + 0.5 - (top + r)
                if py < 0:
                    d = math.hypot(px, py)
                    if not (r < d <= r + T): continue
                    ang = math.degrees(math.atan2(-py, px))          # 0..180
                    on_joint = abs(((ang + 7.5) % 15) - 7.5 + 0.0) < 0.9 * 15 / (math.pi * d / 12)
                    key = 80 <= ang <= 100
                    c = shade(stone, 1.06) if key else stone
                    if key and (abs(ang - 80) < 3 or abs(ang - 100) < 3): c = joint
                    elif (not key) and on_joint and abs(ang - 90) > 12 and ((ang + 7.5) % 30) < 15: c = joint
                    if d > r + T - 1: c = outline                      # outer edge line
                    elif d <= r + 1: c = shade(c, 0.82)               # inner shadow line
                    cv.set(x, y, c)
                else:
                    if (x0 - T <= x < x0) or (x1 <= x < x1 + T):
                        c = stone
                        if (y % 6) == 5 and x not in (x0 - T, x1 + T - 1): c = joint
                        if x in (x0 - T, x1 + T - 1): c = outline
                        elif x in (x0 - 1, x1): c = shade(stone, 0.82)
                        cv.set(x, y, c)
    elif round_top:
        for ang in range(0, 181, 3):
            for rr in (r + 0.5, r + 1.5):
                ax = cx + rr * math.cos(math.radians(ang)); ay = top + r - rr * math.sin(math.radians(ang))
                cv.set(int(math.floor(ax)), int(math.floor(ay)), frame)
        for y in range(int(top + r), floor):
            cv.set(x0 - 1, y, frame); cv.set(x0 - 2, y, frame); cv.set(x1, y, frame); cv.set(x1 + 1, y, frame)
    else:
        for y in range(top - 2, floor):
            cv.set(x0 - 1, y, frame); cv.set(x0 - 2, y, frame); cv.set(x1, y, frame); cv.set(x1 + 1, y, frame)
        cv.rect(x0 - 2, top - 3, x1 + 2, top, frame)
    cv.rect(x0, floor - 2, x1, floor, floor_c)               # floor
    cv.hline(x0, x1, floor - 2, shade(floor_c, 1.2))

# ---------------------------------------------------------------- shared painters
def bricks(cv, x0, y0, x1, y1, base, mortar, var=0.10, bw=8, bh=4):
    """Brick pattern, periodic in 16x16 so identical tiles de-duplicate."""
    for y in range(y0, y1):
        row = (y % 16) // bh
        off = (bw // 2) if row % 2 else 0
        for x in range(x0, x1):
            lx = (x + off) % bw
            ly = (y % 16) % bh
            if ly == bh-1 or lx == bw-1:
                cv.set(x, y, mortar)
            else:
                k = stable_hash((x + off) // bw % (16//bw), row)
                cv.set(x, y, shade(base, 1.0 + (k-0.5)*2*var))

def ashlar(cv, x0, y0, x1, y1, base, line):
    """Light stone blocks, joints every 8 rows, staggered every 16 px (periodic in 16)."""
    for y in range(y0, y1):
        row = (y % 16) // 8
        for x in range(x0, x1):
            if y % 8 == 7:
                cv.set(x, y, line)
            elif (x + (8 if row else 0)) % 16 == 15:
                cv.set(x, y, line)
            else:
                k = stable_hash(x % 16 // 4, y % 16 // 4)
                cv.set(x, y, shade(base, 1.0 + (k-0.5)*0.05))

def balusters(cv, x0, x1, y0, y1, post, gap):
    for y in range(y0, y1):
        for x in range(x0, x1):
            cv.set(x, y, post if x % 4 in (1, 2) else gap)

# ================================================================ WHITE HOUSE
def white_house():
    cv = Canvas()
    Wt = rgb(244, 242, 236); Ws = rgb(224, 221, 212); Wd = rgb(190, 186, 176); Wk = rgb(110, 108, 104)
    glass = rgb(44, 62, 98); glass_hi = rgb(84, 112, 150)
    recess = rgb(204, 200, 190)

    def window(x, y, w, h):
        cv.rect(x-1, y-1, x+w+1, y+h+1, Wd)          # frame
        cv.rect(x, y, x+w, y+h, glass)
        cv.vline(x + w//2, y, y+h, Wt)               # mullion
        cv.hline(x, x+w, y + h//2, Wt)
        cv.set(x+1, y+1, glass_hi); cv.set(x+w-2, y+1, glass_hi)
        cv.rect(x-2, y-3, x+w+2, y-1, Ws)            # lintel
        cv.hline(x-2, x+w+2, y-1, Wd)
        cv.rect(x-2, y+h+1, x+w+2, y+h+3, Wt)        # sill
        cv.hline(x-2, x+w+2, y+h+3, Wd)

    # wings, parapet top at 80
    for (a, b) in ((0, 48), (144, 192)):
        ashlar(cv, a, 93, b, 144, Wt, Ws)
        cv.rect(a, 80, b, 82, Wt); cv.hline(a, b, 82, Ws)
        balusters(cv, a, b, 83, 91, Wt, Wk)
        cv.rect(a, 91, b, 93, Wt); cv.hline(a, b, 93, Wd)
        for x in range(a, b, 16):
            window(x+4, 99, 8, 11)
            window(x+4, 119, 8, 16)
    # central block
    ashlar(cv, 48, 56, 144, 144, Wt, Ws)
    cv.rect(48, 48, 144, 51, Wt); cv.hline(48, 144, 51, Wd)          # roof cap (cannon stands here)
    cv.rect(48, 52, 144, 56, Ws)
    for x in range(48, 144):                                            # dentils
        if x % 4 in (0, 1): cv.set(x, 54, Wd)
    cv.hline(48, 144, 55, Wd)
    for x in range(48, 64, 16): window(x+4, 67, 8, 11); window(x+4, 99, 8, 11); window(x+4, 119, 8, 16)
    for x in range(128, 144, 16): window(x+4, 67, 8, 11); window(x+4, 99, 8, 11); window(x+4, 119, 8, 16)
    # pediment
    for y in range(64, 80):
        half = (y - 64) * 2 + 1
        for x in range(96 - half, 96 + half):
            edge = (x < 96 - half + 2) or (x >= 96 + half - 2) or y >= 78
            cv.set(x, y, Wt if edge else Ws)
    for y in range(64, 80):  # shadow line under raking cornice
        half = (y - 64) * 2 + 1
        cv.set(96 - half + 2, y, Wd); cv.set(96 + half - 3, y, Wd)
    for dy in range(-3, 4):  # round window in the tympanum
        for dx in range(-3, 4):
            if dx*dx + dy*dy <= 9: cv.set(96+dx, 75+dy, glass if dx*dx+dy*dy <= 4 else Wd)
    # entablature over the columns
    cv.rect(60, 80, 132, 84, Wt); cv.hline(60, 132, 83, Wd); cv.hline(60, 132, 80, Wd)
    # portico: recessed back wall and columns
    cv.rect(64, 84, 128, 128, recess)
    for y in range(84, 128): cv.set(64, y, Wd); cv.set(127, y, Wd)
    for x in (64, 112):
        cv.rect(x+10, 90, x+14, 108, glass)                 # narrow windows between the columns
        cv.rect(x+10, 90, x+14, 91, Wd)
        cv.vline(x+12, 90, 108, Wt)
    alcove(cv, 80, 112, 128 - SLOT_H, 128, True, rgb(88, 58, 60), Wd, rgb(150, 140, 128), (Wt, Wd))   # the king's hall
    for x in (64, 112):                      # only the outer two columns; the middle is the king's hall
        cx = x + 5
        cv.rect(cx, 85, cx+6, 87, Wt); cv.hline(cx, cx+6, 87, Wd)               # capital
        cv.rect(cx+1, 87, cx+5, 126, Ws)
        cv.vline(cx+1, 87, 126, Wt); cv.vline(cx+2, 87, 126, Wt)
        cv.vline(cx+4, 87, 126, Wd)
        cv.rect(cx, 126, cx+6, 128, Wt); cv.hline(cx, cx+6, 127, Wd)            # base
    # steps up to the king's hall
    for i in range(4):
        x0 = 60 - i*2; x1 = 132 + i*2; y = 128 + i*4
        cv.rect(x0, y, x1, y+4, Ws); cv.hline(x0, x1, y, Wt); cv.hline(x0, x1, y+3, Wd)
    # plinth
    for (a, b) in ((0, 54), (138, 192)):
        cv.rect(a, 138, b, 144, Ws); cv.hline(a, b, 138, Wd)
    return cv

# ================================================================ ST. BASIL'S
def basils():
    cv = Canvas()
    brick = rgb(176, 62, 52); mortar = rgb(120, 40, 36)
    trim = rgb(240, 236, 224); trim_s = rgb(206, 200, 186)
    gold = rgb(236, 190, 60); gold_d = rgb(176, 130, 30)
    green = rgb(58, 150, 86); blue = rgb(60, 100, 192); yellow = rgb(240, 208, 80)
    red = rgb(196, 52, 44); white = trim; teal = rgb(40, 140, 150); orange = rgb(226, 120, 40)
    glass = rgb(36, 40, 84)

    # podium: brick with arches
    bricks(cv, 0, 100, W, 144, brick, mortar)
    cv.rect(0, 96, W, 100, trim); cv.hline(0, W, 99, trim_s); cv.hline(0, W, 96, trim)
    for x in range(W):                                    # little corbel teeth under the cap
        if x % 4 in (0, 1): cv.set(x, 100, trim_s)
    for x in range(0, W, 16):
        for y in range(106, 134):
            for xx in range(x+4, x+12):
                dy = y - 110
                inside = (y >= 110) or ((xx - (x+8) + 0.5)**2 + (y-110)**2 <= 16)
                if inside and y >= 106: cv.set(xx, y, glass)
        for y in range(105, 134):                         # white frame
            for xx in (x+3, x+12):
                if y >= 110: cv.set(xx, y, trim)
        for xx in range(x+4, x+12): cv.set(xx, 134, trim); cv.set(xx, 135, trim_s)
        for ang in range(0, 181, 12):                     # arch outline
            ax = x + 8 + 4.5*math.cos(math.radians(ang)); ay = 110 - 4.5*math.sin(math.radians(ang))
            cv.set(int(round(ax - 0.5)), int(round(ay)), trim)
        cv.vline(x+8, 106, 134, shade(glass, 1.5))
    alcove(cv, 80, 112, 138 - SLOT_H, 138, True, rgb(60, 44, 96), trim, rgb(176, 130, 30))
    cv.rect(0, 138, W, 144, trim_s); cv.hline(0, W, 138, trim); cv.hline(0, W, 143, shade(trim_s, 0.8))
    # gold-capped buttresses at both ends
    # ---- drum + onion helpers
    def drum(cx, w, top, bottom, body, band, accent):
        x0 = cx - w//2
        for y in range(top, bottom):
            for x in range(x0, x0 + w):
                f = 1.1 if x < x0 + 2 else (0.82 if x >= x0 + w - 3 else 1.0)
                cv.set(x, y, shade(body, f))
        cv.rect(x0 - 1, top, x0 + w + 1, top + 3, band)
        cv.hline(x0 - 1, x0 + w + 1, top + 2, shade(band, 0.75))
        cv.rect(x0 - 1, bottom - 3, x0 + w + 1, bottom, band)
        wy0 = top + 6
        for y in range(wy0, min(bottom - 6, wy0 + 12)):                     # arched slit window
            for x in range(cx - 2, cx + 2):
                if y >= wy0 + 2 or x in (cx-1, cx): cv.set(x, y, glass)
        cv.rect(x0 + 1, top + 3, x0 + 2, bottom - 3, shade(accent, 1.0))
        cv.rect(x0 + w - 2, top + 3, x0 + w - 1, bottom - 3, shade(accent, 0.8))

    def onion(cx, base_y, R, height, c1, c2, pattern):
        for i in range(height + 1):
            y = base_y - i
            t = i / height
            if t < 0.3: hw = R * (0.72 + 0.28*math.sin(t / 0.3 * math.pi / 2))
            else: hw = R * max(0.0, (1 - (t - 0.3) / 0.7)) ** 1.25
            x0 = int(round(cx - hw)); x1 = int(round(cx + hw))
            for x in range(x0, max(x0 + 1, x1)):
                dx = x - cx; 
                if pattern == 'stripes': k = (int((dx + 40) // 2.5)) % 2
                elif pattern == 'spiral': k = int(((dx + 40) + i * 0.9) // 3) % 2
                elif pattern == 'diamond': k = (int((dx + 40) // 3) + int(i // 3)) % 2
                else: k = int(((dx + 40) // 4) + i // 3) % 2  # check
                col = c1 if k == 0 else c2
                f = 1.12 if dx < -hw * 0.45 else (0.8 if dx > hw * 0.45 else 1.0)
                cv.set(x, y, shade(col, f))
            cv.set(x0 - 1 if x0 - 1 >= 0 else x0, y, shade(c1, 0.55)); cv.set(x1, y, shade(c1, 0.55))
        # gold stem and cross
        ty = base_y - height
        cv.vline(cx, ty - 7, ty, gold)
        cv.hline(cx - 2, cx + 3, ty - 5, gold); cv.set(cx - 1, ty - 4, gold_d); cv.set(cx + 1, ty - 4, gold_d)
        cv.set(cx, ty - 8, gold)
        cv.set(cx - 2, ty - 6, gold_d); cv.set(cx + 2, ty - 6, gold_d)

    # ---- central tent tower
    bricks(cv, 82, 62, 110, 96, brick, mortar)
    cv.rect(80, 60, 112, 64, trim); cv.hline(80, 112, 63, trim_s)
    for x in range(80, 112):
        if x % 4 in (0, 1): cv.set(x, 64, trim_s)
    for y in range(72, 90):                                               # tall arched windows
        for x in (86, 87, 88, 89): cv.set(x, y, glass)
        for x in (102, 103, 104, 105): cv.set(x, y, glass)
    for x0 in (85, 101):
        cv.vline(x0, 72, 90, trim); cv.vline(x0 + 5, 72, 90, trim); cv.hline(x0, x0 + 6, 71, trim)
    for y in range(14, 60):                                               # the tent
        t = (60 - y) / 46
        hw = 15 * (1 - t) + 2.5 * t
        hw *= 1.0 + 0.04 * math.sin(t * 3.14)
        for x in range(int(round(96 - hw)), int(round(96 + hw))):
            dx = x - 96
            k = 1.1 if dx < -hw*0.35 else (0.78 if dx > hw*0.35 else 1.0)
            c = shade(red, k)
            if abs(dx) < 0.6 or abs(abs(dx) - hw*0.62) < 0.7: c = shade(trim, k)   # ribs
            elif (y // 5) % 2 == 0 and abs(dx) < hw * 0.9 and y % 5 == 0: c = shade(red, k*0.8)
            cv.set(x, y, c)
        cv.set(int(round(96 - hw)) - 1, y, shade(red, 0.5)); cv.set(int(round(96 + hw)), y, shade(red, 0.5))
    # small gold onion on top of the tent
    onion(96, 15, 4, 8, gold, gold_d, 'stripes')
    # ---- the four chapels
    drum(56, 20, 74, 96, trim, orange, rgb(220, 214, 198)); onion(56, 74, 11, 24, red, shade(red, 0.62), 'spiral')
    drum(136, 20, 70, 96, rgb(250, 240, 210), teal, rgb(226, 216, 190)); onion(136, 70, 11, 22, red, shade(red, 0.62), 'diamond')
    drum(75, 12, 84, 96, trim, gold, rgb(220, 214, 198)); onion(75, 84, 7, 15, red, white, 'stripes')
    drum(117, 12, 82, 96, trim, gold, rgb(220, 214, 198)); onion(117, 82, 7, 17, yellow, orange, 'spiral')
    return cv

# ================================================================ TEMPLE OF HEAVEN
def temple():
    cv = Canvas()
    M = rgb(238, 234, 224); Ms = rgb(214, 210, 198); Md = rgb(176, 172, 160); Mk = rgb(96, 94, 90)
    red = rgb(176, 46, 42); redd = rgb(120, 28, 28); redl = rgb(206, 78, 62)
    blue = rgb(40, 98, 178); bluel = rgb(76, 134, 214); blued = rgb(22, 62, 128)
    gold = rgb(236, 190, 60); gold_d = rgb(170, 124, 28); green = rgb(46, 150, 116)

    def terrace(x0, x1, top, bottom):
        ashlar(cv, x0, top + 12, x1, bottom, M, Ms)
        cv.rect(x0, top, x1, top + 2, M); cv.hline(x0, x1, top + 2, Ms)
        balusters(cv, x0, x1, top + 3, top + 9, M, Mk)
        cv.rect(x0, top + 9, x1, top + 12, M); cv.hline(x0, x1, top + 11, Md)
        for x in range(x0, x1):      # carved panels, periodic 16
            lx = x % 16
            if lx in (3, 12): 
                for y in range(top + 14, bottom - 2): 
                    if (y - top) % 16 in range(2, 14): cv.set(x, y, Md)
    terrace(48, 144, 80, 92)      # low railing around the hall
    terrace(0, W, 88, 144)
    cv.hline(0, W, 143, Md)
    alcove(cv, 80, 112, 128 - SLOT_H, 128, True, rgb(120, 34, 34), Md, rgb(120, 28, 28), (rgb(246, 242, 232), Md))      # moon-gate style doorway
    def beams(x0, x1, y0, y1):
        for y in range(y0, y1):
            for x in range(x0, x1):
                k = (x // 2) % 3
                cv.set(x, y, [blue, green, gold][k] if y < y0 + 2 else (blued if (x % 4 == 0) else blue))
        cv.hline(x0, x1, y1 - 1, redd)
    def roof(ybot, ytop, hbot, htop):
        for y in range(ytop, ybot):
            t = (y - ytop) / (ybot - ytop)
            hw = htop + (hbot - htop) * t ** 1.8
            x0 = int(round(96 - hw)); x1 = int(round(96 + hw))
            for x in range(x0, x1):
                dx = (x - 96) / max(hw, 1)
                f = 1.15 if dx < -0.5 else (0.82 if dx > 0.5 else 1.0)
                k = ((y % 4) == 3) or (((x + (2 if (y // 4) % 2 else 0)) % 4) == 0)
                cv.set(x, y, shade(blued if k else blue, f) if k else shade(blue if (y%4)!=0 else bluel, f))
            cv.set(x0 - 1, y, blued); cv.set(x1, y, blued)
        cv.hline(int(round(96 - htop)), int(round(96 + htop)), ytop, gold)      # ridge
        cv.rect(int(round(96 - hbot)) - 1, ybot - 1, int(round(96 + hbot)) + 1, ybot, blued)
        cv.set(int(round(96 - hbot)) - 1, ybot - 2, gold); cv.set(int(round(96 + hbot)), ybot - 2, gold)
    # hall wall (doors)
    cv.rect(64, 62, 128, 80, red)
    beams(64, 128, 62, 68)
    for x in range(64, 128, 16):                         # pillars
        cv.rect(x + 1, 68, x + 4, 80, redd); cv.vline(x + 1, 68, 80, redl)
    for x in range(64, 128, 16):                         # lattice windows
        if x in (80, 96): continue
        for y in range(70, 78):
            for xx in range(x + 6, x + 14):
                cv.set(xx, y, gold_d if ((xx + y) % 2 == 0) else redd)
    for y in range(69, 80):                              # central door
        for xx in range(86, 106): cv.set(xx, y, redd)
        cv.set(86, y, gold_d); cv.set(105, y, gold_d); cv.set(96, y, gold_d); cv.set(95, y, gold_d)
    for y in range(71, 79, 3):
        for xx in (90, 92, 99, 101): cv.set(xx, y, gold)
    # tiers
    roof(62, 46, 40, 22)
    cv.rect(76, 42, 116, 46, red); beams(76, 116, 42, 46)
    roof(42, 28, 32, 16)
    cv.rect(80, 25, 112, 28, red); beams(80, 112, 25, 28)
    roof(25, 12, 24, 8)
    for dy in range(-4, 5):                               # gold ball finial
        for dx in range(-4, 5):
            if dx*dx + dy*dy <= 16: cv.set(96 + dx, 8 + dy, shade(gold, 1.15 if dx < 0 else 0.85))
    cv.vline(96, 0, 4, gold); cv.set(95, 3, gold_d); cv.set(97, 3, gold_d)
    return cv

# ================================================================ export
# ================================================================ TURKU CASTLE (Finland)
def turku():
    """Turku Castle: a medieval stone castle. A keep with a steep red tiled roof and a flag, a round corner tower with a conical roof,
    low curtain walls on both sides where the cannons stand, granite below and pale plaster above."""
    cv = Canvas()
    granite = rgb(140, 140, 136); granite_d = rgb(100, 100, 98); granite_l = rgb(170, 170, 164)
    plaster = rgb(230, 216, 174); plaster_s = rgb(208, 192, 150); plaster_d = rgb(170, 154, 116)
    roof = rgb(178, 66, 50); roof_d = rgb(124, 40, 34); roof_l = rgb(208, 96, 72)
    dark = rgb(36, 32, 34); glass = rgb(46, 56, 78); glass_hi = rgb(86, 104, 134)
    blue = rgb(0, 53, 128); white = rgb(248, 248, 244)

    def blocks(x0, y0, x1, y1, base=granite, line=granite_d):
        ashlar(cv, x0, y0, x1, y1, base, line)
        for y in range(y0, y1):                                   # rough stone: darker and lighter blocks
            for x in range(x0, x1):
                if cv.get(x, y)[3] and cv.get(x, y) != line:
                    k = stable_hash(x // 5, y // 4)
                    if k < 0.22: cv.set(x, y, shade(base, 0.9))
                    elif k > 0.82: cv.set(x, y, shade(base, 1.1))

    def smooth(x0, y0, x1, y1, base=plaster):
        for y in range(y0, y1):
            for x in range(x0, x1):
                k = stable_hash(x // 3, y // 6)
                cv.set(x, y, shade(base, 0.97 + 0.06 * k))

    def slit(x, y, h=10, w=4):
        """A narrow arched window, dark, with a light stone surround."""
        cv.rect(x - 1, y - 1, x + w + 1, y + h + 1, granite_l)
        cv.rect(x, y, x + w, y + h, glass)
        cv.set(x, y, granite_l); cv.set(x + w - 1, y, granite_l)
        cv.vline(x + 1, y + 2, y + h - 1, glass_hi)

    def window(x, y, w=8, h=11):
        """A plaster building window: frame, glass, a cross bar, a sill."""
        cv.rect(x - 2, y - 2, x + w + 2, y + h + 2, plaster_d)
        cv.rect(x - 1, y - 1, x + w + 1, y + h + 1, white)
        cv.rect(x, y, x + w, y + h, glass)
        cv.vline(x + w // 2, y, y + h, white); cv.hline(x, x + w, y + h // 2, white)
        cv.set(x + 1, y + 1, glass_hi); cv.set(x + w - 2, y + 1, glass_hi)
        cv.rect(x - 2, y + h + 2, x + w + 2, y + h + 4, plaster_s); cv.hline(x - 2, x + w + 2, y + h + 4, plaster_d)

    def tiles(rows):
        """Fill the rows of a roof, rows is a list of (y, x0, x1): roof tiles in courses of 3 px, 6 px wide, staggered."""
        for (y, x0, x1) in rows:
            course = y // 3
            for x in range(x0, x1):
                lx = (x + (3 if course % 2 else 0)) % 6
                if y % 3 == 2: c = roof_d                         # the lower edge of a course
                elif lx == 5: c = shade(roof, 0.82)               # the joint between the tiles
                else: c = shade(roof, 0.94 + 0.12 * stable_hash((x + (3 if course % 2 else 0)) // 6, course))
                if lx == 0 and y % 3 == 0: c = roof_l
                cv.set(x, y, c)

    # ---- the curtain walls on both sides, the cannons stand on top of them at y = 80
    for (a, b) in ((0, 48), (136, 192)):
        blocks(a, 86, b, 144)
        cv.rect(a, 80, b, 86, plaster_s); cv.hline(a, b, 80, plaster); cv.hline(a, b, 85, plaster_d)        # the wall walk
        for x in range(a, b):                                                                         # corbels under the walk
            if x % 6 in (0, 1): cv.set(x, 86, granite_d)
        slit(a + 12, 98); slit(a + 30, 98) if b - a > 40 else None
        slit(a + 12, 120, 8); slit(a + 30, 120, 8)
    for x0 in (0, 186):                                                                                # merlons at the outer ends
        cv.rect(x0, 72, x0 + 6, 80, plaster); cv.hline(x0, x0 + 6, 72, plaster_s)
        for y in range(72, 80): cv.set(x0 + 5, y, plaster_d)

    # ---- the keep: plaster upper part, granite below, a steep red roof
    smooth(56, 58, 136, 112)
    blocks(56, 112, 136, 144)
    cv.rect(56, 110, 136, 114, plaster_s); cv.hline(56, 136, 110, plaster); cv.hline(56, 136, 113, plaster_d)
    cv.vline(56, 58, 144, shade(plaster, 1.06)); cv.vline(135, 58, 112, plaster_d)
    window(120, 70); window(104 + 24, 70) if False else None
    window(118, 92); window(80 + 56, 92) if False else None
    window(64, 70); window(64, 92)
    # the stepped gable's roof: a triangle, apex (96, 14), eaves at y=58 overhanging the walls
    rows = []
    for y in range(14, 58):
        half = int((y - 14) * 44 / 44) + 1
        rows.append((y, 96 - half, 96 + half))
    tiles(rows)
    for (y, x0, x1) in rows:                                       # the edges of the roof (barge boards) and the ridge
        cv.set(x0, y, roof_d); cv.set(x0 + 1, y, shade(roof_l, 0.9)); cv.set(x1 - 1, y, roof_d); cv.set(x1 - 2, y, shade(roof, 0.8))
    cv.rect(51, 56, 141, 59, roof_d); cv.hline(51, 141, 56, roof_l)        # the eaves
    # a dormer window in the roof
    cv.rect(90, 36, 102, 52, plaster); cv.rect(91, 40, 101, 51, glass); cv.vline(96, 40, 51, white); cv.hline(91, 101, 45, white)
    cv.rect(89, 51, 103, 53, plaster_d)
    for i in range(7):                                             # the little gable of the dormer
        cv.hline(90 + i, 103 - i, 33 + i, roof if i % 2 else roof_l)
    cv.hline(96 - 7, 96 + 8, 40, roof_d)
    # the chimney
    cv.rect(118, 24, 126, 42, granite); cv.rect(117, 22, 127, 25, granite_l); cv.vline(125, 24, 42, granite_d)
    # the flag pole and the flag: the Finnish flag, white with a blue cross
    cv.vline(96, 2, 14, dark)
    cv.rect(97, 2, 109, 9, white); cv.rect(97, 5, 109, 7, blue); cv.rect(100, 2, 102, 9, blue)
    cv.hline(97, 109, 9, rgb(200, 200, 196))
    # the king's hall
    alcove(cv, 80, 112, 128 - SLOT_H, 128, True, rgb(70, 50, 48), granite_d, rgb(122, 110, 100), (granite_l, granite_d))
    cv.rect(72, 128, 120, 132, granite_l); cv.hline(72, 120, 128, plaster); cv.hline(72, 120, 131, granite_d)   # the threshold

    # ---- the round tower at the left corner of the keep, in front of the keep and the wing
    cx, r = 62, 14
    for y in range(46, 144):
        for x in range(cx - r, cx + r):
            f = 1.14 - 0.55 * (x - (cx - r)) / (2.0 * r)           # lit from the left, shadow on the right
            row = (y % 16) // 8
            base = granite
            if y % 8 == 7: c = granite_d
            elif (x + (8 if row else 0)) % 16 == 15: c = granite_d
            else:
                k = stable_hash(x // 5, y // 4)
                c = shade(base, 0.92 + 0.16 * k)
            cv.set(x, y, shade(c, f))
    cv.vline(cx - r, 46, 144, granite_d); cv.vline(cx + r - 1, 46, 144, shade(granite_d, 0.8))
    slit(cx - 2, 66, 12); slit(cx - 2, 96, 12); slit(cx - 2, 122, 8)
    cv.rect(cx - r - 2, 42, cx + r + 2, 48, plaster_s); cv.hline(cx - r - 2, cx + r + 2, 42, plaster); cv.hline(cx - r - 2, cx + r + 2, 47, plaster_d)
    rows = []
    for y in range(8, 42):
        half = int((y - 8) * (r + 2) / 34) + 1
        rows.append((y, cx - half, cx + half))
    tiles(rows)
    for (y, x0, x1) in rows:
        cv.set(x0, y, roof_d); cv.set(x1 - 1, y, shade(roof_d, 0.85))
    cv.vline(cx, 0, 10, dark)                                       # the finial
    cv.rect(cx - 1, 6, cx + 2, 8, rgb(226, 180, 60))
    # ---- the plinth along the whole width
    for (a, b) in ((0, 192),):
        cv.rect(a, 136, b, 144, granite_d); cv.hline(a, b, 136, granite_l)
        for x in range(a, b, 12): cv.vline(x, 137, 144, shade(granite_d, 0.8))
    return cv

# ================================================================ PERSEPOLIS (Iran)
def persepolis():
    """Persepolis, the palace of the Persian kings: a sandstone terrace with the Gate of All Nations in the middle (a tall block with a cornice, a doorway for the
    king, a gold winged sun disc over it and saffron coloured banners), two fluted columns with bull capitals and two low wings (a frieze of marching
    figures under a stepped cornice) where the cannons stand."""
    cv = Canvas()
    S = rgb(214, 178, 124); Sl = rgb(232, 200, 148); Sd = rgb(170, 134, 88); Sk = rgb(112, 84, 52)
    gold = rgb(240, 192, 56); gold_d = rgb(176, 124, 28); saffron = rgb(232, 120, 24); saffron_d = rgb(176, 78, 20); saffron_l = rgb(250, 164, 60)
    night = rgb(60, 36, 36)
    # the terrace under everything, with a plinth line
    ashlar(cv, 0, 128, W, 144, S, Sd)
    cv.hline(0, W, 128, Sl); cv.hline(0, W, 129, Sd)
    cv.hline(0, W, 143, Sd)
    # the wings: walls with a frieze of marching figures and a stepped cornice (the cannon stands on the top at y 88)
    def wing(x0, x1):
        ashlar(cv, x0, 92, x1, 128, S, Sd)
        cv.rect(x0, 88, x1, 92, Sl); cv.hline(x0, x1, 91, Sd)                       # the top surface
        for x in range(x0, x1):                                                      # the stepped merlons carved on the face under the top
            lx = x % 8
            h = (0, 1, 2, 3, 3, 2, 1, 0)[lx]
            for y in range(92, 92 + h + 1): cv.set(x, y, Sd)
        cv.rect(x0, 98, x1, 114, Sd)                                                 # the sunken frieze
        for x in range(x0, x1):
            lx = x % 8
            if lx in (1, 2): [cv.set(x, y, S) for y in range(100, 112)]               # a figure: legs...
            if lx in (1, 2, 3): [cv.set(x, y, Sl) for y in range(101, 107)]            # ...body
            if lx == 2: cv.set(x, 99, Sl); cv.set(x, 100, Sl)                          # ...head
            if lx in (4, 5, 6): cv.set(x, 105, Sl)                                     # a spear
        cv.hline(x0, x1, 98, Sk); cv.hline(x0, x1, 113, Sk)
    wing(0, 64); wing(128, W)
    # the Gate of All Nations: the central block
    ashlar(cv, 64, 44, 128, 128, S, Sd)
    for y in range(40, 48):                                                          # the cornice: an Egyptian style gorge
        grow = 4 - abs(y - 43) // 2
        cv.rect(60 - 0, y, 132, y + 1, Sl if y < 44 else (S if y < 46 else Sd))
    cv.hline(60, 132, 39, Sd); cv.hline(60, 132, 47, Sk)
    for x in range(64, 128, 4):                                                      # the teeth under the cornice
        cv.rect(x, 48, x + 2, 50, Sd)
    # the doorway for the king (a flat top, a dark carved frame)
    alcove(cv, 80, 112, 128 - SLOT_H, 128, False, rgb(84, 46, 40), Sd, rgb(120, 70, 56))
    cv.rect(76, 90, 116, 94, Sl); cv.hline(76, 116, 93, Sk)                          # the lintel over the door
    # the winged sun disc of gold above the door
    cx, cy = 96, 74
    for dy in range(-6, 7):
        for dx in range(-6, 7):
            if dx * dx + dy * dy <= 30: cv.set(cx + dx, cy + dy, gold if dx < 1 else gold_d)
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            if dx * dx + dy * dy <= 5: cv.set(cx + dx, cy + dy, saffron)
    for side in (-1, 1):                                                              # the wings: layered feathers
        for k in range(4):
            y = cy - 3 + k * 3
            for i in range(8 + (3 - k) * 2):
                xx = cx + side * (6 + i)
                cv.set(xx, y, gold if (i + k) % 2 else gold_d); cv.set(xx, y + 1, gold_d)
    # saffron banners with a gold diamond hanging at both sides of the door
    for bx in (68, 118):
        cv.rect(bx, 54, bx + 10, 100, saffron)
        cv.vline(bx, 54, 100, saffron_d); cv.vline(bx + 10, 54, 100, saffron_d)
        cv.hline(bx, bx + 11, 54, gold_d)
        for k in range(5):                                                            # the fringe
            cv.set(bx + 1 + k * 2, 100, gold)
        for dy in range(-7, 8):
            for dx in range(-4, 5):
                if abs(dx) * 2 + abs(dy) <= 8: cv.set(bx + 5 + dx, 76 + dy, saffron_l if abs(dx) + abs(dy) <= 4 else gold)
        cv.set(bx + 5, 76, saffron_d)
    # the columns in front: fluted, with bull capitals, a column at each side of the gate
    def column(x, top, bottom):
        for y in range(top, bottom):
            for xx in range(x, x + 8):
                c = Sl if xx in (x + 1, x + 2) else (Sd if xx in (x + 6, x + 7) else S)
                if xx in (x + 3, x + 5) and y % 2 == 0 and y > top + 10: c = Sd           # the flutes
                cv.set(xx, y, c)
        cv.rect(x - 2, bottom - 4, x + 10, bottom, Sd); cv.hline(x - 2, x + 10, bottom - 4, Sl)       # the base
        cv.rect(x - 1, top + 6, x + 9, top + 10, Sd)                                  # the neck rings
        cv.rect(x - 4, top, x + 12, top + 6, S); cv.hline(x - 4, x + 12, top, Sl)    # the capital: a block with two bull heads
        cv.rect(x - 6, top + 1, x - 3, top + 5, Sd); cv.rect(x + 11, top + 1, x + 14, top + 5, Sd)   # the protomes (the bulls look out)
        cv.set(x - 6, top, Sd); cv.set(x + 13, top, Sd)
        cv.set(x - 5, top + 2, night); cv.set(x + 12, top + 2, night)                   # the eyes
        cv.set(x - 6, top - 1, gold_d); cv.set(x + 13, top - 1, gold_d)                  # the horns
    for x in (52, 132): column(x, 56, 128)
    cv.hline(0, W, 143, Sk)
    return cv

CASTLES = [
    # key, display name, painter, marker positions (art px in the 192x144 canvas)
    ('WhiteHouse', 'White House',            white_house, {'l': (28, 80), 'r': (164, 80), 'c': (208, 144), 'k': (96, 128)}),
    ('StBasils',   "St. Basil's Cathedral",  basils,      {'l': (28, 96), 'r': (164, 96), 'c': (208, 144), 'k': (96, 138)}),
    ('TempleHeaven', 'Temple of Heaven',      temple,      {'l': (28, 88), 'r': (164, 88), 'c': (208, 144), 'k': (96, 128)}),
    ('Turku',        'Turku Castle',          turku,       {'l': (28, 80), 'r': (164, 80), 'c': (208, 144), 'k': (96, 128)}),
    ('Persepolis',  'Persepolis',            persepolis,  {'l': (28, 88), 'r': (164, 88), 'c': (208, 144), 'k': (96, 128)}),
]

def rid(rng, n=10):
    a = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
    return ''.join(rng.choice(a) for _ in range(n))

def tile_mask(tile):
    """The collision mask of a tile image (32x32 px): 4x4 cells of 8 px, row by row, '1' when at least half of the pixels of
    the cell are opaque. The cannon ball script checks the cell that it is in."""
    px = tile.load()
    out = ''
    for cy in range(4):
        for cx in range(4):
            n = sum(px[cx*8 + x, cy*8 + y][3] >= 128 for y in range(8) for x in range(8))
            out += '1' if n >= 32 else '0'
    return out

DARK, RIM = (44, 36, 34), (62, 50, 44)

def tile_colour(tile):
    """The average colour of the opaque pixels of the tile image."""
    px = tile.load()
    pix = [px[x, y] for y in range(32) for x in range(32) if px[x, y][3] >= 128]
    if not pix: return '128,128,128'
    return ','.join(str(sum(p[i] for p in pix) // len(pix)) for i in range(3))

def damage_tile(tile, level, seed):
    """Returns a damaged copy of a 32x32 tile image. Level 1: cracks and soot. Level 2: more of both, chipped edges and holes."""
    rng = random.Random(seed)
    src = tile.copy(); px = src.load()
    opaque = {(x, y) for y in range(32) for x in range(32) if px[x, y][3] >= 128}
    if not opaque:
        return src
    # soot: darker patches, dithered at the edge
    for _ in range(2 if level == 1 else 3):
        cx, cy, r = rng.randrange(32), rng.randrange(32), rng.randint(6, 10) + 3 * level
        for (x, y) in opaque:
            d = math.hypot(x - cx, y - cy)
            if d < r and (d < r * 0.6 or (x + y) % 2 == 0):
                k = 0.78 - 0.12 * level
                c = px[x, y]; px[x, y] = (int(c[0]*k), int(c[1]*k), int(c[2]*k), c[3])
    # cracks: a jagged line from an edge, with a branch
    def crack(x, y, dx, dy, length):
        for _ in range(length):
            if (x, y) in opaque: px[x, y] = DARK + (255,)
            if rng.random() < 0.35: x += rng.choice((-1, 1))
            else: x += dx
            y += dy if rng.random() < 0.85 else 0
            if not (0 <= x < 32 and 0 <= y < 32): break
    for _ in range(1 if level == 1 else 3):
        side = rng.randrange(4)
        if side == 0:   x, y, dx, dy = rng.randrange(6, 26), 0, 0, 1
        elif side == 1: x, y, dx, dy = rng.randrange(6, 26), 31, 0, -1
        elif side == 2: x, y, dx, dy = 0, rng.randrange(6, 26), 1, 0
        else:           x, y, dx, dy = 31, rng.randrange(6, 26), -1, 0
        crack(x, y, dx, dy, rng.randint(14, 26))
    if level >= 2:
        # chipped edges and holes: erase blobs, give the new edges a dark rim
        gone = set()
        for _ in range(rng.randint(3, 5)):
            ex, ey = rng.choice(((0, rng.randrange(32)), (31, rng.randrange(32)), (rng.randrange(32), 0), (rng.randrange(32), 31)))
            r = rng.randint(4, 8)
            gone |= {(x, y) for (x, y) in opaque if math.hypot(x - ex, y - ey) < r + rng.random() * 1.5}
        for _ in range(rng.randint(2, 4)):
            hx, hy, r = rng.randrange(4, 28), rng.randrange(4, 28), rng.randint(1, 3)
            gone |= {(x, y) for (x, y) in opaque if math.hypot(x - hx, y - hy) < r}
        for (x, y) in gone: px[x, y] = (0, 0, 0, 0)
        for (x, y) in opaque - gone:
            if any((x + dx, y + dy) in gone for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                px[x, y] = RIM + (255,)
    return src

def build(baller_dir, out_dir, only=()):
    rng = random.Random(20261204)
    content = json.load(open(os.path.join(baller_dir, 'content.json')))
    # the nodes of an existing castle are the template: the original 'Castle' entity, or else any of the landmark castles
    castle = [e for e in content['entities'] if e['resource_name'] in ('Castle', 'White House', "St. Basil's Cathedral", 'Temple of Heaven')][0]
    tile_tpl = [n for n in castle['nodes'] if n['name'].startswith('tile')][0]
    mat_tpl = [m for m in content['materials'] if m['resource_name'] == 'Castle Tiles'][0]
    root_tpl = castle['nodes'][0]
    marker_tpl = [n for n in castle['nodes'] if n['name'] == 'king_spot'][0]
    os.makedirs(out_dir, exist_ok=True)
    for key, name, painter, mk in CASTLES:
        if only and key not in only:
            continue
        cv = painter()
        big = cv.im.resize((W*2, H*2), Image.NEAREST)
        rows, cols = H // T, W // T
        unique, grid = {}, {}
        for r in range(rows):
            for c in range(cols):
                tile = big.crop((c*32, r*32, c*32+32, r*32+32))
                if tile.getchannel('A').getbbox() is None: continue
                data = tile.tobytes()
                if data not in unique: unique[data] = (len(unique), tile)
                grid[(r, c)] = unique[data][0]
        n = len(unique)
        stride = (n + COLS - 1) // COLS * COLS            # tiles per damage level, whole rows
        levels = 3                                        # intact, cracked, crumbling. Level 3 is destroyed, the tile is hidden
        sheet = Image.new('RGBA', (COLS*32, levels * stride // COLS * 32), (0, 0, 0, 0))
        masks = {}
        for data, (idx, tile) in unique.items():
            variants = [tile] + [damage_tile(tile, lv, zlib.crc32(f'{key}/{idx}/{lv}'.encode())) for lv in (1, 2)]
            masks[idx] = ';'.join(tile_mask(v) for v in variants) + ';' + tile_colour(tile)
            for lv, v in enumerate(variants):
                i = idx + lv * stride
                sheet.paste(v, ((i % COLS)*32, (i // COLS)*32))
        tex_rel = f'textures/tiles/{key.lower()}_tiles.png'
        sheet.save(os.path.join(baller_dir, tex_rel))
        cv.im.resize((W*2, H*2), Image.NEAREST).save(os.path.join(out_dir, f'{key}_preview.png'))
        print(f'{name}: {n} unique tiles (stride {stride}), {len(grid)} placed, sheet {sheet.size}')

        mat = json.loads(json.dumps(mat_tpl))
        mid = f'SS{key}Tiles'
        mat.update({'id': mid, 'resource_id': mid, 'name': f'{name} Tiles', 'resource_name': f'{name} Tiles'})
        tm = mat['texture_maps'][0]; tm['id'] = f'SS{key}Map'; mat['active_texture_map'] = tm['id']
        tm['textures'][0].update({'id': f'SS{key}Tex', 'name': key.lower(), 'file': 'ws://' + tex_rel})
        # the tile index uniform of the shader assumes tiles of 32 px
        ent = json.loads(json.dumps(castle))
        eid = f'SS{key}'
        ent.update({'id': eid, 'resource_id': eid, 'name': name, 'resource_name': name, 'script_file': 'SSCastleScript'})
        nodes = []
        root = json.loads(json.dumps(root_tpl)); root['class'] = rid(rng); nodes.append(root)
        ids = []
        for (r, c), idx in sorted(grid.items()):
            nd = json.loads(json.dumps(tile_tpl)); nd['class'] = rid(rng)
            nd['name'] = f'tile r{r} c{c}'
            nd['position'] = {'x': -88.0 + 16.0*c, 'y': -136.0 + 16.0*r}
            nd['drawable_item']['material'] = mid
            nd['drawable_item']['material_params'] = [{'name': 'kTileIndex', 'value': float(idx)}]
            nd['tag'] = f'{idx};{stride};{masks[idx]}'
            nodes.append(nd); ids.append(nd['class'])
        def marker(nm, ax, ay):
            m = json.loads(json.dumps(marker_tpl)); m['class'] = rid(rng); m['name'] = nm; m['tag'] = nm
            m['position'] = {'x': float(ax - 96), 'y': float(ay - 144)}; return m
        nodes.append(marker('cannon_L1_left', *mk['l'])); nodes.append(marker('cannon_L1_right', *mk['r']))
        nodes.append(marker('cannon_front', *mk['c'])); nodes.append(marker('king_spot', *mk['k']))
        ids += [m['class'] for m in nodes[-4:]]   # the markers are in the render tree too
        # the spatial query node: covers the whole castle and the cannons on it, on either side (the CPU castle isn't
        # mirrored, only its cannons). The cannon balls look for it, then check the tiles and the cannons.
        area = json.loads(json.dumps(root_tpl)); area['class'] = rid(rng); area['name'] = 'collision_area'
        area['position'] = {'x': 0.0, 'y': -72.0}; area['size'] = {'x': 320.0, 'y': 176.0}
        area['spatial_node'] = {'shape': 'AABB', 'flags': {'Enabled': True, 'ReportOverlap': False}}
        nodes.append(area); ids.append(area['class'])
        ent['nodes'] = nodes
        ent['render_tree'] = {'children': [{'children': [{'node': {'id': i}} for i in ids], 'node': {'id': root['class']}}], 'node': None}
        json.dump({'materials': [mat], 'entities': [ent]}, open(os.path.join(out_dir, f'{key}.json'), 'w'), indent=1)

if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2], sys.argv[3:])
