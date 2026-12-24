"""Pioneer arms and Dart footwork come in a posed master. The VAT takes
start before this display transform. Invert the exact same stock transforms."""

import bpy
import numpy as np
from mathutils import Matrix


def pioneer(rig):
    from pioneer_motion import Carrier, arms, grasp

    q = Carrier(np.zeros((1, 3)), np.zeros((1, 3)), np.array(["M.Body"]), "idle", 0.0)
    weapons = [(o, o.matrix_world.copy()) for o in bpy.context.scene.objects if o.parent_bone == "prop_r"]
    for sign, side in [(1, "l"), (-1, "r")]:
        chain = [rig.pose.bones[k + "_" + side] for k in ("upperarm", "lowerarm", "hand")]
        before = [b.matrix.copy() for b in chain]
        for b, m, tr in zip(chain, before, grasp(q, sign), strict=True):
            pose = Matrix(tr.r).transposed() @ m.to_3x3()
            b.matrix = Matrix.Translation(b.head) @ pose.to_4x4()
            bpy.context.view_layer.update()
        assert np.linalg.norm(np.array(chain[-1].head) - arms[sign][2]) < 0.001
    for o, m in weapons:
        o.matrix_world = m
    bpy.context.view_layer.update()


def dart():
    from dart import stance

    stored = [
        (o, o.matrix_world.copy())
        for o in bpy.context.scene.objects
        if o.type == "MESH" and not o.hide_render
    ]
    stance()
    for obj, before in stored:
        obj.matrix_world = before @ obj.matrix_world.inverted() @ before
    bpy.context.view_layer.update()
