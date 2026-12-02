"""Render matched before/after PBR cards of the desktop VAT pilot."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
import bmesh
import imbuf
import numpy as np
from mathutils import Matrix, Vector


sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "blender")]

from gen_portraits import draw_text, load_fonts, to_imbuf
from glb_source import BlenderSource, TEAM_COLOR, annotate_glb, gltf_to_blender
from inspect_asset import pbr_studio, team_paint
from single_mesh import Glb


CELL = 450
MARGIN = 22
INK = (35, 49, 49)
CREAM = (246, 240, 224)
STYLES = {"west_europe": "西欧", "steppe_nomad": "草原"}
ROLES = {"villager": "村民", "spearman": "长枪兵", "shield_swordsman": "盾剑兵",
         "archer": "弓兵", "knight": "骑士", "trebuchet": "配重投石机"}
CLIPS = {"idle": "待机", "attack": "攻击", "gather": "采集"}


def setup_team(source, packed):
    blue = team_paint("Review team blue", "#3b65a0")
    color = blue.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value[:]
    materials = {material for part in source.parts for material in part.object.data.materials}
    for mat in materials:
        name = mat.name.split(".")[0]
        if name not in {TEAM_COLOR, "MAT_VAT_ATLAS"}:
            continue
        tree = mat.node_tree
        shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
        if not packed:
            base = shader.inputs["Base Color"].links[0].from_socket
        else:
            base = next(node for node in tree.nodes
                        if node.type == "TEX_IMAGE" and node.image.name.startswith("VAT atlas base")).outputs["Color"]
        mix = tree.nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 1
        mix.inputs[2].default_value = color
        tree.links.new(base, mix.inputs[1])
        if packed:
            # Replace the glTF viewer's default RGB modulation with R-only masking.
            blend = tree.nodes.new("ShaderNodeMixRGB")
            separate = tree.nodes.new("ShaderNodeSeparateColor")
            attr = tree.nodes.new("ShaderNodeVertexColor")
            attr.layer_name = "Color"
            tree.links.new(attr.outputs["Color"], separate.inputs[0])
            tree.links.new(separate.outputs[0], blend.inputs[0])
            tree.links.new(base, blend.inputs[1])
            tree.links.new(mix.outputs[0], blend.inputs[2])
            tree.links.new(blend.outputs[0], shader.inputs["Base Color"])
        else:
            tree.links.new(mix.outputs[0], shader.inputs["Base Color"])


def cull_preview_backfaces(mesh, sight):
    # Blender's Cycles studio must see the same sides as the desktop rasterizer.
    # Removing coplanar hidden sides avoids a ray selecting an arbitrary normal.
    culled = [poly.index for poly in mesh.polygons
              if mesh.materials[poly.material_index].use_backface_culling and poly.normal.dot(sight) <= 0]
    if not culled:
        return
    normals = np.empty((len(mesh.vertices), 3), dtype=np.float32)
    for corner in mesh.loops:
        normals[corner.vertex_index] = mesh.corner_normals[corner.index].vector
    poly = bmesh.new()
    try:
        poly.from_mesh(mesh)
        poly.faces.ensure_lookup_table()
        bmesh.ops.delete(poly, geom=[poly.faces[i] for i in culled], context="FACES_ONLY")
        poly.to_mesh(mesh)
    finally:
        poly.free()
    mesh.normals_split_custom_set_from_vertices(normals)


def render_grid(before, after, scratch, selections):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    studio = bpy.context.scene
    sources = []
    for label, path in (("Before", before), ("After", after)):
        marked = scratch / f"{label}.glb"
        count, lengths, bindings, _ = annotate_glb(path, marked)
        source = BlenderSource(marked, count, 30, scene=bpy.data.scenes.new(label))
        setup_team(source, label == "After")
        sources.append((source, lengths, bindings))
    rows = []
    for row, (animation, fraction, direction) in enumerate(selections):
        axes = (-Vector(direction)).to_track_quat("-Z", "Y").to_matrix().transposed()
        items, projected = [], []
        seconds = sources[0][1][animation] * fraction
        for source, _, _ in sources:
            bpy.context.window.scene = source.scene
            source.select_clip(animation)
            points, _ = source.sample(seconds)
            projected.append(gltf_to_blender(points) @ np.asarray(axes).T)
            graph = bpy.context.evaluated_depsgraph_get()
            meshes = []
            for part in source.parts:
                obj = part.object.evaluated_get(graph)
                mesh = bpy.data.meshes.new_from_object(obj, preserve_all_data_layers=True, depsgraph=graph)
                sight = obj.matrix_world.to_3x3().inverted() @ Vector(direction)
                cull_preview_backfaces(mesh, sight)
                meshes.append((mesh, obj.matrix_world.copy()))
            items.append(meshes)
        all_points = np.concatenate(projected)
        lower, upper = all_points.min(axis=0), all_points.max(axis=0)
        scale = .89 / max((upper - lower)[:2])
        view = Matrix.Scale(scale, 4) @ Matrix.Translation(-Vector((lower + upper) / 2)) @ axes.to_4x4()
        for col, meshes in enumerate(items):
            position = Matrix.Translation((col + .5, len(selections) - row - .5, 0))
            for mesh, world in meshes:
                obj = bpy.data.objects.new("Inspection pose", mesh)
                studio.collection.objects.link(obj)
                obj.matrix_world = position @ view @ world
        rows.append((animation, seconds))

    bpy.context.window.scene = studio
    pbr_studio(studio)
    camera = bpy.data.objects.new("Comparison camera", bpy.data.cameras.new("Comparison camera"))
    studio.collection.objects.link(camera)
    camera.location = (1, len(selections) / 2, 12)
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = max(2, len(selections))
    studio.camera = camera
    studio.render.engine = "CYCLES"
    studio.cycles.samples = 12
    studio.cycles.max_bounces = 4
    studio.cycles.use_denoising = True
    studio.render.film_transparent = True
    studio.render.resolution_x, studio.render.resolution_y = 2 * CELL, len(selections) * CELL
    studio.render.resolution_percentage = 100
    studio.render.image_settings.file_format = "PNG"
    studio.render.image_settings.color_mode = "RGBA"
    image = scratch / "render.png"
    studio.render.filepath = str(image)
    bpy.ops.render.render(write_still=True)
    buf = imbuf.load(str(image))
    try:
        with buf.with_buffer() as view:
            pixels = np.asarray(view)[::-1].copy()
    finally:
        buf.free()
    if not pixels[:, :, 3].any():
        raise ValueError("Empty comparison render")
    return pixels, rows, len(sources[0][2])


def card(before, after, output, scratch, role, style):
    timeline = [("idle", .24, (22, -35, 22)),
                ("gather" if role == "villager" else "attack", .48, (-16, -36, 20))]
    pixels, rows, parts = render_grid(before, after, scratch, timeline)
    glb = Glb(after)
    prim = glb.document["meshes"][0]["primitives"][0]
    tris = glb.source_accessors[prim["indices"]]["count"] // 3
    atlas = glb.view(glb.document["images"][0]["bufferView"])
    size = tuple(int.from_bytes(atlas[i:i + 4]) for i in (16, 20))
    height, width = pixels.shape[:2]
    y0 = 115
    canvas = np.full((height + y0 + 53, width + 2 * MARGIN, 4), 255, dtype=np.uint8)
    canvas[:, :, :3] = CREAM
    canvas[:76, :, :3] = INK
    region = canvas[y0:y0 + height, MARGIN:MARGIN + width, :3]
    region[:] = (234, 228, 210)
    region[:, CELL:CELL + 1] = (180, 173, 153)
    region[CELL:CELL + 1] = (180, 173, 153)
    alpha = pixels[:, :, 3:4] / 255.
    region[:] = np.rint(region * (1 - alpha) + pixels[:, :, :3] * alpha)
    font, _, mono = load_fonts()
    buf = to_imbuf(canvas)
    try:
        draw_text(buf, font, 32, MARGIN, 52, CREAM, f"{STYLES[style]} · {ROLES[role]}")
        draw_text(buf, mono, 15, 464, 51, CREAM, f"{tris:,} tris  /  {size[0]} × {size[1]}")
        draw_text(buf, font, 21, MARGIN + 24, 104, INK, f"烘焙前 · {parts} 个 primitive")
        draw_text(buf, font, 21, MARGIN + CELL + 24, 104, INK, "烘焙后 · 1 个 primitive")
        for index, (clip, seconds) in enumerate(rows):
            draw_text(buf, font, 16, MARGIN + 12, y0 + (index + 1) * CELL - 13, INK,
                      f"{CLIPS[clip]}  {seconds:.3f} s")
        draw_text(buf, font, 15, MARGIN, y0 + height + 32, INK,
                  "每组使用同一镜头、光照和骨骼采样时刻，蓝色为阵营色区域。")
        imbuf.write(buf, filepath=str(output))
    finally:
        buf.free()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for folder in ("before", "after", "output"):
        parser.add_argument(f"--{folder}", required=True, type=Path)
    parser.add_argument("ids", nargs="+")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(parents=True, exist_ok=True)
    for identity in args.ids:
        style = next(name for name in STYLES if identity.endswith(name))
        role = identity[3:-len(style)-1]
        if role not in ROLES:
            parser.error(f"No card title for {identity}")
        name = f"{identity}.glb"
        with TemporaryDirectory(prefix=".vat-review-", dir=args.output) as temporary:
            card(args.before / name, args.after / name, args.output / f"{identity}.png", Path(temporary), role, style)
        print(json.dumps({"review": identity}), flush=True)


if __name__ == "__main__":
    main()
