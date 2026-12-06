#!/usr/bin/env python3
"""Builds the 'Shot Trace' entity (id SSShotTrace) that shows the last shot of a cannon slot to the player: a dotted line along the path of the ball
(Dot0 .. Dot119), a cross (Mark) where it landed and the wind of that shot as a gold text with a static arrow under it (ArrowPivot / Arrow, the arrow of the wind indicator) (Wind, with an outline of 8 dark copies WindO0 .. WindO7 behind it) near the top of the path.
The game script (game.lua, ShowTrace) moves the nodes to the scene positions of the path. The entity sits at the scene origin (scene node 'ShotTrace', render
layer 2), so the nodes are placed in scene coordinates. Textures: textures/ui/trace_dot.png, trace_mark.png, trace_plate.png.

usage: build_shot_trace.py <baller-dir> <out-json>
"""
import sys, os, json, math
from PIL import Image

DOTS = 120
OFF = -600.0         # the unused nodes wait far outside of the screen

def make_textures(d):
    out = os.path.join(d, 'textures/ui')
    # a dot: 6 x 6, a pale yellow ball with a dark outline
    dot = Image.new('RGBA', (6, 6), (0, 0, 0, 0)); p = dot.load()
    for y in range(6):
        for x in range(6):
            r = math.hypot(x - 2.5, y - 2.5)
            if r <= 2.9: p[x, y] = (24, 20, 44, 255)
            if r <= 1.9: p[x, y] = (255, 240, 170, 255)
    dot.save(os.path.join(out, 'trace_dot.png'))
    # the cross: 13 x 13, a thick red X with a dark outline
    mark = Image.new('RGBA', (13, 13), (0, 0, 0, 0)); p = mark.load()
    def put(x, y, c):
        if 0 <= x < 13 and 0 <= y < 13: p[x, y] = c
    for i in range(2, 11):
        for ox in range(-2, 3):
            for oy in range(-2, 3):
                put(i + ox, i + oy, (24, 20, 44, 255)); put(12 - i + ox, i + oy, (24, 20, 44, 255))
    for i in range(2, 11):
        for ox in range(-1, 1):
            put(i + ox, i, (255, 90, 70, 255)); put(12 - i + ox, i, (255, 90, 70, 255))
            put(i, i + ox + 1, (255, 90, 70, 255)); put(12 - i, i + ox + 1, (255, 90, 70, 255))
    mark.save(os.path.join(out, 'trace_mark.png'))

def build(d, out):
    make_textures(d)
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    base_mat = [m for m in content['materials'] if m['id'] == 'SSCannonBase'][0]
    cannon = [e for e in content['entities'] if e['resource_name'] == 'Left Cannon'][0]
    panel = [e for e in content['entities'] if e['resource_name'] == 'Cannon Panel'][0]
    marker = [e for e in content['entities'] if e['id'] == 'SSCannonMarker'][0]
    def material(mid, name, fname):
        m = cp(base_mat)
        m.update({'id': mid, 'resource_id': mid, 'name': name, 'resource_name': name})
        tm = m['texture_maps'][0]; tm['id'] = mid + 'Map'; m['active_texture_map'] = tm['id']
        tm['textures'][0].update({'id': mid + 'Tex', 'name': fname[:-4], 'file': 'ws://textures/ui/' + fname})
        return m
    materials = [material('SSTraceDotMat', 'Trace Dot Material', 'trace_dot.png'), material('SSTraceMarkMat', 'Trace Mark Material', 'trace_mark.png'),
                 ]
    sprite_tmpl = [n for n in cannon['nodes'] if n['name'] == 'base'][0]
    text_tmpl = [n for n in panel['nodes'] if n['name'] == 'Angle'][0]
    def sprite(cid, name, size, mat, layer):
        n = cp(sprite_tmpl)
        n.update({'class': cid, 'name': name, 'position': {'x': OFF, 'y': OFF}, 'size': {'x': float(size[0]), 'y': float(size[1])}})
        di = n['drawable_item']; di['material'] = mat; di['layer'] = layer
        di['flags']['EnableLight'] = False; di['flags']['EnableFog'] = False; di['flags']['PP_EnableBloom'] = False
        return n
    def text(cid, name, size, layer):
        n = cp(text_tmpl)
        n.update({'class': cid, 'name': name, 'position': {'x': OFF, 'y': OFF}, 'size': {'x': float(size[0]), 'y': float(size[1])}})
        ti = n['text_item']
        ti.update({'font_name': 'app://fonts/orbitron-black.otf', 'font_size': 16, 'horizontal_align': 'Center', 'vertical_align': 'Center', 'layer': layer,
                   'raster_width': int(size[0]), 'raster_height': int(size[1]), 'text': '', 'line_height': 1.0,
                   'text_color': {'a': 1.0, 'r': 1.0, 'g': 0.94, 'b': 0.67}})       # the colour of the dots
        return n
    nodes = []
    root = cp(marker['nodes'][0]); root.update({'class': 'ShTrRoot00001', 'name': 'root'}); nodes.append(root)
    for i in range(DOTS):
        nodes.append(sprite('ShTrDot%05d' % i, 'Dot%d' % i, (6, 6), 'SSTraceDotMat', 1))
    nodes.append(sprite('ShTrMark0001', 'Mark', (26, 26), 'SSTraceMarkMat', 2))
    # the outline of the wind text: the text has no outline in the engine, so 8 copies in the dark navy of the HUDs are drawn behind it, a pixel off in every direction
    for i in range(8):
        o = text('ShTrWindO%04d' % i, 'WindO%d' % i, (180, 24), 3)
        o['text_item']['text_color'] = {'a': 1.0, 'r': 0.07, 'g': 0.08, 'b': 0.17}
        nodes.append(o)
    nodes.append(text('ShTrWind00001', 'Wind', (180, 24), 4))
    # the arrow under the text: the arrow of the wind indicator (the material SSWindArrowsMat, the maps Green / Orange / Red) on a pivot node that the script turns half a
    # circle for a wind to the left; not animated
    wind_ent = [e for e in content['entities'] if e['resource_name'] == 'Wind Indicator'][0]
    pivot = cp([n for n in wind_ent['nodes'] if n['name'] == 'ArrowPivot'][0])
    pivot.update({'class': 'ShTrPivot0001', 'name': 'ArrowPivot', 'position': {'x': OFF, 'y': OFF}})
    arrow = cp([n for n in wind_ent['nodes'] if n['name'] == 'Arrow'][0])
    arrow.update({'class': 'ShTrArrow0001', 'name': 'Arrow', 'position': {'x': 0.0, 'y': 0.0}, 'size': {'x': 40.0, 'y': 20.0}})
    arrow['drawable_item']['layer'] = 5
    nodes.append(pivot); nodes.append(arrow)
    ent = cp(marker)
    ent.update({'id': 'SSShotTrace', 'resource_id': 'SSShotTrace', 'name': 'Shot Trace', 'resource_name': 'Shot Trace', 'nodes': nodes, 'tracks': [], 'idle_track': '', 'script_file': ''})
    ent['flags'].update({'UpdateEntity': False, 'TickEntity': False})
    flat = [n for n in nodes[1:] if n['class'] not in ('ShTrPivot0001', 'ShTrArrow0001')]
    ent['render_tree'] = {'children': [{'children': [{'node': {'id': n['class']}} for n in flat] + [{'children': [{'node': {'id': 'ShTrArrow0001'}}], 'node': {'id': 'ShTrPivot0001'}}],
                                        'node': {'id': root['class']}}], 'node': None}
    json.dump({'materials': materials, 'entities': [ent]}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2])
