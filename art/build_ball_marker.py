#!/usr/bin/env python3
"""Builds the ball marker: the entity 'Ball Marker' (id SSBallMarker, a copy of the cannon marker: a bobbing gold arrow that points down) and a scene node
'BallMarker' in the Game Scene (render layer 4: above the HUDs). While a cannon ball is above the top of the screen the game script (game.lua, BallMarker)
shows it at the top edge at the x position of the ball, so the player sees where the ball is flying horizontally. The ball script publishes its position
in the game state ('ball_x', 'ball_y').

usage: build_ball_marker.py <baller-dir> <out-dir>   writes entities.json and scenes.json to <out-dir>; import them in that order
"""
import sys, os, json

def main(d, out):
    os.makedirs(out, exist_ok=True)
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    marker = [e for e in content['entities'] if e['id'] == 'SSCannonMarker'][0]
    # the ids inside the entity (nodes, tracks, animators, timelines) all start with CnMk: a new prefix makes a consistent copy
    ent = json.loads(json.dumps(marker).replace('CnMk', 'BlMk'))
    ent.update({'id': 'SSBallMarker', 'resource_id': 'SSBallMarker', 'name': 'Ball Marker', 'resource_name': 'Ball Marker'})
    skin = [n for n in ent['nodes'] if n['name'] == 'skin'][0]
    skin['size'] = {'x': 40.0, 'y': 40.0}                     # a bit bigger than the marker of the cannon: it has to be seen at the top edge
    skin['position'] = {'x': 0.0, 'y': -70.5}
    sc = cp([s for s in content['scenes'] if s['resource_name'] == 'Game Scene'][0])
    tmpl = [n for n in sc['nodes'] if n['name'] == 'CannonMarker'][0]
    sc['nodes'] = [n for n in sc['nodes'] if n['name'] != 'BallMarker']
    sc['render_tree']['children'] = [c for c in sc['render_tree']['children'] if c['node']['id'] != 'BlMkNode001']
    node = cp(tmpl); node.update({'entity': 'SSBallMarker', 'id': 'BlMkNode001', 'name': 'BallMarker', 'position': {'x': 0.0, 'y': -300.0}, 'render_layer': 4})
    sc['nodes'].append(node)
    sc['render_tree']['children'].append({'node': {'id': node['id']}})
    json.dump({'entities': [ent]}, open(os.path.join(out, 'entities.json'), 'w'), indent=1)
    json.dump({'scenes': [sc]}, open(os.path.join(out, 'scenes.json'), 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
