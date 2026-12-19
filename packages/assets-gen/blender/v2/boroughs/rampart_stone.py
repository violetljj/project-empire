"""Meter-long masonry curtains. +X is along the run; neither side is a back.
A soldier can walk the upper course. The identifying paint is a socket tile,
not a row of fluttering flags. All the masonry bonds continue over bay seams.
"""
from dataclasses import dataclass

from bastion_standards import badge


@dataclass(frozen=True)
class Order:
    wall: str
    foot: str
    cap: str
    string: str
    accent: str
    parapet: str


ORDERS = {
    'west_europe': Order('stone', 'sill', 'chalk', 'quarry', 'iron', 'notch'),
    'east_asia': Order('stone', 'sill', 'quarry', 'oxblood', 'jade', 'tile'),
    'desert_oasis': Order('lime', 'sand', 'plaster', 'fossil', 'turquoise', 'saw'),
    'meso_sun': Order('snow', 'lime', 'fossil', 'madder', 'turquoise', 'step'),
    'byzantine_med': Order('brick', 'sill', 'snow', 'lime', 'terra', 'schist'),
    'ironforge_guild': Order('brick', 'iron', 'quarry', 'coal', 'copper', 'clamp'),
    'nordic_viking': Order('stone', 'sill', 'quarry', 'tar', 'oxblood', 'pine'),
}


def slope(k, low, high, d0, d1, mat, x=0., w=1., top=None, y=0.):
    """Taper in both dimensions; a full course stays one metre wide."""
    def ring(z, width, depth):
        return [(x+i*width/2, y+j*depth/2, z)
                for i, j in [(-1,-1), (1,-1), (1,1), (-1,1)]]
    a, b = ring(low, w, d0), ring(high, w if top is None else top, d1)
    k.join(a, b, mat)
    k.panel(b, mat)
    k.panel(a[::-1], mat)


def seal(k, style, sign, y, z, scale, crest=True):
    """A flush glazed shield on a darker surround. Point the motif outwards."""
    def panel(points, m, radius, lift):
        k.panel([(-sign*a*radius, sign*(y+lift), z+b*radius) for a, b in points], m)

    back = [(-1., 1.), (-1., -.36), (0., -1.23), (1., -.36), (1., 1.)]
    panel(back, 'gold', 1.15*scale, .003)
    panel(back, 'team', scale, .008)
    if crest:
        badge(style, lambda p: panel(p, 'linen', scale*.68, .013))
    else:
        panel([(0., -.31), (.28, .02), (0., .35), (-.28, .02)], 'gold', scale, .012)


def walk(k, order, z, width=.63):
    # A cap overhangs the stone below. Only the heads of the timber bearers
    # under this projecting lip, never their interiors, meet the light.
    for s in (-1, 1):
        for x in (-.37, -.145, .145, .37):
            slope(k, z-.165, z-.051, .054, .127, order.foot,
                  x=x, w=.083, top=.102, y=s*(width*.5-.081))
    k.box((0, 0, z-.033), (1., width, .066), order.string)
    for i in range(4):
        k.box(((i-1.5)*.25, 0, z+.011), (.246, width-.018, .027),
              order.cap if i % 3 else 'quarry')


def crown(k, order, s, top):
    """The silhouettes survive downsampling, especially the empty notches."""
    y = s*.241
    key = order.parapet
    k.box((0, y, top+.061), (1., .128, .107), order.wall)
    k.box((0, y, top+.125), (1., .14, .021), order.cap)
    if key == 'step':
        k.box((0, y, top+.076), (.989, .136, .033), order.string)
    for x in (-.25, .25):
        if key == 'saw':
            # Three receding steps of white limewash.
            for j in range(3):
                k.box((x, y, top+.161+.059*j), (.348-j*.105, .139-j*.012, .06), order.cap)
            k.box((x, y, top+.077), (.128, .136, .059), order.accent)
        elif key == 'step':
            k.box((x, y, top+.18), (.329, .152, .103), order.cap)
            k.box((x, y, top+.255), (.161, .134, .05), order.string)
            k.box((x, y, top+.29), (.183, .147, .026), order.accent)
        elif key == 'tile':
            # Splayed embrasure, clay rooflet, no uninterrupted tiled fence.
            slope(k, top+.133, top+.261, .145, .128, order.cap,
                  x=x, w=.348, top=.294, y=y)
            k.box((x, y, top+.263), (.318, .144, .023), order.string)
            slope(k, top+.274, top+.309, .185, .038, order.accent, x=x, w=.355, y=y)
        elif key == 'clamp':
            slope(k, top+.133, top+.293, .161, .158, order.foot, x=x, w=.365, top=.284, y=y)
            k.box((x, y, top+.291), (.294, .167, .047), order.accent)
            k.box((x, y, top+.217), (.082, .184, .159), 'iron')
        elif key == 'schist':
            k.box((x, y, top+.198), (.295, .134, .135), order.wall)
            k.box((x, y, top+.264), (.312, .15, .029), order.cap)
            slope(k, top+.277, top+.311, .167, .037, order.accent, x=x, w=.333, y=y)
        else:
            k.box((x, y, top+.208), (.292, .145, .151), order.wall)
            slope(k, top+.281, top+.324, .176, .13, order.cap, x=x, w=.323, top=.29, y=y)


def curtain(k, style, order):
    key = order.parapet
    # Meet at both +/-0.5 planes without drawing the same end face twice
    # when the next bay is demolished.
    def band(lo, hi, d, m):
        k.box((0, 0, (lo+hi)/2), (1., d, hi-lo), m)

    band(.022, .16, .698, order.foot)
    slope(k, .16, .371, .662, .503, order.wall)
    band(.371, .417, .543, order.string)
    if key == 'step':
        slope(k, .417, .586, .54, .504, order.cap)
        band(.586, .652, .514, order.string)
        band(.652, .682, .523, order.accent)
        band(.682, .887, .484, order.wall)
    elif key == 'schist':
        # Alternating brick and pale stone courses.
        band(.417, .462, .484, order.wall)
        band(.462, .518, .496, order.string)
        band(.518, .68, .484, order.wall)
        band(.68, .736, .496, order.string)
        band(.736, .887, .484, order.wall)
    else:
        band(.417, .887, .484, order.wall)
    if key == 'tile':
        for x in (-.395, .395):
            slope(k, .126, .914, .693, .506, 'sill', x=x, w=.141, top=.095)
        k.box((0, 0, .854), (.988, .525, .064), order.cap)
    elif key == 'clamp':
        for x in (-.34, .34):
            slope(k, .126, .923, .728, .56, 'iron', x=x, w=.165, top=.106)
            for z, depth in ((.274, .72), (.757, .619)):
                k.box((x, 0, z), (.174, depth, .049), order.accent)
                for s in (-1, 1):
                    k.box((x, s*depth*.5, z), (.042, .028, .037), 'gold')
    elif key == 'saw':
        k.box((0, 0, .831), (.988, .519, .028), order.accent)
        for x in (-.36, .36):
            slope(k, .094, .901, .747, .505, order.cap, x=x, w=.174, top=.117)
    elif key == 'notch':
        for s in (-1, 1):
            for x in (-.32, .32):
                # Recessed slot darkens towards the arrow slit.
                k.box((x, .244*s, .596), (.079, .012, .236), 'sill')
                k.box((x, .251*s, .599), (.03, .005, .164), 'shade')
                k.box((x, .253*s, .639), (.061, .007, .026), 'shade')
                k.box((x, .248*s, .477), (.106, .049, .022), order.cap)
    walk(k, order, .953)
    for s in (-1, 1):
        crown(k, order, s, .953)
        k.box((0, .251*s, .772), (.156, .054, .187), order.foot)
        seal(k, style, s, .278, .777, .062, crest=False)


def build(k, style, role):
    order = ORDERS[style]
    if role == 'stone_wall':
        curtain(k, style, order)
    else:
        from rampart_gates import passage
        passage(k, style, order)
