#!/usr/bin/env python3
"""Builds the icon of a destroyed cannon for the cannon panel (textures/cannon/cannon_destroyed.png, 32 x 22 art px like cannon_base.png, drawn at 2x) and the
updated 'Cannon Panel' entity: a new node IconDestroyed (hidden, the game script shows it instead of IconBase and IconBarrel when the cannon in turn is
destroyed) with the material 'Cannon Destroyed'.

usage: build_cannon_destroyed.py <baller-dir> <out-json> [preview.png]
"""
import sys, os, json, math, random
from PIL import Image, ImageDraw

WOOD = [(59, 36, 20), (91, 58, 33), (124, 82, 48), (154, 106, 64)]
METAL = [(28, 28, 34), (47, 47, 56), (74, 74, 86), (110, 110, 124), (164, 164, 180)]
GOLD = [(122, 90, 20), (184, 138, 28), (240, 192, 64)]

def make(path):
    rng = random.Random(7)
    w, h = 32, 22
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); px = im.load()
    def put(x, y, c):
        if 0 <= x < w and 0 <= y < h: px[int(x), int(y)] = c + (255,)
    def line(x0, y0, x1, y1, c, thick=1):
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(n + 1):
            t = i / float(max(1, n)); x = x0 + (x1 - x0) * t; y = y0 + (y1 - y0) * t
            for k in range(thick): put(round(x), round(y) + k, c)
    for x in range(3, 29):                                        # the shadow on the ground
        put(x, 21, (28, 28, 34))
    # the wheel: a broken ring that lies against the ground, with spokes missing at the top right
    cx, cy, r = 9.0, 14.0, 6.5
    for a in range(0, 360, 4):
        if 300 < a or a < 40: continue                           # the gap
        for rr in (r, r - 1.0):
            put(cx + rr * math.cos(math.radians(a)), cy - rr * math.sin(math.radians(a)), WOOD[1] if rr == r else WOOD[2])
    for a in (70, 140, 215):                                      # the spokes that are left
        line(cx, cy, cx + (r - 1) * math.cos(math.radians(a)), cy - (r - 1) * math.sin(math.radians(a)), WOOD[0])
    for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)): put(cx + dx - 0.5, cy + dy - 0.5, METAL[3])     # the hub
    # the planks of the carriage, on the ground
    line(14, 19, 24, 17, WOOD[0], 3); line(14, 18, 24, 16, WOOD[2]); line(15, 19, 23, 17, WOOD[1])
    line(17, 20, 28, 20, WOOD[0]); line(17, 19, 27, 19, WOOD[1])
    line(4, 20, 8, 19, WOOD[1]); put(1, 20, WOOD[2]); put(2, 19, WOOD[1]); put(30, 19, WOOD[2]); put(29, 18, WOOD[3])    # splinters
    # the barrel: charred, thrown onto the planks and pointing up
    bx0, by0, bx1, by1 = 17.0, 16.0, 26.0, 8.0
    ang = math.atan2(by1 - by0, bx1 - bx0)
    nx, ny = -math.sin(ang), math.cos(ang)
    for i in range(0, 41):
        t = i / 40.0
        x = bx0 + (bx1 - bx0) * t; y = by0 + (by1 - by0) * t
        for k in range(-3, 4):
            c = METAL[1] if abs(k) < 3 else METAL[0]
            if k == -2: c = METAL[2]
            put(round(x + nx * k * 0.9), round(y + ny * k * 0.9), c)
    put(25, 7, METAL[0]); put(26, 7, METAL[0]); put(26, 8, METAL[0]); put(27, 8, METAL[1])           # the muzzle
    for x, y, c in ((21, 12, GOLD[1]), (22, 11, GOLD[2]), (21, 13, GOLD[0])): put(x, y, c)           # what is left of the gold band
    for _ in range(40):                                            # soot over the wood
        x, y = rng.randint(2, 29), rng.randint(9, 21)
        if px[x, y][3] and rng.random() < 0.5: put(x, y, METAL[0])
    for x, y, c in ((13, 20, (255, 140, 40)), (23, 19, (255, 200, 80)), (6, 19, (255, 120, 30))): put(x, y, c)      # embers
    for x, y, s, c in ((19, 6, 3, (96, 96, 108)), (16, 3, 3, (130, 130, 144)), (20, 1, 2, (164, 164, 180))):         # smoke
        for dy in range(s):
            for dx in range(s):
                if not (dx == s - 1 and dy == 0) and px[x + dx, y + dy][3] == 0: put(x + dx, y + dy, c)
    im.save(path)
    return im

def build(d, out, preview=None):
    path = os.path.join(d, 'textures/cannon/cannon_destroyed.png')
    im = make(path)
    if preview:
        bg = Image.new('RGBA', (64 * 4, 44 * 4), (14, 20, 44, 255))
        bg.alpha_composite(im.resize((32 * 8, 22 * 8), Image.NEAREST), (0, 20)); bg.save(preview)
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    mat = cp([m for m in content['materials'] if m['id'] == 'SSCannonBase'][0])
    mat.update({'id': 'SSCannonDestroyedMat', 'resource_id': 'SSCannonDestroyedMat', 'name': 'Cannon Destroyed', 'resource_name': 'Cannon Destroyed'})
    tm = mat['texture_maps'][0]; tm['id'] = 'SSCannonDestroyedMap'; mat['active_texture_map'] = tm['id']
    tm['textures'][0].update({'id': 'SSCannonDestroyedTex', 'name': 'cannon_destroyed', 'file': 'ws://textures/cannon/cannon_destroyed.png'})
    ent = cp([e for e in content['entities'] if e['resource_name'] == 'Cannon Panel'][0])
    ent['nodes'] = [n for n in ent['nodes'] if n['class'] != 'CnPnIcnDead01']
    base = [n for n in ent['nodes'] if n['name'] == 'IconBase'][0]
    node = cp(base)
    node.update({'class': 'CnPnIcnDead01', 'name': 'IconDestroyed'})
    node['drawable_item']['material'] = 'SSCannonDestroyedMat'
    node['drawable_item']['flags']['VisibleInGame'] = False
    ent['nodes'].insert(ent['nodes'].index(base) + 1, node)
    def add(tree):
        for ch in tree.get('children', []):
            if ch.get('node') and ch['node']['id'] == 'CnPnIcnBase':
                return False
        return True
    root = ent['render_tree']['children'][0]
    root['children'] = [c for c in root['children'] if c['node']['id'] != 'CnPnIcnDead01']
    i = [k for k, c in enumerate(root['children']) if c['node']['id'] == 'CnPnIcnBase'][0]
    root['children'].insert(i + 1, {'node': {'id': 'CnPnIcnDead01'}})
    json.dump({'materials': [mat], 'entities': [ent]}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
