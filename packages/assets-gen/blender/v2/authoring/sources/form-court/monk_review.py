"""Non-interactive proof, fixed CPU thread budget supplied by the caller."""

import sys
from pathlib import Path

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent.parent / "form-guard"))
from forge import view

stage, samples, *angles = sys.argv[sys.argv.index("--") + 1 :]
bpy.ops.wm.open_mainfile(filepath=str(Path(stage) / "Monk.blend"))
sc = bpy.context.scene
sc.cycles.device = "CPU"
sc.cycles.samples = int(samples)
sc.cycles.use_denoising = True
sc.render.use_persistent_data = True
for angle in angles:
    hi = int(samples) > 6
    view(sc, (-0.06, -0.079, 1.003), int(angle), 3, 2.177, 1050 if hi else 554, 1560 if hi else 817)
    sc.render.filepath = str(Path(stage) / ("Monk_" + angle + ".png"))
    bpy.ops.render.render(write_still=True)
