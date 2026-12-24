"""Pose evaluated high surfaces with the exact rider matrices used in the VAT.
Call only after extracting the bind master; reload the native source for each pose.
"""

import bpy
import numpy as np


def strike(pose, clip="attack", t=0.49):
    graph = bpy.context.evaluated_depsgraph_get()
    models = []
    for obj in list(bpy.context.scene.objects):
        if obj.type != "MESH" or obj.hide_render:
            continue
        mesh = bpy.data.meshes.new_from_object(
            obj.evaluated_get(graph), depsgraph=graph
        )
        mesh.transform(obj.matrix_world)
        p = np.empty((len(mesh.vertices), 3), "f")
        n = np.empty_like(p)
        mesh.vertices.foreach_get("co", p.ravel())
        mesh.vertices.foreach_get("normal", n.ravel())
        labels = np.full(len(p), obj.name, dtype="U64")
        if obj.name == "M.Body":
            labels[p[:, 2] > 2.25] = "Armet • Face"
        if obj.name in ("Iris", "Brow"):
            labels[:] = "Armet • Face"
        models.append((obj, mesh, p, n, labels))
    p, n, labels = [np.concatenate(data) for data in list(zip(*models))[2:]]
    points, _ = pose(p, n, labels, "Knight", clip, t)
    offset = 0
    for obj, mesh, p, n, labels in models:
        mesh.vertices.foreach_set(
            "co", np.ascontiguousarray(points[offset : offset + len(p)], "f").ravel()
        )
        offset += len(p)
        mesh.update()
        prop = bpy.data.objects.new("Review • " + obj.name, mesh)
        bpy.context.scene.collection.objects.link(prop)
        obj.hide_render = True
        obj.hide_set(True)
    bpy.context.view_layer.update()
