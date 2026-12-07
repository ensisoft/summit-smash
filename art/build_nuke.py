#!/usr/bin/env python3
"""Builds the art of the nuclear solution (the big red button of the Office): four entities, no scripts (lua/nuke.lua animates them through the node API):

  Nuke          a nuclear bomb that falls (nose down): the node 'Bomb' (textures/nuke/nuke.png, 16 x 44 art px at 3x)
  Nuke Blast    the explosion of a bomb: the nodes 'Fireball' (a radial gradient) and 'Ring' (the shock wave) that grow and fade, and 'Core' (a white hot centre)
  Screen Flash  the white flash that fills the screen: the node 'Flash'
  TV Static     the noise of a TV broadcast that has been cut off: four frames of noise over the screen above the news banner (Static_0 .. Static_3: the script shows one of
                them at a time); the banner with the headlines stays visible, the live footage is lost

They are spawned in the render layer 4 (over everything), the sprites are in a high drawable layer.

usage: build_nuke.py <project-dir> <out-dir>   writes materials.json and entities.json to <out-dir>; import them in that order
"""
import sys, os, json
import numpy as np
from PIL import Image, ImageDraw

SCALE = 3
BW, BH = 16, 44
LAYER = 10
STATIC_H = 676          # the noise covers the screen down to the news banner (it starts at y = 678): the headlines stay on the air

def make_bomb(path):
    """A fat bomb, nose down: the tail with the fins at the top, the yellow and black hazard band, a radiation sign."""
    im = Image.new('RGBA', (BW, BH), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    dark, mid, light, red, yellow, black = (38, 42, 52), (74, 82, 96), (130, 140, 156), (196, 52, 52), (250, 210, 40), (22, 22, 28)
    def row(y, half, col):
        d.line([(8 - half, y), (7 + half, y)], fill=col + (255,))
    # the tail: a thin neck with the fins
    for y in range(0, 6): row(y, 3, mid)
    for y in range(2, 9):
        d.point((8 - 4 - (y - 2) // 3, y), fill=red + (255,)); d.point((7 + 4 + (y - 2) // 3, y), fill=red + (255,))
        d.point((8 - 5 - (y - 2) // 3, y), fill=red + (255,)); d.point((7 + 5 + (y - 2) // 3, y), fill=red + (255,))
    # the body: wide, then the nose
    prof = [3, 4, 5, 6, 7, 7, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 7, 7, 6, 6, 5, 5, 4, 3, 2]
    for i, half in enumerate(prof):
        y = 6 + i
        if y >= BH: break
        row(y, half, mid)
        d.point((8 - half, y), fill=dark + (255,)); d.point((7 + half, y), fill=dark + (255,))   # the edges
        d.point((8 - half + 1, y), fill=light + (255,))                                            # the light on the left
    # the hazard band
    for y in range(16, 21):
        for x in range(0, BW):
            if im.getpixel((x, y))[3] > 0:
                d.point((x, y), fill=(yellow if (x + y) % 4 < 2 else black) + (255,))
    # the radiation sign: a dot and three blades, in black on the yellow
    d.ellipse([6, 24, 9, 27], fill=yellow + (255,)); d.point((7, 25), fill=black + (255,)); d.point((8, 26), fill=black + (255,))
    for (x, y) in ((5, 29), (6, 29), (9, 29), (10, 29), (7, 22), (8, 22)):
        d.point((x, y), fill=yellow + (255,))
    im.resize((BW * SCALE, BH * SCALE), Image.NEAREST).save(path)

def make_fireball(path, n=128):
    """A radial gradient: a white hot centre, yellow, orange, red and a dark smoky edge that fades out."""
    y, x = np.mgrid[0:n, 0:n]; r = np.hypot(x - (n - 1) / 2.0, y - (n - 1) / 2.0) / (n / 2.0)
    stops = [(0.0, (255, 255, 235, 255)), (0.22, (255, 236, 150, 255)), (0.48, (255, 160, 40, 255)), (0.74, (210, 60, 20, 235)), (0.92, (70, 30, 24, 150)), (1.0, (30, 20, 20, 0))]
    out = np.zeros((n, n, 4), dtype=np.float32)
    for (r0, c0), (r1, c1) in zip(stops, stops[1:]):
        m = (r >= r0) & (r <= r1); t = ((r - r0) / (r1 - r0))[m][:, None]
        out[m] = np.array(c0) * (1 - t) + np.array(c1) * t
    out[r > 1.0] = 0
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGBA').save(path)

def make_ring(path, n=128):
    y, x = np.mgrid[0:n, 0:n]; r = np.hypot(x - (n - 1) / 2.0, y - (n - 1) / 2.0) / (n / 2.0)
    a = np.clip(1.0 - np.abs(r - 0.86) / 0.09, 0.0, 1.0) ** 1.5
    out = np.zeros((n, n, 4), dtype=np.uint8); out[..., 0:3] = (255, 244, 220); out[..., 3] = (a * 255).astype(np.uint8)
    Image.fromarray(out, 'RGBA').save(path)

def make_static(path, seed, w=256, h=192):
    """One frame of the noise of a TV that has lost its signal: grey noise with some brighter streaks and the dark lines of the scanning."""
    rng = np.random.default_rng(seed)
    v = rng.integers(20, 255, (h, w)).astype(np.float32)
    streak = rng.random((h, 1)) < 0.06
    v = np.where(streak, np.clip(v * 0.5 + 140, 0, 255), v)
    v *= (0.82 + 0.18 * (np.arange(h)[:, None] % 2))
    g = np.clip(v, 0, 255).astype(np.uint8)
    out = np.stack([g, g, g, np.full_like(g, 255)], axis=-1)
    Image.fromarray(out, 'RGBA').save(path)

def main(d, out):
    os.makedirs(out, exist_ok=True)
    td = os.path.join(d, 'textures/nuke'); os.makedirs(td, exist_ok=True)
    make_bomb(os.path.join(td, 'nuke.png')); make_fireball(os.path.join(td, 'fireball.png')); make_ring(os.path.join(td, 'ring.png'))
    Image.new('RGBA', (4, 4), (255, 255, 255, 255)).save(os.path.join(td, 'solid.png'))
    for i in range(4):
        make_static(os.path.join(td, 'static_%d.png' % i), 100 + i)
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    mats = {m['id']: m for m in content['materials']}
    def material(mid, name, tex, filt):
        m = cp(mats['SSNightDimMat'])
        m.update({'id': mid, 'resource_id': mid, 'name': name, 'resource_name': name, 'texture_min_filter': filt, 'texture_mag_filter': filt})
        tm = m['texture_maps'][0]; tm['id'] = mid + 'Map'; m['active_texture_map'] = tm['id']
        tm['textures'][0].update({'id': mid + 'Tex', 'name': tex, 'file': 'ws://textures/nuke/%s.png' % tex})
        if not any(u['name'] == 'kBaseColor' for u in m['uniforms']):
            m['uniforms'].append({'name': 'kBaseColor', 'value': {'r': 1.0, 'g': 1.0, 'b': 1.0, 'a': 1.0}})
        return m
    materials = [material('SSNukeBombMat', 'Nuke Bomb', 'nuke', 'Nearest'), material('SSNukeFireballMat', 'Nuke Fireball', 'fireball', 'Linear'),
                 material('SSNukeRingMat', 'Nuke Ring', 'ring', 'Linear'), material('SSNukeSolidMat', 'Nuke Solid', 'solid', 'Nearest')]
    materials += [material('SSNukeStatic%dMat' % i, 'Nuke Static %d' % i, 'static_%d' % i, 'Nearest') for i in range(4)]
    night = [e for e in content['entities'] if e['id'] == 'SSNightOverlay'][0]
    tmpl = [n for n in night['nodes'] if n['name'] == 'Dim'][0]
    root_tmpl = [n for n in night['nodes'] if n['name'] == 'root'][0]
    def sprite(cid, name, mat, size, layer, pos=(0.0, 0.0)):
        n = cp(tmpl)
        n.update({'class': cid, 'name': name, 'position': {'x': float(pos[0]), 'y': float(pos[1])}, 'size': {'x': float(size[0]), 'y': float(size[1])}})
        n['drawable_item']['material'] = mat; n['drawable_item']['layer'] = layer
        n['drawable_item']['flags']['EnableLight'] = False; n['drawable_item']['flags']['EnableFog'] = False; n['drawable_item']['flags']['PP_EnableBloom'] = False
        return n
    def entity(eid, name, sprites, rid):
        e = cp(night)
        root = cp(root_tmpl); root['class'] = rid
        e.update({'id': eid, 'resource_id': eid, 'name': name, 'resource_name': name, 'nodes': [root] + sprites, 'tracks': [], 'idle_track': ''})
        e['script_file'] = ''
        e['flags'].update({'UpdateEntity': True, 'TickEntity': True})
        e['render_tree'] = {'children': [{'children': [{'node': {'id': n['class']}} for n in sprites], 'node': {'id': rid}}], 'node': None}
        return e
    ents = [
        entity('SSNuke', 'Nuke', [sprite('NukeBomb00001', 'Bomb', 'SSNukeBombMat', (BW * SCALE * 0.85, BH * SCALE * 0.85), LAYER)], 'NukeRoot00001'),
        entity('SSNukeBlast', 'Nuke Blast', [sprite('NukeBlastFb01', 'Fireball', 'SSNukeFireballMat', (128, 128), LAYER),
                                              sprite('NukeBlastRg01', 'Ring', 'SSNukeRingMat', (128, 128), LAYER + 1),
                                              sprite('NukeBlastCr01', 'Core', 'SSNukeFireballMat', (128, 128), LAYER + 2)], 'NukeBlastRt01'),
        entity('SSScreenFlash', 'Screen Flash', [sprite('ScrFlash00001', 'Flash', 'SSNukeSolidMat', (1024, 768), LAYER + 3, (512.0, 384.0))], 'ScrFlashRoot1'),
        entity('SSTvStatic', 'TV Static', [sprite('TvStatic%05d' % i, 'Static_%d' % i, 'SSNukeStatic%dMat' % i, (1024, STATIC_H), LAYER + 4, (512.0, STATIC_H / 2.0)) for i in range(4)], 'TvStaticRoot1'),
    ]
    json.dump({'materials': materials}, open(os.path.join(out, 'materials.json'), 'w'), indent=1)
    json.dump({'entities': ents}, open(os.path.join(out, 'entities.json'), 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
