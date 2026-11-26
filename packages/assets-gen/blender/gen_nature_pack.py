"""
Generate stylized natural resource .glb models (pine_tree, gold_mine, stone_mine, berry_bush)
in a single headless Blender 5.3.0 execution.
"""

import math
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from common_utils import (
    add_box,
    add_cylinder,
    add_icosphere,
    make_pbr_material,
    normalize_and_export_glb,
    reset_scene,
)


def build_pine_tree(out_path: str) -> None:
    reset_scene()
    mat_bark = make_pbr_material("MAT_BARK", (0.28, 0.17, 0.09, 1.0), roughness=0.92)
    mat_leaf_dark = make_pbr_material("MAT_PINE_DARK", (0.11, 0.29, 0.14, 1.0), roughness=0.82)
    mat_leaf_mid = make_pbr_material("MAT_PINE_MID", (0.15, 0.37, 0.17, 1.0), roughness=0.80)
    mat_leaf_top = make_pbr_material("MAT_PINE_TOP", (0.21, 0.45, 0.21, 1.0), roughness=0.78)

    add_cylinder("Trunk", 0.13, 0.07, 0.85, 6, (0.0, 0.0, 0.42), mat_bark)
    add_cylinder("Canopy_Low", 0.56, 0.16, 0.78, 7, (0.0, 0.0, 0.92), mat_leaf_dark)
    add_cylinder("Canopy_Mid", 0.44, 0.11, 0.72, 7, (0.0, 0.0, 1.44), mat_leaf_mid, rotation=(0.0, 0.0, 0.45))
    add_cylinder("Canopy_Top", 0.30, 0.02, 0.66, 7, (0.0, 0.0, 1.92), mat_leaf_top, rotation=(0.0, 0.0, 0.90))

    normalize_and_export_glb(out_path, center_xy=True, ground_z_zero=True)


def build_gold_mine(out_path: str) -> None:
    reset_scene()
    mat_rock = make_pbr_material("MAT_MINE_ROCK", (0.38, 0.34, 0.30, 1.0), roughness=0.90)
    mat_gold = make_pbr_material(
        "MAT_GOLD_ORE",
        (0.95, 0.75, 0.16, 1.0),
        roughness=0.28,
        metallic=0.85,
        emission_color=(0.95, 0.72, 0.12, 1.0),
        emission_strength=0.18,
    )

    add_icosphere("RockBase_Main", 0.42, 1, (-0.06, -0.04, 0.24), mat_rock, scale=(1.12, 0.96, 0.68))
    add_icosphere("RockBase_Side", 0.30, 1, (0.24, 0.16, 0.18), mat_rock, scale=(0.95, 1.05, 0.62))
    # Gleaming angular gold crystal veins poking out
    add_box("GoldVein_1", (0.24, 0.20, 0.38), (0.05, -0.02, 0.42), mat_gold, rotation=(0.25, -0.2, 0.5))
    add_box("GoldVein_2", (0.18, 0.16, 0.32), (-0.22, 0.12, 0.34), mat_gold, rotation=(-0.3, 0.35, 1.1))
    add_box("GoldVein_3", (0.20, 0.14, 0.26), (0.26, 0.12, 0.28), mat_gold, rotation=(0.4, 0.25, -0.6))

    normalize_and_export_glb(out_path, center_xy=True, ground_z_zero=True)


def build_stone_mine(out_path: str) -> None:
    reset_scene()
    mat_granite = make_pbr_material("MAT_GRANITE_LIGHT", (0.68, 0.70, 0.72, 1.0), roughness=0.85)
    mat_granite_dark = make_pbr_material("MAT_GRANITE_DARK", (0.48, 0.50, 0.53, 1.0), roughness=0.88)

    add_icosphere("StoneSlab_1", 0.44, 1, (0.0, 0.0, 0.24), mat_granite, scale=(1.10, 0.92, 0.64))
    add_icosphere("StoneSlab_2", 0.28, 1, (-0.22, 0.16, 0.32), mat_granite_dark, scale=(1.0, 0.85, 0.80))
    add_box("StoneBlock_Cut", (0.26, 0.22, 0.20), (0.22, -0.18, 0.18), mat_granite, rotation=(0.08, -0.12, 0.42))

    normalize_and_export_glb(out_path, center_xy=True, ground_z_zero=True)


def build_berry_bush(out_path: str) -> None:
    reset_scene()
    mat_bush = make_pbr_material("MAT_BUSH_LEAF", (0.19, 0.44, 0.18, 1.0), roughness=0.82)
    mat_berry = make_pbr_material("MAT_BERRY_RED", (0.78, 0.11, 0.19, 1.0), roughness=0.42)

    add_icosphere("Bush_Center", 0.34, 1, (0.0, 0.0, 0.26), mat_bush, scale=(1.15, 1.05, 0.82))
    add_icosphere("Bush_Left", 0.24, 1, (-0.22, 0.10, 0.20), mat_bush, scale=(1.0, 1.0, 0.85))
    add_icosphere("Bush_Right", 0.25, 1, (0.22, -0.10, 0.21), mat_bush, scale=(1.0, 1.0, 0.85))
    berry_offsets = [
        (0.14, 0.16, 0.44),
        (-0.16, -0.12, 0.42),
        (0.26, -0.02, 0.30),
        (-0.24, 0.18, 0.30),
        (0.02, -0.24, 0.34),
        (0.04, 0.02, 0.50),
    ]
    for i, pos in enumerate(berry_offsets):
        add_icosphere(f"Berry_{i}", 0.065, 1, pos, mat_berry)

    normalize_and_export_glb(out_path, center_xy=True, ground_z_zero=True)


if __name__ == "__main__":
    argv = sys.argv
    out_dir = argv[argv.index("--") + 1] if "--" in argv else "."
    build_pine_tree(os.path.join(out_dir, "pine_tree.glb"))
    build_gold_mine(os.path.join(out_dir, "gold_mine.glb"))
    build_stone_mine(os.path.join(out_dir, "stone_mine.glb"))
    build_berry_bush(os.path.join(out_dir, "berry_bush.glb"))
