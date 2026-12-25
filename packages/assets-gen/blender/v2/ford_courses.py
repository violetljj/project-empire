"""Project by joined roof planes. Blender construction axes have already become Y-up."""
import numpy as np


def pitches(k, v, ids, roof):
    """Flood across a shared edge, not a point or another roof of the same dye.

    Select whole loops: splitting one quad between projections can drag a corner
    across its swatch. The three-way ridge, dormer and main slope are separate.
    """
    normals = v[:, 3:6]
    faces = {}
    owner = {}
    links = {}
    for i, face in enumerate(k.faces):
        j = face[0]
        if not roof[j] or normals[j, 1] < .22 or v[j, 1] < .52:
            continue
        axis = 0 if abs(normals[j, 0]) > abs(normals[j, 2]) else 2
        if abs(normals[j, axis]) <= .16:
            continue
        sign = int(np.sign(normals[j, axis]))
        faces[i] = (axis, sign)
        links[i] = set()
        pts = [tuple(p) for p in np.rint(v[list(face), :3]*1e5).astype(int)]
        for a, b in zip(pts, pts[1:]+pts[:1]):
            edge = (ids[j], axis, sign, min(a, b), max(a, b))
            other = owner.setdefault(edge, i)
            if other != i:
                links[i].add(other)
                links[other].add(i)
    while faces:
        i, heading = faces.popitem()
        group = list(k.faces[i])
        stack = [i]
        while stack:
            for neighbour in sorted(links[stack.pop()]):
                if neighbour in faces:
                    del faces[neighbour]
                    group.extend(k.faces[neighbour])
                    stack.append(neighbour)
        yield heading[0], heading[1], np.array(group)


def lay(k, v, ids, roof, rgb, sun):
    rng = np.random.default_rng(sum(map(ord, k.trade)))
    for axis, sign, group in pitches(k, v, ids, roof):
        xyz = v[group, :3]
        # Preserve a long, continuous U along the ridge. V follows the
        # measured pitch rather than assuming every roof slopes at 45°.
        normal = v[group, 3:6]
        down = np.zeros(3)
        down[axis] = sign*normal[:, 1].mean()
        down[1] = -np.abs(normal[:, axis]).mean()
        down /= np.linalg.norm(down)
        along = -xyz[:, 2] if axis == 0 else xyz[:, 0]
        uv = np.column_stack((along*sign, xyz @ down))
        extent = np.ptp(uv, axis=0)
        scale = np.minimum(.89/np.maximum(.001, extent), [.49, .39])
        cell = np.column_stack((ids[group] % 6, ids[group] // 6))
        margin = .445-.5*extent*scale
        shift = rng.uniform(-1., 1., 2)*margin
        offset = (uv-uv.min(0)-.5*extent)*scale
        v[group, 6:8] = (cell+.5+shift+offset)/6
        tangent = np.cross(normal, down)
        v[group, 10:13] = tangent/np.linalg.norm(tangent, axis=1, keepdims=True)
        # A narrow flashing or a flue lip is not a second entire wet slope.
        wet = np.clip((uv[:, 1]-uv[:, 1].min())/max(.7, extent[1]), 0, 1)**2
        rgb[group] *= sun*(1.11-wet[:, None]*[.52, .42, .32])


def shoe(k, x, y, z, w, d, spread, height, dye):
    """Flared socket at the actual stone/timber joint, without hidden caps."""
    def ring(a, b, h):
        return [(x+i*a/2, y+j*b/2, z+h) for i, j in ((-1,-1), (1,-1), (1,1), (-1,1))]
    foot = ring(w+spread, d+spread, -.009)
    neck = ring(w, d, height)
    for i in range(4):
        k.panel([foot[i-1], foot[i], neck[i], neck[i-1]], dye)
