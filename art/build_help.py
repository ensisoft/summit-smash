#!/usr/bin/env python3
"""Builds the help UIs: the rules of the game on a translucent navy background over the whole battle ground, in the clean (not blocky) fonts. The help has two levels and
every topic is a UI of its own: the main UI 'Help' has the quick start for the impatient and a button for each topic (TOPICS), and the UI of a topic ('Help Goal',
'Help Turns', ...: ui_name) has the details (headings and text) and a BACK button. Clicking a topic (or pressing its number) opens the UI of the topic on top of the main
one (Game:OpenUI), BACK or ESC / F1 closes it and the main help is there again (Game:CloseUI); on the main help ESC / F1 close it. game.lua (HelpPages) handles the buttons and the
keys and stops the match clock while the help is open (F1 on the turn of the player opens it: Game:OpenUI('Help')).

Widgets: main: topic_<topic> (buttons), close; a topic UI: back.

usage: build_help.py <baller-dir> <out-dir>   writes scripts.json and uis.json (8 UIs) to <out-dir>; import them in that order
"""
import sys, os, json, textwrap
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_shop as shop

W, H = shop.SCREEN
X0, TEXT_W = 52.0, 920.0
LINE_H, HEAD_H, GAP = 27.0, 32.0, 14.0          # the text of the topic pages (18 px, the headings 20 px)
WRAP = 88                                       # characters in a line of the pages of the topics (about 9.4 px each at this size: 830 px of the 920)
BODY, HEADING = 18, 20
CREAM = (0.95, 0.94, 0.90)

# The quick start for the impatient player: at the top of the main page.
QUICK_START = ['Wreck the room of the enemy king before he wrecks yours. UP / DOWN and TAB set the angle and the charge, SPACE fires.',
               'Look at the wind arrow: the angle gives the path, the charge fixes the wind. Hold B to buy what you need and hold P to pass.',
               'A good hit raises your reputation and a miss lowers it. Keep the taxes low enough that your people do not rise against you.']
QUICK_WRAP = 100

# (key, title, a line for the main page, the page: lines, '# ' starts a heading; the lines of a paragraph are joined and wrapped to the width of the page)
TOPICS = [
    ('goal', 'GOAL', 'Wreck the room of the enemy king before he wrecks yours.', [
        '# THE WAR',
        'Every castle has a king in a room at the front. Hit the castle until the room of the king is wrecked, and he',
        'falls. When your king falls the war is lost. Some castles are tougher than others.',
        '# THE CLOCK',
        'A match lasts 10 minutes (the clock is in the Conditions panel and turns red for the last 30 seconds).',
        'When the time runs out the war ends in a truce: nobody wins. This help and the question about giving up',
        'stop the clock.',
        '# GIVING UP',
        'Press ESC at any time: the game asks if you want to surrender (Y or N).']),
    ('turns', 'TURNS', 'You and the CPU take turns, and so do your three cannons.', [
        '# YOUR TURN',
        'At the start of your turn the taxes come in and the wind changes. Your three cannons fire in order, from the',
        'left to the right: the cannon in turn has an arrow and is shown in the cannon panel.',
        '# AN EMPTY SLOT',
        'A destroyed cannon still gets its turn. Buy a new one (hold B, or in the Office) or pass the turn.',
        '# PASSING',
        'Hold P to pass the turn (a short press only shows a reminder). The CPU plays by the same rules as you.']),
    ('keys', 'KEYS', 'All the keys on one page.', [
        '# AIMING',
        'UP / DOWN change the marked value (the angle or the charge), TAB switches between them, LEFT / RIGHT always',
        'change the charge and SPACE fires. A press is one step, hold the key to repeat.',
        '# SHOPPING (HOLD THE KEY)',
        'B buys what you need next: a new cannon, gunpowder or cannon balls. G buys gunpowder, C cannon balls and R',
        'repairs the castle. O opens the Office. PLUS and MINUS (or PAGE UP and PAGE DOWN) change the tax rate.',
        '# THE REST',
        'HOLD P passes the turn, ESC gives up, F1 opens this help.']),
    ('shooting', 'SHOOTING', 'Angle, charge and the wind.', [
        '# ANGLE AND CHARGE',
        'The angle sets the path of the ball and the charge sets how hard it is shot. A charge of 20 is a normal shot,',
        '40 is the highest. A shot burns gunpowder, in proportion to its charge, and one cannon ball. With too little',
        'gunpowder for the charge the cannon is a dud: nothing is fired and the turn goes on.',
        '# THE WIND',
        'The wind changes every turn. The arrow shows where it blows: green helps your shot (a tail wind), orange and',
        'red work against it. As a rule of thumb 3 levels of wind need about 1 step of charge (less for flat shots, more',
        'for very high lobs): more charge against the wind, less with it.',
        '# YOUR LAST SHOT',
        'The dotted arc and the cross show where the last shot of this cannon went, and with what wind. Aim with the',
        'angle and fix the rest with the charge. A gold arrow at the top of the screen follows a ball that flies out of',
        'the picture.']),
    ('castles', 'CASTLES', 'Tiles, cannons and the king.', [
        '# DAMAGE',
        'A hit cracks and breaks tiles (the blast hurts the tiles around it). When a tile breaks, the tiles above it fall',
        'with it. The stone foundation under a castle can not be broken.',
        '# CANNONS',
        'A hit on a cannon destroys it and damages the castle too. A cannon on a roof that falls down falls with it.',
        '# THE KING',
        'Enough damage in the room of the king kills him, from the blows and from the tiles that fall on him.',
        '# REPAIRS',
        'A repair costs money, in proportion to the damage (hold R, or in the Office). One repair fixes a chunk of the',
        'worst damage.']),
    ('economy', 'ECONOMY', 'Taxes, unrest and reputation.', [
        '# TAXES',
        'At the start of your turn you get money: a share of a fixed income, as big as your tax rate (0 to 60 percent).',
        'High taxes make the people angry.',
        '# UNREST',
        'Unrest rises with the tax rate (above 5 percent) and when your reputation is low. The higher it is the more likely',
        'a strike (no income) or a revolt (no income, and the rebels steal gunpowder and cannon balls). Crowd control ends',
        'the trouble at once, but it costs money and reputation, and the people will be angrier later.',
        '# REPUTATION',
        'A good hit raises your reputation (+3, or +5 for a cannon or a big collapse) and a miss lowers it (-4). Quiet rounds',
        'with a tax of 30 percent or less bring it up a little. A high reputation calms the people.']),
    ('office', 'OFFICE', 'The shop and the tax rate.', [
        '# THE OFFICE',
        'Press O. You can buy gunpowder (+20 for 100 money), cannon balls (+5 for 100), a new cannon (350), repairs for the',
        'castle and crowd control, and set the tax rate. O or ESC closes it. The match clock keeps running in the Office.',
        '# QUICK KEYS',
        'The usual shopping does not need the Office: hold B, G, C or R (see KEYS). Crowd control and the tax rate are only',
        'in the Office: they need a little thought.']),
]

def page(wid, name, children):
    return shop.widget(wid, name, 'Form', (0, 0), (W, H), None, shop.style([], [{'key': 'border', 'type': 'Null'}, {'key': 'background', 'type': 'Null'}]), children=children)

def common(prefix, title, hint):
    kids = [shop.label(prefix + 'Title0001', 'title', (X0, 22), (700, 44), title, 'AtariFontFullVersion.ttf', 32, shop.GOLD, 'Left', 1.25),
            shop.label(prefix + 'Hint00001', 'hint', (W - X0 - 460, 34), (460, 22), hint, 'orbitron-medium.otf', 12, shop.LIGHT, 'Right')]
    kids.append(shop.widget(prefix + 'Rule000001', 'rule', 'Form', (X0, 74), (TEXT_W, 2), None,
                            shop.style([], [{'key': 'border', 'type': 'Null'}, {'key': 'background', 'type': 'Color', 'color': shop.colour((0.31, 0.38, 0.57), 1.0)}])))
    return kids

def main_page():
    kids = common('Hm', 'HELP', 'CLICK A TOPIC OR PRESS ITS NUMBER      F1 OR ESC TO CLOSE')
    y = 90.0
    kids.append(shop.label('HmQuickHd001', 'quick_head', (X0, y), (TEXT_W, 26), 'QUICK START', 'orbitron-black.otf', 16, shop.GOLD, 'Left'))
    y += 28.0
    for i, para in enumerate(QUICK_START):                      # a label for each paragraph, a little space between them (the line height of a label is the font size * 1.4)
        lines = textwrap.wrap(para, QUICK_WRAP)
        kids.append(shop.label('HmQuickBd%d01' % i, 'quick_body_%d' % i, (X0, y), (TEXT_W, 21.0 * len(lines)), '\n'.join(lines), 'orbitron-medium.otf', 15, CREAM, 'Left', 1.4))
        y += 21.0 * len(lines) + 7.0
    y += 9.0
    kids.append(shop.widget('HmRule2', 'rule2', 'Form', (X0, y - 8), (TEXT_W, 2), None,
                            shop.style([], [{'key': 'border', 'type': 'Null'}, {'key': 'background', 'type': 'Color', 'color': shop.colour((0.31, 0.38, 0.57), 1.0)}])))
    print('main page: the topics start at y = %.0f' % y)
    pitch = min(70.0, (H - 80.0 - y) / len(TOPICS))
    for i, (key, title, summary, _) in enumerate(TOPICS):
        kids.append(shop.button('HmBtn%d000001' % i, 'topic_' + key, (X0, y), (250, 44), '%d  %s' % (i + 1, title), i + 1))
        kids.append(shop.label('HmSum%d00001' % i, 'summary_' + key, (X0 + 280, y + 1), (TEXT_W - 280, 42), summary, 'orbitron-medium.otf', 15, CREAM, 'Left'))
        y += pitch
    kids.append(shop.button('HmClose00001', 'close', ((W - 160) / 2.0, H - 62), (160, 38), 'CLOSE (F1)', 9))
    return page('HmPage000001', 'page_main', kids)

def topic_page(index, key, title, lines):
    p = 'T%d' % index
    kids = common(p, title, 'F1 OR ESC TO GO BACK')
    y = 92.0
    block = []
    def flush():
        nonlocal y, block
        if block:
            wrapped = textwrap.wrap(' '.join(block), WRAP)
            kids.append(shop.label('%sBody%03d001' % (p, len(kids)), 'body_%d' % len(kids), (X0, y), (TEXT_W, LINE_H * len(wrapped)), '\n'.join(wrapped), 'orbitron-medium.otf', BODY, CREAM, 'Left', LINE_H / BODY))
            y += LINE_H * len(wrapped) + GAP
            block = []
    for line in lines:
        if line.startswith('# '):
            flush()
            kids.append(shop.label('%sHead%03d001' % (p, len(kids)), 'head_%d' % len(kids), (X0, y), (TEXT_W, HEAD_H), line[2:], 'orbitron-black.otf', HEADING, shop.GOLD, 'Left'))
            y += HEAD_H
        else:
            block.append(line)
    flush()
    print('%s: the text ends at y = %.0f' % (key, y))
    kids.append(shop.button('%sBack000001' % p, 'back', ((W - 160) / 2.0, H - 62), (160, 38), 'BACK (ESC)', 1))
    return page('%sPage00001' % p, 'page_' + key, kids)

def make_ui(name, uid, suffix, page_widget):
    """A UI of the help: a translucent navy over the whole screen with one page on it."""
    dim = shop.widget('HlpDim%s' % suffix, 'dim', 'Form', (0, 0), (W, H), None,
                      shop.style([], [{'key': 'border', 'type': 'Null'}, {'key': 'background', 'type': 'Color', 'color': shop.colour((0.055, 0.08, 0.19), 0.94)}]), children=[page_widget])
    root = shop.widget('HlpRoot%s' % suffix, 'Form', 'Form', (0, 0), (W, H), None,
                       shop.style([], [{'key': 'border', 'type': 'Null'}, {'key': 'background', 'type': 'Null'}]), children=[dim])
    return {'flags': {'EnableVirtualKeys': False, 'WantsKeyEvents': False, 'WantsMouseEvents': False},
            'id': uid, 'keymap_file': 'app://ui/keymap/default.json', 'name': name, 'resource_id': uid,
            'resource_name': name, 'resource_ver': 1, 'script_file': 'SSHelpScript', 'style_file': 'app://ui/style/default.json',
            'style_string': '', 'widgets': [{'widgets': [root]}]}

def ui_name(key):
    """The name of the UI of a topic: 'Help Goal', 'Help Turns' ..."""
    return 'Help ' + key.capitalize()

def build_uis():
    """The main UI 'Help' (the quick start and the topics) and a UI for each topic ('Help Goal' ...): the main UI opens the UI of a topic on top of itself (Game:OpenUI)
    and the topic closes itself to go back (Game:CloseUI)."""
    uis = [make_ui('Help', 'SSHelpUI', '0000001', main_page())]
    for i, (key, title, _, lines) in enumerate(TOPICS):
        uis.append(make_ui(ui_name(key), 'SSHelp%sUI' % key.capitalize(), '%07d' % (i + 2), topic_page(i, key, title, lines)))
    return uis

def main(d, out):
    os.makedirs(out, exist_ok=True)
    script = {'id': 'SSHelpScript', 'name': 'Help UI', 'owner': '', 'resource_id': 'SSHelpScript', 'resource_name': 'Help UI',
              'resource_ver': 1, 'type': 'Unspecified', 'uri': 'ws://lua/SSHelpScript.lua'}
    json.dump({'scripts': [script]}, open(os.path.join(out, 'scripts.json'), 'w'), indent=1)
    json.dump({'uis': build_uis()}, open(os.path.join(out, 'uis.json'), 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
