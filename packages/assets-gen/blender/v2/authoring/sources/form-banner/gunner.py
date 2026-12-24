"""Gunner. Blender -P gunner.py -- <stage> [render resolution] [samples] [yaw ...]"""

import json
import os
import sys
from pathlib import Path

import bpy
from mathutils import Matrix
from mathutils import Vector as V

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here)] + [str(here.parent / ("form-" + k)) for k in ["oath", "guard", "study"]]
import fitting
import grasp
import greaves
import greaves_boots
import gunner_dress
import gunner_lock
import numpy as np
from extract import extract
from forge import configure, view
from gunner_stations import FRONT, GRIP, REST
from motion_math import chain
from regalia import Z, finish

root = Path(os.environ.get("EMPIRE_ATELIER", "F:/Atelier")) / "Banner"


def dress(stage):
    body, rig, grip = fitting.prepare(root.parent / "Form2", "M")
    for name in ["M.Tailoring", "M.Finish", "Chestnut | flow", "Chestnut | cap"]:
        o = bpy.data.objects[name]
        o.hide_render = True
        o.hide_set(True)
    b = rig.pose.bones
    body.data.shape_keys.key_blocks["veteran"].value = 0.92
    poses = {}
    for s, side, h in [(-1, "r", grip), (1, "l", fitting.pose(rig, True))]:
        grasp.close("Knight", rig, side, h, Z)
        a, e, w = [b[name + "_" + side] for name in ["upperarm", "lowerarm", "hand"]]
        prev = w.matrix.copy()
        target = GRIP - REST[:, 1] * (FRONT if s > 0 else 0.0)
        yaw = Matrix.Rotation(0.16 if s < 0 else -0.79, 3, "Z")
        rotate = Matrix(REST.tolist()) @ yaw
        wrist = V(target) + rotate @ (w.head - h)
        limb = np.array([tuple(j.head) for j in [a, e, w]])
        upper, _fore = chain(
            limb,
            limb[0],
            np.array(wrist),
            np.array([-1.29 if s < 0 else 0.54, 0.036, -1.0]),
            np.eye(3),
        )
        fitting.aim(a, V(upper(limb[1])) - a.head)
        fitting.aim(e, wrist - e.head)
        w.matrix = Matrix.Translation(w.head) @ (rotate @ prev.to_3x3()).to_4x4()
        bpy.context.view_layer.update()
        print(side, w.head, wrist, (w.head - wrist).length)
        assert (w.head - wrist).length < 0.001
        poses[side] = [list(j.head) for j in [a, e, w]]
    (stage / "Arms.json").write_text(json.dumps(poses))
    fitting.glove(body, rig, False)
    group = body.vertex_groups[body.modifiers["Tailoring · lining"].vertex_group]
    hand = []
    for v in body.data.vertices:
        if any(
            g.weight > 0.012
            and body.vertex_groups[g.group].name.startswith(
                ("thumb", "index", "middle", "pinky", "ring", "hand")
            )
            for g in v.groups
        ):
            hand.append(v.index)
    group.remove(hand)
    digits = set(hand)
    for f in body.data.polygons:
        if any(i in digits for i in f.vertices):
            f.material_index = len(body.data.materials) - 1
    before = set(bpy.data.objects)
    finish("head", gunner_dress.face)
    finish("head", gunner_dress.hat)
    finish("spine_03", gunner_dress.jerkin)
    finish("spine_03", gunner_dress.powder)
    gunner_dress.sleeves(rig)
    d = greaves.Dyes(False)
    greaves.livery(d, False)
    greaves.belt(d, False)
    for s in [-1, 1]:
        greaves_boots.leg(d, rig, s, False)
    finish("prop_r", gunner_lock.make)
    fitting.attach(list(set(bpy.data.objects) - before), rig)
    sc = bpy.context.scene
    configure(sc, "Gunner")
    view(sc, (0.076, -0.21, 0.961), -31, 6, 2.16, 1500, 1500)
    bpy.ops.wm.save_as_mainfile(filepath=str(root / "Gunner.blend"), compress=True)
    extract(root, stage, "Gunner")


def shots(dest, size, samples, angles):
    bpy.ops.wm.open_mainfile(filepath=str(root / "Gunner.blend"))
    sc = bpy.context.scene
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.use_persistent_data = True
    for k in angles:
        view(sc, (0.076, -0.21, 0.961), int(k), 6, 2.16, round(size * 1.0), size)
        sc.render.filepath = str(dest.resolve() / ("Gunner_" + k + ".png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    folder, *opts = sys.argv[sys.argv.index("--") + 1 :]
    if opts:
        shots(Path(folder), int(opts[0]), int(opts[1]), opts[2:])
    else:
        dress(Path(folder))
