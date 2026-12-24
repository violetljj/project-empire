"""Split reins: run both leathers on the outside of the neck.
The chanfron, crest of the withers and fist are three independent anchors.
"""

import numpy as np
from hussar_stations import REIN
from motion_math import V, unit

NAMES = {-1: "Bridle • Off trace", 1: "Bridle • Near trace"}


def path(s, a=None):
    bit = V([s * 0.09181, -1.33113, 1.63645])
    grip = REIN + V([0, 0, s * 0.052])
    if a is None:
        space = lambda x: x
        slack = 0.0
    else:
        bit = a.muzzle(bit)
        grip = a.reins(grip)
        space = a.back
        slack = 0.012 * np.sin(a.c) - 0.016 * a.hit
    x = V(
        [
            bit,
            0.63 * bit + 0.37 * space(V([s * 0.339, -0.787, 1.542 + slack])),
            space(V([s * 0.253, -0.93, 1.589 + slack])),
            space(V([s * 0.296, -0.756, 1.648 + slack])),
        ]
    )
    if s < 0:
        # Cross the mane in the saddle notch, well behind the moving crest.
        y = V(
            [
                space(V(v))
                for v in [[-0.217, -0.614, 1.738], [-0.127, -0.517, 1.806], [-0.022, -0.463, 1.836]]
            ]
        )
        z = (
            0.55 * y[-1] + 0.45 * grip + space.r @ V([0, 0, 0.013])
            if a
            else 0.55 * y[-1] + 0.45 * grip + V([0, 0, 0.013])
        )
        controls = np.vstack((x, y, z, grip))
    else:
        # The second rein folds over the index finger.
        bend = grip + (a.reins.r if a else np.eye(3)) @ V([0.024, -0.052, 0.018])
        controls = np.vstack(
            (
                x,
                space(V([0.269, -0.648, 1.753])),
                0.47 * space(V([0.217, -0.612, 1.828])) + 0.53 * bend,
                bend,
                grip,
            )
        )
    d = np.gradient(controls, axis=0)
    f = np.linspace(0, len(controls) - 1, 81)
    k = np.minimum(f.astype(int), len(controls) - 2)
    t = (f - k)[:, None]
    curve = (
        controls[k]
        + (controls[k + 1] - controls[k]) * t * t * (3 - 2 * t)
        + t * (1 - t) * ((1 - t) * d[k] - t * d[k + 1])
    )
    tangent = unit(np.gradient(curve, axis=0))
    across = unit(np.cross(tangent, np.array([0.0, 0.0, 1.0])))
    up = np.cross(across, tangent)
    return curve, np.stack([tangent, across, up], axis=1)


def replace(sc):
    import bmesh
    from mathutils import Vector
    from regalia import Forge, angles, cloth

    # Keep the bridle's cheek pieces, bit rings and knot at the hand.
    ob = next(o for o in sc.objects if o.name.startswith("Bridle • curb") and not o.hide_render)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    seen = set()
    remove = []
    for vert in bm.verts:
        if vert in seen:
            continue
        group = {vert}
        stack = [vert]
        while stack:
            v = stack.pop()
            for e in v.link_edges:
                u = e.other_vert(v)
                if u not in group:
                    group.add(u)
                    stack.append(u)
        seen.update(group)
        p = np.array([v.co[:] for v in group])
        stud = p[:, 2].max() < 1.646 and p[:, 1].min() > -1.30 and p[:, 1].max() < -1.25
        if np.ptp(p[:, 1]) > 0.8 or stud:
            remove.extend(group)
    bmesh.ops.delete(bm, geom=remove, context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    _, _, braid, hide = cloth()
    for s in (-1, 1):
        f = Forge()
        curve, basis = path(s)
        # Closed oval section stays visible on both sides when simplified.
        rows = []
        for pt, (_, a, b) in zip(curve, basis, strict=True):
            rows.append([Vector(pt + 0.0051 * np.cos(t) * a + 0.013 * np.sin(t) * b) for t in angles(12)])
        # across x up = -tangent; orient the outside outwards.
        f.panel([list(reversed(r)) for r in rows], hide)
        for j in [3, 9]:
            f.pipe([r[j] for r in rows], 0.00195, braid)
        f.finish(NAMES[s])


def route(a, groups):
    for s, name in NAMES.items():
        k = groups == name
        p = a.p[k]
        base, frame = path(s)
        curve, basis = path(s, a)
        nearest = np.argmin(np.sum((p[:, None, :] - base) ** 2, axis=-1), axis=1)
        change = (frame.transpose(0, 2, 1) @ basis)[nearest]
        a.u[k] = curve[nearest] + np.einsum("ij,ijk->ik", p - base[nearest], change)
        a.v[k] = np.einsum("ij,ijk->ik", a.n[k], change)
