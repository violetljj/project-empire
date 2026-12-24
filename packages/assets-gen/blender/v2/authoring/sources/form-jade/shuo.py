"""Blender -P shuo.py -- <stage> [proof <destination> <size> <samples> <yaw> ...]."""

import os
import sys
from pathlib import Path

import bpy
from mathutils import Matrix
from mathutils import Vector as V

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here)] + [str(here.parent / ("form-" + k)) for k in ["banner", "oath", "guard"]]
import fitting
import grasp
from cavalier_motion import GRIP, REIN, RISE, SHAFT
from extract import extract
from forge import view
from regalia import Z
from works import collect

atelier = Path(os.environ.get("EMPIRE_ATELIER", "F:/Atelier"))
root = atelier / "Jade"


def pose():
    body, rig, grip = fitting.prepare(atelier / "Form2", "M")
    for name in ["M.Tailoring", "M.Finish", "Chestnut | cap", "Chestnut | flow"]:
        item = bpy.data.objects[name]
        item.hide_render = True
        item.hide_set(True)
    b = rig.pose.bones
    for s, side in [(1, "_l"), (-1, "_r")]:
        fitting.aim(b["thigh" + side], (s * 0.287, -0.215, -0.252))
        fitting.aim(b["calf" + side], (s * 0.058, 0.106, -0.424))
        fitting.aim(b["foot" + side], (s * 0.029, -0.19, -0.066))
    # Match the mounted V2 finger curl. Bare smoked leather rather than finger plates.
    for side, arm, fore, turn, axis, target in [
        (
            "r",
            (-0.69, -0.38, -1),
            (-1.07, -1, 0.31),
            Z.rotation_difference(V(SHAFT)).to_matrix(),
            V(SHAFT),
            GRIP,
        ),
        ("l", (0.36, -0.47, -1), (-0.28, -1, -0.21), Matrix.Rotation(-0.42, 3, "Z"), Z, REIN),
    ]:
        w = b["hand_" + side]
        center = grip if side == "r" else fitting.pose(rig, True)
        prev = w.matrix.copy()
        fitting.aim(b["upperarm_" + side], arm)
        fitting.aim(b["lowerarm_" + side], fore)
        w.matrix = Matrix.Translation(w.head) @ (turn @ prev.to_3x3()).to_4x4()
        bpy.context.view_layer.update()
        h = w.matrix @ prev.inverted() @ center
        grasp.close("Knight", rig, side, h, axis)
        assert (h + V((0, 0.055, 0.723 + RISE)) - V(target)).length < 0.0001
    fitting.glove(body, rig, False)
    mask = body.vertex_groups[body.modifiers["Tailoring · lining"].vertex_group]
    fingers = {
        v.index
        for v in body.data.vertices
        if any(
            g.weight > 0.025
            and body.vertex_groups[g.group].name.startswith(
                ("thumb", "index", "middle", "pinky", "ring", "hand")
            )
            for g in v.groups
        )
    }
    mask.remove(list(fingers))
    for f in body.data.polygons:
        if any(i in fingers for i in f.vertices):
            f.material_index = len(body.data.materials) - 1
    b["spine_03"].matrix = Matrix.Translation((0, 0, RISE)) @ b["spine_03"].matrix
    rig.location += V((0, 0.055, 0.723))
    bpy.context.view_layer.update()
    return body, rig


def build(stage):
    import destrier
    import shuo_barding as bard
    import shuo_kit as kit

    body, rig = pose()
    kit.palette()
    kit.model(body)
    before = set(bpy.data.objects)
    feet = kit.rider(rig)
    costume = set(bpy.data.objects) - before
    fitting.attach(list(costume), rig)
    collect("01 · 朔骑", costume)
    before = set(bpy.data.objects)
    destrier.build()
    collect("02 · 乌骓", set(bpy.data.objects) - before)
    before = set(bpy.data.objects)
    bard.tack(feet)
    collect("03 · 具装", set(bpy.data.objects) - before)
    scene = bpy.context.scene
    scene.name = "玄曜皇朝 · 朔骑"
    scene.cycles.samples = 16
    scene.cycles.max_bounces = 4
    scene.render.image_settings.color_mode = "RGBA"
    view(scene, (0, -0.18, 2.02), -49, 7, 4.38, 1580, 2048)
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            r = area.spaces.active.region_3d
            r.view_location = (0, -0.18, 1.88)
            r.view_distance = 5
            r.view_rotation = scene.camera.rotation_euler.to_quaternion()
            area.spaces.active.overlay.show_overlays = False
    graph = bpy.context.evaluated_depsgraph_get()
    meshes = [o for o in scene.objects if o.type == "MESH" and not o.hide_render]
    count = sum(len(o.evaluated_get(graph).data.loop_triangles) for o in meshes)
    print("MASTER", len(meshes), count, flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(root / "Shuo.blend"), compress=True)
    extract(root, stage, "Shuo")


def proof(dest, size, samples, *angles):
    bpy.ops.wm.open_mainfile(filepath=str(root / "Shuo.blend"))
    sc = bpy.context.scene
    sc.cycles.device = "CPU"
    sc.cycles.samples = int(samples)
    sc.cycles.use_denoising = True
    sc.render.use_persistent_data = True
    for angle in angles:
        k = int(size)
        if angle.startswith("h"):
            view(sc, (0, 0, 2.29), int(angle[1:]), 3, 0.98, k, k)
        else:
            view(sc, (0, -0.18, 2.02), int(angle), 7, 4.38, int(0.81 * k), k)
        sc.render.filepath = str(Path(dest) / ("Shuo_" + angle + ".png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    stage, *args = sys.argv[sys.argv.index("--") + 1 :]
    if args:
        proof(*args[1:])
    else:
        build(Path(stage))
