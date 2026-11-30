"""Render the physical trim masters with a 24-degree side light and their baked albedo."""

import argparse
import json
from math import radians, tan
from pathlib import Path
import sys

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from material_library import LIBRARY, material
from render_previews import light, neutral_material, plane, write_render
from trim_geometry import make_band

SUN_ALTITUDE = 24
DISPLAY_X = .39
TITLES = {
    "west_europe": "Kingdom of Aegis",
    "steppe_nomad": "Khanate of the Steppe",
    "east_asia": "Xuanyao Dynasty",
    "desert_oasis": "Crescent Sultanate",
    "nordic_viking": "Jarldom of Frostwolf",
    "byzantine_med": "Aurelian Empire",
    "meso_sun": "Dominion of Solaris",
    "ironforge_guild": "Ironforge Guild",
}


def label(body, size, x, y, ink):
    data = bpy.data.curves.new(body, "FONT")
    data.body, data.size = body, size
    obj = bpy.data.objects.new(body, data)
    bpy.context.collection.objects.link(obj)
    obj.location = (x, y, .09)
    obj.visible_shadow = False
    data.materials.append(ink)


def stage(samples, threads, from_right):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 2
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 94
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = .24

    scene.world = bpy.data.worlds.new("Cool open sky")
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (.45, .61, .93, 1)
    background.inputs["Strength"].default_value = .26
    side = 3.2 if from_right else -3.2
    light("SUN", "24° side light", (side, -2.4, 4 * tan(radians(SUN_ALTITUDE))), (1, .78, .55), 2.9, .075)
    ground = plane("Charcoal review board", (0, 0, -.017), (50, 50), (1, 1))
    ground.data.materials.append(neutral_material("Charcoal", (.039, .046, .057)))

    bpy.ops.object.camera_add(location=(-.31, 0, 6), rotation=(0, 0, 0))
    scene.camera = bpy.context.object
    scene.camera.data.type = "ORTHO"
    scene.camera.data.ortho_scale = 4.18
    ink = bpy.data.materials.new("Light type")
    ink.use_nodes = True
    shader = ink.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (.7, .72, .73, 1)
    shader.inputs["Emission Color"].default_value = (.77, .78, .79, 1)
    shader.inputs["Emission Strength"].default_value = .8
    return scene, ink


def geometry_review_surface(atlas):
    surface = atlas.copy()
    shader = surface.node_tree.nodes.get("Principled BSDF")
    for link in tuple(shader.inputs["Normal"].links):
        surface.node_tree.links.remove(link)
    return surface


def atlas_uv(obj, width, height, region, center):
    uv = obj.data.uv_layers.active or obj.data.uv_layers.new(name="Trim UV")
    lo, hi = region
    for loop in obj.data.loops:
        x, y, _ = obj.data.vertices[loop.vertex_index].co
        v = max(0, min(1, .5 + y / height))
        uv.data[loop.index].uv = (.5 + x / width, lo + v * (hi - lo))
    obj.location.x += DISPLAY_X
    obj.location.y += center


def build_row(band, index, atlas, sculpt_surface, ink):
    name = band["id"]
    width, height = band["repeat_u_tiles"], band["height_tiles"]
    center = 1.49 - index * .44
    if band.get("geometry"):
        previous = set(bpy.context.scene.objects)
        make_band(name, width, height, (sculpt_surface,) * 3, copies=0)
        samples = set(bpy.context.scene.objects) - previous
        depth = band["height_range_tiles"][1]
        suffix = f"  /  relief range {depth*100:g} cm"
    else:
        surface = plane(name, (0, 0, 0), (width, height), (1, 1))
        surface.data.materials.append(atlas)
        samples = (surface,)
        suffix = "  /  retained trim"
    for sample in samples:
        atlas_uv(sample, width, height, band["uv_v_range_blender_bottom_up"], center)
    label(name, .057, -2.10, center + .021, ink)
    label(f"{width:g} x {height:g} m{suffix}", .040, -2.10, center - .055, ink)


def render(style, output, samples, threads, from_right):
    layout = json.loads((LIBRARY / "trims" / style / "layout.json").read_text(encoding="utf-8"))
    scene, ink = stage(samples, threads, from_right)
    atlas = material(style, preview=True)
    sculpt_surface = geometry_review_surface(atlas)
    label(TITLES[style], .106, -2.10, 1.93, ink)
    direction = "right" if from_right else "left"
    label(f"Architectural trims   /   {SUN_ALTITUDE} degree side light from the {direction}   /   1 tile = 1 m",
          .049, -2.10, 1.82, ink)
    for i, band in enumerate(layout["bands"]):
        build_row(band, i, atlas, sculpt_surface, ink)
    write_render(scene, output / f"trim_{style}_bands.jpg", 1120, 1200)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=LIBRARY / "previews")
    parser.add_argument("--samples", type=int, default=14)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--light-from-right", action="store_true")
    parser.add_argument("styles", choices=TITLES, nargs="+")
    options = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    options.output.mkdir(parents=True, exist_ok=True)
    for style in options.styles:
        render(style, options.output, options.samples, options.threads, options.light_from_right)


if __name__ == "__main__":
    main()
