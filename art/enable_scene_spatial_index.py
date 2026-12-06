#!/usr/bin/env python3
"""Writes an import JSON of the Game Scene with the dynamic spatial index enabled (a quad tree). The cannon balls look for
the 'collision_area' spatial nodes of the castles through the scene's spatial index.

usage: enable_scene_spatial_index.py <baller-dir> <out-json>
"""
import sys, os, json

d, out = sys.argv[1], sys.argv[2]
content = json.load(open(os.path.join(d, 'content.json')))
scene = [s for s in content['scenes'] if s['resource_name'] == 'Game Scene'][0]
scene['dynamic_spatial_index'] = 'QuadTree'
scene['quadtree_max_items'] = 4
scene['quadtree_max_levels'] = 4
json.dump({'scenes': [scene]}, open(out, 'w'), indent=1)
