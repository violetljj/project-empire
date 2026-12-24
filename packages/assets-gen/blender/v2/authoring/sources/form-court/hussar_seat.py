"""Rebuild just the V2 riding block; never open or replace a Scout asset.

1. As in form-oath, generate the fitted V2 rider and horse:
   blender -b -t 3 --factory-startup -P ../form-oath/works.py -- <V2 base> <Oath> --make Knight
2. blender -b -t 3 --factory-startup -P hussar_seat.py -- <Oath>/Knight.blend <Court>
3. blender -b -t 3 --factory-startup -P hussar.py -- <stage> [<Court>]
Use --python-exit-code 1 before -P. The two directories need not be shared.
"""

import sys
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parent
sys.path[:0] = [str(root)] + [str(root.parent / ("form-" + k)) for k in ("crown", "oath", "guard", "study")]

import scout_rider
from forge import view
from hussar_stations import ARMS
from regalia import dyes
from scout import blanket

# Fitting datum of the linen patterns before the Hussar wrist refit.
PATTERN = ((-0.1939, -0.0121, 2.2076), (-0.341, -0.066, 1.973), (-0.5263, -0.2216, 2.0038))


def derive(knight, court):
    court.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(knight))
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    body = bpy.data.objects["M.Body"]
    lining = body.vertex_groups[body.modifiers["Tailoring · lining"].vertex_group]
    lining.remove([v.index for v in body.data.vertices if v.co.z > 1.47 and abs(v.co.x) < 0.14])
    body.data.materials[-1] = dyes()[2]
    for name in ("Iris", "Brow", "Chestnut | cap"):
        obj = bpy.data.objects[name]
        obj.hide_render = False
        obj.hide_set(False)
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    # Expose bare face and fitted chest as patterns. Old kit remains hidden;
    # do not depend on Scout weapons, gloves, helmet or its moving wrist.
    for ob in list(scene.objects):
        name = ob.name
        if (
            ob.type != "MESH"
            or ob.hide_render
            or name.startswith(("Destrier", "Saddle", "Breast", "Bridle", "Stirrups", "Lower"))
        ):
            continue
        if name.startswith(("M.Body", "Iris", "Brow", "Chestnut")):
            data = bpy.data.meshes.new_from_object(ob.evaluated_get(graph))
            data.transform(ob.matrix_world)
            ob.name = "Pattern " + name
            for vertex in data.vertices:
                if vertex.co.z > 2.155:
                    vertex.co = V((0, -0.069, 2.341)) + (vertex.co - V((0, 0, 2.26))) * 0.922
            if name != "M.Body":
                name = "Armet • " + name
            scene.collection.objects.link(bpy.data.objects.new(name, data))
        ob.hide_render = True
        ob.hide_set(True)
    arms = scout_rider.ARMS
    try:
        scout_rider.ARMS = {-1: PATTERN, 1: ARMS[1]}
        scout_rider.suit()
    finally:
        scout_rider.ARMS = arms
    blanket()
    view(scene, (0, -0.1, 1.45), -68, 6, 3.33, 1540, 1540)
    scene.render.image_settings.color_mode = "RGBA"
    scene["pattern"] = "V2 Hussar fitting block: horse, saddle, bare head and sleeve pattern."
    bpy.ops.wm.save_as_mainfile(filepath=str(court / "HussarSeat.blend"), compress=True)


if __name__ == "__main__":
    derive(*(Path(x).resolve() for x in sys.argv[sys.argv.index("--") + 1 :]))
