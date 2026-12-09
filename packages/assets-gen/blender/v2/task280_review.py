"""Blender 5.3 | photograph updated GLBs against the fixed TASK-274 archive.

blender -b --python-exit-code 1 -P task280_review.py -- B01 [B02 …]
Use --only <ids> for a targeted change or --street for the matched districts.
Set TASK280_BUILDING_PASS=rework for the comparison with b7c675cb and its locked street camera.
"""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bpy
import numpy as np
from mathutils import Matrix, Vector

import task271_review_studio as studio
from task263_inspect_atlas import count_faces
from task269_review_inspect import area24, load_image
from task271_review_streets import surface, textured
from task274_batch_review import CELL, image_at, image_set
from task280_review_data import BASE, HEAT, OUT, REWORK, ROOT, WORK, archived, current, dump, roster, sha, signed

TAGS = ("old-blue", "new-blue", "new-red", "old-red")
GROUND = ((-5.25, -4), (5.25, -4), (5.25, 4.4), (-5.25, 4.4))
# World coordinates and orientation apply to both districts without scaling any model.
STREET = (("barracks", -2.7, -1.35, 0), ("blacksmith", 1.15, -1.48, 0),
          ("arsenal", -2.25, 2.05, 0), ("castle", 2.23, 2.05, 0))


def count_colours(blue, red):
    b, r = blue.astype(np.int16), red.astype(np.int16)
    solid = (b[:, :, 3] >= 192) & (r[:, :, 3] >= 192)
    dyed = solid & (r[:, :, 0] - b[:, :, 0] >= 10) & (b[:, :, 2] - r[:, :, 2] >= 10)
    return [int(dyed.sum()), int(solid.sum())]


def mask_of_mouth(shape, frame, target):
    """Render only the actual UV0 emission mask, with occluders left in place."""
    scene = bpy.data.scenes.new("Furnace mouth visibility")
    for mesh, world in shape.parts:
        copy = mesh.copy()
        for index, original in enumerate(mesh.materials):
            images = [n.image for n in original.node_tree.nodes if n.type == "TEX_IMAGE"
                      and n.image and n.image.name.startswith("Building emission mask")]
            if len(images) != 1:
                raise ValueError("Expected one atlas emission mask in the hot furnace")
            mat = bpy.data.materials.new("Measurement · UV emission mask")
            tree = mat.node_tree
            texture = tree.nodes.new("ShaderNodeTexImage")
            texture.image = images[0]
            output = tree.nodes.get("Material Output")
            unlit = tree.nodes.new("ShaderNodeEmission")
            tree.links.new(texture.outputs["Color"], unlit.inputs["Color"])
            tree.links.new(unlit.outputs[0], output.inputs["Surface"])
            copy.materials[index] = mat
        obj = bpy.data.objects.new("Framed emissive region", copy)
        scene.collection.objects.link(obj)
        obj.matrix_world = world
    studio.shoot(scene, target, frame, CELL, CELL, studio.GAME_DIRECTION)
    raw = load_image(target)
    bpy.data.scenes.remove(scene)
    binary = ((raw[:, :, 3] >= 128) & (raw[:, :, 0] >= 104)).astype(float)
    edges = np.linspace(0, CELL, 25)
    pixels = np.arange(CELL)
    kernel = np.maximum(0, np.minimum(edges[1:, None], pixels + 1) - np.maximum(edges[:-1, None], pixels))
    kernel /= CELL / 24
    return kernel @ binary @ kernel.T


def furnace_pixel(shape, frame, native, path):
    coverage = mask_of_mouth(shape, frame, path)
    # Fixed 274 mouth bounds, inclusive. Grey door masonry is not an emissive surface.
    roi = [7, 11, 10, 13]
    if REWORK:
        # A taller stack can move the hearth in a refitted portrait. Its charcoal
        # bed is the only emissive geometry; derive the full visible aperture.
        ys, xs = np.nonzero(coverage >= .10)
        if not len(xs):
            raise ValueError("No visible furnace-mouth emission in the native frame")
        roi = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
    positions = [(x, y) for y in range(roi[1], roi[3] + 1) for x in range(roi[0], roi[2] + 1)
                 if coverage[y, x] >= .10]
    if not positions:
        raise ValueError("No visible UV emission inside the furnace-mouth ROI")
    def luma(xy):
        x, y = xy
        channels = [studio.linear(c / 255) for c in native[y, x, :3]]
        return sum(w * c for w, c in zip((.2126, .7152, .0722), channels, strict=True))
    x, y = max(positions, key=luma)
    rgb = [int(c) for c in native[y, x, :3]]
    if rgb[1] == 0:
        raise ValueError("Undefined R/G ratio")
    return dict(roi=roi, xy=[x, y], rgb=rgb, ratio=rgb[0] / rgb[1],
                maskPixels=[[xx, yy, round(float(coverage[yy, xx]), 4)] for xx, yy in positions],
                maxRedXY=list(max(positions, key=lambda xy: int(native[xy[1], xy[0], 0]))))


def photograph(group, model, name, scratch):
    src, prior = current(model), archived(model)
    source_sha, before_sha = sha(src), sha(prior)
    if source_sha == before_sha:
        raise ValueError(f"{model}: source still identical to {BASE}; not photographing as a revision")
    out = WORK / group / model
    out.mkdir(exist_ok=True, parents=True)
    receipt = out / "measurement.json"
    if receipt.is_file():
        seen = json.loads(receipt.read_text(encoding="utf-8"))
        if (seen["sha256"], seen["oldSha256"]) == (source_sha, before_sha) and all(
                (out / n).is_file() and sha(out / n) == h for n, h in seen["raw"].items()):
            return seen
    bpy.ops.wm.read_factory_settings(use_empty=True)
    candidate = scratch / (model + ".glb")
    shutil.copyfile(src, candidate)
    if sha(candidate) != source_sha:
        raise ValueError(f"Changed while reading {src}; retry the single row")
    old, new = studio.static(prior), studio.static(candidate)
    scene = bpy.data.scenes.new("TASK-280 paired source portraits")
    tiles = image_set(scene, [[(old, "blue"), (new, "blue"), (new, "red"), (old, "red")]],
                      studio.GAME_DIRECTION, out / "row.png")
    units = [image_at(tiles, 0, col) for col in range(4)]
    if REWORK:
        # The low-resolution client-size plate uses the same four placements
        # and orthographic camera as the main portrait, not a resized thumbnail.
        scene.render.resolution_x, scene.render.resolution_y = 96, 24
        scene.render.filepath = str((out / "native-row.png").resolve())
        bpy.ops.render.render(write_still=True, scene=scene.name)
        row24 = load_image(out / "native-row.png")
        native = [row24[:, 24*i:24*(i+1)].copy() for i in range(4)]
    else:
        native = [area24(tile) for tile in units]
    images = {}
    for key, tile, small in zip(TAGS, units, native, strict=True):
        solid = tile[:, :, 3] >= 192
        if not solid.any() or solid[[0, -1], :].any() or solid[:, [0, -1]].any():
            raise ValueError(f"{model} {key}: clipped or empty photo")
        for suffix, rgba in (("", tile), ("-24", small)):
            file = out / (key + suffix + ".png")
            studio.studio.write_board(rgba, [], file)
            images[file.name] = sha(file)
    counts, old_counts = count_colours(units[1], units[2]), count_colours(units[0], units[3])
    item = dict(id=model, name=name, source=src.relative_to(ROOT).as_posix(), sha256=source_sha,
                oldSha256=before_sha, counts=counts, pct=counts[0] * 100 / counts[1],
                oldCounts=old_counts, oldPct=old_counts[0] * 100 / old_counts[1], triangles=count_faces(candidate)[1],
                raw=images)
    if model == HEAT:
        frame = studio.view_frame([old.points, new.points], studio.GAME_DIRECTION, 1, 1, .81)
        peak = furnace_pixel(new, frame, native[1], out / "new-emitter-mask.png")
        peak["old"] = furnace_pixel(old, frame, native[0], out / "old-emitter-mask.png")
        item["furnace24"] = peak
    if sha(src) != source_sha:
        raise ValueError(f"Changed during photography: {src}")
    dump(receipt, item)
    print("MEASURED", model, counts, round(item["pct"], 4), item.get("furnace24", ""), flush=True)
    return item


def streets():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    frames = []
    scenes = []
    entries = {}
    for style in ("ironforge_guild", "west_europe"):
        scene = bpy.data.scenes.new("Common district · " + style)
        scenes.append((style, scene))
        material = textured("Shared neutral street", (.30, .28, .25), (.47, .44, .38), 3)
        surface(scene, GROUND, -.019, material, "Identical ground")
        entries[style] = []
        for role, x, y, angle in STREET:
            model = f"v2_{role}_{style}"
            path = archived(model) if style == "west_europe" else current(model)
            signature = sha(path)
            if style == "ironforge_guild" and signature == sha(archived(model)):
                raise ValueError(f"Street includes an unrevised model: {model}")
            shape = studio.static(path)
            transform = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(angle), 4, "Z")
            studio.attach(scene, shape, "blue", transform)
            m = np.asarray(transform)
            frames.append(shape.points @ m[:3, :3].T + m[:3, 3])
            entries[style].append(dict(id=model, sha256=signature, xy=[x, y], yaw=angle))
    frames.append(np.array([[x, y, -.019] for x, y in GROUND]))
    if REWORK:
        # Even if a roof grows, the accepted street is the fixed camera, not a new auto-fit.
        accepted = signed(OUT / "task280-index.html")["street"]
        if list(studio.GAME_DIRECTION) != accepted["direction"] or accepted["size"] != [740, 535]:
            raise ValueError("The approved STREET camera has changed")
        frame = Vector(accepted["centre"]), accepted["span"]
    else:
        frame = studio.view_frame(frames, studio.GAME_DIRECTION, 740, 535, .95)
    photos = {}
    for style, scene in scenes:
        photo = WORK / (style + "-street.png")
        studio.shoot(scene, photo, frame, 740, 535, studio.GAME_DIRECTION)
        photos[style] = sha(photo)
    dump(WORK / "street.json", dict(entries=entries, photos=photos, centre=list(frame[0]), span=frame[1],
                                     direction=list(studio.GAME_DIRECTION), size=[740, 535]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("groups", nargs="*")
    parser.add_argument("--only", nargs="+", help="Full model ids to refresh")
    parser.add_argument("--street", action="store_true")
    parser.add_argument("--cpu", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if not args.groups and not args.street:
        parser.error("Select at least one batch or --street")
    if not args.cpu:
        os.environ["TASK271_REVIEW_GPU"] = "1"
    WORK.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=WORK) as tmp:
        for group in args.groups:
            records = roster(group)
            if args.only and not set(args.only) <= dict(records).keys():
                raise ValueError("Unknown model in selected batch")
            for model, name in records:
                if not args.only or model in args.only:
                    photograph(group, model, name, Path(tmp))
        if args.street:
            streets()


if __name__ == "__main__":
    main()
