"""Allocate the existing Hearthford atlas by screen area, not material count."""
import numpy as np


def blocks(materials, *, arcade):
    """Square-cell coordinates (x, y, span); herbs have their own alpha strip.

    Small swatches share a cell four ways. Keep all four corners of a piece
    inside its own gutter, including the mip footprint. Never shrink the apron,
    heraldry, timber, wall or canvas to buy resolution for the two pitches.
    """
    from pigments import grid
    names, width, rows, _ = grid(materials)
    small = {'leaf', 'sage', 'turf', 'herb', 'straw', 'gold', 'wine', 'indigo',
             'iron', 'clay', 'honey', 'jade', 'reed', 'porcelain', 'spice',
             'turquoise', 'copper'}
    # On the arcaded hall the tiny blue hood is the only slate surface.
    if arcade:
        small.update(('fossil', 'shade'))
    roof = {'umber_tile': 3 if arcade else 2, 'slate': 1 if arcade else 2}
    # The two longer halls have room for a second span of timber grain.
    if not arcade:
        roof['oak'] = 2
    spare = [(x, y) for y in range(rows) for x in range(width)]
    layout = {}
    for key, size in roof.items():
        if key not in names:
            continue
        origin = next(((x, y) for x, y in spare
                       if all((x+i, y+j) in spare for i in range(size) for j in range(size))), None)
        if origin is None:
            raise ValueError(f'No contiguous block in the guild atlas for {key}')
        x, y = origin
        layout[key] = (x, y, size)
        for j in range(size):
            for i in range(size):
                spare.remove((x+i, y+j))
    remaining = set(names)-layout.keys()
    if len(remaining-small)+(len(remaining & small)+3)//4 > len(spare):
        raise ValueError('Revisit the guild atlas layout: swatches overlap')
    for key in sorted(remaining-small):
        layout[key] = (*spare.pop(0), 1)
    for i, key in enumerate(sorted(remaining & small)):
        x, y = spare[i//4]
        layout[key] = (x+(i%2)*.5, y+(i//2%2)*.5, .5)
    return layout


def fired(key, cell):
    """Dry terracotta and flaked slate. One cut drives all three PBR maps."""
    from roof_finish import _courses
    from surfaces import channels, hash2, noise, sample, sat
    clay = key == 'umber_tile'
    seed = 29 if clay else 7
    v, u = np.mgrid[:cell, :cell].astype(float)
    grit = hash2(u+seed, v)
    u *= 144./cell
    v *= 144./cell
    head, toe, cross, unit, width = _courses(key, u, v, seed, False)
    grain = noise(.57*u+seed, .64*v)
    firing = noise(.067*u, .075*v+seed)
    channel = (.5-abs(cross))*width
    seam = sat((.81+.16*grain-channel)*1.54)
    roll = sat(1.-toe/.88)
    lip = sat(1.-abs(toe-.59)/.51)
    bed = sat(1.-head/1.72)**1.6
    fleck = sat((grain+.58*grit-.25)*3.)*roll
    arch = (.28 if clay else .08)*(1.-4*cross**2)
    down = head/(head+toe)
    base = np.array([148., 83., 50.] if clay else [81., 95., 109.])
    hue = np.array([13., 2., -6.] if clay else [5., 5., 2.])
    wash = .27*unit+.17*firing+.085*grain+.036*grit
    depth = sat(.46*seam+.66*bed)
    shade = (1.+wash+.14*(down-.5)+.19*lip+.21*fleck)*(1.-depth*.69)
    colour = base*shade[..., None]+(unit+firing)[..., None]*hue
    height = .36*down+arch-.24*seam-.34*bed-.13*roll-.16*fleck+.059*grain
    # Filter the discontinuity before differentiation. A one-texel jump
    # on a round toe otherwise reads as a row of black teeth in raking light.
    halo = np.pad(height, 1, mode='edge')
    height = (4*height+halo[2:, 1:-1]+halo[:-2, 1:-1]
              +halo[1:-1, 2:]+halo[1:-1, :-2])*.125
    gy, gx = np.gradient(height)
    slope = -np.stack([gx, gy], axis=2)*(.55*cell/144.)
    # Use the scan for microstructure, not a second, conflicting set of joints.
    dye, relief, orm = sample('tile_terracotta' if clay else 'tile_slate', cell)
    colour += .11*dye
    slope += .12*relief
    ao = 250.-67.*depth-.11*(255.-orm[:, :, 0])
    rough = (196. if clay else 178.)+34.*depth-22.*firing+11.*grain-15.*unit
    return channels(colour, slope, ao, rough, 0.)


def register(labels, uv, centres, dims, layout):
    """Scale local coordinates about the new centre only after course projection."""
    for key, (x, y, span) in layout.items():
        take = labels == key
        local = uv[take]*dims-centres[key]
        if np.any(abs(local) > .501):
            raise ValueError(f'{key} crossed its atlas cell')
        uv[take] = ((x,y)+(local+.5)*span)/dims
