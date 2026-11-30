"""One matched-camera inspection card per unit, with three pose pairs per clip."""

from dataclasses import dataclass

import bpy
import imbuf
import numpy as np
from mathutils import Matrix, Vector

from glb_source import gltf_to_blender
from gen_portraits import draw_text, load_fonts, to_imbuf
from inspect_asset import GAME_DIRECTION, studio_material, team_paint


PANEL_W = 198
PANEL_H = 176
INK = (38, 48, 49)
MUTED = (102, 96, 82)
GOLD = (207, 168, 99)
LIGHT = (245, 236, 213)
UNIT_NAMES = {"villager": "村民", "spearman": "长矛兵", "knight": "骑士"}
ACTION_NAMES = {"idle": "待机", "walk": "行走", "gather": "采集", "build": "建造", "attack": "攻击", "death": "死亡"}


@dataclass
class Pose:
    seconds: float
    samples: list
    positions: np.ndarray
    normals: np.ndarray


def snapshot(source, seconds, positions, normals):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    meshes = []
    for part in source.parts:
        evaluated = part.object.evaluated_get(depsgraph)
        mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=depsgraph)
        meshes.append((mesh, evaluated.matrix_world.copy(), part.ids))
    return Pose(float(seconds), meshes, positions, normals)


def link_pose(scene, pose, affine, offset):
    for mesh, world, ids in pose.samples:
        reference = bpy.data.objects.new("Skeletal source", mesh)
        scene.collection.objects.link(reference)
        reference.matrix_world = affine @ world
        reconstructed_mesh = mesh.copy()
        reconstructed_mesh.vertices.foreach_set("co", gltf_to_blender(pose.positions[ids]).ravel())
        reconstructed_mesh.update()
        reconstructed_mesh.normals_split_custom_set_from_vertices(gltf_to_blender(pose.normals[ids]))
        reconstructed = bpy.data.objects.new("VAT reconstruction", reconstructed_mesh)
        scene.collection.objects.link(reconstructed)
        reconstructed.matrix_world = offset @ affine


def photograph(source, poses, scratch):
    scene = bpy.data.scenes.new("VAT inspection studio")
    bpy.context.window.scene = scene
    unit_px = 160
    axes = (-GAME_DIRECTION).to_track_quat("-Z", "Y").to_matrix().transposed()
    projected = np.concatenate([gltf_to_blender(pose.positions) @ np.asarray(axes).T
                                for samples in poses.values() for pose in samples])
    lower, upper = projected.min(axis=0), projected.max(axis=0)
    scale = 0.92 * min(np.array((PANEL_W, PANEL_H)) / (upper - lower)[:2]) / unit_px
    view = Matrix.Scale(scale, 4) @ Matrix.Translation(-Vector((lower + upper) / 2)) @ axes.to_4x4()
    offset = Matrix.Translation((PANEL_W / unit_px, 0, 0))
    for row, samples in enumerate(poses.values()):
        y = ((len(poses) - row - 0.5) * PANEL_H) / unit_px
        for column, pose in enumerate(samples):
            x = ((2 * column + 0.5) * PANEL_W) / unit_px
            link_pose(scene, pose, Matrix.Translation((x, y, 0)) @ view, offset)

    blue = team_paint("VAT blue player", "#3b65a0")
    for obj in scene.objects:
        for slot in obj.material_slots:
            if slot.material and slot.material.name.split(".")[0] == "MAT_TEAM_COLOR":
                slot.link = "OBJECT"
                slot.material = blue
    materials = {slot.material for obj in scene.objects for slot in obj.material_slots if slot.material}
    for material in materials:
        studio_material(material)

    width, height = 6 * PANEL_W, len(poses) * PANEL_H
    camera = bpy.data.objects.new("Pose grid camera", bpy.data.cameras.new("Pose grid camera"))
    scene.collection.objects.link(camera)
    camera.location = (width / unit_px / 2, height / unit_px / 2, 15)
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = max(width, height) / unit_px
    scene.camera = camera
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 4
    scene.cycles.max_bounces = 1
    scene.render.film_transparent = True
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.filepath = str(scratch)
    try:
        bpy.ops.render.render(write_still=True, scene=scene.name)
        buffer = imbuf.load(str(scratch))
        try:
            with buffer.with_buffer() as view:
                pixels = np.asarray(view)[::-1].copy()
        finally:
            buffer.free()
        if not pixels[:, :, 3].any():
            raise ValueError("VAT pose review render is empty")
        return pixels
    finally:
        bpy.context.window.scene = source.scene


def draw_card(path, model, report, poses, pixels):
    margin, labels_w, header, footer = 28, 116, 136, 68
    start_x = margin + labels_w
    grid_height, grid_width = pixels.shape[:2]
    width, height = start_x + grid_width + margin, header + grid_height + footer
    canvas = np.full((height, width, 4), 255, np.uint8)
    canvas[:, :, :3] = (236, 229, 209)
    canvas[:90, :, :3] = INK
    canvas[88:90, :, :3] = GOLD
    for row in range(len(poses)):
        y = header + row * PANEL_H
        canvas[y:y+PANEL_H, start_x:-margin, :3] = [(247, 239, 223), (241, 233, 216)][row % 2]
        canvas[y:y+1, margin:-margin, :3] = (174, 156, 126)
    for column in range(1, 6):
        x = start_x + column * PANEL_W
        canvas[header:header+grid_height, x:x+1, :3] = (196, 184, 159)
    grid = canvas[header:header+grid_height, start_x:start_x+grid_width, :3]
    alpha = pixels[:, :, 3:4] / 255
    grid[:] = np.rint(grid * (1 - alpha) + pixels[:, :, :3] * alpha)

    zh, sans, mono = load_fonts()
    labels = [
        (sans, 15, margin, 28, GOLD, "PROJECT EMPIRE  /  ANIMATION INSPECTION"),
        (zh, 32, margin, 70, LIGHT, f"{UNIT_NAMES.get(model, model)} · 顶点动画贴图"),
        (mono, 16, width - 360, 36, LIGHT, f"{report['vertices']:,} vertices  /  {report['frames']} frames"),
        (mono, 15, width - 360, 63, GOLD, f"{report['fps']} fps  /  PNG16  /  GLB vertex order"),
    ]
    for column in range(6):
        label = "骨骼原片" if column % 2 == 0 else "VAT 回放"
        x = start_x + column * PANEL_W + 62
        labels.append((zh, 17, x, header - 11, INK, label))
    for row, (clip, samples) in enumerate(poses.items()):
        y = header + row * PANEL_H
        labels.append((zh, 21, margin, y + 68, INK, ACTION_NAMES.get(clip, clip)))
        labels.append((mono, 13, margin, y + 90, MUTED, clip))
        for column, pose in enumerate(samples):
            x = start_x + column * PANEL_W * 2 + PANEL_W - 38
            labels.append((mono, 13, x, y + PANEL_H - 9, MUTED, f"{pose.seconds:.3f} s"))
    end = header + grid_height
    labels.append((zh, 16, margin, end + 28, INK,
                   "同一等距镜头与尺度，每对左为 Blender 骨骼采样，右为磁盘贴图解码后的插值姿势。"))
    labels.append((mono, 13, margin, end + 50, MUTED,
                   f"Max baked position error {report['maxBakedPositionErrorMm']:.4f} mm  /  "
                   f"Max interval midpoint error {report['maxMidpointPositionErrorMm']:.3f} mm"))
    buffer = to_imbuf(canvas)
    try:
        for label in labels:
            draw_text(buffer, *label)
        imbuf.write(buffer, filepath=str(path))
    finally:
        buffer.free()
