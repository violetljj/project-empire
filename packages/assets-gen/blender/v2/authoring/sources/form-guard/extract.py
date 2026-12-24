"""Extract the evaluated, visible V2 costume by semantic part before retopology."""

import json
import sys
from pathlib import Path

import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from inspect_guard import read


def extract(root, out, role):
    bpy.ops.wm.open_mainfile(filepath=str(root / (role + ".blend")))
    # Keep the original outer sheets; artificial liners at sub-millimetre
    # spacing block edge collapses. The pennant remains double-faced.
    for obj in bpy.context.scene.objects:
        if not obj.name.startswith("Spear"):
            for mod in obj.modifiers:
                if mod.type == "SOLIDIFY":
                    mod.show_viewport = False
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    files = []
    data = {}
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or obj.hide_render:
            continue
        ev = obj.evaluated_get(graph)
        m = ev.data
        t = read(m.loop_triangles, "vertices", 3, "i")
        ind = read(m.loop_triangles, "material_index", 1, "i").ravel()
        world = np.array(ev.matrix_world, dtype="f")
        p = read(m.vertices, "co", 3) @ world[:3, :3].T + world[:3, 3]
        n = read(m.vertices, "normal", 3) @ world[:3, :3].T
        palette = []
        for mat in m.materials:
            bs = mat.node_tree.nodes.get("Principled BSDF") if mat.node_tree else None
            rough, metal = (
                [bs.inputs[k].default_value for k in ("Roughness", "Metallic")] if bs else (0.55, 0)
            )
            palette.append([mat.name, *mat.diffuse_color[:3], rough, metal])
        j = str(len(files))
        files.append([obj.name, obj.parent_bone, palette])
        for k, arr in [("p", p), ("n", n), ("t", t), ("m", ind)]:
            data[k + j] = arr
        if obj.name.endswith(".Body"):
            data["skin"] = read(m.color_attributes["Glaze"].data, "color", 4)[:, :3]
    out.mkdir(exist_ok=True, parents=True)
    np.savez(out / (role + "Source.npz"), **data)
    (out / (role + "Source.json")).write_text(json.dumps(files, ensure_ascii=False), encoding="utf8")
    if role == "Spear":
        from spear_cast import fitted

        fitted(out)


if __name__ == "__main__":
    root, out = map(Path, sys.argv[sys.argv.index("--") + 1 :])
    for role in ["Spear", "Archer"]:
        extract(root, out, role)
