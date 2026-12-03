"""Render the three regiment motions from a side view and a matching three-quarter view."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
import imbuf
from mathutils import Matrix, Vector
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "vat"), str(HERE.parent)]

from codec import decode_normals, decode_positions, frame_from_atlas, read_png
from gen_portraits import draw_text, load_fonts, to_imbuf
from glb_source import BlenderSource, annotate_glb, gltf_to_blender
from inspect_asset import pbr_studio
from review_single_mesh import cull_preview_backfaces, setup_team


CARDS = {
    "brace": ("v2_spearman_west_europe", "长枪兵 · 列阵", (.13, .50, .87), ("架枪", "重心压低", "循环")),
    "charge": ("v2_knight_west_europe", "骑士 · 冲锋", (.13, .57, .93), ("伸展", "领蹄着地", "腾空")),
    "recoil": ("v2_knight_west_europe", "骑士 · 受阻回弹", (.10, .33, 1.00), ("受阻", "扬蹄后仰", "回到待机")),
}
ANGLES = (("侧面", Vector((-36, 0, 5))), ("3/4", Vector((-28, -37, 21))))
PANEL_W, PANEL_H = 470, 355
PX_PER_UNIT = 400
INK = (35, 49, 49)
CREAM = (246, 240, 224)


def sample_bake(folder, clip, fractions):
    meta = json.loads((folder / "vat.json").read_text(encoding="utf-8"))
    action = next(record for record in meta["clips"] if record["name"] == clip)
    n, frames = meta["vertices"], meta["frames"]
    width, lanes = (meta["atlas"][key] for key in ("width", "vertexLanes"))
    position = read_png(folder / "positions.png").reshape(lanes, frames, width, 3)
    normal = read_png(folder / "normals.png").reshape(lanes, frames, width, 2)
    low, high = (np.asarray(meta["bounds"][key], dtype=np.float32) for key in ("min", "max"))
    for fraction in fractions:
        local = round(fraction * (action["frameCount"] - 1))
        frame = action["firstFrame"] + local
        seconds = min(local / meta["fps"], action["durationSeconds"])
        yield seconds, decode_positions(frame_from_atlas(position, frame, n), low, high - low), decode_normals(
            frame_from_atlas(normal, frame, n))


def collect(source, seconds, positions=None, normals=None):
    result = source.sample(seconds)
    graph = bpy.context.evaluated_depsgraph_get()
    meshes = []
    for part in source.parts:
        obj = part.object.evaluated_get(graph)
        mesh = bpy.data.meshes.new_from_object(obj, preserve_all_data_layers=True, depsgraph=graph)
        world = obj.matrix_world.copy()
        if positions is not None:
            mesh.vertices.foreach_set("co", gltf_to_blender(positions[part.ids]).ravel())
            mesh.update()
            mesh.normals_split_custom_set_from_vertices(gltf_to_blender(normals[part.ids]))
            world = Matrix.Identity(4)
        meshes.append((mesh, world))
    return seconds, result[0] if positions is None else positions, meshes


def sample_poses(model, clip, fractions, scratch, baked):
    marked = scratch / "pose-input.glb"
    vertices, durations, _, _ = annotate_glb(model, marked)
    source = BlenderSource(marked, vertices, 30, scene=bpy.data.scenes.new(model.stem + " " + clip))
    source.select_clip(clip)
    setup_team(source, True)
    inputs = (sample_bake(baked, clip, fractions) if baked else
              ((durations[clip] * fraction, None, None) for fraction in fractions))
    return [collect(source, *values) for values in inputs], durations[clip]


def render_poses(samples, scratch):
    view_axes = [(-direction).to_track_quat("-Z", "Y").to_matrix().transposed() for _, direction in ANGLES]
    projected = [np.concatenate([gltf_to_blender(points) @ np.asarray(axes).T for _, points, _ in samples])
                 for axes in view_axes]
    bounds = [(points.min(axis=0), points.max(axis=0)) for points in projected]
    canvas = np.array((PANEL_W, PANEL_H)) / PX_PER_UNIT
    scale = .88 * min(min(canvas / (hi-lo)[:2]) for lo, hi in bounds)
    studio = bpy.data.scenes.new("Regiment studio")
    bpy.context.window.scene = studio
    for row, ((_, sight), axes, (low, high)) in enumerate(zip(ANGLES, view_axes, bounds, strict=True)):
        view = Matrix.Scale(scale, 4) @ Matrix.Translation(-Vector((low+high)/2)) @ axes.to_4x4()
        for col, (_, _, meshes) in enumerate(samples):
            shift = ((col+.5) * canvas[0], (len(ANGLES)-row-.5) * canvas[1], 0)
            for source_mesh, world in meshes:
                mesh = source_mesh.copy()
                cull_preview_backfaces(mesh, world.to_3x3().inverted() @ sight)
                obj = bpy.data.objects.new("Regiment pose", mesh)
                studio.collection.objects.link(obj)
                obj.matrix_world = Matrix.Translation(shift) @ view @ world
    width, height = len(samples)*PANEL_W, len(ANGLES)*PANEL_H
    camera = bpy.data.objects.new("Regiment camera", bpy.data.cameras.new("Regiment camera"))
    studio.collection.objects.link(camera)
    camera.location = (width/(PX_PER_UNIT*2), height/(PX_PER_UNIT*2), 15)
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = max(width, height) / PX_PER_UNIT
    studio.camera = camera
    pbr_studio(studio)
    studio.render.engine = "CYCLES"
    studio.cycles.samples = 12
    studio.cycles.use_denoising = True
    studio.render.film_transparent = True
    studio.render.resolution_x, studio.render.resolution_y = width, height
    studio.render.resolution_percentage = 100
    studio.render.image_settings.file_format = "PNG"
    studio.render.image_settings.color_mode = "RGBA"
    image = scratch / "render.png"
    studio.render.filepath = str(image)
    bpy.ops.render.render(write_still=True)
    buf = imbuf.load(str(image))
    try:
        with buf.with_buffer() as pixels:
            data = np.asarray(pixels)[::-1].copy()
    finally:
        buf.free()
    if not data[:, :, 3].any():
        raise ValueError("Empty VAT review")
    return data


def write_grid(destination, pixels, title, subtitle, captions, note):
    height, width = pixels.shape[:2]
    margin, label_width, header = 24, 62, 118
    x0 = margin + label_width
    canvas = np.full((height+header+44, x0+width+margin, 4), 255, dtype=np.uint8)
    canvas[:, :, :3] = CREAM
    canvas[:76, :, :3] = INK
    body = canvas[header:header+height, x0:x0+width, :3]
    body[:] = (234, 228, 210)
    body[PANEL_H:PANEL_H+1] = (177, 169, 151)
    for col in range(1, len(captions)):
        body[:,col*PANEL_W:col*PANEL_W+1] = (177, 169, 151)
    alpha = pixels[:, :, 3:4]/255.
    body[:] = np.rint(body*(1-alpha) + pixels[:, :, :3]*alpha)
    font, _, mono = load_fonts()
    buf = to_imbuf(canvas)
    try:
        draw_text(buf, font, 32, margin, 52, CREAM, title)
        draw_text(buf, mono, 18, x0+width-306, 49, CREAM, subtitle)
        for i, label in enumerate(captions):
            draw_text(buf, font, 19, x0+i*PANEL_W+18, 104, INK, label)
        for i, (name, _) in enumerate(ANGLES):
            draw_text(buf, font, 18, margin, header+PANEL_H*i+90, INK, name)
        draw_text(buf, font, 15, margin, header+height+28, INK, note)
        imbuf.write(buf, filepath=str(destination))
    finally:
        buf.free()


def card(models, out, clip, *, skeletal):
    identity, title, fractions, labels = CARDS[clip]
    with TemporaryDirectory(prefix=".regiment-review-", dir=out) as folder:
        scratch = Path(folder)
        evidence = None if skeletal else models / "vat" / identity
        poses, duration = sample_poses(models / (identity + ".glb"), clip, fractions, scratch, evidence)
        pixels = render_poses(poses, scratch)
    timing = "ONCE" if clip == "recoil" else "LOOP"
    captions = [f"{label}  {pose[0]:.3f} s" for label, pose in zip(labels, poses, strict=True)]
    note = "Blender 骨骼预览" if skeletal else "由磁盘 VAT 贴图解码，两个视角使用相同动作采样和比例。"
    write_grid(out / (clip + ".png"), pixels, title, f"{clip}   {duration:.3f} s   {timing}", captions, note)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--skeletal", action="store_true")
    parser.add_argument("clips", nargs="+", choices=CARDS)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(parents=True, exist_ok=True)
    for clip in args.clips:
        card(args.models, args.output, clip, skeletal=args.skeletal)


if __name__ == "__main__":
    main()
