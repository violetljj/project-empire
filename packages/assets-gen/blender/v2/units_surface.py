"""Bake pigments, weave, scuffs and metal response into packed character atlases."""

from functools import lru_cache
from math import ceil, radians, sqrt

import bmesh
import bpy
import numpy as np

from finish import attach_geometry_ao, bake_scene_geometry
from heraldry import TEAM_MATERIAL
from material_library import channels, gltf_occlusion, texture_coordinate
from pbr_craft import GUTTER, face_uv, resize_tile, smooth_field, swatch
from mesh import LIBRARY, UV_SURFACE, plain


PIGMENTS = {
    "oat": ("bca88a", "cloth"), "wool": ("82735b", "cloth"), "smoke": ("46433b", "quilt"),
    "fern": ("5d604c", "cloth"), "moss": ("7a7a5d", "cloth"), "cuff": ("b39a75", "cloth"),
    "belt": ("4b3430", "leather"), "hide": ("784e36", "leather"), "ash": ("98764e", "wood"),
    "oxide": ("945a42", "cloth"), "fitting": ("ab8a55", "bronze"), "steel": ("a59f93", "armour"),
    "mail": ("575750", "mail"), "lamella": ("6a5441", "lamellar"),
    "dapple": ("898481", "fur"), "bay": ("9a654a", "fur"), "muzzle": ("554a43", "fur"),
    "mane": ("332821", "hair"), "hooves": ("403932", "leather"),
    "tan": ("bb8e72", "skin"), "blush": ("a26f56", "skin"), "cheek": ("c29377", "skin"),
    "eye": ("c8b8a2", "skin"), "iris": ("544739", "skin"), "lip": ("946955", "skin"),
    "beard": ("695343", "hair"), "salt": ("938174", "hair"), "ebony": ("302725", "hair"),
    "ink": ("292725", "leather"),
}

SHARED = {"cloth": "cloth_wool", "quilt": "cloth_felt", "wood": "wood_planed", "armour": "metal_iron"}
STEPPE_DYES = {"oat": "a99880", "wool": "968060", "smoke": "514c3e", "fern": "666343",
               "oxide": "945439", "fitting": "96794b", "lamella": "73604b"}
WEST_DYES = {"wool": "82735f", "smoke": "454842", "fern": "555e4d", "steel": "a6a49d"}


def srgb_channel(value):
    return value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4


@lru_cache(maxsize=24)
def shared_maps(name, size):
    """Resample the approved TASK-237 material library at the miniature texel scale."""
    maps = []
    for kind in ("basecolor", "normal", "orm"):
        source = bpy.data.images.load(str(LIBRARY / "shared" / name / f"{kind}.png"))
        if kind != "basecolor":
            source.colorspace_settings.name = "Non-Color"
        w, h = source.size[:]
        data = np.empty((h, w, source.channels), dtype=np.float32)
        source.pixels.foreach_get(data.ravel())
        bpy.data.images.remove(source)
        maps.append(resize_tile(data[..., :3], size))
    return maps


@lru_cache(maxsize=64)
def texels(profile, size):
    source_name = SHARED.get(profile)
    if source_name is None:
        return swatch(profile, size)
    albedo, normal, orm = shared_maps(source_name, size)
    return albedo, normal, orm


def colored_texels(profile, code, size, *, team=False):
    albedo, normal, orm = texels(profile, size)
    rgb = np.array([srgb_channel(int(code[i:i + 2], 16) / 255) for i in (0, 2, 4)], dtype=np.float32)
    contrast = albedo @ np.array((.2126, .7152, .0722), dtype=np.float32)
    centered = contrast - np.median(contrast)
    scale = max(float(np.percentile(np.abs(centered), 85)), .035)
    # Keep low-frequency worn patches distinct from weave and dye variation.
    noise = np.clip(centered / scale, -2.1, 2.1)
    wear = smooth_field(smooth_field(noise, 3), 9)
    roughness = orm.copy()
    strength = .075 if team else .115
    luma = np.clip(.97 + strength * noise + .061 * wear, .66, 1.16)
    if profile in ("armour", "bronze", "lamellar", "mail"):
        exposed = np.clip(.49 + .31 * noise - .12 * wear, 0, 1)
        luma = np.clip(.82 + .33 * exposed + .07 * wear, .69, 1.19)
        roughness[..., 1] = .61 - .21 * exposed
    elif profile in ("cloth", "quilt", "leather", "fur", "hair"):
        roughness[..., 1] = np.clip(.87 + .048 * wear + .036 * noise, .71, .97)
    albedo = np.clip(rgb * luma[..., None], 0, 1)
    return albedo, normal, roughness


def atlas_texture(name, data, *, color=False):
    h, w = data.shape[:2]
    image = bpy.data.images.new(name, width=w, height=h, alpha=False, is_data=not color)
    image.colorspace_settings.name = "sRGB" if color else "Non-Color"
    image.pixels.foreach_set(data.ravel())
    image.file_format = "PNG"
    image.pack()
    return image


def atlas_surface(name, sheets, *, metal):
    base = plain(name, (1, 1, 1), .82, 1 if metal else 0)
    tree = base.node_tree
    shader = tree.nodes.get("Principled BSDF")
    uv = texture_coordinate(tree, uv_name=UV_SURFACE)
    maps = []
    for index, (label, sheet) in enumerate(zip(("albedo", "normal", "orm"), sheets, strict=True)):
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.image = atlas_texture(f"{name}_{label}", sheet, color=index == 0)
        tree.links.new(uv, tex.inputs["Vector"])
        maps.append(tex.outputs["Color"])
    tree.links.new(maps[0], shader.inputs["Base Color"])
    normal = tree.nodes.new("ShaderNodeNormalMap")
    normal.uv_map = UV_SURFACE
    tree.links.new(maps[1], normal.inputs["Color"])
    tree.links.new(normal.outputs["Normal"], shader.inputs["Normal"])
    ao, roughness, metallic = channels(tree, maps[2])
    tree.links.new(roughness, shader.inputs["Roughness"])
    if metal:
        tree.links.new(metallic, shader.inputs["Metallic"])
    gltf_occlusion(tree, ao)
    return base


def pad(swatch_rgb):
    return np.pad(swatch_rgb, ((GUTTER, GUTTER), (GUTTER, GUTTER), (0, 0)), mode="edge")


def face_coordinates(obj, projections):
    mesh = obj.data
    uv = mesh.uv_layers.new(name=UV_SURFACE)
    for face, (kind, offset, extent) in zip(mesh.polygons, projections, strict=True):
        points = [mesh.vertices[i].co for i in face.vertices]
        coords = offset + extent * face_uv(face, points, kind)
        for loop, pair in zip(face.loop_indices, coords, strict=True):
            uv.data[loop].uv = pair


def apply_body_atlas(obj, tags, scratch, identity, style, *, pigments=PIGMENTS):
    """One body draw primitive, with a separate mesh-space AO and curvature bake."""
    labels = sorted(set(tags))
    columns = ceil(sqrt(len(labels)))
    cell = 112
    size = columns * cell
    inner = cell - 2 * GUTTER
    sheets = [np.ones((size, size, 4), dtype=np.float32) for _ in range(3)]
    coords = {}
    dyes = {"west_europe": WEST_DYES, "steppe_nomad": STEPPE_DYES}.get(style, {})
    for i, tag in enumerate(labels):
        code, profile = pigments[tag]
        code = dyes.get(tag, code)
        x, y = i % columns * cell, i // columns * cell
        coords[tag] = profile, (np.array((x, y)) + GUTTER + .5) / size, (inner - 1) / size
        for sheet, tile in zip(sheets, colored_texels(profile, code, inner), strict=True):
            sheet[y:y + cell, x:x + cell, :3] = pad(tile)
    obj.data.materials.append(atlas_surface(f"{identity}_equipment", sheets, metal=True))
    face_coordinates(obj, [coords[tag] for tag in tags])
    finish_faces(obj)
    target = scratch / f"{identity}_ao_curvature.png"
    bake_scene_geometry(obj, target)
    attach_geometry_ao(obj, target)


def team_surface():
    inner = 128 - 2 * GUTTER
    sheets = [np.ones((128, 128, 4), dtype=np.float32) for _ in range(3)]
    for sheet, tile in zip(sheets, colored_texels("cloth", "dedede", inner, team=True), strict=True):
        sheet[:, :, :3] = pad(tile)
    return atlas_surface(TEAM_MATERIAL, sheets, metal=False)


def apply_team_uv(obj, material):
    offset = (GUTTER + .5) / 128
    obj.data.materials.append(material)
    face_coordinates(obj, [("cloth", offset, 1 - 2 * offset)] * len(obj.data.polygons))
    finish_faces(obj)


def finish_faces(obj):
    data = obj.data
    for polygon in data.polygons:
        polygon.use_smooth = True
    data.set_sharp_from_angle(angle=radians(57))
    if any(p.loop_total > 4 for p in data.polygons):
        editing = bmesh.new()
        editing.from_mesh(data)
        bmesh.ops.triangulate(editing, faces=[f for f in editing.faces if len(f.verts) > 4])
        editing.to_mesh(data)
        editing.free()
