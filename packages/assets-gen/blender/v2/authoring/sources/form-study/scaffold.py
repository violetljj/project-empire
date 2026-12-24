"""Construct a matched rest rig and a UV-preserving all-quad edit cage."""

import os
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

import sculpt

OUT = Path(os.environ["FORM_OUT"])
INPUTS = Path(os.environ.get("FORM_INPUTS", str(Path(__file__).with_name("inputs"))))
PROFILES = ("power", "lean", "stout", "veteran")


def ramp(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def shape(xyz, h):
    v = xyz.copy()
    t = ramp((v[..., 2] / h - 0.835) / 0.032)
    v[..., 2] += (v[..., 2] - h) * 0.055 * t
    v[..., 0] *= 1.0 + 0.057 * t
    v[..., 1] += (v[..., 1] + 0.052) * 0.045 * t
    return v


def stoop(points, h):
    offset = np.zeros_like(points)
    t = ramp((points[:, 2] / h - 0.63) / 0.244)
    offset[:, 1] = -0.043 * t
    offset[:, 2] = -0.012 * t
    return offset


def carry_head(body, objs):
    h = max(v.co.z for v in body.data.vertices)
    keys = body.data.shape_keys
    for obj in objs:
        obj.shape_key_add(name="Basis")
        attr = obj.shape_key_add(name="veteran", from_mix=False)
        p = np.array([v.co[:] for v in obj.data.vertices])
        attr.data.foreach_set("co", (p + stoop(p, h)).astype("f").ravel())
        d = attr.driver_add("value").driver
        d.type = "AVERAGE"
        ref = d.variables.new().targets[0]
        ref.id_type = "KEY"
        ref.id = keys
        ref.data_path = keys.key_blocks["veteran"].path_from_id("value")


def build(sex, *, edition=1):
    female = sex == "F"
    source = np.load(INPUTS / (sex + "-base.npz"))
    v = source["v"]
    h = float(v[:, 2].max())
    neutral = sculpt.planes(shape(v, h), female)
    if edition == 2:
        from relief import cut

        neutral = cut(neutral, female)

    def form(style):
        vertices = sculpt.volume(neutral, source, female, style)
        if edition == 2:
            import anatomy

            return anatomy.refine(vertices, source, female, style)
        return vertices

    points = form("base")
    assert (source["counts"] == 4).all()
    data = bpy.data.meshes.new(sex + ".Cage")
    data.from_pydata(points.tolist(), [], source["faces"].reshape(-1, 4).tolist())
    data.uv_layers.new(name="Skin").data.foreach_set("uv", source["uv"].astype("f").ravel())
    data.polygons.foreach_set("use_smooth", np.ones(len(data.polygons), dtype=bool))
    body = bpy.data.objects.new(sex + ".Body", data)
    bpy.context.collection.objects.link(body)
    arm = bpy.data.armatures.new(sex + ".Bones")
    rig = bpy.data.objects.new(sex + ".Rig", arm)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    names = source["names"].tolist()
    bones = [arm.edit_bones.new(n) for n in names]
    for bone, p, parent, n in zip(bones, shape(source["joints"], h), source["parents"], source["normals"]):
        bone.head, bone.tail = p
        bone.align_roll(Vector(n))
        if parent >= 0:
            bone.parent = bones[parent]
        bone.use_deform = bone.name != "Root"
    bpy.ops.object.mode_set(mode="OBJECT")
    weights = source["weights"]
    weights /= weights.sum(1, keepdims=True)
    for name, col in zip(names, weights.T):
        group = body.vertex_groups.new(name=name)
        for i in np.flatnonzero(col):
            group.add([int(i)], float(col[i]), "REPLACE")
    body.parent = rig
    body.shape_key_add(name="Basis")
    # Retain the shared grip, eye position, sole and face for all wardrobe profiles.
    blend = (1.0 - ramp((v[:, 2] / h - 0.81) / 0.045)) * ramp((v[:, 2] / h - 0.04) / 0.07)
    blend *= 1.0 - ramp((abs(v[:, 0]) / h - 0.202) / 0.055)
    for name in PROFILES:
        other = np.load(INPUTS / (sex + "-" + name + ".npz"))["v"]
        target = form(name)
        target += (other - v) * blend[:, None] * (0.54 if name == "veteran" else 1.15)
        if name == "veteran":
            # Round the back and project the chin, not a uniform shrink of the figure.
            target += stoop(points, h)
            x, y, z = points.T
            target[:, 2] -= 0.003 * np.exp(
                -(
                    ((abs(x) - 0.042) / 0.026) ** 2
                    + ((y + 0.117) / 0.037) ** 2
                    + ((z - points[494, 2]) / 0.031) ** 2
                )
            )
        key = body.shape_key_add(name=name, from_mix=False)
        key.value = 0.0
        key.data.foreach_set("co", target.astype("f").ravel())
    bind = body.modifiers.new("Motion", "ARMATURE")
    bind.object = rig
    bind.use_deform_preserve_volume = True
    arm.display_type = "STICK"
    bpy.context.view_layer.update()
    return body, rig
