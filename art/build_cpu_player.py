#!/usr/bin/env python3
"""Builds the CPU player: the 'CPU Player' entity (one root node, nothing that draws, it only holds the logic of the computer
opponent in lua/SSCpuScript.lua), the script resource, and the Game Scene nodes 'CpuPlayer' and 'CpuMarker' (a second instance of
the 'Cannon Marker' entity: the arrow that shows which cannon the CPU is looking at).

usage: build_cpu_player.py <baller-dir> <out-json>
"""
import sys, os, json

def main(d, out):
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    marker = [e for e in content['entities'] if e['id'] == 'SSCannonMarker'][0]
    ent = cp(marker)
    root = cp(marker['nodes'][0])
    root['class'] = 'CpuPlRoot001'
    root['name'] = 'root'
    ent.update({'id': 'SSCpuPlayer', 'resource_id': 'SSCpuPlayer', 'name': 'CPU Player', 'resource_name': 'CPU Player',
                'nodes': [root], 'tracks': [], 'idle_track': '', 'script_file': 'SSCpuScript',
                'render_tree': {'children': [{'node': {'id': root['class']}}], 'node': None}})
    ent['flags'].update({'UpdateEntity': True, 'TickEntity': True})
    script = {'id': 'SSCpuScript', 'name': 'CPU Player', 'owner': '', 'resource_id': 'SSCpuScript', 'resource_name': 'CPU Player',
              'resource_ver': 1, 'type': 'Unspecified', 'uri': 'ws://lua/SSCpuScript.lua'}
    scene = cp([s for s in content['scenes'] if s['resource_name'] == 'Game Scene'][0])
    marker_node = [n for n in scene['nodes'] if n['entity'] == 'SSCannonMarker'][0]
    def add(node_id, name, entity, tpl, pos):
        if any(n['name'] == name for n in scene['nodes']):
            return
        n = cp(tpl)
        n.update({'entity': entity, 'id': node_id, 'name': name, 'position': {'x': pos[0], 'y': pos[1]}})
        scene['nodes'].append(n)
        scene['render_tree']['children'].append({'node': {'id': node_id}})
    add('CpuMkNode001', 'CpuMarker', 'SSCannonMarker', marker_node, (0.0, -200.0))
    add('CpuPlNode001', 'CpuPlayer', 'SSCpuPlayer', marker_node, (0.0, -300.0))
    json.dump({'entities': [ent], 'scripts': [script], 'scenes': [scene]}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
