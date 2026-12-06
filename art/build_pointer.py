#!/usr/bin/env python3
"""Builds the mouse pointer of the game: a blocky gold arrow in the style of the selection arrow of the cannons, with a glint that runs
down its light edge. A sprite material animation ('Mouse Pointer', id SSMousePointerMat, type Sprite): the frames are regions (rects) of
textures/ui/pointer.png (FRAMES frames of 16 x 16 art px next to each other) played in a loop at FPS.

Set it up in the project settings: mouse cursor material 'Mouse Pointer', drawable Rectangle, size 32 x 32 (pixels, 2x the art), hotspot
(0, 0): the tip of the arrow is the top left pixel of the frame.

usage: build_pointer.py <baller-dir> <out-json>
"""
import sys, os, json
from PIL import Image

F = 16                                  # the frame, art px
FRAMES = 12
FPS = 12.0
OUTLINE = (58, 36, 12, 255)
FILL    = (255, 214, 64, 255)
LIGHT   = (255, 244, 170, 255)
SHADE   = (214, 158, 30, 255)
GLINT   = (255, 255, 255, 255)

def arrow_pixels():
    """The pixels of the arrow without the outline: the tip is at (1, 1) (the outline is around it, at (0, 0) is the corner of the outline)."""
    shape = set()
    for y in range(10):                                  # the head: a triangle, the left edge is straight
        for x in range(y + 1): shape.add((x, y))
    for y in range(10, 14):                              # the tail
        for x in range(2 + (y - 10) // 2, 5 + (y - 10) // 2): shape.add((x, y))
    for x in range(0, 6): shape.add((x, 10))
    return {(x + 1, y + 1) for (x, y) in shape}

def frame(i):
    im = Image.new('RGBA', (F, F), (0, 0, 0, 0)); px = im.load()
    shape = arrow_pixels()
    for (x, y) in shape: px[x, y] = FILL
    for (x, y) in shape:
        if (x - 1, y) not in shape: px[x, y] = LIGHT
        elif (x + 1, y) not in shape or (x, y + 1) not in shape: px[x, y] = SHADE
    for y in range(F):
        for x in range(F):
            if (x, y) in shape: continue
            if any((x + dx, y + dy) in shape for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))): px[x, y] = OUTLINE
    # the glint: a white 2 x 2 spark runs down the left edge of the arrow, 1 px a frame, then the arrow rests for a few frames
    y = 2 + i
    if y <= 9:
        for dy in (0, 1):
            for dx in (1, 2):
                if (dx, y + dy) in shape: px[dx, y + dy] = GLINT
    return im

def main(d, out):
    sheet = Image.new('RGBA', (F * FRAMES, F), (0, 0, 0, 0))
    for i in range(FRAMES): sheet.paste(frame(i), (i * F, 0))
    os.makedirs(os.path.join(d, 'textures/ui'), exist_ok=True)
    sheet.save(os.path.join(d, 'textures/ui/pointer.png'))
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    flat_mat = [m for m in content['materials'] if m['resource_name'] == 'Cannon Base'][0]
    mat = cp(flat_mat)
    mat.update({'id': 'SSMousePointerMat', 'resource_id': 'SSMousePointerMat', 'name': 'Mouse Pointer', 'resource_name': 'Mouse Pointer', 'type': 'Sprite'})
    mat['flags']['BlendFrames'] = False
    mat['uniforms'] = [{'name': 'kBaseColor', 'value': {'a': 1.0, 'b': 1.0, 'g': 1.0, 'r': 1.0}}]
    tex_tpl = cp(flat_mat['texture_maps'][0]['textures'][0])
    textures = []
    for i in range(FRAMES):
        t = cp(tex_tpl)
        t.update({'id': 'SSMousePointerTex%d' % i, 'name': 'pointer', 'file': 'ws://textures/ui/pointer.png',
                  'rect': {'x': i / float(FRAMES), 'y': 0.0, 'w': 1.0 / FRAMES, 'h': 1.0}})
        textures.append(t)
    mat['texture_maps'] = [{'fps': FPS, 'id': 'SSMousePointerMap', 'looping': True, 'name': 'Pointer', 'rect_name0': '', 'rect_name1': '',
                            'sampler_name0': '', 'sampler_name1': '', 'textures': textures, 'type': 'Sprite'}]
    mat['active_texture_map'] = 'SSMousePointerMap'
    json.dump({'materials': [mat]}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
