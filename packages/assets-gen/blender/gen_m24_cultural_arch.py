"""Build the eleven M24 cultural buildings and photograph their HUD portraits."""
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
    ('barracks_ironforge_guild_feudal', 'guild_military', 'barracks', 3),
    ('archery_range_ironforge_guild_feudal', 'guild_military', 'archery_range', 3),
    ('stable_ironforge_guild_feudal', 'guild_military', 'stable', 3),
    ('town_center_ironforge_guild_dark', 'guild_civic', 'town_dark', 4),
    ('town_center_ironforge_guild_castle', 'guild_civic', 'town_castle', 4),
    ('house_ironforge_guild_dark', 'guild_civic', 'house', 2),
    ('barracks_byzantine_med_feudal', 'byzantine', 'barracks', 3),
    ('archery_range_byzantine_med_feudal', 'byzantine', 'archery_range', 3),
    ('stable_byzantine_med_feudal', 'byzantine', 'stable', 3),
    ('barracks_meso_sun_feudal', 'meso', 'barracks', 3),
    ('archery_range_meso_sun_feudal', 'meso', 'archery_range', 3),
)


def sculpt(folder, name, region, kind, tiles):
    reset_scene()
    craft = import_module('m24_arch_' + region)
    geometry = Joinery()
    getattr(craft, kind)(geometry)
    axes = tuple(zip(*geometry.verts))
    lo, hi = (Vector([fn(axis) for axis in axes]) for fn in (min, max))
    center = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    scale = (tiles - 0.16) / max(hi.x - lo.x, hi.y - lo.y)
    for vertex in geometry.verts:
        vertex -= center
        vertex *= scale
    model = finish_building(geometry, name, craft.PAINT)
    model.data.calc_loop_triangles()
    print(f'{name}: {len(model.data.loop_triangles):,} triangles', flush=True)
    path = folder / (name + '.glb')
    export_glb(str(path), export_tangents=True, export_vertex_color='ACTIVE',
               export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6)
    return path


def build(models_root, ids):
    folder = models_root / 'buildings'
    icons = models_root.parent / 'icons'
    folder.mkdir(parents=True, exist_ok=True)
    icons.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.portraits-', dir=icons) as studio:
        for recipe in selected_assets(RECIPES, ids):
            path = sculpt(folder, *recipe)
            photograph_standalone(path, icons / (path.stem + '.png'), Path(studio) / 'exposure.png')


if __name__ == '__main__':
    build(*generator_args())
