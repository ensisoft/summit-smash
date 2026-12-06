#!/usr/bin/env python3
"""Builds the protest crowds that appear on the green meadow in front of the castle when the people
strike or revolt:
  'Strike Crowd' - people with banners (a coin crossed out, scribbled demands, a fist, a sign) that bob up and down,
  'Revolt Crowd' - an angry mob that jumps and shouts with pitchforks, torches and flags.
Every person is a sprite node. The material has a looping texture map (4 frames) for every person variant (a row of the sheet)
and the nodes have different time scales so that nobody moves in step. The textures are textures/crowd/strike_people.png and
revolt_people.png. The game script (game.lua) shows a crowd (entity SetVisible) with an entrance animation: the people walk up from
the road to their places (translation animations with random delays).

usage: build_crowds.py <baller-dir> <out-json>
"""
import sys, os, json, random
from PIL import Image

CW, CH = 14, 26                      # the drawing area of a person, art px: feet on the last row
PAD = 1                              # room for the outline
FW, FH = CW + 2 * PAD, CH + 2 * PAD  # the frame
FRAMES = 4
SCALE = 2                            # units per art px
FPS = 5.0
OUT = (30, 22, 22, 255)
WOOD = (130, 92, 56, 255)
STEEL = (170, 176, 186, 255)

def rgba(c): return tuple(c) + (255,)

class Art:
    def __init__(self): self.im = Image.new('RGBA', (FW, FH), (0, 0, 0, 0)); self.px = self.im.load()
    def put(self, x, y, c):
        if 0 <= x < CW and 0 <= y < CH: self.px[x + PAD, y + PAD] = c
    def rect(self, x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1): self.put(x, y, c)
    def outline(self):
        src = self.im.copy().load()
        for y in range(FH):
            for x in range(FW):
                if src[x, y][3]: continue
                if any(0 <= x + dx < FW and 0 <= y + dy < FH and src[x + dx, y + dy][3] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    self.px[x, y] = OUT

def banner(a, kind, frame, lift):
    """The cloth or sign on a pole at x = 10. The lower rows sway sideways in some frames."""
    def sway(y):                     # the horizontal offset of a row of the cloth
        return {0: 0, 1: (-1 if y >= 5 else 0), 2: 0, 3: (-1 if y <= 3 else 0)}[frame]
    for y in range(0, 9): a.put(10, y + lift, rgba(WOOD[:3]))                          # the pole
    cloth = {'coin_x': (240, 240, 228), 'scribble': (240, 240, 228), 'red_fist': (200, 52, 46), 'sign': (150, 110, 70)}[kind]
    for y in range(1, 8):
        for x in range(1, 10): a.put(x + sway(y), y + lift, rgba(cloth))
    def mark(x, y, c): a.put(x + sway(y), y + lift, rgba(c))
    if kind == 'coin_x':
        for yy in range(3, 6):
            for xx in range(4, 7): mark(xx, yy, (240, 196, 60))
        for i in range(7):
            mark(1 + round(i * 8 / 6.0), 1 + i, (214, 40, 40)); mark(9 - round(i * 8 / 6.0), 1 + i, (214, 40, 40))
    elif kind == 'scribble':
        for x in range(1, 10): mark(x, 1, (214, 40, 40))
        for y in (3, 5):
            for x in range(2, 9):
                if (x + y) % 4: mark(x, y, (40, 40, 52))
    elif kind == 'red_fist':
        for yy in range(3, 7):
            for xx in range(4, 7): mark(xx, yy, (250, 244, 236))
        mark(4, 2, (250, 244, 236)); mark(6, 2, (250, 244, 236)); mark(7, 4, (250, 244, 236))
    elif kind == 'sign':
        for y in (3, 5):
            for x in range(2, 9):
                if (x + y) % 3: mark(x, y, (250, 244, 236))

def weapon(a, kind, frame, lift):
    for y in range(3 if kind == 'torch' else 2, 9): a.put(10, y + lift, rgba(WOOD[:3]))
    if kind == 'pitchfork':
        for x in range(8, 13): a.put(x, 2 + lift, rgba(STEEL[:3]))
        for x in (8, 10, 12):
            a.put(x, 1 + lift, rgba(STEEL[:3])); a.put(x, 0 + lift, rgba(STEEL[:3]))
    elif kind == 'torch':
        h = (0, 1, 0, 2)[frame]                                                 # the flame flickers
        for y in range(0, 3): a.put(10, y + lift - 0, rgba((255, 150, 30)))
        for y in range(1 - h // 2 if h else 1, 3):
            a.put(9, y + lift, rgba((250, 100, 30))); a.put(11, y + lift, rgba((250, 100, 30)))
        a.put(10, 1 + lift, rgba((255, 230, 120))); a.put(10, 2 + lift, rgba((255, 230, 120)))
        if h: a.put(10 + (1 if h == 2 else -1), 0 + lift, rgba((255, 200, 60)))
    elif kind == 'flag':
        def sway(y): return {0: 0, 1: (-1 if y >= 4 else 0), 2: 0, 3: (-1 if y <= 2 else 0)}[frame]
        for y in range(1, 7):
            for x in range(2, 10): a.put(x + sway(y), y + lift, rgba((150, 28, 30)))
        for (x, y) in ((5, 3), (6, 3), (5, 4), (6, 4), (4, 2), (7, 5)): a.put(x + sway(y), y + lift, rgba((20, 16, 16)))

def person(style, kind, frame, angry):
    """One frame of one person. The strike people bob, the revolt people jump (the feet leave the ground) with both arms up and
    the mouth open."""
    shirt, skin, hair = style
    a = Art()
    bob = (0, 1, 0, 1)[frame] if not angry else (0, 2, 0, 2)[frame]
    jump = bob if angry else 0
    lift = jump                                                               # the pole and everything move up with the jump
    BY = 2                                                                    # room above for the jump
    top = CH - 24 - jump                                                      # the top row of the figure
    def yy(y): return y + BY - (0 if angry else 0) - jump
    # the legs and the feet (static for the strikers, lifted for a jump)
    leg = rgba((52, 56, 78))
    for x0 in (4, 8):
        for y in range(20, 24 + 1): a.put(x0, yy(y + 1) + (0 if angry else 0), leg); a.put(x0 + 1, yy(y + 1), leg)
    body_up = 0 if angry else bob
    # the torso
    for y in range(13, 20):
        for x in range(4, 10): a.put(x, yy(y + 1) - body_up, rgba(shirt))
    for x in range(4, 10): a.put(x, yy(20) - body_up, rgba((50, 40, 36)))
    # the head
    for y in range(8, 13):
        for x in range(5, 9): a.put(x, yy(y + 1) - body_up, rgba(skin))
    for x in range(5, 9): a.put(x, yy(9) - body_up, rgba(hair))
    a.put(4, yy(10) - body_up, rgba(hair)); a.put(9, yy(10) - body_up, rgba(hair))
    a.put(5, yy(11) - body_up, rgba((30, 24, 24))); a.put(8, yy(11) - body_up, rgba((30, 24, 24)))
    if angry:
        a.put(6, yy(13) - body_up, rgba((130, 20, 24))); a.put(7, yy(13) - body_up, rgba((130, 20, 24)))
        a.put(5, yy(10) - body_up, rgba((30, 24, 24))); a.put(8, yy(10) - body_up, rgba((30, 24, 24)))   # frowning brows
    else:
        a.put(6, yy(13) - body_up, rgba((150, 80, 70)))
    # the arms: the right one holds the pole up. The strikers' other arm hangs, the mob raises both.
    for y in range(9 if angry else 8, 15): a.put(10, yy(y + 2) - body_up, rgba(skin))
    a.put(10, yy(9 if angry else 8) - body_up, rgba(skin))
    for y in (range(9, 15) if angry else range(14, 19)): a.put(3, yy(y + 1) - body_up, rgba(skin) if angry else rgba(shirt))
    if not angry: a.put(3, yy(19) - body_up, rgba(skin))
    # what is held up
    shift = BY - jump
    if angry: weapon(a, kind, frame, shift)
    else: banner(a, kind, frame, shift)
    a.outline()
    return a.im

STRIKE = [((60, 110, 190), (236, 190, 150), (70, 45, 30), 'coin_x'), ((190, 70, 60), (200, 150, 110), (30, 25, 25), 'scribble'),
          ((70, 150, 90), (240, 200, 160), (200, 160, 60), 'red_fist'), ((220, 190, 70), (170, 120, 90), (40, 30, 30), 'sign'),
          ((150, 90, 170), (236, 190, 150), (120, 70, 40), 'coin_x'), ((90, 90, 100), (210, 165, 125), (60, 60, 60), 'scribble')]
REVOLT = [((120, 60, 50), (236, 190, 150), (60, 40, 30), 'pitchfork'), ((80, 80, 90), (200, 150, 110), (30, 25, 25), 'torch'),
          ((110, 70, 40), (240, 200, 160), (200, 160, 60), 'flag'), ((60, 90, 70), (170, 120, 90), (40, 30, 30), 'pitchfork'),
          ((140, 50, 50), (236, 190, 150), (120, 70, 40), 'torch'), ((70, 70, 110), (210, 165, 125), (60, 60, 60), 'torch')]

def make_sheet(path, styles, angry):
    sheet = Image.new('RGBA', (FW * FRAMES, FH * len(styles)), (0, 0, 0, 0))
    for r, (shirt, skin, hair, kind) in enumerate(styles):
        for f in range(FRAMES): sheet.paste(person((shirt, skin, hair), kind, f, angry), (f * FW, r * FH))
    sheet.save(path)

def main(d, out):
    os.makedirs(os.path.join(d, 'textures/crowd'), exist_ok=True)
    make_sheet(os.path.join(d, 'textures/crowd/strike_people.png'), STRIKE, False)
    make_sheet(os.path.join(d, 'textures/crowd/revolt_people.png'), REVOLT, True)
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    cannon = [e for e in content['entities'] if e['resource_name'] == 'Left Cannon'][0]
    marker = [e for e in content['entities'] if e['id'] == 'SSCannonMarker'][0]
    flat_mat = [m for m in content['materials'] if m['resource_name'] == 'Cannon Base'][0]
    scene = cp([s for s in content['scenes'] if s['resource_name'] == 'Game Scene'][0])
    materials, entities = [], []
    for key, title, styles, angry, count, spacing, fname in (('Strike', 'Strike Crowd', STRIKE, False, 9, 25.0, 'strike_people.png'),
                                                       ('Revolt', 'Revolt Crowd', REVOLT, True, 10, 22.0, 'revolt_people.png')):
        mid = 'SS%sPeopleMat' % key
        mat = cp(flat_mat)
        mat.update({'id': mid, 'resource_id': mid, 'name': title + ' People', 'resource_name': title + ' People', 'type': 'Sprite'})
        mat['flags']['BlendFrames'] = False
        mat['uniforms'] = [{'name': 'kBaseColor', 'value': {'a': 1.0, 'b': 1.0, 'g': 1.0, 'r': 1.0}}]
        tex_tpl = cp(flat_mat['texture_maps'][0]['textures'][0])
        maps = []
        for r in range(len(styles)):
            textures = []
            for f in range(FRAMES):
                t = cp(tex_tpl)
                t.update({'id': '%sTex%d%d' % (mid, r, f), 'name': fname[:-4], 'file': 'ws://textures/crowd/' + fname,
                          'rect': {'x': f / float(FRAMES), 'y': r / float(len(styles)), 'w': 1.0 / FRAMES, 'h': 1.0 / len(styles)}})
                textures.append(t)
            maps.append({'fps': FPS, 'id': '%sMap%d' % (mid, r), 'looping': True, 'name': 'Variant%d' % r, 'rect_name0': '', 'rect_name1': '',
                         'sampler_name0': '', 'sampler_name1': '', 'textures': textures, 'type': 'Sprite'})
        mat['texture_maps'] = maps
        mat['active_texture_map'] = maps[0]['id']
        materials.append(mat)
        ent = cp(marker)
        root = cp(marker['nodes'][0]); root['class'] = 'Crowd%sRoot01' % key
        nodes = [root]
        rnd = random.Random(7 if angry else 3)
        for i in range(count):
            back = i % 2 == 0                                                 # two rows: the back row is a bit higher up
            row_y = -9.0 if back else 3.0
            x = -(count - 1) * spacing / 2.0 + i * spacing + rnd.uniform(-4.0, 4.0)
            n = cp([n for n in cannon['nodes'] if n['name'] == 'base'][0])
            n.update({'class': 'Crowd%sP%02d' % (key, i), 'name': 'Person%d' % i,
                      'position': {'x': round(x, 1), 'y': row_y - FH * SCALE / 2.0 + SCALE * 1.0},
                      'size': {'x': float(FW * SCALE), 'y': float(FH * SCALE)}})
            di = n['drawable_item']
            di['material'] = mid; di['layer'] = 0 if back else 1
            di['timescale'] = round(rnd.uniform(0.75, 1.3), 2)
            di['material_params'] = [{'name': 'active_texture_map', 'value': maps[i % len(maps)]['id']}]
            nodes.append(n)
        ent.update({'id': 'SS%sCrowd' % key, 'resource_id': 'SS%sCrowd' % key, 'name': title, 'resource_name': title,
                    'nodes': nodes, 'tracks': [], 'idle_track': '', 'script_file': ''})
        ent['render_tree'] = {'children': [{'children': [{'node': {'id': n['class']}} for n in nodes[1:]], 'node': {'id': root['class']}}], 'node': None}
        entities.append(ent)
        # one scene node for every castle (the player and the CPU): the root is at the feet line of the people, the middle
        # of the meadow in front of the castle (below the foundation). The nodes of the CPU are called 'Cpu<name>'.
        for owner, castle_name, prefix in (('Player', 'Player', ''), ('Cpu', 'CPU', 'Cpu')):
            castle = [n for n in scene['nodes'] if n['name'] == castle_name][0]
            name = prefix + key + 'Crowd'
            node_id = 'Crowd%s%sNode1' % (key, owner)
            scene['nodes'] = [n for n in scene['nodes'] if n['name'] != name]
            scene['render_tree']['children'] = [c for c in scene['render_tree']['children'] if c['node']['id'] not in (node_id, 'Crowd%sNode01' % key)]
            tpl = cp([n for n in scene['nodes'] if n['entity'] == 'SSCannonMarker'][0])
            tpl.update({'entity': 'SS%sCrowd' % key, 'id': node_id, 'name': name, 'render_layer': 2,
                        'position': {'x': castle['position']['x'], 'y': 656.0}})
            scene['nodes'].append(tpl)
            scene['render_tree']['children'].append({'node': {'id': tpl['id']}})
    json.dump({'materials': materials, 'entities': entities, 'scenes': [scene]}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
