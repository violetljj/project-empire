"""Build one dark-age settlement mesh from its cultural recipe and real PBR swatches."""
from importlib import import_module

import bpy
from mathutils import Vector

from building_craft import palette
from common_utils import reset_scene
from gen_courts import CourtMesh
from hero_royal import PROFILE
from pbr_craft import finish_pbr


def sculpt(name, recipe):
    reset_scene()
    town = name.startswith('town_center_')
    culture = name.removeprefix('town_center_' if town else 'house_').removesuffix('_dark')
    paint = import_module('m18_w2_exotic_dark_' + culture).PAINT
    mesh = CourtMesh()
    recipe(mesh)
    low = [min(v[axis] for v in mesh.verts) for axis in range(3)]
    high = [max(v[axis] for v in mesh.verts) for axis in range(3)]
    offset = Vector(((low[0] + high[0]) / 2, (low[1] + high[1]) / 2, low[2]))
    for vertex in mesh.verts:
        vertex -= offset
    for socket in bpy.context.scene.objects:
        if socket.type == 'EMPTY':
            socket.location -= offset

    colors = palette({tag: value[0] for tag, value in paint.items()})
    profiles = PROFILE | {tag: value[1] for tag, value in paint.items()}
    obj = mesh.object(name, colors, ao=True)
    obj.data.calc_loop_triangles()
    count = len(obj.data.loop_triangles)
    if culture in ('east_asia', 'byzantine_med'):
        limits = (34000, 50000) if town else (20000, 30000)
    else:
        limits = (32000, 48000) if town else (18000, 28000)
    if not limits[0] <= count <= limits[1]:
        raise ValueError(f'{name} has {count} triangles, expected {limits}')
    finish_pbr(obj, [profiles[tag] for tag in mesh.materials], texture_size=1024)
    print(f'[blender-gen] {name}: {count:,} triangles', flush=True)
    return obj
