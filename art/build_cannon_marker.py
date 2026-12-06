#!/usr/bin/env python3
"""Builds the selected cannon marker: a gold arrow (textures/cannon/cannon_marker.png)  and
(a 1px outline and a halo for the selected cannon were tried and rejected).
Writes the texture and an import JSON with the material, the 'Cannon Marker' entity (an arrow sprite) and
the Game Scene with a 'CannonMarker' node on render layer 2. The game script moves the marker above the selected cannon.

usage: build_cannon_marker.py <baller-dir> <out-json>
"""
import sys, os, json
from PIL import Image

OUTLINE = (58, 36, 12, 255)
FILL    = (255, 214, 64, 255)
LIGHT   = (255, 244, 170, 255)
SHADE   = (214, 158, 30, 255)
SCALE   = 3                         # units per art pixel: blocky, like the castles and the panels
W, H = 11, 11                       # the art size, with the 1 px outline
HEIGHT = 54.0                       # the distance from the cannon origin to the bottom of the arrow, units
BOB = 6.0                           # how far the arrow goes up in the idle animation, units
BOB_TIME = 1.2                      # the length of the idle animation: up and down, seconds

def make_arrow(path):
    """A chunky arrow pointing down: a 3 px wide shaft and a stepped head that is 9 px wide, a dark outline around it, the
    leftmost pixel of every row light and the rightmost one shaded."""
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    px = im.load()
    rows = [(3, 5)] * 4 + [(0, 8), (1, 7), (2, 6), (3, 5), (4, 4)]          # (first, last) filled column of every row
    shape = set()
    for y, (x0, x1) in enumerate(rows):
        for x in range(x0, x1 + 1): shape.add((x + 1, y + 1))                 # +1: room for the outline
    for (x, y) in shape:
        px[x, y] = FILL
    for (x, y) in shape:
        if (x - 1, y) not in shape: px[x, y] = LIGHT
        elif (x + 1, y) not in shape: px[x, y] = SHADE
    for y in range(H):
        for x in range(W):
            if (x, y) in shape: continue
            if any((x + dx, y + dy) in shape for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                px[x, y] = OUTLINE
    im.save(path)

def text_node(cid, name, pos, size, font_size, text):
    return {
        'class': cid, 'flags': {'LockedInEditor': False, 'VisibleInEditor': True}, 'name': name,
        'position': {'x': pos[0], 'y': pos[1]}, 'rotation': 0.0, 'scale': {'x': 1.0, 'y': 1.0},
        'size': {'x': size[0], 'y': size[1]}, 'tag': '',
        'text_item': {
            'coordinate_space': 'Scene',
            'flags': {'BlinkText': False, 'DepthTest': False, 'EnableFog': False, 'EnableLight': False,
                      'PP_EnableBloom': False, 'StaticContent': False, 'UnderlineText': False, 'VisibleInGame': True},
            'font_name': 'app://fonts/orbitron-black.otf', 'font_size': font_size,
            'horizontal_align': 'Center', 'layer': 1, 'line_height': 1.0,
            'raster_height': 0, 'raster_width': 0,
            'render_rotation': {'x': 0.0, 'y': 0.0, 'z': 0.0}, 'render_translation': {'x': 0.0, 'y': 0.0, 'z': 0.0},
            'text': text, 'text_color': {'a': 1.0, 'b': 0.25, 'g': 0.84, 'r': 1.0},
            'vertical_align': 'Center'}}

def main(d, out):
    make_arrow(os.path.join(d, 'textures/cannon/cannon_marker.png'))
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    # material: copy of the cannon base material with the marker texture
    mat = cp([m for m in content['materials'] if m['resource_name'] == 'Cannon Base'][0])
    mat.update({'id': 'SSMarkerArrowMat', 'resource_id': 'SSMarkerArrowMat', 'name': 'Cannon Marker Arrow', 'resource_name': 'Cannon Marker Arrow'})
    tm = mat['texture_maps'][0]; tm['id'] = 'SSMarkerArrowMap'; mat['active_texture_map'] = tm['id']
    tm['textures'][0].update({'id': 'SSMarkerArrowTex', 'name': 'cannon_marker', 'file': 'ws://textures/cannon/cannon_marker.png'})
    # entity: the powder HUD root + the arrow sprite (copy of the cannon base node)
    hud = [e for e in content['entities'] if e['resource_name'] in ('Game HUD', 'Powder HUD', 'Player HUD', 'CPU HUD')][0]
    cannon = [e for e in content['entities'] if e['resource_name'] == 'Left Cannon'][0]
    ent = cp(hud)
    root = ent['nodes'][0]; root['class'] = 'CnMkRoot001'
    # the skin node has the arrow. The root is moved by the game script to the selected cannon, the skin is above it, and the
    # looping idle animation (below) moves the skin up and down.
    skin = cp([n for n in cannon['nodes'] if n['name'] == 'base'][0])
    skin.update({'class': 'CnMkSkin0001', 'name': 'skin', 'position': {'x': 0.0, 'y': -(HEIGHT + H * SCALE / 2.0)},
                 'size': {'x': float(W * SCALE), 'y': float(H * SCALE)}})
    skin['drawable_item']['material'] = 'SSMarkerArrowMat'
    skin['drawable_item']['layer'] = 3
    nodes = [root, skin]
    # the idle animation: the skin goes up BOB units and back, smoothly, in a loop. The animators are relative (the second one
    # undoes the first) so they work from the position of the node.
    def animator(aid, name, start, y, method):
        return {'type': 'TransformAnimator', 'animator': {
            'duration': BOB_TIME / 2.0, 'flags': {'StaticInstance': True, 'TransformationIsRelative': True}, 'id': aid, 'method': method,
            'name': name, 'node': skin['class'], 'position': {'x': 0.0, 'y': y}, 'rotation': 0.0, 'scale': {'x': 1.0, 'y': 1.0},
            'size': {'x': 0.0, 'y': 0.0}, 'starttime': start, 'timeline': 'CnMkBobTl001',
            'transformations': {'Resize': False, 'Rotate': False, 'Scale': False, 'Translate': True}}}
    track = {'id': 'CnMkIdleTrk1', 'name': 'Idle', 'duration': BOB_TIME, 'delay': 0.0, 'looping': True, 'triggers': [],
             'animators': [animator('CnMkBobUp001', 'Up', 0.0, -BOB, 'EaseInOutSine'),
                           animator('CnMkBobDn001', 'Down', BOB_TIME / 2.0, BOB, 'EaseInOutSine')]}
    ent['tracks'] = [track]
    ent['idle_track'] = track['id']
    ent.update({'id': 'SSCannonMarker', 'resource_id': 'SSCannonMarker', 'name': 'Cannon Marker', 'resource_name': 'Cannon Marker', 'nodes': nodes})
    ent['render_tree'] = {'children': [{'children': [{'node': {'id': n['class']}} for n in nodes[1:]],
                                        'node': {'id': root['class']}}], 'node': None}
    scene = cp([s for s in content['scenes'] if s['resource_name'] == 'Game Scene'][0])
    if not any(n['entity'] == 'SSCannonMarker' for n in scene['nodes']):
        tpl = cp([n for n in scene['nodes'] if n['entity'] in ('SSGameHud', 'SSPowderHud', 'SSPlayerHud')][0])
        tpl.update({'entity': 'SSCannonMarker', 'id': 'CnMkNode001', 'name': 'CannonMarker', 'render_layer': 2,
                    'position': {'x': 0.0, 'y': -200.0}})
        scene['nodes'].append(tpl)
        scene['render_tree']['children'].append({'node': {'id': tpl['id']}})
    json.dump({'materials': [mat], 'entities': [ent], 'scenes': [scene]}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
