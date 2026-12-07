#!/usr/bin/env python3
"""Builds the main menu: the 'Menu Scene' (script SSMenuScript, lua/SSMenuScript.lua) and everything in it.

  textures/menu/earth.png      128 x 64, an earth like planet (blue, green, white) in the blocky style, equirectangular
  textures/menu/shade.png      the light and shadow and the glow of the atmosphere of the earth (a transparent overlay: the sphere is unlit)
  textures/menu/background.png the summit at dusk (sky gradient, stars, three layers of mountains); clouds.png: a scrolling band of dusk clouds
  textures/menu/title_menu.png the title (build_title.py)

The scene: Background, MenuEarth (a 3D sphere; the texture scrolls, which is the spin of the earth, and the script turns the earth to the country of the
selected leader with AdjustMaterialTime), EarthShade, MenuTitle, MenuLeader0 .. 4 (the animated icons of the leaders on an arc under the earth, with their
names; the one that is chosen is bigger and gold, there is no marker). The UI 'Main Menu' has the PLAY and QUIT buttons.

usage: build_menu.py <baller-dir> <out-json>
"""
import sys, os, json, math, random
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_title, build_shop

W, H = 1024, 768
EARTH_CENTRE = (512.0, 430.0)
EARTH_SIZE = 260.0
ARC_R = 225.0                                    # the leaders are all at the same distance from the centre of the earth, on an arc under it
ARC_ANGLES = [191.0, 152.0, 90.0, 28.0, -11.0]  # degrees, 0 is to the right, 90 is down: the leaders from the left to the right on the arc under the earth
ARC_RADII = [ARC_R, ARC_R, 195.0, ARC_R, ARC_R]   # the one in the middle (at the bottom) is a bit closer to the earth: there is the hint of the keys under it
LEADERS = ['Eagle', 'Bear', 'Cat', 'Panda', 'Moose']
NAMES = ['UNCLE SLAM', 'TSAR MEDVED', 'SHAH SAFFRON', 'CHAIRMAN PANDA', 'MARSHAL SISU']
ICON = 20
ICON_SCALE = 5                                   # units per art px of the leader icons
BACKGROUND = os.environ.get('MENU_BG', 'hall')   # 'dusk' (option A), 'game' (option B: the backdrop of the game) or 'hall' (option C: the world summit hall)
SPIN = -0.016                                    # the texture velocity of the earth (u per second), one turn in about 60 seconds

# --- the earth ---------------------------------------------------------------------------------------------------------------------------------
CONTINENTS = {
    'north_america': [(-168, 66), (-140, 70), (-95, 72), (-80, 62), (-62, 56), (-55, 48), (-67, 44), (-76, 35), (-81, 25), (-97, 26), (-105, 20), (-90, 15), (-83, 9),
                      (-78, 8), (-92, 17), (-110, 24), (-117, 32), (-125, 42), (-125, 50), (-140, 60), (-165, 60)],
    'south_america': [(-78, 8), (-60, 10), (-50, 0), (-35, -6), (-40, -22), (-58, -38), (-66, -55), (-74, -50), (-72, -30), (-80, -5)],
    'eurasia': [(-10, 36), (-9, 43), (-2, 48), (5, 52), (10, 57), (20, 60), (28, 70), (60, 70), (100, 77), (140, 72), (180, 66), (170, 60), (140, 55), (135, 45), (122, 40),
                (122, 30), (110, 20), (105, 10), (98, 14), (78, 8), (70, 22), (57, 25), (48, 30), (35, 36), (28, 41), (15, 38), (5, 43)],
    'scandinavia': [(5, 58), (5, 62), (15, 69), (25, 71), (30, 69), (28, 61), (24, 60), (18, 59), (12, 56)],
    'africa': [(-17, 21), (-5, 36), (10, 37), (32, 31), (43, 12), (51, 12), (40, -15), (32, -29), (20, -35), (12, -18), (9, 4), (-8, 5), (-17, 14)],
    'australia': [(113, -22), (130, -12), (143, -11), (153, -27), (146, -39), (135, -35), (115, -34)],
    'greenland': [(-55, 60), (-20, 70), (-25, 82), (-60, 82), (-72, 76)],
    'indonesia': [(95, 5), (105, -6), (120, -9), (140, -8), (150, -6), (130, 0), (110, 3)],
    'japan': [(130, 31), (135, 35), (141, 40), (145, 44), (141, 37), (135, 33)],
    'uk': [(-6, 50), (-5, 58), (0, 59), (2, 52)],
}
DESERTS = [(-17, 15, 35, 30), (35, 15, 58, 30), (115, -33, 140, -20), (-118, 24, -100, 36), (75, 36, 105, 45)]   # lon0, lat0, lon1, lat1: a brown tint

def inside(poly, x, y):
    n = len(poly); c = False; j = n - 1
    for i in range(n):
        xi, yi = poly[i]; xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-9) + xi: c = not c
        j = i
    return c

def make_earth(path):
    w, h = 128, 64
    rng = random.Random(5)
    im = Image.new('RGBA', (w, h)); px = im.load()
    land = np.zeros((h, w), bool)
    for y in range(h):
        for x in range(w):
            lon, lat = -180 + (x + 0.5) * 360 / w, 90 - (y + 0.5) * 180 / h
            land[y, x] = any(inside(p, lon, lat) for p in CONTINENTS.values()) and lat > -60
    for y in range(h):
        for x in range(w):
            lon, lat = -180 + (x + 0.5) * 360 / w, 90 - (y + 0.5) * 180 / h
            coast = land[y, x] and not (land[max(0, y - 1), x] and land[min(h - 1, y + 1), x] and land[y, (x - 1) % w] and land[y, (x + 1) % w])
            near_land = (not land[y, x]) and (land[max(0, y - 1), x] or land[min(h - 1, y + 1), x] or land[y, (x - 1) % w] or land[y, (x + 1) % w])
            if land[y, x]:
                c = (64, 150, 70) if (x + y) % 3 else (58, 138, 66)
                if abs(lat) > 58: c = (150, 190, 150)                                  # the cold north
                if any(a <= lon <= b and c0 <= lat <= d for a, c0, b, d in DESERTS): c = (176, 170, 96) if (x * 3 + y) % 4 else (164, 158, 88)
                if coast: c = (96, 178, 86)
                c = tuple(max(0, min(255, v + rng.randint(-6, 6))) for v in c)
            else:
                c = (36, 92, 176) if (x + y * 2) % 5 else (32, 84, 166)
                if near_land: c = (60, 130, 205)                                       # the shallow water
                c = tuple(max(0, min(255, v + rng.randint(-5, 5))) for v in c)
            if abs(lat) > 76:                                                          # the ice of the poles
                c = (236, 242, 250) if rng.random() < 0.85 else (200, 214, 232)
            px[x, y] = c + (255,)
    for _ in range(70):                                                                # some white clouds: small blocks
        cx, cy = rng.randint(0, w - 1), rng.randint(4, h - 5); n = rng.randint(2, 5)
        for k in range(n):
            x, y = (cx + k) % w, cy + rng.choice((0, 0, 1))
            px[x, y] = (244, 248, 252, 255) if rng.random() < 0.8 else (214, 226, 240, 255)
    im.save(path)

def make_shade(path, size=320):
    """The overlay of the earth: the disc is darker at the lower right (the sun is at the upper left) with a soft light spot, and a thin glow around it."""
    s = size
    im = Image.new('RGBA', (s, s), (0, 0, 0, 0)); px = im.load()
    r = s * 0.5 * 0.8125                      # the earth is drawn at EARTH_SIZE in an overlay of s: radius of the disc in px
    cx = cy = s / 2.0
    for y in range(s):
        for x in range(s):
            dx, dy = (x + 0.5 - cx) / r, (y + 0.5 - cy) / r
            d = math.hypot(dx, dy)
            if d <= 1.0:
                light = (-dx * 0.55 - dy * 0.55 + 1.0) / 2.0          # 1 at the upper left, 0 at the lower right
                dark = max(0.0, 0.72 - light) * 1.15
                alpha = min(0.78, dark + (d ** 6) * 0.25)
                px[x, y] = (6, 10, 40, int(alpha * 255))
                if light > 0.82 and d < 0.8: px[x, y] = (255, 255, 255, int((light - 0.82) * 220))
            elif d <= 1.022:
                px[x, y] = (8, 14, 48, 235)                                # a dark rim: the earth is seen against a bright sky too
            elif d <= 1.09:
                glow = (1.09 - d) / 0.09
                px[x, y] = (150, 200, 255, int(glow * glow * 150))
    im.save(path)

def make_plate(path):
    """The plate behind the name of a leader: the translucent navy of the HUDs, no gold line (240 x 28)."""
    w, h = 240, 28
    im = Image.new('RGBA', (w, h), (16, 24, 48, 215)); px = im.load()
    for x in range(w):
        px[x, 0] = (60, 74, 120, 255)
    im.save(path)

def make_background(path):
    """The summit at dusk: a stepped (dithered) sky gradient from deep blue to orange, faint stars, a glow behind the mountains and three layers of mountain
    silhouettes. Drawn in 256 x 192 and scaled up 4x (nearest) for the blocky look."""
    rng = random.Random(3)
    w, h = W // 4, H // 4
    im = Image.new('RGBA', (w, h)); px = im.load()
    bands = [(18, 22, 58), (28, 28, 76), (46, 34, 92), (72, 42, 102), (108, 52, 104), (150, 66, 98), (196, 90, 84), (232, 128, 76), (250, 170, 90)]
    horizon = int(h * 0.64)
    for y in range(h):
        t = min(1.0, y / float(horizon)) ** 1.15 * (len(bands) - 1)
        k = int(t); f = t - k
        for x in range(w):
            dither = ((x + y) % 2) * 0.22 + (y % 2) * 0.12                   # ordered dither between two neighbour bands
            b = bands[min(len(bands) - 1, k + (1 if f + dither - 0.17 > 0.5 else 0))]
            px[x, y] = b + (255,)
    for _ in range(70):                                                      # stars, only in the upper sky
        x, y = rng.randint(0, w - 1), rng.randint(0, int(h * 0.42))
        c = rng.choice(((255, 255, 255), (200, 210, 255), (255, 236, 190)))
        px[x, y] = c + (255,)
    def ridge(base, amp, seed, colour, rough):
        r = random.Random(seed)
        phases = [(r.uniform(0, 6.28), r.uniform(0.6, 1.4)) for _ in range(4)]
        for x in range(w):
            v = 0.0
            for n, (ph, mul) in enumerate(phases):
                v += math.sin(x * 0.045 * (n + 1) * mul + ph) / (n + 1.2)
            top = int(base - amp * (0.5 + 0.5 * v / 1.6) + r.randint(-rough, rough))
            for y in range(max(0, top), h):
                shade = 1.0 - 0.10 * ((y - top) / float(h - top + 1))
                px[x, y] = tuple(int(c * shade) for c in colour) + (255,)
    ridge(h * 0.72, 30, 11, (84, 48, 100), 1)                                # the far mountains
    ridge(h * 0.80, 30, 23, (58, 36, 86), 1)
    ridge(h * 0.89, 28, 37, (32, 22, 58), 1)                                 # the near ones, the darkest
    im = im.resize((W, H), Image.NEAREST)
    im.save(path)

def make_background_game(path, clouds_path):
    """Option B: the backdrop of the game itself (the layers of textures/background: sky, mountains, hills, meadow) as one image, and its cloud
    layer as the scrolling clouds, so that the menu is the same world as the game."""
    d = os.path.dirname(path) + '/../background/'
    o = None
    for n in ('sky', 'mountains', 'hills', 'meadow'):
        im = Image.open(d + 'bg_%s.png' % n).convert('RGBA')
        o = im if o is None else Image.alpha_composite(o, im)
    o.save(path)
    Image.open(d + 'bg_clouds.png').convert('RGBA').save(clouds_path)

def make_background_hall(path):
    """Option C: the world summit hall. A navy wall with pilasters and a wood wainscot, the flags of the four countries hanging at the sides, a warm light behind
    the earth, a dark wood floor and the big round table (an ellipse) that the leaders sit behind. 256 x 192 scaled up 4x (nearest)."""
    from PIL import ImageDraw
    w, h = W // 4, H // 4
    im = Image.new('RGBA', (w, h), (0, 0, 0, 255)); d = ImageDraw.Draw(im)
    GOLD, GOLD_D = (232, 190, 70), (150, 112, 40)
    wall_y = int(h * 0.60)                                                  # the floor starts here
    for y in range(wall_y):                                                 # the wall: a gradient with the stepped look
        t = y / float(wall_y)
        c = (int(26 + 14 * t), int(34 + 16 * t), int(70 + 22 * t))
        d.line([(0, y), (w, y)], fill=c + (255,))
    for x in range(0, w, 32):                                               # panels between the pilasters
        d.rectangle([x + 5, 14, x + 26, wall_y - 26], fill=(34, 46, 88), outline=(52, 66, 112))
        d.rectangle([x + 8, 17, x + 23, wall_y - 29], outline=(30, 40, 78))
    for x in range(0, w + 1, 32):                                           # pilasters
        d.rectangle([x - 2, 0, x + 2, wall_y], fill=(58, 72, 120)); d.line([(x - 2, 0), (x - 2, wall_y)], fill=(78, 94, 146)); d.line([(x + 2, 0), (x + 2, wall_y)], fill=(30, 40, 78))
    d.rectangle([0, 6, w, 8], fill=GOLD_D); d.line([(0, 6), (w, 6)], fill=GOLD)       # the cornice
    wains = wall_y - 26                                                     # the wainscot: dark wood panels with a gold rail
    d.rectangle([0, wains, w, wall_y], fill=(64, 40, 38))
    d.line([(0, wains), (w, wains)], fill=GOLD); d.line([(0, wains + 1), (w, wains + 1)], fill=GOLD_D)
    for x in range(0, w, 16):
        d.rectangle([x + 2, wains + 5, x + 13, wall_y - 3], fill=(50, 30, 30), outline=(86, 56, 50))
    glow = Image.new('RGBA', (w, h), (0, 0, 0, 0)); gp = glow.load()       # the warm light behind the earth
    cx, cy, rad = 128.0, 104.0, 104.0
    for y in range(h):
        for x in range(w):
            dd = math.hypot((x - cx) * 0.8, y - cy) / rad
            if dd < 1.0: gp[x, y] = (255, 214, 140, int(((1.0 - dd) ** 1.6) * 110) // 8 * 8)
    im = Image.alpha_composite(im, glow); d = ImageDraw.Draw(im)
    for y in range(wall_y, h):                                              # the floor: dark wood planks that get lighter to the front, perspective-free
        t = (y - wall_y) / float(h - wall_y)
        base = (int(38 + 22 * t), int(26 + 14 * t), int(30 + 12 * t))
        d.line([(0, y), (w, y)], fill=base + (255,))
        if (y - wall_y) % 7 == 0: d.line([(0, y), (w, y)], fill=tuple(max(0, c - 10) for c in base) + (255,))
    rng = random.Random(4)
    for x in range(0, w, 11):
        for y in range(wall_y, h, 7):
            if rng.random() < 0.5: d.line([(x + (y // 7) % 3 * 3, y), (x + (y // 7) % 3 * 3, y + 6)], fill=(30, 20, 24, 255))
    # the table
    tx, ty, rx, ry = 128, 150, 100, 21
    d.ellipse([tx - rx, ty - ry + 6, tx + rx, ty + ry + 6], fill=(54, 32, 24))               # the thickness of the table
    d.ellipse([tx - rx, ty - ry + 3, tx + rx, ty + ry + 3], fill=(86, 52, 36))
    d.ellipse([tx - rx, ty - ry, tx + rx, ty + ry], fill=(150, 98, 58), outline=(196, 140, 80))
    d.ellipse([tx - rx + 5, ty - ry + 3, tx + rx - 5, ty + ry - 3], fill=(26, 56, 100), outline=GOLD_D)
    d.ellipse([tx - rx + 9, ty - ry + 5, tx + rx - 9, ty + ry - 5], outline=(44, 80, 130))
    for k in range(-3, 4):                                                   # the lines of a map on the table: the meridians
        d.line([(tx + k * 24, ty - ry + 6), (tx + int(k * 20), ty + ry - 6)], fill=(36, 70, 120))
    d.line([(tx - rx + 10, ty), (tx + rx - 10, ty)], fill=(36, 70, 120))
    d.rectangle([tx - 7, ty - ry + 3, tx + 7, ty - 4], fill=GOLD_D); d.rectangle([tx - 4, ty - 12, tx + 4, ty - 4], fill=GOLD)   # the stand of the earth
    def flag(x, kind):
        top, fw, fh = 14, 14, 24
        d.rectangle([x - 2, top - 3, x + fw + 1, top - 2], fill=GOLD); d.rectangle([x - 3, top - 4, x - 2, top - 1], fill=GOLD); d.rectangle([x + fw + 1, top - 4, x + fw + 2, top - 1], fill=GOLD)
        for yy in range(fh):
            for xx in range(fw):
                if kind == 'us':
                    c = (200, 40, 52) if (yy // 2) % 2 == 0 else (244, 244, 248)
                    if xx < 7 and yy < 12: c = (40, 60, 140); c = (244, 244, 248) if (xx % 2 == 1 and yy % 3 == 1) else c
                elif kind == 'ru': c = (244, 244, 248) if yy < 8 else ((40, 80, 180) if yy < 16 else (210, 40, 48))
                elif kind == 'ir':                                                   # green, white, red and a small red emblem in the middle
                    c = (36, 140, 70) if yy < 8 else ((244, 244, 248) if yy < 16 else (210, 40, 48))
                    if 6 <= xx <= 7 and 10 <= yy <= 13 or (xx in (5, 8) and yy in (11, 12)): c = (210, 40, 48)
                    if yy in (7, 16) and xx % 2 == 0: c = (244, 244, 248)                   # the white border marks of the stripes
                elif kind == 'cn':
                    c = (206, 36, 40)
                    if (2 <= xx <= 5 and 3 <= yy <= 6) or (3 <= xx <= 4 and 2 <= yy <= 7): c = (255, 222, 60)
                    if (xx, yy) in ((8, 2), (9, 4), (9, 6), (8, 8)): c = (255, 222, 60)
                else:
                    c = (244, 244, 248)
                    if 4 <= xx <= 6 or 9 <= yy <= 11: c = (0, 70, 160)
                if xx % 5 == 4: c = tuple(int(v * 0.88) for v in c)                      # the folds of the cloth
                im.putpixel((x + xx, top + yy), c + (255,))
        d.polygon([(x, top + fh), (x + fw - 1, top + fh), (x + fw // 2, top + fh + 3)], fill=(150, 112, 40))
    for x, kind in ((4, 'us'), (22, 'ru'), (40, 'ir'), (w - 46, 'cn'), (w - 22, 'fi')): flag(x, kind)
    im = im.resize((W, H), Image.NEAREST); im.save(path)

def make_clouds(path):
    """A band of dusk clouds that tiles horizontally (it scrolls), 256 x 48 scaled up 4x: pink-white tops, purple undersides."""
    rng = random.Random(8)
    w, h = 256, 48
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); px = im.load()
    for _ in range(7):
        cx, cy = rng.randint(0, w - 1), rng.randint(14, h - 14)
        rw, rh = rng.randint(22, 46), rng.randint(5, 9)
        for dy in range(-rh, rh + 1):
            span = int(rw * math.sqrt(max(0.0, 1.0 - (dy / float(rh)) ** 2)) * (0.75 + 0.25 * rng.random()))
            for dx in range(-span, span + 1):
                x, y = (cx + dx) % w, cy + dy
                if not 0 <= y < h: continue
                top = dy < -rh * 0.1
                c = (255, 206, 190) if top and dy < -rh * 0.5 else ((236, 160, 168) if top else (140, 84, 140))
                px[x, y] = c + (215,)
    im = im.resize((w * 4, h * 4), Image.NEAREST)
    im.save(path)

# --- the resources -----------------------------------------------------------------------------------------------------------------------------
def build(d, out):
    tex = os.path.join(d, 'textures/menu'); os.makedirs(tex, exist_ok=True)
    make_earth(os.path.join(tex, 'earth.png')); make_plate(os.path.join(tex, 'plate.png')); make_shade(os.path.join(tex, 'shade.png'))
    if BACKGROUND == 'dusk':
        make_background(os.path.join(tex, 'background.png')); make_clouds(os.path.join(tex, 'clouds.png'))
    elif BACKGROUND == 'hall':
        make_background_hall(os.path.join(tex, 'background.png'))
    else:
        make_background_game(os.path.join(tex, 'background.png'), os.path.join(tex, 'clouds.png'))
    build_title.set_style(os.environ.get('MENU_TITLE', 'marble'))             # 'marble' (gold rimmed cream marble) or 'stone' (the grey first version)
    tw, th = build_title.build(d, None, block=8, pad=14, name='title_menu.png')
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    clouds = [m for m in content['materials'] if m['id'] == 'SSBgClouds'][0]
    cannon = [e for e in content['entities'] if e['resource_name'] == 'Left Cannon'][0]
    marker = [e for e in content['entities'] if e['id'] == 'SSCannonMarker'][0]
    game_scene = [s for s in content['scenes'] if s['resource_name'] == 'Game Scene'][0]

    def material(mid, name, fname, transparent, repeat_x=False, velocity=0.0):
        m = cp(clouds)
        m.update({'id': mid, 'resource_id': mid, 'name': name, 'resource_name': name, 'surface': 'Transparent' if transparent else 'Opaque',
                  'texture_wrap_x': 'Repeat' if repeat_x else 'Clamp', 'texture_wrap_y': 'Clamp'})
        m['flags'].update({'Lighting': False, 'Fog': False, 'Bloom': False})
        m['uniforms'] = [{'name': 'kBaseColor', 'value': {'a': 1.0, 'b': 1.0, 'g': 1.0, 'r': 1.0}},
                         {'name': 'kTextureScale', 'value': {'x': 1.0, 'y': 1.0}},
                         {'name': 'kTextureVelocity', 'value': {'x': velocity, 'y': 0.0, 'z': 0.0}}]
        tm = m['texture_maps'][0]; tm['id'] = mid + 'Map'; m['active_texture_map'] = tm['id']
        tm['textures'][0].update({'id': mid + 'Tex', 'name': fname[:-4], 'file': 'ws://textures/menu/' + fname})
        return m
    materials = [material('SSMenuEarthMat', 'Menu Earth Material', 'earth.png', False, True, SPIN),
                 material('SSMenuShadeMat', 'Menu Earth Shade Material', 'shade.png', True),
                 material('SSMenuBgMat', 'Menu Background Material', 'background.png', False),
                 material('SSMenuCloudsMat', 'Menu Clouds Material', 'clouds.png', True, True, -0.006),
                 material('SSMenuPlateMat', 'Menu Name Plate Material', 'plate.png', True),
                 material('SSMenuTitleMat', 'Menu Title Material', 'title_menu.png', True)]

    def sprite_node(cid, name, pos, size, mat_id, layer, drawable=None, depth=None, light=False):
        n = cp([n for n in cannon['nodes'] if n['name'] == 'base'][0])
        n.update({'class': cid, 'name': name, 'position': {'x': float(pos[0]), 'y': float(pos[1])}, 'size': {'x': float(size[0]), 'y': float(size[1])}})
        di = n['drawable_item']; di['material'] = mat_id; di['layer'] = layer; di['flags']['EnableLight'] = light; di['flags']['EnableFog'] = False
        di['flags']['PP_EnableBloom'] = False
        if drawable: di['drawable'] = drawable
        if depth: di['depth'] = float(depth)
        return n

    plain = lambda: cp(marker['nodes'][0])
    def entity(eid, title, nodes, tracks=None, idle=''):
        e = cp(marker)
        root = plain(); root['class'] = eid + 'Root'; root['name'] = 'root'
        nodes = [root] + nodes
        e.update({'id': eid, 'resource_id': eid, 'name': title, 'resource_name': title, 'nodes': nodes, 'tracks': tracks or [], 'idle_track': idle, 'script_file': ''})
        e['flags'].update({'UpdateEntity': False, 'TickEntity': False})
        e['render_tree'] = {'children': [{'children': [{'node': {'id': n['class']}} for n in nodes[1:]], 'node': {'id': root['class']}}], 'node': None}
        return e
    entities = []
    entities.append(entity('SSMenuEarth', 'Menu Earth', [sprite_node('MenuEarthSph001', 'Earth', (0, 0), (EARTH_SIZE, EARTH_SIZE), 'SSMenuEarthMat', 1, '_sphere', EARTH_SIZE)]))
    entities.append(entity('SSMenuShade', 'Menu Earth Shade', [sprite_node('MenuShade00001', 'Shade', (0, 0), (320, 320), 'SSMenuShadeMat', 2)]))
    entities.append(entity('SSMenuTitle', 'Menu Title', [sprite_node('MenuTitle00001', 'Title', (0, 0), (tw, th), 'SSMenuTitleMat', 3)]))
    if BACKGROUND != 'hall': entities.append(entity('SSMenuClouds', 'Menu Clouds', [sprite_node('MenuClouds0001', 'Clouds', (0, 0), (W, 192 if BACKGROUND == 'dusk' else H), 'SSMenuCloudsMat', 0)]))
    entities.append(entity('SSMenuBackground', 'Menu Background', [sprite_node('MenuBg0000001', 'Background', (0, 0), (W, H), 'SSMenuBgMat', 0)]))

    # the leader: an icon for every leader (the one of the leader is shown by the script), a name under it. The icons blink now and then (idle track).
    nodes = []
    for k, leader in enumerate(LEADERS):
        n = sprite_node('MenuLdrIcon%d001' % k, 'Icon' + leader, (0, 0), (ICON * ICON_SCALE, ICON * ICON_SCALE), 'SSLeaderIconsMat', 4)
        n['drawable_item']['material_params'] = [{'name': 'active_texture_map', 'value': 'SSLdrMap' + leader + 'Idle'}]
        n['drawable_item']['flags']['VisibleInGame'] = (k == 0)
        nodes.append(n)
    name_node = {
        'class': 'MenuLdrName0001', 'flags': {'LockedInEditor': False, 'VisibleInEditor': True}, 'name': 'Name', 'position': {'x': 0.0, 'y': ICON * ICON_SCALE / 2.0 + 22.0},
        'rotation': 0.0, 'scale': {'x': 1.0, 'y': 1.0}, 'size': {'x': 300.0, 'y': 26.0}, 'tag': '',
        'text_item': {'coordinate_space': 'Scene',
                      'flags': {'BlinkText': False, 'DepthTest': False, 'EnableFog': False, 'EnableLight': False, 'PP_EnableBloom': False, 'StaticContent': False,
                                'UnderlineText': False, 'VisibleInGame': True},
                      'font_name': 'app://fonts/AtariFontFullVersion.ttf', 'font_size': 16, 'horizontal_align': 'Center', 'layer': 5, 'line_height': 1.25,
                      'raster_height': 26, 'raster_width': 300, 'render_rotation': {'x': 0.0, 'y': 0.0, 'z': 0.0}, 'render_translation': {'x': 0.0, 'y': 0.0, 'z': 0.0},
                      'text': 'LEADER', 'text_color': {'a': 1.0, 'b': 0.84, 'g': 0.93, 'r': 0.97}, 'vertical_align': 'Center'}}
    plate = sprite_node('MenuLdrPlate001', 'Plate', (0, ICON * ICON_SCALE / 2.0 + 22.0 + 1.0), (240, 28), 'SSMenuPlateMat', 4)
    nodes.append(plate)
    nodes.append(name_node)
    def trig(tid, node, time, cycle_id):
        return {'trigger-flags': {'Enabled': True}, 'trigger-id': tid, 'trigger-name': cycle_id, 'trigger-target-node-id': node['class'], 'trigger-time': time,
                'trigger-timeline-id': 'MenuLdrTl' + node['class'], 'trigger-type': 'RunSpriteCycle',
                'trigger-parameters': [{'trigger-param-name': 'sprite-cycle-id', 'trigger-param-value': cycle_id}, {'trigger-param-name': 'sprite-cycle-delay', 'trigger-param-value': 0.0}]}
    length = 7.3; triggers = []
    for when, cycle in ((2.1, 'Blink'), (4.9, 'Blink'), (5.2, 'Blink'), (6.4, 'Special')):
        for leader, node in zip(LEADERS, nodes):
            triggers.append(trig('MenuLdrTrg%03d' % len(triggers), node, when / length, 'SSLdrMap' + leader + cycle))
    track = {'id': 'MenuLdrIdle001', 'name': 'Idle', 'duration': length, 'delay': 0.0, 'looping': True, 'triggers': triggers, 'animators': []}
    entities.append(entity('SSMenuLeader', 'Menu Leader', nodes, [track], track['id']))
    hint = cp(name_node)
    hint.update({'class': 'MenuHint0000001', 'name': 'Hint', 'position': {'x': 0.0, 'y': 0.0}, 'size': {'x': 700.0, 'y': 26.0}})
    hint['text_item'].update({'text': 'ARROWS: CHOOSE    ENTER: PLAY    F1: CREDITS    ESC: QUIT', 'raster_width': 700, 'raster_height': 26, 'font_name': 'app://fonts/orbitron-medium.otf',
                              'font_size': 12, 'text_color': {'a': 1.0, 'r': 0.8, 'g': 0.84, 'b': 0.94}})
    entities.append(entity('SSMenuHint', 'Menu Hint', [hint]))

    # the scene
    scene = cp(game_scene)
    scene.update({'id': 'SSMenuScene', 'resource_id': 'SSMenuScene', 'name': 'Menu Scene', 'resource_name': 'Menu Scene', 'tilemap': '', 'script_file': 'SSMenuScript'})
    marker_node = [n for n in game_scene['nodes'] if n['entity'] == 'SSCannonMarker'][0]
    scene_nodes = []
    def node(nid, name, entity_id, pos, layer):
        n = cp(marker_node); n.update({'entity': entity_id, 'id': nid, 'name': name, 'render_layer': int(math.ceil(layer)) + (1 if layer >= 1 else 0), 'position': {'x': float(pos[0]), 'y': float(pos[1])}})
        scene_nodes.append(n)
    node('MenuScnBg00001', 'Background', 'SSMenuBackground', (W / 2.0, H / 2.0), 0)
    if BACKGROUND != 'hall': node('MenuScnClouds01', 'Clouds', 'SSMenuClouds', (W / 2.0, 405.0 if BACKGROUND == 'dusk' else H / 2.0), 0.5)
    node('MenuScnEarth01', 'MenuEarth', 'SSMenuEarth', EARTH_CENTRE, 1)
    node('MenuScnShade01', 'EarthShade', 'SSMenuShade', EARTH_CENTRE, 2)
    node('MenuScnTitle01', 'MenuTitle', 'SSMenuTitle', (W / 2.0, 18.0 + th / 2.0), 2)
    for k, angle in enumerate(ARC_ANGLES):
        r = ARC_RADII[k]
        pos = (EARTH_CENTRE[0] + r * math.cos(math.radians(angle)), EARTH_CENTRE[1] + r * math.sin(math.radians(angle)))
        node('MenuScnLdr%d0001' % k, 'MenuLeader%d' % k, 'SSMenuLeader', pos, 2)
    node('MenuScnHint0001', 'MenuHint', 'SSMenuHint', (W / 2.0, 742.0), 4)
    scene['nodes'] = scene_nodes
    scene['render_tree'] = {'children': [{'node': {'id': n['id']}} for n in scene_nodes], 'node': None}

    # no UI: the leaders are the buttons (hover chooses, a click or Enter starts the game, Escape quits)
    script = {'id': 'SSMenuScript', 'name': 'Menu', 'owner': '', 'resource_id': 'SSMenuScript', 'resource_name': 'Menu', 'resource_ver': 1, 'type': 'Unspecified',
              'uri': 'ws://lua/SSMenuScript.lua'}
    json.dump({'materials': materials, 'entities': entities, 'scenes': [scene], 'scripts': [script]}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2])
