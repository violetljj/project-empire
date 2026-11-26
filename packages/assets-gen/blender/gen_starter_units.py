"""
Generate stylized starter unit .glb models (villager, scout_cavalry)
with readable isometric silhouettes and MAT_TEAM_COLOR slots in Blender 5.3.0.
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
    make_team_color_material,
    normalize_and_export_glb,
    reset_scene,
)


def build_villager(out_path: str) -> None:
    reset_scene()
    mat_skin = make_pbr_material("MAT_SKIN", (0.86, 0.68, 0.54, 1.0), roughness=0.72)
    mat_cloth = make_pbr_material("MAT_TUNIC_LINEN", (0.74, 0.66, 0.54, 1.0), roughness=0.84)
    mat_wood = make_pbr_material("MAT_TOOL_WOOD", (0.38, 0.24, 0.13, 1.0), roughness=0.82)
    mat_iron = make_pbr_material("MAT_IRON", (0.58, 0.61, 0.66, 1.0), roughness=0.38, metallic=0.8)
    mat_team = make_team_color_material()

    # Legs
    add_cylinder("Leg_L", 0.05, 0.045, 0.22, 6, (-0.06, 0.0, 0.11), mat_wood)
    add_cylinder("Leg_R", 0.05, 0.045, 0.22, 6, (0.06, 0.0, 0.11), mat_wood)
    # Torso tunic + team-color shoulder mantle
    add_cylinder("Torso", 0.12, 0.10, 0.28, 7, (0.0, 0.0, 0.34), mat_cloth)
    add_cylinder("TeamMantle", 0.145, 0.11, 0.12, 7, (0.0, 0.0, 0.44), mat_team)
    # Head + peasant brimmed cap
    add_icosphere("Head", 0.095, 1, (0.0, 0.0, 0.58), mat_skin)
    add_cylinder("Hat", 0.14, 0.08, 0.08, 7, (0.0, 0.0, 0.66), mat_team)
    # Backpack basket + handheld axe
    add_box("Basket", (0.14, 0.10, 0.18), (0.0, -0.14, 0.36), mat_wood)
    add_cylinder("AxeHandle", 0.02, 0.02, 0.36, 5, (0.16, 0.08, 0.36), mat_wood, rotation=(0.45, 0.0, 0.0))
    add_box("AxeBlade", (0.03, 0.11, 0.08), (0.16, 0.16, 0.50), mat_iron)

    normalize_and_export_glb(out_path, center_xy=True, ground_z_zero=True)


def build_scout_cavalry(out_path: str) -> None:
    reset_scene()
    mat_horse = make_pbr_material("MAT_HORSE_BAY", (0.42, 0.23, 0.12, 1.0), roughness=0.76)
    mat_mane = make_pbr_material("MAT_HORSE_MANE", (0.14, 0.10, 0.08, 1.0), roughness=0.88)
    mat_steel = make_pbr_material("MAT_ARMOR_STEEL", (0.64, 0.67, 0.72, 1.0), roughness=0.35, metallic=0.82)
    mat_wood = make_pbr_material("MAT_LANCE_WOOD", (0.42, 0.27, 0.14, 1.0), roughness=0.80)
    mat_team = make_team_color_material()

    # Horse body (aligned +Y forward in Blender -> +Z forward in glTF Y-up)
    add_box("Horse_Barrel", (0.26, 0.64, 0.26), (0.0, 0.0, 0.44), mat_horse)
    add_box("Horse_Caparison", (0.29, 0.42, 0.18), (0.0, -0.02, 0.42), mat_team)
    # 4 legs
    for lx in (-0.09, 0.09):
        for ly in (-0.22, 0.22):
            add_cylinder(f"HorseLeg_{lx}_{ly}", 0.04, 0.03, 0.34, 6, (lx, ly, 0.17), mat_horse)
    # Neck + Head + Tail
    add_box("Horse_Neck", (0.14, 0.16, 0.30), (0.0, 0.28, 0.64), mat_horse, rotation=(-0.42, 0.0, 0.0))
    add_box("Horse_Head", (0.12, 0.24, 0.12), (0.0, 0.42, 0.74), mat_horse, rotation=(0.35, 0.0, 0.0))
    add_box("Horse_Tail", (0.07, 0.10, 0.26), (0.0, -0.36, 0.38), mat_mane, rotation=(0.35, 0.0, 0.0))

    # Rider
    add_cylinder("Rider_Torso", 0.12, 0.10, 0.28, 7, (0.0, -0.02, 0.72), mat_team)
    add_icosphere("Rider_Helm", 0.095, 1, (0.0, -0.02, 0.94), mat_steel)
    # Shield + Lance with Team Pennant
    add_box("Rider_Shield", (0.05, 0.22, 0.28), (-0.17, 0.05, 0.72), mat_team)
    add_cylinder("Rider_Lance", 0.02, 0.012, 1.05, 5, (0.17, 0.16, 0.88), mat_wood, rotation=(math.pi * 0.36, 0.0, 0.0))
    add_box("Lance_Pennant", (0.02, 0.22, 0.11), (0.17, 0.48, 1.06), mat_team)

    normalize_and_export_glb(out_path, center_xy=True, ground_z_zero=True)


if __name__ == "__main__":
    argv = sys.argv
    out_dir = argv[argv.index("--") + 1] if "--" in argv else "."
    build_villager(os.path.join(out_dir, "villager.glb"))
    build_scout_cavalry(os.path.join(out_dir, "scout_cavalry.glb"))
