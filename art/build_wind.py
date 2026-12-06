#!/usr/bin/env python3
"""Builds the conditions panel ('Wind Indicator' entity, scene node 'WindIndicator'): it hangs from the top edge of the screen, in the middle
between the two HUDs (the top is at the same height as the top of the HUDs). A title 'CONDITIONS' on the first row, the wind on the
second: the word WIND, an arrow that points the way the wind blows and the strength as a number, and the match timer on the third (TIME and the
time left, game.lua: nodes TimeLabel and TimeValue).

  textures/ui/wind_panel.png   79 x 37 art px panel (237 x 111 units), a line between the rows
  textures/ui/wind_arrows.png  3 tiles of 16 x 8 art px, see ARROW_MAPS: '>' in green, orange and red

The arrow is the sprite node Arrow, a child of the node ArrowPivot, and it always points to the right in its own space. The pivot is turned
by game.lua (SetRotation 0 or pi) to make the arrow point the way the wind blows on the screen: that way the idle animation of the entity, which moves
the arrow along its own x axis and then jumps it back (a loop), moves it in the direction of the wind. The colour (texture map, set with
SetActiveTextureMap): the wind of the player's turn that blows to the right is a tail wind, a green arrow; a head wind is an orange arrow
(moderate) or a red one (strong), the other way round for the CPU. Without wind the arrow is hidden. The nodes WindValue (the strength, a
number), WindLabel (WIND) and WindTitle (the title) are texts.

usage: build_wind.py <baller-dir> <out-json>
"""
import sys, os, json
from PIL import Image

SCALE = 3
TITLE_H = 11                       # the height of the title row, art px
WIND_H = 12                        # the height of the wind row (under the line of the title)
TIMER_H = 12                       # the height of the match timer row (under the line of the wind row)
PW, PH = 79, TITLE_H + 1 + WIND_H + 1 + TIMER_H   # the panel, art px
TOP_Y = 8.0                        # the top edge of the panel in the scene, the same as the top of the HUDs
AW, AH = 16, 8                     # an arrow tile, art px
ARROW_MAPS = ['Green', 'Orange', 'Red']   # the texture maps of the arrow material, in the order of the sheet
ARROW_COLOURS = [(72, 200, 100), (255, 160, 50), (235, 64, 56)]
MOVE = 20.0                        # how far the arrow moves in the idle animation, units: from -MOVE / 2 to MOVE / 2 in the space of the pivot
LOOP = 1.2                         # the length of the idle animation, seconds: the move takes 80% of it, then the arrow jumps back
MID_X = 14.0                       # the middle of the chevrons, units from the middle of the panel
BLUE_LINE = (80, 96, 146, 255)
GOLD, LIGHT = (1.0, 0.84, 0.25), (0.80, 0.84, 0.94)

def make_panel(path):
    im = Image.new('RGBA', (PW, PH), (0, 0, 0, 0)); px = im.load()
    for y in range(PH):
        for x in range(PW): px[x, y] = (16, 24, 48, 214)       # a little transparent like the cannon panel, the navy of the other HUDs (no gold frame)
    for x, y in ((0, 0), (PW - 1, 0), (0, PH - 1), (PW - 1, PH - 1)): px[x, y] = (0, 0, 0, 0)
    # (no gold line at the bottom)
    for x in range(3, PW - 3): px[x, TITLE_H] = BLUE_LINE                 # the line between the title and the wind
    for x in range(3, PW - 3): px[x, TITLE_H + 1 + WIND_H] = BLUE_LINE    # and between the wind and the match timer
    im.save(path)

def make_arrows(path):
    """A blocky arrow pointing to the right: a shaft 2 px thick and a pointed head."""
    head_end = [9, 11, 13, 15, 15, 13, 11, 9]                         # the last pixel of the head on every row: a plain triangle (2 px per row), the head starts at x = 8
    sheet = Image.new('RGBA', (AW * len(ARROW_COLOURS), AH), (0, 0, 0, 0)); px = sheet.load()
    for t, colour in enumerate(ARROW_COLOURS):
        pixels = {(x, y) for y in (3, 4) for x in range(0, 9)}
        pixels |= {(x, y) for y, end in enumerate(head_end) for x in range(8, end + 1)}
        for (x, y) in pixels:
            px[t * AW + x, y] = colour + (255,)
    sheet.save(path)

def text_node(cid, name, pos, size, font, font_size, align, colour, text, raster=True):
    return {
        'class': cid, 'flags': {'LockedInEditor': False, 'VisibleInEditor': True}, 'name': name,
        'position': {'x': pos[0], 'y': pos[1]}, 'rotation': 0.0, 'scale': {'x': 1.0, 'y': 1.0},
        'size': {'x': float(size[0]), 'y': float(size[1])}, 'tag': '',
        'text_item': {
            'coordinate_space': 'Scene',
            'flags': {'BlinkText': False, 'DepthTest': False, 'EnableFog': False, 'EnableLight': False,
                      'PP_EnableBloom': False, 'StaticContent': False, 'UnderlineText': False, 'VisibleInGame': True},
            'font_name': 'app://fonts/' + font, 'font_size': font_size,
            'horizontal_align': align, 'layer': 3, 'line_height': 1.25 if 'Atari' in font else 1.0,
            'raster_height': int(size[1]) if raster else 0, 'raster_width': int(size[0]) if raster else 0,
            'render_rotation': {'x': 0.0, 'y': 0.0, 'z': 0.0}, 'render_translation': {'x': 0.0, 'y': 0.0, 'z': 0.0},
            'text': text, 'text_color': {'a': 1.0, 'b': colour[2], 'g': colour[1], 'r': colour[0]}, 'vertical_align': 'Center'}}

def main(d, out):
    make_panel(os.path.join(d, 'textures/ui/wind_panel.png'))
    make_arrows(os.path.join(d, 'textures/ui/wind_arrows.png'))
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    cannon = [e for e in content['entities'] if e['resource_name'] == 'Left Cannon'][0]
    marker = [e for e in content['entities'] if e['id'] == 'SSCannonMarker'][0]
    flat_mat = [m for m in content['materials'] if m['resource_name'] == 'Cannon Base'][0]
    scene = cp([s for s in content['scenes'] if s['resource_name'] == 'Game Scene'][0])

    def material(base, mid, title, fname):
        m = cp(base)
        m.update({'id': mid, 'resource_id': mid, 'name': title, 'resource_name': title})
        t = m['texture_maps'][0]; t['id'] = mid + 'Map'; m['active_texture_map'] = t['id']
        t['textures'][0].update({'id': mid + 'Tex', 'name': fname[:-4], 'file': 'ws://textures/ui/' + fname})
        return m
    panel_mat = material(flat_mat, 'SSWindPanelMat', 'Wind Panel', 'wind_panel.png')
    # the arrow: a sprite material with a texture map for every kind of arrow, each a region (rect) of the sheet. game.lua picks one with
    # SetActiveTextureMap(name). (The tile material was tried first: it draws the tiles of a non-square sheet wrong.)
    arrow_mat = cp(flat_mat)
    arrow_mat.update({'id': 'SSWindArrowsMat', 'resource_id': 'SSWindArrowsMat', 'name': 'Wind Arrows', 'resource_name': 'Wind Arrows', 'type': 'Sprite'})
    arrow_mat['flags']['BlendFrames'] = False
    arrow_mat['uniforms'] = [{'name': 'kBaseColor', 'value': {'a': 1.0, 'b': 1.0, 'g': 1.0, 'r': 1.0}}]
    tex_tpl = cp(flat_mat['texture_maps'][0]['textures'][0])
    maps = []
    for t, name in enumerate(ARROW_MAPS):
        tex = cp(tex_tpl)
        tex.update({'id': 'SSWindArrowTex%d' % t, 'name': 'wind_arrows', 'file': 'ws://textures/ui/wind_arrows.png',
                    'rect': {'x': t / float(len(ARROW_MAPS)), 'y': 0.0, 'w': 1.0 / len(ARROW_MAPS), 'h': 1.0}})
        maps.append({'fps': 1.0, 'id': 'SSWindArrowMap%d' % t, 'looping': True, 'name': name, 'rect_name0': '', 'rect_name1': '',
                     'sampler_name0': '', 'sampler_name1': '', 'textures': [tex], 'type': 'Sprite'})
    arrow_mat['texture_maps'] = maps
    arrow_mat['active_texture_map'] = maps[0]['id']

    def sprite(cid, name, pos, size, mat_id, layer):
        n = cp([n for n in cannon['nodes'] if n['name'] == 'base'][0])
        n.update({'class': cid, 'name': name, 'position': {'x': pos[0], 'y': pos[1]}, 'size': {'x': float(size[0]), 'y': float(size[1])}})
        n['drawable_item']['material'] = mat_id; n['drawable_item']['layer'] = layer
        return n

    ent = cp(marker)
    root = cp(marker['nodes'][0]); root['class'] = 'WindRoot00001'
    half = PW * SCALE / 2.0
    top = -PH * SCALE / 2.0
    title_y = top + TITLE_H * SCALE / 2.0                       # the middle of the title row
    wind_y = top + (TITLE_H + 1 + WIND_H / 2.0) * SCALE               # the middle of the wind row
    timer_y = top + (TITLE_H + 1 + WIND_H + 1 + TIMER_H / 2.0) * SCALE   # the middle of the timer row
    # the texts: the box is as high as a line of the font and the glyphs sit a bit above the middle of it (the same as everywhere)
    title = text_node('WindTitle0001', 'WindTitle', (0.0, title_y + 2.0), (176.0, 26.0), 'AtariFontFullVersion.ttf', 16, 'Center', LIGHT, 'CONDITIONS')
    label = text_node('WindLabel0001', 'WindLabel', (-half + 10.0 + 32.0, wind_y + 2.0), (64.0, 26.0), 'AtariFontFullVersion.ttf', 16, 'Left', LIGHT, 'WIND')
    value = text_node('WindValue0001', 'WindValue', (half - 10.0 - 18.0, wind_y), (36.0, 24.0), 'orbitron-black.otf', 18, 'Right', GOLD, '0')
    bg = sprite('WindPanel0001', 'Panel', (0.0, 0.0), (PW * SCALE, PH * SCALE), 'SSWindPanelMat', 0)
    time_label = text_node('WindTimeLbl01', 'TimeLabel', (-half + 10.0 + 32.0, timer_y + 2.0), (64.0, 26.0), 'AtariFontFullVersion.ttf', 16, 'Left', LIGHT, 'TIME')
    time_value = text_node('WindTimeVal01', 'TimeValue', (half - 10.0 - 40.0, timer_y), (80.0, 24.0), 'orbitron-black.otf', 18, 'Right', GOLD, '5:00')
    nodes = [root, bg, title, label, value, time_label, time_value]
    # the pivot is a plain node in the middle of the arrow's place, the arrow is its child: the arrow starts MOVE / 2 behind the middle (in the
    # space of the pivot, which game.lua turns to point the arrow the way the wind blows)
    pivot = cp(marker['nodes'][0])
    pivot.update({'class': 'WindPivot00001', 'name': 'ArrowPivot', 'position': {'x': MID_X, 'y': wind_y}})
    arrow = sprite('WindArrow00001', 'Arrow', (-MOVE / 2.0, 0.0), (AW * SCALE, AH * SCALE), 'SSWindArrowsMat', 1)
    arrow['drawable_item']['material_params'] = [{'name': 'active_texture_map', 'value': 'SSWindArrowMap0'}]
    nodes += [pivot, arrow]
    # the idle animation (a loop): the arrow moves MOVE units along its x axis in 80% of the loop and then jumps back (a very short move the
    # other way), and again. The animators are relative, the values are normalized to the length of the track.
    def animator(aid, name, start, duration, dx):
        return {'type': 'TransformAnimator', 'animator': {
            'duration': duration, 'flags': {'StaticInstance': True, 'TransformationIsRelative': True}, 'id': aid, 'method': 'Linear',
            'name': name, 'node': arrow['class'], 'position': {'x': dx, 'y': 0.0}, 'rotation': 0.0, 'scale': {'x': 1.0, 'y': 1.0},
            'size': {'x': 0.0, 'y': 0.0}, 'starttime': start, 'timeline': 'WindArrowTl01',
            'transformations': {'Resize': False, 'Rotate': False, 'Scale': False, 'Translate': True}}}
    track = {'id': 'WindIdleTrk01', 'name': 'Idle', 'duration': LOOP, 'delay': 0.0, 'looping': True, 'triggers': [],
             'animators': [animator('WindMove00001', 'Move', 0.0, 0.8, MOVE), animator('WindJump00001', 'Jump', 0.8, 0.02, -MOVE)]}
    ent.update({'id': 'SSWindIndicator', 'resource_id': 'SSWindIndicator', 'name': 'Wind Indicator', 'resource_name': 'Wind Indicator',
                'nodes': nodes, 'tracks': [track], 'idle_track': track['id'], 'script_file': ''})
    plain = [n for n in nodes[1:] if n['class'] not in (pivot['class'], arrow['class'])]
    ent['render_tree'] = {'children': [{'children': [{'node': {'id': n['class']}} for n in plain] +
                                       [{'children': [{'node': {'id': arrow['class']}}], 'node': {'id': pivot['class']}}], 'node': {'id': root['class']}}], 'node': None}

    scene['nodes'] = [n for n in scene['nodes'] if n['name'] != 'WindIndicator']
    scene['render_tree']['children'] = [c for c in scene['render_tree']['children'] if c['node']['id'] != 'WindNode00001']
    tpl = cp([n for n in scene['nodes'] if n['entity'] == 'SSCannonMarker'][0])
    tpl.update({'entity': 'SSWindIndicator', 'id': 'WindNode00001', 'name': 'WindIndicator', 'render_layer': 2, 'position': {'x': 512.0, 'y': TOP_Y + PH * SCALE / 2.0}})
    scene['nodes'].append(tpl)
    scene['render_tree']['children'].append({'node': {'id': tpl['id']}})
    json.dump({'materials': [panel_mat, arrow_mat], 'entities': [ent], 'scenes': [scene]}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
