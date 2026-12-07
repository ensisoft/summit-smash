#!/usr/bin/env python3
"""Builds the 'Hit Effect' entity (id SSHitEffect, script SSHitEffectScript): the text that slams into the screen when a shot has done something
(a collapse, a combo, a cannon, the king). The game script spawns it at the place of the hit and calls Setup (lua/SSHitEffectScript.lua); the script
animates it (slam in, hold, rise and fade) and kills it.

The static words (WORDS) are pictures in the blocky marble letters of the main menu (textures/fx/<word>.png, made with build_title.py): the entity has a
sprite node for each of them (Word_<WORD>, e.g. Word_BOOM) and the script shows the one of the effect. The dynamic texts are in the pixel font (Atari): Count
(the number of tiles of a combo: x7, 32) with a dark shadow node (CountShadow) so that it reads on the sky. The comments of the leaders are not here: they
are in the notice row of the HUD of the leader. The size of the effect is the scale of the root node.

usage: build_hit_effect.py <baller-dir> <out-dir>   writes materials.json and entities.json (and scripts.json) to <out-dir>; import them in that order
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_title

# the words of lua/effects.lua (the key of a word is the word without the punctuation, a space is an underscore) and the amount of cracks of the blocks
WORDS = [('CRASH', 0.10), ('SMASH', 0.25), ('WHAM', 0.12), ('COMBO', 0.10), ('BOOM', 0.20), ('KABOOM', 0.25), ('BLAM', 0.20), ('CHECKMATE', 0.15), ('GAME OVER', 0.15), ('PASS', 0.12), ('RUMBLE RUMBLE', 0.30)]
BLOCK, PAD = 4, 14

COUNT_BOX = (300, 44)       # the number of tiles of a combo, under the word
COUNT_Y = 62.0              # (the letters of the word are 56 px tall, centred at the middle of the node)
SHADOW = 3.0                # the offset of the shadow

def text_node(cid, name, pos, size, font_size, colour, layer, text='X'):
    return {
        'class': cid, 'flags': {'LockedInEditor': False, 'VisibleInEditor': True}, 'name': name,
        'position': {'x': pos[0], 'y': pos[1]}, 'rotation': 0.0, 'scale': {'x': 1.0, 'y': 1.0},
        'size': {'x': float(size[0]), 'y': float(size[1])}, 'tag': '',
        'text_item': {
            'coordinate_space': 'Scene',
            'flags': {'BlinkText': False, 'DepthTest': False, 'EnableFog': False, 'EnableLight': False,
                      'PP_EnableBloom': False, 'StaticContent': False, 'UnderlineText': False, 'VisibleInGame': True},
            'font_name': 'app://fonts/AtariFontFullVersion.ttf', 'font_size': font_size,
            'horizontal_align': 'Center', 'layer': layer, 'line_height': 1.25,
            'raster_height': int(size[1]), 'raster_width': int(size[0]),
            'render_rotation': {'x': 0.0, 'y': 0.0, 'z': 0.0}, 'render_translation': {'x': 0.0, 'y': 0.0, 'z': 0.0},
            'text': text, 'text_color': {'a': 1.0, 'b': colour[2], 'g': colour[1], 'r': colour[0]}, 'vertical_align': 'Center'}}

def key_of(word):
    return word.replace(' ', '_')

def main(d, out):
    os.makedirs(out, exist_ok=True)
    build_title.set_style('marble')
    sizes = {}
    for word, cracks in WORDS:
        sizes[word] = build_title.build(d, None, block=BLOCK, pad=PAD, name='../fx/%s.png' % key_of(word).lower(), words=[(word, cracks)])
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    base_mat = [m for m in content['materials'] if m['id'] == 'SSCannonBase'][0]
    cannon = [e for e in content['entities'] if e['resource_name'] == 'Left Cannon'][0]
    sprite_tmpl = [n for n in cannon['nodes'] if n['name'] == 'base'][0]
    marker = [e for e in content['entities'] if e['id'] == 'SSCannonMarker'][0]
    materials, sprites = [], []
    for word, _ in WORDS:
        key = key_of(word)
        mid = 'SSFx%sMat' % key.title().replace('_', '')
        m = cp(base_mat)
        m.update({'id': mid, 'resource_id': mid, 'name': 'Effect Word ' + key, 'resource_name': 'Effect Word ' + key,
                  'texture_min_filter': 'Linear', 'texture_mag_filter': 'Linear'})          # the word is scaled all the time: smooth, not jagged
        tm = m['texture_maps'][0]; tm['id'] = mid + 'Map'; m['active_texture_map'] = tm['id']
        tm['textures'][0].update({'id': mid + 'Tex', 'name': key.lower(), 'file': 'ws://textures/fx/%s.png' % key.lower()})
        materials.append(m)
        w, h = sizes[word]
        n = cp(sprite_tmpl)
        n.update({'class': 'HitFxW%s' % key.title().replace('_', '')[:8].ljust(8, '0') + '1', 'name': 'Word_' + key, 'position': {'x': 0.0, 'y': 0.0},
                  'size': {'x': float(w), 'y': float(h)}})
        di = n['drawable_item']; di['material'] = mid; di['layer'] = 6
        di['flags']['EnableLight'] = False; di['flags']['EnableFog'] = False; di['flags']['PP_EnableBloom'] = False
        di['flags']['VisibleInGame'] = False
        sprites.append(n)
    ent = cp(marker)
    root = cp(marker['nodes'][0]); root['class'] = 'HitFxRoot00001'
    dark, white = (0.05, 0.04, 0.08), (1.0, 1.0, 1.0)
    nodes = [root] + sprites + [
        text_node('HitFxCntSh0001', 'CountShadow', (SHADOW, COUNT_Y + SHADOW), COUNT_BOX, 32, dark, 5),
        text_node('HitFxCount0001', 'Count', (0.0, COUNT_Y), COUNT_BOX, 32, white, 6)]
    ent.update({'id': 'SSHitEffect', 'resource_id': 'SSHitEffect', 'name': 'Hit Effect', 'resource_name': 'Hit Effect', 'nodes': nodes,
                'tracks': [], 'idle_track': '', 'script_file': 'SSHitEffectScript'})
    ent['flags'].update({'UpdateEntity': True, 'TickEntity': True})
    ent['render_tree'] = {'children': [{'children': [{'node': {'id': n['class']}} for n in nodes[1:]], 'node': {'id': root['class']}}], 'node': None}
    json.dump({'materials': materials}, open(os.path.join(out, 'materials.json'), 'w'), indent=1)
    json.dump({'entities': [ent]}, open(os.path.join(out, 'entities.json'), 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
