"""Blender 5.x shaders for the shared Project Empire materials and trim sheets."""

import json
from functools import lru_cache
from pathlib import Path

import bpy

LIBRARY = Path(__file__).resolve().parents[1]


@lru_cache(maxsize=1)
def catalogue():
    entries = json.loads((LIBRARY / "catalogue.json").read_text(encoding="utf-8"))["materials"]
    return {entry["id"]: entry for entry in entries}


def texture_coordinate(tree, scale=None, uv_name=None):
    if uv_name:
        coordinate = tree.nodes.new("ShaderNodeUVMap")
        coordinate.uv_map = uv_name
        uv = coordinate.outputs["UV"]
    else:
        uv = tree.nodes.new("ShaderNodeTexCoord").outputs["UV"]
    if scale is None:
        return uv
    mapping = tree.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.0 / scale[0], 1.0 / scale[1], 1.0)
    tree.links.new(uv, mapping.inputs["Vector"])
    return mapping.outputs["Vector"]


def image_node(tree, filename, uv, colorspace, label):
    node = tree.nodes.new("ShaderNodeTexImage")
    node.label = label
    node.image = bpy.data.images.load(str(Path(filename).resolve()), check_existing=True)
    node.image.colorspace_settings.name = colorspace
    tree.links.new(uv, node.inputs["Vector"])
    return node.outputs["Color"]


def channels(tree, color):
    node = tree.nodes.new("ShaderNodeSeparateColor")
    node.mode = "RGB"
    tree.links.new(color, node.inputs["Color"])
    return node.outputs["Red"], node.outputs["Green"], node.outputs["Blue"]


def set_input(tree, socket, value):
    if isinstance(value, bpy.types.NodeSocket):
        tree.links.new(value, socket)
    else:
        socket.default_value = value


def math_node(tree, operation, a, b, clamp=False):
    node = tree.nodes.new("ShaderNodeMath")
    node.operation = operation
    node.use_clamp = clamp
    set_input(tree, node.inputs[0], a)
    set_input(tree, node.inputs[1], b)
    return node.outputs[0]


def mix_color(tree, factor, first, second, mode="MIX"):
    node = tree.nodes.new("ShaderNodeMixRGB")
    node.blend_type = mode
    set_input(tree, node.inputs[0], factor)
    set_input(tree, node.inputs[1], first)
    set_input(tree, node.inputs[2], second)
    return node.outputs["Color"]


def gltf_occlusion(tree, ao):
    group = bpy.data.node_groups.get("glTF Material Output")
    if group is None:
        group = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        group.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    node = tree.nodes.new("ShaderNodeGroup")
    node.node_tree = group
    tree.links.new(ao, node.inputs["Occlusion"])


def layered_wear(tree, color, rough, curvature, wear_attribute):
    wear, dirt, coverage = 0.0, 0.0, 1.0
    if wear_attribute:
        vertex = tree.nodes.new("ShaderNodeVertexColor")
        vertex.layer_name = wear_attribute
        wear, dirt, coverage = channels(tree, vertex.outputs["Color"])
    if curvature is not None:
        convex = math_node(tree, "SUBTRACT", curvature, 0.5, clamp=True)
        concave = math_node(tree, "SUBTRACT", 0.5, curvature, clamp=True)
        wear = math_node(tree, "MAXIMUM", wear, math_node(tree, "MULTIPLY", convex, 2.0))
        dirt = math_node(tree, "MAXIMUM", dirt, math_node(tree, "MULTIPLY", concave, 0.84))
    color = mix_color(tree, wear, color, (1.22, 1.17, 1.10, 1.0), "MULTIPLY")
    color = mix_color(tree, dirt, color, (0.62, 0.50, 0.38, 1.0), "MULTIPLY")
    worn_rough = math_node(tree, "SUBTRACT", rough, math_node(tree, "MULTIPLY", wear, 0.14), clamp=True)
    rough = math_node(tree, "ADD", worn_rough, math_node(tree, "MULTIPLY", dirt, 0.12), clamp=True)
    return color, rough, coverage


def arrange_nodes(tree):
    depth = {}

    def trace(node, distance):
        if depth.get(node, -1) >= distance:
            return
        depth[node] = distance
        for socket in node.inputs:
            for link in socket.links:
                trace(link.from_node, distance + 1)

    for node in tree.nodes:
        if node.type in ("OUTPUT_MATERIAL", "GROUP"):
            trace(node, 0)
    rows = {}
    for node in tree.nodes:
        column = depth[node]
        row = rows.get(column, 0)
        node.location = (-260 * column, -300 * row)
        rows[column] = row + 1


def material(name, *, uv_name=None, wear_attribute=None, baked_ao=None, baked_curvature=None,
             bake_uv_name=None, overlay=None, preview=False):
    """Load a scan with UVs in tiles, or a trim with the atlas UVs in its layout.json.

    Optional mesh-specific AO and curvature are grayscale, with 0.5 neutral curvature.
    A vertex color attribute may supply R for edge wear, G for dirt and B for overlay coverage.
    Bake the layered color, roughness and AO before exporting a weathered glTF material.
    """
    entries = catalogue()
    if name in entries:
        scale = entries[name]["repeat_tiles"]
        folder = LIBRARY / "shared" / name
    else:
        folder = LIBRARY / "trims" / name
        if Path(name).name != name or not (folder / "layout.json").is_file():
            raise KeyError(f"Unknown Project Empire material {name!r}")
        scale = None

    if overlay and (overlay not in entries or not overlay.startswith("overlay_")):
        raise KeyError(f"Unknown Project Empire overlay {overlay!r}")
    mat_name = f"Empire PBR/{name}"
    basic = not any((uv_name, wear_attribute, baked_ao, baked_curvature, overlay, preview))
    if basic:
        existing = bpy.data.materials.get(mat_name)
        if existing is not None:
            return existing
    mat = bpy.data.materials.new(mat_name if basic else f"{mat_name} (lookdev)")
    mat.use_nodes = True
    if scale is not None:
        mat["repeat_tiles"] = scale
    if name.startswith("overlay_"):
        mat["coverage_map"] = str(folder / "mask.png")
    tree = mat.node_tree
    shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
    uv = texture_coordinate(tree, scale, uv_name)
    color = image_node(tree, folder / "basecolor.png", uv, "sRGB", "Base color")
    rgb_normal = image_node(tree, folder / "normal.png", uv, "Non-Color", "Tangent normal (+Y)")
    packed = image_node(tree, folder / "orm.png", uv, "Non-Color", "AO / Roughness / Metalness")
    ao, rough, metal = channels(tree, packed)
    source_rough = rough

    curvature = None
    if baked_ao or baked_curvature:
        bake_uv = texture_coordinate(tree, uv_name=bake_uv_name or uv_name)
        if baked_ao:
            mesh_ao = image_node(tree, baked_ao, bake_uv, "Non-Color", "Baked mesh AO")
            ao = math_node(tree, "MULTIPLY", ao, mesh_ao)
        if baked_curvature:
            curvature = image_node(tree, baked_curvature, bake_uv, "Non-Color", "Baked mesh curvature")
    coverage = 1.0
    if wear_attribute or curvature is not None:
        color, rough, coverage = layered_wear(tree, color, rough, curvature, wear_attribute)

    if overlay:
        layer = LIBRARY / "shared" / overlay
        layer_uv = texture_coordinate(tree, entries[overlay]["repeat_tiles"], uv_name)
        shape = image_node(tree, layer / "mask.png", layer_uv, "Non-Color", "Overlay coverage")
        alpha = math_node(tree, "MULTIPLY", shape, coverage)
        layer_color = image_node(tree, layer / "basecolor.png", layer_uv, "sRGB", "Overlay color")
        layer_normal = image_node(tree, layer / "normal.png", layer_uv, "Non-Color", "Overlay normal")
        layer_orm = image_node(tree, layer / "orm.png", layer_uv, "Non-Color", "Overlay ORM")
        combined_orm = mix_color(tree, alpha, packed, layer_orm)
        layer_ao, layer_rough, metal = channels(tree, combined_orm)
        ao = math_node(tree, "MINIMUM", layer_ao, ao)
        # Preserve the existing wear response while taking on the overlay roughness.
        rough_change = math_node(tree, "SUBTRACT", layer_rough, source_rough)
        rough = math_node(tree, "ADD", rough, rough_change, clamp=True)
        color = mix_color(tree, alpha, color, layer_color)
        rgb_normal = mix_color(tree, alpha, rgb_normal, layer_normal)

    gltf_occlusion(tree, ao)
    if preview:
        color = mix_color(tree, 0.28, color, ao, "MULTIPLY")
    normal = tree.nodes.new("ShaderNodeNormalMap")
    if uv_name:
        normal.uv_map = uv_name
    set_input(tree, normal.inputs["Color"], rgb_normal)
    for key, value in (("Base Color", color), ("Normal", normal.outputs["Normal"]),
                       ("Roughness", rough), ("Metallic", metal)):
        set_input(tree, shader.inputs[key], value)
    arrange_nodes(tree)
    return mat
