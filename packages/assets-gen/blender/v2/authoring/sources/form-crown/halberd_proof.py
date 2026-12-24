"""Half turn, eye slit, spike and grip checks."""

import sys
from pathlib import Path

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent.parent / "form-guard"))
from forge import view

folder = Path(sys.argv[sys.argv.index("--") + 1])
target = Path(sys.argv[sys.argv.index("--") + 2])
bpy.ops.wm.open_mainfile(filepath=str(folder / "Halberd.blend"))
scene = bpy.context.scene
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"
prefs.refresh_devices()
for d in prefs.devices:
    d.use = d.type == "OPTIX"
assert any(d.use for d in prefs.devices)
scene.cycles.device = "GPU"
scene.cycles.use_denoising = True
scene.cycles.samples = int(sys.argv[sys.argv.index("--") + 3])
scene.render.use_persistent_data = True
scene.render.image_settings.file_format = "PNG"

for angle in sys.argv[sys.argv.index("--") + 4 :]:
    aim, zoom, tilt, h, w = (-0.097, -0.122, 1.196), 2.61, 2, 2136, 1260
    if angle.startswith("h"):
        aim, zoom, tilt, h, w = (0, -0.039, 1.556), 1.017, 4, 1230, 1230
    if angle.startswith("g"):
        aim, zoom, tilt, h, w = (-0.3600, -0.3492, 1.1538), 0.39, 9, 755, 755
    if angle.startswith("b"):
        aim, zoom, tilt, h, w = (-0.391, -0.30, 2.137), 0.657, 2, 920, 920
    if angle.startswith("p"):
        aim, zoom, tilt, h, w = (-0.06, -0.123, 1.20), 2.66, 43, 1330, 1230
    scale = 0.58 if scene.cycles.samples < 9 else 1
    view(scene, aim, int(angle.lstrip("hgbp")), tilt, zoom, round(w * scale), round(h * scale))
    scene.render.filepath = str(target / ("Halberd_" + angle + ".png"))
    bpy.ops.render.render(write_still=True)
