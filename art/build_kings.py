#!/usr/bin/env python3
"""Builds the kings: the leaders as kings in the empty king slot of their castle. A king is a bust (head, a red robe with a white ermine collar, a gold
crown) of the animal of the leader, drawn in the same style as the leader icons but at 1:1 (24 x 32 art px, the slot of a castle is 32 x 36).

  textures/kings/kings.png     a row of frames for every leader (Eagle, Bear, Panda, Moose), the frames of the animations next to each other
  The animations (CYCLES): Idle (the king breathes, a loop), Blink, Worried (the ball is coming: wide eyes, open mouth, the king trembles),
  Cheer (arms up, the crown bobs), Death (the crown flies off, the king slumps: X eyes), Dead (the last frame of the death, held).

The 'King' entity (id SSKing) has a sprite node for every leader (KingEagle, KingBear, KingPanda, KingMoose, all in the same place: the root of the
entity is at the feet of the king, bottom middle), a sprite material animation with a texture map for every leader and every cycle
(<Leader><Cycle>), and the animations (tracks) Idle (the idle track, loops: it runs the Blink cycles now and then), Worried, Cheer and Death, which
run the cycle of the king. The script SSKingScript (lua/SSKingScript.lua) shows the node of the leader (SetLeader) and plays the animations
(Worried, Cheer, Die, Reset); in the preview of the entity the keys 1 2 3 0 and 4 5 6 7 try them out.

Also: scene nodes 'PlayerKing' and 'CpuKing' (game.lua puts them at the king_spot of the castles and sets the leader).

usage: build_kings.py <baller-dir> <out-json> [contact-sheet.png]
"""
import sys, os, json
from PIL import Image

W, H = 24, 32                      # a frame, art px
LEADERS = ['Eagle', 'Bear', 'Panda', 'Moose', 'Cat']
OUT = (38, 26, 22, 255)
ROBE, ROBE_D, ERMINE = (178, 32, 44), (126, 22, 36), (246, 244, 238)
GOLD, GOLD_D, GOLD_L = (250, 204, 60), (196, 140, 26), (255, 240, 160)

def rgba(c): return tuple(c) + (255,)

class Art:
    def __init__(self):
        self.im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); self.px = self.im.load()
        self.ox, self.oy = 2, 6                         # the offset of the drawing (the leader icons are 20 x 20): the head moves with the pose
    def put(self, x, y, c):
        x += self.ox; y += self.oy
        if 0 <= x < W and 0 <= y < H: self.px[x, y] = rgba(c)
    def rect(self, x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1): self.put(x, y, c)
    def ellipse(self, cx, cy, rx, ry, c, shade=None):
        for y in range(-4, 30):
            for x in range(-4, 24):
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0:
                    self.put(x, y, shade if shade and (x - cx) / rx + (y - cy) / ry > 0.9 else c)
    def outline(self):
        src = self.im.copy(); sp = src.load()
        for y in range(H):
            for x in range(W):
                if sp[x, y][3] == 0 and any(0 <= x + dx < W and 0 <= y + dy < H and sp[x + dx, y + dy][3] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    self.px[x, y] = OUT

# per leader: skin colour of the hands, the eyes (the pixels of the left and the right eye), the colour of the eyes, the row of the mouth, the row of the crown band
LEADER = {
    'Eagle': dict(skin=(246, 246, 250), eyes=([(6, 10), (7, 10)], [(12, 10), (13, 10)]), eye=(24, 20, 20), mouth=None, crown=4),
    'Bear':  dict(skin=(150, 100, 62),  eyes=([(7, 10)], [(12, 10)]), eye=(24, 20, 20), mouth=15, crown=3),
    'Panda': dict(skin=(248, 248, 250), eyes=([(6, 10)], [(13, 10)]), eye=(250, 250, 250), mouth=15, crown=4),
    'Moose': dict(skin=(112, 80, 52),   eyes=([(7, 11)], [(12, 11)]), eye=(24, 20, 20), mouth=18, crown=4),
    'Cat':   dict(skin=(242, 228, 202), eyes=([], []), eye=(24, 20, 20), mouth=15, crown=4),   # the eyes of the cat are drawn by its head (they are big)
}

def robe(a):
    a.ellipse(10, 21.5, 9.6, 6.6, ROBE, ROBE_D)                            # the red robe
    a.ellipse(10, 17.6, 6.8, 2.4, ERMINE, (214, 214, 220))                  # the white ermine collar
    for x, y in ((6, 18), (10, 19), (14, 18)): a.put(x, y, (30, 26, 30))     # with the black tails

def head(a, leader, pose):
    """The head of the leader without a hat (from the icons), at the offset of the pose."""
    if leader == 'Eagle':
        a.ellipse(10, 11, 6.2, 6.0, (246, 246, 250), (214, 218, 232))
        for x, y in ((5, 8), (6, 8), (7, 9), (14, 8), (13, 8), (12, 9)): a.put(x, y, (24, 20, 20))      # the angry brows
    elif leader == 'Bear':
        a.ellipse(4.5, 6.5, 2.4, 2.4, (150, 100, 62)); a.ellipse(15.5, 6.5, 2.4, 2.4, (150, 100, 62))     # the ears
        a.ellipse(10, 11, 7.0, 6.6, (150, 100, 62), (120, 76, 46))
        a.ellipse(10, 14, 3.6, 2.6, (206, 164, 122)); a.rect(9, 13, 10, 13, (24, 20, 20))
        for x, y in ((6, 8), (7, 8), (13, 8), (12, 8)): a.put(x, y, (40, 30, 28))
    elif leader == 'Panda':
        a.ellipse(4.5, 5, 2.8, 2.8, (30, 30, 36)); a.ellipse(15.5, 5, 2.8, 2.8, (30, 30, 36))
        a.ellipse(10, 11, 7.0, 6.6, (248, 248, 250), (216, 218, 226))
        a.ellipse(6.5, 10.5, 2.3, 2.8, (30, 30, 36)); a.ellipse(13.5, 10.5, 2.3, 2.8, (30, 30, 36))
        a.rect(9, 13, 10, 13, (24, 22, 24))
    elif leader == 'Cat':
        fur, fur_d, fur_l = (242, 228, 202), (206, 184, 150), (252, 246, 232)
        for mirror in (False, True):                                                                  # the pointed ears with a pink inside
            px = (lambda x: 19 - x) if mirror else (lambda x: x)
            for y, (x0, x1) in enumerate([(3, 4), (3, 5), (3, 6), (3, 6), (4, 7)], start=3):
                for x in range(x0, x1 + 1): a.put(px(x), y, fur if x > x0 else fur_d)
            a.put(px(4), 5, (236, 150, 160)); a.put(px(4), 6, (236, 150, 160))
        a.ellipse(10, 11.5, 7.2, 6.4, fur, fur_d)
        a.ellipse(4.0, 14.5, 2.4, 2.0, fur_l); a.ellipse(16.0, 14.5, 2.4, 2.0, fur_l)                  # the fluffy cheeks
        a.rect(9, 13, 10, 13, (232, 120, 134))                                                          # the small flat nose
        for x, y in ((5, 7), (6, 7), (13, 7), (14, 7)): a.put(x, y, fur_d)                              # the brows
        for x0 in (5, 11):                                                                              # the big eyes
            if pose['eyes'] == 'open':
                a.rect(x0, 8, x0 + 3, 11, (74, 158, 214)); a.rect(x0 + 1, 9, x0 + 2, 11, (20, 28, 44)); a.put(x0 + 1, 9, (250, 250, 250))
            elif pose['eyes'] == 'wide':
                a.rect(x0, 7, x0 + 3, 11, (250, 250, 250)); a.rect(x0 + 1, 9, x0 + 2, 10, (20, 28, 44))
            elif pose['eyes'] == 'x':
                for (dx, dy) in ((0, 0), (3, 0), (1, 1), (2, 1), (1, 2), (2, 2), (0, 3), (3, 3)): a.put(x0 + dx, 8 + dy, (24, 20, 20))
            else:
                a.rect(x0, 10, x0 + 3, 10, (60, 44, 34))
    else:
        fur, fur_d, antler, antler_d = (112, 80, 52), (84, 58, 38), (218, 190, 134), (170, 140, 92)
        for mirror in (False, True):
            px = (lambda x: 19 - x) if mirror else (lambda x: x)
            for y, (x0, x1) in enumerate([(0, 3), (0, 4), (1, 5), (1, 5), (2, 6), (3, 6), (4, 6)], start=2):
                for x in range(x0, x1 + 1): a.put(px(x), y, antler if (x + y) % 3 else antler_d)
        a.ellipse(3.5, 10, 2.4, 1.5, fur); a.ellipse(16.5, 10, 2.4, 1.5, fur)
        a.ellipse(10, 11.5, 5.2, 6.2, fur, fur_d)
        a.ellipse(10, 16, 4.0, 3.4, (160, 122, 90)); a.put(8, 16, (40, 28, 24)); a.put(11, 16, (40, 28, 24))
        for x, y in ((6, 9), (7, 9), (12, 9), (13, 9)): a.put(x, y, fur_d)
    # the eyes
    info = LEADER[leader]
    for eye in info['eyes']:
        if not eye: continue
        cx, cy = eye[0]
        if pose['eyes'] == 'open':
            for (x, y) in eye: a.put(x, y, info['eye'])
        elif pose['eyes'] == 'wide':
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1): a.put(cx + dx, cy + dy, (250, 250, 250))
            for (x, y) in eye: a.put(x, y, (24, 20, 20))
        elif pose['eyes'] == 'x':
            for (dx, dy) in ((-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)): a.put(cx + dx, cy + dy, (24, 20, 20))
    # the mouth
    mouth = pose['mouth']
    yellow, shade = (250, 200, 50), (214, 156, 24)
    if leader == 'Eagle':                                                      # the hooked beak: the mouth is the gap in it
        a.rect(8, 11, 11, 11, yellow); a.rect(7, 12, 12, 12, yellow)
        gap = 0 if mouth in ('closed', 'smile') else 2
        for g in range(gap): a.rect(8, 13 + g, 11, 13 + g, (120, 34, 34))
        y = 13 + gap
        a.rect(8, y, 11, y, yellow); a.rect(8, y + 1, 11, y + 1, shade); a.rect(9, y + 2, 10, y + 2, shade)
    else:
        my = info['mouth']
        if mouth == 'closed':
            a.put(9, my, (60, 44, 44)); a.put(10, my, (60, 44, 44))
        elif mouth == 'open':
            a.rect(9, my, 10, my + 1, (110, 30, 36))
        elif mouth == 'smile':
            for (x, y) in ((8, my - 1), (9, my), (10, my), (11, my - 1)): a.put(x, y, (60, 44, 44))
        elif mouth == 'dead':
            a.rect(9, my, 10, my, (60, 44, 44)); a.put(10, my + 1, (214, 80, 96))
    if pose.get('sweat'):                                                      # a drop of sweat at the side of the head
        for (x, y) in ((17, 6 + pose['sweat']), (17, 7 + pose['sweat'])): a.put(x, y, (130, 200, 250))

def crown(a, leader, dx=0, dy=0):
    y = LEADER[leader]['crown'] + dy
    cx = 10 + dx
    a.rect(cx - 4, y, cx + 4, y + 1, GOLD); a.rect(cx - 4, y + 1, cx + 4, y + 1, GOLD_D)
    for px, h in ((cx - 4, 2), (cx, 3), (cx + 4, 2)):
        for k in range(1, h + 1): a.put(px, y - k, GOLD)
    a.put(cx - 4, y - 2, GOLD_L); a.put(cx, y - 3, GOLD_L)
    a.put(cx, y, (206, 36, 52)); a.put(cx - 2, y, (60, 110, 220)); a.put(cx + 2, y, (60, 110, 220))

def arms_up(a, leader):
    skin = LEADER[leader]['skin']
    for x in (0, 1, 18, 19):
        a.rect(x, 15, x, 21, ROBE)                                                # the sleeves go up
    for x in (0, 1, 18, 19):
        a.rect(x, 12, x, 14, skin)                                                # and the fists
    a.put(0, 11, skin); a.put(19, 11, skin)

def draw_king(leader, pose):
    a = Art()
    robe(a)
    if pose.get('arms'): arms_up(a, leader)
    a.ox += pose.get('dx', 0); a.oy += pose.get('dy', 0)
    head(a, leader, pose)
    a.ox, a.oy = 2 + pose.get('cdx', pose.get('dx', 0)), 6 + pose.get('cdy', 0) + (pose.get('dy', 0) if 'cdy' not in pose else 0)
    if not pose.get('no_crown'): crown(a, leader)
    a.outline()
    return a.im

def P(**k):
    base = dict(eyes='open', mouth='closed', dx=0, dy=0)
    base.update(k); return base

# The cycles: name -> (the poses of the frames, fps, looping)
CYCLES = {
    'Idle':    ([P(), P(dy=1)], 2.0, True),
    'Blink':   ([P(eyes='closed'), P(eyes='closed')], 8.0, False),
    'Worried': ([P(eyes='wide', mouth='open', dx=-1), P(eyes='wide', mouth='open', dx=1, sweat=1), P(eyes='wide', mouth='open', dx=-1, sweat=2), P(eyes='wide', mouth='open', dx=1, sweat=3)], 8.0, False),
    'Cheer':   ([P(arms=True, mouth='open'), P(arms=True, mouth='smile', dy=-1, cdy=-2), P(arms=True, mouth='open'), P(arms=True, mouth='smile', dy=-1, cdy=-2), P(arms=True, mouth='open')], 8.0, False),
    'Death':   ([P(eyes='wide', mouth='open'),
                 P(eyes='x', mouth='dead', dy=1, cdy=-3),
                 P(eyes='x', mouth='dead', dy=2, cdy=-6, cdx=0),
                 P(eyes='x', mouth='dead', dy=4, cdy=-3),
                 P(eyes='x', mouth='dead', dy=6, cdy=12, cdx=6),
                 P(eyes='x', mouth='dead', dy=7, cdy=13, cdx=6)], 6.0, False),
}
FINAL_POSE = CYCLES['Death'][0][-1]
ORDER = ['Idle', 'Blink', 'Worried', 'Cheer', 'Death', 'Dead']
def poses(cycle):
    return [FINAL_POSE] if cycle == 'Dead' else CYCLES[cycle][0]
def cycle_info(cycle):
    return (CYCLES[cycle][1], CYCLES[cycle][2]) if cycle != 'Dead' else (1.0, True)

def frame_list():
    """All the frames of a row of the sheet in order: [(cycle, index in the cycle)]."""
    return [(c, i) for c in ORDER for i in range(len(poses(c)))]

def make_sheet(path):
    frames = frame_list()
    sheet = Image.new('RGBA', (W * len(frames), H * len(LEADERS)), (0, 0, 0, 0))
    for row, leader in enumerate(LEADERS):
        for col, (cycle, i) in enumerate(frames):
            sheet.paste(draw_king(leader, poses(cycle)[i]), (col * W, row * H))
    sheet.save(path)
    return frames

FLAGS = {'ClipChildren': False}

def main(d, out, contact=None):
    os.makedirs(os.path.join(d, 'textures/kings'), exist_ok=True)
    frames = make_sheet(os.path.join(d, 'textures/kings/kings.png'))
    if contact:
        sheet = Image.open(os.path.join(d, 'textures/kings/kings.png'))
        scale = 3
        bg = Image.new('RGBA', (sheet.width, sheet.height), (64, 52, 60, 255)); bg.alpha_composite(sheet)
        bg.resize((sheet.width * scale, sheet.height * scale), Image.NEAREST).save(contact)
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    cannon = [e for e in content['entities'] if e['resource_name'] == 'Left Cannon'][0]
    marker = [e for e in content['entities'] if e['id'] == 'SSCannonMarker'][0]
    flat_mat = [m for m in content['materials'] if m['resource_name'] == 'Cannon Base'][0]
    scene = cp([s for s in content['scenes'] if s['resource_name'] == 'Game Scene'][0])
    # the material: a sprite with a texture map for every leader and every cycle
    mat = cp(flat_mat)
    mat.update({'id': 'SSKingsMat', 'resource_id': 'SSKingsMat', 'name': 'Kings', 'resource_name': 'Kings', 'type': 'Sprite'})
    mat['flags']['BlendFrames'] = False
    mat['uniforms'] = [{'name': 'kBaseColor', 'value': {'a': 1.0, 'b': 1.0, 'g': 1.0, 'r': 1.0}}]
    tex_tpl = cp(flat_mat['texture_maps'][0]['textures'][0])
    maps = []
    for row, leader in enumerate(LEADERS):
        for cycle in ORDER:
            fps, looping = cycle_info(cycle)
            textures = []
            for col, (c, i) in enumerate(frames):
                if c != cycle: continue
                t = cp(tex_tpl)
                t.update({'id': 'SSKingTex%s%s%d' % (leader, cycle, i), 'name': 'kings', 'file': 'ws://textures/kings/kings.png',
                          'rect': {'x': col / float(len(frames)), 'y': row / float(len(LEADERS)), 'w': 1.0 / len(frames), 'h': 1.0 / len(LEADERS)}})
                textures.append(t)
            maps.append({'fps': fps, 'id': 'SSKingMap%s%s' % (leader, cycle), 'looping': looping, 'name': leader + cycle, 'rect_name0': '', 'rect_name1': '',
                         'sampler_name0': '', 'sampler_name1': '', 'textures': textures, 'type': 'Sprite'})
    mat['texture_maps'] = maps
    mat['active_texture_map'] = 'SSKingMap%sIdle' % LEADERS[0]

    ent = cp(marker)
    root = cp(marker['nodes'][0]); root['class'] = 'KingRoot00001'
    nodes = [root]
    for k, leader in enumerate(LEADERS):
        n = cp([n for n in cannon['nodes'] if n['name'] == 'base'][0])
        n.update({'class': 'King%s0001' % leader, 'name': 'King' + leader, 'position': {'x': 0.0, 'y': -H / 2.0}, 'size': {'x': float(W), 'y': float(H)}})
        n['drawable_item']['material'] = 'SSKingsMat'; n['drawable_item']['layer'] = 2
        n['drawable_item']['material_params'] = [{'name': 'active_texture_map', 'value': 'SSKingMap%sIdle' % leader}]
        if k > 0: n['drawable_item']['flags']['VisibleInGame'] = False
        nodes.append(n)

    def trigger(tid, name, node, time, timeline, cycle_id):
        return {'trigger-flags': {'Enabled': True}, 'trigger-id': tid, 'trigger-name': name, 'trigger-target-node-id': node['class'],
                'trigger-time': time, 'trigger-timeline-id': timeline, 'trigger-type': 'RunSpriteCycle',
                'trigger-parameters': [{'trigger-param-name': 'sprite-cycle-id', 'trigger-param-value': cycle_id},
                                       {'trigger-param-name': 'sprite-cycle-delay', 'trigger-param-value': 0.0}]}
    tracks = []
    # the idle track: a blink every now and then, for every leader node
    length = 4.2
    trig = []
    for when in (1.3, 3.0):
        for leader, node in zip(LEADERS, nodes[1:]):
            trig.append(trigger('KingTrgIdle%03d' % len(trig), leader + 'Blink', node, when / length, 'KingTlIdle%s' % leader, 'SSKingMap%sBlink' % leader))
    tracks.append({'id': 'KingTrkIdle01', 'name': 'Idle', 'duration': length, 'delay': 0.0, 'looping': True, 'triggers': trig, 'animators': []})
    # the other animations run the cycle of the king (all the leader nodes, only the one that is visible shows it)
    for cycle in ('Worried', 'Cheer', 'Death'):
        fps, _ = cycle_info(cycle)
        duration = len(poses(cycle)) / fps
        trig = [trigger('KingTrg%s%d' % (cycle, k), leader + cycle, node, 0.0, 'KingTl%s%s' % (cycle, leader), 'SSKingMap%s%s' % (leader, cycle))
                for k, (leader, node) in enumerate(zip(LEADERS, nodes[1:]))]
        tracks.append({'id': 'KingTrk%s01' % cycle, 'name': cycle, 'duration': duration, 'delay': 0.0, 'looping': False, 'triggers': trig, 'animators': []})
    ent.update({'id': 'SSKing', 'resource_id': 'SSKing', 'name': 'King', 'resource_name': 'King', 'nodes': nodes, 'tracks': tracks,
                'idle_track': 'KingTrkIdle01', 'script_file': 'SSKingScript'})
    ent['flags'].update({'UpdateEntity': True, 'TickEntity': True, 'WantsKeyEvents': True})
    ent['render_tree'] = {'children': [{'children': [{'node': {'id': n['class']}} for n in nodes[1:]], 'node': {'id': root['class']}}], 'node': None}
    script = {'id': 'SSKingScript', 'name': 'King', 'owner': '', 'resource_id': 'SSKingScript', 'resource_name': 'King', 'resource_ver': 1,
              'type': 'Unspecified', 'uri': 'ws://lua/SSKingScript.lua'}
    # the scene nodes: the game script puts them at the king spots of the castles
    for name, node_id in (('PlayerKing', 'KingNodePlayer1'), ('CpuKing', 'KingNodeCpu0001')):
        scene['nodes'] = [n for n in scene['nodes'] if n['name'] != name]
        scene['render_tree']['children'] = [c for c in scene['render_tree']['children'] if c['node']['id'] != node_id]
        tpl = cp([n for n in scene['nodes'] if n['entity'] == 'SSCannonMarker'][0])
        tpl.update({'entity': 'SSKing', 'id': node_id, 'name': name, 'render_layer': 1, 'position': {'x': 0.0, 'y': -300.0}})
        scene['nodes'].append(tpl)
        scene['render_tree']['children'].append({'node': {'id': node_id}})
    json.dump({'materials': [mat], 'entities': [ent], 'scripts': [script], 'scenes': [scene]}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
