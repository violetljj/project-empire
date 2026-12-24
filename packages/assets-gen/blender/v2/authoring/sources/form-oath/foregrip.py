"""Fit the Oath infantry after tailoring. Keep the pre-fit block for other costumes."""

import bpy
import numpy as np
from march_arms import POINTS, forward, frame, unit
from mathutils import Matrix, Vector


def fit(role):
    scene = bpy.context.scene
    rig = next(o for o in scene.objects if o.type == "ARMATURE" and "Grip.r" in o)
    heavy = role == "Warden"
    bone = rig.pose.bones["hand_r"]
    _, _, wrist, center, reverse = POINTS[heavy, -1]
    _, _, _, grip, axis = forward(heavy)
    assert (Vector(center) - Vector(rig["Grip.r"])).length < 0.0001
    turn = frame(axis, grip - wrist) @ frame(-reverse, center - wrist).T
    old_edge = np.cross([0, 1, 0], reverse) if heavy else np.array([1, 0.21, 0])
    edge = frame(axis, grip - wrist)[:, 1]
    cutting = frame(axis, edge) @ frame(reverse, old_edge).T
    tools = [o for o in scene.objects if o.parent_bone == "prop_r"]
    before = [obj.matrix_world.copy() for obj in tools]
    bone.matrix = Matrix.Translation(bone.head) @ (Matrix(turn) @ bone.matrix.to_3x3()).to_4x4()
    bpy.context.view_layer.update()
    transform = Matrix.Translation(grip) @ Matrix(cutting).to_4x4() @ Matrix.Translation(-center)
    for obj, world in zip(tools, before):
        obj.matrix_world = transform @ world
    rig["Grip.r"], rig["Axis.r"] = grip.tolist(), axis.tolist()
    bpy.context.view_layer.update()

    # Re-cut the wrist opening around the neutral hand, not the old cocked fist.
    body = bpy.data.objects["M.Body"]
    tail = list(body.modifiers)[1:]
    enabled = [m.show_viewport for m in tail]
    for m in tail:
        m.show_viewport = False
    bpy.context.view_layer.update()
    live = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    assert len(live.data.vertices) == len(body.data.vertices)
    mask = next(m.vertex_group for m in tail if m.type == "MASK")
    uncovered = {v.index for v in live.data.vertices if v.co.x < -0.222 and 0.72 < v.co.z < 1.022}
    body.vertex_groups[mask].remove(list(uncovered))
    if heavy:
        for face in body.data.polygons:
            if uncovered.intersection(face.vertices):
                face.material_index = len(body.data.materials) - 1
    for m, on in zip(tail, enabled):
        m.show_viewport = on
    bpy.context.view_layer.update()
    b = rig.pose.bones
    span = unit(np.array(b["index_01_r"].head - b["pinky_01_r"].head))
    assert span @ axis > 0.93, (role, span, axis)
    print("Thumb-first", role, span @ axis, grip, axis, edge, flush=True)
