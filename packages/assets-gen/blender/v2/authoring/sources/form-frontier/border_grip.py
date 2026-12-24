"""Pose both closed hands on the same tool frame as its animation."""

import json

import bpy
import fitting
import grasp
import numpy as np
from mathutils import Matrix
from mathutils import Vector as V
from motion_math import chain
from regalia import X, Z


def hands(body, rig, h, role, stage):
    b = rig.pose.bones
    if role in ["Yan", "Lei"]:
        import petard_relic
        from gunner_stations import FRONT, GRIP, REST

        poses = {}
        for s, side, grip in [(-1, "r", h), (1, "l", fitting.pose(rig, True))]:
            grasp.close("Warden" if s == 1 and role == "Lei" else "Knight", rig, side, grip, Z)
            a, e, w = [b[name + "_" + side] for name in ("upperarm", "lowerarm", "hand")]
            prev = w.matrix.copy()
            if role == "Yan":
                rotate = Matrix(REST.tolist()) @ Matrix.Rotation(0.16 if s < 0 else -0.79, 3, "Z")
                target = V(GRIP - REST[:, 1] * (FRONT if s > 0 else 0.0))
                pole = np.array([-1.29 if s < 0 else 0.54, 0.036, -1.0])
            else:
                rotate = Matrix.Rotation(0.049 * s, 3, "Z")
                target = petard_relic.CENTRE + X * (s * petard_relic.SPAN)
                pole = np.array([0.59 * s, 0.036, -1.0])
            wrist = target + rotate @ (w.head - grip)
            limb = np.array([tuple(j.head) for j in (a, e, w)])
            upper, _fore = chain(limb, limb[0], np.array(wrist), pole, np.eye(3))
            fitting.aim(a, V(upper(limb[1])) - a.head)
            fitting.aim(e, wrist - e.head)
            w.matrix = Matrix.Translation(w.head) @ (rotate @ prev.to_3x3()).to_4x4()
            bpy.context.view_layer.update()
            assert (w.head - wrist).length < 0.001
            poses[side] = [list(j.head) for j in (a, e, w)]
        (stage / "Arms.json").write_text(json.dumps(poses))
    else:
        wrist = b["hand_r"]
        prev = wrist.matrix.copy()
        fitting.aim(b["lowerarm_r"], (-0.18, -0.42, -1))
        d = V((-0.36, -0.24, -0.916)).normalized()
        rot = Z.rotation_difference(-d).to_matrix()
        wrist.matrix = Matrix.Translation(wrist.head) @ (rot @ prev.to_3x3()).to_4x4()
        bpy.context.view_layer.update()
        p = wrist.matrix @ prev.inverted() @ h
        grip = fitting.pose(rig, True)
        grasp.close("Warden", rig, "r", p, -d)
        grasp.close("Warden", rig, "l", grip, Z)
        if role in ["Ping", "Biao"]:
            import dart_socket
            import pavise_socket

            hand = (dart_socket if role == "Biao" else pavise_socket).HAND
            wrist.matrix = (
                Matrix.Translation(wrist.head)
                @ (Matrix(hand.tolist()) @ wrist.matrix.to_3x3()).to_4x4()
            )
            bpy.context.view_layer.update()
    fitting.glove(body, rig, False)
    mask = body.vertex_groups[body.modifiers["Tailoring · lining"].vertex_group]
    fingers = {
        v.index
        for v in body.data.vertices
        if any(
            g.weight > 0.012
            and body.vertex_groups[g.group].name.startswith(
                ("thumb", "index", "middle", "pinky", "ring", "hand")
            )
            for g in v.groups
        )
    }
    mask.remove(list(fingers))
    for face in body.data.polygons:
        if any(i in fingers for i in face.vertices):
            face.material_index = len(body.data.materials) - 1 if role not in ["Li", "Yao"] else 0
