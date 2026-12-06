#!/usr/bin/env python3
"""Splits the original sky texture (art/orig/bg_sky_orig.png) into
  textures/background/bg_sky.png     the gradient only (the clouds are painted over with the gradient)
  textures/background/bg_clouds.png  the clouds only, transparent, tiles seamlessly in x
and writes the import JSON for the 'Background Clouds' material and the 'Background' entity
with a new Clouds node between the sky and the far mountains.

The cloud layer scrolls with the material's kTextureVelocity uniform; the material wraps in x.

usage: split_sky.py <baller-dir> <out-json>
"""
import sys, os, json, random
from PIL import Image

CLOUD_COLOURS = {(247, 250, 253), (211, 225, 240)}
DITHER_PERIOD = 8             # the gradient dither repeats every 8 pixels, the first 8 columns have no clouds
SCROLL = (-0.006, 0.0, 0.0)   # texture units per second, drifts to the right (1024 px in ~170 s)

# Which cloud goes to which layer and where it is placed. The clouds are identified by the top left
# corner of the cloud in the original texture, the placement is the new top left corner. The clouds are
# gathered into a band around the snow peaks of the far mountains (peaks at y ~ 250-350).
# back:  behind the far mountains, the peaks cover them a bit. Tinted blue a little (BACK_TINT) as they are further away.
# front: in front of the far mountains, but behind the hills. Above the peaks, and one passing in front of the centre peaks.
BACK_CLOUDS  = [((244, 252), (244, 252)), ((956, 228), (956, 262))]
# The big cloud (476, 136) is two ellipses on top of each other, just like (84, 76). To break the pattern
# it is split in two (optional third value: the rows of the original that are used): the long ellipse
# on its own, and the short one as a separate cloud above the centre peaks.
FRONT_CLOUDS = [((84, 76), (84, 201)),
                ((476, 136), (476, 296), (168, 10000)),
                ((476, 136), (522, 236), (0, 168))]
# Round, puffy clouds to vary the elliptical shapes of the originals. Built from overlapping circles with a
# flat bottom on a grid of 4 px cells. spec name -> circles (x offset of the centre in cells, radius in cells).
PUFFS = {
    'A': [(-7, 4), (-1, 6), (6, 5), (12, 3)],
    'B': [(-3, 3), (1, 4), (5, 3)],
    'C': [(-9, 3), (-4, 5), (2, 6), (8, 4), (13, 3)],
}
# spec name, (x of the centre, y of the flat bottom) in the texture
BACK_PUFFS  = [('B', (712, 326)), ('C', (520, 346))]
FRONT_PUFFS = [('A', (880, 254))]
BACK_TINT = ((150, 185, 230), 0.30)             # (colour to blend towards, amount)

# Layer name -> (material id, file, scroll velocity in texture units per second). The clouds are very
# far away so they move very slowly; the front layer is a bit closer and moves a little faster.
LAYERS = [
    ('Clouds',       'SSBgClouds',      'bg_clouds.png',       (-0.0010, 0.0, 0.0)),
    ('Clouds Front', 'SSBgCloudsFront', 'bg_clouds_front.png', (-0.0020, 0.0, 0.0)),
]

CELL = 4
def puffy(circles):
    """Pixels of a round cloud, relative to the middle of the flat bottom (y < 0 is up).
    The two bottom rows of cells are shaded like the bottom of the elliptical clouds."""
    top = max(r for _, r in circles) * 2
    out = {}
    for gy in range(-top, 0):
        for gx in range(-40, 41):
            if not any((gx + 0.5 - cx) ** 2 + (gy + 0.5 + r) ** 2 <= r * r for cx, r in circles):
                continue
            colour = (211, 225, 240) if gy >= -2 else (247, 250, 253)
            for py in range(CELL):
                for pxl in range(CELL):
                    out[(gx * CELL + pxl, gy * CELL + py)] = colour
    return out

def flood(px, w, h, start, colours):
    seen = {start}; stack = [start]
    while stack:
        x, y = stack.pop()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in seen and px[nx, ny] in colours:
                seen.add((nx, ny)); stack.append((nx, ny))
    return seen

def split(d):
    src = Image.open(os.path.join(d, 'art', 'orig', 'bg_sky_orig.png')).convert('RGB')
    w, h = src.size
    px = src.load()
    sky = src.copy(); spx = sky.load()
    for y in range(h):
        for x in range(w):
            if px[x, y] in CLOUD_COLOURS:
                spx[x, y] = px[x % DITHER_PERIOD, y]
    # find the clouds: each cloud is a connected area, identified by its top left corner
    clouds = {}
    done = set()
    for y in range(h):
        for x in range(w):
            if px[x, y] in CLOUD_COLOURS and (x, y) not in done:
                pts = flood(px, w, h, (x, y), CLOUD_COLOURS)
                done |= pts
                clouds[(min(p[0] for p in pts), min(p[1] for p in pts))] = pts

    def draw(img, items, puffs, tint=None):
        ipx = img.load()
        def colour(c):
            if tint is None: return c + (255,)
            t, k = tint
            return tuple(int(c[i] * (1 - k) + t[i] * k) for i in range(3)) + (255,)
        for item in items:
            k, (nx, ny) = item[0], item[1]
            rows = item[2] if len(item) > 2 else (0, 10000)
            dx, dy = nx - k[0], ny - k[1]
            pts = [p for p in clouds[k] if rows[0] <= p[1] < rows[1]]
            for (x, y) in pts:
                ipx[(x + dx) % w, y + dy] = colour(px[x, y])
            # a cloud that is cut by the right edge of the texture: mirror it around the edge so
            # that the right half wraps around to the left side
            if dx == 0 and any(x == w - 1 for x, y in pts):
                for (x, y) in pts:
                    mx = (2 * w - 1 - x) % w
                    if ipx[mx, y + dy][3] == 0: ipx[mx, y + dy] = colour(px[x, y])
        for (name, (cx, base)) in puffs:
            for (ox, oy), c in puffy(PUFFS[name]).items():
                ipx[(cx + ox) % w, base + oy] = colour(c)
    back = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    front = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    draw(back, BACK_CLOUDS, BACK_PUFFS, BACK_TINT)
    draw(front, FRONT_CLOUDS, FRONT_PUFFS)
    sky.save(os.path.join(d, 'textures', 'background', 'bg_sky.png'))
    back.save(os.path.join(d, 'textures', 'background', 'bg_clouds.png'))
    front.save(os.path.join(d, 'textures', 'background', 'bg_clouds_front.png'))

def rid(rng, n=10):
    a = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
    return ''.join(rng.choice(a) for _ in range(n))

def build_json(d, out):
    rng = random.Random(56)
    content = json.load(open(os.path.join(d, 'content.json')))
    sky_mat = [m for m in content['materials'] if m['resource_name'] == 'Background Sky'][0]
    meadow = [m for m in content['materials'] if m['resource_name'] == 'Background Meadow'][0]
    mats = []
    for name, mid, fname, vel in LAYERS:
        # copy of the meadow (transparent) with the sky tint and a scroll velocity
        mat = json.loads(json.dumps(meadow))
        title = 'Background ' + name
        mat.update({'id': mid, 'resource_id': mid, 'name': title, 'resource_name': title})
        tm = mat['texture_maps'][0]; tm['id'] = mid + 'Map'; mat['active_texture_map'] = tm['id']
        tm['textures'][0].update({'id': mid + 'Tex', 'name': fname[:-4], 'file': 'ws://textures/background/' + fname})
        mat['texture_wrap_x'] = 'Repeat'
        mat['flags']['Static'] = False
        uniforms = [u for u in sky_mat['uniforms'] if u['name'] == 'kBaseColor']
        uniforms.append({'name': 'kTextureScale', 'value': {'x': 1.0, 'y': 1.0}})
        uniforms.append({'name': 'kTextureVelocity', 'value': {'x': vel[0], 'y': vel[1], 'z': vel[2]}})
        mat['uniforms'] = uniforms
        mats.append(mat)

    ent = json.loads(json.dumps([e for e in content['entities'] if e['resource_name'] == 'Background'][0]))
    sky = [n for n in ent['nodes'] if n['name'] == 'Sky'][0]
    old = {n['name']: n['class'] for n in ent['nodes'] if n['name'].startswith('Clouds')}
    ent['nodes'] = [n for n in ent['nodes'] if not n['name'].startswith('Clouds')]
    draw_order = ['Sky', 'Clouds', 'Far Mountains', 'Clouds Front', 'Hills', 'Meadow']
    for (name, mid, fname, vel) in LAYERS:
        n = json.loads(json.dumps(sky))
        n['class'] = old.get(name) or rid(rng); n['name'] = name
        n['drawable_item']['material'] = mid
        ent['nodes'].append(n)
    by_name = {n['name']: n for n in ent['nodes']}
    for i, name in enumerate(draw_order):
        by_name[name]['drawable_item']['layer'] = i
    ent['nodes'] = [ent['nodes'][0]] + [by_name[n] for n in draw_order] + [n for n in ent['nodes'][1:] if n['name'] not in draw_order]
    ent['render_tree']['children'][0]['children'] = [{'node': {'id': by_name[n]['class']}} for n in draw_order]
    json.dump({'materials': mats, 'entities': [ent]}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    split(sys.argv[1])
    build_json(sys.argv[1], sys.argv[2])
