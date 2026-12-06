#!/usr/bin/env python3
"""Builds the night: a time of day for every environment. Night has a sky (textures/env/night/bg_sky_night.png: a dark gradient, stars and a moon; the material
'Background Sky Night') and a dim over the world (the entity 'Night Overlay', a translucent navy over the whole screen, the scene node 'NightOverlay' in the Game Scene at
render layer 1 with a drawable layer above the castles and the cannons: it darkens the background, the mountain, the castles and the cannons, but not the HUDs, which have
a higher render layer). The map script decides (at random) if a game is played at night (State 'time_of_day', 'force_time' to force it) and the game script shows or hides
the overlay and sets the sky material. The ball and the particles are made brighter at night by the ball script.

usage: build_night.py <baller-dir> <out-dir>   writes materials.json, entities.json and scenes.json to <out-dir>; import them in that order
"""
import sys, os, json, random
from PIL import Image, ImageDraw

W, H = 1024, 768
DIM_TOP, DIM_BOTTOM = 150, 62          # the alpha of the dim at the top and at the bottom (0 - 255)
DIM_FADE_FROM, DIM_FADE_TO = 200, 470   # between these rows the dim goes from the top value to the bottom value
SCALE = 4                     # px per art pixel of the sky

def make_sky(path):
    w, h = W // SCALE, H // SCALE
    rng = random.Random(21)
    im = Image.new('RGB', (w, h)); px = im.load()
    # the gradient: dark at the top, a dim violet glow at the horizon (the horizon is behind the hills at about 2/3 of the height), in bands like the sky of the day
    stops = [(0.00, (6, 9, 30)), (0.35, (14, 20, 58)), (0.60, (30, 36, 86)), (0.75, (58, 54, 108)), (1.0, (84, 70, 120))]
    def colour(t):
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t <= t1:
                k = (t - t0) / (t1 - t0)
                return tuple(int(c0[i] + (c1[i] - c0[i]) * k) for i in range(3))
        return stops[-1][1]
    bands = 28
    for y in range(h):
        b = int(y / h * bands) / float(bands)
        for x in range(w):
            t = b
            if (x + y) % 2 == 0 and int(y / h * bands * 2) % 2 == 0:       # a dither between two bands
                t = min(1.0, b + 0.5 / bands)
            px[x, y] = colour(t)
    d = ImageDraw.Draw(im)
    # the stars: many small ones (more near the top), a few bright ones with a cross
    for _ in range(190):
        x = rng.randrange(w); y = int((rng.random() ** 1.6) * h * 0.62)
        v = rng.choice((150, 190, 225, 255))
        d.point((x, y), fill=(v, v, min(255, v + 10)))
    for _ in range(9):
        x = rng.randrange(6, w - 6); y = rng.randrange(4, int(h * 0.45))
        d.point((x, y), fill=(255, 255, 255))
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            d.point((x + dx, y + dy), fill=(190, 200, 235))
    # the moon: a halo, a disc, a shade on the lower right and craters
    mx, my, r = 206, 40, 13
    for rr, k in ((r + 7, 0.10), (r + 5, 0.18), (r + 3, 0.30)):
        for yy in range(my - rr, my + rr + 1):
            for xx in range(mx - rr, mx + rr + 1):
                if (xx - mx) ** 2 + (yy - my) ** 2 <= rr * rr and 0 <= xx < w and 0 <= yy < h:
                    c = px[xx, yy]; px[xx, yy] = tuple(int(c[i] + (np_c - c[i]) * k) for i, np_c in enumerate((200, 210, 240)))
    for yy in range(my - r, my + r + 1):
        for xx in range(mx - r, mx + r + 1):
            if (xx - mx) ** 2 + (yy - my) ** 2 <= r * r:
                shade = (xx - mx) * 0.6 + (yy - my) * 0.8 > r * 0.55
                px[xx, yy] = (206, 208, 196) if shade else (242, 242, 222)
    for cx, cy, cr in ((-4, -3, 3), (3, -5, 2), (4, 3, 3), (-5, 4, 2), (0, 1, 2)):
        for yy in range(my + cy - cr, my + cy + cr + 1):
            for xx in range(mx + cx - cr, mx + cx + cr + 1):
                if (xx - mx - cx) ** 2 + (yy - my - cy) ** 2 <= cr * cr and (xx - mx) ** 2 + (yy - my) ** 2 <= r * r:
                    px[xx, yy] = (214, 214, 196)
    im.resize((W, H), Image.NEAREST).save(path)

def main(d, out):
    os.makedirs(out, exist_ok=True)
    nd = os.path.join(d, 'textures/env/night'); os.makedirs(nd, exist_ok=True)
    make_sky(os.path.join(nd, 'bg_sky_night.png'))
    # the dim is darker at the top (the sky and the mountains) and lighter towards the bottom, where the castles and the cannons are (y about 450 - 620): a 4 x 192 gradient
    # that is drawn over the whole screen (4 px per pixel of the texture, in bands)
    dim = Image.new('RGBA', (4, 192)); dpx = dim.load()
    for y in range(192):
        yy = y * 4.0
        alpha = DIM_TOP + (DIM_BOTTOM - DIM_TOP) * min(1.0, max(0.0, (yy - DIM_FADE_FROM) / (DIM_FADE_TO - DIM_FADE_FROM)))
        for x in range(4): dpx[x, y] = (6, 12, 40, int(alpha))
    dim.save(os.path.join(nd, 'night_dim.png'))
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    mats = {m['id']: m for m in content['materials']}
    sky = cp(mats['SSBgSky'])
    sky.update({'id': 'SSBgSkyNight', 'resource_id': 'SSBgSkyNight', 'name': 'Background Sky Night', 'resource_name': 'Background Sky Night'})
    tm = sky['texture_maps'][0]; tm['id'] = 'SSBgSkyNightMap'; sky['active_texture_map'] = tm['id']
    tm['textures'][0].update({'id': 'SSBgSkyNightTex', 'name': 'bg_sky_night', 'file': 'ws://textures/env/night/bg_sky_night.png'})
    for u in sky['uniforms']:
        if u['name'] == 'kBaseColor': u['value'] = {'r': 1.0, 'g': 1.0, 'b': 1.0, 'a': 1.0}
    dim = cp(mats['SSGameOverDimMat'])
    dim.update({'id': 'SSNightDimMat', 'resource_id': 'SSNightDimMat', 'name': 'Night Dim Material', 'resource_name': 'Night Dim Material'})
    tm = dim['texture_maps'][0]; tm['id'] = 'SSNightDimMatMap'; dim['active_texture_map'] = tm['id']
    tm['textures'][0].update({'id': 'SSNightDimMatTex', 'name': 'night_dim', 'file': 'ws://textures/env/night/night_dim.png'})
    # the entity: a sprite over the whole screen (the node of the dim of the game over screen is the template)
    go = [e for e in content['entities'] if e['id'] == 'SSGameOver'][0]
    marker = [e for e in content['entities'] if e['id'] == 'SSCannonMarker'][0]
    sprite = cp([n for n in go['nodes'] if n['name'] == 'Dim'][0])
    sprite.update({'class': 'NtDim0000001', 'name': 'Dim', 'position': {'x': 0.0, 'y': 0.0}, 'size': {'x': float(W), 'y': float(H)}})
    di = sprite['drawable_item']; di['material'] = 'SSNightDimMat'; di['layer'] = 3
    root = cp(marker['nodes'][0]); root.update({'class': 'NtRoot0000001', 'name': 'root'})
    ent = cp(marker)
    ent.update({'id': 'SSNightOverlay', 'resource_id': 'SSNightOverlay', 'name': 'Night Overlay', 'resource_name': 'Night Overlay', 'nodes': [root, sprite],
                'tracks': [], 'idle_track': '', 'script_file': ''})
    ent['flags'].update({'UpdateEntity': False, 'TickEntity': False})
    ent['render_tree'] = {'children': [{'children': [{'node': {'id': sprite['class']}}], 'node': {'id': root['class']}}], 'node': None}
    sc = cp([s for s in content['scenes'] if s['resource_name'] == 'Game Scene'][0])
    sc['nodes'] = [n for n in sc['nodes'] if n['name'] != 'NightOverlay']
    sc['render_tree']['children'] = [c for c in sc['render_tree']['children'] if c['node']['id'] != 'NtNode000001']
    tmpl = [n for n in sc['nodes'] if n['name'] == 'CannonMarker'][0]
    node = cp(tmpl); node.update({'entity': 'SSNightOverlay', 'id': 'NtNode000001', 'name': 'NightOverlay', 'position': {'x': W / 2.0, 'y': H / 2.0}, 'render_layer': 1})
    sc['nodes'].append(node); sc['render_tree']['children'].append({'node': {'id': node['id']}})
    json.dump({'materials': [sky, dim]}, open(os.path.join(out, 'materials.json'), 'w'), indent=1)
    json.dump({'entities': [ent]}, open(os.path.join(out, 'entities.json'), 'w'), indent=1)
    json.dump({'scenes': [sc]}, open(os.path.join(out, 'scenes.json'), 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
