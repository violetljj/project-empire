"""Blender -b -t 3 --factory-startup -P di_master.py -- Form2 Jade stage [--proof]."""

import sys
from pathlib import Path

import bpy

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
import extract
import fitting
import inspect_guard
from di_crown import STAFF, V, emperor, mian, palette, sceptre
from di_robe import arm, boots, lower, top
from forge import view


def build(base, out, stage):
    body, rig, grip = fitting.prepare(base, "M")
    assert (grip - V(STAFF)).length < 0.001
    body.data.shape_keys.key_blocks["veteran"].value = 0.93
    body.data.shape_keys.key_blocks["power"].value = 0.71
    for name in ("M.Tailoring", "M.Finish", "Chestnut | cap", "Chestnut | flow"):
        ob = bpy.data.objects[name]
        ob.hide_set(True)
        ob.hide_render = True
    fitting.glove(body, rig, False)

    m = palette()
    emperor(body, m)
    stamp = inspect_guard.fingerprint("M")
    mian(m)
    top(m)
    lower(m)
    for s in (-1, 1):
        arm(m, s)
        boots(m, s)
    sceptre(m)
    sc = bpy.context.scene
    sc.name = "山河奉璧 · 玄曜皇朝"
    fitting.attach([o for o in sc.objects if o.name.startswith("Di | ")], rig)
    view(sc, (-0.022, -0.09, 0.94), 18, 4, 2.046, 1080, 1720)
    sc.cycles.device = "CPU"
    sc.cycles.samples = 10
    sc.cycles.max_bounces = 4
    sc.cycles.use_denoising = True
    sc.render.image_settings.color_mode = "RGBA"
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Di.blend"), compress=True)
    extract.extract(out, stage, "Di")
    assert stamp == inspect_guard.fingerprint("M")
    for ext in ("npz", "json"):
        (stage / f"DiSource.{ext}").replace(stage / f"RegentSource.{ext}")
    g = bpy.context.evaluated_depsgraph_get()
    print(
        "Master:",
        sum(
            len(o.evaluated_get(g).data.loop_triangles)
            for o in bpy.context.scene.objects
            if o.type == "MESH" and not o.hide_render
        ),
    )


if __name__ == "__main__":
    base, out, stage = (Path(x).resolve() for x in sys.argv[sys.argv.index("--") + 1 :][:3])
    proof = "--proof" in sys.argv
    if not proof:
        build(base, out, stage)
    bpy.ops.wm.open_mainfile(filepath=str(out / "Di.blend"))
    sc = bpy.context.scene
    sc.render.use_persistent_data = True
    for angle, h, n, label in (
        [(18, 1720, 10, "Di"), (144, 1160, 6, "DiBack")] if proof else [(12, 950, 3, "draft")]
    ):
        view(sc, (-0.022, -0.09, 0.94), angle, 4, 2.046, round(h * 0.64), h)
        sc.cycles.samples = n
        sc.render.filepath = str((out if proof else stage) / (label + ".png"))
        bpy.ops.render.render(write_still=True)
