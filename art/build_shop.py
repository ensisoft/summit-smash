#!/usr/bin/env python3
"""Builds the office UI ('Office', id SSShopUI): the place where the ruler takes care of the administration. A panel in the style of the HUD with
the money of the player, the tax rate (a spin box), a row for every item that can be bought (name, price, BUY button: gunpowder, cannon balls,
new cannon, repair, crowd control) and a CLOSE button. The panel slides in from the top of the screen when the UI is opened and out when it is
closed ($OnOpen and $OnClose animations of the panel). the UI script lua/SSOfficeScript.lua plays the sounds of the interface. game.lua opens it with the O key (Game:OpenUI('Office')), closes it with O or Escape, and
sets the texts and enables the buttons (the widget names are below). The file is still called build_shop because the UI started as the shop.

  textures/ui/shop_panel.png  the panel background, 160 x 171 art px drawn at 3x (480 x 513 units)

Widgets (names): panel; title; hint; money; name_tax, tax (the spin box: the tax rate in percent); name_powder, price_powder, buy_powder;
name_balls, price_balls, buy_balls; name_cannon, price_cannon, buy_cannon; name_repair, price_repair, buy_repair; name_crowd, price_crowd,
buy_crowd; close.

usage: build_shop.py <baller-dir> <out-json>
"""
import sys, os, json
from PIL import Image

SCALE = 3
PW, PH = 160, 171                     # the panel, art px
PANEL = (PW * SCALE, PH * SCALE)      # units
SCREEN = (1024, 768)
PANEL_POS = ((SCREEN[0] - PANEL[0]) / 2.0, (SCREEN[1] - PANEL[1]) / 2.0)    # where the panel stops: the middle of the screen
PANEL_START = (PANEL_POS[0], -PANEL[1] - 20.0)       # off the top of the screen
GOLD, WHITE, LIGHT = (1.0, 0.84, 0.25), (0.97, 0.93, 0.84), (0.80, 0.84, 0.94)   # gold, cream, pale blue
BRASS, BUTTON_TEXT = (1.0, 0.84, 0.25), (0.97, 0.94, 0.86)
ROWS = [('powder', 'GUNPOWDER +20'), ('balls', 'CANNON BALLS +5'), ('cannon', 'NEW CANNON'), ('repair', 'REPAIR CASTLE'), ('crowd', 'CROWD CONTROL')]
ROW_Y0, ROW_DY = 106.0, 54.0
DIVIDER_Y = 148                      # the line above the close button, art px (444 units)
TAX_DIVIDER_Y = 51                   # the line under the tax row, art px (153 units)
TAX_MIN, TAX_MAX, TAX_STEP = 0.0, 60.0, 2.5   # the same as in economy.lua: 26 units under the last BUY button, 16 above CLOSE
CLOSE_Y = 460.0

def make_panel(path):
    im = Image.new('RGBA', (PW, PH), (0, 0, 0, 0)); px = im.load()
    for y in range(PH):
        for x in range(PW):
            px[x, y] = (6, 10, 30, 255)                                  # the dark outline
    for y in range(1, PH - 1):
        for x in range(1, PW - 1):
            px[x, y] = (236, 214, 140, 255)                               # the gold frame
    for y in range(2, PH - 2):
        for x in range(2, PW - 2):
            px[x, y] = (14, 20, 44, 244)                                 # the navy inside
    for x in range(4, PW - 4): px[x, 17] = (80, 96, 146, 255)            # the line under the title
    for x in range(4, PW - 4): px[x, TAX_DIVIDER_Y] = (80, 96, 146, 255) # the line between the tax and the shop
    for x in range(4, PW - 4): px[x, DIVIDER_Y] = (80, 96, 146, 255)      # and above the close button (clear of the last row and of the button)
    for x, y in ((0, 0), (PW - 1, 0), (0, PH - 1), (PW - 1, PH - 1)): px[x, y] = (0, 0, 0, 0)
    im.save(path)

def colour(c, a=1.0): return {'r': c[0], 'g': c[1], 'b': c[2], 'a': a}

def style(props=None, mats=None):
    return json.dumps({'properties': [{'key': k, 'value': v} for k, v in (props or [])],
                       'materials': mats or []}, separators=(',', ':'))

FLAGS = {'ClipChildren': False, 'Enabled': True, 'LockedInEditor': False, 'VisibleInEditor': True, 'VisibleInGame': True}

def widget(wid, name, wtype, pos, size, text=None, st='', anim='', tab=0, children=None):
    w = {'animation': anim, 'flags': dict(FLAGS), 'id': wid, 'name': name, 'position': {'x': float(pos[0]), 'y': float(pos[1])},
         'size': {'w': float(size[0]), 'h': float(size[1])}, 'style': st, 'tab_index': tab, 'type': wtype}
    if text is not None:
        w['text'] = text
    if wtype == 'Label':
        w['line_height'] = 1.0
    if children is not None:
        w['widgets'] = children
    return w

def label(wid, name, pos, size, text, font, fsize, col, align, line_height=1.0):
    props = [('text-font', 'app://fonts/' + font), ('text-size', fsize), ('text-color', colour(col)), ('text-horizontal-align', align),
             ('text-vertical-align', 'Center')]
    w = widget(wid, name, 'Label', pos, size, text, style(props, [{'key': 'background', 'type': 'Null'}, {'key': 'border', 'type': 'Null'}]))
    w['line_height'] = line_height
    return w

def button(wid, name, pos, size, text, tab):
    navy, hover, pressed, off = (0.16, 0.22, 0.43), (0.27, 0.38, 0.70), (0.10, 0.14, 0.30), (0.12, 0.14, 0.20)
    mats = [{'key': 'button-background', 'type': 'Color', 'color': colour(navy)},
            {'key': 'hovered/button-background', 'type': 'Color', 'color': colour(hover)},
            {'key': 'pressed/button-background', 'type': 'Color', 'color': colour(pressed)},
            {'key': 'disabled/button-background', 'type': 'Color', 'color': colour(off)},
            {'keys': ['button-border', 'hovered/button-border', 'pressed/button-border'], 'type': 'Color', 'color': colour(BRASS)},
            {'key': 'disabled/button-border', 'type': 'Color', 'color': colour((0.35, 0.35, 0.40))}]
    props = [('text-font', 'app://fonts/orbitron-black.otf'), ('text-size', 18), ('text-color', colour(BUTTON_TEXT)),
             ('disabled/text-color', colour((0.5, 0.5, 0.55))), ('shape', 'Rect'), ('button-shape', 'Rect'),
             # the disabled button has the same font, size and border as the others (the default style gives it a lighter font)
             ('disabled/text-font', 'app://fonts/orbitron-black.otf'), ('disabled/text-size', 18)]
    for state in ('', 'hovered/', 'pressed/', 'disabled/'):
        props.append((state + 'border-width', 2.0))
    return widget(wid, name, 'PushButton', pos, size, text, style(props, mats), tab=tab)

def spinbox(wid, name, pos, size, value, tab):
    navy, gold = (0.12, 0.17, 0.34), BRASS
    mats = [{'key': 'text-edit-background', 'type': 'Color', 'color': colour(navy)},
            {'key': 'text-edit-border', 'type': 'Color', 'color': colour(gold)},
            {'key': 'button-background', 'type': 'Color', 'color': colour((0.16, 0.22, 0.43))},
            {'key': 'hovered/button-background', 'type': 'Color', 'color': colour((0.27, 0.38, 0.70))},
            {'key': 'pressed/button-background', 'type': 'Color', 'color': colour((0.10, 0.14, 0.30))},
            {'keys': ['button-border', 'hovered/button-border', 'pressed/button-border'], 'type': 'Color', 'color': colour(gold)}]
    props = [('edit-text-font', 'app://fonts/orbitron-black.otf'), ('edit-text-size', 20), ('edit-text-color', colour(WHITE)),
             ('text-font', 'app://fonts/orbitron-black.otf'), ('text-size', 20), ('text-color', colour(WHITE)),
             ('shape', 'Rect'), ('border-width', 2.0)]
    w = widget(wid, name, 'SpinBox', pos, size, None, style(props, mats), tab=tab)
    w.update({'min': TAX_MIN, 'max': TAX_MAX, 'precision': 1, 'single_step': TAX_STEP, 'value': value})
    return w

def build_ui():
    kids = [label('ShpTitle0001', 'title', (24, 10), (220, 44), 'OFFICE', 'AtariFontFullVersion.ttf', 32, GOLD, 'Left', 1.25),
            label('ShpHint00001', 'hint', (250, 22), (206, 22), 'O OR ESC TO CLOSE', 'orbitron-medium.otf', 12, LIGHT, 'Right'),
            label('ShpMoney0001', 'money', (24, 56), (432, 36), 'MONEY 0', 'orbitron-black.otf', 22, WHITE, 'Left')]
    # the tax row: the caption and the spin box (the tax rate in percent)
    kids.append(label('ShpNameTax001', 'name_tax', (24, ROW_Y0), (250, 44), 'TAX RATE %', 'orbitron-medium.otf', 16, WHITE, 'Left'))
    kids.append(spinbox('ShpTaxSpin001', 'tax', (322, ROW_Y0 + 2), (140, 40), 20.0, 1))
    # the shop: a row for every item
    for i, (key, text) in enumerate(ROWS):
        y = ROW_Y0 + (i + 1) * ROW_DY
        kids.append(label('ShpName%d0001' % i, 'name_' + key, (24, y), (250, 44), text, 'orbitron-medium.otf', 16, WHITE, 'Left'))
        kids.append(label('ShpPrice%d001' % i, 'price_' + key, (270, y), (84, 44), '0', 'orbitron-black.otf', 18, GOLD, 'Right'))
        kids.append(button('ShpBuy%d000001' % i, 'buy_' + key, (370, y + 2), (92, 40), 'BUY', i + 2))
    kids.append(button('ShpClose00001', 'close', (170, CLOSE_Y), (140, 34), 'CLOSE', 8))
    anim = ('$OnOpen\nmove %.1f %.1f\ninterpolation EaseOutCubic\nduration 0.35\n\n$OnClose\nmove %.1f %.1f\ninterpolation EaseInCubic\nduration 0.25\n'
            % (PANEL_POS[0], PANEL_POS[1], PANEL_START[0], PANEL_START[1]))
    panel_style = style([], [{'key': 'border', 'type': 'Null'}, {'key': 'background', 'type': 'Reference', 'material': 'SSShopPanelMat'}])
    panel = widget('ShpPanel00001', 'panel', 'Form', PANEL_START, PANEL, None, panel_style, anim=anim, children=kids)
    root = widget('ShpRoot000001', 'Form', 'Form', (0, 0), SCREEN, None,
                  style([], [{'key': 'border', 'type': 'Null'}, {'key': 'background', 'type': 'Null'}]), children=[panel])
    return {'flags': {'EnableVirtualKeys': False, 'WantsKeyEvents': True, 'WantsMouseEvents': False},
            'id': 'SSShopUI', 'keymap_file': 'app://ui/keymap/default.json', 'name': 'Office', 'resource_id': 'SSShopUI',
            'resource_name': 'Office', 'resource_ver': 1, 'script_file': 'SSOfficeScript', 'style_file': 'app://ui/style/default.json',
            'style_string': '', 'widgets': [{'widgets': [root]}]}

def main(d, out):
    make_panel(os.path.join(d, 'textures/ui/shop_panel.png'))
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    flat_mat = [m for m in content['materials'] if m['resource_name'] == 'Cannon Base'][0]
    mat = cp(flat_mat)
    mid = 'SSShopPanelMat'
    mat.update({'id': mid, 'resource_id': mid, 'name': 'Shop Panel', 'resource_name': 'Shop Panel'})
    t = mat['texture_maps'][0]; t['id'] = mid + 'Map'; mat['active_texture_map'] = t['id']
    t['textures'][0].update({'id': mid + 'Tex', 'name': 'shop_panel', 'file': 'ws://textures/ui/shop_panel.png'})
    script = {'id': 'SSOfficeScript', 'name': 'Office', 'owner': '', 'resource_id': 'SSOfficeScript', 'resource_name': 'Office', 'resource_ver': 1,
              'type': 'Unspecified', 'uri': 'ws://lua/SSOfficeScript.lua'}
    json.dump({'materials': [mat], 'uis': [build_ui()], 'scripts': [script]}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
