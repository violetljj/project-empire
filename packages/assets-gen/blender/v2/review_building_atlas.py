"""Render matched front and rear views of four packed building atlases."""

import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
import imbuf
import numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "vat"), str(HERE.parent)]

from gen_portraits import draw_text, load_fonts, to_imbuf
from inspect_asset import pbr_studio, team_paint
from review_single_mesh import cull_preview_backfaces
from single_mesh import Glb


TITLES = {
    "v2_town_center_west_europe_castle": "圣盾 · 城镇中心（城堡时代）",
    "v2_house_west_europe_tier3": "圣盾 · 三级住宅",
    "v2_house_steppe_nomad": "苍穹 · 毡房",
    "v2_ox_cart_steppe_nomad": "苍穹 · 牛车迁营形态",
}
CELL = 500
MARGIN = 22
HEADER = 116
INK = (35, 49, 49)
CREAM = (246, 240, 224)


def multiply(tree, left, right):
    op = tree.nodes.new("ShaderNodeMixRGB")
    op.blend_type = "MULTIPLY"
    op.inputs[0].default_value = 1
    for socket, value in zip(op.inputs[1:], (left, right), strict=True):
        if isinstance(value, tuple):
            socket.default_value = value
        else:
            tree.links.new(value, socket)
    return op.outputs[0]


def tint(material, rgb, packed):
    tree = material.node_tree
    shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
    base = shader.inputs["Base Color"]
    if not packed:
        color = base.links[0].from_socket if base.is_linked else tuple(base.default_value)
        tree.links.new(multiply(tree, color, rgb), base)
        return
    atlas = next(node for node in tree.nodes
                 if node.type == "TEX_IMAGE" and node.image.name.startswith("VAT atlas base")).outputs["Color"]
    mask = tree.nodes.new("ShaderNodeVertexColor")
    mask.layer_name = "Color"
    channel = tree.nodes.new("ShaderNodeSeparateColor")
    tree.links.new(mask.outputs["Color"], channel.inputs[0])
    wear = tree.nodes.new("ShaderNodeVertexColor")
    wear.layer_name = "Color.001"
    color = multiply(tree, atlas, wear.outputs["Color"])
    mix = tree.nodes.new("ShaderNodeMixRGB")
    tree.links.new(channel.outputs[0], mix.inputs[0])
    tree.links.new(color, mix.inputs[1])
    tree.links.new(multiply(tree, color, rgb), mix.inputs[2])
    tree.links.new(mix.outputs[0], base)


def collect(path, stage, after, rgb):
    scene = bpy.data.scenes.new(path.stem)
    bpy.context.window.scene = scene
    bpy.ops.import_scene.gltf(filepath=str(path), merge_vertices=False)
    objects = [obj for obj in scene.objects if obj.type == "MESH"]
    materials = {mat for obj in objects for mat in obj.data.materials}
    for mat in materials:
        name = mat.name.split(".")[0]
        if name in {"MAT_TEAM_COLOR", "MAT_BUILDING_ATLAS"}:
            tint(mat, rgb, after)
    stages = []
    for row, direction in enumerate((Vector((25, -35, 28)), Vector((-20, 35, 28)))):
        axes = (-direction).to_track_quat("-Z", "Y").to_matrix().transposed()
        clones, projected = [], []
        graph = bpy.context.evaluated_depsgraph_get()
        for obj in objects:
            evaluation = obj.evaluated_get(graph)
            mesh = bpy.data.meshes.new_from_object(evaluation, preserve_all_data_layers=True, depsgraph=graph)
            world = evaluation.matrix_world.copy()
            cull_preview_backfaces(mesh, world.to_3x3().inverted() @ direction)
            position = np.empty((len(mesh.vertices), 3), dtype=np.float32)
            mesh.vertices.foreach_get("co", position.ravel())
            wm = np.asarray(world)
            projected.append((position @ wm[:3, :3].T + wm[:3, 3]) @ np.asarray(axes).T)
            clones.append((mesh, world))
        stages.append((axes, clones, np.concatenate(projected)))
    bpy.context.window.scene = stage
    return stages


def render(before, after, scratch):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    stage = bpy.context.scene
    blue = team_paint("Board team palette", "#3b65a0")
    color = tuple(blue.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value)
    triplets = [collect(before, stage, False, color), collect(after, stage, True, color)]
    for row, sides in enumerate(zip(*triplets, strict=True)):
        samples = np.concatenate([side[2] for side in sides])
        lo, hi = samples.min(axis=0), samples.max(axis=0)
        fit = .91 / max((hi - lo)[:2])
        for col, (axes, clones, _) in enumerate(sides):
            transform = Matrix.Translation((col + .5, 1.5 - row, 0)) @ Matrix.Scale(fit, 4)
            transform = transform @ Matrix.Translation(-Vector((lo + hi) / 2)) @ axes.to_4x4()
            for mesh, world in clones:
                obj = bpy.data.objects.new("Building comparison", mesh)
                stage.collection.objects.link(obj)
                obj.matrix_world = transform @ world
    pbr_studio(stage)
    camera = bpy.data.objects.new("Comparison camera", bpy.data.cameras.new("Comparison camera"))
    stage.collection.objects.link(camera)
    camera.location = (1, 1, 12)
    camera.data.type, camera.data.ortho_scale = "ORTHO", 2
    stage.camera = camera
    stage.render.engine = "CYCLES"
    stage.cycles.samples = 12
    stage.cycles.use_denoising = True
    stage.render.film_transparent = True
    stage.render.resolution_x = stage.render.resolution_y = 2 * CELL
    stage.render.resolution_percentage = 100
    stage.render.image_settings.file_format = "PNG"
    stage.render.image_settings.color_mode = "RGBA"
    image = scratch / "render.png"
    stage.render.filepath = str(image)
    bpy.ops.render.render(write_still=True)
    buf = imbuf.load(str(image))
    try:
        with buf.with_buffer() as view:
            result = np.asarray(view)[::-1].copy()
    finally:
        buf.free()
    if not result[:, :, 3].any():
        raise ValueError("Empty building comparison render")
    return result


def make_card(before, after, output, scratch):
    pixels = render(before, after, scratch)
    h, w = pixels.shape[:2]
    canvas = np.full((h + HEADER + 51, w + MARGIN * 2, 4), 255, np.uint8)
    canvas[:, :, :3] = CREAM
    canvas[:78, :, :3] = INK
    body = canvas[HEADER:HEADER + h, MARGIN:MARGIN + w, :3]
    body[:] = (234, 228, 210)
    body[:, CELL:CELL + 1] = body[CELL:CELL + 1, :] = (180, 173, 153)
    alpha = pixels[:, :, 3:4] / 255.
    body[:] = np.rint(body * (1 - alpha) + pixels[:, :, :3] * alpha)
    old, new = Glb(before), Glb(after)
    count = [sum(len(mesh["primitives"]) for mesh in model.document["meshes"]) for model in (old, new)]
    font, _, _ = load_fonts()
    buf = to_imbuf(canvas)
    try:
        draw_text(buf, font, 31, MARGIN, 51, CREAM, TITLES[before.stem])
        for i, side in enumerate(("烘焙前", "烘焙后")):
            draw_text(buf, font, 20, MARGIN + 24 + i * CELL, 105, INK, f"{side} · {count[i]} 个 primitive")
        for i, view in enumerate(("正面斜视", "背面斜视")):
            draw_text(buf, font, 16, MARGIN + 15, HEADER + (i + 1) * CELL - 15, INK, view)
        draw_text(buf, font, 15, MARGIN, HEADER + h + 32, INK, "每组使用同一尺度、镜头、光照与阵营色。")
        imbuf.write(buf, filepath=str(output))
    finally:
        buf.free()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("before", "after", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("ids", nargs="+", choices=sorted(TITLES))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(parents=True, exist_ok=True)
    for identity in args.ids:
        filename = identity + ".glb"
        with TemporaryDirectory(prefix=".atlas-review-", dir=args.output) as work:
            make_card(args.before / filename, args.after / filename, args.output / (identity + ".png"), Path(work))
        print(f"Reviewed {identity}", flush=True)


if __name__ == "__main__":
    main()
