#!/usr/bin/env python3
"""Adds the big red button of the nuclear solution to the Office UI of a workspace (the Office is edited by hand in the editor, so this patches the UI that is in
content.json instead of building it again): a red push button 'nuke' under the panel of the Office. It is a sibling of the panel (a child of the root form), not a child: a mouse click outside
of the rectangle of a widget never reaches its children. It has no animation and stays where it is (an animated button jumped away and came back when its text was changed by
the click: the animation was started again): it is there when the Office is open and goes with it. game.lua counts the presses (PressNuke) and sets its text (Nuke.ButtonText); lua/SSOfficeScript.lua plays its sounds.
usage: add_nuke_button.py <content.json> <out-dir>   writes uis.json (the Office UI) to <out-dir>; import it
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_shop as shop

SIZE = (300.0, 60.0)
PANEL_FINAL_Y, PANEL_H = 127.5, 513.0                              # the panel of the Office (where the animation of the widget 'panel' stops)
GAP = 13.5                                                         # between the bottom of the panel and the button
FINAL = (362.0, PANEL_FINAL_Y + PANEL_H + GAP)                     # (the middle of the screen, 1024 wide)

def red_button(wid, name, text):
    red, hover, pressed, off = (0.80, 0.07, 0.07), (0.98, 0.20, 0.16), (0.50, 0.03, 0.03), (0.30, 0.10, 0.10)
    mats = [{'key': 'button-background', 'type': 'Color', 'color': shop.colour(red)},
            {'key': 'hovered/button-background', 'type': 'Color', 'color': shop.colour(hover)},
            {'key': 'pressed/button-background', 'type': 'Color', 'color': shop.colour(pressed)},
            {'key': 'disabled/button-background', 'type': 'Color', 'color': shop.colour(off)},
            {'keys': ['button-border', 'hovered/button-border', 'pressed/button-border'], 'type': 'Color', 'color': shop.colour((1.0, 0.84, 0.25))},
            {'key': 'disabled/button-border', 'type': 'Color', 'color': shop.colour((0.35, 0.35, 0.40))}]
    props = [('text-font', 'app://fonts/orbitron-black.otf'), ('text-size', 22), ('text-color', shop.colour((1.0, 1.0, 1.0))),
             ('disabled/text-color', shop.colour((0.5, 0.5, 0.55))), ('shape', 'Rect'), ('button-shape', 'Rect'),
             ('disabled/text-font', 'app://fonts/orbitron-black.otf'), ('disabled/text-size', 22)]
    for state in ('', 'hovered/', 'pressed/', 'disabled/'):
        props.append((state + 'border-width', 4.0))
    return shop.widget(wid, name, 'PushButton', FINAL, SIZE, text, shop.style(props, mats), tab=20)

def main(src, out):
    c = json.load(open(src))
    ui = [u for u in c['uis'] if u['name'] == 'Office'][0]
    def walk(ws):
        for w in ws:
            if isinstance(w, dict):
                yield w
                yield from walk(w.get('widgets', []))
    for w in list(walk(ui['widgets'])):
        if 'widgets' in w:
            w['widgets'] = [c for c in w['widgets'] if c.get('name') != 'nuke']        # (again: replace the old one, wherever it is)
    root = [w for w in walk(ui['widgets']) if w.get('name') == 'Form'][0]
    root['widgets'].append(red_button('ShpNuke0000001', 'nuke', 'DO NOT PRESS'))
    os.makedirs(out, exist_ok=True)
    json.dump({'uis': [ui]}, open(os.path.join(out, 'uis.json'), 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
