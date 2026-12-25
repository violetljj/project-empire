"""Eight sovereign works. Blender 5.3: -b --factory-startup -t 2 -P issue.py -- --out <proof> all.

Build from the construction plans (never the deployed GLB). The kit and its
texture coordinates use Blender +Z up; only the final streams use glTF axes.
"""
import argparse
import importlib
from itertools import combinations
from math import sin, cos
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2] / 'boroughs')]
import numpy as np
import publish
from pigments import grid, swatch, png
from surfaces import sample
from finishes import enamel
from stone_edges import weather_edges

PLANS = {
    'west_europe': 'rose_window',
    'east_asia': 'festival',
    'steppe_nomad': 'tengri',
    'nordic_viking': 'strand',
    'byzantine_med': 'porphyry',
    'desert_oasis': 'starwell',
    'meso_sun': 'equinox',
    'ironforge_guild': 'blast'
}


def layout(style):
    from book import Kit
    from forecourt import footing
    k = Kit()
    if style != 'west_europe':
        plan = importlib.import_module(publish.WONDERS[style])
        plan.build(k, style)
    importlib.import_module(PLANS[style]).carve(k)
    apron = None
    if style in ('nordic_viking','desert_oasis','meso_sun','ironforge_guild'):
        # The jetty, pool, serpent stair and millrace have their own threshold.
        # Keep the shared bank, not the small-house stepping stones across it.
        terrain = Kit()
        apron = footing(terrain, 'v2_wonder_'+style, style, (7, 7), 'wonder')
        for face, material in zip(terrain.faces, terrain.mats):
            if material == 'apron':
                k.panel([terrain.verts[i] for i in face], material)
    elif style != 'steppe_nomad':
        apron = footing(k, 'v2_wonder_'+style, style, (7, 7), 'wonder')
    # Only whole box solids (not hand-cut joints) are marked by Kit.box.
    k = weather_edges(k, k.tris())
    return k, apron


def atlas(k, style, apron, cell):
    names, width, height, herbs = grid(k.mats)
    if herbs:
        raise ValueError('The monument lot is opaque')
    maps = np.zeros((3, height*cell, width*cell, 3), dtype=np.uint8)
    centres = {}
    for i, name in enumerate(names):
        v, u = divmod(i, width)
        centres[name] = (u+.5, v+.5)
        tile = apron.bake(k, cell) if name == 'apron' else enamel(style, name, cell)
        maps[:, v*cell:(v+1)*cell, u*cell:(u+1)*cell] = tile
    return list(map(png, maps)), centres, (width, height)


def inspect(style, streams):
    xyz, normal, tangent, uv, wear, mask, triangles = streams
    assert all(np.isfinite(a).all() for a in streams)
    assert np.allclose(xyz.min(0), (-3.5, 0, -3.5), atol=.0001)
    assert np.allclose(xyz.max(0)[::2], 3.5, atol=.0001)
    assert np.allclose(np.linalg.norm(normal, axis=1), 1, atol=.001)
    assert np.allclose(np.linalg.norm(tangent[:, :3], axis=1), 1, atol=.001)
    assert np.all(np.abs(tangent[:, 3]) == 1)
    assert (mask[triangles, 0] == mask[triangles[:, :1], 0]).all()
    assert mask[:,0].any()
    a, b, c = xyz[triangles].transpose(1, 0, 2)
    area = np.cross(b-a, c-a)
    assert (np.linalg.norm(area, axis=1) > 1e-10).all()
    assert (np.sum(area*normal[triangles].mean(1), axis=1) > 0).all()
    if style == 'west_europe':
        # The low side banners do not wrap into the taller front pair.
        flags = xyz[triangles[mask[triangles[:, 0], 0] > 0]]
        x, y, z = flags.mean(1).T
        boxes = []
        for s in (-1, 1):
            for front in (False, True):
                points = flags[(s*x>0) & ((z>2.72)==front)].reshape(-1,3)
                boxes.append((points.min(0), points.max(0)))
        for (low, high), (a, b) in combinations(boxes, 2):
            assert (np.maximum(low-b, a-high) > .1).any()
    if style == 'steppe_nomad':
        # Undo the rotation of the court. Check the full bearing width of
        # each tread, not merely the low point of the ground apron.
        x, h, z = xyz.T
        u = x*cos(.386)-z*sin(.386)
        v = -z*cos(.386)-x*sin(.386)
        for i in range(7):
            foot = (abs(v+3.289-.15*i)<.08401) & (abs(u)<.881) & (h<1e-6)
            assert np.ptp(u[foot]) > 1.64 and np.ptp(v[foot]) > .155


def cut(destination, style, cell, rays):
    name = 'v2_wonder_' + style
    print('Cutting', name, flush=True)
    k, apron = layout(style)
    images, centres, dims = atlas(k, style, apron, cell)
    streams = publish.streams(k, (7,7), centres, dims, None, rays)
    inspect(style, streams)
    xyz, *_, triangles = streams
    data = publish.encode(name, images, *streams)
    (destination / (name+'.glb')).write_bytes(data)
    print(name, len(triangles), 'triangles,', len(xyz), 'vertices,',
          'x'.join(str(i*cell) for i in dims), 'atlas,', len(data), 'B', flush=True)


if __name__ == '__main__':
    app = argparse.ArgumentParser(description=__doc__)
    app.add_argument('--out', type=Path, required=True)
    app.add_argument('--cell', type=int, default=448)
    app.add_argument('--rays', type=int, default=64)
    app.add_argument('styles', nargs='+', choices=[*PLANS, 'all'])
    args = app.parse_args(sys.argv[sys.argv.index('--')+1:])
    if args.cell <= 0 or args.cell%4 or args.rays < 1:
        app.error('Expected a positive block-aligned cell size and nonzero rays')
    args.out.mkdir(parents=True, exist_ok=True)
    for key in PLANS if args.styles == ['all'] else args.styles:
        cut(args.out, key, args.cell, args.rays)
        sample.cache_clear()
        swatch.cache_clear()
