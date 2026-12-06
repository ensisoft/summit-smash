#!/usr/bin/env python3
"""Switches the environment of the game by copying the files of an environment (textures/env/<name>/, made by build_environments.py) over the files that the game
uses (the ones of Meadow): the tile sheet of the terrain, the hills and the meadow of the background, the roads and the stairs. A quick way to try an environment
without touching the materials: restart the game to see it. The first time the files of Meadow are saved in textures/env/meadow/ (use_environment.py <dir> meadow
puts them back). The hills and the meadow of the background are multiplied in the game by the tints of Meadow: the textures of the other environments are
multiplied by (their tint / the tint of Meadow) here so that the result is what the environment is meant to look like.

usage: use_environment.py <baller-dir> <meadow|lapland|desert>
"""
import sys, os, json, shutil
import numpy as np
from PIL import Image

FILES = [('terrain', 'textures/tiles/terrain.png'), ('hills', 'textures/background/bg_hills.png'), ('meadow', 'textures/background/bg_meadow.png'),
         ('road_left', 'textures/props/road_left.png'), ('road_right', 'textures/props/road_right.png'), ('stairs', 'textures/props/stairs.png')]
MEADOW_TINTS = {'hills': (0.76, 0.82, 0.88), 'meadow': (0.86, 0.90, 0.86)}

def main(d, name):
    env_dir = os.path.join(d, 'textures/env')
    backup = os.path.join(env_dir, 'meadow'); os.makedirs(backup, exist_ok=True)
    table = json.load(open(os.path.join(env_dir, 'environments.json')))
    for key, active in FILES:                                   # the files of Meadow, once
        saved = os.path.join(backup, os.path.basename(active))
        if not os.path.exists(saved):
            shutil.copyfile(os.path.join(d, active), saved)
    for key, active in FILES:
        src = os.path.join(backup, os.path.basename(active)) if name == 'meadow' else os.path.join(d, table[name][key])
        dst = os.path.join(d, active)
        if name != 'meadow' and key in ('hills', 'meadow'):
            ratio = np.array(table[name]['tints'][key]) / np.array(MEADOW_TINTS[key])
            a = np.asarray(Image.open(src).convert('RGBA')).astype(np.float32)
            a[..., :3] = np.clip(a[..., :3] * ratio, 0, 255)
            Image.fromarray(a.astype(np.uint8), 'RGBA').save(dst)
        else:
            shutil.copyfile(src, dst)
    print('environment: %s (restart the game)' % name)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
