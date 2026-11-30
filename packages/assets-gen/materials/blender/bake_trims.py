"""Bake the sculpted bands into tangent normal, occlusion, height and surface masks."""

import argparse
import json
import sys
from pathlib import Path

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from trim_geometry import SCULPTS, make_band
from trim_civ_recipes import CIV_BANDS

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT = 2048, 224
ROW, GUTTER = 256, 16
MATERIALS = (
    ("Substrate", (0.37, 0.28, 0.19), 0.0, 0.0),
    ("Cord and fibre", (0.58, 0.44, 0.26), 1.0, 0.0),
    ("Forged iron", (0.17, 0.15, 0.13), 0.0, 1.0),
)


def neutral_stage(threads):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 1
    scene.cycles.device = "CPU"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    scene.render.bake.use_clear = True
    return scene


def sculpt_material(label, color, fibre, metal, height, master=False):
    surface = bpy.data.materials.new(label)
    surface.use_nodes = True
    tree = surface.node_tree
    if master:
        shader = tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = (*color, 1)
        shader.inputs["Metallic"].default_value = metal * .84
        shader.inputs["Roughness"].default_value = .83 - metal*.26
        return surface
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    emission = tree.nodes.new("ShaderNodeEmission")
    emission.name = "Bake output"
    tree.links.new(emission.outputs[0], out.inputs["Surface"])

    geom = tree.nodes.new("ShaderNodeNewGeometry")
    xyz = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(geom.outputs["Position"], xyz.inputs[0])
    normalized = tree.nodes.new("ShaderNodeMath")
    normalized.operation = "DIVIDE"
    normalized.use_clamp = True
    tree.links.new(xyz.outputs["Z"], normalized.inputs[0])
    normalized.inputs[1].default_value = height
    data = tree.nodes.new("ShaderNodeCombineColor")
    data.name = "Height and part masks"
    data.mode = "RGB"
    tree.links.new(normalized.outputs[0], data.inputs["Red"])
    data.inputs["Green"].default_value = fibre
    data.inputs["Blue"].default_value = metal

    ao = tree.nodes.new("ShaderNodeAmbientOcclusion")
    ao.name = "Geometry AO"
    ao.samples = 28
    ao.inputs["Distance"].default_value = .105
    return surface


def active_plane(width, height, max_height, sculpt):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, max_height + .018))
    low = bpy.context.object
    low.name = "Bake receiver"
    for v in low.data.vertices:
        v.co.x *= width
        v.co.y *= height
    target = bpy.data.materials.new("Bake receiver")
    target.use_nodes = True
    low.data.materials.append(target)
    target_node = target.node_tree.nodes.new("ShaderNodeTexImage")
    target.node_tree.nodes.active = target_node
    for obj in sculpt:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = low
    return target_node


def select_pass(materials, source):
    for mat in materials:
        tree = mat.node_tree
        node = tree.nodes[source]
        tree.links.new(node.outputs[0], tree.nodes["Bake output"].inputs[0])


def bake_image(target, name, output, bake_type, depth, image_height=HEIGHT):
    image = bpy.data.images.new(name, width=WIDTH, height=image_height, alpha=False)
    image.colorspace_settings.name = "Non-Color"
    target.image = image
    result = bpy.ops.object.bake(type=bake_type, use_selected_to_active=True,
                                 max_ray_distance=depth+.065, normal_space="TANGENT", margin=0)
    if result != {"FINISHED"}:
        raise RuntimeError(f"{name}: unexpected bake status {result}")
    image.filepath_raw = str(output / f"{name}.png")
    image.file_format = "PNG"
    image.save()
    target.image = None
    bpy.data.images.remove(image)


def load_bands(ids):
    definitions = {}
    for style, heights in SCULPTS.items():
        layout = json.loads((ROOT / "trims" / style / "layout.json").read_text(encoding="utf-8"))
        for band in layout["bands"]:
            name = band["id"]
            if name in heights:
                definitions[name] = (style, band["repeat_u_tiles"], band["height_tiles"], heights[name])
    return {name: definitions[name] for name in ids} if ids else definitions


def bake_band(name, spec, output, threads):
    _, width, height, depth = spec
    neutral_stage(threads)
    materials = [sculpt_material(*preset, depth) for preset in MATERIALS]
    make_band(name, width, height, materials)
    sculpt = merge_sculpt(set(bpy.context.collection.objects))
    receiver = active_plane(width, height, depth, sculpt)
    select_pass(materials, "Height and part masks")
    bake_image(receiver, name+".normal", output, "NORMAL", depth)
    bake_image(receiver, name+".surface", output, "EMIT", depth)
    select_pass(materials, "Geometry AO")
    bake_image(receiver, name+".ao", output, "EMIT", depth)
    print(f"BAKED {name}", flush=True)


def atlas_receiver(bands, sculpt, depth):
    vertices, faces = [], []
    for index, band in enumerate(bands):
        y = index * .61
        face_start = len(vertices)
        vertices.extend((x * band.width, y + v * band.height, depth + .018)
                        for x, v in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)))
        faces.append(tuple(range(face_start, face_start + 4)))
    mesh = bpy.data.meshes.new("Layered atlas bake receiver")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.collection.objects.link(obj)
    uv = mesh.uv_layers.new(name="Atlas")
    for index, poly in enumerate(mesh.polygons):
        upper = 1 - (index * ROW + GUTTER) / WIDTH
        lower = 1 - ((index + 1) * ROW - GUTTER) / WIDTH
        for loop, coord in zip(poly.loop_indices, ((0, lower), (1, lower), (1, upper), (0, upper)), strict=True):
            uv.data[loop].uv = coord

    receiver = bpy.data.materials.new("Layered atlas bake receiver")
    receiver.use_nodes = True
    target = receiver.node_tree.nodes.new("ShaderNodeTexImage")
    receiver.node_tree.nodes.active = target
    mesh.materials.append(receiver)
    for master in sculpt:
        master.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    return target


def merge_sculpt(sculpt):
    # Cycles projects against each selected object. Evaluate bevels before joining the atlas master.
    bpy.ops.object.select_all(action="DESELECT")
    for obj in sculpt:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = min(sculpt, key=lambda obj: obj.name)
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.join()
    master = bpy.context.view_layer.objects.active
    master.name = "Evaluated trim atlas master"
    return (master,)


def bake_atlas(style, bands, output, threads):
    neutral_stage(threads)
    materials, sculpt = [], set()
    for index, band in enumerate(bands):
        surfaces = [sculpt_material(*preset, band.depth) for preset in MATERIALS]
        make_band(band.id, band.width, band.height, surfaces)
        after = set(bpy.context.collection.objects)
        for obj in after - sculpt:
            obj.location.y += index * .61
        sculpt = after
        materials.extend(surfaces)
    depth = max(band.depth for band in bands)
    print(f"Building {style} projection mesh from {len(sculpt)} parts", flush=True)
    sculpt = merge_sculpt(sculpt)
    receiver = atlas_receiver(bands, sculpt, depth)
    select_pass(materials, "Height and part masks")
    print(f"Projecting {style} normals and masks", flush=True)
    bake_image(receiver, style+".normal", output, "NORMAL", depth, WIDTH)
    bake_image(receiver, style+".surface", output, "EMIT", depth, WIDTH)
    select_pass(materials, "Geometry AO")
    print(f"Baking {style} AO", flush=True)
    bake_image(receiver, style+".ao", output, "EMIT", depth, WIDTH)
    print(f"BAKED {style} ({len(bands)} bands)", flush=True)


def save_masters(definitions, filename, threads):
    scene = neutral_stage(threads)
    y = 0.0
    for name, (style, width, height, depth) in definitions.items():
        collection = bpy.data.collections.new(f"{style} / {name}")
        scene.collection.children.link(collection)
        materials = [sculpt_material(*preset, depth, master=True) for preset in MATERIALS]
        previous = set(scene.objects)
        make_band(name, width, height, materials, copies=0)
        for obj in set(scene.objects) - previous:
            for owner in tuple(obj.users_collection):
                owner.objects.unlink(obj)
            collection.objects.link(obj)
            obj.location.y += y
        y -= height + 0.10
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(filename), compress=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "trims" / "bakes")
    parser.add_argument("--masters", type=Path)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--expansion", nargs="+", choices=CIV_BANDS)
    parser.add_argument("ids", nargs="*")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    args.output.mkdir(parents=True, exist_ok=True)
    if args.expansion:
        if args.ids:
            parser.error("Specify either expansion styles or a list of individual reviewed bands")
        bands = {}
        for style in args.expansion:
            recipes = CIV_BANDS[style]
            bake_atlas(style, recipes, args.output, args.threads)
            bands.update((band.id, (style, band.width, band.height, band.depth)) for band in recipes)
    else:
        bands = load_bands(args.ids)
        for name, size in bands.items():
            bake_band(name, size, args.output, args.threads)
    if args.masters:
        save_masters(bands, args.masters, args.threads)


if __name__ == "__main__":
    main()
