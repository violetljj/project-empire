"""Keep the hands open for transport. Stage valid sockets separately from the print pose."""

from math import cos, sin
import json
import bpy
import numpy as np
from mathutils import Vector as V
from regalia import Forge, seq, Y, Z, angles
from inlay import put
from extract import extract
from inspect_guard import read


def broadcloth(r, d, rig):
    f = Forge()
    if r.part == "captive":
        from movement import WRISTS, restraint

        # Both cuffs are constructed around the posed wrist axes, not a
        # single guessed cylinder translated to the character's origin.
        for sign in (1, -1):
            p = V(WRISTS[sign])
            limb, _, fore, _ = restraint(sign)
            direction = (p - V(fore(limb[1]))).normalized()
            x = direction.orthogonal().normalized()
            y = direction.cross(x)
            for j in (-1, 0, 1):
                f.pipe(
                    [
                        p + direction * (j * 0.011 - 0.009) + 0.047 * (x * cos(t) + y * sin(t))
                        for t in angles(48)
                    ],
                    0.0069,
                    d.flax,
                    True,
                    9,
                )
        a, b = map(V, (WRISTS[-1], WRISTS[1]))
        for s in (-1, 1):
            f.pipe(
                [
                    a.lerp(b, t)
                    - Y * 0.023
                    - Z * (0.047 + 0.032 * sin(3.14159 * t) + 0.004 * s * cos(7 * t))
                    for t in seq(36)
                ],
                0.0055,
                d.leather,
            )
        f.pipe([a.lerp(b, t) + Z * (0.047 + 0.007 * sin(t * 7)) for t in seq(26)], 0.0061, d.flax)
        put(f, "Binding", "spine_03")
    else:
        # Suede strip over the near shoulder, padded where the hod lands.
        f.panel(
            [
                [
                    V((0.116 + 0.052 * u, -0.21 * cos(a) - 0.02, 1.333 + 0.174 * sin(a) - u * u * 0.021))
                    for u in seq(18, -1, 1)
                ]
                for a in seq(32, 0, 3.14159)
            ],
            d.leather,
            False,
        )
        put(f, "Pad", "spine_03", 0.006)


def to_civic(path, key):
    for ext in ("npz", "json"):
        (path / (key + "Source." + ext)).replace(path / ("CivicSource." + ext))


def show_bound(scene, stage, folder, key):
    # Evaluate the resting pose on the high-detail source. The full bone
    # source and editable clothing are kept in the file, in a second view.
    from movement import Kneel
    from sun_stage import theatre
    from codex_sun import roll
    from poly_tags import civic

    parts = json.loads((stage / "CivicSource.json").read_bytes())
    h = np.load(stage / "CivicSource.npz")
    pos = np.concatenate([h["p" + str(j)] for j in range(len(parts))])
    normal = np.concatenate([h["n" + str(j)] for j in range(len(parts))])
    groups = np.concatenate(
        [np.full(len(h["p" + str(j)]), civic(name, bone)) for j, (name, bone, _) in enumerate(parts)]
    )
    p, _ = Kneel.pose(pos, normal, groups, "Civic", "idle", 0.0)
    first = 0
    col = bpy.data.collections.new("展示 · 跪姿")
    scene.collection.children.link(col)
    for j, (name, _, _) in enumerate(parts):
        o = scene.objects[name]
        o.hide_render = True
        o.hide_set(True)
        end = first + len(h["p" + str(j)])
        mesh = bpy.data.meshes.new("Pose / " + name)
        mesh.from_pydata(p[first:end].tolist(), [], h["t" + str(j)].tolist())
        for m in o.data.materials:
            mesh.materials.append(m)
        mesh.polygons.foreach_set("material_index", h["m" + str(j)])
        mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), bool))
        if name == "M.Body":
            glaze = mesh.color_attributes.new(name="Glaze", type="FLOAT_COLOR", domain="POINT")
            glaze.data.foreach_set(
                "color", np.column_stack([h["skin"], np.ones(end - first)]).astype("f").ravel()
            )
        mesh.update()
        col.objects.link(bpy.data.objects.new("Pose / " + name, mesh))
        first = end
    theatre(scene, roll[key], folder / (key + "Front.png"))
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / (key + ".blend")), compress=True)
    bpy.ops.render.render(write_still=True)


def hands(folder, stage, key, r, rig):
    scene = bpy.context.scene
    if r.part == "captive":
        bpy.ops.wm.save_as_mainfile(filepath=str(stage / (key + ".blend")), compress=True)
        extract(stage, stage, key)
        to_civic(stage, key)
        show_bound(bpy.context.scene, stage, folder, key)
        return
    # Obtain flexion from the fitted V2 grip, then transfer the same local
    # finger quaternions to this character without moving the elbow or thumb axis.
    for o in scene.objects:
        if o.parent_bone == "prop_r":
            o.hide_set(True)
            o.hide_render = True
    model = folder / (key + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=str(model), compress=True)
    bpy.ops.render.render(write_still=True)
    body = bpy.data.objects["M.Body"].evaluated_get(bpy.context.evaluated_depsgraph_get())
    opened = read(body.data.vertices, "co", 3)
    normals = read(body.data.vertices, "normal", 3)
    import levy, grasp, foregrip

    _, source, p, axis = levy.pose(folder.parent / "Form2")
    p += axis.cross(V((1, 0.21, 0))).normalized() * 0.00187
    grasp.close("Levy", source, "r", p, axis)
    foregrip.fit("Levy")
    bank = {
        b.name: b.matrix_basis.copy()
        for b in source.pose.bones
        if b.name.endswith("_r") and b.name.startswith(("index_", "middle_", "ring_", "pinky_", "thumb_"))
    }
    assert len(bank) == 15
    bpy.ops.wm.open_mainfile(filepath=str(model))
    rig = bpy.data.objects["M.Rig"]
    for name, m in bank.items():
        rig.pose.bones[name].matrix_basis = m
    for obj in bpy.context.scene.objects:
        if obj.parent_bone == "prop_r":
            obj.hide_render = False
            obj.hide_set(False)
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(stage / (key + ".blend")), compress=True)
    extract(stage, stage, key)
    to_civic(stage, key)
    parts = json.loads((stage / "CivicSource.json").read_bytes())
    index = next(i for i, e in enumerate(parts) if e[0] == "M.Body")
    closed = np.load(stage / "CivicSource.npz")["p" + str(index)]
    mask = (closed[:, 0] < -0.18) & (closed[:, 2] < 1.1)
    assert np.max(np.linalg.norm((opened - closed)[~mask], axis=1)) < 0.001
    np.savez(stage / "Open.npz", p=closed[mask], d=(opened - closed)[mask], n=normals[mask])
