#!/usr/bin/env python3
"""Builds the credits UI 'Credits' (id SSCreditsUI, script lua/SSCreditsScript.lua): who made the game and the things it is made of, on the same translucent navy
background and in the same fonts as the help (build_help.py). The menu scene script (lua/SSMenuScript.lua) opens it with F1 (Game:OpenUI('Credits')) and closes it with F1, Escape,
Enter or the CLOSE button (the widget 'close'); the UI script only plays the sounds.

The text is in SECTIONS: a gold heading and the lines under it ('{name}' is not used, the lines are written as they are shown). The credits of the music
(CC-BY 3.0) must be visible to the players: this is the place. Keep it in step with README.md and music/README.md.

usage: build_credits.py <project-dir> <out-dir>   writes scripts.json and uis.json to <out-dir>; import them in that order
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_shop as shop
import build_help as bh

W, H = shop.SCREEN
X0, TEXT_W = bh.X0, bh.TEXT_W
LINE_H, HEAD_H, GAP, BODY, HEADING = bh.LINE_H, bh.HEAD_H, bh.GAP, bh.BODY, bh.HEADING

SECTIONS = [
    ('GAME AND ART', ['Sami Väisänen']),
    ('ENGINE', ['DETONATOR 2D', 'github.com/ensisoft/detonator']),
    ('MUSIC', ['Battle March (Epic Orchestral Music Loop) by PlayOnLoop', 'opengameart.org, licensed under CC-BY 3.0']),
    ('SOUNDS', ['The sound effects and the stingers of the leaders were made for the game.']),
    ('FONTS', ['Orbitron by Matt McInerney, SIL Open Font License 1.1', 'Atari Font by Genshichi Yasui, freeware']),
    ('LICENSE', ['Summit Smash is free software, licensed under the GNU General Public License version 3.']),
]
FOOTNOTE = 'The leaders and the nations in this game are made-up caricatures for fun.'

def build_page():
    kids = bh.common('Cr', 'CREDITS', 'F1 OR ESC TO CLOSE')
    y = 92.0
    for i, (heading, lines) in enumerate(SECTIONS):
        kids.append(shop.label('CrHead%03d001' % i, 'head_%d' % i, (X0, y), (TEXT_W, HEAD_H), heading, 'orbitron-black.otf', HEADING, shop.GOLD, 'Left'))
        y += HEAD_H
        kids.append(shop.label('CrBody%03d001' % i, 'body_%d' % i, (X0, y), (TEXT_W, LINE_H * len(lines)), '\n'.join(lines), 'orbitron-medium.otf', BODY, bh.CREAM, 'Left', LINE_H / BODY))
        y += LINE_H * len(lines) + GAP
    kids.append(shop.label('CrFoot0000001', 'footnote', (X0, y + 6.0), (TEXT_W, 22), FOOTNOTE, 'orbitron-medium.otf', 14, shop.LIGHT, 'Left'))
    print('the text ends at y = %.0f' % (y + 28.0))
    kids.append(shop.button('CrClose00001', 'close', ((W - 160) / 2.0, 700.0), (160, 38), 'CLOSE (ESC)', 1))
    return bh.page('CrPage0000001', 'page_credits', kids)

def main(d, out):
    os.makedirs(out, exist_ok=True)
    ui = bh.make_ui('Credits', 'SSCreditsUI', '9000001', build_page())
    ui['script_file'] = 'SSCreditsScript'
    script = {'id': 'SSCreditsScript', 'name': 'Credits UI', 'owner': '', 'resource_id': 'SSCreditsScript', 'resource_name': 'Credits UI',
              'resource_ver': 1, 'type': 'Unspecified', 'uri': 'ws://lua/SSCreditsScript.lua'}
    json.dump({'scripts': [script]}, open(os.path.join(out, 'scripts.json'), 'w'), indent=1)
    json.dump({'uis': [ui]}, open(os.path.join(out, 'uis.json'), 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
