#!/usr/bin/env python3
"""Builds the birds of the day: the entity 'Bird Flock' (id SSBirdFlock, script lua/SSBirdFlockScript.lua): a small flock of birds (a V of 3 - 7) that flaps across the sky
in the background now and then, with the wind: the day counterpart of the shooting star of the night. Like the shooting star it is in the background (render layer 0 with
the Background entity), in the drawable layer 3 (in front of the sky, the clouds and the far mountains, behind the hills and the mountain of the game). The game script
(game.lua, NightSky.UpdateDay) spawns it in the day and calls Setup (the height, the direction, the speed, the number of birds, the size); the script flies it.

A bird is two sprites, the wings up (textures/env/birds/bird_a.png) and the wings down (bird_b.png, 11 x 6 art px at 3x), white silhouettes that the script tints (dark
against the sky, lighter for the far ones) and shows one at a time to flap. The entity has MAX_BIRDS birds (the nodes BirdA_<n> and BirdB_<n>), the script hides the ones
it doesn't use.

usage: build_birds.py <project-dir> <out-dir>   writes materials.json, scripts.json and entities.json to <out-dir>; import them in that order
"""
import sys, os, json
from PIL import Image

SCALE = 3
BW, BH = 11, 6
MAX_BIRDS = 7

FRAME_A = ["x.........x",     # the wings up
           "xx.......xx",
           ".xx.....xx.",
           "..xx...xx..",
           "...xxxxx...",
           "....xxx...."]
FRAME_B = ["...........",     # the wings down
           "...........",
           "xxx.....xxx",
           "..xxxxxxx..",
           "...xxxxx...",
           "....xxx...."]

def make_frame(path, rows):
    im = Image.new('RGBA', (BW, BH), (0, 0, 0, 0)); px = im.load()
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == 'x':
                px[x, y] = (255, 255, 255, 255)
    im.resize((BW * SCALE, BH * SCALE), Image.NEAREST).save(path)

def main(d, out):
    os.makedirs(out, exist_ok=True)
    td = os.path.join(d, 'textures/env/birds'); os.makedirs(td, exist_ok=True)
    make_frame(os.path.join(td, 'bird_a.png'), FRAME_A)
    make_frame(os.path.join(td, 'bird_b.png'), FRAME_B)
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    mats = {m['id']: m for m in content['materials']}
    def material(mid, name, tex):
        m = cp(mats['SSNightDimMat'])
        m.update({'id': mid, 'resource_id': mid, 'name': name, 'resource_name': name, 'texture_min_filter': 'Nearest', 'texture_mag_filter': 'Nearest'})
        tm = m['texture_maps'][0]; tm['id'] = mid + 'Map'; m['active_texture_map'] = tm['id']
        tm['textures'][0].update({'id': mid + 'Tex', 'name': tex, 'file': 'ws://textures/env/birds/%s.png' % tex})
        if not any(u['name'] == 'kBaseColor' for u in m['uniforms']):
            m['uniforms'].append({'name': 'kBaseColor', 'value': {'r': 1.0, 'g': 1.0, 'b': 1.0, 'a': 1.0}})
        return m
    materials = [material('SSBirdAMat', 'Bird Wings Up', 'bird_a'), material('SSBirdBMat', 'Bird Wings Down', 'bird_b')]
    script = {'id': 'SSBirdFlockScript', 'name': 'Bird Flock', 'owner': '', 'resource_id': 'SSBirdFlockScript', 'resource_name': 'Bird Flock', 'resource_ver': 1,
              'type': 'Unspecified', 'uri': 'ws://lua/SSBirdFlockScript.lua'}
    night = [e for e in content['entities'] if e['id'] == 'SSNightOverlay'][0]
    ent = cp(night)
    tmpl = [n for n in ent['nodes'] if n['name'] == 'Dim'][0]
    root = [n for n in ent['nodes'] if n['name'] == 'root'][0]; root['class'] = 'BirdRoot00001'
    def sprite(cid, name, mat):
        n = cp(tmpl)
        n.update({'class': cid, 'name': name, 'position': {'x': 0.0, 'y': 0.0}, 'size': {'x': float(BW * SCALE), 'y': float(BH * SCALE)}})
        n['drawable_item']['material'] = mat; n['drawable_item']['layer'] = 3
        n['drawable_item']['flags']['VisibleInGame'] = False
        return n
    nodes = [root]
    for i in range(MAX_BIRDS):
        nodes.append(sprite('BirdA%07d' % i, 'BirdA_%d' % i, 'SSBirdAMat'))
        nodes.append(sprite('BirdB%07d' % i, 'BirdB_%d' % i, 'SSBirdBMat'))
    ent.update({'id': 'SSBirdFlock', 'resource_id': 'SSBirdFlock', 'name': 'Bird Flock', 'resource_name': 'Bird Flock', 'nodes': nodes, 'script_file': 'SSBirdFlockScript',
                'tracks': [], 'idle_track': ''})
    ent['flags'].update({'UpdateEntity': True, 'TickEntity': True})
    ent['render_tree'] = {'children': [{'children': [{'node': {'id': n['class']}} for n in nodes[1:]], 'node': {'id': root['class']}}], 'node': None}
    json.dump({'materials': materials}, open(os.path.join(out, 'materials.json'), 'w'), indent=1)
    json.dump({'scripts': [script]}, open(os.path.join(out, 'scripts.json'), 'w'), indent=1)
    json.dump({'entities': [ent]}, open(os.path.join(out, 'entities.json'), 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
