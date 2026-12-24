"""Inspect actual saved source under Cycles CPU, including both sides of the grip."""

import sys
from pathlib import Path

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent.parent / "form-guard"))
from forge import view

source, out, n, *views = sys.argv[sys.argv.index("--") + 1 :]
bpy.ops.wm.open_mainfile(filepath=str(Path(source) / "Order.blend"))
sc = bpy.context.scene
sc.cycles.device = "CPU"
sc.cycles.samples = int(n)
sc.cycles.use_denoising = True
sc.render.use_persistent_data = True
sc.render.resolution_percentage = 100
for a in views:
    if a.startswith("Grip"):
        view(sc, (-0.36, -0.385, 1.157), int(a[4:]), 15, 0.219, 544, 544)
    elif a == "Portrait":
        view(sc, (0, -0.06, 1.51), 27, 3, 0.831, 740, 840)
    else:
        w = 1030 if int(n) > 6 else 502
        view(sc, (-0.227, -0.079, 1.252), int(a), 4, 2.68, w, int(w * 1.52))
    sc.render.filepath = str(Path(out) / ("Order" + a + ".png"))
    bpy.ops.render.render(write_still=True)
