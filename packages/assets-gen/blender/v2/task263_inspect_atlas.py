"""Render building inspection cards from the actual single-primitive desktop atlases."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
import imbuf
import numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1] / "vat")]

from gen_portraits import to_imbuf
from inspect_asset import GAME_DIRECTION, TILE, View, draw_card, pbr_studio, read_geometry, team_paint, wall_reference
from inspect_v2 import palette
from review_building_atlas import tint
from review_single_mesh import cull_preview_backfaces
from single_mesh import Glb


def count_faces(source):
    glb = Glb(source)
    document = glb.document
    primitive, = [p for mesh in document["meshes"] for p in mesh["primitives"]]
    material, = document["materials"]
    if material["name"] != "MAT_BUILDING_ATLAS" or primitive["material"] != 0:
        raise ValueError(f"{source}: expected one atlas material")
    colors = glb.source_accessors[primitive["attributes"]["COLOR_0"]]
    if (colors["type"], colors["componentType"], colors["normalized"]) != ("VEC4", 5121, True):
        raise ValueError(f"{source}: expected normalized RGBA8 vertex mask")
    rgba = np.frombuffer(glb.view(colors["bufferView"]), dtype=np.uint8,
                         count=4 * colors["count"], offset=colors.get("byteOffset", 0)).reshape(-1, 4)
    indices = glb.array(primitive["indices"]).reshape(-1, 3)
    masks = rgba[indices, 0]
    if not np.all(np.isin(masks, (0, 255))) or not np.all(masks == masks[:, :1]):
        raise ValueError(f"{source}: triangle crosses team mask")
    front = primitive["extras"]["empireFrontTriangles"]
    if front != document["asset"]["extras"]["empireBuildingAtlas"]["frontTriangles"]:
        raise ValueError(f"{source}: source triangle counts disagree")
    if not 0 < front <= len(indices):
        raise ValueError(f"{source}: invalid front triangle range")
    return front, len(indices), int(np.count_nonzero(masks[:front, 0])), hashlib.sha256(glb.raw).hexdigest()


def crop_view(strip, index, axes, center, scale, feet):
    tile = strip[:, index * TILE:(index + 1) * TILE]
    ys, xs = np.where(tile[:, :, 3] > 32)
    if not xs.size:
        raise ValueError("Empty atlas view")
    x, y = max(0, xs.min() - 2), max(0, ys.min() - 2)
    crop = tile[y:ys.max() + 3, x:xs.max() + 3].copy()
    projected = (feet @ np.asarray(axes).T - center)[:, :2]
    pixels = TILE / 2 + projected * np.array((scale, -scale)) * TILE
    return View(crop, (pixels - (x, y)) / crop.shape[1::-1], TILE * scale)


def render_views(points, pieces, colors, scratch):
    front = GAME_DIRECTION
    directions = (front, Vector((-front.x, -front.y, front.z)), Vector((1, 0, 0)), front, front)
    panels = []
    for direction in directions:
        axes = (-direction).to_track_quat("-Z", "Y").to_matrix().transposed()
        projected = points @ np.asarray(axes).T
        lo, hi = projected.min(axis=0), projected.max(axis=0)
        panels.append((axes, (lo + hi) / 2, max((hi - lo)[:2])))
    scale = .95 / max(span for _, _, span in panels)
    scene = bpy.data.scenes.new("Desktop building atlas inspection")
    bpy.context.window.scene = scene
    original, = {mat for mesh, _, _ in pieces for mat in mesh.materials}
    paints = []
    for color in ("#ffffff", *colors):
        paint = team_paint("Seat " + color, color)
        rgb = tuple(paint.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value)
        painted = original.copy()
        tint(painted, rgb, True)
        paints.append(painted)
    for i, ((axes, center, _), direction, paint) in enumerate(zip(
            panels, directions, [paints[0]] * 3 + paints[1:], strict=True)):
        transform = (Matrix.Translation((i + .5, 0, 0)) @ Matrix.Scale(scale, 4)
                     @ Matrix.Translation(-Vector(center)) @ axes.to_4x4())
        for model, world, _ in pieces:
            mesh = model.copy()
            cull_preview_backfaces(mesh, world.to_3x3().inverted() @ direction)
            mesh.materials[0] = paint
            obj = bpy.data.objects.new("Atlas inspection view", mesh)
            scene.collection.objects.link(obj)
            obj.matrix_world = transform @ world
    wall = wall_reference(scene, len(panels), panels[0][0])
    pbr_studio(scene)
    camera = bpy.data.objects.new("Inspection camera", bpy.data.cameras.new("Inspection camera"))
    scene.collection.objects.link(camera)
    width = len(panels) + 1
    camera.location = (width / 2, 0, 10)
    camera.data.type, camera.data.ortho_scale = "ORTHO", width
    scene.camera = camera
    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.max_bounces = 8, 3
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True
    scene.render.resolution_x, scene.render.resolution_y = TILE * width, TILE
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.filepath = str(scratch)
    bpy.ops.render.render(write_still=True, scene=scene.name)
    buf = imbuf.load(str(scratch))
    try:
        with buf.with_buffer() as view:
            strip = np.asarray(view)[::-1].copy()
    finally:
        buf.free()
    low = points[points[:, 2] <= points[:, 2].min() + .025 * np.ptp(points[:, 2])].copy()
    _, selected = np.unique(np.round(low[:, :2] * scale / .07), axis=0, return_index=True)
    feet = low[selected]
    feet[:, 2] = points[:, 2].min()
    views = [crop_view(strip, i, axes, center, scale, feet) for i, (axes, center, _) in enumerate(panels)]
    wall_axes, wall_center, wall_scale, _, wall_feet = wall
    # The two camera projections are identical. Require the red and blue channels
    # to move in opposite directions on the visible model, beyond denoising noise.
    blue = strip[:, 3 * TILE:4 * TILE].astype(np.int16)
    red = strip[:, 4 * TILE:5 * TILE].astype(np.int16)
    changed = ((blue[:, :, 3] > 224) & (red[:, :, 3] > 224) &
               (red[:, :, 0] - blue[:, :, 0] > 16) & (blue[:, :, 2] - red[:, :, 2] > 16))
    return views, crop_view(strip, len(views), wall_axes, wall_center, wall_scale, wall_feet), int(changed.sum())


def inspect(entry, source, output, colors):
    front, triangles, team, digest = count_faces(source)
    limit = 25000 if entry["logicalKey"] in ("castle", "wonder") or entry["logicalKey"].startswith("landmark_") else 8000
    if entry["archStyle"] in ("east_asia", "desert_oasis"):
        limit = 6000
    entry = dict(entry, hardLimit=limit, targetMax=limit)
    points, meshes, info = read_geometry(source, entry)
    if info["triangles"] != triangles:
        raise ValueError(f"{source}: Blender imported {info['triangles']} of {triangles} triangles")
    dims = info["dimensions"]
    info["checks"].update(teamMaterial=team > 0, footprint=all(
        abs(observed - expected) <= .001 for observed, expected in zip((dims[0], dims[2]), entry["footprintTiles"])
    ), grounded=abs(info["groundCenter"][1]) <= .001,
        centered=max(abs(info["groundCenter"][i]) for i in (0, 2)) <= .001)
    info.update(teamTriangles=team, frontTriangles=front, atlasSha256=digest)
    with TemporaryDirectory(dir=output, prefix=".inspect-atlas-") as tmp:
        views, wall, changed = render_views(points, meshes, colors, Path(tmp) / "strip.png")
    info["teamColorPixels"] = changed
    info["checks"]["visibleTeamColor"] = changed > 0
    info["ok"] = all(info["checks"].values())
    draw_card(output / f"inspect_{source.stem}.png", views, wall, entry, info)
    # Retain the transparent game-view crop for the civilization's 24 px silhouette sheet.
    buf = to_imbuf(views[0].pixels)
    try:
        imbuf.write(buf, filepath=str(output / f"{source.stem}_front.png"))
    finally:
        buf.free()
    return info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, default=HERE / "authoring/building-atlases")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("ids", nargs="+")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(parents=True, exist_ok=True)
    entries = {row["id"]: row for row in json.loads((args.models / "manifest.json").read_text(encoding="utf8"))}
    colors = palette()[:2]
    for identity in args.ids:
        info = inspect(entries[identity], args.models / (identity + ".glb"), args.output, colors)
        (args.output / (identity + ".json")).write_text(json.dumps(info, indent=2, allow_nan=False), encoding="utf8")
        if not info["ok"]:
            raise ValueError(f"{identity}: {info['checks']}")
        print(f"PASS {identity}: {info['triangles']} drawn triangles, {info['teamTriangles']} masked fronts", flush=True)


if __name__ == "__main__":
    main()
