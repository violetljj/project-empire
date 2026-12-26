"""Blender 5.3: -b -t 2 --factory-startup --python-exit-code 1 -P issue.py -- --out <folder>/issued [role ...].

One 2×2 footprint, a single team-masked atlas and a complete scene per culture.
On a clean batch, use --survey to check footprints, then omit that flag to bake.
Inspect the atlas with proof.py before promoting the GLB to building-atlases/.
The last catalog column controls Boroughs ground dressing, not gameplay.
"""
import argparse
from importlib import import_module
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
LIBRARY = HERE.parents[2] / 'boroughs'
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(LIBRARY)]
from joinery import Yard
from forecourt import footing
from pigments import maps, grid
from publish import streams, encode
from stone_edges import weather_edges

CATALOG = {
    'manor_grange': ('west_europe', 'stores', 'granary'),
    'remount_corral': ('steppe_nomad', 'stores', 'stable'),
    'ward_drum': ('east_asia', 'signals', 'watch_tower'),
    'caravan_court': ('desert_oasis', 'arcades', 'market'),
    'fjord_beacon': ('nordic_viking', 'signals', 'watch_tower'),
    'cistern_gate': ('byzantine_med', 'arcades', 'aqueduct_cistern'),
    'snare_lodge': ('meso_sun', 'hall', 'war_camp'),
    'rail_hammer': ('ironforge_guild', 'hall', 'blacksmith'),
}


def survey(role):
    style, module, ground = CATALOG[role]
    name = f'v2_{role}_{style}'
    k = Yard()
    getattr(import_module(module),role)(k)
    court = footing(k, name, style, (2,2), ground)
    k = weather_edges(k, len(k.stones)*32 + len(k.pots)*300)
    v = np.asarray(k.verts)
    if not np.allclose(v.min(0), [-1,-1,0]) or not np.allclose(v.max(0)[:2], [1,1]):
        raise ValueError((name, 'outside 2×2', v.min(0), v.max(0)))
    if not all(len(face) >= 3 for face in k.faces):
        raise ValueError((name, 'missing corner'))
    return name, k, court


def issue(role, out, rays, requested_cell, check):
    name,k,court = survey(role)
    _, columns, rows, _ = grid(k.mats)
    cell = requested_cell or (448 if columns >= 5 else 512)
    print(f'{name}: {k.tris():,} triangles, {columns*cell}×{rows*cell}',flush=True)
    if check:
        return
    png, centres, dims = maps(k.mats,cell=cell,apron=lambda n:court.bake(k,n))
    buffers = streams(k, (2,2), centres, dims, None, rays)
    pos,normal,tangent,uv,_,mask,tris = buffers
    p = pos[tris]
    area = np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)
    if area.min() <= 1e-10 or not all(np.isfinite(a).all() for a in buffers):
        raise ValueError((name,'degenerate surface'))
    if not np.allclose(np.linalg.norm(normal,axis=1),1) or not np.allclose(np.linalg.norm(tangent[:,:3],axis=1),1):
        raise ValueError((name,'invalid frame'))
    if np.min(uv)<0 or np.max(uv)>1 or set(mask[:,0])!={0,255}:
        raise ValueError((name,'atlas contract'))
    data = encode(name,png,*buffers)
    out.mkdir(exist_ok=True,parents=True)
    (out / f'{name}.glb').write_bytes(data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--ao-rays',type=int,default=64)
    parser.add_argument('--cell',type=int)
    parser.add_argument('--survey',action='store_true')
    parser.add_argument('roles',nargs='*')
    opt=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if opt.ao_rays < 1 or (opt.cell is not None and (opt.cell < 4 or opt.cell % 4)):
        parser.error('use positive AO samples and a positive multiple of four for cell size')
    if set(opt.roles) - CATALOG.keys():
        parser.error('valid role keys: ' + ', '.join(CATALOG))
    for role in opt.roles or CATALOG:
        issue(role,opt.out,opt.ao_rays,opt.cell,opt.survey)
