#!/usr/bin/env python3
"""Builds the surrender prompt: the UI 'Surrender' (id SSSurrenderUI, script lua/SSSurrenderScript.lua). A full screen dim (a translucent color like the game over screen's) with a panel in the style of the office: the title SURRENDER?, the question and the buttons YES (Y) and NO (N). The panel slides in from the top
like the office does. game.lua opens it with Game:OpenUI('Surrender') when the player presses Escape on his turn, handles the actions of the
buttons ('yes', 'no') and the keys (Y, Enter or Escape: yes, N: no). The UI script plays the sounds of the interface.

  textures/ui/surrender_panel.png  the panel background, 150 x 66 art px drawn at 3x (450 x 198 units)

usage: build_surrender.py <baller-dir> <out-dir>   writes materials.json, scripts.json, uis.json and scenes.json (the Game Scene without the old
'SurrenderPrompt' entity node) to <out-dir>; import them in that order.
"""
import sys, os, json
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_shop as shop

SCALE = 3
PW, PH = 150, 66
PANEL = (PW * SCALE, PH * SCALE)
SCREEN = shop.SCREEN
PANEL_POS = ((SCREEN[0] - PANEL[0]) / 2.0, (SCREEN[1] - PANEL[1]) / 2.0)
PANEL_START = (PANEL_POS[0], -PANEL[1] - 20.0)

def make_panel(path):
    im = Image.new('RGBA', (PW, PH), (0, 0, 0, 0)); px = im.load()
    for y in range(PH):
        for x in range(PW): px[x, y] = (6, 10, 30, 255)
    for y in range(1, PH - 1):
        for x in range(1, PW - 1): px[x, y] = (236, 214, 140, 255)
    for y in range(2, PH - 2):
        for x in range(2, PW - 2): px[x, y] = (14, 20, 44, 244)
    for x in range(4, PW - 4): px[x, 17] = (80, 96, 146, 255)             # the line under the title
    for x, y in ((0, 0), (PW - 1, 0), (0, PH - 1), (PW - 1, PH - 1)): px[x, y] = (0, 0, 0, 0)
    im.save(path)

def build_ui():
    w = PANEL[0]
    kids = [shop.label('SrTitle000001', 'title', (24, 10), (w - 48, 44), 'SURRENDER?', 'AtariFontFullVersion.ttf', 32, shop.GOLD, 'Center', 1.25),
            shop.label('SrQuestion001', 'question', (24, 66), (w - 48, 30), 'DO YOU WANT TO GIVE UP THE FIGHT?', 'orbitron-medium.otf', 14, shop.WHITE, 'Center'),
            shop.button('SrYes00000001', 'yes', (45, 120), (150, 44), 'YES (Y)', 1),
            shop.button('SrNo000000001', 'no', (w - 195, 120), (150, 44), 'NO (N)', 2)]
    anim = ('$OnOpen\nmove %.1f %.1f\ninterpolation EaseOutCubic\nduration 0.35\n\n$OnClose\nmove %.1f %.1f\ninterpolation EaseInCubic\nduration 0.25\n'
            % (PANEL_POS[0], PANEL_POS[1], PANEL_START[0], PANEL_START[1]))
    panel_style = shop.style([], [{'key': 'border', 'type': 'Null'}, {'key': 'background', 'type': 'Reference', 'material': 'SSSurrenderPanelMat'}])
    panel = shop.widget('SrPanel000001', 'panel', 'Form', PANEL_START, PANEL, None, panel_style, anim=anim, children=kids)
    dim = shop.widget('SrDim000000001', 'dim', 'Form', (0, 0), SCREEN, None,
                      shop.style([], [{'key': 'border', 'type': 'Null'}, {'key': 'background', 'type': 'Color', 'color': shop.colour((0.04, 0.063, 0.141), 0.77)}]))
    root = shop.widget('SrRoot0000001', 'Form', 'Form', (0, 0), SCREEN, None,
                       shop.style([], [{'key': 'border', 'type': 'Null'}, {'key': 'background', 'type': 'Null'}]), children=[dim, panel])
    return {'flags': {'EnableVirtualKeys': False, 'WantsKeyEvents': False, 'WantsMouseEvents': False},
            'id': 'SSSurrenderUI', 'keymap_file': 'app://ui/keymap/default.json', 'name': 'Surrender', 'resource_id': 'SSSurrenderUI',
            'resource_name': 'Surrender', 'resource_ver': 1, 'script_file': 'SSSurrenderScript', 'style_file': 'app://ui/style/default.json',
            'style_string': '', 'widgets': [{'widgets': [root]}]}

def main(d, out):
    os.makedirs(out, exist_ok=True)
    make_panel(os.path.join(d, 'textures/ui/surrender_panel.png'))
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    mat = cp([m for m in content['materials'] if m['id'] == 'SSShopPanelMat'][0])
    mid = 'SSSurrenderPanelMat'
    mat.update({'id': mid, 'resource_id': mid, 'name': 'Surrender Panel', 'resource_name': 'Surrender Panel'})
    t = mat['texture_maps'][0]; t['id'] = mid + 'Map'; mat['active_texture_map'] = t['id']
    t['textures'][0].update({'id': mid + 'Tex', 'name': 'surrender_panel', 'file': 'ws://textures/ui/surrender_panel.png'})
    script = {'id': 'SSSurrenderScript', 'name': 'Surrender UI', 'owner': '', 'resource_id': 'SSSurrenderScript', 'resource_name': 'Surrender UI',
              'resource_ver': 1, 'type': 'Unspecified', 'uri': 'ws://lua/SSSurrenderScript.lua'}
    sc = cp([s for s in content['scenes'] if s['resource_name'] == 'Game Scene'][0])
    sc['nodes'] = [n for n in sc['nodes'] if n['name'] != 'SurrenderPrompt']
    sc['render_tree']['children'] = [x for x in sc['render_tree']['children'] if x['node']['id'] != 'SSSurrenderNode']
    for name, obj in (('materials', {'materials': [mat]}), ('scripts', {'scripts': [script]}), ('uis', {'uis': [build_ui()]}), ('scenes', {'scenes': [sc]})):
        json.dump(obj, open(os.path.join(out, name + '.json'), 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
