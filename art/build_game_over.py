#!/usr/bin/env python3
"""Builds the game over screen: the entity 'Game Over' (id SSGameOver) and a scene node 'GameOver' in the Game Scene (render layer 4: above the HUDs).

The entity (centred at the middle of the screen, 1024 x 768): Dim (a translucent dark navy over the whole battle ground), Title (GAME OVER in the blocky marble
letters of the main menu, textures/menu/game_over_title.png), Result (VICTORY / DEFEAT, the pixel font 32), Detail (who won, the pixel font 16) and Hint (PRESS
ANY KEY, blinks). The game script (game.lua) hides the entity at the start, shows it when a king has died and sets the texts and the colour of the result.

usage: build_game_over.py <baller-dir> <out-json>
"""
import sys, os, json
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_title

W, H = 1024, 768

def build(d, out):
    # the dim: a plain translucent navy
    Image.new('RGBA', (4, 4), (10, 16, 36, 196)).save(os.path.join(d, 'textures/ui/game_over_dim.png'))
    build_title.set_style('marble')
    tw, th = build_title.build(d, None, block=8, pad=14, name='game_over_title.png', words=[('GAME', 0.05), ('OVER', 0.28)])
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    base_mat = [m for m in content['materials'] if m['id'] == 'SSCannonBase'][0]
    def material(mid, name, folder, fname):
        m = cp(base_mat)
        m.update({'id': mid, 'resource_id': mid, 'name': name, 'resource_name': name})
        tm = m['texture_maps'][0]; tm['id'] = mid + 'Map'; m['active_texture_map'] = tm['id']
        tm['textures'][0].update({'id': mid + 'Tex', 'name': fname[:-4], 'file': 'ws://textures/%s/%s' % (folder, fname)})
        return m
    materials = [material('SSGameOverDimMat', 'Game Over Dim Material', 'ui', 'game_over_dim.png'),
                 material('SSGameOverTitleMat', 'Game Over Title Material', 'menu', 'game_over_title.png')]
    cannon = [e for e in content['entities'] if e['resource_name'] == 'Left Cannon'][0]
    panel = [e for e in content['entities'] if e['resource_name'] == 'Cannon Panel'][0]
    marker = [e for e in content['entities'] if e['id'] == 'SSCannonMarker'][0]
    sprite_tmpl = [n for n in cannon['nodes'] if n['name'] == 'base'][0]
    text_tmpl = [n for n in panel['nodes'] if n['name'] == 'Angle'][0]
    def sprite(cid, name, pos, size, mat, layer):
        n = cp(sprite_tmpl)
        n.update({'class': cid, 'name': name, 'position': {'x': float(pos[0]), 'y': float(pos[1])}, 'size': {'x': float(size[0]), 'y': float(size[1])}})
        di = n['drawable_item']; di['material'] = mat; di['layer'] = layer
        di['flags']['EnableLight'] = False; di['flags']['EnableFog'] = False; di['flags']['PP_EnableBloom'] = False
        return n
    def text(cid, name, pos, size, font_size, layer, text_str, colour, blink=False):
        n = cp(text_tmpl)
        n.update({'class': cid, 'name': name, 'position': {'x': float(pos[0]), 'y': float(pos[1])}, 'size': {'x': float(size[0]), 'y': float(size[1])}})
        ti = n['text_item']
        ti.update({'font_name': 'app://fonts/AtariFontFullVersion.ttf', 'font_size': font_size, 'horizontal_align': 'Center', 'vertical_align': 'Center',
                   'layer': layer, 'raster_width': int(size[0]), 'raster_height': int(size[1]), 'text': text_str, 'line_height': 1.25,
                   'text_color': {'a': 1.0, 'r': colour[0], 'g': colour[1], 'b': colour[2]}})
        ti['flags']['BlinkText'] = blink
        return n
    root = cp(marker['nodes'][0]); root.update({'class': 'GoRoot0000001', 'name': 'root'})
    nodes = [root,
             sprite('GoDim00000001', 'Dim', (0, 0), (W, H), 'SSGameOverDimMat', 0),
             sprite('GoTitle000001', 'Title', (0, -150), (tw, th), 'SSGameOverTitleMat', 1),
             text('GoResult00001', 'Result', (0, 62), (760, 44), 32, 2, 'VICTORY', (1.0, 0.84, 0.25)),
             text('GoDetail00001', 'Detail', (0, 116), (960, 26), 16, 2, 'UNCLE SLAM WINS', (0.9, 0.92, 0.95)),
             text('GoHint0000001', 'Hint', (0, 210), (600, 26), 16, 2, 'PRESS ANY KEY', (0.62, 0.7, 0.88), True)]
    ent = cp(marker)
    ent.update({'id': 'SSGameOver', 'resource_id': 'SSGameOver', 'name': 'Game Over', 'resource_name': 'Game Over', 'nodes': nodes, 'tracks': [], 'idle_track': '', 'script_file': ''})
    ent['flags'].update({'UpdateEntity': False, 'TickEntity': False})
    ent['render_tree'] = {'children': [{'children': [{'node': {'id': n['class']}} for n in nodes[1:]], 'node': {'id': root['class']}}], 'node': None}
    # the scene node
    sc = cp([s for s in content['scenes'] if s['resource_name'] == 'Game Scene'][0])
    tmpl = [n for n in sc['nodes'] if n['name'] == 'CannonMarker'][0]
    sc['nodes'] = [n for n in sc['nodes'] if n['name'] != 'GameOver']
    node = cp(tmpl); node.update({'entity': 'SSGameOver', 'id': 'SSGameOverNode', 'name': 'GameOver', 'position': {'x': W / 2.0, 'y': H / 2.0}, 'render_layer': 4})
    sc['nodes'].append(node)
    ch = [x for x in sc['render_tree']['children'] if x['node']['id'] != 'SSGameOverNode']
    ch.append({'node': {'id': 'SSGameOverNode'}}); sc['render_tree']['children'] = ch
    json.dump({'materials': materials, 'entities': [ent], 'scenes': [sc]}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2])
