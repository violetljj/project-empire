"""Compare fitted V2 male statures. Never overwrite the reference rig.

blender -b --factory-startup --python-exit-code 1 -P stature.py -- M.blend OUTPUT [--proof]
"""
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector, Matrix


def fit(points, extra):
    # Rest space: standing, arms down and out. Preserve the full head,
    # boot last and closed grip dimensions. Move all fingers as a block.
    p = np.array(points, dtype=float)
    x, y, z = p.T.copy()
    level = np.interp(z, [0.09, 0.52, 0.96, 1.10, 1.43, 1.52], [0., .28, .60, .69, .95, 1.])
    arm = np.clip((abs(x) - .220) / .071, 0., 1.) * np.clip((z - .88) / .09, 0., 1.)
    reach = np.interp(abs(x), [.19, .365, .486], [0., .50, 1.])
    # Broad clavicles, tapered to zero at neck and belt.
    chest = np.interp(z, [1.035, 1.37, 1.445, 1.52], [0., 1., 1., 0.])
    chest *= np.clip((abs(x) - .052) / .14, 0., 1.)
    p[:, 0] += np.sign(x) * extra * (chest * .15 * (1. - arm) + arm * (.15 + .24 * reach))
    p[:, 1] -= arm * extra * np.maximum(0., reach - .5) * .33
    p[:, 2] += extra * ((1. - arm) * level + arm * (.95 - .29 * reach))
    return p


def resize(scene, rig, cm):
    delta = cm * .01 - 1.78
    for obj in scene.objects:
        if obj.type != "MESH":
            continue
        assert obj.parent == rig and obj.matrix_basis == Matrix.Identity(4)
        mesh = obj.data
        arrays = [mesh.vertices]
        if mesh.shape_keys:
            arrays.extend(k.data for k in mesh.shape_keys.key_blocks)
        for a in arrays:
            data = np.empty(3 * len(a), dtype="f")
            a.foreach_get("co", data)
            a.foreach_set("co", fit(data.reshape(-1, 3), delta).astype("f").ravel())
        mesh.update()
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for bone in rig.data.edit_bones:
        bone.head, bone.tail = fit([bone.head, bone.tail], delta)
    bpy.ops.object.mode_set(mode="OBJECT")
    rig["Height_cm"] = float(cm)
    for curve in rig.animation_data.drivers:
        if curve.data_path == "scale":
            curve.driver.expression = f"stature / {float(cm)}"
    bpy.context.view_layer.update()


def generate(master, folder, proof):
    folder.mkdir(parents=True, exist_ok=True)
    for cm in [178, 185, 190]:
        path = (folder / f"M-{cm}.blend").resolve()
        if path == master:
            raise ValueError("Use a separate output directory")
        bpy.ops.wm.open_mainfile(filepath=str(master))
        scene = bpy.context.scene
        rig = bpy.data.objects["M.Rig"]
        assert rig["Height_cm"] == 178. and len(rig.data.bones) == 58
        if cm != 178:
            resize(scene, rig, cm)
        body = bpy.data.objects["M.Body"]
        top = max(v.co.z for v in body.data.vertices)
        assert abs(top * 100 - cm) < .1 and len(body.data.vertices) == 13380
        for frame in [91, 61, 31, 1]:
            scene.frame_set(frame)
            assert all(np.isfinite(b.matrix).all() for b in rig.pose.bones)
            assert abs(rig.scale.x - 1) < 1e-5
        print("STATURE", cm, top, rig.data.bones["thigh_l"].head_local.z, flush=True)
        if cm != 178:
            bpy.context.preferences.filepaths.save_version = 0
            bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)
        if proof:
            camera = scene.camera
            camera.location = Vector((.55, -6., .98))
            camera.rotation_euler = (Vector((0., 0., .98)) - camera.location).to_track_quat("-Z","Y").to_euler()
            camera.data.ortho_scale = 2.04
            scene.render.resolution_x, scene.render.resolution_y = 470, 1110
            scene.cycles.samples = 8
            scene.render.filepath = str(folder / f"M-{cm}.png")
            bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    generate(Path(args[0]).resolve(), Path(args[1]).resolve(), "--proof" in args)
