"""Repeating dye for stems. Vertex pigments carry the large, slow colour changes;
the UVs follow a culm or branch through every elbow and change of diameter.
"""
from io import BytesIO

import numpy as np
from PIL import Image


def dye(species):
    rng = np.random.default_rng({"sakura": 7882, "bamboo": 1668, "palm": 1993}[species])
    size = 384
    y, x = (np.indices((size, size), dtype=float)+.5)/size
    dust = rng.random(x.shape)-.5

    def noise(cols, rows, u=x, v=y):
        f, g = u*cols, v*rows
        i, j = np.floor(f).astype(int), np.floor(g).astype(int)
        s, t = f-i, g-j
        s, t = s*s*(3.-2.*s), t*t*(3.-2.*t)
        grid = rng.random((rows, cols))-.5
        a = grid[j % rows, i % cols]*(1-s) + grid[j % rows, (i+1) % cols]*s
        b = grid[(j+1) % rows, i % cols]*(1-s) + grid[(j+1) % rows, (i+1) % cols]*s
        return a*(1-t) + b*t

    u = x+.021*noise(7, 5)+.006*noise(25, 21)
    v = y+.028*noise(7, 6)+.004*noise(26, 19)
    fibre = noise(101, 12, u)
    cloud = noise(13, 14, u, v)
    wear = noise(64, 72)
    if species == "sakura":
        # Dark slits with a raised copper lip, clusters of lichen and vertical
        # fissures. These are shorter and less regular than the birch marks.
        score = np.zeros_like(x)
        lip = np.zeros_like(x)
        for cols, rows in ((5, 11), (8, 17), (17, 27)):
            a, b = u*cols, v*rows
            seeds = rng.random((rows, cols, 4))
            lean, level, width, tint = seeds[np.floor(b).astype(int) % rows,
                                             np.floor(a).astype(int) % cols].transpose(2, 0, 1)
            along = a % 1-.5
            across = b % 1-(.23+.54*level) + .31*along*(lean-.5)+wear*.045
            gate = np.exp(-(along/(.127+width*.26))**4)*(.47+.53*tint)
            score = np.maximum(score, gate*np.exp(-(across/.069)**2))
            lip = np.maximum(lip, gate*np.exp(-((across-.089)/.046)**2))
        curled = u+.025*noise(8, 7, u, v)+.007*noise(18, 15, u, v)
        split = np.clip((noise(32, 5, curled)+.18*fibre-.276)*6., 0., 1.)
        grain = .66+.49*cloud+.42*fibre+.25*dust+.22*wear+.85*lip
        pigment = (grain*(1-.72*split)*(1-.92*score))[:, :, None]*(1., .94, .97)
        moss = np.clip(10.*(noise(9, 13)+.54*wear+.39*dust-.41), 0., 1.)
        pigment += moss[:, :, None]*(.28, .47, .26)
        relief = .32*fibre+.25*cloud+.31*lip-.53*score-.38*split+.17*wear
    elif species == "palm":
        # Coarse open fibres below the cut leaf scars.
        rip = np.clip((fibre+.26*cloud+.15*dust-.25)*5., 0., 1.)
        bands = noise(7, 43, u, v)
        scars = np.clip(9*(noise(19, 34, u, v)+.31*wear-.357), 0., 1.)
        grain = (.66+.48*cloud+.55*fibre+.29*bands+.22*dust)*(1.-.62*rip)
        pigment = grain[:, :, None]*(1., .98, .94)-scars[:, :, None]*(.26, .32, .27)
        relief = .43*fibre+.22*cloud+.25*bands-.51*rip-.12*scars
    else:
        # Satin bloom on bamboo; hairline scratches follow the long grain.
        bloom = np.clip((noise(9, 13)+.26*wear-.21)*4., 0., 1.)
        vein = noise(64, 4, x+.003*noise(6, 5))
        dot = np.clip((noise(52, 73)+.19*dust-.37)*9., 0., 1.)
        grain = (.68+.26*cloud+.25*fibre+.42*vein+.147*dust)*(1.-.41*dot)
        pigment = grain[:, :, None]*(.96, 1., .99)+bloom[:, :, None]*(.135, .11, .18)
        relief = .16*vein+.06*bloom-.20*dot+.045*cloud
    # +Y tangent maps, calculated across the wrap seam. Pack the *same*
    # veins into roughness and occlusion so their direction survives shade.
    dx, dy = (np.roll(relief, 1, axis)-np.roll(relief, -1, axis) for axis in (1, 0))
    normal = np.stack((dx, -dy, np.ones_like(x)*.97), axis=-1)
    normal /= np.linalg.norm(normal, axis=-1)[:, :, None]
    cavity = np.clip(-relief-.07, 0., 1.)
    matte = (.68 if species == "bamboo" else .89)+.12*wear-.11*relief
    orm = np.stack((1.-.51*cavity, matte, 0.*x), axis=-1)
    colour = np.clip(pigment, .036, 1.)
    rgb = 1.055*colour**(1./2.4)-.055
    maps = []
    for surface in (rgb, .5+.5*normal, orm):
        buf = BytesIO()
        pixels = np.rint(255.*np.clip(surface, 0., 1.)).astype(np.uint8)
        Image.fromarray(pixels).save(buf, "PNG", compress_level=9)
        maps.append(buf.getvalue())
    return maps


def unwrap(wood):
    p, n, rgb, flat = wood.arrays()
    faces = flat.reshape((-1, 3))
    # The small flaked-off scales have no longitudinal grid. Their shared
    # projection continues across edges instead of restarting on each flake.
    uv = np.column_stack((p[:, 0]*1.41+p[:, 2]*.81, -p[:, 1]*1.17+p[:, 2]*.12))
    uv = uv.astype('<f4')
    # Complete each cylindrical wrap *after* computing smooth normals. Only
    # the seam vertices need to be split, not all the mesh's triangles.
    copies = []
    for start, width, count, first in wood.sweeps:
        rings = np.arange(start, start+count*width).reshape((count, width))
        centre = p[rings].mean(axis=1)
        # Unroll the outside and inside of an elbow by their own lengths.
        # The swollen foot of a cherry otherwise smears its lenticels.
        strip = p[rings]
        edge = np.linalg.norm(np.roll(strip, -1, axis=1)-strip, axis=2)
        arc = np.cumsum(edge, axis=1)-edge
        uv[rings, 0] = .66*arc/np.sum(edge, axis=1, keepdims=True)+.34*np.arange(width)/width
        walk = np.linalg.norm(np.diff(strip, axis=0), axis=2)
        t = np.cumsum(walk, axis=0)
        uv[rings, 1] = centre[0, 0]*1.7
        uv[rings[1:], 1] -= (.53*t+.47*t.mean(axis=1, keepdims=True))/.93
        seam = np.arange(len(p)+len(copies), len(p)+len(copies)+count)
        if seam[-1] >= 65535:
            raise ValueError("Too many split vertices")
        j = first+2*(np.arange(count-1)*width+width-1)
        faces[j, 1] = seam[:-1]
        faces[j, 2] = seam[1:]
        faces[j+1, 1] = seam[1:]
        copies.extend(rings[:, 0])
    uv = np.vstack((uv, uv[copies]+np.array((1., 0.), dtype='<f4')))
    remap = np.r_[np.arange(len(p)), np.asarray(copies, dtype=np.int32)]
    pigment = np.clip(rgb[remap]*1.47, 0., 1.)
    # The base darkens locally at the soil line, even in diffuse light.
    level = np.clip((p[remap, 1] + .026)/.31, 0., 1.)
    slope = .28+.72*level*(2.-level)
    return p[remap], n[remap], pigment*slope[:, None], flat, uv
