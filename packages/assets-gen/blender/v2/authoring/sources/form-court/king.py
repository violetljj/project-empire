"""Regent: V2/Form II male master to the saved winter court study.

Blender -b -t 3 --factory-startup --python-exit-code 1 -P king.py -- Form2 Court stage
With --proof, open the final master instead and render its three review angles on CPU.
"""

import json
import sys
from pathlib import Path

import bpy

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
import extract
import fitting
import forge
import greaves
import inspect_guard
import king_head
import king_robes
import sentinel


def build(base, out, stage):
    body, rig, h = fitting.prepare(base, "M")
    scene = bpy.context.scene
    body.data.shape_keys.key_blocks["veteran"].value = 0.94
    body.data.shape_keys.key_blocks["power"].value = 0.625
    for name in ("M.Tailoring", "M.Finish", "Chestnut | cap", "Chestnut | flow"):
        ob = bpy.data.objects[name]
        ob.hide_set(True)
        ob.hide_render = True
    stamp = inspect_guard.fingerprint("M")
    m = king_head.palette()
    for name, make in [
        ("I / Regalia", lambda: (king_head.crown(m), king_head.groom(m))),
        ("II / Miniver", lambda: king_robes.mantle(m)),
        ("III / War harness", lambda: king_robes.cuirass(m)),
        ("IV / Train", lambda: (king_robes.train(m), king_robes.surcoat(m))),
        ("V / Sceptre", lambda: king_head.staff(m, h)),
    ]:
        forge.package(name, rig, make)
    mat = (m["steel"], m["brass"], m["azure"], m["gold"])
    dyes = greaves.Dyes(False)
    dyes.hide = m["root"]
    dyes.dark = m["jet"]
    for s, k in [(1, "l"), (-1, "r")]:
        forge.package("VI / Arms " + k, rig, lambda k=k: sentinel.sleeves(rig, k, mat, sentinel.finish))
        forge.package("VII / March " + k, rig, lambda s=s: greaves.leg(dyes, rig, s, False))
    # Offset only the tailored lower-leg shells; the master cage and grip remain intact.
    for o in scene.objects:
        if o.name.startswith("Upper arm") and ("lames" in o.name or "caulking" in o.name):
            for v in o.data.vertices:
                v.co.z -= 0.037
            o.data.update()
        elif o.parent_bone.startswith(("thigh_", "calf_", "foot_")):
            s = 1 if o.parent_bone.endswith("_l") else -1
            for v in o.data.vertices:
                v.co.y -= 0.074 * s * min(1, max(0, (0.93 - v.co.z) / 0.77))
            o.data.update()
    fitting.glove(body, rig, False, True)
    rig.pose.bones["head"].scale = (0.965,) * 3
    bpy.context.view_layer.update()
    scene.name = "The Winter Court"
    forge.view(scene, (-0.02, -0.091, 0.942), 16, 3, 2.017, 1024, 1630)
    graph = bpy.context.evaluated_depsgraph_get()
    meshes = [o for o in scene.objects if o.type == "MESH" and not o.hide_render]
    stats = {
        "cage": stamp,
        "meshes": len(meshes),
        "triangles": sum(len(o.evaluated_get(graph).data.loop_triangles) for o in meshes),
        "staff": list(h),
    }
    out.mkdir(parents=True, exist_ok=True)
    stage.mkdir(parents=True, exist_ok=True)
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.render.image_settings.color_mode = "RGBA"
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "King.blend"), compress=True)
    extract.extract(out, stage, "King")
    assert inspect_guard.fingerprint("M") == stamp
    for ext in (".npz", ".json"):
        (stage / ("KingSource" + ext)).replace(stage / ("RegentSource" + ext))
    (stage / "King.json").write_text(json.dumps(stats, indent=2), encoding="utf8")
    print(stats)


def proofs(out, stage, final):
    bpy.ops.wm.open_mainfile(filepath=str(out / "King.blend"))
    scene = bpy.context.scene
    scene.render.use_persistent_data = True
    for angle, name, h, samples in (
        [(0, "Front", 945, 5), (90, "Side", 945, 5), (19, "Hero", 1560, 15)]
        if final
        else [(16, "Test", 945, 3)]
    ):
        forge.view(
            scene, (-0.016, -0.07, 0.942), angle, 3 if angle not in [0, 90] else 0, 2.01, round(h * 0.62), h
        )
        scene.cycles.samples = samples
        scene.render.filepath = str((out if final else stage) / ("King" + name + ".png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    base, out, stage, *flags = sys.argv[sys.argv.index("--") + 1 :]
    base, out, stage = [Path(s).resolve() for s in (base, out, stage)]
    if "--proof" not in flags:
        build(base, out, stage)
    if flags:
        proofs(out, stage, "--proof" in flags)
