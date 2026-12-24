"""Build from the fitted Form II bow pose and extract the high mesh into its own stage."""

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
import inspect_guard
import royal_hunt as hunt
import royal_kit as kit


def build(masters, stage, out):
    stage.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(masters / "Archer.blend"))
    bpy.context.preferences.filepaths.save_version = 0
    rig = bpy.data.objects["F.Rig"]
    base = inspect_guard.fingerprint("F")
    scene = bpy.context.scene
    start = list(scene.objects)
    colors = hunt.fabrics()
    for ob in start:
        if ob.hide_render or ob.type != "MESH":
            continue
        if ob.name in (
            "Chestnut | cap",
            "Chestnut | flow",
            "Ranger | cross and mantle",
            "Ranger | diamond gambeson",
        ):
            ob.hide_set(True)
            ob.hide_render = True
            continue
        kit.alter(ob, colors)
    hunt.hood(colors)
    hunt.plumage(colors)
    hunt.mantle(colors)
    hunt.train(colors)
    kit.tunic(colors)
    for s in [-1, 1]:
        kit.bracer(colors, rig, s)
        kit.footwear(colors, rig, s)
    objs = [o for o in scene.objects if o not in start]
    fitting.attach(objs, rig)
    rig.pose.bones["head"].scale = (0.959,) * 3
    forge.view(scene, (0.035, -0.08, 0.95), -12, 4, 2.06, 950, 1550)
    bpy.context.view_layer.update()
    meshes = [o for o in scene.objects if o.type == "MESH" and not o.hide_render]
    graph = bpy.context.evaluated_depsgraph_get()
    report = {
        "cage": base,
        "objects": len(meshes),
        "triangles": sum(len(o.evaluated_get(graph).data.loop_triangles) for o in meshes),
    }
    report["string"] = inspect_guard.check_string(meshes, graph)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Royal.blend"), compress=True)
    extract.extract(out, stage, "Royal")
    assert inspect_guard.fingerprint("F") == base
    for ext in [".npz", ".json"]:
        (stage / ("RoyalSource" + ext)).replace(stage / ("ArcherSource" + ext))
    (stage / "Royal.json").write_text(json.dumps(report, indent=2))
    print(report)


if __name__ == "__main__":
    build(*[Path(s).resolve() for s in sys.argv[sys.argv.index("--") + 1 :]])
