"""Alter the original fitted, metric garment panels for a weight-bearing guard stance."""

import numpy as np


def posture(objects):
    for o in objects:
        name = o.name
        if o.type != "MESH" or not name.startswith(("Upper arm", "Lower |", "Forearm")):
            continue
        g = o.data
        p = np.empty((len(g.vertices), 3), dtype="f")
        g.vertices.foreach_get("co", p.ravel())
        x, y, z = p.T
        if "lames" in name or "caulking" in name:
            z[:] = 1.399 + (z - 1.431) * 0.89
            y[:] = -0.040 + (y + 0.02) * 0.895
            x[:] = np.sign(x) * 0.010 + 0.94 * x
        elif "Upper arm" in name:
            t = np.clip((z - 1.19) * 4, 0, 1)
            y[:] = y * (1 - 0.06 * t) - 0.017 * t
            z[:] -= 0.035 * t
        elif "pelvis" in name:
            t = np.clip((1.07 - z) * 2.92, 0, 1)
            z[:] = 1.071 + (z - 1.071) * np.where(z < 1.03, 0.794, 1)
            # Hang from the belt, not the top of a bustle. The skirt splits
            # with the planted legs instead of widening towards the hem.
            u = np.clip((1.022 - z) / 0.268, 0, 1)
            x[:] *= 0.93 - 0.096 * u + 0.022 * np.sin(np.pi * u)
            depth = (y + 0.042) * (0.875 - 0.097 * t)
            y[:] = depth - 0.018 - 0.046 * t - 0.030 * u * np.tanh(14 * x)
        elif "Breeches" in name:
            # Open up the visible thigh below the shorter, higher hem.
            t = np.clip((z - 0.625) / 0.093, 0, 1)
            z[:] += 0.127 * t
            y[:] = (y + 0.045) * 0.815 - 0.044 + 0.013 * t
            x[:] = np.sign(x) * 0.017 + x * 0.846
        elif "shoe" in name:
            y[:] = -0.026 + 1.127 * (y + 0.026)
        g.vertices.foreach_set("co", p.ravel())
        g.update()


def offset(z, s):
    # Shift ankles by 22 cm relative to one another with relaxed knees.
    below = np.clip((0.955 - z) / 0.437, 0, 1)
    above = np.clip((z - 0.104) / 0.414, 0, 1)
    return (0.067 - 0.110 * s) * (1 - above) - (0.013 + 0.072 * s) * above * below


def stride(objects):
    for o in objects:
        joint = o.parent_bone
        if not joint.startswith(("calf", "foot", "thigh")):
            continue
        s = 1 if joint.endswith("_l") else -1
        g = o.data
        p = np.empty((len(g.vertices), 3), dtype="f")
        g.vertices.foreach_get("co", p.ravel())

        if joint == "foot_r":
            a = -0.215
            x, y = p[:, 0] + 0.1359, p[:, 1] + 0.0234
            p[:, 0] = -0.1359 + x * np.cos(a) - y * np.sin(a)
            p[:, 1] = -0.0234 + x * np.sin(a) + y * np.cos(a)
        p[:, 1] += offset(p[:, 2], s)
        g.vertices.foreach_set("co", p.ravel())
        g.update()


def tilt(rig):
    import bpy
    from mathutils import Matrix
    from mathutils import Vector as V

    # Articulate at the upper cervical joint, not by uniformly scaling the whole actor.
    head = rig.pose.bones["head"]
    head.scale = (0.94,) * 3
    head.location = head.bone.matrix_local.to_3x3().inverted() @ V((0, -0.006, 0.005))
    bpy.context.view_layer.update()

    def bend(name, angle, axis):
        bone = rig.pose.bones[name]
        old = bone.matrix.copy()
        bone.matrix = (
            Matrix.Translation(old.translation) @ Matrix.Rotation(angle, 4, axis) @ old.to_3x3().to_4x4()
        )
        bpy.context.view_layer.update()

    bend("head", 0.052, "X")
    bend("upperarm_r", -0.146, "X")
    bend("lowerarm_r", 0.146, "X")
    bend("upperarm_l", 0.116, "X")
    bend("lowerarm_l", -0.286, "X")
    bend("lowerarm_l", 0.089, "Y")
    bend("hand_l", 0.193, "X")
    for i, digit in enumerate(["index", "middle", "ring", "pinky"]):
        for n, angle in enumerate([0.313, 0.544, 0.267]):
            bend(f"{digit}_0{n + 1}_l", angle + 0.027 * i, "Y")


def conceal(body):
    """Do not leave a sliver of shoulder from the original mail silhouette."""
    import bpy

    rest = list(body.modifiers)[1:]
    for mod in rest:
        mod.show_viewport = False
    bpy.context.view_layer.update()
    sculpt = body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    assert len(sculpt.vertices) == len(body.data.vertices)
    cut = [
        v.index for v in sculpt.vertices if 1.40 < v.co.z < 1.541 or (v.co.z < 0.865 and 0 < v.co.x < 0.210)
    ]
    for mod in rest:
        mod.show_viewport = True
    body.vertex_groups["Field uniform · concealed"].add(cut, 1, "REPLACE")
    bpy.context.view_layer.update()
