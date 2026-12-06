#!/usr/bin/env python3
"""Adds the focus marker to the 'Cannon Panel' entity: a text node 'Focus' ('>', gold) just left of the text of the line that the keys Up and Down change
(Angle or Charge: game.lua moves it between the two lines, Tab switches). The panel is read from content.json (so the entity is as it is in the workspace) and the
node is added at the end of the children of the root: the other nodes and the scene are untouched.

usage: add_panel_focus.py <baller-dir> <out-dir>   writes entities.json to <out-dir> (import it)
"""
import sys, os, json

def main(d, out):
    os.makedirs(out, exist_ok=True)
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    ent = cp([e for e in content['entities'] if e['id'] == 'SSCannonPanel'][0])
    if any(n['name'] == 'Focus' for n in ent['nodes']):
        ent['nodes'] = [n for n in ent['nodes'] if n['name'] != 'Focus']
        root = ent['render_tree']['children'][0]
        root['children'] = [c for c in root['children'] if c['node']['id'] != 'CnPnFocus001']
    angle = [n for n in ent['nodes'] if n['name'] == 'Angle'][0]
    node = cp(angle)
    node.update({'class': 'CnPnFocus001', 'name': 'Focus', 'position': {'x': 96.0, 'y': angle['position']['y']}, 'size': {'x': 16.0, 'y': 24.0}})
    ti = node['text_item']
    ti.update({'text': '>', 'font_name': 'app://fonts/orbitron-black.otf', 'font_size': 16, 'horizontal_align': 'Left', 'raster_width': 16, 'raster_height': 24,
               'text_color': {'a': 1.0, 'r': 1.0, 'g': 0.84, 'b': 0.25}})
    ent['nodes'].append(node)
    ent['render_tree']['children'][0]['children'].append({'node': {'id': node['class']}})
    json.dump({'entities': [ent]}, open(os.path.join(out, 'entities.json'), 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
