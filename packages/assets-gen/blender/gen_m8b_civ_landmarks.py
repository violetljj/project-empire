"""Eight M18 civilization landmarks. CLI output is the buildings model directory."""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from m18_w2_civ_landmarks_export import CIVILIZATION_LANDMARKS, make_building


def build(directory, only=None):
    for name in selected_assets(CIVILIZATION_LANDMARKS, only, key=str):
        reset_scene()
        make_building(name)
        export_glb(str(directory / (name + '.glb')), export_tangents=True, export_vertex_color='ACTIVE')


if __name__ == '__main__':
    build(*generator_args())
