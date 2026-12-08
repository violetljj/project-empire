"""Photograph TASK-274 mechanism states from the deployed GLBs and baked VAT.

Blender -b -P task274_mechanism_review.py -- temple foundry captive streets
Then use desktop Python / Pillow to run task274_mechanism_review_pages.py
with --positions-sha, --speed and --max-slide from the gait measurement.
"""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1] / "vat")]

import bpy
import numpy as np
from mathutils import Matrix, Vector

import task271_review_studio as studio
from task269_review_inspect import area24, load_image, write_rgba
from task271_review_data import digest
from task271_review_streets import surface, textured
from single_mesh import Glb


ROOT = HERE.parents[3]
WORK = ROOT / "tmp/task-274/review-mechanisms"
CLIENT = ROOT / "crates/empire-client/assets"
MODELS = CLIENT / "models/v2"
SOURCE = HERE / "authoring/building-atlases"
PYRAMID = "v2_sun_pyramid_meso_sun_stage"
FOUNDRY = "v2_bellows_foundry_ironforge_guild"
CELL = 384


def glb(key):
    return MODELS / (key + ".glb")


def building(path):
    shape = studio.static(path)
    for mesh, _ in shape.parts:
        if not any(m.name.split(".")[0] == "MAT_BUILDING_ATLAS" for m in mesh.materials):
            continue
        if "Color.001" in mesh.color_attributes:
            continue
        # The shared studio consumes the authoring wear layer. Desktop conversion
        # folds its luminance into COLOR_0.g; recover exactly that channel in the
        # inspection mesh instead of losing every non-team surface to black.
        packed = mesh.color_attributes["Color"]
        colour = np.empty((len(packed.data), 4), dtype=np.float32)
        packed.data.foreach_get("color", colour.ravel())
        wear = mesh.color_attributes.new(name="Color.001", type="FLOAT_COLOR", domain=packed.domain)
        colour[:, :3] = colour[:, 1:2].copy()
        colour[:, 3] = 1
        wear.data.foreach_set("color", colour.ravel())
    return shape


def save_receipt(group, sources, **extra):
    files = {str(p.relative_to(ROOT).as_posix()): digest(p) for p in sources}
    receipt = {"sources": files, **extra}
    (WORK / (group + ".json")).write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


def gallery(name, rows, direction):
    """Fixed world origin and orthographic scale across every column AND row."""
    cols = len(rows[0])
    frame = studio.view_frame([shape.points for row in rows for shape, _ in row], direction, 1, 1, .87)
    axes = studio.axes(direction).transposed()
    right, up = (axes @ Vector(v) for v in ((1, 0, 0), (0, 1, 0)))
    scene = bpy.data.scenes.new(name)
    for r, row in enumerate(rows):
        for c, (shape, seat) in enumerate(row):
            shift = right * (c - (cols - 1) / 2) + up * ((len(rows) - 1) / 2 - r)
            transform = Matrix.Translation(shift) @ Matrix.Scale(1 / frame[1], 4) @ Matrix.Translation(-frame[0])
            studio.attach(scene, shape, seat, transform)
    path = WORK / (name + ".png")
    studio.shoot(scene, path, (Vector((0, 0, 0)), float(max(cols, len(rows)))), cols * CELL, len(rows) * CELL, direction)
    bpy.data.scenes.remove(scene)
    sheet = load_image(path)
    for r, row in enumerate(rows):
        for c in range(len(row)):
            tile = sheet[r*CELL:(r+1)*CELL, c*CELL:(c+1)*CELL]
            coverage = tile[..., 3] > 128
            if not coverage.any() or coverage[[0, -1]].any() or coverage[:, [0, -1]].any():
                raise ValueError(f"Off-frame or empty: {name} / {r}:{c}")
            write_rgba(WORK / f"{name}-{r}-{c}-24.png", area24(tile))


def temple():
    files = [glb(PYRAMID + str(i)) for i in range(1, 5)]
    shapes = [building(file) for file in files]
    gallery("temple", [[(s, seat) for s in shapes] for seat in ("blue", "red")], studio.GAME_DIRECTION)
    before = SOURCE / "v2_sun_pyramid_meso_sun.glb"
    gallery("previous-altar", [[(building(before), "blue"), (shapes[0], "blue")]], studio.GAME_DIRECTION)
    save_receipt("temple", files, previous={before.relative_to(ROOT).as_posix(): digest(before)})


def foundry():
    files = [glb(FOUNDRY), glb(FOUNDRY + "_cold")]
    shapes = [building(file) for file in files]
    gallery("foundry", [[(s, seat) for s in shapes] for seat in ("blue", "red")], studio.GAME_DIRECTION)
    for label, shape in zip(("hot", "cold"), shapes, strict=True):
        scene = bpy.data.scenes.new(label + " hearth detail")
        studio.attach(scene, shape, "red")
        frame = (Vector((-.399, -.17, .205)), .91)
        studio.shoot(scene, WORK / (label + "-mouth.png"), frame, 484, 296, (.61, -1.80, .90))
        bpy.data.scenes.remove(scene)
    save_receipt("foundry", files)


def captive():
    key = "v2_captive"
    vat = CLIENT / "vat" / key
    files = [glb(key), *(vat / name for name in ("vat.json", "positions.png", "normals.png"))]
    authored = HERE / "authoring/desktop" / files[0].name
    meta = json.loads(files[1].read_text(encoding="utf-8"))
    if digest(authored) != meta["sourceSha256"]:
        raise ValueError("The VAT was not baked from this authoring model")
    # Desktop conversion reserializes GLB buffers. Check the underlying vertex IDs,
    # triangle topology and primitive bindings before giving the authoring reader its
    # local receipt for those same vertices in the actually shipped mesh.
    source_glb, desktop_glb = Glb(authored), Glb(files[0])
    for part in meta["primitives"]:
        attrs = []
        for model in (source_glb, desktop_glb):
            primitive = model.document["meshes"][part["mesh"]]["primitives"][part["primitive"]]
            attrs.append((model.array(primitive["indices"]), model.array(primitive["attributes"]["POSITION"])))
        if not all(np.array_equal(a, b) for a, b in zip(*attrs, strict=True)):
            raise ValueError("Converted mesh no longer matches the VAT vertex ordering")
    with TemporaryDirectory(dir=WORK, prefix="vat-reader-") as tmp:
        root = Path(tmp)
        shutil.copy2(files[0], root / files[0].name)
        local = root / "vat" / key
        local.mkdir(parents=True)
        for png in files[2:]:
            shutil.copy2(png, local / png.name)
        (local / "vat.json").write_text(json.dumps(meta | {"sourceSha256": digest(files[0])}), encoding="utf-8")
        actor = studio.animated(root / files[0].name, root)
        idle = studio.pose(actor, "idle", 0)
        stop = actor.vat.clips["walk"]["frameCount"] - 1
        frames = [round(stop * p) for p in (0, .25, .50, .75)]
        gait = [studio.pose(actor, "walk", f) for f in frames]
        gallery("captive", [[(idle, seat), (gait[1], seat)] for seat in ("blue", "red")], studio.GAME_DIRECTION)
        gallery("steps", [[(shape, "blue") for shape in gait]], (1.65, -1.1, .50))
        save_receipt("captive", files, walkFrames=frames, fps=actor.meta["fps"])


def street(label, buildings, colours, direction):
    scene = bpy.data.scenes.new(label)
    points = []
    for path, xy in buildings:
        shape = building(path)
        shift = Vector((*xy, 0))
        studio.attach(scene, shape, "red", Matrix.Translation(shift))
        points.append(shape.points + np.asarray(shift))
    all_points = np.concatenate(points)
    x0, y0 = all_points[:, :2].min(0) - .5
    x1, y1 = all_points[:, :2].max(0) + .5
    soil = textured(label + " compacted ground", *colours, 4.2)
    surface(scene, [(x0,y0), (x1,y0), (x1,y1), (x0,y1)], -.026, soil, "Neighbourhood ground")
    frame = studio.view_frame(points, direction, 880, 500, .83)
    studio.shoot(scene, WORK / (label + ".png"), frame, 880, 500, direction)
    bpy.data.scenes.remove(scene)


def streets():
    meso = [
        (glb(PYRAMID + "4"), (0, 0)),
        (SOURCE / "v2_farm_meso_sun.glb", (2.95, .66)),
    ]
    guild = [
        (glb(FOUNDRY + "_cold"), (.74, -.72)),
        (ROOT / "packages/client/public/assets/models/v2/v2_town_center_ironforge_guild_dark.glb", (-1.85, 1.80)),
    ]
    street("ridge", meso, ((.40,.33,.22), (.68,.61,.46)), studio.GAME_DIRECTION)
    street("yard", guild, ((.26,.23,.18), (.54,.48,.35)), studio.GAME_DIRECTION)
    save_receipt("streets", [file for file, _ in (*meso, *guild)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    groups = {f.__name__: f for f in (temple, foundry, captive, streets)}
    parser.add_argument("groups", nargs="+", choices=list(groups))
    parser.add_argument("--cpu", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if not args.cpu:
        os.environ["TASK271_REVIEW_GPU"] = "1"
    WORK.mkdir(parents=True, exist_ok=True)
    for name in args.groups:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        groups[name]()
        print("Photographed", name, flush=True)
