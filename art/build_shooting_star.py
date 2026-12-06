#!/usr/bin/env python3
"""Builds the shooting star of the night: the entity 'Shooting Star' (id SSShootingStar, script lua/SSShootingStarScript.lua): a bright streak with a fading tail
(textures/env/night/shooting_star.png, 64 x 8, the head on the right) that flies across the night sky and fades out. The game script (game.lua, NightSky) spawns one
now and then at night in the sky, in the background: render layer 0 with the Background entity, and the drawable layer 1 (the sky is 0, the far mountains 2: the star flies in front of the
sky and behind the mountains, the hills and the mountain of the game), and calls Setup (position, direction, speed, length, life). It is under the dim of the night like the other stars.

usage: build_shooting_star.py <baller-dir> <out-dir>   writes materials.json, scripts.json and entities.json to <out-dir>; import them in that order
"""
import sys, os, json
from PIL import Image

LEN, THICK = 64, 8

def make_streak(path):
    im = Image.new('RGBA', (LEN, THICK), (0, 0, 0, 0)); px = im.load()
    mid = THICK / 2.0 - 0.5
    for x in range(LEN):
        t = x / float(LEN - 1)                       # 0 at the end of the tail, 1 at the head
        half = 0.4 + 2.0 * t ** 1.6                  # the tail is thin, the head is thick
        a = int(255 * min(1.0, t ** 1.4 * 1.15))
        for y in range(THICK):
            d = abs(y - mid)
            if d <= half:
                k = 1.0 - (d / (half + 0.01)) * 0.55
                col = (int(200 + 55 * t), int(214 + 41 * t), 255)
                px[x, y] = col + (int(a * k),)
    for dx in range(-3, 1):                           # the bright head
        for y in range(2, 6):
            px[LEN - 1 + dx, y] = (255, 255, 255, 255)
    im.save(path)

def main(d, out):
    os.makedirs(out, exist_ok=True)
    nd = os.path.join(d, 'textures/env/night'); os.makedirs(nd, exist_ok=True)
    make_streak(os.path.join(nd, 'shooting_star.png'))
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    mats = {m['id']: m for m in content['materials']}
    mat = cp(mats['SSNightDimMat'])
    mat.update({'id': 'SSShootingStarMat', 'resource_id': 'SSShootingStarMat', 'name': 'Shooting Star Material', 'resource_name': 'Shooting Star Material'})
    mat['texture_min_filter'] = 'Linear'; mat['texture_mag_filter'] = 'Linear'
    tm = mat['texture_maps'][0]; tm['id'] = 'SSShootingStarMatMap'; mat['active_texture_map'] = tm['id']
    tm['textures'][0].update({'id': 'SSShootingStarMatTex', 'name': 'shooting_star', 'file': 'ws://textures/env/night/shooting_star.png'})
    if not any(u['name'] == 'kBaseColor' for u in mat['uniforms']):
        mat['uniforms'].append({'name': 'kBaseColor', 'value': {'r': 1.0, 'g': 1.0, 'b': 1.0, 'a': 1.0}})
    script = {'id': 'SSShootingStarScript', 'name': 'Shooting Star', 'owner': '', 'resource_id': 'SSShootingStarScript', 'resource_name': 'Shooting Star', 'resource_ver': 1,
              'type': 'Unspecified', 'uri': 'ws://lua/SSShootingStarScript.lua'}
    night = [e for e in content['entities'] if e['id'] == 'SSNightOverlay'][0]
    ent = cp(night)
    sprite = [n for n in ent['nodes'] if n['name'] == 'Dim'][0]
    sprite.update({'class': 'ShStar000001', 'name': 'Streak', 'position': {'x': -LEN / 2.0 + 4.0, 'y': 0.0}, 'size': {'x': float(LEN), 'y': float(THICK)}})
    sprite['drawable_item']['material'] = 'SSShootingStarMat'; sprite['drawable_item']['layer'] = 1
    root = [n for n in ent['nodes'] if n['name'] == 'root'][0]; root['class'] = 'ShStarRoot01'
    ent.update({'id': 'SSShootingStar', 'resource_id': 'SSShootingStar', 'name': 'Shooting Star', 'resource_name': 'Shooting Star', 'script_file': 'SSShootingStarScript'})
    ent['flags'].update({'UpdateEntity': True, 'TickEntity': True})
    ent['render_tree'] = {'children': [{'children': [{'node': {'id': sprite['class']}}], 'node': {'id': root['class']}}], 'node': None}
    json.dump({'materials': [mat]}, open(os.path.join(out, 'materials.json'), 'w'), indent=1)
    json.dump({'scripts': [script]}, open(os.path.join(out, 'scripts.json'), 'w'), indent=1)
    json.dump({'entities': [ent]}, open(os.path.join(out, 'entities.json'), 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
