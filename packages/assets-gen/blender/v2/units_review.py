"""Produce assets:inspect cards and verify both unit rosters in every seat color at 24 px."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

import bpy
import imbuf
import numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from gen_portraits import draw_text, load_fonts, resize, to_imbuf
from inspect_asset import GAME_DIRECTION, draw_card, pbr_studio, photograph, read_geometry, team_paint
from inspect_v2 import palette
from units_build import LIMIT, MODELS, UNIT_IDS, UNITS


TINY = 24
RATIO = 4
PANEL = 30 * RATIO


def paint_strip(points, pieces, colors, path, threads):
    scene = bpy.data.scenes.new("Eight seat colors")
    bpy.context.window.scene = scene
    eyes = (-GAME_DIRECTION).to_track_quat("-Z", "Y").to_matrix().transposed()
    projection = points @ np.asarray(eyes).T
    center = Vector((projection.max(axis=0) + projection.min(axis=0)) * .5)
    scale = TINY * RATIO / max(np.ptp(projection, axis=0)[:2])
    for i, code in enumerate((*colors, "#251e1c")):
        tone = team_paint(f"Seat {i}", code)
        shift = Vector(((i + .5) * PANEL, 0, 0))
        transform = Matrix.Translation(shift) @ Matrix.Scale(scale, 4) @ Matrix.Translation(-center) @ eyes.to_4x4()
        for mesh, world, slots in pieces:
            obj = bpy.data.objects.new(mesh.name, mesh)
            scene.collection.objects.link(obj)
            obj.matrix_world = transform @ world
            for j in slots:
                obj.material_slots[j].link = "OBJECT"
                obj.material_slots[j].material = tone
    width = PANEL * (len(colors) + 1)
    camera = bpy.data.objects.new("Unit palette camera", bpy.data.cameras.new("Unit palette camera"))
    scene.collection.objects.link(camera)
    camera.location = (width / 2, 0, PANEL * 2)
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = width
    camera.data.clip_end = PANEL * 5
    scene.camera = camera
    pbr_studio(scene)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 8
    scene.cycles.max_bounces = 3
    scene.cycles.use_denoising = True
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    scene.render.resolution_x, scene.render.resolution_y = width, PANEL
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True, scene=scene.name)
    temp = imbuf.load(str(path))
    with temp.with_buffer() as view:
        strip = np.asarray(view)[::-1].copy()
    temp.free()
    native = []
    tiles = np.split(strip, len(colors) + 1, axis=1)
    # Four-times supersampling, integrated over each native screen pixel.
    for image in tiles:
        data = image.reshape(PANEL // RATIO, RATIO, PANEL // RATIO, RATIO, 4)
        native.append(np.round(data.mean(axis=(1, 3))).astype(np.uint8))
    return tiles[:-1], native[:-1], native[-1]


def color_visibility(native, reference, colors):
    rgb = np.asarray(native, dtype=np.int16)[..., :3]
    delta = np.max(np.abs(rgb - reference[None, :, :, :3].astype(np.int16)), axis=-1)
    foreground = reference[..., 3] >= 192
    masks = (delta >= 16) & foreground
    counts = [int(mask.sum()) for mask in masks]
    visible = np.sum(masks, axis=0) >= 6
    if not visible.any():
        return {"coloredPixels": dict(zip(colors, counts, strict=True)), "closestSeatDistance": 0.0, "passed": False}
    sample = rgb[:, visible].mean(axis=1)
    distance = min(float(np.linalg.norm(sample[i] - sample[j])) for i in range(8) for j in range(i))
    return {"coloredPixels": dict(zip(colors, counts, strict=True)), "closestSeatDistance": round(distance, 2),
            "passed": min(counts) >= 12 and distance >= 9}


def composite(canvas, image, x, y):
    dest = canvas[y:y + image.shape[0], x:x + image.shape[1], :3]
    alpha = image[..., 3:4].astype(np.float32) / 255
    dest[:] = dest * (1 - alpha) + image[..., :3] * alpha


def palette_card(path, rows, colors):
    width = 1200
    row_height = 103
    canvas = np.full((105 + row_height * len(rows) + 16, width, 4), 255, dtype=np.uint8)
    canvas[..., :3] = (29, 31, 32)
    fonts = load_fonts()
    labels = [(fonts[1], 24, 28, 36, (243, 230, 202), "Blackwood Pass / Unit seat colors"),
              (fonts[1], 14, 28, 63, (175, 171, 157), "Each larger view is paired with its native 24 px silhouette.")]
    style_names = {"west_europe": "Aegis", "steppe_nomad": "Steppe"}
    role_names = {"villager": "Villager", "spearman": "Spearman", "shield_swordsman": "Sword & shield",
                  "archer": "Archer", "knight": "Knight", "steppe_mangudai": "Mounted archer"}
    for i, (identity, replicas, natives) in enumerate(rows):
        unit = UNITS[identity]
        top = 104 + row_height * i
        canvas[top + row_height - 1, 25:width - 25, :3] = (64, 61, 56)
        labels.extend(((fonts[1], 16, 28, top + 42, (243, 230, 202), role_names[unit.key]),
                       (fonts[1], 14, 28, top + 66, (175, 171, 157), style_names[unit.style])))
        for seat, (large, tiny) in enumerate(zip(replicas, natives, strict=True)):
            x = 178 + 123 * seat
            composite(canvas, resize(large, 84, 84), x, top + 8)
            composite(canvas, tiny, x + 83, top + 48)
            if i == 0:
                code = colors[seat]
                rgb = tuple(bytes.fromhex(code[1:]))
                canvas[78:90, x + 9:x + 28, :3] = rgb
                labels.append((fonts[2], 12, x + 36, 90, (219, 211, 193), f"P{seat}"))
    buf = to_imbuf(canvas)
    for label in labels:
        draw_text(buf, *label)
    imbuf.write(buf, filepath=str(path))
    buf.free()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, default=MODELS)
    parser.add_argument("--output", type=Path, default=HERE / "previews")
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("ids", nargs="*")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    models = args.models.resolve()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    manifest = models / "units-manifest.json"
    if not manifest.is_file():
        manifest = models / "manifest.json"
    entries = {entry["id"]: entry for entry in json.loads(manifest.read_text(encoding="utf-8"))["models"]}
    colors = palette()
    rows = []
    reports = []
    ordered = sorted(UNIT_IDS, key=lambda id: (id.split("_west_europe")[0].split("_steppe_nomad")[0], id.endswith("west_europe")))
    with tempfile.TemporaryDirectory(prefix="empire-unit-review-") as temp:
        for identity in (args.ids or ordered):
            entry = entries[identity] | {"hardLimit": LIMIT, "targetMax": LIMIT, "teamColors": colors[:2]}
            points, pieces, asset = read_geometry(models / f"{identity}.glb", entry)
            bpy.context.scene.render.threads_mode = "FIXED"
            bpy.context.scene.render.threads = args.threads
            views, wall = photograph(points, pieces, entry, asset, Path(temp) / "inspection.png")
            draw_card(output / f"inspect_{identity}.png", views, wall, entry, asset)
            large, small, proof = paint_strip(points, pieces, colors, Path(temp) / "seats.png", args.threads)
            asset["seatColor24px"] = color_visibility(small, proof, colors)
            rows.append((identity, large, small))
            reports.append(asset)
            print(f"INSPECT {identity}: {asset['ok']} {asset['seatColor24px']}", flush=True)
    palette_card(output / "unit-seats.png", rows, colors)
    (output / "unit-inspection.json").write_text(json.dumps(reports, indent=2) + "\n", encoding="utf-8")
    if not all(entry["ok"] and entry["seatColor24px"]["passed"] for entry in reports):
        raise RuntimeError("A unit failed its contract or 24 px player-color read")


if __name__ == "__main__":
    main()
