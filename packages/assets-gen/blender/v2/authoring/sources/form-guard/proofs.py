"""Render from the saved documents. No poster paint-over, no embedded concept planes."""

import argparse
import sys
import time
from pathlib import Path

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from forge import view


def shoot(directory, role, angle, height, samples, optix):
    start = time.perf_counter()
    scene = bpy.context.scene
    female = role == "Archer"
    if optix:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.refresh_devices()
        for d in prefs.devices:
            d.use = d.type == "OPTIX"
        assert any(d.use for d in prefs.devices)
        scene.cycles.device = "GPU"
    scene.cycles.samples = samples
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format = "PNG"
    scene.cycles.use_denoising = True
    a = int(angle.lstrip("ph"))
    scale = 2.58
    focus = (0.06 if female else -0.075, -0.095, 1.196)
    width = round(height * 0.52)
    tilt = 2
    if angle.startswith("h"):
        scale = 0.81
        tilt = 5
        focus = (0, -0.064, 1.39 if female else 1.483)
        width = height
    elif angle.startswith("p"):
        scale = 2.42
        tilt = 38
        focus = (0.04 if female else -0.075, -0.16, 1.24 if not female else 1.02)
        width = round(height * 0.65)
    view(scene, focus, a, tilt, scale, width, height)
    scene.render.filepath = str(directory / (role + "_" + angle + ".png"))
    bpy.ops.render.render(write_still=True)
    print("FRAME", role, angle, round(time.perf_counter() - start, 3), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument("--height", type=int, default=950)
    p.add_argument("--samples", type=int, default=6)
    p.add_argument("--optix", action="store_true")
    p.add_argument("--poses", nargs="+", default=["Spear:0:24:105:180", "Archer:0:-24:-105:180"])
    opts = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    dest = opts.directory / "proofs"
    dest.mkdir(exist_ok=True)
    for spec in opts.poses:
        role, *angles = spec.split(":")
        bpy.ops.wm.open_mainfile(filepath=str(opts.directory / (role + ".blend")))
        for angle in angles:
            shoot(dest, role, angle, opts.height, opts.samples, opts.optix)
