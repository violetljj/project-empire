"""Tileable bark painted along a stem's own grain.

Use a single tangent field for colour, relief and the packed ORM. All maps
repeat on the same untransformed UV, from buried foot to upper branch.
"""
from functools import lru_cache

import numpy as np

from foliage import image_texture
from mesh import material


def field(rng, x, y, cols, rows):
    """Periodic value noise, also on the wrap seam of a narrow branch."""
    a, b = x*cols, y*rows
    i, j = np.floor(a).astype(int), np.floor(b).astype(int)
    s, t = a-i, b-j
    s, t = s*s*(3-2*s), t*t*(3-2*t)
    v = rng.random((rows, cols)) - .5
    low = v[j % rows, i % cols]*(1-s) + v[j % rows, (i+1) % cols]*s
    high = v[(j+1) % rows, i % cols]*(1-s) + v[(j+1) % rows, (i+1) % cols]*s
    return low*(1-t) + high*t


def plates(rng, x, y, cols, rows):
    """Distance to fissures between plates, and an individual weathering value."""
    jitter = rng.uniform(.09, .91, (rows, cols, 3))
    u, v = x*cols, y*rows
    ix, iy = np.floor(u).astype(int), np.floor(v).astype(int)
    best = second = np.full(u.shape, 10.)
    tone = np.zeros_like(u)
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            dx, dy, tint = jitter[(iy+j) % rows, (ix+i) % cols].transpose(2, 0, 1)
            d = (u-ix-i-dx)**2 + (v-iy-j-dy)**2
            tone = np.where(d < best, tint-.50, tone)
            second = np.minimum(second, np.maximum(d, best))
            best = np.minimum(best, d)
    return np.sqrt(second) - np.sqrt(best), tone


def birch(rng, u, v, fleck):
    """Paper skin with torn horizontal edges and dark callused lenticels."""
    warp = v + field(rng, u, v, 5, 7)*.026 + field(rng, u, v, 37, 31)*.005
    peel = field(rng, u, v, 21, 42)
    scar = np.zeros_like(u)
    collar = np.zeros_like(u)
    # Old lateral shoots leave a shallow crescent of torn paper over a
    # dark pit. Bend the surrounding lenticels up and over the branch scar.
    for x, y, r, lean in ((.22,.16,.071,.23), (.76,.54,.057,-.29), (.09,.71,.031,.07)):
        dx = ((u-x+.5) % 1.-.5) / r
        dy = ((warp-y+.5) % 1.-.5)*1.94 / r
        t = dy + lean*dx + np.abs(dx)*.32 + .16*peel
        d = np.hypot(dx, t)
        scar += np.exp(-(d/.57)**3)+.8*np.exp(-((d-1.)/.22)**2)*np.clip(.6+t, 0., 1.)
        collar += np.exp(-((d-.81)/.21)**2)
        warp -= r*.42*np.exp(-.48*d*d)
    silver = (.49 + .16*field(rng, u, warp, 12, 8) + .14*field(rng, u, warp, 6, 106)
              + .09*field(rng, u, warp, 34, 140) + .047*fleck)
    score = np.zeros_like(u)
    lip = np.zeros_like(u)
    for count, cols, rows in ((1, 4, 8), (1, 7, 17), (2, 17, 33)):
        a = u*cols
        b = warp*rows
        for _ in range(count):
            seeds = rng.random((rows, cols, 5))
            x, y, spread, lean, amount = seeds[np.floor(b).astype(int) % rows,
                                                np.floor(a).astype(int) % cols].transpose(2, 0, 1)
            du = a % 1-(.34+x*.32)
            dv = b % 1-(.19+y*.62) + (lean-.5)*du*.27 + fleck*.031
            width = .068+.23*spread
            edge = np.exp(-(du/width)**4)
            cut = np.exp(-(dv/(.025+.062*amount))**2)
            score = np.maximum(score, edge*cut*(.45+.55*amount))
            lip = np.maximum(lip, edge*np.exp(-((dv-.081)/.044)**2))
    score *= np.clip(.72 + .81*field(rng,u,v,6,6) + .4*peel, .22, 1.)
    score = np.clip(score + scar*(1.+.18*fleck), 0., 1.)
    lip += .83*collar
    tone = (silver+.12*lip)*(1-.95*score)**2
    albedo = tone[:, :, None]*(1., .961, .862)
    return albedo, .42*silver - .61*score+.13*lip, score


def ridges(rng, x, y, fleck, pine):
    bend = field(rng, x, y, 5, 3)
    u = (x+.051*bend+.023*field(rng, x, y, 12, 7)
         +.007*field(rng, x, y, 26, 19)+.003*field(rng, x, y, 72, 39))
    v = y+.028*field(rng, x, y, 8, 6)+.009*field(rng, x, y, 28, 27)
    # Bark parts around a healed knot. Wrap differences on the unit torus so
    # branches of different diameter never show a cut seam at the back.
    knot = np.zeros_like(u)
    rim = np.zeros_like(u)
    for cx, cy, width in ((.24, .58, .052), (.81, .13, .027)):
        dx, dy = (u-cx+.5) % 1.-.5, (v-cy+.5) % 1.-.5
        rr = np.hypot(dx+dy*.17, dy*(.71 if pine else .46))/width
        u -= .69*dx*np.exp(-.34*rr**2)
        knot += np.exp(-(rr/.54)**3)+.44*np.exp(-((rr-.96)/.16)**2)
        rim += np.exp(-((rr-.71)/.21)**2)+.52*np.exp(-((rr-1.21)/.18)**2)
    opening, age = plates(rng, u, v, 19 if pine else 32, 7 if pine else 4)
    gaps, scales = plates(rng, u, v, 43 if pine else 56, 16 if pine else 11)
    grain = field(rng, u, y, 114, 29)
    split = field(rng, u, v, 22, 10)
    crack = np.exp(-opening*(11 if pine else 6.))*(.77+.76*split)
    if not pine:
        # Short cross-cracks break up the grain; they aren't as deep as
        # the old splits that run upward from the root plate.
        horizontal = np.abs(np.roll(opening, 1, 0)-np.roll(opening, -1, 0))
        vertical = np.abs(np.roll(opening, 1, 1)-np.roll(opening, -1, 1))
        crack *= np.clip(.39 + vertical/(.045+horizontal*2.7), .44, 1.17)
    sliver = np.exp(-gaps*9.)*(.54+.52*split)
    cut = np.clip(.92*crack+.87*sliver+.83*knot, 0., 1.)
    value = 1. + .48*age + .42*scales + .39*bend + .58*grain + .28*fleck + .41*rim
    pigment = (.229,.138,.081) if pine else (.185,.137,.097)
    bark = (value*(1.-.83*cut))[:, :, None]*pigment
    crust = np.clip(9*(field(rng, u, v, 14, 9) + .32*grain + .26*fleck - .345), 0., 1.)
    bark += (crust*(1.-cut))[:, :, None]*(.138,.169,.117)
    relief = .21*age + .14*grain + .046*fleck + .05*crust - .87*crack-.48*sliver+.67*rim-.72*knot
    return bark, relief, cut


@lru_cache(maxsize=3)
def pigment(kind):
    # Numeric pixels only. A Blender reset between models frees all datablocks.
    rng = np.random.default_rng({"pine": 704, "oak": 109, "birch": 164}[kind])
    size = 384
    y, x = (np.indices((size, size), dtype=float)+.5)/size
    fleck = rng.random((size, size))-.5
    rgb, relief, splits = (birch(rng, x, y, fleck) if kind == "birch"
                           else ridges(rng, x, y, fleck, kind == "pine"))
    dx, dy = (np.roll(relief, 1, axis)-np.roll(relief, -1, axis) for axis in (1, 0))
    light = np.ones_like(x)
    n = np.stack((dx, dy, light*(1.59 if kind == "birch" else .92)), axis=-1)
    n /= np.linalg.norm(n, axis=2)[:, :, None]
    orm = np.stack((1.-.41*splits, .84-.087*relief+.084*fleck, 0.*x), axis=-1)
    def rgba(values):
        return np.concatenate((np.clip(values, 0., 1.), light[:, :, None]), axis=2).astype(np.float32)
    return {"Base color": rgba(rgb), "Tangent normal (+Y)": rgba(.5*n+.5),
            "AO / Roughness / Metalness": rgba(orm)}


def bark(kind):
    surface = material("wood_bark")
    if kind == "birch":
        surface.name = "Silver birch bark with horizontal lenticels"
    tree = surface.node_tree
    maps = pigment(kind)
    for node in tree.nodes:
        if node.type != "TEX_IMAGE":
            continue
        for link in list(node.inputs["Vector"].links):
            tree.links.remove(link)
        node.image = image_texture(kind+"_"+node.label.split(" ")[0], maps[node.label],
                                   color=node.label == "Base color")
    return surface


def root_patina(obj, kind):
    """Restore the actual soil datum, not the centre of a windswept crown.

    Ground contact, splash, mottled moss and the ashy foot of a silver birch
    are painted on stem vertices only. A canopy changing LOD keeps its footing.
    """
    data = obj.data
    is_wood = ["alpha-cut" not in slot.name for slot in data.materials]
    wood = {i for face in data.polygons if is_wood[face.material_index] for i in face.vertices}
    wear = data.color_attributes["SurfaceWear"].data
    p = np.asarray([data.vertices[i].co[:] for i in sorted(wood)])
    x, y, z = p.T
    variation = .5 + .21*np.sin(19*x + 9*y + 3*z) + .27*np.cos(16*y - 21*x + 11*z)
    soil = np.clip(1. - (z+.02)/(.18+.28*variation), 0., 1.)
    shade = .76 + variation*.29 - soil*(.49 if kind == "birch" else .62)
    north = np.clip((.204+y)*4, 0., 1.)
    moss = soil * north * variation
    shade *= .32+.68*np.clip((z+.014)/.13, 0., 1.)
    tint = shade[:, None]*(1., .99, .985) + moss[:, None]*(-.05, .25, -.07)
    if kind == "birch":
        base = np.clip(1. - (z-.035)/(.21+.39*variation), 0., 1.)
        tint *= 1.-base[:, None]*(.77, .82, .84)
    for i, tone in zip(sorted(wood), tint, strict=True):
        wear[i].color = (*np.clip(tone, 0., 1.), 1.)
    data.update()
