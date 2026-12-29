"""A hand-bound folio. One free swatch for each side of the opening.

The page-turn, the gilded fore-edge and the silk marker belong to the
silhouette. Illumination and ink are registered in the atlas *before*
filtering, never as hovering lines of geometry at game zoom.
"""
from math import pi, sin

import numpy as np

from surfaces import channels, noise, sat


def open_volume(k, d, width, style):
    n = 6
    for side, key in [(-1, 'left'), (1, 'right')]:
        def leaf(t, bottom, layer=1.):
            # Thicker towards the binding; the leftmost corner lifts free.
            bend = .045 * sin(pi * t**.63) * (1. - .34*t)
            lift = (.031 if side < 0 and bottom else .012)*t**5
            x = side * t * (.426 - .008*layer)
            y = (-.264 if bottom else .267) + .008*t*side + .005*layer
            z = .066 + layer*(.024 + bend + lift)
            return d(x*width, y*width, z*width)

        for i in range(n):
            a, b = i/n, (i+1)/n
            # Bottom left, bottom right, top right, top left on both leaves.
            # The atlas recipe relies on this order, not the desk's world yaw.
            if side < 0:
                a, b = 1.-a, 1.-b
            top = [leaf(a, True), leaf(b, True), leaf(b, False), leaf(a, False)]
            k.panel(top, f'folio_{style}_{key}')
            k.panel([leaf(a, True, 0.), leaf(b, True, 0.), top[1], top[0]], 'linen')
            k.panel([leaf(b, False, 0.), leaf(a, False, 0.), top[3], top[2]], 'plaster')
        for t, u, dye in [(0., .58, 'linen'), (.58, .74, 'honey'), (.74, 1., 'plaster')]:
            k.panel([leaf(1., True, t), leaf(1., False, t),
                     leaf(1., False, u), leaf(1., True, u)][::side], dye)
        for sign in (-1, 1):
            tip = [(side*.455, sign*.302), (side*.382, sign*.302), (side*.455, sign*.227)]
            k.panel([d(x*width, y*width, .071*width) for x, y in tip][::side*sign], 'gold')
    # Run the bookmark over the actual saddle, then let it fold over the cover.
    a = d(0., -.327*width, .092*width)
    b = d(.047*width, -.350*width, -.131*width)
    k.beam(a, d(0., .257*width, .092*width), .017*width, .016*width, 'madder')
    k.beam(a, b, .027*width, .012*width, 'madder')
    k.beam(b, d(.053*width, -.350*width, -.162*width), .034*width, .019*width, 'gold')


def register(labels, face, centres, tex, dims):
    """Unroll the spine without duplicating the print on each folded panel."""
    for key in centres:
        if not key.startswith('folio_'):
            continue
        take = (labels == key)[face]
        count = int(take.sum())
        if not count or count % 4:
            raise ValueError('A leaf must be a complete ribbon of quads')
        steps = np.linspace(-.45, .45, 1+count//4)
        x = np.column_stack((steps[:-1], steps[1:], steps[1:], steps[:-1]))
        y = np.tile([.45, .45, -.45, -.45], len(steps)-1)
        tex[take] = (np.column_stack((x.ravel(), y)) + centres[key]) / dims


def sheet(key, size):
    """Two readings of the same sky: a calendar and its ruled commentary."""
    _, style, side = key.split('_')
    y, x = (np.mgrid[:size, :size]+.5)/size
    u, v = (x-.05)/.9, (y-.05)/.9
    grain = noise(63.*x, 111.*y)-.5
    stains = noise(5.*x, 5.*y)-.5
    gutter = 1.-u if side == 'left' else u
    edge = np.minimum.reduce((u, 1.-u, v, 1.-v))
    dress = sat(1.-edge*19.)
    cast = sat(1.-gutter*7.)
    base = [242., 218., 171.] if style != 'seal' else [241., 225., 193.]
    tint = 1. + .09*grain + .095*stains - .093*dress - .24*cast
    rgb = tint[...,None]*base
    raised = .03*grain
    metal = np.zeros_like(x)
    azure = {'seal':(40,61,62), 'rose':(41,51,100), 'steps':(22,93,94),
             'sun':(40,65,103), 'tide':(49,42,94)}[style]
    vermilion = (157, 43, 29)
    earth = (61, 38, 32)
    leaf = (234, 174, 61)

    def mark(mask, dye, amount=1.):
        nonlocal rgb, raised, metal
        a = sat(mask*amount)
        rgb += a[...,None]*(dye-rgb)
        gilded = dye == leaf
        metal += a*((137. if gilded else 0.)-metal)
        raised += a*(.114 if gilded else .019)

    def line(sd, width):
        return sat((width-np.abs(sd))*(size*.91)+.5)

    def frame(t, width):
        mark(line(edge-t, width), vermilion, .95)
        mark(line(edge-t-.019, width*.52), leaf)

    frame(.052, .008)
    # Ragged script comes in phrases and tapered columns. At full-map
    # distance the marks filter down to two different masses of pigment.
    vertical = style == 'seal'
    a, b = (v, 1.-u) if vertical else (u, v)
    row = np.floor((b-.109)*13.)
    centre = .148 + row/13.
    skip = noise(row*11.3, np.floor(a*19.))
    glyph = noise(83.*a, row*6.5+19.)
    length = .85 - .19*(.5+.5*np.sin(row*1.41))**4
    lines = line(b-centre + .005*grain, .013 + .008*glyph)
    text = lines * sat((a-.127)*184.) * sat((length-a)*160.) * sat((skip-.12)*8.)
    text *= (row >= 0) & (row < 10)
    if side == 'left':
        mark(text*(row == 0), vermilion)
        mark(text*(row > 0)*((a>.455) | (row>4)), earth, .87)
        # Illuminated initial: arch, small sun and vermilion foot.
        X, Y = (a-.267)/.137, (b-.361)/.143
        mark(sat(22.*(1.-np.maximum(abs(X),abs(Y)))), azure)
        mark(line(np.maximum(abs(X),abs(Y))-.93, .078), leaf)
        if style == 'tide':
            mark(line(abs(X)+abs(Y)-.57, .144), leaf)
            mark(line(Y, .093)*(abs(X)<.78), leaf)
        else:
            mark(sat(21.*(.67-np.hypot(X,Y))), vermilion)
            mark(sat((.395-np.hypot(X,Y))*13.), leaf)
            mark(line(X, .089)*(abs(Y)<.74), leaf)
    else:
        mark(text * (row > 6), earth, .88)
        mark(line(b-.601, .011)*(abs(a-.5)<.315), vermilion)
        X, Y = a-.50, (b-.344)*1.235
        R = np.hypot(X,Y)
        angle = np.arctan2(Y,X)
        if style == 'steps':
            R = np.maximum(abs(X),abs(Y)) + .22*np.minimum(abs(X),abs(Y))
        mark(sat((.274-R)*128.), azure)
        mark(line(R-.264, .011), vermilion)
        mark(line(R-.217, .008), leaf)
        # Keep one clear shape at a page's projected width: ~30–50 px.
        if style == 'tide':
            # Moon rising over the harbour, and two lines of tide.
            moon = sat((.132-np.hypot(X+.041,Y+.033))*162.)
            shade = sat((.111-np.hypot(X-.014,Y+.062))*162.)
            mark(moon*(1.-shade), leaf)
            for level in (.118, .154):
                mark(line(Y-level-.011*np.sin(39.*X), .011)*(R<.198), leaf)
            mark(sat((.036-np.hypot(X-.094,Y+.086))*154.), leaf)
        elif style == 'steps':
            # Stepped pyramid and sun against jade.
            climb = np.maximum(abs(X)-np.floor((Y+.074)*19.)*.044-.04, abs(Y-.025)-.099)
            mark(sat((.009-climb)*147.), leaf)
            mark(sat((.046-np.hypot(X,Y+.136))*133.), vermilion)
            mark(line(X,.022)*(Y>-.028)*(Y<.127), vermilion)
        elif vertical:
            # Upright horizon even though the text runs down the leaf.
            ridge = np.minimum(abs(Y-.066)-.064, .92*abs(Y+.106)-.018)
            mark(sat((X-ridge)*144.)*(R<.197), leaf)
            mark(sat((.061-np.hypot(Y+.043,X+.105))*171.), vermilion)
        else:
            if style == 'rose':
                rays = .125 + .067*np.cos(angle*6.)**2
                mark(sat((rays-R)*160.), leaf)
                mark(sat((rays*.73-R)*172.), azure)
            else:
                rays = .099 + .096*np.maximum(0.,np.cos(angle*8.))**1.6
                mark(sat((rays-R)*160.), leaf)
            mark(sat((.074-R)*156.), vermilion)
            mark(sat((.037-R)*160.), leaf)
        if vertical:
            seal = np.maximum(abs(u-.151),abs(v-.826))
            mark(sat((.057-seal)*180.), vermilion)
            mark(line(seal-.031,.007), (250.,221.,159.))
    dy, dx = np.gradient(raised)
    return channels(rgb, np.dstack((-dx, dy)), 251.-39.*cast,
                    212.-metal*.44+17.*grain, metal)
