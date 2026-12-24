"""Capture the closed and releasing glove on the identical subdivided rig topology."""

import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
from gunner_stations import GRIP, REST


def release(master, stage):
    bpy.ops.wm.open_mainfile(filepath=str(master))
    rig = bpy.data.objects["M.Rig"]
    body = bpy.data.objects["M.Body"]
    bones = rig.pose.bones

    def evaluated():
        ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        vs = ev.data.vertices
        p = np.empty((len(vs), 3), "f")
        n = np.empty_like(p)
        vs.foreach_get("co", p.ravel())
        vs.foreach_get("normal", n.ravel())
        return p, n

    p, n = evaluated()
    axis = Vector(REST[:, 2])
    for digit in ["index", "middle", "ring", "pinky", "thumb"]:
        prev = 0
        turns = [0.23, 0.5, 0.92] if digit == "thumb" else [-0.37, -0.74, -1.19]
        for j, a in enumerate(turns, 1):
            bone = bones[digit + "_0" + str(j) + "_r"]
            r = Matrix.Rotation(a - prev, 4, axis)
            bone.matrix = Matrix.Translation(bone.head) @ r @ bone.matrix.to_3x3().to_4x4()
            bpy.context.view_layer.update()
            prev = a
    q, m = evaluated()
    ix = np.flatnonzero(np.linalg.norm(p - GRIP, axis=1) < 0.16)
    tree = KDTree(len(ix))
    for k in ix:
        tree.insert(p[k], int(k))
    tree.balance()
    with np.load(stage / "Gunner.npz") as mesh:
        g, h = mesh["groups"], mesh["p"]
    low = np.flatnonzero((g == "M.Body") & (h[:, 2] < 1.464) & (h[:, 0] < -0.047))
    nearest = np.array([tree.find(h[i])[1] for i in low])
    np.savez(stage / "Release.npz", idx=low, delta=(q - p)[nearest], norm=(m - n)[nearest])
    print("Glove landmarks", len(low), flush=True)


if __name__ == "__main__":
    import sys

    release(Path(sys.argv[-2]), Path(sys.argv[-1]))
