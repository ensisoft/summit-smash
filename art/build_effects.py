#!/usr/bin/env python3
"""Builds the hit effects of the cannon balls: three particle effect entities that the ball script spawns at the hit position
and emits with the 'EmitParticles' command. The ball script sets the colours of the particles on the drawable (the
kParticleStartColor, kParticleMidColor and kParticleEndColor uniforms), so the debris and the dust get the colour of the
castle tile that was hit.

  Hit Dust Effect     (SSHitDustFx)     a damaged tile that is still standing: a small puff of dust and a few chips
  Tile Debris Effect  (SSTileDebrisFx)  a tile collapses: a spray of heavy chunks that fall
  Cannon Blast Effect (SSCannonBlastFx) a cannon is destroyed: a fireball and smoke
  Dirt Burst Effect   (SSDirtBurstFx)   a ball hits the terrain: chunks of earth thrown upwards (the motion must be
                                         'Projectile', only that applies the gravity)

Writes textures/particles/debris_chunk.png and the import JSON (particle classes, material, entities).

usage: build_effects.py <baller-dir> <out-json>
"""
import sys, os, json, random
from PIL import Image

def make_chunk(path):
    """A small irregular white chunk (8x8), tinted by the particle colours."""
    rng = random.Random(3)
    im = Image.new('RGBA', (8, 8), (0, 0, 0, 0)); px = im.load()
    shape = ['..XXXX..', '.XXXXXX.', 'XXXXXXXX', 'XXXXXXXX', 'XXXXXXX.', '.XXXXXX.', '..XXXX..', '........']
    for y, row in enumerate(shape):
        for x, ch in enumerate(row):
            if ch == 'X':
                v = 255 if (x + y) < 6 else 205 if (x + y) < 9 else 160   # lit from the top left
                px[x, y] = (v, v, v, 255)
    im.save(path)

# name, id, particle class parameter overrides, material id, entity lifetime, node size
EFFECTS = [
    ('Hit Dust', 'SSHitDust', dict(
        num_particles=10.0, min_lifetime=0.25, max_lifetime=0.55, min_velocity=20.0, max_velocity=70.0,
        min_point_size=8.0, max_point_size=16.0, growth_over_time=1.4, alpha_over_time=-1.6, min_alpha=0.6, max_alpha=0.9,
        gravity={'x': 0.0, 'y': -20.0}), 'SSSmokeParticle', 1.2, 10.0),
    ('Tile Debris', 'SSTileDebris', dict(
        num_particles=12.0, min_lifetime=0.7, max_lifetime=1.3, min_velocity=60.0, max_velocity=170.0,
        min_point_size=5.0, max_point_size=11.0, growth_over_time=0.0, alpha_over_time=-0.5, min_alpha=1.0, max_alpha=1.0,
        gravity={'x': 0.0, 'y': 300.0}, motion='Projectile'), 'SSDebrisParticle', 2.0, 16.0),
    ('Dirt Burst', 'SSDirtBurst', dict(
        num_particles=22.0, min_lifetime=0.5, max_lifetime=1.0, min_velocity=60.0, max_velocity=190.0,
        min_point_size=6.0, max_point_size=12.0, growth_over_time=0.0, alpha_over_time=-0.6, min_alpha=1.0, max_alpha=1.0,
        gravity={'x': 0.0, 'y': 360.0}, motion='Projectile',
        direction='Sector', direction_sector_start_angle=-2.3, direction_sector_size=1.6), 'SSDebrisParticle', 1.6, 16.0),
    ('Cannon Blast', 'SSCannonBlast', dict(
        num_particles=26.0, min_lifetime=0.5, max_lifetime=1.1, min_velocity=30.0, max_velocity=120.0,
        min_point_size=12.0, max_point_size=26.0, growth_over_time=2.0, alpha_over_time=-1.1, min_alpha=0.7, max_alpha=1.0,
        gravity={'x': 0.0, 'y': -40.0}), 'SSSmokeParticle', 2.0, 24.0),
]

def main(d, out):
    os.makedirs(os.path.join(d, 'textures/particles'), exist_ok=True)
    make_chunk(os.path.join(d, 'textures/particles/debris_chunk.png'))
    content = json.load(open(os.path.join(d, 'content.json')))
    cp = lambda o: json.loads(json.dumps(o))
    smoke_class = [p for p in content['particles'] if p['id'] == 'SSCannonSmoke'][0]
    smoke_mat   = [m for m in content['materials'] if m['id'] == 'SSSmokeParticle'][0]
    cannon = [e for e in content['entities'] if e['resource_name'] == 'Left Cannon'][0]
    hud    = [e for e in content['entities'] if e['resource_name'] in ('Game HUD', 'Powder HUD', 'Player HUD', 'CPU HUD')][0]
    smoke_node = [n for n in cannon['nodes'] if n['name'] == 'Smoke'][0]

    chunk_mat = cp(smoke_mat)
    chunk_mat.update({'id': 'SSDebrisParticle', 'resource_id': 'SSDebrisParticle', 'name': 'Debris Particle', 'resource_name': 'Debris Particle'})
    tm = chunk_mat['texture_maps'][0]; tm['id'] = 'SSDebrisMap'; chunk_mat['active_texture_map'] = tm['id']
    tm['textures'][0].update({'id': 'SSDebrisTex', 'name': 'debris_chunk', 'file': 'ws://textures/particles/debris_chunk.png'})

    particles, entities = [], []
    for name, pid, over, mat_id, lifetime, size in EFFECTS:
        pc = cp(smoke_class)
        pc.update({'id': pid, 'resource_id': pid, 'name': name, 'resource_name': name, 'mode': 'Command', 'coordinate_space': 'Global'})
        pc.update(over)
        particles.append(pc)
        ent = cp(hud)
        root = ent['nodes'][0]; root['class'] = pid[2:8] + 'Root01'
        node = cp(smoke_node)
        node.update({'class': pid[2:8] + 'Part01', 'name': 'Particles', 'position': {'x': 0.0, 'y': 0.0}, 'size': {'x': size, 'y': size}})
        node['drawable_item']['drawable'] = pid
        node['drawable_item']['material'] = mat_id
        node['drawable_item']['layer'] = 0
        eid = pid + 'Fx'
        flags = cp(cannon['flags'])
        flags.update({'KillAtBoundary': False, 'KillAtLifetime': True, 'LimitLifetime': True, 'PostUpdate': False,
                      'TickEntity': False, 'UpdateEntity': False})
        ent.update({'id': eid, 'resource_id': eid, 'name': name + ' Effect', 'resource_name': name + ' Effect',
                    'nodes': [root, node], 'flags': flags, 'lifetime': lifetime, 'script_file': '', 'vars': []})
        ent['render_tree'] = {'children': [{'children': [{'node': {'id': node['class']}}], 'node': {'id': root['class']}}], 'node': None}
        entities.append(ent)
    json.dump({'particles': particles, 'materials': [chunk_mat], 'entities': entities}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
