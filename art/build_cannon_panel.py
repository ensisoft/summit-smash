#!/usr/bin/env python3
"""Builds the draft cannon details panel: the 'Cannon Panel' entity and a 'CannonPanel' node in the Game Scene (render layer 2,
above the player castle). Panel background (textures/ui/cannon_panel.png, 120x32 drawn at 3x), an icon of the cannon (the cannon sprites at 2x,
the game script rotates the icon barrel to the aim angle) and four text lines: Name, Angle, Charge, Accuracy.

usage: build_cannon_panel.py <baller-dir> <out-json>
"""
import sys, os, json
from PIL import Image

W, H, SCALE = 104, 40, 3          # the panel: 312 x 120 units
PANEL_POS = (190.0, 330.0)

def make_panel(path):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    px = im.load()
    gold, dark, inset, inset_edge = (255, 214, 64, 255), (58, 36, 12, 255), (9, 14, 32, 240), (70, 84, 130, 255)
    fill = (14, 20, 44, 214)                 # 214: a little transparent, the mountain shows through
    def rect(x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1): px[x, y] = c
    rect(0, 0, W - 1, H - 1, fill)           # plain panel, no frame and no box around the icon
    for (x, y) in ((0, 0), (W - 1, 0), (0, H - 1), (W - 1, H - 1)):
        px[x, y] = (0, 0, 0, 0)              # chopped corners
    im.save(path)

def text_node(cid, name, pos, size, font, font_size, align, color, text, raster=False):
    return {
        'class': cid, 'flags': {'LockedInEditor': False, 'VisibleInEditor': True}, 'name': name,
        'position': {'x': pos[0], 'y': pos[1]}, 'rotation': 0.0, 'scale': {'x': 1.0, 'y': 1.0},
        'size': {'x': size[0], 'y': size[1]}, 'tag': '',
        'text_item': {
            'coordinate_space': 'Scene',
            'flags': {'BlinkText': False, 'DepthTest': False, 'EnableFog': False, 'EnableLight': False,
                      'PP_EnableBloom': False, 'StaticContent': False, 'UnderlineText': False, 'VisibleInGame': True},
            'font_name': 'app://fonts/' + font, 'font_size': font_size,
            'horizontal_align': align, 'layer': 3, 'line_height': 1.25 if raster else 1.0,
            # raster: the text is drawn into a buffer of the size of the box (no stretching of the text to the box)
            'raster_height': int(size[1]) if raster else 0, 'raster_width': int(size[0]) if raster else 0,
            'render_rotation': {'x': 0.0, 'y': 0.0, 'z': 0.0}, 'render_translation': {'x': 0.0, 'y': 0.0, 'z': 0.0},
            'text': text, 'text_color': color, 'vertical_align': 'Center'}}

def main(d, out):
    os.makedirs(os.path.join(d, 'textures/ui'), exist_ok=True)
    make_panel(os.path.join(d, 'textures/ui/cannon_panel.png'))
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    base_mat = [m for m in content['materials'] if m['resource_name'] == 'Cannon Base'][0]
    mat = cp(base_mat)
    mat.update({'id': 'SSCannonPanelMat', 'resource_id': 'SSCannonPanelMat', 'name': 'Cannon Panel Background', 'resource_name': 'Cannon Panel Background'})
    tm = mat['texture_maps'][0]; tm['id'] = 'SSCannonPanelMap'; mat['active_texture_map'] = tm['id']
    tm['textures'][0].update({'id': 'SSCannonPanelTex', 'name': 'cannon_panel', 'file': 'ws://textures/ui/cannon_panel.png'})

    cannon = [e for e in content['entities'] if e['resource_name'] == 'Left Cannon'][0]
    hud = [e for e in content['entities'] if e['resource_name'] in ('Game HUD', 'Powder HUD', 'Player HUD', 'CPU HUD')][0]
    sprite = lambda name: cp([n for n in cannon['nodes'] if n['name'] == name][0])
    ent = cp(hud)
    root = ent['nodes'][0]; root['class'] = 'CnPnRoot001'

    def sprite_node(src, cid, name, pos, size, material, layer):
        n = sprite(src)
        n.update({'class': cid, 'name': name, 'position': {'x': pos[0], 'y': pos[1]}, 'size': {'x': size[0], 'y': size[1]}})
        n['drawable_item']['material'] = material; n['drawable_item']['layer'] = layer
        return n
    bg = sprite_node('base', 'CnPnBg00001', 'Background', (0.0, 0.0), (float(W * SCALE), float(H * SCALE)), 'SSCannonPanelMat', 0)
    # the cannon icon, 2x: the base sits in the icon box (centre x -129), the barrel pivots around the barrel_pivot
    icon_x, icon_bottom = -105.0, 38.0                    # the icon is 51 units from the left edge of the panel
    ibase = sprite_node('base', 'CnPnIcnBase', 'IconBase', (icon_x, icon_bottom - 22.0), (64.0, 44.0), 'SSCannonBase', 1)
    pivot = sprite('barrel_pivot'); pivot.update({'class': 'CnPnIcnPivot', 'name': 'IconPivot', 'position': {'x': icon_x, 'y': icon_bottom - 32.0}})
    ibarrel = sprite_node('barrel', 'CnPnIcnBarel', 'IconBarrel', (16.0, 0.0), (64.0, 24.0), 'SSCannonBarrel', 2)
    gold   = {'a': 1.0, 'b': 0.25, 'g': 0.84, 'r': 1.0}
    white  = {'a': 1.0, 'b': 0.84, 'g': 0.93, 'r': 0.97}
    tx = lambda cid, name, y, fs, font, color, text: text_node(cid, name, (68.0, y), (240.0, 24.0), font, fs, 'Left', color, text)   # the texts start 104 units from the left edge (the box is 240 wide, left aligned)
    # the name of the cannon is in the blocky pixel font of the news banner (16 = 2x its native size)
    # (the line height of the text item is 1.25: with 1.0 the top row of the glyphs is cut off, and the box has to be as high as the line, 26 at size 16, the glyphs sit 2 above the middle)
    name_node = text_node('CnPnName0001', 'Name', (68.0, -37.0), (240.0, 26.0), 'AtariFontFullVersion.ttf', 16, 'Left', gold, 'CANNON 1', True)
    texts = [name_node,
             tx('CnPnAngle001', 'Angle', -8.0, 16, 'orbitron-medium.otf', white, 'ANGLE 45'),
             tx('CnPnCharge01', 'Charge', 18.0, 16, 'orbitron-medium.otf', white, 'CHARGE 10'),
             tx('CnPnAccur001', 'Accuracy', 44.0, 16, 'orbitron-medium.otf', white, 'ACCURACY --')]
    # The origin of the entity (its root node) is the bottom left corner of the panel, so that the game script can place the
    # panel just by giving the position of that corner. The nodes above were laid out around the centre of the panel, move them.
    shift = (W * SCALE / 2.0, -H * SCALE / 2.0)
    for n in [bg, ibase, pivot] + texts:
        n['position'] = {'x': n['position']['x'] + shift[0], 'y': n['position']['y'] + shift[1]}
    nodes = [root, bg, ibase, pivot, ibarrel] + texts
    ent.update({'id': 'SSCannonPanel', 'resource_id': 'SSCannonPanel', 'name': 'Cannon Panel', 'resource_name': 'Cannon Panel', 'nodes': nodes})
    ent['render_tree'] = {'children': [{'children': [
        {'node': {'id': bg['class']}}, {'node': {'id': ibase['class']}},
        {'children': [{'node': {'id': ibarrel['class']}}], 'node': {'id': pivot['class']}}] +
        [{'node': {'id': t['class']}} for t in texts], 'node': {'id': root['class']}}], 'node': None}

    scene = cp([s for s in content['scenes'] if s['resource_name'] == 'Game Scene'][0])
    if not any(n['entity'] == 'SSCannonPanel' for n in scene['nodes']):
        tpl = cp([n for n in scene['nodes'] if n['entity'] in ('SSGameHud', 'SSPowderHud', 'SSPlayerHud')][0])
        tpl.update({'entity': 'SSCannonPanel', 'id': 'CnPnNode001', 'name': 'CannonPanel', 'render_layer': 2,
                    'position': {'x': PANEL_POS[0], 'y': PANEL_POS[1]}})
        scene['nodes'].append(tpl)
        scene['render_tree']['children'].append({'node': {'id': tpl['id']}})
    json.dump({'materials': [mat], 'entities': [ent], 'scenes': [scene]}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
