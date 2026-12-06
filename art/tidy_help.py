#!/usr/bin/env python3
"""Tidies the Help UIs of a workspace (they are hand edited in the editor): the same left margin, the text cleaned up (spaces, typos, 'Office' with a capital), the labels of a
page stacked with equal gaps and the BACK / CLOSE buttons in the same place. Writes uis.json for import.
usage: tidy_help.py <content.json> <out-dir>"""
import sys, os, json, re, textwrap
X0, LINE_H, HEAD_H, GAP = 52.0, 27.0, 32.0, 14.0
WRAP = 88                                       # the characters in a line of the topic pages (the quick start is smaller: see below)
def clean(t):
    lines = [re.sub(r' {2,}', ' ', l).strip() for l in t.split('\n')]
    t = '\n'.join(lines).strip('\n')
    for a, b in (('Wheen', 'When'), ('gun powder', 'gunpowder'), ('Gun powder', 'Gunpowder')):
        t = t.replace(a, b)
    t = re.sub(r'\boffice\b', 'Office', t)
    t = re.sub(r' +([,.;:)])', r'\1', t)
    return '\n'.join('\n'.join(textwrap.wrap(l, WRAP)) if l else l for l in t.split('\n'))    # a line that does not fit is wrapped
def walk(ws):
    for w in ws:
        if isinstance(w, dict):
            yield w
            yield from walk(w.get('widgets', []))
def main(src, out):
    c = json.load(open(src))
    uis = [u for u in c['uis'] if u['name'] == 'Help' or u['name'].startswith('Help ')]
    for u in uis:
        ws = [w for w in walk(u['widgets']) if 'name' in w]
        seen = set()
        for w in ws:                                    # unique widget names (the editor copies keep the name)
            if w['name'] in seen:
                w['name'] += '_b'
            seen.add(w['name'])
        for w in ws:
            if 'text' in w and w['name'].startswith(('head', 'body', 'quick', 'summary')):
                w['text'] = clean(w['text'])
            if u['name'] == 'Help' and w.get('name') == 'hint':
                w['text'] = 'CLICK A TOPIC OR PRESS ITS NUMBER      F1 OR ESC TO CLOSE'
            if w.get('name') in ('back', 'close'):
                w['position'] = {'x': 432.0, 'y': 700.0}; w['size'] = {'w': 160.0, 'h': 38.0}
        if u['name'] == 'Help':
            y = 90.0
            items = sorted([w for w in ws if w['name'] == 'quick_head' or w['name'].startswith('quick_body')], key=lambda w: w['position']['y'])
            for w in items:
                n = w['text'].count('\n') + 1
                h = 26.0 if w['name'] == 'quick_head' else 21.0 * n
                w['position'] = {'x': X0, 'y': y}; w['size'] = {'w': 920.0, 'h': h}
                y += (28.0 if w['name'] == 'quick_head' else h + 7.0)
            y += 9.0
            for w in ws:
                if w['name'] == 'rule2': w['position'] = {'x': X0, 'y': y - 8}
            tops = [w['name'][6:] for w in ws if w['name'].startswith('topic_')]
            pitch = min(70.0, (700.0 - 20.0 - y) / len(tops))
            for k in tops:
                for w in ws:
                    if w['name'] == 'topic_' + k: w['position'] = {'x': X0, 'y': y}
                    if w['name'] == 'summary_' + k: w['position'] = {'x': 332.0, 'y': y + 1}
                y += pitch
        else:
            y = 92.0
            items = sorted([w for w in ws if w['name'].startswith(('head', 'body'))], key=lambda w: w['position']['y'])
            for w in items:
                if w['name'].startswith('head'):
                    w['position'] = {'x': X0, 'y': y}; w['size'] = {'w': 920.0, 'h': HEAD_H}; y += HEAD_H
                else:
                    h = LINE_H * (w['text'].count('\n') + 1)
                    w['position'] = {'x': X0, 'y': y}; w['size'] = {'w': 920.0, 'h': h}; y += h + GAP
            print(u['name'], 'ends at', y)
    os.makedirs(out, exist_ok=True)
    json.dump({'uis': uis}, open(os.path.join(out, 'uis.json'), 'w'), indent=1)
main(*sys.argv[1:3])
