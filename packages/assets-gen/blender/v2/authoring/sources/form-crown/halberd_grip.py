"""Pose the free hand a second time on the same cage; retain the correspondence."""

import numpy as np


def fitted(stage):
    import bpy
    from fitting import pose
    from mathutils import Vector

    rig = bpy.data.objects["M.Rig"]
    body = bpy.data.objects["M.Body"]

    def sample():
        ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        m = ev.data
        p, n = [np.empty((len(m.vertices), 3), dtype="f") for i in range(2)]
        m.vertices.foreach_get("co", p.ravel())
        m.vertices.foreach_get("normal", n.ravel())
        f = np.empty((len(m.loop_triangles), 3), dtype="i")
        m.loop_triangles.foreach_get("vertices", f.ravel())
        return p, n, f

    p, _, f = sample()
    open_frame = np.array(rig.pose.bones["hand_l"].matrix.to_3x3())
    # The left-handed fitter uses the left index-to-pinky direction and
    # closes the joints progressively; the palm offset here is the male size.
    pose(rig, True)
    center = rig.pose.bones["middle_01_l"].head + Vector((-0.03, 0.012, 0.003))
    wrist = rig.pose.bones["hand_l"]
    target, axis, closed = sample()
    assert closed.shape == f.shape and target.shape == p.shape
    # Project only on the left palm. Stay away from any adjoining jacket.
    ids = f[(p[f, 0].min(1) > 0.19) & (p[f, 2].max(1) < 1.03)]
    # Record the two posed triangles; the final cage is generated later.
    orientation = np.array(wrist.matrix.to_3x3()) @ open_frame.T
    np.savez(
        stage / "Grip.npz",
        current=p,
        closed=target - np.array(center),
        axis=axis,
        faces=ids,
        wrist=np.array(wrist.head - center),
        orientation=orientation,
    )


def bind(stage):
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    from mathutils.geometry import barycentric_transform

    with np.load(stage / "Grip.npz") as src, np.load(stage / "Spear.npz") as cage:
        p, closed, axis, ids = [src[k] for k in ["current", "closed", "axis", "faces"]]
        bm = BVHTree.FromPolygons(p.tolist(), ids.tolist(), all_triangles=True)
        xyz = []
        normals = []
        for v in cage["p"][cage["groups"] == "hand_l"]:
            q, _, i, dist = bm.find_nearest(v)
            assert dist < 0.008, (dist, v)
            tri = ids[i]

            def transfer(field, tri=tri, q=q):
                return np.array(barycentric_transform(q, *map(Vector, p[tri]), *map(Vector, field[tri])))

            xyz.append(transfer(closed))
            normals.append(transfer(axis))
        np.savez(
            stage / "Hand.npz", xyz=xyz, normals=normals, orientation=src["orientation"], wrist=src["wrist"]
        )
