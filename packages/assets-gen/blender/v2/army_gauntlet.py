"""A closed grip for two-handed polearms, in the existing two hand slots.

X crosses the staff, Z runs down its length. The channel through the fist
is centred 25 mm across and 18 mm along, in model coordinates.
"""
from math import cos, sin, tau

import numpy as np
from mathutils import Matrix, Vector


def frame(across, along):
    z = along.normalized()
    y = z.cross(across).normalized()
    return Matrix((y.cross(z), y, z)).transposed()


def rest_frame(wrist, fingers):
    # The knuckle vector points diagonally across the cylindrical grip.
    ray = (fingers - wrist).normalized()
    forward = Vector((0., 0., 1.))
    tilt = (forward - ray * ray.dot(forward)).normalized()
    return frame(ray, ray * .5843 + tilt * .8115)


def glove(count, mirror):
    """A flared cuff, palm, four bent digits and the opposing thumb."""
    vertices, triangles = [], []

    def sweep(path, sides):
        rings = []
        for i, (x, y, z, r, width) in enumerate(path):
            a, b = path[max(i-1, 0)], path[min(i+1, len(path)-1)]
            axis = np.array([b[0]-a[0], b[1]-a[1]])
            dx, dy = axis / np.linalg.norm(axis)
            rings.append(len(vertices))
            for j in range(sides):
                u = tau*j/sides
                vertices.append((x-dy*r*cos(u), y+dx*r*cos(u), z+width*sin(u)))
        for p, q in zip(rings, rings[1:]):
            for j in range(sides):
                k = (j+1) % sides
                triangles.extend([(p+j, p+k, q+j), (p+k, q+k, q+j)])
        for offset, end in [(rings[0], 0), (rings[-1], -1)]:
            cap = len(vertices)
            vertices.append(path[end][:3])
            for j in range(sides):
                a, b = offset+j, offset+(j+1) % sides
                triangles.append((cap, b, a) if end == 0 else (cap, a, b))

    sweep([(-12, 0, -7, 12, 13), (0, 0, 0, 15, 16),
           (9, -2, 9, 13, 21), (15, -6, 15, 9, 22),
           (22, -11, 18, 7, 22), (28, -12, 18, 5, 19)], 12)
    for i, z in enumerate((3., 13., 23., 33.)):
        reach = (.88, 1., 1., .94)[i]
        sweep([(22, -12, z, 5, 5), (32, -10, z, 6, 5.2),
               (25+13*reach, -2, z, 5.6, 5.1),
               (25+11*reach, 7, z, 5., 4.8), (28, 11, z, 4., 4.)], 6)
    sweep([(5, 4, 13, 6, 8), (11, 8, 22, 7, 8),
           (16, 13, 28, 6.4, 7), (23, 15, 29, 6, 6.4), (30, 14, 26, 4, 5)], 6)
    sweep([(-18, 0, -10, 16, 16), (-14, 0, -8, 18, 18),
           (-7, 0, -4, 17, 17), (-2, 0, -1, 16, 16)], 5)
    # Different issued cuffs have 484..496 triangles. Subdivide the cuff
    # facets rather than changing the atlas stride or leaving unused slots.
    for _ in range((count-len(triangles))//2):
        n = len(triangles)-40
        a, b, c = triangles[n]
        center = np.mean([vertices[j] for j in (a, b, c)], axis=0)
        h = len(vertices)
        vertices.append(center)
        triangles[n] = (a, b, h)
        triangles.extend([(b, c, h), (c, a, h)])
    if len(triangles) != count:
        raise ValueError("Unrecognised hand topology")
    points = np.asarray(vertices, dtype=float)
    faces = np.asarray(triangles)
    if mirror:
        points[:, 1] *= -1.
        faces = faces[:, ::-1].copy()
    return points, faces


def normalize(x):
    lengths = np.linalg.norm(x, axis=1, keepdims=True)
    if lengths.min() < 1.e-9:
        raise ValueError("Collapsed grip normal")
    return x / lengths


def fit_gloves(g, arrays, grips, names, nodes, bind):
    prim, = g.document["meshes"][0]["primitives"]
    faces = g.array(prim["indices"]).reshape(-1, 3).copy()
    joints = arrays["JOINTS_0"]
    arrays["WEIGHTS_0"] = g.array(prim["attributes"]["WEIGHTS_0"]).copy()
    uv = arrays["TEXCOORD_0"]
    for side, ids in grips.items():
        which = np.isin(faces, ids)
        rows = which.all(axis=1)
        if not np.array_equal(rows, which.any(axis=1)) or len(np.unique(ids)) != len(ids):
            raise ValueError("Hand is not an independent island")
        h = bind[nodes["Hand."+side]].translation
        fingers = bind[nodes["Fingers."+side]].translation
        basis = np.asarray(rest_frame(h, fingers))
        xyz, tris = glove(rows.sum(), side == "L")
        a, b, c = xyz[tris].transpose(1, 0, 2)
        normals = np.zeros_like(xyz)
        face_normal = normalize(np.cross(b-a, c-a))
        for col in tris.T:
            np.add.at(normals, col, face_normal)
        normals = normalize(normals)
        # Use the original corner budget for split normals on the curved
        # knuckles and the cuff. Keep the digit silhouette smooth.
        flat = tris.ravel()
        _, first = np.unique(flat, return_index=True)
        corners = np.setdiff1d(np.arange(len(flat)), first)
        seams = corners[np.linspace(0, len(corners)-1, len(ids)-len(xyz), dtype=int)]
        src = np.r_[np.arange(len(xyz)), flat[seams]]
        flat[seams] = np.arange(len(xyz), len(src))
        faces[rows] = ids[tris]
        normals = normals[src]
        normals[len(xyz):] += .19*face_normal[seams//3]
        n = normalize(normals) @ basis.T
        tangent = np.cross(n, np.eye(3)[np.abs(n).argmin(axis=1)])
        arrays["POSITION"][ids] = np.asarray(h) + (xyz[src] @ basis.T)*.001
        arrays["NORMAL"][ids] = n
        arrays["TANGENT"][ids] = np.column_stack((normalize(tangent), np.ones(len(ids))))
        lo, span = uv[ids].min(0), np.ptp(uv[ids], axis=0)
        uv[ids] = lo + span * np.column_stack((.5+xyz[src, 1]/46, .63-xyz[src, 0]/80))
        # A closed grip is rigid. Do not skin twice to the same bone.
        joints[ids] = (names.index("Hand."+side), 0, 0, 0)
        arrays["WEIGHTS_0"][ids] = (1., 0., 0., 0.)
    return faces.reshape(-1, 1)
