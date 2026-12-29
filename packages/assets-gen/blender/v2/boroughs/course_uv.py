"""Object-space texture registration and tangent frames for the building kit."""
import numpy as np
import wildings
from botany import HERBS
from forecourt import SCALE
from surfaces import FIELDSTONE, FIRED, MASONRY, TILES, TIMBER, WOVEN, pitch as row_pitch


def frames(positions, face_normals, face_ids, labels, u, v):
    """Share the light across canvas ribs and shallow cupola segments only.

    The Kit duplicates every loop to preserve UV islands. Average neighbours
    at the same point and in the same finish, keeping hard hinges, reveals,
    opposed sheet backs and all sharp angles separate.
    """
    normals = face_normals[face_ids].copy()
    soft = np.isin(labels, list(TILES | WOVEN | FIRED | {
        'clay', 'plaster', 'chalk', 'gold', 'copper', 'porcelain', 'bronze', 'porphyry', 'smalt',
        'olive_bark',
    }))[face_ids]
    if soft.any():
        fired = np.isin(labels, list(FIRED | {'clay'}))[face_ids]
        materials = np.unique(labels, return_inverse=True)[1][face_ids]
        p = np.flatnonzero(soft)
        marks = np.column_stack((materials[p], np.rint(positions[p]*100000.)))
        _, group, counts = np.unique(marks, axis=0, return_inverse=True, return_counts=True)
        order = p[group.ravel().argsort(kind='stable')]
        start = counts.cumsum()-counts
        for length in np.unique(counts):
            if length < 2 or length > 64:
                continue
            index = order[start[counts == length, None]+np.arange(length)]
            n = normals[index]
            threshold = np.where(fired[index[:, 0]], .73, .876)[:, None, None]
            weights = (n@n.swapaxes(1, 2) > threshold).astype(float)
            blend = weights@n
            normals[index] = blend/np.linalg.norm(blend, axis=2, keepdims=True)
    tangent = u[face_ids]-normals*(normals*u[face_ids]).sum(1, keepdims=True)
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    # A tool plate can be mirrored independently of its UV winding.
    hand = np.sign((np.cross(normals, tangent)*v[face_ids]).sum(1))
    return normals, tangent, hand


def register(kit, v, face, normals, centres, dims, origins, land, rng):
    labels = np.array(kit.mats)
    ix = np.array([(f[0], f[1], f[-1]) for f in kit.faces])
    axis, other = v[ix[:, 1]]-v[ix[:, 0]], v[ix[:, 2]]-v[ix[:, 0]]
    timber = np.isin(labels, list(TIMBER))
    longest = (timber | (np.linalg.norm(axis, axis=1) < 1.e-6)) & (
        np.linalg.norm(other, axis=1) > np.linalg.norm(axis, axis=1))
    axis[longest] = other[longest]
    flat = np.cross([0., 0., 1.], normals)
    # A fluted cupola has meridians, but its tile courses are horizontal.
    rock = np.isin(labels, list(MASONRY | FIELDSTONE))
    outfits = TILES | MASONRY | FIELDSTONE | WOVEN | {'reed'}
    courses = np.isin(labels, list(outfits)) & (np.linalg.norm(flat, axis=1) > .08)
    axis[courses] = flat[courses]
    # Do not spin the pattern at the central fan of an apron.
    apron = labels == 'apron'
    axis[apron] = [1., 0., 0.]
    axis -= normals*np.sum(normals*axis, axis=1)[:, None]
    axis /= np.linalg.norm(axis, axis=1)[:, None]
    down = np.cross(axis, normals)
    rel = v-origins[face]
    uv = np.stack([(rel*axis[face]).sum(1), (rel*down[face]).sum(1)], axis=1)
    reach = np.zeros((len(labels), 2))
    np.maximum.at(reach, face, np.abs(uv))
    pitch = np.where(courses, .535, np.where(timber, .615, .48))
    zoom = np.minimum(.453/np.maximum(.001, reach), pitch[:, None])
    # The lower fifth of each masonry swatch holds the capillary front.
    # Only a wall actually reaching the ground may sample this band.
    foot = rock & (down[:, 2] < -.86) & (origins[:, 2]+reach[:, 1]*down[:, 2] < .36)
    dry = rock & ~foot
    zoom[dry, 1] = np.minimum(zoom[dry, 1], .355/np.maximum(.001, reach[dry, 1]))
    zoom = np.minimum(zoom, zoom.min(1)[:, None]*1.37)
    origin = np.array([centres[name] for name in labels])
    jitter = rng.uniform(-.96, .96, origin.shape)*(.453-reach*zoom)
    # Align the beds around a corner and the lines of shingles across hips.
    periods = np.array([row_pitch(name) for name in labels])/144.
    align = courses & (periods > 0.)
    stride = periods[align]
    step = zoom[align, 1]/np.maximum(.54, -down[align, 2])
    anchor = np.where(rock[align], .446, .5)
    phase = ((anchor-origins[align, 2]*step+.5*stride) % stride)-.5*stride
    room = .453-reach[align, 1]*zoom[align, 1]
    jitter[align, 1] = np.clip(phase, -room, room)
    room = .453-reach[:, 1]*zoom[:, 1]
    at_grade = .446+origins[foot, 2]*zoom[foot, 1]/down[foot, 2]
    jitter[foot, 1] = np.clip(at_grade, -room[foot], room[foot])
    jitter[dry, 1] = np.minimum(jitter[dry, 1], room[dry]-.195)
    tex = (origin[face]+jitter[face]+uv*zoom[face])/dims
    tex[apron[face]] = (origin[face[apron[face]]]+v[apron[face], :2]*[SCALE, -SCALE]/land)/dims
    wildings.register(labels, face, origin, tex, dims)
    if any(key.startswith('folio_') for key in centres):
        import folio_leaf
        folio_leaf.register(labels, face, centres, tex, dims)

    foliage = np.isin(labels, list(HERBS))
    vegetation = foliage[face]
    if vegetation.any():
        near = np.array([[-1., 1.], [1., 1.], [1., -1.], [-1., -1.]])
        offsets = np.vstack([near, near[::-1]])*.992
        sheet = np.array([centres[m] for m in labels if m in HERBS])
        tex[vegetation] = (sheet[::2, None, :]+offsets).reshape(-1, 2)/dims
        # A leaf's reverse uses the same painted front. Its winding flips,
        # but the stem must keep the same V direction on both sides.
        fronts = np.flatnonzero(foliage)[::2]
        backs = np.flatnonzero(foliage)[1::2]
        axis[backs], down[backs] = axis[fronts], down[fronts]
    if not np.isfinite(tex).all() or np.max(tex) > 1. or np.min(tex) < 0.:
        raise ValueError('invalid swatch')
    n, t, w = frames(v, normals, face, labels, axis, down)
    return tex, n, t, w, vegetation
