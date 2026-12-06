#!/usr/bin/env python3
"""Builds the stone stairs in the middle of the castle foundations: textures/props/stairs.png (96x64 art pixels, drawn at half
size, 48x32 scene units, the height of the two foundation rows) and an import JSON with the material, the 'Foundation Stairs'
entity (root = top centre of the stairs) and the stairs nodes of the Game Scene (Player_Stairs, Cpu_Stairs). The map script
puts them at the castle centre, on the foundation, in line with the king slot and the door above it.

usage: build_stairs.py <baller-dir> <out-json>
"""
import sys, os, json, random
from PIL import Image

AW, AH = 96, 64
STEPS = 8                       # one step per 4 scene units
TREAD, TREAD_EDGE = (176, 180, 188), (203, 207, 214)
RISER, RISER_DARK = (128, 132, 140), (96, 100, 108)
CHEEK, CHEEK_LIGHT, CHEEK_DARK = (112, 116, 124), (150, 154, 162), (78, 81, 88)
CHEEK_W = 8

def make_stairs(path):
    rng = random.Random(5)
    im = Image.new('RGBA', (AW, AH), (0, 0, 0, 0))
    px = im.load()
    sh = AH // STEPS
    for y in range(AH):
        k, r = divmod(y, sh)             # step number from the top and the row inside the step
        for x in range(AW):
            if x < CHEEK_W or x >= AW - CHEEK_W:          # the side walls of the stairs
                edge = x == 0 or x == AW - 1
                inner = x == CHEEK_W - 1 or x == AW - CHEEK_W
                c = CHEEK_DARK if edge else CHEEK_LIGHT if (x == 1 or x == AW - 2) else CHEEK_DARK if inner else CHEEK
                n = rng.randint(-4, 4)
                px[x, y] = tuple(max(0, min(255, v + n)) for v in c) + (255,)
                continue
            if r == 0:   c = TREAD_EDGE                    # the front edge of the tread
            elif r <= 2: c = TREAD
            elif r == sh - 1: c = RISER_DARK               # shadow under the tread above
            else:        c = RISER
            n = rng.randint(-5, 5)
            # a joint between the blocks of the riser
            if 2 < r < sh - 1 and (x + 24 * (k % 2)) % 48 == 0:
                c = RISER_DARK
            px[x, y] = tuple(max(0, min(255, v + n)) for v in c) + (255,)
    im.save(path)

def main(d, out):
    os.makedirs(os.path.join(d, 'textures/props'), exist_ok=True)
    make_stairs(os.path.join(d, 'textures/props/stairs.png'))
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    cannon = [e for e in content['entities'] if e['resource_name'] == 'Left Cannon'][0]
    hud = [e for e in content['entities'] if e['resource_name'] in ('Game HUD', 'Powder HUD', 'Player HUD', 'CPU HUD')][0]
    base_mat = [m for m in content['materials'] if m['resource_name'] == 'Cannon Base'][0]
    scene = cp([s for s in content['scenes'] if s['resource_name'] == 'Game Scene'][0])
    mat = cp(base_mat)
    mat.update({'id': 'SSStairsMat', 'resource_id': 'SSStairsMat', 'name': 'Foundation Stairs Surface', 'resource_name': 'Foundation Stairs Surface'})
    tm = mat['texture_maps'][0]; tm['id'] = 'SSStairsMap'; mat['active_texture_map'] = tm['id']
    tm['textures'][0].update({'id': 'SSStairsTex', 'name': 'stairs', 'file': 'ws://textures/props/stairs.png'})
    ent = cp(hud)
    root = ent['nodes'][0]; root['class'] = 'StairsRoot01'
    spr = cp([n for n in cannon['nodes'] if n['name'] == 'base'][0])
    spr.update({'class': 'StairsSprite1', 'name': 'Stairs', 'position': {'x': 0.0, 'y': AH / 4.0}, 'size': {'x': AW / 2.0, 'y': AH / 2.0}})
    spr['drawable_item']['material'] = 'SSStairsMat'; spr['drawable_item']['layer'] = 0
    ent.update({'id': 'SSStairs', 'resource_id': 'SSStairs', 'name': 'Foundation Stairs', 'resource_name': 'Foundation Stairs', 'nodes': [root, spr]})
    ent['render_tree'] = {'children': [{'children': [{'node': {'id': spr['class']}}], 'node': {'id': root['class']}}], 'node': None}
    for owner, x, nid in (('Player', 128.0, 'StairsNodeP01'), ('Cpu', 896.0, 'StairsNodeC01')):
        if not any(n['id'] == nid for n in scene['nodes']):
            tpl = cp([n for n in scene['nodes'] if n['entity'] in ('SSGameHud', 'SSPowderHud', 'SSPlayerHud')][0])
            tpl.update({'entity': 'SSStairs', 'id': nid, 'name': owner + '_Stairs', 'render_layer': 1, 'position': {'x': x, 'y': 592.0}})
            scene['nodes'].append(tpl)
            scene['render_tree']['children'].append({'node': {'id': nid}})
    json.dump({'materials': [mat], 'entities': [ent], 'scenes': [scene]}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
