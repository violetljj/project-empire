"""
Generate stylized Medieval Town Center (4x4 tile footprint, ~3.76m envelope)
for Project Empire using Blender 5.3.0 headless Python.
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
    add_gable_roof,
    add_socket,
    make_pbr_material,
    make_team_color_material,
    normalize_and_export_glb,
    reset_scene,
)


def build_town_center(out_path: str) -> None:
    reset_scene()

    # Stylized warm medieval palette
    mat_stone = make_pbr_material("MAT_STONE_WARM", (0.55, 0.52, 0.47, 1.0), roughness=0.88)
    mat_stone_dark = make_pbr_material("MAT_STONE_DARK", (0.37, 0.35, 0.32, 1.0), roughness=0.90)
    mat_plaster = make_pbr_material("MAT_PLASTER_CREAM", (0.82, 0.76, 0.65, 1.0), roughness=0.85)
    mat_timber = make_pbr_material("MAT_TIMBER_OAK", (0.34, 0.21, 0.12, 1.0), roughness=0.82)
    mat_roof = make_pbr_material("MAT_ROOF_TERRACOTTA", (0.64, 0.27, 0.16, 1.0), roughness=0.76)
    mat_gold_trim = make_pbr_material("MAT_GOLD_TRIM", (0.82, 0.64, 0.22, 1.0), roughness=0.38, metallic=0.65)
    mat_window = make_pbr_material(
        "MAT_WINDOW_GLOW",
        (0.95, 0.72, 0.32, 1.0),
        roughness=0.35,
        emission_color=(0.95, 0.65, 0.22, 1.0),
        emission_strength=0.65,
    )
    mat_team = make_team_color_material()

    # 1. Grounded stone foundation plinth (3.68m x 3.68m inside 4x4 footprint)
    add_box("Foundation_Base", (3.66, 3.66, 0.28), (0.0, 0.0, 0.14), mat_stone_dark)
    add_box("Courtyard_Paving", (3.30, 3.30, 0.08), (0.0, 0.0, 0.30), mat_stone)

    # 2. Main Great Hall (center-back)
    add_box("MainHall_StoneLower", (2.10, 1.65, 0.72), (-0.25, -0.45, 0.68), mat_stone)
    add_box("MainHall_PlasterUpper", (2.18, 1.72, 0.84), (-0.25, -0.45, 1.46), mat_plaster)
    # Half-timber framing beams
    for bx in (-1.30, -0.60, 0.10, 0.80):
        add_box(f"HallBeam_{bx:.2f}", (0.11, 1.78, 0.86), (bx, -0.45, 1.46), mat_timber)
    add_box("HallBeam_Belt", (2.24, 1.80, 0.12), (-0.25, -0.45, 1.06), mat_timber)
    add_box("HallBeam_Eave", (2.28, 1.84, 0.12), (-0.25, -0.45, 1.88), mat_timber)

    # Main Hall Steep Gable Roof + Team-color ridge trim
    add_gable_roof("MainHall_Roof", 2.02, 2.52, 1.15, (-0.25, -0.45, 1.90), mat_roof, rotation_z=math.pi / 2)
    add_box("MainHall_RidgeTrim", (2.56, 0.18, 0.18), (-0.25, -0.45, 3.04), mat_team)

    # 3. Left Stone Watchtower Turret with battlements + pyramidal roof + banner
    add_box("Tower_Base", (1.06, 1.06, 2.55), (-1.15, 0.88, 1.56), mat_stone)
    add_box("Tower_Collar", (1.22, 1.22, 0.18), (-1.15, 0.88, 2.86), mat_timber)
    # Crenellations around turret
    for dx in (-0.48, 0.0, 0.48):
        for dy in (-0.48, 0.48):
            add_box(f"CrenelA_{dx}_{dy}", (0.24, 0.18, 0.28), (-1.15 + dx, 0.88 + dy, 3.08), mat_stone_dark)
    add_cylinder("Tower_Spire", 0.78, 0.05, 0.95, 4, (-1.15, 0.88, 3.45), mat_team, rotation=(0.0, 0.0, math.pi / 4))
    add_cylinder("Tower_Finial", 0.05, 0.03, 0.55, 6, (-1.15, 0.88, 4.10), mat_gold_trim)

    # 4. Right Wing Open-Air Porch / Civic Bell Pavilion (classic AoE2 TC silhouette!)
    add_box("Wing_WallBack", (1.15, 1.28, 1.10), (1.05, -0.30, 0.86), mat_plaster)
    add_gable_roof("Wing_Roof", 1.38, 1.50, 0.78, (1.05, -0.30, 1.40), mat_roof, rotation_z=0.0)
    # Front timber columns forming the iconic TC open courtyard archway
    for px, py in ((0.45, 1.28), (1.38, 1.28), (1.38, 0.48)):
        add_cylinder(f"PorchPost_{px}_{py}", 0.09, 0.09, 1.25, 6, (px, py, 0.94), mat_timber)
    add_box("Porch_Canopy", (1.25, 1.05, 0.14), (0.92, 0.88, 1.56), mat_timber)
    add_gable_roof("Porch_Roof", 1.34, 1.14, 0.52, (0.92, 0.88, 1.62), mat_team, rotation_z=math.pi / 2)

    # 5. Warm glowing windows & timber arched entrance
    add_box("MainDoor", (0.56, 0.14, 0.82), (-0.20, 0.42, 0.72), mat_timber)
    add_box("DoorFrameTop", (0.68, 0.18, 0.12), (-0.20, 0.43, 1.15), mat_stone_dark)
    for wx in (-0.80, 0.35):
        add_box(f"WindowFront_{wx}", (0.26, 0.10, 0.34), (wx, 0.44, 1.48), mat_window)
    add_box("WindowTower", (0.10, 0.24, 0.36), (-0.61, 0.88, 2.25), mat_window)

    # 6. Courtyard supply barrels & Twin Heraldic Team Banners
    add_cylinder("Barrel_01", 0.18, 0.17, 0.42, 8, (0.98, 0.95, 0.52), mat_timber)
    add_cylinder("Barrel_02", 0.16, 0.15, 0.36, 8, (1.26, 0.72, 0.49), mat_timber)

    # Banner flagpoles at front courtyard
    for i, (bx, by) in enumerate([(-0.42, 1.56), (1.52, 1.50)]):
        add_cylinder(f"FlagPole_{i}", 0.04, 0.03, 1.65, 6, (bx, by, 1.10), mat_timber)
        add_box(f"FlagCloth_{i}", (0.04, 0.46, 0.62), (bx, by + 0.24, 1.55), mat_team)
        add_box(f"FlagTrim_{i}", (0.05, 0.48, 0.08), (bx, by + 0.24, 1.84), mat_gold_trim)

    # 7. Gameplay Sockets
    add_socket("SOCKET_MUZZLE", (-1.15, 0.88, 3.25))
    add_socket("SOCKET_RALLY", (0.20, 1.80, 0.20))
    add_socket("SOCKET_FIRE_01", (-0.25, -0.45, 2.20))

    normalize_and_export_glb(out_path, center_xy=True, ground_z_zero=True)


if __name__ == "__main__":
    argv = sys.argv
    out = argv[argv.index("--") + 1] if "--" in argv else "town_center_west_europe_dark.glb"
    build_town_center(out)
