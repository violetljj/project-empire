"""Standing levy in blue, derived from the M pattern. Entry: build(form_directory)."""

from math import cos, pi, radians, sin

import bpy
import fitting
from greaves_craft import Panel, interval
from levy_mantle import bonnet, curls, mantle
from levy_tailor import Homespun, arms, circle, leggings, pourpoint
from mathutils import Matrix
from mathutils import Vector as V


def pose(base):
    body, rig, h = fitting.prepare(base, "M")
    morph = body.data.shape_keys.key_blocks
    morph["power"].value = 0.174
    morph["lean"].value = 0.46
    bpy.context.view_layer.update()
    bones = rig.pose.bones
    hand = bones["hand_r"]
    local = hand.matrix.inverted() @ h
    axis = V((0.49, -0.524, 0.734)).normalized()
    fitting.aim(bones["upperarm_r"], (-0.223, 0.18, -1))
    fitting.aim(bones["lowerarm_r"], (-0.185, -0.516, -1))
    across = bones["index_01_r"].head - bones["pinky_01_r"].head

    def frame(y, z):
        x = y.cross(z).normalized()
        return Matrix((x, z.cross(x), z)).transposed()

    origin = frame(bones["middle_01_r"].head - hand.head, across.normalized())
    target = frame(V((-0.18, -1, -0.6)), axis)
    hand.matrix = (
        Matrix.Translation(hand.head) @ (target @ origin.inverted() @ hand.matrix.to_3x3()).to_4x4()
    )
    bpy.context.view_layer.update()
    # Keep both forearms, hands, face and neck visible; never delete the original body topology.
    for key in ["M.Tailoring", "M.Finish", "Chestnut | flow"]:
        ob = bpy.data.objects[key]
        ob.hide_set(True)
        ob.hide_render = True
    for m in list(body.modifiers)[1:]:
        m.show_viewport = False
    bpy.context.view_layer.update()
    ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    assert len(ev.data.vertices) == len(body.data.vertices) == 13380
    concealed = []
    for v in ev.data.vertices:
        x, _y, z = v.co
        if not (z > 1.493 and abs(x) < 0.129 or abs(x) > 0.19 and z < 1.182 and z > 0.718):
            concealed.append(v.index)
    group = body.vertex_groups.new(name="Levy · concealed")
    group.add(concealed, 1, "REPLACE")
    mask = body.modifiers["Tailoring · lining"]
    mask.vertex_group = group.name
    mask.invert_vertex_group = True
    mask.threshold = 0.5
    for m in list(body.modifiers)[1:]:
        m.show_viewport = True
    bpy.context.view_layer.update()
    return body, rig, hand.matrix @ local, axis


def axe(d, h, axis):
    p = Panel("prop_r", "Woodcutter's hatchet")
    out = axis.cross(V((1, 0.21, 0))).normalized()
    edge = out.cross(axis)

    def point(z, u, v):
        return 100 * h + axis * z + edge * u + out * v

    section = [
        (-39, 1.41),
        (-38.67, 1.55),
        (-30, 1.62),
        (-28, 1.51),
        (-14, 1.51),
        (-6, 1.239),
        (5, 1.232),
        (5.8, 1.236),
        (9.53, 1.67),
        (11, 1.91),
        (11.8, 1.78),
        (11.99, 1.45),
    ]

    def stave(a, z, r):
        u = (0.51 * sin(0.131 * z) + 1.06 * (z / 39) ** 2) * min(1, max(0, (abs(z) - 6) / 17))
        return point(z, u + r * cos(a), r * 0.99 * sin(a))

    p.surface(d.oil, [[stave(a, z, r) for a in circle(26)] for z, r in section], True, True)
    for a in circle(14):
        p.pipe(d.hide, [stave(a + 0.083 * sin(z * 0.31), z, r + 0.017) for z, r in section], 0.042, 4)
    for z0 in [-28.67, -27.9, 9.76]:
        p.surface(
            d.dark,
            [
                [stave(a, z0 + dz, r) for a in circle(22)]
                for dz, r in [(0, 1.54), (0.16, 1.76), (0.48, 1.76), (0.65, 1.57)]
            ],
            True,
        )
    # Copper tack in the haft and a short wrapped keeper beneath the free fingers.
    for i in range(3):
        p.pipe(
            d.dark, [stave(a, -6.24 - 0.85 * i + 0.16 * cos(a), 1.43) for a in circle(26)], 0.197, 7, True
        )
    p.stud(d.gold, stave(-pi * 0.5, 7.6, 1.53), 0.34)
    p.finish()
    p = Panel("prop_r", "Forged eye")
    coords = [
        (-38.17, 1.67),
        (-37.91, 2.21),
        (-37.7, 2.41),
        (-30.56, 2.41),
        (-30.37, 2.21),
        (-30.13, 1.66),
    ]
    p.surface(
        d.steel,
        [[point(z, 1.11 + r * cos(a), r * sin(a) * 0.91) for a in circle(26)] for z, r in coords],
        True,
        True,
    )
    for z, r in [coords[1], coords[-2]]:
        p.pipe(
            d.edge,
            [point(z, 1.11 + r * cos(a), r * 0.9 * sin(a)) for a in circle(26)],
            0.103,
            closed=True,
        )
    p.finish()
    p = Panel("prop_r", "Hewing edge")

    def profile(t):
        x = 1.1 + t * 12.9
        lower = -38.02 - 4.26 * t**1.34
        upper = -30.34 + 3.66 * t**2.7
        depth = 1.72 * (1 - t) ** 0.82 + 0.081

        def blade(v, w):
            return point(lower + (upper - lower) * v, x + 1.36 * sin(v * pi) * t, depth * w)

        return [blade(v, k) for k in [1, -1] for v in (interval(14, 1, 0) if k < 0 else interval(14))]

    p.surface(d.steel, [profile(t) for t in interval(17, 0, 0.86)], True, True)
    p.surface(d.edge, [profile(t) for t in interval(4, 0.86, 1)], True, True)
    p.finish()


def build(base):
    body, rig, h, axis = pose(base)
    initial = set(bpy.context.scene.objects)
    d = Homespun()
    pourpoint(d)
    for s, side in [(1, "_l"), (-1, "_r")]:
        arms(d, rig, s, side)
        leggings(d, rig, s, side)
    mantle(d)
    bonnet(d)
    curls()
    import grasp

    h += axis.cross(V((1, 0.21, 0))).normalized() * 0.00187
    grasp.close("Levy", rig, "r", h, axis)
    axe(d, h.copy(), axis)
    parts = [o for o in bpy.context.scene.objects if o not in initial]
    group = bpy.data.collections.new("Levy • local militia")
    bpy.context.scene.collection.children.link(group)
    for o in parts:
        for old in list(o.users_collection):
            old.objects.unlink(o)
        group.objects.link(o)
    fitting.attach(parts, rig)
    head = rig.pose.bones["head"]
    q = Matrix.Rotation(radians(11), 4, "Z") @ Matrix.Rotation(radians(-3), 4, "X")
    head.matrix = Matrix.Translation(head.head) @ q @ head.matrix.to_3x3().to_4x4()
    bpy.context.view_layer.update()
    return body, rig
