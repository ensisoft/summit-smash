#!/usr/bin/env python3
"""Builds the foreground roads: a winding dirt road from the bottom of each castle foundation to the bottom edge of the
screen, narrow at the castle and wide at the bottom (perspective). Packed earth made of noise, close to the ground colours. Writes textures/props/road_left.png and road_right.png
(160x72 art pixels, drawn at 2x, i.e. 320x144 scene units) and an import JSON with the materials, the entities 'Road Left' and
'Road Right' (a root node with the sprite below it, the root is the top centre of the road) and the road nodes of the Game Scene
(Player_Road, Cpu_Road). The map script moves them to the bottom of the castle foundations.

usage: build_roads.py <baller-dir> <out-json>
"""
import sys, os, json, math, random
from PIL import Image

AW, AH, SCALE = 160, 72, 2            # art size, drawn at 2x -> 320x144 units
TOP_W, BOTTOM_W = 14, 30              # road width (art px) at the top and at the bottom
# palette: the same hues as the dirt of the terrain (about 91..107, 58..69, 33..39), a bit lighter and drier
ROAD = [(112, 76, 44), (123, 84, 49), (133, 92, 54), (143, 100, 59), (151, 107, 64)]
BUSH = [(38, 84, 38), (56, 112, 48), (82, 146, 60), (112, 176, 76)]   # the greens of the bushes of the terrain
PEBBLE_DARK, PEBBLE_LIGHT = (98, 66, 38), (166, 122, 80)

def centre_of(y, flip):
    t = y / (AH - 1.0)
    amp = 7 + 15 * t                                 # the swings grow towards the viewer
    return AW / 2.0 + amp * math.sin(2.0 * math.pi * t) * (-1 if flip else 1)   # one full S from the castle to the bottom

def centre_and_width(y, flip):
    t = y / (AH - 1.0)
    w = TOP_W + (BOTTOM_W - TOP_W) * t ** 1.25
    slope = (centre_of(y + 0.5, flip) - centre_of(y - 0.5, flip))
    # the width is measured across the road, in a row of pixels it is wider where the road runs sideways
    return centre_of(y, flip), w * math.sqrt(1.0 + slope * slope)

def value_noise(rng, w, h, cell):
    """Smooth value noise in [0,1], bilinear between random lattice points every <cell> pixels."""
    gw, gh = w // cell + 2, h // cell + 2
    grid = [[rng.random() for _ in range(gw)] for _ in range(gh)]
    def at(x, y):
        gx, gy = x / cell, y / cell
        x0, y0 = int(gx), int(gy); fx, fy = gx - x0, gy - y0
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        top = grid[y0][x0] * (1 - fx) + grid[y0][x0 + 1] * fx
        bot = grid[y0 + 1][x0] * (1 - fx) + grid[y0 + 1][x0 + 1] * fx
        return top * (1 - fy) + bot * fy
    return at

def draw_bush(px, cx, cy, r, rng):
    """A round bush with a dark rim, shaded from the top left."""
    for yy in range(int(cy - r - 1), int(cy + r + 2)):
        for xx in range(int(cx - r - 1), int(cx + r + 2)):
            if not (0 <= xx < AW and 0 <= yy < AH):
                continue
            dx, dy = (xx + 0.5 - cx) / r, (yy + 0.5 - cy) / (r * 0.9)
            d = math.hypot(dx, dy)
            if d > 1.0:
                continue
            lit = -(dx + dy) * 0.5                          # >0 towards the light
            if d > 0.78 and lit < 0.15:
                col = BUSH[0]                                # dark rim on the shaded side
            elif lit > 0.35 and rng.random() < 0.8:
                col = BUSH[3]
            elif lit > -0.1:
                col = BUSH[2]
            else:
                col = BUSH[1]
            px[xx, yy] = col + (255,)

def make_road(path, seed, flip):
    """A packed earth road, lighter than the dirt around it but from the same palette, made of noise (no stones, no outline)."""
    rng = random.Random(seed)
    im = Image.new('RGBA', (AW, AH), (0, 0, 0, 0))
    px = im.load()
    coarse, fine = value_noise(rng, AW, AH, 8), value_noise(rng, AW, AH, 3)
    for yy in range(AH):
        c, w = centre_and_width(yy, flip)
        half = w / 2.0
        for xx in range(AW):
            d = half - abs(xx + 0.5 - c)                 # distance inside the road edge, <0 outside
            if d < -1.0:
                continue
            n = 0.6 * coarse(xx, yy) + 0.4 * fine(xx, yy) + (rng.random() - 0.5) * 0.18
            if d < 3.0:                                    # the rim: breaks up into the dirt around it
                n -= (3.0 - d) * 0.16
            if d < 0.0 and rng.random() < 0.5:
                continue
            idx = max(0, min(len(ROAD) - 1, int(n * len(ROAD) * 1.15)))
            px[xx, yy] = ROAD[idx] + (255,)
    # green bushes line both sides of the road, bigger towards the viewer
    y = 3.0
    while y < AH - 1:
        t = y / (AH - 1.0)
        r = 2.0 + 3.2 * t + rng.random() * 1.2
        for side in (-1, 1):
            c, w = centre_and_width(int(y + rng.random() * 3 - 1), flip)
            bx = c + side * (w / 2.0 + r * 0.35 + rng.random() * 2.0)
            by = y + (rng.random() - 0.5) * 3
            draw_bush(px, bx, by, r, rng)
        y += r * (1.2 + rng.random() * 0.8)
    # a few pebbles and light specks on the road
    for _ in range(36):
        yy = rng.randrange(2, AH); c, w = centre_and_width(yy, flip)
        xx = int(c + (rng.random() - 0.5) * (w - 6))
        if 0 <= xx < AW and px[xx, yy][3]:
            px[xx, yy] = (PEBBLE_DARK if rng.random() < 0.6 else PEBBLE_LIGHT) + (255,)
    im.save(path)

def main(d, out):
    os.makedirs(os.path.join(d, 'textures/props'), exist_ok=True)
    make_road(os.path.join(d, 'textures/props/road_left.png'), 11, False)
    make_road(os.path.join(d, 'textures/props/road_right.png'), 29, True)
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    cannon = [e for e in content['entities'] if e['resource_name'] == 'Left Cannon'][0]
    hud = [e for e in content['entities'] if e['resource_name'] in ('Game HUD', 'Powder HUD', 'Player HUD', 'CPU HUD')][0]
    base_mat = [m for m in content['materials'] if m['resource_name'] == 'Cannon Base'][0]
    scene = cp([s for s in content['scenes'] if s['resource_name'] == 'Game Scene'][0])
    mats, ents = [], []
    for side, owner, x in (('Left', 'Player', 128.0), ('Right', 'Cpu', 896.0)):
        mid = 'SSRoad%sMat' % side
        mat = cp(base_mat)
        mat.update({'id': mid, 'resource_id': mid, 'name': 'Road %s Surface' % side, 'resource_name': 'Road %s Surface' % side})
        tm = mat['texture_maps'][0]; tm['id'] = mid + 'Map'; mat['active_texture_map'] = tm['id']
        tm['textures'][0].update({'id': mid + 'Tex', 'name': 'road_' + side.lower(), 'file': 'ws://textures/props/road_%s.png' % side.lower()})
        mats.append(mat)
        ent = cp(hud)
        root = ent['nodes'][0]; root['class'] = 'RoadRoot' + side[:1] + '01'
        spr = cp([n for n in cannon['nodes'] if n['name'] == 'base'][0])
        spr.update({'class': 'RoadSprite' + side[:1] + '1', 'name': 'Road', 'position': {'x': 0.0, 'y': AH * SCALE / 2.0},
                    'size': {'x': float(AW * SCALE), 'y': float(AH * SCALE)}})
        spr['drawable_item']['material'] = mid; spr['drawable_item']['layer'] = 0
        eid = 'SSRoad' + side
        ent.update({'id': eid, 'resource_id': eid, 'name': 'Road ' + side, 'resource_name': 'Road ' + side, 'nodes': [root, spr]})
        ent['render_tree'] = {'children': [{'children': [{'node': {'id': spr['class']}}], 'node': {'id': root['class']}}], 'node': None}
        ents.append(ent)
        if not any(n['entity'] == eid for n in scene['nodes']):
            tpl = cp([n for n in scene['nodes'] if n['entity'] in ('SSGameHud', 'SSPowderHud', 'SSPlayerHud')][0])
            tpl.update({'entity': eid, 'id': 'RoadNode' + side[:1] + '01', 'name': owner + '_Road', 'render_layer': 1,
                        'position': {'x': x, 'y': 624.0}})
            scene['nodes'].append(tpl)
            scene['render_tree']['children'].append({'node': {'id': tpl['id']}})
    json.dump({'materials': mats, 'entities': ents, 'scenes': [scene]}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
