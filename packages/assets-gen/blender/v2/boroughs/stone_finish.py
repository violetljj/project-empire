"""Weathered masonry, dressed limestone and layers of hand-laid render.

Work in the atlas's 144-unit gauge. A bed joint is not necessarily at the
foot of the building: the same swatch also dresses piers and cornices.
"""


def orient(name, dye, detail, orm):
    """Vary shared scans only; never reflect the registered courses or drips."""
    du = -1 if name in ('lime', 'fossil', 'snow') else 1
    dv = -1 if name in ('chalk', 'snow') else 1
    if du == dv == 1:
        return dye, detail, orm
    # detail is a signed slope (+V down); mirror its matching components too.
    return dye[::dv, ::du], detail[::dv, ::du]*[du, dv], orm[::dv, ::du]


def finish(name, x, y, seed, shade, height, hue, rough, metal, scan):
    from surfaces import noise, sample, sat

    # Long strokes survive at game scale. Only their broken edges use grain.
    sweep = noise(.036*x+.009*y, .049*y+seed)
    rake = noise(.077*x+seed, .116*y+.38*sweep)
    grit = noise(.36*x, .37*y+seed)

    if name in ('stone', 'lime', 'brick'):
        # Read the actual dressed arris, including chips, rather than drawing
        # another grid. Soft mortar fills some joints; a few have washed out.
        gap = sat((-height-.14)*1.64)
        binder = sat(.38+1.6*sweep+.87*rake+.29*grit)
        fill = gap*binder
        loss = gap*sat(3.8*(-sweep-.56*rake-.38*grit-.19))
        brick = name == 'brick'
        chalk = (.12 if brick else .085)*fill
        skim = (.25 if brick else .55 if name == 'lime' else .39)*binder
        shade = (.89-skim)*shade+chalk-.105*loss+.105*sweep
        hue = (.92-skim)*hue-(.43 if brick else .24)*fill+.41*rake
        height = .76*height+.31*fill-.15*loss+.19*rake
        rough += 15.*fill+13.*loss+17.*sweep
    elif name in ('quarry', 'sill'):
        # Use the scan's own occlusion to settle earth into rubble joints.
        # Narrow tooled beds in cut stone span a much smaller AO range.
        _, _, orm = sample(scan, len(x))
        top, depth = (235., 85.) if name == 'quarry' else (251., 11.)
        joint = sat((top-orm[:, :, 0])/depth)
        earth = joint*sat(.68+1.24*sweep+.73*rake)
        shade += .141*sweep-.106*earth
        hue += .31*earth-.68*sweep+.25*rake
        height += .26*sweep-.16*earth
        rough += 16.*earth+21.*rake-17.*sweep
    elif name in ('sand', 'fossil'):
        # Rammed earth has wide, soft lifts. Inclined shell beds in a carved
        # limestone trim split more finely, with a chipped dark inclusion.
        sand = name == 'sand'
        bed = y+(.028 if sand else -.19)*x+4.6*sweep+1.5*rake
        layer = noise(.031*x+seed, bed*(.097 if sand else .178))
        split = sat(6.7*(layer+.23*grit+.26*rake-.257))
        shade = .78*shade+(.237 if sand else .158)*layer-.13*split+.08*sweep
        height += .41*layer-.24*split
        hue += .84*layer-.36*split-.64*sweep
        rough += 13.*split+29.*layer
    else:
        # Strokes of the float leave a shallow rolled lip where an ochre
        # undercoat shows through. White limewash wears more gently.
        arc = y+.22*x+9.*sweep+1.6*rake
        stroke = noise(.039*x, .134*arc+seed)
        boundary = sweep+.52*stroke+.33*rake+.26*grit
        bare = sat(8.2*(boundary-.223))
        lip = sat(1.-12.*abs(boundary-.216))
        wear = .64 if name == 'snow' else 1.
        shade = .77*shade+wear*(.081*stroke-.126*bare+.028*lip)
        height += wear*(.31*stroke-.27*bare+.094*lip)
        hue += wear*(.52*bare-.54*stroke-.21*lip)
        rough += wear*(14.*bare-19.*stroke)
    return shade, height, hue, rough, metal
