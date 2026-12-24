"""Blender -P scout_proof.py -- path resolution samples view [view ...]."""

import sys
from pathlib import Path

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scout import DEST, view
from scout_stations import GRIP, REIN

folder, res, samples, *keys = sys.argv[sys.argv.index("--") + 1 :]
bpy.ops.wm.open_mainfile(filepath=str(DEST / "Scout.blend"))
sc = bpy.context.scene
if "cpu" in keys:
    keys.remove("cpu")
    sc.cycles.device = "CPU"
else:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.refresh_devices()
    for d in prefs.devices:
        d.use = d.type == "OPTIX"
    assert any(d.use for d in prefs.devices)
    sc.cycles.device = "GPU"
sc.cycles.use_denoising = True
sc.cycles.samples = int(samples)
sc.render.use_persistent_data = True
for key in keys:
    focus, tilt, scale = {
        "h": ((0, -0.021, 2.279), 4, 1.08),
        "r": (GRIP, 8, 0.305),
        "l": (REIN, 9, 0.29),
        "p": ((0, -0.1, 1.45), 39, 3.89),
    }.get(key[0], ((0, -0.1, 1.45), 5, 3.32))
    yaw = float(key.lstrip("hrlp"))
    if key[0] not in "hrlp" and abs(yaw) > 90:
        # Seen from the back, the longer blade projects above the helmet.
        focus, scale = (0, -0.1, 1.54), 3.46
    view(sc, focus, yaw, tilt, scale, int(res), int(res))
    sc.render.filepath = str(Path(folder).resolve() / ("Scout_" + key + ".png"))
    bpy.ops.render.render(write_still=True)
