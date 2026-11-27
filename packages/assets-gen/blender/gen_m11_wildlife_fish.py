"""Build M11's articulated predators and static fishing grounds in models/nature."""

from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from m11_fish_school import school


BEASTS = ('wild_boar', 'gray_wolf', 'brown_bear', 'desert_lion')
FISH = ('shore_fish', 'deep_fish')


def export_asset(directory, kind):
    reset_scene()
    options = {'export_tangents': True, 'export_vertex_color': 'ACTIVE'}
    if kind in FISH:
        school(kind == 'deep_fish')
    else:
        from m11_predators import build_predator
        build_predator(kind)
        options.update(export_animation_mode='ACTIONS', export_skins=True, export_force_sampling=True)
    export_glb(str(directory / (kind + '.glb')), **options)


if __name__ == '__main__':
    directory, only = generator_args()
    for asset in selected_assets(BEASTS + FISH, only, key=str):
        export_asset(directory, asset)
