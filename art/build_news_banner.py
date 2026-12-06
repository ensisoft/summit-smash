#!/usr/bin/env python3
"""Builds the 'Yak News' banner, a parody of a TV news channel ("yak" as in yakking, all talk) with a scrolling headline ticker.
The name and the logo are made up. It is the width of the screen at the bottom, like a TV broadcast overlay on the view into the
battle zone, in front of the terrain.

  textures/ui/news_frame.png        342x30 art px, drawn at 3x (1026x90 units, a unit wider than the screen at both ends): the
                                    back layer with the logo, the BREAKING tag and the cream strip of the ticker
  textures/ui/news_frame_front.png  the same frame with the inside of the ticker strip cut out (transparent), drawn in front of
                                    the text
  The headlines are two text items (nodes TickerA and TickerB, the font is monospaced) between the back and the front frame.
  game.lua moves them to the left, one after the other, and when an item has gone past the left end of the strip (hidden behind
  the logo of the front frame) it is moved behind the other one. The text goes past the right end of the strip under the border
  of the front frame, and past the end of the window. The headlines are in game.lua (kHeadlines) and can be changed while the
  game is running.

and an import JSON with the materials, the 'News Banner' entity and the 'NewsBanner' node of the Game Scene (render layer 2, in
front of the roads).

usage: build_news_banner.py <baller-dir> <out-json>
"""
import sys, os, json
from PIL import Image, ImageDraw, ImageFont

SCALE = 3
FW, FH = 342, 30                       # frame, art px
LOGO_W = 62                            # the width of the logo block, art px
TICKER_X0, TICKER_Y0, TICKER_W, TICKER_H = 66, 13, FW - 9 - 66, 14   # the ticker window in the frame, art px. It stays inside the navy area: the light line of the frame is not touched
TICKER_PX = 2                          # the ticker strip is drawn at 2 units per pixel (the frame is at 3), finer text
TICKER_TEX_W = TICKER_W * SCALE // TICKER_PX   # the width of the window in the strip, px
TICKER_TEX_H = TICKER_H * SCALE // TICKER_PX
TICKER_FONT = 'AtariFontFullVersion.ttf'  # the same blocky pixel font as the text of the frame, 8 px per character: size 16 is 2x its native size (the frame is 3x)
TICKER_FONT_SIZE = 16
BANNER_POS = (512.0, 768.0 - FH * SCALE / 2.0)   # at the bottom edge of the screen

NAVY, DARK, LIGHT = (14, 24, 64), (6, 10, 30), (210, 220, 240)
RED, WHITE, CREAM, INK = (204, 24, 36), (255, 255, 255), (238, 240, 246), (16, 26, 72)

CAPTION = 'FROM A VERY SAFE DISTANCE'   # the caption in the top row: a text item (node Caption), the game script changes it (a strike or a revolt)
CAPTION_COLOUR = LIGHT
CHAR_W = 16.0                          # the width of a character of the pixel font at size 16 (a space is half)
TEXT_H = 26.0                          # the height of the text boxes: the line of the font at this size (see the ticker)
TEXT_DY = 2.0                          # the glyphs sit a bit above the middle of the line (the same constant is in game.lua)
TAG_TEXT, LIVE_TEXT = 'BREAKING', 'LIVE'
TAG_W = int(round(len(TAG_TEXT) * CHAR_W / SCALE)) + 6      # the red BREAKING tag in the frame, art px: the text and 3 px at both ends
LIVE_W = int(round(len(LIVE_TEXT) * CHAR_W / SCALE))        # the width of the LIVE text, art px
ROW_Y = 7.5                            # the middle of the top row (the tag spans the rows 3 .. 11), art px

def font(d, size):
    return ImageFont.truetype(os.path.join(d, '../../fonts/AtariFontFullVersion.ttf'), size)

def crisp(im, threshold=110):
    """Make the text of a rendered image crisp: no antialiased pixels."""
    a = im.getchannel('A').point(lambda v: 255 if v > threshold else 0)
    im.putalpha(a)
    return im

def text_image(d, text, size, colour, threshold=110):
    f = font(d, size)
    l, t, r, b = f.getbbox(text)
    im = Image.new('RGBA', (r - l + 2, b + 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((1 - l, 0), text, font=f, fill=colour + (255,))
    return crisp(im, threshold)

BLUE, LIGHT_BLUE = (56, 108, 230), (190, 214, 255)

def draw_yak(im, x0, y0):
    """A small yak head, 16x15 px: long curved white horns, a blue face, a light blue muzzle."""
    px = im.load()
    def put(x, y, c): px[x0 + x, y0 + y] = c + (255,)
    # the horns: thick, curving out from the head and up
    horn = [(3, 9), (2, 8), (1, 7), (1, 6), (1, 5), (1, 4), (2, 3), (2, 2), (3, 1), (4, 1), (5, 2)]
    for hx, hy in horn:
        for mx in (hx, 15 - hx):
            put(mx, hy, WHITE)
        for mx in (hx + 1, 14 - hx):      # a second pixel on the inside of the horn
            if 4 <= hy <= 8: put(mx, hy, WHITE)
    for y in range(6, 14):                                                  # the face
        half = 5 if y < 11 else 4 if y < 13 else 3
        for x in range(8 - half, 8 + half): put(x, y, BLUE)
    for x in (5, 10): put(x, 8, DARK)                                       # the eyes
    for y in range(11, 14):                                                 # the muzzle
        for x in range(5, 11): put(x, y, LIGHT_BLUE)
    for x in (6, 9): put(x, 12, BLUE)                                       # the nostrils

def make_frame(d, path, cut_ticker=False):
    im = Image.new('RGBA', (FW, FH), (0, 0, 0, 0)); px = im.load(); dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, FW - 1, FH - 1], fill=DARK + (255,))
    dr.rectangle([1, 1, FW - 2, FH - 2], fill=LIGHT + (255,))
    dr.rectangle([2, 2, FW - 3, FH - 3], fill=NAVY + (255,))
    for x, y in ((0, 0), (FW - 1, 0), (0, FH - 1), (FW - 1, FH - 1)): px[x, y] = (0, 0, 0, 0)
    # the logo block: red, with the yak (white horns, blue face) and the name
    dr.rectangle([2, 2, LOGO_W - 1, FH - 3], fill=RED + (255,))
    dr.rectangle([LOGO_W - 1, 2, LOGO_W, FH - 3], fill=DARK + (255,))
    draw_yak(im, 5, 7)
    im.alpha_composite(text_image(d, 'YAK', 8, WHITE), (27, 6))
    im.alpha_composite(text_image(d, 'NEWS', 8, WHITE), (27, 16))
    # the red BREAKING tag and the red dot of LIVE. The texts are text items (nodes Breaking, Caption and Live, same font, same line)
    dr.rectangle([TICKER_X0, 3, TICKER_X0 + TAG_W - 1, 11], fill=RED + (255,))
    dr.rectangle([FW - 8 - LIVE_W - 9, 5, FW - 8 - LIVE_W - 5, 9], fill=RED + (255,))
    # the ticker window: a light strip with a dark edge
    dr.rectangle([TICKER_X0 - 1, TICKER_Y0 - 1, TICKER_X0 + TICKER_W, TICKER_Y0 + TICKER_H], fill=DARK + (255,))
    dr.rectangle([TICKER_X0, TICKER_Y0, TICKER_X0 + TICKER_W - 1, TICKER_Y0 + TICKER_H - 1], fill=((0, 0, 0, 0) if cut_ticker else CREAM + (255,)))
    im.save(path)

def text_node(cid, name, pos, size, text, colour=INK, layer=1, blink=False):
    return {
        'class': cid, 'flags': {'LockedInEditor': False, 'VisibleInEditor': True}, 'name': name,
        'position': {'x': pos[0], 'y': pos[1]}, 'rotation': 0.0, 'scale': {'x': 1.0, 'y': 1.0},
        'size': {'x': float(size[0]), 'y': float(size[1])}, 'tag': '',
        'text_item': {
            'coordinate_space': 'Scene',
            'flags': {'BlinkText': blink, 'DepthTest': False, 'EnableFog': False, 'EnableLight': False,
                      'PP_EnableBloom': False, 'StaticContent': False, 'UnderlineText': False, 'VisibleInGame': True},
            'font_name': 'app://fonts/' + TICKER_FONT, 'font_size': TICKER_FONT_SIZE,
            'horizontal_align': 'Left', 'layer': layer, 'line_height': 1.25,
            'raster_height': 0, 'raster_width': 0,
            'render_rotation': {'x': 0.0, 'y': 0.0, 'z': 0.0}, 'render_translation': {'x': 0.0, 'y': 0.0, 'z': 0.0},
            'text': text, 'text_color': {'a': 1.0, 'b': colour[2] / 255.0, 'g': colour[1] / 255.0, 'r': colour[0] / 255.0},
            'vertical_align': 'Center'}}

def main(d, out):
    os.makedirs(os.path.join(d, 'textures/ui'), exist_ok=True)
    make_frame(d, os.path.join(d, 'textures/ui/news_frame.png'))
    make_frame(d, os.path.join(d, 'textures/ui/news_frame_front.png'), True)
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    cannon = [e for e in content['entities'] if e['resource_name'] == 'Left Cannon'][0]
    hud = [e for e in content['entities'] if e['resource_name'] in ('Game HUD', 'Powder HUD', 'Player HUD', 'CPU HUD')][0]
    flat_mat = [m for m in content['materials'] if m['resource_name'] == 'Cannon Base'][0]
    wrap_mat = [m for m in content['materials'] if m['id'] == 'SSBgClouds'][0]
    scene = cp([s for s in content['scenes'] if s['resource_name'] == 'Game Scene'][0])

    def material(base, mid, title, fname):
        m = cp(base)
        m.update({'id': mid, 'resource_id': mid, 'name': title, 'resource_name': title})
        t = m['texture_maps'][0]; t['id'] = mid + 'Map'; m['active_texture_map'] = t['id']
        t['textures'][0].update({'id': mid + 'Tex', 'name': fname[:-4], 'file': 'ws://textures/ui/' + fname})
        return m
    frame_mat = material(flat_mat, 'SSNewsFrameMat', 'News Banner Frame', 'news_frame.png')
    front_mat = material(flat_mat, 'SSNewsFrontMat', 'News Banner Frame Front', 'news_frame_front.png')

    ent = cp(hud)
    root = ent['nodes'][0]; root['class'] = 'NewsRoot0001'
    def sprite(cid, name, pos, size, mat_id, layer):
        n = cp([n for n in cannon['nodes'] if n['name'] == 'base'][0])
        n.update({'class': cid, 'name': name, 'position': {'x': pos[0], 'y': pos[1]}, 'size': {'x': float(size[0]), 'y': float(size[1])}})
        n['drawable_item']['material'] = mat_id; n['drawable_item']['layer'] = layer
        return n
    frame = sprite('NewsFrame001', 'Frame', (0.0, 0.0), (FW * SCALE, FH * SCALE), 'SSNewsFrameMat', 0)
    tx = ((TICKER_X0 + TICKER_X0 + TICKER_W) / 2.0 - FW / 2.0) * SCALE
    ty = ((TICKER_Y0 + TICKER_Y0 + TICKER_H) / 2.0 - FH / 2.0) * SCALE
    front = sprite('NewsFront001', 'FrameFront', (0.0, 0.0), (FW * SCALE, FH * SCALE), 'SSNewsFrontMat', 2)
    # the two text items: the game script sets the text and the positions (the width of the box is set to the width of the text)
    ticker_a = text_node('NewsTickerA01', 'TickerA', (tx, ty), (TICKER_W * SCALE, TICKER_H * SCALE), 'YAK NEWS')
    ticker_b = text_node('NewsTickerB01', 'TickerB', (tx, ty), (TICKER_W * SCALE, TICKER_H * SCALE), 'YAK NEWS')
    # the top row: BREAKING (white, in the red tag), the caption after the tag and LIVE (white, blinking, at the right end), all on the
    # same line. The position of the caption is the LEFT end of its text (the game script puts the node so that its box starts here,
    # the box is as wide as the text), the others are placed by their middle.
    top_y = (ROW_Y - FH / 2.0) * SCALE
    tag_cx = (TICKER_X0 + TAG_W / 2.0 - FW / 2.0) * SCALE
    caption_x = (TICKER_X0 + TAG_W + 8 - FW / 2.0) * SCALE
    live_cx = ((FW - 8) - FW / 2.0) * SCALE - len(LIVE_TEXT) * CHAR_W / 2.0
    white = (255, 255, 255)
    breaking = text_node('NewsBreaking01', 'Breaking', (tag_cx, top_y + TEXT_DY), (len(TAG_TEXT) * CHAR_W, TEXT_H), TAG_TEXT, white, 3)
    caption = text_node('NewsCaption001', 'Caption', (caption_x, top_y), (len(CAPTION) * CHAR_W, TEXT_H), CAPTION, CAPTION_COLOUR, 3)
    live = text_node('NewsLive000001', 'Live', (live_cx, top_y + TEXT_DY), (len(LIVE_TEXT) * CHAR_W, TEXT_H), LIVE_TEXT, white, 3, True)
    nodes = [root, frame, ticker_a, ticker_b, front, breaking, caption, live]
    ent.update({'id': 'SSNewsBanner', 'resource_id': 'SSNewsBanner', 'name': 'News Banner', 'resource_name': 'News Banner', 'nodes': nodes})
    ent['render_tree'] = {'children': [{'children': [{'node': {'id': n['class']}} for n in nodes[1:]], 'node': {'id': root['class']}}], 'node': None}
    for n in scene['nodes']:
        if n['entity'] == 'SSNewsBanner':
            n['position'] = {'x': BANNER_POS[0], 'y': BANNER_POS[1]}
            n['render_layer'] = 2             # in front of the roads and the effects
    if not any(n['entity'] == 'SSNewsBanner' for n in scene['nodes']):
        tpl = cp([n for n in scene['nodes'] if n['entity'] in ('SSGameHud', 'SSPowderHud', 'SSPlayerHud')][0])
        tpl.update({'entity': 'SSNewsBanner', 'id': 'NewsNode0001', 'name': 'NewsBanner', 'render_layer': 2,
                    'position': {'x': BANNER_POS[0], 'y': BANNER_POS[1]}})
        scene['nodes'].append(tpl)
        scene['render_tree']['children'].append({'node': {'id': tpl['id']}})
    json.dump({'materials': [frame_mat, front_mat], 'entities': [ent], 'scenes': [scene]}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
