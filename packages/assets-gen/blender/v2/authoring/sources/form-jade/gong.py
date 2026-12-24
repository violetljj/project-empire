"""Blender -b -t 2 --factory-startup -P gong.py -- <stage> [--draft|--proof]."""

import json
import os
import sys
from pathlib import Path

import bpy

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard"), str(here.parent / "form-oath")]
import extract
import fitting
import forge
import gong_bow
import gong_kit
import inspect_guard
from regalia import finish

root = Path(os.getenv("EMPIRE_ATELIER", "F:/Atelier"))


def build(stage, out):
    stage.mkdir(exist_ok=True, parents=True)
    out.mkdir(exist_ok=True, parents=True)
    body, rig, h = fitting.prepare(root / "Form2", "F")
    cage = inspect_guard.fingerprint("F")
    for k in ("F.Tailoring", "F.Finish", "Chestnut | cap", "Chestnut | flow"):
        o = bpy.data.objects[k]
        o.hide_set(True)
        o.hide_render = True
    gong_kit.portrait(body)
    fitting.glove(body, rig, True)
    lining = body.vertex_groups["Field uniform · concealed"]
    lining.add(
        [v.index for v in body.data.vertices if 1.365 < v.co.z < 1.417 and abs(v.co.x) > 0.072],
        1.0,
        "REPLACE",
    )

    def tailor():
        finish("head", gong_kit.hair)
        finish("spine_02", gong_kit.cuirass)
        gong_kit.sleeves(rig)
        gong_kit.skirts(rig)
        gong_bow.bow(h)
        gong_bow.case()

    forge.package("玄曜 • 燕回", rig, tailor)
    scene = bpy.context.scene
    forge.configure(scene, "Archer")
    scene.name = "玄曜皇朝 • 燕回"
    note = bpy.data.texts["00 · Archer"]
    note.from_string(note.as_string().replace("圣盾王国", "玄曜皇朝"))
    bpy.context.view_layer.update()
    meshes = [o for o in scene.objects if o.type == "MESH" and not o.hide_render]
    deps = bpy.context.evaluated_depsgraph_get()
    report = {
        "cage": cage,
        "parts": len(meshes),
        "triangles": sum(len(o.evaluated_get(deps).data.loop_triangles) for o in meshes),
        "string": inspect_guard.check_string(meshes, deps),
    }
    print(report, flush=True)
    (stage / "high.json").write_text(json.dumps(report, indent=2))
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Gong.blend"), compress=True)
    extract.extract(out, stage, "Gong")
    for ext in [".npz", ".json"]:
        (stage / ("GongSource" + ext)).replace(stage / ("ArcherSource" + ext))


def render(out, draft):
    bpy.ops.wm.open_mainfile(filepath=str(root / "Jade/Gong.blend"))
    sc = bpy.context.scene
    sc.cycles.samples = 3 if draft else 11
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = True
    sc.render.use_persistent_data = True
    for label, target, az, el, scale, w, h in [
        ("", (0.04, -0.091, 0.967), -18, 5, 2.1, 1100, 1600),
        ("Face", (0, -0.049, 1.521), -23, 5, 0.699, 960, 1010),
        ("Back", (0.03, 0.06, 0.974), 151, 8, 2.149, 1050, 1510),
    ]:
        forge.view(sc, target, az, el, scale, w, h)
        sc.render.resolution_percentage = 47 if draft else 100
        sc.render.filepath = str(out / ("Gong" + label + ".png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    stage = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
    out = root / "Jade"
    if "--proof" in sys.argv:
        render(out, False)
    else:
        build(stage, out)
        if "--draft" in sys.argv:
            render(stage, True)
