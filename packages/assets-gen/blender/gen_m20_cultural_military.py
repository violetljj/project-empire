"""Feudal military architecture across the eastern, oasis and northern rosters."""
from importlib import import_module
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from mathutils import Vector
from building_craft import Joinery
from common_utils import export_glb, reset_scene
from gen_portraits import photograph_standalone
from generator_cli import generator_args, selected_assets
from m9c_eco_helpers import finish_building


RECIPES = (
    ('barracks_east_asia_feudal', 'east', 'barracks'),
    ('archery_range_east_asia_feudal', 'east', 'archery_range'),
    ('stable_east_asia_feudal', 'east', 'stable'),
    ('barracks_desert_oasis_feudal', 'desert', 'barracks'),
    ('archery_range_desert_oasis_feudal', 'desert', 'archery_range'),
    ('stable_desert_oasis_feudal', 'desert', 'stable'),
    ('barracks_nordic_viking_feudal', 'north_steppe', 'barracks'),
    ('archery_range_steppe_nomad_feudal', 'north_steppe', 'archery_range'),
    ('stable_steppe_nomad_feudal', 'north_steppe', 'stable'),
)


def sculpt(folder, name, region, kind):
    reset_scene()
    craft = import_module('m20_cultural_mil_' + region)
    geom = Joinery()
    getattr(craft, kind)(geom)
    # A common tabletop scale leaves a margin inside the 3×3 footprint. The
    # pitch of a gable and the height of a stall door survive this uniform fit.
    axes = list(zip(*geom.verts))
    lo, hi = (Vector([fn(axis) for axis in axes]) for fn in (min, max))
    center = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    scale = 2.90 / max(hi.x - lo.x, hi.y - lo.y)
    for v in geom.verts:
        v -= center
        v *= scale
    model = finish_building(geom, name, craft.PAINT)
    model.data.calc_loop_triangles()
    triangles = len(model.data.loop_triangles)
    low, high = (22000, 34000) if kind == 'archery_range' else (24000, 36000)
    if not low <= triangles <= high:
        raise ValueError(f'{name}: {triangles:,} exposed triangles outside {low:,}–{high:,}')
    path = folder / (name + '.glb')
    export_glb(str(path), export_tangents=True, export_vertex_color='ACTIVE',
               export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6)
    return path


def build(folder, ids):
    folder.mkdir(parents=True, exist_ok=True)
    icons = folder.parent.parent / 'icons'
    icons.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.portraits-', dir=icons) as studio:
        for name, region, kind in selected_assets(RECIPES, ids):
            path = sculpt(folder, name, region, kind)
            # Full atlas builds render a fixed set of plates. Supply each cultural
            # variant's own icon from its compressed model, also on a clean build.
            photograph_standalone(path, icons / (name + '.png'), Path(studio) / 'exposure.png')


if __name__ == '__main__':
    build(*generator_args())
