"""Render each terrain family beside a spearman, and audit the assembled cliff."""

import argparse
from math import pi
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import regiment_review as studio
from build_terrain_props import AUTHORING, FAMILIES
from glb_source import blender_to_gltf
from mesh import mesh, plain


IDLE_REFERENCE = "v2_spearman_west_europe"
FAMILY = {row["family"]: row for row in FAMILIES}
VIEW_SIDE = ("侧面", Vector((0,-27,3.8)))
VIEW_GAME = ("游戏机位", Vector((17,-24,23)))
CAPTIONS = {
    "reed_clump": ("高穗苇丛", "顺风倒伏", "枯青混生"),
    "pebble_shore": ("浅滩圆砾", "斜向涟滩", "流线疏砾"),
    "gold_vein_outcrop": ("卧式露岩", "陡裂露岩", "宽裂露岩"),
    "layered_cliff": ("直段", "外转角", "端头", "崩隙直段", "岩肋直段"),
    "tall_grass_clump": ("散展草穗", "顺风细丛", "宽叶密丛"),
    "island_edge_shrub": ("林边新叶", "半披伏", "宽展低丛"),
}


def static_pose(path, placement=Matrix.Identity(4)):
    bpy.context.window.scene = bpy.data.scenes.new(path.stem)
    bpy.ops.import_scene.gltf(filepath=str(path), merge_vertices=False)
    graph = bpy.context.evaluated_depsgraph_get()
    obj, = (obj for obj in bpy.context.scene.objects if obj.type == "MESH")
    posed = obj.evaluated_get(graph)
    data = bpy.data.meshes.new_from_object(posed, preserve_all_data_layers=True, depsgraph=graph)
    world = placement @ obj.matrix_world
    coords = np.empty((len(data.vertices),3), dtype=np.float32)
    data.vertices.foreach_get("co", coords.ravel())
    matrix = np.asarray(world)
    points = blender_to_gltf(coords @ matrix[:3,:3].T + matrix[:3,3])
    return 0, points, [(data, world)]


def family_card(family, models, reference, output):
    row = FAMILY[family]
    studio.ANGLES = (VIEW_SIDE, VIEW_GAME)
    studio.PANEL_W, studio.PANEL_H = 440, 345
    with TemporaryDirectory(prefix=".terrain-render-", dir=output) as directory:
        scratch = Path(directory)
        samples = [static_pose(models / f"v2_{variant}.glb") for variant in row["variants"]]
        rigged, _ = studio.sample_poses(reference / (IDLE_REFERENCE + ".glb"), "idle", (.20,), scratch,
                                       reference / "vat" / IDLE_REFERENCE)
        samples.extend(rigged)
        pixels = studio.render_poses(samples, scratch)
    note = "同一张卡上的各栏使用相同比例。长枪兵取自桌面 VAT。"
    studio.write_grid(output / (family + ".png"), pixels, row["label"] + " · 首发地图",
                      f"{row['triangleLimit']:,} TRI LIMIT    1 DRAW",
                      (*CAPTIONS[family], "长枪兵 · 比例参照"), note)


def cliff_card(models, output):
    studio.ANGLES = (("游戏机位", Vector((14,-24,35))),)
    studio.PANEL_W, studio.PANEL_H = 1290, 705
    rock = FAMILY["layered_cliff"]["variants"]
    placements = [(rock[0], (x,0,0), 0) for x in (-1,0,1)] + [
        (rock[1], (2,0,0), 0), (rock[2], (2,1,0), pi/2),
    ]
    poses = []
    for identity, origin, yaw in placements:
        transform = Matrix.Translation(origin) @ Matrix.Rotation(yaw, 4, "Z")
        poses.append(static_pose(models / f"v2_{identity}.glb", transform))
    ground = mesh("Grass and rock datum", ((-1.63,-.59,-.009),(2.61,-.59,-.009),
                                           (2.61,1.63,-.009),(-1.63,1.63,-.009)), ((0,1,2,3),),
                  plain("Muted earth base", (.095,.085,.059), .98), auto_uv=False)
    points = np.concatenate([pose[1] for pose in poses])
    meshes = [item for pose in poses for item in pose[2]] + [(ground.data, ground.matrix_world)]
    with TemporaryDirectory(prefix=".cliff-assembly-", dir=output) as directory:
        pixels = studio.render_poses([(0,points,meshes)], Path(directory))
    studio.write_grid(output / "layered-cliff-assembly.png", pixels, "层状岩壁 · 五块拼接",
                      "1 m MODULE    90° TURN", ("直段 ×3   →   外转角   →   端头",),
                      "相邻模块的格心间距为 1 格。端头沿转角的出口旋转 90° 后对接。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--props", type=Path, default=AUTHORING)
    parser.add_argument("--reference", type=Path, default=AUTHORING.parent / "desktop")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("cards", nargs="+", choices=(*FAMILY, "assembly"))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(parents=True, exist_ok=True)
    for name in args.cards:
        if name == "assembly":
            cliff_card(args.props, args.output)
        else:
            family_card(name, args.props, args.reference, args.output)


if __name__ == "__main__":
    main()
