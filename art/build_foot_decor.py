#!/usr/bin/env python3
"""Builds the decoration along the foot of the mountain: bushes, tufts and boulders that hide the hard edge where the tiles of the
mountain meet the meadow, so that the mountain looks like it grows out of the ground.

  * textures/tiles/terrain.png: the original sheet (art/orig/terrain_orig.png) with 3 boulder tiles added at the unused
    indices 24, 25, 26. The bush tiles 29, 30, 31 of the sheet are the bushes.
  * the 'Foot Decor' entity: one sprite that draws a tile of the terrain sheet (the kTileIndex param). The map script spawns
    them along the foot of the mountain, picks the tile, the size and the position.

usage: build_foot_decor.py <baller-dir> <out-json>
"""
import sys, os, json, math, random
from PIL import Image

TILE, COLS = 32, 8
BOULDER_TILES = [24, 25, 26]

def boulder(seed, w, h):
    """A grey boulder, w x h px, at the bottom middle of a 32x32 tile: lit from the top left, a dark rim and a flat shadow."""
    rng = random.Random(seed)
    im = Image.new('RGBA', (TILE, TILE), (0, 0, 0, 0)); px = im.load()
    cx, cy = TILE / 2.0, TILE - h / 2.0 - 1
    for y in range(TILE):
        for x in range(TILE):
            dx, dy = (x - cx) / (w / 2.0), (y - cy) / (h / 2.0)
            d = dx * dx + dy * dy + 0.12 * math.sin(x * 1.3 + seed) + 0.08 * math.sin(y * 1.7)
            if d > 1.0 or y > TILE - 2 and d > 0.85:
                continue
            lit = -(dx + dy) * 0.5
            base = 118 + lit * 55 + (rng.random() - 0.5) * 14
            if d > 0.78: base *= 0.62                 # the dark rim
            c = max(40, min(220, int(base)))
            px[x, y] = (c, int(c * 0.97), int(c * 0.94), 255)
    for x in range(int(cx - w / 2) + 2, int(cx + w / 2) - 1):     # a patch of moss on top
        for y in range(int(cy - h / 2) + 1, int(cy - h / 2) + 3):
            if px[x, y][3] and rng.random() < 0.6: px[x, y] = (96, 148, 78, 255)
    return im

def main(d, out):
    orig = Image.open(os.path.join(d, 'art/orig/terrain_orig.png')).convert('RGBA')
    sheet = orig.copy()
    for idx, (w, h) in zip(BOULDER_TILES, ((26, 17), (20, 13), (14, 10))):
        x, y = (idx % COLS) * TILE, (idx // COLS) * TILE
        sheet.paste((0, 0, 0, 0), (x, y, x + TILE, y + TILE))
        sheet.alpha_composite(boulder(idx, w, h), (x, y))
    sheet.save(os.path.join(d, 'textures/tiles/terrain.png'))

    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    cannon = [e for e in content['entities'] if e['resource_name'] == 'Left Cannon'][0]
    hud = [e for e in content['entities'] if e['resource_name'] in ('Game HUD', 'Powder HUD', 'Player HUD', 'CPU HUD')][0]
    ent = cp(hud)
    root = ent['nodes'][0]; root['class'] = 'FootDecRoot01'
    spr = cp([n for n in cannon['nodes'] if n['name'] == 'base'][0])
    spr.update({'class': 'FootDecSprt01', 'name': 'Decor', 'position': {'x': 0.0, 'y': -12.0}, 'size': {'x': 24.0, 'y': 24.0}})
    spr['drawable_item']['material'] = 'SSTerrainTiles'
    spr['drawable_item']['material_params'] = [{'name': 'kTileIndex', 'value': 29.0}]
    spr['drawable_item']['layer'] = 0
    ent.update({'id': 'SSFootDecor', 'resource_id': 'SSFootDecor', 'name': 'Foot Decor', 'resource_name': 'Foot Decor', 'nodes': [root, spr]})
    ent['render_tree'] = {'children': [{'children': [{'node': {'id': spr['class']}}], 'node': {'id': root['class']}}], 'node': None}
    json.dump({'entities': [ent]}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
