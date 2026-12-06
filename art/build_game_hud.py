#!/usr/bin/env python3
"""Builds the main game HUD: the 'Game HUD' entity (four text lines: gunpowder, the load of the selected cannon, money and
cannon balls) and the 'GameHud' node in the Game Scene (render layer 2, top left). Replaces the old 'Powder HUD' entity and its
'PowderHud' scene node. Money and cannon balls are dummy values for now (set by the game script).

usage: build_game_hud.py <baller-dir> <out-json>
"""
import sys, os, json

LEFT_X, TOP_Y, WIDTH = 10.0, 112.0, 320.0

def text_node(cid, name, y, size, font_size, text, color):
    return {
        'class': cid, 'flags': {'LockedInEditor': False, 'VisibleInEditor': True}, 'name': name,
        'position': {'x': 0.0, 'y': y}, 'rotation': 0.0, 'scale': {'x': 1.0, 'y': 1.0},
        'size': {'x': size[0], 'y': size[1]}, 'tag': '',
        'text_item': {
            'coordinate_space': 'Scene',
            'flags': {'BlinkText': False, 'DepthTest': False, 'EnableFog': False, 'EnableLight': False,
                      'PP_EnableBloom': False, 'StaticContent': False, 'UnderlineText': False, 'VisibleInGame': True},
            'font_name': 'app://fonts/orbitron-medium.otf', 'font_size': font_size,
            'horizontal_align': 'Left', 'layer': 0, 'line_height': 1.2,
            'raster_height': 0, 'raster_width': 0,
            'render_rotation': {'x': 0.0, 'y': 0.0, 'z': 0.0}, 'render_translation': {'x': 0.0, 'y': 0.0, 'z': 0.0},
            'text': text, 'text_color': color,
            'vertical_align': 'Center'}}

def main(d, out):
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    old = [e for e in content['entities'] if e['resource_name'] in ('Game HUD', 'Powder HUD', 'Player HUD', 'CPU HUD')][0]
    ent = cp(old)
    root = ent['nodes'][0]
    root['class'] = 'GmHudRoot001'
    warm  = {'a': 1.0, 'b': 0.55, 'g': 0.88, 'r': 1.0}
    gold  = {'a': 1.0, 'b': 0.25, 'g': 0.84, 'r': 1.0}
    white = {'a': 1.0, 'b': 0.95, 'g': 0.92, 'r': 0.9}
    nodes = [root,
             text_node('GmHudAmt001', 'Amount', 0.0,  (WIDTH, 28.0), 20, 'GUNPOWDER 0', warm),
             text_node('GmHudLoad01', 'Load',   28.0, (WIDTH, 24.0), 16, 'LOAD', warm),
             text_node('GmHudMoney1', 'Money',  54.0, (WIDTH, 24.0), 16, 'MONEY $0', gold),
             text_node('GmHudBalls1', 'Balls',  78.0, (WIDTH, 24.0), 16, 'CANNONBALLS 0', white)]
    ent.update({'id': 'SSGameHud', 'resource_id': 'SSGameHud', 'name': 'Game HUD', 'resource_name': 'Game HUD', 'nodes': nodes})
    ent['render_tree'] = {'children': [{'children': [{'node': {'id': n['class']}} for n in nodes[1:]],
                                        'node': {'id': root['class']}}], 'node': None}
    scene = cp([s for s in content['scenes'] if s['resource_name'] == 'Game Scene'][0])
    old_nodes = [n for n in scene['nodes'] if n['entity'] in ('SSPowderHud', 'SSGameHud')]
    tpl = cp(old_nodes[0])
    old_ids = {n['id'] for n in old_nodes}
    scene['nodes'] = [n for n in scene['nodes'] if n['id'] not in old_ids]
    scene['render_tree']['children'] = [c for c in scene['render_tree']['children'] if c['node']['id'] not in old_ids]
    # the text is left aligned in the nodes, the nodes are centred on the entity, so the entity is half a width from the edge
    tpl.update({'entity': 'SSGameHud', 'id': 'GmHudNode001', 'name': 'GameHud', 'render_layer': 2,
                'position': {'x': LEFT_X + WIDTH / 2.0, 'y': TOP_Y}})
    scene['nodes'].append(tpl)
    scene['render_tree']['children'].append({'node': {'id': tpl['id']}})
    json.dump({'entities': [ent], 'scenes': [scene]}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
