"""Miniature painter's gilded scrollwork and hide, over the shared coachmaker atlas."""

import numpy as np
from siege6_paint import CELL, CELLS, GUTTER, N, X, Y, leaf, pigment, sheet, splotch


def paint_imperial_livery(material):
    # Each build starts with a new packed image; leave the cached fleet palette intact.
    atlas = sheet().copy()

    def paint(tag, rgb):
        i = CELLS.index(tag)
        u, v = (i % 4) * CELL, (i // 4) * CELL
        atlas[v:v+CELL, u:u+CELL, :3] = np.pad(
            np.clip(rgb, 0, 1), ((GUTTER, GUTTER), (GUTTER, GUTTER), (0, 0)), mode='edge')

    grain = np.random.default_rng(1616).normal(0, .009, (N, N))
    rgb = pigment('943e30') + (.037 * np.sin(8*X+4*Y) + .028 * np.sin(46*Y+5*X) + grain)[..., None]
    sine = .46 + .16 * np.sin(2*np.pi*X - .6)
    rgb = splotch(rgb, np.exp(-((Y-sine+.026)/.028)**2), '562b24')
    rgb = splotch(rgb, np.exp(-((Y-sine)/.024)**2), 'efbd60')
    for i, u in enumerate((.12, .30, .49, .67, .86)):
        yy = .46 + .16*np.sin(2*np.pi*u-.6)
        for sign in (-1, 1):
            rgb = leaf(rgb, u+.028, yy+sign*.13, .023, .13, -sign*.43, 'e5a445')
            rgb = leaf(rgb, u+.016, yy+sign*.12, .006, .091, -sign*.43, 'f8d58c')
    edge = np.minimum(Y, 1-Y)
    rgb = splotch(rgb, np.exp(-((edge-.063)/.028)**2), '4b2830')
    rgb = splotch(rgb, np.exp(-((edge-.042)/.022)**2), 'f5c169')
    paint('trim', rgb)

    patina = grain + .029*np.sin(6*X+12*Y)
    hide = pigment('553a35') + patina[..., None]
    hide += (.028*np.sin(158*Y+9*X)*np.cos(142*X+13*Y))[..., None]
    paint('oxhide', hide)
    flecks = 2*grain + .066*np.sin(7*X+6*Y)*np.cos(11*X-8*Y)
    for tag, ground in (('stone','a49b88'),('plum','716b72'),('endgrain','897963')):
        paint(tag, pigment(ground) + flecks[..., None])

    image = next(node.image for node in material.node_tree.nodes if node.type == 'TEX_IMAGE')
    image.name = "Imperial coachmaker – lacquer, oak and leaf gold"
    image.pixels.foreach_set(atlas.ravel())
    image.pack()
