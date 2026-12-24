import bpy
from mathutils import Matrix, Vector


def aim(b, d):
    q = b.vector.rotation_difference(Vector(d))
    b.matrix = Matrix.Translation(b.head) @ (q @ b.matrix.to_quaternion()).to_matrix().to_4x4()
    bpy.context.view_layer.update()


def pose(rig, female):
    s = "_l" if female else "_r"
    sign = 1 if female else -1
    bones = rig.pose.bones
    aim(bones["upperarm" + s], (sign * 0.32, 0.08, -1))
    aim(bones["lowerarm" + s], (sign * (0.63 if female else 0.39), -1, -0.31 if female else -0.115))
    hand = bones["hand" + s]

    def frame(a, b):
        y = a.normalized()
        x = y.cross(b).normalized()
        return Matrix((x, y, x.cross(y))).transposed()

    knuckle = bones["middle_01" + s]
    across = bones["index_01" + s].head - bones["pinky_01" + s].head
    src = frame(knuckle.head - hand.head, across)
    dest = frame(Vector((sign * 0.18, -1, -0.03)), Vector((0, 0, 1)))
    hand.matrix = Matrix.Translation(hand.head) @ (dest @ src.inverted() @ hand.matrix.to_3x3()).to_4x4()
    bpy.context.view_layer.update()
    # Angle of each phalanx about the long axis of the grip. The outer
    # two fingers start further back in the hand and have shorter reach.
    from math import cos, radians, sin

    for digit, angles, slope in [
        ("index", (47, 114, 177), 0.04),
        ("middle", (51, 122, 188), 0.06),
        ("ring", (42, 105, 174), 0.10),
        ("pinky", (33, 84, 148), 0.15),
    ]:
        for i, angle in enumerate(angles, 1):
            a = radians(angle)
            aim(bones[digit + "_0" + str(i) + s], (-sign * sin(a), -cos(a), slope))
    for i, (a, b, c) in enumerate(((0.86, -0.46, 0.24), (0.71, -0.72, -0.12), (-0.07, -1, -0.44)), 1):
        aim(bones["thumb_0" + str(i) + s], (-sign * a, b, c))
    return knuckle.head.copy() + Vector((-sign * 0.030, 0.012, 0.003)) * (0.84 if female else 1)


def prepare(root, sex):
    bpy.ops.wm.open_mainfile(filepath=str(root / (sex + ".blend")))
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.frame_set(1)
    rig = bpy.data.objects[sex + ".Rig"]
    body = bpy.data.objects[sex + ".Body"]
    rig.animation_data.action = None
    scene.timeline_markers.clear()
    scene.frame_end = 1
    female = sex == "F"
    body.data.shape_keys.key_blocks["power"].value = 0.24 if female else 0.8
    if female:
        body.data.shape_keys.key_blocks["lean"].value = 0.26
    bpy.context.view_layer.update()
    center = pose(rig, female)
    return body, rig, center


def glove(body, rig, female, dressed=True):
    import armory

    # Inspect the posed cage without changing the source indices or UVs.
    for m in list(body.modifiers)[1:]:
        m.show_viewport = False
    bpy.context.view_layer.update()
    ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    pos = [v.co.copy() for v in ev.data.vertices]
    assert len(pos) == len(body.data.vertices) == 13380
    for m in list(body.modifiers)[1:]:
        m.show_viewport = True
    mat = armory.surface("Gloves · smoked hide", (0.094, 0.034, 0.016), 0, 0.51)
    body.data.materials.append(mat)
    hide = []
    paint = set()
    for i, v in enumerate(body.data.vertices):
        groups = {body.vertex_groups[g.group].name: g.weight for g in v.groups if g.weight > 0.04}
        p = pos[i]
        wrist = None
        for side in ("_l", "_r"):
            fore = rig.pose.bones["lowerarm" + side]
            if (
                (p - fore.tail).length < 0.26
                and abs(p.x) > 0.19
                and (p - fore.tail).dot(fore.vector.normalized()) > -0.036
            ):
                wrist = side
        if wrist:
            if (
                not female
                or wrist == "_r"
                and not any(
                    k.startswith(("thumb_03", "index_03", "middle_03", "ring_03", "pinky_03"))
                    for k in groups
                )
            ):
                paint.add(i)
        elif p.z < (1.38 if female else 1.5) or abs(p.x) > 0.124:
            hide.append(i)
    for f in body.data.polygons:
        if sum(i in paint for i in f.vertices) >= 2:
            f.material_index = len(body.data.materials) - 1
    if dressed:
        group = body.vertex_groups.new(name="Field uniform · concealed")
        group.add(hide, 1.0, "REPLACE")
        mask = body.modifiers["Tailoring · lining"]
        mask.vertex_group = group.name
        mask.invert_vertex_group = True
        mask.threshold = 0.5


def attach(objects, rig):
    # Bone parenting keeps the new parts editable, and the source bind intact.
    for o in objects:
        bone = o.get("joint") or (o.name.split(" | ")[1] if o.name.startswith("Lower | ") else "spine_03")
        b = rig.pose.bones[bone]
        tail = b.matrix.copy()
        tail.translation = b.tail
        assert not o.parent, o.name
        o.parent = rig
        o.parent_type = "BONE"
        o.parent_bone = bone
        o.matrix_parent_inverse = (rig.matrix_world @ tail).inverted()
    bpy.context.view_layer.update()
