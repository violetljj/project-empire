"""Send only dressed, evaluated surfaces to the offline viewer; no author rig needed."""

import base64
import json
import numpy as np
import bpy
from scaffold import OUT, PROFILES


def binary(data, dtype):
    return base64.b64encode(np.array(data).astype(dtype).tobytes()).decode("ascii")


def read(objs, full=False):
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    points, indices, colors = [], [], []
    n = 0
    for obj in objs:
        ev = obj.evaluated_get(graph)
        mesh = ev.data
        xyz = np.empty((len(mesh.vertices), 3), "f")
        mesh.vertices.foreach_get("co", xyz.ravel())
        points.append(xyz)
        if not full:
            continue
        tri = np.empty((len(mesh.loop_triangles), 3), "i")
        mesh.loop_triangles.foreach_get("vertices", tri.ravel())
        indices.append(tri + n)
        n += len(xyz)
        attr = mesh.color_attributes.get("Glaze")
        if attr:
            rgba = np.empty((len(xyz), 4), "f")
            attr.data.foreach_get("color", rgba.ravel())
            colors.append(rgba[:, :3])
        else:
            palette = np.array([m.diffuse_color[:3] for m in mesh.materials])
            mi = np.empty(len(tri), "i")
            mesh.loop_triangles.foreach_get("material_index", mi)
            rgb = np.zeros_like(xyz)
            for col in tri.T:
                np.add.at(rgb, col, palette[mi])
            colors.append(rgb / np.maximum(1, np.bincount(tri.ravel(), minlength=len(xyz)))[:, None])
    p = np.concatenate(points)
    if not full:
        return p
    return p, np.concatenate(indices), np.concatenate(colors)


def export(body, rig, parts, sex):
    directory = OUT / "data"
    directory.mkdir(exist_ok=True)
    scene = bpy.context.scene
    keys = body.data.shape_keys.key_blocks
    meshes = [body] + parts
    assert any(m.type == "MASK" and m.show_viewport for m in body.modifiers)
    assert any(o.data.shape_keys is not None for o in parts)
    for i, frame in enumerate((1, 31, 61)):
        scene.frame_set(frame)
        p, t, c = read(meshes, True)
        assert t.max() < len(p) and np.isfinite(p).all() and abs(p[:, 2].min()) < 0.007
        bones = [[tuple(b.head), tuple(b.tail)] for b in rig.pose.bones if b.bone.use_deform]
        deltas = []
        for profile in PROFILES:
            key = keys[profile]
            key.value = 1.0
            body.data.update()
            scene.frame_set(frame)
            shifted = read(meshes)
            key.value = 0.0
            diff = shifted - p
            assert np.isfinite(diff).all() and 0.003 < abs(diff).max() < 0.19
            deltas.append(binary(np.rint(diff * 1e5), "<i2"))
        code = sex + str(i)
        data = dict(
            p=binary(p, "<f4"),
            t=binary(t, "<u4"),
            bones=bones,
            c=binary(np.rint(255 * np.clip(c, 0, 1) ** (1 / 2.2)), "u1"),
            shapes=deltas,
        )
        file = directory / (code + ".js")
        file.write_text(
            "window.models['" + code + "']=" + json.dumps(data, separators=(",", ":")) + ";",
            encoding="utf8",
        )
        print("web", code, len(p), len(t), file.stat().st_size, flush=True)
    scene.frame_set(1)
