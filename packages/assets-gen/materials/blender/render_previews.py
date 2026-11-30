"""Render the shared library in Blender with the same golden-hour light rig."""

import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from material_library import LIBRARY, catalogue, material


def point_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def light(kind, name, location, color, energy, size):
    light_data = bpy.data.lights.new(name, kind)
    light_data.color = color
    light_data.energy = energy
    if kind == "SUN":
        light_data.angle = size
    else:
        light_data.shape = "DISK"
        light_data.size = size
    obj = bpy.data.objects.new(name, light_data)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    point_at(obj, (0, 0, 0))


def neutral_material(name, color):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = next(node for node in mat.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = 0.91
    return mat


def plane(name, center, size, uv_scale):
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=center)
    obj = bpy.context.object
    obj.name = name
    for vertex in obj.data.vertices:
        vertex.co.x *= size[0]
        vertex.co.y *= size[1]
    scale_uv(obj, uv_scale)
    return obj


def scale_uv(obj, scale):
    for loop in obj.data.uv_layers.active.data:
        loop.uv.x *= scale[0]
        loop.uv.y *= scale[1]


def stage(threads, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 94
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.36

    scene.world = bpy.data.worlds.new("Cool sky")
    scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes.get("Background")
    sky.inputs["Color"].default_value = (0.45, 0.61, 0.93, 1.0)
    sky.inputs["Strength"].default_value = 0.35
    light("SUN", "Low warm sun", (-4.5, -1.15, 3.38), (1.0, 0.72, 0.46), 2.65, 0.13)
    light("AREA", "Open cool sky", (0.6, -2.7, 3.2), (0.55, 0.72, 1.0), 37.0, 4.0)

    backdrop = neutral_material("Charcoal stage", (0.055, 0.060, 0.068))
    plane("Stage", (0, 0, 0), (40, 40), (1, 1)).data.materials.append(backdrop)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.58, 0.0, 0.052))
    tray = bpy.context.object
    for vertex in tray.data.vertices:
        vertex.co.x *= 1.08
        vertex.co.y *= 1.22
        vertex.co.z *= 0.095
    bevel = tray.modifiers.new("Soft edges", "BEVEL")
    bevel.width, bevel.segments = 0.017, 3
    tray.data.materials.append(neutral_material("Clay edge", (0.081, 0.068, 0.054)))
    sample = plane("Flat scan", (0.58, 0.0, 0.101), (1.04, 1.18), (1.04, 1.18))

    radius = 0.46
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=radius, location=(-0.58, 0.0, radius))
    ball = bpy.context.object
    ball.name = "Curved scan"
    ball.rotation_euler.x = math.radians(-24)
    for face in ball.data.polygons:
        face.use_smooth = True
    scale_uv(ball, (math.tau * radius, math.pi * radius))
    ball.data.materials.append(backdrop)
    sample.data.materials.append(backdrop)

    bpy.ops.object.camera_add(location=(1.2, -4.7, 3.0))
    camera = bpy.context.object
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 2.68
    point_at(camera, (0, 0, 0.30))
    scene.camera = camera
    return scene, ball, sample, tray, backdrop


def write_render(scene, path, width, height):
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED {path.name}", flush=True)


def free_material(mat):
    images = {node.image for node in mat.node_tree.nodes if node.type == "TEX_IMAGE"}
    bpy.data.materials.remove(mat)
    for image in images:
        if image.users == 0:
            bpy.data.images.remove(image)


def render_samples(scene, ball, sample, backdrop, ids, output):
    overlay_substrate = {"overlay_moss": "stone_rough", "overlay_grime": "plaster_lime"}
    for name in ids:
        if name in overlay_substrate:
            mat = material(overlay_substrate[name], overlay=name, preview=True)
        else:
            mat = material(name, preview=True)
        ball.data.materials[0] = sample.data.materials[0] = mat
        write_render(scene, output / f"{name}.jpg", 500, 342)
        ball.data.materials[0] = sample.data.materials[0] = backdrop
        free_material(mat)


def render_trims(scene, ball, sample, tray, output, styles):
    for obj in (ball, sample, tray):
        obj.hide_render = True
    atlas = plane("Full trim atlas", (0, 0, 0.08), (2, 2), (1, 1))
    atlas_material = atlas.data.materials
    atlas_material.append(None)
    scene.camera.location = (0, 0, 4)
    scene.camera.rotation_euler = (0, 0, 0)
    scene.camera.data.ortho_scale = 2.0
    for style in styles:
        mat = material(style, preview=True)
        atlas_material[0] = mat
        write_render(scene, output / f"trim_{style}.jpg", 1100, 1100)
        atlas_material[0] = None
        free_material(mat)


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--output", type=Path, default=LIBRARY / "previews")
    args.add_argument("--threads", type=int, default=2)
    args.add_argument("--samples", type=int, default=20)
    args.add_argument("--trims", action="store_true")
    args.add_argument("ids", nargs="*")
    options = args.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    options.output.mkdir(parents=True, exist_ok=True)
    scene, ball, sample, tray, backdrop = stage(options.threads, options.samples)
    if options.trims:
        render_trims(scene, ball, sample, tray, options.output, options.ids or ("west_europe", "steppe_nomad"))
    else:
        render_samples(scene, ball, sample, backdrop, options.ids or list(catalogue()), options.output)


if __name__ == "__main__":
    main()
